/**
 * Clean edges for bitmaps keyed by colour (Background Transparent ink 36, Matte ink 8).
 *
 * The 8-bit art was anti-aliased against its white background: the outermost ring of a
 * sprite is part sprite colour, part white. Keying only the exact white leaves that ring
 * behind as a light outline (the tanker, the survivors...), and bilinear filtering pulls
 * the keyed white back in on top. The upscaled HD art has the same ring, a few pixels wide.
 *
 * These functions turn such a bitmap into a plain alpha image, used only while it is drawn
 * with a keying ink (the same member drawn with Copy ink keeps its white box):
 *   - the keyed pixels become transparent, with the colour of the sprite next to them;
 *   - the outer ring is unmixed from the key colour: it gets the alpha that its mix
 *     says, and the colour of the sprite pixels just inside it;
 *   - HD art takes its outline (alpha) from the original bitmap, sampled bilinearly, so
 *     light parts of the drawing that are not the key colour (Cable Guy's pale grey suit)
 *     stay solid; only its edge colour is unmixed from the key.
 */

/** Same tolerance as the shader's exact key: every channel within 0.04 of the key colour. */
const KEY_TOL = 10;
/** Sprite colours closer than this to the key colour leave their ring as it is. */
const MIN_CONTRAST = 40;
/** HD outline sharpness: alpha goes from 0 to 1 over 1/MASK_CONTRAST of an original pixel. */
const MASK_CONTRAST = 2.5;

export type Rgb = readonly [number, number, number];

export interface KeyedLowRes {
  /** RGBA, straight alpha. */
  readonly data: Uint8ClampedArray;
  /** Alpha 0..1 per pixel (the same as data's alpha, unrounded). */
  readonly alpha: Float32Array;
}

function isKey(d: Uint8ClampedArray, i: number, key: Rgb): boolean {
  return (
    d[i + 3] === 0 ||
    (Math.abs(d[i] - key[0]) <= KEY_TOL && Math.abs(d[i + 1] - key[1]) <= KEY_TOL && Math.abs(d[i + 2] - key[2]) <= KEY_TOL)
  );
}

/**
 * Whether colour c (relative to the key) lies near the line from the key colour to the
 * sprite colour v, at t along it: a mix of the two. A colour of its own on the edge (the
 * survivors' yellow hands) is not, and is left alone.
 */
function isMix(cr: number, cg: number, cb: number, vr: number, vg: number, vb: number, t: number, vv: number): boolean {
  const tc = Math.max(t, 0);
  const er = cr - tc * vr, eg = cg - tc * vg, eb = cb - tc * vb;
  return Math.sqrt(er * er + eg * eg + eb * eb) <= 12 + 0.35 * tc * Math.sqrt(vv);
}

/** Cleans an original (low resolution) keyed bitmap. */
export function cleanKeyedLowRes(src: Uint8ClampedArray, w: number, h: number, key: Rgb): KeyedLowRes {
  const n = w * h;
  const keyed = new Uint8Array(n);
  for (let p = 0; p < n; p++) keyed[p] = isKey(src, p * 4, key) ? 1 : 0;

  // Ring: visible pixels that touch a keyed one.
  const ring = new Uint8Array(n);
  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) {
      const p = y * w + x;
      if (keyed[p]) continue;
      for (let dy = -1; dy <= 1 && !ring[p]; dy++) {
        const yy = y + dy;
        if (yy < 0 || yy >= h) continue;
        for (let dx = -1; dx <= 1; dx++) {
          const xx = x + dx;
          if (xx >= 0 && xx < w && keyed[yy * w + xx]) {
            ring[p] = 1;
            break;
          }
        }
      }
    }
  }

  const out = new Uint8ClampedArray(src);
  const alpha = new Float32Array(n);
  for (let p = 0; p < n; p++) alpha[p] = keyed[p] ? 0 : src[p * 4 + 3] / 255;

  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) {
      const p = y * w + x;
      if (!ring[p]) continue;
      // Sprite colour just inside the ring: mean of the non-ring visible pixels around it,
      // or (thin parts, all ring) the neighbour that differs most from the key colour.
      let sr = 0, sg = 0, sb = 0, cnt = 0;
      let best = -1, br = 0, bg = 0, bb = 0;
      for (let dy = -2; dy <= 2; dy++) {
        const yy = y + dy;
        if (yy < 0 || yy >= h) continue;
        for (let dx = -2; dx <= 2; dx++) {
          const xx = x + dx;
          if (xx < 0 || xx >= w) continue;
          const q = yy * w + xx;
          if (keyed[q]) continue;
          const i = q * 4;
          if (!ring[q]) {
            sr += src[i]; sg += src[i + 1]; sb += src[i + 2]; cnt++;
          } else if (Math.abs(dx) <= 1 && Math.abs(dy) <= 1) {
            const dist = Math.abs(src[i] - key[0]) + Math.abs(src[i + 1] - key[1]) + Math.abs(src[i + 2] - key[2]);
            if (dist > best) { best = dist; br = src[i]; bg = src[i + 1]; bb = src[i + 2]; }
          }
        }
      }
      const fr = cnt ? sr / cnt : br, fg = cnt ? sg / cnt : bg, fb = cnt ? sb / cnt : bb;
      const vr = fr - key[0], vg = fg - key[1], vb = fb - key[2];
      const vv = vr * vr + vg * vg + vb * vb;
      if (vv < MIN_CONTRAST * MIN_CONTRAST) continue;
      const i = p * 4;
      const cr = src[i] - key[0], cg = src[i + 1] - key[1], cb = src[i + 2] - key[2];
      let a = (cr * vr + cg * vg + cb * vb) / vv;
      if (a >= 0.9 || !isMix(cr, cg, cb, vr, vg, vb, a, vv)) continue;
      a = Math.max(0, a);
      if (a >= 0.25) {
        out[i] = key[0] + cr / a;
        out[i + 1] = key[1] + cg / a;
        out[i + 2] = key[2] + cb / a;
      } else {
        out[i] = fr; out[i + 1] = fg; out[i + 2] = fb;
      }
      alpha[p] = a * (src[i + 3] / 255);
    }
  }

  for (let p = 0; p < n; p++) out[p * 4 + 3] = Math.round(alpha[p] * 255);
  fillHidden(out, w, h);
  return { data: out, alpha };
}

