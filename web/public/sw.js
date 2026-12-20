// Service worker: makes the installed app start fast and work offline.
//
// The game is ~1,400 files (~20 MB). Each build writes asset-hashes.json (path -> content
// hash, see vite.config.ts) and its id into this file, so every deploy ships a new worker.
// Game files are cached under their content hash and served straight from the cache, so a
// launch asks the network for almost nothing, and an update downloads only the files it
// changed. The page, version.json, asset-hashes.json and sw.js go to the network first.
//
// Install and activate do no heavy work: old entries are cleared later, in the background.
//
// No skipWaiting on install: in Chrome, a new worker that skips waiting while the open
// page still has requests in flight could leave the next launch hanging on a blank
// screen. A new worker takes over when the app is closed and reopened, or right away
// when the player taps "Aggiorna" (src/ui/UpdateCheck.ts sends 'skip-waiting').
const BUILD = '__BUILD_ID__';
const FILES = 'rescueblade-files';
const META = 'rescueblade-meta';
const SCOPE = new URL(self.registration.scope);
const HASHES_KEY = new URL(`hashes-${BUILD}`, SCOPE).href;

self.addEventListener('install', (event) => {
  event.waitUntil(
    fetch(new URL('asset-hashes.json', SCOPE).href, { cache: 'no-cache' })
      .then((res) => (res.ok ? res.text() : null))
      .then((text) => text && caches.open(META).then((c) => c.put(HASHES_KEY, new Response(text))))
      .catch(() => {}),
  );
});

self.addEventListener('message', (event) => {
  if (event.data === 'skip-waiting') void self.skipWaiting();
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches
      .keys()
      // Caches of earlier versions of this worker (one per build, or rescueblade-vN).
      .then((keys) => Promise.all(keys.filter((k) => k !== FILES && k !== META).map((k) => caches.delete(k))))
      .then(() => self.clients.claim()),
  );
});

let hashesLoad = null;
function hashes() {
  hashesLoad ??= caches
    .open(META)
    .then((c) => c.match(HASHES_KEY))
    .then((res) => (res ? res.json() : null))
    .catch(() => null);
  return hashesLoad;
}

let cleaned = false;
/** Drops cached files of other builds' contents and other builds' hash lists. */
async function cleanUp() {
  const h = await hashes();
  if (!h) return;
  const meta = await caches.open(META);
  for (const req of await meta.keys()) if (req.url !== HASHES_KEY) await meta.delete(req);
  const files = await caches.open(FILES);
  for (const req of await files.keys()) {
    const url = new URL(req.url);
    const v = url.searchParams.get('v');
    if (v && h[relPath(url)] !== v) await files.delete(req);
  }
}

function relPath(url) {
  return url.pathname.startsWith(SCOPE.pathname) ? url.pathname.slice(SCOPE.pathname.length) : url.pathname;
}

self.addEventListener('fetch', (event) => {
  const req = event.request;
  const url = new URL(req.url);
  if (req.method !== 'GET' || url.origin !== self.location.origin) return;
  // Range requests (media seeking) answer 206, which the cache cannot store.
  if (req.headers.has('range')) return;

  const p = url.pathname;
  if (req.mode === 'navigate' || p.endsWith('/version.json') || p.endsWith('/sw.js') || p.endsWith('/asset-hashes.json')) {
    if (req.mode === 'navigate' && !cleaned) {
      cleaned = true;
      event.waitUntil(cleanUp().catch(() => {}));
    }
    event.respondWith(networkFirst(event, req));
  } else {
    event.respondWith(cacheFirst(event, req, url));
  }
});

function fresh(req) {
  return fetch(new Request(req, { cache: 'no-cache' }));
}

function store(event, key, res) {
  if (res.ok && res.status === 200) {
    const copy = res.clone();
    event.waitUntil(caches.open(FILES).then((c) => c.put(key, copy)).catch(() => {}));
  }
  return res;
}

async function cacheFirst(event, req, url) {
  const v = (await hashes())?.[relPath(url)];
  // Not in this build's list (or no list): ask the network, keep a copy for offline.
  if (!v) return networkFirst(event, req);
  const key = `${url.origin}${url.pathname}?v=${v}`;
  const hit = await caches.match(key, { cacheName: FILES });
  if (hit) return hit;
  return fresh(req).then((res) => store(event, key, res));
}

async function networkFirst(event, req) {
  try {
    return store(event, req, await fresh(req));
  } catch {
    const hit =
      (await caches.match(req, { cacheName: FILES, ignoreSearch: true })) ??
      (req.mode === 'navigate' ? await caches.match(SCOPE.href, { cacheName: FILES }) : undefined);
    return hit ?? Response.error();
  }
}
