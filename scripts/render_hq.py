"""Renders the HD frames of the Rescue Control building (Rescue Blade members 3:69 HQ_000
and 3:70 HQ_001) from a 3D model, for the "Grafica: HD" set.

The original is one 256x200 pre-render cut into two 128x200 halves, drawn side by side.
The upscaler blurred its lettering ("SeaBlade 6527" came out garbled) and bent its dishes
and railings. This script rebuilds the building in Blender from the original's layout,
measured in original pixels (x to the right, y down, 1 unit = 1 px): the tower block with
its control cab and roof masts, the main block with railings, satellite dishes, panel
antennas and radomes, the dark window bands, the "SeaBlade 6527" and "RESCUE CONTROL"
signs, the door and the fuel tank. It renders the whole building at 4x from the
original's viewpoint, fits it to the original's silhouette and cuts it into the same two
halves, so placement and collisions stay those of the original.

Run it after scripts/upscale_hd_assets.py, which would overwrite these two files.

Fonts: scripts/fonts/Oswald[wght].ttf and ArchivoBlack-Regular.ttf (SIL OFL).
Needs: pip install bpy pillow numpy
Run from the repository root:  python scripts/render_hq.py [--preview DIR]
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import bpy  # noqa: E402  (bpy must load before bmesh)
import bmesh  # noqa: E402
import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from render_pickups import (  # noqa: E402
    bevel_mod,
    box,
    cylinder,
    link,
    torus,
    look_from,
    material,
    mesh_from_bmesh,
    reset,
    rod,
    setup_render,
)

ROOT = Path(__file__).resolve().parent.parent
FONTS = ROOT / "scripts" / "fonts"
GAME = "rescueblade"
HALVES = ("3_069__HQ_000", "3_070__HQ_001")
W, H = 256, 200
SCALE = 4
CAM_AZ, CAM_EL = 9, 3


def P(x, y, d=0.0):
    """Original pixel (x right, y down) and depth (away from the camera) to Blender."""
    return (x, d, H - y)


def concrete_material(name, rgb, scale=0.45, amount=0.35):
    """Painted concrete: base colour broken up by fine noise, like the original's walls."""
    m = material(name, rgb, rough=0.85)
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    nt.links.new(geo.outputs["Position"], noise.inputs["Vector"])
    noise.inputs["Scale"].default_value = scale
    noise.inputs["Detail"].default_value = 12
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    lo, hi = ramp.color_ramp.elements
    lo.color = tuple(c * (1 - amount) for c in rgb) + (1,)
    hi.color = tuple(min(1, c * (1 + amount)) for c in rgb) + (1,)
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    return m


def emissive(name, rgb, strength=1.0):
    m = material(name, rgb, rough=0.6)
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Emission Color"].default_value = (*rgb, 1)
    p.inputs["Emission Strength"].default_value = strength
    return m


def block(name, x0, y0, x1, y1, d0, d1, mat, bevel=0.0):
    """Box spanning original pixels x0..x1, y0..y1 (y down) and depth d0..d1."""
    return box(name, (x1 - x0, d1 - d0, y1 - y0), ((x0 + x1) / 2, (d0 + d1) / 2, H - (y0 + y1) / 2), mat, bevel)


def text(name, s, font, size, x, y, d, mat, extrude=0.15, align="CENTER", stretch=(1.0, 1.0)):
    """Text standing on the front of a wall, centred on original pixel (x, y)."""
    cu = bpy.data.curves.new(name, "FONT")
    cu.body = s
    cu.font = bpy.data.fonts.load(str(FONTS / font))
    cu.size = size
    cu.extrude = extrude
    cu.align_x = align
    cu.align_y = "CENTER"
    ob = link(bpy.data.objects.new(name, cu), mat)
    ob.rotation_euler = (math.pi / 2, 0, 0)
    ob.location = P(x, y, d)
    ob.scale = (stretch[0], stretch[1], 1)
    return ob


def railing(x0, x1, y_top, y_base, d, mat, posts=8.0, d1=None):
    """Two rails and posts along x (at depth d), or along depth (d..d1) at x0 if d1 is set."""
    r = 0.55
    if d1 is None:
        for yy in (y_top, (y_top + y_base) / 2):
            rod("rail", P(x0, yy, d), P(x1, yy, d), r, mat, 8)
        n = max(1, round((x1 - x0) / posts))
        for i in range(n + 1):
            x = x0 + (x1 - x0) * i / n
            rod("post", P(x, y_top, d), P(x, y_base, d), r, mat, 8)
    else:
        for yy in (y_top, (y_top + y_base) / 2):
            rod("rail", P(x0, yy, d), P(x0, yy, d1), r, mat, 8)
        n = max(1, round((d1 - d) / posts))
        for i in range(n + 1):
            dd = d + (d1 - d) * i / n
            rod("post", P(x0, y_top, dd), P(x0, y_base, dd), r, mat, 8)


