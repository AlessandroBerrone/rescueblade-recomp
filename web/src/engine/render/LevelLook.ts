import { FRONT_LAYER_Z } from './LevelScenery.ts';
import { DIRECTOR_INK, type LevelLight, type LevelLook, type Quad2D, type RenderSprite, type SunLight, type TextureEntry } from './types.ts';

/**
 * The light and air of a level in flight ("Level effects: Full", HD graphics only). Not in the
 * original, where every sprite is copied to the stage at full daylight whatever the sky:
 * - each sky gives its level an ambient colour, and a sun, moon or glow that lights things from
 *   one side (their shape is guessed from the outline), with cast shadows and reflections;
 * - fire, lightning, lava, beams and explosions light what is around them and glow;
 * - fire keeps its colours on a bright sky (its Lightest ink turned it pink there);
 * - things standing on the ground get a contact shadow, things in the sea a line of foam;
 * - a haze lies on the horizon.
 * It only works on the list of sprites to draw: the game's own sprites are never touched.
 */

export type SkyName = 'clear' | 'storm' | 'night' | 'arctic' | 'volcano' | 'deep' | 'tornado';
type Rgb = readonly [number, number, number];

interface SkyLook {
  tint: Rgb;
  /** How strongly fire and the like light the scene: little in daylight. */
  lights: number;
  bloom: number;
  haze: { color: string; blend: number } | null;
  sun: SunLight;
  /** The sun or moon itself: where it hangs, its halo's size, colour and strength, and its rays'. */
  disc?: { x: number; y: number; size: number; color: string; blend: number; rays: number; core?: number };
  /** Sideways and down, how far a shadow falls for each px of height; none under a cloudy sky. */
  shadow?: { x: number; y: number; blend: number };
  ground: LevelLook['ground'];
  /** Strength of the light's path on the water. */
  glint: number;
  grade: number;
}

export const SKY_LOOKS: Record<SkyName, SkyLook> = {
  clear: {
    tint: [1, 1, 1], lights: 0.12, bloom: 0.5, haze: { color: '#e4f1ff', blend: 60 },
    sun: { dir: [0.75, -0.62, 0.62], key: [0.72, 0.6, 0.36], shade: [0.72, 0.84, 1.1], dark: 0.5, rim: [0.5, 0.42, 0.24] },
    disc: { x: 418, y: 60, size: 560, color: '#ffe2a0', blend: 70, rays: 42, core: 62 },
    shadow: { x: -0.62, y: 0.4, blend: 68 }, ground: { patches: 0.2, falloff: 0.18 }, glint: 0.8, grade: 1,
  },
  storm: {
    tint: [0.78, 0.83, 0.95], lights: 0.75, bloom: 0.9, haze: { color: '#8f8c98', blend: 55 },
    sun: { dir: [-0.6, -0.7, 0.62], key: [0.38, 0.45, 0.55], shade: [0.75, 0.85, 1.1], dark: 0.46, rim: [0.28, 0.33, 0.42] },
    ground: { patches: 0.2, falloff: 0.32 }, glint: 0.42, grade: 1,
  },
  night: {
    tint: [0.5, 0.47, 0.68], lights: 1.5, bloom: 1, haze: { color: '#430610', blend: 60 },
    sun: { dir: [0.5, -0.7, 0.6], key: [0.42, 0.42, 0.6], shade: [0.75, 0.75, 1.15], dark: 0.45, rim: [0.3, 0.3, 0.46] },
    disc: { x: 380, y: 66, size: 380, color: '#6a6aa8', blend: 60, rays: 0 },
    shadow: { x: -0.6, y: 0.42, blend: 55 }, ground: { patches: 0.3, falloff: 0.42 }, glint: 0.4, grade: 0.8,
  },
  arctic: {
    tint: [1, 1, 1], lights: 0.12, bloom: 0.5, haze: { color: '#f3d3ff', blend: 50 },
    sun: { dir: [-0.8, -0.45, 0.6], key: [0.56, 0.42, 0.34], shade: [0.74, 0.8, 1.14], dark: 0.46, rim: [0.5, 0.36, 0.34] },
    disc: { x: 84, y: 150, size: 480, color: '#ffd9b4', blend: 66, rays: 30, core: 44 },
    shadow: { x: 0.95, y: 0.3, blend: 50 }, ground: { patches: 0.16, falloff: 0.26 }, glint: 0.6, grade: 0.9,
  },
  volcano: {
    tint: [0.76, 0.53, 0.5], lights: 0.9, bloom: 1, haze: { color: '#7a0c04', blend: 45 },
    sun: { dir: [0.1, 0.8, 0.6], key: [0.95, 0.34, 0.1], shade: [0.9, 0.75, 0.9], dark: 0.42, rim: [0.5, 0.17, 0.05] },
    ground: { patches: 0.16, falloff: 0.2 }, glint: 0, grade: 0.7,
  },
  deep: {
    tint: [0.66, 0.9, 0.92], lights: 0.8, bloom: 0.8, haze: null,
    sun: { dir: [-0.25, -0.85, 0.5], key: [0.42, 0.62, 0.58], shade: [0.7, 0.95, 1.05], dark: 0.5, rim: [0.2, 0.36, 0.34] },
    disc: { x: 190, y: -40, size: 0, color: '#9fe0d0', blend: 0, rays: 30 },
    ground: { patches: 0, falloff: 0 }, glint: 0, grade: 0.7,
  },
  tornado: {
    tint: [0.84, 0.86, 0.9], lights: 0.6, bloom: 0.7, haze: null,
    sun: { dir: [-0.4, -0.75, 0.62], key: [0.4, 0.42, 0.46], shade: [0.8, 0.86, 1.05], dark: 0.45, rim: [0.2, 0.22, 0.25] },
    ground: { patches: 0, falloff: 0 }, glint: 0, grade: 0.7,
  },
};

