/** Player choices for the menu theme, kept between visits (outside the save files). */
const LEVEL_MUSIC_KEY = 'rc_level_music';
const MUSIC_VOLUME_KEY = 'rc_music_volume';

function storage(): Storage | null {
  try {
    return typeof window !== 'undefined' ? window.localStorage : null;
  } catch {
    return null;
  }
}

/** Off by default: the original games play no music during a mission. */
export function readLevelMusic(): boolean {
  return storage()?.getItem(LEVEL_MUSIC_KEY) === '1';
}

export function writeLevelMusic(on: boolean): void {
  try {
    storage()?.setItem(LEVEL_MUSIC_KEY, on ? '1' : '0');
  } catch {
    /* private mode */
  }
}

/** Music volume in steps of 10, 0..100 (default 100). */
export function readMusicVolume(): number {
  const raw = storage()?.getItem(MUSIC_VOLUME_KEY);
  const v = raw === null || raw === undefined ? NaN : Number(raw);
  return Number.isFinite(v) ? clampVolume(v) : 100;
}

export function writeMusicVolume(v: number): void {
  try {
    storage()?.setItem(MUSIC_VOLUME_KEY, String(clampVolume(v)));
  } catch {
    /* private mode */
  }
}

export function clampVolume(v: number): number {
  return Math.max(0, Math.min(100, Math.round(v / 10) * 10));
}
