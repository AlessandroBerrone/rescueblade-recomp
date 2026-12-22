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
 * - `explosion`: not in the original, where a wrecked helicopter (damage 100%) just drops
 *   and lies there. Alessandro asked for it to blow up where it hits: a flash, fireballs
 *   turning into black smoke, flying wreckage and a shock ring on the ground (`value` 1:
 *   on the sea, with a spray of water instead), then the wreck smoulders until the level
 *   restarts.
 */
export type FeedbackKind = 'wash' | 'ring' | 'points' | 'explosion';

export interface FxTextureSource {
  /** A thin white ellipse outline (64x20), drawn centred on its reg point. */
  ripple(): TextureEntry;
  /** Two "((  ))" sound-wave arcs, centred on their reg point. */
  waves(): TextureEntry;
  /** Outlined "+N" lettering, centred on its reg point. */
  points(value: number): TextureEntry;
  /** A soft white-yellow glow (centred). */
  glow(): TextureEntry;
  /** A billowing orange fireball with a hot core (centred). */
  fireball(): TextureEntry;
  /** A dark, lumpy smoke puff (centred). */
  smoke(): TextureEntry;
  /** A jagged scrap of wreckage, `variant` 0..2 (centred). */
  debris(variant: number): TextureEntry;
  /** A white water droplet (centred). */
  droplet(): TextureEntry;
}

type ParticleKind = 'flash' | 'fire' | 'smoke' | 'debris' | 'shock' | 'drop' | 'wreck';

interface Effect {
  kind: 'wash' | 'burst' | 'waves' | 'points' | ParticleKind;
  x: number;
  y: number;
  prevX: number;
  prevY: number;
  age: number;
  life: number;
  value: number;
  /** Spawned during this tick at an already-scrolled position. */
  fresh: boolean;
  // Explosion particles only.
  vx: number;
  vy: number;
  /** Gravity (positive pulls down), stage pixels per tick². */
  ay: number;
  /** Size at the start and at the end of its life. */
  size0: number;
  size1: number;
  rot: number;
  prevRot: number;
  spin: number;
  variant: number;
}

/** Ticks (30 Hz) each effect lasts. */
const LIFE = { wash: 20, burst: 24, waves: 14, points: 36, flash: 9, fire: 22, smoke: 70, debris: 40, shock: 14, drop: 32, wreck: 170 } as const;

/** Explosion layers: fire over the wreckage over the smoke, all above the helicopter (100). */
const Z = { smoke: 104, debris: 106, drop: 106, fire: 108, flash: 109, shock: 103 } as const;

/** A small seeded random generator, so an explosion looks the same in tests. */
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

/** The water line: a Bell Buoy's loc is the bottom of its float (reg 16,55 of 32x64). */
const WATERLINE_DY = 4;
/** The bell hangs this far above the buoy's loc. */
const BELL_DY = -46;
const RIPPLE_ASPECT = 20 / 64;

export class FeedbackFx {
  private effects: Effect[] = [];
  private rand = mulberry32(1);

  public get count(): number {
    return this.effects.length;
  }

  public kinds(): string[] {
    return this.effects.map((e) => e.kind);
  }

  public clear(): void {
    this.effects = [];
    this.rand = mulberry32(1);
  }

  private add(k: Effect['kind'], x: number, y: number, opts: Partial<Effect> = {}): Effect {
    const e: Effect = {
      kind: k, x, y, prevX: x, prevY: y, age: 0, life: LIFE[k], value: 0, fresh: true,
      vx: 0, vy: 0, ay: 0, size0: 1, size1: 1, rot: 0, prevRot: 0, spin: 0, variant: 0, ...opts,
    };
    e.prevX = e.x;
    e.prevY = e.y;
    e.prevRot = e.rot;
    this.effects.push(e);
    return e;
  }

  private puff(x: number, y: number, delay: number, scale = 1): void {
    const r = this.rand;
    this.add('smoke', x + (r() - 0.5) * 10, y + (r() - 0.5) * 6, {
      age: -delay, vx: (r() - 0.5) * 0.5, vy: -0.5 - r() * 0.6, ay: -0.004,
      size0: (14 + r() * 10) * scale, size1: (44 + r() * 26) * scale,
      rot: r() * 360, spin: (r() - 0.5) * 2, life: LIFE.smoke - Math.floor(r() * 20),
    });
  }

