import { describe, expect, it } from 'vitest';
import { applyLevelLook, groundAt, groundStrip, levelSkyName, MAX_LIGHTS, SKY_LOOKS, skyOf, type LookTextures } from '../LevelLook.ts';
import { layerSpan, SKY_LAYERS } from '../LevelSky.ts';
import { DIRECTOR_INK, type RenderSprite, type TextureEntry } from '../types.ts';

const tex = (width: number, height: number, regX = width / 2, regY = height / 2): TextureEntry => ({ texture: {} as WebGLTexture, width, height, regX, regY, hasAlpha: true });
const shade = tex(64, 16);
const foam = tex(128, 12);
const haze = tex(8, 80);
const textures: LookTextures = { contactShade: () => shade, foam: () => foam, haze: () => haze };

const sprite = (spriteNum: number, member: string, o: Partial<RenderSprite> = {}): RenderSprite => ({
  spriteNum, member, texture: tex(128, 128, 64, 125), locH: 256, locV: 280, width: 128, height: 128, locZ: 50,
  rotation: 0, flipH: false, flipV: false, blend: 100, ink: DIRECTOR_INK.COPY, quad: null, ...o,
});
const tile = (member: string, x: number, yl: number, yr: number) =>
  sprite(45, member, { locZ: 1000, quad: [{ x, y: yl }, { x: x + 128, y: yr }, { x: x + 128, y: 330 }, { x, y: 330 }] });
const sky = (member: string) => sprite(1, member, { locZ: 1, width: 512, height: 250 });

describe('level look', () => {
  it('knows the sky by its picture and loads it ahead by section', () => {
    expect(skyOf('rescueblade', [sky('3:138')])).toBe('night');
    expect(skyOf('bermuda', [sky('3:138')])).toBeNull();
    expect(levelSkyName('rescueblade', 'Level9')).toBe('volcano');
    expect(levelSkyName('bermuda', 'Level1')).toBe('tornado');
    expect(levelSkyName('rescueblade', 'MenuScreen')).toBeNull();
  });

  it('leaves screens without a level sky alone', () => {
    expect(applyLevelLook('rescueblade', [sprite(4, '3:1')], [], textures, 0)).toBeNull();
  });

  it('lights the scene at night but keeps the helicopter readable and the HUD untouched', () => {
    const hud = sprite(19, '3:61', { locZ: 2002, hud: true });
    const r = applyLevelLook('rescueblade', [sky('3:138'), sprite(4, '3:21', { locZ: 100 }), sprite(54, '3:71'), hud], [], textures, 0)!;
    const of = (n: number) => r.sprites.find((s) => s.spriteNum === n)!;
    expect(r.look.tint).toEqual(SKY_LOOKS.night.tint);
    expect(of(54).lit).toBe(1);
    expect(of(4).lit!).toBeLessThan(1);
    expect(of(19)).toBe(hud);
  });

  it('fire glows, is laid over the sky and lights far less by day', () => {
    const fire = sprite(74, '3:128', { ink: DIRECTOR_INK.LIGHTEST });
    const at = (s: string) => applyLevelLook('rescueblade', [sky(s), fire], [], textures, 0)!;
    const night = at('3:138');
    expect(night.sprites.find((s) => s.spriteNum === 74)).toMatchObject({ fire: true, glow: 1 });
    expect(night.look.lights).toHaveLength(1);
    expect(at('3:170').look.lights[0].color[0]).toBeLessThan(night.look.lights[0].color[0] / 4);
  });

  it('keeps the strongest lights only, and none from far away', () => {
    const fires = Array.from({ length: 14 }, (_, i) => sprite(100 + i, '3:128', { locH: i * 40 }));
    expect(applyLevelLook('rescueblade', [sky('3:138'), ...fires], [], textures, 0)!.look.lights).toHaveLength(MAX_LIGHTS);
    expect(applyLevelLook('rescueblade', [sky('3:138'), sprite(74, '3:128', { locH: 2500 })], [], textures, 0)!.look.lights).toHaveLength(0);
  });

  it('follows the slope of the near ground row and tells sea from land', () => {
    expect(groundAt([tile('2:23', 200, 280, 264)], 264)).toMatchObject({ y: 272, sea: false });
    expect(groundAt([tile('2:9', 200, 280, 280)], 264)).toMatchObject({ y: 280, sea: true });
    expect(groundAt([tile('2:9', 200, 280, 280)], 100)).toBeNull();
  });

  it('keeps strips exactly on the ground line, also where the slope changes under them', () => {
    const tiles = [tile('2:23', 0, 280, 270), tile('2:23', 128, 270, 250)];
    const pieces = groundStrip(tiles, 120, 60, 0, 6);
    expect(pieces.map((p) => p.uSpan)).toEqual([[0, 38 / 60], [38 / 60, 1]]);
    for (const { quad } of pieces) for (const p of quad.slice(0, 2)) expect(p.y).toBeCloseTo(p.x < 128 ? 280 - (p.x * 10) / 128 : 270 - ((p.x - 128) * 20) / 128);
    const box = sprite(54, '3:86', { texture: tex(32, 20, 16, 10), locH: 64, locV: 268, width: 32, height: 20 });
    const shades = applyLevelLook('rescueblade', [sky('3:44'), ...tiles, box], [], textures, 0)!.sprites.filter((s) => s.texture === shade && s.locZ > 1000);
    expect(shades).toHaveLength(1);
    const [l, r] = shades[0].quad!;
    for (const p of [l, r]) expect(p.y).toBeCloseTo(280 - (p.x * 10) / 128);
    // Under the box itself, not under the spanner sticking out of it.
    expect((l.x + r.x) / 2).toBeLessThan(62);
  });

  it('puts a shadow under things on land, foam around things at sea, nothing under what is lifted', () => {
    const used = (ground: string, locV: number) =>
      applyLevelLook('rescueblade', [sky('3:44'), tile(ground, 200, 280, 280), sprite(54, '3:71', { locV })], [], textures, 0)!.sprites.map((s) => s.texture);
    expect(used('2:23', 280)).toContain(shade);
    expect(used('2:23', 280)).not.toContain(foam);
    expect(used('2:9', 280)).toContain(foam);
    expect(used('2:23', 200)).not.toContain(shade);
  });
});

describe('level sky', () => {
  it('still layers stay put, drifting ones move slower than the ground and always cover the view', () => {
    expect(layerSpan({}, 5000, 900)).toEqual(layerSpan({}, 0, 0));
    const l = { depth: 0.1, wind: 0.2 };
    expect(layerSpan(l, -100, 0).offset).toBeCloseTo(-10);
    expect(layerSpan(l, 0, 10).offset).toBeCloseTo(-2);
    for (const world of [-90000, -3, 0, 7, 90000]) {
      const { offset, period } = layerSpan(l, world, 123);
      expect(offset).toBeLessThanOrEqual(0);
      expect(offset).toBeGreaterThan(-period);
    }
  });

  it('every sky has layers', () => {
    for (const s of Object.keys(SKY_LOOKS)) expect(SKY_LAYERS[s as keyof typeof SKY_LAYERS].length).toBeGreaterThan(0);
  });
});
