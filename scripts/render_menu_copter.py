"""Renders the big helicopters of the menus in 4K from the textured HH-65 model.

The start screen, level menus and mission briefings show a pre-rendered helicopter (members
3:87 COPTER_1 and 3:89 COPTER_2, 512x330). This renders the model render_copter_model.py uses
from the same two viewpoints, at 3351x2160 with a see-through sky, so it stays sharp on a 4K
screen. MenuRemaster.ts draws the results over its own sky.

The camera poses (POSES) were solved from landmarks of the original pictures: nose, rotor
head, top of the fin, wheels and fenestron, matched to within a few original pixels.

The model's 1024 px texture is upscaled 4x with Real-ESRGAN; small lettering the upscaler
garbles is written again, with the game's own number 6527. The windows become dark gloss and
the panel lines a slight relief. The blades turn during the exposure.

The model is not in the repository: see render_copter_model.py for where it comes from and how
it was converted from 3ds Max. SA365-Dolphin-USCG.BMP must sit next to the .blend file.

Needs: pip install bpy numpy pillow torch   (Python 3.13)
Usage: python scripts/render_menu_copter.py path/to/hh65.blend [--only 87] [--width 3351]
       [--samples 40] [--out DIR]
About 4 minutes a picture on 4 cores, plus 3 for the texture (kept in .cache/menu-copter).
Writes web/public/remaster/copter-{87,89}.webp. Then retake the title cards:
node scripts/capture_menu_art.cjs http://127.0.0.1:5173/ cards
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

import bpy  # noqa: E402  (bpy must load before bmesh)
import bmesh  # noqa: E402
from mathutils import Matrix, Vector
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import rotor_blades  # noqa: E402

OUT = ROOT / "web" / "public" / "remaster"
CACHE = ROOT / ".cache" / "menu-copter"
TEXTURE = "SA365-Dolphin-USCG.BMP"
FONT = str(ROOT / "scripts" / "fonts" / "LiberationSans-Bold.ttf")
STAGE_W, STAGE_H = 512, 330

# Model to camera (x right, y down, z forward), focal length in stage px, and how far the main
# rotor is turned (degrees), chosen to put the blades about where the originals have them.
POSES = {
    "87": {
        "R": ((0.29155795, -0.80953267, 0.50955944), (0.36045129, -0.40045602, -0.84244278), (0.88604110, 0.42929225, 0.17504096)),
        "t": (-0.14185887, 0.18369741, 4.60214452), "f": 910.80476, "rotor": 80,
    },
    "89": {
        "R": ((0.72580171, -0.42037196, 0.54451750), (0.36174171, -0.44004249, -0.82189144), (0.58511095, 0.79350490, -0.16731752)),
        "t": (-0.56011773, 0.12694671, 5.33743989), "f": 1093.91011, "rotor": 20,
    },
}
BLUR_DEG = 30.0  # how far the blades turn during the exposure

# Windows in the 1024 px texture: right side of the cabin and cockpit, then the nose and roof from above.
REAR_WINDOW = (582, 454, 689, 512)
GLASS = (
    ((719, 452), (822, 449), (839, 512), (729, 515)),
    ((842, 445), (878, 445), (912, 511), (858, 513)),
    ((865, 519), (915, 518), (933, 560), (875, 561)),
    ((886, 440), (901, 431), (980, 497), (966, 505), (917, 506)),
    ((918, 509), (982, 501), (1018, 517), (1018, 563), (945, 565)),
    ((742.8, 857.7), (792.0, 856.9), (808.9, 869.5), (795.1, 930.5), (723.9, 908.8)),
    ((723.9, 963.9), (795.1, 942.3), (808.9, 999.3), (801.8, 1011.1), (742.8, 1010.3)),
    ((811.6, 870.3), (873.8, 852.6), (873.8, 915.1), (800.6, 915.1)),
    ((800.6, 956.8), (873.8, 956.8), (873.8, 1019.4), (811.6, 1003.3)),
)


def letter(im, box, txt, height, angle, centre, ink=(6, 5, 5)) -> None:
    """Paints out `box` (blending from the rows above and below it) and writes `txt` centred there."""
    x0, y0, x1, y1 = box
    size = (x1 - x0, y1 - y0)
    above = im.crop((x0, y0 - 3, x1, y0)).resize((size[0], 1)).resize(size)
    below = im.crop((x0, y1, x1, y1 + 3)).resize((size[0], 1)).resize(size)
    im.paste(Image.composite(below, above, Image.linear_gradient("L").resize(size)), (x0, y0))
    font = ImageFont.truetype(FONT, 400)
    left, top, right, bottom = font.getbbox(txt)
    mask = Image.new("L", (right - left + 40, bottom - top + 40))
    ImageDraw.Draw(mask).text((20 - left, 20 - top), txt, 255, font=font)
    mask = mask.rotate(angle, Image.BICUBIC, expand=True)
    k = height / (bottom - top)
    mask = mask.resize((round(mask.width * k), round(mask.height * k)), Image.LANCZOS)
    im.paste(ink, (centre[0] - mask.width // 2, centre[1] - mask.height // 2), mask)


def make_textures(source: Path) -> dict[str, Path]:
    """The 4096 px paint, the mask of the windows and the relief, from the model's texture."""
    CACHE.mkdir(parents=True, exist_ok=True)
    big = CACHE / "upscaled.png"
    if not big.exists():
        from esrgan_x4plus import upscale4
        upscale4(Image.open(source).convert("RGB")).save(big)
    im = Image.open(big).convert("RGB")
    # The game's own number: Rescue Control says SeaBlade 6527.
    letter(im, (196, 2566, 492, 2676), "6527", 74, 3.2, (342, 2621))
    letter(im, (1420, 2998, 1716, 3114), "6527", 76, -2.6, (1569, 3056))
    letter(im, (3200, 3676, 3288, 3737), "2", 64, -90, (3243, 3706))
    letter(im, (3200, 3750, 3288, 3812), "7", 64, -90, (3243, 3781))
    letter(im, (2416, 1780, 2630, 1828), "EMERGENCY EXIT", 18, 2, (2524, 1803), (235, 232, 225))
    ImageDraw.Draw(im).rectangle((3076, 2089, 3182, 2119), fill=im.getpixel((3194, 2104)))  # the yellow arrow
    letter(im, (3080, 2094, 3178, 2114), "RESCUE", 18, -0.5, (3130, 2104), (40, 20, 5))

    glass = Image.new("L", im.size, 0)
    d = ImageDraw.Draw(glass)
    d.rounded_rectangle([v * 4 for v in REAR_WINDOW], 50, fill=255)
    for poly in GLASS:
        d.polygon([(x * 4, y * 4) for x, y in poly], fill=255)
    glass = glass.filter(ImageFilter.GaussianBlur(2))
    # The photographed cockpit behind the glass, darker and bluer.
    navy = ImageChops.add(im.point(lambda v: int(v * 0.45)), Image.new("RGB", im.size, (8, 12, 30)))
    im = Image.composite(navy, im, glass)
    grey = im.convert("L")
    relief = ImageChops.subtract(grey, grey.filter(ImageFilter.GaussianBlur(14)), 1.6, 150).filter(ImageFilter.GaussianBlur(1.2))
    out = {name: CACHE / f"{name}.png" for name in ("paint", "glass", "relief")}
    im.save(out["paint"])
    glass.save(out["glass"])
    relief.save(out["relief"])
    return out


