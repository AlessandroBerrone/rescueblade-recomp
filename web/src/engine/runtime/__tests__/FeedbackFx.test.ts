import { describe, expect, it } from 'vitest';
import { FeedbackFx, type FxTextureSource } from '../FeedbackFx.ts';
import type { MovieRuntimeContext, SpriteInstance } from '../DirectorTypes.ts';
import type { TextureEntry } from '../../render/types.ts';
import { createBehaviorRegistry } from '../../../games/registry.ts';

const tex = (w: number, h: number): TextureEntry => ({
  texture: {} as WebGLTexture, width: w, height: h, regX: w / 2, regY: h / 2, hasAlpha: true,
});
const fakeTex: FxTextureSource = { ripple: () => tex(64, 20), waves: () => tex(64, 40), points: () => tex(48, 22) };

describe('FeedbackFx', () => {
  it('scrolls cues with the world from the tick after they appear, then lets them expire', () => {
    const fx = new FeedbackFx();
    fx.spawn('points', 100, 200, 100);
    fx.tick(-5);
    expect(fx.sprites(fakeTex)[0].locH).toBe(100);
    fx.tick(-5);
    expect(fx.sprites(fakeTex)[0].locH).toBe(95);
    for (let i = 0; i < 60; i++) fx.tick(0);
    expect(fx.count).toBe(0);
  });

  it('ringing shows ripples on the water and staggered sound waves from the bell', () => {
    const fx = new FeedbackFx();
    fx.spawn('ring', 300, 276);
    expect(fx.sprites(fakeTex).map((s) => s.locZ)).toEqual([49, 51]);
    for (let i = 0; i < 15; i++) fx.tick(0);
    expect(fx.kinds()).toContain('waves');
  });
});

describe('Bell Buoy cues', () => {
  it('shows the rotor wash while the copter rocks the buoy, then a ring and +100 when it rings', () => {
    const cues: string[] = [];
    const buoy = { spriteNum: 57, locH: 300, locV: 276, rotation: 0 } as SpriteInstance;
    const copter = { spriteNum: 4, locH: 300, locV: 176 } as SpriteInstance;
    const ctx = {
      globals: { gPaused: 0, gXVel: 0, gXOffset: 0, gTileIDList: new Array(40).fill(0), gScore: 0, gFlyingPoints: 0 },
      sprite: (n: number) => (n === 4 ? copter : buoy),
      puppetSound: () => {},
      cue: (kind: string, _x: number, _y: number, value?: number) => cues.push(value ? `${kind}:${value}` : kind),
    } as unknown as MovieRuntimeContext;
    const b = createBehaviorRegistry('rescueblade').get('Bell Buoy')!();
    b.beginSprite!(ctx, buoy);
    for (let i = 0; i < 120 && !cues.includes('ring'); i++) b.exitFrame!(ctx, buoy);
    expect(cues[0]).toBe('wash');
    expect(cues.slice(-2)).toEqual(['ring', 'points:100']);
  });
});