const range = (a: number, b: number): number[] => Array.from({ length: b - a + 1 }, (_, i) => a + i);
const keys = (cast: number, ...members: number[]): string[] => members.map((m) => `${cast}:${m}`);

/** The members drawn as the sky, in both games. */
const SKY_MEMBERS: Record<string, Record<string, SkyName>> = {
  rescueblade: { '3:44': 'clear', '3:94': 'storm', '3:138': 'night', '3:170': 'arctic', '3:213': 'volcano' },
  bermuda: { '3:44': 'clear', '3:94': 'storm', '3:153': 'deep', '3:217': 'tornado' },
};

const LEVEL_SKIES: Record<string, readonly SkyName[]> = {
  rescueblade: ['clear', 'clear', 'night', 'clear', 'storm', 'night', 'arctic', 'arctic', 'volcano'],
  bermuda: ['tornado', 'clear', 'storm', 'deep'],
};

/** The sky of a score section ("Level3"), to load it ahead. */
export function levelSkyName(gameId: string, section: string | null): SkyName | null {
  const m = /^Level(\d+)$/.exec(section ?? '');
  return (m && LEVEL_SKIES[gameId]?.[Number(m[1]) - 1]) || null;
}

export function skyOf(gameId: string, sprites: readonly RenderSprite[]): SkyName | null {
  for (const sp of sprites) {
    const sky = sp.member ? SKY_MEMBERS[gameId]?.[sp.member] : undefined;
    if (sky) return sky;
  }
  return null;
}

interface Emitter {
  color: Rgb;
  /** Reach of its light in stage px; 0 = it only glows. */
  radius: number;
  glow: number;
  /** Drawn as fire: over the scene, instead of keeping the brighter of the two. */
  fire?: boolean;
}

const FIRE: Emitter = { color: [1.15, 0.55, 0.18], radius: 230, glow: 1, fire: true };
const BOLT: Emitter = { color: [0.55, 0.5, 0.8], radius: 300, glow: 0.8 };
const ARC: Emitter = { color: [0.4, 0.55, 0.9], radius: 130, glow: 0.9 };
const FLASH: Emitter = { color: [1, 0.75, 0.4], radius: 110, glow: 0.9 };

const table = (rows: [string[], Emitter][]): Map<string, Emitter> => new Map(rows.flatMap(([ks, e]) => ks.map((k) => [k, e] as const)));

