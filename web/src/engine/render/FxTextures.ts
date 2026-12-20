import type { FxTextureSource } from '../runtime/FeedbackFx.ts';
import { AGENCY_SUBSTITUTE } from './textFonts.ts';
import type { TextureEntry } from './types.ts';
import type { WebGL2StageRenderer } from './WebGL2StageRenderer.ts';

/** Drawn at this many pixels per stage pixel, so the cues stay crisp at any render scale. */
const SCALE = 4;

/** The textures of the gameplay cues (FeedbackFx), drawn once on canvases. */
export class FxTextures implements FxTextureSource {
  private rippleTex: TextureEntry | null = null;
  private wavesTex: TextureEntry | null = null;
  private readonly pointsTex = new Map<number, TextureEntry>();

  constructor(private readonly renderer: WebGL2StageRenderer) {}

  private draw(w: number, h: number, paint: (g: CanvasRenderingContext2D) => void): TextureEntry {
    const c = document.createElement('canvas');
    c.width = w * SCALE;
    c.height = h * SCALE;
    const g = c.getContext('2d')!;
    g.scale(SCALE, SCALE);
    paint(g);
    return this.renderer.createImageTexture(c, w / 2, h / 2, true, { logicalWidth: w, logicalHeight: h });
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
}
