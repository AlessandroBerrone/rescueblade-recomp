import type { MovieGlobals } from './DirectorTypes.ts';
import type { TickSnapshot } from './StatusCues.ts';

/** 0 = none, 1 = bronze, 2 = silver, 3 = gold. */
export type Medal = 0 | 1 | 2 | 3;

export const MEDAL_NAMES: readonly string[] = ['', 'BRONZE', 'SILVER', 'GOLD'];

/** Damage (in % points, repairs not taken off) a "clean" mission may take: one seagull and a rough landing. */
export const CLEAN_DAMAGE = 25;

/** The "fast" target: the mission ends with at least a third of its time bonus left. */
const FAST_BONUS_LEFT = 1 / 3;

export interface MissionResult {
  /** Flight time, in ticks (30 a second). */
  ticks: number;
  targetTicks: number;
  /** All the damage taken, repaired or not, in % points. */
  damage: number;
  fast: boolean;
  clean: boolean;
  medal: Medal;
}

/**
 * How the mission in flight is going, for its medal (not in the original): bronze for
 * completing it, which already means everyone it asks for is safe, and one step up each for
 * being fast and for taking little damage.
 */
export class MissionStats {
  private ticks = 0;
  private damage = 0;
  private startBonus = 0;

  public reset(): void {
    this.ticks = 0;
    this.damage = 0;
    this.startBonus = 0;
  }

  /** After a level tick: `before` was taken before the behaviours ran. */
  public observe(before: TickSnapshot, g: MovieGlobals): void {
    if (before.result !== null) return;
    this.startBonus = Math.max(this.startBonus, before.timeBonus);
    this.damage += Math.max(0, g.gDamagePercent - before.damage);
    // The clock starts with the time bonus: when the first instructions fade out.
    if (this.ticks > 0 || g.gTimeBonus < before.timeBonus) this.ticks++;
  }

  public result(): MissionResult {
    const targetTicks = Math.floor(this.startBonus * (1 - FAST_BONUS_LEFT));
    const damage = Math.round(this.damage);
    const fast = this.ticks <= targetTicks;
    const clean = damage <= CLEAN_DAMAGE;
    return { ticks: this.ticks, targetTicks, damage, fast, clean, medal: (1 + Number(fast) + Number(clean)) as Medal };
  }
}