/**
 * Cleans an HD (upscaled) keyed bitmap, given the alpha of its cleaned original.
 * Inside the outline the HD pixels are kept as they are. On the outline (where the
 * original's alpha, sampled bilinearly, is below 1) the upscaler blended sprite and key
 * colour, and its sharpening can leave a light line: there each pixel is unmixed against
 * the sprite colour just inside, or takes that colour where it is mostly key.
 */
export function cleanKeyedHd(
  src: Uint8ClampedArray,
  W: number,
  H: number,
  lowRes: KeyedLowRes,
  w: number,
  h: number,
  key: Rgb
): Uint8ClampedArray {
  const low = lowRes.alpha;
  const lowRgb = lowRes.data;
  const out = new Uint8ClampedArray(src);
  const n = W * H;
  const mask = new Float32Array(n);
  const inside = new Uint8Array(n);
  const sx = w / W, sy = h / H;
  for (let y = 0; y < H; y++) {
    const v = Math.min(Math.max((y + 0.5) * sy - 0.5, 0), h - 1);
    const y0 = Math.floor(v), y1 = Math.min(y0 + 1, h - 1), fy = v - y0;
    for (let x = 0; x < W; x++) {
      const u = Math.min(Math.max((x + 0.5) * sx - 0.5, 0), w - 1);
      const x0 = Math.floor(u), x1 = Math.min(x0 + 1, w - 1), fx = u - x0;
      const mb =
        (low[y0 * w + x0] * (1 - fx) + low[y0 * w + x1] * fx) * (1 - fy) +
        (low[y1 * w + x0] * (1 - fx) + low[y1 * w + x1] * fx) * fy;
      // Sharpen the bilinear outline around its half-way line: plain bilinear left parts
      // one original pixel wide (Cable Guy's legs) half transparent and blurred.
      const m = Math.min(1, Math.max(0, (mb - 0.5) * MASK_CONTRAST + 0.5));
      const p = y * W + x;
      mask[p] = m;
      out[p * 4 + 3] = Math.round(m * src[p * 4 + 3]);
      if (m < 0.999) continue;
      inside[p] = 1;
      // Tiny sprites: the upscaler can wash pale parts out to the key colour (Cable Guy's
      // grey suit came out white). Where the HD pixel is much nearer the key than the
      // original there, take the original's colour.
      const i = p * 4;
      const a00 = (y0 * w + x0) * 4, a01 = (y0 * w + x1) * 4, a10 = (y1 * w + x0) * 4, a11 = (y1 * w + x1) * 4;
      let dLow = 0, dHd = 0;
      const lc = [0, 0, 0];
      for (let c = 0; c < 3; c++) {
        lc[c] =
          (lowRgb[a00 + c] * (1 - fx) + lowRgb[a01 + c] * fx) * (1 - fy) +
          (lowRgb[a10 + c] * (1 - fx) + lowRgb[a11 + c] * fx) * fy;
        dLow = Math.max(dLow, Math.abs(lc[c] - key[c]));
        dHd = Math.max(dHd, Math.abs(src[i + c] - key[c]));
      }
      if (dHd < 0.5 * dLow) {
        const t = Math.min(1, (0.5 * dLow - dHd) / (0.25 * dLow));
        for (let c = 0; c < 3; c++) out[i + c] = src[i + c] * (1 - t) + lc[c] * t;
      }
    }
  }
  // Sprite colour just inside the outline, for every pixel.
  const near = new Uint8ClampedArray(out);
  fillFrom(near, W, H, inside);
  for (let p = 0; p < n; p++) {
    if (inside[p] || mask[p] <= 0) continue;
    const i = p * 4;
    const vr = near[i] - key[0], vg = near[i + 1] - key[1], vb = near[i + 2] - key[2];
    const vv = vr * vr + vg * vg + vb * vb;
    const cr = src[i] - key[0], cg = src[i + 1] - key[1], cb = src[i + 2] - key[2];
    if (vv < MIN_CONTRAST * MIN_CONTRAST) continue; // pale sprite: nothing to tell apart
    const t = (cr * vr + cg * vg + cb * vb) / vv;
    if (t < 1 && !isMix(cr, cg, cb, vr, vg, vb, t, vv)) continue;
    if (t >= 0.5 && t < 1) {
      out[i] = key[0] + cr / t;
      out[i + 1] = key[1] + cg / t;
      out[i + 2] = key[2] + cb / t;
    } else if (t < 0.5) {
      out[i] = near[i];
      out[i + 1] = near[i + 1];
      out[i + 2] = near[i + 2];
    }
  }
  fillHidden(out, W, H);
  return out;
}

