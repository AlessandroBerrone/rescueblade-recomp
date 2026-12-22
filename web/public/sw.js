// Service worker: makes the installed app start fast and work offline.
//
// The game is ~1,400 files (~20 MB). Each build writes asset-hashes.json (path -> content
// hash, see vite.config.ts). Game files are cached under their content hash and served
// straight from the cache, so a launch asks the network for almost nothing, and an update
// downloads only the files it changed.
//
// Every page load asks the network for the page and for the hash list together, so a plain
// reload always gets the whole new version: code, images and sounds. The list must not be
// tied to this worker instead: a reload does not replace a running worker, and the new code
// would then keep getting the previous version's images from the cache until Ctrl+F5.
//
// This file is the same in every build, so most deploys need no new worker. When it does
// change, there is no skipWaiting on install: in Chrome, a new worker that skips waiting
// while the open page still has requests in flight could leave the next launch hanging on a
// blank screen. src/ui/UpdateCheck.ts sends 'skip-waiting' once the game has loaded.
const FILES = 'rescueblade-files-2';
const META = 'rescueblade-meta';
const SCOPE = new URL(self.registration.scope);
const HASHES_URL = new URL('asset-hashes.json', SCOPE).href;
/** On a very slow network, start with the saved list rather than wait longer than this. */
const HASHES_TIMEOUT_MS = 5000;

self.addEventListener('install', (event) => {
  event.waitUntil(downloadHashes().catch(() => {}));
});

self.addEventListener('message', (event) => {
  if (event.data === 'skip-waiting') void self.skipWaiting();
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches
      .keys()
      // Caches of earlier versions of this worker.
      .then((keys) => Promise.all(keys.filter((k) => k !== FILES && k !== META).map((k) => caches.delete(k))))
      .then(() => self.clients.claim()),
  );
});

let hashesLoad = null;
function hashes() {
  hashesLoad ??= savedHashes();
  return hashesLoad;
}

async function savedHashes() {
  try {
    const res = await (await caches.open(META)).match(HASHES_URL);
    return res ? await res.json() : null;
  } catch {
    return null;
  }
}

async function downloadHashes() {
  const res = await fetch(HASHES_URL, { cache: 'no-cache' });
  if (!res.ok) throw new Error(`asset-hashes.json: ${res.status}`);
  const text = await res.text();
  const list = JSON.parse(text);
  await (await caches.open(META)).put(HASHES_URL, new Response(text));
  return list;
}

/** A page is loading: its files must come from the version that is online now. */
function refreshHashes(event) {
  const download = downloadHashes();
  event.waitUntil(download.then(cleanUp).catch(() => {}));
  const timeout = new Promise((_, reject) => setTimeout(() => reject(new Error('timeout')), HASHES_TIMEOUT_MS));
  hashesLoad = Promise.race([download, timeout]).catch(savedHashes);
}

/** Drops cached files whose content is no longer part of the game. */
async function cleanUp(list) {
  const meta = await caches.open(META);
  for (const req of await meta.keys()) if (req.url !== HASHES_URL) await meta.delete(req);
  const files = await caches.open(FILES);
  for (const req of await files.keys()) {
    const url = new URL(req.url);
    const v = url.searchParams.get('v');
    if (v && list[relPath(url)] !== v) await files.delete(req);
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
  // Only useful when they come from the network; the page copes when they fail.
  const p = relPath(url);
  if (p === 'version.json' || p === 'sw.js' || p === 'asset-hashes.json') return;

  if (req.mode === 'navigate') {
    refreshHashes(event);
    event.respondWith(networkFirst(event, req));
  } else {
    event.respondWith(cacheFirst(event, req, url));
  }
});

/**
 * The file as it is online now. For the page itself the request is built from scratch:
 * Chrome may answer a copy of the browser's own navigation request from its HTTP cache
 * (GitHub Pages allows 10 minutes) even with 'no-cache'. Right after a deploy that is the
 * previous page, whose script is gone, and the game would stay on "Caricamento".
 */
function fresh(req) {
  if (req.mode === 'navigate') {
    return fetch(req.url, { cache: 'no-cache', credentials: 'same-origin', redirect: 'manual' });
  }
  return fetch(new Request(req, { cache: 'no-cache' }));
}

/** `hash`: keep the file only if this is its content (right after a deploy it may not be yet). */
function store(event, key, res, hash) {
  if (res.ok && res.status === 200) {
    const copy = res.clone();
    const save = async () => {
      const { status, statusText, headers } = copy;
      const body = await copy.arrayBuffer();
      if (hash && (await contentHash(body)) !== hash) return;
      await (await caches.open(FILES)).put(key, new Response(body, { status, statusText, headers }));
    };
    event.waitUntil(save().catch(() => {}));
  }
  return res;
}

/** Same as in vite.config.ts: the first 12 hex digits of the SHA-1. */
async function contentHash(body) {
  const digest = new Uint8Array(await crypto.subtle.digest('SHA-1', body));
  return Array.from(digest.subarray(0, 6), (b) => b.toString(16).padStart(2, '0')).join('');
}

async function cacheFirst(event, req, url) {
  const v = (await hashes())?.[relPath(url)];
  // Not in the list (or no list): ask the network, keep a copy for offline.
  if (!v) return networkFirst(event, req);
  const key = `${url.origin}${url.pathname}?v=${v}`;
  const hit = await caches.match(key, { cacheName: FILES });
  if (hit) return hit;
  return fresh(req).then((res) => store(event, key, res, v));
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
