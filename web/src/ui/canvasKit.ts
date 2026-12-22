import { AGENCY_SUBSTITUTE } from '../engine/render/textFonts.ts';
import { DIRECTOR_INK, type RenderSprite, type TextureEntry } from '../engine/render/types.ts';
import type { WebGL2StageRenderer } from '../engine/render/WebGL2StageRenderer.ts';

/**
 * What the canvas-drawn screens (ConsoleMenus, SettingsMenu) share: their colours and type,
 * the pills, panels and key hints, and the canvas shown as one sprite over the widened view.
 */

export const STAGE_W = 512;
export const STAGE_H = 330;
export const FONT = `"${AGENCY_SUBSTITUTE}", "Agency FB", "Arial Narrow", sans-serif`;
export const ORANGE = '#ff8a2a';
export const PALE = '#9cc3ef';
export interface Rect {
  x: number;
  y: number;
  w: number;
  h: number;
}

export const inside = (r: Rect, x: number, y: number) => x >= r.x && x < r.x + r.w && y >= r.y && y < r.y + r.h;

let measureCtx: CanvasRenderingContext2D | null = null;
export function textWidth(s: string, size: number, weight: number): number {
  measureCtx ??= document.createElement('canvas').getContext('2d')!;
  measureCtx.font = `${weight} ${size}px ${FONT}`;
  return measureCtx.measureText(s).width;
}

export function fitSize(s: string, maxW: number, size: number, min: number, weight: number): number {
  let z = size;
  while (z > min && textWidth(s, z, weight) > maxW) z -= 0.5;
  return z;
}

/** Canvas pixels per stage pixel: shadows ignore the canvas transform, so they are sized with this. */
export const pxScale = (g: CanvasRenderingContext2D) => g.getTransform().a;

export function text(g: CanvasRenderingContext2D, s: string, x: number, y: number, size: number, color: string, weight: number, align: CanvasTextAlign = 'left', spacing = 0): void {
  g.font = `${weight} ${size}px ${FONT}`;
  g.fillStyle = color;
  g.textAlign = align;
  g.textBaseline = 'alphabetic';
  if (spacing && 'letterSpacing' in g) (g as unknown as { letterSpacing: string }).letterSpacing = `${spacing}px`;
  g.fillText(s, x, y);
  if (spacing && 'letterSpacing' in g) (g as unknown as { letterSpacing: string }).letterSpacing = '0px';
}

export function wrap(s: string, maxW: number, size: number, weight: number): string[] {
  const words = s.split(/\s+/).filter(Boolean);
  const lines: string[] = [];
  let cur = '';
  for (const w of words) {
    const next = cur ? `${cur} ${w}` : w;
    if (cur && textWidth(next, size, weight) > maxW) {
      lines.push(cur);
      cur = w;
    } else cur = next;
  }
  if (cur) lines.push(cur);
  return lines;
}

export function roundRect(g: CanvasRenderingContext2D, x: number, y: number, w: number, h: number, r: number): void {
  const rr = Math.max(0, Math.min(r, w / 2, h / 2));
  g.beginPath();
  g.moveTo(x + rr, y);
  g.arcTo(x + w, y, x + w, y + h, rr);
  g.arcTo(x + w, y + h, x, y + h, rr);
  g.arcTo(x, y + h, x, y, rr);
  g.arcTo(x, y, x + w, y, rr);
  g.closePath();
}

export function pill(g: CanvasRenderingContext2D, r: Rect, fill: string, stroke: string): void {
  roundRect(g, r.x, r.y, r.w, r.h, r.h / 2);
  g.fillStyle = fill;
  g.fill();
  roundRect(g, r.x + 0.5, r.y + 0.5, r.w - 1, r.h - 1, r.h / 2 - 0.5);
  g.strokeStyle = stroke;
  g.lineWidth = 1;
  g.stroke();
}

export function ring(g: CanvasRenderingContext2D, r: Rect, radius: number): void {
  roundRect(g, r.x - 2.5, r.y - 2.5, r.w + 5, r.h + 5, radius + 2.5);
  g.strokeStyle = 'rgba(255, 255, 255, 0.85)';
  g.lineWidth = 1.2;
  g.stroke();
}

export function glass(g: CanvasRenderingContext2D, r: Rect, radius: number): void {
  g.save();
  g.shadowColor = 'rgba(0, 8, 25, 0.45)';
  g.shadowBlur = 12 * pxScale(g);
  g.shadowOffsetY = 5 * pxScale(g);
  roundRect(g, r.x, r.y, r.w, r.h, radius);
  const fill = g.createLinearGradient(0, r.y, 0, r.y + r.h);
  fill.addColorStop(0, 'rgba(10, 36, 74, 0.88)');
  fill.addColorStop(1, 'rgba(5, 18, 42, 0.93)');
  g.fillStyle = fill;
  g.fill();
  g.restore();
  roundRect(g, r.x + 0.5, r.y + 0.5, r.w - 1, r.h - 1, radius - 0.5);
  g.strokeStyle = 'rgba(160, 210, 255, 0.35)';
  g.lineWidth = 1;
  g.stroke();
}

export function chip(g: CanvasRenderingContext2D, x: number, y: number, label: string): void {
  const w = textWidth(label, 9.5, 700) + 9;
  roundRect(g, x, y, w, 13, 6.5);
  g.fillStyle = 'rgba(3, 14, 34, 0.78)';
  g.fill();
  text(g, label, x + w / 2, y + 9.8, 9.5, '#fff', 700, 'center');
}

