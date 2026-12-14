// The service worker: the app keeps working on a bad connection, and what was read stays readable offline.
//   the page itself and toc.json: network first, the cached copy when offline
//   /assets/* (hashed names) and /data/*?v=<build>: cache first; a new build's stamp drops the old build's files,
//   a page fetched from the network drops the old builds' assets
//   anything else: the network
// Tested in site/test/sw.test.ts.
const SHELL = 'shell-v1';
const DATA = 'data-v1';
const SHELL_FILES = ['/', '/manifest.webmanifest', '/icon-192.png'];

// each file on its own: one missing (an icon renamed) must not leave the worker uninstalled
self.addEventListener('install', (e) => {
  e.waitUntil(caches.open(SHELL).then((c) => Promise.all(SHELL_FILES.map((u) =>
    fetch(u).then((r) => (r.ok ? c.put(u, r) : undefined)).catch(() => undefined))))
    .then(() => self.skipWaiting()));
});

self.addEventListener('activate', (e) => {
  e.waitUntil(caches.keys().then((keys) => Promise.all(keys.filter((k) => k !== SHELL && k !== DATA).map((k) => caches.delete(k))))
    .then(() => self.clients.claim()));
});

async function networkFirst(req, cacheName, fresh) {
  const cache = await caches.open(cacheName);
  try {
    const res = await fetch(req);
    if (res.ok) {
      cache.put(req, res.clone());
      if (fresh) fresh(res.clone());
    }
    return res;
  } catch (err) {
    const hit = await cache.match(req, { ignoreSearch: true });
    if (hit) return hit;
    throw err;
  }
}

async function cacheFirst(req, cacheName) {
  const cache = await caches.open(cacheName);
  const hit = await cache.match(req);
  if (hit) return hit;
  const res = await fetch(req);
  if (res.ok) cache.put(req, res.clone());
  return res;
}

// A file of build v drops the files of builds older than v, never of newer ones: a page left open for days (the
// Android app, an iPhone home-screen app) still fetches with its old stamp, and must not delete the new build the
// whole book was saved in (docs/plan-offline-book.md 5a.3). Stamps are ISO times ("2026-11-19T08:17:04"), so
// string order is time order (a "+1"-suffixed stamp sorts after the same time without it).
let stamp = '';
async function dropOldBuild(v) {
  if (v <= stamp) return;
  stamp = v;
  const cache = await caches.open(DATA);
  for (const req of await cache.keys()) {
    const old = new URL(req.url).searchParams.get('v');
    if (old && old < v) cache.delete(req);
  }
}

// The page as fetched from the network names this build's assets: drop the others (old builds' hashed files),
// keeping too whatever a kept script or style names (a split chunk is named in the script that loads it).
const ASSET_NAME = /[\w.-]+\.(?:js|css|woff2?|ttf|png|svg|webp|jpg)\b/g;
async function dropOldAssets(html) {
  const cache = await caches.open(SHELL);
  const assets = (await cache.keys()).filter((r) => new URL(r.url).pathname.startsWith('/assets/'));
  const base = (r) => new URL(r.url).pathname.slice('/assets/'.length);
  const keep = new Set(html.match(ASSET_NAME) || []);
  const read = new Set();
  for (let grew = true; grew;) {
    grew = false;
    for (const r of assets) {
      const name = base(r);
      if (!keep.has(name) || !/\.(?:js|css)$/.test(name) || read.has(name)) continue;
      read.add(name);
      const hit = await cache.match(r);
      for (const n of (hit ? await hit.text() : '').match(ASSET_NAME) || []) if (!keep.has(n)) { keep.add(n); grew = true; }
    }
  }
  await Promise.all(assets.filter((r) => !keep.has(base(r))).map((r) => cache.delete(r)));
}

self.addEventListener('fetch', (e) => {
  const req = e.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (url.origin !== location.origin) return;
  // the plain pages, not the app: the network
  if (url.pathname === '/privacy.html' || url.pathname === '/support.html') return;
  if (req.mode === 'navigate') {
    let fresh;
    const got = new Promise((r) => { fresh = r; });
    e.respondWith(networkFirst(new Request('/'), SHELL, fresh).finally(() => fresh(null)));
    e.waitUntil(got.then((res) => res && res.text().then(dropOldAssets)));
    return;
  }
  if (url.pathname.startsWith('/assets/')) { e.respondWith(cacheFirst(req, SHELL)); return; }
  if (url.pathname === '/data/toc.json') { e.respondWith(networkFirst(req, DATA)); return; }
  if (url.pathname.startsWith('/data/')) {
    const v = url.searchParams.get('v');
    if (v) {
      e.waitUntil(dropOldBuild(v));
      e.respondWith(cacheFirst(req, DATA));
    }
    return;
  }
  if (url.pathname === '/manifest.webmanifest' || url.pathname.startsWith('/icon')) e.respondWith(cacheFirst(req, SHELL));
});
