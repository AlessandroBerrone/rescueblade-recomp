"""Redraws the HD effects of both games, for the "Graphics: HD" set: fire, Bodzilla's fireball,
explosion, smoke, water jet, splash, steam, the snow raised by the rotor, tornado, lightning,
electric arc, UFO beam, laser and flashes, helicopter shadows.

No Blender: each effect is noise that flows along the shape measured on the original. Animated
ones (fire, fireball, rotor wash, tornado) use noise that repeats after exactly one loop, so the
last frame leads back into the first.

How the game draws them decides what the picture must hold:
- fire, fireball, steam and rotor wash are drawn with the "lightest" ink: opaque, black = nothing;
- smoke, water, arc, laser and flashes are a colour picture plus a mask in the next member
  (black = opaque), so the two are drawn together;
- the tornado is stacked in slices over the storm backdrop: its sides are transparent and its top
  must continue its bottom.

Run it after scripts/upscale_hd_assets.py, which would overwrite these files.

Needs: pip install numpy pillow
Run from the repository root:
  python scripts/render_effects.py [--only CAST_MEMBER ...] [--preview DIR]
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from render_terrain import GAMES, ROOT, grid, mix, noise, original, ramp, rgb, step  # noqa: E402


# ---------------------------------------------------------------- helpers

def flow(u, v, t, seed, period, octaves=4, gain=0.5):
    """Value noise in 0..1 that travels along v by period cells while t goes from 0 to 1, and is
    then back where it started."""
    rng = np.random.default_rng(seed)
    out, tot, amp = 0, 0, 1.0
    for o in range(octaves):
        n = period * 2**o
        g = rng.random((n, 64)).astype(np.float32)
        a, b = u * 2**o + 31.4 + 5.7 * o, (v + t * period) * 2**o
        a0, b0 = np.floor(a).astype(int), np.floor(b).astype(int)
        fa, fb = a - a0, b - b0
        fa, fb = fa * fa * (3 - 2 * fa), fb * fb * (3 - 2 * fb)
        p = g[b0 % n, a0 % 64] * (1 - fa) + g[b0 % n, (a0 + 1) % 64] * fa
        q = g[(b0 + 1) % n, a0 % 64] * (1 - fa) + g[(b0 + 1) % n, (a0 + 1) % 64] * fa
        out = out + amp * (p * (1 - fb) + q * fb)
        tot += amp
        amp *= gain
    return out / tot


def ridge(n):
    """Thin bright threads where the noise crosses its middle."""
    return 1 - np.abs(2 * n - 1)


def along(x, y, pts):
    """Nearest point of a polyline of rows (x, y, width): distance along it 0..1, signed distance
    across it in widths, distance in pixels."""
    best = np.full(x.shape, 1e9, np.float32)
    s, side, wide = np.zeros(x.shape, np.float32), np.zeros(x.shape, np.float32), np.ones(x.shape, np.float32)
    seg = [math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(pts, pts[1:])]
    total, done = sum(seg), 0.0
    for a, b, ln in zip(pts, pts[1:], seg):
        dx, dy = (b[0] - a[0]) / ln, (b[1] - a[1]) / ln
        t = np.clip((x - a[0]) * dx + (y - a[1]) * dy, 0, ln)
        ex, ey = x - a[0] - t * dx, y - a[1] - t * dy
        q = np.hypot(ex, ey)
        near = q < best
        best = np.where(near, q, best)
        s = np.where(near, (done + t) / total, s)
        side = np.where(near, np.sign(ex * dy - ey * dx), side)
        wide = np.where(near, a[2] + (b[2] - a[2]) * t / ln, wide)
        done += ln
    return s, side * best / wide, best


def smooth_path(rows, n=60):
    """Catmull-Rom through the rows of a path."""
    p = np.array(rows, float)
    p = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    out = []
    for i in range(1, len(p) - 2):
        for t in np.linspace(0, 1, max(2, n // (len(p) - 3)), endpoint=False):
            a, b, c, d = p[i - 1 : i + 3]
            out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t**2 + (3 * b - a - 3 * c + d) * t**3))
    return [tuple(q) for q in out] + [tuple(p[-2])]


def grey(v):
    return np.repeat(np.clip(v, 0, 1)[..., None], 3, -1).astype(np.float32)


def rgba(c, a):
    return np.concatenate([c, np.clip(a, 0, 1)[..., None]], -1).astype(np.float32)


HEAT = [(0.0, "#000000"), (0.14, "#2c0200"), (0.30, "#7d0a00"), (0.46, "#d32602"), (0.60, "#ff6208"), (0.75, "#ffa90f"), (0.88, "#ffe11e"), (1.0, "#fff56a"), (1.2, "#fffbd0")]


# ---------------------------------------------------------------- fire

# outlines of the two flames of 3:128, rows (y, left, right) from the foot up
FLAMES = [
    [(127, 55, 60), (120, 52, 64), (112, 49, 68), (96, 45.5, 68), (80, 42, 69), (64, 34, 71), (52, 21, 75), (44, 11, 78), (32, 7, 82), (22, 8, 86), (10, 14, 86), (2, 20, 80)],
    [(108, 83, 90), (103, 77, 94), (97, 73, 97), (88, 76, 101), (76, 78, 105), (66, 78, 114), (56, 75, 121), (46, 79, 126), (36, 96, 126), (28, 104, 122)],
]


def fire(frame):
    k, t = 4, (frame - 128) / 10
    x, y = grid(128, 128, k)
    heat = np.zeros(x.shape, np.float32)
    for i, rows in enumerate(FLAMES):
        r = np.array(rows, float)[::-1].T
        foot, top = r[0, -1], r[0, 0]
        h = np.clip((foot - y) / (foot - top), 0, 1)
        # the flame wavers more the higher it gets
        sway = (flow(0 * x + i, y / 44, t, 11 + i, 2, 3) - 0.5) * 15 * h + (flow(x / 26, y / 24, t, 13 + i, 4, 3) - 0.5) * 17 * h**1.3
        xs = x + sway
        ys = y + (flow(x / 20, y / 22, t, 15 + i, 4, 3) - 0.5) * 16 * h
        left, right = np.interp(ys, r[0], r[1]), np.interp(ys, r[0], r[2])
        u = (2 * xs - left - right) / (right - left)
        body = step(1 - np.abs(u), 0.0, 0.42) * step(foot - ys, 0, 9) * step(ys - top, 0, 16)
        # long threads near the foot, torn into tongues above
        size = (right - left) / 2
        thread = step(flow(u * (3.4 - i) + 9 * i, ys / 60, t, 21 + i, 2, 3, 0.45), 0.36, 0.66)
        thin = ridge(flow(u * 6 + 5, ys / 44, t, 23 + i, 2, 3, 0.5)) ** 3
        tongue = flow(xs / 11, ys / 17, t, 25 + i, 5, 4, 0.55)
        lick = ridge(flow(xs / 13 + 7, ys / 15, t, 27 + i, 6, 3, 0.5)) ** 2
        low = 0.42 + 0.42 * thread + 0.22 * thin
        high = 1.85 * (tongue - 0.33) + 0.66 * lick - 0.16 * h
        lean = step(h + 0.5 * (tongue - 0.5), 0.45, 0.80)
        q = body * (low * (1 - lean) + high * lean)
        q = q * (1 - 0.42 * step(h, 0.72, 1.0)) * (0.62 + 0.38 * step(foot - ys, 2, 22 if i == 0 else 9))
        heat = np.maximum(heat, q)
        # dull red smoke lit from inside
        halo = np.exp(-(np.maximum(np.abs(u) - 0.72, 0) * size / 8) ** 2) * step(foot + 6 - y, 0, 26) * step(y - top, -6, 22)
        heat = np.maximum(heat, 0.24 * halo * (0.5 + flow(x / 22, y / 26, t, 29 + i, 4, 3)))
    edge = step(np.minimum(np.minimum(x, 128 - x), np.minimum(y, 128 - y)), 0, 5)
    return ramp(np.clip(heat, 0, 1.2) * edge, HEAT)


def ball_of_fire(t, k=8, w=50, h=25):
    """Fireball flying to the right: heat of a teardrop whose flames stream back to the left."""
    x, y = grid(w, h, k)
    sx, sy = w / 50, h / 25
    x, y = x / sx, y / sy
    back = np.clip((44 - x) / 42, 0, 1)
    wob = (flow(y / 9, x / 13, t, 41, 4, 3) - 0.5) * (2 + 5 * back)
    yy = y + wob - 13.3
    xx = x + (flow(y / 7, x / 11, t, 42, 4, 3) - 0.5) * 6
    half = np.interp(xx, [0, 4, 10, 18, 26, 33, 39, 43.5, 46, 50], [1.5, 4.2, 6.6, 8.8, 10.2, 10.2, 8.4, 5.2, 1.6, 0.01])
    q = np.abs(yy) / half
    body = 1 - step(q, 0.66, 1.18)
    thread = ridge(flow(y / 4.2, x / 15, t, 43, 4, 4, 0.55)) ** 1.6
    lump = flow(y / 5.5, x / 8, t, 44, 7, 4, 0.55)
    heat = body * step(-xx, -46.6, -43.5) * (0.90 - 0.36 * back - 0.24 * q + 0.42 * (thread - 0.4) + 0.7 * (lump - 0.5))
    halo = 0.15 * np.exp(-(np.maximum(np.abs(yy) - half * 0.8, 0) / 2.6) ** 2) * step(x, 0, 6) * step(-x, -50, -45)
    return x, y, np.maximum(heat, halo)


def fireball(frame):
    x, y, heat = ball_of_fire((frame - 330) / 10)
    edge = step(np.minimum(np.minimum(x, 50 - x), np.minimum(y, 25 - y)), 0, 1.6)
    return ramp(np.clip(heat, 0, 1.2) * edge, HEAT)


def small_fireball():
    """3:317, with its own alpha: a white hot head and a tail of sparks."""
    k = 8
    x, y = grid(47, 19, k)
    d = np.hypot(x - 35.6, y - 10.2)
    n = noise(x / 5, y / 3.2, 51, 5, 0.55)
    head = 1.16 - (d / 10.4) ** 1.7 * (0.72 + 0.5 * n)
    tail = np.clip((x - 3) / 29, 0, 1)
    band = 1 - step(np.abs(y - 9.4 + 3 * (n - 0.5)), 6.6 * tail**0.8 * 0.45, 6.6 * tail**0.8 + 0.8)
    streak = ridge(noise(x / 16, y / 1.7, 52, 4, 0.5))
    trail = band * (0.22 + 0.50 * tail + 0.45 * (streak - 0.45)) * (x < 36)
    heat = np.maximum(head, trail)
    rng = np.random.default_rng(53)
    for _ in range(26):
        px, py, r = rng.uniform(2, 27), rng.uniform(2.5, 16.5), rng.uniform(0.25, 0.65)
        heat = np.maximum(heat, 0.78 * np.exp(-((((x - px) / (2.6 * r)) ** 2 + ((y - py) / r) ** 2))))
    edge = step(np.minimum(np.minimum(x, 47 - x), np.minimum(y, 19 - y)), 0, 1.2)
    return rgba(ramp(np.clip(heat, 0.42, 1.2), HEAT), step(heat, 0.22, 0.46) * edge)


def explosion():
    k = 6
    x, y = grid(80, 80, k)
    wx = x + 9 * (noise(x / 11, y / 11, 61, 5, 0.55) - 0.5)
    wy = y + 9 * (noise(x / 11, y / 11, 62, 5, 0.55) - 0.5)
    rng = np.random.default_rng(63)
    # billows: round lumps, the hot ones near the middle and in front
    lumps = []
    for i in range(120):
        a, q = rng.uniform(0, 2 * math.pi), 32 * rng.random() ** 0.62
        lumps.append((39 + q * math.cos(a), 40 + q * math.sin(a), rng.uniform(6, 11.5) * (1.1 - 0.006 * q), q))
    z, hot = np.full(x.shape, -9.0, np.float32), np.zeros(x.shape, np.float32)
    far = np.hypot(wx - 39, wy - 40)
    for cx, cy, r, q in sorted(lumps, key=lambda l: -l[3]):
        d2 = ((wx - cx) ** 2 + (wy - cy) ** 2) / r**2
        zz = np.where(d2 < 1, r * np.sqrt(np.clip(1 - d2, 0, 1)) + 0.5 * (30 - q), -9)
        new = zz > z
        z = np.where(new, zz, z)
        hot = np.where(new, 1.10 - (0.35 * q + 0.65 * far) / 37 + 0.10 * np.sqrt(np.clip(1 - d2, 0, 1)), hot)
    n = noise(x / 6, y / 6, 64, 6, 0.6)
    crease = np.clip((np.roll(z, 4, 0) - z) + (np.roll(z, 4, 1) - z), -4, 4) * 0.045
    heat = hot + 0.75 * (n - 0.5) - crease
    d = np.hypot(x - 39.5, y - 40)
    shape = z + 7 * (n - 0.5)
    smoke = step(noise(x / 9, y / 9, 65, 5) + 0.02 * (d - 26), 0.52, 0.72)
    c = ramp(np.clip(heat, 0, 1.2), [(0.0, "#140a10"), (0.16, "#3a1016"), (0.32, "#8c1712"), (0.48, "#d83c0c"), (0.64, "#ff860c"), (0.80, "#ffc21a"), (0.95, "#fff06a"), (1.15, "#fffdea")])
    c = mix(c, "#2f2a3c", 0.7 * smoke * step(d, 22, 34))
    return rgba(c, step(shape, -3, 4.5) * (1 - step(d, 34, 39.5)))


# ---------------------------------------------------------------- smoke, water, steam

@lru_cache(None)
def puff_of_smoke():
    """Height and density of a round puff, in the frame of the unit square."""
    n = 318
    y, x = (np.mgrid[0:n, 0:n].astype(np.float32) + 0.5) / n * 53
    wx = x + 9 * (noise(x / 9, y / 9, 71, 5, 0.55) - 0.5)
    wy = y + 9 * (noise(x / 9, y / 9, 72, 5, 0.55) - 0.5)
    rng = np.random.default_rng(73)
    z = np.full(x.shape, -6.0, np.float32)
    for i in range(70):
        a, q = rng.uniform(0, 2 * math.pi), 20 * rng.random() ** 0.6
        r = rng.uniform(5.5, 10) * (1.12 - 0.012 * q)
        d2 = ((wx - 26.5 - q * math.cos(a)) ** 2 + (wy - 26.5 - q * math.sin(a)) ** 2) / r**2
        z = np.maximum(z, np.where(d2 < 1, r * np.sqrt(np.clip(1 - d2, 0, 1)) + 0.35 * (18 - q), -6))
    f = noise(x / 5, y / 5, 74, 6, 0.6)
    d = np.hypot(x - 26.5, y - 26.5)
    dens = step(z + 8 * (f - 0.5), -5, 10) * (1 - step(d + 12 * (f - 0.5), 9, 27)) * (0.42 + 0.95 * f)
    zs = np.asarray(Image.fromarray(np.maximum(z, 0).astype(np.float32)).resize((80, 80), Image.BOX).resize((n, n), Image.BICUBIC))
    light = 0.30 + 0.62 * np.exp(-((np.hypot(x - 27, y - 25) / 17) ** 2)) + 0.045 * np.clip(zs - np.roll(zs, 9, 0), -4, 4) + 0.03 * np.clip(zs - np.roll(zs, 7, 1), -4, 4) + 0.55 * (f - 0.5)
    return light, np.clip(dens, 0, 0.97)


def fit(a, w, h):
    return np.asarray(Image.fromarray(a.astype(np.float32)).resize((w, h), Image.LANCZOS))


def smoke():
    light, _ = puff_of_smoke()
    return grey(fit(0.05 + 0.62 * light, 52 * 6, 53 * 6))


def smoke_mask():
    _, dens = puff_of_smoke()
    return grey(1 - fit(dens, 53 * 6, 50 * 6))


def water():
    k = 8
    x, y = grid(32, 32, k)
    n = noise(x / 3.2, y / 11, 81, 5, 0.55)
    f = noise(x / 2, y / 3, 82, 5, 0.6)
    c = ramp(0.62 * n + 0.38 * f, [(0.26, "#74c0ea"), (0.38, "#b8e6f8"), (0.48, "#effbff"), (0.60, "#ffffff")])
    return mix(c, "#8fd0f4", 0.35 * step(np.abs(x - 16), 9, 16))


def water_mask():
    """A slug of water: heavy and round below, torn into streaks where it trails off above."""
    k = 8
    x, y = grid(32, 32, k)
    up = np.clip((20 - y) / 19, 0, 1)
    half = np.interp(y, [0, 6, 12, 18, 23, 28, 31.4, 32], [2.5, 8.5, 12, 14, 14, 11.5, 5, 0])
    n = noise(x / 2.0, y / 13, 83, 4, 0.5)
    f = noise(x / 2.2, y / 2.6, 84, 5, 0.6)
    q = np.abs(x - 15.6 + 2 * (f - 0.5)) / np.maximum(half, 0.1)
    a = (1 - step(q, 0.72, 1.12)) * step(32 - y + 3 * (f - 0.5), 0.2, 3)
    a = a * (1 - up * step(1 - n, 0.46, 0.66)) * step(y - 9 * (n - 0.45) * up, -1, 5)
    a = np.maximum(a * (0.86 + 0.35 * f), 0)
    rng = np.random.default_rng(85)
    for _ in range(46):
        px, py, r = rng.uniform(2, 30), rng.uniform(1.5, 22), rng.uniform(0.25, 0.6)
        a = np.maximum(a, 0.85 * np.exp(-((((x - px) / r) ** 2 + ((y - py) / (1.7 * r)) ** 2) ** 2)))
    return grey(1 - np.clip(a, 0, 1))


def splash():
    """3:47, the splash round a man in the sea: a crown of white water on a green foot."""
    k = 8
    x, y = grid(21, 38, k)
    up = np.clip((37 - y) / 36, 0, 1)
    c0 = 10.2
    half = np.interp(up, [0, 0.12, 0.35, 0.65, 1], [8.2, 8.0, 7.0, 5.6, 4.0])
    f = noise(x / 2, y / 3, 91, 5, 0.6)
    lane = (x - c0) / (0.5 + 0.5 * half / 8)
    jet = ridge(noise(lane / 1.5 + 9, y / 26, 92, 3, 0.5)) ** 1.2
    # every jet has its own height, the middle ones the highest
    tall = np.exp(-((lane / 5.2) ** 2)) * (0.50 + 0.85 * noise(lane / 1.25 + 4, 0 * y + 1, 94, 2))
    q = np.abs(x - c0) / half
    a = (1 - step(q, 0.75, 1.3)) * (0.45 + 0.85 * jet) * step(tall + 0.25 * (f - 0.5) - up, -0.04, 0.14)
    rng = np.random.default_rng(93)
    for _ in range(70):
        h = rng.random() ** 0.8
        px, py = c0 + rng.normal(0, 1) * (2.0 + 3.4 * (1 - h)), 36 - 34 * h
        r = rng.uniform(0.22, 0.62)
        a = np.maximum(a, 0.95 * np.exp(-((((x - px) / r) ** 2 + ((y - py) / (1.35 * r)) ** 2) ** 2)))
    foam = np.exp(-(((x - c0) / 7.6) ** 4)) * step(y + 2.4 * (f - 0.5), 33.0, 35.4)
    a = np.maximum(a, 0.95 * foam) * step(np.minimum(x, 21 - x), 0, 1.4) * step(38 - y, 0, 0.9) * step(y, 0, 1)
    c = ramp(0.55 * jet + 0.5 * f, [(0.2, "#a9d6d6"), (0.45, "#e2f4f2"), (0.7, "#ffffff")])
    c = mix(c, "#2fa47e", 0.75 * step(y + 3 * (f - 0.5), 32, 36.5) * step(1 - f, 0.35, 0.6))
    return rgba(c, a)


def drip():
    """3:48, a tiny arc of foam."""
    k = 8
    x, y = grid(8, 5, k)
    f = noise(x / 1.2, y / 1.2, 95, 4, 0.6)
    d = np.hypot((x - 4) / 3.5, (y - 5) / 4.3)
    return rgba(ramp(f, [(0.3, "#d6ecee"), (0.6, "#ffffff")]), np.exp(-(((d - 0.78) / 0.24) ** 2)) * (0.6 + 0.8 * f) * step(5 - y, 0, 0.8))


def steam():
    """Jet of steam, opaque on black: a thin root below, a ragged column above."""
    k = 6
    x, y = grid(32, 128, k)
    up = (128 - y) / 128
    w = np.interp(up, [0, 0.08, 0.25, 0.6, 1], [0.9, 2.4, 6.4, 11.5, 14.5])
    bend = (noise(0 * x + 2, y / 34, 101, 3) - 0.5) * 6 * up
    n = noise(x / 5, y / 15, 102, 6, 0.55)
    u = (x - 16 + bend + 7 * (n - 0.5) * up) / w
    core = np.exp(-((u / 0.85) ** 2))
    fibre = ridge(noise(u * 3.1 + 11, y / 60, 103, 4, 0.5)) ** 1.3
    billow = noise((x + bend) / 7, y / 11, 104, 6, 0.55)
    v = core * (0.42 + 0.34 * fibre * (1 - 0.5 * up) + 0.85 * (billow - 0.42) * (0.35 + up))
    v = v * step(128 - y, 0, 7) * step(y + 16 * (billow - 0.5), -4, 16) * step(np.minimum(x, 32 - x), 0, 3)
    return grey(0.92 * v)


# path of the snow thrown out by the rotor on the right half, rows (x, y, half width)
WASH = [(66, 37, 9), (76, 37, 10.5), (90, 36, 12), (102, 33, 13), (110.5, 28, 13.5), (115, 21, 13), (112.5, 13, 11), (104, 7.5, 6.5), (95, 4.5, 4), (87, 3.5, 2)]


@lru_cache(None)
def wash_path():
    x, y = grid(64, 50, 6)
    s, v, d = along(x + 64, y, smooth_path(WASH, 90))
    # thinner on the inside of the curl, where the paths would cross
    inside = np.hypot((x - 24) / 32, (y - 18) / 17) < 1
    return s, np.where((v > 0) == (v[inside & (d > 3)].mean() > 0), v * 1.25, v), d


def wash(frame):
    """Rotor wash: snow runs down the middle, out along the ground and curls up at the sides."""
    t = (frame - 175) / 8
    x, y = grid(64, 50, 6)
    s, v, _ = wash_path()
    x = x + 64
    n = flow(v * 1.2 + 3, -s * 6, t, 111, 4, 4, 0.55)
    vv = v + 0.7 * (n - 0.5)
    shell = np.exp(-((np.abs(vv) / 0.86) ** 3))
    streak = ridge(flow(vv * 4.2 + 8, -s * 3.6, t, 112, 2, 4, 0.55)) ** 1.6
    clump = flow(vv * 1.5 + 5, -s * 9, t, 113, 5, 4, 0.55)
    ring_ = shell * (0.30 + 0.52 * streak + 1.0 * (clump - 0.46)) * (1 - step(s, 0.60, 1.0)) * step(s, 0.0, 0.10)
    # cone below the hub
    down = np.clip((y - 3) / 41, 0, 1)
    half = np.interp(down, [0, 0.35, 0.7, 1], [4.5, 8.5, 13, 20])
    u = (x - 64) / half
    m = flow(u * 2.6 + 4, -down * 2.6, t, 114, 3, 4, 0.55)
    thread = ridge(flow(u * 4.4 + 2, -down * 1.6, t, 115, 2, 3, 0.5)) ** 1.6
    cone = np.exp(-((np.abs(u) / 0.92) ** 3)) * (0.34 + 0.50 * thread + 0.9 * (m - 0.42)) * step(y, 0.5, 8) * step(46.5 - y, 0, 7)
    val = 1 - (1 - np.clip(ring_, 0, 1)) * (1 - np.clip(cone, 0, 1))
    val = val * step(128 - x, 0, 4) * step(np.minimum(y, 50 - y), 0, 3.5)
    return grey(0.98 * np.concatenate([val[:, ::-1], val], 1))


# ---------------------------------------------------------------- tornado

def tornado(frame):
    """One slice of the funnel: dark cloud on a turning cylinder. Half a turn is one loop, so the
    cloud repeats twice round it; the two sides fade out over the storm backdrop."""
    k, t = 4, (frame - 89) / 20
    x, y = grid(110, 55, k)
    v = y / 55  # one period from top to bottom
    lip = 2.4 * (flow(0 * x + 1, v * 3, 0, 121, 3, 3) - 0.5)
    layers = []
    for radius, seed, side in ((42.0, 122, -1), (42.0, 123, 1), (35.0, 125, 1)):
        a = np.clip((x - 54.6 + lip) / radius, -0.999, 0.999)
        layers.append(around(side * np.arcsin(a) / math.pi - t, v, seed))
    back, front, inner = layers
    r = np.abs(x - 54.6 + lip) / 42
    wall = 1 - step(r + 0.26 * (front - 0.5) + 0.10 * (back - 0.5), 0.60, 1.10)
    body = 45 - 34 * step(front, 0.55, 0.84) + 20 * step(0.46 - front, 0, 0.26) - 16 * step(inner, 0.58, 0.85) - 10 * step(back, 0.62, 0.86)
    dark = np.clip(body, 4, 92)
    side = step(np.minimum(x, 110 - x), 0.5, 11)
    # see-through sides: the slices used to end in flat grey, whose edges showed on the lit backdrop
    return rgba(np.repeat(dark[..., None] / 255, 3, -1), np.clip(wall, 0, 1) * side)


def around(q, v, seed):
    """Cloud noise with period 1 in both q (round the funnel) and v (down it)."""
    rng = np.random.default_rng(seed)
    out, tot, amp = 0, 0, 1.0
    for o in range(5):
        nq, nv = 4 * 2**o, 3 * 2**o
        g = rng.random((nv, nq)).astype(np.float32)
        a, b = q * nq, v * nv
        a0, b0 = np.floor(a).astype(int), np.floor(b).astype(int)
        fa, fb = a - a0, b - b0
        fa, fb = fa * fa * (3 - 2 * fa), fb * fb * (3 - 2 * fb)
        p = g[b0 % nv, a0 % nq] * (1 - fa) + g[b0 % nv, (a0 + 1) % nq] * fa
        r = g[(b0 + 1) % nv, a0 % nq] * (1 - fa) + g[(b0 + 1) % nv, (a0 + 1) % nq] * fa
        out = out + amp * (p * (1 - fb) + r * fb)
        tot += amp
        amp *= 0.55
    n = out / tot
    return np.clip((n - 0.5) * 1.5 + 0.5, 0, 1)


# ---------------------------------------------------------------- lightning, beams, flashes

# branches measured on 3:116: rows (x, y, half width), then the tint at each end
BOLT = [
    ([(39, 24, 1.0), (41, 36, 1.1), (41, 58, 1.1), (42, 68, 1.1), (44, 74, 1.1), (44, 84, 1.1), (42.6, 96, 1.0), (38, 101, 1.0), (36, 112, 1.0), (33, 122, 1.0), (31, 132, 1.0), (28, 141, 1.0), (23, 150, 1.0), (19.4, 158, 1.0), (17.6, 172, 1.0), (15.4, 186, 1.0), (15, 199, 1.0), (22, 205.6, 1.0), (22, 216, 1.0), (24.4, 226, 1.0), (25.4, 238, 1.1), (24, 250, 1.3)], 0.12),
    ([(38, 24, 0.5), (36.8, 38, 0.5), (33, 50, 0.5), (35.6, 62, 0.5), (36, 74, 0.5), (39, 86, 0.5), (35.4, 94, 0.5), (36, 101, 0.6)], 0.0),
    ([(42.8, 96, 0.6), (45, 106, 0.6), (49, 116, 0.6), (52.4, 126, 0.6), (51.4, 138, 0.6), (46, 148, 0.6), (39.6, 157, 0.6), (33, 165, 0.6), (32, 171, 0.6), (36, 177, 0.6), (36, 188, 0.6)], 0.55),
    ([(36, 188, 0.7), (30, 196, 0.7), (22, 205, 0.8)], 0.0),
    ([(36.4, 188, 0.6), (38, 198, 0.6), (43, 207, 0.6), (47, 214.6, 0.6), (54, 216.6, 0.6), (56.4, 222, 0.7), (56.4, 231, 0.7), (51, 237, 0.6), (48.4, 250, 0.6)], 0.8),
    ([(56.4, 231, 0.7), (57.6, 240, 0.7), (61, 250, 0.7)], 1.0),
]


def bolt():
    k = 5
    x, y = grid(64, 250, k)
    wx = x + 2.2 * (noise(x / 5, y / 5, 131, 4, 0.55) - 0.5)
    wy = y + 2.2 * (noise(x / 5, y / 5, 132, 4, 0.55) - 0.5)
    core, glow, tint, weight = 0 * x, 0 * x, 0 * x, 0 * x + 1e-4
    for pts, violet in BOLT:
        _, u, d = along(wx, wy, pts)
        u = np.abs(u)
        core = np.maximum(core, np.exp(-((u / 1.2) ** 2.4)))
        big = pts[0][2] > 0.9
        near = (0.66 if big else 0.44) * np.exp(-d / (1.6 if big else 1.2)) + (0.30 if big else 0.13) * np.exp(-((d / (9 if big else 5)) ** 2))
        glow = 1 - (1 - glow) * (1 - near)
        w = np.exp(-d / 2.5)
        tint, weight = tint + w * violet, weight + w
    tint = tint / weight
    f = noise(x / 13, y / 5, 133, 5, 0.55)
    cloud = np.exp(-(((x - 33) / 21) ** 2 + ((y - 18) / 7.5) ** 2)) * step(f, 0.36, 0.72)
    glow = 1 - (1 - glow) * (1 - 0.62 * cloud)
    ground = np.exp(-(((x - 24) / 11) ** 2 + ((y - 250) / 13) ** 2))
    glow = 1 - (1 - glow) * (1 - 0.8 * ground)
    halo = mix(np.broadcast_to(rgb("#cfd2ff"), x.shape + (3,)), "#b75cf0", np.clip(0.30 + 0.75 * tint, 0, 1))
    c = mix(halo, mix(np.broadcast_to(rgb("#ffffff"), x.shape + (3,)), "#e3a2ff", 0.8 * tint), core)
    c = mix(c, "#ffffff", 0.7 * ground)
    a = np.maximum(core, glow) * step(np.minimum(x, 64 - x), 0, 5) * step(y, 0, 6)
    return rgba(c, a)


# branches measured on 3:142
ARC = [
    [(17, 0, 1.6), (15.6, 10, 1.6), (15, 18, 1.7), (15.4, 25, 1.7), (12.6, 32, 1.5), (9.4, 40, 1.4), (6.2, 48, 1.4), (6.4, 56, 1.4), (4.8, 64, 1.4), (3.4, 71, 1.4), (7.4, 75, 1.4), (11, 81, 1.4), (15, 87, 1.5), (15, 95, 1.5), (19.6, 100, 1.4), (22.8, 104, 1.4), (22.8, 110, 1.4), (18.4, 115, 1.5), (15.8, 121, 1.7), (16, 128, 1.9)],
    [(17, 1, 0.7), (24, 1.4, 0.6), (23, 6, 0.6), (24.6, 11, 0.6), (22, 16, 0.7), (19, 20, 0.9), (19.6, 26, 1.2), (22.6, 31, 1.2), (24.6, 37, 1.2), (21.6, 42, 1.1), (17.4, 47, 1.2), (16.8, 56, 1.2), (17, 66, 1.3), (17.6, 76, 1.3), (16.8, 84, 1.3), (15.4, 90, 1.4)],
    [(7.8, 49, 0.6), (11, 53, 0.6), (13.2, 56, 0.6), (12, 61, 0.6), (14, 66, 0.6), (16.6, 71, 0.7)],
    [(18, 70, 0.6), (22, 74, 0.6), (24, 80, 0.6), (26.4, 85, 0.6), (25, 92, 0.6), (24.6, 104, 0.6)],
    [(14.4, 95, 0.7), (10.6, 100, 0.7), (7.6, 104, 0.7), (11, 108, 0.7), (11.6, 114, 0.7), (9, 119, 0.7), (11.6, 122, 0.8), (16, 123, 0.9)],
]


@lru_cache(None)
def arc_parts():
    k = 6
    x, y = grid(32, 128, k)
    wx = x + 1.3 * (noise(x / 3, y / 3, 141, 4, 0.55) - 0.5)
    wy = y + 1.3 * (noise(x / 3, y / 3, 142, 4, 0.55) - 0.5)
    core, glow = 0 * x, 0 * x
    for pts in ARC:
        _, u, d = along(wx, wy, pts)
        core = np.maximum(core, np.exp(-((np.abs(u) / 0.95) ** 2.6)))
        big = pts[0][2] > 1.2
        near = (0.75 if big else 0.42) * np.exp(-d / 1.7) + (0.42 if big else 0.18) * np.exp(-((d / 5) ** 2))
        glow = 1 - (1 - glow) * (1 - near)
    for cy in (3, 124):
        glow = np.maximum(glow, 0.96 * np.exp(-(((x - (19 if cy < 9 else 15)) / 6.5) ** 4 + ((y - cy) / 13) ** 4)))
    return core, glow * step(np.minimum(x, 32 - x), 0, 3)


def arc():
    core, glow = arc_parts()
    c = ramp(np.clip(glow, 0, 1), [(0, "#0000ff"), (0.6, "#1a24ff"), (0.9, "#5a78ff"), (1, "#8fb0ff")])
    return mix(c, "#ffffff", np.clip(1.15 * core, 0, 1))


def arc_mask():
    core, glow = arc_parts()
    return grey(1 - np.maximum(core, glow))


def ufo_beam():
    k = 6
    x, y = grid(32, 128, k)
    down = y / 128
    n = noise((x - 16) / 2.6 + 9, y / 70, 151, 4, 0.5)
    spread = 15 - 1.0 * down
    u = np.abs(x - 15.4) / spread
    cone = (1 - step(u, 0.35, 1.05)) * (0.78 + 0.5 * (n - 0.4)) * (1 - step(down, 0.15, 0.95))
    ray = np.exp(-(((x - 15.4) / (2.3 - 1.2 * down)) ** 2)) * (1 - 0.72 * down)
    a = np.clip(1 - (1 - cone) * (1 - 0.93 * ray), 0, 0.93)
    c = mix(np.broadcast_to(rgb("#ff00ff"), x.shape + (3,)), "#ff9cff", 0.75 * ray * (1 - 0.5 * down))
    return rgba(c, a * step(np.minimum(x, 32 - x), 0, 2))


def star(x, y, cx, cy, r, sharp, turn=0.0, rays=2):
    """Diffraction spikes: thin crossing rays."""
    a = 0 * x
    for i in range(rays):
        t = turn + math.pi * i / rays
        p, q = (x - cx) * math.cos(t) + (y - cy) * math.sin(t), -(x - cx) * math.sin(t) + (y - cy) * math.cos(t)
        taper = np.clip(1 - np.abs(p) / r, 0, 1)
        a = np.maximum(a, taper**0.7 * np.exp(-((q / (sharp * (0.35 + taper))) ** 2)))
    return a


def flash():
    k = 8
    x, y = grid(32, 32, k)
    d = np.hypot(x - 16, y - 16)
    c = np.broadcast_to(rgb("#ff00ff"), x.shape + (3,))
    return mix(c, "#ffe6ff", np.maximum(0.95 * np.exp(-((d / 5) ** 2)), 0.6 * star(x, y, 16, 16, 15, 0.8)))


def flash_mask():
    k = 8
    x, y = grid(32, 32, k)
    d = np.hypot(x - 16, y - 16)
    a = np.maximum(1.05 * np.exp(-((d / 9.2) ** 2.6)), 0.75 * star(x, y, 16, 16, 15.6, 0.7))
    return grey(1 - np.clip(a, 0, 1) * (1 - step(d, 13, 15.8)))


def laser():
    k = 8
    x, y = grid(32, 12, k)
    q = np.exp(-(((y - 6.4) / 1.15) ** 2)) * step(x, 9, 22) * (1 - step(x, 27.6, 30.4))
    return mix(np.broadcast_to(rgb("#ff00ff"), x.shape + (3,)), "#ffffff", q)


def laser_mask():
    k = 8
    x, y = grid(32, 12, k)
    along_ = np.interp(x, [0.8, 3, 24, 28, 31], [0, 0.16, 0.9, 1, 0])
    wide = np.interp(x, [0, 26, 30, 31.5], [2.2, 3.4, 3.0, 1.2])
    a = along_ * np.exp(-((np.abs(y - 6.4) / wide) ** 2.4))
    return grey(1 - np.clip(1.05 * a, 0, 1) * step(np.minimum(y, 12 - y), 0, 1.4))


def burst():
    """3:380, white flash with a pink ring."""
    k = 8
    x, y = grid(32, 32, k)
    d = np.hypot(x - 16, y - 16)
    n = noise(x / 5, y / 5, 161, 4)
    ring_ = np.exp(-(((d - 10.8) / 2.9) ** 2)) * (0.65 + 0.7 * n)
    c = mix(np.broadcast_to(rgb("#fffefc"), x.shape + (3,)), "#f59a8a", np.clip(0.72 * ring_, 0, 1))
    return mix(c, "#ffffff", star(x, y, 16, 16, 18, 1.1))


def burst_mask():
    k = 8
    x, y = grid(32, 32, k)
    d = np.hypot(x - 16, y - 16)
    a = 0.44 * (1 - step(d, 11.5, 14.5)) - 0.10 * np.exp(-(((d - 8.4) / 1.2) ** 2))
    a = np.maximum(a, 0.98 * np.exp(-((d / 3.4) ** 2)))
    a = np.maximum(a, np.maximum(1.1 * star(x, y, 16, 16, 15.8, 0.95), star(x, y, 16, 16, 21, 0.72, math.pi / 4)))
    return grey(1 - np.clip(a, 0, 1) * step(np.minimum(np.minimum(x, 32 - x), np.minimum(y, 32 - y)), 0, 1.2))


def shadow(color):
    """Helicopter shadow, denser towards its upper edge as on the original."""
    def draw():
        k = 4
        x, y = grid(64, 32, k)
        round_ = np.sqrt(np.clip(1 - ((x - 32) / 32) ** 2, 1e-4, 1))
        yy = 19.5 + (y - 19.5) / round_**0.55
        across = np.interp(yy, [15.2, 16.5, 17.5, 18.5, 19.5, 20.5, 21.5, 22.5, 23.5, 24.5, 25.5, 26.5, 27.6], [0, 26, 90, 128, 138, 133, 121, 100, 84, 70, 51, 26, 0]) / 255
        a = across * round_**1.7
        return rgba(np.broadcast_to(rgb(color), x.shape + (3,)), a)
    return draw


# ---------------------------------------------------------------- output

def assets():
    """(game that holds the original, cast, member, drawing, own alpha on a keyed sprite)"""
    rb, bt = GAMES
    for f in range(128, 138):
        yield rb, 3, f, lambda f=f: fire(f), False
    for f in range(175, 183):
        yield rb, 3, f, lambda f=f: wash(f), False
    for f in range(330, 340):
        yield bt, 3, f, lambda f=f: fireball(f), False
    for f in range(89, 109):
        yield bt, 2, f, lambda f=f: tornado(f), False
    yield rb, 3, 47, splash, True
    yield rb, 3, 48, drip, True
    yield bt, 3, 317, small_fireball, True
    for game, member, draw in (
        (rb, 49, shadow("#000000")), (rb, 172, shadow("#6694b8")), (rb, 72, smoke), (rb, 73, smoke_mask), (rb, 116, bolt), (rb, 126, water), (rb, 127, water_mask),
        (rb, 142, arc), (rb, 143, arc_mask), (rb, 162, steam), (rb, 210, explosion), (bt, 174, ufo_beam), (bt, 212, flash), (bt, 213, flash_mask),
        (bt, 219, laser), (bt, 220, laser_mask), (bt, 380, burst), (bt, 381, burst_mask),
    ):
        yield game, 3, member, draw, False


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*", help="CAST_MEMBER, such as 3_128")
    ap.add_argument("--preview", type=Path, help="write PNG files in this folder instead of the game files")
    args = ap.parse_args()
    index = {g: json.loads((ROOT / "extracted" / g / "assets" / "hd.json").read_text()) for g in GAMES}
    for game, cast, member, draw, own in assets():
        if args.only and f"{cast}_{member}" not in args.only:
            continue
        src = original(game, cast, member)
        low = Image.open(src)
        a = draw()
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
            if not other.exists() or other.read_bytes() != src.read_bytes():
                continue
            out = f"bitmaps_hd/{src.stem}.webp"
            img.save(folder / out, "WEBP", quality=92, method=6)
            index[g][f"bitmaps/{src.name}"] = {"file": out, "scale": scale, **({"alpha": True} if own else {})}
            print(f"{g} {cast}:{member} {img.size}")
    if not args.preview:
        for g in GAMES:
            (ROOT / "extracted" / g / "assets" / "hd.json").write_text(json.dumps(index[g], indent=1, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
