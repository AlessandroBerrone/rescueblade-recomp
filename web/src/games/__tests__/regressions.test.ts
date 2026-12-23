import { describe, expect, it } from 'vitest';
import { MENU_FOCUS_BACK, MENU_FOCUS_SETTINGS } from '../../engine/runtime/MovieGlobals.ts';
import { createHeadlessRuntime, enterLevelGameplay, frameOfLabel, loadBundleFromDisk } from './helpers.ts';

type PadState = { axes: number[]; buttons: number[] };

function mockPad(state: PadState): Gamepad {
  return {
    index: 0,
    id: 'Mock Standard Gamepad',
    connected: true,
    mapping: 'standard',
    axes: state.axes,
    buttons: Array.from({ length: 17 }, (_, i) => {
      const v = state.buttons[i] ?? 0;
      return { pressed: v >= 0.5, touched: v > 0, value: v };
    }),
    timestamp: 0,
    vibrationActuator: null as unknown as GamepadHapticActuator,
  };
}

describe('score extraction', () => {
  for (const gameId of ['rescueblade', 'bermuda'] as const) {
    it(`keeps every behavior on sprites that carry more than one (${gameId})`, () => {
      const bundle = loadBundleFromDisk(gameId);
      const multi = bundle.score.flatMap((f) => f.sprites).filter((sp) => (sp.behaviors?.length ?? 0) >= 2);
      expect(multi.length).toBeGreaterThan(0);

      // The sea frame counter only ever lives next to QuadTileFar on one sprite,
      // so it disappears entirely when multi-behavior entries are dropped.
      const names = new Set(bundle.score.flatMap((f) => f.sprites).flatMap((sp) => sp.behaviors ?? []).map((b) => b.name));
      expect(names.has('SeaFrameCounter')).toBe(true);
      expect(names.has('QuadTileFar')).toBe(true);
    });
  }
});

describe('sea animation', () => {
  it('cycles gSeaFrame through all 20 sea tiles during RescueBlade level 1', () => {
    const { rt, input } = createHeadlessRuntime('rescueblade');
    rt.stepTick(input.update());
    enterLevelGameplay(rt, input, 1);

    const seen = new Set<number>();
    for (let t = 0; t < 4 * 21; t++) {
      rt.stepTick(input.update());
      seen.add(rt.globals.gSeaFrame);
    }
    expect([...seen].sort((a, b) => a - b)).toEqual(Array.from({ length: 20 }, (_, i) => i + 1));
  });
});

describe('MovieRuntime.go between ticks', () => {
  it('honours a go() issued outside a tick, like the shell Menu button', () => {
    const { rt, input } = createHeadlessRuntime('rescueblade');
    rt.stepTick(input.update());
    enterLevelGameplay(rt, input, 1);

    rt.go('MenuScreen');
    rt.stepTick(input.update());
    expect(rt.currentFrame).toBe(frameOfLabel(rt, 'MenuScreen'));
  });
});

describe('gamepad drives the game', () => {
  it('confirms menus with A, flies with the stick and pauses with Start', () => {
    const pad: PadState = { axes: [0, 0, 0, 0], buttons: [] };
    const { rt, input } = createHeadlessRuntime('rescueblade', () => [mockPad(pad)]);
    const tick = (n = 1) => {
      for (let i = 0; i < n; i++) rt.stepTick(input.update());
    };
    const tap = (btn: number) => {
      pad.buttons[btn] = 1;
      tick();
      pad.buttons[btn] = 0;
      tick();
    };

    tick();
    tap(0); // A on the start screen
    expect(rt.currentFrame).toBe(frameOfLabel(rt, 'MenuScreen') + 1);

    rt.globals.gLevel = 1;
    rt.go('Level1');
    tick();
    const gameplay = frameOfLabel(rt, 'Level1') + 1;
    for (let i = 0; i < 40 && rt.currentFrame !== gameplay; i++) tap(0);
    expect(rt.currentFrame).toBe(gameplay);
    expect(input.getState().lastActiveDevice).toBe('gamepad');

    // Stick inside the deadzone must not move anything.
    pad.axes[0] = 0.1;
    tick();
    expect(input.getState().axes.moveX).toBe(0);

    // Full right stick: the world scrolls (gXVel) the way the keyboard does.
    pad.axes[0] = 1;
    pad.axes[1] = -1;
    tick(45);
    expect(Math.abs(rt.globals.gXVel)).toBeGreaterThan(0);
    pad.axes[0] = 0;
    pad.axes[1] = 0;

    expect(rt.globals.gPaused).toBe(0);
    tap(9); // Start
    expect(rt.globals.gPaused).toBe(1);
    tap(9);
    expect(rt.globals.gPaused).toBe(0);
  });

  it('maps the analog right trigger and X to the action button, B to cancel', () => {
    const pad: PadState = { axes: [0, 0, 0, 0], buttons: [] };
    const { input } = createHeadlessRuntime('rescueblade', () => [mockPad(pad)]);

    pad.buttons[7] = 0.2; // light trigger touch: below threshold
    expect(input.update().actions.action.isPressed).toBe(false);
    pad.buttons[7] = 0.6;
    expect(input.update().actions.action.isPressed).toBe(true);
    pad.buttons[7] = 0;
    pad.buttons[2] = 1;
    expect(input.update().actions.action.isPressed).toBe(true);
    pad.buttons[2] = 0;
    pad.buttons[1] = 1;
    const st = input.update();
    expect(st.actions.cancel.justPressed).toBe(true);
    expect(st.actions.action.isPressed).toBe(false);
  });
});

