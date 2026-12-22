"""Renders the HD frames of the creatures of both games, for the "Graphics: HD" set: shark, blue
marlin (jumping and swimming), whale, seagull and feathers, Bodzilla (body, arms, tail, three
heads), giant squid with its pupil and its tentacle.

Shapes are measured on the original bitmaps and modelled in original pixels (vehicle_kit.py,
creature_kit.py), so size, registration point and collisions stay those of the original and
Bodzilla's parts keep fitting together. Frames carry their own transparency (hd.json
"alpha": true).

Run it after scripts/upscale_hd_assets.py, which would overwrite these files.

Needs: pip install bpy pillow numpy
Run from the repository root:
  python scripts/render_creatures.py [--only NUMBER ...] [--game NAME] [--samples N] [--preview FILE]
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


def sunny(energy=2.7, strength=0.62, sky="#eaf2ff", horizon="#c4cfd8", ground="#6d777e"):
    light(sun=(-0.5, -0.62, 0.8), energy=energy, sky=sky, horizon=horizon, ground=ground, strength=strength)


def jungle():
    """Warmer light, so that Bodzilla stays grass green instead of turning emerald."""
    sunny(3.3, 0.8, "#fffbe6", "#dfe0b8", "#7a7f52")


def table(rows, f):
    """Rows of a table keyed by frame, interpolated smoothly at frame f."""
    return curve_at(rows, np.array([float(f)]))[0]


def lobe(root, tip, chord, along, bow, color, mat, thick=1.0):
    """One half of a tail fin, swept back to its tip. along: direction of the body at the tail."""
    root, tip, along = (np.array(v, float) for v in (root, tip, along))
    mid = root + (tip - root) * 0.5 - along * bow
    notch = root + along * chord
    return blade(
        [root - along * chord * 0.35, mid - along * chord * 0.1, tip],
        [notch, mid + along * chord * 0.62, tip], thick, color, mat)


# ---------------------------------------------------------------- shark

SHARK_Y = [0, 10, 20, 30, 40, 50, 60, 70, 80]
SHARK_X = [  # frame, then x of the axis at the rows above
    (0, 24.5, 25, 25.2, 25.3, 20.8, 17.3, 17.3, 21.0, 29.5),
    (2, 24.5, 25, 25.5, 25.5, 24.0, 21.0, 20.3, 21.8, 25.0),
    (4, 24.0, 25, 25.5, 26.0, 25.6, 25.2, 25.0, 25.2, 25.4),
    (7, 20.6, 23.5, 24.5, 26.0, 27.6, 28.6, 29.3, 29.4, 28.6),
    (9, 19.2, 23.0, 24.0, 25.8, 27.4, 29.0, 30.8, 32.0, 31.0),
]
SHARK_TAIL = [  # frame, end of body y, left tip x y, right tip x y, chord, swing in depth
    (0, 78, 35.0, 82, 40.5, 84.5, 1.0, 0), (1, 80, 26.0, 85, 39.5, 90.5, 2.2, 0), (2, 81, 22.0, 88.5, 36.5, 94.8, 3.6, 0),
    (3, 83, 18.0, 92, 33.0, 95.5, 5.0, 0), (4, 85, 14.5, 95, 31.0, 97, 5.5, 0), (5, 86, 11.0, 96.5, 30.0, 97, 6.0, 1),
    (6, 86, 9.0, 96.5, 30.5, 97, 6.0, 2), (7, 84, 8.0, 95, 31.5, 95.5, 5.0, 4), (8, 82, 8.0, 91, 33.5, 90.5, 3.4, 7),
    (9, 80, 8.5, 86.5, 37.0, 83, 2.0, 10),
]
SHARK_FIN = [  # frame, far fin tip x y, near fin tip x y, dorsal tip x y
    (0, 35.2, 48, 11.0, 47.0, 14, 50), (2, 38.7, 46.5, 21.5, 53, 13.0, 52), (4, 42.7, 45.5, 27.5, 50, 13.8, 54.5),
    (6, 43.8, 42.0, 32.5, 45, 15.6, 55), (9, 42.8, 40.5, 39.0, 43.5, 16.0, 55.5),
]
SHARK_GIRTH = [
    (0, 0.4, 0.4, 0.4), (3, 2.4, 2.2, 2.2), (6, 4.6, 4.2, 3.9), (10, 6.9, 6.7, 6.0), (15, 7.9, 8.0, 7.4), (22, 8.5, 8.8, 8.2),
    (32, 8.3, 8.8, 8.0), (42, 7.4, 7.8, 7.0), (52, 6.2, 6.6, 5.6), (62, 4.8, 5.2, 4.2), (70, 3.4, 3.8, 3.0),
    (76, 2.2, 2.6, 2.2), (79, 1.4, 1.9, 1.7), (80, 0.2, 0.3, 0.3),
]


def shark(f):
    sunny()
    turn = math.radians(-2 + 78 * step(np.float64(f), -1.5, 10.5))
    xs = table(SHARK_X, f)
    end, lx, ly, rx, ry, chord, swing = table(SHARK_TAIL, f)
    rows = [(y, x, y * end / 80, -swing * max(0, (y - 45) / 35) ** 2) for y, x in zip(SHARK_Y, xs)]
    sp = Spine(rows, (-math.sin(turn), 0, math.cos(turn)))
    hide = skin(0.36, 0.3, bump=0.05, grain=0.7)

    def coat(s, side, up):
        c = np.broadcast_to(np.array(srgb("#55605f")), s.shape + (3,)).copy()
        wave = 0.10 * np.sin(s * 0.55) + 0.06 * np.sin(s * 1.3 + 1)
        c = mix(c, "#39434d", step(up, 0.35, 0.95))
        c = mix(c, "#868f8e", 0.8 * (1 - step(up, -0.5, 0.0)))
        c = mix(c, "#d2cfba", 1 - step(up + wave * 0.4, -0.62, -0.4))
        # gills on the flank
        for k in range(4):
            m = np.exp(-(((s - 23.5 - 2.1 * k - 1.2 * np.abs(up)) / 0.42) ** 2)) * step(np.abs(side), 0.72, 0.9) * (1 - step(np.abs(up), 0.45, 0.62))
            c = mix(c, "#2a3138", 0.85 * m)
        return c

    body(sp, SHARK_GIRTH, coat, hide)
    # open mouth on the belly side: gums, dark throat and two rows of teeth
    gum, dark, tooth = skin(0.3, 0.6), skin(0.8), skin(0.25, 0.5)

    def belly(s, a, out=0.0):
        g = curve_at(SHARK_GIRTH, np.array([float(s)]))[0]
        return sp.at(s, (g[0] + out) * math.sin(a), -(g[2] + out) * math.cos(a))

    arc = np.linspace(-1.35, 1.35, 25)
    jaw = lambda a, k: 7.4 + 3.2 * k - 0.9 * (a / 1.35) ** 2 * (1 + k)  # noqa: E731
    for k0, k1, col, m, out in ((-0.35, 1.35, "#c9767a", gum, 0.10), (0.05, 0.95, "#3a0d10", dark, 0.22)):
        P = np.array([[belly(jaw(a, k0 + (k1 - k0) * q), a, out + 0.25 * math.sin(math.pi * q)) for q in np.linspace(0, 1, 7)] for a in arc])
        taper = np.clip(1.25 - (arc / 1.35) ** 6, 0.25, 1)[:, None, None]
        mid = P[:, 3:4]
        surface(mid + (P - mid) * taper, np.array(srgb(col)), m, wrap=False)
    for a in np.linspace(-1.12, 1.12, 11):
        for k, way in ((0.02, 1), (0.98, -1)):
            p, q = belly(jaw(a, k), a, 0.35), belly(jaw(a, k) + 1.75 * way, a, 1.15)
            worm([(*p, 0.62), (*((p + q) / 2), 0.42), (*q, 0.06)], "#fffdf2", tooth, steps=8, n=10)
    for w in (1, -1):
        p = sp.at(9.4, w * 5.7, 2.6)
        ball(*p, 1.0, glass("#0b0d10"))
    # fins
    fc = lambda q, c: mix(np.broadcast_to(np.array(srgb("#4b555e")), q.shape + (3,)).copy(), "#2c343c", step(q, 0.4, 1))  # noqa: E731
    pale = lambda q, c: mix(np.broadcast_to(np.array(srgb("#e9ebe4")), q.shape + (3,)).copy(), "#59646c", step(q + 0.3 * c, 0.25, 1.0))  # noqa: E731
    fx, fy, nx, ny, dx, dy = table(SHARK_FIN, f)
    a, b = sp.at(29, 6.8, -2.5), sp.at(36, 6.2, -2.0)
    tip = np.array([fx, fy, a[2] + 1])
    blade([a, (a * 0.45 + tip * 0.55) + [1.2, -1.6, 0], tip], [b, (b * 0.5 + tip * 0.5) + [-0.6, -0.2, 0], tip], 1.3, pale, hide)
    a, b = sp.at(29, -5.0, -6.0), sp.at(36.5, -4.4, -5.8)
    tip = np.array([nx, ny, min(a[2], b[2], -8.0) - 2])
    blade([a, (a * 0.45 + tip * 0.55) + [-1.0, -1.0, -1], tip], [b, (b * 0.5 + tip * 0.5) + [0.4, -0.6, -1], tip], 1.3, fc, hide)
    a, b = sp.at(39, 0, 6.6), sp.at(50, 0, 5.4)
    tip = np.array([dx, dy, a[2]])
    blade([a, (a * 0.45 + tip * 0.55) + [-0.8, -0.6, 0], tip], [b, (b * 0.55 + tip * 0.45) + [0.4, -1.0, 0], tip], 1.4, fc, hide)
    P, T, _, _ = sp.axes(np.array([77.0]))
    along = unit(np.array([T[0][0], max(T[0][1], 0.35), T[0][2] * 0.4]))
    for x, y in ((lx, ly), (rx, ry)):
        lobe(P[0], (x, y, P[0][2] + (2 if x < P[0][0] else -2)), chord * 1.5, along, 1.2, fc, hide, 1.1)
    return finish(48, 96, 8)


# ---------------------------------------------------------------- marlin

MARLIN_Y = [0, 10, 20, 30, 40, 50, 60, 70, 80, 90]
MARLIN_X = [
    (0, 22.3, 22.3, 21.5, 19.6, 17.6, 14.8, 14.0, 16.6, 20.6, 25.5),
    (2, 22.8, 23.0, 22.2, 20.6, 19.8, 18.6, 18.2, 20.0, 22.3, 24.3),
    (4, 21.9, 22.4, 22.2, 22.6, 22.6, 22.4, 22.8, 23.1, 23.3, 23.4),
    (7, 19.6, 20.5, 21.8, 22.8, 24.4, 25.8, 26.8, 27.0, 26.6, 25.8),
    (9, 17.0, 18.8, 20.4, 22.6, 25.4, 28.0, 29.8, 30.4, 30.0, 29.0),
]
MARLIN_TAIL = [  # frame, end of body y, left tip, right tip, chord, swing in depth
    (0, 78, 40.0, 91.0, 46.0, 94.5, 1.0, 0), (1, 84, 22.5, 87.0, 38.0, 95, 1.6, 0), (2, 88, 18.0, 90.8, 36.5, 99.5, 2.8, 0),
    (3, 90, 13.8, 95.0, 33.0, 100, 4.0, 0), (4, 91, 9.6, 99.0, 31.8, 100.5, 5.0, 0), (5, 92, 6.8, 100, 33.0, 101, 5.0, 1),
    (6, 91, 4.0, 100, 36.0, 101, 4.6, 2), (7, 90, 1.5, 98.5, 38.5, 101, 4.2, 4), (8, 87.5, 1.0, 95.6, 42.0, 97, 3.2, 6),
    (9, 84.5, 0.8, 90.6, 45.5, 87.6, 2.0, 9),
]
MARLIN_GIRTH = [
    (0, 0.4, 0.4, 0.4), (6, 0.9, 0.85, 0.85), (12, 1.5, 1.5, 1.5), (17, 2.8, 3.0, 2.9), (23, 4.4, 5.0, 4.8), (30, 5.9, 7.2, 7.2),
    (38, 6.7, 8.5, 9.0), (46, 6.5, 8.4, 8.8), (55, 5.6, 7.2, 7.4), (65, 4.3, 5.6, 5.8), (75, 2.9, 4.0, 4.0), (83, 2.0, 2.8, 2.8),
    (89, 1.6, 2.3, 2.3), (90, 0.2, 0.3, 0.3),
]


def marlin_coat(eye, bars=True):
    def coat(s, side, up):
        c = np.broadcast_to(np.array(srgb("#aebcc0")), s.shape + (3,)).copy()
        c = mix(c, "#d6dad0", 1 - step(up, -0.85, -0.25))
        c = mix(c, "#3f6cab", step(up, -0.05, 0.35))
        c = mix(c, "#0f1a48", step(up, 0.26, 0.62))
        if bars:
            stripe = np.exp(-(((s - eye) % 6.2 - 3.1) / 0.8) ** 2) * step(s, eye + 14, eye + 20) * (1 - step(s, eye + 48, eye + 58))
            c = mix(c, "#7fb2e4", 0.5 * stripe * step(up, -0.35, 0.1) * (1 - step(up, 0.75, 0.95)))
        c = mix(c, "#2a3150", 1 - step(s, eye - 9.5, eye - 5))  # the bill
        # gill cover, behind the eye
        gill = np.exp(-(((s - eye - 8.4 + 2.6 * up**2) / 0.5) ** 2)) * step(np.abs(side), 0.3, 0.6)
        return mix(c, "#3e4a66", 0.8 * gill)

    return coat


def navy(q, c):
    ray = 0.5 + 0.5 * np.cos(c * 34)
    k = np.broadcast_to(np.array(srgb("#121b42")), q.shape + (3,)).copy()
    return mix(mix(k, "#070b22", step(q, 0.3, 1)), "#31509c", 0.35 * ray * (1 - q))


def marlin_jump(f):
    sunny()
    turn = math.radians(6 + 72 * step(np.float64(f), -1.5, 10.5))
    xs = table(MARLIN_X, f)
    end, lx, ly, rx, ry, chord, swing = table(MARLIN_TAIL, f)
    warp = lambda y: y if y < 50 else 50 + (y - 50) * (end - 50) / 40  # noqa: E731
    rows = [(y, x, warp(y), -swing * max(0, (y - 55) / 35) ** 2) for y, x in zip(MARLIN_Y, xs)]
    sp = Spine(rows, (-math.sin(turn), 0, math.cos(turn)))
    hide, fin = skin(0.25, 0.6, shine=0.12), skin(0.4, 0.3)
    body(sp, MARLIN_GIRTH, marlin_coat(20), hide)
    marlin_details(sp, 20, fin)
    P, T, _, _ = sp.axes(np.array([88.5]))
    along = unit(np.array([T[0][0], max(T[0][1], 0.35), T[0][2] * 0.3]))
    for x, y in ((lx, ly), (rx, ry)):
        lobe(P[0], (x, y, P[0][2] + (2 if x < P[0][0] else -2)), chord, along, 2.2, navy, fin, 1.0)
    return finish(48, 100, 8)


def marlin_details(sp, eye, fin, sail=23.5, side=1):
    """Eyes, lower jaw and fins, shared by both views. Positions are along the body from the bill."""
    for w in (1, -1):
        ball(*sp.at(eye, w * 3.0, 0.7), 1.25, skin_flat("#e9e2c0"))
        ball(*sp.at(eye, w * 3.65, 0.7), 0.85, glass("#07090d"))
    a = sp.at(eye - 1, 0, -2.6)
    worm([(*a, 1.5), (*sp.at(eye - 5, 0, -2.4), 0.9), (*sp.at(eye - 8.5, 0, -2.2), 0.25)], "#dfe5e6", fin, steps=16)
    pt = sp.at
    # sail: high in front, then a low ridge down the back
    blade([pt(eye + 9, 0, 6), pt(eye + 13, 0, 14), pt(eye + 18, 0, sail)], [pt(eye + 41, 0, 6.2), pt(eye + 26, 0, 11.5), pt(eye + 18.6, 0, sail - 0.2)], 1.0, navy, fin)
    blade([pt(eye + 34, 0, -6), pt(eye + 35, 0, -11), pt(eye + 35.5, 0, -17.5)], [pt(eye + 42, 0, -6), pt(eye + 38.5, 0, -10), pt(eye + 36, 0, -17.5)], 1.0, navy, fin)
    for v in (1, -1):
        blade([pt(eye + 53, 0, 3.5 * v), pt(eye + 56, 0, 6 * v), pt(eye + 58, 0, 7.4 * v)], [pt(eye + 62, 0, 3 * v), pt(eye + 61.5, 0, 4.6 * v), pt(eye + 58.6, 0, 7.2 * v)], 0.7, navy, fin)
    for w in (1, -1):
        blade([pt(eye + 13, w * 6.0, -3.4), pt(eye + 20, w * 8.2, -3.9), pt(eye + 27, w * 8.4, -3.6)], [pt(eye + 17.5, w * 6.4, -5.6), pt(eye + 21.5, w * 7.8, -5.2), pt(eye + 27, w * 8.4, -3.8)], 0.7, navy, fin)


def skin_flat(color):
    return paint(color, rough=0.3, coat=0.4)


MARLIN_SIDE = [  # frame, end of body x, upper tip x y, lower tip x y, chord
    (0, 23.0, 21.4, 10, 21.2, 39, 0.9), (1, 20.0, 16.8, 9, 16.8, 38.5, 1.8), (2, 17.0, 12.0, 8, 11.2, 40, 3.2), (3, 14.0, 7.8, 6.2, 6.4, 41, 4.4),
    (4, 12.0, 4.0, 5.2, 1.6, 42.2, 5.2), (5, 10.8, 1.8, 3.8, 0.3, 43.8, 5.6), (6, 10.2, 0.8, 2, 0.2, 45, 5.6), (7, 11.4, 2.4, 0.8, 0.3, 46.2, 5.2),
    (8, 13.8, 6.0, 0.2, 2.2, 47.6, 4.4), (9, 18.0, 12.2, 0.2, 9.0, 47.8, 3.2),
]


def marlin_side(f):
    sunny()
    end, ux, uy, bx, by, chord = table(MARLIN_SIDE, f)
    away = 1 if f < 6 else -1  # the tail beats away from the camera, then towards it
    rows = []
    for s in np.linspace(0, 88, 23):
        x = 98 - s
        k = max(0.0, (s - 45) / 43)
        x1 = x + (end - 10) * k**1.6
        y = np.interp(s, [0, 18, 28, 40, 55, 70, 88], [23.4, 23.4, 23.9, 24.7, 25.2, 24.8, 24.6])
        rows.append((s, x1, y, away * (end - 10) * 1.1 * k**2))
    sp = Spine(rows, (0, -1, 0))
    hide, fin = skin(0.25, 0.6, shine=0.12), skin(0.4, 0.3)
    girth = [(g[0] - (2 if g[0] > 88 else 0), g[1], g[2] * 0.93, g[3] * 0.93) for g in MARLIN_GIRTH]
    body(sp, girth, marlin_coat(19.5), hide)
    marlin_details(sp, 19.5, fin, sail=20.6)
    P, T, _, _ = sp.axes(np.array([86.5]))
    along = unit(np.array([min(T[0][0], -0.5), 0, 0]))
    for x, y in ((ux, uy), (bx, by)):
        lobe(P[0], (x, y, P[0][2]), chord, along, 1.4, navy, fin, 1.0)
    return finish(100, 48, 8)


# ---------------------------------------------------------------- whale

def whale():
    sunny()
    top = [
        (0.3, 17.2), (5, 13.6), (11, 10.4), (19, 7), (24.5, 4.4), (28, 2.2), (32, 1.8), (35.5, 3.6), (43, 4.2), (51, 5.2), (60, 7.8), (70, 11.8),
        (80, 16.6), (89, 23.6), (96, 31), (102, 36), (109, 39), (114, 40.5), (115, 44.5), (112, 47), (105, 46.8), (96, 45.4),
        (88, 43), (76, 41.6), (60, 41.2), (44, 41.2), (30, 40.4), (20, 37.6), (12, 32.6), (6, 26.4), (2, 20.8),
    ]
    jaw = [(0, 17.6), (7, 19.6), (15, 22), (23, 24.8), (31, 26.6), (39, 26.2)]
    edge = jaw + [(46, 23.8), (54, 24.2), (64, 26.4), (74, 28.4), (83, 32.6), (91, 39.4), (97, 45.8)]

    def art(c):
        c.noise(9, "#41695c", 0.6, 3, 0.45, 0.8)
        c.noise(4, "#1d3336", 0.45, 5, 0.5, 0.8)
        c.paint(1 - step(c.Y, 3, 15 + 0 * c.X), "#4d7f70", 0.5)
        c.paint(step(c.X, 78, 104), "#16252a", 0.75)
        line = spline(edge)
        y = np.interp(c.X, line[:, 0], line[:, 1])
        below = step(c.Y - y, -0.5, 0.6) * (1 - step(c.X, 95, 98.5))
        c.paint(below, "#e6e2e6")
        c.paint(below * step(c.Y - y, 5, 17), "#8f98a3", 0.85)
        c.paint(below * step(c.X, 60, 92), "#a9a3b4", 0.6)
        for k in range(1, 6):  # throat grooves
            g = [(3.2 + 1.5 * k, 20.5 + 2.5 * k), (14, 23.5 + 2.7 * k), (30, 27.8 + 2.35 * k), (47, 27 + 2.4 * k), (66 - 2 * k, 30.5 + 1.9 * k)]
            c.carve(g, 0.55, 0.9, 0.4)
            c.stroke(g, 0.42, "#5b6470", 0.75, 0.3)
        c.carve(jaw, 0.8, 1.7, 0.7)
        c.stroke(jaw, 0.6, "#101a1e", 0.95, 0.5)
        c.blob(37.5, 20.6, 7, 4.6, "#142226", 0.7, lift=1.0)
        c.blob(30, 3.4, 2.4, 1.0, "#1b2b2e", 0.7)

    hide = skin(0.34, 0.45, bump=0.06, grain=1.6)
    puff(top, "#28463f", art=art, mat=hide, fat=0.95)
    dark = lambda c: (c.noise(6, "#33504f", 0.6, 8), c.rim(1.4, "#0d1518", 0.5))  # noqa: E731
    puff([(110, 44), (114, 40), (118.6, 34), (121.6, 28.4), (126.5, 24.2), (134.6, 22.2, "c"), (131.8, 28.4), (128.6, 34.6), (125.4, 41.4),
          (120, 46), (114, 47)], "#1b2e31", 1, dark, hide, 0.7)
    puff([(110, 43), (117, 42), (125.4, 41.6), (129.4, 46.6), (131, 51.6), (134.6, 57.4, "c"), (127, 57.4), (120.4, 55), (117, 50), (112.6, 47)],
         "#1b2e31", 0, dark, hide, 0.7)
    puff([(57, 33.4), (63, 32.6), (69, 36), (74, 40.4), (77, 45), (75.4, 47.2), (71, 46.2), (65, 42.4), (59.4, 38.4)], "#5fa08a", -17,
         lambda c: (c.rim(1.3, "#2c5a50", 0.7), c.noise(3, "#8cc7ae", 0.5, 2)), hide, 0.6)
    ball(35.6, 20.4, -20.2, 2.5, skin_flat("#f4f1e4"), (1, 0.6, 1))
    ball(34.9, 20.7, -21.5, 1.7, glass("#0a0c0e"), (1, 0.5, 1))
    ball(34.2, 19.8, -22.4, 0.55, glow("#ffffff", 1.5), (1, 0.4, 1))
    worm([(31.8, 19.8, -21, 0.3), (33.4, 17.9, -21.8, 0.75), (36.2, 17.4, -21.8, 0.8), (39, 19.4, -20.8, 0.35)], "#22393a", hide)
    return finish(135, 58, 6)


# ---------------------------------------------------------------- seagull

def gull(burnt):
    sunny()
    feather = skin(0.55, 0.05)
    if burnt:  # the gull after an unlucky meeting with the helicopter
        wing, under, trunk, tail = "#c8344a", "#7d3a5e", "#d8465a", "#8e2f44"
    else:
        wing, under, trunk, tail = "#dfe7ea", "#2a3436", "#f3f3f4", "#d4d8dc"

    def flight(c):
        c.paint(step(shade(c), 0.42, 0.62), under)

    def shade(c):
        line = spline(ridge)
        y = np.interp(c.X, line[:, 0], line[:, 1])
        return (c.Y - y) / 4.2

    ridge = [(0, 12.8), (4, 8.8), (8, 5.2), (11, 5.6), (14, 7.4), (17, 9)]
    puff([(0.2, 14, "c"), (2, 10.8), (5, 7.6), (8.4, 5.1), (11, 5.6), (14.6, 7.6), (18, 9.4), (16.4, 11.2), (12.6, 9.6), (9.6, 9.4), (6.4, 11.4), (3, 13.6)],
         wing, 1.5, flight, feather, 0.6)
    ridge = [(23, 9.4), (26, 6.6), (30, 3.4), (34, 2), (38, 3.2), (43, 6), (50, 8.6)]
    puff([(22.4, 10), (25.4, 6.8), (29.2, 3.8), (33, 2), (37, 2.6), (40.6, 5), (45, 6.8), (50, 9, "c"), (49, 10), (44.6, 9.2), (40, 7.8), (36, 6.6),
          (32.4, 8.2), (28.6, 10.8), (25.4, 12.2)], wing, 1.5, flight, feather, 0.6)
    # tail, then the body, leaning back
    puff([(23, 13), (26, 11.6), (28, 13.4), (30.8, 15.6), (30.6, 17.2), (28.2, 16.4), (27, 17.1), (25.6, 16.2), (24.2, 17), (23.6, 15)], tail, 0.6,
         lambda c: c.rim(0.5, under, 0.5), feather, 0.6)
    puff([(15.6, 7.4), (19, 6.4), (22.6, 7.6), (26, 9.6), (27.8, 12.4), (26.6, 15), (24, 14.8), (21, 12.8), (17.6, 11.4), (15.4, 9.8)], trunk, 0,
         lambda c: c.blob(21, 14, 6, 2.2, "#8f8a9a" if not burnt else "#7a2038", 0.6, 30), feather)
    beak, horn = skin(0.35, 0.4), "#e8a33a"
    white, black = skin_flat("#fbfbf6"), glass("#08090a")
    if burnt:
        puff([(13.4, 6.4), (16, 5.6), (18.6, 6.4), (19.4, 9), (18.2, 11.2), (17, 13, "c"), (16, 11), (14.2, 9.4)], horn, -3.5,
             lambda c: c.stroke([(14, 8.6), (16.6, 9.4), (19.2, 8.4)], 0.3, "#8a5a18", 0.9), beak)
        for x, y, r in ((14.2, 5.2, 3.2), (21.4, 4.9, 3.5)):
            ball(x, y, -3, r, white, (1, 0.7, 1))
        ball(14.6, 5.5, -5.1, 1.45, black, (1, 0.4, 1))
        ball(20.7, 5.2, -5.3, 1.45, black, (1, 0.4, 1))
    else:
        for x, y, r in ((16.2, 6.2, 1.75), (19.6, 6.1, 1.85)):
            ball(x, y, -3.4, r, white, (1, 0.7, 1))
        ball(16.3, 6.4, -4.5, 0.85, black, (1, 0.4, 1))
        ball(19.4, 6.3, -4.6, 0.85, black, (1, 0.4, 1))
        puff([(14.6, 7.6), (17.2, 6.8), (19.8, 7.6), (19.6, 9.6), (18.4, 10.8), (16.8, 11.4), (15.4, 9.8)], horn, -3.6,
             lambda c: c.stroke([(14.8, 8.7), (17.2, 9.4), (19.7, 8.6)], 0.28, "#8a5a18", 0.9), beak)
    return finish(50, 20, 8)


FEATHERS = {  # (x, y, length, angle) of the big feathers; (x, y) of the wisps of down
    105: ([(39.4, 2.4, 6, 125), (53, 5.2, 7, 128), (3.2, 15.3, 7.5, 38), (26.5, 18.6, 3.6, 150), (46.6, 22.4, 4.2, 135), (12.4, 28, 4.4, 130),
           (4.8, 32.2, 5, 48), (5.9, 37.8, 6, 125), (28.6, 40.6, 5.6, 150), (43.8, 39.2, 5.4, 52)],
          [(11.4, 10.4), (22.5, 10.2), (31.8, 10.8), (14, 14), (21.5, 15.2), (12.5, 19.2), (17, 20), (39.5, 21), (29, 24), (7.5, 26), (20, 25.5),
           (37.1, 27.9), (23.5, 29.7), (22, 32), (38, 31.5), (18.5, 33), (42.5, 33), (22, 39.5), (33.8, 42.8), (20.5, 44), (26, 7.5), (43.5, 18.4)]),
    106: ([(40.8, 4.4, 6.6, 52), (54, 5.8, 6.6, 58), (3.4, 15.6, 7, 145), (42.2, 16.6, 4, 55), (27, 19.8, 3.6, 150), (6.4, 38.6, 6, 55),
           (43.6, 39.2, 7, 145), (28.6, 43.2, 6, 50)],
          [(10.9, 10.4), (30.8, 10.8), (17, 11), (23.5, 15.3), (15, 15.5), (11, 19), (34, 22), (40.5, 22), (23, 23.5), (30, 25), (38.5, 24.8),
           (7.5, 26), (20.8, 26.2), (11.4, 28.2), (37.8, 28.8), (21.5, 28.8), (18.8, 31.8), (39, 32.5), (41.5, 33), (21.8, 39.8), (33.8, 42.8),
           (20.5, 44), (25, 7.5), (21.5, 8.5), (12.5, 17.5), (17.5, 18.5), (16.5, 26.5), (25.5, 30.5)]),
}


def feathers(num):
    sunny(2.2, 1.1)
    vane = skin(0.7, 0.0)
    big, small = FEATHERS[num]
    w, h = (56, 45) if num == 105 else (57, 46)

    def shape(x, y, ln, deg, bend):
        c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
        prof = [(-0.5, 0), (-0.3, 0.13), (0, 0.2), (0.3, 0.17), (0.5, 0.02), (0.3, -0.13), (0, -0.17), (-0.3, -0.1)]
        out = []
        for a, b in prof:
            a, b = a * ln, (b + bend * (0.25 - a * a)) * ln
            out.append((min(max(x + a * c - b * s, 0.1), w - 0.1), min(max(y + a * s + b * c, 0.1), h - 0.1)))
        shaft = [((x - 0.55 * ln * c), (y - 0.55 * ln * s)), (x - bend * 0.25 * ln * s, y + bend * 0.25 * ln * c), (x + 0.44 * ln * c, y + 0.44 * ln * s)]
        return out, shaft

    def side(c, shaft):
        """Distance to the right of the shaft: that half of the vane is in shade."""
        (x0, y0), _, (x1, y1) = shaft
        return ((c.Y - y0) * (x1 - x0) - (c.X - x0) * (y1 - y0)) / math.hypot(x1 - x0, y1 - y0)

    for i, (x, y, ln, deg) in enumerate(big):
        out, shaft = shape(x, y, ln * 1.3, deg, 0.35 if i % 2 else -0.35)

        def art(c, shaft=shaft):
            c.paint(step(cloud(c.X * 1.6, c.Y * 1.6, 4), 0.55, 0.75), "#aab4bb", 0.5)
            c.stroke(shaft, 0.28, "#39434b", 1)
            c.paint(step(side(c, shaft), 0.0, 0.5), "#6f7a83", 0.75)
            c.rim(0.4, "#7c868e", 0.7)

        puff(out, "#e8edf0", 0, art, vane, 0.35, res=8)
    for i, (x, y) in enumerate(small):
        out, _ = shape(x, y, 2.9 + (i * 7 % 5) * 0.3, i * 67 % 180, 0.4)
        puff(out, "#ffffff", 1, lambda c: c.rim(0.25, "#c3ccd2", 0.6), vane, 0.5, res=8)
    return finish(w, h, 8)


# ---------------------------------------------------------------- Bodzilla

GREEN, DEEP, LIME = "#62ae00", "#285000", "#a6e610"


def scales(c, a=1.0):
    """Slightly mottled skin, darker at the edge."""
    c.noise(11, "#7cb80a", 0.5 * a, 1, 0.45, 0.8)
    c.noise(7, "#3f7404", 0.4 * a, 6, 0.55, 0.85)
    c.rim(2.2, DEEP, 0.55 * a)


def hide():
    return skin(0.46, 0.14, bump=0.05, grain=1.4)


def spike(a, tip, b, d=3.0, mat=None):
    """A back spike between a and b."""
    m = [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2]
    back = [m[0] - (tip[0] - m[0]) * 0.35, m[1] - (tip[1] - m[1]) * 0.35]
    puff([(*a,), ((a[0] + tip[0]) / 2, (a[1] + tip[1]) / 2), (*tip, "c"), ((b[0] + tip[0]) / 2 - (tip[0] - m[0]) * 0.06, (b[1] + tip[1]) / 2),
          (*b,), (*back,)], "#558f06", d,
         lambda c: (c.rim(1.1, DEEP, 0.6), c.blob(tip[0], tip[1], 4, 4, "#93c81a", 0.7)), mat or hide(), 0.75)


def bod_body():
    jungle()
    h = hide()
    for a, t, b in (((63, 7), (86, 6.4), (77, 26)), ((79, 28), (97, 35.4), (83, 51)), ((82, 56), (98, 58.4), (84, 76)),
                    ((86, 78), (100.6, 76.6), (92, 95)), ((95, 97), (108.4, 98.8), (99, 113)), ((99, 126), (104.6, 127.4), (99, 134))):
        spike(a, t, b, 4, h)
    out = [
        (50, 5), (57, 2.6), (62, 4), (66, 8), (72, 14), (77, 22), (82, 31), (84, 45), (83.6, 60), (85.4, 73), (90, 85), (95, 95), (99, 107),
        (101, 118), (100.6, 128), (97.4, 138), (93.4, 148), (88, 158), (83, 168), (76, 177), (67, 186), (60, 191), (54, 191), (49, 188.6),
        (43, 188), (36, 184), (30, 178), (22, 172), (17, 165), (12, 157), (8, 148), (4, 140), (2.4, 132), (3.4, 126, "c"), (1.4, 119), (3, 111),
        (7.6, 106.4, "c"), (6, 100), (9, 93.4), (14, 90.6, "c"), (13.4, 84.6), (17, 79.6), (22, 77, "c"), (21, 73), (24, 68.6), (30, 65.6, "c"),
        (28.8, 60.6), (33.6, 54.6), (33, 49), (37, 42.4), (41.4, 36), (43, 29), (48, 22), (48, 16), (49, 9.6),
    ]
    belly = [
        (61, 3), (64, 15), (65, 30), (66, 45), (66.4, 60), (68, 75), (71, 93), (71.4, 110), (69.4, 126), (70, 145), (73, 155), (79.4, 163),
        (76, 174), (68, 185), (59, 194), (40, 196), (-6, 170), (-10, 90), (20, 40), (40, 10), (50, -2),
    ]
    folds = [
        [(47, 24), (56, 24.6), (64, 24)], [(38, 47), (45, 55), (53, 60), (65, 61.6)], [(29, 65.6), (38, 68.4), (45, 73), (52, 77), (66, 78)],
        [(21, 77.4), (31, 79.6), (45, 86), (58, 88), (69, 87)], [(13.4, 91), (24, 96), (35, 101.4), (50, 102.4), (70, 99)],
        [(7.4, 106.8), (18, 113), (31, 117.4), (48, 118.4), (70, 116)], [(3.6, 126), (15, 131.4), (29, 135), (46, 136), (69, 133.6)],
        [(9, 153), (25, 157.4), (45, 158), (60, 156), (72, 151.4)], [(29, 177.6), (45, 176.6), (62, 171), (78, 161)], [(49, 189), (63, 181), (77, 168)],
    ]

    def art(c):
        scales(c)
        c.stroke([(70, 40), (75, 70), (80, 110), (80, 140)], 9, "#79b60c", 0.45)
        c.region(belly, "#e2df12", 1, 0.9)
        s, _, _ = signed(c.X, c.Y, spline(belly, True))
        on = step(s, -0.5, 0.8)
        c.paint(on * (1 - step(c.X - 0.13 * c.Y, -6, 26)), "#b4e60e", 0.75)
        c.paint(on * np.exp(-((s / 3.2) ** 2)), "#a9a70a", 0.55)
        c.carve([(61, 4), (64, 15), (66, 45), (68, 75), (71, 95), (71, 110), (69.4, 126), (70, 145), (73, 155), (79, 163), (74, 175)], 1.5, 2.6)
        for k, g in enumerate(folds):
            c.carve(g, 2.1, 3.6, 1.7)
            c.stroke([(x, y + 1.6) for x, y in g], 2.4, "#c2c40c", 0.55)
            c.stroke(g, 1.0, "#5c6404", 0.85, 0.7)
        # the head shades the neck; the front arm hangs over the belly
        c.blob(45, 38, 9, 26, "#33480a", 0.6, 24)
        c.blob(51, 17, 6, 9, "#33480a", 0.6, 20)
        c.blob(50, 80, 22, 8, "#6d7a08", 0.5, -14)

    puff(out, GREEN, 0, art, h, 0.8, cap=30, res=3)
    return finish(109, 193, 6)


def bod_tail():
    jungle()
    h = hide()
    for a, t, b in (((30, 25), (21.2, 30.4), (28, 36)), ((31, 34), (18, 38.4), (25, 47)), ((28, 45.6), (12, 46.8), (20, 60)),
                    ((22, 57), (5, 58), (15, 71)), ((14, 73), (0.8, 76), (10, 86.4))):
        spike(a, t, b, 3, h)
    puff([(22.4, 1, "c"), (30, 6.4), (38, 12.6), (37, 18), (37.4, 24), (33, 27), (28.6, 24.6), (23, 24.4, "c"), (23.4, 12)], "#619e08", -1.0,
         lambda c: (scales(c, 0.8), c.stroke([(25, 5), (28, 15), (31, 24)], 2.2, LIME, 0.6)), h, 0.7)
    out = [(29, 22), (33, 20.4), (37, 22), (40, 27.6), (41, 33), (38.4, 37, "c"), (41, 43), (40.4, 49), (37.6, 52, "c"), (39, 57), (38, 62), (35.8, 64.6, "c"),
           (37.6, 70), (36.8, 75.6, "c"), (39.4, 82), (37, 87), (31, 89.8), (20, 90.4), (11, 88), (8, 82), (11, 72), (16, 60), (22, 48), (26, 36)]

    def art(c):
        scales(c)
        c.region([(37, 20), (36.6, 37), (37, 52), (34.6, 65), (34.8, 76), (33.6, 90), (46, 92), (46, 18)], "#dede18", 1, 0.8)
        c.carve([(36.6, 22), (36.4, 37), (36.6, 52), (34.4, 65), (34.4, 76), (33.4, 88)], 0.9, 1.4)
        for g in ([(35, 37.4), (39, 36.8)], [(34, 52.4), (39, 51.8)], [(32.6, 65), (37, 64.4)], [(32, 76), (38, 75.4)]):
            c.carve(g, 0.9, 1.6)
            c.stroke(g, 0.6, "#5c6404", 0.7)
        c.stroke([(32, 38), (28, 56), (24, 74), (23, 88)], 3, LIME, 0.45, 4.5)

    puff(out, GREEN, 0, art, h)
    return finish(42, 91, 8)


def fuse(objects, color, mat, voxel=0.3, soften=14):
    """Melts overlapping parts into one skin."""
    ctx = bpy.context
    for o in bpy.data.objects:
        o.select_set(o in objects)
    ctx.view_layer.objects.active = objects[0]
    bpy.ops.object.join()
    ob = objects[0]
    for kind, conf in (("REMESH", {"mode": "VOXEL", "voxel_size": voxel, "use_smooth_shade": True}), ("SMOOTH", {"factor": 0.5, "iterations": soften})):
        m = ob.modifiers.new(kind, kind)
        for k, v in conf.items():
            setattr(m, k, v)
    ob.data.materials.clear()
    ob.data.materials.append(mat)
    return ob


def flesh(front, back):
    """Green skin for the fused arms: a mottled colour that needs no vertex paint."""
    m = paint(front, rough=0.46, coat=0.14)
    nt = m.node_tree
    N, L = nt.nodes, nt.links
    nz, ramp, geo = N.new("ShaderNodeTexNoise"), N.new("ShaderNodeValToRGB"), N.new("ShaderNodeNewGeometry")
    nz.inputs["Scale"].default_value = 0.13
    ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[1].position = 0.35, 0.65
    ramp.color_ramp.elements[0].color = (*srgb(back), 1)
    ramp.color_ramp.elements[1].color = (*srgb(front), 1)
    L.new(geo.outputs["Position"], nz.inputs["Vector"])
    L.new(nz.outputs["Fac"], ramp.inputs["Fac"])
    L.new(ramp.outputs["Color"], N["Principled BSDF"].inputs["Base Color"])
    return m


def claw(x, y, d, dx, dy, mat):
    worm([(x, y, d, 0.95), (x + dx * 0.5, y + dy * 0.5, d - 0.2, 0.7), (x + dx, y + dy, d, 0.12)], "#f3eccb", mat, steps=12)


def bod_arm(front):
    jungle()
    m, nail = skin(0.4), skin(0.25, 0.5)
    if front:
        parts = [
            worm([(48.8, 7.6, 0, 7.0), (47, 12, 0, 6.9), (43, 17.6, -0.5, 6.3), (42.4, 24.6, -1, 6.4)], GREEN, m),
            worm([(42.8, 25.6, -1, 6.7), (36, 22.6, -1.5, 4.7), (29, 22, -2, 4.5), (24, 24, -2, 7.4)], GREEN, m),
            worm([(24, 19, -1, 6.5), (17, 15, -1.5, 3.9), (9.6, 16.6, -2, 3.4), (4.4, 22, -2, 3.0), (3.2, 26, -2, 2.5)], GREEN, m),
            worm([(23, 23, -3, 5.3), (16.4, 24, -4.6, 4.1), (13, 29.4, -5, 3.9), (15, 35.6, -5, 3.1)], GREEN, m),
            worm([(25.6, 25, -2, 5.5), (25.4, 30.4, -2.4, 3.9), (20.8, 34, -2, 2.6)], GREEN, m),
        ]
        fuse(parts, GREEN, flesh("#6cb802", "#448002"))
        claw(3.0, 26.6, -3.4, 0.6, 2.8, nail), claw(15.4, 36, -6.4, 0.8, 3.0, nail), claw(20.4, 34.6, -3.6, -2.0, 1.8, nail)
        return finish(57, 40, 8)
    parts = [
        worm([(54.2, 9.0, 1, 7.6), (49, 10.6, 0.5, 7.1), (41, 15, 0, 5.3)], GREEN, m),
        worm([(38.6, 21.6, -1, 5.2), (34, 18.6, -1, 3.4), (25.6, 18, -1, 4.1)], GREEN, m),
        worm([(42, 14.4, 0, 5.5), (39.4, 19, -1, 5.7), (38, 22.4, -1, 4.9)], GREEN, m),
        worm([(26, 17.4, -1, 3.9), (18.6, 14.6, -1.4, 4.7), (9.4, 14.6, -2, 4.5), (4.2, 19.6, -2, 3.8), (4.8, 26.4, -2, 2.5)], GREEN, m),
        worm([(24, 17, -2, 4.5), (25.4, 23, -3, 4.5), (24.6, 27.6, -3, 3.9), (21.6, 29.6, -3, 2.8)], GREEN, m),
        worm([(24, 16.4, 2, 3.4), (18, 11.6, 3, 3.4), (12, 11.4, 3, 2.6)], GREEN, m),
    ]
    fuse(parts, GREEN, flesh("#4f9002", "#2c5e00"))
    claw(5.0, 27, -3.2, 0.4, 2.4, nail), claw(21.0, 30, -4.4, -2.2, 1.4, nail)
    return finish(63, 33, 8)


def tooth_shape(x, y, w, ln, lean=0.0, up=False):
    k = -1 if up else 1
    return [(x - w / 2, y), (x + w / 2, y), (x + w * 0.42 + lean * 0.4, y + k * ln * 0.45), (x + lean + 0.3, y + k * ln, "c"), (x - w * 0.42 + lean * 0.4, y + k * ln * 0.45)]


def teeth(rows, d, mat, up=False):
    for x, y, w, ln, lean in rows:
        puff(tooth_shape(x, y, w, ln, lean, up), "#fffbe8", d,
             lambda c, y=y: (c.rim(0.5, "#d8cfae", 0.4), c.paint(1 - step(np.abs(c.Y - y), 0, 2.2), "#ecdcb0", 0.5)), mat, 0.8)


def lashes(rows, d, mat):
    for x0, y0, x1, y1 in rows:
        decal(worm([(x0, y0, d, 0.62), ((x0 + x1) / 2, (y0 + y1) / 2 - 0.4, d - 0.4, 0.45), (x1, y1, d - 0.4, 0.1)], "#0a0d05", mat, steps=10, n=10))


NOSTRIL = {
    "shut": [(17, 36.8), (20.6, 37), (21, 39.6), (17.6, 45), (14.6, 48.4), (11.6, 48.2), (12, 45), (15, 39)],
    "open": [(18, 34.4), (21, 34.6), (21.6, 37.4), (18.4, 42.6), (15.4, 46), (12.4, 45.8), (12.8, 42.6), (15.6, 37)],
    "lips": [(23, 37.2), (25.8, 37.6), (26, 40.2), (23, 45.4), (20, 48.4), (17, 48.2), (17.4, 45.4), (20.6, 39.4)],
}


def bod_head(mode):
    """mode: "shut" (bared teeth), "open" (roaring) or "lips" (blowing, eyes closed)."""
    jungle()
    h, enamel, wet, ink = hide(), skin(0.22, 0.6), skin(0.25, 0.7), skin(0.5, 0.2)
    o = 4 if mode == "open" else 0  # the open head sits 4 pixels further right in its bitmap
    S = lambda pts: [(p[0] + o, *p[1:]) for p in pts]  # noqa: E731
    for a, t, b in (((63.6, 10), (66.8, 2.6), (69.6, 9)), ((70, 9), (75.4, 0.8), (78, 11)), ((77, 9), (85.2, 8.8), (85, 18)),
                    ((85, 19), (94, 20.6), (88, 31)), ((89, 32), (100.6, 38.4), (91, 48)), ((91, 50), (108.6, 49.6), (96, 68))):
        spike((a[0] + o, a[1]), (t[0] + o, t[1]), (b[0] + o, b[1]), 5, h)
    # frill behind the neck
    puff(S([(84, 44), (92, 48), (98, 56), (98, 65), (94, 75), (89, 82), (83, 85), (76, 84.4), (70, 72), (74, 54)]), "#3c6c04", 4, scales, h, 0.7)
    back = S([(68, 8), (75, 7), (82, 11), (87, 20), (90, 32), (91.6, 44)])
    if mode == "shut":
        out = [(1, 55), (2, 50), (6, 44), (10, 35), (14, 30.4), (21, 28), (31, 27.6), (41, 29), (47.4, 29), (47, 20), (48, 12.6), (52, 10), (60, 9.8)] + back + [
            (92, 56), (88, 68), (82, 77), (80, 85), (79.4, 90), (76, 94.4), (69, 96.6), (50, 97.4), (20, 96.8), (10, 94.6), (5, 90), (4.6, 82),
            (7.4, 73.4), (20, 71.6), (40, 72), (56, 72.4), (62.6, 70), (64.4, 62), (62, 54.6), (56, 49.4), (48, 47.6), (40, 50), (34, 55), (28, 59),
            (20, 61.4), (10, 61.6), (3, 59)]
    elif mode == "open":
        out = [(1.4, 54), (3, 49), (8, 42.6), (11, 33), (16, 27.6), (24, 25.6), (34, 25.8), (43, 28), (51.4, 29), (51, 20), (52, 12.6), (56, 10), (64, 9.8)] + back + [
            (97, 56), (94, 68), (91.4, 78), (92, 88), (94.4, 94), (92, 99.4), (84, 107.4), (75, 116), (66, 123), (58, 129), (50, 135), (44, 138.2), (38, 138.4),
            (33, 134), (31, 129), (27, 123), (34, 121), (43, 116), (52, 109), (60, 101), (66.4, 95), (72, 89), (74.6, 83), (74, 76), (71, 66),
            (67, 58), (62, 51), (55, 45.4), (49, 43.6), (42, 46), (36, 51), (30, 56), (20, 59), (10, 59.6), (4, 58)]
    else:
        out = [(0.4, 56), (3, 51.6), (8, 46), (13, 38), (18, 32), (24, 29.4), (36, 28.4), (46.4, 29), (46.4, 20), (47.4, 12.6), (52, 10), (60, 9.8)] + back + [
            (92, 56), (88, 68), (81, 78), (79.6, 84), (78.4, 88.6), (72, 90.4), (50, 91.4), (30, 92.2), (18, 92.4), (10, 89.6), (5, 84.4), (2.4, 78.6),
            (4, 76.4), (8, 75.6), (12.6, 71.6), (16, 69.2), (10, 67.6), (4, 65.4), (1, 61)]

    def art(c):
        scales(c)
        c.paint(step(c.X - o, 74, 92), "#467d04", 0.6)
        if mode == "lips":
            fold = [(8, 67.4), (24, 68.6), (36, 68), (45, 71.4), (57, 73.6), (70, 71), (82, 63.6), (90, 52)]
            c.carve(fold, 1.9, 5, 2.2)
            c.stroke(fold, 1.3, "#1f3f06", 0.85, 2.6)
            lip = [(14, 78), (26, 79), (34, 76), (43, 71)]
            c.carve(lip, 1.4, 2)
            c.stroke(lip, 1.1, DEEP, 0.5)
            crease = [(51, 36), (52, 48), (46, 60), (36, 67)]
            c.carve(crease, 2, 3)
            c.stroke(crease, 1.7, DEEP, 0.55)
            c.stroke([(58, 38), (52, 53), (45, 66)], 2.2, LIME, 0.55)
            c.stroke([(74, 38), (64, 54), (55, 65)], 2.0, LIME, 0.6)
            c.stroke([(10, 80), (30, 81), (44, 76)], 1.8, LIME, 0.5)
            c.blob(66, 58, 14, 10, lift=3.5, tilt=-40)
            c.blob(28, 50, 12, 9, "#82bd12", 0.5)
        else:
            c.stroke(S([(30, 50), (38, 45), (46, 41)]), 2.2, LIME, 0.6)
            c.stroke(S([(64, 34), (65.6, 42), (64.6, 49)]), 1.6, LIME, 0.55)
            c.stroke(S([(77, 33), (75, 41), (71, 47)]), 2.4, LIME, 0.6)
            c.blob(76 + o, 40, 9, 13, lift=3.5)
            c.carve(S([(84, 36), (83, 49), (76, 57), (66, 57)]), 2, 3)
            c.stroke(S([(84, 40), (82.6, 50), (75, 57), (66, 56.4)]), 1.8, DEEP, 0.6)
            c.stroke(S([(2, 57), (14, 60), (26, 57.6), (36, 51), (46, 46.6), (56, 47)]), 1.6, DEEP, 0.6)
            if mode == "shut":
                c.stroke([(18, 82), (32, 84.6), (44, 87.6), (56, 86), (65, 79), (69, 66)], 1.7, LIME, 0.65)
                c.carve([(10, 79), (30, 79.4), (52, 80.6), (62, 74)], 2, 1.6)
            else:
                c.stroke([(46, 118), (58, 110), (66, 101), (72, 94)], 1.8, LIME, 0.65)
                c.stroke([(42, 131), (56, 122), (70, 111), (79, 99), (81, 88)], 2.2, LIME, 0.5)
                c.carve([(38, 126), (54, 117), (68, 105), (76, 94)], 1.8, 2)
        c.stroke(S([(60, 12), (66, 17), (68.6, 25)]), 1.8, LIME, 0.6)
        c.stroke([(12, 44), (15, 37), (19, 33)] if mode != "lips" else [(17, 43), (20, 37), (24, 33)], 1.4, LIME, 0.6)
        s, _, _ = signed(c.X, c.Y, spline(NOSTRIL[mode], True))
        c.dh -= 1.2 * step(s, -0.8, 1.2)
        c.paint(step(s, -1.4, 0.2), DEEP, 0.6)
        c.paint(step(s, -0.3, 0.4), "#070a02")

    puff(out, GREEN, 0, art, h, 0.85, cap=20)
    f = -20.5  # in front of the head

    if mode == "shut":
        puff([(5, 60), (20, 59.5), (32, 55), (42, 48), (52, 47), (60, 51), (65.6, 60), (65, 71), (54, 74), (30, 74), (8, 74), (5.6, 68)], "#7a2430", 3,
             lambda c: (c.blob(58, 55, 6, 6, "#f08a86", 1), c.blob(59, 67, 6, 5, "#f39a96", 1), c.blob(61, 61.6, 5, 1.6, "#12060a", 1)), wet, 0.3)
        low = [(8.6, 72.6, 7.4, 11, 0.4), (15.4, 73, 7.6, 11.6, 0.4), (22.2, 73, 7.4, 11.2, 0), (29, 73, 7.4, 12, 0), (35.8, 73, 7.6, 12.6, 0),
               (42.6, 72.8, 7.6, 13, 0), (49.4, 72.4, 7.6, 13, 0.4), (55.6, 71.6, 6, 11, 0.4)]
        teeth(low, -5, enamel, True)
        teeth([(8, 60.6, 7.8, 11, 0), (15.4, 61.2, 8, 11.6, 0.6), (22.8, 60.6, 7.8, 10.6, 0.6), (30.2, 57.6, 8.4, 13, 0.4), (39, 52.4, 11, 18, 0.6), (50, 48, 12, 21, 1.4)], -9, enamel)
    elif mode == "open":
        puff([(37, 50), (48, 43), (60, 46), (70, 58), (76, 76), (76, 88), (68, 97), (52, 88), (50, 80), (51.6, 66), (44, 57)], "#0b0507", 5,
             lambda c: (c.blob(46, 48, 9, 3.6, "#7a3145", 1), c.blob(60, 55, 6, 5.4, "#f08a86", 1), c.blob(56, 83, 14, 3.4, "#7c2334", 0.9)), wet, 0.2)
        puff([(43, 84), (50, 81.6), (58, 84), (66, 85), (69.4, 91), (64, 99), (55, 108), (44, 116), (32, 124.4), (26, 122.4), (24, 117), (28, 108), (34, 99), (40, 91)],
             "#f09a98", 1.5, lambda c: (c.rim(1.8, "#a83e4c", 0.7), c.stroke([(59, 88), (52, 99), (40, 110)], 4.6, "#ffc3c4", 0.8),
                                      c.carve([(60, 88), (51, 100), (38, 112)], 1.2, 1.4), c.stroke([(60, 88), (51, 100), (38, 112)], 0.9, "#c25a66", 0.8)), wet, 0.8)
        teeth([(8.4, 58.6, 6.4, 12, -0.6), (15.4, 59, 7, 12.6, -1.2), (22, 58.8, 5.4, 9, 2.4), (28.6, 57, 6.8, 13.6, -0.6), (39.4, 51.4, 10, 20.4, 2.6), (50.4, 48.4, 10.4, 21.4, 3.8)], -8, enamel)
        for x, y, ln, w, deg in ((44.6, 90, 9.4, 7.4, 211), (39, 97, 9.6, 7.6, 200), (34, 105.6, 11, 7, 184), (31, 113, 10.4, 7, 184), (30.4, 119, 10.6, 6.4, 180),
                                 (57, 92, 7, 6, 230), (55, 101, 8, 6, 225), (47, 109, 8, 6, 212)):
            c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
            q = [(x + a * c - b * s, y + a * s + b * c, *k) for a, b, *k in ((-1, -w / 2), (-1, w / 2), (ln * 0.45, w * 0.4), (ln, 0.4, "c"), (ln * 0.45, -w * 0.4))]
            puff(q, "#fffbe8", -4 if x < 45 else -9, lambda c: c.rim(0.7, "#c9b993", 0.6), enamel, 0.8)
    else:
        puff([(2, 68), (8, 66.8), (16, 68.4), (12, 72.4), (8, 77), (3, 77), (1.8, 74)], "#060803", 3, None, wet, 0.1)

    # eyes: far one behind the muzzle, near one in front
    white, black = skin_flat("#fbf9f2"), skin(0.5, 0.2)
    if mode == "lips":
        puff([(38.6, 28), (39, 22.6), (42.4, 18.6), (47, 16.8), (52, 20), (51, 29), (44, 30.4)], "#68a608", 6, lambda c: (scales(c), c.blob(45, 23, 3, 2.6, LIME, 0.7)), h)
        puff([(49.6, 28), (50.4, 21), (55, 17), (61, 17), (66, 21), (68.4, 27.4), (64, 30.4), (56, 31)], "#639f08", f + 10,
             lambda c: (scales(c, 0.8), c.blob(58, 22.4, 5, 3.2, LIME, 0.7)), h, 0.9)
        puff([(49, 29.8), (57, 30.4), (66, 28.6), (68, 29.4), (64.6, 33), (58, 35), (52, 33.6)], "#88bb24", f + 9, lambda c: c.rim(1, DEEP, 0.5), h, 0.7)
        worm([(39, 28.8, f + 3, 0.5), (46, 28.6, f, 0.9), (52, 30.4, f, 1.2), (60, 30.2, f, 1.2), (67.4, 27.4, f + 1, 0.6)], "#0a0d05", black)
        lashes([(52, 30.6, 50, 34), (56, 31, 55, 34.8), (60, 30.8, 60.6, 34.4), (64, 29.6, 66, 32.6)], f - 1, black)
        return finish(110, 99, 6)
    angry = mode == "open"
    far = [(38.6, 29.6), (38.8, 24.6), (42, 21.6), (48, 21.6), (52.4, 26), (51, 31)] if not angry else [(43, 29.6), (43, 22), (46.6, 19.4), (51.6, 21), (55, 27), (52, 31)]
    puff(far, "#fbf7f3", 5, lambda c: c.rim(0.8, "#c08e8e", 0.5), wet, 0.6)
    near = [(51, 30.6), (50.4, 24.6), (53, 20.4), (57, 20), (62, 23.4), (65.6, 31), (61, 32.6), (55, 32.4)] if not angry else [
        (56, 30.6), (55.6, 24.6), (59, 20), (64.6, 18.4), (68, 23.6), (68.6, 31), (64, 32.8), (59, 32)]
    puff(near, "#fdfaf6", f + 11, lambda c: c.rim(0.9, "#c9a0a0", 0.5), wet, 0.75)
    iris = [((41.2, 26.4, 2.7, 3.5), 0), ((53.8, 26.6, 3.1, 4.6), 1)] if not angry else [((46.4, 23, 3.2, 2.7), 0), ((60.4, 23.2, 3.8, 3.1), 1)]
    for (x, y, rx, ry), n in iris:
        a = np.linspace(0, 2 * math.pi, 14, endpoint=False)
        d = f + 6.6 if n else 1.2
        puff([(x + rx * math.cos(t), y + ry * math.sin(t)) for t in a], "#d20f16", d, lambda c, x=x, y=y, rx=rx, ry=ry: (c.blob(x, y, rx * 0.5, ry * 0.5, "#1a0204", 1), c.rim(0.5, "#6d050a", 0.6)), wet, 0.3, res=6)
        ball(x - rx * 0.3, y - ry * 0.45, d - 1.1, 0.5, glow("#ffffff", 1.2))
    # lids and lashes
    if angry:
        worm([(43, 21.6, 2, 0.7), (47, 19.4, 1, 1.3), (52, 21.6, 0, 1.3), (55, 26.6, 0, 0.8)], "#3c6c04", h)
        worm([(55, 25.6, f + 4, 0.8), (58.4, 20.6, f + 2, 1.5), (64, 17.6, f + 2, 1.7), (68.6, 21.6, f + 3, 1.3), (70, 30, f + 5, 0.7)], "#4a8405", h)
        lashes([(44, 20.6, 43.4, 15.6), (46.6, 19.2, 46.8, 14.2), (49.4, 19.6, 50.4, 15.2)], 0, black)
        lashes([(64, 17.4, 63.4, 13.6), (66.4, 18.6, 67.4, 14.6), (68.4, 21, 71, 17.8), (69.6, 24, 72.8, 22), (70.2, 27, 73, 26.4), (70, 30, 72.4, 31)], f + 1.5, black)
    else:
        worm([(38.6, 26, 2, 0.6), (42, 21.8, 1, 1.2), (47.6, 21.4, 0, 1.3), (52, 25.6, 0, 0.8)], "#3c6c04", h)
        worm([(50, 25.6, f + 4, 0.8), (53, 20.4, f + 2, 1.4), (57.6, 19, f + 2, 1.6), (63, 22.8, f + 3, 1.3), (66.6, 31, f + 5, 0.7)], "#4a8405", h)
        lashes([(39.4, 23.6, 35.4, 20.4), (41, 22.2, 37.8, 18.4), (43.4, 21, 41.6, 17)], 0, black)
        lashes([(52.6, 20.4, 51.4, 16.4), (55.4, 19, 55.4, 14.8), (58.6, 19, 60, 15.2), (61.4, 21, 64, 18), (63.8, 23.8, 67, 21.8), (65.4, 27, 69, 26), (66.4, 30, 69.4, 30.4)], f + 1.5, black)
    w, hh = (114, 140) if angry else (110, 99)
    return finish(w, hh, 6)


# ---------------------------------------------------------------- giant squid

def speckle(c, seed=2):
    """Blotched, wrinkled squid skin."""
    c.dh += 1.5 * (cloud(c.X / 5.5, c.Y / 2.4 + c.X / 9, seed + 7) - 0.5)
    c.noise(11, "#f58a76", 0.6, seed, 0.35, 0.95)
    c.noise(2.0, "#ffc6ac", 0.5, seed + 1, 0.55, 1.0, (1.6, 1))
    c.noise(4.5, "#8a1c2a", 0.5, seed + 2, 0.45, 1.0, (2.2, 1))


def squid():
    sunny()
    h = skin(0.33, 0.4, bump=0.45, grain=2.2, shine=0.25)
    puff([(68, 7.6), (71, 3.4), (75, 1.4), (82, 1.6), (90, 5.6), (97, 10.6), (110, 14.8), (124, 16), (137, 16), (150, 18), (160, 24), (156, 33), (147, 39.6),
          (138, 42.4), (120, 44.6), (97, 45), (85, 48.8), (72, 48.4), (68.6, 43), (70, 32), (71, 20)], "#e44648", 0, lambda c: (
              speckle(c), c.paint(step(c.Y - 0.06 * c.X, 21, 38), "#5e1522", 0.7), c.carve([(94, 9), (97, 20), (95, 34), (90, 46)], 3, 2),
              c.stroke([(94, 9), (97, 20), (95, 34), (90, 46)], 1.8, "#8e2030", 0.45),
              c.rim(2, "#7a1a28", 0.4)), h, 0.95, 21)
    puff([(131, 18.4), (138, 15), (143, 8.6), (147.6, 7), (156, 8.6), (165, 11.4), (174.2, 14, "c"), (166, 21), (157, 27), (146, 31), (136, 28)], "#ea5650", -7,
         lambda c: (speckle(c, 5), c.rim(1.6, "#8a1e2c", 0.5), [c.stroke([(140 + 3 * k, 26 - k), (150 + 5 * k, 10 + 0.8 * k)], 0.6, "#b9323c", 0.4) for k in range(5)]), h, 0.6)
    puff([(174, 14.4, "c"), (172.4, 21), (169, 30), (165.4, 39, "c"), (158, 40.6), (149, 40.4), (144, 38, "c"), (151, 31), (160, 23.4)], "#ea544e", -9,
         lambda c: (speckle(c, 9), c.rim(1.6, "#8a1e2c", 0.55), [c.stroke([(151 + 3 * k, 32 - 3 * k), (150 + 5 * k, 40)], 0.6, "#b9323c", 0.45) for k in range(4)]), h, 0.55)

    def face(c):
        speckle(c, 12)
        c.paint(step(c.Y + 0.35 * c.X, 48, 68), "#5e1522", 0.75)
        c.paint(step(c.X, 55, 71), "#5e1522", 0.45)
        c.blob(46.6, 28.6, 12.6, 11.4, "#4b101b", 0.9, lift=-4)
        for g, w in (([(28, 33), (33, 22), (42, 14.6), (54, 13.6)], 2.2), ([(33, 39), (43, 42.4), (55, 38), (61, 29)], 2.0)):
            c.carve(g, w, -3.2)
            c.stroke(g, w * 0.7, "#ff9a90", 0.7)
        for g in ([(24, 28), (28, 42), (36, 48)], [(60, 11), (64, 22), (62, 35)]):
            c.carve(g, 2.4, 1.6)
            c.stroke(g, 1.1, "#5a121e", 0.6)
        c.rim(2, "#7a1a28", 0.4)

    puff([(-3, 57), (0.4, 51), (6.4, 41.6), (13, 30), (20, 20.4), (30, 11), (40, 5.4), (48, 3), (56, 5), (64, 6.4), (70, 9), (71, 20), (70, 33), (66, 40.6), (60, 42),
          (54, 49.6), (48, 53.4), (42, 53.6), (37, 52), (34, 58), (14, 60)], "#e64e4a", -3, face, h, 0.95, 22)
    ball(47, 28.4, -18.6, 9.2, skin_flat("#7a2a24"), (0.98, 0.5, 0.95))
    ball(47, 28.4, -20.4, 8.0, glass("#f1f3c4", 0.12), (1, 0.6, 0.94))
    return finish(177, 55, 6)


def pupil():
    """The squid's pupil, drawn as a separate sprite that rolls over the eye."""
    sunny()
    a = np.linspace(0, 2 * math.pi, 32, endpoint=False)
    puff([(4 + 3.9 * math.cos(t), 4 + 3.9 * math.sin(t)) for t in a], "#07080a", 0, lambda c: c.rim(0.7, "#5b5a12", 0.9), skin(0.15, 0.8, shine=0.05), 0.6, res=10)
    ball(2.8, 2.7, -3, 0.65, glow("#ffffff", 1.5))
    return finish(8, 8, 16)


