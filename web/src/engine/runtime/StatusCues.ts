import { DIRECTOR_INK, type RenderSprite, type TextureEntry } from '../render/types.ts';
import type { MovieGlobals, SpriteInstance } from './DirectorTypes.ts';
import type { FeedbackFx } from './FeedbackFx.ts';
import { HURT_LIMIT } from './CableGuyCare.ts';

/**
 * Visual cues read from the game state after every tick, for events the original only
 * told the player through a sound:
 * - points scored anywhere ("getPoints" and friends) rise as "+N" over the helicopter;
 * - damage taken flashes the screen edges red, stronger for bigger hits;
 * - the cable guy's time in the sea (his sharkCounter: at 150 the shark, or the ice,
 *   gets him the next time he leaves the water) shows as an air bar over his head,
 *   also while he gets his breath back ("Cable Guy: Realistic", CableGuyCare.ts);
 * - with that option, his knocks on the ground show as a "HURT" bar above it;
 * - refuelling on the helipad shows "FUEL nn%" under the helicopter.
 */
export interface StatusTextureSource {
  /** Red fading from one stage edge inwards (reg 0,0). */
  edge(side: 'top' | 'bottom' | 'left' | 'right'): TextureEntry;
  /** A plain colour square (reg 0,0). */
  solid(color: string): TextureEntry;
  /** Small outlined lettering, centred on its reg point. */
  label(text: string, color: string): TextureEntry;
}

export interface TickSnapshot {
  score: number;
  damage: number;
  fuel: number;
  result: string | null;
  timeBonus: number;
  cableItem: number;
  rescued: number;
  wrecked: boolean;
}

/** At this sharkCounter the cable guy is lost (CableGuy / SubmarineCableGuy). */
export const SHARK_LIMIT = 150;

export function snapshot(g: MovieGlobals): TickSnapshot {
  return {
    score: g.gScore,
    damage: g.gDamagePercent,
    fuel: g.gfuelPercent,
    result: g.gLevelResult,
    timeBonus: g.gTimeBonus,
    cableItem: g.gCableItem,
    rescued: g.gRescueCount,
    wrecked: g.gCopterWrecked,
  };
}

const EDGE = 44;

export class StatusCues {
  private prevScoreDelta = 0;
  private prevDamageDelta = 0;
  /** 0..1, decays every tick. */
  private flash = 0;
  private prevFlash = 0;
  private shark = 0;
  /** Ticks the air bar stays up after the counter last changed. */
  private airShow = 0;
  private hurt = 0;
  /** Ticks the hurt bar stays up after he was last knocked. */
  private hurtShow = 0;
  private refuelShow = 0;
  private fuel = 0;
  /** Set when a behaviour already showed its own "+N" this tick (buoys, helipads). */
  public pointsShown = false;

  public reset(): void {
    this.prevScoreDelta = 0;
    this.prevDamageDelta = 0;
    this.flash = 0;
    this.prevFlash = 0;
    this.shark = 0;
    this.airShow = 0;
    this.hurt = 0;
    this.hurtShow = 0;
    this.refuelShow = 0;
    this.pointsShown = false;
  }

  /** After a level tick: `before` was taken before the behaviours ran. */
  public observe(before: TickSnapshot, g: MovieGlobals, fx: FeedbackFx, copter: SpriteInstance, cableGuy?: SpriteInstance): void {
    // Points: one "+N" per scoring event. Scores that trickle in every tick (Bermuda's
    // photos) show only their first tick; the mission's time bonus has its own screen.
    const ds = g.gScore - before.score;
    const completed = before.result !== 'COMPLETE' && g.gLevelResult === 'COMPLETE';
    if (ds >= 10 && !completed && !this.pointsShown && this.prevScoreDelta <= 0) {
      fx.spawn('points', copter.locH, copter.locV - 34, Math.round(ds));
    }
    this.prevScoreDelta = ds;
    this.pointsShown = false;

    // Damage: a fresh hit flashes at least a little; constant scraping or burning
    // (+1 a tick) settles at a steady glow, a seagull (+20) flashes fully.
    const dd = g.gDamagePercent - before.damage;
    this.prevFlash = this.flash;
    this.flash *= 0.85;
    if (dd > 0) this.flash = Math.min(1, this.flash + dd * 0.05 + (this.prevDamageDelta <= 0 ? 0.25 : 0));
    this.prevDamageDelta = dd;

    // The cable guy's time under water.
    const sc = Number(cableGuy?.vars.sharkCounter ?? 0);
    if (sc !== this.shark) this.airShow = 45;
    else if (this.airShow > 0) this.airShow--;
    this.shark = sc;

    // His knocks on the ground.
    const hurt = Number(cableGuy?.vars.hurt ?? 0);
    if (hurt > this.hurt) this.hurtShow = 75;
    else if (this.hurtShow > 0) this.hurtShow--;
    this.hurt = hurt;

    // Refuelling: the helipad adds 0.8% a tick (a fuel can jumps to 100: that is a "+10").
    const df = g.gfuelPercent - before.fuel;
    if (df > 0 && df < 5) this.refuelShow = 20;
    else if (this.refuelShow > 0) this.refuelShow--;
    this.fuel = g.gfuelPercent;
  }

