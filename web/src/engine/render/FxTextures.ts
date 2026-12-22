import type { FxTextureSource } from '../runtime/FeedbackFx.ts';
import type { StatusTextureSource } from '../runtime/StatusCues.ts';
import { AGENCY_SUBSTITUTE } from './textFonts.ts';
import type { LookTextures } from './LevelLook.ts';
import type { TextureEntry } from './types.ts';
import type { WebGL2StageRenderer } from './WebGL2StageRenderer.ts';

/** Drawn at this many pixels per stage pixel, so the cues stay crisp at any render scale. */
const SCALE = 4;

/** The textures of the gameplay cues (FeedbackFx), drawn once on canvases. */
export class FxTextures implements FxTextureSource, StatusTextureSource, LookTextures {
  private rippleTex: TextureEntry | null = null;
  private wavesTex: TextureEntry | null = null;
  private readonly pointsTex = new Map<number, TextureEntry>();
  private readonly misc = new Map<string, TextureEntry>();

  constructor(private readonly renderer: WebGL2StageRenderer) {}

  private draw(w: number, h: number, paint: (g: CanvasRenderingContext2D) => void, centred = true): TextureEntry {
    const c = document.createElement('canvas');
    c.width = w * SCALE;
    c.height = h * SCALE;
    const g = c.getContext('2d')!;
    g.scale(SCALE, SCALE);
    paint(g);
    const [rx, ry] = centred ? [w / 2, h / 2] : [0, 0];
    return this.renderer.createImageTexture(c, rx, ry, true, { logicalWidth: w, logicalHeight: h });
  }

  public ripple(): TextureEntry {
    // Already flattened like a circle seen on the sea, so the line keeps its weight.
    this.rippleTex ??= this.draw(64, 20, (g) => {
      g.strokeStyle = '#fff';
      g.lineWidth = 3;
      g.beginPath();
      g.ellipse(32, 10, 29, 7.5, 0, 0, Math.PI * 2);
      g.stroke();
    });
    return this.rippleTex;
  }

  public waves(): TextureEntry {
    this.wavesTex ??= this.draw(64, 40, (g) => {
      g.lineCap = 'round';
      const arcs = (color: string, width: number) => {
        g.strokeStyle = color;
        g.lineWidth = width;
        for (const r of [10, 17]) {
          g.beginPath();
          g.arc(32, 20, r, Math.PI * 0.72, Math.PI * 1.28);
          g.stroke();
          g.beginPath();
          g.arc(32, 20, r, -Math.PI * 0.28, Math.PI * 0.28);
          g.stroke();
        }
      };
      // A dark edge keeps the white arcs readable against the pale sky.
      arcs('rgba(20, 40, 70, 0.55)', 4.5);
      arcs('#fff', 2.5);
    });
    return this.wavesTex;
  }

  public points(value: number): TextureEntry {
    let tex = this.pointsTex.get(value);
    if (!tex) {
      const label = `+${value}`;
      tex = this.draw(48, 22, (g) => {
        g.font = `700 20px "${AGENCY_SUBSTITUTE}", "Agency FB", sans-serif`;
        g.textAlign = 'center';
        g.textBaseline = 'middle';
        g.lineJoin = 'round';
        g.strokeStyle = 'rgba(10, 30, 60, 0.85)';
        g.lineWidth = 4;
        g.strokeText(label, 24, 12, 46);
        g.fillStyle = '#ffe14a';
        g.fillText(label, 24, 12, 46);
      });
      this.pointsTex.set(value, tex);
    }
    return tex;
  }

  public glow(): TextureEntry {
    return this.cached('glow', () =>
      this.draw(64, 64, (g) => {
        const grad = g.createRadialGradient(32, 32, 0, 32, 32, 32);
        grad.addColorStop(0, 'rgba(255, 255, 235, 1)');
        grad.addColorStop(0.25, 'rgba(255, 230, 140, 0.8)');
        grad.addColorStop(0.6, 'rgba(255, 150, 40, 0.3)');
        grad.addColorStop(1, 'rgba(255, 120, 20, 0)');
        g.fillStyle = grad;
        g.fillRect(0, 0, 64, 64);
      }),
    );
  }

