"""Achievement badges: an original set of eight enamel pins in the same die-struck style as the
Kanto set, for a slab-opening site (member, beta tester, first pack, pack milestones, ...).

Not a standalone script: it is exec'd into the namespace of build_badges.py (build_case.py does
this when BADGE_SET = 'achievements'), so every helper there (cell, metal, gem, tube, offset,
G, RIM, ...) is in scope, and this file overrides LAYOUT and BACK_MIRRORED.

Material names drive the web viewer: KB_Gem_<Stone> become see-through gems, KB_Pearl and
KB_Onyx stay opaque enamel, KB_Silver / KB_Gold / KB_Bronze are the metals.
"""
import os
import math
from math import pi, cos, sin, radians, hypot, ceil

import bpy
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt, interpolate_bezier


# ================================================================ materials
GEM_HEX = {'Diamond': '#eef3ff', 'Ice': '#cfeeff', 'Aqua': '#3cc0ff', 'Sapphire': '#1f5bff',
           'Ruby': '#e0102a', 'Emerald': '#00a050', 'Peridot': '#93dc2c', 'Amethyst': '#a63de4',
           'Citrine': '#ffd51c', 'Topaz': '#ff6c14'}


def gemmat(stone):
    return enamel(f"KB_Gem_{stone}", GEM_HEX[stone], rough=0.05)


def pearl():
    return enamel("KB_Pearl", "#eee8dd", rough=0.12)


def onyx():
    return enamel("KB_Onyx", "#141218", rough=0.08)


_kanto_base_materials = base_materials


def base_materials():
    M = _kanto_base_materials()
    M['bronze'] = principled("KB_Bronze", "#c98d5c", metallic=1.0, rough=0.1 if CLEAN else 0.18,
                             wear='metal', tarnish="#5c3b22")
    return M


# ================================================================ 2D helpers
def circle(r, c=(0.0, 0.0), n=96):
    return reg(n, r, pi / 2, c)          # a point at the top: mirror-symmetric across x = 0


def rrect(hw, hd, r, c=(0.0, 0.0), seg=8):
    """Rounded rectangle (half sizes, corner radius), CCW."""
    pts = []
    for sx, sy, a0 in ((1, 1, 0.0), (-1, 1, pi / 2), (-1, -1, pi), (1, -1, 1.5 * pi)):
        cx, cy = c[0] + sx * (hw - r), c[1] + sy * (hd - r)
        for i in range(seg + 1):
            a = a0 + (pi / 2) * i / seg
            pts.append((cx + r * cos(a), cy + r * sin(a)))
    return pts


def rot(poly, a, c=(0.0, 0.0)):
    ca, sa = cos(a), sin(a)
    return [(c[0] + (x - c[0]) * ca - (y - c[1]) * sa, c[1] + (x - c[0]) * sa + (y - c[1]) * ca)
            for x, y in poly]


def move(poly, dx, dy):
    return [(x + dx, y + dy) for x, y in poly]


def star(n, ro, ri, c=(0.0, 0.0), a0=pi / 2):
    return [polar(ro if k % 2 == 0 else ri, a0 + pi * k / n, c) for k in range(2 * n)]


def sparkle(r, c=(0.0, 0.0), squash=0.8, p=2.4, n=96):
    """Four-point sparkle with curved, pinched sides."""
    pts = []
    for i in range(n):
        t = pi / 2 + 2 * pi * i / n
        ct, st = cos(t), sin(t)
        pts.append((c[0] + r * squash * math.copysign(abs(ct) ** p, ct),
                    c[1] + r * math.copysign(abs(st) ** p, st)))
    return pts


def fillet(corners, radii, n=8):
    """Polygon through `corners` with each corner rounded (quadratic) over length radii[i]."""
    out = []
    m = len(corners)
    for i, (c, r) in enumerate(zip(corners, radii)):
        if r <= 0:
            out.append(tuple(c))
            continue
        C = Vector(c)
        a = C + (Vector(corners[i - 1]) - C).normalized() * r
        b = C + (Vector(corners[(i + 1) % m]) - C).normalized() * r
        out += qbez(tuple(a), tuple(c), tuple(b), n)
        out.append(tuple(b))
    return clean(out)


