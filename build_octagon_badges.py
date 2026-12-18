"""Octagon badges: the achievement set re-cut in the style of the user's reference renders - an
octagonal step-cut badge with an icon inlaid in its flat table (no words: icons only).

BUILT NOW (LAYOUT -> plain_badge, 2026-12-06): plain octagons, like the reference. Common badges are
holographic silver (KB_Holo) with the icon engraved, its floor in satin. Uncommon and up are clear crystal
over a mirror foil, with the icon raised in frosted glass; rarity shows in the number of step rows (ROWS).
Since 2026-12-07 every badge sits in a polished octagonal ring (bezel_ring) whose metal is its level:
KB_Ring_Bronze, KB_Ring_Iron or KB_Ring_Gold (LEVEL_OF_TIER; the viewer can swap it per badge).
crisp() keeps the icons sharp and their flat faces exactly flat. The wear, scratches and flaws are added by
the viewer (kanto-case.js). The tiered settings described below (plinth, bezel, studs, star) and the
cloisonne badges are kept in this file but not built.

The base is the same for every badge; the rarer the badge, the further it moves from it:
  tier 1  common     solid anodised metal, one row of crown facets, mirror field
  tier 2  uncommon   a crystal set on a polished metal plinth
  tier 3  rare       a double step cut, held in a taller bezel
  tier 4  epic       a smaller crystal on a broad plinth with eight diamond studs
  tier 5  legendary  the plinth becomes an eight-pointed star, a diamond on every point

Icons (from open icon sets, see em_icon): ID badge (Member), gear (Beta tester, as in the user's
reference), box (First pack), three stacked boxes (10 packs), flame (100 packs), trophy (1000 packs),
cut gem (Gem mint), crown (Collector).  The older hand-drawn em_* outlines are kept below.
Each is a list of 2D loops (even-odd: nested loops are holes), so the user's own icons can replace
them (traced outlines, or an SVG brought in as curves).

Not a standalone script: exec'd after build_badges.py and build_achievement_badges.py (build_case.py
does this when BADGE_SET = 'achievements'), so their helpers are in scope.  Overrides LAYOUT,
BACK_MIRRORED and add_back.

Material names drive the web viewer: KB_Crystal_<Stone> are the see-through crystals,
KB_Icon_White the icons' enamel (framed_icon: inside a polished silver or gold outline), KB_<Metal>_Foil the satin plate a crystal sits on (it glows
up through the stone), KB_<Metal> polished metal, KB_Gem_Diamond the studs.
"""
from math import pi, cos, sin, radians, hypot, atan2

import bpy
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt, interpolate_bezier

A22 = radians(22.5)
# every badge colour is a Slabcash brand colour (Slab DS, "Color primitives"):
# anodised Grape (purple/400, the brand purple), Scarlet (red/400) and Lime (green/400) are the common
# badges' bodies; the crystals are Violet (violet/600), Cyan (cyan/400), Lilac (pink/300), Jade
# (green/600) and Cherry (red/400).  (A Legendary-yellow stone was tried on the gold star: it melts
# into the gold, so the star itself carries the Legendary colour.)
METAL_HEX = {'Silver': '#c9cdd4', 'Gold': '#ffc24a', 'RoseGold': '#f2b6a0',
             'Grape': '#7762fd', 'Scarlet': '#ff3d43', 'Lime': '#62fd7c'}
SLAB_STONES = {'Violet': '#632dda', 'Cyan': '#0bffde', 'Lilac': '#df9cff', 'Jade': '#22a447', 'Cherry': '#ff3d43'}

# ================================================================ materials
_enamel_base_materials = base_materials


def base_materials():
    return _enamel_base_materials()


def metal_mat(M, metal):
    if metal in ('Silver', 'Gold'):
        return M[metal.lower()]
    return principled(f"KB_{metal}", METAL_HEX[metal], metallic=1.0, rough=0.12)


def satin(metal):
    return principled(f"KB_{metal}_Satin", METAL_HEX[metal], metallic=1.0, rough=0.3)


def foil(metal):
    return principled(f"KB_{metal}_Foil", METAL_HEX[metal], metallic=1.0, rough=0.36)


def crystal(stone):
    m = principled(f"KB_Crystal_{stone}", GEM_HEX[stone], rough=0.02, ior=1.6)
    b = m.node_tree.nodes.get("Principled BSDF")
    if b and 'Transmission Weight' in b.inputs:       # Blender renders only: the web viewer re-dresses it
        b.inputs['Transmission Weight'].default_value = 1.0
    return m


# ================================================================ shapes
def octa(ap, c=(0.0, 0.0)):
    """Regular octagon with flat sides top, bottom, left and right; ap = apothem (centre to side)."""
    return reg(8, ap / cos(A22), A22, c)


def bbox(loops):
    xs = [x for L in loops for x, _ in L]
    ys = [y for L in loops for _, y in L]
    return min(xs), max(xs), min(ys), max(ys)


def fit(loops, c, h, w):
    """Scale loops (uniformly) to fit an h tall, w wide box centred on c."""
    x0, x1, y0, y1 = bbox(loops)
    s = min(h / (y1 - y0), w / (x1 - x0))
    mx, my = (x0 + x1) / 2, (y0 + y1) / 2
    return [[(c[0] + (x - mx) * s, c[1] + (y - my) * s) for x, y in L] for L in loops]


def holes_of(loops):
    return [sum(inside(M, L[0]) for M in loops if M is not L) % 2 == 1 for L in loops]


def step_cut(name, rings, coll, emp, mats, kinds, bevel=0.008, angle=8.0):
    """Octagonal step cut, bottom to top through `rings` [(apothem, z), ...]: each band between
    two rings is a ring of eight flat facets (vertical where the apothem stays the same).
    kinds[i] = material index of band i; the table (top) takes 0, the bottom kinds[0]."""
    n = 8
    co = [(x, y, z) for ap, z in rings for x, y in octa(ap)]
    faces, fm = [list(range(n))[::-1]], [kinds[0]]
    for r in range(len(rings) - 1):
        for k in range(n):
            a, b = r * n + k, r * n + (k + 1) % n
            faces.append([a, b, b + n, a + n])
            fm.append(kinds[r])
    faces.append([(len(rings) - 1) * n + k for k in range(n)])
    fm.append(0)
    me = bpy.data.meshes.new(name)
    me.from_pydata(co, [], faces)
    me.validate()
    for m in mats:
        me.materials.append(m)
    me.polygons.foreach_set('material_index', fm)
    me.shade_smooth()
    ob = new_obj(name, me, coll, emp)
    if bevel:
        mod = ob.modifiers.new("Bevel", 'BEVEL')
        mod.width = bevel
        mod.segments = 3
        mod.limit_method = 'ANGLE'
        mod.angle_limit = radians(angle)
        mod.harden_normals = True       # dead-flat facets, softly rounded edges between them
    return ob


def fine_offset(L, d):
    """Offset for small lettering: the distance field on a grid fine enough for 0.01 strokes."""
    return sdf_offset(L, d, h=0.0012, step=0.003) if len(L) > DENSE else offset(L, d)


def inlay(name, loops, coll, emp, mat, z_top, relief, bev=0.008, grow=0.0, fine=False):
    """Polished metal set into the table: its top stands `relief` proud of the table with a rounded
    edge, its root goes down into the badge.  The bevel grows every outline by `bev`, so the loops
    are shrunk by that much first (holes grow); `grow` thickens every stroke on top."""
    hole = holes_of(loops)
    off = fine_offset if fine else offset
    d = grow - bev
    loops = [off(ccw(L), -d if h else d) for L, h in zip(loops, hole)]
    ext = 0.003
    return metal(name, loops, coll, emp, mat, ext=ext, bev=bev, z=z_top + relief - (ext + bev), solid=False)


def iso_loops(F, xs, ys, level):
    """Closed contours of the grid field F (rows = ys, columns = xs) at `level` (marching squares)."""
    import numpy as np
    F = F - level
    h = xs[1] - xs[0]

    def ept(key):
        kind, j, i = key
        a = F[j, i]
        if kind == 'h':
            t = a / (a - F[j, i + 1])
            return (xs[i] + t * h, ys[j])
        t = a / (a - F[j + 1, i])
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
        elif len(e) == 4:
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
        if len(loop) > 6:
            loops.append(loop)
    return loops


