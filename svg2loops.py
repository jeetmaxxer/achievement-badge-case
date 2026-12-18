"""Turn filled SVG icons (Phosphor / Tabler / Material Symbols) into even-odd loop lists for the badge
emblems: y up, centred on the box, the taller side 2 units.  Fill rule: nonzero unless the path says evenodd.
usage: python svg2loops.py <src dir> <out.json>"""
import json, os, re, sys
from fontTools.svgLib.path import parse_path
from fontTools.pens.basePen import BasePen
from shapely.geometry import LineString, Polygon, Point, MultiPolygon
from shapely.ops import unary_union, polygonize


class Flat(BasePen):
    def __init__(self, tol=0.004):
        super().__init__(None)
        self.loops, self.cur, self.tol = [], [], tol

    def _moveTo(self, p):
        self._flush(); self.cur = [p]

    def _lineTo(self, p):
        self.cur.append(p)

    def _curveToOne(self, p1, p2, p3):
        p0 = self.cur[-1]
        n = 24
        for i in range(1, n + 1):
            t = i / n; u = 1 - t
            self.cur.append((u**3*p0[0] + 3*u*u*t*p1[0] + 3*u*t*t*p2[0] + t**3*p3[0],
                             u**3*p0[1] + 3*u*u*t*p1[1] + 3*u*t*t*p2[1] + t**3*p3[1]))

    def _qCurveToOne(self, p1, p2):
        p0 = self.cur[-1]
        n = 20
        for i in range(1, n + 1):
            t = i / n; u = 1 - t
            self.cur.append((u*u*p0[0] + 2*u*t*p1[0] + t*t*p2[0], u*u*p0[1] + 2*u*t*p1[1] + t*t*p2[1]))

    def _closePath(self):
        self._flush()

    def _endPath(self):
        self._flush()

    def _flush(self):
        c = self.cur
        if len(c) >= 3:
            if c[0] == c[-1]:
                c = c[:-1]
            self.loops.append(c)
        self.cur = []


def winding(loops, x, y):
    w = 0
    for L in loops:
        for (x0, y0), (x1, y1) in zip(L, L[1:] + L[:1]):
            if y0 <= y < y1 and (x1 - x0) * (y - y0) - (x - x0) * (y1 - y0) > 0:
                w += 1
            elif y1 <= y < y0 and (x1 - x0) * (y - y0) - (x - x0) * (y1 - y0) < 0:
                w -= 1
    return w


def region(svg):
    """The filled region of every <path> (and <circle>/<rect>, rarely used here) in the icon."""
    shapes = []
    for m in re.finditer(r'<path\b[^>]*>', svg):
        tag = m.group(0)
        d = re.search(r'\bd="([^"]+)"', tag).group(1)
        if re.search(r'fill="none"', tag) or re.search(r'stroke="[^n]', tag) and 'fill=' not in tag:
            continue
        evenodd = 'evenodd' in tag
        pen = Flat()
        parse_path(d, pen)
        loops = pen.loops
        lines = [LineString(L + [L[0]]) for L in loops]
        faces = list(polygonize(unary_union(lines)))
        keep = []
        for f in faces:
            p = f.representative_point()
            w = winding(loops, p.x, p.y)
            if (w % 2 != 0) if evenodd else (w != 0):
                keep.append(f)
        if keep:
            shapes.append(unary_union(keep))
    return unary_union(shapes)


def to_loops(geom):
    polys = list(geom.geoms) if isinstance(geom, MultiPolygon) else [geom]
    out = []
    for P in polys:
        P = P.simplify(0.002 * max(P.bounds[2] - P.bounds[0], 1e-9), preserve_topology=True)
        out.append(list(P.exterior.coords)[:-1])
        out += [list(r.coords)[:-1] for r in P.interiors]
    return out


def normalise(geom):
    x0, y0, x1, y1 = geom.bounds
    s = 2.0 / max(x1 - x0, y1 - y0)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    from shapely import affinity
    return affinity.affine_transform(geom, [s, 0, 0, -s, -cx * s, cy * s])   # y up


if __name__ == '__main__':
    src, out = sys.argv[1], sys.argv[2]
    res = {}
    for f in sorted(os.listdir(src)):
        if f.endswith('.svg'):
            g = normalise(region(open(os.path.join(src, f), encoding='utf-8').read()))
            res[f[:-4]] = to_loops(g)
            print(f, len(res[f[:-4]]), 'loops', sum(len(L) for L in res[f[:-4]]), 'pts')
    json.dump(res, open(out, 'w'))
