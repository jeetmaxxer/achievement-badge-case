"""Kanto Gym Badges - stylized enamel-pin badges, after JAEY 3D's "Kanto Gym Badges" set.

Run inside Blender 5.x (Text Editor > Run Script, or exec through the Blender MCP).
Re-running rebuilds everything in the "Kanto Badges" and "Kanto Studio" collections;
nothing else in the scene is touched.

Each badge is built from 2D outlines:
  * enamel cells   -> finely triangulated surfaces "inflated" from their outline
  * metal cloisons -> a filled 2D curve (outline + every cell as a hole), extruded and bevelled
  * Marsh          -> lathe profile, Thunder's centre -> faceted gem with bevel modifier
  * double-sided   -> every part is repeated on the back, turned 180 deg about the
                      badge's vertical axis, so the turntable shows the same face both ways
                      (Earth's diagonal leaf is reflected instead, so its outline lines up)
"""
import bpy
import math
from math import cos, sin, pi, radians, hypot, atan2, sqrt, acos
from mathutils import Vector, Matrix
from mathutils import noise as mnoise
from mathutils.kdtree import KDTree
from mathutils.geometry import delaunay_2d_cdt

BADGES_COLL = "Kanto Badges"
STUDIO_COLL = "Kanto Studio"

# ---------------------------------------------------------------- dimensions
G = 0.016          # core width of the metal lines between enamel cells (they show G + 2 * BEV wide)
RIM = 0.062        # outer metal rim beyond the outermost cells (plus the BEV rounding)
BEV = 0.02         # rounding radius of the metal lines: soft, polished, die-struck edges
EXT = 0.037        # half thickness of the metal frame (before bevel)
POCKET = 0.07      # outline the case pockets are cut to (the metal reaches 0.012 past it)
FRAME_TOP = 2 * (EXT + BEV)
CELL_BASE = 0.05   # z where the enamel starts (top of back plate)
RES = 0.022        # triangle size of enamel cells
SPACING = 2.75     # horizontal spacing between badges
ROW_SPACING = 3.95  # vertical spacing (keeps the 1:1 pair cameras clean)
SPIN_FRAMES = 144  # turntable loop length (frame 1 = straight-on front view)
WOBBLE = 0.0       # uneven enamel fill: max height wander of a cell surface (0 = perfectly level)
RINGS = 7          # vertex rings that carry the rounded edge of every enamel cell
CLEAN = True       # polished, factory-new finish: no scratches, smudges or tarnish
DENSE = 48         # outlines with more points than this are offset through a distance field


