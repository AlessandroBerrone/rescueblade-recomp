import type { MovieGlobals } from './DirectorTypes.ts';
import { browserStorage } from './SaveData.ts';
import type { TickSnapshot } from './StatusCues.ts';

/** A short vibration: the pad's heavy and light motors (0..1) and how long, in milliseconds. */
export interface RumbleEffect {
  strong: number;
  weak: number;
  ms: number;
}

/** Damage in one tick from here on is a hit; less is scraping or burning, which goes on for many ticks. */
const HIT_DAMAGE = 3;

/**
 * What the player should feel in the hands after a level tick, if anything: the helicopter
 * blowing up, a hit, something hooked on the cable, someone brought to safety, the end.
 */
export function rumbleFor(before: TickSnapshot, g: MovieGlobals): RumbleEffect | null {
  if (g.gCopterWrecked && !before.wrecked) return { strong: 1, weak: 1, ms: 700 };
  if (g.gLevelResult === 'COMPLETE' && before.result !== 'COMPLETE') return { strong: 0.3, weak: 0.7, ms: 350 };
  const damage = g.gDamagePercent - before.damage;
  if (damage >= HIT_DAMAGE) {
    const k = Math.min(1, damage / 20);
    return { strong: 0.35 + 0.65 * k, weak: 0.3 + 0.4 * k, ms: Math.round(120 + 180 * k) };
  }
  if (damage > 0) return { strong: 0, weak: 0.3, ms: 60 };
  if (g.gCableItem !== 0 && before.cableItem === 0) return { strong: 0, weak: 0.6, ms: 90 };
  if (g.gRescueCount > before.rescued) return { strong: 0.15, weak: 0.5, ms: 140 };
  return null;
}

const RUMBLE_KEY = 'rc_rumble';

let enabled: boolean | null = null;

/** The VIBRATION setting: on unless the player turned it off. */
export function rumbleOn(): boolean {
  if (enabled === null) {
    try {
      enabled = browserStorage()?.getItem(RUMBLE_KEY) !== '0';
    } catch {
      enabled = true;
    }
  }
  return enabled;
}

export function setRumbleOn(on: boolean): void {
  enabled = on;
  try {
    browserStorage()?.setItem(RUMBLE_KEY, on ? '1' : '0');
  } catch {
    // Quota or private mode: the choice just isn't remembered.
  }
}

/** Vibrates the controller or the phone, whichever is being played with. */
export function playRumble(e: RumbleEffect, device: string, gamepad: Gamepad | null): void {
  if (!rumbleOn()) return;
  if (device === 'gamepad') {
    const motor = gamepad?.vibrationActuator;
    // Rejected when the pad has no motors, or by a newer effect: nothing to do either way.
    void motor?.playEffect?.('dual-rumble', { duration: e.ms, strongMagnitude: e.strong, weakMagnitude: e.weak })?.catch(() => undefined);
  } else if (device === 'touch' && Math.max(e.strong, e.weak) >= 0.5) {
    // Phones have one motor at one strength: only the clear events, and shorter.
    navigator.vibrate?.(Math.round(e.ms * 0.5));
  }
}
