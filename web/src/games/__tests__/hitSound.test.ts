import { describe, expect, it } from 'vitest';
import type { MovieRuntimeContext, SpriteInstance } from '../../engine/runtime/DirectorTypes.ts';
import { HIT_CHANNEL } from '../shared/coreBehaviors.ts';
import { createBehaviorRegistry } from '../registry.ts';

describe('helicopter hit sound', () => {
  it('sounds CopterHit on its own channel every half second while a fire burns the helicopter', () => {
    const played: [number, number, number][] = [];
    let tick = 0;
    const flame = { spriteNum: 40, member: 2, locH: 250, locV: 260, height: 60, vars: {} } as unknown as SpriteInstance;
    const copter = { spriteNum: 4, locH: 260, locV: 150, vars: {} } as unknown as SpriteInstance;
    const other = { spriteNum: 0, locH: -999, locV: -999, vars: {} } as unknown as SpriteInstance;
    const ctx = {
      globals: { gPaused: 0, gXVel: 0, gXOffset: 0, gTileIDList: new Array(40).fill(0), gDamagePercent: 0, gPloshX: -1 },
      sprite: (n: number) => (n === 4 ? copter : other),
      puppetSound: (ch: number, m: number) => played.push([tick, ch, m]),
      soundBusy: () => true,
      soundMember: () => 0,
      random: () => 1,
    } as unknown as MovieRuntimeContext;
    const b = createBehaviorRegistry('rescueblade').get('Flames')!();
    b.beginSprite!(ctx, flame);
    for (tick = 0; tick < 31; tick++) b.exitFrame!(ctx, flame);
    expect(played.filter(([, ch, m]) => ch === HIT_CHANNEL && m === 27).map(([t]) => t)).toEqual([0, 15, 30]);
    expect(ctx.globals.gDamagePercent).toBeGreaterThan(0);
  });
});
