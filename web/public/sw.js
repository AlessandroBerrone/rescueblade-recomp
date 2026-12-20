// Service worker: makes the installed app start fast and work offline.
//
// The game is ~1,400 small files. Asking the server about each of them on every launch
// (even when the answer is a cheap 304) took seconds on a phone, with an empty screen.
// So game files are served straight from a cache that belongs to one build: the build
// id below is written in at build time (vite.config.ts), so every deploy ships a new
// sw.js, the browser installs it, and its activation drops the previous build's cache.
// Only the page itself, version.json and sw.js always go to the network first.
const BUILD = '__BUILD_ID__';
const CACHE = `rescueblade-${BUILD}`;

// Vite's own files carry a content hash in their name, so the HTTP cache can answer them.
const HASHED = /-[A-Za-z0-9_-]{8}\.(?:js|css|woff2?)$/;

self.addEventListener('install', () => self.skipWaiting());

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim()),
  );
});

self.addEventListener('fetch', (event) => {
  const req = event.request;
  const url = new URL(req.url);
  if (req.method !== 'GET' || url.origin !== self.location.origin) return;
  // Range requests (media seeking) answer 206, which the cache cannot store.
  if (req.headers.has('range')) return;

  const alwaysFresh =
    req.mode === 'navigate' || url.pathname.endsWith('/version.json') || url.pathname.endsWith('/sw.js');
  event.respondWith(alwaysFresh ? networkFirst(event, req) : cacheFirst(event, req, url));
});

function revalidating(req, url) {
  return HASHED.test(url.pathname) ? req : new Request(req, { cache: 'no-cache' });
}

function store(event, req, res) {
  if (res.ok && res.status === 200) {
    const copy = res.clone();
    event.waitUntil(caches.open(CACHE).then((c) => c.put(req, copy)));
  }
  return res;
}

async function cacheFirst(event, req, url) {
  const cache = await caches.open(CACHE);
  const hit = await cache.match(req);
  if (hit) return hit;
  return fetch(revalidating(req, url)).then((res) => store(event, req, res));
}

async function networkFirst(event, req) {
  try {
    const res = await fetch(new Request(req, { cache: 'no-cache' }));
    return store(event, req, res);
  } catch {
    const cache = await caches.open(CACHE);
    const hit = (await cache.match(req, { ignoreSearch: true })) ??
      (req.mode === 'navigate' ? await cache.match(new URL('./', self.registration.scope).href) : undefined);
    return hit ?? Response.error();
  }
}
