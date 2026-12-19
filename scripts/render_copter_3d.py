"""Renders the player helicopter's 42 frames (21 headings x 2 rotor poses) from a
procedural 3D model, for the "Grafica: HD" set.

The original frames are 128x32 pre-renders of a Coast Guard Dolphin-style helicopter:
member 1 faces left, member 11 faces the camera, member 21 faces right (9 degrees a
step), and members 22-42 repeat them with the rotor turned. The registration point
(64, 16) sits on the main rotor mast. This script builds a comparable model in
Blender (bpy), frames it with an orthographic camera at the same scale and pivot, and
writes 4x frames (512x128) to extracted/<game>/assets/bitmaps_hd/ with hd.json entries.

Needs: pip install bpy  (Blender as a Python module; runs on CPU with Cycles)
Run from the repository root:  python scripts/render_copter_3d.py [--preview DIR]
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import bpy  # noqa: E402  (bpy must load before bmesh)
import bmesh  # noqa: E402
from mathutils import Vector

ROOT = Path(__file__).resolve().parent.parent
GAMES = ("rescueblade", "bermuda")
SCALE = 4
FRAME_W, FRAME_H = 128, 32
REG = (64, 16)
PX_PER_M = 7.25  # original frames: 84 px from nose to fin for a ~11.6 m helicopter
HEADINGS = 21
STEP_DEG = 9.0
CAM_ELEVATION_DEG = 8.0
SAMPLES = 48

ORANGE = (0.30, 0.035, 0.008, 1)
WHITE = (0.85, 0.85, 0.83, 1)
GLASS = (0.015, 0.02, 0.03, 1)
DARK = (0.03, 0.03, 0.03, 1)
GREY = (0.35, 0.36, 0.38, 1)


def material(name, color, rough=0.35, metal=0.0, coat=0.3, alpha=1.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = color
    p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metal
    if "Coat Weight" in p.inputs:
        p.inputs["Coat Weight"].default_value = coat
    if alpha < 1:
        p.inputs["Alpha"].default_value = alpha
    return m


def smoothstep(a, b, t):
    t = max(0.0, min(1.0, (t - a) / (b - a)))
    return t * t * (3 - 2 * t)


def interp(stations, x):
    """Linear-in-x, smoothed interpolation of (x, w, h, zc) stations (x descending)."""
    for (x0, *a), (x1, *b) in zip(stations, stations[1:]):
        if x0 >= x >= x1:
            t = (x0 - x) / (x0 - x1)
            t = t * t * (3 - 2 * t)
            return [u + (v - u) * t for u, v in zip(a, b)]
    return stations[-1][1:]


def loft(name, stations, n_ring=48, n_len=180, power=2.6, mats=None, mat_of=None):
    """Skin of superellipse sections along x, from the first station to the last."""
    bm = bmesh.new()
    x_start, x_end = stations[0][0], stations[-1][0]
    rings = []
    for i in range(n_len + 1):
        x = x_start + (x_end - x_start) * i / n_len
        w, h, zc = interp(stations, x)
        ring = []
        for j in range(n_ring):
            a = 2 * math.pi * j / n_ring
            c, s = math.cos(a), math.sin(a)
            y = (w / 2) * math.copysign(abs(c) ** (2 / power), c)
            z = zc + (h / 2) * math.copysign(abs(s) ** (2 / power), s)
            ring.append(bm.verts.new((x, y, z)))
        rings.append(ring)
    for r0, r1 in zip(rings, rings[1:]):
        for j in range(n_ring):
            f = bm.faces.new((r0[j], r0[(j + 1) % n_ring], r1[(j + 1) % n_ring], r1[j]))
            if mat_of:
                f.material_index = mat_of(f.calc_center_median())
    for ring in (rings[0], rings[-1]):
        f = bm.faces.new(ring if ring is rings[-1] else list(reversed(ring)))
        if mat_of:
            f.material_index = mat_of(f.calc_center_median())
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    for m in mats or []:
        me.materials.append(m)
    return ob


def prim(kind, name, loc, scale, mat, rot=(0, 0, 0), **kw):
    getattr(bpy.ops.mesh, f"primitive_{kind}_add")(location=loc, rotation=rot, **kw)
    ob = bpy.context.active_object
    ob.name = name
    ob.scale = scale
    ob.data.materials.append(mat)
    bpy.ops.object.shade_smooth()
    return ob


def build_model():
    m_orange = material("orange", ORANGE)
    m_white = material("white", WHITE)
    m_glass = material("glass", GLASS, rough=0.08, coat=1.0)
    m_dark = material("dark", DARK, rough=0.6)
    m_grey = material("grey", GREY, rough=0.4, metal=0.6)
    # Spinning blades read as faint streaks, as in the original frames.
    m_blade = material("blade", (0.12, 0.12, 0.13, 1), rough=0.5, alpha=0.45)

    # x forward (nose +x), y left, z up; origin on the main rotor mast.
    body = [
        (4.70, 0.08, 0.10, -0.80),
        (4.40, 0.65, 0.60, -0.68),
        (3.90, 1.30, 1.25, -0.45),
        (3.10, 1.80, 1.85, -0.22),
        (1.80, 1.98, 2.05, -0.12),
        (0.00, 2.02, 2.08, -0.08),
        (-1.20, 1.90, 1.90, -0.02),
        (-2.20, 1.25, 1.25, 0.20),
        (-3.20, 0.88, 0.88, 0.38),
        (-4.60, 0.64, 0.66, 0.50),
        (-5.95, 0.52, 0.58, 0.58),
    ]

    def body_mat(c):
        # 0 orange, 1 white band, 2 glass
        ay, x, z = abs(c.y), c.x, c.z
        # wrap-around canopy over the upper nose
        if x > 2.55 and z > -0.50 - 0.55 * (x - 2.55) and not (ay < 0.12 and x < 3.0):
            return 2
        # cabin side windows: sliding door, cabin, rear
        if ay > 0.6 and -0.10 < z < 0.50:
            for x0, x1 in ((1.35, 2.25), (0.05, 1.10), (-1.00, -0.40)):
                if x0 < x < x1:
                    return 2
        # white Coast Guard band slanting across the root of the tail boom
        d = x - 0.35 * z
        return 1 if -2.95 < d < -2.35 else 0

    loft("fuselage", body, power=2.4, mats=[m_orange, m_white, m_glass], mat_of=body_mat)

    # engine cowling on the roof
    loft("cowling", [(2.0, 0.20, 0.10, 0.92), (1.5, 1.10, 0.55, 1.0), (-0.6, 1.25, 0.62, 1.02),
                     (-1.9, 0.85, 0.42, 0.88), (-2.7, 0.20, 0.10, 0.70)], power=3.0, mats=[m_orange])

    # fenestron shroud and fin
    prim("cylinder", "shroud", (-6.55, 0, 0.68), (0.72, 0.72, 0.27), m_orange,
         rot=(math.pi / 2, 0, 0), vertices=40)
    prim("cylinder", "fan", (-6.55, 0, 0.68), (0.52, 0.52, 0.29), m_white,
         rot=(math.pi / 2, 0, 0), vertices=40)
    prim("cylinder", "fan_hub", (-6.55, 0, 0.68), (0.16, 0.16, 0.30), m_grey,
         rot=(math.pi / 2, 0, 0), vertices=20)
    loft("fin", [(-5.95, 0.24, 0.40, 1.15), (-6.35, 0.26, 1.10, 1.40), (-7.05, 0.22, 1.00, 1.85),
                 (-7.55, 0.12, 0.40, 2.20)], power=2.0, mats=[m_orange])
    # horizontal stabiliser with end plates
    prim("cube", "stab", (-5.4, 0, 0.45), (0.38, 1.35, 0.04), m_orange)
    for side in (1, -1):
        prim("cube", f"endplate_{side}", (-5.5, side * 1.35, 0.55), (0.35, 0.03, 0.28), m_orange)

    # landing gear
    for loc in ((3.0, 0.22, -1.62), (3.0, -0.22, -1.62), (-0.8, 1.05, -1.62), (-0.8, -1.05, -1.62)):
        prim("cylinder", "wheel", loc, (0.22, 0.22, 0.09), m_dark, rot=(math.pi / 2, 0, 0), vertices=24)
    prim("cube", "nose_strut", (3.0, 0, -1.40), (0.05, 0.05, 0.20), m_grey)
    for side in (1, -1):
        prim("cube", f"main_strut_{side}", (-0.8, side * 0.95, -1.32), (0.08, 0.12, 0.20), m_grey)

    # rotor head and mast
    prim("cylinder", "mast", (0, 0, 1.6), (0.12, 0.12, 0.25), m_grey, vertices=20)
    prim("cylinder", "hub", (0, 0, 1.82), (0.32, 0.32, 0.08), m_grey, vertices=24)
    blades = []
    for k in range(4):
        a = k * math.pi / 2
        b = prim("cube", f"blade_{k}", (math.cos(a) * 3.1, math.sin(a) * 3.1, 1.85), (2.85, 0.12, 0.02),
                 m_blade, rot=(0, 0, a))
        blades.append(b)
    rotor = bpy.data.objects.new("rotor", None)
    bpy.context.collection.objects.link(rotor)
    for b in blades:
        b.parent = rotor
        b.location = b.location  # keep world placement (rotor sits at the origin)
    return rotor


def setup_scene():
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = SAMPLES
    sc.cycles.use_denoising = True
    sc.render.film_transparent = True
    sc.render.resolution_x = FRAME_W * SCALE
    sc.render.resolution_y = FRAME_H * SCALE
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    sc.view_settings.view_transform = "Standard"

    world = bpy.data.worlds.new("sky")
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.55, 0.70, 0.95, 1)
    bg.inputs["Strength"].default_value = 0.45
    sc.world = world

    sun = bpy.data.lights.new("sun", "SUN")
    sun.energy = 6.0
    sun.angle = math.radians(8)
    sun_ob = bpy.data.objects.new("sun", sun)
    bpy.context.collection.objects.link(sun_ob)
    sun_ob.rotation_euler = (math.radians(40), 0, math.radians(-25))

    cam = bpy.data.cameras.new("cam")
    cam.type = "ORTHO"
    cam.ortho_scale = FRAME_W / PX_PER_M
    # Put the mast (world origin) at the registration point.
    cam.shift_x = -(REG[0] - FRAME_W / 2) / FRAME_W
    cam.shift_y = (REG[1] - FRAME_H / 2) / FRAME_W
    cam_ob = bpy.data.objects.new("cam", cam)
    bpy.context.collection.objects.link(cam_ob)
    el = math.radians(CAM_ELEVATION_DEG)
    # Camera on -y looking at +y (sees the left side of a nose-left (-x) helicopter).
    cam_ob.location = (0, -40 * math.cos(el), 40 * math.sin(el))
    cam_ob.rotation_euler = (math.pi / 2 - el, 0, 0)
    sc.camera = cam_ob


def main() -> None:
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    ap = argparse.ArgumentParser()
    ap.add_argument("--preview", help="write frames here instead of the asset folders")
    ap.add_argument("--frames", nargs="*", type=int, help="only these members (1-42)")
    args = ap.parse_args(argv)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    rotor = build_model()
    heli = bpy.data.objects.new("heli", None)
    bpy.context.collection.objects.link(heli)
    for ob in list(bpy.context.collection.objects):
        if ob not in (heli,) and ob.parent is None:
            ob.parent = heli
    setup_scene()

    members = args.frames or list(range(1, 2 * HEADINGS + 1))
    outs = []
    for member in members:
        heading = (member - 1) % HEADINGS
        pose = (member - 1) // HEADINGS
        # member 1: nose to the left of the screen (-x), 11: towards the camera (-y), 21: right.
        heli.rotation_euler = (0, 0, math.radians(180 + heading * STEP_DEG))
        rotor.rotation_euler = (0, 0, math.radians(22 + pose * 45))
        name = next((ROOT / "extracted" / GAMES[0] / "assets" / "bitmaps").glob(f"3_{member:03d}__*.png")).stem
        if args.preview:
            out = Path(args.preview) / f"{name}.png"
        else:
            out = Path("/tmp") / f"copter_{name}.png"
        bpy.context.scene.render.filepath = str(out)
        bpy.ops.render.render(write_still=True)
        outs.append((name, out))
    if args.preview:
        return

    from PIL import Image
    for game in GAMES:
        assets = ROOT / "extracted" / game / "assets"
        index = json.loads((assets / "hd.json").read_text())
        for name, out in outs:
            dst = assets / "bitmaps_hd" / f"{name}.webp"
            Image.open(out).save(dst, "WEBP", quality=90, method=6, alpha_quality=100)
            index[f"bitmaps/{name}.png"] = {"file": f"bitmaps_hd/{dst.name}", "scale": SCALE}
        (assets / "hd.json").write_text(json.dumps(index, indent=1, sort_keys=True) + "\n")
        print(f"{game}: {len(outs)} helicopter frames")


if __name__ == "__main__":
    main()
