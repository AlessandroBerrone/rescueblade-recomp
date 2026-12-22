import type { InputDeviceKind, InputState } from '../engine/input/types.ts';
import type { RenderSprite } from '../engine/render/types.ts';
import {
  backPill, bottomBar, CanvasLayer, fitSize, glass, inside, ORANGE, PALE, pill, ring, roundRect, STAGE_H, STAGE_W,
  text, topBar, wrap, type Rect,
} from './canvasKit.ts';

/**
 * The game's settings, drawn inside the picture in the style of the console menus: tabs, one
 * line per setting, and a line of help for the one in focus. It opens over the start screen,
 * the level menus and the pause menu, with HD or original graphics alike. The same class
 * draws the first-run setup: a few pages with the settings that matter most.
 *
 * Everything works with pointer, touch, keyboard and gamepad. What each setting does and
 * where it is saved is up to the caller (GameShell), which passes the items.
 */

interface ItemBase {
  id: string;
  label: string;
  /** One or two short lines about the setting. */
  help: string;
  /** Left out of the menu while this returns false (e.g. touch controls on a desktop). */
  visible?: () => boolean;
}

export interface ChoiceItem extends ItemBase {
  kind: 'choice';
  options: readonly { value: string; label: string }[];
  get: () => string;
  set: (value: string) => void;
  /** Shown instead of the options while the setting is busy (e.g. loading). */
  busy?: () => string | null;
}

export interface RangeItem extends ItemBase {
  kind: 'range';
  min: number;
  max: number;
  step: number;
  get: () => number;
  set: (value: number) => void;
}

export interface ActionItem extends ItemBase {
  kind: 'action';
  button: string;
  run: () => void;
}

export type SettingsItem = ChoiceItem | RangeItem | ActionItem;

export interface SettingsPage {
  title: string;
  items: readonly SettingsItem[];
  /** Text lines under the items (the CONTROLS tab lists the keys), for the device in use. */
  notes?: (device: InputDeviceKind) => readonly [string, string][];
}

export interface SetupPage {
  title: string;
  intro: string;
  items: readonly SettingsItem[];
  /** Pictures for a single choice item: its options become cards. By option value. */
  pictures?: ReadonlyMap<string, HTMLImageElement>;
}

type Focus = { kind: 'tab' } | { kind: 'row'; i: number } | { kind: 'back' } | { kind: 'next' };
type Mode = 'settings' | 'setup';
type Hit =
  | { r: Rect; kind: 'tab'; i: number }
  | { r: Rect; kind: 'option'; row: number; value: string }
  | { r: Rect; kind: 'row' | 'prev' | 'step' | 'range'; row: number }
  | { r: Rect; kind: 'back' | 'next' };

const PANEL_X = 16;
const PANEL_W = STAGE_W - 2 * PANEL_X;
const TABS_Y = 38;
const TAB_W = 90;
const TAB_GAP = (PANEL_W - 5 * TAB_W) / 4;
const PANEL = { x: PANEL_X, y: 64, w: PANEL_W, h: 194 };
const SETUP_PANEL = { x: PANEL_X, y: 84, w: PANEL_W, h: 178 };
const ROW_H = 34;
const SETUP_ROW_H = 42;
const CONTROL_W = 210;
const CONTROL_H = 21;
const CONTROL_X = PANEL_X + PANEL_W - 10 - CONTROL_W;
/** Right end of a slider, where its percentage is written. */
const RANGE_TEXT_W = 44;
const BACK = { x: 14, y: 300, w: 86, h: 20 };
const SETUP_BACK = { x: 16, y: 270, w: 86, h: 24 };
const SETUP_NEXT = { x: STAGE_W - 16 - 130, y: 270, w: 130, h: 24 };
/** Up to this many options are shown side by side; more become "‹ value ›". */
const MAX_SEGMENTS = 3;

/** The value at stage x of a slider drawn in `r`, on the item's steps. */
export function rangeValueAt(item: Pick<RangeItem, 'min' | 'max' | 'step'>, r: Rect, x: number): number {
  const t = Math.max(0, Math.min(1, (x - r.x) / r.w));
  return snap(item, item.min + t * (item.max - item.min));
}

function snap(item: Pick<RangeItem, 'min' | 'max' | 'step'>, v: number): number {
  const steps = Math.round((v - item.min) / item.step);
  return Math.max(item.min, Math.min(item.max, Number((item.min + steps * item.step).toFixed(4))));
}

