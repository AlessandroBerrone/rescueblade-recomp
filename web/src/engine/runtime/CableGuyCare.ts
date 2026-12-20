/**
 * "Cable Guy: Realistico". Not in the original, asked for by Alessandro:
 *
 * - Air. The original only ever adds to the cable guy's sharkCounter (one a tick under
 *   water with the cable fully out) and the shark, or the ice, gets him when he leaves
 *   the water past SHARK_LIMIT. Here, once out of the water he breathes again and the
 *   counter goes back down by AIR_REGEN a tick.
 * - Knocks. In the original, hitting the ground or being dragged across it only plays
 *   an "oof". Here every knock adds to his `hurt` (0..100): a landing by how fast he hit,
 *   a drag by how fast he slides. At 100 he is knocked out and the mission fails, like
 *   the helicopter's own damage. The helipad cushions him: only hard landings count.
 *
 * On by default. "Originale" keeps the Lingo rules untouched.
 */
import type { SpriteInstance } from './DirectorTypes.ts';

const PREF_KEY = 'rc_guy_care';

/** sharkCounter recovered per tick out of the water (in: +1 a tick). */
export const AIR_REGEN = 1;
/** Landing speed (px/tick) he takes without harm; above it, IMPACT_HURT per px/tick. */
export const SAFE_IMPACT = 5;
export const IMPACT_HURT = 2;
/** Sliding speed (px/tick) he takes without harm while dragged; above it, DRAG_HURT per px/tick, per tick. */
export const SAFE_DRAG = 2;
export const DRAG_HURT = 0.4;
export const HURT_LIMIT = 100;

let on = true;

export function guyCare(): boolean {
  return on;
}

export function setGuyCare(value: boolean): void {
  on = value;
}

/** Ground tiles where he is under water (sea, icy sea, and the shallows). */
export function isWaterTile(tid: number): boolean {
  return tid === 0 || tid === 7 || tid === 2 || tid === 3;
}

/** After his ground check: out of the water (prevGroundID not a water tile) he gets air back. */
export function breathe(guy: SpriteInstance, prevGroundID: number, limit: number): void {
  if (!on || isWaterTile(prevGroundID)) return;
  const sc = Number(guy.vars.sharkCounter ?? 0);
  // Past the limit he is already lost: the doom check runs as he leaves the water.
  if (sc > 0 && sc < limit) guy.vars.sharkCounter = Math.max(0, sc - AIR_REGEN);
}

/**
 * On hard ground: `landing` is true on the tick he touches down, `xvel`/`yvel` his
 * speed before the ground stops him. Returns true the tick his hurt reaches the limit.
 */
export function knock(guy: SpriteInstance, landing: boolean, xvel: number, yvel: number, padTile: boolean): boolean {
  if (!on) return false;
  const before = Number(guy.vars.hurt ?? 0);
  if (before >= HURT_LIMIT) return false;
  let add = 0;
  if (landing) add += Math.max(0, Math.hypot(xvel, yvel) - SAFE_IMPACT) * IMPACT_HURT;
  else if (!padTile) add += Math.max(0, Math.abs(xvel) - SAFE_DRAG) * DRAG_HURT;
  if (add <= 0) return false;
  const after = Math.min(HURT_LIMIT, before + add);
  guy.vars.hurt = after;
  return after >= HURT_LIMIT;
}

export function readGuyCarePref(): boolean {
  try {
    return localStorage.getItem(PREF_KEY) !== '0';
  } catch {
    return true;
  }
}

export function writeGuyCarePref(value: boolean): void {
  try {
    localStorage.setItem(PREF_KEY, value ? '1' : '0');
  } catch {
    // Storage blocked: the choice just isn't remembered.
  }
}
