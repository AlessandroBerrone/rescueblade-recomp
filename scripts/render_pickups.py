"""Renders HD frames of the fuel barrel and tool box pickups and of the bell buoy from simple
3D models, for the "Graphics: HD" set.

The originals (members 3:85 FUELBA~2 and 3:86 TOOLBO~1, 32x20 in both games) are tiny
pre-renders: an upscaler has too little to work with, so the barrel came out as a smeared
green tube and the tools in the box as a pink blur. This script builds the two objects in
Blender (a green steel drum lying on its side; an open red tool box with two screwdrivers
and a spanner sticking out), renders them from the original's viewpoint, and
fits each render to the original's silhouette, so size, registration and collisions stay
those of the original. The bell buoy (3:101 Buoy_001, 32x64) gets the same treatment: a red
lattice tower with its bell, number plates and lantern on a round float.

Run it after scripts/upscale_hd_assets.py, which would overwrite these files.

Needs: pip install bpy pillow numpy
Run from the repository root:  python scripts/render_pickups.py [--preview DIR]
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import bpy  # noqa: E402  (bpy must load before bmesh)
import bmesh  # noqa: E402
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
GAMES = ("rescueblade", "bermuda")
SCALE = 4
SAMPLES = 96
OVERSAMPLE = 3  # render bigger than needed, then fit down to the original's silhouette


# ---------------------------------------------------------------- scene helpers

def reset() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)


def material(name, rgb, rough=0.4, metal=0.0, coat=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*rgb, 1)
    p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metal
    if coat:
        p.inputs["Coat Weight"].default_value = coat
    return m


def link(ob, mat=None):
    bpy.context.collection.objects.link(ob)
    if mat is not None:
        ob.data.materials.append(mat)
    return ob


def mesh_from_bmesh(name, bm, mat=None, smooth=True):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    if smooth:
        for poly in me.polygons:
            poly.use_smooth = True
    return link(bpy.data.objects.new(name, me), mat)


def bevel_mod(ob, width, segments=3):
    b = ob.modifiers.new("bevel", "BEVEL")
    b.width = width
    b.segments = segments
    b.limit_method = "ANGLE"
    return b


def box(name, size, loc, mat, bevel=0.0):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    ob = mesh_from_bmesh(name, bm, mat, smooth=False)
    ob.location = loc
    if bevel:
        bevel_mod(ob, bevel)
    return ob


def cylinder(name, r, depth, mat, segments=64, smooth=True):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=segments, radius1=r, radius2=r, depth=depth)
    ob = mesh_from_bmesh(name, bm, mat, smooth=False)
    if smooth:
        ob.data.shade_smooth()
        ob.modifiers.new("ws", "WEIGHTED_NORMAL")
        ob.data.set_sharp_from_angle(angle=math.radians(40))
    return ob


def torus(name, major, minor, mat):
    """Built by hand: bpy.ops would need a context with an active object."""
    ob = link(bpy.data.objects.new(name, bpy.data.meshes.new(name)), mat)
    verts, faces = [], []
    n, m = 96, 16
    for i in range(n):
        u = 2 * math.pi * i / n
        for j in range(m):
            v = 2 * math.pi * j / m
            rr = major + minor * math.cos(v)
            verts.append((rr * math.cos(u), rr * math.sin(u), minor * math.sin(v)))
    for i in range(n):
        for j in range(m):
            a, b = i * m + j, i * m + (j + 1) % m
            c, d = ((i + 1) % n) * m + (j + 1) % m, ((i + 1) % n) * m + j
            faces.append((a, b, c, d))
    ob.data.from_pydata(verts, [], faces)
    ob.data.shade_smooth()
    return ob


def extruded(name, outline, thickness, mat, bevel=0.0):
    """A flat part (spanner) from a 2D outline in the XY plane, extruded along Z."""
    bm = bmesh.new()
    vs = [bm.verts.new((x, y, -thickness / 2)) for x, y in outline]
    f = bm.faces.new(vs)
    r = bmesh.ops.extrude_face_region(bm, geom=[f])
    top = [e for e in r["geom"] if isinstance(e, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, vec=(0, 0, thickness), verts=top)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = mesh_from_bmesh(name, bm, mat, smooth=False)
    if bevel:
        bevel_mod(ob, bevel, 2)
    return ob


def setup_render(width, height, ortho_scale, cam_loc, cam_rot, sun_rot, sun_energy=3.2, sky=0.6):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = SAMPLES
    sc.cycles.use_denoising = True
    sc.render.film_transparent = True
    sc.render.resolution_x = width
    sc.render.resolution_y = height
    sc.render.image_settings.color_mode = "RGBA"
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "Medium High Contrast"
    world = bpy.data.worlds.new("sky")
    sc.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.9, 0.93, 1.0, 1)
    bg.inputs["Strength"].default_value = sky
    sun = link(bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN")))
    sun.data.energy = sun_energy
    sun.data.angle = math.radians(8)
    sun.rotation_euler = sun_rot
    cam = bpy.data.cameras.new("cam")
    cam.type = "ORTHO"
    cam.ortho_scale = ortho_scale
    cam_ob = link(bpy.data.objects.new("cam", cam))
    cam_ob.location = cam_loc
    cam_ob.rotation_euler = cam_rot
    sc.camera = cam_ob


def look_from(az_deg, el_deg, target=(0.0, 0.0, 0.0), dist=10.0):
    """Camera location and rotation looking at target from azimuth/elevation (degrees);
    azimuth 0 looks along +Y (camera on -Y)."""
    az, el = math.radians(az_deg), math.radians(el_deg)
    loc = (
        target[0] + dist * math.cos(el) * math.sin(az),
        target[1] - dist * math.cos(el) * math.cos(az),
        target[2] + dist * math.sin(el),
    )
    rot = (math.pi / 2 - el, 0, az)
    return loc, rot


# ---------------------------------------------------------------- the two models

def build_barrel() -> None:
    """A 200 l steel drum lying on its side, axis along X, left end towards the camera."""
    green = material("paint", (0.0, 0.5, 0.06), rough=0.3, coat=0.25)
    dark = material("lid", (0.0, 0.2, 0.025), rough=0.45)
    steel = material("bung", (0.55, 0.57, 0.55), rough=0.35, metal=1.0)
    r, length = 0.29, 1.0
    body = cylinder("drum", r, length, green)
    body.rotation_euler = (0, math.pi / 2, 0)
    # rolled chimes at the two ends and the two rolling hoops pressed into the shell
    for x, minor in ((-length / 2, 0.016), (length / 2, 0.016), (-length / 6, 0.008), (length / 6, 0.008)):
        t = torus("ring", r + minor * 0.2, minor, green)
        t.rotation_euler = (0, math.pi / 2, 0)
        t.location.x = x
    # the lids sit a little inside the chimes, a shade darker
    for side in (-1, 1):
        lid = cylinder("lid", r - 0.012, 0.01, dark)
        lid.rotation_euler = (0, math.pi / 2, 0)
        lid.location.x = side * (length / 2 - 0.012)
    for y, z, rr in ((0.13, 0.11, 0.032), (-0.16, 0.06, 0.022)):
        cap = cylinder("bung", rr, 0.03, steel, segments=24)
        cap.rotation_euler = (0, math.pi / 2, 0)
        cap.location = (-length / 2 - 0.004, y, z)
        cap2 = cylinder("bung2", rr, 0.03, steel, segments=24)
        cap2.rotation_euler = (0, math.pi / 2, 0)
        cap2.location = (length / 2 + 0.004, y, z)


def spanner_outline():
    """Open-end spanner, about 0.26 m long, shaft along +X, jaw at +X."""
    w = 0.012  # half width of the shaft
    # jaw: a ring of radius rr around (cx, 0), open towards +X
    cx, rr, gap = 0.11, 0.032, 0.014
    a0 = math.asin(gap / rr)
    pts = [(-0.10, -w), (0.083, -w)]
    for i in range(20):
        a = math.radians(-125 + (125 - math.degrees(a0) - 8) * i / 19)
        pts.append((cx + rr * math.cos(a), rr * math.sin(a)))
    pts += [(cx + 0.02, -gap), (cx - 0.006, -gap * 0.8), (cx - 0.006, gap * 0.8), (cx + 0.02, gap)]
    for i in range(20):
        a = math.radians(math.degrees(a0) + 8 + (125 - math.degrees(a0) - 8) * i / 19)
        pts.append((cx + rr * math.cos(a), rr * math.sin(a)))
    pts += [(0.083, w), (-0.10, w)]
    # small ring end at -X
    for i in range(16):
        a = math.radians(70 + 220 * i / 15)
        pts.append((-0.11 + 0.02 * math.cos(a), 0.02 * math.sin(a)))
    return pts


def build_toolbox() -> None:
    """An open red steel tool box, two screwdrivers leaning out of it and a spanner lying
    across the right wall with its jaw sticking out, as in the original."""
    red = material("red", (0.5, 0.0, 0.0), rough=0.45)
    inside = material("inside", (0.06, 0.002, 0.002), rough=0.7)
    chrome = material("chrome", (0.95, 0.95, 0.98), rough=0.3, metal=1.0)
    beige = material("handle", (0.9, 0.62, 0.5), rough=0.4)
    greenh = material("green", (0.2, 0.5, 0.15), rough=0.4)
    L, D, H, t = 0.42, 0.26, 0.27, 0.012
    box("bottom", (L, D, t), (0, 0, t / 2), red, 0.004)
    box("front", (L, t, H), (0, -D / 2 + t / 2, H / 2), red, 0.004)
    box("back", (L, t, H), (0, D / 2 - t / 2, H / 2), red, 0.004)
    box("left", (t, D, H), (-L / 2 + t / 2, 0, H / 2), red, 0.004)
    box("right", (t, D, H), (L / 2 - t / 2, 0, H / 2), red, 0.004)
    box("cavity", (L - 2 * t, D - 2 * t, 0.004), (0, 0, H * 0.7), inside)
    for y in (-D / 2 + t / 2, D / 2 - t / 2):
        lip = cylinder("lip", 0.009, L, red, segments=16)
        lip.rotation_euler = (0, math.pi / 2, 0)
        lip.location = (0, y, H)

    def screwdriver(x, y, lean, ring):
        grip = cylinder("grip", 0.032, 0.18, beige, segments=24)
        grip.rotation_euler = (math.radians(10), math.radians(lean), 0)
        grip.location = (x, y, H + 0.04)
        band = cylinder("band", 0.033, 0.04, greenh if ring else beige, segments=24)
        band.parent = grip
        band.location = (0, 0, -0.07)
        shaft = cylinder("shaft", 0.006, 0.06, chrome, segments=12)
        shaft.parent = grip
        shaft.location = (0, 0, -0.12)

    screwdriver(-0.07, -0.05, 60, True)
    screwdriver(0.04, -0.02, 58, False)
    span = extruded("spanner", spanner_outline(), 0.008, chrome, 0.002)
    span.scale = (1.6, 1.6, 1.6)
    span.rotation_euler = (math.radians(90), math.radians(-6), 0)
    span.location = (0.2, -0.09, H + 0.015)


def rod(name, p0, p1, r, mat, segments=12):
    """A cylinder from point p0 to point p1."""
    import mathutils

    a, b = mathutils.Vector(p0), mathutils.Vector(p1)
    ob = cylinder(name, r, (b - a).length, mat, segments=segments)
    ob.location = (a + b) / 2
    ob.rotation_mode = "QUATERNION"
    ob.rotation_quaternion = (b - a).to_track_quat("Z", "Y")
    return ob


def build_buoy() -> None:
    """A bell buoy: round float (red top, white waterline band, dark bottom), a four-legged
    red lattice tower with cross braces, two white-framed number plates, a brass bell
    inside, a railing ring at the top and a white lantern with a red cap. One leg faces the
    camera, with a plate on each face beside it, as in the original."""
    red = material("red", (0.5, 0.006, 0.004), rough=0.4, coat=0.15)
    white = material("white", (0.85, 0.85, 0.82), rough=0.45)
    hull = material("hull", (0.05, 0.07, 0.06), rough=0.6)
    brass = material("brass", (1.0, 0.78, 0.3), rough=0.25, metal=1.0)
    lamp = material("lamp", (1.0, 0.97, 0.88), rough=0.3)
    # float: stacked discs with large bevels, so it reads as one rounded body
    for name, r, h, z, mat, bev in (
        ("hull", 0.46, 0.2, 0.1, hull, 0.08),
        ("band", 0.52, 0.07, 0.23, white, 0.025),
        ("deck", 0.52, 0.3, 0.41, red, 0.13),
    ):
        ob = cylinder(name, r, h, mat, segments=64)
        ob.location.z = z
        bevel_mod(ob, bev, 5)
    # tower: four legs from the deck up to a narrow head
    z0, z1, rb, rt = 0.52, 1.9, 0.4, 0.12
    legs = [math.radians(-90 + 90 * i) for i in range(4)]

    def leg_at(a, z):
        t = (z - z0) / (z1 - z0)
        rr = rb + (rt - rb) * t
        return (rr * math.cos(a), rr * math.sin(a), z)

    for a in legs:
        rod("leg", leg_at(a, z0), leg_at(a, z1), 0.032, red)
    # horizontal hoops and X braces between neighbouring legs
    levels = (z0, 0.92, 1.34, z1)
    for i in range(4):
        a, b = legs[i], legs[(i + 1) % 4]
        for z in levels[1:-1]:
            rod("hoop", leg_at(a, z), leg_at(b, z), 0.02, red)
        for za, zb in zip(levels[:-1], levels[1:]):
            rod("brace", leg_at(a, za), leg_at(b, zb), 0.016, red)
            rod("brace", leg_at(b, za), leg_at(a, zb), 0.016, red)
    # number plates on the two faces either side of the front leg
    zp = 1.17
    t = (zp - z0) / (z1 - z0)
    face = (rb + (rt - rb) * t) * math.cos(math.radians(45)) + 0.012
    tilt = math.atan2(rb - rt, z1 - z0) * math.cos(math.radians(45))
    for a in (math.radians(-45), math.radians(-135)):
        for name, size, off, mat in (("plate_frame", 0.26, 0.0, white), ("plate", 0.19, 0.004, red)):
            pl = box(name, (size, 0.01, size), (0, 0, 0), mat)
            rr = face + off
            pl.location = (rr * math.cos(a), rr * math.sin(a), zp)
            pl.rotation_euler = (-tilt, 0, a + math.pi / 2)
    # brass bell hanging inside, under the plates
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=32, radius1=0.17, radius2=0.08, depth=0.28)
    bell = mesh_from_bmesh("bell", bm, brass)
    bell.location.z = 0.84
    # railing ring at the top, carried on four struts from the head
    ring = torus("ring", 0.34, 0.02, red)
    ring.location.z = 1.98
    for a in legs:
        rod("strut", leg_at(a, z1), (0.34 * math.cos(a), 0.34 * math.sin(a), 1.98), 0.018, red)
    head = cylinder("head", 0.15, 0.05, red, segments=32)
    head.location.z = 1.92
    lantern = cylinder("lantern", 0.1, 0.18, lamp, segments=32)
    lantern.location.z = 2.04
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=32, radius1=0.105, radius2=0.02, depth=0.15)
    cap = mesh_from_bmesh("cap", bm, red)
    cap.location.z = 2.2



def sphere(name, r, mat, loc=(0, 0, 0), scale=(1, 1, 1), segs=32):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=segs // 2, radius=r)
    ob = mesh_from_bmesh(name, bm, mat)
    ob.location = loc
    ob.scale = scale
    return ob


def wood_material(name, rgb):
    """Planks: base colour streaked along X by a stretched noise."""
    m = material(name, rgb, rough=0.7)
    nt = m.node_tree
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    mapping = nt.nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (2.0, 40.0, 40.0)
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 3.0
    noise.inputs["Detail"].default_value = 8
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    lo, hi = ramp.color_ramp.elements
    lo.color = tuple(c * 0.55 for c in rgb) + (1,)
    hi.color = tuple(min(1, c * 1.25) for c in rgb) + (1,)
    nt.links.new(geo.outputs["Position"], mapping.inputs["Vector"])
    nt.links.new(mapping.outputs["Vector"], noise.inputs["Vector"])
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], nt.nodes["Principled BSDF"].inputs["Base Color"])
    return m


def build_treasure() -> None:
    """An open wooden chest with gold bands, its arched lid thrown back, heaped with gold."""
    wood = wood_material("wood", (0.2, 0.05, 0.01))
    gold = material("gold", (1.0, 0.72, 0.12), rough=0.25, metal=1.0)
    coin = material("coin", (1.0, 0.78, 0.2), rough=0.2, metal=1.0)
    ruby = material("ruby", (0.7, 0.01, 0.02), rough=0.05)
    emerald = material("emerald", (0.02, 0.5, 0.12), rough=0.05)
    L, D, H = 0.5, 0.32, 0.24
    box("chest", (L, D, H), (0, 0, H / 2), wood, 0.006)
    # gold bands: round the ends and the middle, and along the top rim
    for x in (-L / 2 + 0.035, 0.0, L / 2 - 0.035):
        box("band", (0.045, D + 0.012, H + 0.006), (x, 0, H / 2), gold, 0.003)
    box("rim_front", (L + 0.012, 0.02, 0.022), (0, -D / 2, H - 0.008), gold, 0.003)
    box("rim_back", (L + 0.012, 0.02, 0.022), (0, D / 2, H - 0.008), gold, 0.003)
    box("lock", (0.06, 0.012, 0.07), (0, -D / 2 - 0.006, H - 0.05), gold, 0.004)
    # lid: half a cylinder along X, hinged at the back edge and opened ~115 degrees
    lid = bpy.data.objects.new("lid", None)
    bpy.context.collection.objects.link(lid)
    lid.location = (0, D / 2, H)
    rr = D / 2

    def arch(name, x0, x1, r, mat, thick):
        """Half cylinder from x0 to x1, radius r, its open side down, front edge at y=0."""
        bm = bmesh.new()
        segs = 24
        for i in range(segs + 1):
            a = math.pi * i / segs
            for x in (x0, x1):
                bm.verts.new((x, -rr - r * math.cos(a), r * math.sin(a)))
        bm.verts.ensure_lookup_table()
        for i in range(segs):
            v = bm.verts
            bm.faces.new((v[2 * i], v[2 * i + 1], v[2 * i + 3], v[2 * i + 2]))
        ob = mesh_from_bmesh(name, bm, mat)
        sol = ob.modifiers.new("solid", "SOLIDIFY")
        sol.thickness = thick
        ob.parent = lid
        return ob

    arch("lid_shell", -L / 2, L / 2, rr, wood, 0.015)
    for x in (-L / 2 + 0.035, 0.0, L / 2 - 0.035):
        arch("lid_band", x - 0.023, x + 0.023, rr + 0.006, gold, 0.01)
    lid.rotation_euler = (math.radians(-100), 0, 0)
    # the hoard: coins piled into a mound above the rim, a few gems on top
    rng = np.random.default_rng(3)
    for _ in range(140):
        u, v = rng.uniform(-1, 1, 2)
        if u * u + v * v > 1:
            continue
        x, y = u * (L / 2 - 0.03), v * (D / 2 - 0.03)
        z = H - 0.01 + 0.07 * (1 - u * u - v * v) + rng.uniform(0, 0.012)
        c = cylinder("coin", 0.022, 0.006, coin, 16)
        c.location = (x, y, z)
        c.rotation_euler = tuple(rng.uniform(-0.6, 0.6, 3))
    for (x, y, mat) in ((-0.1, -0.04, ruby), (0.08, 0.02, emerald), (0.02, -0.07, ruby)):
        sphere("gem", 0.025, mat, (x, y, H + 0.07), (1, 1, 0.8), 16)
    necklace = torus("necklace", 0.06, 0.008, gold)
    necklace.location = (0.15, -0.12, H + 0.01)
    necklace.rotation_euler = (math.radians(70), 0, math.radians(20))


def build_steam_vent() -> None:
    """A low steel dome over a vent, with a valve stem and T handle on top and a pipe elbow."""
    steel = material("steel", (0.32, 0.36, 0.3), rough=0.6, metal=0.4)
    dark = material("dark_steel", (0.12, 0.13, 0.12), rough=0.5, metal=0.6)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=48, v_segments=24, radius=0.3)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < -1e-4], context="VERTS")
    dome = mesh_from_bmesh("dome", bm, steel)
    dome.scale = (1, 1, 0.85)
    c = cylinder("skirt", 0.31, 0.03, dark, 48)
    c.location = (0, 0, 0.0)
    rod("stem", (0, 0, 0.2), (0, 0, 0.36), 0.025, steel)
    rod("handle", (-0.07, 0, 0.36), (0.07, 0, 0.36), 0.015, dark)
    rod("pipe", (0.2, 0, 0.04), (0.34, 0, 0.04), 0.05, dark)
    t = torus("elbow", 0.06, 0.05, dark)
    t.location = (0.34, 0, -0.02)
    t.rotation_euler = (math.pi / 2, 0, 0)
    rod("pipe_end", (0.4, 0, -0.02), (0.4, 0, -0.1), 0.05, dark)


def build_claw() -> None:
    """The submarine's grab claw: a hub with two hooked jaws opening downwards."""
    metal = material("claw_metal", (0.2, 0.22, 0.32), rough=0.35, metal=0.8)
    dark = material("claw_dark", (0.05, 0.05, 0.08), rough=0.4, metal=0.6)
    hub = cylinder("hub", 0.09, 0.08, metal, 32)
    hub.location = (0, 0, 0.3)
    box("plate", (0.3, 0.1, 0.04), (0, 0, 0.36), dark, 0.01)
    rod("cable", (0, 0, 0.38), (0, 0, 0.45), 0.012, dark)
    for sx in (-1, 1):
        pts = [(0.06, 0.28), (0.2, 0.22), (0.26, 0.1), (0.24, -0.02), (0.16, -0.1)]
        for (x0, z0), (x1, z1) in zip(pts, pts[1:]):
            rod("jaw", (sx * x0, 0, z0), (sx * x1, 0, z1), 0.035, metal)
            sphere("joint", 0.04, metal, (sx * x1, 0, z1), (1, 1, 1), 16)
        box("pad", (0.08, 0.08, 0.05), (sx * 0.14, 0, -0.12), dark, 0.01)


