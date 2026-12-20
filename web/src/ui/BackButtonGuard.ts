import type { InputManager } from '../engine/InputManager.ts';

/**
 * In the installed app, Android's back gesture would close the game whenever there is no
 * page to go back to. We keep one extra history entry on top, so back lands here instead
 * and acts like Esc: it pauses a level (or closes the pause menu), and from a level menu it
 * returns to the start screen. Only the installed app does this; in a browser tab back
 * keeps leaving the site as usual.
 *
 * Chrome ignores history entries added without a user gesture when it walks back, so the
 * entry is put back on the next tap or key press rather than right after a back.
 */
export function installBackButtonGuard(input: InputManager, win: Window = window): void {
  if (!isInstalledApp(win)) return;
  let armed = false;
  let href = win.location.href;

  const arm = (): void => {
    href = win.location.href;
    if (armed) return;
    win.history.pushState({ rcBackGuard: true }, '', href);
    armed = true;
  };

  win.addEventListener('pointerdown', arm, { capture: true, passive: true });
  win.addEventListener('keydown', arm, { capture: true, passive: true });

  win.addEventListener('popstate', () => {
    if (!armed) return;
    armed = false;
    // The entry below may hold an older address (the game picked later rewrote ours).
    win.history.replaceState(null, '', href);
    pressEsc(input);
  });
}

/** Same as one press of Esc: the game reads it as both pause and back. */
function pressEsc(input: InputManager): void {
  input.touch.setAction('pause', true);
  input.touch.setAction('cancel', true);
  input.touch.setAction('pause', false);
  input.touch.setAction('cancel', false);
}

function isInstalledApp(win: Window): boolean {
  const mode = (m: string): boolean => win.matchMedia?.(`(display-mode: ${m})`).matches ?? false;
  return mode('fullscreen') || mode('standalone') || mode('minimal-ui');
}