export class SettingsMenu {
  private mode: Mode | null = null;
  private page = 0;
  private focus: Focus = { kind: 'row', i: 0 };
  private lastPointer = { x: -1, y: -1 };
  /** The slider being dragged. */
  private dragRow: number | null = null;
  /** A press that began before the menu opened must not count as a click in it. */
  private pressedHere = false;

  constructor(
    private readonly layer: CanvasLayer | null,
    private readonly pages: readonly SettingsPage[],
    private readonly setup: readonly SetupPage[],
    private readonly onClose: (mode: Mode) => void = () => {},
  ) {}

  public get isOpen(): boolean {
    return this.mode !== null;
  }

  public get openMode(): Mode | null {
    return this.mode;
  }

  /** Title of the tab or setup page shown. */
  public get pageTitle(): string {
    return this.current().title;
  }

  /** The item in focus, or which button. */
  public get focused(): string {
    return this.focus.kind === 'row' ? this.items()[this.focus.i]?.id ?? '' : this.focus.kind;
  }

  /** Opens on the first tab (or setup page), or on the tab called `title`. */
  public open(mode: Mode, title?: string): void {
    this.mode = mode;
    this.page = mode === 'settings' ? Math.max(0, this.pages.findIndex((p) => p.title === title)) : 0;
    this.focus = { kind: 'row', i: 0 };
    this.dragRow = null;
    this.pressedHere = false;
  }

  public close(): void {
    const mode = this.mode;
    if (!mode) return;
    this.mode = null;
    this.onClose(mode);
  }

  private current(): SettingsPage | SetupPage {
    return this.mode === 'setup' ? this.setup[this.page] : this.pages[this.page];
  }

  private items(): SettingsItem[] {
    return this.current().items.filter((it) => it.visible?.() ?? true);
  }

  /** The single choice of a setup page shown as picture cards, if this is one. */
  private cards(): { item: ChoiceItem; pictures: ReadonlyMap<string, HTMLImageElement> } | null {
    const page = this.current();
    const item = page.items[0];
    return 'pictures' in page && page.pictures && item?.kind === 'choice' ? { item, pictures: page.pictures } : null;
  }

  // ---------------------------------------------------------------- input

  public update(state: InputState): void {
    if (!this.mode) return;
    this.updatePointer(state);
    if (!this.mode) return;

    const a = state.actions;
    if (a.cancel.justPressed) return this.back();
    if (this.mode === 'setup') this.moveInSetup(state);
    else this.moveInSettings(state);
    if (a.confirm.justPressed || a.action.justPressed) this.confirm();
  }

  private updatePointer(state: InputState): void {
    const p = state.pointer;
    const moved = p.x !== this.lastPointer.x || p.y !== this.lastPointer.y;
    this.lastPointer = { x: p.x, y: p.y };
    if (p.justPressed) this.pressedHere = true;
    if (this.dragRow !== null) {
      const item = this.items()[this.dragRow];
      if (item?.kind === 'range' && (p.isDown || p.justReleased)) this.setRange(item, this.dragRow, p.x);
      if (!p.isDown) {
        this.dragRow = null;
        this.pressedHere = false;
      }
      return;
    }
    const hit = p.inside ? this.hits().find((h) => inside(h.r, p.x, p.y)) : undefined;
    if (hit && (moved || p.justPressed)) {
      if ('row' in hit) this.focus = { kind: 'row', i: hit.row };
      else if (hit.kind !== 'tab') this.focus = { kind: hit.kind };
    }
    if (hit?.kind === 'range' && p.justPressed) {
      this.dragRow = hit.row;
      const item = this.items()[hit.row];
      if (item.kind === 'range') this.setRange(item, hit.row, p.x);
      return;
    }
    if (p.justReleased) {
      if (hit && this.pressedHere) this.click(hit);
      this.pressedHere = false;
    }
  }

  private click(hit: Hit): void {
    if (hit.kind === 'tab') return this.showPage(hit.i, { kind: 'tab' });
    if (!('row' in hit)) return hit.kind === 'back' ? this.back() : this.next();
    const item = this.items()[hit.row];
    if (hit.kind === 'option' && item.kind === 'choice') this.choose(item, hit.value);
    else if (item.kind !== 'range') this.change(item, hit.kind === 'prev' ? -1 : 1, true);
  }

