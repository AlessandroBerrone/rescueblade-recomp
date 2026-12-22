import type { InputState } from '../engine/input/types.ts';
import type { TextStyles } from '../engine/render/textLayout.ts';
import type { TextTextureCache } from '../engine/render/TextTextureCache.ts';
import { DIRECTOR_INK, type RenderSprite, type TextureEntry } from '../engine/render/types.ts';

import { copterMenuLabel, nextCopter, type CopterId } from './CopterPrefs.ts';
import { clampVolume } from './MusicPrefs.ts';

export type PauseChoice = 'resume' | 'settings' | 'menu' | 'title';
type ItemId = PauseChoice | 'music' | 'volume' | 'copter';

/** The music settings the menu shows and changes (GameShell saves and applies them). */
export interface PauseSettings {
  levelMusic: boolean;
  /** 0..100 in steps of 10. */
  musicVolume: number;
  /** The helicopter the player flies (GameShell swaps its frames). */
  copter?: CopterId;
}

const VOLUME_STEP = 10;

/** Written in the game's own menu style, like "<< TITLE SELECTION" on the level menu. */
const ITEMS: readonly ItemId[] = ['resume', 'music', 'volume', 'copter', 'settings', 'menu', 'title'];

function itemLabel(id: ItemId, s: PauseSettings): string {
  switch (id) {
    case 'resume': return 'RESUME';
    case 'music': return `MUSIC IN LEVELS: ${s.levelMusic ? 'ON' : 'OFF'}`;
    case 'volume': return `MUSIC VOLUME: ${s.musicVolume}%`;
    case 'copter': return `HELICOPTER: ${copterMenuLabel(s.copter ?? 'hh65')}`;
    case 'settings': return 'ALL SETTINGS';
    case 'menu': return 'LEVEL MENU';
    case 'title': return 'TITLE SELECTION';
  }
}

const STAGE_W = 512;
const STAGE_H = 330;
const ITEM_W = 320;
const ITEM_H = 33;
const ITEM_X = (STAGE_W - ITEM_W) / 2;
const ITEM_TOP = 80;
const ITEM_GAP = 34;
const HEADER = { x: ITEM_X, y: 24, w: ITEM_W, h: 50 };
const Z = 9000;

const itemStyle = (size: number, lineSpacing: number): TextStyles => ({
  runs: [{ start: 0, font: 'Agency FB Bold *', size, ascent: size - 1, descent: 6, color: [255, 255, 255] }],
  paras: [{ start: 0, align: 'center', lineSpacing }],
});
const ITEM_STYLE = itemStyle(28, 30);
const HEADER_STYLE = itemStyle(44, 46);

/** The section labels of the score where a level is being flown. */
export function isLevelSection(label: string | null): boolean {
  return label !== null && /^Level\d+$/.test(label);
}

/** Which item the stage point is over, or -1. */
export function pauseItemAt(x: number, y: number): number {
  if (x < ITEM_X || x >= ITEM_X + ITEM_W) return -1;
  for (let i = 0; i < ITEMS.length; i++) {
    const top = ITEM_TOP + i * ITEM_GAP;
    if (y >= top && y < top + ITEM_H) return i;
  }
  return -1;
}

/**
 * The menu drawn over a level while the game is paused (P / Esc / Start / ❚❚): resume,
 * turn the music on in levels and set its volume, pick the helicopter, open all the settings, go back to the level menu, or go back to
 * the split start screen. Arrows, D-pad or stick move between items, left / right change a
 * setting, Space / Enter / A picks one, and the mouse or a tap picks directly (on the volume,
 * the left half of the line lowers it and the right half raises it).
 */
export class PauseMenu {
  private focus = 0;
  private lastPointer: { x: number; y: number } | null = null;

  constructor(
    private readonly textCache: TextTextureCache,
    private readonly shade: TextureEntry,
    private readonly settings: PauseSettings = { levelMusic: false, musicVolume: 100 },
    private readonly onSettingsChange: (s: PauseSettings) => void = () => {},
  ) {}