def pwl(pts):
    """Piecewise-linear function y(x) through (x, y) points sorted by x (held flat outside)."""
    def f(x):
        if x <= pts[0][0]:
            return pts[0][1]
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            if x <= x1:
                return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
        return pts[-1][1]
    f.breaks = [p[0] for p in pts]
    return f


def vspan(poly, x):
    """(lowest, highest) y where the vertical line at x crosses the polygon."""
    ys = []
    for i in range(len(poly)):
        (x0, y0), (x1, y1) = poly[i - 1], poly[i]
        if (x0 <= x < x1) or (x1 <= x < x0):
            ys.append(y0 + (y1 - y0) * (x - x0) / (x1 - x0))
    return (min(ys), max(ys)) if len(ys) >= 2 else None


def carve(poly, lo=None, hi=None, x0=-9.0, x1=9.0, step=0.006):
    """The part of an x-monotone polygon between the curves y = lo(x) and y = hi(x),
    restricted to x0 < x < x1.  One piece (the valid x range must be contiguous)."""
    xs_p = [p[0] for p in poly]
    a, b = max(min(xs_p), x0), min(max(xs_p), x1)
    n = max(2, int(ceil((b - a) / step)))
    xs = {a + (b - a) * i / n for i in range(n + 1)}
    xs |= {x for x in xs_p if a < x < b}
    for f in (lo, hi):
        xs |= {x for x in getattr(f, 'breaks', ()) if a < x < b}
    eps = 1e-7

    def span(x):
        s = vspan(poly, min(max(x, a + eps), b - eps))
        if s is None:
            return None
        y0, y1 = s
        if lo:
            y0 = max(y0, lo(x))
        if hi:
            y1 = min(y1, hi(x))
        return y0, y1
    rows, prev = [], None
    for x in sorted(xs):
        s = span(x)
        ok = s is not None and s[1] - s[0] > 1e-6
        if prev is not None and ok != prev[1]:
            # the region opens or closes between two samples: find where, exactly
            u, v = prev[0], x
            for _ in range(40):
                mid = 0.5 * (u + v)
                sm = span(mid)
                okm = sm is not None and sm[1] - sm[0] > 1e-6
                if okm == prev[1]:
                    u = mid
                else:
                    v = mid
            xe = v if ok else u
            se = span(xe)
            if se is not None:
                ym = 0.5 * (se[0] + se[1])
                rows.append((xe, ym, ym))
        if ok:
            rows.append((x, s[0], s[1]))
        prev = (x, ok)
    rows.sort()
    return clean([(x, y0) for x, y0, _ in rows] + [(x, y1) for x, _, y1 in reversed(rows)])


def union(polys, every=False):
    """Outline of the union of overlapping simple polygons: the largest boundary loop, or with
    every=True all of them (separate islands, and any holes the pieces close off)."""
    verts, faces = [], []
    for P in polys:
        P = ccw(clean(P))
        s = len(verts)
        verts += [Vector((x, y)) for x, y in P]
        faces.append(list(range(s, s + len(P))))
    vo, _eo, fo, *_ = delaunay_2d_cdt(verts, [], faces, 1, 1e-7)
    seen = {}
    for f in fo:
        for i in range(len(f)):
            e = (f[i], f[(i + 1) % len(f)])
            seen.setdefault(tuple(sorted(e)), []).append(e)
    nxt = {es[0][0]: es[0][1] for es in seen.values() if len(es) == 1}
    loops = []
    while nxt:
        s = next(iter(nxt))
        L, v = [s], nxt.pop(s)
        while v != s:
            L.append(v)
            v = nxt.pop(v)
        loops.append([(vo[i].x, vo[i].y) for i in L])
    if every:
        return [clean(L) for L in loops]
    return ccw(clean(max(loops, key=lambda L: abs(signed_area(L)))))


def margin(inner, outer):
    """Smallest gap between polygon `inner` and the boundary of `outer` (negative = sticks out)."""
    kd = kd_from([outer], 0.002)
    return min((1 if inside(outer, p) else -1) * kd.find((p[0], p[1], 0.0))[2] for p in inner)


