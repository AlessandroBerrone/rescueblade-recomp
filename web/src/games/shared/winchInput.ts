/**
 * On a phone or a gamepad the A button is both "confirm" (TAKE OFF on the mission
 * briefing) and the winch. The press that started the level was still held on the first
 * flight tick, so letting go of it lowered the winch and every level began with the cable
 * guy hanging outside. A winch press only counts once the button has been up in flight.
 */
export class WinchButton {
  private ignoring = true;

  /** Call from beginSprite: a button already down belongs to the briefing. */
  public reset(): void {
    this.ignoring = true;
  }

  /** The winch button as the cable guy should see it this tick. */
  public read(pressed: boolean): boolean {
    if (this.ignoring) {
      if (pressed) return false;
      this.ignoring = false;
    }
    return pressed;
  }
}
