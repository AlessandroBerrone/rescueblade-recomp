"""Renders the HD frames of Hotel Bermuda (Bermuda Triangle members 3:69 HOTELB~2 and
3:70 HOTELB~1) from a 3D model, for the "Graphics: HD" set.

Like Rescue Control in Rescue Blade (scripts/render_hq.py), the hotel is one 256x170
pre-render cut into two 128x170 halves. The model is laid out in original pixels (x to
the right, y down, 1 unit = 1 px) from the original: a stepped colonial facade with
grey piers, black openings behind cream balustrades (arched on the top floor and at
street level), a cream centre shaft, a long terrace with hanging ferns, two roof
structures, the glowing "Hotel Bermuda" sign over a colonnade and two palms at the door.
It is rendered from the front with an orthographic camera, so the original's frame is a
fixed window of the render: that window is scaled to 4x and cut into the same two halves.

Run it after scripts/upscale_hd_assets.py, which would overwrite these two files.

Fonts: scripts/fonts/LiberationSerif-BoldItalic.ttf (SIL OFL).
Needs: pip install bpy pillow
Run from the repository root:  python scripts/render_hotel.py [--preview DIR]
"""

from __future__ import annotations

import argparse
import json
import math
import random
import sys
from pathlib import Path

import bpy  # noqa: E402  (bpy must load before bmesh)
import bmesh  # noqa: E402
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from render_hq import concrete_material, emissive  # noqa: E402
from render_pickups import box, cylinder, link, look_from, material, mesh_from_bmesh, reset, rod, setup_render  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
FONTS = ROOT / "scripts" / "fonts"
GAME = "bermuda"
HALVES = ("3_069__HOTELB_2", "3_070__HOTELB_1")
W, H = 256, 170
SCALE = 4
PITCH = 18.5  # bay pitch
# bay centres: five either side of the centre shaft (x 108..147) on the lower floors
LEFT_BAYS = [26.5 + PITCH * i for i in range(5)]
RIGHT_BAYS = [155.5 + PITCH * i for i in range(5)]
TOP_BAYS = [63 + PITCH * i for i in range(8)]  # the top floor runs across the shaft


def P(x, y, d=0.0):
    return (x, d, H - y)


def block(name, x0, y0, x1, y1, d0, d1, mat, bevel=0.0):
    return box(name, (x1 - x0, d1 - d0, y1 - y0), ((x0 + x1) / 2, (d0 + d1) / 2, H - (y0 + y1) / 2), mat, bevel)


def arch_panel(name, cx, y_top, y_bottom, half, d, mat):
    """Dark opening with a round top: half width `half`, from y_top (crown) to y_bottom."""
    spring = y_top + half
    pts = [(cx - half, y_bottom), (cx + half, y_bottom)]
    for i in range(17):
        a = math.pi * i / 16
        pts.append((cx + half * math.cos(a), spring - half * math.sin(a)))
    bm = bmesh.new()
    vs = [bm.verts.new(P(x, y, d)) for x, y in pts]
    bm.faces.new(vs)
    return mesh_from_bmesh(name, bm, mat, smooth=False)


def balustrade(x0, x1, y_top, y_bottom, d, cream):
    """Rail, base and balusters across one bay."""
    block("rail", x0, y_top, x1, y_top + 1.4, d - 1.6, d + 0.4, cream)
    block("base", x0, y_bottom - 1.2, x1, y_bottom, d - 1.6, d + 0.4, cream)
    n = max(3, round((x1 - x0) / 3.2))
    for i in range(n):
        x = x0 + (x1 - x0) * (i + 0.5) / n
        c = cylinder("baluster", 0.75, y_bottom - y_top - 2.4, cream, 10)
        c.location = P(x, (y_top + y_bottom) / 2, d - 0.6)


def bay(cx, y_top, y_open_bottom, y_bottom, half, d, dark, cream, arched=False, rail=True):
    if arched:
        arch_panel("opening", cx, y_top, y_bottom, half, d - 0.05, dark)
    else:
        block("opening", cx - half, y_top, cx + half, y_bottom, d - 0.1, d, dark)
    if rail:
        balustrade(cx - half, cx + half, y_open_bottom, y_bottom, d - 0.3, cream)