const EMITTERS: Record<string, Map<string, Emitter>> = {
  rescueblade: table([
    [keys(3, ...range(128, 137)), FIRE],
    [keys(3, 116), BOLT],
    [keys(3, 142), ARC],
    [keys(3, 210), { ...FLASH, radius: 200 }],
    [keys(3, 215), { ...FLASH, radius: 70 }],
    // Lava tiles: the ground itself, so they glow but do not stack up as lamps.
    [keys(2, 69, 70), { color: [0, 0, 0], radius: 0, glow: 0.8 }],
  ]),
  bermuda: table([
    [keys(3, ...range(128, 137)), FIRE],
    [keys(3, ...range(330, 339), 317), { ...FIRE, radius: 150 }],
    [keys(3, 116), BOLT],
    [keys(3, 142), ARC],
    [keys(3, 174), { color: [0.9, 0.2, 0.9], radius: 150, glow: 0.7 }],
    [keys(3, 210), { ...FLASH, radius: 200 }],
    [keys(3, 212, 219, 380), FLASH],
  ]),
};

/**
 * Members standing on the ground or floating: how wide they touch it, as a share of the bitmap,
 * and how far from its middle, where part of the picture sticks out (the tool box's spanner).
 */
type Foot = number | readonly [width: number, offset: number, foam?: boolean];
const TOOL_BOX: Foot = [0.72, -0.137];
const FOOT: Record<string, Record<string, Foot>> = {
  rescueblade: {
    '3:71': 0.55, '3:139': 0.55, '3:69': 1, '3:70': 1, '3:148': 0.9, '3:153': 1, '3:156': 0.95, '3:161': 1, '3:188': 1, '3:154': 0.95, '3:155': 0.95,
    '3:84': 0.95, '3:85': 1, '3:86': TOOL_BOX, '3:101': 0.95, '3:43': 0.86, '3:190': 0.95, '3:192': 0.95, '3:118': 0.95, '3:112': 0.95,
    '3:199': 1, '3:200': 1,
    // Water between the legs of the rig: only its mirror image.
    '3:107': [1, 0, false],
  },
  bermuda: {
    '3:71': 0.55, '3:139': 0.55, '3:69': 1, '3:70': 1, '3:84': 0.95, '3:85': 1, '3:86': TOOL_BOX, '3:101': 0.95,
    '3:193': 0.95, '3:206': 0.98, '3:205': 0.8, '3:343': 0.5, '3:344': 0.5, '3:345': 0.5, '3:346': 0.5, '3:347': 0.5,
  },
};

/** What the player must always make out keeps more of its own colours in the dark. */
const READABLE = 0.55;
const isPlayer = (sp: RenderSprite): boolean => sp.spriteNum === 4 || sp.spriteNum === 6 || sp.spriteNum === 7;
const PICKUPS = new Set(['3:84', '3:85', '3:86']);

const FRONT_Z = 2000;
const NEAR_Z = 1000;

/** Height of the near ground row's upper edge at x, and whether it is sea there. */
export interface Ground {
  y: number;
  sea: boolean;
}

export function groundAt(sprites: readonly RenderSprite[], x: number): Ground | null {
  for (const sp of sprites) {
    if (sp.locZ !== NEAR_Z || !sp.quad || !sp.member) continue;
    const [tl, tr] = sp.quad;
    if (x < tl.x || x >= tr.x || tr.x - tl.x < 1) continue;
    const [cast, member] = sp.member.split(':').map(Number);
    return { y: tl.y + ((x - tl.x) * (tr.y - tl.y)) / (tr.x - tl.x), sea: cast === 2 && (member <= 20 || (member >= 71 && member <= 88)) };
  }
  return null;
}

export interface LookTextures {
  contactShade(half: boolean): TextureEntry;
  foam(variant: number): TextureEntry;
  haze(color: string): TextureEntry;
  halo(color: string): TextureEntry;
  rays(): TextureEntry;
}

/** A piece of a strip on the ground: where it goes and which part of the picture it shows. */
interface StripPiece {
  quad: Quad2D;
  uSpan: readonly [number, number];
}

/**
 * A strip of width w around x lying on the near ground, from `up` above its line to `down` below.
 * It is cut where two tiles meet, so it follows the line exactly when the slope changes there:
 * off by a fraction of a pixel, the bare ground shows as a pale hairline.
 */
