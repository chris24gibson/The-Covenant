/* The Covenant · optional sign-in that syncs progress between devices
 *
 * Used by the reader (index.html) and Ruth in Hebrew (hebrew/index.html).
 * Load it after firebase-config.js and before the app's own script.
 *
 * What it does
 *   - Everything still saves in this browser first, exactly as before, so
 *     the apps work offline and for anyone who never signs in.
 *   - Once someone signs in (email and password, Firebase Authentication),
 *     the saved progress is copied to one Firestore document of their own,
 *     users/{their id}, and copied back on their other devices.
 *   - It syncs when an app opens, when it comes back to the front, when the
 *     connection returns, and a moment after anything is saved.
 *
 * What it syncs (keys in this browser's storage)
 *   - The reader: bookmarks (fsb-bookmarks), where you last stopped
 *     (fsb-last) and reading plans (fsb-plan), and any later fsb- key except
 *     the ones in LOCAL_ONLY, which are this device's own settings.
 *   - Ruth in Hebrew: lessons, words, points, streak and tests (cvh-ruth-v1).
 *
 * How two devices are settled
 *   - Ruth in Hebrew progress is combined: a lesson or test keeps its best
 *     score, each word keeps whichever copy has been reviewed more, points
 *     keep the higher total and the streak keeps the later day. Nothing
 *     learned on either device is lost.
 *   - The first time a device links to an account, its bookmarks and plan
 *     days are added to the ones already in the account.
 *   - After that, for the reader's keys, the copy changed last wins, so a
 *     bookmark removed or a day unticked on one device is removed on all.
 *
 * It talks to Firebase over its plain web addresses (no Firebase library to
 * download), so it is small and nothing extra loads for people who never
 * sign in. Only apiKey and projectId from firebase-config.js are used.
 *
 * The page tells it nothing; it tells the page. After it changes saved data
 * it fires a "covenant-sync" event on window with detail.keys listing the
 * keys it changed, so the app can redraw.
 */
