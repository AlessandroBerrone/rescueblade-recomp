import type { SpriteInstance } from '../../engine/runtime/DirectorTypes.ts';

/** Height above the ground (stage px) at which the shadow reaches its smallest, faintest look. */
const FULL_FADE_ALTITUDE = 220;
/** Shadow size and strength once the helicopter is that high, as a share of the touchdown look. */
const MIN_SCALE = 0.5;
const MIN_BLEND = 40;
/** Sea tiles (0, 2, 3) take a lighter shadow than solid ground: water scatters it. */
const WATER_BLEND = 0.65;

/** Size of the chosen helicopter's frames against the original ones (an AW139 is drawn larger). */
let copterScale = 1;
export function setCopterShadowScale(scale: number): void {
  copterScale = scale;
}

const baseSize = new WeakMap<SpriteInstance, { w: number; h: number }>();

/**
 * Not in the original, where the shadow keeps the same size and darkness at any height:
 * it now shrinks and fades as the helicopter climbs, and is lighter on the sea, so it
 * reads how high the helicopter is.
 *
 * `groundY` is the ground line under the helicopter, `copterBottomY` the skids' height
 * (ypos + 16, the same line the touchdown test uses).
 */
export function placeCopterShadow(
  shadow: SpriteInstance,
  locH: number,
  groundY: number,
  copterBottomY: number,
  tileId: number,
): void {
  let base = baseSize.get(shadow);
  if (!base) {
    base = { w: shadow.width || 64, h: shadow.height || 32 };
    baseSize.set(shadow, base);
  }
  const t = Math.max(0, Math.min(1, (groundY - copterBottomY) / FULL_FADE_ALTITUDE));
  const scale = (1 - (1 - MIN_SCALE) * t) * copterScale;
  const onWater = tileId === 0 || tileId === 2 || tileId === 3;
  shadow.locH = locH;
  shadow.locV = groundY;
  shadow.width = Math.round(base.w * scale);
  shadow.height = Math.max(1, Math.round(base.h * scale));
  shadow.blend = Math.round((100 - (100 - MIN_BLEND) * t) * (onWater ? WATER_BLEND : 1));
}