def _segments(loops):
    """Even-odd inside test and exact distance to the segments of closed loops (numpy, in chunks)."""
    import numpy as np
    E = np.array([(a, L[(i + 1) % len(L)]) for L in loops for i, a in enumerate(L)])
    ax, ay, bx, by = E[:, 0, 0], E[:, 0, 1], E[:, 1, 0], E[:, 1, 1]
    ex, ey = bx - ax, by - ay
    el2 = np.maximum(ex * ex + ey * ey, 1e-18)

    def ins(P):
        P = np.asarray(P, float)
        out = np.zeros(len(P), bool)
        for k in range(0, len(P), 2000):
            X, Y = P[k:k + 2000, :1], P[k:k + 2000, 1:]
            with np.errstate(divide='ignore', invalid='ignore'):
                cross = ((ay > Y) != (by > Y)) & (X < (bx - ax) * (Y - ay) / (by - ay) + ax)
            out[k:k + 2000] = cross.sum(1) % 2 == 1
        return out

    def dist(P):                                 # a vertex on an edge is at 0, not lifted up the wall
        P = np.asarray(P, float)
        out = np.empty(len(P))
        for k in range(0, len(P), 1500):
            X, Y = P[k:k + 1500, :1], P[k:k + 1500, 1:]
            t = np.clip(((X - ax) * ex + (Y - ay) * ey) / el2, 0, 1)
            out[k:k + 1500] = np.sqrt(((ax + t * ex - X) ** 2 + (ay + t * ey - Y) ** 2).min(1))
        return out
    return ins, dist, (ax, ay, bx, by)