  private moveInSettings(state: InputState): void {
    const a = state.actions;
    const n = this.items().length;
    const side = (a.right.justPressed ? 1 : 0) - (a.left.justPressed ? 1 : 0);
    // Order from top to bottom: tabs, rows, back; it wraps at both ends.
    const at = this.focus.kind === 'tab' ? 0 : this.focus.kind === 'row' ? this.focus.i + 1 : n + 1;
    const step = (a.down.justPressed ? 1 : 0) - (a.up.justPressed ? 1 : 0);
    if (step) {
      const to = (at + step + n + 2) % (n + 2);
      this.focus = to === 0 ? { kind: 'tab' } : to <= n ? { kind: 'row', i: to - 1 } : { kind: 'back' };
    } else if (side && this.focus.kind === 'tab') {
      this.showPage((this.page + side + this.pages.length) % this.pages.length, { kind: 'tab' });
    } else if (side && this.focus.kind === 'row') {
      this.change(this.items()[this.focus.i], side as 1 | -1, false);
    }
  }

  private moveInSetup(state: InputState): void {
    const a = state.actions;
    const n = this.items().length;
    const side = (a.right.justPressed ? 1 : 0) - (a.left.justPressed ? 1 : 0);
    const step = (a.down.justPressed ? 1 : 0) - (a.up.justPressed ? 1 : 0);
    if (step) {
      const at = this.focus.kind === 'row' ? this.focus.i : n;
      const to = (at + step + n + 1) % (n + 1);
      this.focus = to < n ? { kind: 'row', i: to } : { kind: 'next' };
    } else if (side && this.focus.kind === 'row') {
      this.change(this.items()[this.focus.i], side as 1 | -1, false);
    } else if (side) {
      this.focus = { kind: side > 0 ? 'next' : 'back' };
    }
  }

  private confirm(): void {
    if (this.focus.kind === 'back') return this.back();
    if (this.focus.kind === 'next') return this.next();
    if (this.focus.kind === 'tab') {
      this.focus = { kind: 'row', i: 0 };
      return;
    }
    // In the setup left / right choose and confirm goes on, so pressing it through changes nothing.
    if (this.mode === 'setup') return this.next();
    const item = this.items()[this.focus.i];
    if (item) this.change(item, 1, true);
  }

  private showPage(i: number, focus: Focus): void {
    this.page = i;
    this.focus = focus;
  }

  private back(): void {
    if (this.mode === 'setup' && this.page > 0) this.showPage(this.page - 1, { kind: 'row', i: 0 });
    else this.close();
  }

  private next(): void {
    if (this.page < this.setup.length - 1) this.showPage(this.page + 1, { kind: 'row', i: 0 });
    else this.close();
  }

  /** One step on a setting; `wrap` (confirm, taps) goes from a slider's end back to its start. */
  private change(item: SettingsItem, dir: 1 | -1, wrapEnds: boolean): void {
    if (item.kind === 'action') {
      if (wrapEnds) item.run();
    } else if (item.kind === 'choice') {
      const n = item.options.length;
      const i = item.options.findIndex((o) => o.value === item.get());
      this.choose(item, item.options[(i + dir + n) % n].value);
    } else {
      const v = item.get();
      const to = wrapEnds && dir > 0 && v >= item.max ? item.min : snap(item, v + dir * item.step);
      if (to !== v) item.set(to);
    }
  }

  private choose(item: ChoiceItem, value: string): void {
    if (!item.busy?.() && value !== item.get()) item.set(value);
  }

  private setRange(item: RangeItem, row: number, x: number): void {
    const v = rangeValueAt(item, rangeBar(this.controlRect(row)), x);
    if (v !== item.get()) item.set(v);
  }

  // ---------------------------------------------------------------- layout (stage px)

  /** Rows keep their height until a page has more than fit, then share the panel. */
  private rowHeight(): number {
    return Math.min(ROW_H, (PANEL.h - 12) / Math.max(1, this.items().length));
  }

  private rowRect(i: number): Rect {
    return this.mode === 'setup'
      ? { x: SETUP_PANEL.x, y: SETUP_PANEL.y + 4 + i * SETUP_ROW_H, w: PANEL_W, h: SETUP_ROW_H }
      : { x: PANEL.x, y: PANEL.y + 6 + i * this.rowHeight(), w: PANEL_W, h: this.rowHeight() };
  }

  private controlRect(row: number): Rect {
    const r = this.rowRect(row);
    return { x: CONTROL_X, y: r.y + (r.h - CONTROL_H) / 2, w: CONTROL_W, h: CONTROL_H };
  }