def dish(cx, cy, d, radius, yaw, pitch, mat, strut_mat):
    """Parabolic dish facing the camera turned by yaw (degrees, + to the right) and pitched
    up by pitch, with a rolled rim and three feed struts meeting in front of it."""
    rings, segs, depth = 16, 64, radius * 0.32
    bm = bmesh.new()
    centre = bm.verts.new((0, depth, 0))
    prev = None
    for i in range(1, rings + 1):
        r = radius * i / rings
        ring = [bm.verts.new((r * math.cos(2 * math.pi * j / segs), depth * (1 - (r / radius) ** 2),
                              r * math.sin(2 * math.pi * j / segs))) for j in range(segs)]
        for j in range(segs):
            k = (j + 1) % segs
            if prev is None:
                bm.faces.new((centre, ring[j], ring[k]))
            else:
                bm.faces.new((prev[j], ring[j], ring[k], prev[k]))
        prev = ring
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = mesh_from_bmesh("dish", bm, mat)
    sol = ob.modifiers.new("solid", "SOLIDIFY")
    sol.thickness = 0.9
    rim = torus("dish_rim", radius, 0.7, strut_mat)
    rim.rotation_euler = (math.pi / 2, 0, 0)
    rim.parent = ob
    ob.location = P(cx, cy, d)
    ob.rotation_euler = (math.radians(pitch), 0, math.radians(yaw))
    bpy.context.view_layer.update()
    feed = mathutils_vec(0, -radius * 0.7, 0)
    for a in (100, 220, 320):
        edge = mathutils_vec(radius * 0.92 * math.cos(math.radians(a)), 0.3, radius * 0.92 * math.sin(math.radians(a)))
        rod("feed_strut", tuple(ob.matrix_world @ edge), tuple(ob.matrix_world @ feed), 0.6, strut_mat, 6)
    hub = cylinder("feed_horn", 1.4, 2.5, strut_mat, 12)
    hub.location = tuple(ob.matrix_world @ feed)
    hub.rotation_euler = (math.pi / 2 + math.radians(pitch), 0, math.radians(yaw))
    return ob


def mathutils_vec(x, y, z):
    import mathutils

    return mathutils.Vector((x, y, z))


def panel_antenna(cx, y_top, y_panel0, y_panel1, y_base, d, width, mat, pole_mat):
    rod("mast", P(cx, y_top, d), P(cx, y_base, d), 0.9, pole_mat, 12)
    block("panel", cx - width / 2, y_panel0, cx + width / 2, y_panel1, d - 2.2, d + 2.2, mat, 0.8)


