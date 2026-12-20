import { describe, expect, it } from 'vitest';
import { InputManager } from '../../engine/InputManager.ts';
import { installBackButtonGuard } from '../BackButtonGuard.ts';

function fakeWindow(displayMode: string) {
  const listeners = new Map<string, Array<() => void>>();
  const pushes: string[] = [];
  const replaces: string[] = [];
  const win = {
    location: { href: 'https://x/app/?game=rescueblade' },
    matchMedia: (q: string) => ({ matches: q === `(display-mode: ${displayMode})` }),
    addEventListener: (type: string, fn: () => void) => {
      listeners.set(type, [...(listeners.get(type) ?? []), fn]);
    },
    history: {
      pushState: (_s: unknown, _t: string, url: string) => pushes.push(url),
      replaceState: (_s: unknown, _t: string, url: string) => replaces.push(url),
    },
  };
  const fire = (type: string) => listeners.get(type)?.forEach((fn) => fn());
  return { win: win as unknown as Window, fire, pushes, replaces };
}

describe('installBackButtonGuard', () => {
  it('turns Android back into one Esc press in the installed app', () => {
    const input = new InputManager({ providers: [] });
    const { win, fire, pushes, replaces } = fakeWindow('fullscreen');
    installBackButtonGuard(input, win);

    fire('pointerdown');
    fire('pointerdown');
    expect(pushes).toEqual(['https://x/app/?game=rescueblade']);

    fire('popstate');
    expect(replaces).toEqual(['https://x/app/?game=rescueblade']);
    const frame = input.touch.poll();
    expect(frame.actions.pause).toBe(true);
    expect(frame.actions.cancel).toBe(true);
    expect(input.touch.poll().actions.pause).toBeFalsy();

    // Re-armed only by the next gesture.
    fire('popstate');
    expect(input.touch.poll().actions.pause).toBeFalsy();
    fire('keydown');
    expect(pushes.length).toBe(2);
  });

  it('leaves back alone in a browser tab', () => {
    const input = new InputManager({ providers: [] });
    const { win, fire, pushes } = fakeWindow('browser');
    installBackButtonGuard(input, win);
    fire('pointerdown');
    expect(pushes).toEqual([]);
  });
});
