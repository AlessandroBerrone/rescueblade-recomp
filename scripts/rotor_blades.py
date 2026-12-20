"""Main rotor blades shaped after the AW139 rotor blade model Alessandro supplied (a SolidWorks
part that cannot be read without SolidWorks, so the shape is rebuilt here from its preview and
measurements): a tapered root cuff, an untwisted-looking but slightly twisted airfoil blade with
a metal leading-edge strip, and a swept, drooping tip painted yellow. Used by
build_aw139_model.py (5 blades and a hub) and render_copter_model.py (4 blades on the HH-65).

Everything is in units of the rotor radius R, then scaled: the blade lies along +x. The AW139's
rotor turns anticlockwise seen from above, so the leading edge faces +y; the HH-65's (a French
design) turns clockwise, so its blades are mirrored (clockwise=True).
"""

from __future__ import annotations

import math

import bpy

CHORD = 0.08          # chord / R (AW139: 0.55 m on 6.9 m)
THICKNESS = 0.11      # thickness / chord
ROOT = 0.09           # where the blade starts (r / R)
CUFF_END = 0.2        # root cuff fairs into the full chord here
TIP_START = 0.9       # the swept tip starts here
YELLOW_FROM = 0.935   # painted tip
LE_STRIP = 0.1        # leading-edge strip, fraction of the chord
# The AW139's blades are white on top with two red bands before the yellow tip (r / R).
AW139_TOP_BANDS = ((0.48, 0.58), (0.67, 0.77))
TWIST_ROOT, TWIST_TIP = 6.0, -3.0   # degrees, about the quarter chord
SPAN_STATIONS = 60
PROFILE_POINTS = 14


def _mat(name, colour, alpha, metal=0.0, rough=0.45):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = colour
    p.inputs["Alpha"].default_value = alpha
    p.inputs["Metallic"].default_value = metal
    p.inputs["Roughness"].default_value = rough
    return m


def materials(alpha=0.55):
    """Blade paint, leading-edge strip, yellow tip, hub metal (semi-transparent like the
    original spinning blades), and the white and red paint of a painted upper surface."""
    return (_mat("rotor_blade", (0.035, 0.035, 0.04, 1), alpha),
            _mat("rotor_le_strip", (0.42, 0.43, 0.45, 1), alpha, metal=0.8, rough=0.3),
            _mat("rotor_tip", (0.85, 0.55, 0.0, 1), min(1.0, alpha + 0.25)),
            _mat("rotor_hub", (0.3, 0.31, 0.33, 1), 1.0, metal=0.7, rough=0.35),
            _mat("rotor_top_white", (0.8, 0.8, 0.8, 1), min(1.0, alpha + 0.15)),
            _mat("rotor_top_red", (0.62, 0.015, 0.02, 1), min(1.0, alpha + 0.15)))


def _profile():
    """Symmetric airfoil (NACA 00xx shape): chord positions 0..1 from the leading edge, with
    the half thickness at each, upper surface from LE to TE then lower back to LE."""
    xs = [(1 - math.cos(math.pi * i / (PROFILE_POINTS - 1))) / 2 for i in range(PROFILE_POINTS)]

    def half(x):
        return 5 * (0.2969 * math.sqrt(x) - 0.126 * x - 0.3516 * x ** 2 + 0.2843 * x ** 3 - 0.1036 * x ** 4)

    upper = [(x, half(x)) for x in xs]
    lower = [(x, -half(x)) for x in reversed(xs[1:-1])]
    return upper + lower


def _station(r):
    """Leading-edge position (y), chord, thickness ratio, droop (z) and twist at r (all / R)."""
    chord, le, thick, droop = CHORD, CHORD / 4, THICKNESS, 0.0
    if r < CUFF_END:
        f = (r - ROOT) / (CUFF_END - ROOT)
        f = f * f * (3 - 2 * f)
        chord = CHORD * (0.45 + 0.55 * f)
        thick = 0.28 - (0.28 - THICKNESS) * f
        le = chord / 4
    if r > TIP_START:
        f = (r - TIP_START) / (1 - TIP_START)
        sweep = 0.55 * CHORD * f ** 1.6           # the leading edge sweeps back
        chord = CHORD * (1 - 0.5 * f ** 1.4)      # and the tip narrows
        le = CHORD / 4 - sweep
        droop = -0.018 * f ** 2                   # anhedral
    twist = math.radians(TWIST_ROOT + (TWIST_TIP - TWIST_ROOT) * (r - ROOT) / (1 - ROOT))
    return le, chord, thick, droop, twist


