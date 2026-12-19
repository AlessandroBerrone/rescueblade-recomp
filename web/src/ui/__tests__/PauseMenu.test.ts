import { describe, expect, it } from 'vitest';
import { ALL_ACTIONS, type ActionId, type InputState } from '../../engine/input/types.ts';
import type { TextTextureCache } from '../../engine/render/TextTextureCache.ts';
import type { TextureEntry } from '../../engine/render/types.ts';
import { PauseMenu, isLevelSection, pauseItemAt } from '../PauseMenu.ts';

function input(pressed: ActionId[] = [], pointer: Partial<InputState['pointer']> = {}): InputState {
  const actions = Object.fromEntries(
    ALL_ACTIONS.map((a) => [a, { isPressed: pressed.includes(a), justPressed: pressed.includes(a), justReleased: false }]),
  );
  return {
    axes: { moveX: 0, moveY: 0, throttle: 0 },
    actions,
    pointer: { x: 0, y: 0, isDown: false, justPressed: false, justReleased: false, inside: false, ...pointer },
    lastActiveDevice: 'keyboard',
    activeGamepad: null,
    connectedGamepads: 0,
  } as unknown as InputState;
}

const menu = () => new PauseMenu({} as TextTextureCache, {} as TextureEntry);

describe('pause menu', () => {
  it('shows only over a level', () => {
    expect(isLevelSection('Level1')).toBe(true);
    expect(isLevelSection('Level9')).toBe(true);
    expect(isLevelSection('MenuScreen')).toBe(false);
    expect(isLevelSection('MissionDebriefScreen')).toBe(false);
    expect(isLevelSection(null)).toBe(false);
  });

  it('hit-tests the three items in the middle of the stage', () => {
    expect(pauseItemAt(256, 150)).toBe(0);
    expect(pauseItemAt(256, 195)).toBe(1);
    expect(pauseItemAt(256, 240)).toBe(2);
    expect(pauseItemAt(20, 150)).toBe(-1);
    expect(pauseItemAt(256, 20)).toBe(-1);
  });

  it('opens on RESUME and moves with the arrows, wrapping around', () => {
    const m = menu();
    m.reset();
    expect(m.focused).toBe('resume');
    expect(m.update(input(['down']))).toBeNull();
    expect(m.focused).toBe('menu');
    m.update(input(['down']));
    m.update(input(['down']));
    expect(m.focused).toBe('resume');
    m.update(input(['up']));
    expect(m.update(input(['confirm']))).toBe('title');
  });

  it('picks an item with a click or tap', () => {
    const m = menu();
    m.reset();
    expect(m.update(input([], { x: 256, y: 195, inside: true, justReleased: true }))).toBe('menu');
  });

  it('closes on B / Backspace but leaves Esc to the game, which already resumes on it', () => {
    const m = menu();
    expect(m.update(input(['cancel']))).toBe('resume');
    expect(m.update(input(['cancel', 'pause']))).toBeNull();
  });
});
