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

  it('styles both titles the same way: small line, two big lines, then the prompt', () => {
    const { text, styles } = titleText('RescueBlade', 'BERMUDA', 'TRIANGLE');
    expect(text).toBe('RescueBlade\nBERMUDA\nTRIANGLE\nClick to Start\n');
    expect(styles.runs.map((r) => [r.start, r.size])).toEqual([[0, 18], [11, 48], [28, 12], [29, 18]]);
    expect(styles.paras.map((p) => p.start)).toEqual([0, 12, 29]);
    // An empty small line keeps its room, so RESCUE / BLADE line up with BERMUDA / TRIANGLE.
    expect(titleText('', 'RESCUE', 'BLADE').text).toBe(' \nRESCUE\nBLADE\nClick to Start\n');
  });
});