# ================================================================ colour utils
def _s2l(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def hexcol(h, a=1.0):
    h = h.lstrip('#')
    r, g, b = (int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    return (_s2l(r), _s2l(g), _s2l(b), a)


# ================================================================ 2D geometry
def clean(poly, eps=1e-5):
    out = []
    for p in poly:
        p = (float(p[0]), float(p[1]))
        if not out or hypot(p[0] - out[-1][0], p[1] - out[-1][1]) > eps:
            out.append(p)
    while len(out) > 2 and hypot(out[0][0] - out[-1][0], out[0][1] - out[-1][1]) <= eps:
        out.pop()
    return out


def signed_area(poly):
    a = 0.0
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        a += x1 * y2 - x2 * y1
    return a * 0.5


def ccw(poly):
    poly = clean(poly)
    return poly if signed_area(poly) > 0 else poly[::-1]


def _line_x(a0, a1, b0, b1):
    """Intersection of infinite lines a0-a1 and b0-b1 (None if parallel)."""
    dax, day = a1[0] - a0[0], a1[1] - a0[1]
    dbx, dby = b1[0] - b0[0], b1[1] - b0[1]
    den = dax * dby - day * dbx
    if abs(den) < 1e-12:
        return None
    t = ((b0[0] - a0[0]) * dby - (b0[1] - a0[1]) * dbx) / den
    return (a0[0] + dax * t, a0[1] + day * t)


def offset(poly, d, miter_limit=3.0):
    """Offset a simple polygon: d > 0 grows it, d < 0 shrinks it.
    Few-point outlines (octagons, stars) keep crisp mitred corners; dense curves (flames, hearts,
    drops) go through a distance field, which can't fold over itself in tight valleys."""
    if len(clean(poly)) > DENSE:
        return sdf_offset(poly, d)
    return offset_mitre(poly, d, miter_limit)


def sdf_offset(poly, d, h=0.005, step=0.014):
    """Exact equidistant curve: the d-level contour of the signed distance to the outline
    (marching squares on an h grid), resampled evenly. Convex corners round off, concave ones
    stay sharp - the shape a die-struck rim or a stamped cloison line really has."""
    import numpy as np
    poly = ccw(poly)
    P = np.array(poly)
    kd = kd_from([poly], h * 0.5)
    pad = abs(d) + 4 * h
    (x0, y0), (x1, y1) = P.min(0) - pad, P.max(0) + pad
    xs = np.arange(x0, x1 + h, h)
    ys = np.arange(y0, y1 + h, h)
    X, Y = np.meshgrid(xs, ys)
    ins = np.zeros(X.shape, bool)
    with np.errstate(divide='ignore', invalid='ignore'):
        for k in range(len(P)):
            (xa, ya), (xb, yb) = P[k - 1], P[k]
            ins ^= ((ya > Y) != (yb > Y)) & (X < (xb - xa) * (Y - ya) / (yb - ya) + xa)
    F = np.empty(X.shape)
    fx, fy, ff = X.ravel(), Y.ravel(), F.ravel()
    for i in range(ff.size):
        ff[i] = kd.find((fx[i], fy[i], 0.0))[2]
    F = np.where(ins, -F, F) - d                     # zero on the wanted curve, negative inside it
    ny, nx = F.shape

    def ept(key):                                    # crossing point on a grid edge
        kind, j, i = key
        a = F[j, i]
        if kind == 'h':
            b = F[j, i + 1]
            t = a / (a - b)
            return (xs[i] + t * h, ys[j])
        b = F[j + 1, i]
        t = a / (a - b)
        return (xs[i], ys[j] + t * h)
    nb = {}

    def link(p, q):
        nb.setdefault(p, []).append(q)
        nb.setdefault(q, []).append(p)
    neg = F < 0
    cells = np.argwhere((neg[:-1, :-1] != neg[:-1, 1:]) | (neg[:-1, :-1] != neg[1:, :-1])
                        | (neg[1:, 1:] != neg[:-1, 1:]))
    for j, i in cells:
        e = {}
        if neg[j, i] != neg[j, i + 1]:
            e['b'] = ('h', j, i)
        if neg[j + 1, i] != neg[j + 1, i + 1]:
            e['t'] = ('h', j + 1, i)
        if neg[j, i] != neg[j + 1, i]:
            e['l'] = ('v', j, i)
        if neg[j, i + 1] != neg[j + 1, i + 1]:
            e['r'] = ('v', j, i + 1)
        if len(e) == 2:
            p, q = e.values()
            link(p, q)
        elif len(e) == 4:                            # saddle: decide by the cell centre
            centre_neg = (F[j, i] + F[j, i + 1] + F[j + 1, i] + F[j + 1, i + 1]) < 0
            if centre_neg == neg[j, i]:
                link(e['b'], e['r']); link(e['t'], e['l'])
            else:
                link(e['b'], e['l']); link(e['t'], e['r'])
    loops, seen = [], set()
    for start in nb:
        if start in seen:
            continue
        loop, prev, cur = [], None, start
        while cur is not None and cur not in seen:
            seen.add(cur)
            loop.append(ept(cur))
            nxt = [q for q in nb[cur] if q != prev and q not in seen]
            prev, cur = cur, (nxt[0] if nxt else None)
        if len(loop) > 8:
            loops.append(loop)
    best = max(loops, key=lambda L: abs(signed_area(L)))
    if is_mirror(poly):
        return mirror_resample(best, step)    # exactly symmetric, left matches right
    return ccw(uniform(best, step))


def offset_mitre(poly, d, miter_limit=3.0):
    """Mitre offset of a simple polygon. d > 0 grows it, d < 0 shrinks it.
    Segments that flip direction (local self-overlaps at tight corners) are collapsed."""
    poly = ccw(poly)
    n = len(poly)
    out = []
    for i in range(n):
        p0, p1, p2 = Vector(poly[i - 1]), Vector(poly[i]), Vector(poly[(i + 1) % n])
        e1 = (p1 - p0).normalized()
        e2 = (p2 - p1).normalized()
        n1 = Vector((e1.y, -e1.x))
        n2 = Vector((e2.y, -e2.x))
        den = 1.0 + n1.dot(n2)
        if den < 1e-6:
            v = n1 * d
        else:
            v = (n1 + n2) * (d / den)
            if v.length > abs(d) * miter_limit:
                v = v.normalized() * abs(d) * miter_limit
        q = p1 + v
        out.append((q.x, q.y))
    # collapse flipped segments
    q, p = out, list(poly)
    changed = True
    while changed and len(q) > 4:
        changed = False
        n = len(q)
        for i in range(n):
            j = (i + 1) % n
            oq = (q[j][0] - q[i][0], q[j][1] - q[i][1])
            op = (p[j][0] - p[i][0], p[j][1] - p[i][1])
            if oq[0] * op[0] + oq[1] * op[1] < 0:
                mid = ((q[i][0] + q[j][0]) / 2, (q[i][1] + q[j][1]) / 2)
                X = _line_x(q[i - 1], q[i], q[j], q[(j + 1) % n])
                if X is None or hypot(X[0] - mid[0], X[1] - mid[1]) > 4 * abs(d):
                    X = mid
                q[i] = X
                del q[j]
                del p[j]
                changed = True
                break
    # drop needle vertices (near 180 degree turn-backs); curve bevels explode on them
    q = clean(q)
    changed = True
    while changed and len(q) > 4:
        changed = False
        n = len(q)
        for i in range(n):
            a, b, c = Vector(q[i - 1]), Vector(q[i]), Vector(q[(i + 1) % n])
            u, w = (b - a), (c - b)
            if u.length < 1e-9 or w.length < 1e-9 or u.normalized().dot(w.normalized()) < -0.94:
                del q[i]
                changed = True
                break
    return q


def inside(poly, p):
    x, y = p
    c = False
    n = len(poly)
    j = n - 1
    for i in range(n):
        xi, yi = poly[i]
        xj, yj = poly[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            c = not c
        j = i
    return c


def resample(poly, step, closed=True):
    pts = []
    n = len(poly)
    m = n if closed else n - 1
    for i in range(m):
        a, b = Vector(poly[i]), Vector(poly[(i + 1) % n])
        k = max(1, int(math.ceil((b - a).length / step)))
        for j in range(k):
            q = a.lerp(b, j / k)
            pts.append((q.x, q.y))
    if not closed:
        pts.append(tuple(poly[-1]))
    return pts


def uniform(poly, step):
    """Resample a closed polygon to (roughly) uniform spacing."""
    poly = clean(poly)
    n = len(poly)
    seg = [hypot(poly[(i + 1) % n][0] - poly[i][0], poly[(i + 1) % n][1] - poly[i][1]) for i in range(n)]
    total = sum(seg)
    m = max(8, int(round(total / step)))
    out = []
    i, acc = 0, 0.0
    for k in range(m):
        s = total * k / m
        while acc + seg[i] < s and i < n - 1:
            acc += seg[i]
            i += 1
        t = (s - acc) / seg[i] if seg[i] > 0 else 0.0
        a, b = poly[i], poly[(i + 1) % n]
        out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
    return out


def is_mirror(poly, tol=0.003):
    """True if the closed outline is its own mirror image across x = 0."""
    if len(poly) < 3:
        return False
    kd = kd_from([poly], 0.002)
    return all(kd.find((-x, y, 0.0))[2] < tol for x, y in poly[::max(1, len(poly) // 97)])


def _uniform_open(pts, step):
    seg = [hypot(pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1]) for i in range(len(pts) - 1)]
    total = sum(seg)
    m = max(2, int(round(total / step)))
    out, i, acc = [], 0, 0.0
    for k in range(m + 1):
        s = total * k / m
        while i < len(seg) - 1 and acc + seg[i] < s:
            acc += seg[i]
            i += 1
        t = min(1.0, (s - acc) / seg[i]) if seg[i] > 0 else 0.0
        a, b = pts[i], pts[i + 1]
        out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
    out[0], out[-1] = tuple(pts[0]), tuple(pts[-1])
    return out


def mirror_resample(poly, step):
    """Even resampling of a mirror-symmetric closed outline that is exactly symmetric:
    the right half (bottom axis crossing -> top axis crossing) is resampled and mirrored."""
    poly = ccw(clean(poly))
    n = len(poly)
    cuts = []
    for i in range(n):
        (xa, ya), (xb, yb) = poly[i], poly[(i + 1) % n]
        if (xa >= 0) != (xb >= 0):
            t = xa / (xa - xb)
            cuts.append((i, (0.0, ya + (yb - ya) * t)))
    bot = min(cuts, key=lambda c: c[1][1])
    top = max(cuts, key=lambda c: c[1][1])
    chain, i = [bot[1]], (bot[0] + 1) % n
    while True:                               # counter-clockwise from the bottom = the right side
        chain.append(poly[i])
        if i == top[0]:
            break
        i = (i + 1) % n
    chain.append(top[1])
    half = _uniform_open(clean([(max(0.0, x), y) for x, y in chain]), step)
    half[0], half[-1] = (0.0, half[0][1]), (0.0, half[-1][1])
    return half + [(-x, y) for x, y in reversed(half[1:-1])]


def chaikin(poly, it=2):
    for _ in range(it):
        out = []
        n = len(poly)
        for i in range(n):
            p, q = poly[i], poly[(i + 1) % n]
            out.append((0.75 * p[0] + 0.25 * q[0], 0.75 * p[1] + 0.25 * q[1]))
            out.append((0.25 * p[0] + 0.75 * q[0], 0.25 * p[1] + 0.75 * q[1]))
        poly = out
    return poly


def polar(r, a, c=(0.0, 0.0)):
    return (c[0] + r * cos(a), c[1] + r * sin(a))


def reg(n, r, a0=0.0, c=(0.0, 0.0)):
    return [polar(r, a0 + 2 * pi * k / n, c) for k in range(n)]


def arc(c, r, a0, a1, n):
    """n points from angle a0 towards a1 (end point excluded)."""
    return [polar(r, a0 + (a1 - a0) * i / n, c) for i in range(n)]


def qbez(p0, c, p1, n=12):
    out = []
    for i in range(n):
        t = i / n
        u = 1 - t
        out.append((u * u * p0[0] + 2 * u * t * c[0] + t * t * p1[0],
                    u * u * p0[1] + 2 * u * t * c[1] + t * t * p1[1]))
    return out


def cbez(p0, c0, c1, p1, n=16):
    out = []
    for i in range(n):
        t = i / n
        u = 1 - t
        out.append((u ** 3 * p0[0] + 3 * u * u * t * c0[0] + 3 * u * t * t * c1[0] + t ** 3 * p1[0],
                    u ** 3 * p0[1] + 3 * u * u * t * c0[1] + 3 * u * t * t * c1[1] + t ** 3 * p1[1]))
    return out


def teardrop(h, w_scale=1.0, cy=0.0, n=160):
    """Point up, rounded bottom. h = half height."""
    return [(sin(t) * abs(sin(t / 2)) * h * w_scale, cy + cos(t) * h)
            for t in (2 * pi * i / n for i in range(n))]


def squircle(r, p=4.0, n=96):
    out = []
    for i in range(n):
        a = 2 * pi * i / n
        c, s = cos(a), sin(a)
        out.append((r * math.copysign(abs(c) ** (2 / p), c), r * math.copysign(abs(s) ** (2 / p), s)))
    return out


def scale2(poly, s, c=(0.0, 0.0)):
    return [(c[0] + (x - c[0]) * s, c[1] + (y - c[1]) * s) for x, y in poly]


def clip_halfplane(poly, a, b):
    """Keep the part of poly left of the directed line a->b."""
    def side(p):
        return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])
    out = []
    n = len(poly)
    for i in range(n):
        P, Q = poly[i], poly[(i + 1) % n]
        sp, sq = side(P), side(Q)
        if sp >= 0:
            out.append(P)
        if (sp >= 0) != (sq >= 0):
            t = sp / (sp - sq)
            out.append((P[0] + (Q[0] - P[0]) * t, P[1] + (Q[1] - P[1]) * t))
    return out


def clip_convex(poly, clip):
    clip = ccw(clip)
    for i in range(len(clip)):
        poly = clip_halfplane(poly, clip[i], clip[(i + 1) % len(clip)])
        if not poly:
            break
    return poly


def kd_from(loops, step, open_lines=()):
    pts = []
    for L in loops:
        pts += resample(L, step)
    for L in open_lines:
        pts += resample(L, step, closed=False)
    kd = KDTree(len(pts))
    for i, p in enumerate(pts):
        kd.insert((p[0], p[1], 0.0), i)
    kd.balance()
    return kd


# ================================================================ scene utils
def ensure_coll(name, parent=None):
    c = bpy.data.collections.get(name)
    if c is None:
        c = bpy.data.collections.new(name)
        (parent or bpy.context.scene.collection).children.link(c)
    return c


def _remove_obj(ob):
    data = ob.data
    act = ob.animation_data.action if ob.animation_data else None
    bpy.data.objects.remove(ob, do_unlink=True)
    if act is not None and act.users == 0:
        bpy.data.actions.remove(act)
    if data is not None and data.users == 0:
        if isinstance(data, bpy.types.Mesh):
            bpy.data.meshes.remove(data)
        elif isinstance(data, bpy.types.Curve):
            bpy.data.curves.remove(data)
        elif isinstance(data, bpy.types.Light):
            bpy.data.lights.remove(data)
        elif isinstance(data, bpy.types.Camera):
            bpy.data.cameras.remove(data)


def purge_coll(name):
    c = bpy.data.collections.get(name)
    if not c:
        return
    subs = list(c.children_recursive)
    for ch in subs:
        for ob in list(ch.objects):
            _remove_obj(ob)
    for ob in list(c.objects):
        _remove_obj(ob)
    for ch in subs:
        bpy.data.collections.remove(ch)
    bpy.data.collections.remove(c)


def new_obj(name, data, coll, parent=None, loc=(0.0, 0.0, 0.0)):
    ob = bpy.data.objects.new(name, data)
    coll.objects.link(ob)
    ob.location = loc
    if parent is not None:
        ob.parent = parent
    return ob


# ================================================================ imperfections
def _link(nt, src, dst):
    """Feed a socket from another socket, or set it to a constant."""
    if isinstance(src, (int, float, tuple)):
        dst.default_value = src
    else:
        nt.links.new(src, dst)


def _math(nt, op, a, b=0.0, c=None, clamp=False):
    n = nt.nodes.new('ShaderNodeMath')
    n.operation = op
    n.use_clamp = clamp
    _link(nt, a, n.inputs[0])
    _link(nt, b, n.inputs[1])
    if c is not None:
        _link(nt, c, n.inputs[2])
    return n.outputs[0]


def _mix_col(nt, fac, a, b):
    n = nt.nodes.new('ShaderNodeMix')
    n.data_type = 'RGBA'
    n.blend_type = 'MIX'
    n.clamp_factor = True
    cols = [s for s in n.inputs if s.type == 'RGBA']
    _link(nt, fac, n.inputs[0])
    _link(nt, a, cols[0])
    _link(nt, b, cols[1])
    return [s for s in n.outputs if s.type == 'RGBA'][0]


_IMP = {}


def imperfections_group():
    """Shared procedural wear masks (all 0..1), in object space with a per-object offset:
    Scratches - thin, sparse hairline scratches in four directions
    Smudge    - blotchy fingerprint / handling haze
    Grain     - fine surface grain (cast metal, polishing marks)
    Peel      - orange-peel ripple of the clear coat
    Specks    - rare dust specks and pinholes
    Cavity    - occlusion: dirt / tarnish collects in the recesses
    Tint      - slow variation in pigment density"""
    if 'g' in _IMP:
        return _IMP['g']
    ng = bpy.data.node_groups.get("KB_Imperfections") or \
        bpy.data.node_groups.new("KB_Imperfections", 'ShaderNodeTree')
    ng.nodes.clear()
    ng.interface.clear()
    names = ("Scratches", "Smudge", "Grain", "Peel", "Specks", "Cavity", "Tint")
    for nm in names:
        ng.interface.new_socket(name=nm, in_out='OUTPUT', socket_type='NodeSocketFloat')
    N = ng.nodes
    go = N.new('NodeGroupOutput')
    go.location = (1800, 0)
    tc = N.new('ShaderNodeTexCoord')
    oi = N.new('ShaderNodeObjectInfo')
    off = N.new('ShaderNodeVectorMath')
    off.operation = 'SCALE'
    off.inputs[0].default_value = (37.1, 91.7, 13.3)
    ng.links.new(oi.outputs['Random'], off.inputs['Scale'])
    pv = N.new('ShaderNodeVectorMath')
    pv.operation = 'ADD'
    ng.links.new(tc.outputs['Object'], pv.inputs[0])
    ng.links.new(off.outputs[0], pv.inputs[1])
    P = pv.outputs[0]

    def noise(vec, scale, detail=2.0, rough=0.5, w=None):
        n = N.new('ShaderNodeTexNoise')
        if w is not None:
            n.noise_dimensions = '4D'
            n.inputs['W'].default_value = w
        _link(ng, vec, n.inputs['Vector'])
        n.inputs['Scale'].default_value = scale
        n.inputs['Detail'].default_value = detail
        n.inputs['Roughness'].default_value = rough
        return n.outputs['Fac']

    def mrange(v, a, b):
        n = N.new('ShaderNodeMapRange')
        n.clamp = True
        _link(ng, v, n.inputs['Value'])
        n.inputs['From Min'].default_value = a
        n.inputs['From Max'].default_value = b
        n.inputs['To Min'].default_value = 0.0
        n.inputs['To Max'].default_value = 1.0
        return n.outputs['Result']

    # hairline scratches: iso-lines of strongly stretched noise, kept only in sparse patches
    scr = None
    for ang, stretch, w in ((0.21, 26.0, 3.1), (1.24, 21.0, 7.7), (2.31, 32.0, 1.9), (2.87, 18.0, 5.3)):
        vr = N.new('ShaderNodeVectorRotate')
        vr.rotation_type = 'Z_AXIS'
        vr.inputs['Angle'].default_value = ang
        ng.links.new(P, vr.inputs['Vector'])
        st = N.new('ShaderNodeVectorMath')
        st.operation = 'MULTIPLY'
        ng.links.new(vr.outputs['Vector'], st.inputs[0])
        st.inputs[1].default_value = (1.2, stretch, 1.2)
        n = noise(st.outputs[0], 1.0, detail=0.0, w=w)
        line = mrange(_math(ng, 'ABSOLUTE', _math(ng, 'SUBTRACT', n, 0.5)), 0.035, 0.0)
        patch = mrange(noise(P, 2.2, detail=1.0, w=w + 10.0), 0.58, 0.70)
        s = _math(ng, 'MULTIPLY', line, patch)
        scr = s if scr is None else _math(ng, 'MAXIMUM', scr, s)
    smudge = _math(ng, 'MULTIPLY', mrange(noise(P, 1.6, detail=3.0, w=21.0), 0.50, 0.72),
                   mrange(noise(P, 7.0, detail=2.0, w=4.0), 0.40, 0.70))
    grain = noise(P, 220.0, detail=2.0, rough=0.6)
    peel = noise(P, 30.0, detail=3.0, rough=0.55)
    vo = N.new('ShaderNodeTexVoronoi')
    vo.feature = 'F1'
    ng.links.new(P, vo.inputs['Vector'])
    vo.inputs['Scale'].default_value = 26.0
    wn = N.new('ShaderNodeTexWhiteNoise')
    ng.links.new(vo.outputs['Position'], wn.inputs['Vector'])
    specks = _math(ng, 'MULTIPLY', mrange(vo.outputs['Distance'], 0.13, 0.06),
                   mrange(wn.outputs['Value'], 0.955, 0.96))
    ao = N.new('ShaderNodeAmbientOcclusion')
    ao.samples = 16
    ao.inputs['Distance'].default_value = 0.06
    cavity = mrange(ao.outputs['AO'], 1.0, 0.35)
    tint = mrange(noise(P, 0.9, detail=2.0, w=13.0), 0.3, 0.7)
    for nm, sock in zip(names, (scr, smudge, grain, peel, specks, cavity, tint)):
        ng.links.new(sock, go.inputs[nm])
    _IMP['g'] = ng
    return ng


def _add_wear(nt, b, kind, col, rough, coat_rough, tarnish):
    g = nt.nodes.new('ShaderNodeGroup')
    g.node_tree = imperfections_group()
    g.location = (-1000, 0)
    O = g.outputs
    if kind == 'metal':
        r = _math(nt, 'MULTIPLY_ADD', O['Smudge'], 0.10, rough - 0.03)
        r = _math(nt, 'MULTIPLY_ADD', O['Scratches'], 0.22, r)
        r = _math(nt, 'MULTIPLY_ADD', O['Grain'], 0.07, r, clamp=True)
        nt.links.new(r, b.inputs['Roughness'])
        c = _mix_col(nt, _math(nt, 'MULTIPLY', O['Cavity'], 0.75), col, tarnish or col)
        nt.links.new(c, b.inputs['Base Color'])
        h = _math(nt, 'MULTIPLY_ADD', O['Scratches'], -1.0, _math(nt, 'MULTIPLY', O['Grain'], 0.35))
        bump = nt.nodes.new('ShaderNodeBump')
        bump.inputs['Strength'].default_value = 0.12
        bump.inputs['Distance'].default_value = 0.002
        nt.links.new(h, bump.inputs['Height'])
        nt.links.new(bump.outputs['Normal'], b.inputs['Normal'])
    else:   # enamel under a clear coat
        cr = _math(nt, 'MULTIPLY_ADD', O['Smudge'], 0.13, coat_rough)
        cr = _math(nt, 'MULTIPLY_ADD', O['Scratches'], 0.30, cr)
        cr = _math(nt, 'MULTIPLY_ADD', O['Specks'], 0.45, cr, clamp=True)
        nt.links.new(cr, b.inputs['Coat Roughness'])
        nt.links.new(_math(nt, 'MULTIPLY_ADD', O['Smudge'], 0.06, rough, clamp=True), b.inputs['Roughness'])
        dark = tuple(v * 0.88 for v in col[:3]) + (1.0,)
        light = tuple(min(1.0, v * 1.10) for v in col[:3]) + (1.0,)
        c = _mix_col(nt, O['Tint'], dark, light)
        c = _mix_col(nt, _math(nt, 'MULTIPLY', O['Specks'], 0.6), c, (0.6, 0.6, 0.58, 1.0))
        nt.links.new(c, b.inputs['Base Color'])
        h = _math(nt, 'MULTIPLY_ADD', O['Scratches'], -0.5, O['Peel'])
        bump = nt.nodes.new('ShaderNodeBump')
        bump.inputs['Strength'].default_value = 0.14
        bump.inputs['Distance'].default_value = 0.01
        nt.links.new(h, bump.inputs['Height'])
        nt.links.new(bump.outputs['Normal'], b.inputs['Coat Normal'])


# ================================================================ materials
def principled(name, color, metallic=0.0, rough=0.2, coat=0.0, coat_rough=0.03,
               sss=0.0, sss_radius=(1.0, 0.4, 0.2), sss_scale=0.05, ior=1.5,
               wear=None, tarnish=None):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    if m.node_tree is None:
        try:
            m.use_nodes = True
        except Exception:
            pass
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    out.location = (300, 0)
    b = nt.nodes.new('ShaderNodeBsdfPrincipled')
    b.location = (0, 0)
    nt.links.new(b.outputs['BSDF'], out.inputs['Surface'])
    col = hexcol(color) if isinstance(color, str) else color

    def s(k, v):
        if k in b.inputs:
            b.inputs[k].default_value = v
    s('Base Color', col)
    s('Metallic', metallic)
    s('Roughness', rough)
    s('IOR', ior)
    s('Coat Weight', coat)
    s('Coat Roughness', coat_rough)
    s('Subsurface Weight', sss)
    s('Subsurface Radius', sss_radius)
    s('Subsurface Scale', sss_scale)
    if wear and not CLEAN:
        _add_wear(nt, b, wear, col, rough, coat_rough,
                  hexcol(tarnish) if isinstance(tarnish, str) else tarnish)
    m.diffuse_color = col
    m.roughness = rough
    m.metallic = metallic
    return m


def enamel(name, color, rough=0.14, coat=1.0, sss=0.0):
    if CLEAN:                       # freshly polished: every cell under a full, glassy clear coat
        rough, coat = min(rough, 0.16), 1.0
    return principled(name, color, rough=rough, coat=coat, coat_rough=0.02, sss=sss,
                      sss_radius=(1.0, 0.5, 0.35), sss_scale=0.08, wear='enamel')


def base_materials():
    return {
        'silver': principled("KB_Silver", "#c9cdd4", metallic=1.0, rough=0.09 if CLEAN else 0.2,
                             wear='metal', tarnish="#6e675c"),
        'gold': principled("KB_Gold", "#ffc24a", metallic=1.0, rough=0.1 if CLEAN else 0.16,
                           wear='metal', tarnish="#8a5a1c"),
    }


# ================================================================ geometry builders
def _orient_up(face, co):
    a = 0.0
    n = len(face)
    for i in range(n):
        x1, y1 = co[face[i]][0], co[face[i]][1]
        x2, y2 = co[face[(i + 1) % n]][0], co[face[(i + 1) % n]][1]
        a += x1 * y2 - x2 * y1
    return face if a >= 0 else face[::-1]


def soft_dist(pts, loops):
    """Smooth distance to a set of closed outlines: (2/pi * sum over segments of the integral of
    1/r^4)^(-1/3). It equals the true distance along straight edges, but unlike the true distance
    it has no ridge along the shape's medial axis (the crease that shows down the middle of a drop
    or in the tip of a flame) - corners and narrow spots come out softly rounded."""
    import numpy as np
    A, Bv = [], []
    for L in loops:
        L = np.asarray(clean(L), float)
        A.append(L)
        Bv.append(np.roll(L, -1, axis=0))
    A, Bv = np.concatenate(A), np.concatenate(Bv)
    AB = Bv - A
    Ls = np.hypot(AB[:, 0], AB[:, 1])
    ok = Ls > 1e-12
    A, AB, Ls = A[ok], AB[ok], Ls[ok]
    U = AB / Ls[:, None]
    P = np.asarray(pts, float)
    out = np.empty(len(P))
    for c0 in range(0, len(P), 256):
        R = P[c0:c0 + 256, None, :] - A[None, :, :]
        s = R[..., 0] * U[None, :, 0] + R[..., 1] * U[None, :, 1]
        h = np.maximum(np.abs(R[..., 0] * U[None, :, 1] - R[..., 1] * U[None, :, 0]), 1e-9)
        D = np.broadcast_to(Ls[None, :], h.shape)
        x1, x2 = -s, Ls[None, :] - s
        Q = h * h + x1 * x2
        h2 = h * h
        y = h * D / np.where(np.abs(Q) > 1e-300, Q, 1e-300)
        small = (Q > 0) & (np.abs(y) < 0.1)
        # stable form when the segment is seen nearly end-on (the 1/h^2 terms cancel analytically)
        r = D / np.where(small, Q, 1.0)
        I_small = D * (2 * Q + D * D) / (2 * Q * (Q * Q + h2 * D * D) + 1e-300) \
            + 0.5 * (-(r ** 3) / 3 + h2 * r ** 5 / 5 - h2 * h2 * r ** 7 / 7)
        I_full = D * (2 * h2 - Q) / (2 * h2 * (Q * Q + h2 * D * D)) + np.arctan2(h * D, Q) / (2 * h2 * h)
        I = np.where(small, I_small, I_full).sum(axis=1)
        out[c0:c0 + 256] = (2.0 * I / pi) ** (-1.0 / 3.0)
    return out


def enamel_profile(t):
    """Rounded enamel edge that blends into the level top with continuous curvature."""
    return 1.0 - (1.0 - t) ** 4


def cell(name, poly, coll, parent, mat, height=0.045, edge=0.05, base=CELL_BASE, holes=(),
         res=None, zfunc=None, dist_loops=None, lines=()):
    """Enamel cell: polygon (with optional holes) triangulated and inflated.
    z = base + height * quarter-circle(distance to outline / edge) [+ zfunc]."""
    res = res or RES          # looked up at call time, so a caller can coarsen RES
    poly = ccw(poly)
    holes = [ccw(h) for h in holes]
    loops = [poly] + holes
    verts, edges = [], []

    def add(pts, closed=True):
        s = len(verts)
        verts.extend(Vector(p) for p in pts)
        n = len(pts)
        for i in range(n if closed else n - 1):
            edges.append((s + i, s + (i + 1) % n))
    bstep = min(res, 0.014)                  # the outline itself is sampled finer than the fill
    for L in loops:
        add(resample(L, bstep))
    for ln in lines:
        add(resample(ln, res, closed=False), closed=False)

    def in_region(x, y):
        return inside(poly, (x, y)) and not any(inside(h, (x, y)) for h in holes)
    # exact-enough distance to the outline (a coarse sampling leaves the rounded edge lumpy)
    kd_d = kd_from(dist_loops or loops, 0.0015)
    # the rounded edge: rings of points at even steps of the quarter-circle profile's angle,
    # so the steep part right at the metal wall gets as many vertices as the gentle top
    ring_d = [edge * (1.0 - cos(0.5 * pi * k / RINGS)) for k in range(1, RINGS + 1)]
    # mirror-symmetric cells get a mirror-symmetric layout: build the right half, mirror it
    sym = (is_mirror(poly) and all(is_mirror(h) for h in holes)
           and all(abs(x) < 1e-9 for ln in lines for x, _y in ln))
    placed = list(verts)
    for k, dk in enumerate(ring_d):
        gap = dk - (ring_d[k - 1] if k else 0.0)
        if gap > res * 1.5:                  # past here the hex fill is fine enough
            break
        kd_p = KDTree(len(placed))
        for i, p in enumerate(placed):
            kd_p.insert((p[0], p[1], 0.0), i)
        kd_p.balance()
        new = []
        for li, L in enumerate(loops):
            pts = resample(L, bstep)
            n = len(pts)
            for i in range(n):
                if sym and pts[i][0] < -1e-9:
                    continue
                (ax, ay), (bx, by) = pts[i - 1], pts[(i + 1) % n]
                tx, ty = bx - ax, by - ay
                tl = hypot(tx, ty) or 1.0
                nx, ny = (-ty / tl, tx / tl) if li == 0 else (ty / tl, -tx / tl)   # into the enamel
                q = (pts[i][0] + nx * dk, pts[i][1] + ny * dk)
                if sym and q[0] < -1e-9:
                    continue                 # crossed the axis: its mirror twin comes from the other side
                if not in_region(*q):
                    continue
                if abs(kd_d.find((q[0], q[1], 0.0))[2] - dk) > 0.3 * gap + 0.002:
                    continue                 # a corner or a narrow spot: the ring doesn't fit here
                if kd_p.find((q[0], q[1], 0.0))[2] < 0.45 * min(bstep, gap):
                    continue
                if any(hypot(q[0] - o[0], q[1] - o[1]) < 0.6 * bstep for o in new[-3:]):
                    continue
                new.append(q)
        if sym:
            new += [(-x, y) for x, y in new if x > 1e-6]
        verts.extend(Vector(q) for q in new)
        placed.extend(Vector(q) for q in new)
    kd_space = kd_from(loops, res / 4, lines)
    kd_p = KDTree(len(placed))
    for i, p in enumerate(placed):
        kd_p.insert((p[0], p[1], 0.0), i)
    kd_p.balance()
    xs = [p[0] for p in poly]
    ys = [p[1] for p in poly]
    y, row = min(ys) + res * 0.5, 0
    while y < max(ys):
        x = math.floor(min(xs) / res) * res + (res * 0.5 if row % 2 else 0.0)   # lattice symmetric about x = 0
        while x < max(xs):
            if in_region(x, y) and kd_space.find((x, y, 0.0))[2] > res * 0.55:
                if kd_p.find((x, y, 0.0))[2] > res * 0.5:
                    verts.append(Vector((x, y)))
            x += res
        y += res * 0.866
        row += 1

    vco, _eo, fo, _ov, _oe, _of = delaunay_2d_cdt(verts, edges, [], 0, 1e-7)
    faces = []
    for f in fo:
        cx = sum(vco[i].x for i in f) / len(f)
        cy = sum(vco[i].y for i in f) / len(f)
        a, b, c = vco[f[0]], vco[f[1]], vco[f[-1]]
        if abs((b.x - a.x) * (c.y - a.y) - (b.y - a.y) * (c.x - a.x)) < 2e-9:
            continue                         # sliver of three nearly collinear points: no area, no normal
        if inside(poly, (cx, cy)) and not any(inside(h, (cx, cy)) for h in holes):
            faces.append(list(f))
    used = sorted({i for f in faces for i in f})
    remap = {o: k for k, o in enumerate(used)}
    seed = (sum(ord(ch) * (i + 1) for i, ch in enumerate(name)) % 997) * 0.731
    co = []
    xy = [(vco[i].x, vco[i].y) for i in used]
    ds = soft_dist(xy, dist_loops or loops)
    for k, i in enumerate(used):
        x, y = xy[k]
        d = 0.0 if kd_d.find((x, y, 0.0))[2] < 1e-7 else float(ds[k])
        t = min(d / edge, 1.0)
        z = base + height * enamel_profile(t)
        if zfunc:
            z += zfunc(x, y, d, t)
        if WOBBLE:   # hand-filled enamel never sets perfectly level
            z += WOBBLE * t * mnoise.noise(Vector((x * 2.3 + seed, y * 2.3 - seed, seed * 0.37)))
        co.append((x, y, z))
    faces = [_orient_up([remap[i] for i in f], co) for f in faces]
    def _fat(f):                             # not a sliver of (nearly) collinear points
        a, b, c = Vector(co[f[0]]), Vector(co[f[1]]), Vector(co[f[-1]])
        return (b - a).cross(c - a).length > 1e-4 * (b - a).length * (c - a).length
    faces = [f for f in faces if _fat(f)]
    keep = sorted({i for f in faces for i in f})
    rk = {o: k for k, o in enumerate(keep)}
    co = [co[i] for i in keep]
    faces = [[rk[i] for i in f] for f in faces]
    me = bpy.data.meshes.new(name)
    me.from_pydata(co, [], faces)
    me.validate()
    me.shade_smooth()
    on = [False] * len(me.vertices)
    if lines:                                # a fold line is a crisp crease, not a smeared one
        on = [any(_on_line((v.co.x, v.co.y), ln) for ln in lines) for v in me.vertices]
        for e in me.edges:
            if on[e.vertices[0]] and on[e.vertices[1]]:
                e.use_edge_sharp = True
    exact_normals(me, kd_d, dist_loops or loops, height, edge, zfunc, on)
    me.materials.append(mat)
    return new_obj(name, me, coll, parent)


def exact_normals(me, kd_d, dloops, height, edge, zfunc, on, h=1e-4):
    """Shade the enamel with the true slope of its height field instead of the average of the
    triangles around each vertex. Averaged normals follow the tessellation, so reflections ripple
    and zigzag over an irregular mesh; the exact gradient gives one clean, continuous highlight.
    The metal wall (where the distance is zero) keeps the mesh normal. Points on a fold line take
    the slope of the side their face lies on, so the crease stays crisp."""
    import numpy as np
    vs = me.vertices
    n = len(vs)
    xy = np.array([(v.co.x, v.co.y) for v in vs])
    wall = soft_dist(xy, dloops) < 3 * h

    def zf(P):
        d = soft_dist(P, dloops)
        t = np.minimum(d / edge, 1.0)
        z = height * enamel_profile(t)
        if zfunc:
            z = z + np.array([zfunc(px, py, dd, tt) for (px, py), dd, tt in zip(P, d, t)])
        return z
    ex, ey = np.array([h, 0.0]), np.array([0.0, h])
    gx = (zf(xy + ex) - zf(xy - ex)) / (2 * h)
    gy = (zf(xy + ey) - zf(xy - ey)) / (2 * h)
    # one-sided x slopes for fold-line points, one per side
    side = {}
    idx = [i for i in range(n) if on[i] and not wall[i]]
    if idx:
        P = xy[idx]
        z0 = zf(P)
        for s in (1.0, -1.0):
            z1, z2 = zf(P + s * ex), zf(P + 2 * s * ex)
            side[s] = dict(zip(idx, (-3 * z0 + 4 * z1 - z2) / (2 * s * h)))
    me.update()
    cn = [c.vector.copy() for c in me.corner_normals]
    out = []
    for poly in me.polygons:
        cx = sum(vs[i].co.x for i in poly.vertices) / len(poly.vertices)
        for li in poly.loop_indices:
            i = me.loops[li].vertex_index
            if wall[i]:
                out.append(tuple(cn[li]))
                continue
            dx = side[1.0 if cx > vs[i].co.x else -1.0][i] if (on[i] and side) else gx[i]
            nv = Vector((-dx, -gy[i], 1.0)).normalized()
            out.append(tuple(nv))
    me.normals_split_custom_set(out)


def round_normals(me, ext, bev, solid):
    """Normals of a bevelled curve shell, set from its round profile: the flat faces are dead
    flat right up to their edge, the walls dead vertical, and the quarter-round bevel turns
    smoothly between them (tangent at both ends, as the real rounded edge is). Averaging the
    triangles instead tilts the flat top near every corner, which shows as streaks and
    hard-looking edges."""
    from math import sqrt
    me.update()
    cn = [c.vector.copy() for c in me.corner_normals]
    out = []
    for poly in me.polygons:
        flat = abs(poly.normal.z) > 0.9999
        for li in poly.loop_indices:
            if flat:
                out.append((0.0, 0.0, 1.0 if poly.normal.z > 0 else -1.0))
                continue
            z = me.vertices[me.loops[li].vertex_index].co.z
            s = 0.0
            if bev <= 0:                          # no bevel: straight walls
                pass
            elif z > ext:
                s = min(1.0, (z - ext) / bev)
            elif z < -ext and not solid:
                s = max(-1.0, (z + ext) / bev)
            nx, ny = cn[li].x, cn[li].y
            hl = hypot(nx, ny)
            if abs(s) > 1.0 - 1e-6 or hl < 1e-6:
                out.append((0.0, 0.0, 1.0 if s >= 0 else -1.0) if abs(s) > 0.5 else tuple(cn[li]))
                continue
            c = sqrt(max(0.0, 1.0 - s * s))
            out.append((c * nx / hl, c * ny / hl, s))
    me.normals_split_custom_set(out)


def _on_line(p, ln, tol=1e-6):
    for (ax, ay), (bx, by) in zip(ln[:-1], ln[1:]):
        dx, dy = bx - ax, by - ay
        L2 = dx * dx + dy * dy
        t = max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / L2)) if L2 else 0.0
        if hypot(p[0] - ax - t * dx, p[1] - ay - t * dy) < tol:
            return True
    return False


def curve_to_mesh_obj(name, cu, coll, parent, loc, mats, smooth_angle=40.0, post=None):
    tmp = bpy.data.objects.new(name + "__tmp", cu)
    coll.objects.link(tmp)
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg))
    bpy.data.objects.remove(tmp, do_unlink=True)
    bpy.data.curves.remove(cu)
    me.name = name
    weld(me)
    if post:
        post(me)
    me.shade_smooth()
    me.set_sharp_from_angle(angle=radians(smooth_angle))
    for m in mats:
        me.materials.append(m)
    ob = new_obj(name, me, coll, parent, loc)
    weighted_normals(ob)
    return ob


