"""Renders Rescue Blade's "Secret message" sign (member 3:149 SECRET~1, which the cable guy hooks
and lifts out of the sea in mission 2) for the "Graphics: HD" set: lifting eye, steel frame and
black board in 3D, with the lettering redrawn as clean strokes.

Everything is placed in original pixels (x to the right, y down): the eye stays centred on
(65, 6), where the cable guy grabs it, the board fills x 0-130, y 19-85, and every letter keeps the
position, height and width measured on the original.

The sprite is drawn with Background Transparent ink; "alpha": true in hd.json makes the game use
this picture's own alpha instead of the original's mask.

Run it after scripts/upscale_hd_assets.py, which would overwrite this file.

Needs: pip install bpy numpy pillow
Run from the repository root:  python scripts/render_sign_hook.py [--preview DIR]
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from render_pickups import reset  # noqa: E402
from vehicle_kit import ball, light, over, paint, plate, rect, revolve, ring, shoot, tube  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
STEM = "3_149__SECRET_1"
W, H, SCALE = 130, 85, 8

# Letters as strokes through points of the unit box (x to the right, y down).
GLYPHS = {
    "S": [[(1, 0.24), (1, 0), (0, 0), (0, 0.32), (1, 0.66), (1, 1), (0, 1), (0, 0.76)]],
    "E": [[(1, 0), (0, 0), (0, 1), (1, 1)], [(0, 0.5), (0.9, 0.5)]],
    "C": [[(1, 0.28), (1, 0), (0, 0), (0, 1), (1, 1), (1, 0.72)]],
    "R": [[(0, 1), (0, 0), (1, 0), (1, 0.42), (0.75, 0.56), (0, 0.56)], [(0.45, 0.56), (1, 1)]],
    "T": [[(0, 0), (1, 0)], [(0.5, 0), (0.5, 1)]],
    "M": [[(0, 1), (0, 0), (0.5, 0.74), (1, 0), (1, 1)]],
    "A": [[(0, 1), (0.42, 0), (0.58, 0), (1, 1)], [(0.18, 0.7), (0.82, 0.7)]],
    "G": [[(1, 0.26), (1, 0), (0, 0), (0, 1), (1, 1), (1, 0.55), (0.58, 0.55)]],
    "U": [[(0, 0), (0, 1), (1, 1), (1, 0)]],
    "H": [[(0, 0), (0, 1)], [(1, 0), (1, 1)], [(0, 0.5), (1, 0.5)]],
    "L": [[(0, 0), (0, 1), (1, 1)]],
}
# (letter, left, right) as measured on the original, then the top and bottom of the line
LINES = [
    ("#ff14ff", 22.4, 36, [("S", 5.7, 12.4), ("E", 14, 19.7), ("C", 21, 27.7), ("R", 29.5, 36.2), ("E", 38, 43.3), ("T", 43.8, 50.5), ("M", 55.5, 63.7), ("E", 65.6, 71.1),
                             ("S", 72.5, 79.2), ("S", 80.8, 87.5), ("A", 88.2, 95.9), ("G", 97.4, 104.1), ("E", 105.9, 111.5)]),
    ("#1cff1c", 45.4, 59, [("R", 27.4, 34.1), ("E", 35.9, 41.5), ("S", 42.8, 49.5), ("C", 51, 57.7), ("U", 59.4, 66.1), ("E", 68, 73.7), ("T", 77.9, 84.6), ("H", 85.9, 92.6), ("E", 94.3, 100)]),
    ("#1cff1c", 63.4, 77, [("S", 25.3, 32), ("E", 33.4, 39), ("A", 39.8, 47.6), ("G", 52.4, 59.1), ("U", 61, 67.7), ("L", 69.4, 74.8), ("L", 76.2, 81.6), ("S", 82.9, 89.6)]),
]
STROKE = 1.85


def lettering() -> np.ndarray:
    """The three lines in RGBA, with a faint glow on the board around them."""
    ss = 2
    n = SCALE * ss
    yy, xx = np.mgrid[0 : H * n, 0 : W * n].astype(np.float32)
    xx, yy = (xx + 0.5) / n, (yy + 0.5) / n
    out = np.zeros((H * SCALE, W * SCALE, 4), np.float32)

    def segment(a, b):
        dx, dy = b[0] - a[0], b[1] - a[1]
        t = np.clip(((xx - a[0]) * dx + (yy - a[1]) * dy) / (dx * dx + dy * dy + 1e-9), 0, 1)
        return np.hypot(xx - a[0] - t * dx, yy - a[1] - t * dy)

    def add(dist, color):
        nonlocal out
        rgb = np.array([int(color[i : i + 2], 16) / 255 for i in (1, 3, 5)], np.float32)
        a = np.maximum(np.clip(0.5 - dist * n, 0, 1), 0.30 * np.exp(-np.maximum(dist, 0) / 0.75))
        a = a.reshape(H * SCALE, ss, W * SCALE, ss).mean((1, 3))
        out = over(np.concatenate([np.broadcast_to(rgb, a.shape + (3,)), a[..., None]], -1), out)

    r = STROKE / 2
    for color, top, bottom, letters in LINES:
        d = np.full(xx.shape, 1e9, np.float32)
        for ch, left, right in letters:
            for path in GLYPHS[ch]:
                pts = [(left + r + u * (right - left - STROKE), top + r + v * (bottom - top - STROKE)) for u, v in path]
                for a, b in zip(pts, pts[1:]):
                    d = np.minimum(d, segment(a, b))
        if top < 30:  # exclamation mark
            d = np.minimum(d, np.minimum(segment((117.5, top + r), (117.5, 31.6)), segment((117.5, 34.8), (117.5, 35))))
        if top > 60:  # smiley
            for y in (68, 74):
                d = np.minimum(d, segment((97.8, y - 0.1), (97.8, y + 0.1)))
            arc = [(102.2 + 2 * math.sin(math.pi * k / 12), 64.2 + 14 * k / 12) for k in range(13)]
            for a, b in zip(arc, arc[1:]):
                d = np.minimum(d, segment(a, b))
        add(d - r, color)
    return out


def build() -> None:
    light(energy=3.4, strength=0.9)
    steel = paint("#a3a5cf", 0.32, metal=0.55, coat=0.3)
    dark = paint("#6d6f9c", 0.4, metal=0.55)
    board = paint("#020203", 0.9)
    rect(1, 20, W - 1, H - 1, 0, 2, board)
    # frame: four bars with mitred corners
    f = 1.9
    for poly in ([(0, 19), (W, 19), (W - f, 19 + f), (f, 19 + f)], [(0, H), (W, H), (W - f, H - f), (f, H - f)],
                 [(0, 19), (f, 19 + f), (f, H - f), (0, H)], [(W, 19), (W - f, 19 + f), (W - f, H - f), (W, H)]):
        plate(poly, -1.6, 2, steel, 0.35)
    # corner plates and their rivets
    for x, sx in ((0, 1), (W, -1)):
        for y, sy in ((19, 1), (H, -1)):
            plate([(x, y), (x + 5.4 * sx, y), (x, y + 5.4 * sy)], -2.1, 0, steel, 0.25)
            ball(x + 1.6 * sx, y + 1.6 * sy, -2.2, 0.62, dark, (1, 0.6, 1))
    # lifting eye: ring, shoulder, shank and the bracket bolted to the frame
    ring(65, 6.3, 0, 4.7, 1.55, steel)
    revolve([(9.9, 1.3), (11.2, 1.75), (12.4, 2.0), (13.6, 1.7), (16.4, 1.7)], 65, steel, smooth=True)
    revolve([(12.2, 2.5), (13.3, 2.5)], 65, dark)
    revolve([(15.4, 2.9), (17.6, 2.9)], 65, dark)
    plate([(57, 19.4), (59, 17.4), (71, 17.4), (73, 19.4), (73, 21), (57, 21)], -2.4, 2.4, steel, 0.4)
    for x in (59.6, 70.4):
        ball(x, 19.3, -2.5, 0.75, dark, (1, 0.6, 1))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--preview", type=Path, help="write the PNG here instead of the assets")
    args = ap.parse_args()
    reset()
    build()
    sign = over(lettering(), shoot(W, H, SCALE, 48))
    img = Image.fromarray((np.clip(sign, 0, 1) * 255 + 0.5).astype(np.uint8), "RGBA")
    if args.preview:
        args.preview.mkdir(parents=True, exist_ok=True)
        img.save(args.preview / f"{STEM}.png")
        return
    assets = ROOT / "extracted" / "rescueblade" / "assets"
    out = f"bitmaps_hd/{STEM}.webp"
    img.save(assets / out, "WEBP", quality=95, method=6, alpha_quality=100)
    index = json.loads((assets / "hd.json").read_text())
    index[f"bitmaps/{STEM}.png"] = {"alpha": True, "file": out, "scale": SCALE}
    (assets / "hd.json").write_text(json.dumps(index, indent=1, sort_keys=True) + "\n")
    print(f"rescueblade: {STEM} {img.size}")


if __name__ == "__main__":
    main()
