import { afterEach, describe, expect, it, vi } from 'vitest';
import { setEasyGrab } from '../../engine/runtime/EasyGrab.ts';
import { createHeadlessRuntime, enterLevelGameplay } from './helpers.ts';

/** Level 5 survivors: rafts, yellow helicopter, and the seven on the cargo ship (sprite 86). */
const LEVEL5_SURVIVORS = [69, 70, 71, 74, 75, 79, 87, 88, 89, 90, 91, 92, 93];
const SHIP_MIDDLE = [89, 92, 93];

function seeded(seed: number): () => number {
  let s = seed >>> 0;
  return () => {
    s = (s * 1664525 + 1013904223) >>> 0;
    return s / 2 ** 32;
  };
}

/**
 * Flies level 5 with the keys only, like a player: steers the cable guy over one survivor,
 * lets the cable all the way out and holds the helicopter at a steady height (it does not
 * chase the ship's bobbing). Returns the tick of the grab, or -1.
 */
function tryToHook(target: number, seed: number, maxTicks: number): number {
  vi.spyOn(Math, 'random').mockImplementation(seeded(seed));
  const { rt, input } = createHeadlessRuntime('rescueblade');
  enterLevelGameplay(rt, input, 5);
  const g = rt.globals;
  const kb = input.keyboard;
  const copter = rt.sprite(4);
  const guy = rt.sprite(6);
  const surv = rt.sprite(target);
  for (const n of LEVEL5_SURVIVORS) if (n !== target) rt.sprite(n).vars.survivorState = 'HOME';
  let lowered = false;
  let prevPress = false;
  for (let tick = 0; tick < maxTicks; tick++) {
    g.gfuelPercent = 100;
    g.gDamagePercent = 0;
    const dx = surv.locH - guy.locH;
    const wantV = Math.max(-5, Math.min(5, -dx * 0.04));
    kb.setKeyForTest('ArrowRight', g.gXVel > wantV + 0.3);
    kb.setKeyForTest('ArrowLeft', g.gXVel < wantV - 0.3);
    const wantY = lowered && g.gCableLength >= 99 ? surv.locV - 98 : 150;
    const err = wantY - copter.locV - Number(copter.vars.Yvel ?? 0) * 8;
    kb.setKeyForTest('ArrowUp', err < -2);
    kb.setKeyForTest('ArrowDown', err > 2);
    let press = false;
    if (!lowered && Math.abs(dx) < 60 && guy.vars.cableState === 'GOUP' && !prevPress) {
      press = true;
      lowered = true;
    }
    prevPress = press;
    kb.setKeyForTest('Space', press);
    rt.stepTick(input.update());
    if (surv.vars.survivorState === 'ONCABLE') return tick;
  }
  return -1;
}

describe('Aggancio: Facile', () => {
  afterEach(() => {
    setEasyGrab(false);
    vi.restoreAllMocks();
  });

  it('lets a steady player hook the passengers in the middle of the level 5 ship', () => {
    setEasyGrab(true);
    for (const target of SHIP_MIDDLE) {
      for (const seed of [1, 2, 3]) {
        expect(tryToHook(target, seed, 3000), `survivor ${target}, seed ${seed}`).toBeGreaterThan(0);
      }
    }
  });

  it('keeps the original rule when off (the same flight often misses there)', () => {
    let misses = 0;
    for (const target of SHIP_MIDDLE) {
      for (const seed of [1, 2, 3]) if (tryToHook(target, seed, 3000) < 0) misses++;
    }
    expect(misses).toBeGreaterThan(0);
  });
});