# ================================================================ lettering
_FONT = os.path.join(os.path.dirname(bpy.app.binary_path),
                     "%d.%d" % bpy.app.version[:2], "datafiles", "fonts", "Inter.woff2")


def glyph_loops(text, height, c=(0.0, 0.0), bold=0.0, max_width=None, tracking=1.0, n=10):
    """Outlines of `text` set in Inter (OFL, ships with Blender), scaled to `height`
    (or narrower, to fit max_width) and centred on c.  bold thickens every stroke by 2 * bold.
    Returns (loops, is_hole) - counters of 0, 4, 6, 8, 9 ... are holes.
    Glyphs are often drawn as overlapping pieces (the foot and stem of a 1, the arms of a K);
    fonts fill those by winding, so the pieces are merged here before the even-odd metal fill."""
    font = bpy.data.fonts.load(_FONT, check_existing=True)
    cu = bpy.data.curves.new("_glyphs", 'FONT')
    cu.body = text
    cu.font = font
    cu.space_character = tracking
    ob = bpy.data.objects.new("_glyphs", cu)
    bpy.context.scene.collection.objects.link(ob)
    loops = []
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
            loops.append(clean(L))
        oe.to_curve_clear()
    finally:
        bpy.data.objects.remove(ob)
        bpy.data.curves.remove(cu)
    xs = [x for L in loops for x, _ in L]
    ys = [y for L in loops for _, y in L]
    bw, bh = max(xs) - min(xs), max(ys) - min(ys)
    s = height / bh
    if max_width:
        s = min(s, max_width / bw)
    mx, my = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2
    loops = [[(c[0] + (x - mx) * s, c[1] + (y - my) * s) for x, y in L] for L in loops]
    sign = signed_area(max(loops, key=lambda L: abs(signed_area(L)))) > 0
    outer = [L for L in loops if (signed_area(L) > 0) == sign]
    counters = [L for L in loops if (signed_area(L) > 0) != sign]
    loops = union(outer, every=True) + counters
    hole = [sum(inside(M, L[0]) for M in loops if M is not L) % 2 == 1 for L in loops]
    if bold:
        loops = [offset(L, -bold if h else bold) for L, h in zip(loops, hole)]
    return loops, hole


# ================================================================ badges
# FOIL: every back plate is silver, whatever the badge's metal.  The plate is sealed inside (the
# rim hides its edge, and the reverse is a copy of the front), so it is only ever seen through the
# stones - and, like the foil under real gems, silver keeps their colour true where gold would
# turn amethyst brown and ruby orange.
Z_RAISED = 0.104      # mid-height of raised metal details sitting in the enamel


def raised(name, loops, coll, emp, mat, ext=0.010, bev=0.010, z=Z_RAISED):
    return metal(name, loops, coll, emp, mat, ext=ext, bev=bev, z=z, solid=False)


def b_member(coll, emp, M):
    """A graded slab: pearl label with a ruby grade box, clear case window, sapphire card."""
    outline = rrect(0.58, 0.94, 0.12)
    y_cut = 0.50
    label = clip_halfplane(outline, (-1.0, y_cut), (1.0, y_cut))
    window = clip_halfplane(outline, (1.0, y_cut), (-1.0, y_cut))
    box = rrect(0.12, 0.12, 0.04, c=(0.37, 0.72))
    card = rrect(0.40, 0.56, 0.05, c=(0.0, -0.22))
    cells = []
    c = offset(label, -G / 2)
    h = offset(box, G / 2)
    cell("Member_Label", c, coll, emp, pearl(), holes=[h])
    cells += [c, h]
    c = offset(box, -G / 2)
    cell("Member_Grade", c, coll, emp, gemmat('Ruby'))
    cells.append(c)
    c = offset(window, -G / 2)
    h = offset(card, G / 2)
    cell("Member_Case", c, coll, emp, gemmat('Diamond'), holes=[h])
    cells += [c, h]
    c = offset(card, -G / 2)
    cell("Member_Card", c, coll, emp, gemmat('Sapphire'))
    cells.append(c)
    metal("Member_Frame", [offset(outline, RIM)] + cells, coll, emp, M['silver'])
    backplate("Member_Back", offset(outline, RIM - 0.012), coll, emp, M['silver'])
    # label lines and the sparkle on the card
    for i, (x0, x1, y) in enumerate(((-0.42, 0.06, 0.80), (-0.42, -0.08, 0.64))):
        tube(f"Member_Text_{i}", [(x0, y, 0.10), (x1, y, 0.10)], coll, emp, M['silver'], radius=0.022)
    raised("Member_Sparkle", [sparkle(0.25, (0.0, -0.22)), sparkle(0.095, (0.22, 0.12)),
                              sparkle(0.075, (-0.24, -0.58))], coll, emp, M['silver'])
    return offset(outline, POCKET)


