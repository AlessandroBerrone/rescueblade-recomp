"""Renders the HD frames of the mission vehicles of both games, for the "Graphics: HD" set:
cargo ship and spray, liner, catamaran, DECON 01 and its hatch, nuclear submarine and
warhead, life raft and lifeboat, yellow and black helicopters, weather balloon, the UFOs with
their seat, dome and gun, the player's submarine and the Avenger wrecks.

Every vehicle is rebuilt from measurements taken on the original bitmap (see
scripts/vehicle_kit.py: parts are placed in original pixels), so size, registration point and
collisions stay those of the original, while hulls, lettering, windows and rigging come out
sharp. Frames carry their own transparency (hd.json "alpha": true).

Run it after scripts/upscale_hd_assets.py, which would overwrite these files.

Fonts: scripts/fonts (SIL OFL).
Needs: pip install bpy pillow numpy
Run from the repository root:
  python scripts/render_vehicles.py [--only NUMBER ...] [--samples N] [--preview FILE]
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vehicle_kit import *  # noqa: E402,F401,F403

ROOT = Path(__file__).resolve().parent.parent
SAMPLES = 64


# ---------------------------------------------------------------- ships

def windows(xs, y0, y1, w, d, mat):
    for x in xs:
        decal(rect(x, y0, x + w, y1, d - 0.25, d + 0.5, mat))


def liner():
    """Bermuda 3:206: the abandoned liner, white with a black boot and soot from a fire."""
    light()
    soot = [(105, 72, 26, 0.95), (150, 78, 32, 0.9), (205, 78, 42, 1), (245, 80, 30, 1), (90, 66, 18, 0.8),
            (170, 112, 34, 0.7), (120, 112, 30, 0.5), (225, 100, 34, 0.75), (270, 92, 22, 0.9)]
    hull = paint("#eef0e6", 0.4, dirt=0.35, soot=soot, grain=14,
                 bands=[(80, "#f1f1e6"), (105.3, "#1c2a2c"), (107, "#d5e6e2"), (124.6, "#23282a")])
    white = paint("#f3f1e4", 0.45, dirt=0.3, soot=soot, grain=12)
    roof = paint("#b9b8a0", 0.6, dirt=0.4, soot=soot)
    dark = glass("#141a1c")
    black = paint("#1d2022", 0.5)
    funnel = paint("#f3f1e4", 0.4, dirt=0.3, soot=soot, bands=[(43, "#f4f2e6"), (56, "#1a1c1e"), (66.5, "#f0eee0")])
    # hull: straight sheer line aft, rising to the raked bow
    loft([(0.2, 96, 112, 6), (4, 95, 119, 12), (10, 94.5, 126, 16), (20, 94, 133, 19), (40, 94, 135, 21), (290, 94, 135, 21),
          (312, 92.6, 133.5, 15), (319, 92, 132.5, 11), (321.5, 91.8, 124, 9), (330, 91, 109, 6), (340, 90, 98.5, 3), (349.5, 89, 90, 0.6)],
         hull, exp=7, smooth=False)
    plate([(284, 86.5), (349.5, 89), (348, 90.5), (290, 94), (281, 95)], -14, 14, white)
    plate([(270, 95), (281, 86), (285, 86.3), (291, 94), (289, 97), (272, 97)], -14.4, 14, black, 0.5)
    # terraces aft and the superstructure
    for x0, x1, y0, y1, hd in ((25, 262, 89, 97, 19.5), (54, 258, 78.5, 90, 18), (116, 262, 67, 80, 17), (178, 250, 61, 68, 15)):
        rect(x0, y0, x1, y1, -hd, hd, white, 1.6)
        rect(x0 - 0.6, y0 - 0.7, x1 + 0.6, y0 + 0.5, -hd - 0.7, hd, roof, 0.3)
    loft([(66, 246, 262, 15), (72, 246, 264.5, 16.5), (80, 246, 267, 18), (90, 246, 270, 19.4), (97, 246, 276, 19.6)], white, exp=5, axis="y")
    plate([(256, 79), (267, 79.5), (276, 96.5), (268, 96.5)], -19.9, 19, black, 0.4)
    # the wing of the bridge, like a hat on top
    loft([(56, 178, 250, 15), (58, 174, 253.5, 18), (61, 175, 253.5, 18), (63, 181, 248, 14)], paint("#dad8c2", 0.45, dirt=0.25), exp=6, axis="y")
    # windows
    windows(np.arange(229, 246, 3.4), 63.6, 67, 2.4, -15, dark)
    for a, n in ((143, 5), (166, 5), (189, 5), (211, 5), (232.5, 5)):
        windows(a + np.arange(n) * 3.6, 71.5, 75.6, 2.5, -17, dark)
    for a, n in ((105, 5), (127, 5), (150, 5), (172, 5), (195, 5), (218, 5), (240, 4)):
        windows(a + np.arange(n) * 3.5, 81.6, 84.4, 2.3, -18, dark)
    for a, n in ((70, 4), (92, 4), (114, 4), (137, 4), (159, 4), (181, 5), (203, 5), (226, 5), (248, 4)):
        windows(a + np.arange(n) * 4.2, 92, 96.4, 2.8, -19.5, dark)
    for y in (102.4, 112.4):
        for a, b in ((46, 92), (113, 160), (180, 226), (247, 293)):
            for x in np.arange(a, b, 4.1):
                decal(disc(x, y, -21.2, 0.75, dark, thick=0.4))
        for x0, x1 in ((1.8, 2.8), (4, 5.6), (8, 14), (17, 27), (31, 39.5)):
            y1 = y - 2.3 + (0.6 if x0 < 6 else 0)
            decal(rect(x0, y1, x1, y + (1.4 if y < 105 else 2), -21.5, -21, dark))
    # lifeboats on their davits
    boat, tarp = paint("#d9dbd4", 0.4, dirt=0.3), paint("#8e9490", 0.7, dirt=0.3)
    for x in (76, 107, 138, 165, 191, 222):
        loft([(x, 85, 86.6, 1), (x + 3, 84.8, 89.6, 2.6), (x + 12, 84.8, 90.2, 3), (x + 21, 84.8, 89.6, 2.6), (x + 24, 85, 86.6, 1)], boat, exp=2.6, d=-22)
        loft([(x + 1, 84.4, 85.8, 1), (x + 12, 83, 86, 2.6), (x + 23, 84.4, 85.8, 1)], tarp, d=-22)
        for q in (x + 3, x + 21):
            tube([(q, 90, -19), (q, 82, -20), (q, 81, -22)], 0.35, black)
    # raked funnels
    for x in (0, 47.2):
        loft([(43.5, 79.8 + x, 101 + x, 8), (45, 79 + x, 102.5 + x, 9), (56, 78.6 + x, 105.6 + x, 9.6), (67, 78 + x, 109.4 + x, 10), (78.6, 77.6 + x, 113.6 + x, 10.4)],
             funnel, exp=2.6, axis="y")
        rect(84 + x, 39.4, 93.5 + x, 44, -4, 4, black, 0.8)
    mast = paint("#e9ebe8", 0.4)
    tube([(61.3, 25, 0), (61.8, 40, 0)], 0.5, black, 0.6)
    tube([(61.6, 31, 0), (62.8, 78, 0)], 0.9, paint("#e9ebe8", 0.4, bands=[(30, "#e9ebe8"), (51, "#25292a"), (69, "#e9ebe8")]), 1.5)
    tube([(191.2, 2, 0), (192, 40, 0)], 0.6, mast, 1.1)
    plate([(191, 40), (193.6, 40), (194, 57), (188.5, 57)], -1.2, 1.2, mast, 0.4)
    tube([(333.4, 64, 0), (333.8, 91, 0)], 0.45, mast, 0.6)
    rail = paint("#cfd2cc", 0.5)
    for x0, x1, y in ((2, 25, 92.6), (27, 54, 86.6), (57, 78, 76.2)):
        tube([(x0, y, -15), (x1, y, -15)], 0.22, rail)
        for x in np.linspace(x0, x1, int((x1 - x0) / 3)):
            tube([(x, y, -15), (x, y + 2.4, -15)], 0.17, rail)
    return shoot(350, 136, 4, SAMPLES)


def decon():
    """Rescue Blade 3:192: DECON 01, the decontamination ship."""
    light(sky="#e2e4f2")
    c = "#77768f"
    hull = paint(c, 0.5, dirt=0.45, grain=16, bands=[(30, c), (81, "#24252b")])
    steel = paint(c, 0.5, dirt=0.4, grain=12)
    tower = paint(c, 0.5, dirt=0.35, bands=[(5, "#8a89a3"), (32, "#3a3b45"), (39, "#77768f")])
    dark, black = paint("#22232c", 0.55), glass("#0c0d12")
    line = paint("#4d4d60", 0.6)
    loft([(-0.5, 45.3, 61, 14), (5, 45.3, 73, 17), (9, 45.3, 86.4, 19), (30, 45.3, 87.6, 21), (165, 45.3, 88.4, 21), (170, 45.3, 88.4, 21),
          (225, 45.3, 87, 17), (235, 45, 86.4, 13), (238.6, 44.5, 86, 11), (239.4, 44.5, 62, 10), (248, 40, 48.6, 5), (255.5, 36.3, 38, 0.8)],
         hull, exp=8, smooth=False)
    # raised forecastle with its bulwark
    loft([(166, 43, 47, 19.6), (171, 36.2, 47, 20.4), (225, 36.2, 47, 17), (240, 36.2, 50, 10.6), (255.5, 36, 37.6, 0.8)], hull, exp=8, smooth=False)
    plate([(171, 35.4), (256, 35.8), (252, 39), (172, 39)], -20.8, -20.5, dark)
    rect(75, 43.6, 156, 45.6, -19, 19, dark)
    # deckhouse: funnels, bridge and radio room
    for x in (0, 18):
        loft([(2.4, 7.5 + x, 19.5 + x, 6), (4, 6.8 + x, 20.6 + x, 6.6), (12, 7.8 + x, 21 + x, 6.6), (25, 10 + x, 21.6 + x, 6.6), (42, 13 + x, 22 + x, 6.6)],
             paint(c, 0.45, dirt=0.4, bands=[(1, "#191a22"), (6.6, "#9493ad")]), exp=2.6, axis="y", d=4)
    loft([(13.4, 21, 52, 13), (20, 19.5, 53, 14), (31, 17, 53.5, 15), (46, 14, 53.5, 16)], tower, exp=9, axis="y", smooth=False)
    rect(18.6, 12.8, 53.8, 14.4, -14.6, 14, paint("#9a99b2", 0.5), 0.4)
    windows((21.8, 29.4, 37, 44.6), 16.2, 20, 4.2, -14.2, black)
    rect(53, 34, 74.5, 46, -15, 15, steel, 0.7)
    rect(50.5, 38, 72, 46, -16.4, 16, steel, 0.6)
    rect(53, 23.4, 68.6, 35, -10, 10, tower, 0.6)
    windows(np.arange(55, 67, 3), 24.3, 26, 1.7, -10, black)
    for x, y0, y1 in ((44.3, 2, 14), (47.8, 2, 14), (60.4, -1, 24), (64.2, 7, 24)):
        tube([(x, y0, -3), (x, y1, -3)], 0.45, dark, 0.7)
    tube([(231, 13, 0), (231, 37, 0)], 0.5, dark, 0.8)
    rect(229.6, 16, 231.4, 18.6, -0.5, 0.5, dark, 0.2)
    # the open hold cover
    plate([(96, 31.4), (129.6, 31.4), (134.5, 46), (103, 46)], -6, -4, dark, 0.4)
    for x in np.arange(101, 130, 5.4):
        tube([(x, 32.4, -6.2), (x + 4.4, 45, -6.2)], 0.3, line)
    # plating, portholes, hawse holes
    for y in (57.4, 69.4, 80):
        decal(rect(6 if y < 65 else 9, y, 236, y + 0.35, -21.4, -21, line))
    for i, x in enumerate(range(8, 232, 14)):
        decal(tube([(x, 47, -21.05), (x, 57.4, -21.05)], 0.16, line))
        decal(tube([(x + 7, 57.4, -21.05), (x + 7, 69.4, -21.05)], 0.16, line))
        decal(tube([(x + 2, 69.4, -21.05), (x + 2, 80, -21.05)], 0.16, line))
    for x in (17, 35, 53.5, 72.5, 91.5, 110.5, 129.5):
        ring(x, 55, -21, 1.8, 0.5, steel)
        disc(x, 55, -21, 1.6, black)
    for x in (174, 183, 212.5, 237):
        decal(rect(x - 1.8, 39.6, x + 1.8, 41.6, -21, -20.5, black))
    # radiation sign
    rect(136, 50.6, 161.5, 71, -21.8, -20, paint("#1b1b12", 0.5), 0.3)
    rect(136.8, 51.4, 160.7, 70.2, -22, -20, paint("#f2d40e", 0.4), 0.3)
    rect(136.8, 51.4, 160.7, 53.6, -22.2, -20, paint("#d2541a", 0.4), 0.2)
    ink = paint("#14130c", 0.5)
    cx, cy, r = 148.75, 62.3, 7
    disc(cx, cy, -22, 1.3, ink)
    for a in (-90, 30, 150):
        arc = [math.radians(a - 30 + 60 * i / 12) for i in range(13)]
        plate([(cx + q * math.cos(t), cy + q * math.sin(t)) for q, seq in ((r, arc), (2, arc[::-1])) for t in seq], -22.3, -22, ink)
    decal(text("DECON 01", 199.3, 57.6, -21.4, 11.5, paint("#14151c", 0.6), "ArchivoBlack-Regular.ttf", 54))
    decal(text("DECON 01", 198.7, 57, -21.6, 11.2, paint("#e9e9f2", 0.5), "ArchivoBlack-Regular.ttf", 53))
    return shoot(256, 90, 4, SAMPLES)


def decon_hatch():
    """Rescue Blade 3:193: the sliding cover of the DECON 01's hold."""
    light(sky="#e2e4f2")
    plate([(8, 4.8), (38.6, 4.8), (36.4, 11.4), (6.4, 11.4)], 0, 2, paint("#30313d", 0.5, dirt=0.3), 0.5)
    plate([(6.4, 11.2), (36.4, 11.2), (34.4, 18.8), (3.6, 18.8)], -2, 0, paint("#77768f", 0.45, dirt=0.3), 0.5)
    for y in (13.6, 16.2):
        tube([(6 - (y - 11) * 0.36, y, -2.1), (35.8 - (y - 11) * 0.26, y, -2.1)], 0.16, paint("#4d4d60"))
    return shoot(42, 22, 8, SAMPLES)


