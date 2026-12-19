import { describe, expect, it } from 'vitest';
import { contentRect, fitAspect, STAGE_ASPECT, WIDE_ASPECT } from '../ScreenFit.ts';

describe('fitAspect', () => {
  it('fills a 16:9 screen when widescreen is on', () => {
    expect(fitAspect(1920, 1080, true)).toBeCloseTo(WIDE_ASPECT);
  });
  it('keeps the original shape when off', () => {
    expect(fitAspect(1920, 1080, false)).toBe(STAGE_ASPECT);
  });
  it('never goes past 16:9 on ultrawide screens', () => {
    expect(fitAspect(3440, 1440, true)).toBeCloseTo(WIDE_ASPECT);
  });
  it('never gets narrower than the original on 4:3 screens', () => {
    expect(fitAspect(1024, 768, true)).toBe(STAGE_ASPECT);
  });
  it('follows 16:10 screens in between', () => {
    expect(fitAspect(1680, 1050, true)).toBeCloseTo(1.6);
  });
});

describe('contentRect', () => {
  it('centres an original-shape picture with side bars on a 16:9 screen', () => {
    const r = contentRect({ left: 0, top: 0, width: 1920, height: 1080 }, STAGE_ASPECT);
    expect(r.height).toBe(1080);
    expect(r.width).toBeCloseTo(1080 * STAGE_ASPECT);
    expect(r.left).toBeCloseTo((1920 - r.width) / 2);
    expect(r.top).toBe(0);
  });
  it('takes the whole screen when shapes match', () => {
    const r = contentRect({ left: 0, top: 0, width: 1920, height: 1080 }, WIDE_ASPECT);
    expect(r.width).toBeCloseTo(1920);
    expect(r.height).toBeCloseTo(1080);
  });
  it('is the element itself for a windowed canvas', () => {
    const rect = { left: 10, top: 20, width: 512, height: 330 };
    expect(contentRect(rect, 512 / 330)).toEqual(rect);
  });
});
