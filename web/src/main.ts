import './style.css';
import { GameShell } from './GameShell.ts';
import { InputManager } from './engine/InputManager.ts';
import type { GameId } from './engine/assets/AssetLoader.ts';
import { initialGame } from './ui/GamePicker.ts';

const root = document.querySelector<HTMLElement>('#app')!;
startGame(initialGame(window.location.search, safeStorage()));

function safeStorage(): Storage | null {
  try {
    return window.localStorage;
  } catch {
    return null;
  }
}

function startGame(gameId: GameId): void {
  const input = new InputManager({ deadzone: 0.15, stageWidth: 512, stageHeight: 330 });
  const shell = new GameShell(root, input, gameId);
  input.attachStageElement(shell.stageCanvas);

  let lastTime = performance.now();

  function frame(now: number): void {
    const dtSec = Math.min(0.1, Math.max(0, (now - lastTime) / 1000));
    lastTime = now;
    const state = input.update();
    shell.tick(dtSec, state);
    requestAnimationFrame(frame);
  }

  requestAnimationFrame(frame);
}
