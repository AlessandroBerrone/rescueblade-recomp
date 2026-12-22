"""Building blocks for scripts/render_vehicles.py: parts placed straight in the original's
pixel grid, rendered from the side by an orthographic camera.

A part at (x, y, d) lands on pixel (x, y) of the original bitmap (x right, y down); d is the
depth away from the camera. The frame, and so the size and registration point of every sprite,
is the original's: nothing has to be fitted afterwards.
"""

from __future__ import annotations

import math
import tempfile
from pathlib import Path

import bpy  # noqa: E402  (bpy must load before bmesh and mathutils)
import bmesh  # noqa: E402
import numpy as np
from mathutils import Matrix, Vector
from PIL import Image, ImageFilter

from render_pickups import bevel_mod, link, mesh_from_bmesh, reset

FONTS = Path(__file__).resolve().parent / "fonts"


def V(x, y, d=0.0):
    """Original pixel and depth to Blender coordinates."""
    return (x, d, -y)


# ---------------------------------------------------------------- materials

def srgb(c):
    """'#rrggbb' to linear RGB."""
    v = [int(c[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in v)


def paint(color, rough=0.45, metal=0.0, coat=0.0, dirt=0.0, soot=(), bands=None, grain=8.0, local=False):
    """A painted surface.

    bands: [(y, color), ...] from the top down: each colour starts at pixel row y.
    dirt:  0..1, blotchy darkening that runs down the surface like rain streaks.
    soot:  [(x, y, radius, strength), ...], smoke stains at those pixels.
    local: take positions from the object, for models that are turned between frames.
    """
    m = bpy.data.materials.new("paint")
    m.use_nodes = True
    nt = m.node_tree
    N, L = nt.nodes, nt.links
    p = N["Principled BSDF"]
    p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metal
    p.inputs["Coat Weight"].default_value = coat
    p.inputs["Base Color"].default_value = (*srgb(color), 1)
    if not (dirt or soot or bands):
        return m
    if local:
        pos = N.new("ShaderNodeTexCoord").outputs["Object"]
    else:
        pos = N.new("ShaderNodeNewGeometry").outputs["Position"]
    col = N.new("ShaderNodeRGB")
    col.outputs[0].default_value = (*srgb(color), 1)
    out = col.outputs[0]

    def noise(scale, stretch=(1, 1, 1)):
        mp = N.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = stretch
        nz = N.new("ShaderNodeTexNoise")
        nz.inputs["Scale"].default_value = scale
        nz.inputs["Detail"].default_value = 6
        L.new(pos, mp.inputs["Vector"])
        L.new(mp.outputs["Vector"], nz.inputs["Vector"])
        return nz.outputs["Fac"]

    def darken(src, fac, tint):
        mix = N.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.blend_type = "MULTIPLY"
        L.new(fac, mix.inputs["Factor"])
        L.new(src, mix.inputs[6])
        mix.inputs[7].default_value = (*srgb(tint), 1)
        return mix.outputs[2]

    def rng(src, a, b, lo, hi):
        r = N.new("ShaderNodeMapRange")
        r.interpolation_type = "SMOOTHSTEP"
        for k, v in zip(("From Min", "From Max", "To Min", "To Max"), (a, b, lo, hi)):
            r.inputs[k].default_value = v
        L.new(src, r.inputs["Value"])
        return r.outputs["Result"]

    if bands:
        sep = N.new("ShaderNodeSeparateXYZ")
        L.new(pos, sep.inputs[0])
        y0, y1 = bands[0][0], bands[-1][0] + 1
        to01 = N.new("ShaderNodeMapRange")
        to01.inputs["From Min"].default_value = -y0
        to01.inputs["From Max"].default_value = -y1
        L.new(sep.outputs["Z"], to01.inputs["Value"])
        ramp = N.new("ShaderNodeValToRGB")
        ramp.color_ramp.interpolation = "CONSTANT"
        el = ramp.color_ramp.elements
        while len(el) < len(bands):
            el.new(0.5)
        for e, (y, c) in zip(el, bands):
            e.position = (y - y0) / (y1 - y0)
        for e, (y, c) in zip(el, bands):
            e.color = (*srgb(c), 1)
        L.new(to01.outputs["Result"], ramp.inputs["Fac"])
        out = ramp.outputs["Color"]
    if dirt:
        out = darken(out, rng(noise(1 / grain, (1, 1, 0.25)), 0.42, 0.72, 0, dirt), "#6b6257")
        out = darken(out, rng(noise(4 / grain), 0.5, 0.75, 0, dirt * 0.6), "#7a7468")
    for x, y, r, s in soot:
        d = N.new("ShaderNodeVectorMath")
        d.operation = "DISTANCE"
        flat = N.new("ShaderNodeVectorMath")
        flat.operation = "MULTIPLY"
        flat.inputs[1].default_value = (1, 0, 1)
        L.new(pos, flat.inputs[0])
        L.new(flat.outputs[0], d.inputs[0])
        d.inputs[1].default_value = V(x, y)
        mul = N.new("ShaderNodeMath")
        mul.operation = "MULTIPLY"
        L.new(rng(d.outputs["Value"], r, 0, 0, s), mul.inputs[0])
        L.new(rng(noise(2.2 / r), 0.3, 0.62, 0.25, 1), mul.inputs[1])
        out = darken(out, mul.outputs[0], "#2a2622")
    L.new(out, p.inputs["Base Color"])
    return m


def glow(color, strength=3.0):
    m = bpy.data.materials.new("glow")
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*srgb(color), 1)
    p.inputs["Emission Color"].default_value = (*srgb(color), 1)
    p.inputs["Emission Strength"].default_value = strength
    return m


def glass(color, rough=0.08, lit=0.0):
    """Opaque tinted glass: dark or coloured, with sharp highlights."""
    m = paint(color, rough=rough, coat=1.0)
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Coat Roughness"].default_value = 0.03
    if lit:
        p.inputs["Emission Color"].default_value = (*srgb(color), 1)
        p.inputs["Emission Strength"].default_value = lit
    return m


# ---------------------------------------------------------------- parts

def curve_at(keys, t):
    """Smooth (monotone cubic) interpolation of rows (t, a, b, ...)."""
    k = np.array(keys, float)
    x, y = k[:, 0], k[:, 1:]
    h = np.diff(x)[:, None]
    s = np.diff(y, axis=0) / h
    m = np.zeros_like(y)
    m[0], m[-1] = s[0], s[-1]
    if len(x) > 2:
        same = s[:-1] * s[1:] > 0
        with np.errstate(divide="ignore", invalid="ignore"):
            hm = 2 * s[:-1] * s[1:] / (s[:-1] + s[1:])
        m[1:-1] = np.where(same, hm, 0)
    i = np.clip(np.searchsorted(x, t, side="right") - 1, 0, len(x) - 2)
    u = ((t - x[i]) / (x[i + 1] - x[i]))[:, None]
    H = h[i]
    return (
        (2 * u**3 - 3 * u**2 + 1) * y[i]
        + (u**3 - 2 * u**2 + u) * H * m[i]
        + (-2 * u**3 + 3 * u**2) * y[i + 1]
        + (u**3 - u**2) * H * m[i + 1]
    )


def loft(keys, mat, exp=2.0, axis="x", d=0.0, n=56, steps=90, smooth=True):
    """A closed body from cross-sections along an axis.

    axis "x": keys (x, y_top, y_bottom, half_depth); axis "y": keys (y, x_left, x_right,
    half_depth). Sections are superellipses: exp 2 is round, 6 nearly a box.
    """
    ks = np.array(keys, float)
    t = np.unique(np.concatenate([np.linspace(ks[0, 0], ks[-1, 0], steps), ks[:, 0]]))
    if smooth:
        v = curve_at(keys, t)
    else:
        v = np.stack([np.interp(t, ks[:, 0], ks[:, c]) for c in (1, 2, 3)], 1)
    a = np.linspace(0, 2 * math.pi, n, endpoint=False)
    ca = np.sign(np.cos(a)) * np.abs(np.cos(a)) ** (2 / exp)
    sa = np.sign(np.sin(a)) * np.abs(np.sin(a)) ** (2 / exp)
    bm = bmesh.new()
    rings = []
    for ti, (lo, hi, hd) in zip(t, v):
        c, h = (lo + hi) / 2, max((hi - lo) / 2, 0.01)
        ring = []
        for k in range(n):
            q, dd = c + h * ca[k], d + max(hd, 0.01) * sa[k]
            ring.append(bm.verts.new(V(ti, q, dd) if axis == "x" else V(q, ti, dd)))
        rings.append(ring)
    for r0, r1 in zip(rings, rings[1:]):
        for k in range(n):
            bm.faces.new((r0[k], r0[(k + 1) % n], r1[(k + 1) % n], r1[k]))
    bm.faces.new(rings[0])
    bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = mesh_from_bmesh("loft", bm, mat)
    ob.data.set_sharp_from_angle(angle=math.radians(50))
    return ob


def revolve(profile, cx, mat, d=0.0, smooth=False):
    """A turned part on a vertical axis at x = cx: profile rows are (y, radius)."""
    return loft([(y, cx - r, cx + r, r) for y, r in profile], mat, axis="y", d=d, smooth=smooth, steps=60, n=96)


def plate(poly, d0, d1, mat, bevel=0.0, seg=3):
    """A slab with the given outline (pixels) between depths d0 (front) and d1."""
    bm = bmesh.new()
    vs = [bm.verts.new(V(x, y, d0)) for x, y in poly]
    f = bm.faces.new(vs)
    r = bmesh.ops.extrude_face_region(bm, geom=[f])
    bmesh.ops.translate(bm, vec=(0, d1 - d0, 0), verts=[e for e in r["geom"] if isinstance(e, bmesh.types.BMVert)])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = mesh_from_bmesh("plate", bm, mat, smooth=False)
    if bevel:
        bevel_mod(ob, bevel, seg)
        ob.data.shade_smooth()
        ob.data.set_sharp_from_angle(angle=math.radians(35))
        ob.modifiers.new("wn", "WEIGHTED_NORMAL")
    return ob


def rect(x0, y0, x1, y1, d0, d1, mat, bevel=0.0):
    return plate([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], d0, d1, mat, bevel)


def tube(points, r, mat, r_end=None):
    """A round bar through the given (x, y, d) points, optionally tapering to r_end."""
    cu = bpy.data.curves.new("tube", "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = 1.0
    cu.bevel_resolution = 5
    cu.use_fill_caps = True
    sp = cu.splines.new("POLY")
    sp.points.add(len(points) - 1)
    for i, (pt, q) in enumerate(zip(sp.points, points)):
        pt.co = (*V(*q), 1)
        k = i / max(1, len(points) - 1)
        pt.radius = r if r_end is None else r + (r_end - r) * k
    return link(bpy.data.objects.new("tube", cu), mat)


def ball(x, y, d, r, mat, squash=(1, 1, 1)):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=48, v_segments=24, radius=1)
    ob = mesh_from_bmesh("ball", bm, mat)
    ob.location = V(x, y, d)
    ob.scale = (r * squash[0], r * squash[1], r * squash[2])
    return ob


def disc(x, y, d, r, mat, ry=None, thick=0.3):
    """A flat round badge facing the camera."""
    ry = ry or r
    a = np.linspace(0, 2 * math.pi, 48, endpoint=False)
    return plate([(x + r * math.cos(t), y + ry * math.sin(t)) for t in a], d - thick, d, mat)


def ring(x, y, d, r, minor, mat, axis="y"):
    """A torus centred on (x, y, d) whose axis is Blender's x (along the hull), y (to camera) or z."""
    ob = link(bpy.data.objects.new("ring", bpy.data.meshes.new("ring")), mat)
    n, m = 96, 14
    u, v = np.meshgrid(np.arange(n) * 2 * math.pi / n, np.arange(m) * 2 * math.pi / m, indexing="ij")
    rr = r + minor * np.cos(v)
    a, b, c = rr * np.cos(u), rr * np.sin(u), minor * np.sin(v)
    xyz = {"x": (c, a, b), "y": (a, c, b), "z": (a, b, c)}[axis]
    verts = np.stack([q.ravel() for q in xyz], 1)
    faces = [
        (i * m + j, i * m + (j + 1) % m, (i + 1) % n * m + (j + 1) % m, (i + 1) % n * m + j)
        for i in range(n)
        for j in range(m)
    ]
    ob.data.from_pydata(verts.tolist(), [], faces)
    ob.data.shade_smooth()
    ob.location = V(x, y, d)
    return ob


def text(s, x, y, d, size, mat, font="Oswald[wght].ttf", width=None, tilt=0.0):
    """Lettering facing the camera, centred on pixel (x, y); size = letter height in pixels."""
    cu = bpy.data.curves.new("text", "FONT")
    cu.body = s
    cu.font = bpy.data.fonts.load(str(FONTS / font))
    cu.align_x, cu.align_y = "CENTER", "CENTER"
    cu.extrude = 0.05
    ob = link(bpy.data.objects.new("text", cu), mat)
    bpy.context.view_layer.update()
    k = size / ob.dimensions.y
    ob.scale = (k if width is None else width / ob.dimensions.x, k, k)
    ob.rotation_euler = (math.pi / 2, math.radians(tilt), 0)
    ob.location = V(x, y, d - 0.1)
    return ob


def foil(keys, mat, upright=False):
    """A wing or fin with an aerofoil section: keys (span, x_nose, x_tail, y, thickness).

    The span runs in depth, or up the screen (span = -y, y = depth) when upright."""
    a = np.linspace(0, 1, 13)
    half = 2.6 * (0.2969 * np.sqrt(a) - 0.126 * a - 0.3516 * a**2 + 0.2843 * a**3 - 0.1036 * a**4)
    sect = [(t, h) for t, h in zip(a, half)] + [(t, -h) for t, h in zip(a[-2:0:-1], half[-2:0:-1])]
    bm = bmesh.new()
    rings = []
    for s, x0, x1, y, th in keys:
        pts = [(x0 + (x1 - x0) * t, y + th * h) for t, h in sect]
        rings.append([bm.verts.new(V(x, s, q) if upright else V(x, q, s)) for x, q in pts])
    n = len(sect)
    for r0, r1 in zip(rings, rings[1:]):
        for k in range(n):
            bm.faces.new((r0[k], r0[(k + 1) % n], r1[(k + 1) % n], r1[k]))
    bm.faces.new(rings[0])
    bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = mesh_from_bmesh("foil", bm, mat)
    ob.data.set_sharp_from_angle(angle=math.radians(50))
    return ob


def decal(*objects):
    """Paint-thin details (lettering, windows, seams) may float in front of a curved hull:
    they must not cast shadows on it."""
    for ob in objects:
        ob.visible_shadow = ob.visible_diffuse = ob.visible_glossy = False
    return objects[0]


def group(objects, pivot=(0, 0, 0)):
    """An empty that carries the objects, so that they can be turned together."""
    e = link(bpy.data.objects.new("group", None))
    e.location = V(*pivot)
    bpy.context.view_layer.update()
    for ob in objects:
        if ob.parent is None:
            ob.parent = e
            ob.matrix_parent_inverse = e.matrix_world.inverted()
    return e


# ---------------------------------------------------------------- rendering

def light(sun=(-0.55, -0.6, 0.75), energy=3.2, sky="#dfe9f5", horizon="#9fb0c0", ground="#5a5f63", strength=0.75):
    """A sun shining from the given direction and a sky that goes from ground to zenith."""
    sc = bpy.context.scene
    w = bpy.data.worlds.new("sky")
    sc.world = w
    w.use_nodes = True
    N, L = w.node_tree.nodes, w.node_tree.links
    tc, sep, ramp = N.new("ShaderNodeTexCoord"), N.new("ShaderNodeSeparateXYZ"), N.new("ShaderNodeValToRGB")
    mr = N.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = -1
    L.new(tc.outputs["Generated"], sep.inputs[0])
    L.new(sep.outputs["Z"], mr.inputs["Value"])
    L.new(mr.outputs["Result"], ramp.inputs["Fac"])
    el = ramp.color_ramp.elements
    el[0].position, el[0].color = 0.4, (*srgb(ground), 1)
    el[1].position, el[1].color = 0.85, (*srgb(sky), 1)
    mid = el.new(0.52)
    mid.color = (*srgb(horizon), 1)
    L.new(ramp.outputs["Color"], N["Background"].inputs["Color"])
    N["Background"].inputs["Strength"].default_value = strength
    s = link(bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN")))
    s.data.energy = energy
    s.data.angle = math.radians(6)
    s.rotation_mode = "QUATERNION"
    s.rotation_quaternion = Vector(sun).to_track_quat("Z", "Y")


def tint(direction, color, energy):
    """An extra coloured light from the given direction, without shadows."""
    s = link(bpy.data.objects.new("tint", bpy.data.lights.new("tint", "SUN")))
    s.data.energy, s.data.color, s.data.use_shadow = energy, srgb(color), False
    s.data.angle = math.radians(40)
    s.rotation_mode = "QUATERNION"
    s.rotation_quaternion = Vector(direction).to_track_quat("Z", "Y")


def shoot(w, h, scale, samples=64, view=None):
    """Renders the frame (w x h original pixels) at the given scale; returns RGBA float 0..1."""
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.render.film_transparent = True
    sc.render.resolution_x, sc.render.resolution_y = w * scale, h * scale
    sc.render.image_settings.color_mode = "RGBA"
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "Medium High Contrast"
    if sc.camera is None:
        cam = bpy.data.cameras.new("cam")
        cam.type = "ORTHO"
        cam.clip_end = 5000
        ob = link(bpy.data.objects.new("cam", cam))
        ob.rotation_euler = (math.pi / 2, 0, 0)
        sc.camera = ob
    sc.camera.data.ortho_scale = max(w, h)
    sc.camera.location = (w / 2, -1000, -h / 2)
    with tempfile.TemporaryDirectory() as tmp:
        sc.render.filepath = str(Path(tmp) / "r.png")
        bpy.ops.render.render(write_still=True)
        return np.asarray(Image.open(sc.render.filepath).convert("RGBA")).astype(np.float32) / 255


def over(top, bottom):
    """Alpha composite of two RGBA float images."""
    a = top[..., 3:] + bottom[..., 3:] * (1 - top[..., 3:])
    rgb = top[..., :3] * top[..., 3:] + bottom[..., :3] * bottom[..., 3:] * (1 - top[..., 3:])
    return np.concatenate([np.divide(rgb, a, out=np.zeros_like(rgb), where=a > 1e-6), a], -1)


def blur(a, r):
    im = Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8))
    return np.asarray(im.filter(ImageFilter.GaussianBlur(r))).astype(np.float32) / 255