  private cardRects(item: ChoiceItem): { r: Rect; value: string; label: string }[] {
    const gap = 8;
    const n = item.options.length;
    const w = (PANEL_W - gap * (n - 1)) / n;
    return item.options.map((o, i) => ({ ...o, r: { x: PANEL_X + i * (w + gap), y: 96, w, h: 130 } }));
  }

  /** Everything that can be clicked; the smallest areas come first. */
  private hits(): Hit[] {
    const out: Hit[] = [];
    if (this.mode === 'setup') {
      out.push({ r: SETUP_BACK, kind: 'back' }, { r: SETUP_NEXT, kind: 'next' });
      const cards = this.cards();
      if (cards) {
        for (const c of this.cardRects(cards.item)) out.push({ r: c.r, kind: 'option', row: 0, value: c.value });
        return out;
      }
    } else {
      out.push({ r: BACK, kind: 'back' });
      this.pages.forEach((_, i) => out.push({ r: tabRect(i), kind: 'tab', i }));
    }
    this.items().forEach((item, row) => {
      const c = this.controlRect(row);
      // The whole height of the line answers, so fingers do not need to be precise.
      const line = this.rowRect(row);
      const tall = (r: Rect): Rect => ({ ...r, y: line.y, h: line.h });
      if (item.kind === 'range') out.push({ r: tall(c), kind: 'range', row });
      else if (item.kind === 'choice' && item.options.length <= MAX_SEGMENTS) {
        segments(c, item.options.length).forEach((r, i) => out.push({ r: tall(r), kind: 'option', row, value: item.options[i].value }));
      } else if (item.kind === 'choice') {
        out.push({ r: tall({ ...c, w: c.w / 2 }), kind: 'prev', row }, { r: tall({ ...c, x: c.x + c.w / 2, w: c.w / 2 }), kind: 'step', row });
      } else out.push({ r: tall(c), kind: 'step', row });
      out.push({ r: line, kind: 'row', row });
    });
    return out;
  }

  // ---------------------------------------------------------------- drawing

  public sprites(state: InputState): RenderSprite[] {
    if (!this.mode || !this.layer) return [];
    const { W, e } = this.layer.view();
    const device = state.lastActiveDevice;
    const values = this.items().map((it) => (it.kind === 'action' ? it.button : it.kind === 'choice' ? it.busy?.() ?? it.get() : it.get()));
    const pictures = this.cards()?.pictures.size ?? 0;
    const key = `${this.mode}|${this.page}|${JSON.stringify(this.focus)}|${values.join(',')}|${W}|${device}|${pictures}`;
    this.layer.paint(key, W, (g) => {
      g.fillStyle = 'rgba(4, 16, 38, 0.97)';
      g.fillRect(0, 0, W, STAGE_H);
      // From here on in stage coordinates: the stage starts `e` px from the widened view's edge.
      g.save();
      g.translate(e, 0);
      if (this.mode === 'setup') this.drawSetup(g, device);
      else this.drawSettings(g, device);
      g.restore();
      const lastPage = this.page === this.setup.length - 1;
      if (this.mode === 'setup') {
        topBar(g, W, e, 'RESCUE', 'BLADE', ' RECOMP', 'WELCOME');
        bottomBar(g, W, e, device, [['A', this.focus.kind === 'back' ? (this.page ? 'Back' : 'Skip') : lastPage ? 'Start' : 'Next'], ['B', this.page ? 'Back' : 'Skip']], null);
      } else {
        topBar(g, W, e, 'SETTINGS', '', '', '');
        bottomBar(g, W, e, device, [['A', 'Change'], ['B', 'Back']], BACK);
        backPill(g, { ...BACK, x: BACK.x + e }, '‹ BACK', this.focus.kind === 'back');
      }
    });
    return [this.layer.sprite()];
  }

  private drawSettings(g: CanvasRenderingContext2D, device: InputDeviceKind): void {
    this.pages.forEach((p, i) => {
      const r = tabRect(i);
      const on = i === this.page;
      pill(g, r, on ? ORANGE : 'rgba(5, 22, 52, 0.72)', on ? '#ffc089' : 'rgba(160, 210, 255, 0.3)');
      if (on && this.focus.kind === 'tab') ring(g, r, r.h / 2);
      text(g, p.title, r.x + r.w / 2, r.y + 14.5, 12, on ? '#08142c' : PALE, 700, 'center');
    });
    glass(g, PANEL, 8);
    const items = this.items();
    items.forEach((it, i) => this.drawRow(g, it, i));

    const notes = (this.current() as SettingsPage).notes?.(device) ?? [];
    let y = this.rowRect(items.length).y + 18;
    for (const [what, how] of notes) {
      text(g, what, PANEL.x + 14, y, 10.5, PALE, 700, 'left', 0.8);
      text(g, how, PANEL.x + 150, y, 11, '#e3eefb', 400);
      y += 15;
    }

    const focused = this.focus.kind === 'row' ? items[this.focus.i] : undefined;
    if (focused) {
      wrap(focused.help, PANEL_W - 20, 11, 400).slice(0, 2).forEach((l, i) => text(g, l, PANEL.x + 10, 273 + i * 13, 11, '#d6e6f8', 400));
    }
  }