  private explode(x: number, y: number, onWater: boolean): void {
    const r = this.rand;
    this.add('flash', x, y, { size0: 70, size1: 150 });
    this.add('shock', x, y + 10, { size0: 30, size1: 190 });
    // Fireballs: a big one at the wreck, then a ring of smaller ones bursting outwards,
    // each leaving a puff of black smoke as it burns out.
    for (let i = 0; i < 9; i++) {
      const a = r() * Math.PI * 2;
      const d = i === 0 ? 0 : 6 + r() * 16;
      const delay = i === 0 ? 0 : Math.floor(r() * 7);
      const fx = x + Math.cos(a) * d;
      const fy = y + Math.sin(a) * d * 0.7 - (i === 0 ? 4 : 0);
      const big = i === 0 ? 1.4 : 0.7 + r() * 0.5;
      this.add('fire', fx, fy, {
        age: -delay, vx: Math.cos(a) * (0.6 + r()), vy: -0.6 - r() * 1.2 + Math.sin(a) * 0.5, ay: -0.03,
        size0: 18 * big, size1: 52 * big, rot: r() * 360, spin: (r() - 0.5) * 6, life: LIFE.fire - Math.floor(r() * 6),
      });
      this.puff(fx, fy - 6, delay + 10 + Math.floor(r() * 6), big);
    }
    // Wreckage flying out, mostly upwards; rotor blades are the long thin scraps.
    for (let i = 0; i < 12; i++) {
      const a = -Math.PI * (0.1 + r() * 0.8);
      const v = 3 + r() * 5;
      this.add('debris', x + (r() - 0.5) * 12, y - 2, {
        vx: Math.cos(a) * v * 1.2, vy: Math.sin(a) * v, ay: 0.32,
        size0: 5 + r() * 5, size1: 5 + r() * 5, rot: r() * 360, spin: (r() - 0.5) * 40,
        variant: i % 3, life: LIFE.debris - Math.floor(r() * 12),
      });
    }
    if (onWater) {
      // A column of spray thrown up from the sea.
      for (let i = 0; i < 26; i++) {
        const a = -Math.PI / 2 + (r() - 0.5) * 1.3;
        const v = 3 + r() * 6;
        const s = 3 + r() * 4;
        this.add('drop', x + (r() - 0.5) * 24, y + 8, {
          age: -Math.floor(r() * 5), vx: Math.cos(a) * v, vy: Math.sin(a) * v, ay: 0.36,
          size0: s, size1: s * 1.6, life: LIFE.drop - Math.floor(r() * 10),
        });
      }
    }
    // The wreck keeps burning and smoking (less on the sea) until the level restarts.
    this.add('wreck', x, y + 4, { value: onWater ? 1 : 0 });
  }

  public spawn(kind: FeedbackKind, x: number, y: number, value = 0): void {
    if (kind === 'explosion') {
      this.explode(x, y, value === 1);
      return;
    }
    const add = (k: Effect['kind'], ex: number, ey: number, delay = 0) => this.add(k, ex, ey, { age: -delay, value });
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
    const wrecks: Effect[] = [];
    for (const e of this.effects) {
      e.prevX = e.x;
      e.prevY = e.y;
      e.prevRot = e.rot;
      if (!e.fresh) e.x += dx;
      e.fresh = false;
      if (e.kind === 'points' && e.age >= 0) e.y -= Math.max(0.4, 1.6 - e.age * 0.05);
      if (e.age >= 0 && (e.vx !== 0 || e.vy !== 0 || e.ay !== 0)) {
        e.vy += e.ay;
        e.x += e.vx;
        e.y += e.vy;
        e.rot += e.spin;
        if (e.kind === 'fire' || e.kind === 'smoke') {
          e.vx *= 0.92;
          e.vy *= e.kind === 'fire' ? 0.9 : 0.97;
        }
      }
      if (e.kind === 'wreck') wrecks.push(e);
      e.age++;
    }
    for (const w of wrecks) {
      const onWater = w.value === 1;
      const every = onWater ? 9 : 5;
      if (w.age > 14 && w.age % every === 0) this.puff(w.x, w.y - 4, 0, onWater ? 0.6 : 0.8);
      if (!onWater && w.age > 6 && w.age % 4 === 0) {
        // Small flames licking up from the wreck.
        const r = this.rand;
        this.add('fire', w.x + (r() - 0.5) * 22, w.y, {
          vy: -0.7 - r() * 0.5, ay: -0.02, size0: 8 + r() * 5, size1: 16 + r() * 8,
          rot: r() * 360, spin: (r() - 0.5) * 6, life: 12 + Math.floor(r() * 6),
        });
      }
    }
    // Everything spawned this tick already sits at the scrolled position.
    for (const e of this.effects) if (e.age === 0) e.fresh = false;
    this.effects = this.effects.filter((e) => e.age < e.life);
  }