def b_beta(coll, emp, M):
    """Lab flask: peridot liquid with diamond bubbles under clear glass, measuring ticks."""
    sh = (0.22, 0.30)                          # right shoulder
    corners = [(-0.80, -0.92), (0.80, -0.92), sh, (0.22, 0.74), (0.33, 0.74), (0.33, 0.92),
               (-0.33, 0.92), (-0.33, 0.74), (-0.22, 0.74), (-sh[0], sh[1])]
    radii = [0.16, 0.16, 0.18, 0.0, 0.0, 0.05, 0.05, 0.0, 0.0, 0.18]
    outline = fillet(corners, radii)
    glass = fillet([(-0.80, -0.92), (0.80, -0.92), sh, (0.22, 0.74), (-0.22, 0.74), (-sh[0], sh[1])],
                   [0.16, 0.16, 0.18, 0.0, 0.0, 0.18])
    wave = lambda x: -0.16 + 0.03 * cos(2 * pi * x / 0.55)
    liquid = carve(glass, hi=wave)
    air = carve(glass, lo=wave)
    bubbles = [circle(0.08, (0.20, -0.46), 48), circle(0.06, (-0.16, -0.66), 48),
               circle(0.05, (-0.03, -0.36), 48)]
    cells = []
    c = offset(liquid, -G / 2)
    hs = [offset(b, G / 2) for b in bubbles]
    cell("Beta_Liquid", c, coll, emp, gemmat('Peridot'), holes=hs)
    cells += [c] + hs
    for i, b in enumerate(bubbles):
        c = offset(b, -G / 2)
        cell(f"Beta_Bubble_{i}", c, coll, emp, gemmat('Diamond'), edge=0.03)
        cells.append(c)
    c = offset(air, -G / 2)
    cell("Beta_Glass", c, coll, emp, gemmat('Ice'))
    cells.append(c)
    metal("Beta_Frame", [offset(outline, RIM)] + cells, coll, emp, M['silver'])
    backplate("Beta_Back", offset(outline, RIM - 0.012), coll, emp, M['silver'])
    side = lambda y: 0.80 - 0.58 * (y + 0.92) / 1.22      # flask wall x at height y
    for i, (y, ln) in enumerate(((-0.70, 0.16), (-0.52, 0.10), (-0.34, 0.16))):
        x0 = -side(y) + 0.09
        tube(f"Beta_Tick_{i}", [(x0, y, 0.10), (x0 + ln, y, 0.10)], coll, emp, M['silver'], radius=0.02)
    return offset(outline, POCKET)