(function () {
  'use strict';

  var CFG = window.COVENANT_FIREBASE;
  var API = {
    enabled: false,
    open: function () {},
    signedIn: function () { return false; },
    syncNow: function () { return Promise.resolve(false); }
  };
  window.CovenantSync = API;
  if (!CFG || !CFG.apiKey || !CFG.projectId) return;   // not set up yet: no sign-in shown

  var LS;
  try { LS = window.localStorage; LS.setItem('cv-sync-test', '1'); LS.removeItem('cv-sync-test'); }
  catch (e) { return; }   // private browsing or storage blocked: nothing to sync from

  /* ── settings ──────────────────────────────────────────────────────── */
  var AUTH_KEY = 'cv-sync-auth';     // this device's sign-in (never synced)
  var META_KEY = 'cv-sync-meta';     // when each key last changed here (never synced)
  var RUTH_KEY = 'cvh-ruth-v1';
  var LOCAL_ONLY = { 'fsb-theme': 1, 'fsb-test': 1, 'fsb-order': 1 };
  var UNION_ON_LINK = { 'fsb-bookmarks': 1, 'fsb-plan': 1 };
  var PUSH_DELAY = 1500;              // ms after a save before syncing it
  var FRONT_GAP = 30 * 1000;          // sync at most this often when the app comes to the front

  // The emulator settings are for testing only; real use leaves them out.
  var EMU = CFG.emulator || null;
  var AUTH_BASE = EMU ? EMU.auth + '/identitytoolkit.googleapis.com/v1/' : 'https://identitytoolkit.googleapis.com/v1/';
  var TOKEN_BASE = EMU ? EMU.auth + '/securetoken.googleapis.com/v1/' : 'https://securetoken.googleapis.com/v1/';
  var DOC_ROOT = 'projects/' + CFG.projectId + '/databases/(default)/documents';
  var FS_BASE = (EMU ? EMU.firestore : 'https://firestore.googleapis.com') + '/v1/' + DOC_ROOT;

  function synced(key) {
    if (!key || LOCAL_ONLY[key]) return false;
    return key === RUTH_KEY || key.indexOf('fsb-') === 0;
  }

  /* ── this device's notes ───────────────────────────────────────────── */
  var rawSet = Storage.prototype.setItem, rawRemove = Storage.prototype.removeItem;
  function readJSON(key) { try { return JSON.parse(LS.getItem(key)) || null; } catch (e) { return null; } }
  function writeJSON(key, val) { try { rawSet.call(LS, key, JSON.stringify(val)); } catch (e) {} }
  function meta() {
    var m = readJSON(META_KEY);
    if (!m || typeof m !== 'object') m = {};
    if (!m.t || typeof m.t !== 'object') m.t = {};
    return m;
  }
  function auth() { var a = readJSON(AUTH_KEY); return a && a.uid && a.refresh ? a : null; }

  /* ── notice every save the apps make ───────────────────────────────── */
  // The apps keep calling localStorage.setItem as they always have. Each
  // change to a synced key gets a time, and a sync is queued.
  var startedAt = Date.now(), pulledOnce = false;
  function noteChange(key, before) {
    if (!synced(key)) return;
    var now = LS.getItem(key);
    if (now === before) return;   // same value saved again: not a change
    // The reader saves where you are as it reopens and settles on the page.
    // Until this page has heard from the account once, that is not news.
    if (key === 'fsb-last' && !pulledOnce && Date.now() - startedAt < 15000) return;
    var m = meta();
    m.t[key] = Date.now();
    writeJSON(META_KEY, m);
    queuePush();
  }
  Storage.prototype.setItem = function (key, value) {
    if (this !== LS) return rawSet.call(this, key, value);
    var before = LS.getItem(key);
    var r = rawSet.call(this, key, value);
    noteChange(String(key), before);
    return r;
  };
  Storage.prototype.removeItem = function (key) {
    if (this !== LS) return rawRemove.call(this, key);
    var before = LS.getItem(key);
    var r = rawRemove.call(this, key);
    noteChange(String(key), before);
    return r;
  };

  /* ── Firebase over plain web requests ──────────────────────────────── */
  var ERRORS = {
    EMAIL_EXISTS: 'That email already has an account. Tap Sign in instead.',
    EMAIL_NOT_FOUND: 'That email and password don\u2019t match an account.',
    INVALID_PASSWORD: 'That email and password don\u2019t match an account.',
    INVALID_LOGIN_CREDENTIALS: 'That email and password don\u2019t match an account.',
    INVALID_EMAIL: 'That doesn\u2019t look like an email address.',
    MISSING_EMAIL: 'Type your email address first.',
    MISSING_PASSWORD: 'Type a password.',
    WEAK_PASSWORD: 'Choose a password of at least 6 characters.',
    USER_DISABLED: 'This account has been turned off.',
    TOO_MANY_ATTEMPTS_TRY_LATER: 'Too many tries. Wait a few minutes and try again.',
    OPERATION_NOT_ALLOWED: 'Email sign-in isn\u2019t turned on for this app yet.',
    TOKEN_EXPIRED: 'Please sign in again.',
    USER_NOT_FOUND: 'Please sign in again.',
    INVALID_REFRESH_TOKEN: 'Please sign in again.',
    CREDENTIAL_TOO_OLD_LOGIN_AGAIN: 'For safety, sign out and sign in again, then try once more.'
  };
  function SyncError(code, msg) { this.code = code; this.message = msg || ERRORS[code] || code; }

  async function post(url, body, form) {
    var res;
    try {
      res = await fetch(url, {
        method: 'POST',
        headers: { 'Content-Type': form ? 'application/x-www-form-urlencoded' : 'application/json' },
        body: form ? body : JSON.stringify(body)
      });
    } catch (e) { throw new SyncError('OFFLINE', 'No connection. Try again when you\u2019re online.'); }
    var data = {};
    try { data = await res.json(); } catch (e) {}
    if (!res.ok) {
      var code = ((data.error && data.error.message) || 'HTTP_' + res.status).split(' ')[0].split(':')[0];
      throw new SyncError(code, ERRORS[code] || 'Something went wrong (' + code + '). Try again.');
    }
    return data;
  }
  function keepAuth(uid, email, idToken, refresh, expiresIn) {
    var a = { uid: uid, email: email, id: idToken, refresh: refresh, exp: Date.now() + (Number(expiresIn) || 3600) * 1000 };
    writeJSON(AUTH_KEY, a);
    return a;
  }
  async function idToken() {
    var a = auth();
    if (!a) throw new SyncError('SIGNED_OUT', 'Not signed in.');
    if (a.id && a.exp - 120000 > Date.now()) return a;
    var d = await post(TOKEN_BASE + 'token?key=' + encodeURIComponent(CFG.apiKey),
      'grant_type=refresh_token&refresh_token=' + encodeURIComponent(a.refresh), true);
    return keepAuth(d.user_id || a.uid, a.email, d.id_token, d.refresh_token || a.refresh, d.expires_in);
  }
  async function account(path, body) {
    return post(AUTH_BASE + 'accounts:' + path + '?key=' + encodeURIComponent(CFG.apiKey), body);
  }
  // GET or DELETE the person's own document, or POST a commit that writes it.
  async function fsRequest(method, a, body) {
    var res;
    try {
      res = await fetch(FS_BASE + (body ? ':commit' : '/users/' + encodeURIComponent(a.uid)), {
        method: method,
        headers: Object.assign({ Authorization: 'Bearer ' + a.id }, body ? { 'Content-Type': 'application/json' } : {}),
        body: body ? JSON.stringify(body) : undefined,
        keepalive: !!body && document.visibilityState === 'hidden'
      });
    } catch (e) { throw new SyncError('OFFLINE', 'Offline. Changes will sync when you\u2019re back online.'); }
    if (method === 'GET' && res.status === 404) return null;
    var data = {};
    try { data = await res.json(); } catch (e) {}
    if (!res.ok) {
      var st = (data.error && data.error.status) || 'HTTP_' + res.status;
      throw new SyncError(st, st === 'PERMISSION_DENIED' ? 'The account\u2019s data couldn\u2019t be reached (permission denied).' : 'Sync failed (' + st + '). It will try again.');
    }
    return data;
  }

  /* ── combining two copies ──────────────────────────────────────────── */
  function parse(raw) { try { return raw == null ? null : JSON.parse(raw); } catch (e) { return null; } }
  function isObj(x) { return !!x && typeof x === 'object' && !Array.isArray(x); }

  // Ruth in Hebrew: keep everything learned on either device.
  function mergeRuth(aRaw, bRaw) {
    var a = parse(aRaw), b = parse(bRaw);
    if (!isObj(a)) return bRaw;
    if (!isObj(b)) return aRaw;
    var out = Object.assign({}, b, a);
    ['done', 'tests'].forEach(function (k) {
      var x = isObj(a[k]) ? a[k] : {}, y = isObj(b[k]) ? b[k] : {}, m = {};
      Object.keys(y).forEach(function (n) { m[n] = y[n]; });
      Object.keys(x).forEach(function (n) { m[n] = (n in m) ? Math.max(Number(m[n]) || 0, Number(x[n]) || 0) : x[n]; });
      out[k] = m;
    });
    var wa = isObj(a.words) ? a.words : {}, wb = isObj(b.words) ? b.words : {}, w = {};
    Object.keys(wb).forEach(function (id) { w[id] = wb[id]; });
    Object.keys(wa).forEach(function (id) {
      var p = wa[id], q = w[id];
      if (!isObj(q)) { w[id] = p; return; }
      if (!isObj(p)) return;
      var np = (p.r || 0) + (p.x || 0), nq = (q.r || 0) + (q.x || 0);
      if (np > nq || (np === nq && String(p.due || '') >= String(q.due || ''))) w[id] = p;
    });
    out.words = w;
    out.xp = Math.max(Number(a.xp) || 0, Number(b.xp) || 0);
    var sa = isObj(a.streak) ? a.streak : { d: '', n: 0 }, sb = isObj(b.streak) ? b.streak : { d: '', n: 0 };
    out.streak = String(sa.d || '') > String(sb.d || '') ? sa :
      String(sb.d || '') > String(sa.d || '') ? sb : { d: sa.d || '', n: Math.max(sa.n || 0, sb.n || 0) };
    return JSON.stringify(out);
  }
  // First link only: bookmarks and plan days from both copies.
  function unionOnLink(key, aRaw, bRaw) {
    var a = parse(aRaw), b = parse(bRaw);
    if (key === 'fsb-bookmarks') {
      if (!Array.isArray(a)) return bRaw;
      if (!Array.isArray(b)) return aRaw;
      var seen = {}, list = [];
      a.concat(b).forEach(function (m) {
        if (!m || !m.b || !m.c) return;
        var k = m.b + '|' + m.c + '|' + (m.v || '');
        if (seen[k] === undefined) { seen[k] = list.length; list.push(m); }
        else if ((m.at || 0) > (list[seen[k]].at || 0)) list[seen[k]] = m;
      });
      list.sort(function (x, y) { return (y.at || 0) - (x.at || 0); });
      return JSON.stringify(list);
    }
    if (key === 'fsb-plan') {
      if (!isObj(a)) return bRaw;
      if (!isObj(b)) return aRaw;
      var out = { active: a.active || b.active || null, plans: {} };
      var pa = isObj(a.plans) ? a.plans : {}, pb = isObj(b.plans) ? b.plans : {};
      Object.keys(pb).concat(Object.keys(pa)).forEach(function (id) {
        var x = pa[id], y = pb[id];
        if (!isObj(x)) { out.plans[id] = y; return; }
        if (!isObj(y)) { out.plans[id] = x; return; }
        var days = {};
        (Array.isArray(x.done) ? x.done : []).concat(Array.isArray(y.done) ? y.done : []).forEach(function (d) { days[d] = 1; });
        out.plans[id] = Object.assign({}, y, x, {
          start: [x.start, y.start].filter(Boolean).sort()[0] || x.start,
          done: Object.keys(days).map(Number).filter(function (d) { return d > 0; }).sort(function (p, q) { return p - q; })
        });
      });
      return JSON.stringify(out);
    }
    return aRaw;
  }

  /* ── one round of syncing ──────────────────────────────────────────── */
  var running = null, again = false, pushTimer = null;
  var state = { status: 'idle', last: 0, error: '' };
  try { var m0 = meta(); state.last = m0.lastSync || 0; } catch (e) {}

  function queuePush() {
    if (!auth()) return;
    clearTimeout(pushTimer);
    pushTimer = setTimeout(function () { pushTimer = null; syncNow(); }, PUSH_DELAY);
  }

  function syncNow() {
    if (!auth()) return Promise.resolve(false);
    if (running) { again = true; return running; }
    running = (async function () {
      setStatus('syncing');
      try {
        var done = false;
        for (var tries = 0; tries < 4 && !done; tries++) {
          done = await syncOnce();   // false: another device wrote in between; read again
        }
        if (!done) throw new SyncError('BUSY', 'Another device was syncing at the same moment. It will try again.');
        pulledOnce = true;
        state.last = Date.now();
        var m = meta(); m.lastSync = state.last; writeJSON(META_KEY, m);
        setStatus('ok');
        return true;
      } catch (e) {
        pulledOnce = true;
        if (e && (e.code === 'INVALID_REFRESH_TOKEN' || e.code === 'TOKEN_EXPIRED' || e.code === 'USER_NOT_FOUND' || e.code === 'USER_DISABLED')) {
          forget();
          setStatus('error', ERRORS[e.code]);
        } else {
          setStatus(e && e.code === 'OFFLINE' ? 'offline' : 'error', (e && e.message) || 'Sync failed.');
        }
        return false;
      } finally {
        running = null;
        if (again) { again = false; queuePush(); }
      }
    })();
    return running;
  }

  async function syncOnce() {
    var a = await idToken();
    var doc = await fsRequest('GET', a);
    var remote = {};
    if (doc && doc.fields && doc.fields.data && typeof doc.fields.data.stringValue === 'string') {
      remote = parse(doc.fields.data.stringValue) || {};
    }
    var m = meta();
    var linked = m.uid === a.uid && m.linked;
    var keys = {};
    Object.keys(remote).forEach(function (k) { if (synced(k)) keys[k] = 1; });
    for (var i = 0; i < LS.length; i++) { var k = LS.key(i); if (synced(k)) keys[k] = 1; }

    var out = {}, changed = [];
    Object.keys(keys).forEach(function (k) {
      var lv = LS.getItem(k), lt = m.t[k] || 0;
      var r = isObj(remote[k]) ? remote[k] : null, rv = r ? (r.v === undefined ? null : r.v) : undefined, rt = r ? Number(r.t) || 0 : 0;
      var v, t;
      if (r === null) { v = lv; t = lt || Date.now(); }                       // only here
      else if (k === RUTH_KEY) { v = mergeRuth(lv, rv); t = Math.max(lt, rt); }
      else if (!linked && UNION_ON_LINK[k] && lv != null && rv != null) { v = unionOnLink(k, lv, rv); t = Date.now(); }
      else if (lv == null && !(k in m.t)) { v = rv; t = rt; }                // never had it here
      else if (rt > lt) { v = rv; t = rt; }                                  // the account's copy is newer
      else { v = lv; t = lt || rt; }
      out[k] = { v: v, t: t };
      if (v !== lv) {
        if (v == null) rawRemove.call(LS, k); else { try { rawSet.call(LS, k, v); } catch (e) {} }
        changed.push(k);
      }
      m.t[k] = t;
    });
    m.uid = a.uid; m.linked = true;
    writeJSON(META_KEY, m);
    if (changed.length) {
      try { window.dispatchEvent(new CustomEvent('covenant-sync', { detail: { keys: changed } })); } catch (e) {}
    }

    var outJSON = JSON.stringify(out);
    var same = doc && JSON.stringify(sortKeys(remote)) === JSON.stringify(sortKeys(out));
    if (same) return true;
    // Write only if nobody else wrote since it was read; if they did, read again.
    var write = {
      update: { name: DOC_ROOT + '/users/' + a.uid, fields: { data: { stringValue: outJSON } } },
      currentDocument: doc && doc.updateTime ? { updateTime: doc.updateTime } : { exists: false }
    };
    try {
      await fsRequest('POST', a, { writes: [write] });
    } catch (e) {
      if (e && (e.code === 'FAILED_PRECONDITION' || e.code === 'ALREADY_EXISTS' || e.code === 'NOT_FOUND' || e.code === 'ABORTED')) return false;
      throw e;
    }
    return true;
  }
  function sortKeys(o) { var s = {}; Object.keys(o).sort().forEach(function (k) { s[k] = o[k]; }); return s; }

  function forget() {
    rawRemove.call(LS, AUTH_KEY);
    var m = meta(); m.linked = false; writeJSON(META_KEY, m);
  }

  /* ── when to sync ──────────────────────────────────────────────────── */
  var lastFront = 0;
  function fromFront() {
    if (Date.now() - lastFront < FRONT_GAP) return;
    lastFront = Date.now();
    syncNow();
  }
  document.addEventListener('visibilitychange', function () {
    if (document.visibilityState === 'visible') fromFront();
    else if (pushTimer) { clearTimeout(pushTimer); pushTimer = null; syncNow(); }   // leaving: send what's waiting
  });
  window.addEventListener('online', function () { lastFront = 0; fromFront(); });
  if (auth()) { lastFront = Date.now(); syncNow(); }

  /* ── the sign-in panel ─────────────────────────────────────────────── */
  var CSS = [
    '#cv-sync-back{display:none;position:fixed;inset:0;z-index:400;background:var(--scrim,rgba(10,10,10,.55));',
    ' align-items:center;justify-content:center;',
    ' padding:max(16px,env(safe-area-inset-top)) max(16px,env(safe-area-inset-right)) max(16px,env(safe-area-inset-bottom)) max(16px,env(safe-area-inset-left))}',
    '#cv-sync-back.open{display:flex}',
    '#cv-sync-panel{background:var(--bg,#fff);color:var(--ink,#0a0a0a);border-radius:14px;width:100%;max-width:400px;max-height:100%;',
    ' display:flex;flex-direction:column;overflow:hidden;box-shadow:0 24px 60px rgba(0,0,0,.25);font-family:var(--font-body,Inter,Helvetica,Arial,sans-serif)}',
    'html[data-theme="dark"] #cv-sync-panel{background:#161616;border:1px solid var(--rule,#2b2b2b)}',
    '#cv-sync-head{display:flex;align-items:center;justify-content:space-between;padding:6px 6px 6px 20px;border-bottom:1px solid var(--rule,#e4e4e4);flex-shrink:0}',
    '#cv-sync-head h2{font-size:.7rem;font-weight:700;letter-spacing:.14em;text-transform:uppercase;color:var(--accent,#c8102e);margin:0}',
    '#cv-sync-x{background:none;border:0;color:inherit;font-size:1.05rem;min-width:44px;min-height:44px;border-radius:50%;cursor:pointer}',
    '#cv-sync-x:active{background:var(--hover,#f2f2f0)}',
    '#cv-sync-body{overflow-y:auto;-webkit-overflow-scrolling:touch;padding:16px 20px 18px}',
    '#cv-sync-body p{font-size:.86rem;line-height:1.5;color:var(--ink-soft,#262626);margin:0 0 14px}',
    '#cv-sync-body p.cv-small{font-size:.74rem;color:var(--sidebar-dim,#8a8a8a);margin:14px 0 0}',
    '#cv-sync-body label{display:block;font-size:.66rem;font-weight:700;letter-spacing:.14em;text-transform:uppercase;color:var(--sidebar-dim,#8a8a8a);margin:0 0 5px}',
    '#cv-sync-body input{display:block;width:100%;box-sizing:border-box;font:inherit;font-size:16px;color:var(--ink,#0a0a0a);background:var(--bg,#fff);',
    ' border:1px solid var(--rule,#e4e4e4);border-radius:10px;height:44px;padding:0 12px;margin:0 0 12px;-webkit-appearance:none;appearance:none}',
    'html[data-theme="dark"] #cv-sync-body input{background:#0d0d0d}',
    '#cv-sync-body input:focus{outline:none;border-color:var(--ink,#0a0a0a)}',
    '.cv-row{display:flex;gap:8px;margin-top:4px}',
    '.cv-btn{flex:1;min-height:44px;border-radius:999px;font:inherit;font-size:.85rem;font-weight:600;cursor:pointer;padding:0 14px;',
    ' border:1px solid var(--rule,#e4e4e4);background:none;color:var(--ink,#0a0a0a);-webkit-tap-highlight-color:transparent}',
    '.cv-btn.cv-main{background:var(--ink,#0a0a0a);border-color:var(--ink,#0a0a0a);color:var(--on-ink,#fff)}',
    '.cv-btn:disabled{opacity:.5;cursor:default}',
    '.cv-link{background:none;border:0;padding:6px 0;font:inherit;font-size:.78rem;font-weight:600;color:var(--sidebar-dim,#8a8a8a);cursor:pointer;text-decoration:underline;text-underline-offset:2px}',
    '.cv-links{display:flex;flex-wrap:wrap;justify-content:space-between;gap:0 16px;margin-top:10px}',
    '#cv-sync-msg{font-size:.8rem;line-height:1.45;min-height:1.2em;margin:10px 0 0;color:var(--sidebar-dim,#8a8a8a)}',
    '#cv-sync-msg.bad{color:var(--accent,#c8102e)}',
    '.cv-who{font-size:1rem;font-weight:700;letter-spacing:-.01em;margin:0 0 2px;word-break:break-all}',
    '.cv-when{font-size:.8rem;color:var(--sidebar-dim,#8a8a8a);margin:0 0 16px}'
  ].join('\n');

  var back = null, mode = 'in', busy = false;

  function esc(s) { return String(s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); }
  function ago(ms) {
    if (!ms) return 'Not synced yet';
    var s = Math.round((Date.now() - ms) / 1000);
    if (s < 45) return 'Synced just now';
    var mnt = Math.round(s / 60);
    if (mnt < 60) return 'Synced ' + mnt + (mnt === 1 ? ' minute' : ' minutes') + ' ago';
    var h = Math.round(mnt / 60);
    if (h < 24) return 'Synced ' + h + (h === 1 ? ' hour' : ' hours') + ' ago';
    try { return 'Synced ' + new Date(ms).toLocaleDateString(undefined, { month: 'short', day: 'numeric' }); } catch (e) { return 'Synced'; }
  }

  function setStatus(s, err) {
    state.status = s; state.error = err || '';
    document.documentElement.classList.toggle('cv-sync-in', !!auth());
    if (back && back.classList.contains('open') && !busy) render();
  }

  function build() {
    if (back) return;
    var st = document.createElement('style'); st.textContent = CSS; document.head.appendChild(st);
    back = document.createElement('div');
    back.id = 'cv-sync-back';
    back.innerHTML = '<div id="cv-sync-panel" role="dialog" aria-modal="true" aria-labelledby="cv-sync-title">' +
      '<div id="cv-sync-head"><h2 id="cv-sync-title">Sync across devices</h2><button id="cv-sync-x" type="button" aria-label="Close">&#10005;</button></div>' +
      '<div id="cv-sync-body"></div></div>';
    document.body.appendChild(back);
    back.addEventListener('click', function (e) { if (e.target === back) close(); });
    back.querySelector('#cv-sync-x').addEventListener('click', close);
    back.addEventListener('submit', function (e) { e.preventDefault(); act(mode === 'new' ? 'create' : mode === 'reset' ? 'reset' : 'signin'); });
    back.addEventListener('click', function (e) {
      var b = e.target.closest('[data-cv]');
      if (!b || b.type === 'submit') return;
      act(b.getAttribute('data-cv'));
    });
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && back.classList.contains('open')) close(); });
  }

  function render(msg, bad) {
    var body = back.querySelector('#cv-sync-body'), a = auth(), h;
    var email = (body.querySelector('#cv-email') || {}).value || '';
    if (a) {
      var when = state.status === 'syncing' ? 'Syncing\u2026' : ago(state.last);
      if (!msg && state.status === 'offline') { msg = 'Offline. Changes will sync when you\u2019re back online.'; }
      else if (!msg && state.status === 'error') { msg = state.error; bad = true; }
      h = '<p class="cv-who">' + esc(a.email || 'Signed in') + '</p><p class="cv-when">' + esc(when) + '</p>' +
        '<p>Your bookmarks, reading plan and Ruth in Hebrew progress stay the same on every device where you sign in.</p>' +
        '<div class="cv-row"><button class="cv-btn cv-main" type="button" data-cv="sync">Sync now</button>' +
        '<button class="cv-btn" type="button" data-cv="out">Sign out</button></div>' +
        '<div class="cv-links"><button class="cv-link" type="button" data-cv="delete">Delete account</button></div>';
    } else {
      var title = mode === 'new' ? 'Create account' : mode === 'reset' ? 'Send reset email' : 'Sign in';
      h = '<p>' + (mode === 'reset'
          ? 'Type your email and we\u2019ll send a link to choose a new password.'
          : 'Sign in to keep your bookmarks, reading plan and Ruth in Hebrew progress the same on every device. It\u2019s free and optional. Without it, everything still saves on this device.') + '</p>' +
        '<form novalidate><label for="cv-email">Email</label>' +
        '<input id="cv-email" type="email" autocomplete="username" autocapitalize="off" autocorrect="off" spellcheck="false" inputmode="email" value="' + esc(email) + '">' +
        (mode === 'reset' ? '' : '<label for="cv-pass">Password</label>' +
          '<input id="cv-pass" type="password" autocomplete="' + (mode === 'new' ? 'new-password' : 'current-password') + '"' + (mode === 'new' ? ' minlength="6"' : '') + '>') +
        '<div class="cv-row"><button class="cv-btn cv-main" type="submit" data-cv="' + (mode === 'new' ? 'create' : mode === 'reset' ? 'reset' : 'signin') + '">' + title + '</button></div></form>' +
        '<div class="cv-links">' +
        (mode === 'in' ? '<button class="cv-link" type="button" data-cv="mode-new">New here? Create an account</button><button class="cv-link" type="button" data-cv="mode-reset">Forgot password?</button>'
          : '<button class="cv-link" type="button" data-cv="mode-in">I have an account. Sign in</button>') +
        '</div>';
    }
    h += '<p id="cv-sync-msg" class="' + (bad ? 'bad' : '') + '" role="status" aria-live="polite">' + esc(msg || '') + '</p>';
    body.innerHTML = h;
  }

  async function act(what) {
    if (busy) return;
    if (what.indexOf('mode-') === 0) { mode = what.slice(5); render(); var f = back.querySelector('#cv-email'); if (f) f.focus(); return; }
    var emailEl = back.querySelector('#cv-email'), passEl = back.querySelector('#cv-pass');
    var email = emailEl ? emailEl.value.trim() : '', pass = passEl ? passEl.value : '';
    function lock(on) { busy = on; back.querySelectorAll('#cv-sync-body button').forEach(function (b) { b.disabled = on; }); }
    try {
      if (what === 'signin' || what === 'create') {
        if (!email) throw new SyncError('MISSING_EMAIL');
        if (!pass) throw new SyncError('MISSING_PASSWORD');
        lock(true);
        var d = await account(what === 'create' ? 'signUp' : 'signInWithPassword', { email: email, password: pass, returnSecureToken: true });
        keepAuth(d.localId, d.email || email, d.idToken, d.refreshToken, d.expiresIn);
        var m = meta(); if (m.uid !== d.localId) { m.linked = false; m.uid = d.localId; } writeJSON(META_KEY, m);
        mode = 'in';
        lock(false);
        var sp = syncNow();
        render(); lock(true);
        await sp;
        lock(false);
        render(state.status === 'ok' ? (what === 'create' ? 'Account made. This device is synced.' : 'Signed in. This device is synced.') : '', state.status === 'error');
      } else if (what === 'reset') {
        if (!email) throw new SyncError('MISSING_EMAIL');
        lock(true);
        await account('sendOobCode', { requestType: 'PASSWORD_RESET', email: email });
        lock(false);
        mode = 'in';
        render('If that email has an account, a reset link is on its way. Check your inbox.');
      } else if (what === 'sync') {
        var p = syncNow();
        render(); lock(true);
        await p;
        lock(false); render();
      } else if (what === 'out') {
        if (pushTimer) { clearTimeout(pushTimer); pushTimer = null; await syncNow(); }
        forget();
        setStatus('idle');
        render('Signed out. Everything is still saved on this device.');
      } else if (what === 'delete') {
        if (!window.confirm('Delete your account and the progress saved in it? What\u2019s saved on this device stays.')) return;
        lock(true);
        var a = await idToken();
        try { await fsRequest('DELETE', a); } catch (e) { if (e.code !== 'NOT_FOUND') throw e; }
        await account('delete', { idToken: a.id });
        forget();
        lock(false);
        setStatus('idle');
        render('Account deleted. Everything is still saved on this device.');
      }
    } catch (e) {
      lock(false);
      render((e && e.message) || 'Something went wrong. Try again.', true);
    }
  }

  function open() {
    build();
    mode = 'in';
    render();
    back.classList.add('open');
    if (auth()) syncNow();
  }
  function close() { if (back) back.classList.remove('open'); }

  document.addEventListener('click', function (e) {
    var t = e.target.closest && e.target.closest('[data-sync-open]');
    if (t) { e.preventDefault(); open(); }
  });

  API.enabled = true;
  API.open = open;
  API.signedIn = function () { return !!auth(); };
  API.syncNow = syncNow;
  API._mergeRuth = mergeRuth;          // for tests
  API._unionOnLink = unionOnLink;      // for tests

  // The pages hide every [data-sync-open] control until this class is set,
  // and show .cv-in or .cv-out text by whether this device is signed in.
  document.documentElement.classList.add('cv-sync-ready');
  document.documentElement.classList.toggle('cv-sync-in', !!auth());
})();
