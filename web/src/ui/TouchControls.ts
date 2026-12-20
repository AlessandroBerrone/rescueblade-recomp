import type { ActionId, VirtualTouchProvider } from '../engine/InputManager.ts';
import { canvasContentRect, onPicture } from './ScreenFit.ts';
import {
  loadTouchLayout,
  nextTouchScale,
  placeControl,
  saveTouchLayout,
  type TouchLayout,
  type TouchOrientation,
} from './TouchLayout.ts';

export interface TouchControlsOptions {
  /** Element that holds the canvas; the controls overlay is appended to it. */
  host: HTMLElement;
  canvas: HTMLCanvasElement;
  touch: VirtualTouchProvider;
  stageWidth: number;
  stageHeight: number;
  onToggleOptions: () => void;
  onToggleFullscreen: () => void;
  fullscreenSupported: boolean;
  /** iPhone Safari: tell the player that the Home Screen app runs full screen. */
  homeScreenHint?: boolean;
  /** Called when the player opens or closes "Sposta controlli". */
  onEditingChange?: (editing: boolean) => void;
}

/** Stick travel in CSS px from the centre to full deflection. */
const STICK_RADIUS = 52;
/** Below this fraction of full deflection the stick reads as centred. */
const STICK_DEADZONE = 0.12;

interface ButtonDef {
  id: string;
  label: string;
  actions: ActionId[];
  className: string;
}

const BUTTONS: ButtonDef[] = [
  // Same mapping as Space on the keyboard / A on a controller.
  { id: 'tc-action', label: 'A', actions: ['action', 'confirm'], className: 'tc-btn tc-btn-main tc-movable' },
  { id: 'tc-back', label: 'B', actions: ['cancel'], className: 'tc-btn tc-btn-small tc-btn-back tc-movable' },
  { id: 'tc-pause', label: '❚❚', actions: ['pause'], className: 'tc-btn tc-btn-small tc-btn-pause tc-movable' },
];

/**
 * On-screen controls for phones and tablets: an analog stick (flight) on the left,
 * action/back/pause buttons on the right, and taps on the stage forwarded as the
 * Director mouse so menus and briefing screens work by touch.
 */
export class TouchControls {
  public readonly root: HTMLElement;
  private readonly opts: TouchControlsOptions;
  private readonly stickZone: HTMLElement;
  private readonly stickBase: HTMLElement;
  private readonly stickKnob: HTMLElement;
  private stickPointer: number | null = null;
  private stickCenterX = 0;
  private stickCenterY = 0;
  private stickRadius = STICK_RADIUS;
  private stagePointer: number | null = null;
  private readonly buttonPointers = new Map<number, ActionId[]>();
  private layout: TouchLayout = loadTouchLayout();
  private editing = false;
  private drag: { el: HTMLElement; pointerId: number; offsetX: number; offsetY: number } | null = null;

  constructor(opts: TouchControlsOptions) {
    this.opts = opts;
    this.root = document.createElement('div');
    this.root.className = 'touch-ui';
    this.root.innerHTML = `
      <div class="tc-top">
        <button type="button" class="tc-icon" id="tc-options" aria-label="Opzioni">⚙</button>
        ${opts.fullscreenSupported ? '<button type="button" class="tc-icon" id="tc-fs" aria-label="Schermo intero">⛶</button>' : ''}
      </div>
      <div class="tc-edit-shade"></div>
      <div class="tc-stick-zone tc-movable" id="tc-stick" aria-label="Stick di volo">
        <div class="tc-stick-base"><div class="tc-stick-knob"></div></div>
      </div>
      ${BUTTONS.map((b) => `<button type="button" id="${b.id}" class="${b.className}">${b.label}</button>`).join('')}
      <div class="tc-edit-bar">
        <span>Trascina i controlli dove ti sono comodi</span>
        <div class="tc-edit-actions">
          <button type="button" data-edit="size">Dimensione</button>
          <button type="button" data-edit="reset">Ripristina</button>
          <button type="button" data-edit="done">Fatto</button>
        </div>
      </div>
      ${opts.homeScreenHint ? '<button type="button" class="tc-home-hint">Per lo schermo intero: Condividi → «Aggiungi alla schermata Home», poi apri il gioco da lì. <b>OK</b></button>' : ''}
      <div class="tc-rotate-hint">Ruota il telefono in orizzontale per uno schermo più grande</div>
    `;
    opts.host.appendChild(this.root);

    this.stickZone = this.root.querySelector('.tc-stick-zone')!;
    this.stickBase = this.root.querySelector('.tc-stick-base')!;
    this.stickKnob = this.root.querySelector('.tc-stick-knob')!;

    this.bindStick();
    this.bindButtons();
    this.bindStage();
    this.bindEditing();
    this.applyLayout();
    // Saved positions are fractions of the screen: re-place them when it changes size or turns.
    window.addEventListener('resize', () => this.applyLayout());

    this.root.querySelector('#tc-options')!.addEventListener('click', () => opts.onToggleOptions());
    this.root.querySelector('.tc-home-hint')?.addEventListener('click', (e) => (e.currentTarget as HTMLElement).remove());
    this.root.querySelector('#tc-fs')?.addEventListener('click', () => opts.onToggleFullscreen());
  }

