/**
 * "Aggancio: Facile". In the original, a survivor checks for the cable guy only every
 * 5 ticks (on its animation step) and needs him inside a box the size of its own
 * sprite (about 12x14 px) on two checks in a row. On a bobbing ship with the spray
 * shoving the helicopter that window is very hard to hit (level 5).
 *
 * When this is on, survivors check every tick, grab on the first hit and use a box
 * EASY_GRAB_SCALE_X wider and EASY_GRAB_SCALE_Y taller. The cable must still be at
 * least half out and empty, as in the original. Off by default: "Originale" keeps the
 * Lingo rule untouched.
 */

const PREF_KEY = 'rc_easy_grab';

export const EASY_GRAB_SCALE_X = 1.5;
export const EASY_GRAB_SCALE_Y = 2;

let easy = false;

export function easyGrab(): boolean {
  return easy;
}

export function setEasyGrab(on: boolean): void {
  easy = on;
}

/** True when the cable guy is close enough to grab, by the easy rule. */
export function inEasyGrabBox(dx: number, dy: number, width: number, halfHeight: number): boolean {
  return dx < width * EASY_GRAB_SCALE_X && dy < halfHeight * EASY_GRAB_SCALE_Y;
}

export function readEasyGrabPref(): boolean {
  try {
    return localStorage.getItem(PREF_KEY) === '1';
  } catch {
    return false;
  }
}

export function writeEasyGrabPref(on: boolean): void {
  try {
    localStorage.setItem(PREF_KEY, on ? '1' : '0');
  } catch {
    // Storage blocked: the choice just isn't remembered.
  }
}
