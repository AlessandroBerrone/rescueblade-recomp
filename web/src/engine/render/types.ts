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
  /** The same down its height; with a repeating picture it may go past 0..1. */
  readonly vSpan?: readonly [number, number];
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
  /** How much it is lit from the side as a solid shape, 0..1. */
  readonly relief?: number;
  /** How much its lower part darkens toward the ground, 0..1. */
  readonly contact?: number;
  /** Ground tiles: 1 land, 2 sea; negative for the far row. */
  readonly ground?: number;
  /** Quads only: the picture's shadow on the ground, or its mirror image on the water. */
  readonly cast?: 'shadow' | 'mirror';
  /** Light or weather over the scene: just its picture, drawn the quick way. */
  readonly plain?: boolean;
  /** Light only: brightens what is behind it, black adds nothing. */
  readonly screen?: boolean;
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
  readonly sun: SunLight;
  /** Light and dark patches on the ground, and how much darker it is close by. */
  readonly ground: { readonly patches: number; readonly falloff: number };
  /** Where the sun, moon or a bolt lights a path on the water. */
  readonly glint: { readonly x: number; readonly width: number; readonly power: number } | null;
  /** Contrast, colour and darker corners, 0..1. */
  readonly grade: number;
  /** Clock and scroll of the ground, for what moves with them. */
  readonly ticks: number;
  readonly world: number;
}

/** The light that gives things their shape. */
export interface SunLight {
  /** Toward the light: x right, y down, z to the viewer. */
  readonly dir: readonly [number, number, number];
  /** Added on the sides turned to it. */
  readonly key: readonly [number, number, number];
  /** Colour of the sides turned away, and how dark they are. */
  readonly shade: readonly [number, number, number];
  readonly dark: number;
  /** Bright edge toward the light. */
  readonly rim: readonly [number, number, number];
}
