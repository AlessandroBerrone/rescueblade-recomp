import { describe, expect, it } from 'vitest';
import { isBackdrop } from '../WebGL2StageRenderer.ts';
import type { Quad2D } from '../types.ts';

const rect = (l: number, t: number, r: number, b: number): Quad2D => [
  { x: l, y: t }, { x: r, y: t }, { x: r, y: b }, { x: l, y: b },
];

describe('isBackdrop', () => {
  // View widened 1.5x: the stage sits at x 128..640.
  const stretch = 1.5;
  const e = 128;
  it('spots a sky spanning the whole stage', () => {
    expect(isBackdrop(rect(e, 0, e + 512, 200), 512, stretch)).toBe(true);
  });
  it('leaves narrower sprites alone', () => {
    expect(isBackdrop(rect(e + 40, 0, e + 300, 200), 512, stretch)).toBe(false);
    expect(isBackdrop(rect(e, 0, e + 256, 330), 512, stretch)).toBe(false);
  });
  it('leaves tilted shapes alone', () => {
    const q: Quad2D = [{ x: e, y: 0 }, { x: e + 512, y: 10 }, { x: e + 512, y: 200 }, { x: e, y: 200 }];
    expect(isBackdrop(q, 512, stretch)).toBe(false);
  });
});
