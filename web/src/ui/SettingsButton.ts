import { withoutInputEdges } from '../engine/input/edges.ts';
import type { InputState } from '../engine/input/types.ts';
import type { TextStyles } from '../engine/render/textLayout.ts';
import type { TextTextureCache } from '../engine/render/TextTextureCache.ts';
import { DIRECTOR_INK, type RenderSprite } from '../engine/render/types.ts';
import { inside, STAGE_W, type Rect } from './canvasKit.ts';

/** On the console-style screens: a pill at the right end of the top bar. */
export const SETTINGS_PILL: Rect = { x: STAGE_W - 14 - 84, y: 7, w: 84, h: 20 };
/** With original graphics: written like "<< TITLE SELECTION", in the bottom left corner, where both
 *  games' screens only have sky. */
const LABEL_RECT: Rect = { x: 8, y: 298, w: 110, h: 30 };
const STYLE: TextStyles = {
  runs: [{ start: 0, font: 'Agency FB Bold *', size: 28, ascent: 27, descent: 6, color: [255, 255, 255] }],
  paras: [{ start: 0, align: 'left', lineSpacing: 30 }],
};

/** SETTINGS on the start screen, and on the level menus with original graphics. */
export class SettingsButton {
  private focus = false;
  private lastPointer = { x: -1, y: -1 };

  constructor(private readonly textCache: TextTextureCache) {}

  public get focused(): boolean {
    return this.focus;
  }

  /**
   * On the start screen up / down move to the button and away, left / right go back to the
   * games. Returns whether it was pressed, and the input left for the screen below.
   */
  public updateOnTitle(state: InputState, console: boolean): { pressed: boolean; rest: InputState } {
    const p = state.pointer;
    const a = state.actions;
    const hover = p.inside && inside(console ? SETTINGS_PILL : LABEL_RECT, p.x, p.y);
    const moved = p.x !== this.lastPointer.x || p.y !== this.lastPointer.y;
    this.lastPointer = { x: p.x, y: p.y };
    if (moved || p.justPressed) this.focus = hover;
    if (a.up.justPressed || a.down.justPressed) this.focus = !this.focus;
    else if (a.left.justPressed || a.right.justPressed) this.focus = false;

    const pressed = (hover && p.justReleased) || (this.focus && (a.confirm.justPressed || a.action.justPressed));
    if (pressed) this.focus = false;
    if (!pressed && !hover && !this.focus) return { pressed, rest: state };
    return { pressed, rest: { ...withoutInputEdges(state), pointer: { ...p, inside: false, isDown: false, justPressed: false, justReleased: false } } };
  }

  /** On the original level menu, whose cursor (gMenuFocus) also reaches the button. */
  public pressedOnMenu(state: InputState, focused: boolean): boolean {
    const p = state.pointer;
    if (p.inside && p.justReleased && inside(LABEL_RECT, p.x, p.y)) return true;
    return focused && state.actions.confirm.justPressed;
  }

  public labelSprite(state: InputState, focused: boolean): RenderSprite {
    const p = state.pointer;
    const lit = focused || (p.inside && inside(LABEL_RECT, p.x, p.y));
    return {
      spriteNum: 901,
      texture: this.textCache.getOrCreate('settings-button', 'SETTINGS', LABEL_RECT.w, LABEL_RECT.h, { styles: STYLE }),
      locH: LABEL_RECT.x,
      locV: LABEL_RECT.y,
      width: LABEL_RECT.w,
      height: LABEL_RECT.h,
      locZ: 901,
      rotation: 0,
      flipH: false,
      flipV: false,
      blend: lit ? 100 : 50,
      ink: DIRECTOR_INK.COPY,
      quad: null,
    };
  }
}
