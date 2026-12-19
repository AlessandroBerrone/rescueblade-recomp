// Service worker: lets the installed app open offline.
// Network first, so an online player always gets the latest deploy; every same-origin
// GET that succeeds is copied into the cache, and the cache answers when the network fails.
// So offline you can play whatever was loaded at least once while online.
const CACHE = 'rescueblade-v4';

// Vite's own files carry a content hash in their name, so a cached copy is never stale.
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
  if (req.method !== 'GET' || new URL(req.url).origin !== self.location.origin) return;
  // Range requests (media seeking) answer 206, which the cache cannot store.
  if (req.headers.has('range')) return;

  // Everything else is asked to the server again (a cheap 304 when unchanged) instead of
  // trusting the browser's HTTP cache, which can keep an old copy for minutes or more.
  const fresh = HASHED.test(new URL(req.url).pathname) ? req : new Request(req, { cache: 'no-cache' });

  event.respondWith(
    fetch(fresh)
      .then((res) => {
        if (res.ok && res.status === 200) {
          const copy = res.clone();
          event.waitUntil(caches.open(CACHE).then((c) => c.put(req, copy)));
        }
        return res;
      })
      .catch(async () => {
        const hit = await caches.match(req, { ignoreSearch: req.mode === 'navigate' });
        if (hit) return hit;
        if (req.mode === 'navigate') {
          const shell = await caches.match(new URL('./', self.registration.scope).href);
          if (shell) return shell;
        }
        return Response.error();
      }),
  );
});
