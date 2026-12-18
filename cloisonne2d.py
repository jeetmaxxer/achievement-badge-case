"""Cloisonne badge layout: the icon's own outline is the badge.  Each icon part becomes an enamel cell
with a tone (0 mid, 1 light, 2 dark of the badge's hue); the icon's narrow cuts and a frame grown round it
are polished metal; wide holes go right through.  Some holes become a lighter cell instead (ISLAND).
The badges in GEMS get faceted stones (facets.cut2) on a silver foil instead of flat enamel.
usage: python cloisonne2d.py picks.json badge_cells.json preview.png"""
import json, sys
from shapely.geometry import Polygon, MultiPolygon, Point, box
from shapely.ops import unary_union
from shapely import affinity
from PIL import Image, ImageDraw

OUT, W, CLOSE = 0.075, 0.045, 0.05      # frame beyond the icon, rim reach into a cell, gap closing
SIZE = 1.86                              # the badge's longer side (the octagons were 1.92 across)
BEV, BEV_E, UNDER = 0.045, 0.004, 0.02      # metal / enamel edge rounding, enamel under the metal
MIN_HOLE = 0.05                          # openings smaller than this fill with metal
ISLAND_GAP = 0.10                        # a hole made into a cell: its inset (becomes the divider)


def geom(loops):
    g = None
    for L in loops:
        p = Polygon(L).buffer(0)
        g = p if g is None else g.symmetric_difference(p)
    return g


def parts(g):
    return sorted(list(g.geoms) if isinstance(g, MultiPolygon) else [g], key=lambda p: (-p.centroid.y, p.centroid.x))


def hypot2(a, b):
    return (a.x - b.x) ** 2 + (a.y - b.y) ** 2


def star_points(g):
    """The star split into its five points along the rays through its inner corners."""
    from math import cos, sin, radians
    c = g.centroid
    out = []
    for k in range(5):
        a0, a1 = radians(54 + 72 * k), radians(126 + 72 * k)     # inner corners either side of a tip
        am = (a0 + a1) / 2
        wedge = Polygon([(c.x, c.y)] + [(c.x + 5 * cos(a), c.y + 5 * sin(a)) for a in (a0, am, a1)])
        out.append(g.intersection(wedge))
    return out


LIGHT = (-0.507, 0.862)          # the light comes from the upper left


def tones_for(tag, ps):
    if tag == 'Member':           # the star's points: facing the light light, facing away dark
        out = []
        for p in ps:
            c = p.centroid
            x, y = c.x, c.y
            r = (x * x + y * y) ** 0.5 or 1
            d = (x * LIGHT[0] + y * LIGHT[1]) / r
            out.append(1 if d > 0.5 else 2 if d < -0.5 else 0)
        return out
    if tag == 'FirstPack':         # the gift: lid and bow light on the left, mid on the right; body mid and dark
        lid_lo = sorted(p.bounds[1] for p in ps)[2]           # the lid's lower edge: the body's two halves sit lower
        return [(1 if p.centroid.x < 0 else 0) if p.centroid.y > lid_lo else (0 if p.centroid.x < 0 else 2) for p in ps]
    if tag == 'Packs10':           # the stack: top layer light, then mid, the bottom one dark
        order = sorted(range(len(ps)), key=lambda i: -ps[i].centroid.y)
        return [[1, 0, 2][order.index(i)] for i in range(len(ps))]
    if tag == 'GemMint':          # crown facets: middle light, sides mid; pavilion: left mid, right dark
        out = []
        for p in ps:
            x, y = p.centroid.x, p.centroid.y
            if y > 0.2:
                out.append(1 if abs(x) < 0.2 else 0)
            else:
                out.append(0 if x < 0 else 2)
        return out
    if tag == 'Collector':        # crown body mid, the band below it light
        return [0 if p.area == max(q.area for q in ps) else 1 for p in ps]
    return [0] * len(ps)