def framed_icon(name, loops, coll, emp, rim_mat, fill_mat, z0, w=0.018, out=0.014, close=0.01,
                k=1.0, h=0.0018):
    """The icon as an enamel pin is made: a polished metal outline runs round every edge of it, as
    the metal frame runs round each badge, and the inside is a flat field of soft white enamel just
    below the metal.  The outline is `out` outside the icon's edge and `w` inside it, so the white
    keeps its size; gaps that growth would leave narrower than 2 * `close` fill with metal instead
    of a hairline crack.  Its cross-section: a rounded outer edge, a flat top, and a soft slope down
    into the enamel (all scaled by k, so a finer outline on slim strips keeps the same look).  z0
    sits just under the surface it stands on, which hides the open underside."""
    import numpy as np
    loops = [clean(L) for L in loops]
    h_rim, h_fill, r, e = 0.013 * k, 0.0075 * k, 0.0085 * k, 0.0085 * k
    ins0, dist0, (ax, ay, bx, by) = _segments(loops)
    # signed distance to the icon's edge on a fine grid (centred on x = 0: a symmetric icon stays symmetric)
    x0, x1, y0, y1 = bbox(loops)
    cy = (y0 + y1) / 2
    g = out + close
    pad = int((g + 0.01) / h) + 4
    nx = int(max(abs(x0), abs(x1)) / h) + pad
    ny = int(max(abs(y0 - cy), abs(y1 - cy)) / h) + pad
    xs = np.arange(-nx, nx + 1) * h
    ys = cy + np.arange(-ny, ny + 1) * h
    G = np.array([(x, y) for y in ys for x in xs])
    inside = np.zeros((len(ys), len(xs)), bool)  # even-odd fill of the grid, row by row
    for j, y in enumerate(ys):
        c = (ay > y) != (by > y)
        xc = np.sort(ax[c] + (y - ay[c]) * (bx[c] - ax[c]) / (by[c] - ay[c]))
        for xa, xb in zip(xc[0::2], xc[1::2]):
            inside[j, np.searchsorted(xs, xa):np.searchsorted(xs, xb)] = True
    inside = inside.ravel()
    D = dist0(G)                                 # signed: negative outside, so the contours near an
    D[~inside] *= -1                             # edge are placed exactly (no steps along straight edges)
    # the outline's outer edge: grow by out + close, then shrink by close (closes narrow gaps)
    if out > 0:
        grown = [uniform(L, 0.0028) for L in iso_loops(D.reshape(len(ys), len(xs)), xs, ys, -g)]
        _i, distg, _e = _segments(grown)
        F = np.where(D > -g, 1.0, -1.0)          # distance in from the grown edge, where it matters
        band = (D > -g) & (D < -out + r + 0.006)
        F[band] = distg(G[band])
        F = F.reshape(len(ys), len(xs))
        edge = [uniform(L, 0.0028) for L in iso_loops(F, xs, ys, close)]
        rise = [iso_loops(F, xs, ys, close + f * r) for f in (0.12, 0.28, 0.5, 0.72, 0.88, 1.0)]
    else:
        edge = [resample(L, 0.0028) for L in loops]
        rise = [iso_loops(D.reshape(len(ys), len(xs)), xs, ys, f * r) for f in (0.12, 0.28, 0.5, 0.72, 0.88, 1.0)]
    D = D.reshape(len(ys), len(xs))
    insO, distO, _e = _segments(edge)
    # constraint loops: the outer edge, contours up its rounded side, and down into the enamel
    rings = list(edge)
    for Ls in rise:
        rings += [uniform(L, 0.0028) for L in Ls]
    for f in (0.12, 0.28, 0.5, 0.72, 0.88, 1.0):
        rings += [uniform(L, 0.0028) for L in iso_loops(D, xs, ys, w - e + f * e)]
    pts, edges = [], []
    for L in rings:
        s0 = len(pts)
        pts += L
        edges += [(s0 + i, s0 + (i + 1) % len(L)) for i in range(len(L))]
    # the flat enamel: a sparse grid
    sp = 0.014
    kx = int(max(abs(x0), abs(x1)) / sp) + 1
    Gx = np.array([(x, y) for y in cy + np.arange(-int((y1 - y0) / 2 / sp) - 1, int((y1 - y0) / 2 / sp) + 2) * sp
                   for x in np.arange(-kx, kx + 1) * sp])
    Gx = Gx[ins0(Gx)]
    Gx = Gx[dist0(Gx) > w + 0.4 * sp]
    pts += [tuple(p) for p in Gx]
    vo, _eo, fo, *_ = delaunay_2d_cdt([Vector(p) for p in pts], edges, [], 0, 1e-7)
    V2 = np.array([(v.x, v.y) for v in vo])
    C = np.array([[sum(vo[i].x for i in f) / 3, sum(vo[i].y for i in f) / 3] for f in fo])
    F3 = np.array([f[:3] for f in fo])
    a, b, c = V2[F3[:, 0]], V2[F3[:, 1]], V2[F3[:, 2]]
    area = 0.5 * np.abs((b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (c[:, 0] - a[:, 0]) * (b[:, 1] - a[:, 1]))
    keep = insO(C) & (area > 1e-9)               # no zero-width slivers along straight edges (they skew the normals)
    faces = [list(f) for f, ok in zip(fo, keep) if ok]
    Ck = C[keep]
    dC = np.where(ins0(Ck), dist0(Ck), -1.0)
    mat_idx = [0 if d < w else 1 for d in dC]
    dO = distO(V2)                               # in from the outer edge
    dO[dO < 1e-6] = 0.0
    dI = np.where(ins0(V2), dist0(V2), -dist0(V2))   # in from the icon's own edge
    up = np.sqrt(np.clip(1 - (1 - np.clip(dO / r, 0, 1)) ** 2, 0, 1)) * h_rim                 # crisp outer edge
    t = np.clip((dI - (w - e)) / e, 0, 1)
    down = h_fill + (h_rim - h_fill) * 0.5 * (1 + np.cos(np.pi * t))                         # eases into the enamel
    Z = np.minimum(up, down)
    me = bpy.data.meshes.new(name)
    me.from_pydata([(x, y, z0 + z) for (x, y), z in zip(V2.tolist(), Z.tolist())], [], faces)
    me.validate()
    for p in me.polygons:
        if p.normal.z < 0:
            p.flip()
    me.materials.append(rim_mat)
    me.materials.append(fill_mat)
    me.polygons.foreach_set('material_index', mat_idx)
    me.shade_smooth()
    return new_obj(name, me, coll, emp)


def enamel_white():
    """The icons' fill: a soft, satin white enamel."""
    return principled("KB_Icon_White", '#f3f5fa', rough=0.4)


def lettering(text, h, c, w, xscale=0.86):
    """Badge name: Inter capitals, slightly condensed, centred on c, at most w wide."""
    loops, _hole = glyph_loops(text, h, (0.0, 0.0), max_width=w / xscale, tracking=1.12)
    return [[(c[0] + x * xscale, c[1] + y) for x, y in L] for L in loops]


# ================================================================ lettering
def winding(contours, px, py):
    w = 0
    for P in contours:
        n = len(P)
        for i in range(n):
            (x0, y0), (x1, y1) = P[i], P[(i + 1) % n]
            c = (x1 - x0) * (py - y0) - (px - x0) * (y1 - y0)
            if y0 <= py < y1 and c > 0:
                w += 1
            elif y1 <= py < y0 and c < 0:
                w -= 1
    return w


def nonzero_loops(contours):
    """Outlines of the region a font fills (non-zero winding).  Fonts draw letters as overlapping,
    even self-overlapping, contours: Blender's Inter draws P and R as one outline that runs round
    the bowl's counter and back over the stem."""
    return region_loops(contours, lambda x, y: winding(contours, x, y) != 0)


def region_loops(contours, filled):
    """Outlines of the region where filled(x, y) holds, its boundary lying on `contours`.  The
    contours are triangulated together and every triangle whose centre is filled is kept; the
    boundary of those is returned as simple loops (holes included, for the even-odd metal fill)."""
    verts, edges = [], []
    for P in contours:
        P = clean(P)
        s0 = len(verts)
        verts += [Vector((x, y)) for x, y in P]
        edges += [(s0 + i, s0 + (i + 1) % len(P)) for i in range(len(P))]
    vo, _eo, fo, *_ = delaunay_2d_cdt(verts, edges, [], 0, 1e-7)
    keep = []
    for f in fo:
        cx = sum(vo[i].x for i in f) / len(f)
        cy = sum(vo[i].y for i in f) / len(f)
        if filled(cx, cy):
            keep.append(f)
    seen = {}
    for f in keep:
        for i in range(len(f)):
            e = (f[i], f[(i + 1) % len(f)])
            seen.setdefault(tuple(sorted(e)), []).append(e)
    out = {}
    for es in seen.values():
        if len(es) == 1:
            out.setdefault(es[0][0], []).append(es[0][1])
    loops = []
    while out:
        s0 = next(iter(out))
        L, v = [s0], out[s0].pop()
        if not out[s0]:
            del out[s0]
        while v != s0:
            L.append(v)
            nv = out[v].pop()
            if not out[v]:
                del out[v]
            v = nv
        loops.append(clean([(vo[i].x, vo[i].y) for i in L]))
    return [L for L in loops if len(L) >= 3]


def glyph_loops(text, height, c=(0.0, 0.0), bold=0.0, max_width=None, tracking=1.0, n=10):
    """As in build_achievement_badges (Inter, scaled to height or max_width, centred on c, bold
    thickens strokes), but filled by the font's own winding rule: see nonzero_loops."""
    font = bpy.data.fonts.load(_FONT, check_existing=True)
    cu = bpy.data.curves.new("_glyphs", 'FONT')
    cu.body = text
    cu.font = font
    cu.space_character = tracking
    ob = bpy.data.objects.new("_glyphs", cu)
    bpy.context.scene.collection.objects.link(ob)
    raw = []
    try:
        dg = bpy.context.evaluated_depsgraph_get()
        oe = ob.evaluated_get(dg)
        tc = oe.to_curve(dg)
        for sp in tc.splines:
            bp = sp.bezier_points
            m = len(bp)
            L = []
            for i in range(m):
                p, q = bp[i], bp[(i + 1) % m]
                seg = interpolate_bezier(p.co, p.handle_right, q.handle_left, q.co, n + 1)
                L += [(v.x, v.y) for v in seg[:-1]]
            raw.append(clean(L))
        oe.to_curve_clear()
    finally:
        bpy.data.objects.remove(ob)
        bpy.data.curves.remove(cu)
    loops = nonzero_loops(raw)
    x0, x1, y0, y1 = bbox(loops)
    s = height / (y1 - y0)
    if max_width:
        s = min(s, max_width / (x1 - x0))
    mx, my = (x0 + x1) / 2, (y0 + y1) / 2
    loops = [[(c[0] + (x - mx) * s, c[1] + (y - my) * s) for x, y in L] for L in loops]
    hole = holes_of(loops)
    if bold:
        loops = [offset(L, -bold if h else bold) for L, h in zip(loops, hole)]
    return loops, hole


# ================================================================ emblems: icons only, no words
# Each is a list of 2D loops (even-odd: nested loops are holes), drawn bold, with gaps of at
# least ~0.07 of the icon's height, so they still read when the case is seen whole.
def rot(poly, ang, pivot=(0.0, 0.0)):
    ca, sa = cos(ang), sin(ang)
    px, py = pivot
    return [(px + (x - px) * ca - (y - py) * sa, py + (x - px) * sa + (y - py) * ca) for x, y in poly]


def em_user():
    """Member: an account avatar, as Slab draws its user icons: a head over shoulders inside a ring,
    the shoulders running into the ring, so the whole medallion is one piece with the head inset."""
    Ri, n = 0.84, 96                             # the ring: outer radius 1, inner Ri
    head = circle(0.33, (0.0, 0.28), n)
    cy, rs = -0.98, 0.78                         # the shoulders: a dome round (0, cy)
    y = (cy * cy - rs * rs + Ri * Ri) / (2 * cy) # where the dome meets the ring's inner edge
    x = (Ri * Ri - y * y) ** 0.5
    a0, t0 = atan2(y, x), atan2(y - cy, x)
    # the opening between ring and figure: over the top along the ring, back along the dome
    hole = [(Ri * cos(a0 + (pi - 2 * a0) * i / n), Ri * sin(a0 + (pi - 2 * a0) * i / n)) for i in range(n + 1)]
    hole += [(rs * cos(pi - t0 - (pi - 2 * t0) * i / n), cy + rs * sin(pi - t0 - (pi - 2 * t0) * i / n))
             for i in range(1, n)]
    return [circle(1.0, (0.0, 0.0), 2 * n), ccw(hole), head]


def em_gear():
    """Beta tester: a settings gear, eight teeth round a bored hub."""
    R, r, n = 1.0, 0.76, 8
    tip, root = 0.15, 0.24                       # half-angles of a tooth at its tip and its root
    corners, radii = [], []
    for k in range(n):
        a = pi / 2 + 2 * pi * k / n              # a tooth straight up: mirror-symmetric across x = 0
        for ang, rad, f in ((a - root, r, 0.05), (a - tip, R, 0.04), (a + tip, R, 0.04), (a + root, r, 0.05)):
            corners.append(polar(rad, ang))
            radii.append(f)
        corners.append(polar(r, a + pi / n))     # middle of the gap, on the root circle
        radii.append(0.0)
    return [ccw(fillet(corners, radii, n=6)), circle(0.36, (0.0, 0.0), 96)]


PACK_W, PACK_H, PACK_CRIMP = 0.64, 1.0, 0.055


def pack_outline():
    """A booster pack: crimped top and bottom seals."""
    hw, hh, m = PACK_W / 2, PACK_H / 2, 14
    top = [(hw - PACK_W * i / m, hh if i % 2 == 0 else hh - PACK_CRIMP) for i in range(m + 1)]
    bot = [(-x, -y) for x, y in top]
    return ccw(top + bot)


def pack_holes():
    """The front pack's star window and its two seal lines."""
    s = PACK_H / 2 - 0.13
    return [star(5, 0.21, 0.09, c=(0.0, 0.0)),
            rrect(0.25, 0.024, 0.02, c=(0.0, s)), rrect(0.25, 0.024, 0.02, c=(0.0, -s))]


def em_pack():
    """First pack: one sealed booster."""
    return [pack_outline()] + pack_holes()


def em_fan(n, step_deg, sparkle=False, gap=0.075, spark_at=(0.97, 0.66)):
    """Pack milestones: n packs spread like a hand of cards, each one behind shifted out and tipped
    a little further (the front one whole, a gap round every pack cut out of those behind it, so
    every pack shows as a solid strip); with sparkle, a four-point glint either side."""
    def f():
        dx, dy = (0.27 if n <= 3 else 0.235), 0.05
        P, G = {}, {}
        for k in range(-(n // 2), n // 2 + 1):
            a, pivot = -radians(step_deg) * k, (0.0, -PACK_H / 2)

            def place(poly):
                return [(x + k * dx, y - abs(k) * dy) for x, y in rot(poly, a, pivot)]
            P[k] = place(pack_outline())
            G[k] = place(rrect(PACK_W / 2 + gap, PACK_H / 2 + gap, gap + 0.01))
        holes = pack_holes()
        order = sorted(P, key=abs)               # front to back

        def filled(x, y):
            for k in order:
                if inside(P[k], (x, y)):
                    return not (k == 0 and any(inside(h, (x, y)) for h in holes))
                if inside(G[k], (x, y)):
                    return False                 # the gap round a pack in front
            return False
        loops = region_loops(list(P.values()) + list(G.values()) + holes, filled)
        if sparkle:
            loops += [star(4, 0.2, 0.062, c=(sx * spark_at[0], spark_at[1])) for sx in (-1, 1)]
        return loops
    return f


def em_diamond():
    """Gem mint: a brilliant-cut stone, crown and pavilion in six bold facets."""
    yt, yg, yb, xt, xg = 0.55, 0.12, -0.95, 0.5, 0.34
    pieces = [[(-1.0, yg), (-xt, yt), (-xg, yg)],
              [(-xg, yg), (-xt, yt), (xt, yt), (xg, yg)],
              [(xg, yg), (xt, yt), (1.0, yg)],
              [(-1.0, yg), (-xg, yg), (0.0, yb)],
              [(-xg, yg), (xg, yg), (0.0, yb)],
              [(xg, yg), (1.0, yg), (0.0, yb)]]
    return [offset(ccw(p), -0.04) for p in pieces]


def em_crown():
    """Collector: a three-point crown with ball tips and a jewel, over a separate band."""
    body = [(-0.62, -0.2), (0.62, -0.2), (0.74, 0.42), (0.33, 0.1), (0.0, 0.56), (-0.33, 0.1), (-0.74, 0.42)]
    balls = [circle(0.1, p, 48) for p in ((-0.74, 0.44), (0.0, 0.58), (0.74, 0.44))]
    band = rrect(0.62, 0.1, 0.04, c=(0.0, -0.375))
    return [union([ccw(fillet(body, [0.03, 0.03, 0.0, 0.03, 0.0, 0.03, 0.0]))] + balls), band,
            reg(4, 0.1, pi / 2, (0.0, 0.06))]


# ================================================================ library icons
# Since 2026-12-06 the badges carry real icons from open icon sets (Phosphor, Tabler: MIT; Material
# Symbols: Apache-2.0), all mirror-symmetric so the mirrored back reads the same.  badge_icons.json (next
# to the .blend) holds each as even-odd loops, y up, made from the filled SVGs by scratchpad
# svg2loops.py / compose_icons.py; "_sources" names every icon and its licence.
ICON_FILE = "badge_icons.json"


def em_icon(tag):
    def f():
        import json, os
        data = json.load(open(os.path.join(os.path.dirname(bpy.data.filepath), ICON_FILE)))
        return [[(float(x), float(y)) for x, y in L] for L in data[tag]]
    f.__name__ = "em_" + tag.lower()
    return f


# ================================================================ circular icons
# Every icon is a medallion, as Slab draws its round icons: one ring, the glyph inside it.  The ring
# is the Member avatar's (outer radius 1, inner RING_IN), so the whole set reads as one family.
RING_IN = 0.84


def ring():
    return [circle(1.0, (0.0, 0.0), 192), circle(RING_IN, (0.0, 0.0), 192)]


def in_ring(f, gap=0.13, dy=0.0, k=1.0):
    """A circular icon: f's glyph centred inside the ring, scaled (times k) so its farthest point
    stays `gap` clear of the ring, then moved up by dy."""
    def g():
        L = f()
        x0, x1, y0, y1 = bbox(L)
        mx, my = (x0 + x1) / 2, (y0 + y1) / 2
        far = max(hypot(x - mx, y - my) for P in L for x, y in P)
        s = k * (RING_IN - gap) / far
        return ring() + [[((x - mx) * s, (y - my) * s + dy) for x, y in P] for P in L]
    return g


# ================================================================ the badge
SPEC = {   # icon, tier, body metal (tier 1: anodised colour) or plinth metal, crystal stone;
           # line: the icon outline (framed_icon's out / w / close / k).  Icons come from open icon sets
           # (em_icon, badge_icons.json): ID badge, box, three boxes, gear, flame, cut gem, trophy, crown.
           # The icons' own narrow cuts (the gem's facets, the boxes' edges, the ID badge's person) close
           # into polished metal lines; the wide openings (gear bore, flame core, trophy handles) stay open
    # tiers are Slab's rarities: 1 Common, 2 Uncommon, 3 Rare, 4 Mythic, 5 Legendary
    'Member':    dict(emblem=em_icon('Member'), tier=1, metal='Grape', line=dict(out=0.012, w=0.016, close=0.008)),
    'FirstPack': dict(emblem=em_icon('FirstPack'), tier=1, metal='Scarlet', line=dict(out=0.012, w=0.016, close=0.008)),
    'Packs10':   dict(emblem=em_icon('Packs10'), tier=1, metal='Lime', line=dict(out=0.010, w=0.014, close=0.006)),
    # the crystals are the jewel tones of 2026-12-06 (amethyst, aquamarine, pink tourmaline, emerald, ruby);
    # Gem Mint takes the paler tourmaline: through a full octagon stone the mid one darkens to the ruby's red
    'Beta':      dict(emblem=em_icon('Beta'), tier=2, metal='Silver', stone='AmethystMid', line=dict(out=0.014, w=0.018, close=0.008)),
    'Packs100':  dict(emblem=em_icon('Packs100'), tier=2, metal='Silver', stone='AquamarineMid', line=dict(out=0.014, w=0.018, close=0.008)),
    'GemMint':   dict(emblem=em_icon('GemMint'), tier=3, metal='Silver', stone='TourmalineLight', line=dict(out=0.012, w=0.014, close=0.01)),
    # no gold ("lets not do gold borders", 2026-12-06): the top tiers keep their studs and star, in silver
    'Packs1000': dict(emblem=em_icon('Packs1000'), tier=4, metal='Silver', stone='EmeraldMid', line=dict(out=0.012, w=0.016, close=0.008)),
    'Collector': dict(emblem=em_icon('Collector'), tier=5, metal='Silver', stone='RubyMid', line=dict(out=0.012, w=0.016, close=0.008)),
}
GEM_HEX.update(SLAB_STONES)


def fit_round(loops, r):
    """Scale loops (uniformly) about their box centre so the farthest point is r from the origin."""
    x0, x1, y0, y1 = bbox(loops)
    mx, my = (x0 + x1) / 2, (y0 + y1) / 2
    far = max(hypot(x - mx, y - my) for L in loops for x, y in L)
    s = r / far
    return [[((x - mx) * s, (y - my) * s) for x, y in L] for L in loops]

OUT = 0.96          # apothem of every badge's visible octagon (the legendary star reaches beyond)
Z_FOIL = 0.026      # the plate a crystal sits on: its face, either side of the mid-plane
CLEAR = 0.003       # gap between a crystal's girdle and the metal round it
STAR_TIP, STAR_VALLEY = 1.2, 0.9
ICON_R = 0.66       # the inlaid icon's reach, as a share of the table's apothem (was 0.9: "ICONS SMALLER")


def star_plinth():
    """Eight-pointed star: a point off every flat side, the valleys at the octagon's corners."""
    pts = []
    for k in range(8):
        a = k * pi / 4
        pts += [polar(STAR_TIP, a), polar(STAR_VALLEY, a + A22)]
    return fillet(pts, [0.04 if i % 2 == 0 else 0.02 for i in range(16)], n=6)


def octagon_badge(tag, coll, emp, M):
    S = SPEC[tag]
    tier, metal_name = S['tier'], S['metal']
    shiny = metal_mat(M, metal_name)
    if tier == 1:                                   # solid anodised metal, mirror-polished
        a_t, z_t = 0.58, 0.19
        step_cut(f"{tag}_Body", [(OUT, 0.0), (OUT, 0.07), (a_t, z_t)], coll, emp, [shiny], [0, 0], bevel=0.008)
        outline = octa(OUT)
        pocket = offset(outline, -0.012)
    else:
        a_c, ring_ext = {2: (0.86, 0.018), 3: (0.84, 0.03), 4: (0.76, 0.024), 5: (0.76, 0.024)}[tier]
        bev = 0.014
        if tier == 5:
            outline = star_plinth()
        else:
            outline = octa(OUT)
        hole = octa(a_c + CLEAR + bev)
        metal(f"{tag}_Plinth", [offset(outline, -bev), hole], coll, emp, shiny, ext=ring_ext, bev=bev)
        ring_top = 2 * (ring_ext + bev)
        plate = step_cut(f"{tag}_Foil", [(a_c + CLEAR, -Z_FOIL), (a_c + CLEAR, Z_FOIL)], coll, emp,
                         [foil(metal_name)], [0], bevel=0)
        plate["whole"] = True                       # one plate for both faces: not copied to the back
        z_g = ring_top + 0.02
        if tier == 2:
            a_t, z_t = 0.56, 0.2
            rings = [(a_c, Z_FOIL), (a_c, z_g), (a_t, z_t)]
        else:
            a_t = 0.55 if tier == 3 else 0.5
            a_m, z_t = a_c - 0.42 * (a_c - a_t), z_g + 0.105     # a steep outer row, a shallow inner one
            rings = [(a_c, Z_FOIL), (a_c, z_g), (a_m, z_g + 0.07), (a_t, z_t)]
        step_cut(f"{tag}_Crystal", rings, coll, emp, [crystal(S['stone'])], [0] * len(rings), bevel=0.006)
        if tier >= 4:                               # diamond studs in raised collets
            if tier == 4:
                spots = [polar((a_c + CLEAR + bev + OUT) / 2 / cos(A22), A22 + k * pi / 4) for k in range(8)]
            else:
                spots = [polar(0.99, k * pi / 4) for k in range(8)]
            r = 0.054
            dia = gemmat('Diamond')
            for i, c in enumerate(spots):
                a = atan2(c[1], c[0])
                gem(f"{tag}_Stud_{i}", reg(12, r, a, c), reg(12, r * 0.56, a, c),
                    ring_top + 0.012, ring_top + 0.036, [dia] * 13, coll, emp, z_bottom=ring_top - 0.01)
            # a silver foil under each stud, as in a real setting: through the gold it would look dull
            me = bpy.data.meshes.new(f"{tag}_StudFoil")
            co, fs = [], []
            for c in spots:
                fs.append(list(range(len(co), len(co) + 24)))
                co += [(x, y, ring_top + 0.001) for x, y in circle(r - 0.002, c, 24)]
            me.from_pydata(co, [], fs)
            me.materials.append(foil('Silver'))
            new_obj(f"{tag}_StudFoil", me, coll, emp)
            metal(f"{tag}_Collets", [L for c in spots for L in (circle(r + 0.014, c, 40), circle(r + 0.002, c, 40))],
                  coll, emp, shiny, ext=0.004, bev=0.006, z=ring_top + 0.006, solid=False)
        pocket = offset(outline, -0.012)
    # the icon alone, centred on the table with clear stone round it (ICON_R of the table's apothem);
    # white enamel in a polished outline, silver on the anodised and silver badges, gold on the gold ones
    emblem = fit_round(S['emblem'](), ICON_R * a_t)
    rim = M['gold'] if (tier > 1 and metal_name == 'Gold') else M['silver']
    f = ICON_R / 0.9                                # the outlines were set for the larger icon: scale them with it
    line = {key: v * f for key, v in dict(dict(out=0.014, w=0.018, close=0.01, k=1.0), **S.get('line', {})).items()}
    framed_icon(f"{tag}_Emblem", emblem, coll, emp, rim, enamel_white(), z_t - 0.002, **line)
    return pocket


def _badge(tag):
    def f(coll, emp, M):
        return octagon_badge(tag, coll, emp, M)
    f.__name__ = "b_" + tag.lower()
    return f


def add_back(coll, emp, mirror=False):
    """As in build_badges, but parts flagged 'whole' (the foil plate, already two-sided) stay single."""
    Mx = BACK_MIRROR if mirror else BACK_TURN
    for ob in [o for o in coll.objects if o.parent == emp and o.type == 'MESH']:
        if ob.name.endswith("_Back") or ob.get("whole"):
            continue
        dup = ob.copy()
        dup.name = ob.name + "_Rear"
        coll.objects.link(dup)
        dup.parent = emp
        dup.matrix_basis = Mx @ ob.matrix_basis


# ================================================================ cloisonne badges (since 2026-12-06)
# The user's direction: badges like classic cloisonne gym badges - the badge's own outline is the icon,
# a thick, rounded, polished frame runs round it and between its cells.  (The style only: the shapes are
# this set's own icons.)  badge_cells.json, next to the .blend, is made from badge_icons.json by
# cloisonne2d.py (project root): per badge the metal (frame and dividers, already shrunk by the metal's
# bevel), the cells, the pocket outline and the card's line icon.  Rarity shows in the frame: silver for
# Common to Rare, gold for Mythic and Legendary.
# Then (same day, "make the colors more aesthetic ... some of them have to be the gem"): deep jewel tones,
# and from Uncommon up every cell is a faceted stone (`gems`: step-cut by cloisonne2d.py / facets.py, a
# steep row of crown facets, a shallow one and a table; narrow parts close in a ridge) standing on a satin
# silver foil, as in real jewellery.  The Common badges keep glossy enamel cells in three tones of one hue
# (0 mid, 1 light, 2 dark: lit from the upper left).
CELL_FILE = "badge_cells.json"
TONES = {"Member": ["#1829f8", "#416ffa", "#0d0cae"],          # sapphire-blue star
         "FirstPack": ["#ae300b", "#ed4413", "#731c04"],       # carnelian box
         "Packs10": ["#107f25", "#1ab036", "#075415"]}         # green boxes
# the stones, by tone; the web viewer's STONE table (kanto-case.js) gives each its real colour, depth and fire
STONES = {"Beta": ["AmethystMid", "AmethystLight"], "Packs100": ["AquamarineMid", "AquamarineLight"],
          "GemMint": ["TourmalineMid", "TourmalineLight", "TourmalineDark"], "Packs1000": ["EmeraldMid"],
          "Collector": ["RubyMid", "RubyLight"]}
JEWEL_HEX = {"AmethystMid": "#b545ee", "AmethystLight": "#d49bff", "AquamarineMid": "#1fb6d6", "AquamarineLight": "#8fe3f5",
             "TourmalineMid": "#e0287a", "TourmalineLight": "#ff70ae", "TourmalineDark": "#a3105a",
             "EmeraldMid": "#00c070", "RubyMid": "#e0102f", "RubyLight": "#ff4a5e"}    # Blender renders only
GEM_HEX.update(JEWEL_HEX)        # the octagon crystals (SPEC) use the same stones
Z_TOP, BEV_M = 0.15, 0.045       # the frame's top (each face) and the rounding of its edges
Z_ENAMEL, BEV_E = 0.11, 0.004    # the enamel's top: 0.04 below the metal, so the frame stands proud
FOIL_Z = 0.02                    # the foil under the stones: one plate through the middle, both faces


def enamel_mat(tag, t):
    return principled(f"KB_Enamel_{tag}_{t}", TONES[tag][int(t)], rough=0.12, coat=1.0, coat_rough=0.03)


def jewel(stone):
    m = principled(f"KB_Crystal_{stone}", JEWEL_HEX[stone], rough=0.02, ior=1.6)
    b = m.node_tree.nodes.get("Principled BSDF")
    if b and 'Transmission Weight' in b.inputs:
        b.inputs['Transmission Weight'].default_value = 1.0
    return m


def stone_mesh(name, tris, coll, emp, mat):
    """A cut stone from its triangles: welded, flat facets (no smoothing: every facet a flat mirror)."""
    import bmesh
    bm = bmesh.new()
    for tr in tris:
        vs = [bm.verts.new(p) for p in tr]
        try:
            bm.faces.new(vs)
        except ValueError:
            pass
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2e-5)
    bmesh.ops.dissolve_degenerate(bm, dist=1e-6, edges=bm.edges)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    for poly in me.polygons:
        poly.use_smooth = False
    return new_obj(name, me, coll, emp)


def cloisonne_badge(tag, coll, emp, M):
    import json, os
    D = json.load(open(os.path.join(os.path.dirname(bpy.data.filepath), CELL_FILE)))[tag]
    frame = M['silver']                             # no gold anywhere (the user, 2026-12-06)
    e = Z_TOP / 2 - BEV_M
    metal(f"{tag}_Frame", D['metal'], coll, emp, frame, ext=e, bev=BEV_M, z=e + BEV_M, solid=True)
    for t, loops in sorted(D['enamel'].items()):
        e = Z_ENAMEL / 2 - BEV_E
        metal(f"{tag}_Enamel_{t}", loops, coll, emp, enamel_mat(tag, t), ext=e, bev=BEV_E, z=e + BEV_E, solid=True)
    if D.get('gems'):
        fo = metal(f"{tag}_Foil", D['foil'], coll, emp, foil('Silver'), ext=FOIL_Z - 0.002, bev=0.002, z=0.0, solid=False)
        fo["whole"] = True                          # one plate for both faces: not copied to the back
        for i, g in enumerate(D['gems']):
            stone_mesh(f"{tag}_Stone_{i}", g['tris'], coll, emp, jewel(STONES[tag][g['tone']]))
    return [tuple(p) for p in D['pocket']]


def _cbadge(tag):
    def f(coll, emp, M):
        return cloisonne_badge(tag, coll, emp, M)
    f.__name__ = "c_" + tag.lower()
    return f


# Later the same day the user asked for the octagon gem badges back ("the gem badges we had before were
# good"): Uncommon and up were octagon crystals again (octagon_badge, tiers 2-5, in the jewel tones), the
# Common badges cloisonne.  The cloisonne gems in badge_cells.json are kept but not built.
OCTAGON = {"Beta", "Packs100", "GemMint", "Packs1000", "Collector"}


# ================================================================ plain octagons (since 2026-12-06, evening)
# The user sent their reference renders again ("i want the badges to look like this, way better materials")
# and chose: all eight badges octagons, each a single piece with nothing set round it, rarity in the
# material and the cut; icons only.  Then, with a holographic coin as the reference, "look at the grey
# here and the nice rainbow shine effect, i want that": the Common badges are holographic silver
# (KB_Holo: the web viewer gives it its rainbow) with the icon engraved; Uncommon and up are glass in
# their jewel tone with the icon raised in the same glass, frosted.  The rarer, the more rows of crown
# facets: Uncommon 1, Rare 2, Mythic 3, Legendary 4.
PLAIN_T = {'girdle': 0.05, 'table': 0.6, 'top': 0.2}      # girdle height, table apothem, table height (each face)
ENGRAVE = 0.035                                            # how deep the icon is cut into the metal
RELIEF = 0.028                                             # how far the icon stands proud of the glass
ROWS = {2: 1, 3: 2, 4: 3, 5: 4}


def holo():
    return principled("KB_Holo", "#d5d8df", metallic=1.0, rough=0.12)


def frost(stone):
    """The raised icon on a glass badge: the same glass, its top frosted (the viewer dresses it)."""
    m = principled(f"KB_Crystal_{stone}_Frost", GEM_HEX[stone], rough=0.25, ior=1.6)
    b = m.node_tree.nodes.get("Principled BSDF")
    if b and 'Transmission Weight' in b.inputs:
        b.inputs['Transmission Weight'].default_value = 1.0
    return m


def bake(ob):
    """Apply the object's modifiers into its mesh (so the back's copy carries them, cutters and all)."""
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    old = ob.data
    ob.modifiers.clear()
    ob.data = me
    if old.users == 0:
        bpy.data.meshes.remove(old)
    return ob


def crisp(ob, sharp_deg):
    """Clean, sharp topology for the icons ("fix the edges of the engraved stuff, sharpen, and flatten surfaces"):
    welded, no slivers, coplanar triangles merged, every flat region exactly flat, and no normals bent by a rim
    (those streak across the long triangles of a fill); edges sharper than sharp_deg stay sharp."""
    import bmesh
    me = ob.data
    if 'custom_normal' in me.attributes:
        me.attributes.remove(me.attributes['custom_normal'])
    elif hasattr(me, 'free_normals_split'):
        me.free_normals_split()
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-6)
    bmesh.ops.dissolve_limit(bm, angle_limit=radians(0.5), verts=bm.verts, edges=bm.edges, delimit={'MATERIAL'})
    bm.normal_update()
    for f in bm.faces:                              # flat faces (table, floor, cap): every corner at one height
        if abs(f.normal.z) > 0.9995:
            z = sum(v.co.z for v in f.verts) / len(f.verts)
            for v in f.verts:
                v.co.z = z
    bm.to_mesh(me)
    bm.free()
    me.shade_smooth()
    me.set_sharp_from_angle(angle=radians(sharp_deg))
    return ob


def shrunk(loops, d):
    """Every outline moved inward by d (holes grow), so a part bevelled by d comes back to the outline."""
    return [offset(ccw(L), d if h else -d) for L, h in zip(loops, holes_of(loops))]


# ================================================================ faceted icons (2026-12-07)
# "the material of the icons are kind of bland"; offered a sharp ridge down each stroke so they flash as the badge
# moves, the user said "Yes, faceted icons".  The icons are filled shapes, so each becomes a roof: its height is its
# distance from the outline (z = s * d).  That rises in flat facets from every straight edge and in shallow cones
# round every curve, and the facets meet in crisp ridges down the middle of each part and in hips running out to its
# corners: the star is a five-pointed pyramid, the gem's pieces small pyramids, the flame a ridged drop.  The glass
# icons stand on a low upright wall under their roof; on the holographic badges the same roof is cut into the metal
# upside down, a V-groove as in bright-cut engraving.  Every icon peaks at FACET_H, its facets no steeper than FACET_S.
# Built at 0.065 / 0.55 first; the user: "do the effect way less, like 70% less", so 0.3 of that.
FACET_H = 0.02          # the roof's peak above its walls
FACET_S = 0.165         # its steepest slope (rise over run, about 9 degrees): the thinnest icons reach it
FACET_WALL = 0.01       # raised icons: the upright wall under the roof
FACET_LIP = ENGRAVE     # engraved icons: the upright wall round the cut, as deep as the flat cut was (its shadow
                        # outlines the icon), before the V falls away (at 0.005 the icons went faint on a bright tilt)
FACET_STEP = 0.004      # spacing of the samples along the outline


def facet_roof(loops, step=FACET_STEP):
    """The icon's roof over loops (even-odd, nested loops are holes).  Returns (P, Z, T, B, rims): P the 2D points,
    Z their heights (s * the exact distance to the outline), T the roof's triangles (counter-clockwise from above),
    B a plain triangulation of the outline alone (for a flat cap), rims the outline loops as index lists, each with
    the icon on its left.  The roof's points are the outline's samples plus its medial axis (the circumcentres of the
    outline's Delaunay triangles that fall inside it: the centres of the largest circles that fit); its edges are
    then flipped wherever that fits z = s * d better, so they run along the ridges and hips instead of across them."""
    import numpy as np
    ins, dist, _ = _segments(loops)
    pts, edges, rims = [], [], []
    for L, hole in zip(loops, holes_of(loops)):
        L = ccw(L)
        if hole:
            L = L[::-1]
        rim = []
        for i, a in enumerate(L):
            b = L[(i + 1) % len(L)]
            n = max(1, int(np.ceil(hypot(b[0] - a[0], b[1] - a[1]) / step)))
            for t in range(n):
                rim.append(len(pts))
                pts.append((a[0] + (b[0] - a[0]) * t / n, a[1] + (b[1] - a[1]) * t / n))
        edges += [(rim[i], rim[(i + 1) % len(rim)]) for i in range(len(rim))]
        rims.append(rim)
    nb = len(pts)

    def cdt(P):
        vo, _eo, fo, *_ = delaunay_2d_cdt([Vector(p) for p in P], edges, [], 0, 1e-9)
        assert len(vo) == len(P), "the triangulation added or merged points"
        T = np.array([f for f in fo if len(f) == 3], dtype=np.int64)
        A = np.asarray(P, float)
        a, b, c = A[T[:, 0]], A[T[:, 1]], A[T[:, 2]]
        cross = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0])
        keep = ins((a + b + c) / 3) & (np.abs(cross) > 1e-12)
        T = T[keep]
        T[cross[keep] < 0] = T[cross[keep] < 0][:, [0, 2, 1]]           # all counter-clockwise
        return A, T
    A, B = cdt(pts)
    a, b, c = A[B[:, 0]], A[B[:, 1]], A[B[:, 2]]
    den = 2 * (a[:, 0] * (b[:, 1] - c[:, 1]) + b[:, 0] * (c[:, 1] - a[:, 1]) + c[:, 0] * (a[:, 1] - b[:, 1]))
    sa, sb, sc = (a * a).sum(1), (b * b).sum(1), (c * c).sum(1)
    M = np.c_[(sa * (b[:, 1] - c[:, 1]) + sb * (c[:, 1] - a[:, 1]) + sc * (a[:, 1] - b[:, 1])) / den,
              (sa * (c[:, 0] - b[:, 0]) + sb * (a[:, 0] - c[:, 0]) + sc * (b[:, 0] - a[:, 0])) / den]
    M = M[np.isfinite(M).all(1)]
    M = M[ins(M)]
    dM = dist(M)
    M, dM = M[dM > 0.35 * step], dM[dM > 0.35 * step]
    best = {}                                       # one point per half-step cell: the one deepest in the icon
    for p, d in zip(M, dM):
        k = (int(np.floor(p[0] / (0.5 * step))), int(np.floor(p[1] / (0.5 * step))))
        if k not in best or d > best[k][1]:
            best[k] = (p, d)
    P, T = cdt(pts + [tuple(p) for p, _ in best.values()])
    d = np.r_[np.zeros(nb), dist(P[nb:])]
    s = min(FACET_S, FACET_H / max(d.max(), 1e-9))
    Z = s * d

    sag = {}

    def err(i, j):                                  # how far the straight edge i-j sags under the true roof
        k = (min(i, j), max(i, j))
        if k not in sag:
            t = np.array([0.25, 0.5, 0.75])[:, None]
            Q = P[i] * (1 - t) + P[j] * t
            sag[k] = np.abs(s * dist(Q) - (Z[i] * (1 - t[:, 0]) + Z[j] * t[:, 0])).sum()
        return sag[k]

    def orient(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    outline = {(min(i, j), max(i, j)) for i, j in edges}
    T = [list(t) for t in T]
    for _sweep in range(40):
        opp = {}
        for ti, (i, j, k) in enumerate(T):
            for u, v, w in ((i, j, k), (j, k, i), (k, i, j)):
                opp.setdefault((min(u, v), max(u, v)), []).append((ti, w))
        done, flips = set(), 0
        for e, sides in opp.items():
            if len(sides) != 2 or e in outline:
                continue
            (t1, c1), (t2, c2) = sides
            if t1 in done or t2 in done:
                continue
            u, v = e
            pu, pv, p1, p2 = P[u], P[v], P[c1], P[c2]
            if orient(p1, p2, pu) * orient(p1, p2, pv) >= -1e-14:       # not a convex quad: no flip
                continue
            if err(c1, c2) < err(u, v) - 1e-7:
                # the quad's corners counter-clockwise: u, then whichever opposite corner lies to the right of u-v
                r, l = (c1, c2) if orient(pu, pv, p1) < 0 else (c2, c1)
                T[t1], T[t2] = [u, r, l], [r, v, l]
                done.update((t1, t2))
                flips += 1
        if not flips:
            break
    return P, Z, np.array(T, dtype=np.int64), B, rims


def facet_solid(name, loops, coll, emp, mat, z_rim, z_cap, sign=1.0):
    """A closed solid with the icon's faceted roof on one face and a flat cap on the other: the roof's rim at z_rim, its
    ridges at z_rim + sign * (their height), the cap at z_cap; upright walls round every outline between them."""
    import bmesh
    P, Z, T, B, rims = facet_roof(loops)
    n = len(P)
    co = [(x, y, z_rim + sign * z) for (x, y), z in zip(P, Z)]
    co += [(x, y, z_cap) for x, y in P]
    faces = [list(t) for t in T] + [[n + int(i) for i in t] for t in B]
    for rim in rims:
        for i in range(len(rim)):
            u, v = rim[i], rim[(i + 1) % len(rim)]
            faces.append([u, n + u, n + v, v])
    me = bpy.data.meshes.new(name)
    me.from_pydata(co, [], faces)
    me.validate()
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-7)
    loose = [v for v in bm.verts if not v.link_faces]
    bmesh.ops.delete(bm, geom=loose, context='VERTS')
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    return new_obj(name, me, coll, emp)


