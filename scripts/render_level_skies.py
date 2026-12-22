"""Draws the wide, layered skies of the levels, for the "Graphics: HD" set:
extracted/rescueblade/assets/bitmaps_hd/sky/<name>.webp (both games use them).

The original sky is one 512 px picture that never moves. In flight these layers take its place
(web/src/engine/render/LevelSky.ts):
- still layers are 832 px wide, enough for the widest view (2.4:1), and hold what is too far to
  move: gradients, stars and moon, the volcano;
- drifting layers are 1024 px wide and repeat left to right; the game scrolls them slowly with the
  flight and the wind.
Menus and briefings keep the 512 px skies of scripts/render_terrain.py, whose drawing is reused.

Needs: pip install numpy pillow
Run from the repository root:
  python scripts/render_level_skies.py [--only NAME ...] [--preview DIR]
"""

from __future__ import annotations

import argparse
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parent))
import render_terrain as rt  # noqa: E402
from render_terrain import CLOUDS, ROOT, cloud_bank, dither, mix, noise, ramp, rgb, step  # noqa: E402

PAD, WIDE = 160, 832  # still layers: stage x from -160 to 672
GRID = rt.grid
LOOP, BLEND = 1024, 128  # drifting layers: period, and the strip over which the ends are joined


def still(h, k):
    x, y = GRID(WIDE, h, k)
    return x - PAD, y


def looped(h, k, draw):
    """draw(x, y) over one period; its last BLEND px melt into what comes before its start."""
    x, y = rt.grid(LOOP, h, k)
    a = draw(x, y)
    n = BLEND * k
    t = step((np.arange(n) + 0.5) / n, 0, 1)[None, :, None]
    a[:, -n:] = a[:, -n:] * (1 - t) + draw(x[:, -n:] - LOOP, y[:, -n:]) * t
    return a


def layer(color, alpha):
    if isinstance(color, str):
        color = np.broadcast_to(rgb(color), alpha.shape + (3,))
    return np.concatenate([color, np.clip(alpha, 0, 1)[..., None]], -1).astype(np.float32)


# ---------------------------------------------------------------- clear sky

def blue():
    x, y = still(250, 2)
    c = ramp(y + 6 * np.sin(x / 130), [(0, "#76bbff"), (120, "#77bbff"), (150, "#8cc6ff"), (180, "#b1d7ff"), (205, "#cfe6ff"), (235, "#e2f0ff"), (250, "#ebf4ff")])
    return dither(mix(c, "#ebf4ff", 0.55 * step(y, 205, 250)))


def blue_high():
    def draw(x, y):
        streak = noise(x / 46 + y / 40, (y + 0.05 * np.sin(x / 90) * 20) / 7, 3, 6) * 0.65 + 0.35 * noise(x / 120, y / 30, 4, 3)
        band = np.exp(-(((y - 62 - 16 * np.sin(x / LOOP * 4 * np.pi)) / 27) ** 2))
        patch = step(noise(x / 150, 0 * y + 0.5, 6, 2), 0.32, 0.62)
        return layer("#d9e8ff", 0.62 * band * patch * step(streak, 0.42, 0.74))
    return looped(130, 2, draw)


def shifted(bank, dx, lift=0.0):
    return [(px + dx, py + lift * (222 - py)) for px, py in bank]


