import type { GameId } from '../engine/assets/AssetLoader.ts';

const GAME_IDS: readonly GameId[] = ['rescueblade', 'bermuda'];

function isGameId(value: string | null): value is GameId {
  return GAME_IDS.some((id) => id === value);
}

/** Reads `?game=` from a query string; null (show the split title) when it is missing or unknown. */
export function parseGameParam(search: string): GameId | null {
  const value = new URLSearchParams(search).get('game');
  return isGameId(value) ? value : null;
}

/** URL of a game (or of the split title when `game` is null), keeping any other query params. */
export function gameUrl(game: GameId | null, location: Pick<Location, 'pathname' | 'search' | 'hash'>): string {
  const params = new URLSearchParams(location.search);
  if (game) params.set('game', game);
  else params.delete('game');
  const query = params.toString();
  return `${location.pathname}${query ? `?${query}` : ''}${location.hash}`;
}
