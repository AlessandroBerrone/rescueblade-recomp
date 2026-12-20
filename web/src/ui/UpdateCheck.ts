/**
 * Tells the player when a newer deploy is online.
 *
 * An app installed on the home screen is mostly resumed from the background rather than
 * reloaded, so it keeps running the old code until the system kills it. Each build writes
 * its id into version.json; when the app comes back to the foreground (and every few
 * minutes while it is open) we compare that file with the id baked into this bundle and,
 * if it differs, offer a button that reloads into the new version.
 */
const CHECK_EVERY_MS = 10 * 60 * 1000;

export function startUpdateCheck(currentBuild: string, baseUrl: string): void {
  let shown = false;
  let lastCheck = 0;

  const check = async (): Promise<void> => {
    if (shown || document.visibilityState !== 'visible') return;
    const now = Date.now();
    if (now - lastCheck < 30_000) return;
    lastCheck = now;
    // A new sw.js, if any, gets installed now instead of at the next navigation.
    navigator.serviceWorker?.getRegistration().then((r) => r?.update()).catch(() => {});
    try {
      const res = await fetch(`${baseUrl}version.json?t=${now}`, { cache: 'no-store' });
      if (!res.ok) return;
      const { build } = (await res.json()) as { build?: string };
      if (build && build !== currentBuild) {
        shown = true;
        showBanner();
      }
    } catch {
      // Offline: nothing to compare with.
    }
  };

  document.addEventListener('visibilitychange', () => void check());
  window.addEventListener('focus', () => void check());
  window.setInterval(() => void check(), CHECK_EVERY_MS);
  void check();
}

function showBanner(): void {
  const bar = document.createElement('div');
  bar.className = 'update-banner';
  const text = document.createElement('span');
  text.textContent = 'È disponibile una nuova versione del gioco.';
  const reload = document.createElement('button');
  reload.type = 'button';
  reload.textContent = 'Aggiorna';
  reload.addEventListener('click', () => {
    reload.disabled = true;
    void applyUpdate();
  });
  const later = document.createElement('button');
  later.type = 'button';
  later.className = 'update-banner-later';
  later.textContent = 'Dopo';
  later.setAttribute('aria-label', 'Chiudi, aggiorna dopo');
  later.addEventListener('click', () => bar.remove());
  bar.append(text, reload, later);
  document.body.append(bar);
}

/**
 * Lets the new service worker take over (it waits otherwise, see public/sw.js), then
 * reloads into the new version.
 */
async function applyUpdate(): Promise<void> {
  const sw = navigator.serviceWorker;
  const reg = await sw?.getRegistration().catch(() => undefined);
  if (!sw || !reg) {
    window.location.reload();
    return;
  }
  if (!reg.waiting && !reg.installing) await reg.update().catch(() => {});
  const worker = reg.waiting ?? reg.installing;
  if (!worker) {
    window.location.reload();
    return;
  }
  sw.addEventListener('controllerchange', () => window.location.reload(), { once: true });
  // Still installing: it is told once it is ready.
  if (worker.state === 'installed') worker.postMessage('skip-waiting');
  else {
    worker.addEventListener('statechange', () => {
      if (worker.state === 'installed') worker.postMessage('skip-waiting');
    });
  }
  // Whatever happens, do not leave the player on a dead button.
  window.setTimeout(() => window.location.reload(), 8000);
}
