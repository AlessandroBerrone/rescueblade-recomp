import { describe, expect, it } from 'vitest';
import { gameUrl, initialGame, parseGameParam } from '../GamePicker.ts';

const store = (value: string | null) => ({ getItem: () => value });

describe('game picker', () => {
  it('reads only a known ?game= value', () => {
    expect(parseGameParam('?game=rescueblade')).toBe('rescueblade');
    expect(parseGameParam('?game=bermuda&touch=1')).toBe('bermuda');
    expect(parseGameParam('')).toBeNull();
    expect(parseGameParam('?game=pong')).toBeNull();
  });

  it('opens the URL game, else the last one played, else RescueBlade', () => {
    expect(initialGame('?game=bermuda', store('rescueblade'))).toBe('bermuda');
    expect(initialGame('', store('bermuda'))).toBe('bermuda');
    expect(initialGame('', store('pong'))).toBe('rescueblade');
    expect(initialGame('', store(null))).toBe('rescueblade');
    expect(initialGame('', null)).toBe('rescueblade');
    expect(initialGame('', { getItem: () => { throw new Error('blocked'); } })).toBe('rescueblade');
  });

  it('builds game URLs keeping the path and other params', () => {
    const loc = { pathname: '/rescueblade-recomp/', search: '?touch=1', hash: '' };
    expect(gameUrl('bermuda', loc)).toBe('/rescueblade-recomp/?touch=1&game=bermuda');
    expect(gameUrl('rescueblade', { ...loc, search: '?game=bermuda&touch=1' })).toBe('/rescueblade-recomp/?game=rescueblade&touch=1');
  });
});