def weld(me, dist=1e-5):
    """Curves come out as loose pieces (caps, bevels, walls); weld them into one closed shell."""
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=dist)
    bmesh.ops.dissolve_degenerate(bm, dist=dist * 0.1, edges=bm.edges)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    # flat caps: swap diagonals until no sliver triangles are left
    bm.normal_update()
    caps = {f for f in bm.faces if abs(f.normal.z) > 0.9999}
    inner = [e for e in bm.edges if len(e.link_faces) == 2 and all(f in caps for f in e.link_faces)]
    if inner:
        bmesh.ops.beautify_fill(bm, faces=list(caps), edges=inner)
    bm.to_mesh(me)
    bm.free()


def weighted_normals(ob):
    """Bake face-area weighted normals into the mesh: the big flat tops and walls stay dead flat
    (no shading streaks across their long triangles) and only the rounded bevels blend."""
    mod = ob.modifiers.new("WeightedNormal", 'WEIGHTED_NORMAL')
    mod.mode = 'FACE_AREA'
    mod.weight = 50
    mod.keep_sharp = True
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    old = ob.data
    ob.modifiers.remove(mod)
    ob.data = me
    bpy.data.meshes.remove(old)
    me.name = ob.name


def flat_bottom(me, ext, bev):
    """Square off the underside of a bevelled frame: the bottom rounding and cap are replaced by
    the wall running straight down to the badge's mid-plane, closed by a flat cap. The rear copy
    does the same, so the two halves meet in one seamless wall instead of a rounded groove.
    The new cap reuses the top cap's triangulation (Blender's curve fill got that one right),
    each corner carried straight down its profile to the bottom."""
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(me)
    zt, zw, zb = ext + bev, -ext, -(ext + bev)
    top = [list(f.verts) for f in bm.faces if all(abs(v.co.z - zt) < 1e-6 for v in f.verts)]
    kill = [f for f in bm.faces if all(v.co.z < zw + 1e-6 for v in f.verts)]
    bmesh.ops.delete(bm, geom=kill, context='FACES')
    bnd = [e for e in bm.edges if e.is_boundary]
    ret = bmesh.ops.extrude_edge_only(bm, edges=bnd)
    for g in ret['geom']:
        if isinstance(g, bmesh.types.BMVert):
            g.co.z = zb

    def down(v):                             # follow the profile from the top cap to the bottom
        cur = v
        for _ in range(64):
            if abs(cur.co.z - zb) < 1e-9:
                return cur
            nxt = None
            for e in cur.link_edges:
                o = e.other_vert(cur)
                if o.co.z < cur.co.z - 1e-7 and (nxt is None or o.co.z < nxt.co.z):
                    nxt = o
            if nxt is None:
                return None
            cur = nxt
        return None
    low = {}
    made = missed = 0
    for tri in top:
        vs = []
        for v in tri:
            if v not in low:
                low[v] = down(v)
            vs.append(low[v])
        if None in vs or len(set(vs)) < len(vs):
            missed += 1
            continue
        try:
            bm.faces.new(list(reversed(vs)))
            made += 1
        except ValueError:
            missed += 1
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    me["flat_bottom"] = (made, missed)