def sharpen_facets(ob, mat_name, deg=6.0):
    """Mark the creases between the faceted faces of material mat_name sharp from deg up: the ridges and hips stay crisp
    (the shallowest meet at about 11 degrees) while the cones round the curves, a few degrees a step, stay smooth."""
    import bmesh
    me = ob.data
    idx = [i for i, m in enumerate(me.materials) if m and m.name == mat_name]
    bm = bmesh.new()
    bm.from_mesh(me)
    for e in bm.edges:
        if len(e.link_faces) == 2 and all(f.material_index in idx for f in e.link_faces):
            if e.calc_face_angle(0.0) > radians(deg):
                e.smooth = False
    bm.to_mesh(me)
    bm.free()
    return ob


# ================================================================ the metal ring and its levels (2026-12-07)
# The user, pointing at the frame round the old octagon gem: "Let's bring back the metal ring. Maybe we can
# have levels. So like bronze is the lowest level, iron is the second level, and then gold is like the final
# level. Make it all nice, shiny metals."  Every badge now sits in a polished octagonal ring. Its outside is
# the same octagon as before (OUT), so the case's pockets still fit; the stone or holo plate shrinks to fit
# inside it, its girdle tucked under the ring's lip.  The ring's metal is the badge's level, by default from
# its rarity; the viewer can set any badge to any level (data.badges[name].level).
LEVEL_OF_TIER = {1: 'Bronze', 2: 'Iron', 3: 'Iron', 4: 'Gold', 5: 'Gold'}
LEVEL_HEX = {'Bronze': '#cf8f5a', 'Iron': '#8f979f', 'Gold': '#ffd27a'}   # Blender only: the viewer sets the real ones
# then "make the surrounding ring smaller and less noticeable": a fine rim, a third of the first one's width, its
# top barely above the girdle it holds, so the stone fills the badge again
BEZEL_IN = 0.92                 # apothem of the ring's inner wall (the outside stays OUT)
# then "make the gold ring a little more attractive": a flat-topped band shows one even reflection, so the ring
# read as a painted line.  Its top is now domed (half-round wire, as on a real bezel): a bright highlight runs
# along its crest and falls off into the deeper metal on both sides.  Section: a stadium, its flat walls joining
# the domes without a crease; one row of 12 facets per dome, shaded smooth.
DOME_BASE, DOME_H, DOME_N = 0.052, 0.018, 12


