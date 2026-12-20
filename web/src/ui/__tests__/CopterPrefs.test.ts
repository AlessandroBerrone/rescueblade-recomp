import { describe, expect, it } from 'vitest';
import { copterLabel, nextCopter } from '../CopterPrefs.ts';

describe('helicopter choice', () => {
  it('cycles between the HH-65 and the AW139 both ways', () => {
    expect(nextCopter('hh65')).toBe('aw139');
    expect(nextCopter('aw139')).toBe('hh65');
    expect(nextCopter('hh65', -1)).toBe('aw139');
  });

  it('names each helicopter as the menus show it', () => {
    expect(copterLabel('hh65')).toBe('HH-65');
    expect(copterLabel('aw139')).toBe('AW139');
  });
});
