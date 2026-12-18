"""Pick the final icon per badge from the candidate outlines (svg2loops output) and compose the two that
need it for cloisonne: the gift's lid filled and split along its ribbon, the stack's layers thickened.
usage: python compose_icons.py icon_outlines.json badge_icons.json
(icon_outlines.json: the source icons as svg2loops.py writes them; more files may come before the last)"""
import json, sys
from shapely.geometry import Polygon, MultiPolygon, Point, box
from shapely.ops import unary_union
from shapely import affinity
sys.path.insert(0, '.')
from svg2loops import to_loops

C = {}
for path in sys.argv[1:-1]:
    C.update(json.load(open(path)))


def geom(loops):
    """even-odd loops -> shapely geometry"""
    g = None
    for L in loops:
        p = Polygon(L).buffer(0)
        g = p if g is None else g.symmetric_difference(p)
    return g


def gift():
    """Phosphor's gift has a hollow lid: as cloisonne that would be two slots right through the badge.
    Fill the lid and cut it like the body, along the ribbon, so the badge has six cells: two bow lobes,
    two lid halves, two body halves, with the ribbon running down the middle as a polished divider.
    The bow's loops are filled too (as rings they would leave only a hairline of enamel), each with a small
    eye that the frame fills with metal, so they still read as loops."""
    loops = C['ph__gift']
    outer = Polygon(loops[0]).buffer(0)
    lid_holes = [Polygon(L) for L in loops[1:3]]
    hx = min(h.bounds[0] for h in lid_holes if h.bounds[0] > 0)            # the ribbon's half-width (0.08)
    x0, y0, x1, y1 = outer.bounds
    over = outer.intersection(box(x0, y0, x0 + 0.05, y1))                    # the lid's overhang on the far left
    lid_lo, lid_hi = over.bounds[1], over.bounds[3]
    cut = 0.06                                                             # as wide as the stack's cuts
    ribbon = box(-hx, y0 - 1, hx, y1 + 1)
    g = outer.difference(ribbon)
    lid = g.intersection(box(x0 - 1, lid_lo, x1 + 1, lid_hi))
    body = g.intersection(box(x0 - 1, y0 - 1, x1 + 1, lid_lo - cut))
    bow = g.intersection(box(x0 - 1, lid_hi + cut, x1 + 1, y1 + 1))
    eyes = [Point(p.centroid.x, p.centroid.y).buffer(0.07, quad_segs=12) for p in bow.geoms]   # walls stay > 0.17
    return unary_union([lid, body, bow.difference(unary_union(eyes))])


def stack():
    """Phosphor's stack keeps its outline, but the cuts between the layers narrow from 0.27 to 0.06:
    the lower layers become enamel bands instead of thin lines in wide metal."""
    D = max((Polygon(L) for L in C['ph__stack']), key=lambda p: p.centroid.y)    # the top layer
    pitch = 0.4285                    # the source's layer pitch: the outline stays the same
    cut = 0.06
    L1, L2 = (affinity.translate(D, 0, -k * pitch) for k in (1, 2))
    return unary_union([D, L1.difference(D.buffer(cut, quad_segs=12)), L2.difference(L1.buffer(cut, quad_segs=12))])


R_OUT, R_IN = 0.07, 0.016      # corner radii, icon 2 units tall: outer corners well rounded, inner ones softened
                               # (R_IN stays under half the narrowest cut, so the cuts stay open)


# inner-corner radius per icon: under half that icon's narrowest cut, so its cuts stay open
R_IN_OF = {'Member': 0.06, 'FirstPack': 0.025, 'Packs10': 0.025, 'GemMint': 0.02,
           'Beta': 0.06, 'Packs100': 0.06, 'Packs1000': 0.06, 'Collector': 0.07}


def rounded(g, r_in=R_IN):
    """Every corner rounded: an opening (erode, grow) rounds the outer corners, a closing the inner ones."""
    g = g.buffer(r_in, quad_segs=12).buffer(-r_in, quad_segs=12)
    return g.buffer(-R_OUT, quad_segs=12).buffer(R_OUT, quad_segs=12)


SOURCES = {
    'Member':    ('ms__star', 'Material Symbols Rounded "star" (fill, weight 700), Apache-2.0'),
    'Beta':      ('ph__gear-six', 'Phosphor Icons "gear-six" (fill), MIT'),
    'FirstPack': (gift, 'Phosphor Icons "gift" (fill), MIT; lid filled and cut along the ribbon'),
    'Packs10':   (stack, 'Phosphor Icons "stack" (fill), MIT; the cuts between layers narrowed'),
    'Packs100':  ('ph__flame', 'Phosphor Icons "flame" (fill), MIT'),
    'Packs1000': ('ph__medal-military', 'Phosphor Icons "medal-military" (fill), MIT'),
    'GemMint':   ('ms__diamond', 'Material Symbols Rounded "diamond" (fill, weight 700), Apache-2.0'),
    'Collector': ('ms__crown', 'Material Symbols Rounded "crown" (fill, weight 700), Apache-2.0'),
}
out = {'_sources': {k: v[1] for k, v in SOURCES.items()}}
for tag, (src, _) in SOURCES.items():
    if callable(src):                                    # composed: centre and scale to 2 units
        g0 = src()
        bx0, by0, bx1, by1 = g0.bounds
        k = 2.0 / max(bx1 - bx0, by1 - by0)
        g0 = affinity.affine_transform(g0, [k, 0, 0, k, -(bx0 + bx1) / 2 * k, -(by0 + by1) / 2 * k])
    else:
        g0 = geom(C[src])
    g = rounded(g0, R_IN_OF[tag])
    n0, n = len(getattr(g0, 'geoms', [g0])), len(getattr(g, 'geoms', [g]))
    print(tag, 'area kept %.3f' % (g.area / g0.area), 'parts', n0, '->', n)
    assert n == n0, (tag, 'rounding merged or split parts')
    loops = to_loops(g)
    out[tag] = [[(round(x, 5), round(y, 5)) for x, y in L] for L in loops]
json.dump(out, open(sys.argv[-1], 'w'), indent=None)
print({k: len(v) for k, v in out.items() if not k.startswith('_')})
