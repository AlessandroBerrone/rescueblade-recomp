import { describe, expect, it } from 'vitest';
import { createHeadlessRuntime, enterLevelGameplay } from './helpers.ts';

describe('yellow helicopter rotor sound', () => {
  for (const level of [4, 5]) {
    it(`is heard louder as it closes in, from its own side (level ${level})`, () => {
      const { rt, input } = createHeadlessRuntime('rescueblade');
      rt.stepTick(input.update());
      enterLevelGameplay(rt, input, level);

      const calls: { key: string; volume: number; pan: number; dx: number }[] = [];
      const copter = rt.sprite(4);
      rt.ambientSound = (key, file, volume, pan) => {
        expect(file).toBe('audio/seaking-rotor.wav');
        const sp = rt.sprite(Number(key.split('-').at(-1)));
        calls.push({ key, volume, pan, dx: sp.locH - copter.locH });
      };
      // Fly right (towards it) after a short climb off the deck.
      input.keyboard.setKeyForTest('ArrowUp', true);
      input.keyboard.setKeyForTest('ArrowRight', true);
      for (let t = 0; t < 2000 && calls.length < 60; t++) {
        if (t === 40) input.keyboard.setKeyForTest('ArrowUp', false);
        rt.stepTick(input.update());
      }

      expect(calls.length).toBeGreaterThan(0);
      for (const c of calls) {
        expect(c.volume).toBeGreaterThan(0);
        expect(c.volume).toBeLessThanOrEqual(0.55);
        if (Math.abs(c.dx) > 5) expect(Math.sign(c.pan)).toBe(Math.sign(c.dx));
      }
      const byKey = calls.filter((c) => c.key === calls[0].key);
      const far = byKey.reduce((a, b) => (Math.abs(a.dx) > Math.abs(b.dx) ? a : b));
      const near = byKey.reduce((a, b) => (Math.abs(a.dx) < Math.abs(b.dx) ? a : b));
      if (Math.abs(far.dx) - Math.abs(near.dx) > 20) expect(near.volume).toBeGreaterThan(far.volume);
    });
  }

  it('leaves the balloons silent (level 7)', () => {
    const { rt, input } = createHeadlessRuntime('rescueblade');
    rt.stepTick(input.update());
    enterLevelGameplay(rt, input, 7);
    let calls = 0;
    rt.ambientSound = () => { calls++; };
    for (let t = 0; t < 300; t++) rt.stepTick(input.update());
    expect(calls).toBe(0);
  });
});
