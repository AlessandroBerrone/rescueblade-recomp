import type { TextRunStyle } from '../engine/render/textLayout.ts';
import { DIRECTOR_INK, type RenderSprite, type TextureEntry } from '../engine/render/types.ts';
import type { WebGL2StageRenderer } from '../engine/render/WebGL2StageRenderer.ts';
import type { MovieRuntime } from '../engine/runtime/MovieRuntime.ts';

/**
 * "Remastered" start screen, level menus and mission briefings (HD graphics only).
 *
 * The original screens draw a pre-rendered helicopter (members 3:87 / 3:89, the same in
 * both games) on a flat sky blue, with white text straight over it. Here the helicopter is a
 * 4K render of the HH-65 from the same viewpoints (scripts/render_menu_copter.py) and flies
 * over a deep gradient sky with drifting clouds; the text sits on dark glass panels, the menu
 * cursor is a lit bar and the briefing buttons are pills. Layout, text, fonts and behaviours
 * stay the game's own: this only adds sprites around the runtime's and swaps the
 * helicopter's texture.
 */

const STAGE_W = 512;
const STAGE_H = 330;
/** The sky reaches this far past both stage edges, enough for the widest (2.4:1) view. */
const SKY_PAD = 200;
/** Canvas pixels per stage pixel of the sky and clouds (they fill a phone screen, ~3.5x). */
const SKY_SCALE = 3;
/** Members of the menu helicopters, and the cut-out file of each. */
const COPTERS: Record<string, string> = { '3:87': 'remaster/copter-87.webp', '3:89': 'remaster/copter-89.webp' };

/** True for the members of the big menu helicopters ("castLib:member"). */
export function isMenuCopter(key: string): boolean {
  return key in COPTERS;
}

/** Text colours made for the flat light sky, re-coloured for the dark glass. */
export function remasterTextColor(c: readonly number[]): readonly number[] {
  const [r, g, b] = c;
  if (r === 0 && g === 0 && b === 255) return [255, 196, 72]; // blue highlights -> amber
  if (r < 60 && g < 60 && b < 60) return [255, 255, 255]; // black -> white
  if (r === g && g === b && r < 200) return [184, 198, 220]; // grey -> pale steel
  return c;
}

export function remapRunColors(runs: readonly TextRunStyle[]): TextRunStyle[] {
  return runs.map((r) => ({ ...r, color: remasterTextColor(r.color) }));
}

interface Rect {
  x: number;
  y: number;
  w: number;
  h: number;
}

/** Glass panels behind the text of each game's level menu. */
const MENU_PANELS: Record<string, Rect[]> = {
  rescueblade: [{ x: 188, y: 8, w: 320, h: 300 }],
  bermuda: [
    { x: 178, y: 8, w: 330, h: 176 },
    { x: 214, y: 202, w: 294, h: 124 },
  ],
};
/** Width of the lit cursor bar behind a level row (from the panel's left edge). */
const ROW_BAR = { inset: 4, h: 20 };

export class MenuRemaster {
  private readonly cutoutImages = new Map<string, HTMLImageElement>();
  private readonly cutoutTex = new Map<string, TextureEntry>();
  private readonly drawn = new Map<string, TextureEntry>();
  private readonly startMs = performance.now();

  constructor(private readonly renderer: WebGL2StageRenderer, baseUrl: string) {
    for (const [key, file] of Object.entries(COPTERS)) {
      const img = new Image();
      img.decoding = 'async';
      img.onload = () => this.cutoutImages.set(key, img);
      img.src = `${baseUrl}${file}`;
    }
  }

  /** Member key ("castLib:member") of the helicopter backdrop shown by `rt`, if it is one of the menu ones. */
  public backdropMember(rt: MovieRuntime): string | null {
    const sp = rt.getActiveSprites().find((s) => s.spriteNum === 1);
    if (!sp) return null;
    const key = `${sp.castLib}:${sp.member}`;
    return key in COPTERS && this.cutoutImages.has(key) ? key : null;
  }

  /** Both helicopter cut-outs have loaded. */
  public ready(): boolean {
    return this.cutoutImages.size === Object.keys(COPTERS).length;
  }

  /** True when `rt` shows one of the screens this remasters (start, menu, briefing, debrief). */
  public applies(rt: MovieRuntime): boolean {
    return this.backdropMember(rt) !== null;
  }

  /**
   * The split title: new sky and the helicopter cut out. `rt` is the runtime whose sprite 1
   * (the helicopter) is in `sprites`.
   */
  public decorateTitle(rt: MovieRuntime, sprites: RenderSprite[]): RenderSprite[] {
    const member = this.backdropMember(rt);
    if (!member) return sprites;
    return [...this.sky(), ...sprites.map((sp) => (sp.spriteNum === 1 ? this.cutout(member, sp) : sp))];
  }