ARM_Y = [18, 30, 40, 50, 60, 70, 80, 90, 100, 110, 126]
ARM_X = [  # left edge of the arm at the rows above, for each frame
    (14.6, 11, 9, 9, 10, 11.5, 13.5, 14, 11.5, 10, 7.6), (16.2, 14, 12.6, 12, 11.4, 10, 9.4, 8.6, 8, 7.5, 7),
    (16.2, 15, 15, 14.4, 12, 9, 6, 4.4, 5, 5.6, 9.2), (17, 16.5, 16.5, 15.4, 12.4, 7.6, 3, 1.5, 3, 5, 9.4), (17, 17, 17, 16.4, 12.4, 6.6, 2.5, 0.7, 3, 5, 9.8),
    (16.8, 16, 16, 15, 11.6, 6.6, 2.6, 1.5, 3.4, 5, 9.8), (16.4, 15, 15, 14, 11, 7.6, 5, 4.4, 5, 6, 9), (15, 13.5, 12.5, 12, 11.4, 10, 9, 8.5, 8, 7.6, 8),
    (14, 11, 9, 8.5, 9.6, 12, 13.5, 14, 11.6, 9.6, 7.6), (13, 8, 5, 6, 9, 13.5, 17, 18.4, 15, 11.6, 7.6),
]
ARM_R = [2.7, 3.6, 4.0, 4.4, 4.7, 5.0, 5.4, 6.0, 6.7, 7.4, 8.3]