def frond(base, direction, length, droop, leaf_mat, rng):
    """A fern or palm frond: a curved spine with leaflets on both sides."""
    import mathutils

    base = mathutils.Vector(base)
    dirn = mathutils.Vector(direction).normalized()
    side = dirn.cross(mathutils.Vector((0, 1, 0)))
    if side.length < 1e-3:
        side = mathutils.Vector((1, 0, 0))
    side.normalize()
    bm = bmesh.new()
    steps = 14
    prev = None
    for i in range(steps + 1):
        t = i / steps
        p = base + dirn * length * t + mathutils.Vector((0, 0, -droop * t * t))
        if prev is not None and i < steps:
            w = length * 0.22 * math.sin(math.pi * t) + length * 0.03
            for s in (-1, 1):
                tip = p + side * s * w + mathutils.Vector((0, rng.uniform(-0.5, 0.5), -w * 0.35))
                a = bm.verts.new(prev)
                b = bm.verts.new(p)
                c = bm.verts.new(tip)
                bm.faces.new((a, b, c))
        prev = p
    ob = mesh_from_bmesh("frond", bm, leaf_mat, smooth=False)
    sol = ob.modifiers.new("solid", "SOLIDIFY")
    sol.thickness = 0.25
    return ob


def plant(cx, cy, d, spread, height, droop, leaf_mats, seed, fronds=11, up=0.35):
    rng = random.Random(seed)
    for i in range(fronds):
        a = math.pi * (i + rng.uniform(-0.3, 0.3)) / (fronds - 1)
        direction = (math.cos(a), rng.uniform(-0.6, 0.2), up + math.sin(a) * 0.6)
        frond(P(cx, cy, d), direction, spread * rng.uniform(0.8, 1.05), droop * rng.uniform(0.7, 1.2),
              leaf_mats[i % len(leaf_mats)], rng)


def build() -> None:
    cream = material("cream", (0.74, 0.76, 0.58), rough=0.6)
    cream_shade = material("cream_shade", (0.6, 0.62, 0.48), rough=0.6)
    pier = concrete_material("pier", (0.1, 0.1, 0.095), scale=0.5, amount=0.2)
    dark = material("dark", (0.006, 0.006, 0.008), rough=0.4)
    leaf = material("leaf", (0.16, 0.42, 0.02), rough=0.55)
    leaf2 = material("leaf2", (0.3, 0.55, 0.04), rough=0.55)
    pot = material("pot", (0.35, 0.33, 0.27), rough=0.7)
    trunk = material("trunk", (0.25, 0.2, 0.12), rough=0.8)
    pink = emissive("pink", (1.0, 0.12, 0.9), 2.5)
    sign_white = emissive("sign_white", (1.0, 0.92, 1.0), 0.6)
    magenta = emissive("magenta", (0.85, 0.02, 0.75), 0.8)

    # ---- roof structures and cornice
    block("roof_box", 113, 0, 124, 9, 8, 22, cream, 0.3)
    block("roof_box", 168, 0, 188, 9, 8, 22, cream, 0.3)
    block("cornice", 49, 8, 206, 14, -3, 30, cream, 0.5)
    for x in (50, 205):
        block("cornice_end", x - 1.5, 9, x + 1.5, 13, -4, -2, cream, 0.3)

    # ---- top tier: x 54..201, arched bays y 16..40 (8 bays, also over the centre)
    block("top_wall", 54, 14, 201, 41, 0, 30, pier)
    for cx in TOP_BAYS:
        bay(cx, 15.5, 33, 40.5, 6.6, -0.2, dark, cream, arched=True)
    block("top_slab", 53, 40.5, 202, 42, -2, 30, cream, 0.3)

    # ---- second tier: x 36..219, square bays y 41..58, centre shaft between 108 and 147
    block("tier2_wall", 36, 42, 219, 58, 2, 30, pier)
    for cx in LEFT_BAYS[1:] + RIGHT_BAYS[:-1]:
        bay(cx, 42, 51, 58, 6.6, 1.8, dark, cream)

    # ---- terrace ledge with planters and hanging ferns
    block("terrace", 8, 57.5, 245, 66, -6, 30, cream, 0.6)
    block("terrace_shadow", 9, 65.5, 244, 67, -5.5, 30, cream_shade)
    for cx, spread in ((31, 21), (128, 22), (225, 21)):
        block("planter", cx - spread * 0.7, 55, cx + spread * 0.7, 60, -7, -1, pot, 0.4)
        plant(cx, 55, -4, spread, 8, 12, (leaf, leaf2), seed=int(cx), fronds=13, up=0.15)

    # ---- lower block: x 17..238, four floors of square bays, then arcades at street level
    block("lower_wall", 17, 66, 238, 170, 4, 30, pier)
    for k in range(4):
        y0 = 68.5 + PITCH * k
        for cx in LEFT_BAYS + RIGHT_BAYS:
            bay(cx, y0, y0 + 9, y0 + 16.5, 6.6, 3.8, dark, cream)
        block("floor_slab", 17, y0 + 16.5, 238, y0 + 18.5, 2.5, 30, cream, 0.2)
    for cx in LEFT_BAYS[:3] + RIGHT_BAYS[2:]:
        bay(cx, 143.5, 160, 168.5, 6.6, 3.8, dark, cream, arched=True)
    block("street_slab", 17, 168.5, 238, 170, 2.5, 30, cream)

    # ---- centre shaft and the entrance colonnade under the sign
    block("shaft", 108, 40, 147, 118, -3, 30, cream, 0.4)
    block("shaft_shade", 108, 40, 110, 118, -3.2, 30, cream_shade)
    block("porch_back", 72, 146, 183, 170, 3.6, 4, dark)
    for x in (80.5, 99.5, 155.5, 174.5):
        c = cylinder("column", 2.3, 24, cream, 20)
        c.location = P(x, 158, -4)
    block("porch_roof", 72, 144, 183, 148, -8, 4, cream, 0.4)

    # ---- the sign: white panel, glowing pink frame, magenta lettering
    block("sign_glow", 92, 116.5, 164, 148, -9.5, -8.5, pink, 1.0)
    block("sign", 94.5, 118.5, 161.5, 146, -10.5, -9, sign_white, 0.6)
    font = bpy.data.fonts.load(str(FONTS / "LiberationSerif-BoldItalic.ttf"))
    for word, y, size in (("Hotel", 125.0, 17.0), ("Bermuda", 138.0, 17.0)):
        cu = bpy.data.curves.new(word, "FONT")
        cu.body = word
        cu.font = font
        cu.size = size
        cu.extrude = 0.3
        cu.align_x = "CENTER"
        cu.align_y = "CENTER"
        ob = link(bpy.data.objects.new(word, cu), magenta)
        ob.rotation_euler = (math.pi / 2, 0, 0)
        ob.location = P(128, y, -10.9)
        ob.scale = (1.15 if word == "Hotel" else 1.0, 1, 1)

    # ---- palms either side of the door
    for cx, seed in ((77, 3), (180, 4)):
        rod("trunk", P(cx, 170, -14), P(cx + (2 if cx < 128 else -2), 145, -14), 1.6, trunk, 10)
        plant(cx + (2 if cx < 128 else -2), 145, -14, 18, 6, 9, (leaf, leaf2), seed=seed, fronds=16, up=0.25)