def metal(name, loops, coll, parent, mat, ext=EXT, bev=BEV, z=None, solid=True):
    """Filled 2D curve (even-odd: nested loops become holes), extruded + bevelled.
    solid: square underside, for parts that are mirrored onto the back of the badge."""
    cu = bpy.data.curves.new(name, 'CURVE')
    cu.dimensions = '2D'
    cu.fill_mode = 'BOTH'
    cu.extrude = ext
    cu.bevel_depth = bev
    cu.bevel_resolution = 4
    for L in loops:
        L = clean(L)
        def _bend(i):                        # sine of the turn at point i
            (ax, ay), (bx, by), (cx, cy) = L[i - 1], L[i], L[(i + 1) % len(L)]
            u, w = (bx - ax, by - ay), (cx - bx, cy - by)
            return abs(u[0] * w[1] - u[1] * w[0]) / (hypot(*u) * hypot(*w) + 1e-300)
        L = [p for i, p in enumerate(L) if _bend(i) > 1e-6]
        sp = cu.splines.new('POLY')
        sp.points.add(len(L) - 1)
        for i, (x, y) in enumerate(L):
            sp.points[i].co = (x, y, 0.0, 1.0)
        sp.use_cyclic_u = True
    zz = (ext + bev) if z is None else z
    post = (lambda me: flat_bottom(me, ext, bev)) if solid else None
    ob = curve_to_mesh_obj(name, cu, coll, parent, (0.0, 0.0, zz), [mat], post=post)
    round_normals(ob.data, ext, bev, solid)
    return ob


