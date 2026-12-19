import { describe, expect, it } from 'vitest';
import type { InputState } from '../../engine/input/types.ts';
import { insideBackButton, MenuBackButton, sectionLabel } from '../MenuBackButton.ts';

function stateWith(confirm: boolean): InputState {
  const off = { isPressed: false, justPressed: false, justReleased: false };
  const on = { isPressed: true, justPressed: true, justReleased: false };
  return {
    pointer: { x: 0, y: 0, isDown: false, justPressed: false, justReleased: false, inside: false },
    actions: { confirm: confirm ? on : off, cancel: off },
  } as unknown as InputState;
}

describe('menu back button', () => {
  const labels = [
    { frame: 4, label: 'StartScreen' },
    { frame: 9, label: 'MenuScreen' },
    { frame: 11, label: 'Submitting' },
  ];

  it('finds the score section a frame belongs to', () => {
    expect(sectionLabel(labels, 2)).toBeNull();
    expect(sectionLabel(labels, 5)).toBe('StartScreen');
    expect(sectionLabel(labels, 10)).toBe('MenuScreen');
    expect(sectionLabel(labels, 11)).toBe('Submitting');
  });

  it('is hit only in the top-left corner', () => {
    expect(insideBackButton(20, 15)).toBe(true);
    expect(insideBackButton(300, 15)).toBe(false);
    expect(insideBackButton(20, 200)).toBe(false);
  });

  it('is pressed by A / Enter only while the menu cursor is on it', () => {
    const btn = new MenuBackButton({} as never);
    expect(btn.pressed(stateWith(true), true)).toBe(true);
    expect(btn.pressed(stateWith(true), false)).toBe(false);
    expect(btn.pressed(stateWith(false), true)).toBe(false);
  });
});
