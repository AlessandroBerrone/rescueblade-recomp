import type { GameId } from '../engine/assets/AssetLoader.ts';
import type { InputState } from '../engine/input/types.ts';
import { DIRECTOR_INK, type RenderSprite, type TextureEntry } from '../engine/render/types.ts';
import type { WebGL2StageRenderer } from '../engine/render/WebGL2StageRenderer.ts';
import { bottomBar, CanvasLayer, chip, PALE, roundRect, STAGE_H, STAGE_W, text, wrap } from './canvasKit.ts';
import { drawMedal, medalTally } from './medal.ts';
import type { MenuRemaster } from './MenuRemaster.ts';

export interface FinaleLevel {
  code: string;
  name: string;
  score: number;
  medal: number;
  picture: HTMLImageElement | undefined;
}

export interface FinaleInfo {
  game: GameId;
  levels: FinaleLevel[];
}

interface Look {
  sky: [number, string][];
  sea: [number, string][];
  /** The sun (or the moon), its glow, and where it stands. */
  disc: { x: number; y: number; r: number; color: string; glow: string };
  glint: string;
  land: string;
  title: string;
  lines: string[];
}

/** RescueBlade ends at sunset off the coast, Bermuda Triangle under the moon. */
const LOOKS: Record<GameId, Look> = {
  rescueblade: {
    sky: [[0, '#1c2a5e'], [0.35, '#7a3f7c'], [0.62, '#e8695a'], [0.85, '#ffb35c'], [1, '#ffe3a1']],
    sea: [[0, '#f09a5c'], [0.18, '#a4516a'], [1, '#161c44']],
    disc: { x: 128, y: 196, r: 26, color: '#fff3cf', glow: 'rgba(255, 214, 130, 0.75)' },
    glint: '#ffe2a8',
    land: '#4a2a55',
    title: 'EVERYONE IS SAFE',
    lines: ['The volcano is behind you and cableGuy is back.', 'Nine missions flown. Time to head home.'],
  },
  bermuda: {
    sky: [[0, '#050c26'], [0.5, '#0d3357'], [0.85, '#1f7c86'], [1, '#7fd6c2']],
    sea: [[0, '#3fa5a0'], [0.2, '#14566b'], [1, '#04142c']],
    disc: { x: 226, y: 50, r: 18, color: '#f4fbff', glow: 'rgba(170, 225, 255, 0.5)' },
    glint: '#d6fff4',
    land: '#0a2a3c',
    title: 'HOLIDAY SAVED',
    lines: ['No more tornadoes, aliens or monsters.', 'And cableGuy has treasure to spend at the hotel bar.'],
  },
};

const HORIZON = 212;
/** The credits roll in this column, right of the helicopter. */
const COLUMN = { x: 270, w: 222 };
const ROLL_SPEED = 24;
/** The first lines stay still this long, so the title can be read. */
const HOLD_SEC = 3.5;
const DEAF_SEC = 1;

interface Block {
  h: number;
  draw(g: CanvasRenderingContext2D, w: number): void;
}

/** A line of text as its own block. */
const line = (s: string, size: number, color: string, weight: number, h: number, spacing = 0): Block => ({
  h,
  draw: (g, w) => text(g, s, w / 2, h - size * 0.35, size, color, weight, 'center', spacing),
});
const gap = (h: number): Block => ({ h, draw: () => {} });

