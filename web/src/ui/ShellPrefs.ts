import { browserStorage } from '../engine/runtime/SaveData.ts';

/**
 * The settings that have no module of their own, kept in localStorage like the others
 * (rc_* keys, outside the save files). Where storage is blocked they just last until the
 * page closes.
 */
const HUD_KEY = 'rc_hud';
const LEVEL_FX_KEY = 'rc_level_fx';
const SOUND_KEY = 'rc_sound';
const VOLUME_KEY = 'rc_volume';
const DEADZONE_KEY = 'rc_deadzone';
const PRO_KEY = 'rc_pro_controls';
const SETUP_KEY = 'rc_setup_done';

function read(key: string): string | null {
  try {
    return browserStorage()?.getItem(key) ?? null;
  } catch {
    return null;
  }
}

function write(key: string, value: string): void {
  try {
    browserStorage()?.setItem(key, value);
  } catch {
    // Quota or private mode: the choice just isn't remembered.
  }
}

/** A whole number in min..max, or the default when nothing valid is saved. */
function readNumber(key: string, min: number, max: number, fallback: number): number {
  const raw = read(key);
  const v = raw === null || raw.trim() === '' ? Number.NaN : Number(raw);
  return Number.isFinite(v) && v >= min && v <= max ? Math.round(v) : fallback;
}

export const readHdHud = (): boolean => read(HUD_KEY) !== 'original';
export const writeHdHud = (hd: boolean): void => write(HUD_KEY, hd ? 'hd' : 'original');

/** Light, glow, moving skies and shadows in the levels (HD graphics only). */
export const readLevelFx = (): boolean => read(LEVEL_FX_KEY) !== '0';
export const writeLevelFx = (on: boolean): void => write(LEVEL_FX_KEY, on ? '1' : '0');

export const readSoundOn = (): boolean => read(SOUND_KEY) !== '0';
export const writeSoundOn = (on: boolean): void => write(SOUND_KEY, on ? '1' : '0');

/** Overall volume, 0..100. */
export const readVolume = (): number => readNumber(VOLUME_KEY, 0, 100, 80);
export const writeVolume = (v: number): void => write(VOLUME_KEY, String(v));

/** Gamepad stick dead zone in percent, 0..40. */
export const MAX_DEADZONE = 40;
export const readDeadzone = (): number => readNumber(DEADZONE_KEY, 0, MAX_DEADZONE, 15);
export const writeDeadzone = (v: number): void => write(DEADZONE_KEY, String(v));

/** Flight controls for both games; null until chosen here (each game's save then decides). */
export function readProControls(): boolean | null {
  const v = read(PRO_KEY);
  return v === '1' ? true : v === '0' ? false : null;
}
export const writeProControls = (pro: boolean): void => write(PRO_KEY, pro ? '1' : '0');

/** Whether the first-run setup has been finished or skipped. */
export const readSetupDone = (): boolean => read(SETUP_KEY) === '1';
export const writeSetupDone = (): void => write(SETUP_KEY, '1');
