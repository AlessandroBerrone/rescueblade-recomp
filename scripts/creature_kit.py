"""Organic building blocks for scripts/render_creatures.py, on top of vehicle_kit.py: skins with
painted colours, shapes inflated from an outline, bodies swept along a curved spine and fins.

Coordinates are those of vehicle_kit: original pixels (x right, y down) plus a depth d that
grows away from the camera.
"""

from __future__ import annotations

import math

import bpy  # noqa: E402  (bpy must load before the rest)
import numpy as np

from render_pickups import link
from vehicle_kit import curve_at, srgb


# ---------------------------------------------------------------- curves

def spline(points, closed=False, n=10):
    """A smooth line through the points. A third element, "c", makes a point a sharp corner."""
    corner = [len(p) > 2 and p[2] == "c" for p in points]
    P = np.array([p[:2] for p in points], float)
    m = len(P)
    out = []
    for i in range(m if closed else m - 1):
        j = (i + 1) % m
        a, b = P[i], P[j]
        ln = np.hypot(*(b - a))

        def tangent(k):
            if corner[k] or (not closed and k in (0, m - 1)):
                return b - a
            t = P[(k + 1) % m] - P[k - 1]
            return t / max(np.hypot(*t), 1e-6) * ln

        t0, t1 = tangent(i), tangent(j)
        u = np.linspace(0, 1, n, endpoint=False)[:, None]
        out.append(
            (2 * u**3 - 3 * u**2 + 1) * a + (u**3 - 2 * u**2 + u) * t0
            + (-2 * u**3 + 3 * u**2) * b + (u**3 - u**2) * t1
        )
    if not closed:
        out.append(P[-1:])
    return np.concatenate(out)


def nearest(X, Y, line, closed=False):
    """Distance to a polyline, position along it (0..1) and the nearest point."""
    a = line
    b = np.roll(line, -1, 0) if closed else line[1:]
    a = a if closed else a[:-1]
    best = np.full(X.shape, 1e18)
    pos, cx, cy = np.zeros(X.shape), np.zeros(X.shape), np.zeros(X.shape)
    for i, (p, q) in enumerate(zip(a, b)):
        dx, dy = q - p
        t = np.clip(((X - p[0]) * dx + (Y - p[1]) * dy) / max(dx * dx + dy * dy, 1e-9), 0, 1)
        qx, qy = p[0] + t * dx, p[1] + t * dy
        d = (X - qx) ** 2 + (Y - qy) ** 2
        k = d < best
        best[k], pos[k], cx[k], cy[k] = d[k], (i + t[k]) / len(a), qx[k], qy[k]
    return np.sqrt(best), pos, cx, cy


def signed(X, Y, poly):
    """Signed distance to a closed outline (positive inside) and the nearest point on it."""
    d, _, cx, cy = nearest(X, Y, poly, True)
    inside = np.zeros(X.shape, bool)
    for (x0, y0), (x1, y1) in zip(poly, np.roll(poly, -1, 0)):
        if y0 != y1:
            inside ^= ((Y < y0) != (Y < y1)) & (X < x0 + (Y - y0) * (x1 - x0) / (y1 - y0))
    return np.where(inside, d, -d), cx, cy


# ---------------------------------------------------------------- skins

def skin(rough=0.42, coat=0.15, bump=0.0, grain=1.0, shine=0.25):
    """A material that takes its colour from the vertices, with optional fine bumps."""
    m = bpy.data.materials.new("skin")
    m.use_nodes = True
    N, L = m.node_tree.nodes, m.node_tree.links
    p = N["Principled BSDF"]
    p.inputs["Roughness"].default_value = rough
    p.inputs["Coat Weight"].default_value = coat
    p.inputs["Coat Roughness"].default_value = shine
    at = N.new("ShaderNodeAttribute")
    at.attribute_name = "col"
    L.new(at.outputs["Color"], p.inputs["Base Color"])
    if bump:
        nz, bp = N.new("ShaderNodeTexNoise"), N.new("ShaderNodeBump")
        geo = N.new("ShaderNodeNewGeometry")
        nz.inputs["Scale"].default_value = 1 / grain
        nz.inputs["Detail"].default_value = 3
        bp.inputs["Strength"].default_value = bump
        L.new(geo.outputs["Position"], nz.inputs["Vector"])
        L.new(nz.outputs["Fac"], bp.inputs["Height"])
        L.new(bp.outputs["Normal"], p.inputs["Normal"])
    return m