  /**
   * A game's start screen, level menu or briefing. `section` is the score label the frame
   * is in; `briefing` is true on a mission briefing (the TAKE OFF / BACK frame).
   */
  public decorate(rt: MovieRuntime, sprites: RenderSprite[], section: string | null, briefing: boolean): RenderSprite[] {
    const member = this.backdropMember(rt);
    if (!member) return sprites;
    const out: RenderSprite[] = [...this.sky()];
    const behaviorsOf = new Map(rt.getActiveSprites().map((s) => [s.spriteNum, s.behaviors.map((b) => b.name)]));
    const has = (sp: RenderSprite, name: string) => behaviorsOf.get(sp.spriteNum)?.includes(name) ?? false;

    let panels: Rect[] = [];
    if (section === 'MenuScreen') panels = MENU_PANELS[rt.bundle.gameId] ?? [];
    else if (briefing) {
      const text = sprites.find((sp) => sp.spriteNum === 2);
      if (text) panels = [{ x: text.locH - 9, y: Math.max(4, text.locV - 6), w: text.width + 16, h: Math.min(272, text.height + 10) }];
    }
    panels.forEach((r, i) => out.push(this.panel(r, 1, 1 + (i + 1) / 100)));

    for (const sp of sprites) {
      if (sp.spriteNum === 1) {
        out.push(this.cutout(member, sp));
        continue;
      }
      if (has(sp, 'ChooseLevelButtons')) {
        const lit = sp.blend >= 100;
        const panel = panels.find((p) => sp.locV >= p.y && sp.locV < p.y + p.h) ?? panels[0];
        if (lit && panel) out.push(this.rowBar(panel, sp));
        // Half-faded rows were made for the light sky; on the dark glass they need more.
        out.push(lit ? sp : { ...sp, blend: 72 });
        continue;
      }
      if (has(sp, 'TakeOffButton') || has(sp, 'BackButton')) {
        out.push(this.pill(this.buttonRect(sp, has(sp, 'TakeOffButton')), sp.blend >= 100, sp.locZ - 0.5, sp.spriteNum - 0.5));
        out.push({ ...sp, blend: Math.max(sp.blend, 85) });
        continue;
      }
      out.push(sp);
    }
    return out;
  }

  /** The pill behind "<< TITLE SELECTION" on the level menus. */
  public backButtonPill(lit: boolean): RenderSprite {
    return this.pill({ x: 3, y: 5, w: 140, h: 30 }, lit, 899.5, 899.5);
  }

  /** Text area of a briefing button: their score rects are far bigger than the words. */
  private buttonRect(sp: RenderSprite, takeOff: boolean): Rect {
    return takeOff ? { x: sp.locH - 8, y: sp.locV - 3, w: 114, h: 34 } : { x: sp.locH - 7, y: sp.locV - 3, w: 88, h: 34 };
  }

  // ---- sprites ----

  private sprite(num: number, z: number, texture: TextureEntry, r: Rect, blend = 100): RenderSprite {
    return {
      spriteNum: num,
      texture,
      locH: r.x,
      locV: r.y,
      width: r.w,
      height: r.h,
      locZ: z,
      rotation: 0,
      flipH: false,
      flipV: false,
      blend,
      ink: DIRECTOR_INK.COPY,
      quad: null,
    };
  }

  public sky(): RenderSprite[] {
    const t = (performance.now() - this.startMs) / 1000;
    const w = STAGE_W + 2 * SKY_PAD;
    const out = [this.sprite(-30, -30, this.skyTexture(), { x: -SKY_PAD, y: 0, w, h: STAGE_H })];
    // Two layers of cloud drifting at different speeds, each tiled twice so it wraps.
    const layers = [
      { tex: this.cloudTexture('far', 7), y: 24, h: 120, speed: 3, blend: 70 },
      { tex: this.cloudTexture('near', 11), y: 150, h: 140, speed: 7, blend: 55 },
    ];
    layers.forEach((l, i) => {
      const off = (t * l.speed) % w;
      for (const k of [0, 1]) {
        out.push(this.sprite(-29 + i, -29 + i, l.tex, { x: -SKY_PAD - off + k * w, y: l.y, w, h: l.h }, l.blend));
      }
    });
    return out;
  }

  public cutout(member: string, sp: RenderSprite): RenderSprite {
    let tex = this.cutoutTex.get(member);
    const img = this.cutoutImages.get(member);
    if (!tex && img && sp.texture) {
      tex = this.renderer.createImageTexture(img, sp.texture.regX, sp.texture.regY, true, {
        logicalWidth: sp.texture.width,
        logicalHeight: sp.texture.height,
        ownAlpha: true,
      });
      this.cutoutTex.set(member, tex);
    }
    return tex ? { ...sp, texture: tex, ink: DIRECTOR_INK.COPY } : sp;
  }