def build() -> None:
    wall = concrete_material("wall", (0.13, 0.16, 0.105))
    wall_dark = concrete_material("wall_shade", (0.08, 0.1, 0.07))
    band = material("band", (0.025, 0.03, 0.028), rough=0.25)
    glass = material("glass", (0.01, 0.12, 0.08), rough=0.08)
    white = material("white", (0.72, 0.76, 0.68), rough=0.35)
    metal = material("metal", (0.45, 0.48, 0.47), rough=0.35, metal=0.8)
    strut = material("strut", (0.06, 0.065, 0.07), rough=0.4)
    sign_red = material("sign_red", (0.62, 0.075, 0.015), rough=0.5)
    sign_text = material("sign_text", (0.95, 0.82, 0.62), rough=0.5)
    sign_white = material("sign_white", (0.55, 0.68, 0.75), rough=0.45)
    ink = material("ink", (0.008, 0.01, 0.012), rough=0.5)
    tank = material("tank", (0.62, 0.78, 0.62), rough=0.3, coat=0.4)
    tank_text = material("tank_text", (0.02, 0.35, 0.05), rough=0.4)
    door = material("door", (0.0, 0.012, 0.002), rough=0.7)

    # ---- the two blocks, walls split by dark window bands (y 120-127, 155-163, 192-200)
    bands = ((120, 127.5), (155, 163), (192, 200))
    slabs = ((92, 120), (127.5, 155), (163, 192))
    for x0, x1, d0, d1, mat in ((24, 104, -10, 30, wall), (104, 250, 0, 60, wall)):
        for y0, y1 in slabs:
            block("wall", x0, y0, x1, y1, d0, d1, mat, 0.4)
        for y0, y1 in bands:
            block("band", x0 + 0.5, y0, x1 - 0.5, y1, d0 + 1.2, d1 - 1.2, band)
        block("roof_lip", x0 - 0.6, 90.5, x1 + 0.6, 92.5, d0 - 0.6, d1 + 0.6, mat, 0.3)
    # tower block's shaded right flank continues back to the main block
    block("flank", 103, 92, 106, 200, -10, 0, wall_dark)

    # ---- control cab on the tower block: base, slanted glass, roof slab
    block("cab_base", 33, 82, 108, 88, -6, 24, wall, 0.4)
    bm = bmesh.new()
    # frustum: narrow at the bottom (x 37-104), wide at the top (x 30-111)
    bottom = [(37, -4), (104, -4), (104, 22), (37, 22)]
    top = [(30, -9), (111, -9), (111, 27), (30, 27)]
    vb = [bm.verts.new(P(x, 82, d)) for x, d in bottom]
    vt = [bm.verts.new(P(x, 58, d)) for x, d in top]
    bm.faces.new(vb[::-1])
    bm.faces.new(vt)
    for i in range(4):
        bm.faces.new((vb[i], vb[(i + 1) % 4], vt[(i + 1) % 4], vt[i]))
    mesh_from_bmesh("cab_glass", bm, glass, smooth=False)
    for x in (30, 44, 57, 70, 84, 97, 111):  # mullions on the front
        t = (x - 30) / 81
        rod("mullion", P(37 + 67 * t, 82, -4.4), P(x, 58, -9.4), 0.55, metal, 6)
    block("cab_roof", 28, 53, 113, 58, -11, 29, wall, 0.5)
    railing(36, 105, 45, 53, -8, metal, 6)
    # cab roof equipment: two radomes, a Y aerial, a cluster of panel antennas, a panel mast
    for cx, cy, r in ((63, 46, 6.5), (80, 46, 6.0)):
        s = cylinder("radome_foot", r * 0.6, 3, metal, 16)
        s.location = P(cx, cy + r * 0.7, 8)
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=16, radius=r)
        sp = mesh_from_bmesh("radome", bm, white)
        sp.location = P(cx, cy, 8)
    rod("y_mast", P(60, 18, 4), P(60, 50, 4), 0.7, metal, 8)
    rod("y_arm", P(60, 26, 4), P(55, 16, 4), 0.6, metal, 8)
    rod("y_arm", P(60, 26, 4), P(66, 16, 4), 0.6, metal, 8)
    for cx, y0, y1 in ((66, 21, 41), (70, 15, 40), (74, 21, 38)):
        panel_antenna(cx, y0 - 2, y0, y1, 48, 12 + (cx - 70) * 0.5, 3.2, white, metal)
    panel_antenna(95, 12, 15, 37, 53, 2, 10, white, metal)

    # ---- railings on the roofs
    railing(26, 104, 82.5, 91, -9, metal, 7)
    railing(104, 240, 82.5, 91, 1, metal, 7)
    railing(240, 240, 82.5, 91, 1, metal, posts=7, d1=58)

    # ---- main roof equipment
    dish(133, 74, 20, 15.5, -35, 12, white, strut)
    rod("dish_mount", P(133, 80, 26), P(133, 91, 26), 2.0, metal, 10)
    dish(206, 64, 22, 22.5, -8, 14, white, strut)
    rod("dish_mount", P(206, 72, 30), P(206, 91, 30), 2.4, metal, 10)
    panel_antenna(174, 22, 27, 49, 91, 4, 8.5, white, metal)
    panel_antenna(236, 50, 53, 70, 91, 4, 7.5, white, metal)

    # ---- radomes and small dishes on the walls
    for cx, cy, r in ((49, 97, 7.5), (69, 97.5, 12.5), (221.5, 122.5, 7.5), (241, 120, 11.5)):
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=40, v_segments=20, radius=r)
        sp = mesh_from_bmesh("radome", bm, white)
        dd = -10 if cx < 104 else 0
        sp.location = P(cx, cy, dd - r * 0.55)
    dish(35, 116, -12, 10.5, -30, 0, white, strut)
    dish(211, 146, -2, 10.5, -35, -5, white, strut)

    # ---- signs
    block("seablade_sign", 38, 128.5, 70.5, 153, -11.2, -10, sign_white, 0.2)
    block("seablade_stripe", 38, 151, 70.5, 154, -11.4, -10, material("stripe", (0.2, 0.45, 0.7)), 0.0)
    text("seablade", "SeaBlade", "Oswald[wght].ttf", 8.5, 54.2, 134.0, -11.4, ink, 0.1, stretch=(1.05, 1.0))
    text("number", "6527", "Oswald[wght].ttf", 22.0, 54.2, 144.5, -11.4, ink, 0.15, stretch=(1.25, 1.0))
    block("rescue_sign", 146, 128.5, 198, 155.5, -1.4, 0, sign_red, 0.2)
    text("rescue", "RESCUE", "Oswald[wght].ttf", 21.0, 172, 135.0, -1.6, sign_text, 0.12, stretch=(1.0, 1.0))
    text("control", "CONTROL", "Oswald[wght].ttf", 21.0, 172, 148.6, -1.6, sign_text, 0.12, stretch=(0.92, 1.0))

    # ---- door and fuel tank
    block("door", 175, 170, 196, 200, -0.6, 2, door)
    t = cylinder("tank", 12.5, 40, tank, 48)
    t.rotation_euler = (0, math.pi / 2, 0)
    t.location = P(231, 187.5, -6)
    bevel_mod(t, 5.0, 6)
    for cx in (224, 241):
        c = cylinder("tank_dome", 6, 6, tank, 32)
        c.location = P(cx, 176, -6)
        bevel_mod(c, 1.5, 3)
    text("fuel", "FUEL", "ArchivoBlack-Regular.ttf", 14.0, 231, 189, -18.6, tank_text, 0.3, stretch=(0.95, 1.0))


