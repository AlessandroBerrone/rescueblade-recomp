import { afterEach, describe, expect, it } from 'vitest';
import { createBehaviorRegistry } from '../../../games/registry.ts';
import { InputManager } from '../../InputManager.ts';
import { SoundEngine } from '../../audio/SoundEngine.ts';
import type { TextTextureCache } from '../../render/TextTextureCache.ts';
import type { MovieRuntimeContext, SpriteInstance } from '../DirectorTypes.ts';
import { createInitialGlobals } from '../MovieGlobals.ts';
import { MovieRuntime } from '../MovieRuntime.ts';
import { earnedLockOut, effectiveLockOut, isUnlockAll, onUnlockAllChange, setUnlockAll } from '../LevelUnlock.ts';
import { loadBundleFromDisk } from '../../../games/__tests__/helpers.ts';

afterEach(() => setUnlockAll(false));

describe('earnedLockOut', () => {
  it('opens 4-6 after 1-3 are all scored, and 7-9 after 4-6', () => {
    expect(earnedLockOut([0, 0, 0, 0, 0, 0, 0, 0, 0])).toBe('0');
    expect(earnedLockOut([10, 20, 0, 0, 0, 0, 0, 0, 0])).toBe('0');
    expect(earnedLockOut([10, 20, 30, 0, 0, 0, 0, 0, 0])).toBe('1');
    expect(earnedLockOut([10, 20, 30, 5, 5, 0, 0, 0, 0])).toBe('1');
    expect(earnedLockOut([10, 20, 30, 5, 5, 5, 0, 0, 0])).toBe('2');
  });
});

describe('unlock-all setting', () => {
  it('overrides the earned tier only while on', () => {
    const seen: boolean[] = [];
    const off = onUnlockAllChange((on) => seen.push(on));
    expect(effectiveLockOut('0')).toBe(0);
    setUnlockAll(true);
    expect(isUnlockAll()).toBe(true);
    expect(effectiveLockOut('0')).toBe(2);
    setUnlockAll(false);
    expect(effectiveLockOut('1')).toBe(1);
    off();
    expect(seen).toEqual([true, false]);
  });
});

describe('choose-level menu', () => {
  const pick = (targetLv: number, lock: string) => {
    const behavior = createBehaviorRegistry('rescueblade').get('ChooseLevelButtons')!();
    const globals = createInitialGlobals('RBlade');
    globals.gLockOut = lock;
    let went: string | number | null = null;
    const ctx = {
      bundle: { gameId: 'rescueblade' },
      globals,
      go: (t: string | number) => { went = t; },
      puppetSound: () => undefined,
      sprite: () => ({ blend: 100 }) as SpriteInstance,
    } as unknown as MovieRuntimeContext;
    behavior.mouseUp!(ctx, { spriteNum: targetLv + 7 } as SpriteInstance);
    return went;
  };

  it('keeps unearned levels locked, and opens them all with the setting on', () => {
    expect(pick(3, '0')).toBe('Level3');
    expect(pick(7, '0')).toBeNull();
    expect(pick(7, '1')).toBeNull();
    setUnlockAll(true);
    expect(pick(7, '0')).toBe('Level7');
    setUnlockAll(false);
    expect(pick(7, '0')).toBeNull();
  });

  it('R+I+X turns the setting on without writing the saved tier', () => {
    const data = new Map<string, string>();
    const storage = { getItem: (k: string) => data.get(k) ?? null, setItem: (k: string, v: string) => void data.set(k, v) };
    const input = new InputManager({ getGamepads: () => [] });
    const rt = new MovieRuntime(
      loadBundleFromDisk('rescueblade'), input, new SoundEngine(),
      { getOrCreate: () => ({}), heightOf: () => 16 } as unknown as TextTextureCache,
      createBehaviorRegistry('rescueblade'), storage,
    );
    rt.go('MenuScreen');
    rt.stepTick(input.update());
    rt.stepTick(input.update());
    for (const code of ['KeyR', 'KeyI', 'KeyX']) input.keyboard.setKeyForTest(code, true);
    rt.stepTick(input.update());
    expect(isUnlockAll()).toBe(true);
    expect(data.get('rc_pref_RBlade')).toBe('0');
  });
});
