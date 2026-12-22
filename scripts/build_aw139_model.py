"""Builds a 3D model of the AgustaWestland AW139 for scripts/render_copter_model.py, in a
livery of the Piedmont air ambulance (Elisoccorso 118 Piemonte): the current yellow one, or
the earlier white one with a green cheat line (--livery white); or in the red and white of
the Italian fire service, the Vigili del Fuoco (--livery vvf); or in the orange, white and
blue of the Netherlands Coastguard (--livery kustwacht).

No free model of the AW139 was available, so the model is built here from the
manufacturer's three-view drawing (overall length 16.66 m, fuselage 13.77 m, main rotor
13.80 m, height 4.98 m): the fuselage, engine cowling and tail boom are lofted from
cross-sections traced off the side and top views, and the livery (body colour, red belly,
cheat line from the nose to the tail, red rotor fairing and fin cap, red-framed windows)
is painted by a shader in the model's own coordinates. The same shader lays the operator's
logos on both sides, as on the real helicopters (scripts/aw139_decals/). Piedmont: AirGreen
in white on the red rotor fairing, and the 118 Piemonte sticker and the round Elisoccorso
HEMS badge of the Piedmont Region (cut out of a photo) on the cabin behind the sliding door,
and the registration on the tail boom (I-NOST on the yellow one, I-GREE on the white one).
Vigili del Fuoco: "VIGILI DEL FUOCO" along the white band, "VF 149" on the tail boom and the
115 badge on the cowling. Netherlands Coastguard: the slanted orange, white and blue bands,
"COAST GUARD", "RESCUE", the crest and PH-SAR of Alessandro's photos of Bristow's AW189, a
longer sister of the AW139, fitted to this fuselage. The lettering is drawn by scripts/make_aw139_lettering.py.

Model axes match the HH-65 model the render script was written for: nose towards -y,
z up, left (port) side towards +x, metres, ground at z = 0. The main rotor is an empty
named "rotor" with the blades as children, so the render script turns it between the two
rotor poses and leaves it out of the body's framing.

Needs: pip install bpy
Run:  python scripts/build_aw139_model.py out/aw139.blend [--livery yellow|white|vvf|kustwacht]
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rotor_blades  # noqa: E402

# Traced from the three-view drawing: u = metres aft of the nose, z = metres above ground.
BODY_TOP = [(0, .86), (.1, 1.0), (.34, 1.06), (.71, 1.22), (.96, 1.32), (1.25, 1.42), (1.57, 1.69),
            (1.81, 1.94), (2.06, 2.11), (2.43, 2.23), (2.92, 2.28), (6.35, 2.28), (7.57, 2.33),
            (8.43, 2.42), (10.0, 2.44), (11.5, 2.43), (12.5, 2.40), (13.45, 2.36), (13.75, 2.31)]
BODY_BOTTOM = [(0, .86), (.1, .69), (.34, .56), (.71, .52), (1.08, .49), (6.35, .49), (6.84, .59),
               (7.57, .86), (8.43, 1.15), (9.29, 1.37), (10.27, 1.62), (11.25, 1.86), (12.23, 2.05),
               (13.75, 2.2)]
BODY_HALF_WIDTH = [(0, 0), (.2, .3), (.45, .5), (.85, .7), (1.4, .88), (2.0, .98), (2.6, 1.03),
                   (3.5, 1.05), (6.3, 1.03), (7.1, .9), (7.8, .68), (8.4, .52), (10, .36),
                   (11.7, .25), (13.0, .18), (13.75, .12)]
# Squareness of the cross-section (2 = ellipse) and how much the roof rounds in.
BODY_SHAPE = [(0, 2.2), (1.2, 2.6), (2.5, 3.2), (6.4, 3.2), (8.4, 2.3), (13.75, 2.2)]
BODY_ROOF_TAPER = [(0, .1), (2.5, .28), (6.4, .28), (8.4, .1), (13.75, .05)]

COWL_TOP = [(2.67, 2.2), (2.9, 2.5), (3.4, 2.79), (3.9, 2.94), (6.35, 2.97), (7.1, 2.87), (7.8, 2.67),
            (8.4, 2.5), (8.6, 2.42)]
COWL_HALF_WIDTH = [(2.67, .15), (3.0, .5), (4.0, .68), (6.0, .7), (7.0, .64), (8.0, .45), (8.6, .2)]
COWL_BOTTOM = 2.05

MAST_U, HUB_Z = 4.63, 3.58
ROTOR_RADIUS = 6.9
TAIL_ROTOR = (13.0, 3.77, 1.35)  # u, z, radius

# Livery: the cheat line's centre along the fuselage, and the red belly below it.
STRIPE = [(0, .72), (1.0, .9), (2.5, 1.0), (5.4, 1.02), (7.2, 1.4), (9.0, 1.75), (11.0, 2.05),
          (13.75, 2.27)]
STRIPE_HALF = 0.065
BELLY_GAP = 0.17

YELLOW = (0.82, 0.44, 0.004, 1)
RED = (0.5, 0.012, 0.008, 1)
WHITE = (0.72, 0.72, 0.7, 1)
GREEN = (0.006, 0.22, 0.13, 1)
DARK = (0.03, 0.03, 0.035, 1)
ORANGE = (0.8, 0.1, 0.008, 1)
BLUE = (0.008, 0.05, 0.27, 1)
LIGHT_GREY = (0.42, 0.44, 0.45, 1)
# Logos (decals), projected sideways onto both sides: file, centre u and z, width, height,
# and how far out from the centre line the skin must be (so the decal stays on the sides).
# A pair of files is (left side, right side), for lettering coloured differently on each.
DECALS = Path(__file__).resolve().parent / "aw139_decals"
PIEMONTE_LOGOS = [("airgreen.png", 4.66, 2.77, 1.2, 0.27, 0.25),
                  ("118-piemonte.png", 5.96, 1.64, 0.56, 0.56, 0.5),
                  ("hems-piemonte.png", 6.62, 1.63, 0.6, 0.6, 0.5)]
# Vigili del Fuoco, after Alessandro's photos of VF 149: "VIGILI DEL FUOCO" behind the cabin
# windows and "VF 149" just aft of it on the tail boom, on one line that rises about 7 degrees
# towards the tail along the white band, with the thin red line under both. (The registration
# sits a little higher and steeper, where the boom's underside sweeps up.)
VVF_LOGOS = [("vvf-name.png", 7.0, 1.255, 3.0, 0.271, 0.3, 7),
             ("vvf-registration.png", 9.3, 1.73, 1.31, 0.321, 0.25, 10),
             ("vvf-115.png", 4.55, 2.6, 0.59, 0.22, 0.25)]
# Vigili del Fuoco: red above this line (white nose, white tail boom, a red point along the top
# of the boom), a thin red line on the white band under the lettering that then follows the
# boom just above its underside, red belly below.
VVF_UPPER = [(0, 3.0), (1.1, 3.0), (1.35, 1.36), (5.55, 1.36), (8.5, 1.8), (10.0, 2.1), (10.6, 2.45),
             (13.75, 3.0)]
VVF_STRIPE = [(0, .72), (1.0, .82), (2.5, .86), (5.5, .86), (8.5, 1.228), (9.29, 1.44), (10.27, 1.69),
              (11.25, 1.93), (12.23, 2.1), (13.75, 2.25)]
# Netherlands Coastguard, after Alessandro's photos of the AW189 PH-SAR: bands right round the
# fuselage, leaning forward towards the roof: (u0, u1, colour), measured at height BAND_Z, and
# how far a band moves forward per metre up.
BAND_Z, BAND_LEAN = 1.5, 0.42
KUSTWACHT_BANDS = [(-9.0, 2.98, ORANGE), (3.52, 4.2, BLUE), (8.1, 10.55, ORANGE), (10.95, 11.5, BLUE)]
KUSTWACHT_LOGOS = [("kustwacht-crest.png", 2.97, 0.86, 0.39, 0.55, 0.5),
                   (("kustwacht-coast-guard-left.png", "kustwacht-coast-guard-right.png"),
                    4.45, 1.0, 1.36, 0.15, 0.5),
                   ("kustwacht-ph-sar.png", 6.75, 1.62, 1.2, 0.283, 0.4),
                   ("kustwacht-rescue.png", 8.95, 1.88, 1.33, 0.301, 0.2, 7),
                   ("kustwacht-crest.png", 9.93, 2.02, 0.34, 0.48, 0.15, 7)]
# body colour; optional red upper part; cheat line (curve, half width, colour); the gap down to
# the red belly and where the belly ends towards the tail (u); the rotor fairing on the cowling
# (colour, lowest z); how far out the stabiliser is red; window frames; logos; and optionally
# bands round the fuselage. None leaves a part in the body colour (tips_from: the fin cap too).
LIVERIES = {
    "yellow": {"body": YELLOW, "upper": None, "stripe": (STRIPE, STRIPE_HALF, RED),
               "belly": (BELLY_GAP, 99.0), "hat": (RED, 2.62), "tips_from": 1.55, "frame": RED,
               "logos": PIEMONTE_LOGOS + [("reg-i-nost.png", 9.6, 2.15, 1.11, 0.24, 0.2)]},
    "white": {"body": WHITE, "upper": None, "stripe": (STRIPE, STRIPE_HALF, GREEN),
              "belly": (BELLY_GAP, 7.9), "hat": (RED, 2.62), "tips_from": 1.55, "frame": RED,
              "logos": PIEMONTE_LOGOS + [("reg-i-gree.png", 9.6, 2.15, 1.1, 0.24, 0.2)]},
    "vvf": {"body": WHITE, "upper": (VVF_UPPER, RED), "stripe": (VVF_STRIPE, 0.02, RED),
            "belly": (0.07, 8.0), "hat": (WHITE, 2.86), "tips_from": 0.4, "frame": DARK,
            "logos": VVF_LOGOS},
    "kustwacht": {"body": WHITE, "upper": None, "stripe": None, "belly": None, "hat": None,
                  "tips_from": None, "frame": LIGHT_GREY, "logos": KUSTWACHT_LOGOS,
                  "bands": KUSTWACHT_BANDS},
}
# Panel lines: the cockpit doors and the sliding cabin doors, (u0, u1, z0, z1).
DOORS = [(2.1, 2.86, 0.62, 2.1), (3.64, 5.34, 0.62, 2.12)]
# Cabin windows (u0, u1) as on the three-view: one behind the cockpit door, two in the sliding door.
CABIN_WINDOWS = [(2.97, 3.45), (3.78, 4.42), (4.57, 5.2)]
LINE = 0.009


def interp(table, u, smooth=0.12):
    xs, ys = zip(*table)
    return float(np.mean([np.interp(u + d, xs, ys) for d in np.linspace(-smooth, smooth, 7)]))


def section(u, top, bottom, half_w, n, k, segs):
    c, h = (top + bottom) / 2, max((top - bottom) / 2, 1e-4)
    pts = []
    for i in range(segs):
        t = 2 * math.pi * i / segs
        cs, sn = math.cos(t), math.sin(t)
        py = math.copysign(abs(cs) ** (2 / n), cs)
        pz = math.copysign(abs(sn) ** (2 / n), sn)
        x = half_w * py * (1 - k * max(pz, 0) ** 2)
        pts.append((x, u, c + h * pz))
    return pts


def body_x(u, z):
    """Half-width of the fuselage skin at station u and height z (0 outside it)."""
    top, bottom = interp(BODY_TOP, u), interp(BODY_BOTTOM, u)
    n, k, w = interp(BODY_SHAPE, u), interp(BODY_ROOF_TAPER, u), interp(BODY_HALF_WIDTH, u)
    c, h = (top + bottom) / 2, (top - bottom) / 2
    pz = (z - c) / h
    if abs(pz) >= 1:
        return 0.0
    return w * (1 - abs(pz) ** n) ** (1 / n) * (1 - k * max(pz, 0) ** 2)


def mesh_object(name, verts, faces, mat, smooth=True, parent=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    if smooth:
        me.shade_smooth()
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    ob.data.materials.append(mat)
    if parent:
        ob.parent = parent
    return ob


def loft(name, us, prof, mat, segs=72):
    verts, faces = [], []
    for u in us:
        verts += section(u, *prof(u), segs)
    rows = len(us)
    for r in range(rows - 1):
        for i in range(segs):
            a, b = r * segs + i, r * segs + (i + 1) % segs
            faces.append((a, b, b + segs, a + segs))
    for r, flip in ((0, True), (rows - 1, False)):
        ring = [r * segs + i for i in range(segs)]
        faces.append(tuple(reversed(ring)) if flip else tuple(ring))
    return mesh_object(name, verts, faces, mat)


def material(name, color, rough=0.35, alpha=1.0, metal=0.0, coat=0.3):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = color
    p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metal
    p.inputs["Alpha"].default_value = alpha
    if "Coat Weight" in p.inputs:
        p.inputs["Coat Weight"].default_value = coat
    return m


def livery_material(ref, livery):
    """Body paint with the cheat line and the red belly, rotor fairing, fin cap and stabiliser
    tips, worked out from the position in the model (object coordinates of the fuselage)."""
    m = material("livery", livery["body"], rough=0.32, coat=0.4)
    nt = m.node_tree
    N, L = nt.nodes, nt.links
    p = N["Principled BSDF"]
    tc = N.new("ShaderNodeTexCoord")
    tc.object = ref
    sep = N.new("ShaderNodeSeparateXYZ")
    L.new(tc.outputs["Object"], sep.inputs[0])
    x, u, z = sep.outputs

    def math_node(op, a, b=None):
        n = N.new("ShaderNodeMath")
        n.operation = op
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                L.new(v, n.inputs[i])
        return n.outputs[0]

    un = math_node("DIVIDE", u, 14.0)

    def z_curve(table, sharp=False):
        """A line along the fuselage, z as a function of u: a float curve over u / 14, scaled by 5."""
        fc = N.new("ShaderNodeFloatCurve")
        curve = fc.mapping.curves[0]
        pts = [(su / 14, sz / 5) for su, sz in table]
        curve.points[0].location = pts[0]
        curve.points[1].location = pts[-1]
        for pt in pts[1:-1]:
            curve.points.new(*pt)
        if sharp:
            for pt in curve.points:
                pt.handle_type = "VECTOR"
        fc.mapping.update()
        L.new(un, fc.inputs["Value"])
        return math_node("MULTIPLY", fc.outputs[0], 5.0)

    def paint(prev, factor, colour):
        mx = N.new("ShaderNodeMix")
        mx.data_type = "RGBA"
        if prev is None:
            mx.inputs["Factor"].default_value = factor
            mx.inputs["A"].default_value = livery["body"]
        else:
            L.new(factor, mx.inputs["Factor"])
            L.new(prev, mx.inputs["A"])
        mx.inputs["B"].default_value = colour
        return mx.outputs["Result"]

    painted = paint(None, 0.0, livery["body"])
    if livery["upper"]:
        upper_curve, upper_colour = livery["upper"]
        painted = paint(painted, math_node("GREATER_THAN", z, z_curve(upper_curve, sharp=True)), upper_colour)
    # slanted bands round the fuselage and the cowling, not on the fin and stabiliser
    if livery.get("bands"):
        along = math_node("ADD", u, math_node("MULTIPLY", math_node("SUBTRACT", z, BAND_Z), BAND_LEAN))
        for u0, u1, colour in livery["bands"]:
            inside = math_node("MULTIPLY", math_node("GREATER_THAN", along, u0), math_node("LESS_THAN", along, u1))
            painted = paint(painted, inside, colour)
    if livery["stripe"]:
        stripe_curve, stripe_half, stripe_colour = livery["stripe"]
        d = math_node("SUBTRACT", z, z_curve(stripe_curve))
        stripe = math_node("LESS_THAN", math_node("ABSOLUTE", d), stripe_half)
        # not across the horizontal stabiliser: only on the boom itself back there
        on_body = math_node("MAXIMUM", math_node("LESS_THAN", math_node("ABSOLUTE", x), 0.7),
                            math_node("LESS_THAN", u, 10.5))
        stripe = math_node("MULTIPLY", stripe, on_body)
        belly_gap, belly_end = livery["belly"]
        belly = math_node("MULTIPLY", math_node("LESS_THAN", d, -belly_gap), math_node("LESS_THAN", u, belly_end))
        painted = paint(painted, belly, RED)
    # rotor fairing on the cowling, fin cap, stabiliser tips
    if livery["hat"]:
        hat_colour, hat_bottom = livery["hat"]
        hat = math_node("MULTIPLY", math_node("GREATER_THAN", z, hat_bottom),
                        math_node("MULTIPLY", math_node("GREATER_THAN", u, 3.5), math_node("LESS_THAN", u, 5.75)))
        painted = paint(painted, hat, hat_colour)
    if livery["tips_from"] is not None:
        fin = math_node("MULTIPLY", math_node("GREATER_THAN", z, 3.3), math_node("GREATER_THAN", u, 11.0))
        tips = math_node("MULTIPLY", math_node("GREATER_THAN", math_node("ABSOLUTE", x), livery["tips_from"]),
                         math_node("MULTIPLY", math_node("GREATER_THAN", u, 11.0), math_node("LESS_THAN", z, 2.7)))
        painted = paint(painted, math_node("MAXIMUM", fin, tips), RED)
    if livery["stripe"]:
        painted = paint(painted, stripe, stripe_colour)
    # thin dark panel lines round the doors, on the fuselage sides only
    side = math_node("GREATER_THAN", math_node("ABSOLUTE", x), 0.55)
    lines = None
    for u0, u1, z0, z1 in DOORS:
        inside = math_node("MULTIPLY", math_node("MULTIPLY", math_node("GREATER_THAN", u, u0 - LINE),
                                                 math_node("LESS_THAN", u, u1 + LINE)),
                           math_node("MULTIPLY", math_node("GREATER_THAN", z, z0 - LINE),
                                     math_node("LESS_THAN", z, z1 + LINE)))
        core = math_node("MULTIPLY", math_node("MULTIPLY", math_node("GREATER_THAN", u, u0 + LINE),
                                               math_node("LESS_THAN", u, u1 - LINE)),
                         math_node("MULTIPLY", math_node("GREATER_THAN", z, z0 + LINE),
                                   math_node("LESS_THAN", z, z1 - LINE)))
        edge = math_node("SUBTRACT", inside, core)
        lines = edge if lines is None else math_node("MAXIMUM", lines, edge)
    shade = N.new("ShaderNodeMix")
    shade.data_type = "RGBA"
    shade.blend_type = "MULTIPLY"
    L.new(math_node("MULTIPLY", math_node("MULTIPLY", lines, side), 0.75), shade.inputs["Factor"])
    # logos: image textures mapped from (u, z), mirrored on the right side so they read forwards
    sign = math_node("SIGN", x)
    left, right = math_node("GREATER_THAN", x, 0.0), math_node("LESS_THAN", x, 0.0)
    placed = []
    for files, *where in livery["logos"]:
        if isinstance(files, tuple):
            placed += [(files[0], left, where), (files[1], right, where)]
        else:
            placed.append((files, None, where))
    for file, only_side, (uc, zc, w, h, xmin, *tilt) in placed:
        # an optional tilt (degrees) turns the decal so its baseline rises towards the tail
        t = math.radians(tilt[0]) if tilt else 0.0
        du, dz = math_node("SUBTRACT", u, uc), math_node("SUBTRACT", z, zc)
        du_t = math_node("ADD", math_node("MULTIPLY", du, math.cos(t)), math_node("MULTIPLY", dz, math.sin(t)))
        dz_t = math_node("SUBTRACT", math_node("MULTIPLY", dz, math.cos(t)), math_node("MULTIPLY", du, math.sin(t)))
        img = bpy.data.images.load(str(DECALS / file))
        img.pack()
        tex = N.new("ShaderNodeTexImage")
        tex.image = img
        tex.extension = "CLIP"
        tex.interpolation = "Cubic"
        uvx = math_node("ADD", math_node("MULTIPLY", math_node("DIVIDE", du_t, w), sign), 0.5)
        uvy = math_node("ADD", math_node("DIVIDE", dz_t, h), 0.5)
        uv = N.new("ShaderNodeCombineXYZ")
        L.new(uvx, uv.inputs[0])
        L.new(uvy, uv.inputs[1])
        L.new(uv.outputs[0], tex.inputs["Vector"])
        on_side = math_node("GREATER_THAN", math_node("ABSOLUTE", x), xmin)
        if only_side is not None:
            on_side = math_node("MULTIPLY", on_side, only_side)
        logo = N.new("ShaderNodeMix")
        logo.data_type = "RGBA"
        L.new(math_node("MULTIPLY", tex.outputs["Alpha"], on_side), logo.inputs["Factor"])
        L.new(painted, logo.inputs["A"])
        L.new(tex.outputs["Color"], logo.inputs["B"])
        painted = logo.outputs["Result"]
    L.new(painted, shade.inputs["A"])
    shade.inputs["B"].default_value = (0.15, 0.15, 0.15, 1)
    L.new(shade.outputs["Result"], p.inputs["Base Color"])
    return m


def resample(outline, step=0.03):
    out = []
    for (u0, z0), (u1, z1) in zip(outline, outline[1:] + outline[:1]):
        k = max(1, int(math.hypot(u1 - u0, z1 - z0) / step))
        out += [(u0 + (u1 - u0) * i / k, z0 + (z1 - z0) * i / k) for i in range(k)]
    return out


def side_patch(name, outline, mat, offset, side, parent, rings=8):
    """A patch lying on the fuselage skin: outline is a convex list of (u, z)."""
    outline = resample(outline)
    cu = sum(p[0] for p in outline) / len(outline)
    cz = sum(p[1] for p in outline) / len(outline)
    verts = [(side * (body_x(cu, cz) + offset), cu, cz)]
    for r in range(1, rings + 1):
        f = r / rings
        for (pu, pz) in outline:
            u, z = cu + (pu - cu) * f, cz + (pz - cz) * f
            verts.append((side * (body_x(u, z) + offset), u, z))
    n = len(outline)
    faces = [(0, 1 + i, 1 + (i + 1) % n) for i in range(n)]
    for r in range(rings - 1):
        a0, b0 = 1 + r * n, 1 + (r + 1) * n
        faces += [(a0 + i, b0 + i, b0 + (i + 1) % n, a0 + (i + 1) % n) for i in range(n)]
    if side < 0:
        faces = [tuple(reversed(f)) for f in faces]
    return mesh_object(name, verts, faces, mat, parent=parent)


def rounded_rect(u0, u1, z0, z1, r, slant=0.0, steps=5):
    pts = []
    corners = [(u1 - r, z0 + r, -90), (u1 - r, z1 - r, 0), (u0 + r + slant, z1 - r, 90), (u0 + r, z0 + r, 180)]
    for cu, cz, a0 in corners:
        for s in range(steps + 1):
            a = math.radians(a0 + 90 * s / steps)
            pts.append((cu + r * math.cos(a), cz + r * math.sin(a)))
    return pts


def windscreen(mat, parent):
    """Dark glass over the cockpit: the upper part of the nose between u 1.28 and 2.2."""
    segs, rows = 240, 90
    verts, keep = [], []
    us = np.linspace(1.22, 2.25, rows)
    for u in us:
        top, bottom = interp(BODY_TOP, u), interp(BODY_BOTTOM, u)
        prof = (top + 0.012, bottom - 0.012, interp(BODY_HALF_WIDTH, u) + 0.012,
                interp(BODY_SHAPE, u), interp(BODY_ROOF_TAPER, u))
        verts += section(u, *prof, segs)
    faces = []
    for r in range(rows - 1):
        for i in range(segs // 2):
            idx = [r * segs + i, r * segs + i + 1, (r + 1) * segs + i + 1, (r + 1) * segs + i]
            ok = True
            for j in idx:
                x, u, z = verts[j]
                pz = abs(x) / max(interp(BODY_HALF_WIDTH, u), 1e-3)
                if not (u >= 1.26 and u <= 2.2 and z >= 1.12 + 0.36 * (2.2 - u) and abs(x) > 0.025):
                    ok = False
            if ok:
                faces.append(tuple(reversed(idx)))
    return mesh_object("windscreen", verts, faces, mat, parent=parent)


def box(name, center, size, mat, parent, rot=(0, 0, 0), bevel=0.0):
    bpy.ops.mesh.primitive_cube_add(location=center, rotation=rot)
    ob = bpy.context.active_object
    ob.name = name
    ob.scale = (size[0] / 2, size[1] / 2, size[2] / 2)
    ob.data.materials.append(mat)
    if bevel:
        mod = ob.modifiers.new("bevel", "BEVEL")
        mod.width = bevel
        mod.segments = 3
    ob.parent = parent
    return ob


def cylinder(name, center, radius, depth, mat, parent, rot=(0, 0, 0), verts=32):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=radius, depth=depth, location=center, rotation=rot)
    ob = bpy.context.active_object
    ob.name = name
    ob.data.materials.append(mat)
    bpy.ops.object.shade_smooth()
    ob.parent = parent
    return ob


def fin(mat, parent):
    outline = [(11.4, 2.4), (12.23, 2.97), (12.72, 3.5), (12.92, 3.72), (13.7, 3.72), (13.78, 3.55),
               (13.21, 2.72), (13.05, 2.3), (13.4, 2.05), (12.6, 2.1)]
    n = len(outline)
    verts = []
    for side in (1, -1):
        for u, z in outline:
            half = 0.13 - 0.06 * (z - 2.1) / 1.6
            verts.append((side * half, u, z))
    faces = [tuple(range(n)), tuple(reversed(range(n, 2 * n)))]
    faces += [(i, n + i, n + (i + 1) % n, (i + 1) % n) for i in range(n)]
    ob = mesh_object("fin", verts, [tuple(reversed(f)) for f in faces], mat, smooth=False, parent=parent)
    mod = ob.modifiers.new("bevel", "BEVEL")
    mod.width = 0.05
    mod.segments = 3
    return ob


def build(livery_name="yellow"):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    root = bpy.data.objects.new("aw139", None)
    bpy.context.collection.objects.link(root)

    livery = livery_material(root, LIVERIES[livery_name])
    glass = material("glass", (0.015, 0.02, 0.03, 1), rough=0.18, coat=0.3)
    frame = material("frame", LIVERIES[livery_name]["frame"], rough=0.3)
    hub_red = material("hub_red", RED, rough=0.3)
    hoist = material("hoist", LIVERIES[livery_name]["body"], rough=0.32, coat=0.4)
    dark = material("dark", (0.025, 0.025, 0.028, 1), rough=0.5)
    metal = material("metal", (0.32, 0.33, 0.35, 1), rough=0.35, metal=0.6)
    white = material("white", (0.85, 0.85, 0.85, 1), rough=0.4)
    tyre = material("tyre", (0.02, 0.02, 0.02, 1), rough=0.8, coat=0)

    def body_prof(u):
        return (interp(BODY_TOP, u), interp(BODY_BOTTOM, u), interp(BODY_HALF_WIDTH, u),
                interp(BODY_SHAPE, u), interp(BODY_ROOF_TAPER, u))

    us = np.concatenate([np.linspace(0.005, 1.0, 30), np.linspace(1.03, 13.75, 160)])
    loft("fuselage", us, body_prof, livery, segs=96).parent = root

    def cowl_prof(u):
        return (interp(COWL_TOP, u, 0.08), COWL_BOTTOM, interp(COWL_HALF_WIDTH, u, 0.08), 2.6, 0.3)

    loft("cowling", np.linspace(2.67, 8.6, 90), cowl_prof, livery).parent = root

    # Glass: windscreen, cockpit door windows, three cabin windows a side, each in a frame.
    windscreen(glass, root)
    for side in (1, -1):
        side_patch("door_window_frame", rounded_rect(2.16, 2.8, 1.16, 1.9, 0.07, slant=0.18), frame, 0.008, side, root)
        side_patch("door_window", rounded_rect(2.2, 2.76, 1.2, 1.86, 0.05, slant=0.18), glass, 0.016, side, root)
        for u0, u1 in CABIN_WINDOWS:
            side_patch("window_frame", rounded_rect(u0 - 0.05, u1 + 0.05, 1.17, 1.97, 0.15), frame, 0.008, side, root)
            side_patch("window", rounded_rect(u0, u1, 1.22, 1.92, 0.12), glass, 0.016, side, root)
        # the dark engine air grille
        g = 0.69
        box("grille", (side * g, 6.25, 2.68), (0.04, 0.35, 0.45), dark, root)
        # engine exhausts at the back of the cowling, pointing out and back
        cylinder("exhaust", (side * 0.6, 7.55, 2.62), 0.16, 0.3, dark, root,
                 rot=(0, math.radians(90), math.radians(side * -25)))
        # sponsons with the main wheels and the snow skis
        sp = loft("sponson", np.linspace(5.0, 7.0, 24),
                  lambda u: (0.74 - 0.2 * ((u - 6) / 1.0) ** 2, 0.34 + 0.1 * ((u - 6) / 1.0) ** 2,
                             0.3 * math.sqrt(max(1 - ((u - 6) / 1.02) ** 2, 0.02)), 2.4, 0.2), livery, segs=32)
        sp.location.x = side * 1.1
        sp.parent = root
        cylinder("main_wheel", (side * 1.45, 6.05, 0.22), 0.22, 0.17, tyre, root, rot=(0, math.radians(90), 0))
        cylinder("main_hub", (side * 1.45, 6.05, 0.22), 0.1, 0.19, metal, root, rot=(0, math.radians(90), 0))
        box("main_leg", (side * 1.35, 6.05, 0.4), (0.08, 0.12, 0.4), metal, root)
        box("main_ski", (side * 1.45, 6.1, 0.03), (0.38, 1.25, 0.05), white, root, bevel=0.02)
        box("nose_ski", (side * 0.14, 1.75, 0.03), (0.26, 0.9, 0.05), white, root, bevel=0.02)
        cylinder("nose_wheel", (side * 0.13, 1.72, 0.2), 0.19, 0.13, tyre, root, rot=(0, math.radians(90), 0))
        # horizontal stabiliser with its end plates
        box("stabiliser", (side * 1.12, 12.05, 2.18), (1.95, 0.55, 0.09), livery, root, bevel=0.03)
        box("endplate", (side * 2.08, 12.12, 2.2), (0.06, 0.5, 0.45), livery, root, bevel=0.02)
    box("nose_leg", (0, 1.72, 0.38), (0.08, 0.1, 0.36), metal, root)

    # Rescue hoist on the right side above the cabin door.
    cylinder("hoist", (-1.0, 3.35, 2.42), 0.16, 0.95, hoist, root, rot=(math.radians(90), 0, 0))
    box("hoist_arm", (-0.75, 3.35, 2.32), (0.5, 0.18, 0.12), metal, root)

    fin(livery, root)
    tu, tz, tr = TAIL_ROTOR
    cylinder("tail_gearbox", (0.17, tu, tz), 0.14, 0.32, livery, root, rot=(0, math.radians(90), 0))
    # tail rotor on the left side: four white blades with three red bands and a yellow tip
    rotor_blades.add_tail_rotor("tail_rotor", (0.36, tu, tz), tr, 0.2, 4, phase=math.radians(120), parent=root)

    # Mast, the red hub cap and the main rotor: five blades shaped after Alessandro's AW139 blade
    # model, white on top with two red bands and a yellow tip, with the hub and grips (the render
    # script turns "rotor").
    cylinder("mast", (0, MAST_U, 3.2), 0.13, 0.7, metal, root)
    cylinder("hub_cap", (0, MAST_U, HUB_Z + 0.12), 0.22, 0.14, hub_red, root)
    rotor_blades.add_rotor("rotor", (0, MAST_U, HUB_Z + 0.04), ROTOR_RADIUS, 5, parent=root,
                           top_bands=rotor_blades.AW139_TOP_BANDS)
    return root


def main() -> None:
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("out", nargs="?", default="aw139.blend")
    ap.add_argument("--livery", choices=sorted(LIVERIES), default="yellow")
    args = ap.parse_args(argv)
    out = Path(args.out).resolve()
    build(args.livery)
    out.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(out))
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
