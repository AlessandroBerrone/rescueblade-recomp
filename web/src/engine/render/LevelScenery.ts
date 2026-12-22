import type { SkyName } from './LevelLook.ts';
import { DIRECTOR_INK, type RenderSprite, type TextureEntry } from './types.ts';

/**
 * What stands between the near row of objects and the sky, and in front of them, in the levels
 * in flight. Not in the original, where nothing fills that gap. The pictures come from
 * scripts/render_level_scenery.py: ranges on the horizon that repeat and scroll slower than the
 * ground, and small pieces on the lower edge of the near ground, which moves faster than the row
 * the game is played on. Rain, snow and embers fall in front of it all.
 */
export interface Range {
  file: string;
  height: number;
  /** Share of the ground's speed. */
  depth: number;
  /** Moves the range along, so levels that share it start with another stretch. */
  start?: number;
}

export type Weather = 'rain' | 'snow' | 'embers' | 'bubbles';

export interface Scenery {
  ranges: readonly Range[];
  /** Pieces for the land close by: file, size in stage px. */
  pieces: readonly { file: string; width: number; height: number }[];
  weather?: Weather;
  /** Stage x of the lighthouse in a range, and its lamp's height above the horizon. */
  lamp?: { range: number; x: number; y: number };
}

const LOOP = 1024;
const HORIZON = 250.5;

const grass = [{ file: 'fg_grass', width: 90, height: 40 }, { file: 'fg_grass_b', width: 70, height: 30 }];
const ice = [{ file: 'fg_ice', width: 84, height: 34 }];

const isles = (start: number): Range[] => [
  { file: 'isles_far', height: 66, depth: 0.05, start },
  { file: 'isles', height: 38, depth: 0.11, start: start * 1.7 },
];
const plant: Range[] = [{ file: 'plant_far', height: 96, depth: 0.06 }, { file: 'plant', height: 62, depth: 0.13 }];
const cliffs: Scenery = {
  ranges: [{ file: 'cliffs_far', height: 84, depth: 0.06 }, { file: 'cliffs', height: 76, depth: 0.12 }],
  pieces: grass,
  weather: 'rain',
  lamp: { range: 1, x: 300, y: 69 },
};

/** By game and level. */
export const SCENERY: Record<string, readonly Scenery[]> = {
  rescueblade: [
    { ranges: isles(0), pieces: grass },
    { ranges: isles(-420), pieces: grass },
    { ranges: [{ file: 'night_hills', height: 58, depth: 0.07 }], pieces: grass, weather: 'embers' },
    { ranges: [{ ...isles(-160)[0] }, { file: 'rigs', height: 44, depth: 0.1 }], pieces: grass },
    cliffs,
    { ranges: plant, pieces: [{ file: 'fg_pipe', width: 100, height: 36 }, { file: 'fg_fence', width: 100, height: 44 }], weather: 'embers' },
    { ranges: [{ file: 'peaks_far', height: 92, depth: 0.05 }, { file: 'peaks', height: 50, depth: 0.11 }], pieces: ice, weather: 'snow' },
    { ranges: [{ file: 'peaks_far', height: 92, depth: 0.05, start: -500 }, { file: 'bergs', height: 40, depth: 0.12 }], pieces: ice, weather: 'snow' },
    { ranges: [{ file: 'spires', height: 46, depth: 0.12 }], pieces: [{ file: 'fg_rock', width: 84, height: 34 }], weather: 'embers' },
  ],
  bermuda: [
    { ranges: [], pieces: [] },
    { ranges: isles(-700), pieces: grass },
    { ranges: [cliffs.ranges[0], { file: 'city', height: 92, depth: 0.1 }], pieces: grass, weather: 'rain' },
    { ranges: [{ file: 'reef_far', height: 92, depth: 0.2 }, { file: 'reef', height: 66, depth: 0.34 }], pieces: [{ file: 'fg_weed', width: 80, height: 56 }], weather: 'bubbles' },
  ],
};

export function sceneryOf(gameId: string, level: number): Scenery | null {
  return SCENERY[gameId]?.[level - 1] ?? null;
}

/** Tiles of plain sand, snow, sea bed and rock: a helipad stays clear. */
const OPEN_GROUND = new Set(['2:23', '2:68', '2:69', '2:70']);
const NEAR_Z = 1000;
/** In front of everything in the level, behind the messages and gauges. */
export const FRONT_LAYER_Z = 1900;

const base = { spriteNum: 6000, rotation: 0, flipH: false, flipV: false, blend: 100, ink: DIRECTOR_INK.COPY, quad: null } as const;

/** Repeatable 0..1 for a stretch of ground. */
function chance(n: number, salt: number): number {
  const v = Math.sin(n * 127.1 + salt * 311.7) * 43758.5453;
  return v - Math.floor(v);
}

/** Left end of a repeating picture that has scrolled by `shift`. */
export function loopOffset(shift: number, period = LOOP): number {
  const m = shift % period;
  return m > 0 ? m - period : m;
}

/**
 * Grass, rocks or pipes on the lower edge of the open ground, always in the same places. The tiles
 * lie anywhere against the scroll, but always the same way: `phase` remembers how.
 */
