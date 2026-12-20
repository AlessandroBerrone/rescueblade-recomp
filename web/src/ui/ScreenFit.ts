/**
 * How the 512x330 game fills a full screen:
 * - "16:9" widens the picture up to a 16:9 shape (16:9 and 16:10 screens are filled edge to
 *   edge, wider ones keep bars at the sides);
 * - "Pieno" widens it to any screen shape up to 21:9 (phones like the Pixel 9a at 20:9,
 *   ultrawide monitors), at the cost of a stronger horizontal stretch;
 * - "Originale" keeps the original shape with black bars at the sides.
 * The choice is remembered.
 */

export const STAGE_ASPECT = 512 / 330;
export const WIDE_ASPECT = 16 / 9;
/** Widest shape "Pieno" follows: a little past 21:9 (2.33), so 3440x1440 monitors are filled. */
export const FULL_ASPECT = 2.4;
const PREF_KEY = 'rc_widescreen';

export type ScreenMode = 'wide' | 'full' | 'orig';

/** Button order: 16:9 → Pieno → Originale → 16:9. */
export function nextScreenMode(mode: ScreenMode): ScreenMode {
  return mode === 'wide' ? 'full' : mode === 'full' ? 'orig' : 'wide';
}

export function screenModeLabel(mode: ScreenMode): string {
  return mode === 'wide' ? '16:9' : mode === 'full' ? 'Pieno' : 'Originale';
}

/** Shape of the picture for a screen of viewW x viewH: never narrower than the original, never wider than the mode allows. */
export function fitAspect(viewW: number, viewH: number, mode: ScreenMode): number {
  if (mode === 'orig' || viewW <= 0 || viewH <= 0) return STAGE_ASPECT;
  const max = mode === 'full' ? FULL_ASPECT : WIDE_ASPECT;
  return Math.max(STAGE_ASPECT, Math.min(max, viewW / viewH));
}

/**
 * The box the picture really takes inside an element of `rect`, drawn with
 * object-fit: contain at `aspect` (width / height): the element may be the whole screen.
 */
export function contentRect(
  rect: { left: number; top: number; width: number; height: number },
  aspect: number,
): { left: number; top: number; width: number; height: number } {
  if (rect.width <= 0 || rect.height <= 0 || !(aspect > 0)) return rect;
  let width = rect.width;
  let height = rect.width / aspect;
  if (height > rect.height) {
    height = rect.height;
    width = rect.height * aspect;
  }
  return {
    left: rect.left + (rect.width - width) / 2,
    top: rect.top + (rect.height - height) / 2,
    width,
    height,
  };
}

/** The canvas's on-screen picture box, from its drawing buffer's shape. */
export function canvasContentRect(el: HTMLElement): { left: number; top: number; width: number; height: number } {
  const rect = el.getBoundingClientRect();
  if (el instanceof HTMLCanvasElement && el.width > 0 && el.height > 0) {
    return contentRect(rect, el.width / el.height);
  }
  return rect;
}

export function readScreenMode(): ScreenMode {
  try {
    const v = localStorage.getItem(PREF_KEY);
    return v === '0' ? 'orig' : v === '2' ? 'full' : 'wide';
  } catch {
    return 'wide';
  }
}

export function writeScreenMode(mode: ScreenMode): void {
  try {
    localStorage.setItem(PREF_KEY, mode === 'orig' ? '0' : mode === 'full' ? '2' : '1');
  } catch {
    // Private mode: the choice just isn't remembered.
  }
}
