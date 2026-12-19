import { beforeEach, describe, expect, it } from 'vitest';
import { readLevelMusic, readMusicVolume, saveMusicSettings } from '../MusicPrefs.ts';

function fakeStorage(): Storage {
  const m = new Map<string, string>();
  return {
    getItem: (k: string) => m.get(k) ?? null,
    setItem: (k: string, v: string) => void m.set(k, v),
    removeItem: (k: string) => void m.delete(k),
    clear: () => m.clear(),
    key: () => null,
    get length() {
      return m.size;
    },
  };
}

describe('saveMusicSettings', () => {
  beforeEach(() => {
    (globalThis as { window?: unknown }).window = { localStorage: fakeStorage() };
  });

  it('lowers the music to 70% the first time level music is turned on', () => {
    const prev = { levelMusic: false, musicVolume: 100 };
    const next = { levelMusic: true, musicVolume: 100 };
    saveMusicSettings(prev, next);
    expect(next.musicVolume).toBe(70);
    expect(readMusicVolume()).toBe(70);
    expect(readLevelMusic()).toBe(true);
  });

  it('keeps a volume the player already chose', () => {
    saveMusicSettings({ levelMusic: false, musicVolume: 100 }, { levelMusic: false, musicVolume: 90 });
    const next = { levelMusic: true, musicVolume: 90 };
    saveMusicSettings({ levelMusic: false, musicVolume: 90 }, next);
    expect(next.musicVolume).toBe(90);
    expect(readMusicVolume()).toBe(90);
  });
});
