import type { GameId } from '../engine/assets/AssetLoader.ts';
import { withoutInputEdges } from '../engine/input/edges.ts';
import type { InputState } from '../engine/input/types.ts';
import { DIRECTOR_INK, type RenderSprite, type TextureEntry } from '../engine/render/types.ts';
import type { MovieRuntime } from '../engine/runtime/MovieRuntime.ts';

const STAGE_W = 512;
const STAGE_H = 330;
const HALF = STAGE_W / 2;

/** Bermuda's start-screen sprites: 1 helicopter, 2 title text, 4-7 dinosaur, 10-13 UFO. */
const BG_SPRITE = 1;
const TITLE_SPRITE = 2;
const UFO_SPRITES = new Set([10, 11, 12, 13]);
/** The UFO sits over the left edge in Bermuda; on the split screen it moves to Bermuda's half. */
const UFO_SHIFT = { x: 246, y: 16 };

/** Which half of the split title a stage x falls in. */
export function gameAtX(x: number): GameId {
  return x < HALF ? 'rescueblade' : 'bermuda';
}

/** Centres a title text box (left-anchored, `width` wide) in its half of the stage. */
export function titleLocH(game: GameId, width: number): number {
  const centre = game === 'rescueblade' ? HALF / 2 : HALF + HALF / 2;
  return Math.round(centre - width / 2);
}

export interface SplitTitleTextures {
  /** Solid black, used to dim the half that is not selected. */
  shade: TextureEntry;
  /** Solid white, for the line between the halves. */
  line: TextureEntry;
}

/**
 * The start screen of both games at once: the helicopter behind, RescueBlade's title on
 * the left half and Bermuda Triangle's (with its UFO and dinosaur) on the right. Both
 * games' own start screens keep running underneath, so their fade-ins and text styles
 * are the original ones; this only lays their sprites out side by side.
 *
 * Mouse/touch: pointing at a half selects it, clicking it starts that game.
 * Keyboard/gamepad: left/right select, Enter/Space/A start.
 */
export class SplitTitle {
  private selected: GameId;
  private lastPointer = { x: -1, y: -1 };

  constructor(
    private readonly runtimes: Record<GameId, MovieRuntime>,
    private readonly textures: SplitTitleTextures,
    initial: GameId = 'rescueblade',
  ) {
    this.selected = initial;
  }

  public runtimeOf(game: GameId): MovieRuntime {
    return this.runtimes[game];
  }

  public get bgColor(): readonly [number, number, number] {
    return this.runtimes.bermuda.bundle.manifest.stage.bgColor;
  }

  public get selection(): GameId {
    return this.selected;
  }

  /** Advances both start screens; returns the game the player picked, if any. */
  public update(dtSec: number, state: InputState): GameId | null {
    // The games must not see the clicks: their start screens would jump to their menus.
    const quiet: InputState = {
      ...withoutInputEdges(state),
      pointer: { ...state.pointer, inside: false, isDown: false, justPressed: false, justReleased: false },
    };
    this.runtimes.rescueblade.updateFixedTimestep(dtSec, quiet);
    this.runtimes.bermuda.updateFixedTimestep(dtSec, quiet);

    const ptr = state.pointer;
    // Selection follows the pointer only when it moves, so the arrow keys still work
    // while the mouse rests over one half.
    const moved = ptr.x !== this.lastPointer.x || ptr.y !== this.lastPointer.y;
    this.lastPointer = { x: ptr.x, y: ptr.y };
    if (ptr.inside && (moved || ptr.justPressed || ptr.isDown)) this.selected = gameAtX(ptr.x);
    if (ptr.inside && ptr.justReleased) return gameAtX(ptr.x);

    const a = state.actions;
    if (a.left.justPressed) this.selected = 'rescueblade';
    if (a.right.justPressed) this.selected = 'bermuda';
    if (a.confirm.justPressed || a.action.justPressed) return this.selected;
    return null;
  }

  public sprites(): RenderSprite[] {
    const bermuda = this.runtimes.bermuda.toRenderSprites();
    const rescue = this.runtimes.rescueblade.toRenderSprites();
    const out: RenderSprite[] = [];

    for (const sp of bermuda) {
      if (sp.spriteNum === BG_SPRITE) out.push(sp);
      else if (sp.spriteNum === TITLE_SPRITE) out.push({ ...sp, locH: titleLocH('bermuda', sp.width) });
      else if (UFO_SPRITES.has(sp.spriteNum)) out.push({ ...sp, locH: sp.locH + UFO_SHIFT.x, locV: sp.locV + UFO_SHIFT.y });
      else out.push(sp);
    }
    const rbTitle = rescue.find((sp) => sp.spriteNum === TITLE_SPRITE);
    if (rbTitle) out.push({ ...rbTitle, spriteNum: 50, locZ: 50, locH: titleLocH('rescueblade', rbTitle.width) });

    const fade = Math.min(1, (out.find((s) => s.spriteNum === BG_SPRITE)?.blend ?? 0) / 100);
    out.push(this.overlay(60, this.textures.shade, this.selected === 'rescueblade' ? HALF : 0, 0, HALF, STAGE_H, 45 * fade));
    out.push(this.overlay(61, this.textures.line, HALF - 1, 0, 2, STAGE_H, 70 * fade));
    return out;
  }

  private overlay(num: number, texture: TextureEntry, x: number, y: number, w: number, h: number, blend: number): RenderSprite {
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