  /** Called when the game pauses, so the menu always opens on RESUME. */
  public reset(): void {
    this.focus = 0;
    this.lastPointer = null;
  }

  public get focused(): ItemId {
    return ITEMS[this.focus];
  }

  /**
   * Moves the focus, changes a music setting, or returns the item picked this frame.
   * 'setting' means the input went to a setting, so it must not reach the game either.
   */
  public update(state: InputState): PauseChoice | 'setting' | null {
    const p = state.pointer;
    const hovered = p.inside ? pauseItemAt(p.x, p.y) : -1;
    // The pointer takes the focus only when it moves or clicks, so arrows still work with the mouse parked on an item.
    const moved = this.lastPointer !== null && (p.x !== this.lastPointer.x || p.y !== this.lastPointer.y);
    this.lastPointer = { x: p.x, y: p.y };
    if (hovered >= 0 && (moved || p.justPressed)) this.focus = hovered;
    if (hovered >= 0 && p.justReleased) {
      const dir = p.x < STAGE_W / 2 ? -1 : 1;
      return this.pick(ITEMS[hovered], dir, false);
    }

    const n = ITEMS.length;
    if (state.actions.up.justPressed) this.focus = (this.focus - 1 + n) % n;
    if (state.actions.down.justPressed) this.focus = (this.focus + 1) % n;
    const id = ITEMS[this.focus];
    if (id === 'music' || id === 'volume' || id === 'copter') {
      if (state.actions.left.justPressed) return this.pick(id, -1, false);
      if (state.actions.right.justPressed) return this.pick(id, 1, false);
    }
    if (state.actions.confirm.justPressed || state.actions.action.justPressed) return this.pick(id, 1, true);
    // B / Backspace closes the menu. Esc is the pause key too, and the game already resumes on it.
    if (state.actions.cancel.justPressed && !state.actions.pause.justPressed) return 'resume';
    return null;
  }

  /** Acts on an item: a setting changes in place, any other item is returned. */
  private pick(id: ItemId, dir: -1 | 1, wrap: boolean): PauseChoice | 'setting' {
    if (id === 'music') {
      this.settings.levelMusic = !this.settings.levelMusic;
    } else if (id === 'copter') {
      this.settings.copter = nextCopter(this.settings.copter ?? 'hh65', dir);
    } else if (id === 'volume') {
      const v = this.settings.musicVolume + dir * VOLUME_STEP;
      // Confirm alone steps up and wraps to 0 after 100; arrows and taps stop at the ends.
      this.settings.musicVolume = wrap && v > 100 ? 0 : clampVolume(v);
    } else {
      return id;
    }
    this.onSettingsChange(this.settings);
    return 'setting';
  }

  public sprites(): RenderSprite[] {
    const out: RenderSprite[] = [this.sprite(Z, this.shade, 0, 0, STAGE_W, STAGE_H, 55)];
    const header = this.textCache.getOrCreate('pause-header', 'PAUSED', HEADER.w, HEADER.h, { styles: HEADER_STYLE });
    out.push(this.sprite(Z + 1, header, HEADER.x, HEADER.y, HEADER.w, HEADER.h, 100));
    ITEMS.forEach((id, i) => {
      const focused = i === this.focus;
      const text = itemLabel(id, this.settings);
      const label = focused ? `> ${text} <` : text;
      const key = `pause-item${focused ? '-focus' : ''}:${label}`;
      const t = this.textCache.getOrCreate(key, label, ITEM_W, ITEM_H, { styles: ITEM_STYLE });
      out.push(this.sprite(Z + 2 + i, t, ITEM_X, ITEM_TOP + i * ITEM_GAP, ITEM_W, ITEM_H, focused ? 100 : 50));
    });
    return out;
  }

  private sprite(num: number, texture: TextureEntry, x: number, y: number, w: number, h: number, blend: number): RenderSprite {
    return {
      spriteNum: num,
      texture,
      locH: x,
      locV: y,
      width: w,
      height: h,
      locZ: num,
      rotation: 0,
      flipH: false,
      flipV: false,
      blend,
      ink: DIRECTOR_INK.COPY,
      quad: null,
    };
  }
}
