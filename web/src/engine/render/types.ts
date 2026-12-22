export interface Point2D {
  x: number;
  y: number;
}

/** [TL, TR, BR, BL] in stage coordinates (512x330). */
export type Quad2D = readonly [Point2D, Point2D, Point2D, Point2D];

export const DIRECTOR_INK = {
  COPY: 0,
  MATTE: 8,
  MASK: 9,
  ADD_PIN: 33,
  ADD: 34,
  BG_TRANSPARENT: 36,
  /** Director ink 37: per channel max(sprite, stage). Used by flames, snow and glows. */
  LIGHTEST: 37,
} as const;

export interface TextureEntry {
  readonly texture: WebGLTexture;
  readonly width: number;
  readonly height: number;
  readonly regX: number;
  readonly regY: number;
  readonly hasAlpha: boolean;
  /** Upscaled bitmap from the HD graphics set: width/height/reg are still the member's own. */
  readonly hd?: boolean;
  /**
   * Redrawn HD art that carries its own transparency (hd.json "alpha": true): keying inks
   * draw it as Copy instead of keying white out of it.
   */
  readonly ownAlpha?: boolean;
  /**
   * Draws the bitmap this many times larger around its registration point (default 1). Only
   * the picture grows: the sprite's rect, and so the game's collisions, stay the member's own.
   */
  readonly drawScale?: number;
}

export interface RenderSprite {
  readonly spriteNum: number;
  readonly texture: TextureEntry | null;
  readonly maskTexture?: TextureEntry | null;
  readonly locH: number;
  readonly locV: number;
  readonly width: number;
  readonly height: number;
  readonly locZ: number;
  readonly rotation: number;
  readonly flipH: boolean;
  readonly flipV: boolean;
  readonly blend: number;
  readonly ink: number;
  /** Colour keyed out by Background Transparent / Matte ink (RGB 0..255). Defaults to white. */
  readonly keyColor?: readonly [number, number, number];
  readonly quad: Quad2D | null;
  /**
   * Quads only, HD art only: extends the quad's top edge up by this many stage px and
   * fades it in over that strip, so the edge blends into what lies above it.
   */
  readonly featherTopPx?: number;
  /** Shows only this part of the picture across the sprite's width (0..1 = all of it). */
  readonly uSpan?: readonly [number, number];
  readonly visible?: boolean;
  /** Heads-up display: kept in its own proportions, pinned to its screen edge, when the picture is widened. */
  readonly hud?: boolean;
  /** Cast member drawn ("3:44"), for the level's look; unset on sprites the shell adds. */
  readonly member?: string;
  /** The member is a text. */
  readonly text?: boolean;
  // The rest is set by LevelLook / LevelSky and only read when a look is drawn.
  /** How much of the level's ambient colour it takes, 0..1 (lights reach it fully); unset = not lit. */
  readonly lit?: number;
  /** Share of the level's lights that shows on it, for the clouds: no ambient colour. */
  readonly skyLit?: number;
  /** How strongly its bright parts glow, 0..1. */
  readonly glow?: number;
  /** Fire: black is transparent, and its colours cover what is behind. */
  readonly fire?: boolean;
  /** Spans the whole view: stage x of the picture's left end, and its width in stage px. */
  readonly panorama?: { readonly offset: number; readonly period: number };
}

export interface LevelLight {
  readonly x: number;
  readonly y: number;
  readonly radius: number;
  readonly color: readonly [number, number, number];
}

/** Light of a whole level, see LevelLook.ts. */
export interface LevelLook {
  readonly tint: readonly [number, number, number];
  readonly lights: readonly LevelLight[];
  /** Strength of the glow around bright things. */
  readonly bloom: number;
}