def mesh(P, faces, col, mat):
    """An object from points (x, y, d), quads and linear RGB per point."""
    me = bpy.data.meshes.new("skin")
    me.from_pydata(np.stack([P[:, 0], P[:, 2], -P[:, 1]], 1).tolist(), [], faces.tolist())
    a = me.color_attributes.new("col", "FLOAT_COLOR", "POINT")
    a.data.foreach_set("color", np.concatenate([col, np.ones((len(col), 1))], 1).astype(np.float32).ravel())
    me.shade_smooth()
    return link(bpy.data.objects.new("skin", me), mat)


def step(v, a, b):
    t = np.clip((v - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def mix(c, color, mask):
    return c + (np.array(srgb(color)) - c) * np.clip(mask, 0, 1)[..., None]


class Canvas:
    """The colour and the sculpted relief of a shape, painted in original pixels."""

    def __init__(self, X, Y, sd, color):
        self.X, self.Y, self.sd = X, Y, sd
        self.col = np.broadcast_to(np.array(srgb(color)), X.shape + (3,)).copy()
        self.dh = np.zeros(X.shape)

    def paint(self, mask, color, a=1.0):
        self.col = mix(self.col, color, mask * a)

    def line(self, pts, w, w1=None, crisp=False):
        """Mask of a brush stroke w wide at the start and w1 at the end."""
        d, t, _, _ = nearest(self.X, self.Y, spline(pts))
        r = w + ((w if w1 is None else w1) - w) * t
        return 1 - step(d, r - 0.25, r + 0.25) if crisp else np.exp(-((d / np.maximum(r, 0.05)) ** 2))

    def stroke(self, pts, w, color, a=1.0, w1=None, crisp=False):
        self.paint(self.line(pts, w, w1, crisp), color, a)

    def carve(self, pts, w, depth, w1=None):
        """Sinks a groove (or, with a negative depth, raises a ridge) that fades out at its ends."""
        d, t, _, _ = nearest(self.X, self.Y, spline(pts))
        r = w + ((w if w1 is None else w1) - w) * t
        self.dh -= depth * np.exp(-((d / r) ** 2)) * step(t, 0, 0.2) * (1 - step(t, 0.8, 1))

    def blob(self, x, y, rx, ry, color=None, a=1.0, tilt=0.0, lift=0.0):
        c, s = math.cos(math.radians(tilt)), math.sin(math.radians(tilt))
        u, v = (self.X - x) * c + (self.Y - y) * s, (self.Y - y) * c - (self.X - x) * s
        m = np.exp(-((u / rx) ** 2 + (v / ry) ** 2))
        if color:
            self.paint(m, color, a)
        self.dh += lift * m

    def region(self, outline, color, a=1.0, soft=0.5):
        s, _, _ = signed(self.X, self.Y, spline(outline, True))
        self.paint(step(s, -soft, soft), color, a)

    def rim(self, width, color, a=1.0):
        """Darkens towards the outline."""
        self.paint(np.exp(-((np.maximum(self.sd, 0) / width) ** 2)), color, a)

    def noise(self, size, color, a, seed=0, lo=0.5, hi=0.8, stretch=(1, 1)):
        self.paint(step(cloud(self.X / size / stretch[0], self.Y / size / stretch[1], seed), lo, hi), color, a)


def cloud(u, v, seed=0):
    """Smooth value noise, 0..1, two octaves."""
    rng = np.random.default_rng(seed)
    g = rng.random((64, 64))
    out = 0
    for k, w in ((1, 0.67), (2.1, 0.33)):
        x, y = np.asarray(u) * k + 7.3, np.asarray(v) * k + 3.1
        i, j = np.floor(x).astype(int), np.floor(y).astype(int)
        fx, fy = step(x - i, 0, 1), step(y - j, 0, 1)
        q = lambda a, b: g[a % 64, b % 64]  # noqa: E731
        out = out + w * (
            (q(i, j) * (1 - fx) + q(i + 1, j) * fx) * (1 - fy) + (q(i, j + 1) * (1 - fx) + q(i + 1, j + 1) * fx) * fy
        )
    return out


# ---------------------------------------------------------------- shapes

def inflate(inside, h):
    """Solves lap(u) = -2 with u = 0 outside: sqrt(u) is the height of a soap-bubble cushion."""
    u = None
    for k in (16, 8, 4, 2, 1):
        m = inside[::k, ::k]
        if min(m.shape) < 6:
            continue
        if u is None:
            u = np.zeros(m.shape)
        else:
            u = np.repeat(np.repeat(u, 2, 0), 2, 1)[: m.shape[0], : m.shape[1]]
            u = np.pad(u, ((0, m.shape[0] - u.shape[0]), (0, m.shape[1] - u.shape[1])))
        f = 2 * (h * k) ** 2
        for _ in range(500 if k >= 8 else 120):
            p = np.pad(u, 1)
            u = np.where(m, (p[:-2, 1:-1] + p[2:, 1:-1] + p[1:-1, :-2] + p[1:-1, 2:] + f) / 4, 0)
    return u


def puff(outline, color, d=0.0, art=None, mat=None, fat=1.0, cap=None, res=4, smooth=True, lean=(0, 0)):
    """A cushion with the given outline, whose middle bulges towards the camera.

    color: base colour, then art(canvas) paints and sculpts it. fat scales the bulge, cap limits
    it (pixels), lean = (dx, dy) tilts the base plane: depth added per pixel.
    """
    poly = spline(outline, True) if smooth else np.array([p[:2] for p in outline], float)
    x0, y0 = poly.min(0) - 1.5
    x1, y1 = poly.max(0) + 1.5
    h = 1 / res
    X, Y = np.meshgrid(np.arange(x0, x1, h), np.arange(y0, y1, h))
    sd, cx, cy = signed(X, Y, poly)
    inside = sd > 0
    u = inflate(inside, h)
    # next to the edge the grid is coarse: rebuild the slope from the exact distance
    q, w = np.where(inside, u / np.maximum(sd, h / 2), 0), inside.astype(float)
    for _ in range(12):
        for ax in (0, 1):
            q = (np.roll(q, 1, ax) + 2 * q + np.roll(q, -1, ax)) / 4
            w = (np.roll(w, 1, ax) + 2 * w + np.roll(w, -1, ax)) / 4
    edge = 1 - step(sd, 0.6, 1.8)
    u = np.where(inside, u * (1 - edge) + edge * q / np.maximum(w, 1e-6) * sd, 0)
    H = fat * np.sqrt(np.maximum(u, 0))
    if cap:
        H = cap * np.tanh(H / cap)
    c = Canvas(X, Y, sd, color)
    if art:
        art(c)
    H = np.maximum(H + c.dh * step(sd, 0, 2.5), 0)
    cell = inside[:-1, :-1] | inside[1:, :-1] | inside[:-1, 1:] | inside[1:, 1:]
    used = np.zeros(X.shape, bool)
    for a in (slice(None, -1), slice(1, None)):
        for b in (slice(None, -1), slice(1, None)):
            used[a, b] |= cell
    X, Y = np.where(inside, X, cx), np.where(inside, Y, cy)
    idx = np.full(X.shape, -1)
    idx[used] = np.arange(used.sum())
    i, j = np.nonzero(cell)
    faces = np.stack([idx[i, j], idx[i + 1, j], idx[i + 1, j + 1], idx[i, j + 1]], 1)
    D = d - H + lean[0] * (X - poly[:, 0].mean()) + lean[1] * (Y - poly[:, 1].mean())
    P = np.stack([X[used], Y[used], D[used]], 1)
    return mesh(P, faces, c.col[used], mat or skin())


def surface(P, col, mat, wrap=True):
    """A grid of points [i, j, xyz] closed around j."""
    n, m = P.shape[:2]
    i, j = np.meshgrid(np.arange(n - 1), np.arange(m if wrap else m - 1), indexing="ij")
    i, j = i.ravel(), j.ravel()
    k = (j + 1) % m
    faces = np.stack([i * m + j, i * m + k, (i + 1) * m + k, (i + 1) * m + j], 1)
    ob = mesh(P.reshape(-1, 3), faces, np.broadcast_to(col, P.shape).reshape(-1, 3), mat)
    return ob


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


class Spine:
    """A curved axis through rows (s, x, y, d). dorsal is the direction of the back."""

    def __init__(self, rows, dorsal):
        self.rows = np.array(rows, float)
        self.s0, self.s1 = self.rows[0, 0], self.rows[-1, 0]
        self.dorsal = np.array(dorsal, float)

    def axes(self, s):
        s = np.asarray(s, float)
        f = s.ravel()
        P = spline3(self.rows, f)
        e = 0.5
        T = unit(spline3(self.rows, np.minimum(f + e, self.s1)) - spline3(self.rows, np.maximum(f - e, self.s0)))
        W = unit(self.dorsal - (T @ self.dorsal)[:, None] * T)
        U = np.cross(T, W)
        sh = s.shape + (3,)
        return P.reshape(sh), T.reshape(sh), U.reshape(sh), W.reshape(sh)

    def at(self, s, u=0.0, v=0.0):
        """The point at s along the axis, u to the side and v towards the back."""
        P, _, U, W = self.axes(np.array([s], float))
        return (P + u * U + v * W)[0]


def body(spine, girth, color, mat, steps=160, n=96):
    """A body round a spine: girth rows are (s, half width, height above, height below the axis);
    color(s, side, up) gives linear RGB, with side and up the cosines round the section."""
    s = np.linspace(spine.s0, spine.s1, steps)
    g = curve_at(girth, s)
    a = np.linspace(0, 2 * math.pi, n, endpoint=False)
    P, _, U, W = spine.axes(s)
    ca, sa = np.cos(a), np.sin(a)
    v = np.where(sa > 0, g[:, 1:2] * sa, g[:, 2:3] * sa)
    Q = P[:, None] + (g[:, :1] * ca)[..., None] * U[:, None] + v[..., None] * W[:, None]
    S, _ = np.meshgrid(s, a, indexing="ij")
    return surface(Q, color(S, np.broadcast_to(ca, S.shape), np.broadcast_to(sa, S.shape)), mat)


def worm(rows, color, mat, steps=60, n=32, caps=True):
    """A soft tube through rows (x, y, d, radius) with rounded ends. color: '#hex' or f(t, right, front),
    with right and front the cosines round the section (front faces the camera)."""
    R = np.array(rows, float)
    ln = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(R[:, :3], axis=0), axis=1))])
    keys = np.concatenate([ln[:, None], R], 1)
    t = np.linspace(0, ln[-1], steps)
    v = spline3(keys, t)
    T = unit(np.gradient(v[:, :3], axis=0))
    r = np.maximum(v[:, 3], 0.02)
    P = v[:, :3]
    if caps:
        head = P[0] - T[0] * r[0] * np.sin(np.linspace(math.pi / 2, 0, 7))[:-1, None]
        tail = P[-1] + T[-1] * r[-1] * np.sin(np.linspace(0, math.pi / 2, 7))[1:, None]
        rh = r[0] * np.cos(np.linspace(math.pi / 2, 0, 7))[:-1]
        rt = r[-1] * np.cos(np.linspace(0, math.pi / 2, 7))[1:]
        P = np.concatenate([head, P, tail])
        T = np.concatenate([np.repeat(T[:1], 6, 0), T, np.repeat(T[-1:], 6, 0)])
        r = np.concatenate([rh, r, rt])
        t = np.concatenate([np.zeros(6), t, np.full(6, ln[-1])])
    F = np.array([0.0, 0.0, -1.0])
    F = unit(F - (T @ F)[:, None] * T)
    Rg = np.cross(F, T)
    a = np.linspace(0, 2 * math.pi, n, endpoint=False)
    ca, sa = np.cos(a), np.sin(a)
    Q = P[:, None] + r[:, None, None] * (ca[None, :, None] * Rg[:, None] + sa[None, :, None] * F[:, None])
    if callable(color):
        tt = np.broadcast_to((t / ln[-1])[:, None], Q.shape[:2])
        col = color(tt, np.broadcast_to(ca, tt.shape), np.broadcast_to(sa, tt.shape))
    else:
        col = np.array(srgb(color))
    return surface(Q, col, mat)