  private bindStick(): void {
    const zone = this.stickZone;
    zone.addEventListener('pointerdown', (e) => {
      e.preventDefault();
      if (this.editing || this.stickPointer !== null) return;
      this.stickPointer = e.pointerId;
      zone.setPointerCapture?.(e.pointerId);
      const rect = this.stickBase.getBoundingClientRect();
      this.stickCenterX = rect.left + rect.width / 2;
      this.stickCenterY = rect.top + rect.height / 2;
      // The stick grows and shrinks with the control size (120 px base + 2 px border each side).
      this.stickRadius = STICK_RADIUS * (rect.width > 0 ? rect.width / 124 : 1);
      this.stickBase.classList.add('active');
      this.moveStick(e.clientX, e.clientY);
    });
    zone.addEventListener('pointermove', (e) => {
      if (e.pointerId !== this.stickPointer) return;
      e.preventDefault();
      this.moveStick(e.clientX, e.clientY);
    });
    const end = (e: PointerEvent) => {
      if (e.pointerId !== this.stickPointer) return;
      this.stickPointer = null;
      this.stickBase.classList.remove('active');
      this.stickKnob.style.transform = '';
      this.opts.touch.setStick(0, 0);
      this.syncDirections(0, 0);
    };
    zone.addEventListener('pointerup', end);
    zone.addEventListener('pointercancel', end);
    zone.addEventListener('lostpointercapture', end);
  }

  private moveStick(clientX: number, clientY: number): void {
    const radius = this.stickRadius;
    let dx = clientX - this.stickCenterX;
    let dy = clientY - this.stickCenterY;
    const dist = Math.hypot(dx, dy);
    if (dist > radius) {
      dx = (dx / dist) * radius;
      dy = (dy / dist) * radius;
    }
    this.stickKnob.style.transform = `translate(${dx}px, ${dy}px)`;
    const { x, y } = stickToAxes(dx / radius, dy / radius);
    this.opts.touch.setStick(x, y);
    this.syncDirections(x, y);
  }

  /** Digital directions too, for screens that read up/down/left/right instead of the axes. */
  private syncDirections(x: number, y: number): void {
    const t = this.opts.touch;
    t.setAction('left', x < -0.5);
    t.setAction('right', x > 0.5);
    t.setAction('up', y < -0.5);
    t.setAction('down', y > 0.5);
  }

  private bindButtons(): void {
    for (const def of BUTTONS) {
      const btn = this.root.querySelector<HTMLButtonElement>(`#${def.id}`)!;
      btn.addEventListener('pointerdown', (e) => {
        e.preventDefault();
        if (this.editing) return;
        btn.setPointerCapture?.(e.pointerId);
        this.buttonPointers.set(e.pointerId, def.actions);
        btn.classList.add('active');
        for (const a of def.actions) this.opts.touch.setAction(a, true);
        navigator.vibrate?.(8);
      });
      const end = (e: PointerEvent) => {
        if (!this.buttonPointers.has(e.pointerId)) return;
        this.buttonPointers.delete(e.pointerId);
        btn.classList.remove('active');
        for (const a of def.actions) {
          const stillHeld = [...this.buttonPointers.values()].some((acts) => acts.includes(a));
          if (!stillHeld) this.opts.touch.setAction(a, false);
        }
      };
      btn.addEventListener('pointerup', end);
      btn.addEventListener('pointercancel', end);
      btn.addEventListener('lostpointercapture', end);
      // Keep long presses from opening the context menu / text selection.
      btn.addEventListener('contextmenu', (e) => e.preventDefault());
    }
  }

