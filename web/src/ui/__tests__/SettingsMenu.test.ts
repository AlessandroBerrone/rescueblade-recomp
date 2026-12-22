import { describe, expect, it } from 'vitest';
import { ALL_ACTIONS, type ActionId, type InputState } from '../../engine/input/types.ts';
import type { TextTextureCache } from '../../engine/render/TextTextureCache.ts';
import { SETTINGS_PILL, SettingsButton } from '../SettingsButton.ts';
import { rangeValueAt, SettingsMenu, type ActionItem, type ChoiceItem, type RangeItem } from '../SettingsMenu.ts';

function input(pressed: ActionId[] = [], pointer: Partial<InputState['pointer']> = {}): InputState {
  return {
    axes: { moveX: 0, moveY: 0, throttle: 0 },
    actions: Object.fromEntries(
      ALL_ACTIONS.map((a) => [a, { isPressed: pressed.includes(a), justPressed: pressed.includes(a), justReleased: false }]),
    ),
    pointer: { x: 0, y: 0, isDown: false, justPressed: false, justReleased: false, inside: false, ...pointer },
    lastActiveDevice: 'keyboard',
    activeGamepad: null,
    connectedGamepads: 0,
  } as unknown as InputState;
}

function make() {
  const v = { copter: 'a', pickup: 'easy', volume: 80, ran: 0, touch: false };
  const closed: string[] = [];
  const copter: ChoiceItem = {
    kind: 'choice', id: 'copter', label: '', help: '',
    options: ['a', 'b', 'c', 'd'].map((x) => ({ value: x, label: x })),
    get: () => v.copter, set: (x) => { v.copter = x; },
  };
  const pickup: ChoiceItem = {
    kind: 'choice', id: 'pickup', label: '', help: '',
    options: [{ value: 'easy', label: '' }, { value: 'original', label: '' }],
    get: () => v.pickup, set: (x) => { v.pickup = x; },
  };
  const volume: RangeItem = {
    kind: 'range', id: 'volume', label: '', help: '', min: 0, max: 100, step: 10,
    get: () => v.volume, set: (x) => { v.volume = x; },
  };
  const touch: ActionItem = { kind: 'action', id: 'touch', label: '', help: '', button: '', visible: () => v.touch, run: () => { v.ran++; } };
  const save: ActionItem = { kind: 'action', id: 'save', label: '', help: '', button: '', run: () => { v.ran++; } };
  const menu = new SettingsMenu(
    null,
    [{ title: 'ONE', items: [copter, pickup] }, { title: 'TWO', items: [volume, touch, save] }],
    [{ title: 'S1', intro: '', items: [copter], pictures: new Map() }, { title: 'S2', intro: '', items: [pickup, volume] }],
    (m) => closed.push(m),
  );
  const press = (...a: ActionId[]) => { for (const x of a) menu.update(input([x])); };
  const click = (x: number, y: number) => {
    menu.update(input([], { x, y, inside: true, isDown: true, justPressed: true }));
    menu.update(input([], { x, y, inside: true, justReleased: true }));
  };
  return { v, menu, press, click, closed };
}

// Rows of the settings start at y 70 and are 34 px tall; the controls span x 276..486.
const rowY = (i: number) => 70 + i * 34 + 17;

