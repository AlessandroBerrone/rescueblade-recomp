import type { GameId } from '../engine/assets/AssetLoader.ts';
import { withoutInputEdges } from '../engine/input/edges.ts';
import type { InputState } from '../engine/input/types.ts';
import { DIRECTOR_INK, type RenderSprite, type TextureEntry } from '../engine/render/types.ts';
import type { TextStyles } from '../engine/render/textLayout.ts';
import type { TextTextureCache } from '../engine/render/TextTextureCache.ts';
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

const FONT = 'Agency FB Bold *';
const WHITE = [255, 255, 255] as const;
const SKY = [153, 212, 255] as const;
const SHADOW = [10, 20, 35] as const;
const CLICK = 'Click to Start';

/**
 * Title in the type of Bermuda's start screen: a small white line (empty keeps its room,
 * so both halves line up), two 48 px white lines, then the light blue prompt.
 */
export function titleText(kicker: string, line1: string, line2: string): { text: string; styles: TextStyles } {
  const top = kicker || ' ';
  const bigStart = top.length + 1;
  const bigEnd = bigStart + line1.length + 1 + line2.length;
  const click = bigEnd + 1;
  return {
    text: `${top}\n${line1}\n${line2}\n${CLICK}\n`,
    styles: {
      runs: [
        { start: 0, font: FONT, size: 18, ascent: 17, descent: 4, color: WHITE },
        { start: top.length, font: FONT, size: 48, ascent: 46, descent: 10, color: WHITE },
        { start: bigEnd, font: FONT, size: 12, ascent: 12, descent: 2, color: SKY },
        { start: click, font: FONT, size: 18, ascent: 17, descent: 4, color: SKY },
      ],
      paras: [
        { start: 0, align: 'center', lineSpacing: 27 },
        { start: bigStart, align: 'center', lineSpacing: 49 },
        { start: click, align: 'center', lineSpacing: 20 },
      ],
    },
  };
}

/** Both titles get the same size, lines and height, so the halves mirror each other. */
const TITLES: Record<GameId, { text: string; styles: TextStyles }> = {
  rescueblade: titleText('', 'RESCUE', 'BLADE'),
  bermuda: titleText('RescueBlade', 'BERMUDA', 'TRIANGLE'),
};
const TITLE_TOP = 2;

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
    private readonly textCache: TextTextureCache,
    initial: GameId = 'rescueblade',
  ) {
    this.selected = initial;
  }

  public setSmoothMotion(on: boolean): void {
    this.runtimes.rescueblade.smoothMotion = on;
    this.runtimes.bermuda.smoothMotion = on;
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
      if (sp.spriteNum === TITLE_SPRITE) out.push(...this.title('bermuda', sp, 40));
      else if (UFO_SPRITES.has(sp.spriteNum)) out.push({ ...sp, locH: sp.locH + UFO_SHIFT.x, locV: sp.locV + UFO_SHIFT.y });
      else out.push(sp);
    }
    const rbTitle = rescue.find((sp) => sp.spriteNum === TITLE_SPRITE);
    if (rbTitle) out.push(...this.title('rescueblade', rbTitle, 50));

    const fade = Math.min(1, (out.find((s) => s.spriteNum === BG_SPRITE)?.blend ?? 0) / 100);
    // Twice as wide as a half, reaching past the stage edge: on a widened screen the
    // dimmed half runs all the way to the side.
    out.push(this.overlay(60, this.textures.shade, this.selected === 'rescueblade' ? HALF : -HALF, 0, STAGE_W, STAGE_H, 45 * fade));
    out.push(this.overlay(61, this.textures.line, HALF - 1, 0, 2, STAGE_H, 70 * fade));
    return out;
  }

  /**
   * A game's title, redrawn in the shared layout over a soft dark copy of itself, so it
   * reads over the helicopter as well as over the sky. It keeps its sprite's fade and ink.
   */
  private title(game: GameId, sp: RenderSprite, z: number): RenderSprite[] {
    const { text, styles } = TITLES[game];
    const shadowStyles: TextStyles = { ...styles, runs: styles.runs.map((r) => ({ ...r, color: SHADOW })) };
    const texture = this.textCache.getOrCreate(`split-title:${game}`, text, sp.width, sp.height, { styles });
    const shadow = this.textCache.getOrCreate(`split-title-shadow:${game}`, text, sp.width, sp.height, { styles: shadowStyles });
    const base = {
      ...sp,
      locH: titleLocH(game, sp.width),
      locV: TITLE_TOP,
      height: Math.max(sp.height, this.textCache.heightOf(texture)),
    };
    return [
      { ...base, spriteNum: z, locZ: z, texture: shadow, locH: base.locH + 1.5, locV: base.locV + 1.5, blend: sp.blend * 0.6 },
      { ...base, spriteNum: z + 1, locZ: z + 1, texture },
    ];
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
