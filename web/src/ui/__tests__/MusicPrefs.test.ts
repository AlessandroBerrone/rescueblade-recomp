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

describe('music settings', () => {
  beforeEach(() => {
    (globalThis as { window?: unknown }).window = { localStorage: fakeStorage() };
  });

  it('plays music in the levels at 60% until the player chooses otherwise', () => {
    expect(readLevelMusic()).toBe(true);
    expect(readMusicVolume()).toBe(60);
  });

  it('saves only what the player changed', () => {
    saveMusicSettings({ levelMusic: true, musicVolume: 60 }, { levelMusic: false, musicVolume: 60 });
    expect(readLevelMusic()).toBe(false);
    expect(window.localStorage.getItem('rc_music_volume')).toBeNull();
    saveMusicSettings({ levelMusic: false, musicVolume: 60 }, { levelMusic: true, musicVolume: 90 });
    expect(readLevelMusic()).toBe(true);
    expect(readMusicVolume()).toBe(90);
  });
});
