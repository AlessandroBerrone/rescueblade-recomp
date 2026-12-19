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

/** Volume the music takes when the player first turns on MUSIC IN LEVELS without having set one. */
export const LEVEL_MUSIC_DEFAULT_VOLUME = 70;

/** True once the player has chosen a music volume (or level music has set its default). */
export function hasMusicVolume(): boolean {
  return storage()?.getItem(MUSIC_VOLUME_KEY) != null;
}

/**
 * Applies a change from the pause menu and saves it. Turning level music on for the first
 * time, with no volume chosen yet, lowers the music to LEVEL_MUSIC_DEFAULT_VOLUME.
 * Mutates `next` so the menu shows the volume in use.
 */
export function saveMusicSettings(
  prev: { levelMusic: boolean; musicVolume: number },
  next: { levelMusic: boolean; musicVolume: number },
): void {
  if (next.levelMusic !== prev.levelMusic) {
    writeLevelMusic(next.levelMusic);
    if (next.levelMusic && !hasMusicVolume()) {
      next.musicVolume = LEVEL_MUSIC_DEFAULT_VOLUME;
      writeMusicVolume(next.musicVolume);
    }
  }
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