def nuclear_sub():
    """Rescue Blade 3:190: the surfaced nuclear submarine with three open missile tubes."""
    light(sky="#e4dcf0")
    c = "#5c5365"
    hull = paint(c, 0.5, dirt=0.4, grain=14, coat=0.1)
    sail = paint("#65586f", 0.5, dirt=0.35, grain=10)
    dark, hole = paint("#1d1922", 0.5), paint("#07060a", 0.8)
    seam = paint("#3b3244", 0.6)
    loft([(1.5, 97, 140, 8), (4, 90, 140, 14), (7, 83.4, 142, 18), (14, 81.6, 145, 21), (30, 78, 150, 26), (50, 74, 155, 31), (75, 69.6, 158, 35), (130, 67.3, 160, 38),
          (190, 65.4, 160, 38), (205, 66, 160, 38), (225, 70, 156, 35), (237, 73.6, 150, 31), (246, 84, 142, 24), (258, 100, 130, 12)], hull, exp=2.3)
    # rudder with the towed array pod
    plate([(15, 50), (29, 50), (30.4, 66), (31.6, 82), (13, 82)], -3, 3, sail, 1.2)
    rect(14.8, 51, 29.8, 63, -3.2, 3.2, dark, 1.2)
    loft([(10.6, 43, 50, 2), (13, 41, 51.6, 4.6), (20, 39, 51.8, 6), (28, 38.6, 52, 6.4), (33, 40.4, 51.8, 5.4), (36, 43.6, 49, 2)], paint("#776b84", 0.35, coat=0.4))
    # sail with its planing and masts
    loft([(47, 91, 124, 5), (49, 87.5, 127.5, 7.6), (57, 79, 130.5, 9), (71, 75, 133.4, 10)], sail, exp=4, axis="y")
    for y in (54.5, 61.5):
        tube([(82, y, -9.6), (104, y, -9.9), (129, y, -9.6)], 0.2, seam)
    windows((110, 114, 118, 122), 50.5, 52.4, 2.4, -8.9, hole)
    rect(118, 43.2, 126, 49, -4, 4, dark, 1.2)
    tube([(98.4, 2, 0), (98.4, 50, 0)], 0.55, dark, 0.8)
    tube([(107, 14, 0), (107, 50, 0)], 0.8, dark, 1.1)
    loft([(12, 106, 108, 1), (15, 104.4, 109, 2.3), (23, 104.2, 109.2, 2.4), (26, 106, 108, 1)], dark, axis="y")
    tube([(113.6, 0, 0), (113.6, 34, 0)], 0.6, paint("#a596b4", 0.3), 0.9)
    loft([(32, 112.4, 115, 1.2), (36, 111.8, 116, 2.2), (49, 111.4, 116.4, 2.5)], dark, axis="y")
    # missile tubes with their lids thrown back
    green = paint("#7fb39c", 0.35, dirt=0.2, coat=0.3)
    for x, y in ((143, 53.4), (163, 52.4), (182, 51.4)):
        revolve([(y, 5.6), (y + 1.2, 5.8), (y + 1.3, 5.3), (69, 5.3)], x + 5.6, green)
        revolve([(y - 0.1, 4.3), (y + 0.2, 4.3)], x + 5.6, hole)
        loft([(y + 2, x + 12, x + 16.6, 4.6), (y + 5, x + 11.2, x + 18.4, 5.6), (y + 12, x + 11.2, x + 18.6, 5.6), (y + 14, x + 12, x + 17.4, 4.4)], dark, axis="y", exp=3)
        ring(x + 14.8, y + 8, -5.2, 2.7, 0.45, sail)
    # flood ports and hull seams
    for x, y in ((56.5, 74.6), (70.5, 73.4), (88, 73), (106.5, 72.4), (126, 71.2), (147.4, 71), (170, 70.2), (186, 71.4)):
        decal(disc(x, y, -50, 1.5, hole, 1.2))
    for x in range(40, 232, 24):
        keys = [(t, *curve_at([(30, 78, 26), (75, 69.6, 35), (130, 67.3, 38), (205, 66, 38), (237, 73.6, 31)], np.array([x]))[0]) for t in (0,)][0]
        top, hd = keys[1], keys[2]
        pts = []
        for a in np.linspace(12, 60, 16):
            t = math.radians(a)
            half = (158 - top) / 2
            pts.append((x, top + half - half * math.cos(t) ** (2 / 2.3), -hd * math.sin(t) ** (2 / 2.3)))
        decal(tube(pts, 0.16, seam))
    for y, dd in ((81.5, 0), (90, 0)):
        pts = []
        for x in np.linspace(44, 232, 40):
            top, hd = curve_at([(30, 78, 26), (75, 69.6, 35), (130, 67.3, 38), (205, 66, 38), (237, 73.6, 31)], np.array([x]))[0]
            half = (158 - top) / 2
            q = 1 - (y - top) / half
            pts.append((x, y, -hd * max(0.0, 1 - q**2.3) ** (1 / 2.3)))
        decal(tube(pts, 0.16, seam))
    return shoot(256, 100, 4, SAMPLES)


def warhead():
    """Rescue Blade 3:191: the nose of the missile that peeps out of a tube."""
    light()
    revolve([(0, 1.2), (0.7, 1.8), (3, 3.1), (6, 4.5), (9, 5.3), (13.5, 5.45)], 5.5,
            paint("#3f7a4a", 0.35, coat=0.4, bands=[(-1, "#c33a2a"), (1.7, "#3f7a4a"), (10, "#15180f"), (11, "#3f7a4a")]), smooth=True)
    return shoot(11, 13, 8, SAMPLES)


def catamaran():
    """Bermuda 3:205: the abandoned catamaran, its sails scorched."""
    light()
    soot = [(60, 78, 20, 0.95), (85, 82, 20, 1), (70, 112, 34, 0.8), (95, 116, 16, 0.7)]
    cloth = paint("#efead0", 0.75, dirt=0.25, soot=soot, grain=10)
    shade = paint("#c9bd86", 0.8, dirt=0.25)
    hull = paint("#f2f1e4", 0.3, coat=0.3, dirt=0.25, soot=soot, bands=[(95, "#f2f0e2"), (117, "#d9ece6"), (123.2, "#2c5a5c"), (124, "#d6ebe2")])
    alloy, dark, blue = paint("#eef1f2", 0.3), glass("#0b1014"), paint("#1d6fb8", 0.5)
    seam = paint("#8f8a6a", 0.8)
    # mainsail: the leech folds back, so its edge is seen as a darker strip
    lee = [(3.5, 74), (8, 68), (14, 60), (27, 50), (40, 44.6), (60, 39.8), (75, 37), (92.5, 35)]
    fold = [(3.5, 74.4), (8, 70), (15, 64), (27, 56.6), (40, 52), (60, 48.6), (75, 47), (92.5, 45.6)]
    loft([(y, a, 74.8, 0.4 + 5 * math.sin(math.pi * min(1, (y - 3) / 90)) ** 0.7) for y, a in fold], cloth, axis="y", d=2)
    loft([(y, a, b + 1.4, 1.2) for (y, a), (_, b) in zip(lee, fold)], shade, axis="y", d=4)
    f = lambda y: float(np.interp(y, [q[0] for q in fold], [q[1] for q in fold]))
    for y0, y1 in ((15.4, 18.6), (28.6, 32), (45, 47.6), (61.6, 62.8), (77, 77.6)):
        decal(tube([(f(y0), y0, -8), (74.6, y1, -8)], 0.28, seam))
    rect(35, 91.8, 74, 93.6, -1.5, 1.5, blue, 0.5)
    tube([(31, 94.6, 0), (76, 94.8, 0)], 0.6, alloy)
    # mast, forestay and jib
    tube([(76.6, -1, 0), (76.6, 104, 0)], 1.15, alloy)
    tube([(76.8, 19, 0), (122, 109, 0)], 0.4, alloy)
    loft([(33, 83, 84, 0.3), (50, 80.4, 91, 2.2), (70, 77.4, 100.4, 3.4), (90, 74.8, 109, 3), (95, 74, 111, 1.6), (100.5, 100, 112.4, 0.6)], cloth, axis="y", d=-2, smooth=False)
    tube([(83.6, 32, -2), (112.8, 101, -2)], 0.35, paint("#3b3d38", 0.6))
    plate([(72, 96), (80, 96.6), (114.6, 102.6), (114.6, 105), (100, 103.4), (72, 99.4)], -3, -1, blue, 0.5)
    # hulls: the far one shows ahead of the near one
    loft([(96, 110, 119, 3), (116, 110, 121, 3), (120, 110, 119, 2), (125.8, 110, 111, 0.3)], hull, exp=4, d=20, smooth=False)
    loft([(1.2, 121, 129, 4), (2.6, 117.6, 129, 6), (8, 113, 130, 8), (14, 111.6, 130, 9), (100, 113, 130, 9), (112, 114.2, 130, 7), (119, 115, 129.6, 4.4), (120.6, 115.3, 122, 3.6), (127.8, 116, 117, 0.3)],
         hull, exp=5, smooth=False)
    # deck saloon
    loft([(5, 113.4, 116, 6), (9, 110, 116, 8), (14, 110, 116, 8.4), (18, 106.6, 116, 8.4), (22, 104.8, 116, 8.4), (40, 104.4, 116, 8.6), (43, 101.6, 116, 8.6), (47, 99.6, 116, 8.6),
          (55, 99.8, 116, 8.6), (66, 101.4, 116, 8.6), (78, 101.6, 116, 8.6), (86, 104.6, 116, 8.4), (93, 109, 116, 8), (110, 110, 116, 7), (121, 111, 116, 3)], hull, exp=5)
    decal(plate([(67.6, 110.2), (76, 109.6), (82, 108.2), (92, 108.2), (95.4, 110), (88, 111.6), (76, 113), (68, 113)], -10, -9.7, dark))
    for x in (32.4, 39.4, 53, 60):
        decal(rect(x - 1.5, 114.1, x + 1.5, 115.7, -10, -9.7, dark, 0.3))
    decal(rect(21, 106.6, 32, 107.6, -10, -9.7, paint("#4a4032", 0.6)))
    loft([(98.4, 67.6, 70.4, 1.3), (101, 67, 70.8, 1.7), (104.6, 67.4, 70.2, 1.3)], dark, axis="y", d=-6)
    disc(77.6, 101.6, -6, 1.6, alloy)
    for x0, y0, x1, y1 in ((8, 71, 12.4, 112), (22.6, 83, 22.4, 106), (27.4, 98, 27.6, 105)):
        tube([(x0, y0, 0), (x1, y1, 0)], 0.16, alloy, 0.34)
    for x in range(100, 122, 7):
        tube([(x, 111, 0), (x, 107.6, 0)], 0.16, alloy)
    tube([(94, 107.4, 0), (121, 108, 0)], 0.16, alloy)
    return shoot(128, 128, 4, SAMPLES)


