import './style.css';
import { GameShell } from './GameShell.ts';
import { InputManager } from './engine/InputManager.ts';
import type { GameId } from './engine/assets/AssetLoader.ts';
import { parseGameParam } from './ui/GamePicker.ts';
import { startUpdateCheck } from './ui/UpdateCheck.ts';
import { installBackButtonGuard } from './ui/BackButtonGuard.ts';

const root = document.querySelector<HTMLElement>('#app')!;
// No ?game= in the link: open on the split title screen and let the player pick there.
const shell = startGame(parseGameParam(window.location.search));
registerServiceWorker();

/** Lets the app installed on a phone's home screen open offline (see public/sw.js). */
function registerServiceWorker(): void {
  if (!import.meta.env.PROD || !('serviceWorker' in navigator)) return;
  window.addEventListener('load', () => {
    navigator.serviceWorker.register(`${import.meta.env.BASE_URL}sw.js`).catch((err) => {
      console.warn('Service worker registration failed', err);
    });
  });
  startUpdateCheck(__BUILD_ID__, import.meta.env.BASE_URL, () => shell.updateMoment());
}

function startGame(gameId: GameId | null): GameShell {
  const input = new InputManager({ deadzone: 0.15, stageWidth: 512, stageHeight: 330 });
  const shell = new GameShell(root, input, gameId);
  // Dev builds only: lets scripts/capture_menu_art.cjs and manual checks drive the shell.
  if (import.meta.env.DEV) (window as unknown as { __shell: GameShell }).__shell = shell;
  input.attachStageElement(shell.stageCanvas);
  installBackButtonGuard(input);

  let lastTime = performance.now();

  function frame(now: number): void {
    const dtSec = Math.min(0.1, Math.max(0, (now - lastTime) / 1000));
    lastTime = now;
    const state = input.update();
    shell.tick(dtSec, state);
    requestAnimationFrame(frame);
  }

  requestAnimationFrame(frame);
  return shell;
}
