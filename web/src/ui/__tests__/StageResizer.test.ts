import { describe, expect, it } from 'vitest';
import { clampStageWidth, dragStageWidth, maxStageWidth, MIN_STAGE_W } from '../StageResizer.ts';

describe('stage resizer helpers', () => {
  it('keeps the window inside the browser, in the 512:330 shape', () => {
    // Wide but short window: the height is the limit.
    expect(maxStageWidth(1920, 420)).toBe(Math.floor(((420 - 90) * 512) / 330));
    // Narrow window: the width is the limit.
    expect(maxStageWidth(800, 1200)).toBe(730);
  });

  it('clamps sizes between the minimum and what fits', () => {
    expect(clampStageWidth(100, 1920, 1080)).toBe(MIN_STAGE_W);
    expect(clampStageWidth(5000, 800, 1200)).toBe(730);
    expect(clampStageWidth(700.4, 1920, 1080)).toBe(700);
    expect(clampStageWidth(Number.NaN, 1920, 1080)).toBe(512);
    expect(clampStageWidth(600, 200, 200)).toBe(MIN_STAGE_W);
  });

  it('follows whichever drag direction asks for more', () => {
    expect(dragStageWidth(512, 100, 0)).toBe(612);
    expect(dragStageWidth(512, 0, 330)).toBe(1024);
    expect(dragStageWidth(512, -50, -330)).toBe(462);
  });
});
