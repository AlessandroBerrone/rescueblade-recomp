import { DIRECTOR_INK, type LevelLight, type LevelLook, type Quad2D, type RenderSprite, type TextureEntry } from './types.ts';

/**
 * The light and air of a level in flight ("Level effects: Full", HD graphics only). Not in the
 * original, where every sprite is copied to the stage at full daylight whatever the sky:
 * - each sky gives its level an ambient colour;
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
}

export const SKY_LOOKS: Record<SkyName, SkyLook> = {
  clear: { tint: [1, 1, 1], lights: 0.12, bloom: 0.5, haze: { color: '#e4f1ff', blend: 60 } },
  storm: { tint: [0.74, 0.78, 0.88], lights: 0.75, bloom: 0.9, haze: { color: '#8f8c98', blend: 55 } },
  night: { tint: [0.44, 0.42, 0.62], lights: 1, bloom: 1, haze: { color: '#430610', blend: 60 } },
  arctic: { tint: [1, 1, 1], lights: 0.12, bloom: 0.5, haze: { color: '#f3d3ff', blend: 50 } },
  volcano: { tint: [0.72, 0.5, 0.47], lights: 0.9, bloom: 1, haze: { color: '#7a0c04', blend: 45 } },
  deep: { tint: [0.66, 0.9, 0.92], lights: 0.8, bloom: 0.8, haze: null },
  tornado: { tint: [0.84, 0.86, 0.9], lights: 0.6, bloom: 0.7, haze: null },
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
type Foot = number | readonly [width: number, offset: number];
const TOOL_BOX: Foot = [0.72, -0.137];
const FOOT: Record<string, Record<string, Foot>> = {
  rescueblade: {
    '3:71': 0.55, '3:139': 0.55, '3:69': 1, '3:70': 1, '3:148': 0.9, '3:153': 1, '3:156': 0.95, '3:161': 1, '3:188': 1, '3:154': 0.95, '3:155': 0.95,
    '3:84': 0.95, '3:85': 1, '3:86': TOOL_BOX, '3:101': 0.95, '3:43': 0.86, '3:190': 0.95, '3:192': 0.95, '3:118': 0.95, '3:112': 0.95,
    '3:199': 1, '3:200': 1,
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
 * Adds the level's look to its sprites. `seconds30` counts ticks (30 a second) for what
 * flickers; `cues` are the game's added effects (explosions, meters), drawn on top.
 */
export function applyLevelLook(
  gameId: string,
  sprites: readonly RenderSprite[],
  cues: readonly RenderSprite[],
  tex: LookTextures,
  ticks: number,
): { sprites: RenderSprite[]; look: LevelLook } | null {
  const sky = skyOf(gameId, sprites);
  if (!sky) return null;
  const cfg = SKY_LOOKS[sky];
  const emitters = EMITTERS[gameId] ?? new Map<string, Emitter>();
  const feet = FOOT[gameId] ?? {};
  const lights: (LevelLight & { rank: number })[] = [];
  const out: RenderSprite[] = [];
  let extra = 0;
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
      if (em.radius) {
        const flicker = em.fire ? 0.93 + 0.07 * Math.sin(ticks * 0.9 + sp.spriteNum * 2) : 1;
        const [cx, cy] = centre(sp);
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
    out.push({ ...sp, lit: readable && !(foot && sp.width > 100) ? READABLE : 1 });
    if (foot && sp.texture && !sp.quad) {
      const [width, offset] = typeof foot === 'number' ? [foot, 0] : foot;
      const cx = centre(sp)[0] + offset * sp.width * (sp.flipH ? -1 : 1);
      const g = cx > -260 && cx < 772 ? groundAt(sprites, cx) : null;
      const bottom = bottomOf(sp);
      const gap = g ? g.y - bottom : 99;
      if (g && gap < 8) {
        const w = sp.width * width;
        const near = Math.min(1, (8 - Math.max(0, gap)) / 6);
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
  lights.sort((a, b) => b.rank - a.rank);
  return { sprites: out, look: { tint: cfg.tint, lights: lights.slice(0, MAX_LIGHTS), bloom: cfg.bloom } };
}

export const MAX_LIGHTS = 8;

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
