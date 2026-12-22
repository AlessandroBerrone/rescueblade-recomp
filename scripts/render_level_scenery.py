"""Draws the distant scenery and the foreground pieces of the levels, for the "Graphics: HD" set:
extracted/rescueblade/assets/bitmaps_hd/scenery/<name>.webp (both games use them).

The original has nothing between the near row of objects and the sky. In flight these pictures fill
that gap (web/src/engine/render/LevelScenery.ts):
- ranges are 1024 px wide, repeat left to right and stand on the horizon; the game scrolls each one
  at its own share of the ground's speed;
- foreground pieces are small, slightly out of focus and stand on the lower edge of the near ground.
The haze of the distance is painted in, the light comes from the side the level's sun is on.

Needs: pip install numpy pillow
Run from the repository root:
  python scripts/render_level_scenery.py [--only NAME ...] [--preview DIR]
"""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
HD = ROOT / "extracted" / "{}" / "assets" / "bitmaps_hd"
K = 3  # pixels per stage px
LOOP = 1024
W = LOOP * K


def rgb(h):
    return np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], np.float32) / 255


def step(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def fbm(w, h, sx, sy, seed, octaves=6, ridged=False, gain=0.5):
    """Noise that repeats across its width; sx and sy are the size of its largest forms in px."""
    r = np.random.default_rng(seed)
    out, amp, total = np.zeros((h, w), np.float32), 1.0, 0.0
    for i in range(octaves):
        gw, gh = max(2, round(w / sx * 2**i)), max(2, int(h / sy * 2**i) + 2)
        g = r.random((gh, gw)).astype(np.float32)
        g = np.concatenate([g[:, -2:], g, g[:, :2]], 1)
        px = w / gw
        n = np.asarray(Image.fromarray(g).resize((w, h), Image.BICUBIC, box=(2, 0, 2 + gw, gh)))
        out += amp * (1 - np.abs(2 * n - 1) if ridged else n)
        total += amp
        amp *= gain
        if px < 3:
            break
    return out / total


def soft(a, s):
    """Blur that joins at the sides."""
    n = int(s * 3) + 2
    pad = np.concatenate([a[:, -n:], a, a[:, :n]], 1)
    if pad.ndim == 2:
        out = gauss(pad, s)
    else:
        out = np.stack([gauss(pad[..., i], s) for i in range(pad.shape[2])], 2)
    return out[:, n:-n]


def gauss(a, s):
    r = int(s * 3) + 1
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / s) ** 2)
    k /= k.sum()
    for ax in (0, 1):
        a = np.apply_along_axis(lambda v: np.convolve(np.pad(v, r, "edge"), k, "valid"), ax, a)
    return a.astype(np.float32)


def over(a, b):
    """b laid over a, both RGBA."""
    k = b[..., 3:]
    al = k + a[..., 3:] * (1 - k)
    return np.concatenate([(b[..., :3] * k + a[..., :3] * a[..., 3:] * (1 - k)) / np.maximum(al, 1e-4), al], 2)


def blank(h):
    return np.zeros((h * K, W, 4), np.float32)


def bumps(x, peaks):
    """Sum of humps (centre, half width, height) on the repeating line."""
    out = np.zeros_like(x)
    for c, w, a in peaks:
        d = (x - c + LOOP / 2) % LOOP - LOOP / 2
        out = np.maximum(out, a * np.exp(-((d / w) ** 2))) + 0.25 * np.minimum(out, a * np.exp(-((d / w) ** 2)))
    return out