ORTHO = 300
TARGET = (128, 85)  # original pixel the camera looks at


def cut(render: Path) -> Image.Image:
    """The camera is orthographic and the model is in original pixels, so the original's
    256x170 frame is a fixed window of the render: cut it out and scale it to 4x."""
    img = Image.open(render).convert("RGBA")
    px = img.width / ORTHO  # render pixels per original pixel
    left = img.width / 2 - TARGET[0] * px
    top = img.height / 2 - TARGET[1] * px
    return img.crop((round(left), round(top), round(left + W * px), round(top + H * px))).resize(
        (W * SCALE, H * SCALE), Image.LANCZOS
    )


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--preview", help="write the fitted PNGs here instead of the assets")
    ap.add_argument("--samples", type=int, default=128)
    args = ap.parse_args()
    reset()
    build()
    loc, rot = look_from(0, 3, P(*TARGET, 10), dist=600)
    side = W * SCALE * 2
    setup_render(side, side, ORTHO, loc, rot, (math.radians(45), 0, math.radians(-35)), sun_energy=3.5, sky=0.5)
    bpy.context.scene.cycles.samples = args.samples
    bpy.context.scene.camera.data.clip_end = 2000
    raw = Path("/tmp") / "hotel_raw.png"
    bpy.context.scene.render.filepath = str(raw)
    bpy.ops.render.render(write_still=True)
    whole = cut(raw)
    halves = {stem: whole.crop((i * 128 * SCALE, 0, (i + 1) * 128 * SCALE, H * SCALE)) for i, stem in enumerate(HALVES)}
    if args.preview:
        Path(args.preview).mkdir(parents=True, exist_ok=True)
        whole.save(Path(args.preview) / "hotel_whole.png")
        for stem, img in halves.items():
            img.save(Path(args.preview) / f"{stem}.png")
        return
    assets = ROOT / "extracted" / GAME / "assets"
    index = json.loads((assets / "hd.json").read_text())
    for stem, img in halves.items():
        dst = assets / "bitmaps_hd" / f"{stem}.webp"
        img.save(dst, "WEBP", quality=92, method=6, alpha_quality=100)
        index[f"bitmaps/{stem}.png"] = {"file": f"bitmaps_hd/{dst.name}", "scale": SCALE}
    (assets / "hd.json").write_text(json.dumps(index, indent=1, sort_keys=True) + "\n")
    print(f"{GAME}: {len(halves)} hotel halves")


if __name__ == "__main__":
    main()
