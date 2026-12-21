import { describe, expect, it } from 'vitest';
import { splitBriefing, splitLevelLabel } from '../ConsoleMenus.ts';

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
