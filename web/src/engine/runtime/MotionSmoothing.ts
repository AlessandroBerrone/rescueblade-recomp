/**
 * "Motion: Smooth". The Director score runs at 30 ticks a second; on a 60-144 Hz
 * screen every tick is shown for two or more display frames, so the helicopter and the
 * terrain move in small jumps. Here each drawn frame places the sprites between their
 * pose before the last tick and their pose after it, by how far the display is into
 * the next tick. Game logic, collisions and timing still run on the 30 Hz poses; only
 * the picture is in between, so it trails the logic by at most one tick (33 ms).
 *
 * A sprite is drawn at its exact pose when it cannot have moved smoothly: a new score
 * frame (every sprite is rebuilt), a jump longer than MAX_STEP (terrain tiles wrapping
 * from the bottom of the screen back to the horizon, objects respawning), or a turn
 * of more than MAX_TURN degrees.
 */

import type { Point2D, Quad2D } from '../render/types.ts';
import type { SpriteInstance } from './DirectorTypes.ts';

/** Stage pixels per tick. Real motion stays under ~32 px a tick; wraps and respawns are hundreds. */
export const MAX_STEP = 96;
/** Degrees per tick. */
export const MAX_TURN = 45;

export interface SpritePose {
  readonly member: number;
  readonly castLib: number;
  readonly locH: number;
  readonly locV: number;
  readonly width: number;
  readonly height: number;
  readonly rotation: number;
  readonly quad: Quad2D | null;
  /** The player helicopter's fractional heading (see CopterTurn.ts). */
  readonly heading?: number;
}

export function capturePose(sp: SpriteInstance): SpritePose {
  return {
    member: sp.member,
    castLib: sp.castLib,
    locH: sp.locH,
    locV: sp.locV,
    width: sp.width,
    height: sp.height,
    rotation: sp.rotation,
    quad: sp.quad
      ? (sp.quad.map((p) => ({ x: p.x, y: p.y })) as unknown as Quad2D)
      : null,
    heading: headingOf(sp),
  };
}

export function headingOf(sp: SpriteInstance): number | undefined {
  return typeof sp.vars.heading === 'number' ? sp.vars.heading : undefined;
}

export interface BlendedPose {
  locH: number;
  locV: number;
  width: number;
  height: number;
  rotation: number;
  quad: Quad2D | null;
  heading?: number;
}

const lerp = (a: number, b: number, t: number) => a + (b - a) * t;

/**
 * The pose to draw `t` (0..1) of the way from `prev` to the current sprite, or null when
 * the sprite should be drawn as it is.
 */
export function blendPose(prev: SpritePose, sp: SpriteInstance, t: number): BlendedPose | null {
  if (t >= 1 || t < 0) return null;
  if (prev.castLib !== sp.castLib) return null;
  if (Math.abs(sp.locH - prev.locH) > MAX_STEP || Math.abs(sp.locV - prev.locV) > MAX_STEP) return null;

  let quad: Quad2D | null = null;
  if (sp.quad) {
    if (!prev.quad) return null;
    const pts: Point2D[] = [];
    for (let i = 0; i < 4; i++) {
      const a = prev.quad[i];
      const b = sp.quad[i];
      if (Math.abs(b.x - a.x) > MAX_STEP || Math.abs(b.y - a.y) > MAX_STEP) return null;
      pts.push({ x: lerp(a.x, b.x, t), y: lerp(a.y, b.y, t) });
    }
    quad = pts as unknown as Quad2D;
  } else if (prev.quad) {
    return null;
  }

  let turn = sp.rotation - prev.rotation;
  turn -= Math.round(turn / 360) * 360;
  const rotation = Math.abs(turn) > MAX_TURN ? sp.rotation : prev.rotation + turn * t;

  const heading = headingOf(sp);
  // A new member (animation frame) brings its own size: only the position is blended.
  const sameMember = prev.member === sp.member;
  return {
    locH: lerp(prev.locH, sp.locH, t),
    locV: lerp(prev.locV, sp.locV, t),
    width: sameMember ? lerp(prev.width, sp.width, t) : sp.width,
    height: sameMember ? lerp(prev.height, sp.height, t) : sp.height,
    rotation,
    quad,
    heading: heading !== undefined && prev.heading !== undefined ? lerp(prev.heading, heading, t) : heading,
  };
}

const PREF_KEY = 'rc_smooth';

/** On unless the player turned it off. */
export function readSmoothPref(): boolean {
  try {
    return localStorage.getItem(PREF_KEY) !== '0';
  } catch {
    return true;
  }
}

export function writeSmoothPref(on: boolean): void {
  try {
    localStorage.setItem(PREF_KEY, on ? '1' : '0');
  } catch {
    // Storage blocked: the choice just isn't remembered.
  }
}