HULL = set()           # convex icons whose frame follows the hull (was the First Pack box: its lower corners left a notch)
GEMS = {'Beta', 'Packs100', 'GemMint', 'Packs1000', 'Collector'}    # Uncommon and up: faceted stones
GIRDLE_Z, MARKS, SLOPES = 0.10, [0.0, 0.06, 0.12], [0.75, 0.38]    # the crown: a steep row, a shallow one, a table
FOIL_Z = 0.02                    # the stones stand on a satin foil plate (from -FOIL_Z to FOIL_Z: both faces)
ISLAND = {'Beta': 1, 'Packs100': 1}     # the gear's bore and the flame's core: lighter cells, not holes
BAND_GAP, BAND_R = 0.035, 0.08          # the crown's band: its gap under the crown, its corner radius


def layout(tag, loops):
    g = geom(loops)
    x0, y0, x1, y1 = g.bounds
    s = (SIZE - 2 * OUT) / max(x1 - x0, y1 - y0)
    g = affinity.affine_transform(g, [s, 0, 0, s, -(x0 + x1) / 2 * s, -(y0 + y1) / 2 * s])
    ps = parts(g)
    if tag == 'Member':
        ps = star_points(ps[0])
    if tag == 'Collector':                # the crown's band grows up to a divider's width under the crown
        body, band = ps
        x0b, y0b, x1b, _ = band.bounds
        top, r = body.bounds[1] - BAND_GAP, BAND_R
        ps = [body, box(x0b + r, y0b + r, x1b - r, top - r).buffer(r, quad_segs=8)]   # 8: the cut closes cleanly
    tones = tones_for(tag, ps)
    cells = [(p, t) for p, t in zip(ps, tones)]
    if tag in ISLAND:                     # the big hole in the middle becomes a lighter cell
        for p in list(ps):
            for r in p.interiors:
                h = Polygon(r)
                if h.area > 0.02:
                    cells.append((h.buffer(-ISLAND_GAP), ISLAND[tag]))
    allc = unary_union([c for c, _ in cells])
    outline = allc.convex_hull.buffer(OUT, quad_segs=12) if tag in HULL else allc.buffer(OUT + CLOSE).buffer(-CLOSE)
    if isinstance(outline, MultiPolygon):
        outline = max(outline.geoms, key=lambda p: p.area)
    # only big openings go right through (the trophy's handles); small gaps fill with metal
    print(tag, 'openings', [round(Polygon(r).area, 3) for r in outline.interiors])
    outline = Polygon(outline.exterior, [r for r in outline.interiors if Polygon(r).area > MIN_HOLE])
    enamel = [(c.buffer(-W), t) for c, t in cells]
    return outline, cells, enamel, s


def to_loops(g):
    polys = list(g.geoms) if isinstance(g, MultiPolygon) else [g]
    out = []
    for P in polys:
        if P.is_empty:
            continue
        out.append([(round(x, 5), round(y, 5)) for x, y in list(P.exterior.coords)[:-1]])
        out += [[(round(x, 5), round(y, 5)) for x, y in list(r.coords)[:-1]] for r in P.interiors]
    return out


