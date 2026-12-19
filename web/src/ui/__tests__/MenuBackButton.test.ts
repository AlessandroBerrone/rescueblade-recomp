import { describe, expect, it } from 'vitest';
import { insideBackButton, sectionLabel } from '../MenuBackButton.ts';

describe('menu back button', () => {
  const labels = [
    { frame: 4, label: 'StartScreen' },
    { frame: 9, label: 'MenuScreen' },
    { frame: 11, label: 'Submitting' },
  ];

  it('finds the score section a frame belongs to', () => {
    expect(sectionLabel(labels, 2)).toBeNull();
    expect(sectionLabel(labels, 5)).toBe('StartScreen');
    expect(sectionLabel(labels, 10)).toBe('MenuScreen');
    expect(sectionLabel(labels, 11)).toBe('Submitting');
  });

  it('is hit only in the top-left corner', () => {
    expect(insideBackButton(20, 15)).toBe(true);
    expect(insideBackButton(300, 15)).toBe(false);
    expect(insideBackButton(20, 200)).toBe(false);
  });
});
