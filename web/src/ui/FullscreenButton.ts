/**
 * Desktop: a full screen button that is always in view. In the window it sits in the title
 * row, outside the picture; in full screen it moves onto the picture, under the fuel gauge.
 * (Phones have their own ⛶, see TouchControls.ts.)
 */

const svg = (d: string) =>
  `<svg viewBox="0 0 16 16" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="${d}"/></svg>`;
const ENTER_ICON = svg('M2 6V2h4M10 2h4v4M14 10v4h-4M6 14H2v-4');
const EXIT_ICON = svg('M6 2v4H2M14 6h-4V2M10 14v-4h4M2 10h4v4');

/** What the button shows and does next, by the current state. */
export function fullscreenButtonFace(on: boolean): { icon: string; label: string } {
  return on ? { icon: EXIT_ICON, label: 'Exit full screen' } : { icon: ENTER_ICON, label: 'Full screen' };
}

export class FullscreenButton {
  private readonly el: HTMLButtonElement;

  constructor(
    private readonly windowHost: HTMLElement,
    private readonly fullscreenHost: HTMLElement,
    onToggle: () => void,
  ) {
    this.el = document.createElement('button');
    this.el.type = 'button';
    this.el.className = 'fullscreen-btn';
    // Never keep the focus: Space and Enter belong to the game.
    this.el.addEventListener('pointerdown', (e) => e.preventDefault());
    this.el.addEventListener('keydown', (e) => {
      if (e.code === 'Space' || e.code === 'Enter' || e.code === 'NumpadEnter') e.stopPropagation();
    });
    this.el.addEventListener('click', () => {
      this.el.blur();
      onToggle();
    });
    this.update(false);
  }

  public update(on: boolean): void {
    const { icon, label } = fullscreenButtonFace(on);
    this.el.innerHTML = `${icon}<span>${label}</span>`;
    this.el.title = label;
    this.el.setAttribute('aria-label', label);
    const host = on ? this.fullscreenHost : this.windowHost;
    if (this.el.parentElement !== host) host.appendChild(this.el);
  }
}
