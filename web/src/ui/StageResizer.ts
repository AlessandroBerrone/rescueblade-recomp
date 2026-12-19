/**
 * Lets the player resize the game window on the fly (desktop): drag the grip in the
 * bottom-right corner of the canvas, double-click it to go back to the original 512x330.
 * The chosen width is remembered between visits.
 */

export const STAGE_W = 512;
export const STAGE_H = 330;
export const MIN_STAGE_W = 256;
const PREF_KEY = 'rc_stage_width';

/** Room the page takes around the canvas: body padding (2x20) plus panel padding and border (2x15). */
const SIDE_MARGIN = 70;
/** Room kept above and below the canvas: body padding plus the title row. */
const VERTICAL_MARGIN = 90;

/** Largest canvas width that still fits the browser window, keeping the 512:330 shape. */
export function maxStageWidth(viewW: number, viewH: number): number {
  const byWidth = viewW - SIDE_MARGIN;
  const byHeight = ((viewH - VERTICAL_MARGIN) * STAGE_W) / STAGE_H;
  return Math.max(MIN_STAGE_W, Math.floor(Math.min(byWidth, byHeight)));
}

export function clampStageWidth(w: number, viewW: number, viewH: number): number {
  if (!Number.isFinite(w)) return Math.min(STAGE_W, maxStageWidth(viewW, viewH));
  return Math.round(Math.max(MIN_STAGE_W, Math.min(maxStageWidth(viewW, viewH), w)));
}

/** Width after dragging the corner by (dx, dy): whichever direction asks for more wins. */
export function dragStageWidth(startW: number, dx: number, dy: number): number {
  return startW + Math.max(dx, (dy * STAGE_W) / STAGE_H);
}

export class StageResizer {
  private width: number;
  private readonly grip: HTMLElement;

  constructor(
    host: HTMLElement,
    private readonly target: HTMLElement,
    private readonly onResized: () => void,
  ) {
    this.width = clampStageWidth(readPref() ?? STAGE_W, window.innerWidth, window.innerHeight);
    this.apply();

    this.grip = document.createElement('div');
    this.grip.className = 'stage-grip';
    this.grip.title = 'Trascina per ridimensionare la finestra di gioco (doppio clic: dimensione originale)';
    host.appendChild(this.grip);
    this.bindGrip();

    let pending = 0;
    window.addEventListener('resize', () => {
      window.clearTimeout(pending);
      pending = window.setTimeout(() => this.setWidth(this.width, false), 150);
    });
  }

  public getWidth(): number {
    return this.width;
  }

  /** Sets the canvas width; `remember` saves it as the player's choice. */
  public setWidth(w: number, remember = true): void {
    const next = clampStageWidth(w, window.innerWidth, window.innerHeight);
    const changed = next !== this.width;
    this.width = next;
    this.apply();
    if (remember) writePref(next);
    if (changed || remember) this.onResized();
  }

  private apply(): void {
    this.target.style.setProperty('--stage-w', `${this.width}px`);
  }

  private bindGrip(): void {
    let drag: { id: number; x: number; y: number; w: number } | null = null;

    this.grip.addEventListener('pointerdown', (e) => {
      if (e.button !== 0) return;
      e.preventDefault();
      e.stopPropagation();
      drag = { id: e.pointerId, x: e.clientX, y: e.clientY, w: this.width };
      this.grip.setPointerCapture(e.pointerId);
      document.body.classList.add('stage-resizing');
    });

    this.grip.addEventListener('pointermove', (e) => {
      if (!drag || e.pointerId !== drag.id) return;
      const w = clampStageWidth(
        dragStageWidth(drag.w, e.clientX - drag.x, e.clientY - drag.y),
        window.innerWidth,
        window.innerHeight,
      );
      if (w === this.width) return;
      // Only the CSS size while dragging: the sharper render resolution follows on release.
      this.width = w;
      this.apply();
    });

    const end = (e: PointerEvent) => {
      if (!drag || e.pointerId !== drag.id) return;
      drag = null;
      document.body.classList.remove('stage-resizing');
      this.setWidth(this.width);
    };
    this.grip.addEventListener('pointerup', end);
    this.grip.addEventListener('pointercancel', end);

    this.grip.addEventListener('dblclick', (e) => {
      e.preventDefault();
      e.stopPropagation();
      this.setWidth(STAGE_W);
    });
  }
}

function readPref(): number | null {
  try {
    const v = Number(window.localStorage.getItem(PREF_KEY));
    return Number.isFinite(v) && v > 0 ? v : null;
  } catch {
    return null;
  }
}

function writePref(w: number): void {
  try {
    window.localStorage.setItem(PREF_KEY, String(w));
  } catch {
    // Private mode or blocked storage: the size just isn't remembered.
  }
}
