/** Player choices for the music, kept between visits (outside the save files). */
const LEVEL_MUSIC_KEY = 'rc_level_music';
const MUSIC_VOLUME_KEY = 'rc_music_volume';

function storage(): Storage | null {
  try {
    return typeof window !== 'undefined' ? window.localStorage : null;
  } catch {
    return null;
  }
}

/** On by default; the original games play no music during a mission. */
export function readLevelMusic(): boolean {
  return storage()?.getItem(LEVEL_MUSIC_KEY) !== '0';
}

export function writeLevelMusic(on: boolean): void {
  try {
    storage()?.setItem(LEVEL_MUSIC_KEY, on ? '1' : '0');
  } catch {
    /* private mode */
  }
}

/** Music volume until the player chooses one, in the menus and the levels. */
export const DEFAULT_MUSIC_VOLUME = 60;

/** Music volume in steps of 10, 0..100. */
export function readMusicVolume(): number {
  const raw = storage()?.getItem(MUSIC_VOLUME_KEY);
  const v = raw === null || raw === undefined ? NaN : Number(raw);
  return Number.isFinite(v) ? clampVolume(v) : DEFAULT_MUSIC_VOLUME;
}

/** Saves what the player changed; a setting never touched keeps following its default. */
export function saveMusicSettings(
  prev: { levelMusic: boolean; musicVolume: number },
  next: { levelMusic: boolean; musicVolume: number },
): void {
  if (next.levelMusic !== prev.levelMusic) writeLevelMusic(next.levelMusic);
  if (next.musicVolume !== prev.musicVolume) writeMusicVolume(next.musicVolume);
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