def spline3(keys, t):
    """Smooth interpolation of rows (t, ...) that keeps the direction at bends."""
    k = np.asarray(keys, float)
    x, y = k[:, 0], k[:, 1:]
    m = np.gradient(y, x, axis=0) if len(x) > 2 else np.repeat(np.diff(y, axis=0) / np.diff(x)[:, None], 2, 0)
    i = np.clip(np.searchsorted(x, t, side="right") - 1, 0, len(x) - 2)
    H = (x[i + 1] - x[i])[:, None]
    u = (t - x[i])[:, None] / H
    return (
        (2 * u**3 - 3 * u**2 + 1) * y[i] + (u**3 - 2 * u**2 + u) * H * m[i]
        + (-2 * u**3 + 3 * u**2) * y[i + 1] + (u**3 - u**2) * H * m[i + 1]
    )


def cup(at, axis, r, mat, rim="#f7dccb", skin_color="#e2b3a2", pit="#a34d55"):
    """A sucker of radius r standing on the point at, open towards axis."""
    prof = [(-0.5, 0.62, skin_color), (0.05, 0.66, skin_color), (0.45, 0.84, skin_color), (0.72, 1.0, rim), (0.92, 0.96, rim), (0.98, 0.8, rim),
            (0.84, 0.6, rim), (0.6, 0.46, pit), (0.42, 0.3, pit), (0.36, 0.02, pit)]
    n = unit(np.array(axis, float))
    u = unit(np.cross(n, (0.0, 1.0, 0.0)))
    v = np.cross(n, u)
    t = np.arange(len(prof), dtype=float)
    q = np.linspace(0, len(prof) - 1, 40)
    zr = spline3(np.array([(k, a, b) for k, (a, b, _) in zip(t, prof)]), q) * r
    col = np.stack([np.interp(q, t, [srgb(c)[k] for *_, c in prof]) for k in range(3)], 1)
    a = np.linspace(0, 2 * math.pi, 32, endpoint=False)
    P = np.array(at) + zr[:, None, :1] * n + zr[:, None, 1:] * (np.cos(a)[None, :, None] * u + np.sin(a)[None, :, None] * v)
    return surface(P, col[:, None], mat)