def _bezel_section():
    c, w = (OUT + BEZEL_IN) / 2, (OUT - BEZEL_IN) / 2
    pts = []
    for i in range(DOME_N + 1):                     # underside, inner edge to outer
        t = pi + pi * i / DOME_N
        pts.append((c + w * cos(t), -DOME_BASE + DOME_H * sin(t)))
    for i in range(DOME_N + 1):                     # top, outer edge to inner
        t = pi * i / DOME_N
        pts.append((c + w * cos(t), DOME_BASE + DOME_H * sin(t)))
    return pts


BEZEL = _bezel_section()        # (apothem, z), counter-clockwise round the section


def ring_mat(level):
    return principled(f"KB_Ring_{level}", LEVEL_HEX[level], metallic=1.0, rough=0.1)


def bezel_ring(name, profile, coll, emp, mat, bevel=0.003, angle=30.0):
    """An octagonal ring, both faces in one piece: the closed (apothem, z) section swept round the octagon,
    every band eight flat facets; its edges softly rounded by an angle-limited bevel."""
    n, P = 8, len(profile)
    co = [(x, y, z) for ap, z in profile for x, y in octa(ap)]
    faces = []
    for r in range(P):
        r2 = (r + 1) % P
        for k in range(n):
            k2 = (k + 1) % n
            faces.append([r * n + k, r * n + k2, r2 * n + k2, r2 * n + k])
    me = bpy.data.meshes.new(name)
    me.from_pydata(co, [], faces)
    me.validate()
    me.materials.append(mat)
    me.shade_smooth()
    ob = new_obj(name, me, coll, emp)
    ob["whole"] = True                              # already two-sided: not copied to the back
    mod = ob.modifiers.new("Bevel", 'BEVEL')
    mod.width = bevel
    mod.segments = 3
    mod.limit_method = 'ANGLE'
    mod.angle_limit = radians(angle)
    mod.harden_normals = True
    return ob