  /** Finger on the game picture acts as the mouse (menu buttons, briefing, "click to continue"). */
  private bindStage(): void {
    const canvas = this.opts.canvas;
    const toStage = (e: PointerEvent) => {
      const rect = canvasContentRect(canvas);
      const p = stageCoords(e.clientX, e.clientY, rect, this.opts.stageWidth, this.opts.stageHeight);
      // The widened sides of the picture count as inside too.
      return { ...p, inside: onPicture(canvas, e.clientX, e.clientY) };
    };
    canvas.addEventListener('pointerdown', (e) => {
      if (e.pointerType === 'mouse' || this.stagePointer !== null) return;
      e.preventDefault();
      this.stagePointer = e.pointerId;
      canvas.setPointerCapture?.(e.pointerId);
      const p = toStage(e);
      this.opts.touch.setTouchPointer(p.x, p.y, true, p.inside);
    });
    canvas.addEventListener('pointermove', (e) => {
      if (e.pointerId !== this.stagePointer) return;
      const p = toStage(e);
      this.opts.touch.setTouchPointer(p.x, p.y, true, p.inside);
    });
    const end = (e: PointerEvent) => {
      if (e.pointerId !== this.stagePointer) return;
      this.stagePointer = null;
      const p = toStage(e);
      // A cancelled touch (e.g. system gesture) must not click whatever is under it.
      const inside = e.type === 'pointercancel' ? false : p.inside;
      this.opts.touch.setTouchPointer(p.x, p.y, false, inside);
    };
    canvas.addEventListener('pointerup', end);
    canvas.addEventListener('pointercancel', end);
  }

  private orientation(): TouchOrientation {
    return this.root.clientHeight > this.root.clientWidth ? 'portrait' : 'landscape';
  }

  private movables(): HTMLElement[] {
    return [...this.root.querySelectorAll<HTMLElement>('.tc-movable')];
  }

  /** Puts every control where the player left it (or back to its CSS spot) at the current size. */
  private applyLayout(): void {
    this.root.style.setProperty('--tc-scale', String(this.layout.scale));
    const sizeBtn = this.root.querySelector<HTMLButtonElement>('[data-edit="size"]');
    if (sizeBtn) sizeBtn.textContent = `Dimensione: ${Math.round(this.layout.scale * 100)}%`;
    const saved = this.layout[this.orientation()];
    for (const el of this.movables()) {
      const pos = saved[el.id];
      if (pos) this.placeAt(el, pos.x, pos.y);
      else for (const p of ['left', 'top', 'right', 'bottom'] as const) el.style[p] = '';
    }
  }

  /** Inside the safe area: a moved control never ends up under the camera cutout or the gesture bar. */
  private safeBounds(): { left: number; top: number; right: number; bottom: number } {
    const cs = getComputedStyle(this.root);
    const px = (v: string) => parseFloat(v) || 0;
    return {
      left: px(cs.paddingLeft),
      top: px(cs.paddingTop),
      right: px(cs.paddingRight),
      bottom: px(cs.paddingBottom),
    };
  }

  private placeAt(el: HTMLElement, fx: number, fy: number): void {
    const { left, top } = placeControl(
      { x: fx, y: fy },
      el.offsetWidth,
      el.offsetHeight,
      this.root.clientWidth,
      this.root.clientHeight,
      this.safeBounds(),
    );
    el.style.left = `${left}px`;
    el.style.top = `${top}px`;
    el.style.right = 'auto';
    el.style.bottom = 'auto';
  }

  public get isEditing(): boolean {
    return this.editing;
  }

  /** "Sposta controlli": the controls stop playing and can be dragged around instead. */
  public startEditing(): void {
    if (this.editing) return;
    this.releaseAll();
    this.editing = true;
    this.root.classList.add('tc-editing');
    // Show them even if a controller had hidden them.
    document.body.classList.remove('touch-hidden');
    this.opts.onEditingChange?.(true);
  }

  public stopEditing(): void {
    if (!this.editing) return;
    this.editing = false;
    this.drag = null;
    this.root.classList.remove('tc-editing');
    for (const el of this.movables()) el.classList.remove('dragging');
    saveTouchLayout(this.layout);
    this.opts.onEditingChange?.(false);
  }

