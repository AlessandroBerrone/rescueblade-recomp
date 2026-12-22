"""Renders the HD frames of the buildings, structures and remaining objects of both games, for the
"Graphics: HD" set: oil rig, transformer, cooling tower, reactor, waste building, snow hut with its
mast and drift, icebergs, fuel rods with their glow and casks, steam valve, snowball, missile with
its mask, level padlock and the parasol, umbrella and ball lying on the beach.

Shapes are measured on the original bitmaps and modelled in original pixels (vehicle_kit.py,
creature_kit.py), so size and registration point stay those of the original and survivors keep
standing on roofs and ice.

Run it after scripts/upscale_hd_assets.py, which would overwrite these files.

Needs: pip install bpy pillow numpy
Run from the repository root:
  python scripts/render_structures.py [--only NUMBER ...] [--samples N] [--preview FILE]
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import render_vehicles as rv  # noqa: E402
from vehicle_kit import *  # noqa: E402,F401,F403
from creature_kit import *  # noqa: E402,F401,F403


def finish(w, h, scale):
    return shoot(w, h, scale, rv.SAMPLES)


def day(energy=3.0, strength=0.62, sun=(-0.7, -0.6, 0.6)):
    light(sun=sun, energy=energy, sky="#eaf2ff", horizon="#c4cfd8", ground="#6d777e", strength=strength)


def turned(profile, cx, art, mat, d=0.0, smooth=True, tip=0.0, steps=240, n=220):
    """A body of revolution on a vertical axis with painted skin. profile rows are (y, radius);
    art(x, y, front) gives linear RGB. tip lowers the front edge, as seen from slightly above."""
    y0, y1 = profile[0][0], profile[-1][0]
    y = np.unique(np.concatenate([np.linspace(y0, y1, steps), [p[0] for p in profile]]))
    k = np.array(profile, float)
    r = curve_at(profile, y)[:, 0] if smooth else np.interp(y, k[:, 0], k[:, 1])
    a = np.linspace(0, 2 * math.pi, n, endpoint=False)
    X = cx + r[:, None] * np.cos(a)
    D = r[:, None] * np.sin(a)
    Y = np.repeat(y[:, None], n, 1)
    col = art(X, Y, -D / np.maximum(r[:, None], 0.01))
    return surface(np.stack([X, Y - D * tip, D + d], -1), col, mat)


def flat(color, shape):
    return np.broadcast_to(np.array(srgb(color)), shape + (3,)).copy()


def grime(c, x, y, tone="#4a4632", a=0.5, seed=0):
    """Weather streaks running down and soft blotches."""
    c = mix(c, tone, a * step(cloud(x / 2.6, y / 34, seed), 0.52, 0.85))
    return mix(c, tone, 0.6 * a * step(cloud(x / 11, y / 13, seed + 1), 0.5, 0.85))


def board(poly, d, color, mat, art=None, thick=1.5, bevel=0.25):
    """A flat wall facing the camera, with painted skin on a thin slab."""
    x0, y0 = np.min([p[:2] for p in poly], 0)
    x1, y1 = np.max([p[:2] for p in poly], 0)
    ob = puff(poly, color, d, art, mat, fat=0.02, cap=0.05, res=4, smooth=False)
    edge = plate([p[:2] for p in poly], d + 0.02, d + thick, paint(color, rough=0.7))
    return ob, edge


def lattice(a, b, wa, wb, mat, r=0.28, bays=8, depth=None):
    """A square truss from a to b (x, y, d), wa wide at a and wb at b, with cross bracing."""
    a, b = np.array(a, float), np.array(b, float)
    t = unit(b - a)
    u = unit(np.cross(t, [0, 0, 1.0]))
    v = np.array([0, 0, 1.0])

    def at(k, i):
        w = (wa + (wb - wa) * k) / 2
        s = ((-1, -1), (1, -1), (1, 1), (-1, 1))[i % 4]
        return a + (b - a) * k + u * s[0] * w + v * s[1] * w * (1 if depth is None else depth)

    for i in range(4):
        tube([at(0, i), at(1, i)], r, mat)
    ks = np.linspace(0, 1, bays + 1)
    for q, (k0, k1) in enumerate(zip(ks, ks[1:])):
        for i in range(4):
            tube([at(k1, i), at(k1, i + 1)], r * 0.7, mat)
            tube([at(k0, i + q % 2), at(k1, i + 1 - q % 2)], r * 0.65, mat)


# ---------------------------------------------------------------- oil rig

def oil_rig():
    day()
    main = paint("#5a9f90", rough=0.55, dirt=0.5, grain=6)
    pale = paint("#8cc4b0", rough=0.55, dirt=0.4, grain=6)
    deep = paint("#2f6f6b", rough=0.6, dirt=0.4, grain=6)
    dark = paint("#1c4448", rough=0.7)
    iron = paint("#46605f", rough=0.5, metal=0.3)
    olive = paint("#8a9a45", rough=0.55, dirt=0.3)
    lamp = glow("#ffe9a8", 1.6)
    # legs: two in front with their feet, two behind
    revolve([(88, 9), (90, 12), (93, 13.2), (100, 13.8)], 18, main, 0, True)
    for x, y0, y1, r, m, d in ((18, 66, 90, 6.4, main, 0), (36, 70, 97.5, 7, deep, 34), (76.6, 74, 100, 5.8, main, -4), (94, 78, 98.5, 6, deep, 30)):
        revolve([(y0, r), (y1, r)], x, m, d)
        for y in np.arange(y0 + 5, y1, 6):
            ring(x, y, d, r + 0.05, 0.22, dark, "z")
    revolve([(96, 8), (100, 9.5), (104, 10)], 76.6, main, -4)
    # bracing under the deck
    for p, q in (((22, 74), (66, 101)), ((22, 90), (72, 80)), ((63, 101), (74, 91)), ((82, 97), (99, 84)), ((64, 82), (70, 87.6)), ((82, 84), (92, 97))):
        tube([(*p, 12), (*q, 12)], 0.85, main)
    tube([(52.4, 78, 8), (52.2, 96, 8)], 0.9, deep)
    tube([(52.2, 88, 8), (52.2, 96, 8)], 1.2, dark)
    # decks, the farther the lower to the right
    decks = [
        ([(5, 51), (20, 50.6), (36, 54.4), (54, 56.6), (80, 60.6), (80, 63.4), (52, 59.6), (32, 57.4), (18, 54.6), (5, 54)], -4, 24, pale),
        ([(4.4, 60), (20, 58.8), (44, 61.6), (62, 63.4), (82, 65.6), (98, 70.6), (98, 73.8), (80, 70), (58, 67.6), (30, 64.8), (5, 63.2)], -8, 30, pale),
        ([(5, 68.6), (14, 66.4), (30, 68), (52, 71.4), (72, 73.6), (98, 75.2), (115.6, 78.2), (113, 81), (96, 79.8), (70, 78), (48, 75.4), (28, 72.2), (14, 70.6), (6, 71.4)], -9, 32, pale),
    ]
    for poly, d0, d1, m in decks:
        plate(poly, d0, d1, m, 0.3)
    walls = [([(13, 54), (26, 56), (50, 59.4), (78, 63), (78, 66), (46, 62.6), (13, 60)], 0, deep), ([(12, 62.6), (40, 65), (70, 68.4), (97, 73), (97, 76), (60, 72.6), (30, 69), (12, 67)], -3, deep),
             ([(24, 71), (50, 74.6), (72, 77.4), (72, 80.4), (58, 80), (40, 76), (26, 74)], 0, dark)]
    for poly, d, m in walls:
        plate(poly, d, d + 20, m)
    for x in np.arange(15, 77, 4.2):
        y = 57.2 + (x - 13) * 0.105
        rect(x, y - 0.7, x + 1.8, y + 0.8, -0.4, 0, lamp if int(x) % 3 == 0 else dark)
        y = 65.2 + (x - 12) * 0.112
        rect(x, y - 0.8, x + 2.2, y + 0.9, -3.4, -3, pale if int(x) % 2 else dark)
    # railings
    for a, b, d in (((5, 51), (20, 50.6), -4), ((20, 50.6), (54, 56.6), -4), ((54, 56.6), (80, 60.6), -4), ((62, 63.4), (98, 70.6), -8), ((98, 75.2), (115.6, 78.2), -9)):
        n = max(3, int((b[0] - a[0]) / 2.6))
        tube([(a[0], a[1] - 2, d), (b[0], b[1] - 2, d)], 0.16, pale)
        tube([(a[0], a[1] - 1.1, d), (b[0], b[1] - 1.1, d)], 0.12, pale)
        for k in np.linspace(0, 1, n):
            x, y = a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k
            tube([(x, y, d), (x, y - 2, d)], 0.14, pale)
    # modules on deck
    for x0, y0, x1, y1, d, m in ((47, 51.6, 53.4, 58.6, -1, deep), (54, 50.4, 62, 60, -2, pale), (62.6, 55, 67.4, 63.6, -3, olive), (33, 53, 39, 60, -2, main), (70, 60, 79, 69.6, -5, deep),
                                 (56, 64, 63, 69, -9.4, main), (84, 67, 88, 72, -6, main), (17, 48.4, 21, 51.4, 4, main)):
        rect(x0, y0, x1, y1, d, d + 8, m, 0.4)
        for k in np.arange(x0 + 1, x1 - 0.8, 1.7):
            rect(k, y0 + 1.2, k + 0.7, y1 - 1, d - 0.15, d, dark)
    # derrick with its wind walls
    lattice((57.4, 58, 6), (61.8, 1.5, 6), 18, 4.2, iron, 0.42, 13)
    for y0, y1, m in ((15.6, 24, main), (30.6, 42, pale)):
        poly = []
        for y, s in ((y0, -1), (y0, 1), (y1, 1), (y1, -1)):
            k = (58 - y) / 56.5
            poly.append((57.4 + 4.4 * k + s * (9 - 6.9 * k) * 0.86, y))
        plate(poly, 1.5, 2, m)
        plate(poly, 9, 9.5, deep)
    rect(58.6, 0.2, 65, 3, 3, 9, iron, 0.3)
    lattice((65.8, 58, 2), (64.6, 4, 4), 1.6, 1.2, iron, 0.2, 18)
    # cranes, flare boom and aerials
    for x, y0, y1, d in ((36, 60, 44, -4), (90.4, 72, 57, -6)):
        tube([(x, y0, d), (x, y1, d)], 1.4, main)
    rect(32, 47.4, 40.6, 52.6, -7, -1, olive, 0.5)
    rect(33, 48.4, 36, 50.6, -7.3, -7, glass("#1a2f38"))
    lattice((34, 48, -4), (22.4, 21.6, -4), 2.4, 1.0, iron, 0.26, 10)
    for p, q, r in (((37.6, 47, -4), (37.4, 39.6, -4), 0.55), ((22.4, 21.6, -4), (37.4, 39.6, -4), 0.2), ((22.4, 22, -4), (22.6, 31, -4), 0.16)):
        tube([p, q], r, iron)
    ball(22.6, 31.6, -4, 0.8, iron)
    rect(87, 59, 93.4, 63, -9, -4, olive, 0.5)
    lattice((89, 60, -6), (81.6, 42, -6), 2.0, 0.9, iron, 0.24, 8)
    lattice((82, 66, -6), (94, 48.4, -6), 1.6, 1.0, iron, 0.22, 8)
    tube([(81.6, 42, -6), (82, 48.6, -6)], 0.16, iron)
    lattice((109.4, 76.6, 0), (124.6, 58, 0), 2.2, 1.2, pale, 0.26, 9)
    tube([(124.4, 58.4, 0), (125.4, 55.6, 0)], 0.7, dark)
    tube([(10.6, 52, 0), (6.4, 45, 0)], 0.3, pale)
    tube([(18.4, 49, 4), (18.4, 47, 4)], 0.25, pale)
    return finish(128, 100, 6)


# ---------------------------------------------------------------- transformer

def transformer():
    day()
    steel = paint("#8f98bd", rough=0.42, metal=0.15, dirt=0.35, grain=7)
    light_ = paint("#b4bcdc", rough=0.4, metal=0.15, dirt=0.25, grain=7)
    navy = paint("#232a48", rough=0.6)
    black = paint("#14182a", rough=0.6)
    chrome = paint("#d3dcf0", rough=0.18, metal=0.7)
    red = skin(0.18, 0.8, shine=0.08)
    rect(17, 42, 111, 95.6, 0, 40, navy, 0.6)
    rect(16, 86.6, 112, 96.6, -5, 30, black, 0.8)
    # the three switch cabinets
    for x0, x1 in ((11.6, 28), (55.6, 72.4), (100, 116.4)):
        cx = (x0 + x1) / 2
        inner = max(x0, 15), min(x1, 112)
        rect(x0, 53.6, x1, 61, -8, 4, light_, 0.8)
        rect(x0 + 0.4, 62.4, x1 - 0.4, 72.6, -8, 4, steel, 0.8)
        rect(inner[0] + 0.6, 75.6, inner[1] - 0.6, 85, -7, 4, steel, 0.8)
        rect(x0 + 2, 64, x1 - 3, 71, -8.4, -8, light_, 0.3)
        tube([(cx + 0.6, 69.8, -9), (cx + 3, 69.8, -9.4), (cx + 3.4, 66.8, -9.4)], 0.55, black)
        rect(cx - 5, 77.4, cx + 5, 78.2, -7.4, -7, navy)
        rect(cx - 5, 80, cx + 5, 80.8, -7.4, -7, navy)
        rect(cx - 5, 82.6, cx + 5, 83.4, -7.4, -7, navy)
    # radiators
    for x0, x1 in ((31.8, 53), (75, 96.4)):
        for y0, y1 in ((60.4, 69), (71, 78), (80, 87)):
            rect(x0, y0, x1, y1, -4, 2, navy, 0.2)
            for x in np.arange(x0 + 0.5, x1 - 0.8, 1.55):
                rect(x, y0 + 0.3, x + 0.85, y1 - 0.3, -7, -3, light_, 0.2)
            rect(x0 - 0.2, y0 + (y1 - y0) * 0.42, x1 + 0.2, y0 + (y1 - y0) * 0.58, -7.5, -6.6, steel, 0.15)
        rect(x0 + 5, 48.6, x1 - 4, 61, -3, 3, steel, 0.5)
        rect(x0 + 8, 51, x1 - 8, 60, -3.6, -3, light_, 0.6)
        rect(x0 + 3.4, 42.6, x1 - 2.8, 46.8, -5, 6, steel, 0.6)
    # frame
    rect(25, 39.6, 104, 42, -4, 20, light_, 0.4)
    for x in (33.6, 53.2, 74.4, 94.4):
        rect(x - 2, 38.4, x + 2, 60, -6, 8, steel, 0.5)
        rect(x - 1.8, 88, x + 1.8, 98.6, -9, 0, steel, 0.4)
        rect(x - 2.8, 97.2, x + 2.8, 99, -9.6, 0, light_, 0.3)
        for y in (41, 45, 50, 56):
            ball(x, y, -6.2, 0.5, chrome)
    # bushings: ribbed porcelain with chrome caps
    glaze = lambda x, y, f: mix(flat("#a01210", x.shape), "#3c0507", 0.75 * (0.5 + 0.5 * np.cos(y * 2 * math.pi / 2.6)))  # noqa: E731
    for x, y0, y1, r, cap, d in ((27, 16, 41, 3.1, 3.0, 8), (21.4, 17.6, 43.4, 3.6, 3.9, -1), (64.8, 18.6, 42.6, 3.1, 4.0, -1), (100.4, 16, 41, 3.1, 3.0, 8), (105.4, 17.6, 43.4, 3.6, 3.9, -1)):
        prof = [(y, r * (1 + 0.14 * math.cos(y * 2 * math.pi / 2.6)) * (0.9 + 0.1 * (y - y0) / (y1 - y0))) for y in np.arange(y0, y1, 0.32)]
        turned(prof, x, glaze, red, d, smooth=False, steps=30, n=64)
        revolve([(y0 - 0.8, r * 0.75), (y0 + 0.8, r * 0.8)], x, steel, d)
        revolve([(y1 - 0.6, r * 1.15), (y1 + 1.6, r * 1.25)], x, steel, d)
        ball(x, y0 - 3.4 + (0.4 if cap < 3.5 else 0), d, cap, chrome)
    for x in (21.4, 64.8, 105.4):
        rect(x - 3.4, 44.6, x + 3.4, 53.6, -3, 5, navy, 0.6)
        rect(x - 2.4, 46, x + 2.4, 52, -3.6, -3, steel, 0.4)
    # side fittings: bus bars, corrugated coolers and oil pipes
    for s in (1, -1):
        X = lambda x: x if s == 1 else 127.6 - x  # noqa: B023,E731
        plate([(X(0), 32.4), (X(8), 30.4), (X(18.6), 30.2), (X(18.6), 36), (X(8), 36), (X(0), 35.4)], -2, 4, light_, 1.0)
        plate([(X(13), 36), (X(18.6), 36), (X(18.6), 52), (X(15.6), 42)], 0, 4, navy, 0.3)
        plate([(X(12), 47), (X(18.6), 41), (X(20), 54), (X(12), 54)], -3, 6, steel, 0.6)
        for k in range(6):
            y = 59 + k * 4.3
            plate([(X(3 + (k == 0) * 2), y), (X(9.4), y - 1.2), (X(9.4), y + 3), (X(2.6), y + 3.2)], -4, 6, steel, 0.8)
        tube([(X(13), 50.6, -5), (X(9.4), 52, -5), (X(8.6), 56, -5), (X(9.6), 62, -5), (X(9.8), 86, -5), (X(9.6), 90, -5), (X(12.6), 92.2, -5), (X(18), 92, -5)], 0.9, light_)
        tube([(X(15), 73, -4), (X(13.6), 75, -4), (X(13.4), 86, -4), (X(15.6), 88, -4)], 0.7, light_)
    return finish(128, 100, 6)


# ---------------------------------------------------------------- nuclear plant

CONCRETE = "#b7b184"


def cooling_tower():
    day(3.2, 0.5, (-0.85, -0.5, 0.45))
    con = skin(0.85, 0.0, bump=0.12, grain=2.5)
    prof = [(2, 40.6), (4.6, 42), (7, 42.2), (10.5, 41.6), (20, 39.4), (32, 38.4), (45, 38.0), (60, 38.6), (80, 40.4), (100, 43.6), (120, 48), (140, 54.8), (155.4, 60.6)]

    def art(x, y, front):
        c = flat(CONCRETE, x.shape)
        c = mix(c, "#d2cc98", 0.6 * step(cloud(x / 17, y / 26, 3), 0.45, 0.8))
        c = mix(c, "#a08e55", 0.55 * (1 - step(np.abs(y - 36), 8, 34)))
        c = grime(c, x, y, "#6d6848", 0.36, 5)
        c = mix(c, "#6a6546", 0.55 * np.exp(-((((y + 1) % 13.3) - 6.6) / 0.33) ** 2))
        seam = np.abs(((x - 64) / np.interp(y, *np.array(prof).T) * 14 + 0.5) % 1 - 0.5)
        c = mix(c, "#746f4e", 0.3 * (1 - step(seam, 0.01, 0.06)))
        return mix(c, "#565236", 0.6 * step(y, 148, 156))

    turned(prof, 64, art, con, tip=0.055)
    turned([(2.1, 38), (3, 38.6), (14, 37.6)], 64, lambda x, y, f: flat("#4c4833", x.shape), con, tip=0.055)
    turned([(1.6, 40.9), (2.6, 42.3), (4.2, 42.5)], 64, lambda x, y, f: flat("#cbc596", x.shape), con, tip=0.055)
    # caged ladder following the shell
    rail, dark = paint("#8f8f78", rough=0.5, metal=0.3), paint("#35382c", rough=0.8)
    path = np.array([(1.5, 38.6), (25, 40.2), (50, 40.6), (75, 39.4), (100, 36.8), (120, 34), (140, 30.4), (156.5, 26.8)])
    ys = np.linspace(2, 156, 78)

    def spot(y, off, out):
        x = curve_at(path, np.array([y]))[0][0] + off
        r = np.interp(y, *np.array(prof).T)
        q = -math.sqrt(max(r * r - (x - 64) ** 2, 1))
        return (x, y - q * 0.055, q - out)

    for off in (-3, 0, 3):
        tube([spot(y, off, 0.4) for y in ys], 0.55, dark)
        tube([spot(y, off, 1.9) for y in ys], 0.36, rail)
    for i, y in enumerate(np.arange(4, 156, 2.2)):
        tube([spot(y, -3, 1.7), spot(y, 3, 1.7)], 0.3, rail)
        if i % 5 == 0:
            tube([spot(y, -3.4, 2.2), spot(y, 3.4, 2.2)], 0.85, rail)
        if i % 2:
            tube([spot(y, -3, 1.6), spot(y + 2.2, 0, 1.6)], 0.2, dark)
    return finish(128, 160, 6)


def reactor():
    day(2.8, 0.55, (-0.75, -0.6, 0.6))
    con = skin(0.8, 0.0, bump=0.08, grain=2)
    tan, sand, shade = "#96905c", "#bdb980", "#4b4f40"

    def wall(c):
        c.noise(9, "#b6b078", 0.5, 2)
        c.noise(3, "#5f5b3a", 0.45, 4, 0.55, 0.9, (0.6, 4))

    # stair tower behind
    board([(8, 38), (52, 30), (52, 150), (7.4, 150)], 40, tan, con, wall)
    board([(34, 10), (51, 10), (51, 40), (34, 40)], 38, "#8d8a62", con, lambda c: (wall(c), c.paint(step(c.X - (c.Y - 10) * 0.55, 38, 34), shade, 0.9)))
    tube([(47.6, 10, 37), (47.6, 34, 37)], 0.8, paint("#8b9484", rough=0.4))
    tube([(50, 10, 37), (50, 34, 37)], 0.5, paint("#40443a", rough=0.6))
    board([(5, 11), (35, 11), (35, 40), (5, 40)], 34, tan, con, wall, thick=8)
    board([(8, 40), (34, 40), (34, 50), (8, 50)], 36, shade, con)
    for k in range(6):
        plate([(1.6, 14.6 + 4.3 * k), (35.4, 14.6 + 4.3 * k), (35.4, 17 + 4.3 * k), (1.6, 17 + 4.3 * k)], 29, 35, paint(sand if k in (0, 5) else "#a59f68", rough=0.8, dirt=0.4), 0.3)
    plate([(3.4, 4), (5, 3), (32, 3), (34.4, 5), (34.6, 10), (4, 10)], 27, 44, paint("#8f8f64", rough=0.8, dirt=0.4), 0.6)

    # lower drum and its darker belly
    def drum(x, y, front):
        c = flat("#5d6353", x.shape)
        c = grime(c, x, y, "#2c3028", 0.6, 8)
        return mix(c, "#33372f", 0.8 * (1 - step(y, 89, 96)))

    turned([(88, 56.4), (104, 55.6), (116, 51.6), (128, 46), (140, 45), (150, 45)], 64.4, drum, con, tip=0.0)
    board([(100, 129), (117, 129), (117, 139), (121, 139), (121, 150), (100, 150)], -4, "#4c4f49", con)
    board([(108, 115), (119, 115), (119, 119), (108, 119)], -4, "#55584d", con)

    def shell(x, y, front):
        c = flat("#dfdedb", x.shape)
        c = mix(c, "#d9d6bd", 0.5 * step(cloud(x / 9, y / 12, 6), 0.5, 0.8))
        c = grime(c, x, y, "#8f8d78", 0.45, 11)
        rib = np.abs(((x - 64.4) / np.maximum(np.sqrt(np.maximum(1 - ((87 - y) / 57) ** 2, 0.001)) * 56.4, 1) * 7 + 0.5) % 1 - 0.5)
        c = mix(c, "#b9b69f", 0.5 * (1 - step(rib, 0.008, 0.03)))
        c = mix(c, "#b9b69f", 0.5 * np.exp(-((((y - 30) % 14.2) - 7) / 0.25) ** 2))
        burn = np.exp(-(((x - 95) / 27) ** 2 + ((y - 58) / 34) ** 2))
        return mix(c, "#25252a", np.clip(1.6 * burn * (0.6 + 0.6 * cloud(x / 6, y / 6, 3)), 0, 0.93))

    turned([(87 - 57 * math.sin(t), 56.4 * math.cos(t) + 0.02) for t in np.linspace(math.pi / 2, 0, 60)], 64.4, shell, con, smooth=False)
    rim = paint("#a5a683", rough=0.7, dirt=0.4)
    revolve([(85.6, 57.4), (86, 58), (88.6, 58), (89, 57.4)], 64.4, rim)
    rect(2.2, 85.8, 12, 88.6, -6, 6, rim, 0.5), rect(116, 85.8, 126, 88.6, -6, 6, rim, 0.5)

    # the blown hole: torn edge, darkness, reinforcing bars
    soot = skin(0.95, 0.0)

    def deep(x, y):
        return -math.sqrt(max(1 - ((x - 64.4) / 56.4) ** 2 - ((87 - y) / 57) ** 2, 0.0)) * 56.4

    def patch(poly, color, out):
        P = [(x, y) for x, y in poly]
        ob = puff(P, color, 0, lambda c: c.noise(3, "#17171a", 0.6, 9), soot, fat=0.05, smooth=False)
        for v in ob.data.vertices:
            v.co.y += deep(v.co.x, -v.co.z) - out
        return ob

    patch([(76, 36), (84, 34.4), (91, 40), (97, 47), (103, 55), (111, 58), (114, 70), (113, 75), (106, 75), (105.6, 87), (89, 87), (88.6, 74), (84, 75), (74, 74), (74.6, 66), (72, 58), (73, 44)], "#6c6a62", 0.3)
    patch([(78.6, 37), (84, 36.6), (90, 43), (95.6, 50.4), (100, 57.4), (109.6, 60), (112, 72), (104, 73), (103.6, 85), (91, 85), (90.4, 73), (90, 60), (84, 59), (83.6, 65), (82, 72.4), (76, 72), (76.8, 64.6), (75, 57), (74, 46.6), (79.6, 45)], "#030304", 0.8)
    bar = paint("#6d5a48", rough=0.6, metal=0.4)
    for x, y0, y1 in ((79, 38, 58), (84.6, 38, 64), (90.4, 44, 72), (96, 52, 84), (101.6, 59, 84), (107, 60, 72)):
        tube([(x + 0.3 * math.sin(y), y, deep(x, y) - 1.2) for y in np.linspace(y0, y1, 12)], 0.32, bar)
    for y, x0, x1 in ((47, 75, 92), (56.6, 76, 99), (64, 91, 110), (72, 91, 111), (79.4, 91.6, 103)):
        tube([(x, y + 0.4 * math.sin(x), deep(x, y) - 1.2) for x in np.linspace(x0, x1, 12)], 0.3, bar)
    patch([(83, 58), (89, 59), (88.6, 66), (91, 66), (90, 74), (86, 72), (83, 72), (84, 65)], "#77756c", 1.6)

    # galleries around the drum and the ground slab
    board([(8.4, 95.6), (24, 96.6), (62, 104.4), (62, 106), (8.4, 104)], -58, sand, con, wall)
    board([(8.6, 104), (63, 104), (63, 117), (8.6, 117)], -60, "#6d6c54", con, lambda c: (wall(c), [c.stroke([(x, 104), (x, 117)], 0.5, "#c5c290", 0.9, crisp=True) for x in (16, 34, 47.6, 61)],
                                                                                       c.paint(1 - step(c.Y, 104, 107), "#33352a", 0.8)))
    for x in np.arange(18, 60, 2.6):
        tube([(x, 109, -61), (x, 116.6, -61)], 0.2, rim)
    tube([(16, 109, -61), (61, 109, -61)], 0.3, rim)
    board([(9, 116.6), (64, 116.6), (88, 118), (92, 120), (14, 120)], -62, sand, con, wall)
    board([(8, 120), (15.6, 120), (20, 131), (30, 133), (30, 150), (7, 150)], -58, tan, con, wall)
    board([(5.6, 134), (35, 134), (35, 147), (5.6, 147)], -64, "#a5a068", con, wall, thick=8)
    board([(35, 134), (44, 138), (62, 146), (35, 147)], -62, "#5c5c44", con)
    board([(5, 133), (36, 133), (36, 135), (5, 135)], -65, "#c7c48c", con)
    board([(110.6, 91), (121, 91), (121, 92.4), (112, 92.4), (112, 104), (110.6, 104)], -20, "#b5b58d", con)
    board([(0, 147), (6, 145), (121.4, 145), (121.4, 162), (0, 162)], -68, "#a19b64", con, lambda c: (wall(c), c.paint(1 - step(c.Y, 145, 148), "#dbd8a6", 0.9), c.stroke([(112, 148), (112, 162)], 0.4, "#6c683f", 0.8)))
    img = finish(128, 160, 6)
    return smoke(img, 6, [(82, 27, 3.6, 10, 0.34), (87, 28, 2.6, 7, 0.24), (97.4, 38, 3.2, 12, 0.32), (105.6, 40, 3.4, 14, 0.34), (76, 27, 4, 5, 0.16)])


def smoke(img, scale, puffs, color="#15161a"):
    """Soot hanging in the air behind the building: rows (x, y, radius x, radius y, strength)."""
    h, w = img.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w] / scale
    a = np.zeros((h, w))
    n = cloud(xx / 3.2, yy / 9, 21)
    for x, y, rx, ry, s in puffs:
        a = np.maximum(a, s * np.exp(-(((xx - x - 1.5 * (n - 0.5)) / rx) ** 2 + ((yy - y) / ry) ** 2)) * (0.45 + 1.1 * n))
    rgb = np.array([int(color[i : i + 2], 16) / 255 for i in (1, 3, 5)])
    fade = np.clip(np.minimum(np.minimum(xx, w / scale - xx), np.minimum(yy, h / scale - yy)) / 4, 0, 1)
    lay = np.concatenate([np.broadcast_to(rgb, (h, w, 3)), (a * fade)[..., None]], -1)
    return over(img, lay.astype(np.float32))


def trefoil(x, y, r, d, mat, turn=90.0):
    """The radiation sign, one blade pointing up."""
    disc(x, y, d, r * 0.2, mat)
    for k in range(3):
        a0 = math.radians(turn + 120 * k - 30)
        arc = np.linspace(a0, a0 + math.radians(60), 14)
        P = [(x + q * r * math.cos(t), y - q * r * math.sin(t)) for q, ts in ((0.32, arc), (1, arc[::-1])) for t in ts]
        decal(plate(P, d - 0.2, d, mat))


def waste_building():
    day(3.2, 0.55, (-0.6, -0.65, 0.6))
    con = skin(0.8, 0.0, bump=0.08, grain=2)
    white = lambda c: (c.noise(10, "#c9cabb", 0.5, 2), c.noise(3, "#8b8d80", 0.35, 5, 0.55, 0.9, (0.6, 5)))  # noqa: E731

    def stack(x, y, front):
        c = flat("#b3ab72", x.shape)
        c = grime(c, x, y, "#5b5535", 0.6, 7)
        return mix(c, "#7d7850", 0.45 * np.exp(-((((y + 2) % 9.4) - 4.7) / 0.3) ** 2))

    def burnt(x, y, front):
        c = stack(x, y, front)
        q = np.exp(-(((x - 87) / 9) ** 2 + ((y - 64) / 20) ** 2)) * (0.5 + cloud(x / 4, y / 5, 4))
        return mix(c, "#141412", np.clip(2.0 * q, 0, 0.94))

    def shaded(x, y, front):
        c = stack(x, y, front)
        return mix(c, "#33352a", 0.86 * step(y - 1.75 * (x - 107), 78, 84))

    turned([(4, 8.4), (5, 9), (9, 9.2), (173, 10.4)], 116.4, shaded, con, 26, smooth=False)
    turned([(5, 8), (6, 8.6), (9, 8.8), (84, 9.4)], 87.8, burnt, con, 14, smooth=False)
    dark = skin(0.95)
    for x, r, d in ((87.8, 7, 14), (116.4, 7.4, 26)):
        turned([(5.2 if x < 100 else 4.2, r), (8, r)], x, lambda x, y, f: flat("#23231c", x.shape), dark, d, tip=0.0)
    # shell hole in the first stack
    puff([(84, 57), (88, 59), (90, 63), (94, 65), (95.4, 72), (92.6, 75), (91.6, 68), (88, 65), (84.6, 61)], "#070706", 4.2, None, dark, 0.05, smooth=False)
    # building
    board([(5, 101), (82, 101), (82, 177), (5, 177)], 0, "#d3d4cc", con, white, thick=20)
    board([(82, 98), (99, 98), (99, 158), (82, 158)], 0.5, "#54565e", con, lambda c: (c.noise(6, "#3a3c44", 0.6, 4), c.blob(94, 100, 8, 14, "#101014", 0.8)))
    grey = "#a9ab9f"
    plate([(8, 94), (98, 94), (94, 101.4), (10, 101.4)], -1, 18, paint("#4d4e58", rough=0.8))
    roof = lambda c: (white(c), c.paint(1 - step(c.Y, 73.6, 76), "#e6e7dc", 0.9), c.blob(84, 78, 13, 9, "#26251f", 0.75), c.paint(step(c.X, 82, 85), "#33343a", 0.85))  # noqa: E731
    board([(1.4, 76), (6, 73.6), (98, 73.6), (102.6, 76), (102.6, 85), (1.4, 85)], -8, grey, con, roof, thick=28)
    board([(1.4, 88), (102.6, 88), (102.6, 92), (99, 94.4), (5, 94.4), (1.4, 92)], -8, "#8f918a", con, lambda c: (white(c), c.paint(step(c.X, 82, 85), "#26272c", 0.9)), thick=28)
    rect(3, 84.6, 101, 88.4, -4, 18, paint("#08080a", rough=0.9))
    # warning sign
    sign = paint("#e6dc10", rough=0.45, coat=0.3, dirt=0.25, grain=9)
    ink = paint("#0d0d0a", rough=0.5)
    rect(18.6, 103.6, 65.4, 150, -2, 0, sign, 0.5)
    for y in (104.4, 149):
        for x in (19.8, 64.2):
            ball(x, y + (1 if y < 110 else -1), -2, 0.45, paint("#8a8a7a", rough=0.3, metal=0.8))
    decal(text("DANGER", 42, 108.4, -2.1, 6, paint("#c4260c", rough=0.4), "ArchivoBlack-Regular.ttf", 39))
    trefoil(42, 129, 16.4, -2.1, ink)
    decal(text("FUEL ROD TEST", 42, 146.6, -2.1, 3.1, ink, "ArchivoBlack-Regular.ttf", 38))
    # test bench in front
    wall = lambda c: (c.noise(8, "#c0ba80", 0.5, 3), c.noise(3, "#615c3a", 0.4, 6, 0.55, 0.9, (0.6, 3)))  # noqa: E731
    board([(23, 156), (104, 156), (104, 181), (23, 181)], -30, "#a49e6a", con, wall)
    board([(23, 156.4), (27, 150.4), (112, 149.4), (118.6, 152), (104, 156.4)], -29.5, "#d9d694", con, wall)
    board([(104, 156.4), (118.6, 152), (120, 154), (120, 176), (104, 181)], -29, "#4a4b3d", con, wall)
    board([(39, 160.6), (99.6, 160.6), (99.6, 168), (39, 168)], -30.4, "#d5d194", con)
    hole = paint("#050505", rough=0.9)
    rect(41, 161.6, 99, 166.6, -31, -30, hole)
    plate([(104.4, 161.6), (112, 161), (112, 165), (104.4, 166.6)], -30, -28, hole)
    img = finish(128, 180, 5)
    return smoke(img, 5, [(76, 50, 5.5, 16, 0.8), (72, 58, 4.5, 10, 0.55), (101, 62, 4.5, 14, 0.6), (105, 52, 3, 9, 0.3), (77, 70, 6, 9, 0.75), (101, 92, 4, 14, 0.8)])


# ---------------------------------------------------------------- snow and ice

def snow(grain=1.2, bump=0.25):
    return skin(0.6, 0.15, bump=bump, grain=grain, shine=0.5)


def snow_drift():
    day(2.0, 0.6)

    def art(c):
        c.dh += 1.6 * (cloud(c.X / 7, c.Y / 4, 3) - 0.5)
        c.noise(8, "#c0cdf0", 0.6, 4)
        c.noise(5, "#e6cdf0", 0.6, 6)
        c.paint(step(c.X - 0.4 * c.Y, 22, 40), "#93c2e2", 0.7)

    puff([(-1, 31), (6, 28), (11, 25), (14, 20), (17, 14), (20, 8), (24, 3.2), (29, 0.6), (35, 0.4), (39, 2.2), (43, 7), (47, 14), (50, 20), (54, 25), (60, 28.6), (65, 31),
          (65, 40), (-1, 40)], "#ecebfa", 0, art, snow(), 0.8)
    return finish(64, 32, 8)


def snow_mast():
    day()
    iron, dish = paint("#8d9cb8", rough=0.45, metal=0.3), paint("#55687a", rough=0.45, metal=0.2)
    pale = paint("#c3d0e2", rough=0.4)
    lattice((8.2, 130, 0), (8.2, 37, 0), 8.2, 8.2, iron, 0.62, 20)
    tube([(12, 40, 0), (12, 0.6, 0)], 0.42, pale)
    tube([(8, 40, 0), (8, 11.4, 0)], 0.42, iron)
    for y, w in ((4, 4.6), (7, 5.4)):
        tube([(12 - w, y, 0), (12.8, y, 0)], 0.26, iron)
    for y in (13.6, 15.6, 18):
        tube([(4.6, y, 0), (9.4, y, 0)], 0.26, iron)
    for x, y, r in ((12, 20.6, 2.0), (12, 65, 1.9)):
        ball(x, y, -4, r, dish, (1, 0.5, 1))
        ball(x - 0.2, y - 0.2, -5, r * 0.4, pale)
    ball(11, 31, -5, 4.6, dish, (0.95, 0.35, 1.08))
    ring(11, 31, -5.6, 4.3, 0.3, pale)
    ball(10.8, 31, -7, 0.9, pale)
    ball(2.6, 30.4, -3, 2.6, dish, (0.9, 0.6, 1.2))
    ball(1.4, 31.6, -4.6, 1.3, glow("#ffffff", 1.6))
    rect(2.6, 37, 13.4, 39, -5, 5, iron, 0.4)
    tube([(3.4, 50, -4.4), (14.8, 49, -4.4)], 0.35, iron)
    for y in np.arange(44, 127, 14.5):
        rect(3, y, 6.2, y + 0.9, -4.8, -4, paint("#eef3fb", rough=0.6), 0.3)
    return finish(16, 128, 8)


def snow_hut():
    day(2.8, 0.7)
    con, ice = skin(0.7, 0.05), snow(1.0, 0.2)

    def planks(tone, gap):
        def art(c):
            c.noise(5, tone, 0.45, 3, 0.45, 0.9, (3, 0.7))
            for y in np.arange(12, 42, gap):
                c.paint(np.exp(-(((c.Y - y - 0.02 * (128 - c.X) * (y < 30)) / 0.28) ** 2)), "#2b1a10", 0.6)
        return art

    # the brown side, the red corner in the light and the teal end
    board([(66, 14), (90, 12.4), (125.6, 9), (125.6, 39.4), (66, 40)], 4, "#94582a", con, planks("#b9793f", 3.1))
    board([(49.6, 15), (67.6, 15.6), (67.6, 40.6), (57.6, 40.6)], 2, "#e4553c", con, lambda c: [c.paint(np.exp(-(((c.Y - y) / 0.28) ** 2)), "#8e2418", 0.6) for y in np.arange(18, 41, 3.1)])
    board([(47, 14), (50.4, 15), (59, 34), (58, 41), (47, 41)], 1.4, "#2f2a14", con)
    board([(2.4, 14), (48.4, 14), (48.4, 38.6), (2.4, 38.6)], 0, "#176b7c", con, lambda c: (
        [c.paint(np.exp(-(((c.X - x) / 0.3) ** 2)), "#0b3b48", 0.7) for x in np.arange(5.4, 48, 3.2)], c.blob(10, 19, 9, 3.4, "#5fa2e0", 0.7), c.paint(step(c.X, 38, 47), "#0a3038", 0.7)))
    wood, black = paint("#9aa3a8", rough=0.6), glass("#0a0c12")
    rect(32.8, 18.8, 41.4, 39, -1, 0, wood, 0.3), rect(34, 20, 40.2, 39, -1.6, -0.8, black)
    ball(39.2, 30, -1.8, 0.4, paint("#d0b060", metal=0.8, rough=0.3))
    for x0, y0, x1, y1 in ((83.6, 18.6, 92, 30), (116, 18, 124.4, 29)):
        rect(x0, y0, x1, y1, 2.6, 4, wood, 0.4), rect(x0 + 1.4, y0 + 1.4, x1 - 1.4, y1 - 1.6, 2.2, 3, black)
        rect((x0 + x1) / 2 - 0.3, y0 + 1.4, (x0 + x1) / 2 + 0.3, y1 - 1.6, 1.8, 2.4, wood), rect(x0 + 1.4, (y0 + y1) / 2 - 0.3, x1 - 1.4, (y0 + y1) / 2 + 0.3, 1.8, 2.4, wood)
        puff([(x0 - 0.6, y1), (x1 + 0.6, y1), (x1 + 0.4, y1 - 1.3), ((x0 + x1) / 2, y1 - 1.9), (x0 - 0.4, y1 - 1.2)], "#f3f6fd", 1.6, None, ice, 0.8)
    # stove pipes
    pipe = paint("#1f5b61", rough=0.4, metal=0.4)
    revolve([(3, 1.8), (13, 1.5)], 29.6, pipe, 6), revolve([(1.4, 2.6), (3, 2.7), (4.2, 1.9)], 29.6, pipe, 6)
    puff([(26.6, 1.8), (28, 0.3), (31, 0.2), (32.8, 1.7), (31, 2.4), (28, 2.4)], "#f5f8ff", 3, None, ice)
    revolve([(6.6, 1.3), (12.4, 1.2)], 21.6, pipe, 6), revolve([(9, 1.0), (12.4, 1.0)], 38, pipe, 6)

    def roof(c):
        c.dh += 1.3 * (cloud(c.X / 9, c.Y / 3, 6) - 0.5)
        c.noise(14, "#bccbee", 0.7, 2, 0.4, 0.8, (1.6, 0.6))
        c.noise(9, "#e2cdef", 0.5, 8, 0.45, 0.8, (1.6, 0.6))
        c.paint(step(c.X, 84, 126), "#a0c6ea", 0.65)
        c.paint(step(c.Y - np.interp(c.X, [0, 45, 56, 128], [14, 13, 13.4, 7]), -0.4, 2.2), "#8fa9da", 0.6)

    puff([(0.6, 14.6), (3, 12.6), (14, 11.4), (22, 9.2), (34, 5.8), (52, 4), (70, 2.2), (95, 1.5), (116, 2.6), (127.4, 5.6), (127, 8.8), (112, 10.8), (90, 13.4), (72, 16),
          (62, 15.6), (54, 14.8), (47, 13.2), (43, 16.8), (36, 17.6), (24, 17), (12, 17.8), (3, 17)], "#eceffb", -1, roof, ice, 0.8, cap=6)
    for x, y, ln in ((8, 17, 2.6), (13, 17.4, 3.8), (18, 17, 2.2), (28, 17, 3.2), (44, 16, 3), (76, 15.4, 3), (81, 14.8, 4), (97, 12.6, 3), (103, 12, 2.4), (111, 10.8, 3.4)):
        worm([(x, y - 0.8, -2, 0.55), (x, y + ln * 0.5, -2, 0.34), (x, y + ln, -2, 0.06)], "#d3e8f8", skin(0.12, 0.9), 10, 12)
    return finish(128, 40, 6)


ICE = [(0.6, 12), (3, 8), (9, 4.4), (20, 3), (33, 1.8), (50, 2.6), (70, 2.2), (85, 3.2), (97, 5), (102, 7), (104.4, 10), (102, 15), (98.6, 21), (98.4, 28), (93, 34), (88.4, 40), (85, 50),
       (82, 56), (74, 63), (68.6, 67.6), (63, 70.4), (57, 69), (50, 71), (44, 68), (36, 62), (29, 57), (22, 50), (14, 41), (8.4, 34), (6, 28), (7, 22), (3.4, 16)]


def iceberg_model():
    day(2.2, 0.65)

    def art(c):
        # cliffs: sheets of broken ice, tall facets split again into small ones, without outlines
        cliff = step(c.Y - np.interp(c.X, [0, 20, 55, 85, 105], [15, 17.6, 19.4, 17, 13]), -1.2, 1.4)
        rng = np.random.default_rng(12)
        lean = c.X + 0.32 * (c.Y - 40) * np.where(c.X < 56, -1, 1) * step(np.abs(c.X - 56), 0, 40)
        tones = []
        for n, tall, tilt in ((26, 0.42, 0.42), (150, 0.5, 0.3)):
            px, py = rng.uniform(-6, 112, n), rng.uniform(10, 78, n)
            gx, gy, off, t = rng.normal(0, tilt, n), rng.normal(0, tilt * 0.4, n), rng.normal(0, 7 / math.sqrt(n), n), rng.random(n)
            wx = lean + 3 * (cloud(c.X / 4, c.Y / 6, n) - 0.5)
            wy = c.Y + 5 * (cloud(c.X / 3, c.Y / 5, n + 1) - 0.5)
            best, who = np.full(c.X.shape, 1e9), np.zeros(c.X.shape, int)
            for i in range(n):
                q = np.hypot(wx - px[i], (wy - py[i]) * tall)
                who = np.where(q < best, i, who)
                best = np.minimum(best, q)
            lift = np.clip((wx - px[who]) * gx[who] + (wy - py[who]) * gy[who] + off[who], -2.6, 2.6)
            c.dh += cliff * lift
            tones.append(t[who])
        tone = 0.55 * tones[0] + 0.45 * tones[1]
        c.paint(cliff, "#aadfdc")
        c.paint(cliff * (1 - step(tone, 0.22, 0.5)), "#5fa9ab", 0.8)
        c.paint(cliff * step(tone, 0.55, 0.8), "#effcf9", 0.9)
        c.paint(cliff * step(cloud(lean / 2.2, c.Y / 16, 9), 0.6, 0.8), "#2f7078", 0.55)
        c.paint(cliff * np.exp(-(((c.X - 54 - 0.05 * c.Y) / 3.2) ** 2)) * step(c.Y, 20, 30) * (1 - step(c.Y, 44, 62)), "#2f6d74", 0.55)
        c.paint(cliff * np.exp(-(((c.X - 73 + 0.2 * (c.Y - 40)) / 9) ** 2)), "#e6faf6", 0.5)
        c.paint(cliff * step(c.Y, 44, 76), "#6fb0be", 0.3)
        c.paint((1 - cliff) * (1 - step(c.Y, 3, 10)), "#b9b4d8", 0.8)
        c.paint((1 - cliff) * step(cloud(c.X / 11, c.Y / 1.8, 14), 0.5, 0.75), "#aeb4dc", 0.6)
        c.dh += (1 - cliff) * 1.0 * (cloud(c.X / 10, c.Y / 2.4, 4) - 0.5)
        lip = [(0, 14.6), (20, 17), (40, 18.4), (56, 19), (72, 18), (88, 16), (104, 12)]
        c.carve(lip, 1.5, -1.8)
        c.stroke(lip, 1.6, "#ffffff", 0.9)

    puff(ICE, "#fbfcff", 0, art, skin(0.22, 0.6, bump=0.12, grain=1.4, shine=0.12), 0.75, cap=15, res=6)


def iceberg():
    iceberg_model()
    return finish(105, 73, 8)


def iceberg_under():
    """The part under water, laid pale and see-through over the sea."""
    iceberg_model()
    img = finish(105, 73, 8)
    h, w = img.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w] / 8
    line = np.interp(xx, [0, 2, 10, 22, 40, 50, 56, 72, 82, 92, 99, 105], [14, 14.6, 17, 18, 19, 20.4, 21, 20.4, 19.4, 17.2, 13.6, 13])
    img[..., :3] = img[..., :3] * 0.55 + np.array([0.98, 0.93, 0.99]) * 0.45
    img[..., 3] *= step(yy - line, -0.5, 0.9) * 155 / 255
    return img


def snowball():
    day(2.1, 0.65)

    def art(c):
        c.dh += 2.0 * (cloud(c.X / 7, c.Y / 5, 2) - 0.5) + 0.9 * (cloud(c.X / 2.6, c.Y / 2, 5) - 0.5)
        c.noise(12, "#bcd4f4", 0.7, 4)
        c.noise(7, "#e4d2f2", 0.6, 7)
        c.paint(step(c.Y + 0.35 * c.X, 44, 78), "#7f9bbd", 0.55)
        c.blob(21, 53, 7, 5, "#6d83a4", 0.6, lift=-1.6)

    a = np.linspace(0, 2 * math.pi, 40, endpoint=False)
    puff([(32 + 31.4 * math.cos(t), 32 + 31.4 * math.sin(t)) for t in a], "#eef1fc", 0, art, snow(1.0, 0.3), 1.3)
    return finish(64, 64, 8)


# ---------------------------------------------------------------- fuel rods and steam valve

def fuel_rod():
    day()
    steel = paint("#77738f", rough=0.32, metal=0.55, dirt=0.3, grain=5)
    light_ = paint("#a7a3bd", rough=0.3, metal=0.5)
    dark = paint("#2b2938", rough=0.5, metal=0.4)
    tube([(8.6, 1.6, 0), (24.6, 1.6, 0)], 1.4, light_)
    for a, b in ((9.4, 13), (23.8, 20)):
        tube([(a, 2, 0), (b, 12, 0)], 1.0, steel)
    revolve([(11.4, 5.4), (12.4, 6.4), (15, 7), (16, 8.4), (26, 8.6), (28, 11)], 16, steel)
    for y in (18, 24.6):
        ring(16, y, 0, 8.4, 0.35, light_, "z")
    plate([(0.4, 29), (3, 26), (29, 26), (31.6, 29), (31.6, 46), (29, 48.6), (3, 48.6), (0.4, 46)], -8, 10, steel, 1.4)
    rect(1, 27.4, 31, 29, -8.4, -7, dark, 0.2), rect(1, 46, 31, 47.4, -8.4, -7, dark, 0.2)
    for x in (3, 29):
        for y in (31.4, 43.6):
            ball(x, y, -8.2, 0.75, light_)
    disc(16, 37.8, -8.6, 8.3, paint("#15140c", rough=0.5)), disc(16, 37.8, -9, 7.7, paint("#f2e414", rough=0.35, coat=0.5))
    trefoil(16, 37.9, 6.7, -10.2, paint("#0c0c0a", rough=0.5))
    for x, d in ((16, 6), (6.4, -2), (25.4, -2)):
        revolve([(47, 2.4), (123.6, 2.4), (125, 1.7), (125.6, 0.6)], x, steel, d)
        for y in (54, 72, 90, 108, 121):
            ring(x, y, d, 2.4, 0.28, light_, "z")
        tube([(x + 0.2, 50, d - 2.35), (x + 0.2, 122, d - 2.35)], 0.14, light_)
    return finish(32, 128, 8)


def rod_glow():
    """Cherenkov-like glow round the rods: no model, just light."""
    k = 8
    yy, xx = np.mgrid[0 : 90 * k, 0 : 32 * k] / k
    a = np.zeros(yy.shape)
    core = np.zeros(yy.shape)
    for x, y1 in ((7.2, 83.4), (15.9, 85.4), (24.8, 83.4)):
        dx, dy = np.abs(xx - x), np.maximum(np.maximum(8.4 - yy, yy - y1), 0)
        q = np.hypot(np.maximum(dx - 2.6, 0), dy)
        a = 1 - (1 - a) * (1 - np.exp(-((q / 3.1) ** 1.5)))
        core = np.maximum(core, np.exp(-((dx / 1.7) ** 2)) * np.exp(-((dy / 1.4) ** 2)))
    edge = np.clip(np.minimum(np.minimum(yy, 90 - yy), np.minimum(xx, 32 - xx) + 1.6) / 2.2, 0, 1)
    rgb = np.array([210, 255, 0]) / 255 + core[..., None] * 0.6 * (np.array([248, 255, 170]) - np.array([210, 255, 0])) / 255
    return np.concatenate([rgb, (a * edge)[..., None]], -1).astype(np.float32)


def casks(back):
    """The open steel casks that hold the rods, in two halves: the rods go down between them."""
    day()
    steel = paint("#736e90", rough=0.26, metal=0.6)
    rim = paint("#a9a5c2", rough=0.25, metal=0.6)
    dark = paint("#07070b", rough=0.9)
    spots = ((25.6, 6.0, 0), (76, 6.0, 0), (51.6, 3.0, 24))
    if back:
        for x, y, d in spots:
            rx = 12.6 if d == 0 else 14
            a = np.linspace(0, 2 * math.pi, 48, endpoint=False)
            plate([(x + rx * math.cos(t), y + 2.9 * math.sin(t)) for t in a], d, d + 1, dark)
            tube([(x + rx * math.cos(t), y - 2.9 * math.sin(t), d - 0.5) for t in np.linspace(0, math.pi, 40)], 0.62, rim)
            tube([(x + (rx - 1.6) * math.cos(t), y + 0.8 - 2.3 * math.sin(t), d - 0.4) for t in np.linspace(0, math.pi, 40)], 0.3, steel)
        return finish(102, 31, 8)
    for x, y, d in sorted(spots, key=lambda s: -s[2]):
        w = 1.0 if d == 0 else 0.92
        top = y + 1.4
        prof = [(top, 13.4), (top + 2.2, 13.6), (top + 2.8, 14.6), (top + 5, 14.8), (top + 5.6, 16.4), (top + 8.4, 17.2), (top + 9, 20.6), (top + 12, 23.4), (top + 17, 24.9), (top + 20, 24.9), (top + 22.4, 23.4)]
        # only the front half: the rim dips towards the viewer
        p = np.array(prof)
        a = np.linspace(math.pi, 2 * math.pi, 120)
        X = x + p[:, 1:] * w * np.cos(a)
        D = p[:, 1:] * w * np.sin(a)
        Y = p[:, :1] - D * 0.10 * np.clip((top + 22.4 - p[:, :1]) / 14, 0.0, 1)
        ob = surface(np.stack([X, Y, D + d], -1), np.array([1.0, 1, 1]), steel, wrap=False)
        ob.data.set_sharp_from_angle(angle=math.radians(28))
        for i, r in ((0, 0.7), (3, 0.45), (5, 0.45)):
            tube([(X[i, k], Y[i, k], D[i, k] + d - 0.2) for k in range(0, 120, 3)], r, rim)
        if d == 0:
            for t in (3.55, 3.95, 4.35, 5.05, 5.45, 5.85):
                r, yy = 17.3 * w, top + 7
                ball(x + r * math.cos(t), yy - r * math.sin(t) * 0.05, d + r * math.sin(t) - 0.2, 0.8, rim)
    return finish(102, 31, 8)


def steam_valve():
    day()
    con = skin(0.42, 0.15, bump=0.1, grain=1.4)

    def bronze(tone="#5f766c", moss="#8a8450", seed=1):
        def art(x, y, front):
            c = flat(tone, x.shape)
            c = mix(c, moss, 0.6 * step(cloud(x / 7, y / 9, seed), 0.5, 0.8))
            c = mix(c, "#2c3a36", 0.55 * step(cloud(x / 3, y / 8, seed + 3), 0.55, 0.85))
            return c
        return art

    metal = paint("#66796f", rough=0.42, metal=0.25, dirt=0.6, grain=6)
    dark = paint("#323e39", rough=0.6, metal=0.2, dirt=0.4)
    bolt = paint("#8d9c8c", rough=0.35, metal=0.5)
    # main pipe with its flanges
    loft([(24, 22.6, 43, 10.2), (104, 22.6, 43, 10.2)], metal)
    for x in (36, 91.6):
        loft([(x - 3, 19, 46.6, 14), (x + 3, 19, 46.6, 14)], metal, smooth=False)
        loft([(x - 0.35, 18.6, 47, 14.4), (x + 0.35, 18.6, 47, 14.4)], dark, smooth=False)
        for t in np.linspace(-1.3, 1.3, 6):
            for s in (-1, 1):
                ball(x + s * 3.2, 32.8 + 12 * math.sin(t), -12 * math.cos(t), 1.15, bolt)
        for y in (17.4, 47.4):
            ball(x, y, 0, 2.4, metal, (1.1, 1, 0.9))
    # valve body
    turned([(33, 12.2), (35, 14.6), (38, 15), (49, 15.4), (51, 16.2), (55, 15.8), (59, 12.6), (61.4, 7), (62, 0.2)], 63.6, bronze(seed=4), con, -2)
    turned([(9, 6), (11, 9), (14, 11.4), (18, 12.4), (26, 12.2), (29, 10), (31, 10.4), (34, 12.6)], 63.6, bronze("#6a8075", seed=8), con, -2)
    turned([(3.6, 8), (4, 11), (7.4, 11.2), (8, 8.6), (10, 7.4)], 63.6, bronze(seed=2), con, -2, smooth=False)
    for y, r in ((50, 16), (30.6, 11.6), (34, 13)):
        ring(63.6, y, -2, r, 0.6, dark, "z")
    rect(56.8, 35.6, 71, 47.6, -18, -12, dark, 0.8), rect(58.4, 37, 69.4, 46.2, -18.6, -16, metal, 0.6)
    decal(text("STEAM", 63.9, 41.6, -18.8, 2.4, bolt, width=9))
    for x in (59.4, 68.4):
        for y in (37.9, 45.3):
            ball(x, y, -18.6, 0.55, bolt)
    rect(58, 14.6, 69.4, 24.6, -15.4, -10, dark, 0.8), rect(60, 16.2, 67.4, 23, -16, -13, metal, 0.6)
    for x in (62, 63.7, 65.4):
        rect(x - 0.35, 17, x + 0.35, 22.2, -16.2, -15.8, dark)
    # elbows, stubs and handwheels, mirrored
    elbow = lambda t, r, f: mix(flat("#8b8455", t.shape), "#5d6f65", step(np.abs(t - 0.45), 0.12, 0.3) * 0.9)  # noqa: E731
    for s in (1, -1):
        X = lambda x: x if s == 1 else 127.6 - x  # noqa: B023,E731
        worm([(X(32), 33, 0, 10), (X(25), 33.6, 0, 10), (X(19.4), 38, 0, 9.8), (X(16.4), 45, 0, 9.8), (X(15.6), 54, 0, 9.8)], elbow, con, 80, 60, caps=False)
        for p, tilt in (((25.6, 33.8), 16), ((18.6, 40), 58)):
            q = ring(X(p[0]), p[1], 0, 10, 0.5, dark, "x")
            q.rotation_euler = (0, math.radians(tilt if s == -1 else -tilt), 0)
        revolve([(50, 13), (50.6, 14.8), (53.6, 15), (54.4, 12.6), (58, 11.6), (59, 10)], X(15.4), metal)
        ring(X(15.4), 52, 0, 15, 0.35, dark, "z")
        revolve([(58, 9.4), (71, 9.4)], X(15.4), metal)
        for t in np.linspace(math.pi * 1.08, math.pi * 1.92, 6):
            ball(X(15.4) + 13.2 * math.cos(t), 50.2, 13.2 * math.sin(t), 1.2, bolt)
        tube([(X(18), 28, -2), (X(9), 17, -4)], 1.1, bolt)
        tube([(X(18.4), 28.6, -2), (X(15.4), 25, -3)], 2.0, metal)
        for a, b in (((1.4, 23), (14.6, 11.6)), ((2.8, 13), (12.4, 22.4))):
            tube([(X(a[0]), a[1], -5), (X(b[0]), b[1], -5)], 0.95, bolt)
            for q in (a, b):
                ball(X(q[0]), q[1], -5, 1.4, bolt)
        ball(X(8), 17.4, -5, 1.9, bolt)
    return finish(128, 70, 6)


# ---------------------------------------------------------------- missile and padlock

def missile():
    """Drawn with the mask ink: 3:216 cuts it out, so the picture itself is opaque."""
    day(3.0, 0.8)
    revolve_x = lambda keys, m: loft([(x, 2.5 - r, 2.5 + r, r) for x, r in keys], m, n=48)  # noqa: E731
    revolve_x([(8.6, 1.3), (9.4, 1.55), (22, 1.55), (23, 1.5)], paint("#a5a8ad", rough=0.3, metal=0.4))
    revolve_x([(23, 1.52), (25, 1.3), (27, 0.7), (27.8, 0.1)], paint("#d01010", rough=0.25, coat=0.8))
    revolve_x([(7.6, 1.0), (8.8, 1.25)], paint("#17181a", rough=0.5))
    red = paint("#d01010", rough=0.3, coat=0.5)
    for s in (-1, 1):
        plate([(8.4, 2.5 + s * 1.2), (12.4, 2.5 + s * 1.2), (10, 2.5 + s * 2.4), (8, 2.5 + s * 2.4)], -0.2, 0.2, red)
    for x in (11.4, 21.6):
        loft([(x, 0.9, 4.1, 1.6), (x + 0.5, 0.9, 4.1, 1.6)], red, smooth=False)
    img = finish(28, 5, 16)
    h, w = img.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w] / 16
    t = np.clip((8.4 - xx) / 8.2, 0, 1)
    q = np.abs(yy - 2.5) / np.maximum(1.75 * np.sqrt(np.clip(1.02 - t, 0, 1)) * (0.75 + 0.6 * np.sin(np.pi * np.clip(t * 1.3, 0, 1))), 0.05)
    heat = np.clip(1.15 - q * 0.75 - t * 0.75 + 0.25 * (cloud(xx * 1.4, yy * 1.6, 3) - 0.5), 0, 1)
    ramp = np.array([(0.75, 0.05, 0), (1, 0.2, 0), (1, 0.55, 0), (1, 0.88, 0.2), (1, 1, 0.86)])
    rgb = np.stack([np.interp(heat, np.linspace(0, 0.9, 5), ramp[:, k]) for k in range(3)], -1)
    fire = np.concatenate([rgb, ((xx < 8.6) * step(1.12 - q, 0, 0.5) * step(xx, 0.1, 2.4))[..., None]], -1).astype(np.float32)
    return over(img, fire)


def missile_picture():
    img = missile()
    # colours run on under the soft edge, so that no backdrop shows there
    a = img[..., 3:]
    far = blur(np.concatenate([img[..., :3] * a, a], -1), 7)
    rim = np.divide(far[..., :3], far[..., 3:], out=np.full_like(far[..., :3], 0.4), where=far[..., 3:] > 0.02)
    return np.concatenate([img[..., :3] * a + rim * (1 - a), np.ones_like(a)], -1)


def missile_mask():
    a = missile()[..., 3:]
    return np.concatenate([np.repeat(1 - a, 3, -1), np.ones_like(a)], -1)


def padlock():
    day(3.0, 0.7, (-0.5, -0.7, 0.7))
    red, plate_ = skin(0.28, 0.6), skin(0.3, 0.5)
    shade = lambda c: (c.rim(1.5, "#7a0606", 0.7), c.noise(9, "#ff3a28", 0.35, 3))  # noqa: E731
    puff([(2.4, 15.4), (13.6, 3.6), (25, 14), (36.4, 3.6), (47.6, 15.4), (38, 25.4), (45.4, 35), (47, 38.4), (36.6, 47.4), (33, 43.6), (25, 34), (17, 43.6), (13.4, 47.4), (3, 38.4),
          (4.6, 35), (12, 25.4)], "#d80d0d", 0, shade, red, 0.7, cap=4.5, smooth=False)
    white = lambda c: (c.rim(1.0, "#6d7f8c", 0.7), c.carve([(17, 31.6), (25, 33.6), (33, 31.6)], 0.8, 0.8))  # noqa: E731
    puff([(0.6, 23.6), (4, 22.2), (8, 24.2), (15.6, 28.6), (25, 30.6), (34.4, 28.6), (42, 24.2), (46, 22.2), (49.4, 23.6), (49, 28.6), (43, 30.6), (35.4, 32.6), (33.6, 36), (32.6, 43),
          (29.6, 46.4), (25, 47.2), (20.4, 46.4), (17.4, 43), (16.4, 36), (14.6, 32.6), (7, 30.6), (1, 28.6)], "#eef3f6", -4.4, white, plate_, 0.9, cap=3)
    for x in (3.4, 46.6):
        ball(x, 26, -6.4, 0.8, paint("#8a99a5", rough=0.3, metal=0.6))
    ink = paint("#07080c", rough=0.6)
    disc(25, 38, -8.2, 2.1, ink), plate([(24.2, 38), (25.8, 38), (26.8, 44.4), (23.2, 44.4)], -8.5, -8.2, ink)
    return finish(50, 50, 8)


# ---------------------------------------------------------------- things left on the beach

def frame_of(axis):
    """Two unit vectors square to a tilted axis (x, y, d): along the picture, and towards the viewer."""
    t = unit(np.array(axis, float))
    u = unit(np.array([-t[1], t[0], 0.0]))
    w = np.cross(t, u)
    return t, u, w if w[2] < 0 else -w


def canopy(centre, axis, radius, height, art, mat, outline=None, dome=True, rows=40, cols=320):
    """A parasol top: rim round centre, apex height along the axis. art(k, a) is its colour from
    the apex (k = 0) to the rim (k = 1) at angle a."""
    t, u, w = frame_of(axis)
    k, a = np.meshgrid(np.linspace(0.001, 1, rows), np.linspace(0, 2 * math.pi, cols, endpoint=False), indexing="ij")
    r = radius * k * (1 if outline is None else outline(k, a))
    up = height * (np.sqrt(np.clip(1 - 0.92 * k**2, 0, 1)) - 0.283) / 0.717 if dome else height * (1 - k)
    P = np.array(centre, float) + t * up[..., None] + u * (r * np.cos(a))[..., None] + w * (r * np.sin(a))[..., None]
    surface(P, art(k, a), mat)
    return P


def thatch_parasol():
    day(3.2, 0.8, (0.45, -0.85, 0.4))
    axis = (0.236, -0.97, -0.3)
    t, u, w = frame_of(axis)
    wood, straw = paint("#8a6a3c", rough=0.7, dirt=0.4), skin(0.8, 0.05)
    c = np.array([32.4, 25.6, 0])
    corner = lambda a: (np.abs(np.cos(a)) ** 1.3 + np.abs(np.sin(a)) ** 1.3) ** (-1 / 1.3)  # noqa: E731
    canopy(c + t * 1.2, axis, 29, 16.6, lambda k, a: flat("#5a4320", k.shape), straw, lambda k, a: corner(a), dome=False)
    # bundles of palm straw in three tiers, each strand a thin folded blade
    rng = np.random.default_rng(5)
    verts, faces, cols = [], [], []
    tones = [np.array(srgb(q)) for q in ("#f2d99a", "#d8b66c", "#b8924c", "#8f6c34", "#e6c988", "#6e5228")]
    for k0, k1, n, lift in ((0.62, 1.09, 420, 0.5), (0.3, 0.78, 330, 1.2), (0.0, 0.46, 220, 1.9)):
        for a in np.sort(rng.uniform(0, 2 * math.pi, n)):
            a1, end = a + rng.normal(0, 0.05), k1 * rng.uniform(0.92, 1.04)
            tone = tones[rng.integers(len(tones))] * rng.uniform(0.85, 1.12)
            base, wide = len(verts), rng.uniform(0.3, 0.62)
            for q in np.linspace(0, 1, 6):
                k, b = k0 + (end - k0) * q, a + (a1 - a) * q
                r = 31 * k * corner(b)
                side = -u * math.sin(b) + w * math.cos(b)
                out = u * math.cos(b) + w * math.sin(b)
                mid = c + t * (18 * (1 - k) + lift + rng.uniform(0, 0.12) - max(k - 0.97, 0) * 26) + out * r
                for e, h in ((-1, 0), (0, 0.3), (1, 0)):
                    verts.append(mid + side * e * wide * (1.05 - 0.6 * q) + t * h)
                    cols.append(tone * (0.72 + 0.36 * q))
            for i in range(5):
                for m in range(2):
                    v = base + i * 3 + m
                    faces.append((v, v + 1, v + 4, v + 3))
    mesh(np.array(verts), np.array(faces), np.array(cols), straw)
    ball(37.4, 8.4, -7, 1.3, wood)
    tube([(37, 10, -6), (25.6, 56.6, 8)], 1.7, wood)
    # round table on the pole
    q = np.array([27.6, 45.4, 4.6])
    a = np.linspace(0, 2 * math.pi, 160, endpoint=False)
    rim = u * np.cos(a)[:, None] + w * np.sin(a)[:, None]

    def boards(P):
        x = (P - q) @ u
        g = flat("#d6b872", x.shape)
        g = mix(g, "#b08c48", 0.55 * step(cloud(x / 1.2, ((P - q) @ w) / 14, 4), 0.45, 0.8))
        return mix(g, "#5b431d", 0.8 * np.exp(-((((x + 40) % 4.6) - 2.3) / 0.16) ** 2))

    top = np.stack([q + t * 0.8 + rim * r for r in np.linspace(0.01, 18.6, 40)])
    edge = np.stack([q + t * h + rim * r for h, r in ((0.8, 18.6), (0.5, 19), (-0.7, 19), (-1, 18.6), (-1, 0.01))])
    surface(top, boards(top), straw), surface(edge, flat("#e2c78a", edge.shape[:2]), straw)
    return finish(64, 64, 8)


def beach_umbrella():
    day(3.0, 1.0, (0.15, -0.95, 0.25))
    axis = (0.537, -0.675, 0.5)
    t, u, w = frame_of(axis)
    c = np.array([38.4, 23.4, 0])
    turn, wedge = 0.14, 2 * math.pi / 8
    scallop = lambda k, a: 1 - 0.055 * k**3 * np.sin(((a - turn) % wedge) / wedge * math.pi)  # noqa: E731

    def cloth(k, a):
        g = ((a - turn) % (2 * wedge) < wedge)[..., None]
        col = np.where(g, np.array(srgb("#f0c408")), np.array(srgb("#0f63dc")))
        seam = np.abs(((a - turn) / wedge + 0.5) % 1 - 0.5) * k * wedge * 30
        return mix(col, "#20304c", 0.5 * np.exp(-((seam / 0.3) ** 2)))

    fabric = skin(0.6, 0.1)
    canopy(c, axis, 31, 11, cloth, fabric, scallop)
    metal, wood = paint("#e4e8ea", rough=0.25, metal=0.6), paint("#8d6c4c", rough=0.6, dirt=0.3)
    hub = c + t * 10.6
    slide = c - t * 1.5
    for i in range(8):
        a = turn + i * wedge
        out = u * math.cos(a) + w * math.sin(a)
        rib = [c + t * (11 * (math.sqrt(1 - 0.92 * k * k) - 0.283) / 0.717 - 0.45) + out * 31 * k for k in np.linspace(0.02, 0.99, 12)]
        tube([tuple(q) for q in rib], 0.26, metal)
        tube([tuple(slide), tuple(rib[5])], 0.3, metal)
        ball(*rib[-1], 0.5, metal)
    foot = np.array([7.4, 61.6, 0]) + np.array([0, 0, -26.0])
    joint = hub + (foot - hub) * 0.56
    tube([tuple(hub + t * 1.6), tuple(joint)], 0.75, metal), tube([tuple(joint), tuple(foot)], 0.95, wood)
    ball(*slide, 1.4, metal), ball(*joint, 1.1, metal)
    return finish(64, 64, 8)


def beach_ball():
    day(2.6, 0.7, (-0.4, -0.7, 0.75))
    n, m = 90, 180
    a, b = np.meshgrid(np.linspace(0.001, math.pi - 0.001, n), np.linspace(0, 2 * math.pi, m, endpoint=False), indexing="ij")
    P = np.stack([np.sin(a) * np.cos(b), np.cos(a), np.sin(a) * np.sin(b)], -1)
    axis = unit(np.array([-0.3, 0.1, -0.95]))
    t, u, w = frame_of(axis)
    x, y = P @ u, P @ w
    # panels meet at a white cap that looks at the viewer
    side = np.sign(u[0])
    ang = np.degrees(np.arctan2(-y * np.sign(w[1]), x * side)) % 360
    names = ("#d4121a", "#f6f4f0", "#f6f4f0", "#1c9a34", "#f0bc1c", "#1d3f9c")
    col = np.array([srgb(q) for q in names])[((ang - 22) // 60).astype(int) % 6]
    seam = np.abs(((ang - 22) / 60 + 0.5) % 1 - 0.5) * 60 * np.hypot(x, y) / 57
    col = mix(col, "#3a3a40", 0.35 * np.exp(-((seam / 0.018) ** 2)))
    col = mix(col, "#fbfaf6", 1 - step(np.hypot(x, y), 0.17, 0.2))
    surface(np.array([8, 8, 0]) + P * 7.85, col, skin(0.18, 0.8))
    return finish(16, 16, 16)


STRUCTURES = {
    "rescueblade": {
        107: oil_rig, 141: transformer, 144: fuel_rod, 145: rod_glow, 148: cooling_tower, 153: reactor, 154: lambda: casks(True), 155: lambda: casks(False), 156: waste_building,
        161: steam_valve, 163: padlock, 173: snow_drift, 174: snow_mast, 187: snowball, 188: snow_hut, 199: iceberg, 200: iceberg_under, 215: missile_picture, 216: missile_mask,
    },
    "bermuda": {340: thatch_parasol, 341: beach_umbrella, 342: beach_ball},
}

if __name__ == "__main__":
    rv.VEHICLES = STRUCTURES
    rv.main()