  private drawSetup(g: CanvasRenderingContext2D, device: InputDeviceKind): void {
    const page = this.setup[this.page];
    text(g, page.title, PANEL_X, 56, 22, '#fff', 700);
    text(g, page.intro, PANEL_X, 74, 11.5, PALE, 400);
    if (device !== 'touch') text(g, '‹ LEFT / RIGHT TO CHOOSE ›', PANEL_X + PANEL_W, 56, 10.5, ORANGE, 700, 'right', 0.8);
    const cards = this.cards();
    if (cards) this.drawCards(g, cards.item, cards.pictures);
    else {
      glass(g, SETUP_PANEL, 8);
      this.items().forEach((it, i) => this.drawRow(g, it, i));
    }
    // Page dots between the two buttons.
    this.setup.forEach((_, i) => {
      g.fillStyle = i === this.page ? ORANGE : 'rgba(160, 210, 255, 0.4)';
      g.beginPath();
      g.arc(STAGE_W / 2 + (i - (this.setup.length - 1) / 2) * 14, SETUP_NEXT.y + 12, i === this.page ? 3.6 : 2.6, 0, Math.PI * 2);
      g.fill();
    });
    const button = (r: Rect, label: string, main: boolean, focused: boolean) => {
      pill(g, r, main ? ORANGE : 'rgba(5, 22, 52, 0.78)', main ? '#ffd9b8' : 'rgba(160, 210, 255, 0.35)');
      if (focused) ring(g, r, r.h / 2);
      text(g, label, r.x + r.w / 2, r.y + 16.5, 13, main ? '#08142c' : '#d6e6f8', 700, 'center', 0.5);
    };
    button(SETUP_BACK, this.page ? '‹ BACK' : 'SKIP', false, this.focus.kind === 'back');
    button(SETUP_NEXT, this.page < this.setup.length - 1 ? 'NEXT ›' : 'START PLAYING', true, this.focus.kind === 'next');
  }

  private drawCards(g: CanvasRenderingContext2D, item: ChoiceItem, pictures: ReadonlyMap<string, HTMLImageElement>): void {
    const chosen = item.get();
    for (const { r, value, label } of this.cardRects(item)) {
      const on = value === chosen;
      roundRect(g, r.x, r.y, r.w, r.h, 8);
      const sky = g.createLinearGradient(0, r.y, 0, r.y + r.h);
      sky.addColorStop(0, on ? '#2f7fd0' : '#1c4f8c');
      sky.addColorStop(1, on ? '#8cc6f2' : '#33689f');
      g.fillStyle = sky;
      g.fill();
      const img = pictures.get(value);
      if (img) {
        // The frames are centred on the rotor mast, so the side ahead of the nose is empty.
        const sx = img.width * 0.2;
        const sw = img.width - sx;
        const k = Math.min((r.w - 6) / sw, (r.h - 34) / img.height);
        g.drawImage(img, sx, 0, sw, img.height, r.x + (r.w - sw * k) / 2, r.y + (r.h - 24 - img.height * k) / 2, sw * k, img.height * k);
      }
      g.save();
      roundRect(g, r.x, r.y, r.w, r.h, 8);
      g.clip();
      g.fillStyle = 'rgba(3, 14, 34, 0.82)';
      g.fillRect(r.x, r.y + r.h - 24, r.w, 24);
      g.restore();
      text(g, label, r.x + r.w / 2, r.y + r.h - 8, fitSize(label, r.w - 8, 12.5, 9, 700), on ? '#fff' : '#b9cfe8', 700, 'center');
      roundRect(g, r.x, r.y, r.w, r.h, 8);
      g.strokeStyle = on ? ORANGE : 'rgba(160, 210, 255, 0.35)';
      g.lineWidth = on ? 2.2 : 1;
      g.stroke();
      if (on && this.focus.kind === 'row') ring(g, r, 8);
    }
    text(g, item.help, STAGE_W / 2, 247, 11, '#d6e6f8', 400, 'center');
  }

