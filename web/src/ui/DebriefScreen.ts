import type { InputState } from '../engine/input/types.ts';
import type { RenderSprite } from '../engine/render/types.ts';
import type { MovieRuntime } from '../engine/runtime/MovieRuntime.ts';
import { CLEAN_DAMAGE, MEDAL_NAMES, type MissionResult } from '../engine/runtime/MissionStats.ts';
import { bottomBar, CanvasLayer, chip, fitSize, glass, inside, ORANGE, PALE, pill, ring, STAGE_H, text, textWidth, wrap, type Rect } from './canvasKit.ts';
import { drawMedal } from './medal.ts';

export type DebriefChoice = 'next' | 'finale' | 'retry' | 'menu';

/** What the end of a mission says, read from the game's own message. */
export interface DebriefText {
  complete: boolean;
  lines: string[];
  timeBonus: number;
  record: boolean;
}

/** "MISSION COMPLETE\nGreat winch control!\nTimeBonus = 812\nNEW HI-SCORE!" -> its parts. */
export function parseDebrief(raw: string): DebriefText {
  const out: DebriefText = { complete: false, lines: [], timeBonus: 0, record: false };
  for (const line of raw.split(/[\r\n]+/).map((l) => l.trim()).filter(Boolean)) {
    const bonus = /^TimeBonus = (\d+)/.exec(line);
    if (/^MISSION COMPLETE/.test(line)) out.complete = true;
    else if (/^MISSION FAILED/.test(line)) out.complete = false;
    else if (bonus) out.timeBonus = Number(bonus[1]);
    else if (/^NEW HI-SCORE/.test(line)) out.record = true;
    else out.lines.push(line);
  }
  return out;
}

/** Ticks (30 a second) as "1:05". */
export function clock(ticks: number): string {
  const s = Math.floor(ticks / 30);
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
}

export interface DebriefInfo extends DebriefText {
  /** "MISSION 003" / "DAY 2". */
  code: string;
  score: number;
  result: MissionResult;
  /** What the main button leads to; null when the next level is still locked. */
  next: 'next' | 'finale' | null;
}

const BUTTONS: Record<DebriefChoice, string> = {
  next: 'NEXT MISSION',
  finale: 'CONTINUE',
  retry: 'RETRY',
  menu: 'LEVEL MENU',
};

const PANEL: Rect = { x: 86, y: 34, w: 340, h: 244 };
/** Seconds before the buttons listen, so a hand still on the winch does not press one. */
const DEAF_SEC = 0.5;
/** Seconds the score takes to count up. */
const COUNT_SEC = 0.9;

const pad7 = (v: number) => String(Math.max(0, Math.round(v))).padStart(7, '0');

export function debriefButtons(info: Pick<DebriefInfo, 'complete' | 'next'>): DebriefChoice[] {
  if (!info.complete) return ['retry', 'menu'];
  return info.next ? [info.next, 'retry', 'menu'] : ['menu', 'retry'];
}

/**
 * The end of a mission with HD graphics: a panel over the stopped level, with the result,
 * the medal and why, the score, and where to go next. (With the original graphics the
 * game's own lines of text stay, and it moves on by itself.)
 */
export class DebriefScreen {
  private readonly layer: CanvasLayer;
  private info: DebriefInfo | null = null;
  private buttons: DebriefChoice[] = [];
  private focus = 0;
  private age = 0;
  private lastPointer: { x: number; y: number } | null = null;

  constructor(renderer: ConstructorParameters<typeof CanvasLayer>[0]) {
    this.layer = new CanvasLayer(renderer, 8000);
  }

  public get isOpen(): boolean {
    return this.info !== null;
  }

  public open(info: DebriefInfo): void {
    this.info = info;
    this.buttons = debriefButtons(info);
    this.focus = 0;
    this.age = 0;
    this.lastPointer = null;
  }

  public close(): void {
    this.info = null;
  }