describe('level menu without a mouse', () => {
  it('moves through the levels with the D-pad and stick and starts the chosen one with A', () => {
    const pad: PadState = { axes: [0, 0, 0, 0], buttons: [] };
    const { rt, input } = createHeadlessRuntime('rescueblade', () => [mockPad(pad)]);
    const tick = (n = 1) => {
      for (let i = 0; i < n; i++) rt.stepTick(input.update());
    };
    const tap = (btn: number) => {
      pad.buttons[btn] = 1;
      tick();
      pad.buttons[btn] = 0;
      tick();
    };
    const blendOfLevel = (lv: number) => rt.sprite(7 + lv).blend;

    tick();
    tap(0); // A on the start screen
    tick();
    const menu = rt.currentFrame;
    expect(menu).toBe(frameOfLabel(rt, 'MenuScreen') + 1);
    expect(rt.globals.gMenuFocus).toBe(1);
    tick();
    expect(blendOfLevel(1)).toBe(100);

    tap(13); // D-pad down
    tap(13);
    expect(rt.globals.gMenuFocus).toBe(3);
    expect(blendOfLevel(3)).toBe(100);
    expect(blendOfLevel(1)).toBe(50);

    pad.axes[1] = -1; // stick up
    tick();
    pad.axes[1] = 0;
    tick();
    expect(rt.globals.gMenuFocus).toBe(2);

    tap(12); // D-pad up
    tap(12); // above level 1 sits TITLE SELECTION
    expect(rt.globals.gMenuFocus).toBe(MENU_FOCUS_BACK);
    tap(0); // the shell handles A here: the score must not start a level
    expect(rt.currentFrame).toBe(menu);
    tap(12); // wraps to SETTINGS, below the last level
    expect(rt.globals.gMenuFocus).toBe(MENU_FOCUS_SETTINGS);
    tap(0); // the shell opens it: the game stays on the menu
    expect(rt.currentFrame).toBe(menu);
    tap(12);
    expect(rt.globals.gMenuFocus).toBe(9);
    tap(0); // locked level: stays on the menu
    expect(rt.currentFrame).toBe(menu);

    tap(13); // wraps past SETTINGS and TITLE SELECTION to level 1
    tap(13);
    tap(13);
    tap(13);
    tap(0);
    expect(rt.globals.gLevel).toBe(2);
    expect(rt.currentFrame).toBe(frameOfLabel(rt, 'Level2'));
  });

  it('jumps between the groups of levels with LB and RB', () => {
    for (const gameId of ['rescueblade', 'bermuda'] as const) {
      const pad: PadState = { axes: [0, 0, 0, 0], buttons: [] };
      const { rt, input } = createHeadlessRuntime(gameId, () => [mockPad(pad)]);
      const tap = (btn: number) => {
        pad.buttons[btn] = 1;
        rt.stepTick(input.update());
        pad.buttons[btn] = 0;
        rt.stepTick(input.update());
      };
      rt.go('MenuScreen');
      rt.stepTick(input.update());
      tap(13); // the cursor shows on level 1
      tap(13);
      const seen = [rt.globals.gMenuFocus];
      for (const btn of [5, 5, 5, 4]) {
        tap(btn);
        seen.push(rt.globals.gMenuFocus);
      }
      // Same place in each group, wrapping; Bermuda has a single group.
      expect(seen).toEqual(gameId === 'rescueblade' ? [2, 5, 8, 2, 8] : [2, 2, 2, 2, 2]);
    }
  });

  it('works with the keyboard arrows too', () => {
    const { rt, input } = createHeadlessRuntime('bermuda');
    const press = (key: string) => {
      input.keyboard.setKeyForTest(key, true);
      rt.stepTick(input.update());
      input.keyboard.setKeyForTest(key, false);
      rt.stepTick(input.update());
    };
    rt.go('MenuScreen');
    rt.stepTick(input.update());
    rt.stepTick(input.update());
    expect(rt.globals.gMenuFocus).toBe(0);

    press('ArrowDown'); // first press shows the cursor
    expect(rt.globals.gMenuFocus).toBe(1);
    press('ArrowDown');
    press('ArrowDown');
    press('ArrowDown');
    press('ArrowDown'); // past level 4: SETTINGS, then TITLE SELECTION
    expect(rt.globals.gMenuFocus).toBe(MENU_FOCUS_SETTINGS);
    press('ArrowDown');
    expect(rt.globals.gMenuFocus).toBe(MENU_FOCUS_BACK);
    press('ArrowDown'); // wraps to 1
    expect(rt.globals.gMenuFocus).toBe(1);
    press('ArrowUp');
    press('ArrowUp');
    press('ArrowUp'); // TITLE SELECTION, SETTINGS, then level 4
    press('Enter');
    expect(rt.currentFrame).toBe(frameOfLabel(rt, 'Level4'));
  });

  for (const gameId of ['rescueblade', 'bermuda'] as const) {
    it(`hides "CLICK TO SUBMIT SCORE!" (${gameId})`, () => {
      const { rt, input } = createHeadlessRuntime(gameId);
      rt.go('MenuScreen');
      rt.stepTick(input.update());
      rt.stepTick(input.update());
      expect(rt.sprite(2).behaviors.map((b) => b.name)).toContain('High Score Hub - Standard.');
      expect(rt.sprite(2).visible).toBe(false);
    });
  }
});

