/**
 * Smooth turning for the player helicopter. The original art has 21 headings from
 * nose-left (member 1) to nose-right (21), 9 degrees apart, and the game steps through them
 * one every two ticks: about 15 pictures a second, a visible jerk on any screen.
 *
 * The game keeps stepping its members exactly as before. Beside them the Copter behaviour
 * keeps `vars.heading`, a fractional member number that follows the real one with a soft
 * start and stop, and with "Motion: Smooth" the renderer draws the picture nearest to it,
 * from extra frames rendered every 2.25 degrees (scripts/render_copter_model.py --turn).
 * Without those frames (original graphics) the nearest original heading is drawn.
 */

export const HEADINGS = 21;
/** Extra pictures: each 9-degree step is split in this many. */
export const TURN_STEPS = 4;

/** Headings a tick: the game's own pace, one every two ticks. */
const TURN_RATE = 0.5;
/** Share of the remaining turn covered each tick: rounds off the start and the end of a turn. */
const EASE = 0.35;
const SETTLED = 0.02;

/** Follows the game's heading one tick at a time; one per helicopter. */
export class HeadingFollower {
  private steady: number;
  public heading: number;

  constructor(start: number) {
    this.steady = start;
    this.heading = start;
  }

  public tick(target: number): number {
    this.steady += Math.max(-TURN_RATE, Math.min(TURN_RATE, target - this.steady));
    this.heading += (this.steady - this.heading) * EASE;
    if (Math.abs(target - this.heading) < SETTLED) this.heading = target;
    return this.heading;
  }
}

export interface TurnFrame {
  /** The original frame nearest to the heading, in the same rotor pose as `member`. */
  member: number;
  /** Key of the in-between frame in LoadedGameBundle.copterTurn; null on an original heading. */
  key: string | null;
}

/** The picture for a fractional heading, keeping the rotor pose of the game's own member. */
export function turnFrame(heading: number, member: number): TurnFrame {
  const pose = member > HEADINGS ? 1 : 0;
  const last = (HEADINGS - 1) * TURN_STEPS;
  const step = Math.max(0, Math.min(last, Math.round((heading - 1) * TURN_STEPS)));
  const nearest = Math.round(step / TURN_STEPS) + 1 + pose * HEADINGS;
  return { member: nearest, key: step % TURN_STEPS === 0 ? null : turnKey(step, pose) };
}

/** Also the in-between frame's file name (without .webp). */
export function turnKey(step: number, pose: number): string {
  return `${pose === 0 ? 'a' : 'b'}${String(step).padStart(2, '0')}`;
}

/** Every in-between frame of a helicopter. */
export function turnKeys(): string[] {
  const keys: string[] = [];
  for (let pose = 0; pose < 2; pose++) {
    for (let step = 0; step < (HEADINGS - 1) * TURN_STEPS; step++) {
      if (step % TURN_STEPS !== 0) keys.push(turnKey(step, pose));
    }
  }
  return keys;
}