  /** `sound`: called when the cursor moves. */
  public update(dtSec: number, state: InputState, sound: () => void): DebriefChoice | null {
    if (!this.info) return null;
    this.age += dtSec;
    const p = state.pointer;
    const moved = this.lastPointer !== null && (p.x !== this.lastPointer.x || p.y !== this.lastPointer.y);
    this.lastPointer = { x: p.x, y: p.y };
    if (this.age < DEAF_SEC) return null;
    const over = p.inside ? this.rects().findIndex((r) => inside(r, p.x, p.y)) : -1;
    if (over >= 0 && (moved || p.justPressed)) this.focus = over;
    if (over >= 0 && p.justReleased) return this.buttons[over];
    const a = state.actions;
    const step = Number(a.right.justPressed || a.down.justPressed) - Number(a.left.justPressed || a.up.justPressed);
    if (step !== 0) {
      this.focus = (this.focus + step + this.buttons.length) % this.buttons.length;
      sound();
    }
    if (a.confirm.justPressed || a.action.justPressed) return this.buttons[this.focus];
    if (a.cancel.justPressed) return 'menu';
    return null;
  }

  private rects(): Rect[] {
    const gap = 8;
    const x0 = PANEL.x + 16;
    const total = PANEL.w - 32;
    // The first one is what most players want: wider.
    const small = 86;
    const first = total - (this.buttons.length - 1) * (small + gap);
    let x = x0;
    return this.buttons.map((_, i) => {
      const w = i === 0 ? first : small;
      const r = { x, y: PANEL.y + PANEL.h - 42, w, h: 28 };
      x += w + gap;
      return r;
    });
  }

  public sprites(state: InputState): RenderSprite[] {
    const info = this.info;
    if (!info) return [];
    const { W, e } = this.layer.view();
    const device = state.lastActiveDevice;
    const counted = Math.min(1, this.age / COUNT_SEC);
    const pop = Math.min(1, Math.max(0, (this.age - COUNT_SEC * 0.7) / 0.35));
    const step = Math.round(counted * 30);
    const popStep = Math.round(pop * 12);
    this.layer.paint(`${W}|${this.focus}|${device}|${step}|${popStep}`, W, (g) => {
      const shade = g.createLinearGradient(0, 0, 0, STAGE_H);
      shade.addColorStop(0, 'rgba(3, 14, 34, 0.55)');
      shade.addColorStop(1, 'rgba(3, 14, 34, 0.78)');
      g.fillStyle = shade;
      g.fillRect(0, 0, W, STAGE_H);
      const P = { ...PANEL, x: PANEL.x + e };
      glass(g, P, 10);
      const x = P.x + 18;
      g.fillStyle = info.complete ? ORANGE : '#ff5a48';
      g.fillRect(P.x + 1, P.y + 20, 3, 44);
      text(g, info.code, x, P.y + 24, 11, info.complete ? ORANGE : '#ff8d7f', 700, 'left', 1.5);
      text(g, info.complete ? 'MISSION COMPLETE' : 'MISSION FAILED', x, P.y + 52, 30, '#fff', 700);
      const said = wrap(info.lines.join(' '), P.w - (info.complete ? 120 : 36), 12.5, 400).slice(0, 2);
      said.forEach((l, i) => text(g, l, x, P.y + 70 + i * 14, 12.5, '#d6e6f8', 400));
      if (info.complete) this.completed(g, P, info, step / 30, popStep / 12);
      else this.failed(g, P, info);
      this.rects().forEach((r, i) => this.button(g, { ...r, x: r.x + e }, BUTTONS[this.buttons[i]], i === 0, i === this.focus));
      bottomBar(g, W, e, device, [['A', 'Select'], ['B', 'Level menu']], null);
    });
    return [{ ...this.layer.sprite(), blend: Math.min(100, Math.round((this.age / 0.25) * 100)) }];
  }