  /** The helicopter of the start screen for the finale, drawn in the box of `sp`; null until loaded. */
  public finaleCopter(sp: RenderSprite): RenderSprite | null {
    const img = this.cutoutImages.get('3:87');
    if (!img) return null;
    this.finaleTex ??= this.renderer.createImageTexture(img, 0, 0, true, { logicalWidth: STAGE_W, logicalHeight: STAGE_H, ownAlpha: true });
    return { ...sp, texture: this.finaleTex };
  }

  private finaleTex: TextureEntry | null = null;

  private panel(r: Rect, z: number, num: number): RenderSprite {
    const m = 8; // room for the soft shadow
    const tex = this.draw(`panel:${r.w}x${r.h}`, r.w + 2 * m, r.h + 2 * m, (g) => {
      g.save();
      g.shadowColor = 'rgba(0, 10, 30, 0.45)';
      g.shadowBlur = 6 * g.getTransform().a;
      g.shadowOffsetY = 2 * g.getTransform().a;
      roundRect(g, m, m, r.w, r.h, 7);
      const fill = g.createLinearGradient(0, m, 0, m + r.h);
      fill.addColorStop(0, 'rgba(12, 38, 76, 0.74)');
      fill.addColorStop(1, 'rgba(6, 20, 46, 0.82)');
      g.fillStyle = fill;
      g.fill();
      g.restore();
      // Light rim, brighter along the top like glass catching the sky.
      roundRect(g, m + 0.5, m + 0.5, r.w - 1, r.h - 1, 6.5);
      const rim = g.createLinearGradient(0, m, 0, m + r.h);
      rim.addColorStop(0, 'rgba(190, 225, 255, 0.55)');
      rim.addColorStop(1, 'rgba(120, 170, 230, 0.22)');
      g.strokeStyle = rim;
      g.lineWidth = 1;
      g.stroke();
      // Sheen over the top third.
      g.save();
      roundRect(g, m, m, r.w, r.h, 7);
      g.clip();
      const sheen = g.createLinearGradient(0, m, 0, m + Math.min(60, r.h / 3));
      sheen.addColorStop(0, 'rgba(255, 255, 255, 0.10)');
      sheen.addColorStop(1, 'rgba(255, 255, 255, 0)');
      g.fillStyle = sheen;
      g.fillRect(m, m, r.w, Math.min(60, r.h / 3));
      g.restore();
    });
    return this.sprite(num, z, tex, { x: r.x - m, y: r.y - m, w: r.w + 2 * m, h: r.h + 2 * m });
  }

  private rowBar(panel: Rect, row: RenderSprite): RenderSprite {
    const w = panel.w - 2 * ROW_BAR.inset;
    const tex = this.draw(`row:${w}`, w, ROW_BAR.h, (g) => {
      roundRect(g, 0, 0, w, ROW_BAR.h, 4);
      const fill = g.createLinearGradient(0, 0, w, 0);
      fill.addColorStop(0, 'rgba(249, 115, 22, 0.55)');
      fill.addColorStop(0.6, 'rgba(249, 140, 50, 0.28)');
      fill.addColorStop(1, 'rgba(255, 170, 80, 0.12)');
      g.fillStyle = fill;
      g.fill();
      g.fillStyle = '#ff9a3c';
      roundRect(g, 0, 0, 3, ROW_BAR.h, 1.5);
      g.fill();
    });
    return this.sprite(row.spriteNum - 0.5, row.locZ - 0.5, tex, { x: panel.x + ROW_BAR.inset, y: row.locV, w, h: ROW_BAR.h });
  }

  private pill(r: Rect, lit: boolean, z: number, num: number): RenderSprite {
    const m = 6;
    const tex = this.draw(`pill:${r.w}x${r.h}:${lit ? 1 : 0}`, r.w + 2 * m, r.h + 2 * m, (g) => {
      g.save();
      g.shadowColor = lit ? 'rgba(255, 120, 30, 0.55)' : 'rgba(0, 10, 30, 0.4)';
      g.shadowBlur = (lit ? 8 : 5) * g.getTransform().a;
      roundRect(g, m, m, r.w, r.h, r.h / 2);
      const fill = g.createLinearGradient(0, m, 0, m + r.h);
      if (lit) {
        fill.addColorStop(0, 'rgba(255, 160, 70, 0.95)');
        fill.addColorStop(1, 'rgba(226, 84, 10, 0.95)');
      } else {
        fill.addColorStop(0, 'rgba(16, 46, 90, 0.78)');
        fill.addColorStop(1, 'rgba(6, 22, 50, 0.84)');
      }
      g.fillStyle = fill;
      g.fill();
      g.restore();
      roundRect(g, m + 0.5, m + 0.5, r.w - 1, r.h - 1, r.h / 2 - 0.5);
      g.strokeStyle = lit ? 'rgba(255, 224, 190, 0.9)' : 'rgba(170, 215, 255, 0.5)';
      g.lineWidth = 1;
      g.stroke();
    });
    return this.sprite(num, z, tex, { x: r.x - m, y: r.y - m, w: r.w + 2 * m, h: r.h + 2 * m });
  }