describe('mission briefing without a mouse', () => {
  for (const gameId of ['rescueblade', 'bermuda'] as const) {
    it(`moves between TAKE OFF and BACK with the D-pad and presses them with A (${gameId})`, () => {
      const pad: PadState = { axes: [0, 0, 0, 0], buttons: [] };
      const { rt, input } = createHeadlessRuntime(gameId, () => [mockPad(pad)]);
      const tick = (n = 1) => {
        for (let i = 0; i < n; i++) rt.stepTick(input.update());
      };
      const tap = (btn: number) => {
        pad.buttons[btn] = 1;
        tick();
        pad.buttons[btn] = 0;
        tick();
      };
      const spriteWith = (behavior: string) =>
        rt.getActiveSprites().find((sp) => sp.behaviors.some((b) => b.name === behavior))!;

      tap(12); // any input, so the gamepad is the last active device
      rt.globals.gLevel = 1;
      rt.go('Level1');
      tick(3);
      const briefing = rt.currentFrame;
      const takeOff = spriteWith('TakeOffButton');
      const back = spriteWith('BackButton');
      expect(rt.globals.gButtonFocus).toBe(takeOff.spriteNum);
      tick(40); // past the fade-in
      expect(takeOff.blend).toBe(100);
      expect(back.blend).toBe(50);

      tap(14); // D-pad left: BACK
      expect(rt.globals.gButtonFocus).toBe(back.spriteNum);
      expect(back.blend).toBe(100);
      expect(takeOff.blend).toBe(50);

      tap(15); // D-pad right: TAKE OFF again
      expect(rt.globals.gButtonFocus).toBe(takeOff.spriteNum);
      tap(15);
      tap(0); // A on BACK: level menu
      expect(rt.currentFrame).not.toBe(briefing);
      tick(2);
      expect(rt.currentFrame).toBe(frameOfLabel(rt, 'MenuScreen') + 1);

      rt.go('Level1');
      tick(3);
      expect(rt.currentFrame).toBe(briefing);
      tap(0); // focus starts on TAKE OFF: A goes on
      expect(rt.currentFrame).toBe(briefing + 1);
    });
  }
});