# ---------------------------------------------------------------- helicopters and balloon

def yellow_copter(pose):
    """Rescue Blade 3:110-111: the yellow rescue helicopter, a Sea King."""
    light(energy=3.4)
    yellow = paint("#f7d312", 0.35, coat=0.4, dirt=0.12, grain=10)
    under = paint("#c79f10", 0.45, dirt=0.3)
    dark, black, grey = glass("#14181c"), paint("#17181a", 0.5), paint("#4b5052", 0.45)
    # fuselage, boat hull and tail boom
    loft([(9.4, 28, 31.6, 0.7), (11, 29, 34, 1.4), (15, 30.6, 36, 2.4), (24, 30.6, 38, 4), (34, 30, 40, 6), (46, 29, 41, 8), (56, 28.2, 43, 9.4), (72, 27.4, 44, 9.8), (82, 27.4, 44, 9.4),
          (89, 28.6, 43.4, 8), (94, 31.4, 41.8, 5.8), (97, 34, 39.6, 3.2), (98.2, 36, 37.8, 0.8)], yellow, exp=2.7)
    loft([(31.4, 40.6, 44.6, 4), (34, 39.6, 45.8, 5.6), (50, 40, 46, 7), (70, 40, 46, 7.4), (84, 40, 45.2, 6.6), (92, 40.4, 43.4, 4)], under, exp=2.6)
    # engine and gearbox fairing, intakes over the cockpit
    loft([(53.6, 26, 31, 3), (56, 24, 31, 4.6), (62, 21.8, 31, 6), (68, 20, 31, 6.6), (76, 20, 31, 6.6), (80, 22.4, 31, 6.2), (83, 25.4, 31, 5.6), (86, 28, 31, 4.6)], yellow, exp=2.8)
    decal(plate([(79.4, 23.4), (81.8, 24.6), (82.2, 27.4), (80, 27)], -12, -11.8, black))
    # cockpit glazing
    loft([(82.4, 28.6, 33, 8.2), (86, 28.3, 34, 8.4), (90, 29.4, 34.6, 7.8), (94, 32, 35, 6), (96.4, 34, 35.4, 3.6)], glass("#26343c"), exp=2.7)
    for pts in ([(86.8, 28.4), (88.4, 34.4)], [(91, 30.2), (92.4, 34.8)]):
        decal(tube([(x, y, -12) for x, y in pts], 0.32, yellow))
    decal(plate([(83.4, 29.6), (86, 29.4), (87.2, 33.6), (83.4, 33)], -11.8, -11.6, glass("#c9dde4")))
    # tail pylon and its rotor hub
    loft([(25.4, 7.4, 10.8, 0.8), (28, 8, 13, 1), (31.4, 9.6, 16.4, 1.3), (34, 11.4, 19, 1.4)], yellow, exp=3, axis="y")
    ball(9, 26.6, -1.6, 1.2, black)
    plate([(4, 28.4), (9.6, 27.4), (9.6, 28.8), (4.6, 29.4)], -1, 4, yellow, 0.3)
    # cargo door with its crewman's winch above, window, panel lines
    decal(rect(47.4, 30.4, 56, 40, -11, -10.8, paint("#0c0a10", 0.8)))
    decal(rect(50.6, 31.6, 54, 39.6, -11.2, -11, paint("#2b2850", 0.8)))
    decal(rect(46.6, 29.8, 56.8, 30.6, -11.4, -11.2, grey))
    loft([(23.6, 49.4, 51.6, 1), (25, 48, 53, 2), (28, 47.8, 52.6, 2), (30, 48.6, 51, 1.2)], grey, axis="y", d=-7)
    tube([(51, 26, -7), (56, 26.6, -6)], 0.7, grey)
    for x in (42.4, 73.4):
        w = 1.7 if x < 50 else 0.8
        decal(rect(x - w, 32.4, x + w, 36.2, -11.2, -11, dark, 0.4))
    line = paint("#a88a08", 0.6)
    for x in (37, 59, 71, 77):
        decal(tube([(x, 31, -11), (x, 40, -11)], 0.11, line))
    decal(tube([(57, 28, -11.4), (81, 28, -11.4)], 0.11, line))
    # roundels and lettering
    for x, y, r in ((60.6, 34.6, 2.7), (32, 34.6, 2)):
        decal(disc(x, y, -11.4, r, paint("#27417e", 0.5)))
        decal(disc(x, y, -11.6, r * 0.45, paint("#c8202c", 0.5)))
    decal(text("RESCUE", 22.4, 34.2, -11, 2.3, paint("#c8202c", 0.5), "Oswald[wght].ttf", 8.6))
    # sponson with the wheel bay, tail wheel, aerials
    loft([(59, 41, 43.6, 2), (62, 39.8, 44.8, 3), (74, 39.8, 44.8, 3), (77, 41, 43.6, 2)], under, d=-8, exp=2.6)
    for x, y, r in ((66.6, 43.6, 2.4), (71.4, 43.6, 2.4)):
        tube([(x, y, -11.4), (x, y, -9.4)], r, black)
        disc(x, y, -11.5, 1, grey)
    tube([(33.4, 44, 0), (32.4, 48, 0)], 0.6, grey)
    tube([(32.4, 48, -0.8), (32.4, 48, 0.8)], 1.8, black)
    plate([(54.4, 45), (57, 45), (56.4, 48), (55, 48)], -0.4, 0.4, grey, 0.2)
    tube([(32.4, 27, 0), (32.6, 31, 0)], 0.35, grey)
    # rotor head
    revolve([(17.2, 1.6), (18, 3.4), (19.4, 4), (20.4, 5.4)], 71, black)
    tube([(64, 18.4, 0), (78, 18.4, 0)], 0.7, black)
    img = shoot(128, 50, 8, SAMPLES)
    if pose == 0:
        rows = [(66, 18.2, 5, 10.6, 1.8, 4.2, 1, 0.72), (74, 18.4, 128.5, 18.2, 1.9, 3, 1, 0.85), (72.6, 17.8, 95, -3, 2.4, 13, 1, 0.42), (68, 19.2, 27, 25.8, 1.7, 2.8, 1, 0.72)]
        tail = [(10, 27, 1, 26.6, 1, 2.2, 1, 0.6), (10, 27, 11.6, 20.4, 1, 2, 1, 0.5), (10, 27, 17, 22.4, 1, 2, 1, 0.5), (10, 27, 16.4, 30, 1, 1.8, 0.9, 0.4)]
    else:
        rows = [(66, 19.6, 8, 19.4, 1.8, 3.2, 1, 0.72), (75, 18, 129, 7.8, 1.9, 4, 1, 0.78), (69, 17.8, 38, -1, 2.4, 11, 1, 0.42), (76, 19.8, 118, 24.6, 1.7, 2.8, 1, 0.72)]
        tail = [(10, 27, 1, 26.4, 1, 2.2, 1, 0.6), (10, 27, 13.6, 19.6, 1, 2, 1, 0.5), (10, 27, 18, 26, 1, 2, 1, 0.5), (10, 27, 8.4, 22, 1, 1.8, 0.9, 0.4)]
    # lit edge and white tips: the helicopter also flies in front of the black storm of level 5
    img = over(blades(128, 50, 8, tail, edge="#aeb6c2"), img)
    return over(blades(128, 50, 8, rows, edge="#c3cad4", tip="#f4f5f2"), img)


def black_copter(pose):
    """Rescue Blade 3:194-195: the black helicopter of the enemies, a Hughes 500."""
    light(energy=4, strength=1.1)
    black = paint("#20242c", 0.3, coat=0.6)
    grey = paint("#3a3f48", 0.4)
    red = paint("#a8161c", 0.4)
    loft([(30, 10.4, 15.4, 1.4), (32, 9.8, 18.6, 3.4), (36, 9.4, 22.4, 6), (41, 9, 24.8, 7.6), (47, 9, 25, 8), (52, 9.8, 24, 7.4), (56, 12.4, 21.4, 5), (58, 15, 18.8, 2.4), (58.8, 16.4, 17.6, 0.6)], black, exp=2.2)
    # bubble canopy and its frames
    loft([(43.6, 9.2, 21.6, 7.9), (47, 8.8, 21.8, 8.3), (52, 9.6, 21, 7.7), (56, 12.2, 20, 5.3), (58.2, 15, 18.4, 2.5)], glass("#1f7f88", 0.06, 0.12), exp=2.2)
    for x0, x1 in ((49.4, 50.6),):
        decal(tube([(x0, 9, -12), (x1, 15, -12), (x0, 22, -12)], 0.45, black))
    decal(tube([(44, 21.4, -12), (57, 20.4, -12)], 0.35, black))
    # red marking on the door
    decal(disc(39.2, 15.6, -12, 5, paint("#6d1013", 0.45), 5.4))
    decal(disc(39.2, 15.6, -12.2, 4.3, red, 4.7))
    # boom, T-tail and tail rotor
    tube([(33, 11.4, 0), (10, 11.6, 0), (6, 10.2, 0)], 1.7, black, 1)
    plate([(6, 7), (9, 7), (9.8, 17.6), (6.8, 17.6)], -0.4, 0.4, black, 0.2)
    plate([(0.4, 3.4), (3, 3.4), (5.4, 7.2), (12, 6.6), (12.4, 9), (2, 9)], -0.4, 0.4, black, 0.2)
    loft([(5.4, 38.6, 41.6, 1.4), (7, 38, 42.4, 2), (10, 35, 44.6, 3)], black, axis="y")
    for x in (39, 49.4):
        tube([(x, 23, -4), (x + 0.4, 28, -7)], 0.55, grey)
        tube([(x, 23, 4), (x + 0.4, 27, 7)], 0.45, grey)
    tube([(32.6, 28.4, -7), (53, 28.6, -7), (55.6, 27.4, -7)], 0.6, grey)
    tube([(35, 27.4, 7), (53, 27.6, 7)], 0.45, grey)
    img = shoot(70, 30, 8, SAMPLES)
    if pose == 0:
        rows = [(39, 5.4, 12, 6.4, 0.7, 2.4, 0.9, 0.2), (41, 5.2, 69.5, 2, 0.7, 3, 0.9, 0.15), (7.8, 11.4, 7.6, 5, 0.6, 1.4, 0.7, 0.2), (7.8, 11.4, 8, 18, 0.6, 1.4, 0.7, 0.2)]
    else:
        rows = [(39.6, 5, 21, -0.6, 0.8, 4, 0.9, 0.15), (41, 5.4, 58, 9, 0.6, 2, 0.8, 0.12), (7.8, 11.4, 13.4, 9.4, 0.6, 1.4, 0.7, 0.2), (7.8, 11.4, 2, 13.4, 0.6, 1.4, 0.7, 0.2)]
    return over(blades(70, 30, 8, rows), img)