# ================================================================ corner guards (2026-12-07)
# Shown six ways the ring could reach onto the stone, the user chose the corner guards: "I like the corner guards,
# lets do that for some".  On the rarer badges the ring folds over the stone's four diagonal sides as metal plates,
# like the corners of a graded slab.  Each plate rises out of the ring, follows the crown's facets inward and ends in a
# rounded lip, short of the table, so the icon stays clear.  It is the ring's own metal (the badge's level), and the
# case's pockets still fit: nothing reaches past the ring.  Then "corner guards thicker and little less wide": 0.024
# thick (was 0.014), and they reach in to 0.8 (they stopped on a facet edge near 0.74, two rows deep on some).  Then
# "thicker, more outbold": 0.045 thick, and each runs out over the ring to the badge's edge, a solid cap on the
# frame's corner standing proud of it (the ring shows only along the four straight sides).
GUARDED = {"GemMint", "Packs1000", "Collector"}      # Rare and up
GUARD_IN = 0.8                      # the apothem where a guard ends on the crown (the ring's inside is 0.92, the table 0.6)
GUARD_OUT = OUT - 0.002             # its outer edge: over the ring, just inside the outline (the pockets still fit)
GUARD_T, GUARD_SINK = 0.045, 0.006  # its thickness over the crown, and how far it is sunk into it (no seam)


