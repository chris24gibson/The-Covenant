/* Ruth in Hebrew · offline service worker
 *
 * Its scope is this folder only (/hebrew/), so it never touches the
 * Covenant reader's own worker or files.
 *
 *   - First visit: saves the app, its two data files and its fonts, so it
 *     opens and works with no connection.
 *   - Each time the app opens online, it quietly checks GitHub Pages for
 *     changed files. Changed files are saved, and the page is told so it can
 *     show "Update ready"; the new version is used on the next load.
 */
'use strict';
const CACHE = 'ruth-hebrew-v1';
const FONTS = 'ruth-hebrew-fonts-v1';
// The last two are the optional sign-in shared with the reader (sync across devices).
const CORE = ['./', './index.html', './app.js', './data/course.json', './data/text.json', '../firebase-config.js', '../sync.js'];
const abs = (p) => new URL(p, self.registration.scope).href;
const CORE_URLS = CORE.map(abs);

self.addEventListener('install', (event) => {
  event.waitUntil(caches.open(CACHE).then((c) => c.addAll(CORE)).then(() => self.skipWaiting()));
});
self.addEventListener('activate', (event) => {
  event.waitUntil((async () => {
    for (const k of await caches.keys()) if (k.startsWith('ruth-hebrew-') && k !== CACHE && k !== FONTS) await caches.delete(k);
    await self.clients.claim();
  })());
});

let checking = null;
async function checkForUpdates() {
  const cache = await caches.open(CACHE);
  let changed = false;
  for (const url of CORE_URLS) {
    try {
      const res = await fetch(url, { cache: 'no-store' });
      if (!res.ok) continue;
      const fresh = await res.clone().text();
      const old = await cache.match(url);
      if (!old || (await old.text()) !== fresh) { await cache.put(url, res); if (old) changed = true; }
    } catch (e) { return; }   // offline: try again next time
  }
  if (changed) for (const c of await self.clients.matchAll({ type: 'window' })) c.postMessage('update-ready');
}

self.addEventListener('fetch', (event) => {
  const req = event.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  const path = url.origin + url.pathname;
  if (req.mode === 'navigate' && (path === abs('./') || path === abs('./index.html'))) {
    if (!checking) checking = checkForUpdates().finally(() => { checking = null; });
    event.respondWith(caches.match(abs('./index.html'), { cacheName: CACHE }).then((hit) => hit || fetch(req)));
    return;
  }
  if (CORE_URLS.includes(path)) {
    event.respondWith(caches.match(path, { cacheName: CACHE }).then((hit) => hit || fetch(req)));
    return;
  }
  if (url.hostname === 'fonts.googleapis.com' || url.hostname === 'fonts.gstatic.com') {
    event.respondWith((async () => {
      const fonts = await caches.open(FONTS);
      const hit = await fonts.match(req.url);
      if (hit) return hit;
      const res = await fetch(req);
      if (res.ok || res.type === 'opaque') fonts.put(req.url, res.clone()).catch(() => {});
      return res;
    })());
  }
});