  // ---- textures ----

  private draw(key: string, w: number, h: number, paint: (g: CanvasRenderingContext2D) => void, scale = this.renderer.getRenderScale()): TextureEntry {
    const id = `${key}@${scale}`;
    let tex = this.drawn.get(id);
    if (!tex) {
      const c = document.createElement('canvas');
      c.width = Math.round(w * scale);
      c.height = Math.round(h * scale);
      const g = c.getContext('2d')!;
      g.scale(scale, scale);
      paint(g);
      tex = this.renderer.createImageTexture(c, 0, 0, true, { logicalWidth: w, logicalHeight: h, ownAlpha: true });
      this.drawn.set(id, tex);
    }
    return tex;
  }

  private skyTexture(): TextureEntry {
    const w = STAGE_W + 2 * SKY_PAD;
    return this.draw(
      'sky',
      w,
      STAGE_H,
      (g) => {
        const sky = g.createLinearGradient(0, 0, 0, STAGE_H);
        sky.addColorStop(0, '#0b2f66');
        sky.addColorStop(0.45, '#1f63b4');
        sky.addColorStop(0.8, '#5aa6e6');
        sky.addColorStop(1, '#a9d8f6');
        g.fillStyle = sky;
        g.fillRect(0, 0, w, STAGE_H);
        // Sun haze high on the right, behind the menus' text.
        const sunX = SKY_PAD + 430;
        const sun = g.createRadialGradient(sunX, 20, 0, sunX, 20, 260);
        sun.addColorStop(0, 'rgba(255, 246, 220, 0.55)');
        sun.addColorStop(0.25, 'rgba(255, 230, 180, 0.22)');
        sun.addColorStop(1, 'rgba(255, 230, 180, 0)');
        g.fillStyle = sun;
        g.fillRect(0, 0, w, STAGE_H);
        // Haze along the bottom, like a horizon just out of view.
        const haze = g.createLinearGradient(0, STAGE_H - 70, 0, STAGE_H);
        haze.addColorStop(0, 'rgba(220, 240, 255, 0)');
        haze.addColorStop(1, 'rgba(220, 240, 255, 0.35)');
        g.fillStyle = haze;
        g.fillRect(0, STAGE_H - 70, w, 70);
      },
      SKY_SCALE,
    );
  }

  /** A strip of soft clouds, tileable left to right. */
  private cloudTexture(name: string, seed: number): TextureEntry {
    const w = STAGE_W + 2 * SKY_PAD;
    const h = name === 'far' ? 120 : 140;
    return this.draw(
      `clouds:${name}`,
      w,
      h,
      (g) => {
        const rnd = mulberry32(seed);
        const puffs = name === 'far' ? 9 : 6;
        for (let i = 0; i < puffs; i++) {
          const cx = (i + rnd() * 0.6) * (w / puffs);
          const cy = h * (0.35 + rnd() * 0.35);
          const len = 70 + rnd() * 90;
          // Each cloud is a row of overlapping soft blobs; drawn again one width over so the strip wraps.
          for (const dx of [0, -w, w]) {
            for (let k = 0; k < 7; k++) {
              const bx = cx + dx + (k / 6 - 0.5) * len;
              const by = cy - Math.sin((k / 6) * Math.PI) * (8 + rnd() * 6);
              const br = 16 + rnd() * 16;
              const blob = g.createRadialGradient(bx, by, 0, bx, by, br);
              blob.addColorStop(0, 'rgba(255, 255, 255, 0.5)');
              blob.addColorStop(0.6, 'rgba(240, 248, 255, 0.22)');
              blob.addColorStop(1, 'rgba(240, 248, 255, 0)');
              g.fillStyle = blob;
              g.fillRect(bx - br, by - br, br * 2, br * 2);
            }
          }
        }
      },
      SKY_SCALE,
    );
  }
}

function roundRect(g: CanvasRenderingContext2D, x: number, y: number, w: number, h: number, r: number): void {
  const rr = Math.max(0, Math.min(r, w / 2, h / 2));
  g.beginPath();
  g.moveTo(x + rr, y);
  g.arcTo(x + w, y, x + w, y + h, rr);
  g.arcTo(x + w, y + h, x, y + h, rr);
  g.arcTo(x, y + h, x, y, rr);
  g.arcTo(x, y, x + w, y, rr);
  g.closePath();
}

/** Small seeded PRNG, so the clouds come out the same every time. */
function mulberry32(seed: number): () => number {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