describe('score channel sprite properties', () => {
  const spriteAt = (gameId: 'rescueblade' | 'bermuda', frame: number, spriteNum: number) => {
    const bundle = loadBundleFromDisk(gameId);
    const sp = bundle.score[frame - 1].sprites.find((s) => s.spriteNum === spriteNum);
    if (!sp) throw new Error(`no sprite ${spriteNum} in frame ${frame}`);
    return sp;
  };

  it('reads rotation from the right bytes (flames upright, steam valve tilted)', () => {
    // Flames in Nuclear Combustion used to come out rotated by 255 degrees.
    expect(spriteAt('rescueblade', 30, 74).rotation).toBe(0);
    expect(spriteAt('rescueblade', 29, 9).rotation).toBeCloseTo(40.79, 2);
    expect(spriteAt('rescueblade', 33, 21).rotation).toBe(180);
  });

  it('applies the score blend (the winch cable is drawn at 30%)', () => {
    const { rt, input } = createHeadlessRuntime('rescueblade');
    rt.stepTick(input.update());
    enterLevelGameplay(rt, input, 2);
    expect(rt.sprite(5).member).toBe(45);
    expect(rt.sprite(5).blend).toBe(30);
  });
});

describe('cable guy at take-off', () => {
  for (const [gameId, level] of [['rescueblade', 2], ['bermuda', 1]] as const) {
    it(`rides inside the copter until the winch pays out (${gameId} level ${level})`, () => {
      const { rt, input } = createHeadlessRuntime(gameId);
      rt.stepTick(input.update());
      enterLevelGameplay(rt, input, level);
      for (let t = 0; t < 5; t++) rt.stepTick(input.update());
      const guy = rt.sprite(6);
      const cable = rt.sprite(5);
      expect(rt.globals.gCableLength).toBe(0);
      expect(guy.visible).toBe(false);
      expect(cable.visible).toBe(false);

      guy.vars.cableState = 'GODOWN';
      for (let t = 0; t < 10; t++) rt.stepTick(input.update());
      expect(rt.globals.gCableLength).toBeGreaterThan(0);
      expect(guy.visible).toBe(true);
      expect(cable.visible).toBe(true);

      guy.vars.cableState = 'GOUP';
      for (let t = 0; t < 20; t++) rt.stepTick(input.update());
      expect(rt.globals.gCableLength).toBe(0);
      expect(guy.visible).toBe(false);
    });
  }
});

describe('cable guy after TAKE OFF with the A button', () => {
  it('does not lower the winch when the A that started the level is let go', () => {
    // On a phone A is both "confirm" (TAKE OFF) and the winch.
    const { rt, input } = createHeadlessRuntime('rescueblade');
    rt.stepTick(input.update());
    rt.globals.gLevel = 2;
    rt.go('Level2');
    rt.stepTick(input.update());
    const gameplay = frameOfLabel(rt, 'Level2') + 1;
    const pressA = (down: boolean) => {
      input.touch.setAction('action', down);
      input.touch.setAction('confirm', down);
    };
    for (let t = 0; t < 300 && rt.currentFrame !== gameplay; t++) {
      pressA(true);
      rt.stepTick(input.update());
    }
    expect(rt.currentFrame).toBe(gameplay);
    for (let t = 0; t < 3; t++) rt.stepTick(input.update());
    pressA(false);
    for (let t = 0; t < 30; t++) rt.stepTick(input.update());
    expect(rt.globals.gCableLength).toBe(0);
    expect(rt.sprite(6).visible).toBe(false);

    // A fresh tap in flight still lowers the winch.
    pressA(true);
    rt.stepTick(input.update());
    pressA(false);
    for (let t = 0; t < 10; t++) rt.stepTick(input.update());
    expect(rt.globals.gCableLength).toBeGreaterThan(0);
    expect(rt.sprite(6).visible).toBe(true);
  });
});