function blocksOf(info: FinaleInfo): Block[] {
  const look = LOOKS[info.game];
  const total = info.levels.reduce((sum, l) => sum + l.score, 0);
  const medals = info.levels.map((l) => l.medal);
  const out: Block[] = [line(look.title, 29, '#fff', 700, 34, 0.5)];
  for (const l of look.lines) for (const part of wrap(l, COLUMN.w, 13.5, 400)) out.push(line(part, 13.5, '#fff', 400, 17));
  out.push(gap(16), line('TOTAL SCORE', 10, PALE, 700, 14, 1.5), line(String(total).padStart(7, '0'), 24, '#fff', 700, 27));
  out.push({ h: 24, draw: (g, w) => void medalTally(g, w / 2 - 48, 18, medals, 14) });
  out.push(gap(26), line('YOUR MISSIONS', 11, '#ffc489', 700, 20, 2));
  for (const l of info.levels) {
    out.push({
      h: 86,
      draw: (g, w) => {
        const pw = 122;
        const ph = 70;
        g.save();
        roundRect(g, 0, 6, pw, ph, 5);
        g.fillStyle = '#123a72';
        g.fill();
        g.clip();
        if (l.picture) {
          const k = Math.max(pw / l.picture.width, ph / l.picture.height);
          g.imageSmoothingQuality = 'high';
          g.drawImage(l.picture, (pw - l.picture.width * k) / 2, 6 + (ph - l.picture.height * k) / 2, l.picture.width * k, l.picture.height * k);
        }
        g.restore();
        roundRect(g, 0.5, 6.5, pw - 1, ph - 1, 5);
        g.strokeStyle = 'rgba(255, 255, 255, 0.6)';
        g.lineWidth = 1;
        g.stroke();
        chip(g, 5, 11, l.code);
        wrap(l.name, w - pw - 10, 12.5, 700).slice(0, 3).forEach((s, i) => text(g, s, pw + 10, 19 + i * 13.5, 12.5, '#fff', 700));
        drawMedal(g, pw + 17, 66, 7, l.medal);
        text(g, String(l.score).padStart(7, '0'), pw + 29, 70, 11, '#fff', 400);
      },
    });
  }
  const credit = (title: string, ...names: string[]) => {
    out.push(gap(22), line(title, 10, '#ffc489', 700, 16, 1.5));
    for (const n of names) out.push(line(n, 15, '#fff', 700, 19));
  };
  credit('THE ORIGINAL GAMES', 'RescueBlade', 'RescueBlade: Bermuda Triangle');
  out.push(line('Thank you to everyone who made them', 11.5, '#fff', 400, 17));
  credit('RECOMP', 'Alessandro Berrone', 'lcp97');
  out.push(gap(110), line('THANK YOU FOR FLYING', 21, '#fff', 700, 30, 1));
  return out;
}

/**
 * The end of a game, after its last mission (HD graphics; the originals just went back to
 * the menu): the helicopter flies home over the sea while the player's missions, medals and
 * the credits roll by. A / Enter / a tap goes on to the level menu at any time.
 */
export class Finale {
  private readonly back: CanvasLayer;
  private readonly front: CanvasLayer;
  private info: FinaleInfo | null = null;
  private blocks: { y: number; h: number; tex: TextureEntry }[] = [];
  private length = 0;
  private age = 0;
  private glow: TextureEntry | null = null;

  constructor(private readonly renderer: WebGL2StageRenderer, private readonly remaster: MenuRemaster) {
    this.back = new CanvasLayer(renderer, 1);
    this.front = new CanvasLayer(renderer, 700);
  }

  public get isOpen(): boolean {
    return this.info !== null;
  }

  public open(info: FinaleInfo): void {
    this.close();
    this.info = info;
    this.age = 0;
    const scale = Math.min(6, Math.max(3, this.renderer.getRenderScale()));
    let y = 0;
    for (const b of blocksOf(info)) {
      if (b.h > 0) this.blocks.push({ y, h: b.h, tex: this.blockTexture(b, scale) });
      y += b.h;
    }
    this.length = y;
  }

  public close(): void {
    for (const b of this.blocks) this.renderer.deleteTexture(b.tex);
    this.blocks = [];
    this.info = null;
  }

  /** True when the player moves on. */
  public update(dtSec: number, state: InputState): boolean {
    this.age += dtSec;
    if (this.age < DEAF_SEC) return false;
    const a = state.actions;
    return a.confirm.justPressed || a.action.justPressed || a.cancel.justPressed || a.pause.justPressed || (state.pointer.inside && state.pointer.justReleased);
  }

