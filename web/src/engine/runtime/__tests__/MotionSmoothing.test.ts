import { describe, expect, it } from 'vitest';
import { createHeadlessRuntime, enterLevelGameplay } from '../../../games/__tests__/helpers.ts';
import type { SpriteInstance } from '../DirectorTypes.ts';
import { blendPose, capturePose, MAX_STEP } from '../MotionSmoothing.ts';

function sprite(over: Partial<SpriteInstance> = {}): SpriteInstance {
  return {
    spriteNum: 1, castLib: 3, member: 10, locH: 0, locV: 0, width: 32, height: 32, locZ: 1,
    blend: 100, rotation: 0, flipH: false, flipV: false, ink: 0, quad: null, visible: true,
    text: null, vars: {}, behaviors: [], ...over,
  };
}

describe('blendPose', () => {
  it('places the sprite between its last two poses', () => {
    const prev = capturePose(sprite({ locH: 10, locV: 20, rotation: 350 }));
    const pose = blendPose(prev, sprite({ locH: 20, locV: 40, rotation: 10 }), 0.5)!;
    expect(pose.locH).toBe(15);
    expect(pose.locV).toBe(30);
    expect(pose.rotation).toBe(360); // the short way round, not back through 180
  });

  it('draws jumps (wraps, respawns) where they land', () => {
    const prev = capturePose(sprite({ locH: 10 }));
    expect(blendPose(prev, sprite({ locH: 10 + MAX_STEP + 1 }), 0.5)).toBeNull();
    const q = (y: number) => [{ x: 0, y }, { x: 10, y }, { x: 10, y: y + 5 }, { x: 0, y: y + 5 }] as const;
    const prevQ = capturePose(sprite({ quad: q(300) }));
    expect(blendPose(prevQ, sprite({ quad: q(-900) }), 0.5)).toBeNull();
    expect(blendPose(prevQ, sprite({ quad: q(310) }), 0.5)!.quad![0].y).toBe(305);
  });

  it('keeps a new member at its own size', () => {
    const prev = capturePose(sprite({ width: 32 }));
    expect(blendPose(prev, sprite({ member: 11, width: 64, locH: 4 }), 0.5)).toMatchObject({ width: 64, locH: 2 });
  });

  it('does not share the captured quad with the live sprite', () => {
    const live = sprite({ quad: [{ x: 0, y: 0 }, { x: 1, y: 0 }, { x: 1, y: 1 }, { x: 0, y: 1 }] });
    const pose = capturePose(live);
    (live.quad![0] as { x: number }).x = 50;
    expect(pose.quad![0].x).toBe(0);
  });
});

describe('MovieRuntime smooth motion', () => {
  it('draws in-flight sprites between ticks only when turned on', () => {
    const { rt, input } = createHeadlessRuntime('rescueblade');
    rt.stepTick(input.update());
    enterLevelGameplay(rt, input, 1);
    input.keyboard.setKeyForTest('ArrowUp', true);
    input.keyboard.setKeyForTest('ArrowRight', true);
    const step = 1 / rt.getFrameRate();
    for (let t = 0; t < 20; t++) rt.updateFixedTimestep(step, input.update());

    rt.smoothMotion = true;
    rt.updateFixedTimestep(step * 1.5, input.update()); // one tick, half way into the next
    const before = rt.toRenderSprites();
    rt.smoothMotion = false;
    rt.updateFixedTimestep(0, input.update()); // no tick: same poses, drawn exactly
    const exact = rt.toRenderSprites();

    const moved = before.filter((s) => {
      const e = exact.find((x) => x.spriteNum === s.spriteNum)!;
      return Math.abs(e.locH - s.locH) > 1e-6 || Math.abs(e.locV - s.locV) > 1e-6 || (s.quad && e.quad && s.quad[0].y !== e.quad[0].y);
    });
    expect(moved.length).toBeGreaterThan(0);
  });

  it('marks the flight HUD for the 16:9 view', () => {
    const { rt, input } = createHeadlessRuntime('bermuda');
    rt.stepTick(input.update());
    enterLevelGameplay(rt, input, 1);
    const hud = rt.toRenderSprites().filter((s) => s.hud);
    expect(hud.length).toBeGreaterThanOrEqual(11); // 7 score digits, 2 bars, 2 bezels (+ coconuts)
    expect(hud.every((s) => s.locV < 60)).toBe(true);
  });
});
