import type { InputState } from '../engine/input/types.ts';
import type { TextStyles } from '../engine/render/textLayout.ts';
import type { TextTextureCache } from '../engine/render/TextTextureCache.ts';
import { DIRECTOR_INK, type RenderSprite } from '../engine/render/types.ts';
import type { FrameLabelEntry } from '../engine/assets/AssetLoader.ts';

/** Written like the game's own back button ("<< BACK" on the mission briefings). */
const LABEL = '<< TITLE SELECTION';
/** Top left of the level menu: only the helicopter's tail is there, no menu item. */
/** Ends before CHOOSE SCENARIO (x 196) on RescueBlade's menu. */
const RECT = { x: 8, y: 6, w: 180, h: 30 };
const STYLE: TextStyles = {
  runs: [{ start: 0, font: 'Agency FB Bold *', size: 28, ascent: 27, descent: 6, color: [255, 255, 255] }],
  paras: [{ start: 0, align: 'left', lineSpacing: 30 }],
};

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
 * A back button on the level menu of either game, styled like the game's own "<< BACK"
 * (Agency FB, white, half-faded until the pointer is over it, as HiLightRollover does).
 * Clicking it, Esc / B, or A / Enter with the menu cursor on it, goes back to the split start screen.
 */
export class MenuBackButton {
  constructor(private readonly textCache: TextTextureCache) {}

  /** True when the player asked to go back this frame. */
  /** `focused`: the gamepad / arrow-key cursor is on this button (A / Enter presses it). */
  public pressed(state: InputState, focused = false): boolean {
    const p = state.pointer;
    if (p.inside && p.justReleased && insideBackButton(p.x, p.y)) return true;
    if (focused && state.actions.confirm.justPressed) return true;
    return state.actions.cancel.justPressed;
  }

  public sprites(state: InputState, focused = false): RenderSprite[] {
    const hover = focused || (state.pointer.inside && insideBackButton(state.pointer.x, state.pointer.y));
    return [
      {
        spriteNum: 900,
        texture: this.textCache.getOrCreate('menu-back', LABEL, RECT.w, RECT.h, { styles: STYLE }),
        locH: RECT.x,
        locV: RECT.y,
        width: RECT.w,
        height: RECT.h,
        locZ: 900,
        rotation: 0,
        flipH: false,
        flipV: false,
        blend: hover ? 100 : 50,
        ink: DIRECTOR_INK.COPY,
        quad: null,
      },
    ];
  }
}
