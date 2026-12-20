import { describe, expect, it } from 'vitest';
import { FeedbackFx } from '../FeedbackFx.ts';
import { snapshot, StatusCues, type StatusTextureSource } from '../StatusCues.ts';
import type { MovieGlobals, SpriteInstance } from '../DirectorTypes.ts';
import type { TextureEntry } from '../../render/types.ts';

const tex = (w: number, h: number): TextureEntry => ({ texture: {} as WebGLTexture, width: w, height: h, regX: 0, regY: 0, hasAlpha: true });
const fakeTex: StatusTextureSource = { edge: () => tex(16, 64), solid: () => tex(4, 4), label: () => tex(40, 24) };
const copter = { spriteNum: 4, locH: 250, locV: 150, vars: {} } as unknown as SpriteInstance;

function setup() {
  const g = { gScore: 0, gDamagePercent: 0, gfuelPercent: 50, gLevelResult: null } as unknown as MovieGlobals;
  const fx = new FeedbackFx();
  const cues = new StatusCues();
  const tick = (change: (g: MovieGlobals) => void, guy?: SpriteInstance) => {
    const before = snapshot(g);
    change(g);
    cues.observe(before, g, fx, copter, guy);
    fx.tick(0);
  };
  return { g, fx, cues, tick };
}

describe('StatusCues', () => {
  it('shows "+N" for a pickup, once for a score that trickles in, never for the time bonus', () => {
    const { fx, cues, tick } = setup();
    tick((g) => (g.gScore += 500));
    expect(fx.kinds()).toEqual(['points']);
    fx.clear();
    tick(() => {});
    for (let i = 0; i < 10; i++) tick((g) => (g.gScore += 40));
    expect(fx.count).toBe(1);
    fx.clear();
    tick(() => {});
    tick((g) => { g.gScore += 2200; g.gLevelResult = 'COMPLETE'; });
    expect(fx.count).toBe(0);
    cues.pointsShown = true;
    tick((g) => (g.gScore += 100));
    expect(fx.count).toBe(0);
  });

  it('flashes the screen edges when hit, harder for a bigger hit, then fades', () => {
    const { cues, tick } = setup();
    const blendOf = () => cues.sprites(fakeTex, () => null)[0]?.blend ?? 0;
    tick((g) => (g.gDamagePercent += 1));
    const small = blendOf();
    tick(() => {});
    tick((g) => (g.gDamagePercent += 20));
    expect(blendOf()).toBeGreaterThan(small);
    for (let i = 0; i < 60; i++) tick(() => {});
    expect(cues.sprites(fakeTex, () => null)).toEqual([]);
  });

  it("shows the cable guy's air while he is in the sea and the helicopter's fuel while refuelling", () => {
    const { cues, tick } = setup();
    const guy = { spriteNum: 6, locH: 240, locV: 270, vars: { sharkCounter: 0 } } as unknown as SpriteInstance;
    const at = (n: number) => (n === 6 ? { x: 240, y: 270 } : n === 4 ? { x: 250, y: 150 } : null);
    tick(() => (guy.vars.sharkCounter = 60), guy);
    const air = cues.sprites(fakeTex, at);
    expect(air.length).toBe(3);
    expect(air[2].width).toBeCloseTo(30 * 0.6);
    for (let i = 0; i < 50; i++) tick(() => {}, guy);
    expect(cues.sprites(fakeTex, at)).toEqual([]);
    tick((g) => (g.gfuelPercent += 0.8), guy);
    expect(cues.sprites(fakeTex, at).length).toBe(1);
  });

  it('keeps the air bar up while he gets his breath back, and shows his knocks as a HURT bar above it', () => {
    const { cues, tick } = setup();
    const guy = { spriteNum: 6, locH: 240, locV: 270, vars: { sharkCounter: 60, hurt: 0 } } as unknown as SpriteInstance;
    const at = (n: number) => (n === 6 ? { x: 240, y: 270 } : null);
    tick(() => {}, guy);
    for (let i = 0; i < 60; i++) tick(() => (guy.vars.sharkCounter = Math.max(0, Number(guy.vars.sharkCounter) - 1)), guy);
    const full = cues.sprites(fakeTex, at); // breathing again: the bar is full and still showing
    expect(full.length).toBe(3);
    expect(full[2].width).toBeCloseTo(30);
    for (let i = 0; i < 50; i++) tick(() => {}, guy);
    expect(cues.sprites(fakeTex, at)).toEqual([]);
    tick(() => (guy.vars.hurt = 40), guy);
    const hurt = cues.sprites(fakeTex, at);
    expect(hurt.length).toBe(3);
    expect(hurt[2].width).toBeCloseTo(30 * 0.4);
  });
});
