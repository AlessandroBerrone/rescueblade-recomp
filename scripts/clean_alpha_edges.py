"""Removes the coloured halo around the extracted bitmaps that carry an alpha channel.

Many of the 32-bit sprites (palm trees, the yellow rescue helicopter, the oil rig...) were
rendered over a flat backdrop colour and then given an alpha channel, without taking the
backdrop back out of the edge pixels: a half transparent palm leaf pixel is half leaf green
and half the light blue of the backdrop. The hidden, fully transparent pixels keep that
backdrop colour too, and bilinear filtering and mipmaps pull it into the sprite's outline.
Together they draw a blue (or light blue, or white) rim around the sprite in game.

For each such bitmap this script
  1. finds the backdrop ("matte") colour: the one colour that nearly all the fully
     transparent pixels share;
  2. takes it back out of the edge pixels (for a black backdrop only if that brings them
     closer to the sprite colour next to them, as black may just be empty pixels):
       - half transparent pixels:  colour = (pixel - matte * (1 - alpha)) / alpha;
       - the solid outline: the share of backdrop in each pixel, measured against the
         colour just inside, becomes transparency (the yellow helicopter's green rim);
       - what is left of the backdrop's hue on the edge (the palms' dark blue rim);
  3. fills the fully transparent pixels with the colour of the nearest visible ones, so
     filtering has nothing foreign to pull in.
The HD copy (bitmaps_hd/*.webp, upscaled from the same art, so with the same mixed
edges) gets the same treatment with the matte colour found in the original.

Bitmaps whose transparent pixels do not share one colour are left alone. Cleaned files
are listed with their hash in extracted/<game>/clean_alpha.json and skipped while
they are unchanged, so the script can be run again safely. Run it after
scripts/extract_dir_assets.py and scripts/upscale_hd_assets.py:
    python scripts/clean_alpha_edges.py [--only rescueblade|bermuda] [--files STEM ...]

Bitmaps without an alpha channel that are keyed by colour (Background Transparent and
Matte ink) are cleaned at run time instead, see web/src/engine/render/KeyedEdges.ts: the
same bitmap can also be drawn with Copy ink, where its white box must stay.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
# Share of the fully transparent pixels that must lie within MATTE_TOL of the matte colour.
# The backdrops went through lossy compression, so allow some noise.
MATTE_SHARE = 0.6
MATTE_TOL = 16 / 255
OPAQUE = 0.98


def push_pull(rgb: np.ndarray, known: np.ndarray) -> np.ndarray:
    """Fills the unknown pixels with the colour of the nearest known ones (pyramid fill)."""
    if known.all() or not known.any():
        return rgb
    h, w = known.shape
    wgt = known.astype(np.float32)
    ph, pw = h + (h & 1), w + (w & 1)
    acc = np.zeros((ph, pw, 3), np.float32)
    ws = np.zeros((ph, pw), np.float32)
    acc[:h, :w] = rgb * wgt[..., None]
    ws[:h, :w] = wgt
    c_acc = acc.reshape(ph // 2, 2, pw // 2, 2, 3).sum(axis=(1, 3))
    c_w = ws.reshape(ph // 2, 2, pw // 2, 2).sum(axis=(1, 3))
    c_known = c_w > 0
    coarse = np.where(c_known[..., None], c_acc / np.maximum(c_w, 1e-6)[..., None], 0)
    coarse = push_pull(coarse, c_known)
    up = coarse.repeat(2, axis=0).repeat(2, axis=1)[:h, :w]
    return np.where(known[..., None], rgb, up)


def find_matte(rgb: np.ndarray, a: np.ndarray) -> np.ndarray | None:
    hidden = rgb[a == 0]
    if len(hidden) < 16:
        return None
    m = np.median(hidden, axis=0)
    close = np.abs(hidden - m).max(axis=1) <= MATTE_TOL
    return m if close.mean() >= MATTE_SHARE else None


def unmatte(rgb: np.ndarray, a: np.ndarray, matte: np.ndarray, near: np.ndarray) -> np.ndarray:
    """Edge pixels with the matte taken out; the faintest ones lean on the nearby colour,
    since dividing by a tiny alpha only blows up their noise."""
    a3 = a[..., None]
    pure = np.clip((rgb - matte * (1 - a3)) / np.maximum(a3, 1e-3), 0, 1)
    t = np.clip((a3 - 0.05) / 0.3, 0, 1)
    return pure * t + near * (1 - t)


def is_matted(rgb: np.ndarray, a: np.ndarray, matte: np.ndarray) -> bool:
    """True if un-mixing the matte brings the edge pixels closer to the solid colour next to them."""
    opaque = a >= OPAQUE
    edge = (a > 0.15) & (a < 0.85)
    if edge.sum() < 4 or not opaque.any():
        return False
    near = push_pull(rgb, opaque)
    raw = np.abs(rgb[edge] - near[edge]).sum(axis=1).mean()
    fixed = np.abs(unmatte(rgb, a, matte, near)[edge] - near[edge]).sum(axis=1).mean()
    return fixed < raw * 0.8


def dilate(mask: np.ndarray, r: int) -> np.ndarray:
    out = mask.copy()
    for _ in range(r):
        p = np.pad(out, 1)
        out = p[1:-1, 1:-1] | p[:-2, 1:-1] | p[2:, 1:-1] | p[1:-1, :-2] | p[1:-1, 2:] | p[:-2, :-2] | p[:-2, 2:] | p[2:, :-2] | p[2:, 2:]
    return out


def clean(img: Image.Image, matte: np.ndarray | None, unmix: bool, ring: int = 1) -> Image.Image:
    """ring: width in pixels of the solid outline that the renderer anti-aliased against the
    backdrop (1 in the original bitmaps, the upscale factor in the HD ones)."""
    arr = np.asarray(img.convert("RGBA"), np.float32) / 255
    rgb, a = arr[..., :3], arr[..., 3].copy()
    if unmix and matte is not None:
        near = push_pull(rgb, a >= OPAQUE)
        part = (a > 0) & (a < OPAQUE)
        rgb = np.where(part[..., None], unmatte(rgb, a, matte, near), rgb)
        # Solid outline pixels mixed with the backdrop (the yellow helicopter's green rim):
        # find how much backdrop each holds against the colour just inside the outline.
        solid = a >= OPAQUE
        edge = dilate(a < 0.5, ring)
        rim = solid & edge
        inner = solid & ~dilate(a < 0.5, 2 * ring)
        if rim.any() and inner.any():
            f = push_pull(rgb, inner)
            v = f - matte
            vv = (v * v).sum(axis=2)
            c = rgb - matte
            t = (c * v).sum(axis=2) / np.maximum(vv, 1e-6)
            resid = np.sqrt(((c - t[..., None] * v) ** 2).sum(axis=2))
            # Only where the pixel really lies between backdrop and sprite colour.
            ok = rim & (vv > (40 / 255) ** 2 * 3) & (t > 0.05) & (t < 0.9) & (resid < 0.12 + 0.25 * np.sqrt(vv))
            t3 = np.clip(t, 1e-3, 1)[..., None]
            fixed = np.clip(matte + c / t3, 0, 1)
            fixed = np.where(t3 < 0.25, f, fixed)
            rgb = np.where(ok[..., None], fixed, rgb)
            a = np.where(ok, t * a, a)
            # Some outlines are tinted towards the backdrop beyond a plain mix (the palm
            # leaves' dark blue rim, the rotor blur). Take out the part of the backdrop's own
            # hue that the sprite colour just inside does not have.
            hue = matte - matte.mean()
            if np.linalg.norm(hue) > 0.1:
                u = hue / np.linalg.norm(hue)
                zone = (a > 0) & ((a < OPAQUE) | rim)
                # Never past neutral grey: that would turn the tint into its opposite colour.
                own = np.maximum(((f - f.mean(axis=2, keepdims=True)) * u).sum(axis=2), 0)
                excess = np.maximum(((rgb - rgb.mean(axis=2, keepdims=True)) * u).sum(axis=2) - own, 0)
                rgb = np.where(zone[..., None], np.clip(rgb - excess[..., None] * u, 0, 1), rgb)
    # Hidden pixels: colour of the nearest visible pixel (edge pixels included).
    rgb = push_pull(rgb, a > 0)
    out = np.dstack([rgb, a])
    return Image.fromarray((out * 255 + 0.5).astype(np.uint8), "RGBA")


def should_unmix(rgb: np.ndarray, a: np.ndarray, matte: np.ndarray) -> bool:
    """A coloured backdrop is always a render backdrop. Black can also be plain straight
    alpha over black hidden pixels: unmix only if that makes the edges match the sprite."""
    return matte.max() > 24 / 255 or is_matted(rgb, a, matte)


def process_game(game: str, only_files: set[str] | None) -> list[str]:
    assets = ROOT / "extracted" / game / "assets"
    manifest = json.loads((assets / "manifest.json").read_text())
    hd_index = json.loads((assets / "hd.json").read_text()) if (assets / "hd.json").exists() else {}
    marker_path = assets.parent / "clean_alpha.json"  # outside assets/: not shipped
    marker: dict[str, str] = json.loads(marker_path.read_text()) if marker_path.exists() else {}
    done = []
    for m in manifest["members"]:
        bmp = m.get("bitmap")
        if m.get("type") != 1 or not bmp or not bmp.get("hasAlpha") or not m.get("file"):
            continue
        src = assets / m["file"]
        if only_files and src.stem not in only_files:
            continue
        if marker.get(src.name) == hashlib.sha1(src.read_bytes()).hexdigest():
            continue  # cleaned already
        img = Image.open(src).convert("RGBA")
        arr = np.asarray(img, np.float32) / 255
        rgb, a = arr[..., :3], arr[..., 3]
        if a.min() >= 1:
            continue
        matte = find_matte(rgb, a)
        if matte is None:
            continue  # already cleaned, or no flat backdrop to take out
        unmix = should_unmix(rgb, a, matte)
        clean(img, matte, unmix).save(src)
        hd = hd_index.get(m["file"])
        # The player helicopter's HD frames (3:1-42) are renders of a 3D model with a clean
        # alpha channel (scripts/render_copter_model.py), not upscales of the matted art.
        if hd and not (m["castLib"] == 3 and m["member"] <= 42):
            dst = assets / hd["file"]
            clean(Image.open(dst), matte, unmix, ring=int(hd.get("scale", 4))).save(dst, "WEBP", quality=90, method=6, alpha_quality=100, exact=True)
        marker[src.name] = hashlib.sha1(src.read_bytes()).hexdigest()
        done.append(f"{src.stem}{' (matte removed)' if unmix else ''}")
    marker_path.write_text(json.dumps(marker, indent=1, sort_keys=True) + "\n")
    return done


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", choices=["rescueblade", "bermuda"])
    ap.add_argument("--files", nargs="*", help="only these bitmaps (file stems)")
    args = ap.parse_args()
    for game in ("rescueblade", "bermuda"):
        if args.only and game != args.only:
            continue
        done = process_game(game, set(args.files) if args.files else None)
        print(f"{game}: cleaned {len(done)} bitmaps")
        for d in done:
            print("  ", d)


if __name__ == "__main__":
    main()