  private completed(g: CanvasRenderingContext2D, P: Rect, info: DebriefInfo, count: number, pop: number): void {
    const { result } = info;
    // The medal lands a little oversized.
    const mx = P.x + P.w - 52;
    if (pop > 0) {
      g.save();
      g.globalAlpha = pop;
      drawMedal(g, mx, P.y + 62, 24 * (1 + 0.5 * (1 - pop) ** 2), result.medal, true);
      g.restore();
      text(g, MEDAL_NAMES[result.medal], mx, P.y + 100, 11, '#fff', 700, 'center', 1);
    }
    const rows: [boolean, string, string, string][] = [
      [true, 'Mission accomplished', '', ''],
      [result.fast, 'Flight time', clock(result.ticks), `max ${clock(result.targetTicks)}`],
      [result.clean, 'Damage taken', `${result.damage}%`, `max ${CLEAN_DAMAGE}%`],
    ];
    rows.forEach(([ok, label, value, limit], i) => {
      const y = P.y + 116 + i * 17;
      tick(g, P.x + 24, y - 4, ok);
      text(g, label, P.x + 36, y, 12, ok ? '#fff' : PALE, 400);
      text(g, value, P.x + 172, y, 12, ok ? '#fff' : '#ffb27a', 700, 'right');
      text(g, limit, P.x + 182, y, 11, PALE, 400);
    });
    const y = P.y + 164;
    g.fillStyle = 'rgba(3, 14, 34, 0.55)';
    g.fillRect(P.x + 1, y, P.w - 2, 28);
    const base = info.score - info.timeBonus;
    const cell = (label: string, v: string, cx: number, big: boolean) => {
      text(g, label, cx, y + 11, 8.5, PALE, 700, 'left', 0.8);
      text(g, v, cx, y + 24, big ? 14 : 12, '#fff', 700);
    };
    cell('POINTS', pad7(base), P.x + 18, false);
    cell('TIME BONUS', `+ ${Math.round(info.timeBonus * count)}`, P.x + 92, false);
    cell('SCORE', pad7(base + info.timeBonus * count), P.x + 172, true);
    if (info.record && count >= 1) chip(g, P.x + P.w - 18 - (textWidth('NEW RECORD', 9.5, 700) + 9), y + 8, 'NEW RECORD');
  }

  private failed(g: CanvasRenderingContext2D, P: Rect, info: DebriefInfo): void {
    const rows: [string, string][] = [
      ['POINTS', pad7(info.score)],
      ['FLIGHT TIME', clock(info.result.ticks)],
      ['DAMAGE TAKEN', `${info.result.damage}%`],
    ];
    rows.forEach(([label, value], i) => {
      const y = P.y + 122 + i * 21;
      text(g, label, P.x + 18, y, 10.5, PALE, 700, 'left', 0.8);
      text(g, value, P.x + P.w - 18, y, 13, '#fff', 700, 'right');
      g.fillStyle = 'rgba(160, 210, 255, 0.15)';
      g.fillRect(P.x + 18, y + 6, P.w - 36, 0.8);
    });
  }

  private button(g: CanvasRenderingContext2D, r: Rect, label: string, main: boolean, focused: boolean): void {
    pill(g, r, focused ? ORANGE : 'rgba(5, 22, 52, 0.85)', focused ? '#ffd9b8' : 'rgba(160, 210, 255, 0.4)');
    if (focused) ring(g, r, r.h / 2);
    const size = fitSize(label, r.w - 16, main ? 15 : 12, 9, 700);
    text(g, label, r.x + r.w / 2, r.y + r.h / 2 + size * 0.35, size, focused ? '#08142c' : '#d6e6f8', 700, 'center', 0.4);
  }
}

/** A green tick, or a dash for what was missed. */
function tick(g: CanvasRenderingContext2D, x: number, y: number, ok: boolean): void {
  g.beginPath();
  g.arc(x, y, 6, 0, Math.PI * 2);
  g.fillStyle = ok ? '#2fa35a' : 'rgba(160, 190, 220, 0.25)';
  g.fill();
  g.beginPath();
  if (ok) {
    g.moveTo(x - 2.8, y + 0.2);
    g.lineTo(x - 0.8, y + 2.3);
    g.lineTo(x + 3, y - 2.2);
  } else {
    g.moveTo(x - 2.5, y);
    g.lineTo(x + 2.5, y);
  }
  g.strokeStyle = ok ? '#fff' : PALE;
  g.lineWidth = 1.5;
  g.stroke();
}

/** The game's message at the end of a mission, or null while it is still on (or not in flight). */
export function missionMessage(rt: MovieRuntime): string | null {
  if (rt.globals.gLevelResult === null) return null;
  const sp = rt.getActiveSprites().find((s) => s.behaviors.some((b) => b.name === 'Mission'));
  return sp?.text && /^MISSION (COMPLETE|FAILED)/.test(sp.text) ? sp.text : null;
}