/** Gives the fully transparent pixels the colour of the nearest visible ones. */
function fillHidden(d: Uint8ClampedArray, w: number, h: number): void {
  const known = new Uint8Array(w * h);
  for (let p = 0; p < w * h; p++) known[p] = d[p * 4 + 3] > 0 ? 1 : 0;
  fillFrom(d, w, h, known);
}

/**
 * Pyramid fill: every pixel not marked known gets the colour of the nearest known pixels
 * (alpha untouched), so filtering and mipmaps blend the sprite's own colours at its edge.
 */
export function fillFrom(d: Uint8ClampedArray, w: number, h: number, known: Uint8Array): void {
  let all = true, any = false;
  for (let p = 0; p < w * h; p++) {
    if (known[p]) any = true;
    else all = false;
  }
  if (all || !any) return;
  const rgb = new Float32Array(w * h * 3);
  for (let p = 0; p < w * h; p++) {
    rgb[p * 3] = d[p * 4];
    rgb[p * 3 + 1] = d[p * 4 + 1];
    rgb[p * 3 + 2] = d[p * 4 + 2];
  }
  const wt = new Float32Array(w * h);
  for (let p = 0; p < w * h; p++) wt[p] = known[p];
  const filled = pushPull(rgb, wt, w, h);
  for (let p = 0; p < w * h; p++) {
    if (known[p]) continue;
    d[p * 4] = filled[p * 3];
    d[p * 4 + 1] = filled[p * 3 + 1];
    d[p * 4 + 2] = filled[p * 3 + 2];
  }
}

function pushPull(rgb: Float32Array, wt: Float32Array, w: number, h: number): Float32Array {
  if (w <= 1 && h <= 1) return rgb;
  const cw = Math.ceil(w / 2), ch = Math.ceil(h / 2);
  const crgb = new Float32Array(cw * ch * 3);
  const cwt = new Float32Array(cw * ch);
  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) {
      const p = y * w + x;
      const k = wt[p];
      if (k <= 0) continue;
      const c = (y >> 1) * cw + (x >> 1);
      crgb[c * 3] += rgb[p * 3] * k;
      crgb[c * 3 + 1] += rgb[p * 3 + 1] * k;
      crgb[c * 3 + 2] += rgb[p * 3 + 2] * k;
      cwt[c] += k;
    }
  }
  let any = false;
  for (let c = 0; c < cw * ch; c++) {
    if (cwt[c] > 0) {
      crgb[c * 3] /= cwt[c];
      crgb[c * 3 + 1] /= cwt[c];
      crgb[c * 3 + 2] /= cwt[c];
      cwt[c] = 1;
      any = true;
    }
  }
  if (!any) return rgb;
  const coarse = pushPull(crgb, cwt, cw, ch);
  const out = new Float32Array(rgb);
  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) {
      const p = y * w + x;
      if (wt[p] > 0) continue;
      const c = (y >> 1) * cw + (x >> 1);
      out[p * 3] = coarse[c * 3];
      out[p * 3 + 1] = coarse[c * 3 + 1];
      out[p * 3 + 2] = coarse[c * 3 + 2];
    }
  }
  return out;
}