def backplate(name, outline, coll, parent, mat):
    return metal(name, [outline], coll, parent, mat, ext=0.012, bev=0.01, z=0.026, solid=False)


def tube(name, pts3d, coll, parent, mat, radius=0.016):
    cu = bpy.data.curves.new(name, 'CURVE')
    cu.dimensions = '3D'
    cu.bevel_depth = radius
    cu.bevel_resolution = 4
    cu.use_fill_caps = True
    sp = cu.splines.new('POLY')
    sp.points.add(len(pts3d) - 1)
    for i, p in enumerate(pts3d):
        sp.points[i].co = (p[0], p[1], p[2], 1.0)
    return curve_to_mesh_obj(name, cu, coll, parent, (0.0, 0.0, 0.0), [mat], smooth_angle=80)


def lathe(name, profile, coll, parent, mat, segs=160, closed=False, smooth_angle=50.0):
    verts, faces, rings = [], [], []
    for r, z in profile:
        if r < 1e-6:
            rings.append([len(verts)])
            verts.append((0.0, 0.0, z))
        else:
            idx = []
            for j in range(segs):
                a = 2 * pi * j / segs
                idx.append(len(verts))
                verts.append((r * cos(a), r * sin(a), z))
            rings.append(idx)
    pairs = list(zip(rings[:-1], rings[1:]))
    if closed:
        pairs.append((rings[-1], rings[0]))
    for A, B in pairs:
        if len(A) == 1 and len(B) == 1:
            continue
        for j in range(segs):
            j1 = (j + 1) % segs
            if len(A) == 1:
                faces.append([A[0], B[j1], B[j]])
            elif len(B) == 1:
                faces.append([A[j], A[j1], B[0]])
            else:
                faces.append([A[j], A[j1], B[j1], B[j]])
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.validate()
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    me.shade_smooth()
    me.set_sharp_from_angle(angle=radians(smooth_angle))
    me.materials.append(mat)
    return new_obj(name, me, coll, parent)


