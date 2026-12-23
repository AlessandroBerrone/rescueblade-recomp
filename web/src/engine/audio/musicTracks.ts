import type { GameId } from '../assets/AssetLoader.ts';

/** A looping piece of music. */
export interface MusicTrack {
  readonly url: string;
  /** Length of one loop; the file may go on past it. */
  readonly loopSec: number;
  /** Where in the loop to start playing (default: its beginning). */
  readonly startSec?: number;
}

const track = (name: string, loopSec: number): MusicTrack => ({
  url: `${import.meta.env.BASE_URL}audio/${name}.mp3`,
  loopSec,
});

/** 30 bars of 4/4 at 120 (scripts/make_menu_theme.py). */
export const MENU_MUSIC = track('menu-theme', 60);

// Bars x beats at the tempo set in scripts/make_level_music.py.
const TRAINING = track('training', (40 * 4 * 60) / 108);
const COASTAL = track('coastal', (80 * 3 * 60) / 156);
const FIRE_ICE = track('fire-ice', (48 * 4 * 60) / 126);
const BERMUDA = track('bermuda', (40 * 4 * 60) / 104);
/** Level 9 is the volcano: it comes in at bar 20, where the ice cracks and the fire builds up. */
const FIRE = { ...FIRE_ICE, startSec: (20 * 4 * 60) / 126 };

const LEVEL_MUSIC: Record<GameId, readonly MusicTrack[]> = {
  rescueblade: [TRAINING, TRAINING, TRAINING, COASTAL, COASTAL, COASTAL, FIRE_ICE, FIRE_ICE, FIRE],
  bermuda: [BERMUDA, BERMUDA, BERMUDA, BERMUDA],
};

/** The music of a score section ("Level3"), or null if it is not a level. */
export function levelMusic(gameId: GameId, section: string | null): MusicTrack | null {
  const m = /^Level(\d+)$/.exec(section ?? '');
  return (m && LEVEL_MUSIC[gameId][Number(m[1]) - 1]) || null;
}