describe('near ground tiles', () => {
  it('starts the five near strips on consecutive map tiles, like Lingo integer()', () => {
    const { rt, input } = createHeadlessRuntime('rescueblade');
    rt.stepTick(input.update());
    enterLevelGameplay(rt, input, 1);
    // Level 1 scenery ids around the start are 1, 2, 0, 0, 0 (tiles 15..19),
    // which the near strips show as members 69, 70, 68, 68, 68. Truncating
    // instead of rounding made the first two strips start one tile late.
    const members = [50, 51, 52, 53, 54].map((n) => rt.sprite(n).member);
    expect(members).toEqual([69, 70, 68, 68, 68]);
  });
});

describe('score counter', () => {
  it('settles on the exact score instead of one point below', () => {
    const { rt, input } = createHeadlessRuntime('rescueblade');
    rt.stepTick(input.update());
    enterLevelGameplay(rt, input, 1);
    rt.globals.gScore = 500;
    for (let t = 0; t < 60; t++) rt.stepTick(input.update());
    const digits = [17, 16, 15, 14, 13, 12, 11].map((n) => rt.sprite(n).member - 50).join('');
    expect(digits).toBe('0000500');
  });

  it('never stretches the 1x1 "no scenery" pixel into a block on the horizon, in any level', () => {
    for (const [gameId, levels] of [['rescueblade', 9], ['bermuda', 4]] as const) {
      const { rt, input } = createHeadlessRuntime(gameId);
      rt.stepTick(input.update());
      for (let lv = 1; lv <= levels; lv++) {
        enterLevelGameplay(rt, input, lv);
        input.keyboard.setKeyForTest('ArrowUp', true);
        input.keyboard.setKeyForTest('ArrowRight', true);
        for (let t = 0; t < 90; t++) {
          rt.stepTick(input.update());
          const blocks = rt
            .toRenderSprites()
            .filter((s) => s.texture?.width === 1 && s.texture.height === 1 && s.width * s.height > 1);
          expect(blocks.map((s) => s.spriteNum), `${gameId} level ${lv}`).toEqual([]);
        }
        input.keyboard.setKeyForTest('ArrowUp', false);
        input.keyboard.setKeyForTest('ArrowRight', false);
      }
    }
  });
});

describe('graphics check fixes', () => {
  it('keys the submarine warheads on their magenta back colour, not white', () => {
    const { rt, input } = createHeadlessRuntime('rescueblade');
    enterLevelGameplay(rt, input, 8);
    const warheads = rt.toRenderSprites().filter((sp) => sp.ink === 36 && rt.sprite(sp.spriteNum).member === 191);
    expect(warheads.length).toBeGreaterThan(0);
    for (const w of warheads) expect(w.keyColor).toEqual([255, 0, 255]);
  });

  it('draws every pose of a waving survivor at its own size, leaving the rescue box alone', () => {
    const { rt, input } = createHeadlessRuntime('rescueblade');
    enterLevelGameplay(rt, input, 5);
    const sizes: Record<number, [number, number]> = { 64: [13, 15], 65: [8, 18], 66: [6, 20] };
    const sp = rt.getActiveSprites().find((s) => s.behaviors.some((b) => b.name === 'Survivor'))!;
    const box = [sp.width, sp.height];
    for (const [member, size] of Object.entries(sizes)) {
      sp.member = Number(member);
      const drawn = rt.toRenderSprites().find((s) => s.spriteNum === sp.spriteNum)!;
      expect([drawn.width, drawn.height]).toEqual(size);
      expect([sp.width, sp.height]).toEqual(box);
    }
  });

  it('draws the Bermuda underwater backdrop at its natural size so it meets the surface at y=80', () => {
    const { rt, input } = createHeadlessRuntime('bermuda');
    enterLevelGameplay(rt, input, 4);
    const backdrop = rt.sprite(1);
    expect(backdrop.member).toBe(153);
    const rect = rt.getSpriteRect(backdrop);
    expect(rect.top).toBeLessThanOrEqual(80);
    expect(rect.bottom).toBeGreaterThanOrEqual(255);
  });
});