def loose_parts(bm):
    seen = set()
    for f in bm.faces:
        if f in seen:
            continue
        stack, part = [f], []
        seen.add(f)
        while stack:
            g = stack.pop()
            part.append(g)
            for e in g.edges:
                for h in e.link_faces:
                    if h not in seen:
                        seen.add(h)
                        stack.append(h)
        yield part


def prepare_mesh(ob) -> int:
    """Removes the flat rotor disc, makes the tyres rubber and rounds the coarse mesh, keeping
    its sharp edges. Returns the index of the rubber material."""
    me = ob.data
    me.materials.append(bpy.data.materials.new("rubber"))
    rubber = len(me.materials) - 1
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    disc = []
    for part in loose_parts(bm):
        pts = [v.co for f in part for v in f.verts]
        size = [max(p[i] for p in pts) - min(p[i] for p in pts) for i in range(3)]
        if max(size[:2]) > 0.5 and size[2] < 0.08 and min(p.z for p in pts) > 0.33:
            disc += part
    bm.normal_update()
    for f in bm.faces:  # the tyre treads are untextured light grey
        c = f.calc_center_median()
        for x, y, z, radius in ((0.2025, 0.1275, -0.2775, 0.045), (0.0235, -0.636, -0.2575, 0.038)):
            r = math.hypot(c.y - y, c.z - z)
            if abs(abs(c.x) - x) < 0.02 and radius * 0.72 < r < radius and abs(f.normal.x) < 0.8:
                f.material_index = rubber
    bmesh.ops.delete(bm, geom=disc, context="FACES")
    crease = bm.edges.layers.float.new("crease_edge")
    for e in bm.edges:
        faces = e.link_faces
        angle = e.calc_face_angle(0)
        if len(faces) != 2 or angle > math.radians(38) or (
                faces[0].material_index != faces[1].material_index and angle > math.radians(20)):
            e[crease] = 1
    for f in bm.faces:
        f.smooth = True
    bm.to_mesh(me)
    bm.free()
    sub = ob.modifiers.new("smooth", "SUBSURF")
    sub.levels = sub.render_levels = 3
    sub.uv_smooth = "PRESERVE_BOUNDARIES"
    return rubber


