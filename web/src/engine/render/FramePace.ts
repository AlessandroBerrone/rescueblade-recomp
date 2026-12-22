import type { LevelLook, RenderSprite } from './types.ts';

/** A frame longer than this (under 45 a second) is slow. */
const SLOW_S = 1 / 45;
/** A pause, a loading level or a hidden tab: says nothing about the device. */
const GAP_S = 0.25;
/** Frames watched at a time, and the share of slow ones that is too many. */
const WINDOW = 150;
const TOO_MANY = 0.6;

/** Watches the frames of the levels and notices a device that cannot keep up with their full look. */
export class FramePace {
  private seen = 0;
  private slow = 0;
  public lighter = false;

  public frame(dtSec: number): void {
    if (this.lighter || dtSec > GAP_S) return;
    this.seen++;
    if (dtSec > SLOW_S) this.slow++;
    if (this.seen < WINDOW) return;
    this.lighter = this.slow > WINDOW * TOO_MANY;
    this.seen = this.slow = 0;
  }

  public reset(): void {
    this.seen = this.slow = 0;
    this.lighter = false;
  }
}

/** The look without what costs most: weather, rays, glow and the shading of single things. */
export function lighterLook(sprites: readonly RenderSprite[], look: LevelLook): { sprites: RenderSprite[]; look: LevelLook } {
  return {
    sprites: sprites.filter((s) => !s.plain || s.width < 300).map((s) => (s.relief ? { ...s, relief: 0 } : s)),
    look: { ...look, bloom: 0, glint: null },
  };
}
