import { describe, expect, it } from 'vitest';
import { createInitialGlobals } from '../MovieGlobals.ts';
import { MissionStats } from '../MissionStats.ts';
import { rumbleFor } from '../Rumble.ts';
import { snapshot } from '../StatusCues.ts';

function fly(ticks: number, damage: number) {
  const g = createInitialGlobals('RBlade');
  g.gTimeBonus = 900;
  const stats = new MissionStats();
  for (let i = 0; i < 20; i++) stats.observe(snapshot(g), g); // instructions on screen: no clock
  for (let i = 0; i < ticks; i++) {
    const before = snapshot(g);
    if (g.gTimeBonus > 0) g.gTimeBonus--;
    if (i === 5) g.gDamagePercent += damage;
    if (i === 8) g.gDamagePercent = 0; // tool box
    stats.observe(before, g);
  }
  return stats.result();
}

describe('mission medals', () => {
  it('gives gold for fast and clean, one step less for each missed', () => {
    expect(fly(600, 25)).toEqual({ ticks: 600, targetTicks: 600, damage: 25, fast: true, clean: true, medal: 3 });
    expect(fly(601, 0).medal).toBe(2);
    expect(fly(300, 40).medal).toBe(2); // repaired damage still counts
    expect(fly(2000, 40)).toMatchObject({ ticks: 2000, medal: 1 });
  });
});

describe('vibration', () => {
  it('answers to hits, pickups and the crash, and to nothing else', () => {
    const g = createInitialGlobals('RBlade');
    const after = (change: () => void) => {
      const before = snapshot(g);
      change();
      return rumbleFor(before, g);
    };
    expect(after(() => {})).toBeNull();
    const small = after(() => { g.gDamagePercent += 4; })!;
    const big = after(() => { g.gDamagePercent += 20; })!;
    expect(big.strong).toBeGreaterThan(small.strong);
    expect(after(() => { g.gDamagePercent = 0; })).toBeNull();
    expect(after(() => { g.gCableItem = 1; })).not.toBeNull();
    expect(after(() => { g.gCopterWrecked = true; })!.strong).toBe(1);
  });
});