def coconut(loc, mat, tuft_mat, scale=1.0, tilt=(0, 0, 0)):
    """A husked coconut: an egg drawn to a point at the top, with a tuft of fibres."""
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=24, radius=0.1 * scale)
    for v in bm.verts:
        t = max(0.0, v.co.z / (0.1 * scale))
        k = 1 - 0.55 * t ** 1.5
        v.co.x *= k
        v.co.y *= k
        v.co.z *= 1.35
    nut = mesh_from_bmesh("coconut", bm, mat)
    nut.location = loc
    nut.rotation_euler = tilt
    for i in range(7):
        a = 2 * math.pi * i / 7
        top = (loc[0] + 0.035 * scale * math.cos(a), loc[1] + 0.035 * scale * math.sin(a), loc[2] + 0.2 * scale)
        rod("fibre", (loc[0], loc[1], loc[2] + 0.12 * scale), top, 0.007 * scale, tuft_mat, 6)
    return nut


def husk_material():
    """Golden-brown husk with fibres running from the stalk to the tip."""
    m = material("husk", (0.42, 0.3, 0.1), rough=0.8)
    nt = m.node_tree
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    mapping = nt.nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (60.0, 60.0, 4.0)
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 1.0
    noise.inputs["Detail"].default_value = 6
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    lo, hi = ramp.color_ramp.elements
    lo.color = (0.12, 0.065, 0.015, 1)
    hi.color = (0.5, 0.33, 0.08, 1)
    nt.links.new(geo.outputs["Position"], mapping.inputs["Vector"])
    nt.links.new(mapping.outputs["Vector"], noise.inputs["Vector"])
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], nt.nodes["Principled BSDF"].inputs["Base Color"])
    return m


