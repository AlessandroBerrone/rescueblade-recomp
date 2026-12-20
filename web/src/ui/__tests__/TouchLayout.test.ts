import { describe, expect, it } from 'vitest';
import { nextTouchScale, parseTouchLayout, placeControl } from '../TouchLayout.ts';

describe('touch controls layout', () => {
  it('reads a saved layout and drops anything malformed', () => {
    const l = parseTouchLayout(
      JSON.stringify({
        scale: 1.2,
        landscape: { 'tc-stick': { x: 0.3, y: 1.4 }, bad: { x: 'a', y: 1 } },
        portrait: null,
      }),
    );
    expect(l.scale).toBe(1.2);
    expect(l.landscape).toEqual({ 'tc-stick': { x: 0.3, y: 1 } });
    expect(l.portrait).toEqual({});
    expect(parseTouchLayout('{oops')).toEqual({ scale: 1, landscape: {}, portrait: {} });
    expect(parseTouchLayout(JSON.stringify({ scale: 7 })).scale).toBe(1);
  });

  it('cycles the sizes', () => {
    expect(nextTouchScale(1)).toBe(1.2);
    expect(nextTouchScale(1.4)).toBe(0.8);
  });

  it('centres a control on its saved spot but keeps it on screen and out of the safe areas', () => {
    expect(placeControl({ x: 0.5, y: 0.5 }, 100, 50, 1000, 500)).toEqual({ left: 450, top: 225 });
    expect(placeControl({ x: 0, y: 1 }, 100, 50, 1000, 500)).toEqual({ left: 0, top: 450 });
    const insets = { left: 40, top: 0, right: 30, bottom: 20 };
    expect(placeControl({ x: 0, y: 1 }, 100, 50, 1000, 500, insets)).toEqual({ left: 40, top: 430 });
    expect(placeControl({ x: 1, y: 0 }, 100, 50, 1000, 500, insets)).toEqual({ left: 870, top: 0 });
  });
});
