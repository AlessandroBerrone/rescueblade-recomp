/**
 * How the 512x330 game fills a full screen. Nothing is stretched: a wider screen shows more
 * of the scene at the sides (the sky backdrop is carried out to the edges), the HUD sits
 * on the screen's edges.
 * - "16:9" widens the view up to a 16:9 shape (16:9 and 16:10 screens are filled edge to
 *   edge, wider ones keep bars at the sides);
 * - "Full" widens it to any screen shape up to 2.4:1 (phones like the Pixel 9a at 20:9,
 *   21:9 ultrawide monitors);
 * - "Original" keeps the original shape with black bars at the sides.
 * The choice is remembered.
 */

const STAGE_H = 330;
export const STAGE_ASPECT = 512 / STAGE_H;
export const WIDE_ASPECT = 16 / 9;
/** Widest shape "Full" follows: a little past 21:9 (2.33), so 3440x1440 monitors are filled. */
export const FULL_ASPECT = 2.4;
const PREF_KEY = 'rc_widescreen';

export type ScreenMode = 'wide' | 'full' | 'orig';

/** Button order: 16:9 → Full → Original → 16:9. */
export function nextScreenMode(mode: ScreenMode): ScreenMode {
  return mode === 'wide' ? 'full' : mode === 'full' ? 'orig' : 'wide';
}

export function screenModeLabel(mode: ScreenMode): string {
  return mode === 'wide' ? '16:9' : mode === 'full' ? 'Full' : 'Original';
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

/**
 * The on-screen box of the original 512x330 stage inside the canvas. A widened view
 * keeps the stage centred and adds scene at the sides, so this is the canvas box (or, in
 * full screen, the picture box) cut to the stage's shape around its centre.
 */
export function canvasContentRect(el: HTMLElement): { left: number; top: number; width: number; height: number } {
  return contentRect(el.getBoundingClientRect(), STAGE_ASPECT);
}

/** The whole picture the canvas shows on screen (stage plus any widened sides). */
export function canvasPictureRect(el: HTMLElement): { left: number; top: number; width: number; height: number } {
  const rect = el.getBoundingClientRect();
  if (el instanceof HTMLCanvasElement && el.width > 0 && el.height > 0) return contentRect(rect, el.width / el.height);
  return rect;
}

/** True when a client point is on the picture, widened sides included. */
export function onPicture(el: HTMLElement, clientX: number, clientY: number): boolean {
  const r = canvasPictureRect(el);
  return clientX >= r.left && clientX <= r.left + r.width && clientY >= r.top && clientY <= r.top + r.height;
}

/** Sharpest the game is ever drawn: 4K (2160 lines). Beyond it the cost grows and the eye gains nothing. */
export const MAX_RENDER_SCALE = 2160 / STAGE_H;

/**
 * Render pixels per stage pixel that match the screen one to one, for a picture of shape
 * `aspect` fitted into viewW x viewH CSS px at `dpr` device pixels each. Never above 4K.
 */
export function nativeRenderScale(viewW: number, viewH: number, aspect: number, dpr: number): number {
  if (!(viewW > 0 && viewH > 0 && aspect > 0 && dpr > 0)) return 1;
  return Math.min(MAX_RENDER_SCALE, (Math.min(viewH, viewW / aspect) * dpr) / STAGE_H);
}

/** Saved choice; with none, phones and tablets start on "Full", desktops on "16:9". */
export function readScreenMode(touch = false): ScreenMode {
  const fallback: ScreenMode = touch ? 'full' : 'wide';
  try {
    const v = localStorage.getItem(PREF_KEY);
    return v === '0' ? 'orig' : v === '2' ? 'full' : v === '1' ? 'wide' : fallback;
  } catch {
    return fallback;
  }
}

export function writeScreenMode(mode: ScreenMode): void {
  try {
    localStorage.setItem(PREF_KEY, mode === 'orig' ? '0' : mode === 'full' ? '2' : '1');
  } catch {
    // Private mode: the choice just isn't remembered.
  }
}
