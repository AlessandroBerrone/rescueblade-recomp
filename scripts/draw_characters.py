#!/usr/bin/env python3
"""Redraws every person of both games (and the alien) for the "Graphics: HD" set.

The originals are pixel-art figures 6 to 25 px wide: upscaled they came out as smears. Here
each one is drawn again in 2D from its measured pose: limbs, torso, head and gear are shapes
placed in original pixels (x to the right, y down, 1 unit = 1 px), shaded as rounded volumes
under one light from the upper left, with one palette and one set of outfits. Pose, size and
registration point stay those of the original, so the game's behaviour does not change.

Frames carry their own transparency (hd.json "alpha": true), so white suits are not keyed out
and the outline is not limited to the original's 1 px steps.

Output: 8x frames in extracted/<game>/assets/bitmaps_hd/, hd.json updated. Run it after
scripts/upscale_hd_assets.py, which would overwrite these files.

Needs: pip install numpy pillow
Run from the repository root:  python scripts/draw_characters.py [--preview FILE]
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SCALE = 8      # output pixels per original pixel
SUPER = 4      # supersampling on top of that
RES = SCALE * SUPER
WEIGHT = 0.16  # added to every body-sized limb: at game size thin limbs vanish

LIGHT = np.array([-0.50, -0.62, 0.60]) / math.sqrt(0.50**2 + 0.62**2 + 0.60**2)
HALF = LIGHT + np.array([0, 0, 1.0])
HALF = HALF / np.linalg.norm(HALF)

SKIN = (226, 164, 122)
FACE = (246, 190, 148)      # faces are small and shaded by hats: a lighter tone keeps them readable
BLACK = (44, 47, 56)
BOOT = (30, 31, 36)
STEEL = (158, 164, 172)
REFLECT = (214, 220, 214)


def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


class Figure:
    """A picture in original pixels, painted back to front."""

    def __init__(self, w: int, h: int, dx: float = 0.0, dy: float = 0.0, mirror: float | None = None):
        self.w, self.h = w, h
        ys, xs = np.mgrid[0 : h * RES, 0 : w * RES].astype(np.float32)
        self.X = (xs + 0.5) / RES - dx
        self.Y = (ys + 0.5) / RES - dy
        self.mirror = mirror is not None
        if mirror is not None:
            self.X = mirror - self.X
        self.rgb = np.zeros((h * RES, w * RES, 3), np.float32)
        self.a = np.zeros((h * RES, w * RES), np.float32)

    # Signed distances, in original pixels, negative inside.
    def limb(self, *pts, k: float = 0.35):
        """Tapered tube through (x, y, radius) points, with soft joints."""
        pts = [(x, y, r + WEIGHT if r >= 0.5 else r) for x, y, r in pts]
        out = None
        for (x0, y0, r0), (x1, y1, r1) in zip(pts, pts[1:]):
            vx, vy = x1 - x0, y1 - y0
            t = np.clip(((self.X - x0) * vx + (self.Y - y0) * vy) / (vx * vx + vy * vy + 1e-9), 0, 1)
            d = np.hypot(self.X - x0 - t * vx, self.Y - y0 - t * vy) - (r0 + (r1 - r0) * t)
            if out is None:
                out = d
            else:
                h = np.clip(0.5 + 0.5 * (out - d) / k, 0, 1)
                out = out + (d - out) * h - k * h * (1 - h) * 0.5
        return out

    @staticmethod
    def blend(a, b, k: float):
        """Smooth union of two shapes."""
        h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
        return b + (a - b) * h - k * h * (1 - h)

    def ball(self, x, y, rx, ry=None, rot=0.0):
        ry = rx if ry is None else ry
        c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot))
        u, v = self.X - x, self.Y - y
        p, q = (u * c + v * s) / rx, (-u * s + v * c) / ry
        return (np.sqrt(p * p + q * q) - 1) * min(rx, ry)

    def poly(self, pts, r: float = 0.0):
        d = np.full(self.X.shape, 1e9, np.float32)
        inside = np.zeros(self.X.shape, bool)
        for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
            vx, vy = x1 - x0, y1 - y0
            t = np.clip(((self.X - x0) * vx + (self.Y - y0) * vy) / (vx * vx + vy * vy + 1e-9), 0, 1)
            d = np.minimum(d, np.hypot(self.X - x0 - t * vx, self.Y - y0 - t * vy))
            if y0 != y1:
                cross = ((y0 > self.Y) != (y1 > self.Y)) & (self.X < (x1 - x0) * (self.Y - y0) / (y1 - y0) + x0)
                inside ^= cross
        return np.where(inside, -d, d) - r

    def paint(self, d, color, bevel=1.0, spec=0.15, shin=18, clip=None, opacity=1.0, shade=0.38, folds=0.0, flat=False):
        """Lays a shape over the picture. bevel: how far in from its edge it stays rounded."""
        if clip is not None:
            d = np.maximum(d, clip)
        base = np.broadcast_to(np.asarray(color, np.float32) / 255.0, d.shape + (3,))
        if flat:
            lit = base
        else:
            t = np.clip(-d / bevel, 0, 1)
            z = bevel * np.sqrt(np.clip(1 - (1 - t) ** 2, 0, 1))
            if folds:
                z = z + folds * np.sin(self.X * 2.3 + self.Y * 3.1) * np.sin(self.Y * 2.2 - self.X * 1.4) * t
            gy, gx = np.gradient(z, 1.0 / RES)
            n = np.sqrt(gx * gx + gy * gy + 1)
            nx, ny, nz = -gx / n, -gy / n, 1 / n
            diff = np.clip(nx * LIGHT[0] + ny * LIGHT[1] + nz * LIGHT[2], 0, 1)
            hl = np.clip(nx * HALF[0] + ny * HALF[1] + nz * HALF[2], 0, 1) ** shin
            sky = 0.5 - 0.5 * ny
            light = 0.46 + 0.22 * sky + 0.66 * diff
            cool = np.array([0.93, 0.97, 1.10], np.float32)
            warm = np.array([1.03, 1.0, 0.95], np.float32)
            tint = cool + (warm - cool) * smoothstep(0.1, 0.8, diff)[..., None]
            lit = base * light[..., None] * tint + (spec * hl)[..., None]
        cov = np.clip(0.5 - d * RES / 1.5, 0, 1) * opacity
        if shade:
            # Contact shadow on whatever lies under the shape's edge, so limbs read apart.
            self.rgb *= 1 - (shade * opacity * (1 - smoothstep(0.0, 0.55, d)))[..., None]
        a = cov + self.a * (1 - cov)
        mix = np.where(a > 1e-5, cov / np.maximum(a, 1e-5), 0)[..., None]
        self.rgb = self.rgb * (1 - mix) + np.clip(lit, 0, 1) * mix
        self.a = a
        return d

    def image(self) -> Image.Image:
        h, w = self.a.shape
        n = SUPER
        a = self.a.reshape(h // n, n, w // n, n).mean((1, 3))
        pre = (self.rgb * self.a[..., None]).reshape(h // n, n, w // n, n, 3).mean((1, 3))
        rgb = pre / np.maximum(a, 1e-4)[..., None]
        # Colour carried a little past the edge: mipmaps then blend no black into the outline.
        for _ in range(4):
            hole = a < 0.02
            acc = np.zeros_like(rgb)
            cnt = np.zeros_like(a)
            for ax, s in ((0, 1), (0, -1), (1, 1), (1, -1)):
                m = np.roll(~hole, s, ax)
                acc += np.roll(rgb, s, ax) * m[..., None]
                cnt += m
            fill = hole & (cnt > 0)
            rgb[fill] = acc[fill] / cnt[fill][:, None]
            a = np.where(fill, 0.021, a)
        a = np.where(a <= 0.0211, 0, a)
        out = np.dstack([rgb, a])
        return Image.fromarray((np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8), "RGBA")


def boot(f: Figure, ankle, toe, color=BOOT, r=0.62):
    f.paint(f.limb((*ankle, r), (*toe, r * 0.85)), color, 0.6, spec=0.25)


def eyes(f: Figure, x, y, gap=0.95, r=0.17):
    for s in (-0.5, 0.5):
        f.paint(f.ball(x + s * gap, y, r, r * 1.25), (38, 28, 26), flat=True, shade=0)


# ---------------------------------------------------------------- people waving for help

POSES = {
    "wide": dict(size=(13, 15), hands=((0.85, 1.0), (12.15, 1.0)), elbows=((2.7, 3.2), (10.3, 3.2)),
                 shoulders=((4.9, 5.1), (8.0, 5.1)), head=(6.55, 2.35, 1.6), torso=((6.45, 5.6), (6.4, 9.2)), tw=1.72,
                 hips=((5.6, 9.7), (7.3, 9.7)), knees=((5.15, 11.9), (8.1, 11.8)), ankles=((4.95, 13.8), (8.9, 13.5)),
                 toes=((4.2, 14.15), (10.1, 14.15))),
    "up": dict(size=(8, 18), hands=((0.95, 0.95), (7.05, 0.95)), elbows=((1.08, 4.0), (6.92, 4.0)),
               shoulders=((2.35, 6.7), (5.65, 6.7)), head=(4.0, 4.15, 1.6), torso=((4.0, 7.3), (3.95, 11.5)), tw=1.7,
               hips=((3.15, 12.0), (4.85, 12.0)), knees=((2.7, 14.4), (5.4, 14.2)), ankles=((2.45, 16.7), (6.0, 16.1)),
               toes=((1.65, 17.3), (7.2, 16.85))),
    "tall": dict(size=(6, 20), hands=((1.25, 0.95), (4.55, 0.95)), elbows=((1.0, 4.0), (5.0, 4.0)),
                 shoulders=((1.65, 7.0), (4.35, 7.0)), head=(3.0, 4.6, 1.5), torso=((3.0, 7.6), (3.0, 12.2)), tw=1.4,
                 hips=((2.25, 12.8), (3.75, 12.8)), knees=((2.0, 15.6), (4.0, 15.5)), ankles=((1.75, 18.5), (4.45, 18.2)),
                 toes=((0.95, 19.25), (5.25, 19.1))),
}


def castaway(pose: str, outfit: str) -> Figure:
    p = POSES[pose]
    f = Figure(*p["size"])
    top, legs, skin = {
        "vest": (BLACK, (40, 42, 52), SKIN),
        "scientist": ((228, 232, 236), (128, 134, 144), SKIN),
        "sailor": ((34, 48, 128), (30, 42, 112), SKIN),
    }[outfit]
    for i in (0, 1):
        f.paint(f.limb((*p["hips"][i], 1.08), (*p["knees"][i], 0.9), (*p["ankles"][i], 0.7)), legs, 0.8, folds=0.03)
        boot(f, p["ankles"][i], p["toes"][i])
    for i in (0, 1):
        sx, sy = p["shoulders"][i]
        ex, ey = p["elbows"][i]
        hx, hy = p["hands"][i]
        wx, wy = ex + (hx - ex) * 0.72, ey + (hy - ey) * 0.72
        f.paint(f.ball(hx, hy, 0.72, 0.8), skin, 0.6)
        f.paint(f.limb((sx, sy, 1.0), (ex, ey, 0.84), (wx, wy, 0.7)), top, 0.7, folds=0.03)
    (tx, ty), (bx, by) = p["torso"]
    w = p["tw"]
    hx, hy, hr = p["head"]
    f.paint(f.limb((hx, hy + hr * 0.6, 0.62), (tx, ty, 0.7)), skin, 0.6)
    body = f.limb((tx, ty, w), (bx, by, w * 0.86))
    if outfit == "scientist":
        # The coat hangs open over the trousers.
        body = np.minimum(body, f.poly([(bx - w * 0.8, by - 1), (bx + w * 0.8, by - 1), (bx + w * 1.02, by + 1.9), (bx - w * 1.02, by + 1.9)], 0.15))
    f.paint(body, top, 1.3, folds=0.05)
    if outfit == "vest":
        vest = f.limb((tx, ty + 0.15, w * 0.98), (bx, by - 0.5, w * 0.92))
        f.paint(vest, (232, 58, 30), 1.0, spec=0.25)
        f.paint(f.limb((tx, ty - 1.4, 0.36), (tx, ty + 0.6, 0.12)), top, 0.3, clip=vest, shade=0.2)
        f.paint(f.limb((tx, ty + 0.4, 0.1), (bx, by + 0.6, 0.1)), (120, 22, 16), 0.2, clip=vest, shade=0.2)
        mid = (ty + by) / 2
        for yy in (mid - 0.35, mid + 1.25):
            f.paint(np.abs(f.Y - yy) - 0.24, REFLECT, 0.4, clip=vest, shade=0.15)
    elif outfit == "scientist":
        f.paint(f.poly([(tx - 0.75, ty - 1.4), (tx + 0.75, ty - 1.4), (tx, ty + 1.5)]), (92, 142, 190), 0.4, clip=body, shade=0.2)
        f.paint(f.limb((tx, ty - 0.9, 0.16), (tx, ty + 1.0, 0.24)), (150, 40, 40), 0.2, clip=body, shade=0.1)
        f.paint(f.limb((tx, ty + 1.4, 0.07), (bx, by + 2.4, 0.07)), (132, 140, 152), 0.1, clip=body, shade=0.1)
        f.paint(f.poly([(tx + w * 0.3, ty + 1.7), (tx + w * 0.72, ty + 1.7), (tx + w * 0.72, ty + 2.4), (tx + w * 0.3, ty + 2.4)]), (244, 190, 40), 0.2, clip=body)
    else:
        f.paint(f.poly([(tx - w * 0.85, ty - 1.5), (tx + w * 0.85, ty - 1.5), (tx + w * 0.55, ty + 0.35), (tx, ty + 1.7), (tx - w * 0.55, ty + 0.35)]), (112, 168, 240), 0.5, clip=body, shade=0.3)
        f.paint(f.poly([(tx - 0.55, ty - 1.4), (tx + 0.55, ty - 1.4), (tx, ty + 0.6)]), (240, 242, 246), 0.3, clip=body, shade=0.2)
        f.paint(np.abs(f.Y - (by + 0.55)) - 0.22, (24, 28, 60), 0.3, clip=body, shade=0.1)
    # Head
    if outfit != "sailor":
        hair = {"vest": (150, 62, 28), "scientist": (120, 74, 32)}[outfit]
        f.paint(f.ball(hx, hy - 0.12, hr * 1.02, hr * 1.05), hair, 0.9)
    head = f.paint(f.ball(hx, hy + 0.12, hr * 0.86, hr * 0.98), FACE, 0.8)
    eyes(f, hx, hy + 0.12)
    f.paint(f.ball(hx, hy + 0.78, 0.3, 0.2), (112, 38, 34), flat=True, shade=0)
    cap = f.Y - (hy - hr * 0.32)
    if outfit == "vest":
        f.paint(f.ball(hx, hy - 0.15, hr * 1.06, hr * 1.02), (214, 52, 34), 0.9, clip=cap, shade=0.14)
        f.paint(np.abs(f.Y - (hy - hr * 0.42)) - 0.2, (166, 34, 24), 0.25, clip=f.ball(hx, hy - 0.1, hr * 1.1), shade=0.2)
    elif outfit == "scientist":
        f.paint(f.ball(hx, hy - 0.3, hr * 1.04, hr * 0.9), hair, 0.7, clip=cap, shade=0.14)
        for s in (-0.5, 0.5):
            ring = np.abs(f.ball(hx + s * 0.98, hy + 0.12, 0.34)) - 0.07
            f.paint(ring, (40, 40, 48), flat=True, shade=0)
    else:
        f.paint(f.ball(hx, hy + 0.1, hr * 0.98, hr * 0.98), (96, 58, 30), 0.6, clip=np.maximum(cap, head * -1))
        f.paint(f.limb((hx - hr * 0.72, hy - hr * 0.5, 0.3), (hx + hr * 0.72, hy - hr * 0.5, 0.3)), (24, 34, 92), 0.3, shade=0.14)
        f.paint(f.ball(hx, hy - hr * 0.88, hr * 1.08, 0.46), (242, 244, 248), 0.45, shade=0.14)
    return f


# ---------------------------------------------------------------- the cable guy and his suits

def sling(f: Figure, x, y):
    """Hook at the end of the winch cable, on the registration point."""
    f.paint(np.abs(f.ball(x, y - 0.1, 0.52, 0.62)) - 0.17, STEEL, 0.17, spec=0.7)


def cable_guy(size=(10, 16), dx=0.0, dy=0.0, suit="summer") -> Figure:
    f = Figure(*size, dx=dx, dy=dy)
    red = (232, 62, 28)
    f.paint(f.limb((2.7, 9.4, 1.2), (4.7, 11.7, 0.95), (4.75, 14.3, 0.72)), (36, 38, 48), 0.9, folds=0.04)
    boot(f, (4.7, 14.7), (6.1, 15.2), r=0.68)
    f.paint(f.limb((2.8, 9.3, 1.3), (5.7, 11.6, 1.0), (7.4, 13.1, 0.74)), BLACK, 0.9, folds=0.04)
    boot(f, (7.6, 13.4), (9.25, 13.5), r=0.68)
    f.paint(f.limb((4.95, 10.05, 0.2), (4.05, 11.45, 0.2)), REFLECT, 0.25, shade=0.1, clip=f.limb((2.8, 9.3, 1.3), (5.7, 11.6, 1.0)))
    # Far arm, reaching for the hook
    f.paint(f.limb((3.2, 5.6, 0.8), (4.9, 6.9, 0.62), (5.5, 5.9, 0.5)), (176, 40, 20), 0.6)
    body = f.paint(f.limb((2.55, 5.7, 1.8), (2.45, 8.7, 1.65)), red, 1.4, spec=0.2, folds=0.05)
    f.paint(np.abs(f.Y - 0.12 * f.X - 7.5) - 0.3, REFLECT, 0.4, clip=body, shade=0.15)
    # Rescue harness: waist belt, shoulder strap and the sling up to the hook
    f.paint(np.abs(f.Y + 0.05 * f.X - 9.15) - 0.32, (52, 54, 62), 0.4, clip=body, shade=0.2)
    f.paint(f.limb((1.5, 4.4, 0.26), (3.7, 8.9, 0.26)), (52, 54, 62), 0.3, clip=body, shade=0.2)
    f.paint(f.limb((3.9, 8.9, 0.17), (5.0, 5.3, 0.17)), (232, 196, 72), 0.2, spec=0.2)
    sling(f, 5.0, 4.9)
    # Near arm
    f.paint(f.limb((2.6, 5.8, 0.98), (4.1, 7.9, 0.8), (5.4, 7.2, 0.62)), red, 0.8, spec=0.2, folds=0.04)
    f.paint(f.limb((4.62, 7.0, 0.16), (5.05, 8.1, 0.16)), REFLECT, 0.2, clip=f.limb((4.1, 7.9, 0.8), (5.4, 7.2, 0.62)), shade=0.1)
    f.paint(f.ball(6.05, 6.7, 0.68, 0.74), SKIN, 0.6)
    f.paint(f.limb((2.9, 3.9, 0.7), (2.7, 4.9, 0.8)), SKIN, 0.6)
    f.paint(f.ball(2.75, 2.65, 1.45, 1.55), FACE, 0.9)
    f.paint(f.ball(4.05, 2.95, 0.36, 0.3), FACE, 0.3, shade=0.12)
    f.paint(f.ball(3.6, 3.75, 0.34, 0.12), (130, 52, 44), flat=True, shade=0)
    # Helmet with visor and ear cup
    helmet = np.maximum(f.ball(2.05, 2.05, 1.95, 1.95), -f.ball(4.0, 3.9, 1.75, 1.75))
    f.paint(helmet, (250, 206, 28), 1.3, spec=0.55, shin=30)
    f.paint(f.limb((2.75, 2.05, 0.42), (3.95, 2.15, 0.42)), (58, 46, 30), 0.4, spec=0.7, shin=24)
    f.paint(f.ball(1.55, 2.9, 0.62, 0.74), (58, 60, 68), 0.45, spec=0.3)
    return f


def suited_guy(kind: str, size=None, dx=0.0, dy=0.0) -> Figure:
    """Side view with a hooded parka (Iceland, volcano) or the white anti-radiation suit."""
    f = Figure(*(size or ((10, 17) if kind == "parka" else (10, 16))), dx=dx, dy=dy)
    top, legs, glove = {"parka": ((236, 72, 28), BLACK, (40, 42, 50)),
                        "white": ((226, 230, 234), (206, 212, 220), (150, 156, 166))}[kind]
    k = 0.0 if kind == "parka" else -0.9
    f.paint(f.limb((4.0, 11.0 + k, 1.2), (3.3, 13.3 + k, 0.98), (2.95, 15.3 + k, 0.8)), legs, 0.9, folds=0.04)
    boot(f, (2.75, 15.75 + k), (4.05, 16.15 + k), color=BOOT if kind == "parka" else (112, 118, 128), r=0.72)
    f.paint(f.limb((4.6, 10.8 + k, 1.25), (6.7, 12.6 + k, 0.98), (7.9, 14.5 + k, 0.78)), legs, 0.9, folds=0.04)
    boot(f, (7.8, 15.2 + k), (9.1, 14.9 + k), color=BOOT if kind == "parka" else (112, 118, 128), r=0.7)
    body = f.paint(f.limb((3.8, 6.4 + k * 0.5, 1.85), (3.8, 9.8 + k, 2.05)), top, 1.5, spec=0.14, folds=0.07)
    f.paint(np.abs(f.Y - (8.9 + k)) - 0.3, (52, 54, 62) if kind == "parka" else (242, 196, 48), 0.35, clip=body, shade=0.2)
    f.paint(np.abs(f.X - 0.12 * f.Y - 3.5) - 0.12, (150, 36, 16) if kind == "parka" else (150, 156, 166), 0.2, clip=body, shade=0.15)
    f.paint(f.limb((4.8, 8.7 + k, 0.17), (6.95, 5.6 + k * 0.6, 0.17)), (232, 196, 72), 0.2)
    sling(f, 7.0, 5.6 if kind == "parka" else 5.0)
    f.paint(f.limb((3.6, 6.9 + k * 0.6, 1.02), (5.5, 8.9 + k, 0.86), (7.7, 7.9 + k, 0.7)), top, 0.9, folds=0.05)
    f.paint(f.ball(8.6, 7.4 + k, 0.8, 0.84), glove, 0.6)
    if kind == "parka":
        hood = np.minimum(f.ball(3.6, 3.3, 2.0, 2.15), f.poly([(2.7, 1.7), (3.55, 0.35), (4.6, 1.8)], 0.15))
        f.paint(hood, top, 1.3, folds=0.03)
        f.paint(f.ball(4.05, 3.45, 1.52, 1.68), (238, 232, 220), 0.45)          # fur trim
        f.paint(f.ball(4.2, 3.55, 1.18, 1.36), FACE, 0.7)
        f.paint(f.limb((3.45, 3.0, 0.46), (4.95, 3.0, 0.46)), (28, 116, 96), 0.4, spec=0.8, shin=22)
        f.paint(f.ball(4.45, 4.4, 0.32, 0.12), (130, 52, 44), flat=True, shade=0)
    else:
        f.paint(f.ball(3.3, 2.35, 1.85, 2.05), top, 1.2)
        f.paint(f.ball(3.35, 1.75, 1.72, 1.6), (22, 108, 62), 1.1, spec=0.5, shin=26)
        f.paint(f.limb((2.95, 2.55, 0.68), (4.35, 2.55, 0.68)), (16, 44, 34), 0.5, spec=0.9, shin=22)
        f.paint(f.ball(4.35, 3.75, 0.62, 0.55), (70, 74, 84), 0.4, spec=0.3)      # filter
        chest = (3.0, 7.0)
        f.paint(f.ball(*chest, 0.72), (244, 200, 30), 0.4)
        for a in (90, 210, 330):
            r = math.radians(a)
            f.paint(f.limb((chest[0] + 0.3 * math.cos(r), chest[1] - 0.3 * math.sin(r), 0.12), (chest[0] + 0.5 * math.cos(r), chest[1] - 0.5 * math.sin(r), 0.18)), (30, 30, 30), flat=True, shade=0)
    return f


def hanging_guy() -> Figure:
    """Cable guy in his parka, held by the black helicopter (Manic Volcanic)."""
    f = Figure(14, 17)
    top = (236, 72, 28)
    grey = (104, 108, 118)
    f.paint(f.limb((6.3, 10.9, 1.2), (4.9, 12.8, 0.98), (5.4, 15.0, 0.74)), grey, 0.9, folds=0.04)
    boot(f, (5.4, 15.4), (6.9, 16.1), r=0.66)
    f.paint(f.limb((8.2, 10.7, 1.2), (10.6, 12.0, 0.98), (11.7, 14.0, 0.74)), grey, 0.9, folds=0.04)
    boot(f, (11.8, 14.6), (13.1, 15.0), r=0.68)
    for pts, hand in ((((5.6, 6.2, 1.05), (2.6, 5.0, 0.85), (1.5, 3.2, 0.72)), (1.2, 1.7)), (((8.9, 6.2, 1.05), (11.5, 5.0, 0.85), (12.3, 3.2, 0.72)), (12.7, 1.7))):
        f.paint(f.ball(*hand, 0.82, 0.95), (40, 42, 50), 0.6)
        f.paint(f.limb(*pts), top, 0.9, folds=0.05)
    body = f.paint(f.limb((7.2, 6.5, 1.95), (7.1, 9.3, 2.0)), top, 1.5, folds=0.07)
    f.paint(np.abs(f.Y - 9.2) - 0.32, (52, 54, 62), 0.35, clip=body, shade=0.2)
    f.paint(np.abs(f.X - 7.2) - 0.1, (150, 36, 16), 0.2, clip=body, shade=0.15)
    hood = np.minimum(f.ball(7.2, 3.3, 2.0, 2.15), f.poly([(6.3, 1.7), (7.3, 0.3), (8.2, 1.8)], 0.15))
    f.paint(hood, top, 1.3, folds=0.03)
    f.paint(f.ball(7.2, 3.5, 1.55, 1.7), (238, 232, 220), 0.45)
    f.paint(f.ball(7.2, 3.6, 1.22, 1.4), FACE, 0.7)
    f.paint(f.limb((6.5, 3.05, 0.48), (7.9, 3.05, 0.48)), (28, 116, 96), 0.4, spec=0.8, shin=22)
    f.paint(f.ball(7.2, 4.45, 0.42, 0.3), (112, 38, 34), flat=True, shade=0)
    return f


def frozen_guy() -> Figure:
    """The cable guy in a block of ice: the parka figure sits 6,2 px in, as in the original."""
    f = Figure(25, 23)
    block = f.poly([(1.6, 2.4), (7.5, 0.9), (17.5, 0.8), (23.2, 2.2), (24.1, 10.5), (23.3, 18.6), (17.8, 21.6), (13.0, 22.3), (7.2, 21.4), (1.7, 18.4), (0.9, 10.0)], 0.3)
    f.paint(block, (150, 200, 236), 2.2, spec=0.3, shade=0)
    guy = suited_guy("parka", size=(25, 23), dx=6, dy=2)
    over = np.clip(guy.a, 0, 1)[..., None]
    ice = np.array([0.66, 0.84, 0.97], np.float32)
    f.rgb = f.rgb * (1 - over) + (guy.rgb * 0.72 + ice * 0.28) * over
    # Facets, inner cracks and the glint of the front face
    f.paint(f.poly([(2.2, 3.0), (7.8, 1.5), (6.0, 9.5), (4.4, 19.0), (1.9, 17.8), (1.3, 10.0)]), (226, 244, 255), 0.8, opacity=0.42, shade=0, clip=block)
    f.paint(f.poly([(23.0, 2.8), (17.6, 1.5), (19.4, 9.0), (20.4, 19.5), (22.8, 18.2), (23.6, 10.5)]), (104, 160, 214), 0.8, opacity=0.38, shade=0, clip=block)
    f.paint(f.poly([(8.0, 1.5), (17.4, 1.4), (16.4, 3.0), (8.6, 3.1)]), (240, 250, 255), 0.6, opacity=0.5, shade=0, clip=block)
    for pts in (((3.6, 5.5), (6.4, 9.5), (5.7, 13.2)), ((21.8, 5.0), (18.6, 9.4), (19.6, 14.0)), ((8.4, 20.2), (12.6, 18.7), (17.6, 20.2)), ((16.6, 4.2), (18.2, 7.2), (17.2, 9.4))):
        f.paint(f.limb(*[(x, y, 0.09) for x, y in pts], k=0.05), (244, 252, 255), flat=True, opacity=0.8, shade=0, clip=block)
    for x0, y0, x1, y1, r in ((4.6, 4.6, 3.6, 9.8, 0.36), (6.1, 4.2, 5.7, 6.4, 0.24)):
        f.paint(f.limb((x0, y0, r), (x1, y1, r * 0.6)), (255, 255, 255), flat=True, opacity=0.75, shade=0)
    edge = np.abs(block + 0.22) - 0.16
    f.paint(edge, (236, 248, 255), flat=True, opacity=0.65, shade=0, clip=block)
    f.a = f.a * 0.94
    return f


def diver() -> Figure:
    """Bermuda day 4: the cable guy under water, with tank, fins and camera."""
    f = Figure(19, 22)
    suit, dark, fin = (244, 112, 24), (52, 54, 62), (250, 176, 36)
    f.paint(f.limb((3.5, 6.6, 1.15), (4.7, 12.4, 1.1)), (170, 178, 188), 0.9, spec=0.6)          # tank
    f.paint(f.limb((3.3, 5.0, 0.36), (3.4, 5.8, 0.4)), dark, 0.3)
    f.paint(np.abs(f.limb((2.2, 4.3, 0.0), (4.2, 3.5, 0.0), (6.0, 4.5, 0.0), k=0.8)) - 0.22, dark, 0.2)   # hose
    f.paint(f.limb((5.8, 8.2, 1.05), (3.4, 9.0, 0.78), (2.2, 10.2, 0.62)), (206, 88, 20), 0.8)    # far arm
    f.paint(f.ball(1.6, 11.1, 0.72, 0.85), (58, 60, 68), 0.6)
    for pts, blade in ((((8.4, 12.6, 1.2), (8.5, 15.2, 0.95), (9.0, 17.2, 0.7)), [(8.5, 16.8), (9.9, 16.6), (13.4, 19.6), (12.6, 21.4), (10.6, 21.4)]),
                       (((9.2, 12.4, 1.25), (11.0, 14.0, 0.98), (12.6, 15.1, 0.72)), [(12.0, 15.7), (12.7, 14.4), (16.6, 11.4), (18.5, 12.6), (18.2, 14.4), (15.4, 16.3)])):
        f.paint(f.poly(blade, 0.25), fin, 0.6, spec=0.3)
        cx, cy = sum(p[0] for p in blade[2:]) / (len(blade) - 2), sum(p[1] for p in blade[2:]) / (len(blade) - 2)
        f.paint(f.limb((*pts[-1][:2], 0.13), (cx, cy, 0.1)), (196, 118, 18), 0.15, shade=0.2)
        f.paint(f.limb(*pts), suit, 0.9, folds=0.04)
    body = f.paint(f.limb((7.4, 7.8, 1.85), (8.7, 11.8, 1.6)), suit, 1.4, folds=0.05)
    f.paint(f.limb((6.4, 6.4, 0.24), (8.0, 10.6, 0.24)), dark, 0.25, clip=body, shade=0.2)
    f.paint(np.abs(f.Y + 0.35 * f.X - 13.4) - 0.42, dark, 0.35, clip=body, shade=0.2)
    f.paint(f.poly([(8.6, 9.9), (9.8, 9.5), (10.0, 10.5), (8.9, 10.9)], 0.1), (214, 218, 224), 0.2, spec=0.5)
    f.paint(f.limb((7.8, 7.5, 1.05), (10.6, 8.7, 0.82), (13.0, 7.3, 0.64)), suit, 0.9, folds=0.04)
    # Camera
    f.paint(f.poly([(14.2, 3.6), (17.8, 3.6), (17.8, 6.7), (14.2, 6.7)], 0.3), (86, 90, 100), 0.4, spec=0.35)
    f.paint(f.poly([(15.0, 2.7), (16.6, 2.7), (16.6, 3.4), (15.0, 3.4)], 0.12), (62, 64, 72), 0.25)
    f.paint(f.ball(16.1, 5.2, 1.18), (38, 40, 48), 0.5, spec=0.3)
    f.paint(f.ball(16.1, 5.2, 0.8), (96, 170, 214), 0.7, spec=0.9, shin=16)
    f.paint(f.ball(13.75, 6.9, 0.78, 0.82), (58, 60, 68), 0.6)
    # Hood and mask
    f.paint(f.ball(7.1, 3.7, 2.1, 2.55), suit, 1.4, spec=0.25)
    f.paint(f.ball(8.0, 4.0, 1.4, 1.65), FACE, 0.8)
    f.paint(f.limb((7.5, 3.4, 0.92), (8.9, 3.4, 0.88)), (26, 28, 34), 0.4, spec=0.3)
    f.paint(f.limb((7.6, 3.4, 0.58), (8.8, 3.4, 0.55)), (70, 150, 186), 0.5, spec=0.9, shin=14)
    f.paint(f.ball(8.5, 5.2, 0.62, 0.48), dark, 0.35, spec=0.3)
    return f


def hose() -> Figure:
    f = Figure(55, 5)
    x = np.arange(0, 57, 1.6)
    env = 0.35 + 1.1 * np.exp(-((x - 29) / 9) ** 2)
    pts = [(float(a), float(2.5 + e * math.sin(a * 0.62)), 0.34) for a, e in zip(x, env)]
    f.paint(f.limb(*pts, k=0.2), (120, 126, 136), 0.35, spec=0.4)
    return f


# ---------------------------------------------------------------- skier, bathers

def ski_girl(frame: int) -> Figure:
    size, sh, arms, head = [
        ((18, 19), 0.0, (((5.2, 6.6), (3.0, 4.8), (1.5, 1.8)), ((8.6, 6.4), (11.2, 4.7), (13.1, 2.4))), (7.6, 4.6)),
        ((17, 19), -1.0, (((4.2, 6.6), (2.0, 4.7), (1.1, 1.8)), ((7.6, 6.4), (10.2, 4.4), (12.0, 1.6))), (6.6, 4.6)),
        ((16, 20), -2.0, (((3.3, 7.0), (1.1, 4.6), (3.0, 1.15)), ((6.8, 6.9), (9.1, 4.5), (8.2, 1.2))), (5.4, 5.2)),
    ][frame]
    f = Figure(*size)
    oy = 1.0 if frame == 2 else 0.0
    pink, pants = (240, 60, 200), BLACK
    # Skis point up to the right, as in the original
    for ox, up, tint in ((1.7, -0.9, (120, 126, 138)), (0.0, 0.0, (176, 182, 192))):
        path = [(3.2, 17.6), (10.6, 14.4), (12.6, 13.0), (13.9, 11.2), (14.5, 9.2)]
        f.paint(f.limb(*[(x + ox + sh, y + up + oy, 0.36 - 0.03 * i) for i, (x, y) in enumerate(path)]), tint, 0.3, spec=0.6)
    f.paint(f.limb((7.2 + sh, 11.2 + oy, 1.35), (10.1 + sh, 12.4 + oy, 1.05), (8.1 + sh, 15.0 + oy, 0.8)), (36, 38, 48), 0.9, folds=0.04)
    f.paint(f.limb((6.4 + sh, 11.2 + oy, 1.4), (8.9 + sh, 13.0 + oy, 1.05), (6.4 + sh, 15.3 + oy, 0.8)), pants, 0.9, folds=0.04)
    for ax, ay in ((8.4, 15.0), (6.3, 15.7)):
        f.paint(f.limb((ax + sh - 0.3, ay + oy - 0.3, 0.72), (ax + sh + 0.9, ay + oy - 0.25, 0.6)), (206, 210, 218), 0.5, spec=0.35)
    for s, e, h in arms:
        f.paint(f.ball(*h, 0.98, 1.05), (40, 42, 50), 0.7)
        wx, wy = e[0] + (h[0] - e[0]) * 0.66, e[1] + (h[1] - e[1]) * 0.66
        f.paint(f.limb((*s, 1.02), (*e, 0.86), (wx, wy, 0.78)), pink, 0.9, folds=0.05)
    hx, hy = head
    body = f.paint(f.limb((hx - 0.5, hy + 2.5, 1.75), (hx - 0.9, hy + 5.4, 1.6)), pink, 1.4, folds=0.06)
    f.paint(np.abs(f.Y - (hy + 6.0)) - 0.3, (166, 28, 136), 0.35, clip=body, shade=0.15)
    f.paint(np.abs(f.Y - (hy + 3.4)) - 0.22, (250, 222, 244), 0.3, clip=body, shade=0.1)
    gold = (206, 142, 48)
    for x0, x1 in ((-1.25, -1.6), (1.2, 1.35)):
        f.paint(f.limb((hx + x0 * 0.8, hy, 0.62), (hx + x0, hy + 2.6, 0.62), (hx + x1, hy + 4.6, 0.3)), gold, 0.5, folds=0.05)
    f.paint(f.ball(hx, hy, 1.62, 1.68), gold, 0.9)
    f.paint(f.ball(hx - 0.05, hy + 0.3, 1.22, 1.4), FACE, 0.8)
    f.paint(f.ball(hx, hy - 0.7, 1.72, 1.35), pink, 0.9, clip=f.Y - (hy - 0.55), shade=0.14)
    f.paint(f.limb((hx - 1.4, hy - 0.6, 0.27), (hx + 1.4, hy - 0.6, 0.27)), (250, 222, 244), 0.3, shade=0.14)
    f.paint(f.ball(hx + 0.5, hy - 2.25, 0.62), (250, 222, 244), 0.5)
    eyes(f, hx - 0.05, hy + 0.35, 1.0)
    f.paint(f.ball(hx - 0.05, hy + 1.08, 0.36, 0.22), (150, 44, 50), flat=True, shade=0)
    return f


def swimmer_woman(frame: int) -> Figure:
    p = [
        dict(size=(18, 20), head=(9.0, 2.6), arms=(((7.1, 6.0), (4.2, 4.6), (0.9, 3.2)), ((10.9, 6.0), (13.8, 4.5), (16.9, 1.9))),
             chest=(9.0, 6.9), hip=(8.9, 10.8), legs=(((8.2, 11.9), (6.3, 15.0), (8.6, 18.3)), ((9.7, 11.9), (10.6, 15.0), (12.4, 18.6)))),
        dict(size=(13, 21), head=(6.4, 3.4), arms=(((4.7, 6.9), (2.7, 4.7), (0.9, 1.5)), ((8.2, 6.9), (10.4, 5.0), (11.5, 1.3))),
             chest=(6.5, 7.9), hip=(6.6, 11.8), legs=(((5.9, 12.9), (4.3, 15.9), (6.4, 19.8)), ((7.4, 12.9), (9.4, 16.0), (11.5, 19.0)))),
        dict(size=(10, 25), head=(3.9, 5.7), arms=(((2.0, 9.1), (0.95, 5.6), (1.4, 1.0)), ((5.3, 9.1), (6.9, 5.7), (7.1, 1.0))),
             chest=(3.6, 10.2), hip=(3.3, 14.6), legs=(((2.7, 15.7), (1.8, 19.2), (3.0, 23.8)), ((4.1, 15.7), (6.6, 18.7), (9.0, 21.0)))),
    ][frame]
    f = Figure(*p["size"])
    skin, red, gold = (240, 178, 142), (224, 26, 34), (222, 168, 60)
    hx, hy = p["head"]
    cx, cy = p["chest"]
    bx, by = p["hip"]
    # Hair blown to the right, behind the shoulders
    for ex, ey in ((4.2, 2.9), (4.3, 4.6), (2.7, 5.8)):
        f.paint(f.limb((hx + 0.6, hy - 0.2, 0.95), (hx + 1.7, hy + ey * 0.55, 0.75), (hx + ex, hy + ey, 0.18)), gold, 0.6, folds=0.05)
    for hip, knee, foot in p["legs"]:
        mx, my = foot
        f.paint(f.limb((*hip, 1.02), (*knee, 0.76), (mx, my, 0.45), (mx + 0.35, my + 0.45, 0.4), k=0.9), skin, 0.8)
    for s, e, h in p["arms"]:
        f.paint(f.limb((*s, 0.7), (*e, 0.55), (*h, 0.5), k=0.9), skin, 0.6)
        f.paint(f.ball(*h, 0.62, 0.68), skin, 0.6, shade=0)
    f.paint(f.limb((hx, hy + 1.0, 0.55), (cx, cy - 1.0, 0.62)), skin, 0.5)
    body = f.limb((cx, cy - 0.3, 1.62), ((cx + bx) / 2, (cy + by) / 2 + 0.2, 1.12), (bx, by + 0.6, 1.5), k=0.9)
    f.paint(body, skin, 1.3)
    f.paint(np.abs(f.Y - cy) - 0.72, red, 0.7, clip=body, shade=0.2)
    for s in (-1, 1):
        f.paint(f.limb((cx + s * 0.8, cy - 0.5, 0.13), (cx + s * 0.62, cy - 2.0, 0.13)), red, 0.15, clip=body, shade=0.1)
    f.paint(f.poly([(bx - 1.9, by + 0.1), (bx + 1.9, by + 0.1), (bx + 1.5, by + 0.9), (bx, by + 2.1), (bx - 1.5, by + 0.9)]), red, 0.6, clip=body, shade=0.2)
    f.paint(f.ball(hx, hy - 0.15, 1.6, 1.75), gold, 0.9)
    f.paint(f.ball(hx - 0.12, hy + 0.25, 1.18, 1.4), FACE, 0.8)
    f.paint(f.ball(hx, hy - 1.05, 1.42, 0.82, 8), gold, 0.6, shade=0.14)
    eyes(f, hx - 0.12, hy + 0.15, 1.0)
    f.paint(f.ball(hx - 0.12, hy + 0.95, 0.42, 0.26), (170, 26, 40), flat=True, shade=0)
    return f


def swimmer_man(frame: int) -> Figure:
    p = [
        dict(size=(20, 19), head=(12.3, 2.3), arms=(((10.5, 6.0), (6.6, 6.3), (3.2, 4.8)), ((14.0, 6.2), (16.0, 8.4), (19.0, 10.4))),
             chest=(12.2, 6.6), hip=(10.6, 9.9), legs=(((9.5, 10.0), (4.6, 10.2), (1.5, 13.0)), ((10.4, 11.4), (7.9, 14.6), (8.8, 17.9)))),
        dict(size=(18, 21), head=(10.2, 2.3), arms=(((8.6, 6.0), (4.9, 3.2), (0.9, 5.0)), ((12.0, 6.3), (15.4, 6.6), (17.0, 9.8))),
             chest=(10.2, 6.6), hip=(9.5, 10.4), legs=(((8.4, 11.2), (4.0, 13.4), (2.6, 17.4)), ((9.9, 12.0), (8.2, 16.0), (9.0, 20.0)))),
        dict(size=(17, 23), head=(10.1, 4.0), arms=(((8.3, 7.8), (4.7, 5.6), (2.3, 1.6)), ((12.0, 7.8), (14.2, 5.6), (15.3, 2.2))),
             chest=(10.1, 8.4), hip=(9.4, 12.5), legs=(((8.3, 13.6), (5.4, 17.0), (1.5, 20.3)), ((10.6, 13.6), (11.8, 17.8), (13.4, 21.9)))),
    ][frame]
    f = Figure(*p["size"])
    skin, blue, hair = (232, 160, 122), (30, 72, 214), (176, 122, 34)
    hx, hy = p["head"]
    cx, cy = p["chest"]
    bx, by = p["hip"]
    far, near = p["arms"]
    f.paint(f.limb((*far[0], 0.9), (*far[1], 0.68), (*far[2], 0.56), k=0.9), skin, 0.7)
    f.paint(f.ball(*far[2], 0.7), skin, 0.6, shade=0)
    for hip, knee, foot in p["legs"]:
        dx = -0.75 if foot[0] < 5 and frame != 2 else (-0.6 if frame == 2 and foot[0] < 5 else 0.75)
        leg = f.limb((*hip, 1.22), (*knee, 0.92), (*foot, 0.56), (min(max(foot[0] + dx, 0.55), p["size"][0] - 0.6), min(foot[1] + 0.4, p["size"][1] - 0.6), 0.48), k=0.9)
        f.paint(leg, skin, 0.9)
        kx, ky = hip[0] + (knee[0] - hip[0]) * 0.42, hip[1] + (knee[1] - hip[1]) * 0.42
        f.paint(f.limb((*hip, 1.42), (kx, ky, 1.32)), blue, 0.9, folds=0.06)
    f.paint(f.limb((hx, hy + 1.0, 0.72), (cx, cy - 1.0, 0.85)), skin, 0.6)
    body = f.limb((cx, cy, 1.95), (bx, by, 1.55), k=0.8)
    f.paint(body, skin, 1.5)
    f.paint(f.limb((cx, cy - 0.4, 0.08), (cx + (bx - cx) * 0.8, cy + (by - cy) * 0.7, 0.05)), (186, 116, 84), 0.1, shade=0.05, clip=body, opacity=0.7)
    ax, ay = bx - cx, by - cy
    ln = math.hypot(ax, ay)
    along = ((f.X - cx) * ax + (f.Y - cy) * ay) / ln
    f.paint(np.maximum(f.limb((cx, cy, 1.95), (bx, by + 0.3, 1.7), k=0.8), ln - 0.6 - along), blue, 0.9, folds=0.05, shade=0.2)
    f.paint(np.abs(along - ln + 0.35) - 0.2, (232, 238, 250), 0.2, clip=body, shade=0.1)
    f.paint(f.limb((*near[0], 0.95), (*near[1], 0.7), (*near[2], 0.56), k=0.9), skin, 0.7)
    f.paint(f.ball(*near[2], 0.7), skin, 0.6, shade=0)
    f.paint(f.ball(hx, hy - 0.1, 1.62, 1.72), hair, 0.9)
    f.paint(f.ball(hx - 0.1, hy + 0.3, 1.25, 1.42), FACE, 0.8)
    f.paint(f.ball(hx + 0.05, hy - 0.95, 1.5, 0.85, -8), hair, 0.6, shade=0.14)
    eyes(f, hx - 0.1, hy + 0.25, 1.0)
    f.paint(f.ball(hx - 0.1, hy + 1.05, 0.42, 0.24), (124, 40, 36), flat=True, shade=0)
    return f


# ---------------------------------------------------------------- iceberg enemies, alien

def soldier_head(f: Figure, x, y):
    f.paint(f.ball(x, y, 1.45, 1.6), (50, 53, 62), 1.1)
    f.paint(f.limb((x - 0.6, y - 0.05, 0.44), (x + 0.6, y - 0.05, 0.44)), FACE, 0.4, shade=0.15)
    eyes(f, x, y - 0.03, 0.9, 0.19)


def soldier_body(f: Figure, x, sy, hy, legs):
    cloth = (58, 62, 72)
    for knee, ankle, toe in legs:
        side = -0.75 if ankle[0] < x else 0.75
        f.paint(f.limb((x + side, hy, 1.15), (*knee, 0.92), (*ankle, 0.72)), cloth, 0.9, folds=0.05)
        boot(f, ankle, toe, r=0.72)
    body = f.paint(f.limb((x, sy, 1.95), (x, hy - 0.5, 1.6)), cloth, 1.4, folds=0.06)
    f.paint(f.limb((x, sy + 0.4, 1.5), (x, sy + 2.2, 1.45)), (74, 80, 74), 0.6, clip=body)       # vest
    f.paint(np.abs(f.Y - (hy - 0.35)) - 0.32, (34, 35, 40), 0.35, clip=body, shade=0.15)
    for s in (-0.8, 0.0, 0.8):
        f.paint(f.poly([(x + s - 0.27, sy + 1.6), (x + s + 0.27, sy + 1.6), (x + s + 0.27, sy + 2.6), (x + s - 0.27, sy + 2.6)], 0.06), (92, 98, 88), 0.2, clip=body, shade=0.25)


def rocket_soldier(right: bool) -> Figure:
    # Facing right is the mirror picture, one row shorter at the top.
    f = Figure(14, 20, dy=-1, mirror=15) if right else Figure(15, 21)
    cloth = (58, 62, 72)
    soldier_body(f, 8.9, 10.6, 15.4, (((6.4, 16.9), (4.9, 18.9), (2.9, 19.2)), ((11.1, 17.0), (12.0, 19.2), (12.1, 20.1))))
    f.paint(f.limb((10.4, 10.4, 1.0), (11.2, 12.6, 0.8), (9.7, 11.7, 0.66)), cloth, 0.8)
    soldier_head(f, 9.5, 7.6)
    # Launcher: tube on the shoulder, rocket in the muzzle, flared exhaust
    f.paint(f.limb((3.1, 3.4, 0.62), (13.2, 14.2, 0.62)), (112, 120, 92), 0.6, spec=0.3)
    f.paint(f.limb((12.5, 13.5, 0.68), (13.9, 14.9, 0.95)), (72, 76, 68), 0.6, spec=0.2)
    f.paint(f.limb((2.6, 2.9, 0.78), (3.6, 3.95, 0.7)), (72, 76, 68), 0.5)
    tip, nose = ((1.3, 1.6), (2.1, 2.35)) if right else ((0.55, 0.65), (1.7, 1.95))
    f.paint(f.limb((*tip, 0.16), (*nose, 0.72), (2.6, 2.85, 0.6)), (176, 48, 36), 0.6, spec=0.35)
    for t in (0.32, 0.66):
        x, y = 3.1 + 10.1 * t, 3.4 + 10.8 * t
        f.paint(f.limb((x - 0.45, y + 0.42, 0.16), (x + 0.45, y - 0.42, 0.16)), (52, 56, 48), 0.2, shade=0.1)
    f.paint(f.limb((7.5, 9.9, 1.05), (4.6, 10.0, 0.84), (4.3, 8.0, 0.68)), cloth, 0.8, folds=0.04)
    f.paint(f.ball(4.3, 6.8, 0.86, 0.9), (44, 46, 54), 0.6)
    return f


def waving_soldier(right: bool) -> Figure:
    f = Figure(12, 18, mirror=12 if right else None)
    cloth = (58, 62, 72)
    f.paint(f.limb((8.4, 7.6, 1.0), (10.0, 9.6, 0.82), (10.7, 11.0, 0.68)), cloth, 0.8, folds=0.04)
    f.paint(f.ball(11.0, 12.0, 0.78, 0.88), SKIN, 0.6)
    soldier_body(f, 6.9, 7.4, 12.0, (((4.0, 13.8), (2.7, 15.9), (0.9, 16.3)), ((8.7, 14.0), (9.7, 16.1), (9.9, 17.1))))
    f.paint(f.limb((5.4, 7.1, 1.05), (3.2, 5.0, 0.84), (1.9, 2.9, 0.66)), cloth, 0.8, folds=0.04)
    f.paint(f.ball(1.25, 1.55, 0.8, 0.92, -25), SKIN, 0.6)
    f.paint(f.limb((0.95, 1.0, 0.3), (0.5, 0.45, 0.24)), SKIN, 0.25, shade=0.05)
    soldier_head(f, 7.6, 4.7)
    return f


def alien() -> Figure:
    f = Figure(23, 38)
    skin, dark = (178, 220, 208), (150, 190, 188)
    for s in (-1, 1):
        def m(x, y, *r):
            return (11.4 + s * x, y, *r)
        f.paint(f.limb(m(1.5, 27.4, 1.25), m(3.0, 30.0, 0.95), m(4.4, 33.2, 0.8)), skin, 0.9)
        foot = f.poly([m(4.2, 33.0), m(9.0, 32.4), m(8.4, 34.2), m(5.8, 35.0)], 0.1)      # webbed toes
        for tx, ty in ((9.9, 31.9), (9.9, 34.0), (6.4, 35.7)):
            foot = f.blend(foot, f.limb(m(4.4, 33.4, 0.9), m(tx, ty, 0.55)), 0.7)
        f.paint(foot, dark, 1.1, shade=0.2)
        f.paint(f.limb(m(2.2, 20.6, 0.95), m(5.6, 23.6, 0.72), m(8.2, 22.6, 0.6)), skin, 0.7)
        for tx, ty in ((10.4, 20.9), (10.9, 22.5), (9.9, 24.0)):
            f.paint(f.limb(m(8.2, 22.6, 0.62), m(tx, ty, 0.36)), skin, 0.4, shade=0.12)
    f.paint(f.limb((11.4, 16.6, 0.95), (11.4, 20.2, 1.1)), dark, 0.9)
    f.paint(f.limb((11.4, 20.6, 2.5), (11.4, 24.6, 2.35), (11.4, 27.2, 2.3)), skin, 2.0, spec=0.3)
    head = f.blend(f.ball(11.6, 7.6, 7.3, 7.2), f.ball(11.5, 13.2, 3.9, 4.1), 5.0)
    f.paint(head, skin, 5.5, spec=0.3, shin=14)
    for s in (-1, 1):
        eye = f.ball(11.5 + s * 3.35, 10.3, 3.05, 1.85, s * -16)
        f.paint(eye, (16, 18, 24), 1.3, spec=0.55, shin=20, shade=0.25)
        f.paint(f.ball(11.5 + s * 3.35 - 1.0, 9.5, 0.62, 0.36, -20), (220, 244, 250), flat=True, shade=0, opacity=0.85)
    for s in (-1, 1):
        f.paint(f.ball(11.5 + s * 0.45, 13.6, 0.18, 0.3), (92, 124, 126), flat=True, shade=0)
    f.paint(f.limb((10.3, 15.6, 0.13), (11.5, 15.9, 0.17), (12.7, 15.6, 0.13)), (96, 84, 100), flat=True, shade=0)
    return f


# ---------------------------------------------------------------- output

WAVERS = [("wide", 0), ("up", 1), ("tall", 2)]


def cast() -> dict[str, dict[int, object]]:
    rb = {46: lambda: cable_guy(), 146: lambda: suited_guy("white"), 186: lambda: suited_guy("parka"),
          198: frozen_guy, 212: hanging_guy, 201: lambda: rocket_soldier(False), 202: lambda: rocket_soldier(True),
          207: lambda: waving_soldier(False), 208: lambda: waving_soldier(True)}
    bt = {46: lambda: cable_guy((12, 18), 1, 1), 368: diver, 369: hose, 171: alien}
    for pose, i in WAVERS:
        rb[64 + i] = lambda pose=pose: castaway(pose, "vest")
        rb[150 + i] = lambda pose=pose: castaway(pose, "scientist")
        rb[203 + i] = lambda pose=pose: castaway(pose, "sailor")
        bt[150 + i] = lambda pose=pose: castaway(pose, "sailor")
        rb[183 + i] = lambda i=i: ski_girl(i)
        bt[183 + i] = lambda i=i: swimmer_woman(i)
        bt[188 + i] = lambda i=i: swimmer_man(i)
    return {"rescueblade": rb, "bermuda": bt}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--preview", type=Path, help="write a sheet (original beside HD) here instead of the game files")
    args = ap.parse_args()
    sheet = []
    for game, members in cast().items():
        assets = ROOT / "extracted" / game / "assets"
        index = json.loads((assets / "hd.json").read_text())
        for num, draw in sorted(members.items()):
            src = next((assets / "bitmaps").glob(f"3_{num:03d}__*.png"))
            img = draw().image()
            low = Image.open(src).convert("RGBA")
            if img.size != (low.width * SCALE, low.height * SCALE):
                raise SystemExit(f"{game} 3:{num}: {img.size} does not match the original {low.size}")
            if args.preview:
                sheet.append((f"{game[0]}{num}", low, img))
                continue
            out = f"bitmaps_hd/{src.stem}.webp"
            img.save(assets / out, "WEBP", lossless=True)
            index[f"bitmaps/{src.name}"] = {"alpha": True, "file": out, "scale": SCALE}
        if not args.preview:
            (assets / "hd.json").write_text(json.dumps(index, indent=1, sort_keys=True) + "\n")
            print(f"{game}: {len(members)} frames")
    if args.preview:
        cw, ch, cols = 440, 330, 6
        im = Image.new("RGB", (cw * cols, ch * math.ceil(len(sheet) / cols)), (96, 132, 168))
        for i, (_, low, img) in enumerate(sheet):
            x, y = (i % cols) * cw, (i // cols) * ch
            s = min(210 / low.width, 310 / low.height, 16)
            size = (round(low.width * s), round(low.height * s))
            a, b = low.resize(size, Image.NEAREST), img.resize(size, Image.LANCZOS)
            im.paste(a, (x + 5, y + 10), a)
            im.paste(b, (x + 220, y + 10), b)
        im.save(args.preview)


if __name__ == "__main__":
    main()
