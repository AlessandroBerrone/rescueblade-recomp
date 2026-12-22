/**
 * Moves the player to a newer deploy without a manual (forced) reload.
 *
 * An app installed on the home screen, or a tab left open, is mostly resumed rather than
 * reloaded, so it would keep running the old code. Each build writes its id into
 * version.json; when the game comes back to the foreground (and every few minutes while it
 * is open) we compare that file with the id baked into this bundle. If it differs, the game
 * reloads by itself as soon as the player is idle on a title or menu screen. During a
 * mission it never does: a bar offers to update now, or it happens back at the menu.
 *
 * The same goes for a new service worker (public/sw.js) that is waiting to take over.
 */
const CHECK_EVERY_MS = 5 * 60 * 1000;
const POLL_MS = 1000;
const TRIED_KEY = 'rc_auto_update';

/** What the game is doing: only 'idle' (a menu, no recent input) may be interrupted. */
export type UpdateMoment = 'idle' | 'menu' | 'busy';

export type UpdateStep = 'reload' | 'ask' | 'wait';

/**
 * `alreadyTried`: this update was applied once and the old version came back (e.g. the
 * servers do not all have the new files yet). Ask instead of reloading over and over.
 */
export function nextUpdateStep(moment: UpdateMoment, alreadyTried: boolean): UpdateStep {
  if (alreadyTried) return 'ask';
  if (moment === 'idle') return 'reload';
  return moment === 'busy' ? 'ask' : 'wait';
}

export function startUpdateCheck(currentBuild: string, baseUrl: string, moment: () => UpdateMoment): void {
  /** Names the update found, so that each one is applied by itself only once. */
  let pending: string | null = null;
  let applying = false;
  let asked = false;
  let lastCheck = 0;

  const found = (id: string): void => {
    if (pending) return;
    pending = id;
    const timer = window.setInterval(() => {
      if (applying) return window.clearInterval(timer);
      if (document.visibilityState !== 'visible') return;
      const step = nextUpdateStep(moment(), alreadyTried(id));
      if (step === 'reload' && rememberTried(id)) {
        applying = true;
        showBar('Aggiorno il gioco alla nuova versione…');
        void applyUpdate();
      } else if (step !== 'wait' && !asked) {
        asked = true;
        askToUpdate(() => {
          applying = true;
          void applyUpdate();
        });
      }
    }, POLL_MS);
  };

  const check = async (): Promise<void> => {
    if (pending || document.visibilityState !== 'visible') return;
    const now = Date.now();
    if (now - lastCheck < 30_000) return;
    lastCheck = now;
    // A new sw.js, if any, gets installed now instead of at the next navigation.
    navigator.serviceWorker?.getRegistration().then((r) => r?.update()).catch(() => {});
    try {
      const res = await fetch(`${baseUrl}version.json?t=${now}`, { cache: 'no-store' });
      if (!res.ok) return;
      const { build } = (await res.json()) as { build?: string };
      if (build && build !== currentBuild) found(build);
    } catch {
      // Offline: nothing to compare with.
    }
  };

  // `ready` means some worker is active, so one that is waiting is an update.
  void navigator.serviceWorker?.ready.then((reg) => {
    const waiting = (): void => {
      if (reg.waiting) found(`worker:${currentBuild}`);
    };
    const watch = (): void => reg.installing?.addEventListener('statechange', waiting);
    reg.addEventListener('updatefound', watch);
    watch();
    waiting();
  });

  document.addEventListener('visibilitychange', () => void check());
  window.addEventListener('focus', () => void check());
  window.setInterval(() => void check(), CHECK_EVERY_MS);
  void check();
}

function alreadyTried(id: string): boolean {
  try {
    return sessionStorage.getItem(TRIED_KEY) === id;
  } catch {
    return true;
  }
}

/** False when it cannot be remembered: then reloading by itself could go on forever. */
function rememberTried(id: string): boolean {
  try {
    sessionStorage.setItem(TRIED_KEY, id);
    return true;
  } catch {
    return false;
  }
}

function showBar(message: string, ...buttons: HTMLButtonElement[]): HTMLElement {
  document.querySelector('.update-banner')?.remove();
  const bar = document.createElement('div');
  bar.className = 'update-banner';
  bar.setAttribute('role', 'status');
  const text = document.createElement('span');
  text.textContent = message;
  bar.append(text, ...buttons);
  document.body.append(bar);
  return bar;
}

function askToUpdate(update: () => void): void {
  const reload = document.createElement('button');
  reload.type = 'button';
  reload.textContent = 'Aggiorna';
  reload.addEventListener('click', () => {
    reload.disabled = true;
    update();
  });
  const later = document.createElement('button');
  later.type = 'button';
  later.className = 'update-banner-later';
  later.textContent = 'Dopo';
  later.setAttribute('aria-label', 'Chiudi, aggiorna dopo');
  const bar = showBar('È disponibile una nuova versione del gioco.', reload, later);
  later.addEventListener('click', () => bar.remove());
}

/**
 * Lets a new service worker, if there is one, take over (it waits otherwise, see
 * public/sw.js), then reloads into the new version.
 */
async function applyUpdate(): Promise<void> {
  // Whatever happens, do not leave the player on a dead button.
  window.setTimeout(() => window.location.reload(), 8000);
  const sw = navigator.serviceWorker;
  const reg = await sw?.getRegistration().catch(() => undefined);
  if (reg && !reg.waiting && !reg.installing) await reg.update().catch(() => {});
  const worker = reg?.waiting ?? reg?.installing;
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
}
