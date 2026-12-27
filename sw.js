/* The Covenant · offline service worker
 *
 * What it does
 *   - On first visit it saves the reader, the whole Bible, the notes, the
 *     devotional, the chronological reading order, the reading plans and the Inter font, so the app opens and reads
 *     with no connection.
 *   - Every time the app opens (or comes back to the front) while online, it
 *     quietly asks GitHub Pages whether any of those files changed. Changed
 *     files are downloaded into a "pending" cache. Once every changed file is
 *     in, the page is told an update is ready.
 *   - The pending files replace the saved ones the next time the app is
 *     opened fresh, or straight away when the reader taps Reload on the
 *     "Update ready" banner. Pages never mix an old reader with new data.
 *
 * Changing the reader or the JSON files needs no edit here: the worker spots
 * changes by itself. Bump CACHE_VERSION only when this file's caching logic
 * changes in a way that needs a clean start; old caches are deleted then.
 */
'use strict';

const CACHE_VERSION = 'v2';   // v2 (Dec 2026): the rename to The Covenant and its new icon
const LIVE    = 'fsb-live-'    + CACHE_VERSION;   // what the app reads from
const PENDING = 'fsb-pending-' + CACHE_VERSION;   // a downloaded update, waiting
const EXTRA   = 'fsb-extra-'   + CACHE_VERSION;   // font files and the About text

// Everything the reader needs, relative to this file.
const CORE = [
  './index.html',
  './fsb-content.json',
  './fsb-notes.json',
  './fsb-devotional.json',
  './fsb-chrono.json',
  './fsb-plans.json',
  './firebase-config.js',   // the optional sign-in (sync across devices)
  './sync.js'
];
// The app manifest and icons are left to the browser on purpose. iPhone
// fetches the home-screen icon itself when you tap Add to Home Screen, and if
// this worker answers that request it can fall back to a plain letter tile.
const LEFT_ALONE = ['./manifest.webmanifest', './icons/', './favicon.ico'];
const FONT_CSS = 'https://fonts.googleapis.com/css2?family=Inter:ital,opsz,wght@0,14..32,400..800;1,14..32,400..700&display=swap';
const README   = 'https://raw.githubusercontent.com/chris24gibson/The-Covenant/main/README.md';

const abs = (p) => new URL(p, self.registration.scope).href;
const CORE_URLS = CORE.map(abs);
const LEFT_ALONE_URLS = LEFT_ALONE.map(abs);
const leftAlone = (u) => LEFT_ALONE_URLS.some((p) => u === p || (p.endsWith('/') && u.startsWith(p)));
const INDEX = abs('./index.html');
const READY = abs('./__fsb-update-ready');      // marker: the pending set is complete
const CHECK_GAP = 10 * 60 * 1000;                // look for updates at most every 10 minutes

/* ── helpers ─────────────────────────────────────────────────────────── */
async function sha256(buf) {
  const d = await crypto.subtle.digest('SHA-256', buf);
  return Array.from(new Uint8Array(d), (b) => b.toString(16).padStart(2, '0')).join('');
}

// Save a downloaded file with its fingerprint, so later checks can tell a
// real change from a redeploy that only touched the file's date.
async function store(cache, url, res, buf, hash) {
  const headers = new Headers();
  ['content-type', 'etag', 'last-modified'].forEach((h) => {
    const v = res.headers.get(h);
    if (v) headers.set(h, v);
  });
  headers.set('x-fsb-hash', hash);
  await cache.put(url, new Response(buf, { status: 200, statusText: 'OK', headers }));
}

async function tell(msg) {
  const wins = await self.clients.matchAll({ type: 'window', includeUncontrolled: true });
  wins.forEach((c) => c.postMessage(msg));
}

async function updateReady() {
  const pend = await caches.open(PENDING);
  return !!(await pend.match(READY));
}

/* ── install: save everything ────────────────────────────────────────── */
async function fillLive() {
  const live = await caches.open(LIVE);

  // If an older version of this worker already saved the files, start from
  // those (including a finished pending update) instead of downloading again.
  const names = await caches.keys();
  const oldLive = names.find((n) => n.startsWith('fsb-live-') && n !== LIVE);
  const oldPend = names.find((n) => n.startsWith('fsb-pending-') && n !== PENDING);
  const oldLiveC = oldLive ? await caches.open(oldLive) : null;
  const oldPendC = oldPend ? await caches.open(oldPend) : null;
  const oldPendReady = oldPendC ? !!(await oldPendC.match(READY)) : false;

  for (const url of CORE_URLS) {
    if (await live.match(url)) continue;
    let res = null;
    if (oldPendReady) res = await oldPendC.match(url);
    if (!res && oldLiveC) res = await oldLiveC.match(url);
    if (!res) {
      // 'default' lets the browser reuse what the page just downloaded.
      res = await fetch(url, { cache: 'default' });
      if (!res.ok) throw new Error('Could not save ' + url + ' (' + res.status + ')');
    }
    const buf = await res.arrayBuffer();
    await store(live, url, res, buf, res.headers.get('x-fsb-hash') || await sha256(buf));
  }
}

// The font and the About text are nice to have offline, but never block install.
async function fillExtra() {
  const extra = await caches.open(EXTRA);
  try {
    if (!(await extra.match(FONT_CSS))) {
      const res = await fetch(FONT_CSS, { mode: 'cors' });
      if (res.ok) {
        const css = await res.clone().text();
        await extra.put(FONT_CSS, res);
        // Keep the Latin sets (plain and italic); others load when first needed.
        const re = /\/\*\s*latin(?:-ext)?\s*\*\/\s*@font-face\s*\{[^}]*?url\((https:[^)]+)\)/g;
        let m;
        while ((m = re.exec(css))) {
          if (await extra.match(m[1])) continue;
          try { const f = await fetch(m[1], { mode: 'cors' }); if (f.ok) await extra.put(m[1], f); } catch (e) {}
        }
      }
    }
  } catch (e) {}
  try {
    const r = await fetch(README, { mode: 'cors' });
    if (r.ok) await extra.put(README, r);
  } catch (e) {}
}