def gem(name, outer, table, z_out, z_top, mats, coll, parent, z_bottom=0.03):
    """Octagonal gem crown: table + sloped facets + short side wall. mats[0]=table, mats[1+k]=facet k."""
    n = len(outer)
    co = ([(x, y, z_bottom) for x, y in outer] + [(x, y, z_out) for x, y in outer]
          + [(x, y, z_top) for x, y in table])
    faces, fmat = [], []
    faces.append(_orient_up([2 * n + i for i in range(n)], co))
    fmat.append(0)
    for k in range(n):
        k1 = (k + 1) % n
        faces.append(_orient_up([n + k, n + k1, 2 * n + k1, 2 * n + k], co))
        fmat.append(1 + k)
        wall = [k, k1, n + k1, n + k]
        # outward wall normal
        mx = (co[k][0] + co[k1][0]) / 2
        my = (co[k][1] + co[k1][1]) / 2
        e = (co[k1][0] - co[k][0], co[k1][1] - co[k][1])
        if e[1] * mx - e[0] * my < 0:  # (e x up) . mid  -> sign
            wall = wall[::-1]
        faces.append(wall)
        fmat.append(1 + k)
    me = bpy.data.meshes.new(name)
    me.from_pydata(co, [], faces)
    me.validate()
    for m in mats:
        me.materials.append(m)
    me.polygons.foreach_set('material_index', fmat)
    me.shade_smooth()
    ob = new_obj(name, me, coll, parent)
    mod = ob.modifiers.new("Bevel", 'BEVEL')
    mod.width = 0.007
    mod.segments = 3
    mod.limit_method = 'ANGLE'
    mod.angle_limit = radians(15)
    mod.harden_normals = True          # crisp flat facets, softly rounded edges between them
    return ob


# ================================================================ badges
FACET_NAMES = ['NE', 'N', 'NW', 'W', 'SW', 'S', 'SE', 'E']   # mid-angle 45 + 45k


def b_boulder(coll, emp, M):
    a0 = radians(22.5)
    outer = reg(8, 1.0, a0)
    inner = reg(8, 0.46, a0)
    cols = {'NE': '#1e3c31', 'N': '#2f4e42', 'NW': '#b9bcb4', 'W': '#a2a69f',
            'SW': '#30544a', 'S': '#1f4337', 'SE': '#163a2f', 'E': '#10302a'}
    cells = []
    c = offset(inner, -G / 2)
    cells.append(c)
    cell("Boulder_Center", c, coll, emp, enamel("KB_Boulder_Center", "#4e7078", rough=0.3, coat=0.6))
    for k, nm in enumerate(FACET_NAMES):
        k1 = (k + 1) % 8
        c = offset([outer[k], outer[k1], inner[k1], inner[k]], -G / 2)
        cells.append(c)
        cell(f"Boulder_Facet_{nm}", c, coll, emp, enamel(f"KB_Boulder_{nm}", cols[nm], rough=0.3, coat=0.6))
    metal("Boulder_Frame", [offset(outer, RIM)] + cells, coll, emp, M['silver'])
    backplate("Boulder_Back", offset(outer, RIM - 0.012), coll, emp, M['silver'])
    return offset(outer, POCKET)


def b_cascade(coll, emp, M):
    drop = mirror_resample(teardrop(0.95, w_scale=0.9, n=400), 0.014)
    c = offset(drop, 0.003)
    cell("Cascade_Drop", c, coll, emp,
         enamel("KB_Cascade_Blue", "#0b5be3", rough=0.07, sss=0.08),
         height=0.26, edge=0.6)
    metal("Cascade_Rim", [offset(drop, 0.057 - BEV), c], coll, emp, M['silver'])
    backplate("Cascade_Back", offset(drop, 0.035), coll, emp, M['silver'])
    return offset(drop, 0.045)


def b_thunder(coll, emp, M):
    R = 1.0
    rc = R * cos(pi / 4) / cos(pi / 8)
    ro, rt = 0.68, 0.40
    tips = [polar(R, k * pi / 4) for k in range(8)]
    conc = [polar(rc, pi / 8 + k * pi / 4) for k in range(8)]
    octv = [polar(ro, pi / 8 + k * pi / 4) for k in range(8)]
    star = []
    for k in range(8):
        star += [tips[k], conc[k]]
    tan = enamel("KB_Thunder_Tan", "#d6a556", rough=0.28, coat=0.6)
    cells = []
    for k in range(8):
        k1 = (k + 1) % 8
        c = offset([octv[k], conc[k], tips[k1], conc[k1], octv[k1]], -G / 2)
        cells.append(c)
        cell(f"Thunder_Point_{k}", c, coll, emp, tan)
    gem_outer = offset(octv, -G / 2)
    cells.append(gem_outer)
    gcols = {'T': '#c9684a', 'N': '#cf5a30', 'NE': '#8d2c1a', 'E': '#7e2816', 'SE': '#a23c26',
             'S': '#e47c6c', 'SW': '#943218', 'W': '#ea9450', 'NW': '#f6dcae'}
    mats = [enamel("KB_Thunder_Table", gcols['T'], rough=0.06)]
    mats += [enamel(f"KB_Thunder_{nm}", gcols[nm], rough=0.06) for nm in FACET_NAMES]
    gem("Thunder_Gem", gem_outer, reg(8, rt, pi / 8), 0.075, 0.155, mats, coll, emp)
    metal("Thunder_Frame", [offset(star, RIM)] + cells, coll, emp, M['silver'])
    backplate("Thunder_Back", offset(star, RIM - 0.012), coll, emp, M['silver'])
    return offset(star, POCKET)


