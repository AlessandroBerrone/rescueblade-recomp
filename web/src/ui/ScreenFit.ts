/**
 * How the 512x330 game fills a full screen. "16:9" widens the picture up to a 16:9 shape
 * (a 16:9 monitor or phone is filled edge to edge, a wider one keeps thin bars), "Originale"
 * keeps the original shape with black bars at the sides. The choice is remembered.
 */

export const STAGE_ASPECT = 512 / 330;
export const WIDE_ASPECT = 16 / 9;
const PREF_KEY = 'rc_widescreen';

/** Shape of the picture for a screen of viewW x viewH: never narrower than the original, never wider than 16:9. */
export function fitAspect(viewW: number, viewH: number, wide: boolean): number {
  if (!wide || viewW <= 0 || viewH <= 0) return STAGE_ASPECT;
  return Math.max(STAGE_ASPECT, Math.min(WIDE_ASPECT, viewW / viewH));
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

export function readWidePref(): boolean {
  try {
    return localStorage.getItem(PREF_KEY) !== '0';
  } catch {
    return true;
  }
}

export function writeWidePref(on: boolean): void {
  try {
    localStorage.setItem(PREF_KEY, on ? '1' : '0');
  } catch {
    // Private mode: the choice just isn't remembered.
  }
}
