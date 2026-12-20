import { describe, expect, it } from 'vitest';
import { cleanKeyedHd, cleanKeyedLowRes } from '../KeyedEdges.ts';

const WHITE = [255, 255, 255] as const;

/** w x h RGBA image from rows of [r, g, b] (alpha 255). */
function image(rows: number[][][]): { data: Uint8ClampedArray; w: number; h: number } {
  const h = rows.length;
  const w = rows[0].length;
  const data = new Uint8ClampedArray(w * h * 4);
  rows.flat().forEach(([r, g, b], p) => data.set([r, g, b, 255], p * 4));
  return { data, w, h };
}

const W: number[] = [255, 255, 255];
const D: number[] = [40, 40, 40]; // dark sprite colour
const M: number[] = [148, 148, 148]; // half dark, half white: the anti-aliased ring

describe('cleanKeyedLowRes', () => {
  // A dark 5x5 block with a mixed ring around it, on white.
  const rows: number[][][] = [];
  for (let y = 0; y < 9; y++) {
    const row: number[][] = [];
    for (let x = 0; x < 9; x++) {
      const inner = x >= 2 && x <= 6 && y >= 2 && y <= 6;
      const ring = x >= 1 && x <= 7 && y >= 1 && y <= 7;
      row.push(inner ? D : ring ? M : W);
    }
    rows.push(row);
  }
  const img = image(rows);
  const out = cleanKeyedLowRes(img.data, img.w, img.h, WHITE);
  const at = (x: number, y: number) => Array.from(out.data.slice((y * 9 + x) * 4, (y * 9 + x) * 4 + 4));

  it('makes the key colour transparent', () => {
    expect(at(0, 0)[3]).toBe(0);
  });

  it('turns the light ring into half transparent sprite colour', () => {
    const [r, g, b, a] = at(4, 1);
    expect(a).toBeGreaterThan(110);
    expect(a).toBeLessThan(145);
    expect(Math.max(r, g, b)).toBeLessThan(60);
  });

  it('keeps the inside as it is', () => {
    expect(at(4, 4)).toEqual([40, 40, 40, 255]);
  });

  it('fills the hidden pixels with sprite colour, not white', () => {
    expect(at(4, 0)[0]).toBeLessThan(100);
  });

  it('leaves a sprite that is nearly the key colour alone', () => {
    const pale = image([
      [W, W, W],
      [W, [235, 235, 235], W],
      [W, W, W],
    ]);
    const res = cleanKeyedLowRes(pale.data, 3, 3, WHITE);
    expect(Array.from(res.data.slice(16, 20))).toEqual([235, 235, 235, 255]);
  });
});

describe('cleanKeyedHd', () => {
  it('keeps pale pixels inside the original outline solid', () => {
    // Original: 2x1, left pale grey (the suit), right white. HD: 8x4, all pale grey on the left half.
    const low = image([[[240, 240, 240], W]]);
    const lowClean = cleanKeyedLowRes(low.data, 2, 1, WHITE);
    const hi = new Uint8ClampedArray(8 * 4 * 4);
    for (let y = 0; y < 4; y++) {
      for (let x = 0; x < 8; x++) hi.set(x < 4 ? [240, 240, 240, 255] : [255, 255, 255, 255], (y * 8 + x) * 4);
    }
    const out = cleanKeyedHd(hi, 8, 4, lowClean, 2, 1, WHITE);
    expect(out[(1 * 8 + 0) * 4 + 3]).toBe(255);
    expect(out[(1 * 8 + 7) * 4 + 3]).toBe(0);
  });

  it('takes the original colour where the upscaler washed a pale part out to white', () => {
    const low = image([[[200, 200, 200], [200, 200, 200]]]);
    const lowClean = cleanKeyedLowRes(low.data, 2, 1, WHITE);
    const hi = new Uint8ClampedArray(8 * 4 * 4).fill(250);
    const out = cleanKeyedHd(hi, 8, 4, lowClean, 2, 1, WHITE);
    expect(out[(1 * 8 + 3) * 4]).toBe(200);
    expect(out[(1 * 8 + 3) * 4 + 3]).toBe(250);
  });
});

describe('edge colours of their own', () => {
  it('keeps a yellow hand on a dark body solid', () => {
    const Y: number[] = [255, 240, 187];
    const rows = [
      [W, W, W, W, W],
      [W, Y, D, D, W],
      [W, D, D, D, W],
      [W, D, D, D, W],
      [W, W, W, W, W],
    ];
    const img = image(rows);
    const out = cleanKeyedLowRes(img.data, 5, 5, WHITE);
    expect(Array.from(out.data.slice((1 * 5 + 1) * 4, (1 * 5 + 1) * 4 + 4))).toEqual([255, 240, 187, 255]);
  });
});