def b_rainbow(coll, emp, M):
    Dp, rh = 0.715, 0.33
    spec = [('N', 90, '#a5101c'), ('NE', 45, '#cf9410'), ('E', 0, '#cbc32c'), ('SE', -45, '#2aa324'),
            ('S', -90, '#1c9e1e'), ('SW', -135, '#2189da'), ('W', 180, '#1424a4'), ('NW', 135, '#ab1aa4')]
    petals, cells = {}, []
    for nm, deg, col in spec:
        th = radians(deg)
        hexp = reg(6, rh, th + radians(30), polar(Dp, th))
        lo, hi = th - radians(22.5), th + radians(22.5)
        p = clip_halfplane(hexp, (0.0, 0.0), (cos(lo), sin(lo)))
        p = clip_halfplane(p, (cos(hi), sin(hi)), (0.0, 0.0))
        petals[nm] = (th, clean(p))
        c = offset(p, -G / 2)
        cells.append(c)
        cell(f"Rainbow_Petal_{nm}", c, coll, emp, enamel(f"KB_Rainbow_{nm}", col), height=0.05, edge=0.06)
    outline = []
    for nm, deg, col in sorted(spec, key=lambda s: s[1] % 360):
        th, p = petals[nm]
        pts = [q for q in p if hypot(q[0], q[1]) > 0.6]
        pts.sort(key=lambda q: ((atan2(q[1], q[0]) - th + pi) % (2 * pi)) - pi)
        outline += pts
    outline = clean(outline)
    center = reg(8, 0.43 / cos(pi / 8), pi / 8)
    cc = offset(center, -G / 2)
    cells.append(cc)
    cell("Rainbow_Center", cc, coll, emp, enamel("KB_Rainbow_CenterBlue", "#3d63c4"), height=0.035, edge=0.05)
    cell("Rainbow_Disc", squircle(0.305), coll, emp, enamel("KB_Rainbow_White", "#e9e8f3", rough=0.2),
         base=0.08, height=0.03, edge=0.04)
    sp_out = []
    for k in range(4):
        a0 = pi / 4 + k * pi / 2
        sp_out += qbez(polar(0.26, a0), polar(0.03, a0 + pi / 4), polar(0.26, a0 + pi / 2), 12)
    sp_in = scale2(sp_out, 0.5)
    metal("Rainbow_Star", [sp_out, sp_in], coll, emp, M['silver'], ext=0.012, bev=0.010, z=0.11, solid=False)
    cell("Rainbow_StarCore", sp_in, coll, emp, enamel("KB_Rainbow_StarCore", "#9b99b8", rough=0.25),
         base=0.10, height=0.012, edge=0.02, res=0.012)
    metal("Rainbow_Frame", [offset(outline, RIM)] + cells, coll, emp, M['silver'])
    backplate("Rainbow_Back", offset(outline, RIM - 0.012), coll, emp, M['silver'])
    return offset(outline, POCKET)


def heart_poly():
    cx, cy, r = 0.38, 0.33, 0.53
    tip = (0.0, -0.97)
    D = hypot(cx, cy - tip[1])
    base_ang = atan2(tip[1] - cy, -cx)
    t_r = base_ang + acos(r / D)                       # right tangent point angle
    yn = sqrt(r * r - cx * cx)
    n_r = atan2(yn, -cx)                               # notch angle on right circle
    pts = arc((cx, cy), r, t_r, n_r, 48)
    n_l = atan2(yn, cx)
    t_l = pi - t_r
    pts += arc((-cx, cy), r, n_l, t_l, 48)
    left_t = polar(r, t_l, (-cx, cy))
    right_t = polar(r, t_r, (cx, cy))
    pts += [left_t, tip, right_t]
    return mirror_resample(chaikin(mirror_resample(pts, 0.03), 2), 0.014)


def b_soul(coll, emp, M):
    heart = heart_poly()
    c = offset(heart, 0.003)
    # folded heart: two tilted halves meeting in a ridge down the middle
    axis = [p[1] for p in c if abs(p[0]) < 1e-12]          # the fold runs from the tip to the notch
    sm = lambda u: (lambda v: v * v * (3 - 2 * v))(min(1.0, max(0.0, u)))
    cell("Soul_Heart", c, coll, emp, enamel("KB_Soul_Pink", "#b00b4e", rough=0.07, sss=0.08),
         height=0.05, edge=0.16, res=0.012,     # the fold curves fast near the tip: finer mesh
         zfunc=lambda x, y, d, t: 0.32 * max(0.0, 1.0 - abs(x) / 0.95) * sm(d / 0.26),
         lines=[[(0.0, min(axis)), (0.0, max(axis))]])
    metal("Soul_Rim", [offset(heart, 0.057 - BEV), c], coll, emp, M['silver'])
    backplate("Soul_Back", offset(heart, 0.035), coll, emp, M['silver'])
    return offset(heart, 0.045)


def b_marsh(coll, emp, M):
    prof = [(0.0, 0.0), (1.0, 0.0)]
    for i in range(25):
        a = pi * i / 24
        prof.append((0.86 + 0.14 * cos(a), 0.06 + 0.11 * sin(a)))
    prof += [(0.70, 0.05), (0.64, 0.05)]
    for i in range(13):
        a = pi * i / 12
        prof.append((0.60 + 0.03 * cos(a), 0.05 + 0.03 * sin(a)))
    prof += [(0.545, 0.05)]
    a_, H = 0.52, 0.27
    R = (a_ * a_ + H * H) / (2 * H)
    zc = 0.05 + H - R
    a0 = atan2(0.05 - zc, a_)
    for i in range(33):
        a = a0 + (pi / 2 - a0) * i / 32
        prof.append((R * cos(a) if i < 32 else 0.0, zc + R * sin(a)))
    lathe("Marsh_Body", prof, coll, emp, M['gold'])
    ring = [(1.0 + 0.04 * cos(a), 0.055 + 0.04 * sin(a)) for a in (2 * pi * i / 24 for i in range(24))]
    lathe("Marsh_Rim", ring, coll, emp, M['silver'], closed=True, smooth_angle=80)
    # edge band: fills the groove between the front and back rims (the rear copy mirrors it)
    lathe("Marsh_Band", [(1.0395, 0.0), (1.0395, 0.055)], coll, emp, M['silver'], smooth_angle=80)
    return reg(96, 1.04, 0.0)


def flame_poly():
    tc, v1, ti, v2, to = (0.0, 1.04), (0.23, 0.43), (0.46, 0.84), (0.68, 0.31), (0.92, 0.57)
    w, b = (1.0, -0.08), (0.0, -1.02)
    right = (cbez(tc, (0.08, 0.84), (0.16, 0.62), v1, 16)
             + cbez(v1, (0.30, 0.55), (0.37, 0.78), ti, 14)
             + cbez(ti, (0.51, 0.70), (0.59, 0.50), v2, 16)
             + cbez(v2, (0.78, 0.40), (0.84, 0.54), to, 12)
             + cbez(to, (0.98, 0.40), (1.03, 0.15), w, 14)
             + cbez(w, (0.97, -0.60), (0.55, -1.02), b, 18))
    full = right + [b] + [(-x, y) for (x, y) in reversed(right[1:])]
    # soften the flame tips a little, keep spacing even
    return mirror_resample(chaikin(mirror_resample(full, 0.02), 2), 0.014)


def b_volcano(coll, emp, M):
    flame = flame_poly()
    drop = mirror_resample(teardrop(0.44, w_scale=1.18, cy=-0.32, n=300), 0.014)
    f_cell = offset(flame, -G / 2)
    hole = offset(drop, G / 2)
    d_cell = offset(drop, -G / 2)
    cell("Volcano_Flame", f_cell, coll, emp, enamel("KB_Volcano_Red", "#b4101c", rough=0.08, sss=0.05),
         holes=[hole], height=0.12, edge=0.22)
    cell("Volcano_Drop", d_cell, coll, emp, enamel("KB_Volcano_DarkRed", "#700a14", rough=0.08),
         height=0.065, edge=0.11)
    metal("Volcano_Frame", [offset(flame, RIM), f_cell, hole, d_cell], coll, emp, M['silver'])
    backplate("Volcano_Back", offset(flame, RIM - 0.012), coll, emp, M['silver'])
    return offset(flame, POCKET)


def b_earth(coll, emp, M):
    u = Vector((1, -1)).normalized()     # leaf axis: tip (upper-left) -> stem (lower-right)
    v = Vector((1, 1)).normalized()

    def W(pts):
        return [tuple(s * u + t * v) for s, t in pts]
    se, sr = 2.64, 0.09
    local = ([(0.0, 0.0), (0.62, 0.62), (1.62, 0.62), (2.02, 0.22), (2.10, sr), (se, sr)]
             + arc((se, 0.0), sr, pi / 2, -pi / 2, 10)[1:]
             + [(se, -sr), (2.10, -sr), (2.02, -0.22), (1.62, -0.62), (0.62, -0.62)])
    leaf = W(local)
    xs = [p[0] for p in leaf]
    ys = [p[1] for p in leaf]
    c0 = ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2)
    sh = lambda pts: [(x - c0[0], y - c0[1]) for x, y in pts]
    leaf = sh(leaf)
    leaf_cell = offset(leaf, -G / 2)
    cell("Earth_Leaf", leaf_cell, coll, emp, enamel("KB_Earth_Dark", "#2c9c48", rough=0.16),
         height=0.045, edge=0.06)
    disc = sh(W(reg(64, 0.80, 0.0, (2.02, 0.0))))
    light = clip_convex(leaf_cell, disc)
    cell("Earth_Light", light, coll, emp, enamel("KB_Earth_Light", "#4cbf66", rough=0.16),
         height=0.045, edge=0.06, base=CELL_BASE + 0.004, dist_loops=[leaf_cell])
    metal("Earth_Frame", [offset(leaf, RIM), leaf_cell], coll, emp, M['silver'])
    backplate("Earth_Back", offset(leaf, RIM - 0.012), coll, emp, M['silver'])
    # vein ticks: (start on edge, inward direction) in local leaf coords
    ticks = [((0.36, 0.36), (1, -1)), ((0.44, -0.44), (1, 1)), ((1.28, 0.62), (0.25, -1)),
             ((1.05, -0.62), (0.25, 1)), ((1.84, 0.40), (-1, -1))]
    z = FRAME_TOP - 0.024        # vein tops level with the frame, standing proud of the enamel
    for i, (p, dvec) in enumerate(ticks):
        d = Vector(dvec).normalized()
        a = Vector(p) - d * 0.04
        b = Vector(p) + d * 0.17
        (ax, ay), (bx, by) = sh(W([tuple(a), tuple(b)]))
        tube(f"Earth_Vein_{i}", [(ax, ay, z), (bx, by, z)], coll, emp, M['silver'], radius=0.024)
    return offset(leaf, POCKET)


