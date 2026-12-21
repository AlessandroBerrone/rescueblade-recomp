"""Cuts the menu helicopters out of their flat sky for the remastered menus.

The start screen, level menu and mission briefings draw a pre-rendered helicopter
(members 3:87 COPTER_1 and 3:89 COPTER_2, the same in both games) on a flat sky blue
(118, 187, 255). The remastered menus (web/src/ui/MenuRemaster.ts) draw their own sky,
so the helicopter needs real transparency.

"Colour to alpha" against the sky colour (GIMP's algorithm) gives every pixel the least
opacity that still reproduces it over that sky, which keeps the motion-blurred rotor disc
and the anti-aliased edges see-through. Only pixels connected to the outside get it:
glass and paint inside the helicopter that happen to be sky-coloured stay opaque.

Usage: python3 scripts/make_menu_cutouts.py
Reads extracted/rescueblade/assets/bitmaps_hd/3_08{7,9}*.webp,
writes web/public/remaster/copter-{87,89}.webp (lossless, with alpha).
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "extracted" / "rescueblade" / "assets" / "bitmaps_hd"
OUT = ROOT / "web" / "public" / "remaster"
SKY = np.array([118.0, 187.0, 255.0])
MEMBERS = {"87": "3_087__COPTER_1.webp", "89": "3_089__COPTER_2.webp"}
# Pixels this see-through or more count as "outside" when flooding in from the border.
OUTSIDE_ALPHA = 0.9


def colour_to_alpha(rgb: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Returns (alpha 0..1, unmixed colour) of rgb (H, W, 3 floats 0..255) over SKY."""
    diff = rgb - SKY
    up = np.where(SKY < 255, diff / np.maximum(255 - SKY, 1e-6), 0)
    down = np.where(SKY > 0, -diff / np.maximum(SKY, 1e-6), 0)
    per = np.where(diff > 0, up, down)
    alpha = np.clip(per.max(axis=2), 0, 1)
    # Upscaler noise in the flat sky: a couple of levels off is still sky.
    alpha = np.where(np.abs(diff).max(axis=2) <= 3, 0, alpha)
    safe = np.maximum(alpha, 1e-6)[..., None]
    fg = np.clip(SKY + diff / safe, 0, 255)
    return alpha, fg


def outside_mask(alpha: np.ndarray) -> np.ndarray:
    """True where a pixel is reachable from the border through see-through pixels."""
    walk = alpha < OUTSIDE_ALPHA
    reach = np.zeros_like(walk)
    reach[0, :] = walk[0, :]
    reach[-1, :] = walk[-1, :]
    reach[:, 0] |= walk[:, 0]
    reach[:, -1] |= walk[:, -1]
    while True:
        grown = reach.copy()
        grown[1:] |= reach[:-1]
        grown[:-1] |= reach[1:]
        grown[:, 1:] |= reach[:, :-1]
        grown[:, :-1] |= reach[:, 1:]
        grown &= walk
        if np.array_equal(grown, reach):
            break
        reach = grown
    # Grow by one pixel so the anti-aliased rim next to the flood also unmixes.
    grown = reach.copy()
    grown[1:] |= reach[:-1]
    grown[:-1] |= reach[1:]
    grown[:, 1:] |= reach[:, :-1]
    grown[:, :-1] |= reach[:, 1:]
    return grown


def cut(src: Path, dst: Path) -> None:
    rgb = np.asarray(Image.open(src).convert("RGB"), dtype=np.float32)
    alpha, fg = colour_to_alpha(rgb)
    outside = outside_mask(alpha)
    alpha = np.where(outside, alpha, 1.0)
    fg = np.where(outside[..., None], fg, rgb)
    rgba = np.dstack([fg, alpha * 255]).round().clip(0, 255).astype(np.uint8)
    dst.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(rgba, "RGBA").save(dst, lossless=True, quality=100, method=4)
    print(f"{src.name} -> {dst.relative_to(ROOT)} ({dst.stat().st_size // 1024} KB)")


def main() -> None:
    for num, name in MEMBERS.items():
        cut(SRC / name, OUT / f"copter-{num}.webp")


if __name__ == "__main__":
    main()