/** A gamepad button (coloured circle) or a keyboard key (outlined box); returns the new left x. */
export function keyGlyph(g: CanvasRenderingContext2D, label: string, right: number, cy: number, color: string | null): number {
  if (color) {
    g.fillStyle = color;
    g.beginPath();
    g.arc(right - 7, cy, 7, 0, Math.PI * 2);
    g.fill();
    text(g, label, right - 7, cy + 3.6, 9.5, '#071d44', 700, 'center');
    return right - 14;
  }
  const w = textWidth(label, 8.5, 700) + 8;
  roundRect(g, right - w, cy - 6.5, w, 13, 3);
  g.strokeStyle = 'rgba(214, 230, 248, 0.8)';
  g.lineWidth = 1;
  g.stroke();
  text(g, label, right - w / 2, cy + 3.2, 8.5, '#d6e6f8', 700, 'center');
  return right - w;
}

export function topBar(g: CanvasRenderingContext2D, W: number, e: number, first: string, second: string, tail: string, crumb: string): void {
  const fade = g.createLinearGradient(0, 0, 0, 34);
  fade.addColorStop(0, 'rgba(3, 14, 34, 0.85)');
  fade.addColorStop(1, 'rgba(3, 14, 34, 0)');
  g.fillStyle = fade;
  g.fillRect(0, 0, W, 34);
  let x = 14 + e;
  for (const [s, col] of [[first, '#fff'], [second, ORANGE], [tail, '#fff']] as const) {
    if (!s) continue;
    text(g, s, x, 22, 17, col, 700);
    x += textWidth(s, 17, 700);
  }
  text(g, crumb, x + 10, 21, 11, PALE, 400, 'left', 1);
}

export function bottomBar(g: CanvasRenderingContext2D, W: number, e: number, device: string, hints: [string, string][], backR: Rect | null): void {
  const fade = g.createLinearGradient(0, STAGE_H - 28, 0, STAGE_H);
  fade.addColorStop(0, 'rgba(3, 14, 34, 0)');
  fade.addColorStop(1, 'rgba(3, 14, 34, 0.9)');
  g.fillStyle = fade;
  g.fillRect(0, STAGE_H - 28, W, 28);
  if (device === 'touch') return; // touch: the back pill is the only control needed
  let x = e + STAGE_W - 14;
  for (const [btn, label] of [...hints].reverse()) {
    if (backR && btn === 'B') continue; // shown as the back pill on the left
    const lw = textWidth(label, 11, 400);
    x -= lw;
    text(g, label, x, STAGE_H - 9.5, 11, '#d6e6f8', 400);
    x -= 6;
    const glyph = device === 'gamepad' ? btn : btn === 'A' ? 'ENTER' : 'ESC';
    x = keyGlyph(g, glyph, x, STAGE_H - 13.5, device === 'gamepad' ? (btn === 'A' ? '#7ee07e' : '#ff7b6b') : null);
    x -= 14;
  }
}

export function backPill(g: CanvasRenderingContext2D, r: Rect, label: string, focused: boolean): void {
  pill(g, r, focused ? ORANGE : 'rgba(5, 22, 52, 0.78)', focused ? '#ffd9b8' : 'rgba(160, 210, 255, 0.35)');
  text(g, label, r.x + r.w / 2, r.y + 14, 11, focused ? '#08142c' : '#d6e6f8', 700, 'center', 0.5);
}

/**
 * One canvas covering the whole (widened) view, repainted only when its `key` or the render
 * scale changes. It has the render's own resolution, so type and outlines are never enlarged.
 */
export class CanvasLayer {
  private canvas: HTMLCanvasElement | null = null;
  private tex: TextureEntry | null = null;
  private drawnKey = '';

  /** `z`: sprite number and depth of the layer. */
  constructor(private readonly renderer: WebGL2StageRenderer, private readonly z: number) {}

  /** Width of the widened view in stage px, and how far the 512 px stage sits from its left edge. */
  public view(): { W: number; e: number } {
    const sx = Math.max(1, this.renderer.getStretchX());
    const W = Math.round(STAGE_W * sx);
    return { W, e: (W - STAGE_W) / 2 };
  }

  /** The UI canvas as one sprite covering the whole (widened) view. */
  public sprite(): RenderSprite {
    const { W, e } = this.view();
    return {
      spriteNum: this.z,
      texture: this.tex,
      locH: -e,
      locV: 0,
      width: W,
      height: STAGE_H,
      locZ: this.z,
      rotation: 0,
      flipH: false,
      flipV: false,
      blend: 100,
      ink: DIRECTOR_INK.COPY,
      quad: null,
    };
  }

  public paint(key: string, W: number, draw: (g: CanvasRenderingContext2D) => void): void {
    const scale = this.renderer.getRenderScale();
    const drawKey = `${scale}|${key}`;
    if (drawKey === this.drawnKey && this.tex) return;
    this.drawnKey = drawKey;
    const cw = Math.round(W * scale);
    const ch = Math.round(STAGE_H * scale);
    this.canvas ??= document.createElement('canvas');
    const resized = this.canvas.width !== cw || this.canvas.height !== ch;
    if (resized) {
      this.canvas.width = cw;
      this.canvas.height = ch;
    }
    const g = this.canvas.getContext('2d')!;
    g.setTransform(1, 0, 0, 1, 0, 0);
    g.clearRect(0, 0, cw, ch);
    g.setTransform(scale, 0, 0, scale, 0, 0);
    draw(g);
    if (!this.tex || resized) {
      if (this.tex) this.renderer.deleteTexture(this.tex);
      this.tex = this.renderer.createImageTexture(this.canvas, 0, 0, true, { logicalWidth: W, logicalHeight: STAGE_H, ownAlpha: true });
    } else {
      this.renderer.updateTextureFromCanvas(this.tex, this.canvas);
    }
  }
}