export function groundStrip(sprites: readonly RenderSprite[], x: number, w: number, up: number, down: number): StripPiece[] {
  const l = x - w / 2;
  const pieces: StripPiece[] = [];
  for (const sp of sprites) {
    if (sp.locZ !== NEAR_Z || !sp.quad || !sp.member) continue;
    const [tl, tr] = sp.quad;
    const a = Math.max(l, tl.x);
    const b = Math.min(l + w, tr.x);
    if (b <= a) continue;
    const at = (px: number): number => tl.y + ((px - tl.x) * (tr.y - tl.y)) / (tr.x - tl.x);
    pieces.push({
      quad: [{ x: a, y: at(a) - up }, { x: b, y: at(b) - up }, { x: b, y: at(b) + down }, { x: a, y: at(a) + down }],
      uSpan: [(a - l) / w, (b - l) / w],
    });
  }
  return pieces;
}

const FOAM_FRAMES = 4;
const FOAM_TICKS = 24;

/**
 * Adds the level's look to its sprites. `ticks` (30 a second) drives what flickers, `world` is
 * the ground's scroll; `cues` are the game's added effects (explosions, meters), drawn on top.
 */
export function applyLevelLook(
  gameId: string,
  sprites: readonly RenderSprite[],
  cues: readonly RenderSprite[],
  tex: LookTextures,
  ticks: number,
  world = 0,
): { sprites: RenderSprite[]; look: LevelLook } | null {
  const sky = skyOf(gameId, sprites);
  if (!sky) return null;
  const cfg = SKY_LOOKS[sky];
  const emitters = EMITTERS[gameId] ?? new Map<string, Emitter>();
  const feet = FOOT[gameId] ?? {};
  const lights: (LevelLight & { rank: number })[] = [];
  const out: RenderSprite[] = [];
  let extra = 0;
  let bolt: { x: number; blend: number } | null = null;
  const add = (sp: Partial<RenderSprite> & Pick<RenderSprite, 'texture' | 'locZ' | 'blend' | 'quad'>): void => {
    out.push({ spriteNum: 5000 + extra++, locH: 0, locV: 0, width: 0, height: 0, rotation: 0, flipH: false, flipV: false, ink: DIRECTOR_INK.COPY, ...sp });
  };
  const shine = (x: number, y: number, radius: number, color: Rgb, power: number): void => {
    // Off-stage lamps still light what is in view, as far as they reach.
    const off = Math.max(0, -140 - x, x - 652);
    if (off >= radius || power <= 0) return;
    lights.push({ x, y, radius, color: [color[0] * power, color[1] * power, color[2] * power], rank: power * (radius - off) });
  };

  for (const sp of sprites) {
    const key = sp.member ?? '';
    if (sp.hud || sp.locZ >= FRONT_Z || !sp.member || sp.text) {
      out.push(sp);
      continue;
    }
    if (SKY_MEMBERS[gameId]?.[key]) {
      out.push({ ...sp, glow: sky === 'volcano' ? 0.7 : 0 });
      continue;
    }
    const em = emitters.get(key);
    if (em) {
      out.push({ ...sp, glow: em.glow, ...(em.fire ? { fire: true } : {}), ...(em.radius ? {} : { lit: 1 }) });
      if (em === BOLT_OF[gameId] && sp.locH > -40 && sp.locH < 552) bolt = { x: sp.locH, blend: sp.blend / 100 };
      if (em.radius) {
        const flicker = em.fire ? 0.93 + 0.07 * Math.sin(ticks * 0.9 + sp.spriteNum * 2) : 1;
        const [cx, cy] = centre(sp);
        // Smoke and clouds behind a big fire catch its colour.
        if (em.fire && cfg.lights > 0.5) add({ texture: tex.halo('#8a2c0a'), quad: null, locH: cx, locV: cy, width: em.radius * 2.2, height: em.radius * 1.7, locZ: SUN_Z + 0.3, blend: 62 * flicker * (sp.blend / 100), screen: true, plain: true });
        shine(cx, em.fire ? cy + sp.height * 0.15 : cy, em.radius, em.color, cfg.lights * flicker * (sp.blend / 100));
      }
      continue;
    }
    // People are drawn with Background Transparent ink: they and the helicopters must stay readable.
    const readable = isPlayer(sp) || sp.ink === DIRECTOR_INK.BG_TRANSPARENT || PICKUPS.has(key);
    const foot = feet[key];
    // The big ships are keyed too, but they are scenery.
    // Undersea the ground and the bands fade into the water's own colour, which is not tinted.
    if (sky === 'deep' && (sp.quad || sp.width >= 512)) {
      out.push({ ...sp, lit: 0 });
      continue;
    }
    out.push({ ...sp, lit: readable && !(foot && sp.width > 100) ? READABLE : 1, ...shape(sp, key, foot !== undefined) });
    if (foot && sp.texture && !sp.quad) {
      const [width, offset, foam = true] = typeof foot === 'number' ? [foot, 0] : foot;
      const cx = centre(sp)[0] + offset * sp.width * (sp.flipH ? -1 : 1);
      const g = cx > -260 && cx < 772 ? groundAt(sprites, cx) : null;
      const bottom = bottomOf(sp);
      const gap = g ? g.y - bottom : 99;
      if (g && gap < 8) {
        const w = sp.width * width;
        const near = Math.min(1, (8 - Math.max(0, gap)) / 6);
        const laid = layOnGround(sprites, sp, cfg);
        if (laid) add({ ...laid, locZ: NEAR_Z + 0.5, blend: Math.round(laid.blend * near) });
        if (!foam) continue;
        if (g.sea) {
          const h = Math.min(11, 5 + w * 0.03);
          const phase = ticks / FOAM_TICKS + sp.spriteNum * 0.37;
          const frame = Math.floor(phase);
          const mix = phase - frame;
          for (const [f, a] of [[frame, 1 - mix], [frame + 1, mix]] as const) {
            for (const p of groundStrip(sprites, cx, w * 1.16, h * 0.55, h * 0.75)) add({ ...p, texture: tex.foam(((f % FOAM_FRAMES) + FOAM_FRAMES) % FOAM_FRAMES), locZ: NEAR_Z + 1, blend: Math.round(82 * near * a), lit: 1 });
          }
        } else {
          const h = Math.min(12, 5 + w * 0.05);
          const blend = Math.round((sky === 'night' || sky === 'volcano' ? 70 : 60) * near);
          const x = cx + Math.min(3, w * 0.05);
          for (const p of groundStrip(sprites, x, w * 1.2, h, h)) add({ ...p, texture: tex.contactShade(false), locZ: 49, blend });
          for (const p of groundStrip(sprites, x, w * 1.2, 0, h)) add({ ...p, texture: tex.contactShade(true), locZ: NEAR_Z + 1, blend });
        }
      }
    }
  }
  for (const sp of cues) {
    out.push(sp);
    if (sp.glow) shine(sp.locH, sp.locV, 60 + sp.width * 1.6, FIRE.color, cfg.lights * 0.35 * (sp.blend / 100));
  }
  if (sky === 'volcano') shine(256, 345, 340, [0.9, 0.28, 0.08], cfg.lights);
  if (cfg.haze) {
    add({ texture: tex.haze(cfg.haze.color), quad: null, locH: 256, locV: 249, width: 512, height: 80, locZ: 3.5, blend: cfg.haze.blend });
  }
  const d = cfg.disc;
  if (d) {
    const at = (size: number, texture: TextureEntry, blend: number, locZ: number, rotation = 0) =>
      add({ texture, quad: null, locH: d.x, locV: d.y, width: size, height: size, locZ, blend, rotation, screen: true, plain: true });
    if (d.size) at(d.size, tex.halo(d.color), d.blend, SUN_Z);
    if (d.core) at(d.core * 2.6, tex.halo('#fff6dc'), 100, SUN_Z + 0.01);
    if (d.rays) {
      // Undersea they fall in front of everything, elsewhere they stay in the sky.
      at(1000, tex.rays(), d.rays, sky === 'deep' ? FRONT_LAYER_Z - 20 : SUN_Z + 0.02, ticks * 0.02);
    }
  }
  lights.sort((a, b) => b.rank - a.rank);
  const flash = bolt as { x: number; blend: number } | null;
  const glint = !cfg.glint ? null
    : flash ? { x: flash.x, width: 70, power: cfg.glint * 1.6 * flash.blend }
    : { x: d?.x ?? 150, width: d ? 46 : 130, power: cfg.glint };
  const { tint, bloom, sun, ground, grade } = cfg;
  return { sprites: out, look: { tint, lights: lights.slice(0, MAX_LIGHTS), bloom, sun, ground, glint, grade, ticks, world } };
}