def bloom(img, lamps, scale):
    """Soft light round lamps: rows (x, y, radius, '#colour', strength) in original pixels."""
    h, w = img.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w]
    out = img
    for x, y, r, c, s in lamps:
        q = np.hypot((xx + 0.5) / scale - x, (yy + 0.5) / scale - y) / r
        a = np.clip(1 - q, 0, 1) ** 2 * s
        rgb = np.array([int(c[i : i + 2], 16) / 255 for i in (1, 3, 5)], np.float32)
        lay = np.concatenate([np.broadcast_to(rgb, (h, w, 3)), a[..., None]], -1).astype(np.float32)
        out = over(lay, out)
    return out


def blades(w, h, scale, rows, color="#20242e", edge=None, tip=None):
    """Motion-blurred rotor blades: rows (x0, y0, x1, y1, width0, width1, alpha0, alpha1).

    edge: colour of a lit strip along the upper side of each blade, tip: colour of its end;
    together they keep dark blades readable against a dark sky."""

    def rgb_of(c):
        return np.array([int(c[i : i + 2], 16) / 255 for i in (1, 3, 5)], np.float32)

    ss = 2
    yy, xx = np.mgrid[0 : h * scale * ss, 0 : w * scale * ss].astype(np.float32)
    xx, yy = (xx + 0.5) / (scale * ss), (yy + 0.5) / (scale * ss)
    a = np.zeros(xx.shape, np.float32)
    rgb = np.broadcast_to(rgb_of(color), xx.shape + (3,)).copy()
    for x0, y0, x1, y1, w0, w1, a0, a1 in rows:
        dx, dy = x1 - x0, y1 - y0
        ln = math.hypot(dx, dy)
        t = ((xx - x0) * dx + (yy - y0) * dy) / ln**2
        off = np.abs((xx - x0) * dy - (yy - y0) * dx) / ln
        half = (w0 + (w1 - w0) * np.clip(t, 0, 1)) / 2
        soft = np.clip(1 - (off / np.maximum(half, 0.05)) ** 2, 0, 1) ** 0.6
        along = np.clip(t * ln / 0.4, 0, 1) * np.clip((1 - t) * ln / 3, 0, 1)
        new = soft * along * (a0 + (a1 - a0) * np.clip(t, 0, 1))
        paint_ = np.broadcast_to(rgb_of(color), xx.shape + (3,))
        if edge:
            up = ((yy - y0) * dx - (xx - x0) * dy) / ln * (-1 if dx > 0 else 1) / np.maximum(half, 0.05)
            lit = np.clip((up - 0.05) / 0.35, 0, 1)[..., None]
            paint_ = paint_ + (rgb_of(edge) - paint_) * lit
        if tip:
            end = np.clip((t - 0.86) / 0.02, 0, 1)[..., None]
            paint_ = paint_ + (rgb_of(tip) - paint_) * end
        rgb = np.where((new > a)[..., None], paint_, rgb)
        a = np.maximum(a, new)
    # average colour weighted by alpha, so that edges take no colour from empty pixels
    lay = np.concatenate([rgb * a[..., None], a[..., None]], -1).reshape(h * scale, ss, w * scale, ss, 4).mean((1, 3))
    lay[..., :3] = np.where(lay[..., 3:] > 1e-4, lay[..., :3] / np.maximum(lay[..., 3:], 1e-4), rgb_of(color))
    return lay.astype(np.float32)


__all__ = [n for n in dir() if not n.startswith("_")]