def blue_clouds():
    """Four cloud banks, no two alike; none crosses the seam."""
    k = 3
    x, y = rt.grid(LOOP, 250, k)
    c = np.broadcast_to(rgb("#eef5fd"), x.shape + (3,)).copy()
    a = np.zeros(x.shape, np.float32)
    mirrored = [(512 - px, py) for px, py in reversed(CLOUDS[1])]
    banks = [shifted(CLOUDS[0], 0), shifted(CLOUDS[1], 4), shifted(mirrored, 524, 0.35), shifted(CLOUDS[0], 772, 0.2)]
    for b, bank in enumerate(banks):
        base = 220 + (b % 2) * 2
        tone, alpha = cloud_bank(x, y, bank, base, b)
        alpha = 0.9 * alpha
        t = alpha / np.maximum(alpha + a * (1 - alpha), 1e-4)
        c = c * (1 - t[..., None]) + tone * t[..., None]
        a = alpha + a * (1 - alpha)
    # close the hairline gaps between the heads
    shut = Image.fromarray((a * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.MinFilter(9))
    a = np.maximum(a, np.asarray(shut.filter(ImageFilter.GaussianBlur(1)), np.float32) / 255)
    return layer(mix(c, "#ebf4ff", 0.55 * step(y, 205, 250)), a)


# ---------------------------------------------------------------- storm

def storm():
    def draw(x, y):
        warp = 26 * (noise(x / 120, y / 60, 5, 4) - 0.5)
        c = ramp(y + warp, [(0, "#181818"), (30, "#141416"), (80, "#1f1f22"), (125, "#34343a"), (155, "#3f3e45"), (185, "#605d68"), (215, "#7a7682"), (249, "#96939c")])
        roll = noise((x + warp) / 84, (y + 0.6 * warp) / 27, 7, 6, 0.42)
        roll2 = noise((x - warp) / 40, y / 15, 9, 6, 0.5)
        amount = 0.25 + 0.75 * step(y, 40, 190)
        c = c * (1 + (0.85 * (roll - 0.5) + 0.3 * (roll2 - 0.5)) * amount)[..., None]
        c = mix(c, "#a9a4b0", 0.22 * step(roll, 0.52, 0.76) * step(y, 120, 200))
        rain = noise(x / 5 + y / 26, y / 170, 17, 3) - 0.5
        return c + (0.05 * rain * step(y, 160, 235))[..., None]
    return dither(np.clip(looped(249, 2, draw), 0, 1))


def storm_low():
    """Dark torn shelves under the main cloud: nearer, so they pass faster."""
    def draw(x, y):
        shelf = noise(x / 90 + 7, (y + 10 * np.sin(x / 70)) / 22, 13, 6, 0.5)
        where = np.exp(-(((y - 118) / 52) ** 2))
        light = noise(x / 40, y / 18, 19, 4)
        return layer(ramp(light, [(0.3, "#1b1b1f"), (0.7, "#3b3a41")]), 0.8 * where * step(shelf, 0.50, 0.74))
    return looped(249, 2, draw)


# ---------------------------------------------------------------- night, snow, volcano

def wider(draw, k):
    """A 512 px sky of render_terrain drawn over the still layer's width."""
    own = rt.grid
    rt.grid = lambda w, h, k_: still(h, k_)
    try:
        return draw()
    finally:
        rt.grid = own


def night():
    c = wider(rt.moon_sky, 4)
    x, y = still(250, 4)
    rng = np.random.default_rng(8)
    for side in (-156, 512):  # stars for the two sides
        for _ in range(24):
            px, py, a = side + rng.uniform(0, 156), rng.uniform(2, 105), rng.uniform(0.12, 0.6)
            c = c + (a * np.exp(-(((x - px) ** 2 + (y - py) ** 2) / 0.4)) * (1 - 0.6 * step(py, 60, 120)))[..., None] * np.array([0.8, 0.82, 1], np.float32)
    return c


def night_smoke():
    def draw(x, y):
        puff = noise(x / 74, y / 26, 8, 6)
        return layer("#170009", 0.6 * step(puff, 0.47, 0.74) * step(y, 80, 160) * (1 - step(y, 215, 245)))
    return looped(250, 2, draw)


def arctic():
    x, y = still(250, 2)
    bow = np.minimum(((x - 256) / 256) ** 2, 1.6)
    c = ramp(y - 26 * bow, [(-42, "#1c53fa"), (-30, "#1f58ff"), (0, "#2d69ff"), (30, "#4d8aff"), (62, "#6cadff"), (92, "#76bbff"), (135, "#7abaff"), (162, "#8dbdff"), (185, "#b2c3ff"), (208, "#d6c7ff"), (232, "#e9c9ff"), (250, "#edcbff")])
    return dither(c)


def arctic_veil():
    def draw(x, y):
        veil = noise(x / 90 + y / 60, (y + 6 * np.sin(x / 80)) / 9, 31, 6, 0.55)
        high = 0.36 * np.exp(-(((y - 150) / 34) ** 2)) * step(veil, 0.45, 0.78)
        low = 0.42 * np.exp(-(((y - 226) / 13) ** 2)) * step(noise(x / 70, y / 5, 32, 6), 0.46, 0.72)
        a = np.maximum(high, low)
        tint = np.where((low > high)[..., None], rgb("#fbdcff"), rgb("#e2e2ff"))
        return layer(tint, a)
    return looped(250, 2, draw)


def ash():
    def draw(x, y):
        wx = x + 50 * (noise(x / 80, y / 50, 41, 5) - 0.5)
        wy = y + 34 * (noise(x / 80, y / 50, 42, 5) - 0.5)
        puff = noise(wx / 46, wy / 21, 43, 7, 0.55)
        ridge = 1 - np.abs(2 * noise(wx / 60, wy / 26, 44, 6, 0.55) - 1)
        lum = step(0.62 * puff + 0.38 * ridge, 0.40, 0.80) * (0.55 + 0.45 * noise(x / 110, y / 70, 45, 3)) * (1 - step(y, 88, 156))
        c = ramp(lum, [(0, "#0a0000"), (0.25, "#3a0000"), (0.55, "#7a0000"), (0.8, "#a80200"), (1, "#c81404")])
        return c + (0.62 * step(y, 150, 226) ** 1.6)[..., None] * np.array([1, 0.03, 0], np.float32)
    return dither(np.clip(looped(250, 2, draw), 0, 1))


def volcano():
    """The mountain of render_terrain cut out along its ridge, its foot carried on to both sides."""
    c = wider(rt.volcano_sky, 4)
    x, y = still(250, 4)
    p = np.array(rt.PEAK, float).T
    top = np.interp(x, p[0], p[1]) + 5 * (noise(x / 9, 0 * y + 0.5, 46, 5) - 0.5)
    rock = step(y - top, -0.35, 0.35)
    glow = 0.55 * np.exp(-(((x - 247) / (26 + 0.42 * np.abs(y - 134))) ** 2)) * np.exp(-((np.clip(134 - y, 0, 200) / 60) ** 2))
    # above the ridge only the glow of the crater is kept
    c = mix(np.broadcast_to(rgb("#d8230a"), c.shape).copy(), c, rock)
    return layer(c, np.maximum(rock, glow * (0.4 + noise(x / 30, y / 18, 53, 5))))


# ---------------------------------------------------------------- undersea, tornado

def deep():
    def draw(x, y):
        bend = 10 * np.sin((x - 60) / 512 * 2 * np.pi)
        c = ramp(y + bend * step(y, 0, 40) * step(-y, -200, -150), [(0, "#244645"), (30, "#244645"), (62, "#153a39"), (92, "#092526"), (118, "#082222"), (142, "#0e2f2f"), (172, "#1f403f"), (190, "#244645"), (200, "#244645")])
        mist = noise(x / 90, y / 22, 61, 6) - 0.5
        return c * (1 + 0.42 * mist * step(y, 6, 50) * step(-y, -196, -160))[..., None]
    return dither(np.clip(looped(200, 2, draw), 0, 1), 2)


def tornado():
    """The spray walls beside the tornado, wide enough to fill the sides of a phone screen."""
    x, y = still(330, 2)
    # outside the original picture the walls thin out far more slowly
    own = rt.grid
    rt.grid = lambda w, h, k: (np.where(x < 14, 14 - (14 - x) * 0.45, np.where(x > 496, 496 + (x - 496) * 0.45, x)), y)
    try:
        return rt.spray_walls()
    finally:
        rt.grid = own


def tornado_top():
    return wider(rt.cloud_fringe, 3)


LAYERS = [blue, blue_high, blue_clouds, storm, storm_low, night, night_smoke, arctic, arctic_veil, ash, volcano, deep, tornado, tornado_top]


def save(name, folder, ext):
    a = globals()[name]()
    img = Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8), "RGBA" if a.shape[2] == 4 else "RGB")
    out = folder / f"{name}.{ext}"
    img.save(out, **({"quality": 90, "method": 6} if ext == "webp" else {}))
    return f"{name} {img.size} {out.stat().st_size // 1024} KB"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*", help="layer names, such as storm")
    ap.add_argument("--preview", type=Path, help="write PNG files in this folder instead of the game files")
    args = ap.parse_args()
    folder = args.preview or ROOT / "extracted" / "rescueblade" / "assets" / "bitmaps_hd" / "sky"
    folder.mkdir(parents=True, exist_ok=True)
    names = [f.__name__ for f in LAYERS if not args.only or f.__name__ in args.only]
    with ProcessPoolExecutor(max_workers=3) as pool:
        for line in pool.map(save, names, [folder] * len(names), ["png" if args.preview else "webp"] * len(names)):
            print(line)


if __name__ == "__main__":
    main()
