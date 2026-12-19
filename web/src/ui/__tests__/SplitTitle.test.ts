import { describe, expect, it } from 'vitest';
import { gameAtX, titleLocH, titleText } from '../SplitTitle.ts';

describe('split title', () => {
  it('maps the left half to RescueBlade and the right half to Bermuda', () => {
    expect(gameAtX(0)).toBe('rescueblade');
    expect(gameAtX(255)).toBe('rescueblade');
    expect(gameAtX(256)).toBe('bermuda');
    expect(gameAtX(511)).toBe('bermuda');
  });

  it('centres each title in its half', () => {
    expect(titleLocH('rescueblade', 180)).toBe(38);
    expect(titleLocH('bermuda', 180)).toBe(294);
  });

  it('styles both titles the same way: two big lines, then the prompt', () => {
    const { text, styles } = titleText('RESCUE', 'BLADE');
    expect(text).toBe('RESCUE\nBLADE\nClick to Start\n');
    expect(styles.runs.map((r) => [r.start, r.size])).toEqual([[0, 48], [12, 12], [13, 18]]);
    expect(styles.paras.map((p) => p.start)).toEqual([0, 13]);
  });
});