def ridge(h, peaks, seed, dark, light, haze, far, side, rough=1.0, form=150, snow=None, steep=0.0, jag=0.0):
    """Hills, cliffs or mountains whose foot is the lower edge of the picture."""
    H = h * K
    x = np.arange(W) / K
    y, _ = np.mgrid[0:H, 0:W].astype(np.float32)
    prof = fbm(W, 4, form * K, 9, seed, 8)[1]
    if jag:  # sharp crests
        prof = (1 - jag) * prof + jag * fbm(W, 4, form * 0.55 * K, 9, seed + 1, 7, True, 0.42)[1] ** 1.6
    prof = (prof - prof.min()) / np.ptp(prof)
    env = bumps(x, peaks)
    top_h = env * (0.62 + 0.5 * prof * rough)
    if steep:
        top_h = np.where(env > steep, np.maximum(top_h, env * 0.7), top_h * step(env, steep * 0.6, steep))
    top = H - top_h / max(1.0, top_h.max() / 0.97) * H
    dep = np.clip((y - top[None]) / H, 0, 1)
    n = fbm(W, H, form * 0.4 * K, 60 * K, seed + 3, 7, True)
    z = soft(n * 21 * K, 0.8 * K / 2)
    gx = np.gradient(z, axis=1)
    slope = np.gradient(soft(top[None], 5 * K)[0])
    face = np.clip(0.45 + side * (-gx * 0.34 + slope[None] * 0.32), 0, 1)[..., None]
    c = rgb(dark) * (1 - face) + rgb(light) * face
    if snow:
        lying = step(n + 0.35 - dep * snow[1], 0.35, 0.62)[..., None]
        c = c * (1 - lying) + (rgb(snow[2]) * (1 - face) + rgb(snow[0]) * face) * lying
    mist = np.clip(far + (1 - far) * 0.8 * step(y, H - 26 * K, H) ** 1.2, 0, 1)[..., None]
    c = c * (1 - mist) + rgb(haze) * mist
    a = np.clip(y - top[None] + 0.5, 0, 1) * np.clip((H - top[None]) / (2 * K), 0, 1)
    return np.concatenate([c, a[..., None]], 2).astype(np.float32)


def crest(pic, x):
    """Height above the foot, in stage px, of what is drawn at x."""
    col = pic[:, int(x % LOOP * K), 3] > 0.5
    return (pic.shape[0] - int(np.argmax(col))) / K if col.any() else 0


def asset(member, game="rescueblade"):
    f = next((Path(str(HD).format(game))).glob(f"3_{member:03d}__*.webp"))
    a = np.asarray(Image.open(f).convert("RGBA")).copy()
    if a[..., 3].min() > 250:  # drawn on white
        a[..., 3] = np.clip((255 - a[..., :3].min(2).astype(int)) * 12, 0, 255)
    return Image.fromarray(a)


def put(pic, img, x, foot, width, haze, far, flip=False):
    """Stands a small picture at x, its foot `foot` px above the lower edge, seen through the haze."""
    img = img.crop(img.getbbox())
    w = max(2, round(width * K))
    img = img.resize((w, max(2, round(w * img.height / img.width))), Image.LANCZOS)
    if flip:
        img = img.transpose(Image.FLIP_LEFT_RIGHT)
    a = np.asarray(img).astype(np.float32) / 255
    a[..., :3] = a[..., :3] * (1 - far) + rgb(haze) * far
    layer = np.zeros_like(pic)
    y0 = round(pic.shape[0] - foot * K - a.shape[0])
    a, y0 = a[max(0, -y0):], max(0, y0)
    a = a[: pic.shape[0] - y0]
    cols = (np.arange(a.shape[1]) + round((x - width / 2) * K)) % W
    layer[y0:y0 + a.shape[0], cols] = a
    return over(pic, layer)


def drawing(h, draw):
    """Shapes drawn four times over: draw(d, s) gets a canvas at s px per stage px."""
    s = K * 2
    im = Image.new("RGBA", (LOOP * s, h * s))
    draw(ImageDraw.Draw(im), s)
    return np.asarray(im.resize((W, h * K), Image.LANCZOS)).astype(np.float32) / 255


def misty(pic, haze, far, foot=24):
    y = np.arange(pic.shape[0])[:, None, None]
    m = np.clip(far + (1 - far) * 0.8 * step(y, pic.shape[0] - foot * K, pic.shape[0]), 0, 1)
    return np.concatenate([pic[..., :3] * (1 - m) + rgb(haze) * m, pic[..., 3:]], 2)


# ---------------------------------------------------------------- clear days

DAY = "#d9e8f2"


def isles_far():
    return ridge(66, [(130, 120, 0.95), (420, 80, 0.5), (700, 150, 0.7), (905, 70, 0.62)], 21, "#4d6d86", "#aebfc4", DAY, 0.56, 1, 1.2, 130, jag=0.35)


