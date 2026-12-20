import { afterEach, describe, expect, it } from 'vitest';
import { setGuyCare } from '../../engine/runtime/CableGuyCare.ts';
import { createHeadlessRuntime, enterLevelGameplay } from './helpers.ts';

type Keys = { L?: boolean; R?: boolean; U?: boolean; D?: boolean; S?: boolean };

/** Lowers the cable guy at the start, then flies `plan`. */
function fly(level: number, plan: (t: number, gx: number, copterV: number) => Keys, ticks: number, watch?: (guy: Record<string, unknown>, t: number) => void) {
  const { rt, input } = createHeadlessRuntime('rescueblade');
  rt.stepTick(input.update());
  enterLevelGameplay(rt, input, level);
  const g = rt.globals;
  const kb = input.keyboard;
  const copter = rt.sprite(4);
  const guy = rt.sprite(6);
  for (let t = 0; t < ticks; t++) {
    g.gfuelPercent = 100;
    g.gDamagePercent = 0;
    const k = plan(t, g.gXVel, copter.locV);
    kb.setKeyForTest('ArrowLeft', !!k.L);
    kb.setKeyForTest('ArrowRight', !!k.R);
    kb.setKeyForTest('ArrowUp', !!k.U);
    kb.setKeyForTest('ArrowDown', !!k.D);
    kb.setKeyForTest('Space', !!k.S);
    rt.stepTick(input.update());
    watch?.(guy.vars, t);
  }
  return { g, guy };
}

const hover = (want: number, v: number): Keys => ({ U: v > want + 2, D: v < want - 2 });

describe('Cable Guy: Realistico', () => {
  afterEach(() => setGuyCare(true));

  it('gets his air back once out of the sea, and not in "Originale"', () => {
    for (const care of [true, false]) {
      setGuyCare(care);
      let peak = 0;
      // Level 8 is all sea: dunk him for a while, then lift him clear.
      const { guy, g } = fly(
        8,
        (t, _gx, v) => ({ S: t === 5, ...hover(t < 200 ? 200 : 110, v) }),
        420,
        (vars) => (peak = Math.max(peak, Number(vars.sharkCounter ?? 0)))
      );
      expect(peak).toBeGreaterThan(20);
      expect(g.gGuyDoom).toBeNull();
      if (care) expect(Number(guy.vars.sharkCounter)).toBe(0);
      else expect(Number(guy.vars.sharkCounter)).toBe(peak);
    }
  });

  it('is knocked out by being dragged hard across the land, and only hurt by a gentler drag', () => {
    const drag = (speed: number) =>
      fly(2, (t, gx, v) => ({ S: t === 5, ...hover(t < 60 ? 150 : 205, v), R: t > 120 && -gx < speed }), 400);
    const hard = drag(6);
    expect(hard.g.gGuyDoom).toBe('KNOCKOUT');
    expect(Number(hard.guy.vars.hurt)).toBe(100);
    const soft = drag(1.5);
    expect(soft.g.gGuyDoom).toBeNull();
    expect(Number(soft.guy.vars.hurt)).toBeGreaterThan(0);
    expect(Number(soft.guy.vars.hurt)).toBeLessThan(60);
  });

  it('takes no hurt in "Originale"', () => {
    setGuyCare(false);
    const { g, guy } = fly(2, (t, gx, v) => ({ S: t === 5, ...hover(t < 60 ? 150 : 205, v), R: t > 120 && -gx < 6 }), 400);
    expect(g.gGuyDoom).toBeNull();
    expect(Number(guy.vars.hurt ?? 0)).toBe(0);
  });
});