def paint_materials(ob, textures: dict[str, Path], rubber: int) -> None:
    for i, mat in enumerate(ob.data.materials):
        mat.use_nodes = True
        nodes, link = mat.node_tree.nodes, mat.node_tree.links.new
        p = nodes["Principled BSDF"]
        if i == rubber:
            p.inputs["Base Color"].default_value = (0.018, 0.018, 0.02, 1)
            p.inputs["Roughness"].default_value = 0.75
            continue
        if i:  # plain colours: metal, black trim
            p.inputs["Roughness"].default_value = 0.3
            continue
        for n in [n for n in nodes if n.type == "TEX_IMAGE"]:
            nodes.remove(n)

        def texture(name: str):
            n = nodes.new("ShaderNodeTexImage")
            n.image = bpy.data.images.load(str(textures[name]))
            n.interpolation = "Cubic"
            if name != "paint":
                n.image.colorspace_settings.name = "Non-Color"
            return n.outputs[0]

        # The photo texture is a cooler red than the game's orange.
        tone = nodes.new("ShaderNodeHueSaturation")
        tone.inputs["Hue"].default_value = 0.522
        tone.inputs["Saturation"].default_value = 1.3
        tone.inputs["Value"].default_value = 0.98
        link(texture("paint"), tone.inputs["Color"])
        link(tone.outputs[0], p.inputs["Base Color"])
        rough = nodes.new("ShaderNodeMapRange")
        rough.inputs["To Min"].default_value = 0.33
        rough.inputs["To Max"].default_value = 0.04
        link(texture("glass"), rough.inputs["Value"])
        link(rough.outputs[0], p.inputs["Roughness"])
        bump = nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.35
        bump.inputs["Distance"].default_value = 0.002
        link(texture("relief"), bump.inputs["Height"])
        link(bump.outputs[0], p.inputs["Normal"])
        p.inputs["Coat Weight"].default_value = 0.6
        p.inputs["Coat Roughness"].default_value = 0.08


def add_spinning_rotor(degrees: float) -> None:
    rotor = rotor_blades.add_rotor("rotor", (0, 0, 0.378), 1.26, 4, clockwise=True, alpha=0.92, hub=False)
    rotor_blades.add_fenestron("tail_rotor", (0.0065, 1.32, 0), 0.042, 0.1, 11, chord=0.014, depth=0.019)
    for frame, side in ((0, 1), (1, 0), (2, -1)):
        rotor.rotation_euler = (0, 0, math.radians(degrees + side * BLUR_DEG / 2))
        rotor.keyframe_insert("rotation_euler", frame=frame)
    for layer in rotor.animation_data.action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for curve in bag.fcurves:
                    for key in curve.keyframe_points:
                        key.interpolation = "LINEAR"
    for blade in rotor.children_recursive:
        blade.cycles.use_motion_blur = True
        blade.cycles.motion_steps = 5


def light_from(scene, direction: Vector, energy: float, angle: float, colour) -> None:
    sun = bpy.data.lights.new("sun", "SUN")
    sun.energy, sun.angle, sun.color = energy, math.radians(angle), colour
    ob = bpy.data.objects.new("sun", sun)
    scene.collection.objects.link(ob)
    ob.rotation_euler = direction.to_track_quat("Z", "Y").to_euler()


