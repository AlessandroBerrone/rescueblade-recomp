"""Renders the player helicopter's 42 HD frames (21 headings x 2 rotor poses) from a
textured 3D model of the HH-65 Dolphin, for the "Graphics: HD" set.

The original frames are 128x32 pre-renders: member 1 faces left, member 11 faces the
camera, member 21 faces right (9 degrees a step), and members 22-42 repeat them with
the rotor turned. This script frames the model with an orthographic camera so that its
body fills the same box as in the originals (nose to fin x 41..125, y 0..31 in frame 1,
registration point (64, 16)), and writes 4x frames (512x128) to
extracted/<game>/assets/bitmaps_hd/ with hd.json entries.

The model is not in the repository: "SA365 Dolphin USCG" from CadNav
(https://www.cadnav.com/3d-models/model-35917.html, non-commercial licence), converted
from 3ds Max to .blend with the io_scene_max importer, with its texture
SA365-Dolphin-USCG.BMP next to it. The model's textured rotor disc is replaced by
semi-transparent blades (scripts/rotor_blades.py, shaped after an AW139 blade model), which
read like the spinning blades of the original frames.

With --skin NAME the frames are an alternative helicopter the player can pick in the game:
they go to extracted/<game>/assets/bitmaps_hd/skins/NAME/ with entries in skins.json. Such a
model (for example the AW139 built by scripts/build_aw139_model.py) brings its own painted
materials and an empty named "rotor" holding the main blades, so the HH-65 clean-up is skipped.

With --turn the script renders the headings in between instead (every 2.25 degrees, both rotor
poses, 120 frames), which the game shows while the helicopter turns with "Motion: Smooth"
(web/src/engine/runtime/CopterTurn.ts). They go to
extracted/rescueblade/assets/bitmaps_hd/turn/<hh65 or skin>/, one copy for both games, named
a (first rotor pose) or b (second), then the heading in 2.25-degree steps from nose-left.

Needs: pip install bpy pillow
Run from the repository root:  python scripts/render_copter_model.py path/to/hh65.blend [--preview DIR]
                               python scripts/render_copter_model.py aw139.blend --skin aw139 [--turn]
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

ROOT = Path(__file__).resolve().parent.parent
GAMES = ("rescueblade", "bermuda")
SCALE = 4
FRAME_W, FRAME_H = 128, 32
REG = (64, 16)
HEADINGS = 21
STEP_DEG = 9.0
TURN_STEPS = 4  # in-between headings split each step in this many (CopterTurn.ts)
CAM_ELEVATION_DEG = 8.0
SAMPLES = 64
# Tone: the photo texture is a cooler, paler red than the game's saturated art.
# A strong sun over a dim sky and a high-contrast look give the deep shading of the originals.
TEX_HUE, TEX_SAT, TEX_VALUE = 0.515, 1.6, 0.9
SKY_STRENGTH, SUN_ENERGY = 0.25, 4.5
LOOK = "Very High Contrast"
# Body box of frame 1 (nose left) in the original 128x32 frames.
ORIG_NOSE_X, ORIG_TAIL_X = 41, 125
ORIG_TOP_Y, ORIG_BOTTOM_Y = 0, 31


def remove_rotor_disc(ob) -> None:
    """Deletes the loose parts that make up the flat textured rotor disc."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.faces.ensure_lookup_table()
    seen: set[int] = set()
    doomed = []
    for f in bm.faces:
        if f.index in seen:
            continue
        stack, comp = [f], []
        seen.add(f.index)
        while stack:
            g = stack.pop()
            comp.append(g)
            for e in g.edges:
                for h in e.link_faces:
                    if h.index not in seen:
                        seen.add(h.index)
                        stack.append(h)
        xs = [v.co.x for g in comp for v in g.verts]
        ys = [v.co.y for g in comp for v in g.verts]
        zs = [v.co.z for g in comp for v in g.verts]
        span = max(max(xs) - min(xs), max(ys) - min(ys))
        # the disc and its rim pieces: wide, flat, up at rotor height
        if span > 0.5 and max(zs) - min(zs) < 0.08 and min(zs) > 0.33:
            doomed.extend(comp)
    bmesh.ops.delete(bm, geom=doomed, context="FACES")
    bm.to_mesh(ob.data)
    bm.free()


