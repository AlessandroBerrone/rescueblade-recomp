import { DIRECTOR_INK, type RenderSprite, type TextureEntry } from '../render/types.ts';

/**
 * Visual cues for events the original only played a sound for (added for players with
 * the sound off):
 * - `wash`: the rotor's down-draught hits the water around a Bell Buoy, as long as the
 *   helicopter is in the spot that rocks it.
 * - `ring`: a Bell Buoy just rang: a bright ring spreads on the water and sound waves
 *   leave the bell.
 * - `points`: points scored at a spot, drawn rising and fading ("+100"). The movie has a
 *   FlyingPoints text member (Agency FB Bold, "100") and sets gFlyingPoints for it, but
 *   never puts it on the stage: this finishes that idea.
 */
export type FeedbackKind = 'wash' | 'ring' | 'points';

export interface FxTextureSource {
  /** A thin white ellipse outline (64x20), drawn centred on its reg point. */
  ripple(): TextureEntry;
  /** Two "((  ))" sound-wave arcs, centred on their reg point. */
  waves(): TextureEntry;
  /** Outlined "+N" lettering, centred on its reg point. */
  points(value: number): TextureEntry;
}

interface Effect {
  kind: 'wash' | 'burst' | 'waves' | 'points';
  x: number;
  y: number;
  prevX: number;
  prevY: number;
  age: number;
  life: number;
  value: number;
  /** Spawned during this tick at an already-scrolled position. */
  fresh: boolean;
}

/** Ticks (30 Hz) each effect lasts. */
const LIFE = { wash: 20, burst: 24, waves: 14, points: 36 } as const;

/** The water line: a Bell Buoy's loc is the bottom of its float (reg 16,55 of 32x64). */
const WATERLINE_DY = 4;
/** The bell hangs this far above the buoy's loc. */
const BELL_DY = -46;
const RIPPLE_ASPECT = 20 / 64;

export class FeedbackFx {
  private effects: Effect[] = [];

  public get count(): number {
    return this.effects.length;
  }

  public kinds(): string[] {
    return this.effects.map((e) => e.kind);
  }

  public clear(): void {
    this.effects = [];
  }

  public spawn(kind: FeedbackKind, x: number, y: number, value = 0): void {
    const add = (k: Effect['kind'], ex: number, ey: number, delay = 0) =>
      this.effects.push({ kind: k, x: ex, y: ey, prevX: ex, prevY: ey, age: -delay, life: LIFE[k], value, fresh: true });
    if (kind === 'wash') {
      add('wash', x, y + WATERLINE_DY);
    } else if (kind === 'ring') {
      add('burst', x, y + WATERLINE_DY);
      add('burst', x, y + WATERLINE_DY, 6);
      add('waves', x, y + BELL_DY);
      add('waves', x, y + BELL_DY, 7);
      add('waves', x, y + BELL_DY, 14);
    } else {
      add('points', x, y);
    }
  }

  /** One 30 Hz tick: everything drifts with the scrolling world (`dx`), ages, and expires. */
  public tick(dx: number): void {
    for (const e of this.effects) {
      e.prevX = e.x;
      e.prevY = e.y;
      if (!e.fresh) e.x += dx;
      e.fresh = false;
      if (e.kind === 'points' && e.age >= 0) e.y -= Math.max(0.4, 1.6 - e.age * 0.05);
      e.age++;
    }
    this.effects = this.effects.filter((e) => e.age < e.life);
  }

  /** `alpha`: how far the display is between the last two ticks (Fluido motion). */
  public sprites(tex: FxTextureSource, alpha = 1): RenderSprite[] {
    const out: RenderSprite[] = [];
    let n = 0;
    for (const e of this.effects) {
      if (e.age < 0) continue;
      const x = e.prevX + (e.x - e.prevX) * alpha;
      const y = e.prevY + (e.y - e.prevY) * alpha;
      const t = Math.min(1, (e.age + alpha) / e.life);
      const base = { rotation: 0, flipH: false, flipV: false, quad: null, spriteNum: 3000 + n++ };
      if (e.kind === 'wash') {
        // Spreads from the float outwards.
        // Starts just outside the float, so the buoy does not hide it.
        const w = 34 + 56 * t;
        out.push({ ...base, texture: tex.ripple(), locH: x, locV: y, width: w, height: w * RIPPLE_ASPECT, locZ: 49, blend: Math.round(100 * (1 - t * t)), ink: DIRECTOR_INK.COPY });
      } else if (e.kind === 'burst') {
        const w = 24 + 96 * Math.sqrt(t);
        out.push({ ...base, texture: tex.ripple(), locH: x, locV: y, width: w, height: w * RIPPLE_ASPECT, locZ: 49, blend: Math.round(100 * (1 - t)), ink: DIRECTOR_INK.COPY });
      } else if (e.kind === 'waves') {
        const w = 30 + 44 * t;
        out.push({ ...base, texture: tex.waves(), locH: x, locV: y, width: w, height: w * 0.6, locZ: 51, blend: Math.round(100 * (1 - t * t)), ink: DIRECTOR_INK.COPY });
      } else {
        const p = tex.points(e.value);
        // Pops in slightly larger, then holds; fades over the last third.
        const s = e.age < 4 ? 1.35 - 0.35 * ((e.age + alpha) / 4) : 1;
        const fade = t < 0.66 ? 1 : 1 - (t - 0.66) / 0.34;
        out.push({ ...base, texture: p, locH: x, locV: y, width: p.width * s, height: p.height * s, locZ: 105, blend: Math.round(100 * fade), ink: DIRECTOR_INK.COPY });
      }
    }
    return out;
  }
}