def balloon():
    """Rescue Blade 3:189: the orange weather balloon, a small blimp with ribbed fins."""
    light(energy=3.6)
    orange = paint("#f26a12", 0.3, coat=0.5)
    seam = paint("#8c3204", 0.6)
    for x in (0,):
        for i, (dx, y) in enumerate(((0, 1.8), (0.6, 5), (1.8, 8))):
            tube([(3.6 + dx, y, 0), (17.6 + dx, y - 0.4, 0)], 2, orange)
        tube([(19.6, 3, 5), (20.6, 9, 5)], 2.2, orange)
        for y in (30, 33.4, 36.8):
            tube([(9.2, y, -1), (18.6, y - 0.2, -1)], 2, orange)
    body = [(2, 15, 21, 2), (3.4, 12, 24.6, 6), (7, 9.8, 28, 9), (12, 9, 29, 10), (20, 8, 29.8, 11), (32, 6.6, 31, 12), (42, 5.4, 32, 13), (48, 5.8, 31.8, 13), (54, 8.6, 29, 10.4), (57.6, 13, 24.6, 6), (59, 17, 20.6, 2)]
    loft(body, orange)
    for x in (20.6, 38):
        top, bot, hd = curve_at(body, np.array([x]))[0]
        pts = [(x + (0 if x > 30 else 2 * math.sin(a)), (top + bot) / 2 - (bot - top) / 2 * math.cos(a), -hd * math.sin(a) - 0.05) for a in np.linspace(0, math.pi, 30)]
        tube(pts, 0.22, seam)
    # rigging and the instrument line
    tube([(21, 17, -11.2), (28, 24, -10), (36.6, 31, -2)], 0.2, seam)
    tube([(36.6, 31, 0), (36.4, 41, 0)], 0.3, paint("#26292e", 0.5))
    return shoot(64, 40, 8, SAMPLES)


# ---------------------------------------------------------------- boats

def raft(front):
    """Rescue Blade 3:112-113: the two halves of the yellow life raft; survivors stand between
    the far wall (with the floor) and the near one."""
    light(energy=3.4)
    yellow = paint("#f6df1c", 0.35, coat=0.35, dirt=0.1)
    red, black = paint("#a3260f", 0.5), paint("#1c1b14", 0.6)
    if front:
        path = [(2.4, 9.4), (10, 11), (18, 12.6), (32, 12.8), (45, 12.6), (54, 11), (61.6, 9.2)]
        low = [(2.6, 14.4), (10, 16.8), (18, 19), (32, 19.6), (45, 19), (54, 16.8), (61.4, 14)]
        depth = [6, 2, -2, -4, -2, 2, 6]
        for pts, r in ((path, 3.3), (low, 4.1)):
            c = curve_at([(x, y, d) for (x, y), d in zip(pts, depth)], np.linspace(pts[0][0], pts[-1][0], 40))
            line = [(x, y, d) for x, (y, d) in zip(np.linspace(pts[0][0], pts[-1][0], 40), c)]
            tube(line, r, yellow)
            for q in (line[0], line[-1]):
                ball(*q, r, yellow)
        rope = [2.4, 13.4, 22.4, 32, 41.6, 49.4, 61.4]
        yy = lambda x: float(np.interp(x, [2, 18, 45, 62], [12, 15.6, 15.6, 11.8]))
        for a, b in zip(rope, rope[1:]):
            tube([(a + (b - a) * t, yy(a + (b - a) * t) + 1.7 * math.sin(math.pi * t), -8.4) for t in np.linspace(0, 1, 9)], 0.3, black)
        for x in rope[1:-1]:
            decal(rect(x - 1.1, yy(x) - 1.1, x + 1, yy(x) + 0.9, -9.4, -9, black, 0.4))
        # the red band that joins two sections
        for pts, r in ((path, 3.45), (low, 4.25)):
            y = float(np.interp(48.6, [p[0] for p in pts], [p[1] for p in pts]))
            tube([(47, y + 0.3, -1.4), (49.8, y - 0.3, -0.4)], r, red)
    else:
        path = [(7, 6), (12, 4.8), (20, 3.6), (32, 3), (44, 3.5), (53, 4.6), (58, 6)]
        low = [(7, 11), (12, 9.8), (20, 8.8), (32, 8.4), (44, 8.8), (53, 9.8), (58, 11)]
        depth = [0, 5, 9, 11, 9, 5, 0]
        plate([(9, 10), (56, 10), (59, 18.4), (54, 21.6), (45, 24), (20, 24), (10, 21.4), (5.6, 18.4)], 12, 13, paint("#e3bf14", 0.6, dirt=0.25), 0.4)
        for pts, r in ((low, 2.7), (path, 2.8)):
            c = curve_at([(x, y, d) for (x, y), d in zip(pts, depth)], np.linspace(pts[0][0], pts[-1][0], 40))
            line = [(x, y, d) for x, (y, d) in zip(np.linspace(pts[0][0], pts[-1][0], 40), c)]
            tube(line, r, yellow)
            for q in (line[0], line[-1]):
                ball(*q, r, yellow)
        for x in (27, 39.6, 52):
            tube([(x - 2, 5.6, 5), (x, 7.2, 5), (x + 2, 5.6, 5)], 0.35, black)
        for y, r in ((3.6, 2.95), (8.9, 2.85)):
            tube([(21.4, y + 0.1, 9.2), (24, y - 0.2, 9.8)], r, red)
        for x0, x1 in ((3.4, 6), (61, 58.4)):
            tube([(x0, 8.6, 0), (x1, 6.6, 0)], 0.35, black)
            tube([(x0, 8.6, 0), (x1, 10.6, 0)], 0.35, black)
    return shoot(64, 25, 8, SAMPLES)


def lifeboat(front):
    """Rescue Blade 3:118-119: the far side (inside, with its benches) and the near side of
    the white lifeboat."""
    light()
    white, orange = paint("#f4f3ef", 0.4, coat=0.2, dirt=0.15), paint("#e0521a", 0.45)
    grey, dark = paint("#9b9ba0", 0.5), paint("#5a2a20", 0.6)
    if front:
        top = [(0, 2.4), (6, 4.4), (16, 6), (32, 6.4), (48, 6), (58, 4.2), (64, 1.8)]
        bot = [(0, 9.6), (6, 13), (16, 16), (32, 17.2), (48, 16), (58, 12.8), (64, 9)]
        keys = [(x, a, b, 3 + 7 * math.sin(math.pi * (x + 4) / 72)) for (x, a), (_, b) in zip(top, bot)]
        c = paint("#c9c9cf", 0.4, coat=0.2, dirt=0.25)
        loft(keys, white, exp=3.4)
        xs = np.linspace(-0.4, 64.4, 40)
        t = curve_at(keys, xs)
        tube([(x, a + 0.5, -hd - 0.2) for x, (a, b, hd) in zip(xs, t)], 1.25, orange)
        for k, m in ((0.45, grey), (0.68, grey)):
            tube([(x, a + (b - a) * k, -hd * 0.97 - 0.3) for x, (a, b, hd) in zip(xs, t)], 0.3, m)
        decal(plate([(x, a + (b - a) * 0.8) for x, (a, b, _) in zip(xs, t)] + [(x, b - 0.1) for x, (a, b, _) in zip(xs[::-1], t[::-1])], -14, -13.8, c))
        for x in (3, 14, 26.6, 39.6, 50, 61):
            y = float(curve_at(keys, np.array([x]))[0][0])
            tube([(x - 1.6, y + 1.2, -12), (x, y + 2.4, -12), (x + 1.6, y + 1.2, -12)], 0.3, dark)
    else:
        keys = [(-0.5, 2, 9, 1), (6, 2, 12, 1.4), (16, 2, 14, 1.8), (32, 2, 15, 2), (48, 2, 14.2, 1.8), (58, 2, 12, 1.4), (64.5, 2, 9, 1)]
        loft(keys, white, exp=4)
        tube([(-0.5, 1.4, -1), (32, 2.6, -2), (64.5, 1.4, -1)], 1, orange)
        for x in (16.4, 30.4, 42.4):
            plate([(x, 5), (x + 6.4, 5), (x + 7.6, 11.6), (x + 3, 11.6), (x + 2.4, 7.6), (x, 7.6)], -4, -1, dark, 0.5)
            rect(x - 0.6, 4.3, x + 6.6, 5.4, -5, 0, paint("#b98d5a", 0.6), 0.3)
        for y in (3.6, 9.4, 12):
            decal(tube([(2, y, -6), (62, y, -6)], 0.13, grey))
    return shoot(64, 18, 8, SAMPLES)


# ---------------------------------------------------------------- flying saucers

UFO_SKY = dict(sun=(-0.3, -0.8, 0.7), energy=1.6, sky="#c9d4dc", horizon="#6f6880", ground="#3a2438", strength=0.8)


def ufo_light(**changes):
    """Cold light from the left and violet from the right, as on the originals."""
    light(**{**UFO_SKY, **changes})
    tint((-1, -0.5, 0.5), "#a8ffee", 1.3)
    tint((1, -0.5, 0.4), "#c080ff", 1.5)


def ufo():
    """Bermuda 3:170: the saucer that kidnaps the cable guy, open on top for its pilot."""
    ufo_light()
    metal = paint("#c9c7d6", 0.3, metal=0.55)
    dark = paint("#2b2632", 0.35, metal=0.7)
    revolve([(5.6, 23), (7, 28), (10, 35), (12.6, 38.6), (16, 42.6), (19.4, 45), (20.6, 45.2), (21.6, 43.6), (22.4, 40)], 46, metal, smooth=True)
    for y, r in ((9.4, 34), (13.4, 39.8), (18, 44.2)):
        ring(46, y, 0, r, 0.22, dark, "z")
    revolve([(21.6, 38), (24, 23.5), (27, 20.5), (30.6, 15), (32.6, 12.6)], 46, metal)
    ring(46, 22.4, 0, 33, 0.7, dark, "z")
    ring(46, 4.4, 0, 17, 2.7, metal, "z")
    ring(46, 6.4, 0, 17.4, 1.9, dark, "z")
    for x in (36.6, 55):
        ball(x, 1.4, -16, 1.3, metal)
    green = glow("#10d622", 0.65)
    lamp = glow("#ffffff", 2.5)
    for x, y, d, r in ((14.4, 23.4, -12, 6.4), (77.6, 23.4, -12, 6.4)):
        ball(x, y, d, r, green, (1, 1, 0.9))
        ring(x, 22.2, d, 6.6, 0.8, dark, "z")
    ball(46, 26.6, -17, 8.8, green, (1, 0.8, 0.62))
    ring(46, 26.6, -19, 9.2, 0.8, dark, "y").scale = (1, 1, 0.64)
    for x, y, d in ((14, 12.4, -20), (30, 12.8, -36), (46, 14, -41), (62, 12.8, -36), (78, 12.4, -20)):
        ball(x, y, d, 1.7, lamp)
    img = shoot(92, 33, 8, SAMPLES)
    w = "#ffffff"
    return bloom(img, [(14, 12.4, 5, w, 0.7), (30, 12.8, 5.4, w, 0.7), (46, 14, 5, w, 0.7), (62, 12.8, 5.4, w, 0.7), (78, 12.4, 5, w, 0.7),
                       (46, 26.6, 13, "#38ff4c", 0.4), (12.6, 25, 4, "#c8ffd0", 0.6), (43, 24, 5, "#d8ffdc", 0.6), (76, 25, 4, "#c8ffd0", 0.6)], 8) * mask(img)