describe('settings menu', () => {
  it('changes settings with left / right and confirm', () => {
    const { v, menu, press } = make();
    menu.open('settings');
    expect(menu.focused).toBe('copter');
    press('left');
    expect(v.copter).toBe('d');
    press('confirm');
    expect(v.copter).toBe('a');
    press('down', 'right');
    expect(v.pickup).toBe('original');
  });

  it('reaches the tabs and the back button with the arrows, wrapping around', () => {
    const { menu, press, closed } = make();
    menu.open('settings');
    press('up');
    expect(menu.focused).toBe('tab');
    press('right');
    expect(menu.pageTitle).toBe('TWO');
    press('up');
    expect(menu.focused).toBe('back');
    press('confirm');
    expect(menu.isOpen).toBe(false);
    expect(closed).toEqual(['settings']);
  });

  it('skips hidden items and runs actions only when picked', () => {
    const { v, menu, press } = make();
    menu.open('settings');
    press('up', 'right', 'down', 'down');
    expect(menu.focused).toBe('save');
    press('right');
    expect(v.ran).toBe(0);
    press('confirm');
    expect(v.ran).toBe(1);
  });

  it('works by click or tap: options, tabs, arrows and back', () => {
    const { v, menu, click } = make();
    menu.open('settings');
    click(470, rowY(1));
    expect(v.pickup).toBe('original');
    click(290, rowY(0)); // ‹
    expect(v.copter).toBe('d');
    click(470, rowY(0)); // ›
    expect(v.copter).toBe('a');
    click(150, 48);
    expect(menu.pageTitle).toBe('TWO');
    click(40, 310);
    expect(menu.isOpen).toBe(false);
  });

  it('drags a slider, also past its ends', () => {
    const { v, menu, press } = make();
    menu.open('settings');
    press('up', 'right');
    menu.update(input([], { x: 300, y: rowY(0), inside: true, isDown: true, justPressed: true }));
    expect(v.volume).toBeLessThan(30);
    menu.update(input([], { x: 600, y: 10, inside: true, isDown: true }));
    expect(v.volume).toBe(100);
    menu.update(input([], { x: 40, y: 310, inside: true, justReleased: true })); // let go over BACK
    expect(v.volume).toBe(0);
    expect(menu.isOpen).toBe(true);
    expect(rangeValueAt({ min: 0, max: 40, step: 5 }, { x: 0, y: 0, w: 100, h: 1 }, 52)).toBe(20);
  });

  it('ignores the release of the press that opened it', () => {
    const { menu } = make();
    menu.open('settings');
    menu.update(input([], { x: 40, y: 310, inside: true, justReleased: true }));
    expect(menu.isOpen).toBe(true);
  });

  it('goes through the first setup, and back one page at a time', () => {
    const { v, menu, press, closed } = make();
    menu.open('setup');
    press('right', 'confirm'); // choose the second card, go on
    expect(v.copter).toBe('b');
    expect(menu.pageTitle).toBe('S2');
    press('cancel');
    expect(menu.pageTitle).toBe('S1');
    press('confirm', 'confirm'); // pressing it through leaves the settings alone
    expect(v.pickup).toBe('easy');
    expect(closed).toEqual(['setup']);
  });

  it('can be skipped', () => {
    const { v, menu, press, closed } = make();
    menu.open('setup');
    press('cancel');
    expect(closed).toEqual(['setup']);
    expect(v.copter).toBe('a');
  });
});

describe('SETTINGS on the start screen', () => {
  const button = () => new SettingsButton({} as TextTextureCache);

  it('is reached with up, and left / right go back to the games', () => {
    const b = button();
    b.updateOnTitle(input(['up']), true);
    expect(b.focused).toBe(true);
    b.updateOnTitle(input(['right']), true);
    expect(b.focused).toBe(false);
    b.updateOnTitle(input(['up']), true);
    const { pressed, rest } = b.updateOnTitle(input(['confirm']), true);
    expect(pressed).toBe(true);
    expect(rest.actions.confirm.justPressed).toBe(false); // must not start a game
  });

  it('takes its own clicks and leaves the others to the games', () => {
    const b = button();
    const at = { x: SETTINGS_PILL.x + 5, y: SETTINGS_PILL.y + 5, inside: true, justReleased: true };
    const on = b.updateOnTitle(input([], at), true);
    expect(on.pressed).toBe(true);
    expect(on.rest.pointer.justReleased).toBe(false);
    const off = b.updateOnTitle(input([], { ...at, y: 150 }), true);
    expect(off.pressed).toBe(false);
    expect(off.rest.pointer.justReleased).toBe(true);
  });
});
