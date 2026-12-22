"""Redraws the HD ground and sky textures of both games, for the "Graphics: HD" set: animated sea
(2:1-20 and copies 2:71-88), animated shore (2:24-63), sand, snow, lava, sea bed, the skies and
the bands that blend them into the horizon.

Ground tiles are 128x64 (lava 64x64), laid side by side and mapped onto quads in perspective, the
far row above the near one. So every tile is made of periodic noise: it repeats left to right, and
top to bottom so that the two rows meet without a seam. The sea is a sum of waves whose periods
divide the 20 frame loop while the whole pattern moves down by one tile per loop, as in the
original, so the loop closes too. The shore is the sea fading into the sand at the width measured
on the originals: its edge columns are exactly those of the neighbouring tiles.

Everything is numpy, no Blender. Run it after scripts/upscale_hd_assets.py, which would overwrite
these files.

Needs: pip install numpy pillow
Run from the repository root:
  python scripts/render_terrain.py [--only CAST_MEMBER ...] [--preview DIR]
"""

from __future__ import annotations

import argparse
import json
import math
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
GAMES = ("rescueblade", "bermuda")
FRAMES = 20
TILE = 4  # sea and shore: 60 frames, kept at the size they had
STILL = 8  # single ground tiles


# ---------------------------------------------------------------- helpers

def rgb(h):
    return np.array([int(h[i : i + 2], 16) for i in (1, 3, 5)], np.float32) / 255


def step(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def mix(c, d, a):
    d = rgb(d) if isinstance(d, str) else d
    a = np.asarray(a)[..., None]
    return c * (1 - a) + d * a


def ramp(x, stops):
    """Colour along x: stops are (position, colour)."""
    p = [s[0] for s in stops]
    c = np.array([rgb(s[1]) for s in stops])
    return np.stack([np.interp(x, p, c[:, k]) for k in range(3)], -1).astype(np.float32)


def freqs(w, h, k):
    """Angular frequencies per original pixel of a w x h tile sampled k times per pixel."""
    return np.meshgrid(2 * math.pi * np.fft.fftfreq(w * k, 1 / k), 2 * math.pi * np.fft.fftfreq(h * k, 1 / k))


def field(w, h, k, size, seed, stretch=(1.0, 1.0), angle=0.0, slope=1.6):
    """Periodic smooth noise (mean 0, deviation 1) with features of about size pixels, longer by
    stretch along angle (degrees, clockwise)."""
    kx, ky = freqs(w, h, k)
    t = math.radians(angle)
    a, b = kx * math.cos(t) + ky * math.sin(t), -kx * math.sin(t) + ky * math.cos(t)
    q = np.hypot(a * stretch[0], b * stretch[1]) * size / math.pi
    amp = np.where(q > 0, np.minimum(q, 1) ** 0.5 * (1 + q * q) ** (-slope), 0)
    white = np.random.default_rng(seed).normal(size=kx.shape)
    f = np.fft.ifft2(np.fft.fft2(white) * amp).real
    return (f / f.std()).astype(np.float32)


def lit(z, k, light=(-0.5, -0.6, 0.62)):
    """Lambert shading of a periodic height field in pixels, 1 for a flat spot."""
    gx = (np.roll(z, -1, 1) - np.roll(z, 1, 1)) * k / 2
    gy = (np.roll(z, -1, 0) - np.roll(z, 1, 0)) * k / 2
    l = np.array(light) / np.linalg.norm(light)
    return (-gx * l[0] - gy * l[1] + l[2]) / np.sqrt(1 + gx**2 + gy**2) / l[2]


def shrink(img, n):
    h, w = img.shape[0] // n, img.shape[1] // n
    return img[: h * n, : w * n].reshape(h, n, w, n, -1).mean((1, 3))


def sample(img, x, y):
    """Bilinear lookup in a periodic image, x and y in samples."""
    h, w = img.shape[:2]
    x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int)
    fx, fy = x - x0, y - y0
    a, b = img[y0 % h, x0 % w], img[y0 % h, (x0 + 1) % w]
    c, d = img[(y0 + 1) % h, x0 % w], img[(y0 + 1) % h, (x0 + 1) % w]
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy


# ---------------------------------------------------------------- sea, sand and shore

SS = 2


