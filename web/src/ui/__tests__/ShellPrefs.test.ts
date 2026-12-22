import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import * as prefs from '../ShellPrefs.ts';

describe('shell preferences', () => {
  const data = new Map<string, string>();
  beforeEach(() => {
    data.clear();
    vi.stubGlobal('localStorage', {
      getItem: (k: string) => data.get(k) ?? null,
      setItem: (k: string, v: string) => void data.set(k, v),
    });
  });
  afterEach(() => vi.unstubAllGlobals());

  it('starts from the defaults', () => {
    expect(prefs.readHdHud()).toBe(true);
    expect(prefs.readLevelFx()).toBe(true);
    expect(prefs.readSoundOn()).toBe(true);
    expect(prefs.readVolume()).toBe(80);
    expect(prefs.readDeadzone()).toBe(15);
    expect(prefs.readProControls()).toBeNull();
    expect(prefs.readSetupDone()).toBe(false);
  });

  it('remembers every choice', () => {
    prefs.writeHdHud(false);
    prefs.writeLevelFx(false);
    prefs.writeSoundOn(false);
    prefs.writeVolume(0);
    prefs.writeDeadzone(30);
    prefs.writeProControls(false);
    prefs.writeSetupDone();
    expect(prefs.readHdHud()).toBe(false);
    expect(prefs.readLevelFx()).toBe(false);
    expect(prefs.readSoundOn()).toBe(false);
    expect(prefs.readVolume()).toBe(0);
    expect(prefs.readDeadzone()).toBe(30);
    expect(prefs.readProControls()).toBe(false);
    expect(prefs.readSetupDone()).toBe(true);
  });

  it('ignores broken values and blocked storage', () => {
    data.set('rc_volume', 'loud');
    data.set('rc_deadzone', '900');
    expect(prefs.readVolume()).toBe(80);
    expect(prefs.readDeadzone()).toBe(15);
    vi.stubGlobal('localStorage', { getItem: () => { throw new Error('blocked'); }, setItem: () => { throw new Error('blocked'); } });
    expect(prefs.readVolume()).toBe(80);
    expect(() => prefs.writeVolume(10)).not.toThrow();
  });
});
