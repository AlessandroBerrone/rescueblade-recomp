import { browserStorage } from './SaveData.ts';

/**
 * "Sblocca tutti i livelli": a player setting that opens every level on the choose-level
 * menu without touching the saved progress. Turned off, the menu goes back to the
 * levels the player has really earned. It is kept apart from the rc_pref_* progress,
 * so exporting or importing saves leaves it as it is.
 */
export const UNLOCK_ALL_KEY = 'rc_unlock_all';

let memoryValue = false;
const listeners = new Set<(on: boolean) => void>();

export function isUnlockAll(): boolean {
  const store = browserStorage();
  try {
    if (store) return store.getItem(UNLOCK_ALL_KEY) === '1';
  } catch {
    // fall through to the in-memory copy
  }
  return memoryValue;
}

export function setUnlockAll(on: boolean): void {
  memoryValue = on;
  const store = browserStorage();
  try {
    if (on) store?.setItem(UNLOCK_ALL_KEY, '1');
    else store?.removeItem(UNLOCK_ALL_KEY);
  } catch {
    // quota or privacy mode: keep the in-memory copy
  }
  for (const fn of listeners) fn(on);
}

export function onUnlockAllChange(fn: (on: boolean) => void): () => void {
  listeners.add(fn);
  return () => listeners.delete(fn);
}

/**
 * The lock-out tier the player has earned, by the game's own rule: levels 1-3 all
 * scored open 4-6, then 4-6 all scored open 7-9.
 */
export function earnedLockOut(levelScores: readonly number[]): '0' | '1' | '2' {
  const done = (i: number) => Boolean(levelScores[i]);
  if (!(done(0) && done(1) && done(2))) return '0';
  if (!(done(3) && done(4) && done(5))) return '1';
  return '2';
}

/** The tier the menu should show: everything while the setting is on, else gLockOut. */
export function effectiveLockOut(gLockOut: string): number {
  if (isUnlockAll()) return 2;
  return Number.parseInt(String(gLockOut), 10) || 0;
}