def mask(img):
    """Keeps a glow inside the drawn shape: 1 for the colours, the shape's own alpha limit."""
    m = np.ones_like(img)
    m[..., 3] = (img[..., 3] > 0.004).astype(np.float32) * np.maximum(img[..., 3], 0)
    return m


def mothership():
    """Bermuda 3:187: the big saucer, seen from below its rim."""
    ufo_light(ground="#a02c68")
    metal = paint("#c9c7d6", 0.3, metal=0.55)
    dark = paint("#38202f", 0.35, metal=0.7)
    pink = paint("#c93a80", 0.3, metal=0.75)
    revolve([(-3, 26), (1, 40), (6, 53), (9.6, 61), (14, 70), (20, 76.6), (24.4, 79.4), (25.6, 79.4), (26.4, 77)], 80, metal, smooth=True)
    for y, r in ((3, 45.6), (10, 62.2), (16.4, 73.6)):
        ring(80, y, 0, r, 0.22, dark, "z")
    revolve([(16, 58), (24.4, 74), (26.4, 76), (32, 62), (36, 44)], 80, pink, smooth=False)
    revolve([(35, 39), (39, 38), (39.4, 34.5), (43, 32), (43.4, 29), (47.6, 25)], 80, dark)
    revolve([(40.4, 34), (41.4, 34.6), (42, 33.4)], 80, metal)
    revolve([(46, 27), (48.4, 24.6)], 80, pink)
    green, lamp = glow("#10d622", 0.65), glow("#ffffff", 2.5)
    for x in (25.4, 134.6):
        ball(x, 31.6, -24, 12, green, (1, 1, 0.96))
        ring(x, 30, -24, 12.2, 1.1, dark, "z")
    ball(80, 29, -70, 15, green, (1, 0.6, 0.62))
    ring(80, 29, -76, 15.4, 1.3, metal, "y").scale = (1, 1, 0.64)
    for x, y, d in ((26, 9, -40), (48, 4, -50), (80, 4, -60), (112, 4, -50), (134, 9, -40)):
        ball(x, y, d, 2.4, lamp)
    for x in (50, 110):
        ball(x, 21, -76, 8.6, lamp, (1, 0.4, 0.9))
        ring(x, 21, -80, 8.8, 0.9, metal, "y").scale = (1, 1, 0.9)
    img = shoot(160, 50, 6, SAMPLES)
    w = "#ffffff"
    return bloom(img, [(26, 9, 7, w, 0.7), (48, 4, 9, w, 0.8), (80, 4, 9, w, 0.8), (112, 4, 9, w, 0.8), (134, 9, 7, w, 0.7), (50, 21, 17, w, 0.7), (110, 21, 17, w, 0.7),
                       (80, 29, 24, "#38ff4c", 0.45), (74, 25, 8, "#d8ffdc", 0.6), (21, 34, 6, "#c8ffd0", 0.6), (130, 34, 6, "#c8ffd0", 0.6)], 6) * mask(img)


def seat():
    """Bermuda 3:172: the pilot's padded chair with its two joysticks."""
    light(energy=3.4)
    pad, edge = paint("#c22a6e", 0.4, coat=0.3), paint("#7d1746", 0.45)
    steel, knob = paint("#6c6f76", 0.3, metal=0.8), paint("#c98a9a", 0.3, coat=0.5)
    rect(8.6, 3, 19, 13, 0, 3, edge, 1.2)
    rect(6.2, 12.4, 22, 31, 0, 4, edge, 1.6)
    for y in np.arange(4.6, 12, 2.4):
        tube([(10, y, -0.4), (17.6, y, -0.4)], 1.15, pad)
    for y in np.arange(14.4, 31, 2.7):
        tube([(8.4, y, -0.8), (19.8, y, -0.8)], 1.35, pad)
    for x in (2.8, 25.2):
        tube([(x, 23, -2), (x, 31, -2)], 0.7, steel)
        ball(x, 22.2, -2, 2.1, knob)
        ring(x, 24, -2, 1.1, 0.5, steel, "z")
    return shoot(28, 30, 8, SAMPLES)


def dome():
    """Bermuda 3:173: the glass dome over the pilot, a translucent bell with a bright rim."""
    return glass_bell(lambda x, y: np.ones_like(x))


def broken_dome():
    """Bermuda 3:186: what is left of the dome once it is shot: a ring of shards."""
    xs = [0, 1, 3, 5, 6, 7.4, 8.6, 9.4, 11, 13, 16.4, 19, 21.6, 23.4, 25.4, 27, 28.4, 29.6, 30.8, 32, 33]
    ys = [0, 0, 7, 9, 9.6, 8, 0, 6, 11, 8.6, 1.6, 7, 10.8, 9, 0, 8, 10.4, 7, 0, 5, 6]
    return glass_bell(lambda x, y: np.clip((y - np.interp(x, xs, ys)) * 2.5, 0, 1), shift=20, bottom=32.4, h=19, edge=lambda x, y: np.abs(y - np.interp(x, xs, ys)))


def glass_bell(keep, shift=0.0, bottom=32.4, h=40, edge=None):
    s, ss = 8, 2
    yy, xx = np.mgrid[0 : h * s * ss, 0 : 33 * s * ss].astype(np.float32)
    xx, yy = (xx + 0.5) / (s * ss), (yy + 0.5) / (s * ss)
    y = yy + shift
    # distance inside the bell: a half circle on straight walls
    q = np.where(y < 16.5, 16.2 - np.hypot(xx - 16.5, y - 16.5), 16.2 - np.abs(xx - 16.5))
    inside = np.clip(q * 4, 0, 1) * np.clip((bottom - y) * 4, 0, 1) * keep(xx, yy)
    rim = np.exp(-((q - 0.7) / 0.7) ** 2)
    fres = np.clip(1 - q / 7, 0, 1) ** 2
    a = 0.2 + 0.45 * fres + 0.5 * rim + 0.4 * np.exp(-((bottom - y - 0.6) / 0.6) ** 2)
    if edge is not None:
        a = a + 0.3 + 0.5 * np.exp(-(edge(xx, yy) / 0.6) ** 2)
    # two window reflections
    r = np.hypot(xx - 16.5, y - 17.5)
    ang = np.degrees(np.arctan2(17.5 - y, xx - 16.5))
    hi = np.exp(-((r - 12) / 1.3) ** 4) * np.clip((ang - 112) / 6, 0, 1) * np.clip((158 - ang) / 6, 0, 1)
    hi = np.maximum(hi, 0.6 * np.exp(-((r - 12.6) / 0.6) ** 4) * np.clip((ang - 28) / 6, 0, 1) * np.clip((62 - ang) / 6, 0, 1))
    a = np.clip(a + 0.7 * hi, 0, 0.95) * inside
    white = np.clip(0.25 + 0.9 * rim + hi + (0.4 if edge is not None else 0), 0, 1)[..., None]
    rgb = np.array([0.55, 0.9, 0.82], np.float32) * (1 - white) + np.array([0.95, 1, 0.99], np.float32) * white
    big = np.concatenate([rgb * a[..., None], a[..., None]], -1)
    small = big.reshape(h * s, ss, 33 * s, ss, 4).mean((1, 3))
    small[..., :3] = np.divide(small[..., :3], small[..., 3:], out=np.zeros_like(small[..., :3]), where=small[..., 3:] > 1e-4)
    return small


def ufo_gun():
    """Bermuda 3:208: the saucer's gun, a chrome ball turret with its barrel to the left."""
    ufo_light()
    metal, dark = paint("#c4c2d2", 0.2, metal=0.8), paint("#4a4654", 0.35, metal=0.7)
    loft([(28, 6, 12, 3), (29, 3, 15.6, 6.3), (32, 0.9, 17.8, 8.4), (37, -0.2, 18.8, 9.5), (42, 1.2, 17.6, 8.2), (46, 4.4, 14, 4.8), (48.4, 8, 10.6, 1.3)], metal)
    ring(30.4, 9.3, 0, 7.4, 0.8, dark, "x")
    tube([(12, 9.4, 0), (30, 9.4, 0)], 1.5, dark)
    for x in (15, 18, 21):
        ring(x, 9.4, 0, 1.6, 0.45, metal, "x")
    loft([(0, 7.6, 11.4, 1.9), (1.6, 6.8, 12.4, 2.8), (8, 5.4, 13.6, 4), (11, 6.2, 12.8, 3.3), (13, 7.8, 11, 1.6)], metal)
    ring(1, 9.5, 0, 2, 0.5, dark, "x")
    ring(6, 9.5, 0, 3.7, 0.35, dark, "x")
    lamp = glow("#f4fff0", 2)
    ball(34, 9.4, -9, 2.6, lamp, (1, 0.5, 1))
    return bloom(img := shoot(50, 19, 8, SAMPLES), [(34, 9.4, 6, "#f4fff0", 0.7)], 8) * mask(img)


# ---------------------------------------------------------------- the player's submarine

SUB_TURN = [0, 10, 20, 30, 40, 50, 60, 70, 80, 90, 99, 108, 117, 126, 135, 144, 153, 162, 171, 180]


