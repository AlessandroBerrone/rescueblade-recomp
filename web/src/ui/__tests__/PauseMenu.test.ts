import { describe, expect, it } from 'vitest';
import { ALL_ACTIONS, type ActionId, type InputState } from '../../engine/input/types.ts';
import type { TextTextureCache } from '../../engine/render/TextTextureCache.ts';
import type { TextureEntry } from '../../engine/render/types.ts';
import { PauseMenu, isLevelSection, pauseItemAt, type PauseSettings } from '../PauseMenu.ts';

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

const menu = (settings: PauseSettings = { levelMusic: false, musicVolume: 100 }, onChange = () => {}) =>
  new PauseMenu({} as TextTextureCache, {} as TextureEntry, settings, onChange);
// Item rows: resume 80, music 114, volume 148, helicopter 182, settings 216, menu 250, title 284.
const rowY = (i: number) => 80 + i * 34 + 10;

describe('pause menu', () => {
  it('shows only over a level', () => {
    expect(isLevelSection('Level1')).toBe(true);
    expect(isLevelSection('Level9')).toBe(true);
    expect(isLevelSection('MenuScreen')).toBe(false);
    expect(isLevelSection('MissionDebriefScreen')).toBe(false);
    expect(isLevelSection(null)).toBe(false);
  });

  it('hit-tests the seven items in the middle of the stage', () => {
    for (let i = 0; i < 7; i++) expect(pauseItemAt(256, rowY(i))).toBe(i);
    expect(pauseItemAt(20, rowY(0))).toBe(-1);
    expect(pauseItemAt(256, 20)).toBe(-1);
  });

  it('opens on RESUME and moves with the arrows, wrapping around', () => {
    const m = menu();
    m.reset();
    expect(m.focused).toBe('resume');
    expect(m.update(input(['down']))).toBeNull();
    expect(m.focused).toBe('music');
    for (let i = 0; i < 6; i++) m.update(input(['down']));
    expect(m.focused).toBe('resume');
    m.update(input(['up']));
    expect(m.update(input(['confirm']))).toBe('title');
  });

  it('picks an item with a click or tap', () => {
    const m = menu();
    m.reset();
    expect(m.update(input([], { x: 256, y: rowY(4), inside: true, justReleased: true }))).toBe('settings');
    expect(m.update(input([], { x: 256, y: rowY(5), inside: true, justReleased: true }))).toBe('menu');
  });

  it('turns the music in levels on and off, and saves each change', () => {
    const s = { levelMusic: false, musicVolume: 100 };
    const saved: boolean[] = [];
    const m = menu(s, () => saved.push(s.levelMusic));
    m.reset();
    m.update(input(['down']));
    expect(m.update(input(['confirm']))).toBe('setting');
    expect(s.levelMusic).toBe(true);
    m.update(input(['right']));
    expect(s.levelMusic).toBe(false);
    expect(m.update(input([], { x: 256, y: rowY(1), inside: true, justReleased: true }))).toBe('setting');
    expect(saved).toEqual([true, false, true]);
  });

  it('sets the music volume in steps of 10', () => {
    const s = { levelMusic: true, musicVolume: 100 };
    const m = menu(s);
    m.reset();
    m.update(input(['down']));
    m.update(input(['down']));
    m.update(input(['right']));
    expect(s.musicVolume).toBe(100);
    m.update(input(['left']));
    m.update(input(['left']));
    expect(s.musicVolume).toBe(80);
    // Tapping the right half raises it, the left half lowers it.
    m.update(input([], { x: 400, y: rowY(2), inside: true, justReleased: true }));
    expect(s.musicVolume).toBe(90);
    m.update(input([], { x: 100, y: rowY(2), inside: true, justReleased: true }));
    expect(s.musicVolume).toBe(80);
    // Confirm alone steps up and wraps around after 100.
    m.update(input(['confirm']));
    m.update(input(['confirm']));
    m.update(input(['confirm']));
    expect(s.musicVolume).toBe(0);
  });

  it('switches the helicopter with left / right, confirm or a tap', () => {
    const s: PauseSettings = { levelMusic: false, musicVolume: 100, copter: 'hh65' };
    const saved: string[] = [];
    const m = menu(s, () => saved.push(s.copter!));
    m.reset();
    for (let i = 0; i < 3; i++) m.update(input(['down']));
    expect(m.focused).toBe('copter');
    expect(m.update(input(['right']))).toBe('setting');
    expect(s.copter).toBe('aw139');
    m.update(input(['left']));
    expect(s.copter).toBe('hh65');
    m.update(input(['confirm']));
    m.update(input([], { x: 400, y: rowY(3), inside: true, justReleased: true }));
    m.update(input([], { x: 100, y: rowY(3), inside: true, justReleased: true }));
    expect(saved).toEqual(['aw139', 'hh65', 'aw139', 'aw139w', 'aw139']);
  });

  it('closes on B / Backspace but leaves Esc to the game, which already resumes on it', () => {
    const m = menu();
    expect(m.update(input(['cancel']))).toBe('resume');
    expect(m.update(input(['cancel', 'pause']))).toBeNull();
  });
});