export const MAX_LIGHTS = 8;

const BOLT_OF: Record<string, Emitter | undefined> = { rescueblade: EMITTERS.rescueblade.get('3:116'), bermuda: EMITTERS.bermuda.get('3:116') };
/** Behind the clouds' front layers and the ranges, in front of the still sky. */
const SUN_Z = 1.05;

/** Shadows, drops, steam and panes: nothing with a side to light. */
const FLAT_INKS: ReadonlySet<number> = new Set([DIRECTOR_INK.MASK, DIRECTOR_INK.ADD, DIRECTOR_INK.ADD_PIN, DIRECTOR_INK.LIGHTEST]);
const FLAT = new Set(['3:49', '3:72']);

/** How a sprite takes the light from the side: ground tiles by their pattern, things by their shape. */
function shape(sp: RenderSprite, key: string, standing: boolean): Partial<RenderSprite> {
  const [cast, member] = key.split(':').map(Number);
  if (sp.quad) {
    if (cast !== 2) return {};
    const sea = (member <= 20 || (member >= 24 && member <= 63) || (member >= 71 && member <= 88)) ? 2 : 1;
    return { ground: sp.locZ === NEAR_Z ? sea : -sea };
  }
  if (cast !== 3 || sp.width >= 512 || sp.width < 5 || FLAT.has(key) || FLAT_INKS.has(sp.ink) || sp.blend < 60) return {};
  const small = sp.width < 20 && sp.height < 24;
  return { relief: small ? 0.45 : isPlayer(sp) ? 0.75 : 1, contact: standing ? 1 : 0 };
}