def b_first_pack(coll, emp, M):
    """A booster pack torn open, three cards fanned out of it; citrine star on amethyst foil."""
    PW = 0.70
    tear = pwl([(-PW + 0.175 * k, y) for k, y in
                enumerate((0.19, 0.12, 0.22, 0.14, 0.21, 0.14, 0.22, 0.12, 0.19))])
    teeth = pwl([(-PW + PW * k / 12, -0.96 if k % 2 else -0.92) for k in range(25)])
    pack_box = rrect(PW, 0.8, 0.001, c=(0.0, -0.3), seg=1)
    pack = carve(pack_box, lo=teeth, hi=tear)

    def cover(x):                         # the pack hides whatever is below its torn edge
        return tear(x) if -PW <= x <= PW else -9.0
    cover.breaks = tear.breaks
    card_c = rrect(0.30, 0.44, 0.05, c=(0.0, 0.46))
    card_l = rot(rrect(0.30, 0.44, 0.05), radians(15))
    card_l = move(card_l, -0.40, 0.30)
    card_r = [(-x, y) for x, y in reversed(card_l)]
    outline = union([pack, card_l, card_c, card_r])
    dy = -0.5 * (max(p[1] for p in outline) + min(p[1] for p in outline))
    sy = lambda P: move(P, 0.0, dy)

    vis_c = carve(card_c, lo=cover)
    vis_l = carve(card_l, lo=cover, x1=-0.30)
    vis_r = [(-x, y) for x, y in reversed(vis_l)]
    win_c = rrect(0.18, 0.15, 0.035, c=(0.0, 0.64))
    # side windows: slide the window around the card until it sits centred in the visible part
    best = None
    for i in range(41):
        for j in range(31):
            lx, ly = -0.22 + 0.006 * i, 0.04 + 0.006 * j
            w = move(rot(rrect(0.11, 0.13, 0.03, c=(lx, ly)), radians(15)), -0.40, 0.30)
            g = margin(w, vis_l)
            if best is None or g > best[0]:
                best = (g, w)
    win_l = best[1]
    win_r = [(-x, y) for x, y in reversed(win_l)]
    face = carve(pack_box, lo=pwl([(-1.0, -0.74), (1.0, -0.74)]), hi=tear)
    emblem = star(5, 0.25, 0.105, c=(0.0, -0.29))

    outline, vis_c, vis_l, vis_r, win_c, win_l, win_r, face, emblem = map(
        sy, (outline, vis_c, vis_l, vis_r, win_c, win_l, win_r, face, emblem))
    cells = []
    for nm, piece, win, stone in (("L", vis_l, win_l, 'Ruby'), ("C", vis_c, win_c, 'Sapphire'),
                                  ("R", vis_r, win_r, 'Emerald')):
        c = offset(piece, -G / 2)
        h = offset(win, G / 2)
        cell(f"FirstPack_Card_{nm}", c, coll, emp, pearl(), holes=[h])
        c2 = offset(win, -G / 2)
        cell(f"FirstPack_Art_{nm}", c2, coll, emp, gemmat(stone))
        cells += [c, h, c2]
    c = offset(face, -G / 2)
    h = offset(emblem, G / 2)
    cell("FirstPack_Foil", c, coll, emp, gemmat('Amethyst'), holes=[h])
    c2 = offset(emblem, -G / 2)
    cell("FirstPack_Star", c2, coll, emp, gemmat('Citrine'))
    cells += [c, h, c2]
    metal("FirstPack_Frame", [offset(outline, RIM)] + cells, coll, emp, M['gold'])
    backplate("FirstPack_Back", offset(outline, RIM - 0.012), coll, emp, M['silver'])   # see FOIL
    # the crimped seal along the bottom
    for i in range(9):
        x = -0.56 + 0.14 * i
        tube(f"FirstPack_Crimp_{i}", [(x, -0.90 + dy, FRAME_TOP - 0.006), (x, -0.79 + dy, FRAME_TOP - 0.006)],
             coll, emp, M['gold'], radius=0.018)
    emp["fit"] = {"window_margin": round(best[0], 3)}
    return offset(outline, POCKET)


def b_gem_mint(coll, emp, M):
    """A cut diamond: seven crown facets over four pavilion facets."""
    yt, yg, yb = 0.60, 0.16, -0.95
    dy = -0.5 * (yt + yb)
    yt, yg, yb = yt + dy, yg + dy, yb + dy
    top = [(-0.58, yt), (-0.19, yt), (0.19, yt), (0.58, yt)]
    gir = [(-1.0, yg), (-0.5, yg), (0.0, yg), (0.5, yg), (1.0, yg)]
    tip = (0.0, yb)
    outline = [top[0], gir[0], tip, gir[4], top[3]]
    zig = [gir[0], top[0], gir[1], top[1], gir[2], top[2], gir[3], top[3], gir[4]]
    tints = ['Ice', 'Diamond'] * 3 + ['Ice']
    cells = []
    for k in range(7):
        c = offset(list(zig[k:k + 3]), -G / 2)
        cell(f"GemMint_Crown_{k}", c, coll, emp, gemmat(tints[k]))
        cells.append(c)
    for k, stone in enumerate(('Aqua', 'Ice', 'Ice', 'Aqua')):
        c = offset([gir[k], gir[k + 1], tip], -G / 2)
        cell(f"GemMint_Pavilion_{k}", c, coll, emp, gemmat(stone))
        cells.append(c)
    metal("GemMint_Frame", [offset(outline, RIM)] + cells, coll, emp, M['silver'])
    backplate("GemMint_Back", offset(outline, RIM - 0.012), coll, emp, M['silver'])
    return offset(outline, POCKET)