def blade(front, back, thick, color, mat, steps=40):
    """A fin between its leading and trailing edges, each a list of (x, y, d) from root to tip.
    color: '#hex' or f(span 0..1, chord 0..1)."""
    q = np.linspace(0, 1, steps)

    def edge(pts):
        p = np.array(pts, float)
        return spline3(np.concatenate([np.linspace(0, 1, len(p))[:, None], p], 1), q)

    A, B = edge(front), edge(back)
    c = (1 - np.cos(np.linspace(0, math.pi, 14))) / 2
    sec = np.sin(np.linspace(0, math.pi, 14)) ** 0.8
    chord = np.concatenate([c, c[-2:0:-1]])
    lift = np.concatenate([sec, -sec[-2:0:-1]])
    along = unit(np.gradient((A + B) / 2, axis=0))
    across = B - A
    nrm = np.cross(along, across)
    nrm = unit(nrm)
    # near the tip the chord vanishes: keep the last good direction
    good = np.linalg.norm(across, axis=1) > 0.05
    if good.any():
        nrm[~good] = nrm[np.nonzero(good)[0][-1]]
    half = np.minimum(thick / 2 * (1 - 0.75 * q), np.linalg.norm(across, axis=1) / 3 + 0.06)
    P = A[:, None] + across[:, None] * chord[None, :, None] + (half[:, None] * lift)[..., None] * nrm[:, None]
    if callable(color):
        col = color(*np.meshgrid(q, chord, indexing="ij"))
    else:
        col = np.array(srgb(color))
    return surface(P, col, mat)


__all__ = [n for n in dir() if not n.startswith("_") and n not in ("annotations", "link")]
