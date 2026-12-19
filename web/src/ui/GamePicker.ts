import type { GameId } from '../engine/assets/AssetLoader.ts';

export interface GameEntry {
  id: GameId;
  title: string;
  subtitle: string;
  /** Thumbnail, relative to the game's asset folder. */
  thumb: string;
}

export const GAME_ENTRIES: readonly GameEntry[] = [
  {
    id: 'rescueblade',
    title: 'RescueBlade',
    subtitle: '9 livelli',
    thumb: 'bitmaps/3_087__COPTER_1.png',
  },
  {
    id: 'bermuda',
    title: 'Bermuda Triangle',
    subtitle: '4 livelli',
    thumb: 'bitmaps/3_209__SU9A55_1.png',
  },
];

const LAST_GAME_KEY = 'rc_last_game';

function isGameId(value: string | null): value is GameId {
  return GAME_ENTRIES.some((e) => e.id === value);
}

/** Reads `?game=` from a query string; null when it is missing or not a known game. */
export function parseGameParam(search: string): GameId | null {
  const value = new URLSearchParams(search).get('game');
  return isGameId(value) ? value : null;
}

/** The game to open: `?game=` wins, then the last one played, then RescueBlade. */
export function initialGame(search: string, storage: Pick<Storage, 'getItem'> | null): GameId {
  const fromUrl = parseGameParam(search);
  if (fromUrl) return fromUrl;
  let last: string | null = null;
  try {
    last = storage?.getItem(LAST_GAME_KEY) ?? null;
  } catch {
    // Blocked storage: fall back to the default.
  }
  return isGameId(last) ? last : 'rescueblade';
}

export function rememberGame(game: GameId): void {
  try {
    window.localStorage.setItem(LAST_GAME_KEY, game);
  } catch {
    // Private mode or blocked storage: the choice just isn't remembered.
  }
}

/** URL of a game, keeping the path and any other query params. */
export function gameUrl(game: GameId, location: Pick<Location, 'pathname' | 'search' | 'hash'>): string {
  const params = new URLSearchParams(location.search);
  params.set('game', game);
  return `${location.pathname}?${params.toString()}${location.hash}`;
}

/** Markup of the two-game switcher shown with the stage. */
export function gamePickerHtml(base: string): string {
  return `
    <div class="game-picker" role="group" aria-label="Scegli il gioco">
      ${GAME_ENTRIES.map((e) => `
        <button type="button" class="game-pick" data-game="${e.id}" aria-pressed="false">
          <img src="${base}assets/${e.id}/${e.thumb}" alt="" draggable="false" />
          <span><b>${e.title}</b><small>${e.subtitle}</small></span>
        </button>`).join('')}
    </div>`;
}