  private drawRow(g: CanvasRenderingContext2D, item: SettingsItem, i: number): void {
    const r = this.rowRect(i);
    const focused = this.focus.kind === 'row' && this.focus.i === i;
    if (focused) {
      roundRect(g, r.x + 4, r.y + 1.5, r.w - 8, r.h - 3, 6);
      g.fillStyle = 'rgba(255, 138, 42, 0.16)';
      g.fill();
      g.strokeStyle = 'rgba(255, 138, 42, 0.75)';
      g.lineWidth = 1;
      g.stroke();
    }
    if (this.mode === 'setup') {
      text(g, item.label, r.x + 14, r.y + 14, 13, '#fff', 700, 'left', 0.4);
      wrap(item.help, CONTROL_X - r.x - 22, 10.5, 400).slice(0, 2).forEach((l, n) => text(g, l, r.x + 14, r.y + 25.5 + n * 11.5, 10.5, PALE, 400));
    } else text(g, item.label, r.x + 14, r.y + r.h / 2 + 4.5, 13, focused ? '#fff' : '#d6e6f8', 700, 'left', 0.4);

    const c = this.controlRect(i);
    if (item.kind === 'range') this.drawRange(g, item, c);
    else if (item.kind === 'action') {
      pill(g, c, 'rgba(20, 62, 116, 0.95)', 'rgba(160, 210, 255, 0.45)');
      text(g, item.button, c.x + c.w / 2, c.y + 14.8, 12, '#fff', 700, 'center', 0.4);
    } else this.drawChoice(g, item, c);
  }

  private drawChoice(g: CanvasRenderingContext2D, item: ChoiceItem, c: Rect): void {
    pill(g, c, 'rgba(3, 14, 34, 0.75)', 'rgba(160, 210, 255, 0.35)');
    const mid = c.y + 14.8;
    const busy = item.busy?.();
    if (busy) {
      text(g, busy, c.x + c.w / 2, mid, 12, PALE, 700, 'center');
      return;
    }
    const value = item.get();
    if (item.options.length > MAX_SEGMENTS) {
      text(g, '‹', c.x + 13, mid + 1, 16, ORANGE, 700, 'center');
      text(g, '›', c.x + c.w - 13, mid + 1, 16, ORANGE, 700, 'center');
      text(g, item.options.find((o) => o.value === value)?.label ?? value, c.x + c.w / 2, mid, 12, '#fff', 700, 'center');
      return;
    }
    segments(c, item.options.length).forEach((r, i) => {
      const o = item.options[i];
      const on = o.value === value;
      if (on) pill(g, { x: r.x + 2, y: r.y + 2, w: r.w - 4, h: r.h - 4 }, ORANGE, '#ffc089');
      text(g, o.label, r.x + r.w / 2, mid, 12, on ? '#08142c' : PALE, 700, 'center');
    });
  }

  private drawRange(g: CanvasRenderingContext2D, item: RangeItem, c: Rect): void {
    const bar = rangeBar(c);
    const t = (item.get() - item.min) / (item.max - item.min);
    const y = c.y + c.h / 2 - 2.5;
    roundRect(g, bar.x, y, bar.w, 5, 2.5);
    g.fillStyle = 'rgba(160, 210, 255, 0.28)';
    g.fill();
    if (t > 0) {
      roundRect(g, bar.x, y, bar.w * t, 5, 2.5);
      g.fillStyle = ORANGE;
      g.fill();
    }
    g.beginPath();
    g.arc(bar.x + bar.w * t, y + 2.5, 6, 0, Math.PI * 2);
    g.fillStyle = '#fff';
    g.fill();
    text(g, `${item.get()}%`, c.x + c.w - 4, c.y + 15, 12, '#fff', 700, 'right');
  }
}

function tabRect(i: number): Rect {
  return { x: PANEL_X + i * (TAB_W + TAB_GAP), y: TABS_Y, w: TAB_W, h: 20 };
}

function segments(c: Rect, n: number): Rect[] {
  return Array.from({ length: n }, (_, i) => ({ x: c.x + (i * c.w) / n, y: c.y, w: c.w / n, h: c.h }));
}

/** The bar of a slider inside its control box. */
function rangeBar(c: Rect): Rect {
  return { x: c.x + 8, y: c.y, w: c.w - 8 - RANGE_TEXT_W, h: c.h };
}
