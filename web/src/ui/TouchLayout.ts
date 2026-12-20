/**
 * Where the player put the on-screen controls, saved in localStorage (rc_touch_layout).
 *
 * Positions are the control's centre as a fraction (0..1) of the controls overlay, kept
 * separately for landscape and portrait. A control with no saved position uses its CSS default.
 * The size multiplier applies to every control.
 */

export const TOUCH_LAYOUT_KEY = 'rc_touch_layout';

export type TouchOrientation = 'landscape' | 'portrait';

export interface ControlPos {
  x: number;
  y: number;
}

export interface TouchLayout {
  scale: number;
  landscape: Record<string, ControlPos>;
  portrait: Record<string, ControlPos>;
}

/** Sizes offered by the "Dimensione" button, cycled in this order. */
export const TOUCH_SCALES: readonly number[] = [0.8, 1, 1.2, 1.4];

export function defaultTouchLayout(): TouchLayout {
  return { scale: 1, landscape: {}, portrait: {} };
}

function storage(): Storage | null {
  try {
    return typeof window !== 'undefined' ? window.localStorage : null;
  } catch {
    return null;
  }
}

function clamp01(v: number): number {
  return Math.max(0, Math.min(1, v));
}

function readPositions(raw: unknown): Record<string, ControlPos> {
  const out: Record<string, ControlPos> = {};
  if (!raw || typeof raw !== 'object') return out;
  for (const [id, p] of Object.entries(raw as Record<string, unknown>)) {
    const pos = p as { x?: unknown; y?: unknown } | null;
    if (pos && typeof pos.x === 'number' && typeof pos.y === 'number' && Number.isFinite(pos.x) && Number.isFinite(pos.y)) {
      out[id] = { x: clamp01(pos.x), y: clamp01(pos.y) };
    }
  }
  return out;
}

/** Parses a saved layout, ignoring anything malformed. */
export function parseTouchLayout(text: string | null): TouchLayout {
  const layout = defaultTouchLayout();
  if (!text) return layout;
  let data: unknown;
  try {
    data = JSON.parse(text);
  } catch {
    return layout;
  }
  if (!data || typeof data !== 'object') return layout;
  const d = data as Record<string, unknown>;
  if (typeof d.scale === 'number' && TOUCH_SCALES.includes(d.scale)) layout.scale = d.scale;
  layout.landscape = readPositions(d.landscape);
  layout.portrait = readPositions(d.portrait);
  return layout;
}

export function loadTouchLayout(): TouchLayout {
  return parseTouchLayout(storage()?.getItem(TOUCH_LAYOUT_KEY) ?? null);
}

export function saveTouchLayout(layout: TouchLayout): void {
  try {
    storage()?.setItem(TOUCH_LAYOUT_KEY, JSON.stringify(layout));
  } catch {
    // Private mode / quota: the layout just lasts for this visit.
  }
}

export function nextTouchScale(scale: number): number {
  const i = TOUCH_SCALES.indexOf(scale);
  return TOUCH_SCALES[(i + 1) % TOUCH_SCALES.length] ?? 1;
}

/**
 * Top-left corner, in px inside an area of `areaW` x `areaH`, for a control of `w` x `h`
 * whose centre should sit at `pos` (fractions). The control is kept fully inside `bounds`
 * (the area minus the safe-area insets).
 */
export function placeControl(
  pos: ControlPos,
  w: number,
  h: number,
  areaW: number,
  areaH: number,
  bounds: { left: number; top: number; right: number; bottom: number } = { left: 0, top: 0, right: 0, bottom: 0 },
): { left: number; top: number } {
  const minX = bounds.left;
  const maxX = Math.max(minX, areaW - bounds.right - w);
  const minY = bounds.top;
  const maxY = Math.max(minY, areaH - bounds.bottom - h);
  const left = Math.max(minX, Math.min(maxX, pos.x * areaW - w / 2));
  const top = Math.max(minY, Math.min(maxY, pos.y * areaH - h / 2));
  return { left, top };
}