  public get active(): boolean {
    return this.flash > 0.01 || this.airShow > 0 || this.hurtShow > 0 || this.refuelShow > 0;
  }

  /** `at(num)`: where sprite `num` is drawn this display frame. */
  public sprites(tex: StatusTextureSource, at: (num: number) => { x: number; y: number } | null, alpha = 1, tick = 0): RenderSprite[] {
    const out: RenderSprite[] = [];
    const base = { rotation: 0, flipH: false, flipV: false, quad: null, ink: DIRECTOR_INK.COPY };
    let n = 0;
    const push = (s: Omit<RenderSprite, 'spriteNum' | 'rotation' | 'flipH' | 'flipV' | 'quad' | 'ink'> & { hud?: boolean }) =>
      out.push({ ...base, ...s, spriteNum: 3500 + n++ });

    const flash = this.prevFlash + (this.flash - this.prevFlash) * alpha;
    if (flash > 0.01) {
      const blend = Math.round(Math.min(1, flash) * 75);
      // Top and bottom are full-width backdrops (carried out to a widened screen);
      // the sides are pinned to the screen's edges.
      push({ texture: tex.edge('top'), locH: 0, locV: 0, width: 512, height: EDGE, locZ: 940, blend });
      push({ texture: tex.edge('bottom'), locH: 0, locV: 330 - EDGE, width: 512, height: EDGE, locZ: 940, blend });
      push({ texture: tex.edge('left'), locH: 0, locV: 0, width: EDGE, height: 330, locZ: 940, blend, hud: true });
      push({ texture: tex.edge('right'), locH: 512 - EDGE, locV: 0, width: EDGE, height: 330, locZ: 940, blend, hud: true });
    }

    const guy = this.airShow > 0 || this.hurtShow > 0 ? at(6) : null;
    if (guy) {
      const w = 30;
      const x = guy.x - w / 2;
      let y = guy.y - 30;
      const bar = (name: string, labelColor: string, fill: number, color: string, blink: boolean, shown: number) => {
        const fade = Math.min(1, shown / 10);
        const label = tex.label(name, labelColor);
        push({ texture: label, locH: x - 3 - label.width * 0.25, locV: y + 2.5, width: label.width * 0.5, height: label.height * 0.5, locZ: 960, blend: Math.round(100 * fade) });
        push({ texture: tex.solid('#0b1a2e'), locH: x - 1, locV: y - 1, width: w + 2, height: 7, locZ: 960, blend: Math.round(85 * fade) });
        if (fill > 0 && !blink) {
          push({ texture: tex.solid(color), locH: x, locV: y, width: w * fill, height: 5, locZ: 961, blend: Math.round(100 * fade) });
        }
        y -= 10;
      };
      if (this.airShow > 0) {
        const left = Math.max(0, 1 - this.shark / SHARK_LIMIT);
        const color = left > 0.5 ? '#3ddc5a' : left > 0.25 ? '#ffd23a' : '#ff3b30';
        // Blinks when nearly out of air.
        bar('AIR', '#ffffff', left, color, left <= 0.25 && tick % 10 < 4, this.airShow);
      }
      if (this.hurtShow > 0) {
        // Fills up as he takes knocks, like the helicopter's DAMAGE gauge.
        const taken = Math.min(1, this.hurt / HURT_LIMIT);
        const color = taken < 0.5 ? '#ffd23a' : taken < 0.75 ? '#ff8a1f' : '#ff3b30';
        bar('HURT', '#ffb4ae', taken, color, taken >= 0.75 && tick % 10 < 4, this.hurtShow);
      }
    }

    const copter = this.refuelShow > 0 ? at(4) : null;
    if (copter) {
      // Under the helicopter: "+N" rises above it, and on the helipad both can show.
      const label = tex.label(`FUEL ${Math.min(100, Math.floor(this.fuel))}%`, '#5cff7a');
      const fade = Math.min(1, this.refuelShow / 8);
      push({ texture: label, locH: copter.x, locV: copter.y + 26, width: label.width * 0.6, height: label.height * 0.6, locZ: 960, blend: Math.round(100 * fade) });
    }
    return out;
  }
}
