// The service worker: the app keeps working on a bad connection, and what was read stays readable offline.
//   the page itself and toc.json: network first, the cached copy when offline
//   /assets/* (hashed names) and /data/*?v=<build>: cache first; a new build's stamp drops the old build's files
//   anything else: the network
const SHELL = 'shell-v1';
const DATA = 'data-v1';

self.addEventListener('install', (e) => {
  e.waitUntil(caches.open(SHELL).then((c) => c.addAll(['/', '/manifest.webmanifest', '/icon-192.png'])).then(() => self.skipWaiting()));
});

self.addEventListener('activate', (e) => {
  e.waitUntil(caches.keys().then((keys) => Promise.all(keys.filter((k) => k !== SHELL && k !== DATA).map((k) => caches.delete(k))))
    .then(() => self.clients.claim()));
});

async function networkFirst(req, cacheName) {
  const cache = await caches.open(cacheName);
  try {
    const res = await fetch(req);
    if (res.ok) cache.put(req, res.clone());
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

let stamp = '';
async function dropOldBuild(v) {
  if (v === stamp) return;
  stamp = v;
  const cache = await caches.open(DATA);
  for (const req of await cache.keys()) {
    const old = new URL(req.url).searchParams.get('v');
    if (old && old !== v) cache.delete(req);
  }
}

self.addEventListener('fetch', (e) => {
  const req = e.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (url.origin !== location.origin) return;
  if (req.mode === 'navigate') { e.respondWith(networkFirst(new Request('/'), SHELL)); return; }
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
