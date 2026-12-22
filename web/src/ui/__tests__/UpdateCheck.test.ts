import { describe, expect, it } from 'vitest';
import { nextUpdateStep } from '../UpdateCheck.ts';

describe('nextUpdateStep', () => {
  it('reloads by itself only when the player is idle on a menu', () => {
    expect(nextUpdateStep('idle', false)).toBe('reload');
    expect(nextUpdateStep('menu', false)).toBe('wait');
  });

  it('never interrupts a mission: it asks', () => {
    expect(nextUpdateStep('busy', false)).toBe('ask');
  });

  it('does not reload in a loop when the update did not take', () => {
    expect(nextUpdateStep('idle', true)).toBe('ask');
    expect(nextUpdateStep('busy', true)).toBe('ask');
  });
});
