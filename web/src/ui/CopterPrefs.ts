/**
 * Which helicopter the player flies: the original HH-65 Dolphin of the US Coast Guard, or
 * the AW139 of the Piedmont air ambulance (Elisoccorso 118 Piemonte), in its yellow livery or
 * the earlier white one with the green cheat line, or the AW139 of the Italian fire service
 * (Vigili del Fuoco), or in the colours of the Netherlands Coastguard, all drawn from the 3D
 * model in scripts/build_aw139_model.py. An AW139's frames replace the player helicopter's 42 frames
 * (see skins.json in the game assets); everything else in the game stays the same.
 */
export type CopterId = 'hh65' | 'aw139' | 'aw139w' | 'aw139vf' | 'aw139nl';

/**
 * The AW139 frames are rendered, like the HH-65's, to fill the original helicopter's box from
 * nose to tail rotor, but the real AW139 is bigger (fuselage 13.77 m against the HH-65's
 * 11.6 m, rotor 13.8 m against 11.9 m). So its frames are drawn larger around the rotor mast;
 * only the picture grows, the collision box stays the original one. 1.24 is the true scale.
 */
const AW139_DRAW_SCALE = 1.12;

/**
 * label: the options button (Italian); menuLabel: the game's own pause menu (English);
 * drawScale: how much larger than the original frames the helicopter is drawn.
 */
export const COPTERS: readonly { id: CopterId; label: string; menuLabel: string; drawScale: number }[] = [
  { id: 'hh65', label: 'HH-65', menuLabel: 'HH-65', drawScale: 1 },
  { id: 'aw139', label: 'AW139 yellow', menuLabel: 'AW139 YELLOW', drawScale: AW139_DRAW_SCALE },
  { id: 'aw139w', label: 'AW139 white', menuLabel: 'AW139 WHITE', drawScale: AW139_DRAW_SCALE },
  { id: 'aw139vf', label: 'AW139 Fire Service', menuLabel: 'AW139 FIRE SERVICE', drawScale: AW139_DRAW_SCALE },
  { id: 'aw139nl', label: 'AW139 Dutch SAR', menuLabel: 'AW139 DUTCH SAR', drawScale: AW139_DRAW_SCALE },
];

/** The original engine loop, cast member 7 "copterengine", started when a level begins. */
export const ENGINE_SOUND_MEMBER = 7;

/**
 * Each helicopter's own engine/rotor loop, made by scripts/make_rotor_sound.py: the AW139 with
 * five blades and a conventional tail rotor, the HH-65 recreated with four blades and its
 * fenestron's whine (same beat as the original loop, which it replaces).
 */
export function copterEngineSound(id: CopterId): string {
  return id === 'hh65' ? 'audio/hh65-rotor.wav' : 'audio/aw139-rotor.wav';
}

const COPTER_KEY = 'rc_copter';

function isCopter(v: string | null | undefined): v is CopterId {
  return COPTERS.some((c) => c.id === v);
}

export function copterLabel(id: CopterId): string {
  return COPTERS.find((c) => c.id === id)?.label ?? id;
}

export function copterDrawScale(id: CopterId): number {
  return COPTERS.find((c) => c.id === id)?.drawScale ?? 1;
}

export function copterMenuLabel(id: CopterId): string {
  return COPTERS.find((c) => c.id === id)?.menuLabel ?? id.toUpperCase();
}

/** The next (dir 1) or previous (dir -1) helicopter, wrapping around. */
export function nextCopter(id: CopterId, dir: 1 | -1 = 1): CopterId {
  const i = COPTERS.findIndex((c) => c.id === id);
  return COPTERS[(i + dir + COPTERS.length) % COPTERS.length].id;
}

/** The saved choice, or ?copter=aw139 / aw139w / aw139vf / aw139nl in the address; HH-65 by default. */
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