if __name__ == '__main__':
    src = json.load(open(sys.argv[1]))
    res, tiles = {}, []
    PAL = [(140, 120, 255), (200, 190, 255), (80, 55, 200)]
    S = 360
    for tag in ['Member', 'Beta', 'FirstPack', 'GemMint', 'Packs10', 'Packs100', 'Packs1000', 'Collector']:
        outline, cells, enamel, s = layout(tag, src[tag])
        insets = unary_union([e for e, _ in enamel])
        frame = outline.difference(insets)                     # the metal: outer frame and the dividers
        tones = {}
        for c, t in cells:                                     # enamel tucks UNDER under the metal's edge
            tones.setdefault(t, []).append(c.buffer(-W + UNDER).intersection(outline))
        pocket = Polygon(outline.exterior).buffer(-0.012).simplify(0.002)
        gems = []
        if tag in GEMS:
            import shapely
            from facets import cut2
            for c, t in cells:
                G = c.buffer(-W + UNDER).intersection(outline)
                for P in (list(G.geoms) if hasattr(G, 'geoms') else [G]):
                    if P.is_empty or P.area < 1e-4:
                        continue
                    r = cut2(P, MARKS, GIRDLE_Z, SLOPES)
                    assert r, (tag, 'no cut')
                    top, k = r
                    from facets import solid
                    tris, n_rim = solid(top, FOIL_Z)
                    gems.append({'tone': t, 'tris': [[[round(v, 6) for v in p] for p in tr] for tr in tris],
                                 'n_top': len(top), 'k': round(k, 3)})
            foil = unary_union([c.buffer(-W + UNDER).intersection(outline) for c, _ in cells])
            print(tag, 'stones', len(gems), 'cut k', [g['k'] for g in gems])
        res[tag] = {'metal': to_loops(frame.buffer(-BEV, quad_segs=8).simplify(0.0012)),
                    'enamel': {} if gems else {str(t): to_loops(unary_union(g).buffer(-BEV_E, quad_segs=8).simplify(0.0012)) for t, g in tones.items()},
                    'gems': gems, 'foil': to_loops(foil.buffer(-0.004).simplify(0.002)) if gems else [],
                    'pocket': [(round(x, 5), round(y, 5)) for x, y in list(pocket.exterior.coords)[:-1]],
                    'card': to_loops(frame.simplify(0.003)), 'scale': s}
        im = Image.new('RGB', (S, S), (20, 16, 30))
        d = ImageDraw.Draw(im)
        T = lambda pts: [(S / 2 + x * S * 0.5, S / 2 - y * S * 0.5) for x, y in pts]
        def fill(g, col, hole=(190, 200, 212)):
            for P in (list(g.geoms) if isinstance(g, MultiPolygon) else [g]):
                if P.is_empty:
                    continue
                d.polygon(T(P.exterior.coords), fill=col)
                for r in P.interiors:
                    d.polygon(T(r.coords), fill=hole)
        fill(outline, (190, 200, 212), hole=(20, 16, 30))
        for e, t in enamel:
            fill(e, PAL[t])
        for gm in gems:
            for f in gm['tris'][:gm['n_top']]:
                (x0, y0, z0), (x1, y1, z1), (x2, y2, z2) = f[0], f[1], f[2]
                ux, uy, uz, vx, vy, vz = x1 - x0, y1 - y0, z1 - z0, x2 - x0, y2 - y0, z2 - z0
                nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
                ln = (nx * nx + ny * ny + nz * nz) ** 0.5 or 1
                sh = max(0.0, (nx * -0.45 + ny * 0.6 + abs(nz) * 0.66) / ln) * (1 if nz >= 0 else -1)
                base = PAL[gm['tone']]
                col = tuple(int(min(255, c * (0.45 + 0.75 * abs(sh)))) for c in base)
                d.polygon(T([(p[0], p[1]) for p in f]), fill=col)
        d.text((6, 4), f'{tag} {outline.bounds[2]-outline.bounds[0]:.2f}x{outline.bounds[3]-outline.bounds[1]:.2f} holes {len(outline.interiors)}', fill=(255, 255, 255))
        tiles.append(im)
        print(tag, 'cells', len(cells), 'tones', [t for _, t in cells], 'holes', len(outline.interiors),
              'min cell w', round(min(2 * c.area / max(c.length, 1e-9) for c, _ in cells), 3))
    sheet = Image.new('RGB', (4 * S, 2 * S))
    for i, im in enumerate(tiles):
        sheet.paste(im, ((i % 4) * S, (i // 4) * S))
    sheet.save(sys.argv[3])
    json.dump(res, open(sys.argv[2], 'w'))