def tentacle(f):
    sunny()
    h, gloss = skin(0.28, 0.6, bump=0.08, grain=1.0, shine=0.18), skin(0.3, 0.5)

    def flesh_of(t, right, front):
        c = np.broadcast_to(np.array(srgb("#dc4a50")), t.shape + (3,)).copy()
        c = mix(c, "#f58a7c", 0.7 * step(cloud(t * 26, right * 2 + 5, 3), 0.55, 0.8))
        c = mix(c, "#f3d5bd", step(right + 0.25 * front, 0.12, 0.42))
        return mix(c, "#7c1f2c", 0.7 * (1 - step(right, -0.95, -0.45)))

    left = ARM_X[f]
    rows = [(x + r, y, 0, r) for x, y, r in zip(left, ARM_Y, ARM_R)]
    # above the arm: the tip coils round into a loop, then ends in a thin hook
    worm([(17.8, 13.4, 0, 1.9)] + rows, flesh_of, h, 150, 40)
    keys = np.array([(y, x + r, r) for x, y, r in zip(left, ARM_Y, ARM_R)])
    for y, r in ((21.5, 1.5), (27.5, 1.9), (34, 2.2), (41.4, 2.5), (49.4, 2.8), (58.2, 3.1), (68, 3.5), (78.8, 3.9), (90.6, 4.3), (103.6, 4.7), (117.8, 5.1)):
        (x, ar), (x2, _), (x1, _) = (curve_at(keys, np.array([v]))[0] for v in (y, y + 2, y - 2))
        t = unit(np.array([x2 - x1, 4.0]))
        n = np.array([t[1], -t[0]])  # to the right of the arm
        out = np.array([n[0] * 0.66, n[1] * 0.66, -0.75])
        cup(np.array([x, y, 0]) + out * ar * 0.9 + np.array([n[0], n[1], 0]) * ar * 0.2, out, r * 1.14, gloss)
    pink = lambda t, right, front: mix(np.broadcast_to(np.array(srgb("#f4686a")), t.shape + (3,)).copy(), "#ffd9c4", 0.85 * step(-right * 0.7 + 0.2 * front, 0.25, 0.7))  # noqa: E731
    worm([(17.6, 14.0, 0, 2.5), (22.0, 14.2, -1, 2.9), (27.0, 13.4, -2, 3.1), (30.4, 10.3, -2, 2.9), (28.2, 7.6, -1.6, 2.3), (24.2, 7.6, -1.4, 2.0), (20.8, 9.8, -2, 1.7)],
         pink, h, 70, 30)
    puff([(20, 10.6), (23, 8), (28, 8), (30, 10.4), (27, 13), (22, 13.4)], "#5a1a22", 2.6, None, skin(0.5, 0.2), 0.3)
    worm([(17.9, 15.4, 0.4, 2.2), (17.3, 11.4, 0, 1.6), (18, 7.4, 0, 1.15), (20.4, 4.0, 0, 0.8), (24.2, 1.9, 0, 0.35)], "#f3b9ab", h, 40, 24)
    return finish(35, 123, 8)


CREATURES = {
    "rescueblade": {
        **{74 + f: (lambda f=f: shark(f)) for f in range(10)},
        103: lambda: gull(False), 104: lambda: gull(True), 105: lambda: feathers(105), 106: lambda: feathers(106), 196: whale,
    },
    "bermuda": {
        **{74 + f: (lambda f=f: marlin_jump(f)) for f in range(10)},
        191: bod_tail, 192: lambda: bod_arm(False), 193: bod_body, 194: lambda: bod_arm(True),
        195: lambda: bod_head("shut"), 196: lambda: bod_head("open"), 197: lambda: bod_head("lips"),
        318: squid, 319: pupil, **{320 + f: (lambda f=f: tentacle(f)) for f in range(10)},
        **{370 + f: (lambda f=f: marlin_side(f)) for f in range(10)},
    },
}

if __name__ == "__main__":
    rv.VEHICLES = CREATURES
    if "--game" in sys.argv:
        i = sys.argv.index("--game")
        rv.VEHICLES = {sys.argv[i + 1]: CREATURES[sys.argv[i + 1]]}
        del sys.argv[i : i + 2]
    rv.main()
