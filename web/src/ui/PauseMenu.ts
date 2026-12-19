import type { InputState } from '../engine/input/types.ts';
import type { TextStyles } from '../engine/render/textLayout.ts';
import type { TextTextureCache } from '../engine/render/TextTextureCache.ts';
import { DIRECTOR_INK, type RenderSprite, type TextureEntry } from '../engine/render/types.ts';

export type PauseChoice = 'resume' | 'menu' | 'title';

/** Written in the game's own menu style, like "<< TITLE SELECTION" on the level menu. */
const ITEMS: readonly { id: PauseChoice; label: string }[] = [
  { id: 'resume', label: 'RESUME' },
  { id: 'menu', label: 'LEVEL MENU' },
  { id: 'title', label: 'TITLE SELECTION' },
];

const STAGE_W = 512;
const STAGE_H = 330;
const ITEM_W = 280;
const ITEM_H = 34;
const ITEM_X = (STAGE_W - ITEM_W) / 2;
const ITEM_TOP = 132;
const ITEM_GAP = 44;
const HEADER = { x: ITEM_X, y: 66, w: ITEM_W, h: 50 };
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
 * go back to the level menu, or go back to the split start screen. Arrows, D-pad or stick
 * move between items, Space / Enter / A picks one, and the mouse or a tap picks directly.
 */
export class PauseMenu {
  private focus = 0;
  private lastPointer: { x: number; y: number } | null = null;

  constructor(
    private readonly textCache: TextTextureCache,
    private readonly shade: TextureEntry,
  ) {}

  /** Called when the game pauses, so the menu always opens on RESUME. */
  public reset(): void {
    this.focus = 0;
    this.lastPointer = null;
  }

  public get focused(): PauseChoice {
    return ITEMS[this.focus].id;
  }

  /** Moves the focus and returns the item picked this frame, if any. */
  public update(state: InputState): PauseChoice | null {
    const p = state.pointer;
    const hovered = p.inside ? pauseItemAt(p.x, p.y) : -1;
    // The pointer takes the focus only when it moves or clicks, so arrows still work with the mouse parked on an item.
    const moved = this.lastPointer !== null && (p.x !== this.lastPointer.x || p.y !== this.lastPointer.y);
    this.lastPointer = { x: p.x, y: p.y };
    if (hovered >= 0 && (moved || p.justPressed)) this.focus = hovered;
    if (hovered >= 0 && p.justReleased) return ITEMS[hovered].id;

    const n = ITEMS.length;
    if (state.actions.up.justPressed) this.focus = (this.focus - 1 + n) % n;
    if (state.actions.down.justPressed) this.focus = (this.focus + 1) % n;
    if (state.actions.confirm.justPressed || state.actions.action.justPressed) return ITEMS[this.focus].id;
    // B / Backspace closes the menu. Esc is the pause key too, and the game already resumes on it.
    if (state.actions.cancel.justPressed && !state.actions.pause.justPressed) return 'resume';
    return null;
  }

  public sprites(): RenderSprite[] {
    const out: RenderSprite[] = [this.sprite(Z, this.shade, 0, 0, STAGE_W, STAGE_H, 55)];
    const header = this.textCache.getOrCreate('pause-header', 'PAUSED', HEADER.w, HEADER.h, { styles: HEADER_STYLE });
    out.push(this.sprite(Z + 1, header, HEADER.x, HEADER.y, HEADER.w, HEADER.h, 100));
    ITEMS.forEach((item, i) => {
      const focused = i === this.focus;
      const label = focused ? `> ${item.label} <` : item.label;
      const key = `pause-item${focused ? '-focus' : ''}:${item.id}`;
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