def submarine(turn, tilt=3.0, w=90, h=45, k=1.0, at=(45, 25.9), scale=8):
    """Bermuda 3:348-367 and 3:209: a brass bathyscaphe with a glass nose, turned by `turn`
    degrees: 0 = nose to the right, 90 = towards the camera."""
    light(sun=(-0.5, -0.65, 0.7), energy=3.2, sky="#dfe6d0", horizon="#8f9a78", ground="#4c3320", strength=0.8)
    brass = paint("#a08438", 0.34, metal=0.55, coat=0.2, dirt=0.5, grain=9, local=True)
    deep = paint("#6e4f1f", 0.42, metal=0.5, dirt=0.4, local=True)
    dark, teal = paint("#1a140c", 0.6), paint("#4c9a8c", 0.35)
    cyan = paint("#1fa3ad", 0.3, coat=0.4)
    glow_c = cyan.node_tree.nodes["Principled BSDF"]
    glow_c.inputs["Emission Color"].default_value = (*srgb("#1fa3ad"), 1)
    glow_c.inputs["Emission Strength"].default_value = 0.15
    port, lamp, bulb = glass("#2fb4ae", lit=0.25), glow("#fffbe0", 3), glow("#ffeec0", 2.2)
    # tail: propeller guard and cross-shaped rudder
    loft([(1, 24, 28.6, 2.3), (3, 20.4, 32.2, 5.8), (8, 18.6, 34, 7.6), (13, 19.6, 33, 6.6), (17, 20.6, 32, 5.6), (22, 18, 34.6, 8)], brass)
    plate([(7.4, 10), (13, 10), (14, 26), (13, 42), (7.4, 42), (6.6, 26)], -0.6, 0.6, deep, 0.4)
    foil([(-16, 7.4, 13, 26.4, 0.7), (16, 7.4, 13, 26.4, 0.7)], deep)
    for a in (45, 135, 225, 315):
        t = math.radians(a)
        ball(9, 26.3 - 6.4 * math.sin(t), 6.4 * math.cos(t), 1.8, dark, (1.4, 1, 1))
    # hull, thickening towards the nose
    loft([(20, 17.6, 35, 8.6), (26, 16.6, 36.2, 9.8), (40, 15.4, 38, 11.4), (56, 13.8, 40, 13.2), (62, 12.6, 41.4, 14.4), (74, 11.6, 43, 15.8)], brass)
    # cyan collar with its row of lamps, and the air intake on top
    loft([(18.6, 16.4, 35.6, 9.6), (20.4, 15.2, 36.6, 10.8), (27, 15, 36.8, 11), (30, 15.6, 36.6, 10.6)], cyan)
    loft([(20.4, 15.4, 20, 2), (23, 11.8, 20, 4.4), (27, 11.6, 20, 4.8), (31, 14.6, 20, 3)], cyan)
    # collars
    for x, r, m in ((62, 14.7, 1.3), (74, 16, 1.1)):
        ring(x, 27.2, 0, r, m, brass, "x")
    for x, r, n in ((20.6, 10.9, 28), (62.6, 15.6, 32)):
        for i in range(n):
            t = 2 * math.pi * i / n
            ball(x, (26.2 if x < 30 else 27.2) - r * math.cos(t), r * math.sin(t), 0.62 if x < 30 else 0.72, bulb)
    # three big portholes a side
    for x, hd in ((34, 10.4), (43.6, 11.4), (53.4, 12.6)):
        for side in (-1, 1):
            tube([(x, 26.8, side * (hd - 3)), (x, 26.8, side * (hd + 0.8))], 4.3, brass)
            ring(x, 26.8, side * (hd + 0.9), 3.4, 1, brass, "y")
            tube([(x, 26.8, side * hd), (x, 26.8, side * (hd + 1))], 2.5, port)
    # rub rail and keel box
    for side in (-1, 1):
        tube([(30, 33.4, side * 8.8), (46, 34.8, side * 9.7), (60, 35.8, side * 11.4), (73, 37, side * 13)], 0.7, teal)
        for x in (67, 70.4):
            ball(x, 25.4, side * 15.1, 0.9, port)
    rect(36.6, 36, 54.6, 41, -5, 5, deep, 0.8)
    # conning tower: stacked rings with little windows, on a ribbed base
    for y, r in ((15.4, 11.4), (16.8, 11.8), (18.2, 12)):
        ring(50.6, y, 0, r - 1, 0.55, dark, "z")
    revolve([(9.6, 9.6), (10.4, 10.4), (17, 11), (20, 11)], 50.6, brass)
    revolve([(6.6, 7), (7.2, 7.8), (9.4, 8.2), (9.8, 9.8), (10.6, 9.8)], 50.6, deep)
    loft([(2.4, 47.4, 53.8, 3.2), (3.6, 45.6, 55.6, 5), (5.4, 44.2, 57, 6.4), (7.4, 43.4, 57.8, 7.2)], brass, axis="y")
    tube([(50.6, 1.8, 0), (50.6, 3.4, 0)], 1.1, deep)
    for i in range(10):
        t = 2 * math.pi * (i + 0.5) / 10
        x, d = 50.6 + 10.6 * math.sin(t), -10.6 * math.cos(t)
        ball(x, 13.4, d, 1.7, brass)
        ball(50.6 + 11.4 * math.sin(t), 13.4, -11.4 * math.cos(t), 1.2, port)
    # glass nose: bright above the waist, dark below, held by brass bands
    top = glass("#0f9298", 0.05, lit=0.22)
    low = glass("#0b3a3c", 0.08)
    for mat, a0, a1 in ((top, 0, 0.5), (low, 0.5, 1)):
        bm = bmesh.new()
        rows = []
        for i in range(17):
            v = math.pi * (a0 + (a1 - a0) * i / 16)
            rows.append([bm.verts.new(V(74 + 15 * math.sin(v) * math.cos(u), 27.3 - 15.4 * math.cos(v), 15.4 * math.sin(v) * math.sin(u)))
                         for u in np.linspace(-math.pi / 2, math.pi / 2, 33)])
        for r0, r1 in zip(rows, rows[1:]):
            for q in range(32):
                f = [r0[q], r0[q + 1], r1[q + 1], r1[q]]
                if len({tuple(round(c, 5) for c in vert.co) for vert in f}) > 2:
                    bm.faces.new(f)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        mesh_from_bmesh("nose", bm, mat)
    arc = np.linspace(-math.pi / 2, math.pi / 2, 40)
    tube([(74 + 15.3 * math.cos(t), 27.6, 15.7 * math.sin(t)) for t in arc], 0.95, deep)
    tube([(74 + 15.3 * math.cos(t), 27.3 + 15.7 * math.sin(t), 0) for t in arc], 0.95, deep)
    ball(89.6, 27.6, 0, 1.4, deep)
    # head lamps, a pair above and a pair below
    lamps = [(76.6, 9.4, -3.6), (76.6, 9.4, 3.6), (85, 38.2, -3.8), (85, 38.2, 3.8)]
    for x, y, d in lamps:
        loft([(x - 3, y - 1.6, y + 1.6, 1.6), (x - 1, y - 3.2, y + 3.2, 3.2), (x + 1, y - 3.5, y + 3.5, 3.5)], deep, d=d)
        ball(x + 1.2, y, d, 3.1, lamp, (0.75, 1, 1))
    pivot = Vector(V(45, 26.5, 0))
    e = group([o for o in bpy.context.scene.objects if o.type in ("MESH", "CURVE")])
    turnm = Matrix.Rotation(math.radians(tilt), 4, "X") @ Matrix.Rotation(-math.radians(turn), 4, "Z")
    e.matrix_world = Matrix.Translation(Vector(V(*at))) @ Matrix.Scale(k, 4) @ turnm @ Matrix.Translation(-pivot)
    img = shoot(w, h, scale, SAMPLES)
    glows = []
    for x, y, d in lamps:
        q = e.matrix_world @ Vector(V(x + 3, y, d))
        facing = math.sin(math.radians(turn))  # full when the lamps shine at the camera
        glows.append((q.x, -q.z, 5.5 * k, "#fffbe0", 0.25 + 0.6 * max(0, facing)))
    return bloom(img, glows, scale)


# ---------------------------------------------------------------- the lost Avengers

def avenger(num):
    """Bermuda 3:343-347: the TBM Avengers of Flight 19 on the sea bed, two of them broken.

    One aeroplane is built (nose along +x) and turned to each original's pose, given as the
    pixels where nose, tail, fin, wing and tailplane tips fall."""
    light(sun=(-0.3, -0.5, 0.9), energy=2.6, sky="#7fd8e4", horizon="#2c6a88", ground="#0b1c2c", strength=0.9)
    navy = paint("#2a6580", 0.5, dirt=0.5, grain=18, coat=0.1, local=True)
    edge, dark = paint("#1a3a52", 0.55), paint("#0c1218", 0.5)
    pane = glass("#1d5f62", lit=0.12)
    white, blue = paint("#9fd0dc", 0.6), paint("#16305e", 0.6)
    fin = num != 344
    parts = []
    # centred on (0, 0): x forward, y down, d away from the camera (the plane's left)
    body = [(-62, -2, 2, 0.7), (-56, -4, 4, 1.6), (-40, -6, 5.6, 3), (-20, -8, 8, 5.4), (0, -9.4, 10.6, 7.6), (20, -9.6, 12, 8.8), (36, -9.8, 11.4, 9.4), (46, -9.8, 10.2, 9.6),
            (55, -8.8, 9, 8.8), (57.6, -7, 7.2, 7)]
    if not fin:
        body = [b for b in body if b[0] > -24]
        parts.append(loft([(-46, 2.6, 3.4, 0.4), (-34, -1, 5.6, 2), (-20, -8, 8, 5.4)], navy, smooth=False))
    parts.append(loft(body, navy, exp=2.3))
    parts.append(ring(45.6, 0.2, 0, 9.4, 0.5, edge, "x"))
    parts.append(loft([(57, -6, 6.4, 6.2), (58, -5.6, 6, 5.8)], dark))
    parts.append(loft([(57, -2.4, 2.6, 2.5), (61, -1.8, 2, 1.9), (63.4, -0.3, 0.5, 0.4)], paint("#6fb6cc", 0.3)))
    for i in range(3):
        t = 2 * math.pi * i / 3 + 0.35
        c, s = math.cos(t), math.sin(t)
        tip = (61, -20 * c, 20 * s)
        ob = plate([(60.4, 0), (61.4, 0), (61.6, -12), (61, -20), (60.6, -20), (60, -12)], -1.7, 1.7, dark, 0.5)
        ob.rotation_euler = (t, 0, 0)
        parts.append(ob)
    # greenhouse canopy and ball turret with its gun
    parts.append(loft([(33, -10.4, -7, 2), (29, -15.6, -7, 4.2), (24, -17, -7, 5), (0, -16.4, -6, 5), (-6, -14.4, -6, 4.4), (-8, -11, -6, 3)][::-1], pane, exp=2.8))
    for x in (29, 22, 15, 8, 1, -5):
        top = float(np.interp(x, [-8, -6, 0, 24, 29, 33], [-11, -14.4, -16.4, -17, -15.6, -10.4]))
        hw = float(np.interp(x, [-8, 0, 24, 33], [3, 5, 5, 2]))
        parts.append(tube([(x, -7.4, -hw - 0.2), (x, (top - 7) / 2 - 1, -hw - 0.3), (x, top - 0.2, -hw * 0.55), (x, top - 0.3, hw * 0.55), (x, (top - 7) / 2 - 1, hw + 0.3), (x, -7.4, hw + 0.2)], 0.45, navy))
    for d in (-3, 3):
        parts.append(tube([(29, -15.6, d), (0, -16.6, d)], 0.4, navy))
    parts.append(ball(-13.6, -11, 0, 5.2, pane))
    parts.append(ring(-13.6, -11, 0, 5.3, 0.5, navy, "x"))
    for d in (-1, 1):
        parts.append(tube([(-15, -13.6, d), (-27, -18, d)], 0.45, dark))
    # wings: straight trailing edge, dihedral outboard; tailplane and fin
    def wing(side, cut=1.0):
        keys = []
        for t in np.unique(np.concatenate([np.linspace(0, 0.94, 12), [0.97, 0.99, 1.0]])):
            if t > cut:
                break
            le, te = 40 - 15 * t, 3 + 5 * t
            sq = max(0.0, (t - 0.9) / 0.1)
            le, te = le - 7 * sq**2.5, te + 5 * sq**2.5
            keys.append((side * (6 + 76 * t), te, le, 6 - 10 * max(0, t - 0.2), (1 - 0.7 * t) * 2.6))
        # nose of the section is at larger x
        return foil([(s, le, te, y, th) for s, te, le, y, th in keys], navy)

    def markings(side, cut=1.0):
        t = 0.66
        d, y, x = side * (6 + 76 * t), 6 - 10 * (t - 0.2), 18.6
        for sgn, off in ((-1, 0.9), (1, 0.9)):
            lift = y + sgn * off
            if side > 0:
                disc_pts = [(x + 8 * math.cos(a), d + 8 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 40, endpoint=False)]
                star = [(x + (7.6 if i % 2 == 0 else 2.9) * math.cos(a), d + (7.6 if i % 2 == 0 else 2.9) * math.sin(a)) for i, a in enumerate(np.linspace(0, 2 * math.pi, 10, endpoint=False))]
                bar = [(x - 2.4, d - 15), (x + 2.4, d - 15), (x + 2.4, d + 15), (x - 2.4, d + 15)]
                layers = ((bar, white, 0), (disc_pts, blue, 0.15), (star, white, 0.3))
            else:
                bars = lambda x0, d0, x1, d1: [(x0, d0), (x1, d0), (x1, d1), (x0, d1)]
                layers = [(bars(x - 6, d + q, x + 6, d + q + 2), white, 0) for q in (-13, -7, -1, 5, 11)] + [(bars(x + p, d + q, x + p + 2, d + q + 6), white, 0) for p in (-6, 4) for q in (-13, -1, 7)]
            for pts, m, up in layers:
                bm = bmesh.new()
                bm.faces.new([bm.verts.new(V(px, lift + sgn * up - 0.132 * (abs(pd) - abs(d)), pd)) for px, pd in pts])
                parts.append(decal(mesh_from_bmesh("mark", bm, m, smooth=False)))

    left, right = {343: (0.42, 1), 347: (1, 0.12)}.get(num, (1, 1))
    parts.append(wing(1, left))
    parts.append(wing(-1, right))
    if left == 1:
        markings(1)
    if right == 1:
        markings(-1)
    if fin:
        for side in (-1, 1):
            parts.append(foil([(side * s, a, b, -3.4, th) for s, a, b, th in ((1, -38, -57, 1.2), (24, -44, -57, 0.8), (29, -47, -56, 0.6), (31, -50, -54, 0.4))], navy))
        parts.append(foil([(y, a, b, 0, th) for y, a, b, th in ((-2, -36, -60, 1.3), (-8, -43, -61, 1.2), (-20, -48, -61, 0.8), (-24, -51, -60, 0.6), (-25.4, -54, -58, 0.4))], navy, upright=True))
        for side in (-1, 1):
            for x in (-56.6, -52.4):
                bm = bmesh.new()
                bm.faces.new([bm.verts.new(V(px, py, side * 1.5)) for px, py in ((x - 1.4, -18), (x + 1.4, -18), (x + 1.4, -10), (x - 1.4, -10))])
                parts.append(decal(mesh_from_bmesh("digit", bm, white, smooth=False)))
    model = dict(nose=(63, 0.2, 0), tail=(-61, 0, 0), fin=(-55, -25, 0), left=(20, -2, 82), right=(20, -2, -82), stabl=(-51, -3.4, 31), stabr=(-51, -3.4, -31), lefttip=(29, -2, 74), lefttrail=(8, -2, 76), leftroot=(3, 6, 9), righttip=(26, -2, -76), belly=(20, 12, 0), canopy=(24, -17, 0))
    seen = {
        343: dict(nose=(27, 53), tail=(114, 24), fin=(111, 2), right=(4, 17), stabr=(90, 7), stabl=(127, 26), canopy=(47, 35)),
        344: dict(nose=(26, 40), lefttip=(4, 54), lefttrail=(19, 62), leftroot=(55, 55), right=(106, 34), righttip=(94, 27), canopy=(50, 30)),
        345: dict(nose=(5, 43), tail=(126, 48), fin=(119, 30), left=(31, 78), right=(49, 7), canopy=(33, 32)),
        346: dict(nose=(88, 64), tail=(44, 19), fin=(47, 0), left=(128, 50), right=(1, 43), stabr=(18, 12), stabl=(72, 16)),
        347: dict(nose=(110, 61), tail=(14, 44), fin=(12, 54), left=(49, 1), stabl=(4, 28), canopy=(82, 68)),
    }[num]
    k, rot, at = pose_from(model, seen, num)
    e = group(parts)
    e.matrix_world = Matrix.Translation(at) @ Matrix.Scale(k, 4) @ rot.to_4x4()
    # what has come off
    if num == 343:
        plate([(87.6, 69), (94, 64.4), (108.6, 70), (105, 73.4), (99, 76), (93, 73.6)], 0, 2, navy, 0.8)
    if num == 344:
        plate([(118, 51.6), (123, 52.6), (126.4, 57), (125.6, 68), (114, 63.6)], 0, 2, navy, 0.8)
        for y in (57, 61.4):
            decal(plate([(118.6, y - 1), (122, y - 0.2), (121.6, y + 1.6), (118.2, y + 0.8)], -0.4, -0.2, white))
        plate([(99.4, 71), (105, 69.4), (112.4, 74), (111, 76.4), (103.6, 75)], 0, 2, navy, 0.7)
    return shoot(128, 80, 6, SAMPLES)