def isles():
    pic = ridge(38, [(250, 95, 0.95), (345, 60, 0.6), (820, 75, 0.72), (640, 26, 0.3)], 33, "#234a3c", "#93a765", DAY, 0.24, 1, 0.8, 90)
    # a strip of beach at the foot of the hills
    H = pic.shape[0]
    y = np.arange(H)[:, None]
    env = bumps(np.arange(W) / K, [(250, 125, 1), (345, 85, 1), (820, 100, 1), (640, 40, 1)])[None]
    beach = step(y, H - 3.2 * K, H - 1.8 * K) * step(env, 0.25, 0.32)
    sand = np.concatenate([np.broadcast_to(rgb("#efe5c4"), pic.shape[:2] + (3,)), beach[..., None]], 2)
    pic = over(pic, sand.astype(np.float32))
    palm = asset(71)
    for x, w, f in ((178, 20, 0), (196, 15, 1), (300, 22, 0), (318, 14, 1), (392, 17, 0), (762, 18, 1), (868, 21, 0), (640, 16, 0), (652, 11, 1)):
        pic = put(pic, palm, x, min(crest(pic, x), 5) - 1, w, DAY, 0.3, bool(f))
    return pic


def rigs():
    """Open sea: other platforms, a tanker and a sailing boat on the horizon."""
    pic = blank(44)
    for x, w, far in ((140, 34, 0.55), (610, 24, 0.66), (675, 17, 0.72)):
        pic = put(pic, asset(107), x, 0, w, DAY, far)

    def ship(d, s):
        y = 44 * s
        for x, w, col in ((390, 62, (70, 62, 70, 255)),):
            d.polygon([((x + a * w) * s, y - b * s) for a, b in ((-0.5, 6), (0.52, 6.5), (0.46, 0), (-0.47, 0))], fill=col)
            d.rectangle(((x - 0.47 * w) * s, y - 2.2 * s, (x + 0.47 * w) * s, y), fill=(150, 52, 44, 255))
            d.rectangle(((x - 0.46 * w) * s, y - 15 * s, (x - 0.3 * w) * s, y - 6 * s), fill=(240, 240, 236, 255))
            d.rectangle(((x - 0.42 * w) * s, y - 19 * s, (x - 0.36 * w) * s, y - 15 * s), fill=(190, 70, 50, 255))
            for i in range(6):
                d.line(((x - 0.18 * w + i * 6) * s, y - 6 * s, (x - 0.18 * w + i * 6) * s, y - 10 * s), fill=(90, 84, 90, 255), width=s // 2)
        for x, h in ((860, 17), (890, 11)):
            d.polygon([((x - 0.32 * h) * s, y - 2 * s), ((x + 0.3 * h) * s, y - 2 * s), ((x + 0.2 * h) * s, y), ((x - 0.24 * h) * s, y)], fill=(236, 240, 244, 255))
            d.polygon([(x * s, y - h * s), (x * s, y - 3 * s), ((x + 0.42 * h) * s, y - 3 * s)], fill=(250, 250, 250, 255))
            d.polygon([((x - 0.04 * h) * s, y - 0.9 * h * s), ((x - 0.04 * h) * s, y - 3 * s), ((x - 0.32 * h) * s, y - 3 * s)], fill=(222, 230, 240, 255))

    return over(pic, misty(drawing(44, ship), DAY, 0.42, 5))


# ---------------------------------------------------------------- night

NIGHT = "#3a0d18"


def night_hills():
    pic = ridge(58, [(90, 130, 0.72), (330, 100, 0.95), (560, 110, 0.55), (850, 130, 0.85)], 51, "#1c0d1c", "#6b2b40", "#4c1522", 0.3, 1, 0.9)
    r = np.random.default_rng(6)

    def lights(d, s):  # a village on the slope
        for x in np.concatenate([r.normal(560, 34, 34), r.normal(745, 18, 14)]):
            y = 58 - r.uniform(2, max(3, crest(pic, x) * 0.5))
            q = r.uniform(0.35, 0.7)
            d.ellipse(((x - q) * s, (y - q) * s, (x + q) * s, (y + q) * s), fill=(255, int(r.uniform(150, 215)), 100, 235))

    return over(pic, drawing(58, lights))


def buildings(d, s, h, r, lo, hi, col, lit, chimneys):
    x = 0.0
    while x < LOOP - 10:
        w = min(r.uniform(12, 36), LOOP - x)
        b = r.uniform(lo, hi)
        d.rectangle((x * s, (h - b) * s, (x + w) * s, h * s), fill=col)
        if r.random() < 0.4:  # a step on the roof
            d.rectangle(((x + w * 0.2) * s, (h - b - 4) * s, (x + w * 0.6) * s, (h - b) * s), fill=col)
        if r.random() < chimneys and 6 < w:
            cx, ch = x + r.uniform(4, w - 2), b + r.uniform(16, 50)
            ch = min(ch, h - 4)
            d.polygon([((cx - 2.6) * s, (h - b) * s), ((cx - 1.6) * s, (h - ch) * s), ((cx + 1.6) * s, (h - ch) * s), ((cx + 2.6) * s, (h - b) * s)], fill=col)
            d.ellipse(((cx - 1.1) * s, (h - ch - 2.2) * s, (cx + 1.1) * s, (h - ch) * s), fill=(255, 56, 40, 255))
        for wx in np.arange(x + 2, x + w - 2.5, 3.4):
            for wy in np.arange(h - b + 3, h - 5, 4.2):
                if r.random() < lit:
                    d.rectangle((wx * s, wy * s, (wx + 1.4) * s, (wy + 1.5) * s), fill=(255, int(r.uniform(150, 220)), 96, int(r.uniform(120, 255))))
        x += w + r.uniform(-3, 16)


def plant_far():
    h = 96
    r = np.random.default_rng(14)

    def draw(d, s):
        for cx in (120, 158, 640, 676, 712):  # cooling towers
            t = np.linspace(0, 1, 40)
            half = 17 - 13 * t + 6.5 * t**2 * 1.0
            pts = [((cx - a) * s, (h - 74 * b) * s) for a, b in zip(half, t)] + [((cx + a) * s, (h - 74 * b) * s) for a, b in zip(half[::-1], t[::-1])]
            d.polygon(pts, fill=(48, 16, 27, 255))
            d.ellipse(((cx - half[-1]) * s, (h - 75.5) * s, (cx + half[-1]) * s, (h - 72.5) * s), fill=(28, 9, 18, 255))
        buildings(d, s, h, r, 8, 34, (42, 13, 23, 255), 0.1, 0.35)

    pic = drawing(h, draw)
    # the glow of the fires catches one side of the towers
    x = np.arange(W) / K
    for cx in (120, 158, 640, 676, 712):
        g = np.exp(-(((x - cx - 8) / 4) ** 2))[None, :, None] * pic[..., 3:] * step(np.arange(h * K), 90 * K, 30 * K)[:, None, None]
        pic[..., :3] += g * rgb("#6b1c12") * 0.5
    return misty(pic, NIGHT, 0.3, 30)


def plant():
    h, r = 62, np.random.default_rng(5)
    return misty(drawing(h, lambda d, s: buildings(d, s, h, r, 5, 24, (20, 8, 16, 255), 0.2, 0.3)), NIGHT, 0.06, 14)


# ---------------------------------------------------------------- storm

STORM = "#6d6a74"


def cliffs_far():
    return ridge(84, [(80, 130, 0.9), (420, 90, 0.55), (690, 130, 0.8), (930, 60, 0.6)], 41, "#2c323b", "#70757e", STORM, 0.5, -1, 1.3, 120, jag=0.5)


LIGHTHOUSE_X, LIGHTHOUSE_H = 300, 26


def cliffs():
    pic = ridge(76, [(290, 62, 0.62), (232, 40, 0.4), (780, 70, 0.5), (850, 34, 0.36)], 46, "#151a21", "#5b626c", STORM, 0.2, -1, 0.8, 80, steep=0.12)
    foot = crest(pic, LIGHTHOUSE_X) - 1.5

    def tower(d, s):
        x, y, t = LIGHTHOUSE_X * s, (76 - foot) * s, LIGHTHOUSE_H * s

        def half(v):
            return (4.0 - 1.5 * v) * s

        for a, b, col in ((0, 0.3, (214, 210, 204)), (0.3, 0.52, (150, 44, 40)), (0.52, 0.78, (214, 210, 204))):
            d.polygon([(x - half(a), y - a * t), (x + half(a), y - a * t), (x + half(b), y - b * t), (x - half(b), y - b * t)], fill=col + (255,))
        d.rectangle((x - 3.4 * s, y - 0.8 * t, x + 3.4 * s, y - 0.77 * t), fill=(60, 58, 62, 255))
        d.rectangle((x - 1.9 * s, y - 0.92 * t, x + 1.9 * s, y - 0.8 * t), fill=(255, 240, 190, 255))
        d.polygon([(x - 2.5 * s, y - 0.92 * t), (x + 2.5 * s, y - 0.92 * t), (x, y - t)], fill=(110, 34, 34, 255))

    return over(pic, misty(drawing(76, tower), STORM, 0.16, 1))


def city():
    """The town the monster of Bermuda came for, in the rain."""
    h, r = 92, np.random.default_rng(31)

    def draw(d, s):
        buildings(d, s, h, r, 14, 48, (58, 60, 70, 255), 0.16, 0)
        for x, w, b in ((150, 22, 84), (182, 17, 66), (118, 19, 60), (560, 24, 76), (598, 16, 60), (870, 20, 70)):
            d.rectangle(((x - w / 2) * s, (h - b) * s, (x + w / 2) * s, h * s), fill=(48, 50, 61, 255))
            d.line((x * s, (h - b) * s, x * s, (h - b - 7) * s), fill=(48, 50, 61, 255), width=s)
            for wx in np.arange(x - w / 2 + 2, x + w / 2 - 2.5, 3.2):
                for wy in np.arange(h - b + 3, h - 5, 3.8):
                    if r.random() < 0.3:
                        d.rectangle((wx * s, wy * s, (wx + 1.4) * s, (wy + 1.5) * s), fill=(255, 226, 160, int(r.uniform(110, 240))))

    return misty(drawing(h, draw), STORM, 0.34, 40)


# ---------------------------------------------------------------- ice

ICE = "#e9cdf2"


def peaks_far():
    return ridge(92, [(60, 90, 0.78), (190, 70, 0.98), (330, 80, 0.62), (600, 90, 0.9), (720, 60, 0.66), (900, 80, 0.84)], 61, "#7f8fc0", "#dfe0f4", ICE, 0.42, -1, 1.5, 95, ("#ffffff", 1.1, "#b3b8e2"), jag=0.7)


def peaks():
    return ridge(50, [(120, 80, 0.8), (260, 50, 0.55), (480, 60, 0.6), (780, 90, 0.95), (960, 50, 0.5)], 66, "#55679c", "#b9c4e6", ICE, 0.2, -1, 1.4, 70, ("#ffffff", 0.9, "#a3b1e0"), jag=0.6)


def bergs():
    """Icebergs drifting on the horizon of the polar sea."""
    h = 40
    pic = blank(h)
    for i, (x, w, b) in enumerate(((110, 46, 30), (178, 22, 13), (420, 34, 20), (690, 58, 34), (760, 26, 15), (930, 30, 19))):
        r = np.random.default_rng(80 + i)

        def draw(d, s, x=x, w=w, b=b, r=r):
            n = 7
            xs = np.linspace(-0.5, 0.5, n)
            hs = b * np.clip(1.05 - np.abs(xs * 1.9) ** 1.5 + r.uniform(-0.24, 0.18, n), 0.12, 1)
            hs[[0, -1]] = b * 0.1
            for j in range(n - 1):  # facets, bright toward the sun on the left
                xa, xb, ya, yb = x + xs[j] * w, x + xs[j + 1] * w, hs[j], hs[j + 1]
                t = np.clip(0.55 + (yb - ya) / b * 0.9, 0, 1)
                m, k = (xa + xb) / 2 + w * 0.03, min(ya, yb) * r.uniform(0.3, 0.6)
                up = tuple(int(v) for v in np.array((150, 178, 226)) * (1 - t) + np.array((255, 252, 255)) * t)
                lo = tuple(int(v) for v in np.array((112, 150, 208)) * (1 - t) + np.array((214, 226, 250)) * t)
                d.polygon([(xa * s, h * s), (xa * s, (h - ya) * s), (xb * s, (h - yb) * s), (xb * s, h * s)], fill=up + (255,))
                d.polygon([(xa * s, h * s), (xa * s, (h - ya * 0.55) * s), (m * s, (h - k) * s), (xb * s, (h - yb * 0.45) * s), (xb * s, h * s)], fill=lo + (255,))

        pic = over(pic, drawing(h, draw))
    return misty(pic, ICE, 0.26, 7)


# ---------------------------------------------------------------- volcano, undersea

def spires():
    """Black rocks between the volcano and the lava field, their feet in its glow."""
    pic = ridge(46, [(70, 26, 0.9), (110, 40, 0.5), (300, 18, 0.62), (520, 34, 0.8), (560, 16, 0.96), (790, 46, 0.55), (850, 20, 0.85)], 71, "#080304", "#3a120c", "#8c1a06", 0.0, 1, 1.5, 46, jag=0.5)
    H = pic.shape[0]
    y = np.arange(H)[:, None, None]
    pic[..., :3] += step(y, H - 22 * K, H) ** 2 * rgb("#d8380a") * 0.42 * np.clip((pic[..., 3:].sum(0) / K - 4) / 14, 0, 1)[None]
    return np.clip(pic, 0, 1)


SEA = "#1d4a48"


def reef_far():
    return ridge(92, [(90, 90, 0.7), (230, 60, 0.92), (520, 110, 0.6), (800, 70, 0.98), (890, 60, 0.6)], 91, "#0b2c2d", "#255350", SEA, 0.42, -1, 1.4, 90, jag=0.45)


def reef():
    """Sea mounts with weeds and fans of coral, against the light from above."""
    h = 66
    peaks = [(150, 60, 0.62), (440, 40, 0.5), (690, 70, 0.7), (930, 44, 0.46)]
    pic = ridge(h, peaks, 96, "#051c1e", "#1a4442", SEA, 0.1, -1, 1.1, 60)
    r = np.random.default_rng(9)
    base = pic

    def weeds(d, s):
        for _ in range(170):
            c, w, _a = peaks[r.integers(4)]
            x = c + r.normal(0, w * 0.8)
            g = crest(base, x)
            if g < 4:
                continue
            y0, n, sway = h - g + 1.5, r.uniform(5, 17), r.uniform(0.6, 1.6)
            pts = [((x + sway * np.sin(t * 3 + x)) * s, (y0 - n * t) * s) for t in np.linspace(0, 1, 9)]
            d.line(pts, fill=(8, 40, 38, 255), width=int(s * 0.9), joint="curve")

    return over(pic, drawing(h, weeds))


# ---------------------------------------------------------------- foreground pieces

def piece(w, h, blur, draw):
    s = K * 2
    im = Image.new("RGBA", (w * s, h * s))
    draw(ImageDraw.Draw(im), s)
    a = np.asarray(im.resize((w * K, h * K), Image.LANCZOS)).astype(np.float32) / 255
    p = np.concatenate([a[..., :3] * a[..., 3:], a[..., 3:]], 2)
    p = np.stack([gauss(p[..., i], blur * K) for i in range(4)], 2)
    # nothing may be cut by the sides of the picture
    e = np.minimum(np.arange(w * K), np.arange(w * K)[::-1])
    p *= step(e, 0, 4 * K)[None, :, None]
    return np.concatenate([p[..., :3] / np.maximum(p[..., 3:], 1e-3), p[..., 3:]], 2)


def blades(seed, w, h, n, colors, width=1.5, lean=0.5):
    r = np.random.default_rng(seed)

    def draw(d, s):
        for i in range(n):
            u = r.normal(0, 0.2)
            x, b = w * (0.5 + np.clip(u, -0.44, 0.44)), r.normal(0, lean) + u
            t = np.linspace(0, 1, 10)
            tall = h * r.uniform(0.45, 0.95) * (1 - 1.3 * abs(u))
            cx, cy = x + b * tall * t**2 * 0.6, h - tall * (t - 0.18 * abs(b) * t**3)
            half = width * (1 - t) ** 0.8
            c = np.array(colors[0]) + (np.array(colors[1]) - np.array(colors[0])) * r.random() * i / n
            d.polygon([(a * s, b_ * s) for a, b_ in zip(cx - half, cy)] + [(a * s, b_ * s) for a, b_ in zip((cx + half)[::-1], cy[::-1])], fill=tuple(int(v) for v in c) + (255,))

    return draw


def fg_grass():
    return piece(90, 40, 0.42, blades(3, 90, 40, 80, ((38, 58, 20), (128, 150, 58))))


def fg_grass_b():
    return piece(70, 30, 0.42, blades(8, 70, 30, 52, ((48, 62, 24), (160, 160, 76)), 1.2, 0.8))


def fg_weed():
    return piece(80, 56, 0.55, blades(12, 80, 56, 38, ((4, 26, 25), (18, 66, 56)), 2.4, 0.35))


def rocks(seed, w, h, dark, light, cap=None):
    r = np.random.default_rng(seed)

    def draw(d, s):
        for c, half, tall in ((0.36, 0.26, 0.8), (0.66, 0.24, 0.56), (0.5, 0.36, 0.36)):
            n = 9
            xs = np.linspace(-1, 1, n)
            hs = tall * h * np.clip(1 - np.abs(xs) ** 2.2 + r.uniform(-0.16, 0.1, n), 0.05, 1)
            for j in range(n - 1):
                a, b = (c + xs[j] * half) * w, (c + xs[j + 1] * half) * w
                t = np.clip(0.5 - (hs[j + 1] - hs[j]) / h * 2.2, 0, 1)
                col = np.array(dark) * (1 - t) + np.array(light) * t
                d.polygon([(a * s, h * s), (a * s, (h - hs[j]) * s), (b * s, (h - hs[j + 1]) * s), (b * s, h * s)], fill=tuple(int(v) for v in col) + (255,))
                if cap:
                    d.polygon([(a * s, (h - hs[j] * 0.72) * s), (a * s, (h - hs[j]) * s), (b * s, (h - hs[j + 1]) * s), (b * s, (h - hs[j + 1] * 0.72) * s)], fill=cap + (255,))

    return draw


def fg_ice():
    return piece(84, 34, 0.5, rocks(4, 84, 34, (92, 118, 178), (196, 212, 244), (246, 246, 255)))


def fg_rock():
    return piece(84, 34, 0.45, rocks(7, 84, 34, (10, 4, 5), (70, 22, 12)))


def fg_pipe():
    def draw(d, s):
        body, edge = (22, 18, 26, 255), (74, 50, 48, 255)
        # it comes out of the ground and goes back in, with flanges and a valve
        d.rounded_rectangle((10 * s, 17 * s, 90 * s, 60 * s), 11 * s, fill=body)
        d.rounded_rectangle((20 * s, 27 * s, 80 * s, 70 * s), 4 * s, fill=(0, 0, 0, 0))
        d.line((21 * s, 18 * s, 79 * s, 18 * s), fill=edge, width=s)
        for x in (30, 66):
            d.rectangle((x * s, 14.5 * s, (x + 4) * s, 29.5 * s), fill=body)
            d.line((x * s, 15 * s, (x + 4) * s, 15 * s), fill=edge, width=s)
        for x in (8, 78):
            d.rectangle((x * s, 30 * s, (x + 14) * s, 33 * s), fill=body)
        d.line((50 * s, 18 * s, 50 * s, 9 * s), fill=body, width=2 * s)
        d.ellipse((42 * s, 5 * s, 58 * s, 10 * s), outline=body, width=int(1.6 * s))
    return piece(100, 36, 0.5, draw)


def fg_fence():
    def draw(d, s):
        c = (20, 16, 24, 255)
        for x in range(8, 100, 14):
            d.line((x * s, 44 * s, (x + 1) * s, 8 * s), fill=c, width=int(1.7 * s))
            d.line(((x + 1) * s, 8 * s, (x - 3) * s, 3 * s), fill=c, width=s)
        for y in (13, 24, 35):
            d.line((3 * s, y * s, 97 * s, (y - 1) * s), fill=c, width=int(0.8 * s))
    return piece(100, 44, 0.4, draw)


LAYERS = [isles_far, isles, rigs, night_hills, plant_far, plant, cliffs_far, cliffs, city, peaks_far, peaks, bergs, spires, reef_far, reef,
          fg_grass, fg_grass_b, fg_weed, fg_ice, fg_rock, fg_pipe, fg_fence]


def save(name, folder, ext):
    a = globals()[name]()
    img = Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8), "RGBA")
    out = folder / f"{name}.{ext}"
    img.save(out, **({"quality": 88, "method": 6} if ext == "webp" else {}))
    return f"{name} {img.size} {out.stat().st_size // 1024} KB"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*", help="picture names, such as isles")
    ap.add_argument("--preview", type=Path, help="write PNG files in this folder instead of the game files")
    args = ap.parse_args()
    folder = args.preview or ROOT / "extracted" / "rescueblade" / "assets" / "bitmaps_hd" / "scenery"
    folder.mkdir(parents=True, exist_ok=True)
    names = [f.__name__ for f in LAYERS if not args.only or f.__name__ in args.only]
    with ProcessPoolExecutor(max_workers=3) as pool:
        for line in pool.map(save, names, [folder] * len(names), ["png" if args.preview else "webp"] * len(names)):
            print(line)


if __name__ == "__main__":
    main()