/** The shadow of something standing on land, or its mirror image in the water, from the ground line down. */
function layOnGround(sprites: readonly RenderSprite[], sp: RenderSprite, cfg: SkyLook): (Partial<RenderSprite> & { quad: Quad2D; blend: number; texture: TextureEntry }) | null {
  const t = sp.texture;
  if (!t || Math.abs(sp.rotation) > 1 || sp.height < 8) return null;
  const x0 = centre(sp)[0] - sp.width / 2;
  const x1 = x0 + sp.width;
  const a = groundAt(sprites, x0);
  const b = groundAt(sprites, x1);
  const mid = groundAt(sprites, (x0 + x1) / 2);
  if (!mid) return null;
  const ya = a?.y ?? mid.y;
  const yb = b?.y ?? mid.y;
  const bottom = bottomOf(sp);
  const tall = Math.min(sp.height, mid.y - (bottom - sp.height));
  if (tall < 4) return null;
  const vSpan: [number, number] = [1 - (sp.height - tall) / sp.height, 0];
  const uSpan: [number, number] = sp.flipH ? [1, 0] : [0, 1];
  const { ink, keyColor, maskTexture, blend } = sp;
  const picture = { texture: t, ink, keyColor, maskTexture, uSpan, vSpan };
  if (mid.sea) {
    const down = tall * 0.8;
    return { ...picture, cast: 'mirror', blend: blend * 0.42, quad: [{ x: x0, y: ya }, { x: x1, y: yb }, { x: x1, y: yb + down }, { x: x0, y: ya + down }] };
  }
  const s = cfg.shadow;
  if (!s) return null;
  const dx = tall * s.x;
  const dy = tall * s.y;
  return { ...picture, cast: 'shadow', blend: (blend * s.blend) / 100, quad: [{ x: x0, y: ya }, { x: x1, y: yb }, { x: x1 + dx, y: yb + dy }, { x: x0 + dx, y: ya + dy }] };
}

/** Middle of an upright sprite's picture. */
function centre(sp: RenderSprite): [number, number] {
  const t = sp.texture;
  if (!t || !t.width || !t.height) return [sp.locH, sp.locV];
  const dx = (0.5 - t.regX / t.width) * sp.width * (sp.flipH ? -1 : 1);
  return [sp.locH + dx, sp.locV + (0.5 - t.regY / t.height) * sp.height];
}

function bottomOf(sp: RenderSprite): number {
  const t = sp.texture!;
  return sp.locV + (1 - t.regY / t.height) * sp.height;
}