def add_sky(scene, up: Vector) -> None:
    """A sky for the paint and glass to reflect: dark ground, bright horizon, blue above."""
    world = scene.world = bpy.data.worlds.new("sky")
    world.use_nodes = True
    nodes, link = world.node_tree.nodes, world.node_tree.links.new
    coord = nodes.new("ShaderNodeTexCoord")
    height = nodes.new("ShaderNodeVectorMath")
    height.operation = "DOT_PRODUCT"
    height.inputs[1].default_value = up
    span = nodes.new("ShaderNodeMapRange")
    span.inputs["From Min"].default_value = -1
    ramp = nodes.new("ShaderNodeValToRGB")
    link(coord.outputs["Generated"], height.inputs[0])
    link(height.outputs["Value"], span.inputs["Value"])
    link(span.outputs[0], ramp.inputs[0])
    link(ramp.outputs[0], nodes["Background"].inputs["Color"])
    stops = ramp.color_ramp.elements
    stops[0].position, stops[0].color = 0, (0.03, 0.05, 0.08, 1)
    stops[1].position, stops[1].color = 1, (0.12, 0.3, 0.75, 1)
    for at, colour in ((0.46, (0.08, 0.14, 0.2, 1)), (0.52, (0.9, 0.97, 1, 1)), (0.68, (0.35, 0.6, 0.95, 1))):
        stops.new(at).color = colour
    nodes["Background"].inputs["Strength"].default_value = 0.55


def render(blend: Path, member: str, textures: dict[str, Path], width: int, samples: int, png: Path) -> None:
    pose = POSES[member]
    bpy.ops.wm.open_mainfile(filepath=str(blend))
    scene = bpy.context.scene
    ob = next(o for o in bpy.data.objects if o.type == "MESH")
    paint_materials(ob, textures, prepare_mesh(ob))
    add_spinning_rotor(pose["rotor"])

    cam = bpy.data.cameras.new("cam")
    cam.sensor_width = 36
    cam.lens = pose["f"] / STAGE_W * 36
    cam_ob = bpy.data.objects.new("cam", cam)
    scene.collection.objects.link(cam_ob)
    scene.camera = cam_ob
    flip = Matrix.Diagonal((1, -1, -1, 1))  # Blender's camera looks along -z with y up
    cam_ob.matrix_world = (flip @ Matrix.Translation(pose["t"]) @ Matrix(pose["R"]).to_4x4()).inverted()
    # Lights and sky belong to the picture, not to the tilted helicopter.
    view = cam_ob.matrix_world.to_3x3()
    light_from(scene, view @ Vector((-0.35, 1.0, 0.55)), 4.6, 4, (1, 0.96, 0.88))
    light_from(scene, view @ Vector((0.9, 0.1, -0.5)), 1.0, 15, (0.75, 0.87, 1))
    add_sky(scene, view @ Vector((0, 1, 0)))

    scene.frame_set(1)
    r = scene.render
    r.engine = "CYCLES"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.cycles.use_adaptive_sampling = True
    r.use_motion_blur = True
    r.motion_blur_shutter = 1.0
    r.film_transparent = True
    r.resolution_x, r.resolution_y = width, round(width * STAGE_H / STAGE_W)
    r.image_settings.color_mode = "RGBA"
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "High Contrast"
    r.filepath = str(png)
    bpy.ops.render.render(write_still=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("blend", type=Path, help="the converted HH-65 model (.blend) with its texture beside it")
    ap.add_argument("--only", choices=sorted(POSES), help="just this picture")
    ap.add_argument("--width", type=int, default=3351)
    ap.add_argument("--samples", type=int, default=40)
    ap.add_argument("--out", type=Path, default=OUT)
    args = ap.parse_args()
    blend = args.blend.resolve()
    textures = make_textures(blend.parent / TEXTURE)
    args.out.mkdir(parents=True, exist_ok=True)
    for member in [args.only] if args.only else sorted(POSES):
        png = CACHE / f"copter-{member}.png"
        render(blend, member, textures, args.width, args.samples, png)
        Image.open(png).save(args.out / f"copter-{member}.webp", quality=90, method=4, alpha_quality=100)


if __name__ == "__main__":
    main()