@lru_cache(None)
def sea(frame):
    """Frame 1-20 of the sea: choppy waves seen from the helicopter, foam where crests fold."""
    k = TILE * SS
    kx, ky = freqs(128, 64, k)
    q = np.hypot(kx, ky)
    q1 = np.maximum(q, 1e-6)
    t = (frame - 1) / FRAMES
    # crests run down to the right, as in the original
    along = (-0.40 * kx + 0.917 * ky) / q1
    peak = 2 * math.pi / 27
    amp = np.exp(-((np.log(q1 / peak) / 0.42) ** 2)) * np.abs(along) ** 3
    amp += 0.30 * (q1 / peak) ** -1.7 * (q1 > peak) * np.exp(-((q1 * 0.42) ** 2)) * (0.25 + 0.75 * np.abs(along))
    amp[0, 0] = 0
    white = np.fft.fft2(np.random.default_rng(41).normal(size=q.shape))
    turns = np.round(0.8 * np.sqrt(q1 / peak)) * np.sign(along)
    phase = np.exp(-1j * (ky * 64 * t + 2 * math.pi * turns * t))
    spec = white * amp
    scale = 1.25 / np.fft.ifft2(spec).real.std()
    spec = spec * scale * phase

    def out(m):
        return np.fft.ifft2(spec * m).real

    z = out(1)
    lam = 1.5
    dx, dy = out(-1j * kx / q1), out(-1j * ky / q1)
    fold = 1 + lam * out(-kx * kx / q1) * -1 + lam * out(-ky * ky / q1) * -1
    # sharpen the crests: look the field up where the water came from
    yy, xx = np.mgrid[0 : 64 * k, 0 : 128 * k].astype(np.float32)
    z = sample(z, xx + lam * dx * k, yy + lam * dy * k)
    fold = sample(fold, xx + lam * dx * k, yy + lam * dy * k)
    # foam texture drifts with the swell
    move = 64 * k * t
    patch = sample(field(128, 64, k, 15, 7, (1.6, 1), 28), xx, yy - move)
    lace = sample(field(128, 64, k, 2.1, 9, (1.8, 1), 24, 1.2), xx + 2 * dx * k, yy - move + 2 * dy * k)
    fine = sample(field(128, 64, k, 0.9, 11, (2.2, 1), 16, 1.1), xx, yy - move)
    press = 0.72 * (z / z.std()) - 0.35 * (fold - fold.mean()) / fold.std() + 0.55 * patch
    crest = press + 0.40 * (1 - 2 * np.minimum(np.abs(lace), 1)) + 0.26 * fine
    foam = step(crest, 0.38, 0.86)
    haze = step(press + 0.25 * lace, 0.0, 1.35)
    shade = lit(z * 1.1, k, (-0.35, -0.75, 0.6))
    c = ramp(0.5 * z / z.std() + 0.9 * (shade - 1), [(-1.6, "#1b4241"), (-0.6, "#265252"), (0.3, "#336664"), (1.0, "#4b8c87"), (1.8, "#7dbdb5")])
    c = mix(c, "#5fa39d", 0.62 * haze)
    c = mix(c, "#93cbc4", 0.7 * step(crest, 0.15, 0.7))
    c = mix(c, ramp(shade + 0.1 * fine, [(0.5, "#b4e2dc"), (1.0, "#e2fbf6"), (1.3, "#ffffff")]), foam)
    return shrink(c, SS)


@lru_cache(None)
def sand(k=STILL):
    """Dry sand with low dunes and wind ripples."""
    dunes = field(128, 64, k, 20, 3, (1.7, 1), 14)
    ripples = field(128, 64, k, 3.4, 5, (3.6, 1), 11, 1.8)
    patch = step(field(128, 64, k, 17, 6, (1.7, 1), 16), -0.5, 1.1)
    grain = field(128, 64, k, 0.35, 8, slope=0.8)
    z = 0.62 * dunes + 0.27 * ripples * (0.35 + patch)
    s = lit(z, k, (-0.42, -0.62, 0.66)) + 0.035 * grain
    c = ramp(s, [(0.4, "#a89a58"), (0.66, "#cbbd78"), (0.86, "#e6da98"), (1.02, "#fbf3ac"), (1.3, "#fffdbe")])
    c = mix(c, "#cdbf7c", 0.34 * step(-dunes, 0.3, 1.8))
    sparkle = field(128, 64, k, 0.5, 12, slope=0.7)
    return mix(c, "#8d7f45", 0.35 * step(sparkle, 2.6, 3.4))


# share of sand from the sand side to the sea side of a shore tile, measured on 2:24-43
SHORE = [(0, 1.0), (8, 1.0), (16, 0.96), (32, 0.86), (48, 0.73), (64, 0.57), (80, 0.38), (96, 0.24), (112, 0.12), (122, 0.02), (128, 0.0)]


