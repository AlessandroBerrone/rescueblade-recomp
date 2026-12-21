import { describe, expect, it } from 'vitest';
import { createHeadlessRuntime, enterLevelGameplay } from './helpers.ts';

describe('water nozzle', () => {
  it('disappears with the helicopter when it blows up, and stops the spray', () => {
    const { rt, input } = createHeadlessRuntime('rescueblade');
    rt.stepTick(input.update());
    enterLevelGameplay(rt, input, 3);
    for (let t = 0; t < 5; t++) rt.stepTick(input.update());

    const nozzle = rt.sprite(7);
    expect(nozzle.visible).toBe(true);

    rt.globals.gWaterFlow = 1;
    rt.globals.gCopterWrecked = true;
    rt.stepTick(input.update());
    expect(nozzle.visible).toBe(false);
    expect(rt.globals.gWaterFlow).toBe(0);
  });
});
