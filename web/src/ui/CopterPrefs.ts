/**
 * Which helicopter the player flies: the original HH-65 Dolphin of the US Coast Guard, or
 * the AW139 of the Piedmont air ambulance (Elisoccorso 118 Piemonte), in its yellow livery or
 * the earlier white one with the green cheat line, or the AW139 of the Italian fire service
 * (Vigili del Fuoco), all drawn from the 3D model in scripts/build_aw139_model.py. An AW139's frames replace the player helicopter's 42 frames
 * (see skins.json in the game assets); everything else in the game stays the same.
 */
export type CopterId = 'hh65' | 'aw139' | 'aw139w' | 'aw139vf';

/** label: the options button (Italian); menuLabel: the game's own pause menu (English). */
export const COPTERS: readonly { id: CopterId; label: string; menuLabel: string }[] = [
  { id: 'hh65', label: 'HH-65', menuLabel: 'HH-65' },
  { id: 'aw139', label: 'AW139 giallo', menuLabel: 'AW139 YELLOW' },
  { id: 'aw139w', label: 'AW139 bianco', menuLabel: 'AW139 WHITE' },
  { id: 'aw139vf', label: 'AW139 Vigili del Fuoco', menuLabel: 'AW139 VIGILI DEL FUOCO' },
];

const COPTER_KEY = 'rc_copter';

function isCopter(v: string | null | undefined): v is CopterId {
  return COPTERS.some((c) => c.id === v);
}

export function copterLabel(id: CopterId): string {
  return COPTERS.find((c) => c.id === id)?.label ?? id;
}

export function copterMenuLabel(id: CopterId): string {
  return COPTERS.find((c) => c.id === id)?.menuLabel ?? id.toUpperCase();
}

/** The next (dir 1) or previous (dir -1) helicopter, wrapping around. */
export function nextCopter(id: CopterId, dir: 1 | -1 = 1): CopterId {
  const i = COPTERS.findIndex((c) => c.id === id);
  return COPTERS[(i + dir + COPTERS.length) % COPTERS.length].id;
}

/** The saved choice, or ?copter=aw139 / aw139w / aw139vf in the address; HH-65 by default. */
export function readCopter(): CopterId {
  if (typeof window === 'undefined') return 'hh65';
  const param = new URLSearchParams(window.location.search).get('copter');
  if (isCopter(param)) return param;
  try {
    const saved = window.localStorage.getItem(COPTER_KEY);
    return isCopter(saved) ? saved : 'hh65';
  } catch {
    return 'hh65';
  }
}

export function writeCopter(id: CopterId): void {
  try {
    window.localStorage.setItem(COPTER_KEY, id);
  } catch {
    // Private mode or blocked storage: the choice just isn't remembered.
  }
}