LAYOUT = [
    ("Boulder", b_boulder, 0.92), ("Cascade", b_cascade, 1.0), ("Thunder", b_thunder, 1.02), ("Rainbow", b_rainbow, 1.0),
    ("Soul", b_soul, 1.0), ("Marsh", b_marsh, 0.97), ("Volcano", b_volcano, 0.98), ("Earth", b_earth, 0.96),
]


def badge_location(i):
    col, row = i % 4, i // 4
    return ((col - 1.5) * SPACING, (0.5 - row) * ROW_SPACING, 0.0)


BACK_TURN = Matrix.Rotation(pi, 4, 'Y')           # back = front turned 180 deg about the spin axis
BACK_MIRROR = Matrix.Scale(-1.0, 4, (0, 0, 1))     # back = front reflected through the badge plane
# Outlines that are not left/right symmetric can't be turned without the back sticking out
# past the front, so they are reflected instead (the back then shows the design mirrored).
BACK_MIRRORED = {"Earth"}


def add_back(coll, emp, mirror=False):
    """Double-sided badge: repeat every front part on the back.  By default the copy is turned
    180 deg about the badge's vertical (spin) axis, so half-way through the turntable the back
    reads exactly like the front.  Copies share mesh data; the back plate stays single
    (it is sealed inside)."""
    M = BACK_MIRROR if mirror else BACK_TURN
    for ob in [o for o in coll.objects if o.parent == emp and o.type == 'MESH']:
        if ob.name.endswith("_Back"):
            continue
        dup = ob.copy()                     # linked duplicate, keeps modifiers (gem bevel)
        dup.name = ob.name + "_Rear"
        coll.objects.link(dup)
        dup.parent = emp
        dup.matrix_basis = M @ ob.matrix_basis


def add_spin(emp, frames=SPIN_FRAMES):
    """Turntable: one full turn around the badge's vertical (screen) axis, seamless loop."""
    emp.rotation_euler = (0.0, 0.0, 0.0)
    emp.keyframe_insert("rotation_euler", index=1, frame=1)
    emp.rotation_euler = (0.0, 2 * pi, 0.0)
    emp.keyframe_insert("rotation_euler", index=1, frame=frames + 1)
    emp.rotation_euler = (0.0, 0.0, 0.0)
    try:
        for fc in emp.animation_data.action.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation = 'LINEAR'
    except Exception:
        # Blender 5 layered actions: walk the channelbags instead
        act = emp.animation_data.action
        for layer in act.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    for fc in bag.fcurves:
                        for kp in fc.keyframe_points:
                            kp.interpolation = 'LINEAR'


# ================================================================ studio
def look_at(ob, target):
    d = Vector(target) - Vector(ob.location)
    ob.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()


def area_light(name, coll, loc, target, energy, size, size_y=None, color=(1, 1, 1)):
    li = bpy.data.lights.new(name, 'AREA')
    li.energy = energy
    li.color = color
    if size_y:
        li.shape = 'RECTANGLE'
        li.size = size
        li.size_y = size_y
    else:
        li.shape = 'SQUARE'
        li.size = size
    ob = new_obj(name, li, coll, None, loc)
    look_at(ob, target)
    return ob


def camera(name, coll, loc, lens=85.0):
    cam = bpy.data.cameras.new(name)
    cam.lens = lens
    cam.clip_start = 0.1
    cam.clip_end = 200
    return new_obj(name, cam, coll, None, loc)


def studio(coll):
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    try:
        scene.cycles.device = 'GPU'
    except Exception:
        pass
    scene.cycles.samples = 128
    scene.cycles.use_denoising = True
    scene.render.resolution_x, scene.render.resolution_y = 1920, 1080
    scene.render.resolution_percentage = 100
    vt = [e.identifier for e in scene.view_settings.bl_rna.properties['view_transform'].enum_items]
    scene.view_settings.view_transform = 'Khronos PBR Neutral' if 'Khronos PBR Neutral' in vt else 'Standard'
    scene.view_settings.look = 'None'

    # world: dim cool gradient, brighter overhead (for reflections)
    w = scene.world or bpy.data.worlds.new("World")
    scene.world = w
    if w.node_tree is None:
        try:
            w.use_nodes = True
        except Exception:
            pass
    nt = w.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputWorld')
    out.location = (600, 0)
    bg = nt.nodes.new('ShaderNodeBackground')
    bg.location = (400, 0)
    tc = nt.nodes.new('ShaderNodeTexCoord')
    tc.location = (-400, 0)
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    sep.location = (-200, 0)
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    ramp.location = (0, 0)
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (0.004, 0.005, 0.009, 1)
    ramp.color_ramp.elements[1].position = 1.0
    ramp.color_ramp.elements[1].color = (0.20, 0.21, 0.27, 1)
    nt.links.new(tc.outputs['Generated'], sep.inputs['Vector'])
    nt.links.new(sep.outputs['Z'], ramp.inputs['Fac'])
    nt.links.new(ramp.outputs['Color'], bg.inputs['Color'])
    bg.inputs['Strength'].default_value = 1.0
    nt.links.new(bg.outputs['Background'], out.inputs['Surface'])

    # backdrop: unlit dark-navy radial gradient (no shadows, like the reference)
    me = bpy.data.meshes.new("Backdrop")
    s = 40.0
    me.from_pydata([(-s, -s, 0), (s, -s, 0), (s, s, 0), (-s, s, 0)], [], [(0, 1, 2, 3)])
    bm_mat = bpy.data.materials.get("KB_Backdrop") or bpy.data.materials.new("KB_Backdrop")
    if bm_mat.node_tree is None:
        try:
            bm_mat.use_nodes = True
        except Exception:
            pass
    bnt = bm_mat.node_tree
    bnt.nodes.clear()
    o = bnt.nodes.new('ShaderNodeOutputMaterial')
    o.location = (600, 0)
    em = bnt.nodes.new('ShaderNodeEmission')
    em.location = (400, 0)
    btc = bnt.nodes.new('ShaderNodeTexCoord')
    btc.location = (-600, 0)
    mp = bnt.nodes.new('ShaderNodeMapping')
    mp.location = (-400, 0)
    gscale = 1.0 / 10.0
    mp.inputs['Scale'].default_value = (gscale, gscale * 1.6, gscale)
    mp.inputs['Location'].default_value = (2.0 * gscale, -1.5 * gscale * 1.6, 0.0)
    gt = bnt.nodes.new('ShaderNodeTexGradient')
    gt.location = (-200, 0)
    gt.gradient_type = 'SPHERICAL'
    br = bnt.nodes.new('ShaderNodeValToRGB')
    br.location = (100, 0)
    br.color_ramp.elements[0].color = hexcol("#07090f")
    br.color_ramp.elements[1].color = hexcol("#1a2131")
    bnt.links.new(btc.outputs['Object'], mp.inputs['Vector'])
    bnt.links.new(mp.outputs['Vector'], gt.inputs['Vector'])
    bnt.links.new(gt.outputs['Fac'], br.inputs['Fac'])
    bnt.links.new(br.outputs['Color'], em.inputs['Color'])
    em.inputs['Strength'].default_value = 1.0
    bnt.links.new(em.outputs['Emission'], o.inputs['Surface'])
    bm_mat.diffuse_color = hexcol("#121826")
    me.materials.append(bm_mat)
    bd = new_obj("Backdrop", me, coll, None, (0, 0, -1.5))
    bd.visible_shadow = False

    # lights kept off the straight-up mirror direction so flat metal reads grey, bevels glint
    area_light("Key", coll, (-10.0, 10.0, 12.0), (0, 0, 0), 3800, 9.0)
    area_light("Fill_Cool", coll, (13.0, -5.0, 7.0), (0, 0, 0), 1100, 8.0, color=(0.75, 0.85, 1.0))
    area_light("Rim_Bottom", coll, (0.0, -15.0, 4.0), (0, 0, 0.5), 1300, 24.0, 2.0)
    area_light("Rim_Top", coll, (0.0, 15.0, 5.0), (0, 0, 0.5), 700, 24.0, 2.0, color=(0.85, 0.9, 1.0))

    cam = camera("Cam_All", coll, (0.0, 0.0, 32.0))
    scene.camera = cam
    for i in range(4):
        a = badge_location(2 * i)
        b = badge_location(2 * i + 1)
        camera(f"Cam_Pair_{i + 1}", coll, ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, 13.2))


# ================================================================ main
def build():
    purge_coll(BADGES_COLL)
    purge_coll(STUDIO_COLL)
    root = ensure_coll(BADGES_COLL)
    M = base_materials()
    made = []
    for i, (name, fn, s) in enumerate(LAYOUT):
        coll = ensure_coll(name, root)
        emp = bpy.data.objects.new("Badge_" + name, None)
        emp.empty_display_type = 'PLAIN_AXES'
        emp.empty_display_size = 0.4
        coll.objects.link(emp)
        emp.location = badge_location(i)
        emp.scale = (s, s, s)
        fn(coll, emp, M)
        add_back(coll, emp, mirror=name in BACK_MIRRORED)
        add_spin(emp)
        made.append(name)
    studio(ensure_coll(STUDIO_COLL))
    scene = bpy.context.scene
    scene.frame_start, scene.frame_end = 1, SPIN_FRAMES
    scene.render.fps = 24
    scene.frame_set(1)
    # sanity check: nothing should extend far beyond its badge
    bad = [o.name for o in root.all_objects if o.type == 'MESH' and max(o.dimensions) > 2.8]
    return {"badges": made, "oversized": bad}


if __name__ == "__main__":
    INFO = build()
