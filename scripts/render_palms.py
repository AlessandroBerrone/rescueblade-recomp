"""Renders the HD frames of the palm group (members 3:71 PALMTR~1 and 3:139 PALMTR~2 in
both games) from a 3D model, for the "Graphics: HD" set.

The palms are 128x128 terrain scenery: three palms (a tall one on the left with a big
drooping crown, a second trunk behind it, a short one on the right), cut off by the
frame at the bottom and at the sides. The model is laid out in original pixels (x to the
right, y down, 1 unit = 1 px) from the original and rendered from the front with an
orthographic camera whose frame is exactly the original's 128x128, scaled to 4x.

3:139 is the same picture with other colours (the grey palms). Its HD frame is the new
3:71 render with that colour change applied: a linear colour map fitted from the two
originals, pixel by pixel.

Run it after scripts/upscale_hd_assets.py, which would overwrite these files.

Needs: pip install bpy numpy pillow
Run from the repository root:  python scripts/render_palms.py [--preview DIR]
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
import mathutils  # noqa: E402
import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from render_pickups import OVERSAMPLE, SCALE, look_from, material, mesh_from_bmesh, reset, setup_render  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
GAMES = ("rescueblade", "bermuda")
GREEN, GREY = "3_071__PALMTR_1", "3_139__PALMTR_2"
SIZE = 128


def P(x, y, d=0.0):
    return mathutils.Vector((x, d, SIZE - y))


def frond(base, azimuth, length, rise, droop, mat, rng):
    """A drooping palm frond in pixel units: an arched spine with leaflets hanging from
    both sides, long in the middle of the frond and short at its tip."""
    dirn = mathutils.Vector((math.cos(azimuth), math.sin(azimuth) * 0.8, 0)).normalized()
    side = dirn.cross(mathutils.Vector((0, 0, 1))).normalized()
    bm = bmesh.new()
    steps = 26
    spine = []
    for i in range(steps + 1):
        t = i / steps
        # up first, then over and down
        spine.append(base + dirn * length * t + mathutils.Vector((0, 0, rise * t - droop * t * t)))
    for i in range(1, steps):
        t = i / steps
        p, q = spine[i], spine[i + 1]
        w = length * (0.36 * math.sin(math.pi * min(1.0, 0.15 + t)) + 0.05)
        for s in (-1, 1):
            hang = w * rng.uniform(0.9, 1.25)
            tip = p + side * s * w * 0.6 + (q - p) * 2.6 + mathutils.Vector((0, 0, -hang))
            tip += mathutils.Vector((rng.uniform(-0.6, 0.6), rng.uniform(-0.6, 0.6), rng.uniform(-0.6, 0.6)))
            a, b, c = bm.verts.new(p), bm.verts.new(q), bm.verts.new(tip)
            bm.faces.new((a, b, c))
    ob = mesh_from_bmesh("frond", bm, mat, smooth=False)
    ob.modifiers.new("solid", "SOLIDIFY").thickness = 0.35
    return ob


def trunk(points, r0, r1, mat):
    """A smooth palm trunk along points (pixel coordinates), tapering from r0 to r1."""
    pts = [P(*p) for p in points]
    cu = bpy.data.curves.new("trunk", "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = 1.0
    cu.bevel_resolution = 6
    cu.use_fill_caps = True
    sp = cu.splines.new("NURBS")
    sp.points.add(len(pts) - 1)
    for i, (pt, p) in enumerate(zip(sp.points, pts)):
        pt.co = (*p, 1)
        pt.radius = r0 + (r1 - r0) * i / (len(pts) - 1)
    sp.use_endpoint_u = True
    sp.order_u = 3
    sp.resolution_u = 16
    ob = bpy.data.objects.new("trunk", cu)
    bpy.context.collection.objects.link(ob)
    cu.materials.append(mat)
    return pts[-1]


def bark_material(name, dark, light):
    m = material(name, dark, rough=0.85)
    nt = m.node_tree
    tc = nt.nodes.new("ShaderNodeTexCoord")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 0.35
    noise.inputs["Detail"].default_value = 6
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (*dark, 1)
    ramp.color_ramp.elements[1].color = (*light, 1)
    nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.bands_direction = "Z"
    wave.inputs["Scale"].default_value = 0.09
    wave.inputs["Distortion"].default_value = 2.0
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MULTIPLY"
    mix.inputs["Factor"].default_value = 0.35
    nt.links.new(tc.outputs["Object"], wave.inputs["Vector"])
    nt.links.new(ramp.outputs["Color"], mix.inputs["A"])
    nt.links.new(wave.outputs["Color"], mix.inputs["B"])
    nt.links.new(mix.outputs["Result"], nt.nodes["Principled BSDF"].inputs["Base Color"])
    return m


def crown(top, fronds, length, rise, droop, mats, seed, spread=(0.0, 2 * math.pi)):
    rng = random.Random(seed)
    for i in range(fronds):
        a = spread[0] + (spread[1] - spread[0]) * (i + rng.uniform(-0.25, 0.25)) / fronds
        frond(top, a, length * rng.uniform(0.85, 1.1), rise * rng.uniform(0.7, 1.2), droop * rng.uniform(0.8, 1.2),
              mats[i % len(mats)], rng)


def build() -> None:
    bark = bark_material("bark", (0.16, 0.11, 0.05), (0.42, 0.33, 0.18))
    leaf = material("leaf", (0.03, 0.2, 0.012), rough=0.5)
    leaf_light = material("leaf_light", (0.1, 0.42, 0.02), rough=0.45)
    leaf_dark = material("leaf_dark", (0.012, 0.06, 0.006), rough=0.6)
    # the second trunk, behind the big palm
    top_b = trunk([(66, 134), (64, 110), (60, 85), (57, 62)], 4.6, 3.2, bark)
    crown(top_b, 11, 28, 55, 80, [leaf_dark, leaf], seed=2)
    # the big palm on the left
    top_a = trunk([(55, 134), (52, 112), (48, 85), (45, 60), (44, 42)], 5.4, 3.4, bark)
    crown(top_a + mathutils.Vector((0, -6, 0)), 18, 44, 78, 100, [leaf, leaf_light, leaf], seed=1)
    # the short palm on the right
    top_c = trunk([(85, 134), (86, 112), (88, 95), (90, 80)], 4.2, 3.0, bark)
    crown(top_c + mathutils.Vector((0, -8, 0)), 14, 32, 45, 68, [leaf_light, leaf, leaf], seed=3)


def colour_map(green: Path, grey: Path):
    """Least-squares affine map from the green palms' colours to the grey palms'."""
    a = np.asarray(Image.open(green).convert("RGBA")).astype(np.float64)
    b = np.asarray(Image.open(grey).convert("RGBA")).astype(np.float64)
    m = (a[..., 3] > 200) & (b[..., 3] > 200)
    x = np.c_[a[m][:, :3], np.ones(m.sum())]
    coef, *_ = np.linalg.lstsq(x, b[m][:, :3], rcond=None)
    return coef


def apply_map(img: Image.Image, coef) -> Image.Image:
    a = np.asarray(img).astype(np.float64)
    rgb = np.c_[a[..., :3].reshape(-1, 3), np.ones(a.shape[0] * a.shape[1])] @ coef
    out = np.dstack([np.clip(rgb, 0, 255).reshape(a.shape[0], a.shape[1], 3), a[..., 3]])
    return Image.fromarray(out.round().astype(np.uint8), "RGBA")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--preview", help="write the PNGs here instead of the assets")
    args = ap.parse_args()
    reset()
    build()
    loc, rot = look_from(0, 0, tuple(P(SIZE / 2, SIZE / 2, 0)), dist=300)
    side = SIZE * SCALE * OVERSAMPLE
    setup_render(side, side, SIZE, loc, rot, (math.radians(50), 0, math.radians(-35)), sun_energy=3.4, sky=0.6)
    bpy.context.scene.camera.data.clip_end = 1000
    raw = Path("/tmp") / "palms_raw.png"
    bpy.context.scene.render.filepath = str(raw)
    bpy.ops.render.render(write_still=True)
    green = Image.open(raw).convert("RGBA").resize((SIZE * SCALE, SIZE * SCALE), Image.LANCZOS)
    src = ROOT / "extracted" / GAMES[0] / "assets" / "bitmaps"
    grey = apply_map(green, colour_map(src / f"{GREEN}.png", src / f"{GREY}.png"))
    results = {GREEN: green, GREY: grey}
    if args.preview:
        Path(args.preview).mkdir(parents=True, exist_ok=True)
        for stem, img in results.items():
            img.save(Path(args.preview) / f"{stem}.png")
        return
    for game in GAMES:
        assets = ROOT / "extracted" / game / "assets"
        index = json.loads((assets / "hd.json").read_text())
        for stem, img in results.items():
            dst = assets / "bitmaps_hd" / f"{stem}.webp"
            img.save(dst, "WEBP", quality=92, method=6, alpha_quality=100)
            index[f"bitmaps/{stem}.png"] = {"file": f"bitmaps_hd/{dst.name}", "scale": SCALE}
        (assets / "hd.json").write_text(json.dumps(index, indent=1, sort_keys=True) + "\n")
        print(f"{game}: palms")


if __name__ == "__main__":
    main()
