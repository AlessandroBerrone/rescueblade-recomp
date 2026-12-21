import { describe, expect, it } from 'vitest';
import { buttonWord, groupPieces, layoutPieces, splitBriefing, splitLevelLabel } from '../ConsoleMenus.ts';

describe('console menus text', () => {
  it('splits RescueBlade and Bermuda level labels into code and name', () => {
    expect(splitLevelLabel('Helipads & Bell Buoys 001', 1, 'rescueblade')).toEqual({ n: 1, code: '001', name: 'Helipads & Bell Buoys' });
    expect(splitLevelLabel(' Manic Volcanic 009', 9, 'rescueblade')).toEqual({ n: 9, code: '009', name: 'Manic Volcanic' });
    expect(splitLevelLabel(" cableGuy's Tornado of Terror DAY 1", 1, 'bermuda')).toEqual({ n: 1, code: 'DAY 1', name: "cableGuy's Tornado of Terror" });
    expect(splitLevelLabel('', 3, 'bermuda').code).toBe('DAY 3');
  });

  it('splits a briefing into title, paragraphs and the top tip', () => {
    const b = splitBriefing('MISSION 001  Helipads & Bell Buoys\n\nUse the CURSOR KEYS\nto fly.\n\nGently land.\n\nTOP TIP: Dab the keys.');
    expect(b.code).toBe('MISSION 001');
    expect(b.title).toBe('Helipads & Bell Buoys');
    expect(b.paras).toEqual(['Use the CURSOR KEYS to fly.', 'Gently land.']);
    expect(b.tip).toBe('Dab the keys.');
    expect(splitBriefing('DAY 1  Tornado of Terror\nA giant tornado.').code).toBe('DAY 1');
  });
});

describe('briefing pieces', () => {
  it('keeps touching sprites together and orders pieces top to bottom', () => {
    const pieces = groupPieces([
      { left: 0, top: 18, right: 37, bottom: 36 }, // helipad bottom half
      { left: 0, top: 0, right: 37, bottom: 18 }, // helipad top half
      { left: 60, top: 5, right: 92, bottom: 69 }, // buoy
    ]);
    expect(pieces.map((p) => p.members.sort())).toEqual([[0, 1], [2]]);
  });

  it('lays a vertical list out in one row', () => {
    const sizes = [32, 32, 32, 50].map((w) => ({ w, h: 20 }));
    const spots = layoutPieces(sizes, { x: 0, y: 0, w: 180, h: 44 });
    expect(new Set(spots.map((s) => Math.round(s.y + (20 * s.k) / 2))).size).toBe(1);
    expect(spots.map((s) => s.x)).toEqual([...spots.map((s) => s.x)].sort((a, b) => a - b));
  });

  it('wraps many pieces into a grid', () => {
    const sizes = Array.from({ length: 12 }, () => ({ w: 32, h: 32 }));
    const spots = layoutPieces(sizes, { x: 0, y: 0, w: 180, h: 44 });
    expect(new Set(spots.map((s) => Math.round(s.y + (32 * s.k) / 2))).size).toBeGreaterThan(1);
  });

  it('turns the briefing button text into its label', () => {
    expect(buttonWord('TAKEOFF >>')).toBe('TAKE OFF');
    expect(buttonWord('SUBMERGE >>')).toBe('SUBMERGE');
  });
});