describe('widened view ground', () => {
  it('keeps every tile of a ring together when a sprite after the ring stops the copter mid-tick', async () => {
    const { setWideMargin } = await import('../../engine/runtime/WideView.ts');
    setWideMargin(140);
    try {
      const { rt, input } = createHeadlessRuntime('rescueblade');
      enterLevelGameplay(rt, input, 4);
      // Level 4's yellow helicopter (sprite 80) zeroes gXVel when it rams the copter, as the
      // seagulls do; here it does so on every tick while the copter tries to fly right.
      rt.sprite(80).behaviors.push({ name: 'TestStopCopter', spriteNum: 80, exitFrame(ctx) { ctx.globals.gXVel = 0; } });
      for (let t = 0; t < 120; t++) {
        const copter = rt.sprite(4);
        copter.vars.tiltAngle = -25;
        if (copter.locV > 120) copter.vars.Yvel = -2;
        rt.stepTick(input.update());
      }
      for (const name of ['QuadTileNear', 'QuadTileFar']) {
        const xs = rt.getActiveSprites()
          .filter((sp) => sp.behaviors.some((b) => b.name === name))
          .map((sp) => sp.locH)
          .sort((a, b) => a - b);
        expect(xs.length).toBeGreaterThan(name === 'QuadTileNear' ? 5 : 9);
        for (let i = 1; i < xs.length; i++) expect(xs[i] - xs[i - 1]).toBeCloseTo(128, 6);
      }
    } finally {
      setWideMargin(0);
    }
  });
});

describe('level 4 oil rig', () => {
  it('scrolls steadily across the screen instead of flashing between two places', () => {
    const { rt, input } = createHeadlessRuntime('rescueblade');
    enterLevelGameplay(rt, input, 4);
    const rig = rt.getActiveSprites().find((s) => s.behaviors.some((b) => b.name === 'OilRig'))!;
    const beh = rig.behaviors.find((b) => b.name === 'OilRig')!;
    for (const vel of [16, -16]) {
      rt.globals.gXVel = vel;
      rt.globals.gXOffset = 0;
      let prev = rig.locH;
      let onScreen = 0;
      // Two full loops of the rig's 1408 px world (44 tiles at quarter speed).
      for (let t = 0; t < 1408; t++) {
        beh.exitFrame!(rt, rig);
        const step = rig.locH - prev;
        // Only a whole-loop wrap may jump, and never while the rig is in view.
        if (Math.abs(step) > 8) {
          expect(Math.abs(Math.abs(step) - 1408)).toBeLessThan(8);
          expect(prev < -64 || prev > 576).toBe(true);
          expect(rig.locH < -64 || rig.locH > 576).toBe(true);
        }
        if (rig.locH > 0 && rig.locH < 512) onScreen++;
        prev = rig.locH;
      }
      expect(onScreen).toBeGreaterThan(100);
    }
  });
});

describe('terrain scenery size', () => {
  it('draws level 6 cooling towers at their own 128x160 size, so the workers stand on top', () => {
    const { rt, input } = createHeadlessRuntime('rescueblade');
    rt.stepTick(input.update());
    enterLevelGameplay(rt, input, 6);
    rt.stepTick(input.update());

    const scenery = [50, 51, 52, 53, 54].map((n) => rt.sprite(n));
    const tower = scenery.find((sp) => sp.member === 148);
    expect(tower).toBeDefined();
    expect([tower!.width, tower!.height]).toEqual([128, 160]);
    for (const sp of scenery) {
      const bmp = rt.bundle.membersByKey.get(`${sp.castLib}:${sp.member}`)?.bitmap;
      expect([sp.width, sp.height]).toEqual([bmp!.width, bmp!.height]);
    }
  });
});

describe('ground rows', () => {
  it('draws the far row bottom edge exactly on the near row top edge, so no hairline shows on slopes', () => {
    const { rt, input } = createHeadlessRuntime('rescueblade');
    enterLevelGameplay(rt, input, 1);
    for (let t = 0; t < 60; t++) {
      rt.globals.gXVel = -9; // scroll over the first hill
      rt.stepTick(input.update());
      const quads = (name: string) =>
        rt.getActiveSprites().filter((sp) => sp.quad && sp.behaviors.some((b) => b.name === name)).map((sp) => sp.quad!);
      const farBottoms = new Set(quads('QuadTileFar').flatMap((q) => [`${q[3].x},${q[3].y}|${q[2].x},${q[2].y}`]));
      for (const q of quads('QuadTileNear')) expect(farBottoms.has(`${q[0].x},${q[0].y}|${q[1].x},${q[1].y}`)).toBe(true);
    }
  });
});