  private blockTexture(b: Block, scale: number): TextureEntry {
    const m = 4; // room for the shadow
    const c = document.createElement('canvas');
    c.width = Math.round((COLUMN.w + 2 * m) * scale);
    c.height = Math.round((b.h + 2 * m) * scale);
    const g = c.getContext('2d')!;
    g.setTransform(scale, 0, 0, scale, m * scale, m * scale);
    g.shadowColor = 'rgba(4, 10, 34, 0.7)';
    g.shadowBlur = 3 * scale;
    g.shadowOffsetY = 0.8 * scale;
    b.draw(g, COLUMN.w);
    return this.renderer.createImageTexture(c, 0, 0, true, { logicalWidth: COLUMN.w + 2 * m, logicalHeight: b.h + 2 * m, ownAlpha: true });
  }

  /** A soft round spot, for the light on the waves. */
  private glowTexture(): TextureEntry {
    if (!this.glow) {
      const c = document.createElement('canvas');
      c.width = c.height = 64;
      const g = c.getContext('2d')!;
      const f = g.createRadialGradient(32, 32, 0, 32, 32, 32);
      f.addColorStop(0, 'rgba(255, 255, 255, 1)');
      f.addColorStop(0.4, 'rgba(255, 250, 235, 0.6)');
      f.addColorStop(1, 'rgba(255, 245, 225, 0)');
      g.fillStyle = f;
      g.fillRect(0, 0, 64, 64);
      this.glow = this.renderer.createImageTexture(c, 0, 0, true, { logicalWidth: 64, logicalHeight: 64, ownAlpha: true });
    }
    return this.glow;
  }

  public sprites(state: InputState): RenderSprite[] {
    const info = this.info;
    if (!info) return [];
    const { W, e } = this.back.view();
    const look = LOOKS[info.game];
    this.back.paint(`${info.game}|${W}`, W, (g) => paintSea(g, W, e, look));
    const out: RenderSprite[] = [{ ...this.back.sprite(), blend: 100 }];

    // The drifting clouds of the menus, thinner.
    for (const s of this.remaster.sky().slice(1)) out.push({ ...s, spriteNum: 40 + s.spriteNum, locZ: 40 + s.locZ, locV: s.locV * 0.6, blend: s.blend * 0.45 });

    const t = this.age;
    const spot = (num: number, x: number, y: number, w: number, h: number, blend: number, texture: TextureEntry) =>
      out.push({ spriteNum: num, texture, locH: x, locV: y, width: w, height: h, locZ: num, rotation: 0, flipH: false, flipV: false, blend, ink: DIRECTOR_INK.COPY, quad: null });
    // Light twinkling on the water under the sun: wider and longer closer to us.
    for (let i = 0; i < 34; i++) {
      const v = ((i * 0.618) % 1) ** 1.3;
      const y = HORIZON + 3 + v * 108;
      const spread = 12 + v * 62;
      const x = look.disc.x + Math.sin(i * 12.9898) * spread + Math.sin(t * 0.5 + i) * 3;
      const w = 10 + v * 34;
      spot(60 + i, x - w / 2, y, w, 1.2 + v * 2.4, 45 + 45 * Math.sin(t * (1.2 + (i % 5) * 0.3) + i * 2.1), this.glowTexture());
    }

    // The helicopter comes in from the left, then hangs in the air, breathing with it.
    const arrive = 1 - (1 - Math.min(1, t / 3.2)) ** 3;
    const k = 0.47;
    const fx = -300 - e + arrive * (300 + e + 6) + Math.sin(t * 0.6) * 3;
    const fy = 46 + Math.sin(t * 0.95) * 4 + (1 - arrive) * -26;
    const box = { spriteNum: 300, locZ: 300, rotation: 0, flipH: false, flipV: false, blend: 100, ink: DIRECTOR_INK.COPY, quad: null };
    const plain = { width: STAGE_W, height: STAGE_H, regX: 0, regY: 0 } as TextureEntry;
    const copter = this.remaster.finaleCopter({ ...box, texture: plain, locH: fx, locV: fy, width: STAGE_W * k, height: STAGE_H * k });
    if (copter) out.push(copter);

    // The roll: stands under the top, then climbs until its last line rests in the middle.
    const start = 70;
    const end = STAGE_H / 2 + 14 - this.length;
    const top = Math.max(end, start - Math.max(0, t - HOLD_SEC) * ROLL_SPEED);
    const fadeIn = Math.min(1, Math.max(0, (t - 0.8) / 1.2));
    this.blocks.forEach((b, i) => {
      const y = top + b.y;
      if (y > STAGE_H || y + b.h < 0) return;
      // Soft ends: a line fades as it reaches the top or leaves the bottom.
      const mid = y + b.h / 2;
      const edge = Math.min(1, Math.max(0, mid / 40), Math.max(0, (STAGE_H - 12 - mid) / 34));
      spot(400 + i, COLUMN.x - 4, y - 4, COLUMN.w + 8, b.h + 8, 100 * edge * fadeIn, b.tex);
    });

    const device = state.lastActiveDevice;
    this.front.paint(`${W}|${device}`, W, (g) => bottomBar(g, W, e, device, [['A', 'Level menu']], null));
    out.push(this.front.sprite());
    return out;
  }
}

