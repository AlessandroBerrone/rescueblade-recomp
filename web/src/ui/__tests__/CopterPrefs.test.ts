import { describe, expect, it } from 'vitest';
import { copterLabel, copterMenuLabel, nextCopter } from '../CopterPrefs.ts';

describe('helicopter choice', () => {
  it('cycles through the HH-65 and the three AW139 liveries, both ways', () => {
    expect(nextCopter('hh65')).toBe('aw139');
    expect(nextCopter('aw139')).toBe('aw139w');
    expect(nextCopter('aw139w')).toBe('aw139vf');
    expect(nextCopter('aw139vf')).toBe('hh65');
    expect(nextCopter('hh65', -1)).toBe('aw139vf');
  });

  it('names each helicopter as the menus show it', () => {
    expect(copterLabel('hh65')).toBe('HH-65');
    expect(copterLabel('aw139')).toBe('AW139 giallo');
    expect(copterLabel('aw139w')).toBe('AW139 bianco');
    expect(copterMenuLabel('aw139w')).toBe('AW139 WHITE');
    expect(copterLabel('aw139vf')).toBe('AW139 Vigili del Fuoco');
  });
});