def fix_materials(ob, blend_dir: Path) -> None:
    for m in ob.data.materials:
        if not m:
            continue
        nodes = m.node_tree.nodes
        p = nodes.get("Principled BSDF")
        tex = next((n for n in nodes if n.type == "TEX_IMAGE"), None)
        if tex and tex.image:
            tex.image.filepath = str(blend_dir / Path(tex.image.filepath.replace("//", "")).name)
            tex.interpolation = "Cubic"
            # The photo texture is a cooler red than the original frames' orange: warm it a little.
            hs = nodes.new("ShaderNodeHueSaturation")
            hs.inputs["Hue"].default_value = TEX_HUE
            hs.inputs["Saturation"].default_value = TEX_SAT
            hs.inputs["Value"].default_value = TEX_VALUE
            m.node_tree.links.new(tex.outputs["Color"], hs.inputs["Color"])
            m.node_tree.links.new(hs.outputs["Color"], p.inputs["Base Color"])
            p.inputs["Roughness"].default_value = 0.42
        else:
            # untextured parts: dark glass, tyres and the rotor head
            p.inputs["Roughness"].default_value = 0.2
        if "Coat Weight" in p.inputs:
            p.inputs["Coat Weight"].default_value = 0.25


def add_blades(z: float, radius: float):
    """The HH-65's four main blades, shaped like the AW139 blades (scripts/rotor_blades.py), with
    their grips around the model's rotor head, turning clockwise."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import rotor_blades
    return rotor_blades.add_rotor("rotor", (0, 0, z), radius, 4, clockwise=True)


def add_fenestron():
    """The HH-65 model paints its fenestron as a flat dark disc (radius 0.109 at y 1.32, z 0) with
    no blades, so its tail fan could not turn: give it eleven blades that the render loop turns."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import rotor_blades
    return rotor_blades.add_fenestron("tail_rotor", (0.0065, 1.32, 0.0), 0.042, 0.1, 11, chord=0.014, depth=0.019)


