import { describe, expect, it } from 'vitest';
import { loadBundleFromDisk } from '../../../games/__tests__/helpers.ts';
import { bitmapsOfFrames } from '../AssetLoader.ts';

describe('art loaded before a game is picked', () => {
  it.each(['rescueblade', 'bermuda'] as const)('is only what the menus of %s show', (game) => {
    const bundle = loadBundleFromDisk(game);
    const keys = bitmapsOfFrames(bundle, ['StartScreen', 'MenuScreen']);
    expect(keys.has('3:87')).toBe(true);
    expect(keys.has('3:89')).toBe(true);
    expect(keys.size).toBeLessThan(25);
    expect(keys.has('3:21')).toBe(false); // the helicopter in flight
  });
});
