import { describe, expect, it } from 'vitest';
import { gameAtX, titleLocH } from '../SplitTitle.ts';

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
});