def pose_from(model, seen, num):
    """Scale, rotation and place that put the model's landmarks on their pixels (orthographic)."""
    names = list(seen)
    A = np.array([V(*model[n]) for n in names], float)
    B = np.array([(seen[n][0], -seen[n][1]) for n in names], float)

    def basis(r):
        cx, cy, cz, sx, sy, sz = (*np.cos(r), *np.sin(r))
        return (np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]]) @ np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]]) @ np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]]))

    def solve(r):
        P = (A @ basis(r).T)[:, [0, 2]]
        p, b = P - P.mean(0), B - B.mean(0)
        k = float(np.clip((p * b).sum() / max((p * p).sum(), 1e-9), 0.5, 1.4))
        return ((k * p - b) ** 2).sum(), k, B.mean(0) - k * P.mean(0)

    rng = np.random.default_rng(1)
    best = min((rng.uniform(-math.pi, math.pi, 3) for _ in range(6000)), key=lambda r: solve(r)[0])
    step = 0.3
    while step > 1e-4:
        trial = min((best + rng.normal(0, step, 3) for _ in range(60)), key=lambda r: solve(r)[0])
        if solve(trial)[0] < solve(best)[0]:
            best = trial
        else:
            step *= 0.7
    err, k, t = solve(best)
    print(f"avenger {num}: scale {k:.2f}, landmarks off by {math.sqrt(err / len(names)):.1f} px")
    return k, Matrix(basis(best).tolist()), Vector((t[0], 0, t[1]))