  private bindEditing(): void {
    for (const el of this.movables()) {
      el.addEventListener('pointerdown', (e) => {
        if (!this.editing || this.drag) return;
        e.preventDefault();
        el.setPointerCapture?.(e.pointerId);
        const r = el.getBoundingClientRect();
        this.drag = {
          el,
          pointerId: e.pointerId,
          offsetX: e.clientX - (r.left + r.width / 2),
          offsetY: e.clientY - (r.top + r.height / 2),
        };
        el.classList.add('dragging');
      });
      el.addEventListener('pointermove', (e) => {
        const d = this.drag;
        if (!d || d.el !== el || d.pointerId !== e.pointerId) return;
        e.preventDefault();
        const area = this.root.getBoundingClientRect();
        if (area.width <= 0 || area.height <= 0) return;
        const fx = (e.clientX - d.offsetX - area.left) / area.width;
        const fy = (e.clientY - d.offsetY - area.top) / area.height;
        this.placeAt(el, fx, fy);
        // Store where it actually landed (after keeping it on screen).
        const w = el.offsetWidth;
        const h = el.offsetHeight;
        this.layout[this.orientation()][el.id] = {
          x: (parseFloat(el.style.left) + w / 2) / area.width,
          y: (parseFloat(el.style.top) + h / 2) / area.height,
        };
      });
      const end = (e: PointerEvent) => {
        const d = this.drag;
        if (!d || d.el !== el || d.pointerId !== e.pointerId) return;
        this.drag = null;
        el.classList.remove('dragging');
        saveTouchLayout(this.layout);
      };
      el.addEventListener('pointerup', end);
      el.addEventListener('pointercancel', end);
      el.addEventListener('lostpointercapture', end);
    }

    const bar = this.root.querySelector<HTMLElement>('.tc-edit-bar')!;
    bar.querySelector('[data-edit="done"]')!.addEventListener('click', () => this.stopEditing());
    bar.querySelector('[data-edit="reset"]')!.addEventListener('click', () => {
      // Back to the default spots for this orientation, and the normal size.
      this.layout[this.orientation()] = {};
      this.layout.scale = 1;
      this.applyLayout();
      saveTouchLayout(this.layout);
    });
    bar.querySelector('[data-edit="size"]')!.addEventListener('click', () => {
      this.layout.scale = nextTouchScale(this.layout.scale);
      this.applyLayout();
      saveTouchLayout(this.layout);
    });
  }

  /** Releases everything, e.g. when the page is hidden mid-press. */
  public releaseAll(): void {
    this.stickPointer = null;
    this.stagePointer = null;
    this.buttonPointers.clear();
    this.stickKnob.style.transform = '';
    this.stickBase.classList.remove('active');
    for (const b of this.root.querySelectorAll('.tc-btn')) b.classList.remove('active');
    this.opts.touch.reset();
  }
}

/** Maps a normalised stick offset (−1..1, y down) to game axes with a radial deadzone. */
export function stickToAxes(nx: number, ny: number, deadzone = STICK_DEADZONE): { x: number; y: number } {
  const mag = Math.hypot(nx, ny);
  if (mag <= deadzone) return { x: 0, y: 0 };
  const clamped = Math.min(1, mag);
  const scaled = (clamped - deadzone) / (1 - deadzone);
  return { x: (nx / mag) * scaled, y: (ny / mag) * scaled };
}

/** Converts a client position to stage pixels for a canvas drawn at `rect`. */
export function stageCoords(
  clientX: number,
  clientY: number,
  rect: { left: number; top: number; width: number; height: number },
  stageWidth: number,
  stageHeight: number
): { x: number; y: number; inside: boolean } {
  if (rect.width <= 0 || rect.height <= 0) return { x: 0, y: 0, inside: false };
  const x = ((clientX - rect.left) / rect.width) * stageWidth;
  const y = ((clientY - rect.top) / rect.height) * stageHeight;
  const inside = x >= 0 && y >= 0 && x <= stageWidth && y <= stageHeight;
  return { x, y, inside };
}

/** True on phones/tablets, or when forced with ?touch=1 (and off with ?touch=0). */
export function wantsTouchControls(win: Window = window): boolean {
  const param = new URLSearchParams(win.location.search).get('touch');
  if (param === '1') return true;
  if (param === '0') return false;
  const coarse = win.matchMedia?.('(pointer: coarse)').matches === true;
  const touchOnly = (win.navigator.maxTouchPoints ?? 0) > 0 && win.matchMedia?.('(hover: none)').matches === true;
  return coarse || touchOnly;
}