function paintSea(g: CanvasRenderingContext2D, W: number, e: number, look: Look): void {
  const fill = (y0: number, y1: number, stops: [number, string][]) => {
    const f = g.createLinearGradient(0, y0, 0, y1);
    for (const [at, c] of stops) f.addColorStop(at, c);
    g.fillStyle = f;
    g.fillRect(0, y0, W, y1 - y0);
  };
  fill(0, HORIZON, look.sky);
  const { disc } = look;
  const dx = disc.x + e;
  const halo = g.createRadialGradient(dx, disc.y, disc.r * 0.6, dx, disc.y, disc.r * 6);
  halo.addColorStop(0, disc.glow);
  halo.addColorStop(0.35, disc.glow.replace(/[\d.]+\)$/, '0.22)'));
  halo.addColorStop(1, disc.glow.replace(/[\d.]+\)$/, '0)'));
  g.fillStyle = halo;
  g.fillRect(0, 0, W, HORIZON);
  g.beginPath();
  g.arc(dx, disc.y, disc.r, 0, Math.PI * 2);
  g.fillStyle = disc.color;
  g.fill();
  // Two islands far off.
  g.fillStyle = look.land;
  for (const [x, w, h] of [[e - 30, 120, 15], [e + 200, 210, 24], [e + 380, 260, 17]] as const) {
    g.beginPath();
    g.moveTo(x, HORIZON + 1);
    for (let i = 0; i <= 40; i++) {
      const u = i / 40;
      const ridge = Math.sin(u * Math.PI) ** 0.8 * (0.72 + 0.2 * Math.sin(u * 9 + x) + 0.08 * Math.sin(u * 27));
      g.lineTo(x + u * w, HORIZON + 1 - ridge * h);
    }
    g.closePath();
    g.globalAlpha = 0.75;
    g.fill();
    g.globalAlpha = 1;
  }
  fill(HORIZON, STAGE_H, look.sea);
  // Long swells, closer together towards the horizon.
  for (let i = 0; i < 46; i++) {
    const v = (i / 46) ** 1.8;
    const y = HORIZON + 2 + v * (STAGE_H - HORIZON);
    const n = 3 + (i % 3);
    for (let j = 0; j < n; j++) {
      const w = (30 + v * 120) * (0.6 + ((i * 7 + j * 5) % 9) / 9);
      const x = ((i * 137 + j * 211) % (W + 160)) - 80;
      const f = g.createLinearGradient(x, 0, x + w, 0);
      f.addColorStop(0, 'rgba(255, 255, 255, 0)');
      f.addColorStop(0.5, i % 2 ? 'rgba(255, 255, 255, 0.10)' : 'rgba(0, 5, 30, 0.16)');
      f.addColorStop(1, 'rgba(255, 255, 255, 0)');
      g.fillStyle = f;
      g.fillRect(x, y, w, 0.7 + v * 2.2);
    }
  }
  // The credits need a calm, darker side.
  const side = g.createLinearGradient(e + COLUMN.x - 70, 0, e + COLUMN.x + 60, 0);
  side.addColorStop(0, 'rgba(8, 10, 40, 0)');
  side.addColorStop(1, 'rgba(8, 10, 40, 0.42)');
  g.fillStyle = side;
  g.fillRect(e + COLUMN.x - 70, 0, W, STAGE_H);
}
