/* Ruth in Hebrew · a companion to The Covenant reader
 *
 * Read Ruth in the World English Bible with its Hebrew words woven in.
 * Each lesson teaches a handful of words; once a word is learned it stays
 * in Hebrew everywhere. Practice rounds, a daily spaced review and chapter
 * tests keep the words fresh. Progress is saved on this device only.
 *
 * Data (built by claude/hebrew/build_hebrew.py):
 *   data/course.json  lessons, vocabulary, grammar notes
 *   data/text.json    the WEB's Ruth, the Hebrew of every verse, and which
 *                     English words stand for which Hebrew words
 */
'use strict';

/* ── small helpers ─────────────────────────────────────────────────── */
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const heTags = (s) => esc(s).replace(/&lt;he&gt;(.*?)&lt;\/he&gt;/g, '<span class="he" lang="he" dir="rtl">$1</span>');
const shuffle = (a) => { a = a.slice(); for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; } return a; };
const pick = (a, n) => shuffle(a).slice(0, n);
const uniq = (a) => Array.from(new Set(a));
const pad = (n) => String(n).padStart(2, '0');
function dayStr(d) { return d.getFullYear() + '-' + pad(d.getMonth() + 1) + '-' + pad(d.getDate()); }
function today() { return dayStr(new Date()); }
function addDays(s, n) { const [y, m, d] = s.split('-').map(Number); const t = new Date(y, m - 1, d); t.setDate(t.getDate() + n); return dayStr(t); }

let C = null;   // course.json
let T = null;   // text.json
const VERSES = {};   // "c:v" -> verse
const LESSON_OF = {}; // word id -> lesson number that teaches it

/* ── saved progress (this device only) ─────────────────────────────── */
const STORE = 'cvh-ruth-v1';
const INTERVALS = [0, 1, 3, 7, 14, 30, 60];   // days until the next review, by box
const MASTERED = 5;
function blank() { return { done: {}, words: {}, xp: 0, streak: { d: '', n: 0 }, tests: {} }; }
let S = blank();
function load() { try { const s = JSON.parse(localStorage.getItem(STORE)); if (s && s.done) S = Object.assign(blank(), s); } catch (e) {} }
function save() { try { localStorage.setItem(STORE, JSON.stringify(S)); } catch (e) {} }
function touchStreak() {
  const t = today();
  if (S.streak.d === t) return;
  S.streak.n = S.streak.d === addDays(t, -1) ? S.streak.n + 1 : 1;
  S.streak.d = t;
}
function streakNow() { const t = today(); return (S.streak.d === t || S.streak.d === addDays(t, -1)) ? S.streak.n : 0; }
function gainXP(n) { S.xp += n; updateXP(); }
function updateXP() { $('#xp-chip').textContent = S.xp ? S.xp + ' pts' : ''; }

/* ── course state ──────────────────────────────────────────────────── */
const lessonsDone = () => C.lessons.filter((L) => S.done[L.n] != null).length;
function nextLesson() { const L = C.lessons.find((L) => S.done[L.n] == null); return L ? L.n : null; }
function canOpen(n) { return n === 1 || S.done[n - 1] != null || S.done[n] != null; }
// Words known when reading lesson n (its own new words included); n = 0 means "everything finished so far".
function knownSet(n) {
  const k = new Set();
  for (const L of C.lessons) if (n ? L.n <= n : S.done[L.n] != null) L.new.forEach((id) => k.add(id));
  return k;
}
function unlockSet(n) {
  const u = new Set();
  for (const L of C.lessons) if (n ? L.n <= n : S.done[L.n] != null) (L.unlock || []).forEach((x) => u.add(x));
  return u;
}
function notesSet(n) {
  const g = new Set();
  for (const L of C.lessons) if (n ? L.n <= n : S.done[L.n] != null) (L.grammar || []).forEach((x) => g.add(x));
  return g;
}
function learnedIds() { return Object.keys(S.words); }
function dueIds() { const t = today(); return learnedIds().filter((id) => S.words[id].due <= t); }
function box(id) { return S.words[id] ? S.words[id].b : 0; }
function alias(id) { return (C.alias && C.alias[id]) || id; }
function vocab(id) { return C.vocab[alias(id)]; }
function shortGloss(id) { const v = vocab(id); return v ? v.gloss.replace(/\s*\(.*?\)\s*/g, ' ').split(';')[0].trim() : ''; }
function posKind(id) { const p = (vocab(id) || {}).pos || ''; return p.startsWith('verb') ? 'v' : p.startsWith('proper') ? 'p' : p.startsWith('noun') ? 'n' : 'x'; }

/* ── parsing, in plain words ───────────────────────────────────────── */
const STEM = { q: 'Qal', N: 'Niphal', p: 'Piel', P: 'Pual', h: 'Hiphil', H: 'Hophal', t: 'Hithpael', o: 'Polel', O: 'Polal', r: 'Hithpolel', m: 'Poel', M: 'Poal', k: 'Palel', K: 'Pulal', Q: 'Qal passive', l: 'Pilpel', L: 'Polpal', f: 'Hithpalpel', D: 'Nithpael', j: 'Pealal', i: 'Pilel', u: 'Hothpaal', c: 'Tiphil', v: 'Hishtaphel', w: 'Nithpalel', y: 'Nithpoel', z: 'Hithpoel' };
const CONJ = { p: 'qatal', q: 'weqatal', i: 'yiqtol', w: 'wayyiqtol', h: 'cohortative', j: 'jussive', v: 'imperative', r: 'participle', s: 'passive participle', a: 'infinitive absolute', c: 'infinitive' };
const CONJ_HINT = { p: 'a finished action', q: '“and” + qatal: what will or would happen', i: 'what will or may happen', w: 'storytelling: “and then…”', h: '“let me / let us”', j: '“let him / may he”', v: 'a command', r: 'ongoing, or “one who…”', s: '“one who is …ed”', a: 'the bare idea of the verb', c: '“to ___,” or the act itself' };
const GEN = { m: 'masculine', f: 'feminine', c: '', b: '' };
const NUM = { s: 'singular', p: 'plural', d: 'pair' };
const PTYPE = { a: 'emphasis', d: 'the', e: 'please', i: 'question marker', j: 'interjection', m: 'look!', n: 'not', o: 'object marker', r: 'who, which, that' };
function subj(p, g, n) {
  if (p === '1') return n === 's' ? 'I' : 'we';
  if (p === '2') return n === 's' ? (g === 'f' ? 'you (a woman)' : 'you') : 'you all';
  if (p === '3') return n === 's' ? (g === 'f' ? 'she' : 'he') : 'they';
  return '';
}
function sufWord(code, onVerb) {
  const p = code[2], g = code[3], n = code[4];
  const poss = { '1s': 'my', '1p': 'our', '2s': 'your', '2p': 'your (all)', '3sm': 'his', '3sf': 'her', '3p': 'their' };
  const obj = { '1s': 'me', '1p': 'us', '2s': 'you', '2p': 'you (all)', '3sm': 'him', '3sf': 'her', '3p': 'them' };
  const k = p === '3' && n === 's' ? '3s' + (g === 'f' ? 'f' : 'm') : p + (n === 's' ? 's' : 'p');
  return onVerb ? obj[k] : poss[k];
}
function describe(code) {
  const P = code[0];
  if (P === 'V') {
    const stem = STEM[code[1]] || '', ty = code[2];
    let who = '';
    if ('rs'.includes(ty)) who = [GEN[code[3]], NUM[code[4]], code[5] === 'c' ? 'construct' : ''].filter(Boolean).join(' ');
    else if (!'ac'.includes(ty)) who = subj(code[3], code[4], code[5]);
    return { pos: 'verb', text: ['Verb', stem, CONJ[ty]].filter(Boolean).join(' · ') + (who ? ' · ' + who : ''), hint: CONJ_HINT[ty] || '' };
  }
  if (P === 'N') {
    if (code[1] === 'p') return { pos: 'name', text: 'Proper name' };
    const bits = [GEN[code[2]], NUM[code[3]], code[4] === 'c' ? 'construct (“the ___ of”)' : ''].filter(Boolean);
    return { pos: 'noun', text: 'Noun' + (code[1] === 'g' ? ' (people)' : '') + (bits.length ? ' · ' + bits.join(' · ') : '') };
  }
  if (P === 'A') {
    const t = { a: 'Adjective', c: 'Number', g: 'Adjective (people)', o: 'Ordinal number' }[code[1]] || 'Adjective';
    const bits = [GEN[code[2]], NUM[code[3]], code[4] === 'c' ? 'construct' : ''].filter(Boolean);
    return { pos: 'adj', text: t + (bits.length ? ' · ' + bits.join(' · ') : '') };
  }
  if (P === 'P') return { pos: 'pron', text: 'Pronoun' + (code[1] === 'p' ? ' · ' + subj(code[2], code[3], code[4]) : '') };
  if (P === 'R') return { pos: 'prep', text: 'Preposition' };
  if (P === 'C') return { pos: 'conj', text: 'Conjunction' };
  if (P === 'D') return { pos: 'adv', text: 'Adverb' };
  if (P === 'T') return { pos: 'part', text: 'Particle' + (PTYPE[code[1]] ? ' · ' + PTYPE[code[1]] : '') };
  return { pos: '', text: '' };
}
const PREP = { b: 'in, with', l: 'to, for', k: 'like, as', m: 'from' };
function prefixLabel(code, letter, isWy) {
  if (code[0] === 'C') return isWy ? 'and (story verb)' : 'and';
  if (code.startsWith('Td')) return 'the';
  if (code.startsWith('Ti')) return 'question';
  if (code[0] === 'R') return (PREP[letter] || 'preposition') + (code[1] === 'd' ? ' + the' : '');
  return '';
}
function prefixKind(code) { return code[0] === 'C' ? 'c' : code.startsWith('Td') ? 'd' : code.startsWith('Rd') ? 'Rd' : code[0] === 'R' ? 'R' : 'x'; }
function allowed(kind, U, isWy) {
  if (kind === 'x') return true;
  if (kind === 'c') return isWy || U.has('conj');
  if (kind === 'd') return U.has('article');
  if (kind === 'R') return U.has('prep');
  if (kind === 'Rd') return U.has('prep') && U.has('article');
  return true;
}
const isWyCode = (w) => { const m = w.m[w.np] || ''; return m[0] === 'V' && m[2] === 'w'; };