  /** `alpha`: how far the display is between the last two ticks (Smooth motion). */
  public sprites(tex: FxTextureSource, alpha = 1): RenderSprite[] {
    const out: RenderSprite[] = [];
    let n = 0;
    for (const e of this.effects) {
      if (e.age < 0) continue;
      const x = e.prevX + (e.x - e.prevX) * alpha;
      const y = e.prevY + (e.y - e.prevY) * alpha;
      const t = Math.min(1, (e.age + alpha) / e.life);
      const base = { rotation: 0, flipH: false, flipV: false, quad: null, spriteNum: 3000 + n++ };
      const size = e.size0 + (e.size1 - e.size0) * t;
      const rotation = e.prevRot + (e.rot - e.prevRot) * alpha;
      if (e.kind === 'wreck') {
        n--;
        continue;
      } else if (e.kind === 'flash') {
        const g = tex.glow();
        out.push({ ...base, texture: g, locH: x, locV: y, width: size, height: size, locZ: Z.flash, blend: Math.round(100 * (1 - t) * (1 - t)), ink: DIRECTOR_INK.ADD, glow: 1 });
      } else if (e.kind === 'shock') {
        const w = e.size0 + (e.size1 - e.size0) * Math.sqrt(t);
        out.push({ ...base, texture: tex.ripple(), locH: x, locV: y, width: w, height: w * RIPPLE_ASPECT, locZ: Z.shock, blend: Math.round(90 * (1 - t)), ink: DIRECTOR_INK.COPY });
      } else if (e.kind === 'fire') {
        // Swells fast, then shrinks a little as it burns out and fades.
        const s = e.size0 + (e.size1 - e.size0) * Math.sqrt(t) * (t > 0.7 ? 1 - (t - 0.7) : 1);
        out.push({ ...base, rotation, texture: tex.fireball(), locH: x, locV: y, width: s, height: s, locZ: Z.fire, blend: Math.round(100 * (t < 0.55 ? 1 : 1 - (t - 0.55) / 0.45)), ink: DIRECTOR_INK.COPY, glow: 1 });
      } else if (e.kind === 'smoke') {
        const s = e.size0 + (e.size1 - e.size0) * Math.sqrt(t);
        const fadeIn = Math.min(1, (e.age + alpha) / 5);
        out.push({ ...base, rotation, texture: tex.smoke(), locH: x, locV: y, width: s, height: s, locZ: Z.smoke, blend: Math.round(80 * fadeIn * (1 - t)), ink: DIRECTOR_INK.COPY });
      } else if (e.kind === 'debris') {
        const d = tex.debris(e.variant);
        const k = size / Math.max(d.width, d.height);
        out.push({ ...base, rotation, texture: d, locH: x, locV: y, width: d.width * k, height: d.height * k, locZ: Z.debris, blend: Math.round(100 * (t < 0.8 ? 1 : (1 - t) / 0.2)), ink: DIRECTOR_INK.COPY });
      } else if (e.kind === 'drop') {
        out.push({ ...base, texture: tex.droplet(), locH: x, locV: y, width: size, height: size, locZ: Z.drop, blend: Math.round(95 * (t < 0.6 ? 1 : (1 - t) / 0.4)), ink: DIRECTOR_INK.COPY });
      } else if (e.kind === 'wash') {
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
