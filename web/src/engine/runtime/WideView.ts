/**
 * Wider field of view, as in the widescreen recomps of 4:3 games: on a wide screen the
 * player sees further to each side instead of a stretched picture.
 *
 * The original levels build the ground from a fixed ring of tiles that only just covers
 * the 512 px stage (5 near tiles, 9 far ones) and recycle a tile to the other side the
 * moment it leaves the stage. With a wider view that recycling happens in sight, and the
 * corners show the sky through the gap. So when the view is wider, each ring gets more
 * tiles (copies of the score's own tiles) and recycles them past the widened edges.
 */

/** Stage px shown past each side of the 512 px stage at the widest shape the player allows. */
let margin = 0;

export function setWideMargin(px: number): void {
  margin = Math.max(0, Math.round(px));
}

export function wideMargin(): number {
  return margin;
}

const TILE = 128;
/** Slack for the per-tick move before a tile is recycled, so no gap opens for a frame. */
const SLACK = 24;

/**
 * Tiles a ring needs so its edge at `scale` (1: the tile's own row; 0.5: the far rows'
 * horizon edge, drawn halfway towards the centre) always spans the stage plus `e` per side.
 * A ring of n tiles centred on x=256 surely covers 256 ± s·(n·64 − 64) on that edge.
 */
export function tilesNeeded(original: number, e: number, scale: number): number {
  if (e <= 0) return original;
  const reach = (256 + e + SLACK) / scale;
  return Math.max(original, Math.ceil((reach + TILE / 2) / (TILE / 2)));
}

/** Loop window of a ring of `count` tiles: recycled once its centre passes 256 ± count·64. */
export function ringBounds(count: number, tileWidth: number): { left: number; right: number; width: number } {
  const width = count * tileWidth;
  return { left: 256 - width / 2, right: 256 + width / 2, width };
}
