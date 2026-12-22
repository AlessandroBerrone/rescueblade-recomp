import { describe, expect, it } from 'vitest';
import { fullscreenButtonFace } from '../FullscreenButton.ts';

describe('fullscreenButtonFace', () => {
  it('offers full screen in the window and the way out in full screen', () => {
    expect(fullscreenButtonFace(false).label).toBe('Full screen');
    expect(fullscreenButtonFace(true).label).toBe('Exit full screen');
    expect(fullscreenButtonFace(true).icon).not.toBe(fullscreenButtonFace(false).icon);
  });
});