def build_coconut() -> None:
    coconut((0, 0, 0), husk_material(), material("tuft", (0.25, 0.17, 0.06), rough=0.8))


def build_coconuts() -> None:
    """A bunch of nine coconuts in two rows."""
    husk = husk_material()
    tuft = material("tuft", (0.25, 0.17, 0.06), rough=0.8)
    rng = np.random.default_rng(5)
    for row, (z, y, xs) in enumerate(((0.0, 0.05, (-0.27, -0.09, 0.09, 0.27)), (-0.2, -0.05, (-0.36, -0.18, 0.0, 0.18, 0.36)))):
        for x in xs:
            coconut((x + rng.uniform(-0.02, 0.02), y, z + rng.uniform(-0.03, 0.03)), husk, tuft,
                    rng.uniform(1.2, 1.35), tuple(rng.uniform(-0.3, 0.3, 3)))


# ---------------------------------------------------------------- fitting

def fit_to(render: Path, original: Path) -> Image.Image:
    """Scales the render so that its silhouette fills the original's, SCALE times larger."""
    src = np.asarray(Image.open(original).convert("RGBA"))
    ys, xs = np.nonzero(src[..., 3] > 96)
    ox0, ox1, oy0, oy1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
    img = Image.open(render).convert("RGBA")
    a = np.asarray(img.getchannel("A"))
    if a[0].any() or a[-1].any() or a[:, 0].any() or a[:, -1].any():
        raise SystemExit(f"{render}: the model touches the frame edge; raise its ortho scale")
    bb = img.getchannel("A").point(lambda a: 255 if a > 96 else 0).getbbox()
    crop = img.crop(bb)
    tw, th = (ox1 - ox0) * SCALE, (oy1 - oy0) * SCALE
    s = min(tw / crop.width, th / crop.height)
    crop = crop.resize((max(1, round(crop.width * s)), max(1, round(crop.height * s))), Image.LANCZOS)
    out = Image.new("RGBA", (src.shape[1] * SCALE, src.shape[0] * SCALE), (0, 0, 0, 0))
    x = ox0 * SCALE + (tw - crop.width) // 2
    y = oy0 * SCALE + (th - crop.height) // 2
    out.alpha_composite(crop, (x, y))
    return out