@lru_cache(None)
def shore(frame, sand_left):
    s, d = sea(frame), np.asarray(shrink(sand(STILL), STILL // TILE))
    h, w = s.shape[:2]
    x = (np.arange(w) + 0.5) / TILE
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    inside = step(x, 0, 20) * step(-x, -128, -108)
    far = 128 - x if not sand_left else x
    # tongues of water: the edge wavers, but not at the sides, where the next tile begins
    t = (frame - 1) / FRAMES
    wave = sample(field(128, 64, TILE, 22, 15, (1.5, 1), 24), xx, yy - h * t)
    reach = far[None] + wave * 6 * inside[None]
    p = np.array(SHORE).T
    dry = np.interp(reach, p[0], p[1]).astype(np.float32)
    wet = np.exp(-(((dry - 0.6) / 0.24) ** 2)) * inside
    bed = mix(d, d * np.array([0.72, 0.72, 0.66], np.float32), wet)
    water = mix(s, "#7f9a80", 0.35 * dry)
    c = mix(water, bed, dry)
    # foam rides over the wet sand, thinner towards the beach
    light = s.min(-1)
    foam = step(light, 0.55, 0.86) * step(-dry, -1.0, -0.62)
    return mix(c, "#fbfff4", 0.8 * foam * inside)


def snow():
    k = STILL
    drift = field(128, 64, k, 15, 21, (1.7, 1), 14)
    crust = field(128, 64, k, 2.6, 22, (1.7, 1), 14, 1.4)
    grain = field(128, 64, k, 0.4, 23, slope=0.8)
    s = lit(0.8 * drift + 0.22 * crust, k, (-0.5, -0.55, 0.67)) + 0.03 * grain
    c = ramp(s, [(0.45, "#7f9ccc"), (0.72, "#a9bdec"), (0.95, "#cbd0fa"), (1.12, "#e6e2fd"), (1.35, "#ffffff")])
    c = mix(c, "#f7dcf4", 0.8 * step(field(128, 64, k, 13, 24, (1.4, 1), 10), 0.25, 1.4))
    c = mix(c, "#93c0e8", 0.55 * step(field(128, 64, k, 15, 25, (1.5, 1), 14), 0.7, 1.9))
    spark = field(128, 64, k, 0.45, 26, slope=0.7)
    return mix(c, "#ffffff", 0.9 * step(spark, 2.5, 3.2))


# lava pools as (x, y, half width, half height); those on the sides are shared, so any two tiles match
POOLS = {
    "both": [(0, 16, 6.4, 5.8), (0, 48.4, 9.6, 5.0)],
    69: [(29.5, 11.6, 5.8, 4.4), (43, 12.8, 9.5, 3.0), (57.4, 13.8, 5, 3.4), (24.6, 29.6, 7.4, 2.2), (32, 42, 7.6, 6.2), (41.4, 42.6, 3.2, 3.0)],
    70: [],
}


def lava(member):
    k = STILL
    n = 64 * k
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32) / k
    wx, wy = 1.7 * field(64, 64, k, 6, 31), 1.2 * field(64, 64, k, 6, 32)
    # basalt: cooled plates with cracks between them
    rng = np.random.default_rng(33)
    px, py = rng.uniform(0, 64, 46), rng.uniform(0, 64, 46)
    best, second, who = np.full((n, n), 1e9, np.float32), np.full((n, n), 1e9, np.float32), np.zeros((n, n), int)
    for i in range(46):
        ax = np.abs((xx + wx - px[i] + 32) % 64 - 32)
        ay = np.abs((yy + wy - py[i] + 32) % 64 - 32) * 1.7
        q = np.hypot(ax, ay)
        near = q < best
        second = np.where(near, best, np.minimum(second, q))
        who, best = np.where(near, i, who), np.where(near, q, best)
    gap = second - best
    crack = np.exp(-((gap / 0.7) ** 2))
    rope = field(64, 64, k, 2.4, 34, (3, 1), 14)
    z = 1.3 * step(gap, 0, 3.4) + 0.24 * rope + 0.10 * field(64, 64, k, 0.7, 35)
    s = lit(z, k, (-0.5, -0.65, 0.5))
    c = ramp(s * 0.85 + 0.22 * (rng.random(46)[who] - 0.5), [(0.2, "#050305"), (0.65, "#1a1018"), (1.0, "#2a1b27"), (1.45, "#4c3a50"), (1.9, "#86708c")])
    heat = np.zeros((n, n), np.float32)
    for x, y, a, b in POOLS["both"] + POOLS[member]:
        ax = np.abs((xx + 0.8 * wx - x + 32) % 64 - 32) / a
        ay = np.abs((yy + 0.8 * wy - y + 32) % 64 - 32) / b
        heat = np.maximum(heat, 1.55 - np.hypot(ax, ay))
    glow = np.clip(heat + 0.35, 0, 1) ** 2
    c = c + glow[..., None] * np.array([0.42, 0.07, 0.0], np.float32) * (0.5 + 0.8 * s[..., None])
    c = mix(c, "#e0390a", np.clip(crack * step(heat, -0.35, 0.5), 0, 1) * 0.9)
    skin = 0.16 * field(64, 64, k, 3, 36, (2.4, 1), 8) + 0.3 * crack
    hot = heat + skin
    c = mix(c, ramp(hot, [(0.5, "#5a0a02"), (0.7, "#c92a02"), (0.88, "#f77905"), (1.08, "#ffb612"), (1.35, "#ffe25a"), (1.7, "#fff6c0")]), step(hot, 0.48, 0.66))
    return np.clip(c, 0, 1)


def sea_bed():
    """Deep water above, sand below: only the sides repeat."""
    k = STILL
    n = 64 * k
    y = np.broadcast_to(((np.arange(n) + 0.5) / k)[:, None], (n, 128 * k)).astype(np.float32)
    drift = field(128, 64, k, 20, 51, (2.2, 1), 6)
    ripples = field(128, 64, k, 3.0, 52, (3.4, 1), 5, 1.8)
    grain = field(128, 64, k, 0.4, 53, slope=0.8)
    s = lit(0.7 * drift + 0.24 * ripples, k, (-0.3, -0.7, 0.62)) + 0.03 * grain
    ground = ramp(s, [(0.4, "#6d7750"), (0.8, "#a3aa78"), (1.05, "#cdd098"), (1.35, "#eeeebb")])
    ground = mix(ground, "#6f8f76", 0.35 * step(-drift, 0.2, 1.6))
    x = (np.arange(128 * k) + 0.5) / k
    pool = np.exp(-(((x - 64) / 44) ** 2)) * step(x, 0, 20) * step(-x, -128, -108)
    clear = step(y + 2.4 * drift, 12, 62) * (0.86 + 0.34 * pool[None])
    return mix(np.broadcast_to(rgb("#244645"), (n, 128 * k, 3)).copy(), ground, np.clip(clear, 0, 1) * step(y, 3, 24))


# ---------------------------------------------------------------- skies

def grid(w, h, k):
    yy, xx = np.mgrid[0 : h * k, 0 : w * k].astype(np.float32)
    return (xx + 0.5) / k, (yy + 0.5) / k


def noise(x, y, seed, octaves=6, gain=0.5):
    """Value noise in 0..1 at free coordinates."""
    rng = np.random.default_rng(seed)
    tot, amp, out = 0, 1.0, 0
    for o in range(octaves):
        g = rng.random((64, 64)).astype(np.float32)
        xs, ys = x * 2**o + 13.7 * o, y * 2**o + 7.3 * o
        x0, y0 = np.floor(xs).astype(int), np.floor(ys).astype(int)
        fx, fy = xs - x0, ys - y0
        fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
        a = g[y0 % 64, x0 % 64] * (1 - fx) + g[y0 % 64, (x0 + 1) % 64] * fx
        b = g[(y0 + 1) % 64, x0 % 64] * (1 - fx) + g[(y0 + 1) % 64, (x0 + 1) % 64] * fx
        out = out + amp * (a * (1 - fy) + b * fy)
        tot += amp
        amp *= gain
    return out / tot


def dither(c, seed=1):
    """Half a level of noise, against bands in the gradients."""
    return c + (np.random.default_rng(seed).random(c.shape[:2])[..., None] - 0.5) / 255


def calm(c, k, margin=44, soft=16):
    """The widened view stretches the edge columns of a sky outwards, which turns any detail there
    into stripes. So near the sides the picture melts into a copy blurred from top to bottom."""
    w = np.hanning(2 * soft * k + 3)[1:-1].astype(np.float32)
    n = len(w) // 2
    pad = np.pad(c, ((n, n), (0, 0), (0, 0)), "edge")
    edge = margin * k
    out = c.copy()
    for part in (slice(0, edge), slice(c.shape[1] - edge, None)):
        blurred = np.apply_along_axis(lambda q: np.convolve(q, w / w.sum(), "valid"), 0, pad[:, part])
        x = (np.arange(edge) + 0.5) / edge
        a = step(x if part.start else 1 - x, 0.0, 0.92)[None, :, None]
        out[:, part] = c[:, part] * (1 - a) + blurred * a
    return out


# tops of the two cloud banks of the original, as (x, y)
CLOUDS = [
    [(20, 220), (28, 203), (44, 190), (62, 188), (80, 188), (92, 194), (108, 197), (124, 198), (138, 191), (150, 180), (160, 176), (172, 189), (186, 184), (198, 194), (214, 204), (228, 211), (242, 220)],
    [(290, 222), (304, 208), (318, 199), (334, 195), (346, 186), (358, 174), (370, 175), (380, 184), (394, 187), (410, 184), (420, 196), (436, 202), (446, 192), (456, 180), (468, 178), (478, 190), (490, 203), (506, 222)],
]


def cloud_bank(x, y, bank, base, b):
    """A bank of cumulus under the outline `bank`, flat at `base`; b picks its noise. Returns (colour, alpha)."""
    rng = np.random.default_rng(60 + b)
    px, py = np.array(bank, float).T
    # heads crowd under the outline, small ones on top of big ones
    heads = []
    for size, n in ((13, 26), (8, 60), (4.6, 120)):
        for _ in range(n):
            cx = rng.uniform(px[0] + 6, px[-1] - 6)
            r = size * rng.uniform(0.7, 1.25)
            top = np.interp(cx, px, py) + r * 0.95
            if top < base:
                heads.append((cx, top + (base - 2 - top) * rng.random() ** 1.7, r))
    wx = x + 9 * (noise(x / 8, y / 8, 11 + b, 6, 0.6) - 0.5)
    wy = y + 9 * (noise(x / 8, y / 8, 13 + b, 6, 0.6) - 0.5)
    z = np.full(x.shape, -9.0, np.float32)
    for cx, cy, r in sorted(heads, key=lambda q: q[2]):
        q2 = ((wx - cx) ** 2 + ((wy - cy) * 1.1) ** 2) / r**2
        z = np.maximum(z, np.where(q2 < 2.5, r * (np.sqrt(np.clip(1 - q2, 0, 1)) - 0.55 * np.clip(q2 - 1, 0, 9)) + 0.35 * r, -9))
    fluff = noise(x / 5, y / 5, 15 + b, 6, 0.6)
    z = z + 5.0 * (fluff - 0.5)
    alpha = step(z, -1.2, 4.2) * (1 - step(y + 6 * (fluff - 0.5), base - 5, base + 8))
    # soft light from above, and from the left
    up = z - np.roll(z, 7, 0)
    side = z - np.roll(z, 5, 1)
    light = 0.55 + 0.055 * np.clip(up, -9, 9) + 0.03 * np.clip(side, -9, 9) - 0.55 * step(y, base - 26, base + 4)
    tone = ramp(light, [(-0.1, "#c9d5e6"), (0.25, "#dbe6f3"), (0.55, "#eef5fd"), (0.85, "#ffffff")])
    return tone, alpha


def blue_sky():
    k = 3
    x, y = grid(512, 250, k)
    c = ramp(y + 6 * np.sin(x / 130), [(0, "#76bbff"), (120, "#77bbff"), (150, "#8cc6ff"), (180, "#b1d7ff"), (205, "#cfe6ff"), (235, "#e2f0ff"), (250, "#ebf4ff")])
    # high streaks, upper right
    streak = noise(x / 46 + y / 40, (y + 0.10 * x) / 7, 3, 6) * 0.65 + 0.35 * noise(x / 120, y / 30, 4, 3)
    where = np.exp(-(((y - 62 + 0.03 * (x - 300)) / 27) ** 2)) * step(x, 110, 380)
    c = mix(c, "#d9e8ff", 0.62 * where * step(streak, 0.42, 0.74))
    c = calm(c, k)
    for b, bank in enumerate(CLOUDS):
        tone, alpha = cloud_bank(x, y, bank, 220 + b * 2, b)
        c = mix(c, tone, 0.9 * alpha)
    haze = step(y, 205, 250)
    return dither(mix(c, "#ebf4ff", 0.55 * haze))


def storm_sky():
    k = 3
    x, y = grid(512, 249, k)
    warp = 26 * (noise(x / 120, y / 60, 5, 4) - 0.5)
    c = ramp(y + warp, [(0, "#181818"), (30, "#141416"), (80, "#1f1f22"), (125, "#34343a"), (155, "#3f3e45"), (185, "#605d68"), (215, "#7a7682"), (249, "#96939c")])
    roll = noise((x + warp) / 84, (y + 0.6 * warp) / 27, 7, 6, 0.42)
    roll2 = noise((x - warp) / 40, y / 15, 9, 6, 0.5)
    amount = 0.25 + 0.75 * step(y, 40, 190)
    c = c * (1 + (0.85 * (roll - 0.5) + 0.3 * (roll2 - 0.5)) * amount)[..., None]
    # bellies of cloud lit from below, and dark shelves
    belly = step(roll, 0.52, 0.76) * step(y, 120, 200)
    c = mix(c, "#a9a4b0", 0.22 * belly)
    shelf = np.exp(-(((y - 150 - 14 * (noise(x / 60, 0 * y, 12, 4) - 0.5)) / 9) ** 2)) * step(noise(x / 90, y / 40, 13, 3), 0.4, 0.62)
    c = mix(c, "#29282d", 0.6 * shelf)
    torn = np.exp(-((((x - 335) + 0.55 * (y - 110)) / 48) ** 2 + ((y - 108) / 42) ** 2)) * step(noise(x / 30 + y / 26, y / 34, 14, 6), 0.35, 0.75)
    c = mix(c, "#5e5e60", 0.7 * torn)
    rain = noise(x / 5 + y / 26, y / 170, 17, 3) - 0.5
    c = c + (0.05 * rain * step(y, 160, 235))[..., None]
    return dither(np.clip(calm(c, k), 0, 1))


STARS = [(48, 19), (112, 4), (199, 30), (38, 51), (98, 50), (146, 41), (54, 71), (201, 59), (319, 38), (353, 2), (407, 32), (481, 25), (443, 55), (471, 109), (230, 87)]
SEAS = [(384, 51, 7, 6.6), (374, 68, 9.6, 6), (393, 67, 9, 7), (415, 64, 7, 7.4), (408, 71, 5, 4), (436, 73, 7, 9), (424, 83, 7, 6), (382, 80, 5, 3.6), (411, 45, 6, 2.6), (420, 50, 4, 4)]


def moon_sky():
    k = 4
    x, y = grid(512, 250, k)
    wave = 24 * (noise(x / 84, 0 * y, 5, 3) - 0.5) + 14 * (noise(x / 42, y / 30, 6, 5) - 0.5)
    c = ramp(y + wave * step(y, 60, 150), [(0, "#0e0018"), (50, "#10011a"), (95, "#170010"), (150, "#1c000c"), (172, "#36000a"), (200, "#430004"), (250, "#4b0001")])
    blue = np.exp(-(((x - 440) / 130) ** 2 + ((y - 14) / 62) ** 2)) + 0.45 * np.exp(-(((x - 170) / 120) ** 2 + ((y - 16) / 48) ** 2))
    c = mix(c, "#24003f", 0.95 * np.clip(blue, 0, 1))
    smoke = step(noise(x / 58, y / 24, 8, 6), 0.46, 0.74) * step(y, 90, 160) * (1 - step(y, 215, 245))
    c = mix(c, "#170009", 0.55 * smoke)
    rng = np.random.default_rng(4)
    many = [(px, py, 0.55, 0.8) for px, py in STARS] + [(*rng.uniform((4, 2), (508, 105)), 0.32, rng.uniform(0.12, 0.35)) for _ in range(70)]
    for px, py, r, a in many:
        c = c + (a * np.exp(-(((x - px) ** 2 + (y - py) ** 2) / r**2)) * (1 - 0.6 * step(py, 60, 120)))[..., None] * np.array([0.8, 0.82, 1], np.float32)
    # the moon: seas, craters with bright rims, rays; its lower left sinks into the smoke
    X, Y, R = 398, 87.3, 50.4
    u, v = (x - X) / R, (y - Y) / R
    r2 = u * u + v * v
    z = np.sqrt(np.clip(1 - r2, 0, 1))
    wx, wy = x + 9 * (noise(x / 7, y / 7, 21) - 0.5), y + 9 * (noise(x / 7, y / 7, 22) - 0.5)
    dark = 0 * x
    for px, py, a, b in SEAS:
        dark = np.maximum(dark, 1 - step(np.hypot((wx - px) / a, (wy - py) / b), 0.6, 1.5))
    tone = 0.80 + 0.5 * (noise(x / 7, y / 7, 23, 7, 0.62) - 0.5) - 0.30 * dark
    bump = 0.8 * noise(x / 3.2, y / 3.2, 24, 5, 0.55)
    for _ in range(260):
        a, q = rng.uniform(0, 2 * math.pi), math.sqrt(rng.random()) * 0.97
        cx, cy, f = X + R * q * math.cos(a), Y + R * q * math.sin(a), math.sqrt(1 - q * q)
        r = 0.5 + 2.6 * rng.random() ** 6
        ex, ey = x - cx, y - cy
        s = ex * math.cos(a) + ey * math.sin(a)
        g = np.hypot(s / max(f, 0.3), -ex * math.sin(a) + ey * math.cos(a)) / r
        bump = bump - 0.10 * r * np.exp(-((g / 0.8) ** 2)) + 0.09 * r * np.exp(-(((g - 1) / 0.24) ** 2))
    ang = np.arctan2(y - 73, x - 402)
    rays = np.exp(-np.hypot(x - 402, y - 73) / 17) * step(noise(ang * 5 + 40, 0 * y, 27, 3), 0.45, 0.8)
    tone = tone + 0.32 * rays
    gx, gy = np.gradient(bump, axis=1) * k, np.gradient(bump, axis=0) * k
    face = tone * (0.86 + 0.2 * z) * np.clip(1 - 0.55 * gx + 0.55 * gy * -1, 0.45, 1.6)
    moon = ramp(face, [(0.2, "#3f4736"), (0.5, "#8a937c"), (0.75, "#c3c9ad"), (0.98, "#eef2d8"), (1.25, "#ffffef")])
    edge = y - (81 + 0.43 * (x - 350)) + 13 * (noise(x / 17, y / 15, 28, 6) - 0.5)
    show = step(np.sqrt(r2), 1.008, 0.992) * (1 - step(edge, -12, 22))
    c = mix(c, moon, show)
    c = c + (0.10 * np.exp(-np.clip(np.sqrt(r2) - 1, 0, 9) * 5) * (r2 > 1) * (1 - step(edge, -30, 10)))[..., None] * np.array([0.8, 0.85, 0.7], np.float32)
    return dither(np.clip(c, 0, 1))


def arctic_sky():
    k = 3
    x, y = grid(512, 250, k)
    bow = ((x - 256) / 256) ** 2
    c = ramp(y - 26 * bow, [(-30, "#1f58ff"), (0, "#2d69ff"), (30, "#4d8aff"), (62, "#6cadff"), (92, "#76bbff"), (135, "#7abaff"), (162, "#8dbdff"), (185, "#b2c3ff"), (208, "#d6c7ff"), (232, "#e9c9ff"), (250, "#edcbff")])
    veil = noise(x / 90 + y / 60, (y + 0.05 * x) / 9, 31, 6, 0.55)
    band = np.exp(-(((y - 150) / 34) ** 2))
    c = mix(c, "#e2e2ff", 0.30 * band * step(veil, 0.45, 0.78))
    low = np.exp(-(((y - 226) / 13) ** 2)) * step(noise(x / 70, y / 5, 32, 6), 0.46, 0.72)
    return dither(calm(mix(c, "#fbdcff", 0.4 * low), k))


PEAK = [(-10, 224), (6, 222), (52, 222), (62, 217), (74, 208), (102, 207), (124, 199), (156, 181), (184, 168), (206, 152), (226, 135), (240, 130), (259, 130), (274, 141), (290, 148), (318, 167), (344, 183), (362, 191),
        (382, 192), (404, 200), (422, 205), (440, 206), (456, 215), (482, 226), (522, 226)]
# rivers of lava: width at the top and bottom, then points
RIVERS = [
    (1.0, 0.55, [(243, 137), (232, 145), (222, 152), (214, 156), (206, 163), (202, 174), (190, 181), (174, 184), (163, 186), (157, 196), (146, 206), (144, 209), (133, 212), (126, 218), (122, 226), (106, 230), (88, 231), (86, 235)]),
    (0.5, 0.4, [(145, 209), (150, 216), (158, 221), (168, 226), (173, 233)]),
    (2.0, 3.4, [(246, 136), (247, 148), (244, 160), (238, 170), (240, 180), (246, 190), (248, 200), (246, 212), (247, 224), (246, 238)]),
    (0.5, 0.35, [(239, 170), (230, 177), (220, 181), (213, 189)]),
    (1.3, 1.1, [(254, 137), (262, 149), (270, 157), (280, 166), (286, 176), (289, 188), (293, 200), (295, 210), (290, 222), (287, 232), (292, 240)]),
    (1.1, 1.8, [(292, 202), (304, 209), (314, 216), (322, 226), (330, 232), (346, 236), (362, 237)]),
    (1.2, 1.2, [(232, 238), (246, 236), (262, 238), (278, 239), (294, 240)]),
]


def volcano_sky():
    k = 4
    x, y = grid(512, 250, k)
    # glowing ash clouds
    wx = x + 50 * (noise(x / 80, y / 50, 41, 5) - 0.5)
    wy = y + 34 * (noise(x / 80, y / 50, 42, 5) - 0.5)
    puff = noise(wx / 46, wy / 21, 43, 7, 0.55)
    ridge = 1 - np.abs(2 * noise(wx / 60, wy / 26, 44, 6, 0.55) - 1)
    sheet = 0.62 * puff + 0.38 * ridge
    cover = 1 - step(y + 0.05 * np.abs(x - 245), 84, 150)
    lum = step(sheet, 0.40, 0.80) * (0.55 + 0.45 * noise(x / 110, y / 70, 45, 3)) * cover
    c = ramp(lum, [(0, "#0a0000"), (0.25, "#3a0000"), (0.55, "#7a0000"), (0.8, "#a80200"), (1, "#c81404")])
    plume = np.exp(-(((x - 247) / (26 + 0.42 * np.abs(y - 134))) ** 2)) * np.exp(-((np.clip(134 - y, 0, 200) / 74) ** 2)) * (y < 150)
    c = c + (0.36 * plume * (0.35 + 1.0 * puff))[..., None] * np.array([1, 0.10, 0.02], np.float32)
    horizon = step(y, 150, 226) ** 1.6 * (0.5 + 0.5 * step(np.abs(x - 256), 60, 220))
    c = c + (0.7 * horizon)[..., None] * np.array([1, 0.03, 0], np.float32)
    c = calm(c, k)
    # the mountain
    p = np.array(PEAK, float).T
    top = np.interp(x, p[0], p[1]) + 5 * (noise(x / 9, 0 * y + 0.5, 46, 5) - 0.5)
    rim = y - top
    rock = 13 * noise((x + 0.35 * np.sign(x - 247) * y) / 17, y / 26, 47, 6, 0.5) + 2.2 * noise(x / 6, y / 6, 48, 5)
    gx, gy = np.gradient(rock, axis=1) * k, np.gradient(rock, axis=0) * k
    shade = np.clip(0.4 - 0.32 * gx * np.sign(x - 247) * -1 - 0.4 * gy, 0, 1.6)
    ground = shade[..., None] * np.array([0.085, 0.028, 0.026], np.float32)
    # distance to the rivers
    jx = x + 7.0 * (noise(x / 7, y / 7, 49, 5) - 0.5)
    jy = y + 5.0 * (noise(x / 7, y / 7, 50, 5) - 0.5)
    fire, glow = 0 * x, 0 * x
    for w0, w1, pts in RIVERS:
        near = np.full(x.shape, 1e9, np.float32)
        wide = np.zeros(x.shape, np.float32)
        for i, (a, b) in enumerate(zip(pts, pts[1:])):
            ax, ay, bx, by = *a, *b
            t = np.clip(((jx - ax) * (bx - ax) + (jy - ay) * (by - ay)) / ((bx - ax) ** 2 + (by - ay) ** 2), 0, 1)
            q = np.hypot(jx - ax - t * (bx - ax), jy - ay - t * (by - ay))
            wide = np.where(q < near, w0 + (w1 - w0) * (i + t) / (len(pts) - 1), wide)
            near = np.minimum(near, q)
        fire = np.maximum(fire, np.exp(-((near / (0.6 * wide)) ** 2)))
        glow = np.maximum(glow, np.exp(-near / (3.2 + 2.6 * wide)) * np.clip(0.45 + 0.35 * wide, 0, 1))
    crater = np.exp(-(((x - 247) / 14) ** 2 + ((y - 140) / 9) ** 2))
    foot = np.exp(-(((x - 247) / 19) ** 2 + ((y - 236) / 11) ** 2))
    glow = np.maximum(glow, np.maximum(0.95 * crater, 0.95 * foot))
    ember = step(noise(x / 15, y / 6, 51, 5), 0.60, 0.78) * step(y, 205, 226) * (1 - step(np.abs(x - 250), 200, 256))
    ground = ground + (np.maximum(0.72 * glow, 0.42 * ember) * (0.5 + 1.1 * shade))[..., None] * np.array([1, 0.075, 0.015], np.float32)
    flow = fire * (0.75 + 0.5 * noise(x / 2, y / 3.4, 52, 4))
    ground = mix(ground, ramp(flow, [(0.2, "#b01503"), (0.45, "#ee4a08"), (0.75, "#ff9a1c"), (1.05, "#ffe58a")]), step(fire, 0.16, 0.5))
    ground = ground + (0.35 * np.exp(-((rim / 1.1) ** 2)) * step(np.abs(x - 256), 10, 200))[..., None] * np.array([1, 0.05, 0.02], np.float32)
    c = mix(c, ground, step(rim, -0.35, 0.35))
    return dither(np.clip(c, 0, 1))


def deep_water():
    k = 2
    x, y = grid(512, 200, k)
    bend = 10 * np.sin((x - 60) / 512 * 2 * math.pi)
    c = ramp(y + bend * step(y, 0, 40) * step(-y, -200, -150), [(0, "#244645"), (30, "#244645"), (62, "#153a39"), (92, "#092526"), (118, "#082222"), (142, "#0e2f2f"), (172, "#1f403f"), (190, "#244645"), (200, "#244645")])
    mist = noise(x / 90, y / 22, 61, 6) - 0.5
    return dither(np.clip(c * (1 + 0.42 * mist * step(y, 6, 50) * step(-y, -196, -160))[..., None], 0, 1), 2)


def band(color, rows):
    """A flat colour that fades out: rows are (y, alpha 0-255)."""
    def draw():
        k = 2
        w, h = 512, 64 if rows[-1][0] > 28 else 28
        y = (np.arange(h * k) + 0.5) / k
        p = np.array(rows, float).T
        a = np.interp(y, p[0], p[1]) / 255
        a = np.convolve(np.pad(a, 6, "edge"), np.hanning(15)[1:-1] / np.hanning(15).sum(), "valid")
        img = np.empty((h * k, w * k, 4), np.float32)
        img[..., :3] = rgb(color)
        img[..., 3] = np.clip(a[:, None] + (np.random.default_rng(3).random((h * k, w * k)) - 0.5) / 255 * (a[:, None] > 0.01), 0, 1)
        return img
    return draw


FADE = [(0, 255), (5, 255), (7, 241), (9, 223), (11, 201), (13, 176), (15, 150), (17, 122), (19, 95), (21, 69), (23, 45), (25, 26), (27, 9), (28, 0)]
RISE = [(0, 0), (3, 2), (5, 12), (10, 31), (15, 48), (20, 68), (25, 90), (30, 115), (35, 138), (40, 163), (45, 188), (50, 209), (55, 228), (60, 246), (64, 253)]


def spray_walls():
    """3:217, the storm around the tornado: the grey stays at 136, only the sides are drawn."""
    k = 2
    x, y = grid(512, 330, k)
    c = np.full(x.shape, 136 / 255, np.float32)
    for side, (cx, cy, rx, ry) in enumerate(((14, 200, 142, 104), (496, 200, 136, 104))):
        u, v = x - cx, y - cy
        q, a = np.hypot(u / rx, v / ry), np.arctan2(v, u)
        swirl = a + (0.7 if side else -0.7) * q + 1.1 * (noise(x / 90, y / 90, 75 + side, 2, 0.4) - 0.5)
        # tufts drawn out from the middle, in three veils
        ca, sa = np.cos(swirl), np.sin(swirl)
        tuft = noise(2.6 * ca + 20, 2.6 * sa + 0.5 * q + 20, 71 + side, 5, 0.5)
        curl = noise((x + 14 * (tuft - 0.5)) / 40, y / 34, 73 + side, 5, 0.45)
        for size, low, soft, level in ((1.45, 0.45, 0.75, 0.42), (1.12, 0.45, 0.42, 0.55), (0.92, 0.5, 0.30, 0.55)):
            reach = size * (0.45 + 1.1 * tuft)
            body = 1 - step(q, reach * low, reach * low + soft)
            c = c + (0.965 - c) * np.clip(body * level * (0.7 + 0.6 * curl), 0, 1)
    edge = step(y, 40, 100) * step(-y, -316, -280)
    c = 136 / 255 + (c - 136 / 255) * edge
    return dither(np.repeat(c[..., None], 3, -1), 5)


def cloud_fringe():
    """3:218, torn underside of the storm cloud over the tornado."""
    k = 3
    x, y = grid(512, 64, k)
    drop = np.interp(x, [0, 60, 110, 180, 225, 262, 290, 330, 370, 430, 470, 512], [26, 34, 36, 42, 52, 54, 46, 38, 30, 38, 36, 30])
    lean = (x - 246) / 246
    curve = lean * 0.012 * y * y + 9 * (noise(x / 50, y / 40, 85, 3) - 0.5)
    wisp = noise((x + curve) / 21, y / 90, 81, 5, 0.5)
    fine = noise((x + 1.3 * curve) / 7, y / 60, 82, 4, 0.5)
    low = drop * (0.52 + 0.75 * wisp + 0.18 * (fine - 0.5))
    a = 1 - step(y, low * 0.5, low * 1.35 + 5)
    a = a * (0.90 + 0.10 * noise(x / 40, y / 20, 83, 4)) * (1 - step(y, 58, 64)) * (1 - 0.18 * step(np.abs(lean), 0.8, 1))
    c = ramp(noise(x / 40, y / 18, 84, 6), [(0.25, "#030304"), (0.5, "#0c0b0a"), (0.75, "#1f1b18")])
    return np.concatenate([c, np.clip(a, 0, 1)[..., None]], -1)


# ---------------------------------------------------------------- output

def assets():
    """(game that holds the original, cast, member, drawing)"""
    rb, bt = GAMES
    for f in range(1, FRAMES + 1):
        yield rb, 2, f, lambda f=f: sea(f)
    # copies of the sea that the undersea levels keep under other numbers
    for m in range(71, 89):
        yield rb, 2, m, None
    yield rb, 2, 23, sand
    for f in range(1, FRAMES + 1):
        yield rb, 2, 23 + f, lambda f=f: shore(f, True)
        yield rb, 2, 43 + f, lambda f=f: shore(f, False)
    yield rb, 2, 68, snow
    yield rb, 2, 69, lambda: lava(69)
    yield rb, 2, 70, lambda: lava(70)
    yield bt, 2, 68, sea_bed
    yield rb, 3, 44, blue_sky
    yield rb, 3, 94, storm_sky
    yield rb, 3, 138, moon_sky
    yield rb, 3, 170, arctic_sky
    yield rb, 3, 213, volcano_sky
    yield bt, 3, 153, deep_water
    yield rb, 2, 22, band("#244647", FADE)
    yield rb, 3, 171, band("#fec7fe", FADE)
    yield rb, 3, 214, band("#000000", FADE)
    yield bt, 3, 144, band("#244645", RISE)
    yield bt, 3, 217, spray_walls
    yield bt, 3, 218, cloud_fringe


def original(game, cast, member):
    return next((ROOT / "extracted" / game / "assets" / "bitmaps").glob(f"{cast}_{member:03d}__*.png"))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*", help="CAST_MEMBER, such as 2_23")
    ap.add_argument("--preview", type=Path, help="write PNG files in this folder instead of the game files")
    args = ap.parse_args()
    index = {g: json.loads((ROOT / "extracted" / g / "assets" / "hd.json").read_text()) for g in GAMES}
    same = {original(GAMES[0], 2, f).read_bytes(): f for f in range(1, FRAMES + 1)}
    for game, cast, member, draw in assets():
        if args.only and f"{cast}_{member}" not in args.only:
            continue
        src = original(game, cast, member)
        data = src.read_bytes()
        if draw is None:
            twin = same.get(data)
            if twin is None:
                raise SystemExit(f"{cast}:{member} is not a copy of a sea frame")
            draw = lambda twin=twin: sea(twin)  # noqa: E731
        low = Image.open(src)
        a = np.asarray(draw())
        img = Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8), "RGBA" if a.shape[2] == 4 else "RGB")
        scale = img.width // low.width
        if img.size != (low.width * scale, low.height * scale):
            raise SystemExit(f"{cast}:{member}: {img.size} does not match the original {low.size}")
        if args.preview:
            args.preview.mkdir(parents=True, exist_ok=True)
            img.save(args.preview / f"{game[0]}_{cast}_{member}.png")
            continue
        for g in GAMES:
            folder = ROOT / "extracted" / g / "assets"
            other = folder / "bitmaps" / src.name
            if not other.exists() or other.read_bytes() != data:
                continue
            out = f"bitmaps_hd/{src.stem}.webp"
            img.save(folder / out, "WEBP", quality=90, method=6)
            index[g][f"bitmaps/{src.name}"] = {"file": out, "scale": scale}
            print(f"{g} {cast}:{member} {img.size}")
    if not args.preview:
        for g in GAMES:
            (ROOT / "extracted" / g / "assets" / "hd.json").write_text(json.dumps(index[g], indent=1, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