def blade_mesh(name, radius, mats, clockwise=False, top_bands=None):
    """One blade along +x. With top_bands, the upper surface is white with red bands at those
    (r0, r1) spans; otherwise the whole blade is dark."""
    prof = _profile()
    n = len(prof)
    verts, faces, face_mats = [], [], []
    rs = [ROOT + (1 - ROOT) * (i / (SPAN_STATIONS - 1)) ** 0.85 for i in range(SPAN_STATIONS)]
    for r in rs:
        le, chord, thick, droop, twist = _station(r)
        qc = le - chord / 4
        for (cx, ht) in prof:
            y = le - cx * chord
            z = ht * thick * chord
            # twist about the quarter-chord line
            dy, dz = y - qc, z
            y2 = qc + dy * math.cos(twist) - dz * math.sin(twist)
            z2 = dy * math.sin(twist) + dz * math.cos(twist) + droop
            verts.append((r * radius, (-y2 if clockwise else y2) * radius, z2 * radius))
    for s in range(SPAN_STATIONS - 1):
        r_mid = (rs[s] + rs[s + 1]) / 2
        for i in range(n):
            a, b = s * n + i, s * n + (i + 1) % n
            faces.append((a, b, b + n, a + n))
            cx = (prof[i][0] + prof[(i + 1) % n][0]) / 2
            upper = i < PROFILE_POINTS - 1
            if r_mid > YELLOW_FROM:
                mi = 2
            elif cx < LE_STRIP:
                mi = 1
            elif upper and top_bands is not None:
                mi = 5 if any(r0 <= r_mid < r1 for r0, r1 in top_bands) else 4
            else:
                mi = 0
            face_mats.append(mi)
    # end caps
    faces.append(tuple(reversed(range(n))))
    face_mats.append(0)
    last = (SPAN_STATIONS - 1) * n
    faces.append(tuple(range(last, last + n)))
    face_mats.append(2)
    if clockwise:
        faces = [tuple(reversed(f)) for f in faces]
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    for m in mats:  # index 3 (hub metal) unused on the blade; keeps 4 and 5 for the top paint
        me.materials.append(m)
    for poly, mi in zip(me.polygons, face_mats):
        poly.material_index = mi
    me.shade_smooth()
    return me


def add_rotor(name, location, radius, blades, phase=0.0, hub=True, alpha=0.55, parent=None, clockwise=False,
              top_bands=None):
    """An empty named `name` at `location` holding the blades (and a hub), ready to be turned
    about its z axis. Returns the empty."""
    mats = materials(alpha)
    rotor = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(rotor)
    rotor.location = location
    if parent is not None:
        rotor.parent = parent
    me = blade_mesh(f"{name}_blade", radius, mats, clockwise, top_bands)
    for k in range(blades):
        ob = bpy.data.objects.new(f"{name}_blade", me)
        bpy.context.collection.objects.link(ob)
        ob.rotation_euler = (0, 0, phase + k * 2 * math.pi / blades)
        ob.parent = rotor
    if hub:
        hub_mat = mats[3]
        r_hub = ROOT * radius
        bpy.ops.mesh.primitive_cylinder_add(vertices=40, radius=r_hub * 0.55, depth=r_hub * 0.35)
        plate = bpy.context.active_object
        plate.name = f"{name}_hub"
        plate.data.materials.append(hub_mat)
        plate.parent = rotor
        for k in range(blades):
            a = phase + k * 2 * math.pi / blades
            # blade grip from the hub plate to the blade root, with its damper
            bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=r_hub * 0.16, depth=r_hub * 0.75,
                                                location=(math.cos(a) * r_hub * 0.72, math.sin(a) * r_hub * 0.72, 0),
                                                rotation=(0, math.pi / 2, a))
            grip = bpy.context.active_object
            grip.data.materials.append(hub_mat)
            grip.parent = rotor
            b = a + math.radians(28)
            bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=r_hub * 0.07, depth=r_hub * 0.6,
                                                location=(math.cos(b) * r_hub * 0.62, math.sin(b) * r_hub * 0.62,
                                                          r_hub * 0.05),
                                                rotation=(0, math.pi / 2, a + math.radians(12)))
            damper = bpy.context.active_object
            damper.data.materials.append(hub_mat)
            damper.parent = rotor
        for ob in rotor.children:
            if ob.type == "MESH" and ob.data is not me:
                ob.data.shade_smooth()
    return rotor


# The AW139's tail rotor blades: white, with three red bands and a yellow tip (r / R), and a
# bare metal root at the hub.
TAIL_ROOT, TAIL_METAL_TO = 0.1, 0.24
TAIL_BANDS = ((0.48, 0.56), (0.63, 0.71), (0.78, 0.86))
TAIL_YELLOW_FROM = 0.93