def cargo_ship():
    """3:43: the cargo ship of both games, sinking by the stern with its deck house askew.

    It is seen from above the bow quarter, so the hull is a relief: rows of points measured
    on the original's plate lines, with the depth that its shoulder at x = 200 suggests."""
    light(sun=(-0.55, -0.65, 0.7), energy=3.4, strength=0.9, sky="#e6ebf0")
    rust = [(60, 96, 40, 0.35), (230, 112, 60, 0.4), (150, 100, 40, 0.3), (320, 100, 30, 0.4)]
    grey = paint("#6f6e67", 0.5, dirt=0.5, grain=22, soot=rust)
    band, green, red = paint("#57545c", 0.5, dirt=0.4, grain=16), paint("#1f4a26", 0.5, dirt=0.4, grain=20), paint("#5c1712", 0.55, dirt=0.4, grain=20)
    white, cream = paint("#d9d8d2", 0.45, dirt=0.35, grain=12), paint("#cfcbb8", 0.45, dirt=0.3, grain=12)
    dark, steel = paint("#2b2c2e", 0.5), paint("#8b9094", 0.45, dirt=0.3)
    rows = [
        [(5.4, 38), (33, 43), (100, 57), (160, 69), (165, 72.4), (172, 80), (192, 84), (222, 88.4), (280, 88), (346, 80.6)],
        [(12, 53), (45, 62), (110, 76), (170, 91), (215, 99), (280, 98), (345.4, 84)],
        [(29.6, 90), (100, 104), (160, 118.4), (205, 126.4), (250, 123.6), (300, 111), (342, 92)],
        [(30.2, 101.6), (100, 118), (160, 131.4), (200, 136.4), (230, 135), (290, 122.4), (339, 101)],
        [(27.6, 143), (80, 143.6), (140, 149.6), (170, 151.6), (195, 149.4), (270, 133), (332, 109)],
        [(18, 152), (60, 155), (100, 153), (140, 150.6), (170, 152), (195, 149.8), (270, 133.4), (332, 109.6)],
        [(0.6, 170), (30, 165), (80, 158), (140, 151), (170, 152.3), (195, 150.2), (270, 133.8), (331, 110)],
        [(6.6, 177.8), (50, 168.6), (90, 160.4), (140, 151.4), (170, 152.6), (195, 150.6), (270, 134.2), (330, 110.4)],
    ]
    sub, nu = 5, 160
    grid = []
    for r in rows:
        xs = np.linspace(r[0][0], r[-1][0], nu)
        grid.append(np.stack([xs, np.interp(xs, [q[0] for q in r], [q[1] for q in r]) if r is rows[0] else curve_at(r, xs)[:, 0]], 1))
    grid = np.array(grid)
    fine, kind = [], []
    for i in range(len(rows) - 1):
        for j in range(sub):
            fine.append(grid[i] + (grid[i + 1] - grid[i]) * j / sub)
            kind.append([0, 0, 1, 2, 3, 3, 3][i])
    fine.append(grid[-1])

    def depth(x, v):
        bow, aft = np.clip((200 - x) / 190, 0, None), np.clip((x - 200) / 145, 0, None)
        return 95 * bow**1.7 + 120 * aft**1.6 + 34 * v**2.2

    bm = bmesh.new()
    vs = [[bm.verts.new(V(x, y, depth(x, i / len(fine)))) for x, y in row] for i, row in enumerate(fine)]
    for i in range(len(fine) - 1):
        for k in range(nu - 1):
            f = bm.faces.new((vs[i][k], vs[i][k + 1], vs[i + 1][k + 1], vs[i + 1][k]))
            f.material_index = kind[i]
    hull = mesh_from_bmesh("hull", bm, grey)
    for m in (band, green, red):
        hull.data.materials.append(m)
    # thin welded seams following the plates, and the anchor in its recess
    seam = paint("#55544e", 0.6)
    for row, i in ((0.45, 0), (1.5, 1)):
        a = grid[i] + (grid[i + 1] - grid[i]) * (row - i)
        decal(tube([(x, y, depth(x, row / 7) - 1.5) for x, y in a[4:-4]], 0.18, seam))
    decal(plate([(72.4, 76.4), (90.6, 80), (89.8, 92), (72, 89.6)], -2, -1, dark))
    decal(plate([(80, 81.4), (88.6, 82.8), (88.4, 91.4), (74.4, 89)], -3, -2, white))
    decal(tube([(82, 82, -4), (81.4, 89.6, -4)], 0.7, steel))
    # inside of the far bulwark, the hold full of ore
    far = 160
    inner = paint("#7d868a", 0.55, dirt=0.4, grain=18)
    plate([(5.4, 38), (20, 39.4), (33, 38), (97, 29), (97, 32.4), (104, 32), (105, 28), (225, 39), (250, 60), (250, 90), (100, 62), (33, 44)], far, far + 2, inner)
    plate([(33, 43), (97, 34), (107, 50), (90, 56)], far - 2, far, paint("#6d767b", 0.55, dirt=0.4, grain=18))
    ore = paint("#7a4d12", 0.85, dirt=0.7, grain=5)
    plate([(88, 57), (104, 50), (125, 46), (180, 48), (232, 52), (262, 70), (262, 92), (190, 92), (170, 84), (160, 72)], far - 4, far - 3, ore)
    rng = np.random.default_rng(7)
    for _ in range(1100):
        x, t = rng.uniform(98, 246), rng.random() ** 0.8
        y0, y1 = np.interp(x, [90, 125, 232, 262], [55, 47.4, 53, 66]), np.interp(x, [90, 160, 172, 192, 262], [56, 69, 80, 84, 88])
        ball(x, y0 + 1.6 + (y1 - y0) * t, far - 5, rng.uniform(0.5, 1.3), ore, (1.3, 0.8, 0.8))
    tube([(5.4, 38.4, far - 4), (20, 39.6, far - 4), (33, 38.4, far - 4), (97, 29.6, far - 4)], 1.1, dark)
    tube([(97, 32.6, far - 4), (105, 32.4, far - 4)], 0.8, dark)
    # railings: solid plates with openings, far side then near side
    def rail(a, b, n, h0, h1, d, w=0.42):
        (x0, y0), (x1, y1) = a, b
        for i in range(n):
            t0, t1 = i / n, (i + w) / n
            p, q = (x0 + (x1 - x0) * t0, y0 + (y1 - y0) * t0), (x0 + (x1 - x0) * t1, y0 + (y1 - y0) * t1)
            hh = h0 + (h1 - h0) * t0
            plate([(p[0], p[1] - hh), (q[0], q[1] - hh), (q[0], q[1] + 0.5), (p[0], p[1] + 0.5)], d, d + 0.6, steel)
        tube([(x0, y0 - h0, d), (x1, y1 - h1, d)], 0.75, steel)
        tube([(x0, y0 + 0.4, d), (x1, y1 + 0.4, d)], 0.75, dark)

    rail((105.6, 32), (226, 42.4), 15, 4.2, 3, far - 5)
    rail((193, 85), (223, 89), 4, 4.4, 4.4, -2, 0.5)
    rail((223, 89), (284, 88.6), 9, 4.4, 4, -2, 0.5)
    rail((284, 88.6), (347, 81), 11, 4, 2, -2, 0.5)
    # near sheer strake
    top = grid[0]
    tube([(x, y, depth(x, 0) - 0.4) for x, y in top], 0.7, dark)
    # mast with its derrick
    tube([(118.6, 61, 60), (138.6, 2, 60)], 3.6, cream, 2)
    for a, b in (((132, 65, 58), (141.6, 1, 58)), ((137, 66, 58), (143.4, 1, 58))):
        tube([a, b], 0.6, dark)
    tube([(133.6, 2.6, 58), (145.4, 3.6, 58)], 1.4, steel)
    tube([(127.6, 18, 58), (138, 22, 58)], 1.2, steel)
    # deck house torn loose and leaning: straight parts turned as one
    parts = [
        loft([(24, 256, 317, 24), (25, 255, 318, 25), (31.4, 255, 318, 25), (32, 256, 317, 24)], cream, exp=8, axis="y"),
        loft([(32, 252, 321, 26), (33, 251, 322, 27), (39.6, 251, 322, 27), (40, 252, 321, 26)], cream, exp=8, axis="y"),
        loft([(40, 247, 324, 28), (41, 246, 325, 29), (48, 246, 325, 29), (48.4, 247, 324, 28)], cream, exp=8, axis="y"),
        revolve([(2, 8.6), (3, 9.2), (24, 9.6)], 285, cream),
        revolve([(8, 8.6), (9, 9), (24, 9.6)], 304.6, paint("#a98f33", 0.45, dirt=0.3)),
        revolve([(0.6, 4.4), (1.4, 5), (9, 5)], 304, dark),
        rect(246, 48.4, 327, 50.6, -28, 26, paint("#8c2a22", 0.5), 0.3),
        rect(244, 50.4, 330, 53, -30, 26, steel, 0.3),
    ]
    glassy = glass("#1b2328")
    for y, d in ((27.6, -25.2), (35.6, -27.2), (43.8, -29.2)):
        for x in np.arange(262, 314, 5.2):
            parts.append(decal(rect(x, y - 1.2, x + 3, y + 1.2, d - 0.3, d, glassy, 0.3)))
    e = group(parts, (285, 40, 60))
    e.rotation_euler = (math.radians(8), math.radians(20), 0)
    e.location.z += 7.5
    # tumbled containers
    def crate(x, y, d, size, turn, mat, ribs=7):
        w, h, l = size
        obs = [rect(x - w / 2, y - h / 2, x + w / 2, y + h / 2, d - l / 2, d + l / 2, mat, 0.4)]
        for i in range(ribs):
            q = x - w / 2 + w * (i + 0.5) / ribs
            obs.append(rect(q - w / ribs * 0.22, y - h / 2 + 1, q + w / ribs * 0.22, y + h / 2 - 1, d - l / 2 - 0.5, d - l / 2, mat, 0.2))
            r = d - l / 2 + l * (i + 0.5) / ribs
            for sx in (-1, 1):
                obs.append(rect(x + sx * w / 2 - 0.25, y - h / 2 + 1, x + sx * w / 2 + 0.25, y + h / 2 - 1, r - l / ribs * 0.22, r + l / ribs * 0.22, mat, 0.1))
        g = group(obs, (x, y, d))
        g.rotation_euler = tuple(math.radians(t) for t in turn)

    ruby, leaf = paint("#a8261f", 0.45, dirt=0.3), paint("#2f8a3a", 0.5, dirt=0.3)
    crate(335, 66, 40, (30, 24, 14), (10, 32, -20), leaf)
    crate(333, 60, 26, (22, 12, 12), (12, 16, -30), white)
    crate(236, 43, 40, (26, 17, 16), (18, 20, 38), white)
    crate(231, 57, 34, (26, 14, 16), (18, 20, 38), white)
    crate(254, 60, 26, (18, 20, 14), (14, 18, 30), white)
    crate(284, 66, 20, (18, 18, 12), (14, 18, 34), white)
    crate(262, 64, 8, (22, 27, 12), (14, 12, 24), white)
    crate(320, 74, 24, (26, 14, 12), (12, 6, -24), white)
    crate(256, 82, 14, (28, 14, 12), (10, 4, 20), white)
    crate(284, 82, 8, (24, 10, 12), (12, 18, 20), steel)
    crate(299, 69, -30, (30, 21, 16), (16, 16, 36), ruby)
    plate([(228, 62), (346, 56), (346, 84), (280, 92), (228, 92)], 150, 151, dark)
    return shoot(355, 179, 4, SAMPLES)


def spray():
    """3:115: the burst of foam at the ship's side: a soft plume with droplets, fading out
    before the top edge because the score stretches it far taller than the bitmap."""
    s, w, h = 6, 128, 64
    rng = np.random.default_rng(43)
    yy, xx = np.mgrid[0 : h * s, 0 : w * s].astype(np.float32)
    xx, yy = (xx + 0.5) / s, (yy + 0.5) / s

    def cloud(cell, seed):
        r = np.random.default_rng(seed).random((int(h / cell) + 3, int(w / cell) + 3))
        im = Image.fromarray((r * 255).astype(np.uint8)).resize((w * s, h * s), Image.BICUBIC)
        return np.asarray(im).astype(np.float32) / 255

    n = 0.45 * cloud(14, 1) + 0.3 * cloud(6, 2) + 0.17 * cloud(2.6, 3) + 0.08 * cloud(1.2, 4)
    half = 9 + 64 * np.clip((yy - 2) / 62, 0, 1) ** 0.85
    core = np.clip(1.15 - np.abs(xx - 65) / half, 0, 1.15)
    body = np.clip((core * 1.75 + (n - 0.5) * 1.3 - 0.42) * np.clip((yy - 2) / 40, 0, 1) ** 0.9, 0, 1)
    a = body * 0.96
    for _ in range(1200):
        t = rng.random() ** 0.7
        y = 5 + 58 * t
        x = 65 + rng.normal(0, 0.5) * (18 + 50 * t)
        r = rng.uniform(0.16, 0.62) * (1.25 - 0.4 * t)
        if not (2 < x < w - 2):
            continue
        x0, x1, y0, y1 = (int(max(0, q)) for q in ((x - 2) * s, (x + 2) * s, (y - 3) * s, (y + 3) * s))
        gx, gy = xx[y0:y1, x0:x1], yy[y0:y1, x0:x1]
        drop = np.clip(1.4 - np.hypot(gx - x, (gy - y) / 1.5) / r, 0, 1) * rng.uniform(0.6, 1)
        a[y0:y1, x0:x1] = np.maximum(a[y0:y1, x0:x1], drop)
    top = np.clip(yy / (h * 0.3), 0, 1)
    side = np.clip(np.minimum(xx, w - xx) / 6, 0, 1)
    a = a * top * top * (3 - 2 * top) * side
    shade = np.clip(0.86 + 0.3 * (n - 0.35) + 0.1 * (1 - yy / h), 0.8, 1)[..., None]
    rgb = np.array([0.93, 0.97, 1.0], np.float32) * shade + (1 - shade) * 0.6
    return np.concatenate([np.clip(rgb, 0, 1), a[..., None]], -1).astype(np.float32)


VEHICLES = {
    "bermuda": {170: ufo, 172: seat, 173: dome, 186: broken_dome, 187: mothership, 208: ufo_gun, 205: catamaran, 206: liner,
        209: lambda: submarine(35, 9.8, 250, 150, 2.85, (117, 82), 4),
        **{343 + i: (lambda n=343 + i: avenger(n)) for i in range(5)},
        **{348 + i: (lambda t=t: submarine(t)) for i, t in enumerate(SUB_TURN)}},
    "rescueblade": {
        43: cargo_ship, 115: spray,
        110: lambda: yellow_copter(0), 111: lambda: yellow_copter(1), 194: lambda: black_copter(0), 195: lambda: black_copter(1), 189: balloon,
        112: lambda: raft(False), 113: lambda: raft(True), 118: lambda: lifeboat(False), 119: lambda: lifeboat(True),
        190: nuclear_sub, 191: warhead, 192: decon, 193: decon_hatch,
    },
}


def main() -> None:
    global SAMPLES
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", type=int, nargs="*", help="cast 3 member numbers")
    ap.add_argument("--samples", type=int, default=SAMPLES)
    ap.add_argument("--preview", type=Path, help="write a sheet (original above HD) here instead of the game files")
    args = ap.parse_args()
    SAMPLES = args.samples
    sheet = []
    for game, members in VEHICLES.items():
        assets = ROOT / "extracted" / game / "assets"
        for num, build in sorted(members.items()):
            if args.only and num not in args.only:
                continue
            src = next((assets / "bitmaps").glob(f"3_{num:03d}__*.png"))
            low = Image.open(src).convert("RGBA")
            reset()
            img = Image.fromarray((np.clip(build(), 0, 1) * 255 + 0.5).astype(np.uint8), "RGBA")
            scale = img.width // low.width
            if img.size != (low.width * scale, low.height * scale):
                raise SystemExit(f"{game} 3:{num}: {img.size} does not match the original {low.size}")
            if args.preview:
                sheet.append((low, img))
                continue
            # the same drawing may be in both games
            for other in ("rescueblade", "bermuda"):
                folder = ROOT / "extracted" / other / "assets"
                twin = folder / "bitmaps" / src.name
                if not twin.exists() or twin.read_bytes() != src.read_bytes():
                    continue
                out = f"bitmaps_hd/{src.stem}.webp"
                img.save(folder / out, "WEBP", lossless=True)
                index = json.loads((folder / "hd.json").read_text())
                index[f"bitmaps/{src.name}"] = {"alpha": True, "file": out, "scale": scale}
                (folder / "hd.json").write_text(json.dumps(index, indent=1, sort_keys=True) + "\n")
                print(f"{other} 3:{num} {img.size}")
    if args.preview and sheet:
        w = max(i.width for _, i in sheet)
        im = Image.new("RGB", (w + 20, sum(2 * i.height + 30 for _, i in sheet)), (96, 140, 184))
        y = 10
        for low, img in sheet:
            big = low.resize(img.size, Image.NEAREST)
            im.paste(big, (10, y), big)
            im.paste(img, (10, y + img.height + 5), img)
            y += 2 * img.height + 30
        im.save(args.preview)


if __name__ == "__main__":
    main()