def crown_z(rings, a):
    """Height of a step cut's crown at apothem a.  rings: [(apothem, z), ...] from the girdle up, apothems falling."""
    top = rings[1:]
    if a >= top[0][0]:
        return top[0][1]
    for (a0, z0), (a1, z1) in zip(top, top[1:]):
        if a1 <= a <= a0:
            return z0 + (z1 - z0) * (a0 - a) / (a0 - a1)
    return top[-1][1]


def corner_guards(name, rings, coll, emp, mat, bevel=0.006, angle=30.0):
    """Metal plates over the four diagonal sides of the crown cut by `rings`: one closed (apothem, z) section, laid
    on the crown and swept along each diagonal side, its ends on the octagon's corner lines (as the facets' are)."""
    import bmesh
    a_out = GUARD_OUT                                   # its outer end, over the ring
    a_in = GUARD_IN
    aps = [a_out] + sorted({a for a, _ in rings[1:] if a_in < a < a_out}, reverse=True) + [a_in]
    under = [(a, crown_z(rings, a) - GUARD_SINK) for a in aps]           # outer to inner
    over = [(a, crown_z(rings, a) + GUARD_T) for a in aps]
    zc, r = crown_z(rings, a_in) + (GUARD_T - GUARD_SINK) / 2, (GUARD_T + GUARD_SINK) / 2
    lip = [(a_in - r * sin(t), zc + r * cos(t)) for t in (pi * i / 6 for i in range(1, 6))]   # round the inner edge
    section = under[::-1] + over + lip                  # counter-clockwise, as BEZEL
    P = len(section)
    co, faces = [], []
    for k in (0, 2, 4, 6):                              # side k runs from corner k to k + 1: these four are diagonal
        b = len(co)
        for ap, z in section:
            c = octa(ap)
            co += [(c[k][0], c[k][1], z), (c[k + 1][0], c[k + 1][1], z)]
        for i in range(P):
            j = (i + 1) % P
            faces.append([b + 2 * i, b + 2 * i + 1, b + 2 * j + 1, b + 2 * j])
        faces.append([b + 2 * i for i in range(P)][::-1])
        faces.append([b + 2 * i + 1 for i in range(P)])
    me = bpy.data.meshes.new(name)
    me.from_pydata(co, [], faces)
    me.validate()
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    me.shade_smooth()
    ob = new_obj(name, me, coll, emp)                   # not 'whole': add_back turns a copy onto the back's crown
    mod = ob.modifiers.new("Bevel", 'BEVEL')
    mod.width = bevel
    mod.segments = 3
    mod.limit_method = 'ANGLE'
    mod.angle_limit = radians(angle)
    mod.harden_normals = True
    return ob