  /** Overlapping soft blobs, so a ball of fire or smoke has a lumpy, billowing edge. */
  private billow(g: CanvasRenderingContext2D, size: number, seed: number, stops: [number, string][]): void {
    let a = seed;
    const rnd = () => {
      a = (a * 16807) % 2147483647;
      return a / 2147483647;
    };
    const c = size / 2;
    const lumps: [number, number, number][] = [[c, c, size * 0.3]];
    for (let i = 0; i < 9; i++) {
      const ang = (i / 9) * Math.PI * 2 + rnd() * 0.5;
      const d = size * (0.13 + rnd() * 0.08);
      lumps.push([c + Math.cos(ang) * d, c + Math.sin(ang) * d, size * (0.15 + rnd() * 0.08)]);
    }
    for (const [x, y, r] of lumps) {
      const grad = g.createRadialGradient(x, y, 0, x, y, r);
      for (const [o, col] of stops) grad.addColorStop(o, col);
      g.fillStyle = grad;
      g.beginPath();
      g.arc(x, y, r, 0, Math.PI * 2);
      g.fill();
    }
  }

  public fireball(): TextureEntry {
    return this.cached('fireball', () =>
      this.draw(64, 64, (g) => {
        this.billow(g, 64, 7, [
          [0, 'rgba(255, 150, 30, 1)'],
          [0.7, 'rgba(225, 70, 10, 0.95)'],
          [1, 'rgba(150, 30, 5, 0)'],
        ]);
        // The hot core.
        const core = g.createRadialGradient(32, 30, 0, 32, 30, 18);
        core.addColorStop(0, 'rgba(255, 255, 220, 1)');
        core.addColorStop(0.45, 'rgba(255, 225, 90, 0.95)');
        core.addColorStop(1, 'rgba(255, 170, 40, 0)');
        g.fillStyle = core;
        g.fillRect(0, 0, 64, 64);
      }),
    );
  }

  public smoke(): TextureEntry {
    return this.cached('smoke', () =>
      this.draw(64, 64, (g) => {
        this.billow(g, 64, 99, [
          [0, 'rgba(48, 44, 42, 0.95)'],
          [0.6, 'rgba(62, 58, 56, 0.75)'],
          [1, 'rgba(80, 76, 74, 0)'],
        ]);
      }),
    );
  }

  public debris(variant: number): TextureEntry {
    const v = variant % 3;
    return this.cached(`debris:${v}`, () => {
      // 0: a rotor blade, 1: a jagged pale panel of the hull, 2: a dark chunk.
      const [w, h] = v === 0 ? [20, 4] : [12, 10];
      return this.draw(w, h, (g) => {
        g.lineJoin = 'round';
        g.strokeStyle = 'rgba(20, 18, 16, 0.9)';
        g.lineWidth = 1;
        g.beginPath();
        if (v === 0) {
          g.rect(1, 1, w - 2, h - 2);
          g.fillStyle = '#3a3a3a';
        } else {
          const pts = v === 1 ? [[1, 3], [6, 1], [11, 2], [10, 7], [7, 9], [2, 8]] : [[2, 1], [9, 2], [11, 6], [6, 9], [1, 7]];
          g.moveTo(pts[0][0], pts[0][1]);
          for (const [x, y] of pts.slice(1)) g.lineTo(x, y);
          g.closePath();
          g.fillStyle = v === 1 ? '#d6d2ca' : '#2b2826';
        }
        g.fill();
        g.stroke();
      });
    });
  }

  public droplet(): TextureEntry {
    return this.cached('droplet', () =>
      this.draw(8, 8, (g) => {
        const grad = g.createRadialGradient(4, 4, 0, 4, 4, 4);
        grad.addColorStop(0, 'rgba(255, 255, 255, 1)');
        grad.addColorStop(0.6, 'rgba(235, 245, 255, 0.9)');
        grad.addColorStop(1, 'rgba(220, 235, 255, 0)');
        g.fillStyle = grad;
        g.fillRect(0, 0, 8, 8);
      }),
    );
  }

  /** Soft dark ellipse where something meets the ground; `half`: only its lower half. */
  public contactShade(half: boolean): TextureEntry {
    return this.cached(`contact:${half}`, () =>
      this.draw(64, half ? 8 : 16, (g) => {
        g.translate(32, half ? 0 : 8);
        g.scale(1, 0.25);
        const grad = g.createRadialGradient(0, 0, 0, 0, 0, 32);
        grad.addColorStop(0, 'rgba(12, 10, 16, 1)');
        grad.addColorStop(0.6, 'rgba(12, 10, 16, 0.7)');
        grad.addColorStop(1, 'rgba(12, 10, 16, 0)');
        g.fillStyle = grad;
        g.fillRect(-32, -32, 64, 64);
      }),
    );
  }

