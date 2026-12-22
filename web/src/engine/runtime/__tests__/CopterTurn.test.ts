import { existsSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';
import { createHeadlessRuntime, enterLevelGameplay } from '../../../games/__tests__/helpers.ts';
import { COPTERS } from '../../../ui/CopterPrefs.ts';
import type { TextureEntry } from '../../render/types.ts';
import { HeadingFollower, turnFrame, turnKeys } from '../CopterTurn.ts';

describe('turnFrame', () => {
  it('keeps the original frames on the original headings, in the same rotor pose', () => {
    expect(turnFrame(1, 1)).toEqual({ member: 1, key: null });
    expect(turnFrame(21, 42)).toEqual({ member: 42, key: null });
    expect(turnFrame(11, 30)).toEqual({ member: 32, key: null });
  });

  it('picks an in-between frame every quarter step', () => {
    expect(turnFrame(1.25, 1)).toEqual({ member: 1, key: 'a01' });
    expect(turnFrame(20.75, 42)).toEqual({ member: 42, key: 'b79' });
  });

  it('every in-between frame exists for every helicopter', () => {
    const root = resolve(dirname(fileURLToPath(import.meta.url)), '../../../../../extracted/rescueblade/assets/bitmaps_hd/turn');
    expect(turnKeys()).toHaveLength(120);
    for (const { id } of COPTERS) {
      expect(turnKeys().filter((k) => !existsSync(resolve(root, id, `${k}.webp`))), id).toEqual([]);
    }
  });
});

describe('HeadingFollower', () => {
  it('turns evenly while the game steps, never jumps a whole step, and settles exactly', () => {
    const f = new HeadingFollower(21);
    let target = 21;
    let prev = 21;
    for (let t = 0; t < 40; t++) {
      if (t % 2 === 0) target--;
      const h = f.tick(target);
      expect(prev - h).toBeGreaterThan(0);
      expect(prev - h).toBeLessThanOrEqual(0.5 + 1e-9);
      prev = h;
    }
    expect(prev - target).toBeLessThan(2);
    for (let t = 0; t < 20; t++) f.tick(target);
    expect(f.heading).toBe(target);
  });
});

describe('the player helicopter turning', () => {
  it('shows in-between frames with smooth motion only, and leaves the game member alone', () => {
    const { rt, input } = createHeadlessRuntime('rescueblade');
    rt.stepTick(input.update());
    enterLevelGameplay(rt, input, 1);
    const turn = new Map(turnKeys().map((k) => [k, { width: 128, height: 32, key: k } as unknown as TextureEntry]));
    rt.bundle.copterTurn = turn;
    const drawn = () => rt.toRenderSprites().find((s) => s.spriteNum === 4)!.texture;
    input.keyboard.setKeyForTest('ArrowUp', true); // off the ground
    input.keyboard.setKeyForTest('ArrowLeft', true);
    const step = 1 / rt.getFrameRate();
    rt.smoothMotion = true;
    const seen = new Set<unknown>();
    for (let t = 0; t < 240; t++) {
      rt.updateFixedTimestep(step / 2, input.update());
      const tex = drawn();
      if ([...turn.values()].includes(tex!)) seen.add(tex);
      rt.smoothMotion = false;
      expect([...turn.values()]).not.toContain(drawn());
      rt.smoothMotion = true;
    }
    expect(seen.size).toBeGreaterThan(30);
    expect([1, 22]).toContain(rt.sprite(4).member);
  });
});