export function foreground(scenery: Scenery, sprites: readonly RenderSprite[], world: number, phase: { at: number | null }, tex: (file: string) => TextureEntry | undefined): RenderSprite[] {
  if (!scenery.pieces.length) return [];
  const out: RenderSprite[] = [];
  for (const sp of sprites) {
    if (sp.locZ !== NEAR_Z || !sp.quad || !sp.member || !OPEN_GROUND.has(sp.member)) continue;
    const [tl, tr, br, bl] = sp.quad;
    const at = (tl.x - world) / Math.max(1, tr.x - tl.x);
    const off = at - (phase.at ?? at);
    if (phase.at === null || Math.abs(off - Math.round(off)) > 0.25) phase.at = at - Math.floor(at);
    const place = Math.round(at - phase.at);
    if (chance(place, 1) > 0.42) continue;
    const p = scenery.pieces[Math.floor(chance(place, 2) * scenery.pieces.length)];
    const texture = tex(p.file);
    if (!texture) continue;
    const size = 0.8 + 0.4 * chance(place, 3);
    const flip = chance(place, 4) > 0.5;
    out.push({
      ...base,
      spriteNum: 6100 + out.length,
      texture,
      locH: bl.x + (br.x - bl.x) * (0.25 + 0.5 * chance(place, 5)) + (flip ? p.width * size : 0) - (p.width * size) / 2,
      locV: 332 - p.height * size,
      width: p.width * size,
      height: p.height * size,
      flipH: flip,
      locZ: FRONT_LAYER_Z - 10,
      lit: 1,
    });
  }
  return out;
}

export interface FrontTextures {
  weather(kind: Weather, layer: number): TextureEntry;
  beam(): TextureEntry;
  halo(color: string): TextureEntry;
  rays(): TextureEntry;
}

/** Size of a weather picture, which repeats both ways, and how far it moves in a tick. */
export const WEATHER_TILE = 256;
const FALL: Record<Weather, readonly { vx: number; vy: number; scale: number; blend: number }[]> = {
  // Rain falls along its own streaks, which lean 1 px left for every 4 down.
  rain: [{ vx: -3.2, vy: 12.8, scale: 1, blend: 34 }, { vx: -5.6, vy: 22.4, scale: 2.1, blend: 26 }],
  snow: [{ vx: -0.5, vy: 0.7, scale: 1, blend: 60 }, { vx: -1, vy: 1.3, scale: 1.9, blend: 60 }],
  embers: [{ vx: -0.35, vy: -0.6, scale: 1.1, blend: 85 }, { vx: -0.7, vy: -1.1, scale: 2, blend: 70 }],
  bubbles: [{ vx: 0.05, vy: -0.3, scale: 1.2, blend: 40 }, { vx: -0.1, vy: -0.7, scale: 2.2, blend: 34 }],
};

/** What falls or rises in the air; it also slips past with the flight, the nearer the faster. */
export function weatherSprites(kind: Weather, world: number, ticks: number, tex: FrontTextures): RenderSprite[] {
  return FALL[kind].map((f, i): RenderSprite => {
    const tile = WEATHER_TILE * f.scale;
    const top = (-(ticks * f.vy) / tile) % 1;
    const sway = kind === 'rain' ? 0 : 6 * Math.sin(ticks * 0.02 + i * 2);
    return {
      ...base,
      spriteNum: 6200 + i,
      texture: tex.weather(kind, i),
      locH: 0,
      locV: 0,
      width: tile,
      height: 330,
      locZ: FRONT_LAYER_Z + i,
      blend: f.blend,
      panorama: { offset: loopOffset(world * (0.5 + 0.5 * i) + ticks * f.vx + sway, tile), period: tile },
      plain: true,
      vSpan: [top, top + 330 / tile],
      ...(kind === 'embers' ? { screen: true } : {}),
    };
  });
}

/** The ranges on the horizon, far ones first, and the lighthouse's lamp sweeping round. */
export function ranges(scenery: Scenery, sky: SkyName, world: number, ticks: number, tex: (file: string) => TextureEntry | undefined, front: FrontTextures): RenderSprite[] {
  const out: RenderSprite[] = [];
  // Undersea the sea bed starts lower, and the ranges fade into the water on their own.
  const foot = sky === 'deep' ? 262 : HORIZON;
  scenery.ranges.forEach((r, i) => {
    const texture = tex(r.file);
    if (!texture) return;
    const offset = loopOffset(world * r.depth + (r.start ?? 0));
    out.push({
      ...base,
      spriteNum: 6010 + i,
      texture,
      locH: 0,
      locV: foot - r.height,
      width: LOOP,
      height: r.height,
      locZ: 1.5 + i * 0.1,
      panorama: { offset, period: LOOP },
      skyLit: 0.35,
    });
    if (scenery.lamp?.range !== i) return;
    for (let x = offset + scenery.lamp.x; x < 900; x += LOOP) {
      if (x < -400) continue;
      const y = foot - scenery.lamp.y;
      const turn = ticks * 0.022;
      const across = Math.cos(turn); // the beam's length as it comes round
      const facing = Math.max(0, Math.sin(turn));
      const long = 330 * Math.abs(across);
      const at = { ...base, locZ: 1.5 + i * 0.1 + 0.05, screen: true, plain: true, ink: DIRECTOR_INK.COPY };
      if (long > 8) {
        const dir = Math.sign(across);
        const open = 5 + 30 * Math.abs(across);
        out.push({
          ...at, spriteNum: 6030 + i, texture: front.beam(), locH: x, locV: y, width: long, height: open, blend: 55,
          quad: [{ x, y: y - 1.2 }, { x: x + dir * long, y: y - open * 0.5 - 6 }, { x: x + dir * long, y: y + open * 0.5 - 6 }, { x, y: y + 1.2 }],
        });
      }
      const r2 = 26 + 70 * facing ** 6;
      out.push({ ...at, spriteNum: 6040 + i, texture: front.halo('#fff0c0'), locH: x, locV: y, width: r2, height: r2, blend: 60 + 40 * facing ** 6 });
    }
  });
  return out;
}