  /** Broken white water along a hull; the variants are crossfaded so it churns. */
  public foam(variant: number): TextureEntry {
    return this.cached(`foam:${variant}`, () =>
      this.draw(128, 12, (g) => {
        let a = 101 + variant * 977;
        const rnd = () => {
          a = (a * 16807) % 2147483647;
          return a / 2147483647;
        };
        for (let i = 0; i < 260; i++) {
          const u = rnd() * 2 - 1;
          const x = 64 + u * 60;
          const r = 0.5 + rnd() * rnd() * 2.6;
          // Thick along the hull, only flecks further out and at the ends.
          const y = 5 + (rnd() + rnd() - 1) * 4.6 * (1 - 0.5 * u * u);
          g.fillStyle = `rgba(240, 250, 252, ${(0.25 + 0.5 * rnd()) * (1 - u ** 6)})`;
          g.beginPath();
          g.ellipse(x, y, r * 2.4, r * 0.55, (rnd() - 0.5) * 0.3, 0, Math.PI * 2);
          g.fill();
        }
      }),
    );
  }

  /** Air on the horizon: a band of colour that fades up into the sky and down into the ground. */
  public haze(color: string): TextureEntry {
    return this.cached(`haze:${color}`, () =>
      this.draw(8, 80, (g) => {
        const grad = g.createLinearGradient(0, 0, 0, 80);
        for (const [o, alpha] of [[0, 0], [0.2, 0.12], [0.38, 0.5], [0.5, 1], [0.6, 0.5], [0.75, 0.12], [1, 0]] as const) {
          grad.addColorStop(o, `${color}${Math.round(alpha * 255).toString(16).padStart(2, '0')}`);
        }
        g.fillStyle = grad;
        g.fillRect(0, 0, 8, 80);
      }),
    );
  }

  private cached(key: string, make: () => TextureEntry): TextureEntry {
    let tex = this.misc.get(key);
    if (!tex) {
      tex = make();
      this.misc.set(key, tex);
    }
    return tex;
  }

  public edge(side: 'top' | 'bottom' | 'left' | 'right'): TextureEntry {
    return this.cached(`edge:${side}`, () => {
      const vertical = side === 'top' || side === 'bottom';
      const [w, h] = vertical ? [16, 64] : [64, 16];
      return this.draw(w, h, (g) => {
        const grad =
          side === 'top' ? g.createLinearGradient(0, 0, 0, h)
          : side === 'bottom' ? g.createLinearGradient(0, h, 0, 0)
          : side === 'left' ? g.createLinearGradient(0, 0, w, 0)
          : g.createLinearGradient(w, 0, 0, 0);
        grad.addColorStop(0, 'rgba(230, 20, 20, 0.95)');
        grad.addColorStop(0.45, 'rgba(230, 20, 20, 0.35)');
        grad.addColorStop(1, 'rgba(230, 20, 20, 0)');
        g.fillStyle = grad;
        g.fillRect(0, 0, w, h);
      }, false);
    });
  }

  public solid(color: string): TextureEntry {
    return this.cached(`solid:${color}`, () =>
      this.draw(4, 4, (g) => {
        g.fillStyle = color;
        g.fillRect(0, 0, 4, 4);
      }, false),
    );
  }

  public label(text: string, color: string): TextureEntry {
    return this.cached(`label:${color}:${text}`, () => {
      const font = `700 20px "${AGENCY_SUBSTITUTE}", "Agency FB", sans-serif`;
      const m = document.createElement('canvas').getContext('2d')!;
      m.font = font;
      const w = Math.ceil(m.measureText(text).width) + 8;
      return this.draw(w, 24, (g) => {
        g.font = font;
        g.textAlign = 'center';
        g.textBaseline = 'middle';
        g.lineJoin = 'round';
        g.strokeStyle = 'rgba(10, 30, 60, 0.85)';
        g.lineWidth = 4;
        g.strokeText(text, w / 2, 13);
        g.fillStyle = color;
        g.fillText(text, w / 2, 13);
      });
    });
  }
}