def plain_badge(tag, coll, emp, M):
    S = SPEC[tag]
    tier = S['tier']
    a_t, z_t, z_g = PLAIN_T['table'], PLAIN_T['top'], PLAIN_T['girdle']
    emblem = fit_round(S['emblem'](), ICON_R * a_t)
    ring = bezel_ring(f"{tag}_Ring", BEZEL, coll, emp, ring_mat(LEVEL_OF_TIER[tier]))
    a_c = BEZEL_IN - CLEAR                          # the girdle, just inside the ring
    if tier == 1:                                   # holographic silver, the icon engraved
        mat = holo()
        body = step_cut(f"{tag}_Body", [(a_c, 0.0), (a_c, z_g), (a_t, z_t)], coll, emp, [mat], [0, 0], bevel=0.008)
        # the cutter: upright walls and a sharp lip, then the faceted roof upside down (a V-groove, deepest down the
        # middle of each part).  The cut takes the cutter's satin finish, so the icon reads against the polished table
        cutter = facet_solid(f"{tag}_Cutter", emblem, coll, emp, satin('Silver'), z_t - FACET_LIP, z_t + 0.05, sign=-1.0)
        cutter.hide_render = cutter.hide_viewport = True
        mod = body.modifiers.new("Engrave", 'BOOLEAN')
        mod.operation, mod.solver, mod.object = 'DIFFERENCE', 'EXACT', cutter
        mod.material_mode = 'TRANSFER'
        bake(body)
        bpy.data.objects.remove(cutter)
        crisp(body, 25)                             # flat planes, smooth only along the icon's curves
        sharpen_facets(body, satin('Silver').name)  # and the V's ridges and hips crisp
    else:                                           # glass, foil-backed, the icon raised in frosted glass
        stone = S['stone']
        rows = ROWS[tier]
        rings = [(a_c, Z_FOIL), (a_c, z_g)]
        for i in range(1, rows + 1):                # outer rows steep, inner ones shallow
            u = i / rows
            rings.append((a_c - (a_c - a_t) * u, z_g + (z_t - z_g) * sin(u * pi / 2)))
        step_cut(f"{tag}_Crystal", rings, coll, emp, [crystal(stone)], [0] * len(rings), bevel=0.006)
        if tag in GUARDED:
            corner_guards(f"{tag}_Guards", rings, coll, emp, ring.data.materials[0])
        plate = step_cut(f"{tag}_Foil", [(a_c - 0.004, -Z_FOIL), (a_c - 0.004, Z_FOIL)], coll, emp,
                         [foil('Silver')], [0], bevel=0)
        plate["whole"] = True                       # one plate for both faces: not copied to the back
        # the icon in the same glass: a low upright wall, its foot sunk into the stone (no seam where it rises),
        # under the faceted roof
        em = facet_solid(f"{tag}_Emblem", emblem, coll, emp, frost(stone), z_t + FACET_WALL, z_t - 0.02)
        crisp(em, 30)                               # coplanar triangles merged into whole facets
        sharpen_facets(em, frost(stone).name)       # ridges and hips crisp, the cones round the curves smooth
    return offset(octa(OUT), -0.012)


def _pbadge(tag):
    def f(coll, emp, M):
        return plain_badge(tag, coll, emp, M)
    f.__name__ = "p_" + tag.lower()
    return f


LAYOUT = [(t, _pbadge(t), 1.0) for t in
          ("Member", "Beta", "FirstPack", "GemMint", "Packs10", "Packs100", "Packs1000", "Collector")]
BACK_MIRRORED = set()