def medal(tag, label, metal_key, stone, coll, emp, M):
    """Scalloped medal: a ring of 16 bezel-set stones around an onyx centre with a raised number."""
    mat = M[metal_key]
    rim = [polar(0.965 + 0.035 * cos(16 * t), t) for t in (pi / 2 + 2 * pi * i / 320 for i in range(320))]
    disc = circle(0.56)
    cells = [disc]
    cell(f"{tag}_Centre", disc, coll, emp, onyx())
    gm = gemmat(stone)
    for k in range(16):
        a = pi / 2 + 2 * pi * k / 16
        c = polar(0.745, a)
        outer = reg(12, 0.096, a, c)
        cells.append(outer)
        gem(f"{tag}_Stone_{k:02d}", outer, reg(12, 0.056, a, c), 0.095, 0.142, [gm] * 13, coll, emp)
    metal(f"{tag}_Frame", [rim] + cells, coll, emp, mat)
    backplate(f"{tag}_Back", offset(rim, -0.012), coll, emp, M['silver'])
    loops, _hole = glyph_loops(label, 0.40, bold=0.008, max_width=0.74)
    raised(f"{tag}_Number", loops, coll, emp, mat, ext=0.006, bev=0.016, z=0.1)   # domed strokes catch the light
    return offset(rim, POCKET - RIM)


def b_packs10(coll, emp, M):
    return medal("Packs10", "10", 'bronze', 'Topaz', coll, emp, M)


def b_packs100(coll, emp, M):
    return medal("Packs100", "100", 'silver', 'Sapphire', coll, emp, M)


def b_packs1000(coll, emp, M):
    return medal("Packs1000", "1K", 'gold', 'Emerald', coll, emp, M)


def b_collector(coll, emp, M):
    """Vault door: onyx ring with eight bolts, ruby centre behind a three-spoke handle."""
    mat = M['gold']
    rim = circle(0.97, n=128)
    ring_o, ring_i, core = circle(0.85), circle(0.61), circle(0.53)
    cell("Collector_Ring", ring_o, coll, emp, onyx(), holes=[ring_i])
    cell("Collector_Core", core, coll, emp, gemmat('Ruby'))
    metal("Collector_Frame", [rim, ring_o, ring_i, core], coll, emp, mat)
    backplate("Collector_Back", offset(rim, -0.012), coll, emp, M['silver'])
    raised("Collector_Bolts", [circle(0.055, polar(0.73, pi / 2 + k * pi / 4), 32) for k in range(8)],
           coll, emp, mat, ext=0.012, bev=0.012)
    z = 0.135
    ends = [polar(0.43, radians(a)) for a in (90, 210, 330)]
    for i, (x, y) in enumerate(ends):
        tube(f"Collector_Spoke_{i}", [(0.0, 0.0, z), (x, y, z)], coll, emp, mat, radius=0.026)
    raised("Collector_Handle", [circle(0.12, n=64)] + [circle(0.058, e, 32) for e in ends],
           coll, emp, mat, ext=0.02, bev=0.014, z=0.13)
    return offset(rim, POCKET - RIM)


LAYOUT = [
    ("Member", b_member, 0.95), ("Beta", b_beta, 1.0), ("FirstPack", b_first_pack, 1.0),
    ("GemMint", b_gem_mint, 0.9), ("Packs10", b_packs10, 1.0), ("Packs100", b_packs100, 1.0),
    ("Packs1000", b_packs1000, 1.0), ("Collector", b_collector, 1.0),
]
BACK_MIRRORED = set()       # every outline here is left/right symmetric: backs are turned copies
