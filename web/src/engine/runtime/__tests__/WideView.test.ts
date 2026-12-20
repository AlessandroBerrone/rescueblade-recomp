import { describe, expect, it } from 'vitest';
import { ringBounds, tilesNeeded } from '../WideView.ts';

describe('ringBounds', () => {
  it('matches the original rings', () => {
    expect(ringBounds(5, 128)).toEqual({ left: -64, right: 576, width: 640 });
    expect(ringBounds(9, 128)).toEqual({ left: -320, right: 832, width: 1152 });
  });
});

describe('tilesNeeded', () => {
  it('keeps the score rings when the view is not widened', () => {
    expect(tilesNeeded(5, 0, 1)).toBe(5);
    expect(tilesNeeded(9, 0, 0.5)).toBe(9);
  });
  it('grows the rings for a 20:9 view', () => {
    const e = (330 * (20 / 9) - 512) / 2;
    expect(tilesNeeded(5, e, 1)).toBe(8);
    expect(tilesNeeded(9, e, 0.5)).toBe(14);
  });
  it('covers the widened edges on every row', () => {
    for (const e of [37, 80, 140]) {
      for (const scale of [1, 0.5]) {
        const n = tilesNeeded(scale === 1 ? 5 : 9, e, scale);
        // Surely covered span on that edge: 256 ± scale·(n·64 − 64).
        expect(256 - scale * (n * 64 - 64)).toBeLessThanOrEqual(-e);
      }
    }
  });
});
