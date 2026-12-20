import type { FxTextureSource } from '../runtime/FeedbackFx.ts';
import type { StatusTextureSource } from '../runtime/StatusCues.ts';
import { AGENCY_SUBSTITUTE } from './textFonts.ts';
import type { TextureEntry } from './types.ts';
import type { WebGL2StageRenderer } from './WebGL2StageRenderer.ts';

/** Drawn at this many pixels per stage pixel, so the cues stay crisp at any render scale. */
const SCALE = 4;

/** The textures of the gameplay cues (FeedbackFx), drawn once on canvases. */
export class FxTextures implements FxTextureSource, StatusTextureSource {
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