/* ── showing a mapped word ─────────────────────────────────────────── */
// Returns {he, dels:[[s,e]...], show:[segment indexes]} or null when the word can't show yet.
function display(map, verse, U) {
  const words = map.w.map((i) => verse.he[i]);
  const w = words[0];
  if (words.length > 1) {   // a two-word name (Bethlehem)
    const keep = [];
    for (let j = w.np - 1; j >= 0; j--) { if (!allowed(prefixKind(w.m[j] || ''), U, false)) break; keep.unshift(j); }
    const first = keep.map((j) => w.s[j]).join('') + w.s.slice(w.np).join('');
    return { he: [first].concat(words.slice(1).map((x) => x.s.join(''))).join(' '), dels: [], show: null };
  }
  const suf = map.suf || [];
  if (suf.some((x) => x.t === 'p') && !U.has('suffix')) return null;
  const dels = [];
  const keep = [];
  for (const pd of map.pre || []) {
    if (!allowed(pd.t, U, !!map.wy)) break;
    keep.unshift(pd.j);
    if (pd.a) dels.push(pd.a);
  }
  if (map.the) dels.push(map.the);
  for (const x of suf) if (x.a) dels.push(x.a);
  const show = keep.concat([w.np], w.s.map((_, i) => i).filter((i) => i > w.np));
  return { he: show.map((i) => w.s[i]).join(''), dels, show };
}