def main() -> None:
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    ap = argparse.ArgumentParser()
    ap.add_argument("blend", help="the converted HH-65 model (.blend) with its texture beside it")
    ap.add_argument("--preview", help="write frames here instead of the asset folders")
    ap.add_argument("--frames", nargs="*", type=int, help="only these members (1-42)")
    ap.add_argument("--tone", help="try a tone: sat,value,sky,sun[,look]")
    ap.add_argument("--skin", help="write the frames as this alternative helicopter (see skins.json)")
    ap.add_argument("--turn", action="store_true", help="render the in-between headings instead")
    ap.add_argument("--part", default="1/1", help="only every Nth frame from the Kth, as K/N, to share the work between processes")
    args = ap.parse_args(argv)
    part, parts = map(int, args.part.split("/"))
    if args.tone:
        global TEX_SAT, TEX_VALUE, SKY_STRENGTH, SUN_ENERGY, LOOK
        t = args.tone.split(",")
        TEX_SAT, TEX_VALUE, SKY_STRENGTH, SUN_ENERGY = map(float, t[:4])
        if len(t) > 4:
            LOOK = t[4]

    blend = Path(args.blend).resolve()
    bpy.ops.wm.open_mainfile(filepath=str(blend))
    rotor = bpy.data.objects.get("rotor")

    def in_rotor(ob) -> bool:
        while ob is not None:
            if ob is rotor:
                return True
            ob = ob.parent
        return False

    meshes = [o for o in bpy.data.objects if o.type == "MESH" and not in_rotor(o)]
    if rotor is None:
        for ob in meshes:
            remove_rotor_disc(ob)
            fix_materials(ob, blend.parent)

    # Model axes: nose towards -y, z up, main rotor mast on the z axis.
    bpy.context.view_layer.update()
    pts = [ob.matrix_world @ v.co for ob in meshes for v in ob.data.vertices]
    nose_y, tail_y = min(p.y for p in pts), max(p.y for p in pts)
    bottom_z, top_z = min(p.z for p in pts), max(p.z for p in pts)
    if rotor is None:
        rotor = add_blades(z=top_z - 0.07, radius=1.18)
        add_fenestron()

    # Scale from the original body length; pivot where the original body box puts the reg point.
    units_per_px = (tail_y - nose_y) / (ORIG_TAIL_X - ORIG_NOSE_X)
    pivot_y = nose_y + (REG[0] - ORIG_NOSE_X) * units_per_px
    pivot_z = top_z - (REG[1] - ORIG_TOP_Y) * (top_z - bottom_z) / (ORIG_BOTTOM_Y - ORIG_TOP_Y)

    heli = bpy.data.objects.new("heli", None)
    bpy.context.collection.objects.link(heli)
    for ob in list(bpy.context.collection.objects):
        if ob is not heli and ob.parent is None and ob.type in {"MESH", "EMPTY"}:
            ob.parent = heli
            ob.location.y -= pivot_y
            ob.location.z -= pivot_z

    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = SAMPLES
    sc.cycles.use_denoising = True
    sc.render.film_transparent = True
    sc.render.resolution_x = FRAME_W * SCALE
    sc.render.resolution_y = FRAME_H * SCALE
    sc.render.image_settings.color_mode = "RGBA"
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = LOOK
    world = bpy.data.worlds.new("sky")
    sc.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.75, 0.82, 0.95, 1)
    bg.inputs["Strength"].default_value = SKY_STRENGTH
    sun_ob = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    bpy.context.collection.objects.link(sun_ob)
    sun_ob.data.energy = SUN_ENERGY
    sun_ob.data.angle = math.radians(10)
    sun_ob.rotation_euler = (math.radians(40), 0, math.radians(-25))

    cam = bpy.data.cameras.new("cam")
    cam.type = "ORTHO"
    cam.ortho_scale = FRAME_W * units_per_px
    cam.shift_x = -(REG[0] - FRAME_W / 2) / FRAME_W
    cam.shift_y = (REG[1] - FRAME_H / 2) / FRAME_W
    cam_ob = bpy.data.objects.new("cam", cam)
    bpy.context.collection.objects.link(cam_ob)
    el = math.radians(CAM_ELEVATION_DEG)
    sc.camera = cam_ob

    # An object named "tail_rotor" (the AW139's, or the HH-65's fenestron fan split off above)
    # turns about its own z axis between the two rotor poses; "blades" is its blade count.
    tail = bpy.data.objects.get("tail_rotor")
    tail_base = tail.matrix_basis.copy() if tail is not None else None
    tail_blades = int(tail.get("blades", 4)) if tail is not None else 4

    # (file name, heading in 9-degree steps, rotor pose)
    jobs = []
    if args.turn:
        for pose in range(2):
            for step in range((HEADINGS - 1) * TURN_STEPS):
                if step % TURN_STEPS:
                    jobs.append((f"{'ab'[pose]}{step:02d}", step / TURN_STEPS, pose))
    else:
        bitmaps = ROOT / "extracted" / GAMES[0] / "assets" / "bitmaps"
        for member in args.frames or range(1, 2 * HEADINGS + 1):
            name = next(bitmaps.glob(f"3_{member:03d}__*.png")).stem
            jobs.append((name, (member - 1) % HEADINGS, (member - 1) // HEADINGS))
    outs = []
    for name, heading, pose in jobs[part - 1::parts]:
        # Turn the camera around the model: member 1 sees the left side with the nose to the
        # left of the screen, member 11 looks at the nose, member 21 sees the right side.
        az = math.radians(-heading * STEP_DEG)
        cam_ob.location = (40 * math.cos(el) * math.cos(az), 40 * math.cos(el) * math.sin(az), 40 * math.sin(el))
        cam_ob.rotation_euler = (math.pi / 2 - el, 0, az + math.pi / 2)
        sun_ob.rotation_euler = (math.radians(40), 0, az + math.pi / 2 - math.radians(25))
        rotor.rotation_euler = (0, 0, math.radians(20 + pose * (36 if args.skin else 45)))
        if tail is not None:
            # half a blade spacing on the second pose, so the tail rotor turns as well
            tail.matrix_basis = tail_base @ mathutils.Matrix.Rotation(pose * math.pi / tail_blades, 4, "Z")
        out = Path(args.preview) / f"{name}.png" if args.preview else Path("/tmp") / f"copter_{args.skin or 'hh65'}_{name}.png"
        sc.render.filepath = str(out)
        bpy.ops.render.render(write_still=True)
        outs.append((name, out))
    if args.preview:
        return

    from PIL import Image
    if args.turn:
        folder = ROOT / "extracted" / GAMES[0] / "assets" / "bitmaps_hd" / "turn" / (args.skin or "hh65")
        folder.mkdir(parents=True, exist_ok=True)
        for name, out in outs:
            Image.open(out).save(folder / f"{name}.webp", "WEBP", quality=92, method=6, alpha_quality=100)
        print(f"{len(outs)} in-between frames in {folder.relative_to(ROOT)}")
        return
    for game in GAMES:
        assets = ROOT / "extracted" / game / "assets"
        index_file = assets / ("skins.json" if args.skin else "hd.json")
        index = json.loads(index_file.read_text()) if index_file.exists() else {}
        table = index.setdefault(args.skin, {}) if args.skin else index
        folder = f"bitmaps_hd/skins/{args.skin}" if args.skin else "bitmaps_hd"
        (assets / folder).mkdir(parents=True, exist_ok=True)
        for name, out in outs:
            dst = assets / folder / f"{name}.webp"
            Image.open(out).save(dst, "WEBP", quality=92, method=6, alpha_quality=100)
            table[f"bitmaps/{name}.png"] = {"file": f"{folder}/{dst.name}", "scale": SCALE}
        index_file.write_text(json.dumps(index, indent=1, sort_keys=True) + "\n")
        print(f"{game}: {len(outs)} helicopter frames")


if __name__ == "__main__":
    main()
