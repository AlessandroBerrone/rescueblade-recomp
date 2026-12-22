"""Renders the HD frames of the tornado debris in Bermuda Triangle (members 3:221-3:316)
from 3D models, for the "Graphics: HD" set.

Each piece of debris is an animation of 12 frames, 30 degrees of tumbling apart: a beach
ball (16x16), a wooden chair, a striped towel (32x32), a thatched parasol, a sun lounger,
a palm (64x64), a surfboard (32x64) and a beach umbrella (64x64). At that size an
upscaler has little to work with. This script builds each object in Blender, turns it
about a tilted axis 30 degrees per frame and fits every frame to the silhouette of the
matching original frame, so sizes, registration and collisions stay those of the original.

Run it after scripts/upscale_hd_assets.py, which would overwrite these files.

Needs: pip install bpy pillow numpy
Run from the repository root:  python scripts/render_tornado_debris.py [--preview DIR] [--only NAME ...]
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import bpy  # noqa: E402  (bpy must load before bmesh)
import bmesh  # noqa: E402
import mathutils  # noqa: E402
import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from render_pickups import (  # noqa: E402
    OVERSAMPLE,
    SCALE,
    box,
    cylinder,
    fit_to,
    look_from,
    material,
    mesh_from_bmesh,
    reset,
    rod,
    setup_render,
    torus,
)

ROOT = Path(__file__).resolve().parent.parent
GAME = "bermuda"
FRAMES = 12


def stripes_material(name, a, b, count, axis="X"):
    """Two colours in bands along an object axis (count bands per unit)."""
    m = material(name, a, rough=0.6)
    nt = m.node_tree
    tex = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    mul.inputs[1].default_value = count
    frac = nt.nodes.new("ShaderNodeMath")
    frac.operation = "PINGPONG"
    frac.inputs[1].default_value = 1.0
    step = nt.nodes.new("ShaderNodeMath")
    step.operation = "GREATER_THAN"
    step.inputs[1].default_value = 0.5
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.inputs["A"].default_value = (*a, 1)
    mix.inputs["B"].default_value = (*b, 1)
    nt.links.new(tex.outputs["Object"], sep.inputs["Vector"])
    nt.links.new(sep.outputs[axis], mul.inputs[0])
    nt.links.new(mul.outputs[0], frac.inputs[0])
    nt.links.new(frac.outputs[0], step.inputs[0])
    nt.links.new(step.outputs[0], mix.inputs["Factor"])
    nt.links.new(mix.outputs["Result"], nt.nodes["Principled BSDF"].inputs["Base Color"])
    return m


def gores(name, radius, colours, height=None, segments=64, rings=32):
    """A sphere (or, with height, a shallow cone canopy) split into coloured gores."""
    mats = [material(f"{name}_{i}", c, rough=0.35) for i, c in enumerate(colours)]
    bm = bmesh.new()
    if height is None:
        bmesh.ops.create_uvsphere(bm, u_segments=segments, v_segments=rings, radius=radius)
    else:
        bmesh.ops.create_cone(bm, cap_ends=False, segments=segments, radius1=radius, radius2=0.0, depth=height)
    for f in bm.faces:
        c = f.calc_center_median()
        a = (math.atan2(c.y, c.x) + math.pi) / (2 * math.pi)
        f.material_index = int(a * len(colours) * (2 if height is not None else 1)) % len(colours)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    for m in mats:
        me.materials.append(m)
    return ob


# ---------------------------------------------------------------- the eight objects

def build_ball():
    gores("ball", 0.3, [(0.8, 0.02, 0.02), (0.9, 0.9, 0.88), (0.05, 0.5, 0.04), (1.0, 0.45, 0.02)])


def build_chair():
    wood = material("pale_wood", (0.75, 0.6, 0.3), rough=0.6)
    s, h = 0.4, 0.45
    box("seat", (s, s, 0.04), (0, 0, h), wood, 0.008)
    for x in (-1, 1):
        for y in (-1, 1):
            top = h + (0.5 if y > 0 else 0)
            rod("leg", (x * (s / 2 - 0.03), y * (s / 2 - 0.03), 0), (x * (s / 2 - 0.03), y * (s / 2 - 0.03), top), 0.02, wood)
    for z in (0.62, 0.74, 0.86):
        box("slat", (s - 0.06, 0.02, 0.05), (0, s / 2 - 0.03, z), wood, 0.005)
    for y in (-1, 1):
        box("rung", (s - 0.06, 0.02, 0.02), (0, y * (s / 2 - 0.03), 0.18), wood)


def build_towel():
    cloth = stripes_material("towel", (0.95, 0.95, 0.95), (0.05, 0.1, 0.5), 12.0, "X")
    bm = bmesh.new()
    nx, ny = 40, 24
    w, d = 0.8, 0.5
    verts = []
    for j in range(ny + 1):
        row = []
        for i in range(nx + 1):
            x = (i / nx - 0.5) * w
            y = (j / ny - 0.5) * d
            z = 0.06 * math.sin(i / nx * 2 * math.pi * 1.5) + 0.04 * math.sin(j / ny * math.pi)
            row.append(bm.verts.new((x, y, z)))
        verts.append(row)
    for j in range(ny):
        for i in range(nx):
            bm.faces.new((verts[j][i], verts[j][i + 1], verts[j + 1][i + 1], verts[j + 1][i]))
    ob = mesh_from_bmesh("towel", bm, cloth)
    ob.modifiers.new("solid", "SOLIDIFY").thickness = 0.008


def thatch_material():
    m = material("thatch", (0.55, 0.42, 0.15), rough=0.85)
    nt = m.node_tree
    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.wave_type = "RINGS"
    wave.inputs["Scale"].default_value = 30.0
    wave.inputs["Distortion"].default_value = 12.0
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    lo, hi = ramp.color_ramp.elements
    lo.color = (0.25, 0.17, 0.05, 1)
    hi.color = (0.8, 0.65, 0.3, 1)
    nt.links.new(wave.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], nt.nodes["Principled BSDF"].inputs["Base Color"])
    return m


def build_parasol():
    straw = thatch_material()
    pole = material("pole", (0.45, 0.3, 0.12), rough=0.7)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=48, radius1=0.5, radius2=0.03, depth=0.3)
    roof = mesh_from_bmesh("roof", bm, straw)
    roof.location = (0, 0, 0.75)
    rng = np.random.default_rng(1)
    for i in range(90):  # fringe of straw hanging from the rim
        a = 2 * math.pi * i / 90 + rng.uniform(-0.02, 0.02)
        r = 0.5
        rod("straw", (r * math.cos(a), r * math.sin(a), 0.62), ((r + 0.02) * math.cos(a), (r + 0.02) * math.sin(a), 0.52 - rng.uniform(0, 0.05)), 0.008, straw, 5)
    rod("pole", (0, 0, 0), (0, 0, 0.75), 0.025, pole)
    top = cylinder("table", 0.28, 0.03, pole, 48)
    top.location = (0, 0, 0.35)


def build_lounger():
    frame = material("frame", (0.85, 0.86, 0.9), rough=0.25, metal=1.0)
    cloth = stripes_material("lounger_cloth", (0.95, 0.95, 0.95), (0.03, 0.08, 0.45), 9.0, "Y")
    L, Wd = 0.9, 0.36
    # seat (flat) and back (raised 40 degrees) as two cloth panels on a tube frame
    seat = box("seat", (Wd, L * 0.6, 0.015), (0, -L * 0.2, 0.25), cloth)
    seat.name = "seat"
    back = box("back", (Wd, L * 0.4, 0.015), (0, 0, 0), cloth)
    back.location = (0, L * 0.1 + L * 0.2 * math.cos(math.radians(40)), 0.25 + L * 0.2 * math.sin(math.radians(40)))
    back.rotation_euler = (math.radians(40), 0, 0)
    for x in (-Wd / 2, Wd / 2):
        rod("rail", (x, -L * 0.5, 0.25), (x, L * 0.1, 0.25), 0.012, frame)
        end = (x, L * 0.1 + L * 0.4 * math.cos(math.radians(40)), 0.25 + L * 0.4 * math.sin(math.radians(40)))
        rod("rail_back", (x, L * 0.1, 0.25), end, 0.012, frame)
        rod("leg", (x, -L * 0.45, 0.0), (x, -L * 0.45, 0.25), 0.012, frame)
        rod("leg", (x, L * 0.05, 0.0), (x, L * 0.05, 0.25), 0.012, frame)


def palm_frond(base, direction, length, droop, mat):
    """A palm frond: an arched spine with narrow leaflets hanging from both sides."""
    dirn = mathutils.Vector(direction).normalized()
    side = dirn.cross(mathutils.Vector((0, 0, 1))).normalized()
    bm = bmesh.new()
    steps = 18
    spine = [base + dirn * length * (i / steps) + mathutils.Vector((0, 0, -droop * (i / steps) ** 2))
             for i in range(steps + 1)]
    for i in range(1, steps):
        t = i / steps
        p, q = spine[i], spine[i + 1]
        w = length * (0.32 * math.sin(math.pi * min(1.0, t * 1.15)) + 0.04)
        for s in (-1, 1):
            tip = p + side * s * w * 0.8 + (q - p) * 1.5 + mathutils.Vector((0, 0, -w * 0.6))
            a, b, c = bm.verts.new(p), bm.verts.new(q), bm.verts.new(tip)
            bm.faces.new((a, b, c))
    ob = mesh_from_bmesh("frond", bm, mat, smooth=False)
    ob.modifiers.new("solid", "SOLIDIFY").thickness = 0.004
    return ob


def build_palm():
    trunk = material("palm_trunk", (0.16, 0.1, 0.045), rough=0.9)
    leaf = material("palm_leaf", (0.04, 0.16, 0.015), rough=0.55)
    leaf2 = material("palm_leaf2", (0.2, 0.42, 0.04), rough=0.55)
    pts = [(0.3 * (t ** 1.6), 0, 1.3 * t) for t in (i / 8 for i in range(9))]
    for i, (a, b) in enumerate(zip(pts, pts[1:])):
        rod("trunk", a, b, 0.055 - 0.003 * i, trunk, 12)
        # the ring scars of a palm trunk
        r = torus("ring", 0.05 - 0.003 * i, 0.008, trunk)
        r.location = b
    top = mathutils.Vector(pts[-1])
    for i in range(13):
        a = 2 * math.pi * (i + 0.3 * math.sin(i * 2.1)) / 13
        palm_frond(top, (math.cos(a), math.sin(a), 0.45 + 0.15 * math.cos(i * 1.7)), 0.6, 0.45,
                   leaf if i % 3 else leaf2)


def build_surfboard():
    white = material("board", (0.92, 0.93, 0.95), rough=0.2, coat=0.6)
    blue = material("logo", (0.05, 0.25, 0.7), rough=0.3)
    dark = material("fin", (0.05, 0.05, 0.06), rough=0.4)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=48, v_segments=24, radius=1.0)
    for v in bm.verts:
        t = (v.co.z + 1) / 2  # 0 tail .. 1 nose
        w = 0.24 * (1 - (2 * t - 0.85) ** 2 * 0.9) if t > 0.42 else 0.24 * (0.75 + 0.25 * t / 0.42)
        v.co.x *= max(0.02, w)
        v.co.y *= max(0.01, w * 0.18)
        v.co.z *= 0.9
    mesh_from_bmesh("board", bm, white)
    logo = cylinder("logo", 0.06, 0.01, blue, 32)
    logo.rotation_euler = (math.pi / 2, 0, 0)
    logo.location = (0, -0.045, 0.35)
    logo.scale = (1, 0.6, 1)
    box("fin", (0.01, 0.1, 0.12), (0, 0.08, -0.72), dark)


def build_umbrella():
    pole = material("umbrella_pole", (0.55, 0.4, 0.2), rough=0.6)
    canopy = gores("canopy", 0.5, [(0.02, 0.15, 0.7), (1.0, 0.8, 0.02)], height=0.2, segments=96, rings=8)
    canopy.location = (0, 0, 0.8)
    canopy.modifiers.new("solid", "SOLIDIFY").thickness = 0.01
    rod("pole", (0, 0, -0.1), (0, 0, 0.92), 0.018, pole)
    for i in range(8):
        a = 2 * math.pi * (i + 0.5) / 8
        rod("rib", (0, 0, 0.6), (0.45 * math.cos(a), 0.45 * math.sin(a), 0.72), 0.006, material("rib", (0.9, 0.9, 0.9), metal=1.0))


# name: (builder, first member, size of the frames, tumble axis, camera elevation, ortho)
DEBRIS = {
    "ball": (build_ball, 221, (0.3, 1.0, 0.2), 15, 0.8),
    "chair": (build_chair, 233, (0.2, 0.3, 1.0), 20, 1.6),
    "parasol": (build_parasol, 245, (0.25, 0.15, 1.0), 15, 1.6),
    "towel": (build_towel, 257, (1.0, 0.4, 0.3), 25, 1.3),
    "lounger": (build_lounger, 269, (0.3, 0.3, 1.0), 25, 1.6),
    "palm": (build_palm, 281, (0.2, 0.2, 1.0), 10, 2.2),
    "surfboard": (build_surfboard, 293, (0.1, 0.15, 1.0), 10, 2.4),
    "umbrella": (build_umbrella, 305, (0.6, 0.3, 1.0), 15, 1.6),
}


def stems(first: int) -> list[str]:
    src = ROOT / "extracted" / GAME / "assets" / "bitmaps"
    return [next(src.glob(f"3_{first + i:03d}__*.png")).stem for i in range(FRAMES)]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--preview", help="write the fitted PNGs here instead of the assets")
    ap.add_argument("--only", nargs="*", choices=list(DEBRIS), help="render only these objects")
    args = ap.parse_args()
    src = ROOT / "extracted" / GAME / "assets" / "bitmaps"
    results = {}
    for name, (build, first, axis, el, ortho) in DEBRIS.items():
        if args.only and name not in args.only:
            continue
        reset()
        build()
        # parent everything to one empty, centred on the model, and tumble that
        objs = [o for o in bpy.context.collection.objects]
        bpy.context.view_layer.update()
        pts = [o.matrix_world @ mathutils.Vector(c) for o in objs if o.type == "MESH" for c in o.bound_box]
        centre = sum(pts, mathutils.Vector()) / len(pts)
        pivot = bpy.data.objects.new("pivot", None)
        bpy.context.collection.objects.link(pivot)
        pivot.location = centre
        bpy.context.view_layer.update()
        for o in objs:
            if o.parent is None:
                mw = o.matrix_world.copy()
                o.parent = pivot
                o.matrix_world = mw
        loc, rot = look_from(-20, el, tuple(centre), dist=10)
        w, h = Image.open(src / f"{stems(first)[0]}.png").size
        side = max(w, h) * SCALE * OVERSAMPLE
        setup_render(side, side, ortho, loc, rot, (math.radians(45), 0, math.radians(-30)))
        ax = mathutils.Vector(axis).normalized()
        base = pivot.matrix_world.copy()
        for i, stem in enumerate(stems(first)):
            pivot.matrix_world = mathutils.Matrix.Translation(centre) @ mathutils.Matrix.Rotation(math.radians(30 * i), 4, ax) @ mathutils.Matrix.Translation(-centre) @ base
            raw = Path("/tmp") / f"debris_{stem}.png"
            bpy.context.scene.render.filepath = str(raw)
            bpy.ops.render.render(write_still=True)
            results[stem] = fit_to(raw, src / f"{stem}.png")
    if args.preview:
        Path(args.preview).mkdir(parents=True, exist_ok=True)
        for stem, img in results.items():
            img.save(Path(args.preview) / f"{stem}.png")
        return
    assets = ROOT / "extracted" / GAME / "assets"
    index = json.loads((assets / "hd.json").read_text())
    for stem, img in results.items():
        dst = assets / "bitmaps_hd" / f"{stem}.webp"
        img.save(dst, "WEBP", quality=92, method=6, alpha_quality=100)
        index[f"bitmaps/{stem}.png"] = {"file": f"bitmaps_hd/{dst.name}", "scale": SCALE}
    (assets / "hd.json").write_text(json.dumps(index, indent=1, sort_keys=True) + "\n")
    print(f"{GAME}: {len(results)} debris frames")


if __name__ == "__main__":
    main()