self.addEventListener('install', (event) => {
  event.waitUntil(Promise.all([fillLive(), fillExtra()]));
});

self.addEventListener('activate', (event) => {
  event.waitUntil((async () => {
    const keep = [LIVE, PENDING, EXTRA];
    const names = await caches.keys();
    await Promise.all(names.filter((n) => n.startsWith('fsb-') && !keep.includes(n)).map((n) => caches.delete(n)));
    // Earlier versions saved the icons and manifest too; drop those copies.
    for (const name of [LIVE, PENDING]) {
      const c = await caches.open(name);
      for (const req of await c.keys()) if (leftAlone(req.url)) await c.delete(req);
    }
    await self.clients.claim();
  })());
});

/* ── background update check ─────────────────────────────────────────── */
let checking = null;
let lastCheck = 0;

function checkForUpdates(force) {
  if (checking) return checking;
  if (!force && Date.now() - lastCheck < CHECK_GAP) return Promise.resolve();
  lastCheck = Date.now();
  checking = (async () => {
    const live = await caches.open(LIVE);
    const pend = await caches.open(PENDING);
    let changed = false;
    for (const url of CORE_URLS) {
      const inPend = await pend.match(url);
      const have = inPend || await live.match(url);
      const headers = {};
      if (have && have.headers.get('etag')) headers['If-None-Match'] = have.headers.get('etag');
      if (have && have.headers.get('last-modified')) headers['If-Modified-Since'] = have.headers.get('last-modified');
      let res;
      try {
        res = await fetch(url, { cache: 'no-store', headers });
      } catch (e) {
        return;                          // offline or flaky: try again next time
      }
      if (res.status === 304) continue;  // unchanged
      if (!res.ok) return;
      const buf = await res.arrayBuffer();
      const hash = await sha256(buf);
      if (have && have.headers.get('x-fsb-hash') === hash) {
        // Same bytes, new date stamp: remember the new stamp, nothing to update.
        await store(inPend ? pend : live, url, res, buf, hash);
        continue;
      }
      if (!changed) { changed = true; await pend.delete(READY); }
      await store(pend, url, res, buf, hash);
    }
    if (changed) await pend.put(READY, new Response('1'));
    if (await updateReady()) await tell({ type: 'fsb-update-ready' });
  })().catch(() => {}).finally(() => { checking = null; });
  return checking;
}

// Move a finished update into place.
async function applyUpdate() {
  if (checking) await checking;
  const pend = await caches.open(PENDING);
  if (!(await pend.match(READY))) return false;
  const live = await caches.open(LIVE);
  for (const req of await pend.keys()) {
    if (req.url === READY) continue;
    await live.put(req, await pend.match(req));
  }
  await caches.delete(PENDING);
  return true;
}

self.addEventListener('message', (event) => {
  const type = event.data && event.data.type;
  const reply = (msg) => { if (event.source) event.source.postMessage(msg); };
  if (type === 'fsb-check') {
    event.waitUntil(checkForUpdates(false));
  } else if (type === 'fsb-status') {
    event.waitUntil(updateReady().then((r) => { if (r) reply({ type: 'fsb-update-ready' }); }));
  } else if (type === 'fsb-apply') {
    event.waitUntil(applyUpdate().then(() => reply({ type: 'fsb-applied' })));
  } else if (type === 'fsb-skip-waiting') {
    self.skipWaiting();
  }
});

/* ── serving ─────────────────────────────────────────────────────────── */
self.addEventListener('fetch', (event) => {
  const req = event.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (leftAlone(url.origin + url.pathname)) return;   // straight to the network

  // Opening the app: serve the saved reader. If an update finished downloading
  // and no other window is using the old one, put it in place first.
  const path = url.origin + url.pathname;
  if (req.mode === 'navigate' && (path === self.registration.scope || path === INDEX)) {
    event.respondWith((async () => {
      try {
        if (!checking) {
          const wins = await self.clients.matchAll({ type: 'window' });
          if (wins.length === 0) await applyUpdate();
        }
      } catch (e) {}
      const hit = await caches.match(INDEX, { cacheName: LIVE });
      if (hit) return hit;
      return fetch(req);
    })());
    return;
  }

  // The reader's own files: from the saved copy, else the network.
  if (CORE_URLS.includes(path)) {
    event.respondWith((async () => {
      const hit = await caches.match(path, { cacheName: LIVE });
      return hit || fetch(req);
    })());
    return;
  }

  // Inter font: saved copy first, saving any new pieces as they're used.
  if (url.hostname === 'fonts.googleapis.com' || url.hostname === 'fonts.gstatic.com') {
    event.respondWith((async () => {
      const extra = await caches.open(EXTRA);
      const hit = await extra.match(req.url);
      if (hit) return hit;
      const res = await fetch(req);
      if (res.ok || res.type === 'opaque') extra.put(req.url, res.clone()).catch(() => {});
      return res;
    })());
    return;
  }

  // About text: fresh when online, saved copy when not.
  if (req.url === README) {
    event.respondWith((async () => {
      const extra = await caches.open(EXTRA);
      try {
        const res = await fetch(req);
        if (res.ok) extra.put(README, res.clone()).catch(() => {});
        return res;
      } catch (e) {
        const hit = await extra.match(README);
        if (hit) return hit;
        throw e;
      }
    })());
  }
});
