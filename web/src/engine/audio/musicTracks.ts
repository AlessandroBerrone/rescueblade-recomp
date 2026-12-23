import type { GameId } from '../assets/AssetLoader.ts';

/** A looping piece of music. */
export interface MusicTrack {
  readonly url: string;
  /** Length of one loop; the file may go on past it. */
  readonly loopSec: number;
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

/** Bars x beats per bar at a tempo, as set in scripts/level_music/tracks.py. */
const level = (name: string, bars: number, beats: number, bpm: number): MusicTrack =>
  track(name, (bars * beats * 60) / bpm, LEVEL_GAIN);

/** One track per mission, after what happens in it. */
const LEVEL_MUSIC: Record<GameId, readonly MusicTrack[]> = {
  rescueblade: [
    level('helipads', 40, 4, 100),
    level('cable-guy', 40, 4, 116),
    level('palm-fires', 40, 4, 126),
    level('oil-rig', 44, 4, 126),
    level('storm-force', 80, 3, 156),
    level('meltdown', 48, 4, 138),
    level('ice-station', 48, 4, 126),
    level('sub-zero', 40, 4, 112),
    level('volcano', 56, 4, 152),
  ],
  bermuda: [
    level('tornado', 80, 3, 176),
    level('aliens', 44, 4, 112),
    level('monsters', 44, 4, 120),
    level('sunken-treasure', 36, 4, 92),
  ],
};

/** The music of a score section ("Level3"), or null if it is not a level. */
export function levelMusic(gameId: GameId, section: string | null): MusicTrack | null {
  const m = /^Level(\d+)$/.exec(section ?? '');
  return (m && LEVEL_MUSIC[gameId][Number(m[1]) - 1]) || null;
}
