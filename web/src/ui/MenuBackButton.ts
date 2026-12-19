import type { InputState } from '../engine/input/types.ts';
import type { TextStyles } from '../engine/render/textLayout.ts';
import type { TextTextureCache } from '../engine/render/TextTextureCache.ts';
import { DIRECTOR_INK, type RenderSprite } from '../engine/render/types.ts';
import type { FrameLabelEntry } from '../engine/assets/AssetLoader.ts';

const LABEL = '\u25C0 CAMBIA GIOCO';
/** Top left of the level menu: only the helicopter's tail is there, no menu item. */
const RECT = { x: 6, y: 4, w: 130, h: 28 };
const style = (color: readonly number[]): TextStyles => ({
  runs: [{ start: 0, font: 'Agency FB Bold *', size: 24, ascent: 23, descent: 5, color }],
  paras: [{ start: 0, align: 'left', lineSpacing: 28 }],
});

/** The label of the score section a frame is in (the last label at or before it). */
export function sectionLabel(labels: readonly FrameLabelEntry[], frame: number): string | null {
  let best: FrameLabelEntry | null = null;
  for (const l of labels) if (l.frame <= frame && (!best || l.frame > best.frame)) best = l;
  return best?.label ?? null;
}

export function insideBackButton(x: number, y: number): boolean {
  return x >= RECT.x && x < RECT.x + RECT.w && y >= RECT.y && y < RECT.y + RECT.h;
}

/**
 * "Cambia gioco" drawn on the level menu of either game, in the menu's own type: it
 * brightens under the pointer like the menu items. Clicking it, or Esc / B, goes back
 * to the split start screen.
 */
export class MenuBackButton {
  constructor(private readonly textCache: TextTextureCache) {}

  /** True when the player asked to go back this frame. */
  public pressed(state: InputState): boolean {
    const p = state.pointer;
    if (p.inside && p.justReleased && insideBackButton(p.x, p.y)) return true;
    return state.actions.cancel.justPressed;
  }

  public sprites(state: InputState): RenderSprite[] {
    const hover = state.pointer.inside && insideBackButton(state.pointer.x, state.pointer.y);
    const text = this.textCache.getOrCreate('menu-back', LABEL, RECT.w, RECT.h, { styles: style([255, 255, 255]) });
    const shadow = this.textCache.getOrCreate('menu-back-shadow', LABEL, RECT.w, RECT.h, { styles: style([10, 20, 35]) });
    const base: RenderSprite = {
      spriteNum: 900,
      texture: text,
      locH: RECT.x,
      locV: RECT.y,
      width: RECT.w,
      height: RECT.h,
      locZ: 900,
      rotation: 0,
      flipH: false,
      flipV: false,
      blend: hover ? 100 : 75,
      ink: DIRECTOR_INK.COPY,
      quad: null,
    };
    return [
      { ...base, spriteNum: 899, locZ: 899, texture: shadow, locH: RECT.x + 1.5, locV: RECT.y + 1.5, blend: 60 },
      base,
    ];
  }
}