def fit(render: Path) -> Image.Image:
    """Scales the render to the original's width (both halves side by side) and stands it on
    the original's bottom edge."""
    src = ROOT / "extracted" / GAME / "assets" / "bitmaps"
    whole = Image.new("RGBA", (W, H))
    for i, stem in enumerate(HALVES):
        whole.alpha_composite(Image.open(src / f"{stem}.png").convert("RGBA"), (i * 128, 0))
    a = np.asarray(whole)[..., 3]
    ys, xs = np.nonzero(a > 96)
    ox0, ox1, oy0, oy1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
    img = Image.open(render).convert("RGBA")
    al = np.asarray(img.getchannel("A"))
    if al[0].any() or al[-1].any() or al[:, 0].any() or al[:, -1].any():
        raise SystemExit("the building touches the frame edge; raise the ortho scale")
    bb = img.getchannel("A").point(lambda v: 255 if v > 96 else 0).getbbox()
    # one scale for both axes, from the width; the building stands on the original's bottom
    crop = img.crop(bb)
    k = (ox1 - ox0) * SCALE / crop.width
    crop = crop.resize(((ox1 - ox0) * SCALE, round(crop.height * k)), Image.LANCZOS)
    out = Image.new("RGBA", (W * SCALE, H * SCALE))
    out.alpha_composite(crop, (ox0 * SCALE, max(0, oy1 * SCALE - crop.height)))
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--preview", help="write the fitted PNG here instead of the assets")
    ap.add_argument("--samples", type=int, default=128)
    args = ap.parse_args()
    reset()
    build()
    loc, rot = look_from(CAM_AZ, CAM_EL, P(137, 106, 20), dist=600)
    side = W * SCALE * 2
    setup_render(side, side, 300, loc, rot, (math.radians(50), 0, math.radians(-50)), sun_energy=4.0, sky=0.45)
    bpy.context.scene.cycles.samples = args.samples
    bpy.context.scene.camera.data.clip_end = 2000
    raw = Path("/tmp") / "hq_raw.png"
    bpy.context.scene.render.filepath = str(raw)
    bpy.ops.render.render(write_still=True)
    whole = fit(raw)
    halves = {stem: whole.crop((i * 128 * SCALE, 0, (i + 1) * 128 * SCALE, H * SCALE)) for i, stem in enumerate(HALVES)}
    if args.preview:
        Path(args.preview).mkdir(parents=True, exist_ok=True)
        whole.save(Path(args.preview) / "hq_whole.png")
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
    print(f"{GAME}: {len(halves)} building halves")


if __name__ == "__main__":
    main()