/* ── one verse, English with Hebrew woven in ───────────────────────── */
function verseHTML(c, verse, K, U, opt = {}) {
  const ch = T.chapters[c - 1];
  let out = '';
  for (const [p, rs, re] of verse.r) {
    const text = ch.paragraphs[p];
    const mains = [], dels = [];
    verse.maps.forEach((m, mi) => {
      if (m.p !== p) return;
      const isBlank = opt.blank === mi;
      if (!isBlank && !K.has(m.id)) return;
      const d = display(m, verse, U);
      if (!d) return;
      mains.push({ s: m.s, e: m.e, mi, he: d.he, blank: isBlank, isNew: opt.newSet && opt.newSet.has(m.id) });
      d.dels.forEach(([s, e]) => dels.push({ s, e }));
    });
    const ops = [];
    const overlaps = (a, b) => a.s < b.e && b.s < a.e;
    mains.sort((a, b) => a.s - b.s).forEach((m) => { if (!ops.some((o) => overlaps(o, m))) ops.push(m); });
    dels.sort((a, b) => a.s - b.s).forEach((d) => { if (d.s >= rs && d.e <= re && !ops.some((o) => overlaps(o, d))) ops.push(Object.assign({ del: true }, d)); });
    ops.sort((a, b) => a.s - b.s);
    let pos = rs, capNext = false;
    const emitText = (t) => {
      if (!t) return;
      if (capNext) {
        const m = t.match(/^(\s*)([a-z])/);
        if (m) t = m[1] + m[2].toUpperCase() + t.slice(m[0].length);
        if (/\S/.test(t)) capNext = false;
      }
      out += esc(t);
    };
    for (const o of ops) {
      emitText(text.slice(pos, o.s));
      if (o.del) {
        const before = text.slice(rs, o.s);
        if (/^[A-Z]/.test(text.slice(o.s)) && (/^\s*$/.test(before) || /[.!?:;“”"‘’]\s*$/.test(before))) capNext = true;
      } else if (o.blank) {
        out += '<span class="blank">?</span>';
        capNext = false;
      } else {
        out += '<span class="hw' + (o.isNew ? ' new' : '') + '" lang="he" dir="rtl" tabindex="0" role="button" data-c="' + c + '" data-v="' + verse.v + '" data-m="' + o.mi + '">' + esc(o.he) + '</span>';
        capNext = false;
      }
      pos = o.e;
    }
    emitText(text.slice(pos, re));
    out += ' ';
  }
  return out.trim();
}
function hebrewVerseHTML(c, verse, K) {
  let h = '';
  verse.he.forEach((w, i) => {
    const known = K.has(alias(w.id));
    h += '<span class="hx' + (known ? ' known' : '') + '" data-c="' + c + '" data-v="' + verse.v + '" data-w="' + i + '">' + esc(w.s.join('')) + '</span>';
    h += w.maq ? '־' : (i < verse.he.length - 1 ? ' ' : '');
  });
  return h + '׃';
}
function passageHTML(c, from, to, K, U, newSet) {
  let h = '<div class="passage">';
  for (let v = from; v <= to; v++) {
    const verse = VERSES[c + ':' + v];
    if (!verse) continue;
    h += '<div class="verse" id="v-' + c + '-' + v + '"><button class="vn" data-c="' + c + '" data-v="' + v + '" aria-label="Show verse ' + v + ' in Hebrew">' + v + '</button>' +
      verseHTML(c, verse, K, U, { newSet }) + '<div class="hverse" lang="he" dir="rtl"></div></div>';
  }
  return h + '</div>';
}

/* ── speech (the phone's own Hebrew voice, if it has one) ──────────── */
let heVoice = null;
function findVoice() {
  if (!('speechSynthesis' in window)) return;
  const vs = speechSynthesis.getVoices();
  heVoice = vs.find((v) => /^he|^iw/i.test(v.lang)) || null;
}
if ('speechSynthesis' in window) { findVoice(); speechSynthesis.onvoiceschanged = findVoice; }
function speak(text) {
  if (!heVoice) return;
  try {
    speechSynthesis.cancel();
    const u = new SpeechSynthesisUtterance(text);
    u.voice = heVoice; u.lang = heVoice.lang; u.rate = 0.75;
    speechSynthesis.speak(u);
  } catch (e) {}
}
// What to say aloud for a word: the divine name is read as Adonai.
function sayable(w, segs) {
  if (alias(w.id) === '3068') return segs.filter((i) => i < w.np).map((i) => w.s[i]).join('') + 'אֲדֹנָי';
  return segs.map((i) => w.s[i]).join('');
}
const SPEAK_SVG = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M11 5 6 9H3v6h3l5 4z"/><path d="M15.5 8.5a5 5 0 0 1 0 7M18.5 5.5a9 9 0 0 1 0 13"/></svg>';
function speakBtn(text) { return heVoice ? '<button class="speak" data-say="' + esc(text) + '">' + SPEAK_SVG + 'Hear it</button>' : ''; }

/* ── the word pop-up ───────────────────────────────────────────────── */
let popAnchor = null;
function openPop(html, title, anchor) {
  $('#pop-title').textContent = title;
  $('#pop-body').innerHTML = html;
  const pop = $('#pop');
  pop.classList.add('open');
  $$('.hw.sel, .hx.sel').forEach((x) => x.classList.remove('sel'));
  popAnchor = anchor || null;
  if (anchor) anchor.classList.add('sel');
  placePop();
}
function placePop() {
  const pop = $('#pop');
  if (!pop.classList.contains('open')) return;
  const W = window.innerWidth, H = window.innerHeight;
  const pw = Math.min(380, W - 24);
  pop.style.width = pw + 'px';
  if (!popAnchor || W < 600) {   // phones: a sheet above the footer
    pop.style.left = ((W - pw) / 2) + 'px';
    pop.style.top = '';
    pop.style.bottom = 'calc(var(--footer-h) + env(safe-area-inset-bottom) + 10px)';
    return;
  }
  const r = popAnchor.getBoundingClientRect();
  const ph = pop.offsetHeight;
  let left = Math.min(Math.max(12, r.left + r.width / 2 - pw / 2), W - pw - 12);
  let top = r.bottom + 10;
  if (top + ph > H - 80) top = Math.max(64, r.top - ph - 10);
  pop.style.left = left + 'px'; pop.style.top = top + 'px'; pop.style.bottom = '';
}
function closePop() { $('#pop').classList.remove('open'); $$('.hw.sel, .hx.sel').forEach((x) => x.classList.remove('sel')); popAnchor = null; }

function wordInfoHTML(c, verse, wi, map, K) {
  const w = verse.he[wi];
  const id = alias(w.id);
  const v = C.vocab[id];
  let segIdx;
  if (map) { const d = display(map, verse, unlockSet(currentLessonCtx())); segIdx = d ? d.show : null; }
  if (!segIdx) segIdx = w.s.map((_, i) => i);
  const word = segIdx.map((i) => w.s[i]).join('');
  const isWy = isWyCode(w);
  let h = '<div class="pop-word"><span class="big" lang="he">' + esc(word) + '</span>' + speakBtn(sayable(w, segIdx)) + '</div>';
  if (segIdx.length > 1) {
    h += '<div class="parts">';
    for (const i of segIdx) {
      const code = w.m[i] || '';
      let lab;
      if (i < w.np) lab = prefixLabel(code, w.pre[i], isWy);
      else if (i === w.np) lab = v ? shortGloss(id) : 'word';
      else lab = code[1] === 'p' ? sufWord(code, /^[VR]/.test(w.m[w.np] || '')) : code[1] === 'd' ? 'toward' : '';
      h += '<span class="part' + (i === w.np ? ' stem' : '') + '"><span class="he" lang="he">' + esc(w.s[i]) + '</span><small>' + esc(lab || '') + '</small></span>';
    }
    h += '</div>';
  }
  if (v) h += '<div class="lex"><span class="he" lang="he">' + esc(v.he) + '</span> <em>' + esc(v.tr) + '</em> · ' + esc(v.gloss) + '</div>';
  else h += '<div class="lex muted">Not one of this course\'s words yet.</div>';
  const d = describe(w.m[w.np] || '');
  if (d.text) h += '<div class="parse">' + esc(d.text) + (d.hint ? ' (' + esc(d.hint) + ')' : '') + '</div>';
  if (map) h += '<div class="pop-en">In the WEB: <strong>“' + esc(T.chapters[c - 1].paragraphs[map.p].slice(map.s, map.e)) + '”</strong></div>';
  if (v) {
    const b = box(id);
    if (S.words[id]) h += '<div class="pop-en muted">Your review level: <span class="dots">' + [1, 2, 3, 4, 5].map((k) => '<i' + (b >= k ? ' class="on"' : '') + '></i>').join('') + '</span>' + (b >= MASTERED ? ' · mastered' : '') + '</div>';
    if (v.note) h += '<div class="pop-note">' + heTags(v.note) + '</div>';
  }
  return h;
}
function lexInfoHTML(id) {
  const v = C.vocab[id];
  let h = '<div class="pop-word"><span class="big" lang="he">' + esc(v.he) + '</span>' + speakBtn(id === '3068' ? 'אֲדֹנָי' : v.he) + '</div>';
  h += '<div class="lex"><em>' + esc(v.tr) + '</em> · ' + esc(v.gloss) + '</div>';
  h += '<div class="parse">' + esc(v.pos) + ' · ' + v.n + ' times in Ruth · about ' + v.f.toLocaleString() + ' times in the Hebrew Bible</div>';
  if (S.words[id]) { const b = box(id); h += '<div class="pop-en muted">Your review level: <span class="dots">' + [1, 2, 3, 4, 5].map((k) => '<i' + (b >= k ? ' class="on"' : '') + '></i>').join('') + '</span>' + (b >= MASTERED ? ' · mastered' : '') + '</div>'; }
  if (v.note) h += '<div class="pop-note">' + heTags(v.note) + '</div>';
  return h;
}

/* ── views ─────────────────────────────────────────────────────────── */
let V = { name: 'home' };   // the view now showing
function currentLessonCtx() { return V.name === 'lesson' ? V.n : 0; }
function show(view) {
  closePop();
  if (syncWaiting && view.name !== 'quiz') { syncWaiting = false; load(); }   // progress synced in during a quiz
  V = view;
  render();
  $('#main').scrollTop = 0;
  document.body.classList.remove('nav-open');
  if (window.innerWidth < 860) document.body.classList.add('nav-closed');
}
function footer(prev, center, next) {
  const bp = $('#btn-prev'), bn = $('#btn-next');
  bp.hidden = !prev; bn.hidden = !next;
  if (prev) { bp.innerHTML = '&#8592; ' + esc(prev.label); bp.onclick = prev.go; bp.disabled = !!prev.disabled; }
  if (next) { bn.innerHTML = esc(next.label) + ' &#8594;'; bn.onclick = next.go; bn.disabled = !!next.disabled; }
  $('#nav-center').innerHTML = center || '';
}
function render() {
  const view = $('#view');
  view.classList.remove('fadein'); void view.offsetWidth; view.classList.add('fadein');
  ({ home: renderHome, lesson: renderLesson, quiz: renderQuiz, results: renderResults, read: renderRead, words: renderWords, letters: renderLetters })[V.name]();
  renderSidebar();
  const due = dueIds().length;
  $('#review-btn').textContent = due ? 'Review ' + due : 'Review';
  updateXP();
}

function renderHome() {
  const done = lessonsDone(), total = C.lessons.length, n = nextLesson();
  const learned = learnedIds().length, mastered = learnedIds().filter((id) => box(id) >= MASTERED).length;
  const due = dueIds().length;
  let h = '<div class="kicker">The Book of Ruth · Biblical Hebrew</div><h1 class="title">Ruth in Hebrew</h1><span class="ornament"></span>';
  if (!done) h += '<p class="lede">Read Ruth in the World English Bible with its Hebrew woven in. Each lesson teaches a few words and a little grammar. Once you know a word, it stays in Hebrew, so each chapter carries more Hebrew than the last.</p>';
  h += '<div class="stats">' +
    '<div class="stat"><b>' + S.xp + '</b><span>Points</span></div>' +
    '<div class="stat"><b>' + streakNow() + '</b><span>Day streak</span></div>' +
    '<div class="stat"><b>' + learned + '</b><span>Words</span></div>' +
    '<div class="stat"><b>' + mastered + '</b><span>Mastered</span></div></div>';
  h += '<div class="bar"><i style="width:' + Math.round(100 * done / total) + '%"></i></div><div class="bar-label">' + done + ' of ' + total + ' lessons · ' + learned + ' of ' + Object.keys(C.vocab).length + ' words</div>';
  h += '<div class="btn-row">';
  if (n) { const L = C.lessons[n - 1]; h += '<button class="btn primary block" data-go="lesson" data-n="' + n + '">' + (done ? 'Continue: ' : 'Start: ') + 'Lesson ' + n + ' · ' + esc(L.title) + '</button>'; }
  else h += '<button class="btn primary block" data-go="read" data-c="1">Read Ruth with everything you know</button>';
  if (learned) h += '<button class="btn block" data-go="review"' + (due ? '' : ' disabled') + '>' + (due ? 'Daily review · ' + due + ' word' + (due > 1 ? 's' : '') + ' due' : 'Daily review · nothing due today') + '</button>';
  h += '</div>';
  h += '<div class="sec">Chapter tests</div><ul class="tests">';
  for (let c = 1; c <= 4; c++) {
    const Ls = C.lessons.filter((L) => L.c === c), ready = Ls.every((L) => S.done[L.n] != null);
    const best = S.tests[c];
    h += '<li><span class="tname">Ruth ' + c + '<small>' + (ready ? (best != null ? 'Best score ' + best + '%' : '15 questions on this chapter') : 'Opens after lesson ' + Ls[Ls.length - 1].n) + '</small></span>' +
      (best >= 80 ? '<span class="badge">Passed</span>' : '') +
      '<button class="btn" data-go="test" data-c="' + c + '"' + (ready ? '' : ' disabled') + '>' + (best != null ? 'Retake' : 'Take test') + '</button></li>';
  }
  h += '</ul>';
  $('#view').innerHTML = h;
  footer(null, '<strong>' + done + ' of ' + total + ' lessons</strong>' + (streakNow() ? streakNow() + '-day streak' : 'Biblical Hebrew'),
    n ? { label: 'Lesson ' + n, go: () => show({ name: 'lesson', n, step: 0 }) } : { label: 'Read Ruth', go: () => show({ name: 'read', c: 1 }) });
}

function lessonHead(L, step) {
  return '<div class="kicker"><span>Lesson ' + L.n + ' · Ruth ' + L.c + ':' + L.from + '–' + L.to + '</span></div>' +
    '<div class="steps">' + [0, 1, 2].map((i) => '<span' + (i <= step ? ' class="on"' : '') + '></span>').join('') + '</div>';
}
function renderLesson() {
  const L = C.lessons[V.n - 1];
  const K = knownSet(L.n), U = unlockSet(L.n), newSet = new Set(L.new);
  let h = lessonHead(L, V.step);
  if (V.step === 0) {
    h += '<h1 class="title">' + esc(L.title) + '</h1><span class="ornament"></span>';
    if (L.new.length) {
      h += '<div class="sec">New words</div><div class="cards">' + L.new.map((id) => {
        const v = C.vocab[id];
        return '<button class="wcard" data-lex="' + id + '"><span class="he" lang="he">' + esc(v.he) + '</span><span class="tr">' + esc(v.tr) + '</span><span class="gl">' + esc(v.gloss) + '</span><span class="ct">' + v.n + '× in Ruth</span></button>';
      }).join('') + '</div>';
    } else h += '<p class="lede">No new words here. This passage is all review: every Hebrew word in it is one you already know.</p>';
    if (L.grammar.length) h += '<div class="sec">Grammar</div>' + L.grammar.map((g) => gnoteHTML(g)).join('');
    $('#view').innerHTML = h;
    footer({ label: 'Home', go: () => show({ name: 'home' }) }, '<strong>' + esc(L.title) + '</strong>Words', { label: 'Read', go: () => show({ name: 'lesson', n: L.n, step: 1 }) });
  } else {
    h += '<h1 class="title">' + esc(L.title) + '</h1><span class="ornament"></span>';
    h += '<p class="read-tip">Hebrew words you know stand in for the English. New ones are underlined in red. Tap a Hebrew word to see it; tap a verse number to see the whole verse in Hebrew.</p>';
    h += passageHTML(L.c, L.from, L.to, K, U, newSet);
    $('#view').innerHTML = h;
    footer({ label: 'Words', go: () => show({ name: 'lesson', n: L.n, step: 0 }) }, '<strong>' + esc(L.title) + '</strong>Read', { label: 'Practice', go: () => startQuiz('lesson', L.n) });
  }
}
function gnoteHTML(key) {
  const g = C.grammar[key];
  return '<div class="gnote"><h3>' + heTags(g.title) + '</h3>' + g.body.map((p) => '<p>' + heTags(p) + '</p>').join('') + '</div>';
}

function renderRead() {
  const c = V.c;
  const K = knownSet(0), U = unlockSet(0);
  const nv = T.chapters[c - 1].verses.length;
  let h = '<div class="kicker">Read · at your level</div><h1 class="title">Ruth ' + c + '</h1><span class="ornament"></span>';
  h += '<p class="read-tip">' + (K.size ? 'All ' + K.size + ' words you have learned are in Hebrew.' : 'Finish a lesson and its words will show up here in Hebrew.') + ' Tap a verse number to see the whole verse in Hebrew.</p>';
  h += passageHTML(c, 1, nv, K, U, null);
  $('#view').innerHTML = h;
  footer(c > 1 ? { label: 'Ruth ' + (c - 1), go: () => show({ name: 'read', c: c - 1 }) } : { label: 'Home', go: () => show({ name: 'home' }) },
    '<strong>Ruth ' + c + '</strong>The WEB with your Hebrew',
    c < 4 ? { label: 'Ruth ' + (c + 1), go: () => show({ name: 'read', c: c + 1 }) } : null);
}

function renderWords() {
  const f = V.filter || 'all';
  const ids = learnedIds().filter((id) => f === 'all' || (f === 'mastered' ? box(id) >= MASTERED : box(id) < MASTERED))
    .sort((a, b) => (LESSON_OF[a] - LESSON_OF[b]) || (C.vocab[b].f - C.vocab[a].f));
  let h = '<div class="kicker">Reference</div><h1 class="title">My words</h1><span class="ornament"></span>';
  h += '<div class="filter" role="group">' + [['all', 'All'], ['learning', 'Learning'], ['mastered', 'Mastered']].map(([k, l]) => '<button data-filter="' + k + '" aria-pressed="' + (f === k) + '">' + l + '</button>').join('') + '</div>';
  if (!learnedIds().length) h += '<p class="lede">Words you learn in the lessons collect here, with how well you know each one.</p>';
  h += '<div class="cards">' + ids.map((id) => {
    const v = C.vocab[id], b = box(id);
    return '<button class="wcard" data-lex="' + id + '"><span class="he" lang="he">' + esc(v.he) + '</span><span class="tr">' + esc(v.tr) + '</span><span class="gl">' + esc(v.gloss) + '</span><span class="ct"><span class="dots">' + [1, 2, 3, 4, 5].map((k) => '<i' + (b >= k ? ' class="on"' : '') + '></i>').join('') + '</span> · lesson ' + LESSON_OF[id] + '</span></button>';
  }).join('') + '</div>';
  $('#view').innerHTML = h;
  footer({ label: 'Home', go: () => show({ name: 'home' }) }, '<strong>' + learnedIds().length + ' words</strong>' + learnedIds().filter((id) => box(id) >= MASTERED).length + ' mastered', null);
}

const LETTERS = [
  ['א', '', 'Alef', 'silent; carries a vowel'], ['בּ ב', '', 'Bet', 'b; without the dot, v'], ['ג', '', 'Gimel', 'g'], ['ד', '', 'Dalet', 'd'],
  ['ה', '', 'He', 'h'], ['ו', '', 'Vav', 'v (also a vowel letter: וֹ o, וּ u)'], ['ז', '', 'Zayin', 'z'], ['ח', '', 'Chet', 'ch, as in Bach'],
  ['ט', '', 'Tet', 't'], ['י', '', 'Yod', 'y'], ['כּ כ', 'ך', 'Kaf', 'k; without the dot, kh'], ['ל', '', 'Lamed', 'l'],
  ['מ', 'ם', 'Mem', 'm'], ['נ', 'ן', 'Nun', 'n'], ['ס', '', 'Samekh', 's'], ['ע', '', 'Ayin', 'silent today; once a throat sound'],
  ['פּ פ', 'ף', 'Pe', 'p; without the dot, f'], ['צ', 'ץ', 'Tsade', 'ts'], ['ק', '', 'Qof', 'q, a k sound'], ['ר', '', 'Resh', 'r'],
  ['שׁ שׂ', '', 'Shin, Sin', 'sh with the dot on the right; s with it on the left'], ['ת', '', 'Tav', 't'],
];
const VOWELS = [
  ['בַ', 'patach', 'a, as in father'], ['בָ', 'qamets', 'a, as in father (in a few words, o)'], ['בֶ', 'segol', 'e, as in bed'],
  ['בֵ', 'tsere', 'e, as in they'], ['בִ', 'chireq', 'i, as in machine'], ['בֹ', 'cholem', 'o, as in go'], ['בוֹ', 'cholem with vav', 'o'],
  ['בֻ', 'qibbuts', 'u, as in rule'], ['בוּ', 'shureq', 'u'], ['בְ', 'shewa', 'silent, or a quick e'],
  ['חֲ', 'chateph patach', 'a quick a'], ['אֱ', 'chateph segol', 'a quick e'], ['עֳ', 'chateph qamets', 'a quick o'],
];
function renderLetters() {
  let h = '<div class="kicker">Reference</div><h1 class="title">Letters and vowels</h1><span class="ornament"></span>';
  h += '<p class="lede">Twenty-two letters, all consonants, read right to left. Five take a different shape at the end of a word. The vowels are marks around the letters.' + (heVoice ? ' Tap a vowel to hear it.' : '') + '</p>';
  h += '<table class="ltable"><thead><tr><th>Letter</th><th>End</th><th>Name</th><th>Sound</th></tr></thead><tbody>' +
    LETTERS.map(([l, f, n, s]) => '<tr><td class="he" lang="he">' + l + '</td><td class="he" lang="he">' + f + '</td><td>' + n + '</td><td>' + s + '</td></tr>').join('') + '</tbody></table>';
  h += '<div class="sec">Vowels, shown on ב</div><table class="ltable"><thead><tr><th>Mark</th><th>Name</th><th>Sound</th></tr></thead><tbody>' +
    VOWELS.map(([l, n, s]) => '<tr class="tap" data-say="' + l + '"><td class="he" lang="he">' + l + '</td><td>' + n + '</td><td>' + s + '</td></tr>').join('') + '</tbody></table>';
  h += '<div class="sec">The dot inside a letter</div><p class="lede">A dot inside a letter (dagesh) either doubles it or, in <span class="he" lang="he">ב כ פ</span>, makes it hard: <span class="he" lang="he">בּ</span> b, <span class="he" lang="he">ב</span> v. Pronunciation here follows modern Israeli Hebrew, which is how most teachers read the Bible aloud today.</p>';
  $('#view').innerHTML = h;
  footer({ label: 'Home', go: () => show({ name: 'home' }) }, '<strong>Letters and vowels</strong>Reference', null);
}

/* ── sidebar ───────────────────────────────────────────────────────── */
function renderSidebar() {
  const n = nextLesson();
  let h = '<button class="side-row' + (V.name === 'home' ? ' active' : '') + '" data-go="home"><span class="t">Home</span></button>';
  for (let c = 1; c <= 4; c++) {
    h += '<div class="side-label">Ruth ' + c + '</div>';
    for (const L of C.lessons.filter((L) => L.c === c)) {
      const cls = (S.done[L.n] != null ? ' done' : L.n === n ? ' next' : '') + (V.name === 'lesson' && V.n === L.n ? ' active' : '');
      h += '<button class="side-row' + cls + '" data-go="lesson" data-n="' + L.n + '"' + (canOpen(L.n) ? '' : ' disabled') + '><span class="num">' + (S.done[L.n] != null ? '✓' : L.n) + '</span><span class="t">' + esc(L.title) + '</span><span class="ref">' + L.c + ':' + L.from + '–' + L.to + '</span></button>';
    }
  }
  h += '<div class="side-label">Practice</div>';
  const due = dueIds().length;
  h += '<button class="side-row" data-go="review"' + (due ? '' : ' disabled') + '><span class="t">Daily review</span><span class="ref">' + (due ? due + ' due' : 'none due') + '</span></button>';
  for (let c = 1; c <= 4; c++) {
    const ready = C.lessons.filter((L) => L.c === c).every((L) => S.done[L.n] != null);
    h += '<button class="side-row" data-go="test" data-c="' + c + '"' + (ready ? '' : ' disabled') + '><span class="t">Chapter ' + c + ' test</span><span class="ref">' + (S.tests[c] != null ? S.tests[c] + '%' : '') + '</span></button>';
  }
  h += '<div class="side-label">Read</div>';
  for (let c = 1; c <= 4; c++) h += '<button class="side-row' + (V.name === 'read' && V.c === c ? ' active' : '') + '" data-go="read" data-c="' + c + '"><span class="t">Ruth ' + c + '</span></button>';
  h += '<div class="side-label">Reference</div>';
  h += '<button class="side-row' + (V.name === 'words' ? ' active' : '') + '" data-go="words"><span class="t">My words</span><span class="ref">' + learnedIds().length + '</span></button>';
  h += '<button class="side-row' + (V.name === 'letters' ? ' active' : '') + '" data-go="letters"><span class="t">Letters and vowels</span></button>';
  h += '<div class="side-label">The Covenant</div><a class="side-row" href="../"><span class="t">Back to the Covenant reader</span><span class="ref">&#8594;</span></a>';
  h += '<button class="side-row" type="button" data-sync-open><span class="t">Sync across devices</span><span class="ref"><span class="cv-out">Sign in</span><span class="cv-in">On</span></span></button>';
  $('#sidebar-inner').innerHTML = h;
}

/* ── questions ─────────────────────────────────────────────────────── */
// Every place a word shows in Ruth, readable at a given level.
function occurrences(id, lessonN) {
  const out = [];
  const K = knownSet(lessonN), U = unlockSet(lessonN);
  for (const ch of T.chapters) for (const verse of ch.verses) verse.maps.forEach((m, mi) => {
    if (m.id !== id) return;
    const d = display(m, verse, U);
    if (d) out.push({ c: ch.c, verse, mi, he: d.he, K, U });
  });
  return out;
}
function glossOptions(id, pool) {
  const kind = posKind(id);
  const others = pool.filter((x) => x !== id && shortGloss(x) !== shortGloss(id));
  const same = shuffle(others.filter((x) => posKind(x) === kind)), rest = shuffle(others.filter((x) => posKind(x) !== kind));
  const chosen = uniq(same.concat(rest).map(shortGloss)).filter((g) => g !== shortGloss(id)).slice(0, 3);
  return shuffle([{ label: shortGloss(id), ok: true }].concat(chosen.map((g) => ({ label: g }))));
}
function heOptions(id, pool) {
  const kind = posKind(id);
  const others = pool.filter((x) => x !== id && C.vocab[x].he !== C.vocab[id].he);
  const order = shuffle(others.filter((x) => posKind(x) === kind)).concat(shuffle(others.filter((x) => posKind(x) !== kind)));
  return shuffle([{ label: C.vocab[id].he, ok: true, he: true }].concat(order.slice(0, 3).map((x) => ({ label: C.vocab[x].he, he: true }))));
}
function qMeaning(id, pool) {
  const v = C.vocab[id];
  return { id, prompt: 'What does this word mean?', big: v.he, say: id === '3068' ? 'אֲדֹנָי' : v.he, opts: glossOptions(id, pool), explain: v.he + ' (' + v.tr + ') means “' + v.gloss + '.”' };
}
function qReverse(id, pool) {
  const v = C.vocab[id];
  return { id, prompt: 'Which Hebrew word means…', bigEn: shortGloss(id), opts: heOptions(id, pool), explain: '“' + shortGloss(id) + '” is ' + v.he + ' (' + v.tr + ').' };
}
function qBlank(id, occ, pool, n) {
  const o = occ;
  const verse = o.verse;
  const html = verseHTML(o.c, verse, o.K, o.U, { blank: o.mi });
  // wrong answers: other Hebrew forms from Ruth, same kind of word where possible
  const forms = [];
  const kind = posKind(id);
  for (const x of shuffle(pool)) {
    if (x === id) continue;
    const oc = occurrences(x, n || 0);
    const f = oc.length ? oc[Math.floor(Math.random() * oc.length)].he : C.vocab[x].he;
    if (f !== o.he && !forms.some((y) => y.f === f)) forms.push({ f, k: posKind(x) === kind });
    if (forms.length > 12) break;
  }
  forms.sort((a, b) => b.k - a.k);
  const opts = shuffle([{ label: o.he, ok: true, he: true }].concat(forms.slice(0, 3).map((y) => ({ label: y.f, he: true }))));
  const en = T.chapters[o.c - 1].paragraphs[verse.maps[o.mi].p].slice(verse.maps[o.mi].s, verse.maps[o.mi].e);
  return { id, prompt: 'Fill in the blank', ref: 'Ruth ' + o.c + ':' + verse.v, verseHTML: html, opts, explain: 'The WEB has “' + en + '” here: ' + o.he + '.' };
}
const PRON_SET = ['he', 'she', 'they', 'I', 'we', 'you'];
const POSS_SET = ['his', 'her', 'my', 'your', 'their', 'our'];
function grammarQuestions(c, from, to, K, U, G, maxQ) {
  const qs = [];
  for (let v = from; v <= to; v++) {
    const verse = VERSES[c + ':' + v];
    verse.maps.forEach((m) => {
      if (!K.has(m.id) || m.w.length > 1) return;
      const d = display(m, verse, U);
      if (!d) return;
      const w = verse.he[m.w[0]];
      const code = w.m[w.np] || '';
      // who does it?
      if (code[0] === 'V' && (('wijh'.includes(code[2]) && G.has('yiqtol')) || ('pq'.includes(code[2]) && G.has('qatal')))) {
        const s = subj(code[3], code[4], code[5]).replace(' (a woman)', '').replace('you all', 'you');
        if (PRON_SET.includes(s)) qs.push({ id: m.id, prompt: 'Who does the action?', big: d.he, opts: shuffle([{ label: s, ok: true }].concat(pick(PRON_SET.filter((x) => x !== s), 3).map((x) => ({ label: x })))), explain: d.he + ' is ' + describe(code).text + '.' });
      }
      // one or more?
      if (code[0] === 'N' && code[1] === 'c' && 'sp'.includes(code[3]) && G.has('plural')) {
        const ok = code[3] === 's' ? 'One' : 'More than one';
        qs.push({ id: m.id, prompt: 'One, or more than one?', big: d.he, opts: [{ label: 'One', ok: ok === 'One' }, { label: 'More than one', ok: ok !== 'One' }], explain: d.he + ' is ' + (code[3] === 's' ? 'singular' : 'plural') + '.', two: true });
      }
      // the ending
      const sp = w.s.map((_, i) => i).filter((i) => i > w.np && (w.m[i] || '')[1] === 'p');
      if (sp.length && U.has('suffix') && d.show && d.show.includes(sp[0])) {
        const onVerb = /^[VR]/.test(code);
        const word = sufWord(w.m[sp[0]], onVerb);
        const set = onVerb ? ['him', 'her', 'me', 'you', 'them', 'us'] : POSS_SET;
        const base = word.replace(' (all)', '');
        if (set.includes(base)) qs.push({ id: m.id, prompt: 'What does the ending ' + w.s[sp[0]] + ' add?', big: d.he, opts: shuffle([{ label: base, ok: true }].concat(pick(set.filter((x) => x !== base), 3).map((x) => ({ label: x })))), explain: 'The ending ' + w.s[sp[0]] + ' means “' + word + '.”' });
      }
      // the front
      if (d.show && d.show[0] < w.np && !(code[0] === 'V' && code[2] === 'w')) {
        const j = d.show[0], pc = w.m[j] || '', k = prefixKind(pc);
        const right = k === 'c' ? 'and' : k === 'd' ? 'the' : k === 'R' || k === 'Rd' ? ({ b: 'in', l: 'to', k: 'like', m: 'from' })[w.pre[j]] : null;
        if (right) qs.push({ id: m.id, prompt: 'What does ' + w.s[j] + ' at the front mean?', big: d.he, opts: shuffle([{ label: right, ok: true }].concat(pick(['and', 'the', 'in', 'to', 'like', 'from'].filter((x) => x !== right), 3).map((x) => ({ label: x })))), explain: w.s[j] + ' means “' + right + (k === 'Rd' ? ' the' : '') + '.”' });
      }
    });
  }
  // keep variety: no more than two of one prompt kind
  const byKind = {};
  return shuffle(qs).filter((q) => { const k = q.prompt.slice(0, 8); byKind[k] = (byKind[k] || 0) + 1; return byKind[k] <= 2; }).slice(0, maxQ);
}

/* ── quiz runner ───────────────────────────────────────────────────── */
let Q = null;
function startQuiz(kind, arg) {
  let qs = [];
  if (kind === 'lesson') {
    const L = C.lessons[arg - 1];
    const K = knownSet(L.n), U = unlockSet(L.n);
    const pool = Array.from(K).filter((x) => C.vocab[x]);
    const poolAll = pool.length >= 8 ? pool : Object.keys(C.vocab);
    // every new word once (a meaning or a fill-in), then the other kind as room allows, plus a few grammar questions
    const G = notesSet(L.n);
    const gram = grammarQuestions(L.c, L.from, L.to, K, U, G, 3);
    const first = [], second = [];
    L.new.forEach((id, i) => {
      const occ = occurrences(id, L.n).filter((o) => o.c === L.c && o.verse.v >= L.from && o.verse.v <= L.to);
      const blankQ = () => occ.length ? qBlank(id, occ[Math.floor(Math.random() * occ.length)], poolAll, L.n) : qReverse(id, poolAll);
      if (i % 2) { first.push(blankQ()); second.push(qMeaning(id, poolAll)); } else { first.push(qMeaning(id, poolAll)); second.push(blankQ()); }
    });
    qs = shuffle(first.concat(shuffle(second).slice(0, Math.max(0, 16 - first.length - gram.length))).concat(gram));
    if (!L.new.length) {   // an all-review lesson: practice the words in it
      const ids = uniq([].concat(...Array.from({ length: L.to - L.from + 1 }, (_, i) => VERSES[L.c + ':' + (L.from + i)].maps.map((m) => m.id)))).filter((x) => K.has(x));
      qs = pick(ids, 8).map((id) => { const occ = occurrences(id, L.n).filter((o) => o.c === L.c && o.verse.v >= L.from && o.verse.v <= L.to); return occ.length ? qBlank(id, occ[0], poolAll, L.n) : qMeaning(id, poolAll); })
        .concat(grammarQuestions(L.c, L.from, L.to, K, U, G, 4));
    }
    Q = { kind, n: L.n, title: 'Lesson ' + L.n + ' practice', qs: qs.slice(0, 16) };
  } else if (kind === 'review') {
    const due = shuffle(dueIds()).slice(0, 20);
    const pool = learnedIds();
    const poolAll = pool.length >= 8 ? pool : Object.keys(C.vocab);
    qs = due.map((id) => {
      const r = Math.random(), occ = occurrences(id, 0);
      if (r < 0.45 && occ.length) return qBlank(id, occ[Math.floor(Math.random() * occ.length)], poolAll, 0);
      return r < 0.75 ? qMeaning(id, poolAll) : qReverse(id, poolAll);
    });
    Q = { kind, title: 'Daily review', qs };
  } else if (kind === 'test') {
    const c = arg;
    const Ls = C.lessons.filter((L) => L.c === c);
    const ids = uniq([].concat(...Ls.map((L) => L.new)));
    const K = knownSet(0), U = unlockSet(0);
    const pool = Array.from(K);
    const chosen = pick(ids, 12);
    qs = chosen.map((id, i) => {
      const occ = occurrences(id, 0).filter((o) => o.c === c);
      if (i % 3 === 0 && occ.length) return qBlank(id, occ[Math.floor(Math.random() * occ.length)], pool, 0);
      return i % 3 === 1 ? qReverse(id, pool) : qMeaning(id, pool);
    });
    const last = Ls[Ls.length - 1];
    qs = shuffle(qs.concat(grammarQuestions(c, 1, T.chapters[c - 1].verses.length, K, U, notesSet(0), 3)));
    Q = { kind, c, title: 'Ruth ' + c + ' test', qs: qs.slice(0, 15), last: last.n };
  }
  Q.i = 0; Q.right = 0; Q.answered = false; Q.missed = []; Q.xp = 0; Q.seen = {}; Q.lessonGrades = {};
  show({ name: 'quiz' });
}
function renderQuiz() {
  const q = Q.qs[Q.i];
  const total = Q.qs.length;
  let h = '<div class="kicker"><span>' + esc(Q.title) + '</span><span>' + Q.right + ' right</span></div>';
  h += '<div class="qtop"><div class="bar"><i style="width:' + Math.round(100 * Q.i / total) + '%"></i></div><span>' + (Q.i + 1) + ' / ' + total + '</span></div>';
  h += '<div class="qcard"><div class="qprompt">' + esc(q.prompt) + '</div>';
  if (q.big) h += '<div class="qbig" lang="he">' + esc(q.big) + '</div>';
  if (q.bigEn) h += '<div class="qbig-en">“' + esc(q.bigEn) + '”</div>';
  if (q.verseHTML) h += '<div class="qref">' + esc(q.ref) + '</div><div class="qverse">' + q.verseHTML + '</div>';
  if (q.say && heVoice) h += '<div style="text-align:center;margin-bottom:10px">' + speakBtn(q.say) + '</div>';
  h += '<div class="opts' + (q.two || q.opts.length === 2 ? ' two' : '') + '">' + q.opts.map((o, i) => '<button class="opt' + (o.he ? ' he' : '') + '"' + (o.he ? ' lang="he"' : '') + ' data-opt="' + i + '">' + esc(o.label) + '</button>').join('') + '</div>';
  h += '<div class="feedback" aria-live="polite"></div></div>';
  $('#view').innerHTML = h;
  footer({ label: 'Quit', go: () => quitQuiz() }, '<strong>' + esc(Q.title) + '</strong>Question ' + (Q.i + 1) + ' of ' + total,
    { label: Q.i === total - 1 ? 'Results' : 'Next', go: () => nextQ(), disabled: true });
}
function quitQuiz() {
  if (Q.kind === 'lesson') show({ name: 'lesson', n: Q.n, step: 1 });
  else show({ name: 'home' });
}
function answer(i) {
  if (Q.answered) return;
  const q = Q.qs[Q.i];
  Q.answered = true;
  const ok = !!q.opts[i].ok;
  $$('.opt').forEach((b, k) => { b.disabled = true; if (q.opts[k].ok) b.classList.add('right'); else if (k === i) b.classList.add('wrong'); });
  const per = Q.kind === 'test' ? 5 : 10;
  if (ok) { Q.right++; Q.xp += per; }
  else Q.missed.push(q);
  // spaced review: count this answer for the word (first time it's asked in this round)
  if (q.id && Q.kind === 'lesson') { if (!ok) Q.lessonGrades[q.id] = false; }
  else if (q.id && !Q.seen[q.id]) { Q.seen[q.id] = true; grade(q.id, ok); }
  $('.feedback').innerHTML = (ok ? '<b class="ok">Right.</b> ' : '<b class="no">Not quite.</b> ') + esc(q.explain || '');
  $('.kicker span:last-child').textContent = Q.right + ' right';
  const bn = $('#btn-next'); bn.disabled = false; bn.focus({ preventScroll: true });
  if (ok && q.say) speak(q.say);
}
function grade(id, ok) {
  const w = S.words[id];
  if (!w) return;
  if (ok) { w.b = Math.min(w.b + 1, INTERVALS.length - 1); w.due = addDays(today(), INTERVALS[w.b]); w.r = (w.r || 0) + 1; }
  else { w.b = 1; w.due = today(); w.x = (w.x || 0) + 1; }
}
function nextQ() {
  if (!Q.answered) return;
  if (Q.i < Q.qs.length - 1) { Q.i++; Q.answered = false; renderQuiz(); $('#main').scrollTop = 0; return; }
  finishQuiz();
}
function finishQuiz() {
  const pct = Math.round(100 * Q.right / Q.qs.length);
  let bonus = 0;
  if (Q.kind === 'lesson') {
    const L = C.lessons[Q.n - 1];
    const first = S.done[L.n] == null;
    S.done[L.n] = Math.max(S.done[L.n] || 0, pct);
    for (const id of L.new) {
      if (!S.words[id]) {
        const ok = Q.lessonGrades[id] !== false;
        S.words[id] = { b: 1, due: ok ? addDays(today(), 1) : today(), r: 0, x: 0 };
      }
    }
    if (first) bonus += 20;
    if (pct === 100) bonus += 10;
  } else if (Q.kind === 'test') {
    const prev = S.tests[Q.c];
    S.tests[Q.c] = Math.max(prev || 0, pct);
    if (pct >= 80 && !(prev >= 80)) bonus += 50;
  } else if (Q.kind === 'review') {
    if (Q.qs.length) bonus += 10;
  }
  Q.pct = pct; Q.bonus = bonus;
  gainXP(Q.xp + bonus);
  touchStreak();
  save();
  show({ name: 'results' });
}
function renderResults() {
  const pct = Q.pct;
  const stars = pct >= 90 ? 3 : pct >= 75 ? 2 : 1;
  let h = '<div class="kicker">' + esc(Q.title) + '</div><div class="score">' + pct + '%</div>';
  h += '<div class="xp-gain">+' + (Q.xp + Q.bonus) + ' points' + (Q.bonus ? ' (' + Q.bonus + ' bonus)' : '') + ' · ' + '★★★'.slice(0, stars) + '<span class="muted">' + '★★★'.slice(stars) + '</span>' + (streakNow() > 1 ? ' · ' + streakNow() + '-day streak' : '') + '</div>';
  h += '<span class="ornament"></span>';
  h += '<p class="lede">' + Q.right + ' of ' + Q.qs.length + ' right. ';
  if (Q.kind === 'lesson') h += pct >= 75 ? 'These words are in your daily review now, and they stay in Hebrew from here on.' : 'These words are in your daily review now. The ones you missed come back first.';
  else if (Q.kind === 'test') h += pct >= 80 ? 'Chapter passed.' : 'Pass with 80% or better. You can retake it any time.';
  else h += 'Words you got right come back later; the ones you missed come back tomorrow, or today if you review again.';
  h += '</p>';
  if (Q.missed.length) {
    h += '<div class="sec">To look at again</div><ul class="miss-list">' + uniq(Q.missed.map((q) => q.id)).filter(Boolean).map((id) => { const v = C.vocab[alias(id)]; return v ? '<li><span class="he" lang="he">' + esc(v.he) + '</span><span><em>' + esc(v.tr) + '</em> · ' + esc(v.gloss) + '</span></li>' : ''; }).join('') + '</ul>';
  }
  $('#view').innerHTML = h;
  const n = nextLesson();
  const kind = Q.kind;
  footer({ label: kind === 'lesson' ? 'Try again' : 'Home', go: () => kind === 'lesson' ? startQuiz('lesson', Q.n) : show({ name: 'home' }) },
    '<strong>' + pct + '%</strong>' + esc(Q.title),
    n ? { label: 'Lesson ' + n, go: () => show({ name: 'lesson', n, step: 0 }) } : { label: 'Home', go: () => show({ name: 'home' }) });
}

/* ── about ─────────────────────────────────────────────────────────── */
function openAbout() {
  $('#modal-title').textContent = 'About';
  $('#modal-body').innerHTML = '<div class="about">' +
    '<p><strong>Ruth in Hebrew</strong> is a companion to The Covenant reader. You read Ruth in English, and the Hebrew words you have learned stand in for their English, in the exact form the Hebrew text has them. Each chapter carries more Hebrew than the one before.</p>' +
    '<p>It follows what research on language learning keeps finding: you take in a language best by reading text you mostly understand; the most common words pay off first (the 100 most common words make up about half of the Hebrew Bible); short reviews spread over days beat cramming; and grammar sticks best in small pieces, met in real sentences.</p>' +
    '<p><strong>How it works.</strong> Each lesson has three parts: new words and a grammar note, the passage, and a practice round. Then the new words join your daily review, which brings each word back just before you would forget it. After each chapter there is a test.</p>' +
    '<p><strong>Your progress</strong> is saved in this browser on this device, like the Covenant reader\'s bookmarks. Clearing the browser\'s data clears it too.</p>' +
    (heVoice ? '' : '<p><strong>Hearing words.</strong> This device has no Hebrew voice, so the Hear it buttons are hidden. Most phones can add one in their language or speech settings.</p>') +
    '<p><strong>Sources</strong></p><ul>' +
    '<li>English: the World English Bible, which is in the public domain (eBible.org).</li>' +
    '<li>Hebrew: the Westminster Leningrad Codex, which is in the public domain. Accent marks are left out, and where the text has a written form and a read form, the read form is shown.</li>' +
    '<li>Lemmas and parsing: original work of the Open Scriptures Hebrew Bible, available at <a href="https://github.com/openscriptures/morphhb" target="_blank" rel="noopener">github.com/openscriptures/morphhb</a>, used under the <a href="https://creativecommons.org/licenses/by/4.0/" target="_blank" rel="noopener">CC BY 4.0</a> licence.</li>' +
    '<li>Glosses, notes, lessons and questions were written for this app.</li>' +
    '<li>Hebrew type: Noto Serif Hebrew (SIL Open Font License).</li></ul>' +
    '<p><button class="btn" id="reset-btn">Start over</button></p></div>';
  $('#modal-backdrop').classList.add('open');
}
function closeModal() { $('#modal-backdrop').classList.remove('open'); }

function toast(msg) { const t = $('#toast'); t.textContent = msg; t.classList.add('show'); clearTimeout(toast.t); toast.t = setTimeout(() => t.classList.remove('show'), 2400); }

/* ── events ────────────────────────────────────────────────────────── */
document.addEventListener('click', (e) => {
  const t = e.target;
  const say = t.closest('[data-say]');
  if (say) { speak(say.getAttribute('data-say')); if (say.classList.contains('speak')) return; }
  const go = t.closest('[data-go]');
  if (go && !go.disabled) {
    const g = go.getAttribute('data-go');
    if (g === 'lesson') show({ name: 'lesson', n: +go.getAttribute('data-n'), step: 0 });
    else if (g === 'review') startQuiz('review');
    else if (g === 'test') startQuiz('test', +go.getAttribute('data-c'));
    else if (g === 'read') show({ name: 'read', c: +go.getAttribute('data-c') });
    else show({ name: g });
    return;
  }
  const opt = t.closest('[data-opt]');
  if (opt) { answer(+opt.getAttribute('data-opt')); return; }
  const filt = t.closest('[data-filter]');
  if (filt) { V.filter = filt.getAttribute('data-filter'); render(); return; }
  const lex = t.closest('[data-lex]');
  if (lex) { const id = lex.getAttribute('data-lex'); openPop(lexInfoHTML(id), C.vocab[id].tr, null); speak(id === '3068' ? 'אֲדֹנָי' : C.vocab[id].he); return; }
  const hw = t.closest('.hw');
  if (hw) {
    const c = +hw.dataset.c, verse = VERSES[c + ':' + hw.dataset.v], m = verse.maps[+hw.dataset.m];
    openPop(wordInfoHTML(c, verse, m.w[0], m, null), 'Ruth ' + c + ':' + verse.v, hw);
    return;
  }
  const hx = t.closest('.hx');
  if (hx) {
    const c = +hx.dataset.c, verse = VERSES[c + ':' + hx.dataset.v];
    openPop(wordInfoHTML(c, verse, +hx.dataset.w, null, null), 'Ruth ' + c + ':' + verse.v, hx);
    return;
  }
  const vn = t.closest('.vn');
  if (vn) {
    const c = +vn.dataset.c, verse = VERSES[c + ':' + vn.dataset.v];
    const box_ = vn.parentElement.querySelector('.hverse');
    if (!box_.innerHTML) box_.innerHTML = hebrewVerseHTML(c, verse, V.name === 'lesson' ? knownSet(V.n) : knownSet(0));
    box_.classList.toggle('open');
    vn.classList.toggle('on', box_.classList.contains('open'));
    return;
  }
  if (t.id === 'reset-btn') {
    if (confirm('Start over? This clears your lessons, words, points and streak on this device.')) { S = blank(); save(); closeModal(); show({ name: 'home' }); toast('Progress cleared'); }
    return;
  }
  if (!t.closest('#pop') && $('#pop').classList.contains('open')) closePop();
});
document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape') { closePop(); closeModal(); }
  if ((e.key === 'Enter' || e.key === ' ') && e.target.classList && (e.target.classList.contains('hw') || e.target.classList.contains('hx'))) { e.preventDefault(); e.target.click(); }
  if (V.name === 'quiz' && !e.target.closest('input')) {
    if (/^[1-4]$/.test(e.key)) { const b = $$('.opt')[+e.key - 1]; if (b) b.click(); }
    else if (e.key === 'Enter' && Q.answered) nextQ();
  }
});
$('#pop-close').addEventListener('click', closePop);
$('#modal-close').addEventListener('click', closeModal);
$('#modal-backdrop').addEventListener('click', (e) => { if (e.target.id === 'modal-backdrop') closeModal(); });
$('#about-btn').addEventListener('click', openAbout);
$('#review-btn').addEventListener('click', () => { if (dueIds().length) startQuiz('review'); else { toast(learnedIds().length ? 'Nothing due today. Nice work.' : 'Finish a lesson to start your reviews.'); } });
$('#topbar-title').addEventListener('click', () => show({ name: 'home' }));
$('#overlay').addEventListener('click', () => { document.body.classList.remove('nav-open'); document.body.classList.add('nav-closed'); });
$('#menu-toggle').addEventListener('click', () => {
  const open = window.innerWidth >= 860 ? document.body.classList.contains('nav-closed') : !document.body.classList.contains('nav-open');
  document.body.classList.toggle('nav-open', open);
  document.body.classList.toggle('nav-closed', !open);
});
$('#theme-btn').addEventListener('click', () => {
  const t = document.documentElement.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
  document.documentElement.setAttribute('data-theme', t);
  document.querySelector('meta[name="theme-color"]').setAttribute('content', t === 'dark' ? '#0d0d0d' : '#ffffff');
  try { localStorage.setItem('fsb-theme', t); } catch (e) {}
});
window.addEventListener('resize', placePop);
$('#main').addEventListener('scroll', () => { if (popAnchor) placePop(); }, { passive: true });

/* ── offline app: the "Update ready" banner ────────────────────────── */
if ('serviceWorker' in navigator && location.protocol === 'https:') {
  navigator.serviceWorker.register('sw.js').catch(() => {});
  navigator.serviceWorker.addEventListener('message', (e) => { if (e.data === 'update-ready') $('#update-bar').classList.add('show'); });
}
$('#update-reload').addEventListener('click', () => location.reload());
$('#update-dismiss').addEventListener('click', () => $('#update-bar').classList.remove('show'));

/* ── sync across devices (../sync.js) ──────────────────────────────── */
// When progress from another device comes in, sync.js combines it with this
// device's, saves it and fires covenant-sync. Reload it and redraw, except in
// the middle of a quiz: that finishes first, and its save is combined again.
let syncWaiting = false;
function takeSynced() {
  if (!C) return;
  if (V.name === 'quiz') { syncWaiting = true; return; }
  syncWaiting = false;
  load();
  render();
}
window.addEventListener('covenant-sync', (e) => {
  if (((e.detail && e.detail.keys) || []).indexOf(STORE) >= 0) takeSynced();
});

/* ── start ─────────────────────────────────────────────────────────── */
(async function start() {
  load();
  try {
    const [c, t] = await Promise.all([fetch('data/course.json').then((r) => r.json()), fetch('data/text.json').then((r) => r.json())]);
    C = c; T = t;
  } catch (e) {
    $('#view').innerHTML = '<p class="lede">The lessons could not load. Check the connection and reload.</p>';
    return;
  }
  for (const ch of T.chapters) for (const v of ch.verses) VERSES[ch.c + ':' + v.v] = v;
  for (const L of C.lessons) for (const id of L.new) LESSON_OF[id] = L.n;
  if (window.innerWidth >= 860) { document.body.classList.remove('nav-closed'); document.body.classList.add('nav-open'); }
  show({ name: 'home' });
  if (window.innerWidth >= 860) { document.body.classList.remove('nav-closed'); document.body.classList.add('nav-open'); }
})();