PICKUPS = {
    # stem: (builder, camera azimuth, elevation, target, ortho scale, sun rotation[, games])
    "3_085__FUELBA_2": (build_barrel, -14, 10, (0, 0, 0), 1.4, (math.radians(50), 0, math.radians(35))),
    "3_086__TOOLBO_1": (build_toolbox, -20, 24, (0.08, 0, 0.18), 1.0, (math.radians(45), 0, math.radians(-40))),
    "3_101__Buoy_001": (build_buoy, -6, 10, (0, 0, 1.05), 2.6, (math.radians(45), 0, math.radians(40))),
    "3_084__TREASU_1": (build_treasure, -20, 22, (0, 0.05, 0.2), 1.1, (math.radians(45), 0, math.radians(-30))),
    "3_160__STEAMV_2": (build_steam_vent, -10, 18, (0.05, 0, 0.1), 1.0, (math.radians(45), 0, math.radians(-30)), ("rescueblade",)),
    "3_197__Claw_001": (build_claw, 0, 8, (0, 0, 0.15), 0.8, (math.radians(45), 0, math.radians(-30)), ("rescueblade",)),
    "3_199__COCONU_2": (build_coconuts, -10, 15, (0, 0, -0.1), 1.2, (math.radians(45), 0, math.radians(-30)), ("bermuda",)),
    "3_200__COCONU_3": (build_coconut, -10, 10, (0, 0, 0.03), 0.5, (math.radians(45), 0, math.radians(-30)), ("bermuda",)),
}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--preview", help="write the fitted PNGs here instead of the assets")
    ap.add_argument("--only", nargs="*", help="render only these bitmaps (file stems)")
    args = ap.parse_args()
    results = {}
    for stem, (build, az, el, target, ortho, sun_rot, *rest) in PICKUPS.items():
        if args.only and stem not in args.only:
            continue
        games = rest[0] if rest else GAMES
        reset()
        build()
        original = ROOT / "extracted" / games[0] / "assets" / "bitmaps" / f"{stem}.png"
        w, h = Image.open(original).size
        loc, rot = look_from(az, el, target)
        k = SCALE * OVERSAMPLE
        side = max(w, h) * k  # square: the ortho scale spans the whole side
        setup_render(side, side, ortho, loc, rot, sun_rot)
        raw = Path("/tmp") / f"pickup_{stem}.png"
        bpy.context.scene.render.filepath = str(raw)
        bpy.ops.render.render(write_still=True)
        results[stem] = (fit_to(raw, original), games)
    if args.preview:
        Path(args.preview).mkdir(parents=True, exist_ok=True)
        for stem, (img, _games) in results.items():
            img.save(Path(args.preview) / f"{stem}.png")
        return
    for game in GAMES:
        assets = ROOT / "extracted" / game / "assets"
        index = json.loads((assets / "hd.json").read_text())
        done = 0
        for stem, (img, games) in results.items():
            if game not in games:
                continue
            done += 1
            dst = assets / "bitmaps_hd" / f"{stem}.webp"
            img.save(dst, "WEBP", quality=92, method=6, alpha_quality=100)
            index[f"bitmaps/{stem}.png"] = {"file": f"bitmaps_hd/{dst.name}", "scale": SCALE}
        (assets / "hd.json").write_text(json.dumps(index, indent=1, sort_keys=True) + "\n")
        print(f"{game}: {done} pickups")


if __name__ == "__main__":
    main()
