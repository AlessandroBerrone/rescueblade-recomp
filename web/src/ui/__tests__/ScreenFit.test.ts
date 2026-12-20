import { describe, expect, it } from 'vitest';
import { contentRect, FULL_ASPECT, fitAspect, nextScreenMode, STAGE_ASPECT, WIDE_ASPECT } from '../ScreenFit.ts';

describe('fitAspect', () => {
  it('fills a 16:9 screen when widescreen is on', () => {
    expect(fitAspect(1920, 1080, 'wide')).toBeCloseTo(WIDE_ASPECT);
  });
  it('keeps the original shape when off', () => {
    expect(fitAspect(1920, 1080, 'orig')).toBe(STAGE_ASPECT);
  });
  it('never goes past 16:9 on ultrawide screens', () => {
    expect(fitAspect(3440, 1440, 'wide')).toBeCloseTo(WIDE_ASPECT);
  });
  it('never gets narrower than the original on 4:3 screens', () => {
    expect(fitAspect(1024, 768, 'wide')).toBe(STAGE_ASPECT);
  });
  it('follows 16:10 screens in between', () => {
    expect(fitAspect(1680, 1050, 'wide')).toBeCloseTo(1.6);
  });
});

describe('fitAspect in Pieno mode', () => {
  it('fills a Pixel 9a held sideways (20:9)', () => {
    expect(fitAspect(2424, 1080, 'full')).toBeCloseTo(2424 / 1080);
  });
  it('fills a 21:9 ultrawide monitor', () => {
    expect(fitAspect(2560, 1080, 'full')).toBeCloseTo(2560 / 1080);
    expect(fitAspect(3440, 1440, 'full')).toBeCloseTo(3440 / 1440);
  });
  it('stops at its limit on wider screens', () => {
    expect(fitAspect(5120, 1440, 'full')).toBe(FULL_ASPECT);
  });
  it('matches 16:9 mode on a 16:9 screen', () => {
    expect(fitAspect(1920, 1080, 'full')).toBeCloseTo(WIDE_ASPECT);
  });
});

describe('nextScreenMode', () => {
  it('cycles 16:9, Pieno, Originale', () => {
    expect(nextScreenMode('wide')).toBe('full');
    expect(nextScreenMode('full')).toBe('orig');
    expect(nextScreenMode('orig')).toBe('wide');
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

describe('readScreenMode', () => {
  it('starts phones on Pieno and desktops on 16:9 when nothing is saved', async () => {
    const store = new Map<string, string>();
    (globalThis as { localStorage?: unknown }).localStorage = {
      getItem: (k: string) => store.get(k) ?? null,
      setItem: (k: string, v: string) => void store.set(k, v),
    };
    const { readScreenMode, writeScreenMode } = await import('../ScreenFit.ts');
    expect(readScreenMode(true)).toBe('full');
    expect(readScreenMode(false)).toBe('wide');
    writeScreenMode('wide');
    expect(readScreenMode(true)).toBe('wide');
    writeScreenMode('orig');
    expect(readScreenMode(true)).toBe('orig');
  });
});