def tail_materials(alpha=0.6):
    return (_mat("tail_white", (0.8, 0.8, 0.8, 1), alpha),
            _mat("tail_red", (0.62, 0.015, 0.02, 1), alpha),
            _mat("tail_tip", (0.85, 0.55, 0.0, 1), alpha),
            _mat("tail_metal", (0.35, 0.36, 0.38, 1), 1.0, metal=0.7, rough=0.35))


def tail_blade_mesh(name, radius, chord, mats, thickness=0.1):
    """A straight, untwisted tail rotor blade along +x (chord along y), painted all round."""
    prof = _profile()
    n = len(prof)
    edges = {TAIL_ROOT, TAIL_METAL_TO, TAIL_YELLOW_FROM, 1.0}
    for r0, r1 in TAIL_BANDS:
        edges |= {r0, r1}
    rs = sorted(edges | {TAIL_ROOT + (1 - TAIL_ROOT) * i / 30 for i in range(31)})
    rs = [r for k, r in enumerate(rs) if k == 0 or r - rs[k - 1] > 1e-4]
    c = chord / radius
    verts, faces, face_mats = [], [], []
    for r in rs:
        for (cx, ht) in prof:
            verts.append((r * radius, (c / 4 - cx * c) * radius, ht * thickness * c * radius))
    for s in range(len(rs) - 1):
        r_mid = (rs[s] + rs[s + 1]) / 2
        if r_mid < TAIL_METAL_TO:
            mi = 3
        elif r_mid > TAIL_YELLOW_FROM:
            mi = 2
        else:
            mi = 1 if any(r0 <= r_mid < r1 for r0, r1 in TAIL_BANDS) else 0
        for i in range(n):
            a, b = s * n + i, s * n + (i + 1) % n
            faces.append((a, b, b + n, a + n))
            face_mats.append(mi)
    faces.append(tuple(reversed(range(n))))
    face_mats.append(3)
    last = (len(rs) - 1) * n
    faces.append(tuple(range(last, last + n)))
    face_mats.append(2)
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    for m in mats:
        me.materials.append(m)
    for poly, mi in zip(me.polygons, face_mats):
        poly.material_index = mi
    me.shade_smooth()
    return me


def add_tail_rotor(name, location, radius, chord, blades, phase=0.0, parent=None, alpha=0.6):
    """An empty at `location` whose rotor disc faces along the model's x axis (the AW139's tail
    rotor is on the left side), holding the blades and a small hub. Returns the empty."""
    mats = tail_materials(alpha)
    rotor = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(rotor)
    rotor.location = location
    rotor.rotation_euler = (0, math.pi / 2, 0)   # local z (the rotor axis) along +x
    rotor["blades"] = blades                       # the render script turns it half a blade spacing
    if parent is not None:
        rotor.parent = parent
    me = tail_blade_mesh(f"{name}_blade", radius, chord, mats)
    for k in range(blades):
        ob = bpy.data.objects.new(f"{name}_blade", me)
        bpy.context.collection.objects.link(ob)
        ob.rotation_euler = (0, 0, phase + k * 2 * math.pi / blades)
        ob.parent = rotor
    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=TAIL_ROOT * radius * 1.1, depth=chord * 0.6)
    hub = bpy.context.active_object
    hub.name = f"{name}_hub"
    hub.data.materials.append(mats[3])
    hub.data.shade_smooth()
    hub.parent = rotor
    return rotor


def add_fenestron(name, centre, r_hub, r_tip, blades, chord, depth, pitch_deg=25.0, alpha=0.55):
    """Blades for a ducted tail fan (the HH-65's fenestron) whose duct is modelled as a flat dark
    disc: thin, semi-transparent grey plates from the hub to the duct, standing a little proud
    of the disc on both sides so they read from either side. The empty's z axis (the fan axis)
    lies along the model's x axis, like add_tail_rotor's. Returns the empty."""
    mat = _mat("fan_blade", (0.42, 0.42, 0.44, 1), alpha, metal=0.5, rough=0.4)
    fan = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(fan)
    fan.location = centre
    fan.rotation_euler = (0, math.pi / 2, 0)
    fan["blades"] = blades
    for k in range(blades):
        a = k * 2 * math.pi / blades
        r = (r_hub + r_tip) / 2
        bpy.ops.mesh.primitive_cube_add(location=(math.cos(a) * r, math.sin(a) * r, 0),
                                        rotation=(math.radians(pitch_deg), 0, a))
        ob = bpy.context.active_object
        ob.name = f"{name}_blade"
        ob.scale = ((r_tip - r_hub) / 2, chord / 2, depth / 2)
        ob.data.materials.append(mat)
        ob.parent = fan
    return fan
