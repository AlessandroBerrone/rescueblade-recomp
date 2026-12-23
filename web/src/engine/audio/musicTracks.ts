import type { GameId } from '../assets/AssetLoader.ts';

/** A looping piece of music. */
export interface MusicTrack {
  readonly url: string;
  /** Length of one loop; the file may go on past it. */
  readonly loopSec: number;
  /** Where in the loop to start playing (default: its beginning). */
  readonly startSec?: number;
  /** Level at 100% music volume (default MENU_GAIN). */
  readonly gain?: number;
}

/** The menu theme plays almost alone. */
export const MENU_GAIN = 0.55;
/** The level tracks, as loud as the menu theme in the files, play over the helicopter's engine: 4 dB more. */
const LEVEL_GAIN = 0.9;

const track = (name: string, loopSec: number, gain: number): MusicTrack => ({
  url: `${import.meta.env.BASE_URL}audio/${name}.mp3`,
  loopSec,
  gain,
});

/** 30 bars of 4/4 at 120 (scripts/make_menu_theme.py). */
export const MENU_MUSIC = track('menu-theme', 60, MENU_GAIN);

// Bars x beats at the tempo set in scripts/make_level_music.py.
const TRAINING = track('training', (40 * 4 * 60) / 108, LEVEL_GAIN);
const COASTAL = track('coastal', (80 * 3 * 60) / 156, LEVEL_GAIN);
const FIRE_ICE = track('fire-ice', (48 * 4 * 60) / 126, LEVEL_GAIN);
const BERMUDA = track('bermuda', (40 * 4 * 60) / 104, LEVEL_GAIN);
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
