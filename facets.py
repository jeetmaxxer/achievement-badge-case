"""Step-cut a flat cell into a faceted stone: the cell's outline (the girdle) rises in sloped crown
facets to a flat table.  Each edge of the outline gets its own flat facet; where a short edge runs
out (a rounded corner) its facet ends in a point and its neighbours close over it, as on a roof
(the straight skeleton, without split events: a cell too narrow for the full cut gets a lower one).
cut(polygon, marks, z_of) -> (faces as lists of 3D points, table polygon) or None."""
from shapely.geometry import Polygon, LinearRing
from shapely.geometry.polygon import orient


def _lines(P):
    """edges of a ring (material on the left): unit direction u, inward normal n, offset c (n.x = c + t)"""
    E = []
    for i in range(len(P)):
        a, b = P[i], P[(i + 1) % len(P)]
        dx, dy = b[0] - a[0], b[1] - a[1]
        L = (dx * dx + dy * dy) ** 0.5
        u = (dx / L, dy / L)
        n = (-u[1], u[0])
        E.append((u, n, n[0] * a[0] + n[1] * a[1]))
    return E


def _meet(E, a, b, t):
    (ua, na, ca), (ub, nb, cb) = E[a], E[b]
    det = na[0] * nb[1] - na[1] * nb[0]
    if abs(det) < 1e-9:
        return None
    ra, rb = ca + t, cb + t
    return ((ra * nb[1] - rb * na[1]) / det, (na[0] * rb - nb[0] * ra) / det)


def _ring_run(P, marks, simple=True):
    """Shrink one ring through the times in marks (ascending, from 0).  Returns per interval the
    facets as 2D (point, time) lists, and the ring at the last mark; None if it degenerates."""
    E = _lines(P)
    alive = list(range(len(P)))
    T = marks[-1]
    t = 0.0
    def verts(al, t):
        out = []
        for k in range(len(al)):
            v = _meet(E, al[k - 1], al[k], t)
            if v is None:
                return None
            out.append(v)
        return out                        # out[k]: the vertex between alive[k-1] and alive[k]
    V = verts(alive, t)
    if V is None:
        return None
    facets = []
    todo = sorted(set(m for m in marks if m > 0))
    while t < T - 1e-12:
        if len(alive) < 3:
            return None
        # next edge collapse: each alive edge's length is linear in t
        V1 = verts(alive, t + 1.0)
        if V1 is None:
            return None
        nxt, gone = todo[0], []
        for k in range(len(alive)):
            u = E[alive[k]][0]
            a, b = V[k], V[(k + 1) % len(alive)]
            a1, b1 = V1[k], V1[(k + 1) % len(alive)]
            L0 = (b[0] - a[0]) * u[0] + (b[1] - a[1]) * u[1]
            L1 = (b1[0] - a1[0]) * u[0] + (b1[1] - a1[1]) * u[1]
            rate = L1 - L0
            if L0 < -1e-9:
                return None
            if rate < -1e-12:
                tc = t - L0 / rate
                if tc < nxt - 1e-12:
                    nxt, gone = tc, [k]
                elif abs(tc - nxt) <= 1e-12:
                    gone.append(k)
        t1 = nxt
        W = verts(alive, t1)
        if W is None:
            return None
        n = len(alive)
        for k in range(n):                # one facet per alive edge over [t, t1]
            facets.append((alive[k], [(V[k], t), (V[(k + 1) % n], t), (W[(k + 1) % n], t1), (W[k], t1)]))
        if gone:
            keep = [alive[k] for k in range(n) if k not in gone]
            alive = keep
        t = t1
        if todo and abs(t - todo[0]) <= 1e-12:
            todo.pop(0)
        # neighbours now parallel: the same line (merge them) or facing (the stone closes in a ridge)
        merged = True
        while merged and len(alive) >= 3:
            merged = False
            for j in range(len(alive)):
                (ua, na, ca), (ub, nb, cb) = E[alive[j - 1]], E[alive[j]]
                if abs(na[0] * nb[1] - na[1] * nb[0]) < 1e-9:
                    if ua[0] * ub[0] + ua[1] * ub[1] > 0 and abs(ca - cb) < 1e-9:
                        alive.pop(j); merged = True; break
                    return None if simple else (facets, W)
        if len(alive) < 3:
            return None if simple else (facets, W)
        V = verts(alive, t)
        if V is None:
            return None if simple else (facets, W)
        ring = Polygon(V)
        if simple and (not LinearRing(V).is_simple or ring.area <= 1e-6):
            return None
    return facets, V


def cut(G, marks, z0, slopes, simplify=0.015, min_k=0.25):
    """G: the girdle (Polygon, may have holes).  marks: [0, t1, ..., T] crown breaks, slopes[i] the
    rise per unit inward between marks i and i+1, from z0 at the girdle.  Shrinks the marks (and so
    the cut, at the same angles) until the stone fits the cell."""
    G = orient(G.simplify(simplify, preserve_topology=True), 1.0)
    rings = [list(G.exterior.coords)[:-1]] + [list(r.coords)[:-1] for r in G.interiors]
    k = 1.0
    while k >= min_k:
        ms = [m * k for m in marks]
        def z_of(t):
            return z0 + sum(sl * max(0.0, min(t, b) - a) for sl, a, b in zip(slopes, ms, ms[1:]))
        runs = [_ring_run(R, ms) for R in rings]
        if all(runs):
            table = Polygon(runs[0][1], [r[1] for r in runs[1:]])
            if table.is_valid and table.area > 1e-5 and G.buffer(1e-6).contains(table):
                faces = []
                for R, (fac, _) in zip(rings, runs):
                    for _, pts in fac:
                        q = []
                        for (x, y), tt in pts:
                            p = (x, y, z_of(tt))
                            if not q or max(abs(p[i] - q[-1][i]) for i in range(3)) > 1e-7:
                                q.append(p)
                        if len(q) > 2 and max(abs(q[0][i] - q[-1][i]) for i in range(3)) <= 1e-7:
                            q.pop()
                        if len(q) >= 3:
                            faces.append(q)
                return faces, table, G, k
        k *= 0.88
    return None


def cut2(G, marks, z0, slopes, simplify=0.015, grid=1e-7, min_k=0.3):
    """As cut, but each facet rises only until it meets another: a facet's height is its edge's
    first-arrival time (the wavefronts run on through narrow parts, and at every point the one
    that got there first wins), so a narrow neck or a hole close to the edge makes a ridge
    instead of flattening the whole stone.  Returns (triangles [(p, q, r) 3D], girdle, k)."""
    import shapely
    from shapely.geometry import Polygon, box
    from shapely.ops import unary_union, polygonize
    from shapely.validation import make_valid
    G = orient(G.simplify(simplify, preserve_topology=True), 1.0)
    rings = [list(G.exterior.coords)[:-1]] + [list(r.coords)[:-1] for r in G.interiors]
    k = 1.0
    while True:
        ms = [m * k for m in marks]
        runs = [_ring_run(R, ms, simple=False) for R in rings]
        if all(runs) or k < min_k:
            break
        k *= 0.88
    if not all(runs):
        return None
    def z_of(t):
        return z0 + sum(sl * max(0.0, min(t, b) - a) for sl, a, b in zip(slopes, ms, ms[1:]))
    big = box(*G.buffer(1.0).bounds)
    E, foot = [], []
    for R, (fac, _) in zip(rings, runs):
        L = _lines(R)
        per = {}
        for e, pts in fac:
            poly = make_valid(Polygon([p for p, _ in pts]))
            if poly.area > 1e-12:
                per.setdefault(e, []).append(poly)
        for e, ps in per.items():
            f = unary_union(ps).intersection(G)
            f = unary_union([q for q in shapely.get_parts(f) if q.geom_type == 'Polygon'])   # area only
            if not f.is_empty and f.area > 1e-10:
                u, n, c = L[e]
                E.append((n, c)); foot.append(f)
    from shapely.geometry import LineString
    x0, y0, x1, y1 = big.bounds
    def line(a, b, d):          # {x: a.x = d} across the big box
        if abs(b) > abs(a):
            return LineString([(x0, (d - a * x0) / b), (x1, (d - a * x1) / b)])
        return LineString([((d - b * y0) / a, y0), ((d - b * y1) / a, y1)])
    # every place the roof can bend: the girdle, where each facet starts and stops, where two
    # wavefronts arrive together (a ridge or valley), and each facet's crown break.  Noded in one
    # go, so neighbouring faces share their corners exactly.
    segs = [G.boundary] + [f.boundary for f in foot]
    for i, (ni, ci) in enumerate(E):
        for m in ms[1:-1]:
            segs.append(line(ni[0], ni[1], ci + m).intersection(foot[i]))
        for j in range(i + 1, len(E)):
            nj, cj = E[j]
            a, b = nj[0] - ni[0], nj[1] - ni[1]
            if abs(a) < 1e-12 and abs(b) < 1e-12:
                continue
            both = foot[i].intersection(foot[j])
            if both.area > 1e-12:
                segs.append(line(a, b, cj - ci).intersection(both))
    lines = unary_union([g for g in segs if g is not None and not g.is_empty])
    Gin = G.buffer(-1e-9)
    tris2, zmap = [], {}
    for f in polygonize(lines):
        if f.area <= 0:
            continue
        rp = f.representative_point()
        if not Gin.contains(rp):
            continue
        best = None                     # the wavefront that reached this face first
        for i, (n, c) in enumerate(E):
            if foot[i].contains(rp):
                t = n[0] * rp.x + n[1] * rp.y - c
                if best is None or t < best[0]:
                    best = (t, i)
        own = None if best is None else best[1]
        for t in shapely.constrained_delaunay_triangles(f).geoms:
            q = [tuple(c) for c in list(t.exterior.coords)[:3]]
            for x, y in q:
                if (x, y) not in zmap:
                    if own is None:
                        zmap[(x, y)] = z_of(ms[-1])
                    else:
                        n, c = E[own]
                        zmap[(x, y)] = z_of(min(ms[-1], max(0.0, n[0] * x + n[1] * y - c)))
            tris2.append(q)
    tris2 = tfix(tris2, list(zmap))
    top = [ccw([(x, y, zmap[(x, y)]) for x, y in q]) for q in tris2]
    return top, k


def ccw(tr, up=True):
    (x0, y0, _), (x1, y1, _), (x2, y2, _) = tr
    a2 = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
    return list(tr) if (a2 > 0) == up else [tr[0], tr[2], tr[1]]


def tfix(tris, pts, h=0.02):
    """Split triangles wherever another triangle's corner lies on their edge (no T-junctions, so the
    stone is closed: no hairline cracks for the foil behind to glint through)."""
    grid = {}
    for p in pts:
        grid.setdefault((int(p[0] // h), int(p[1] // h)), []).append(p)
    def on(p, q):
        x0, x1 = sorted((p[0], q[0])); y0, y1 = sorted((p[1], q[1]))
        dx, dy = q[0] - p[0], q[1] - p[1]
        L2 = dx * dx + dy * dy
        for i in range(int(x0 // h), int(x1 // h) + 1):
            for j in range(int(y0 // h), int(y1 // h) + 1):
                for v in grid.get((i, j), ()):
                    if v == p or v == q:
                        continue
                    wx, wy = v[0] - p[0], v[1] - p[1]
                    d = wx * dx + wy * dy
                    if 1e-12 * L2 < d < (1 - 1e-12) * L2 and abs(wx * dy - wy * dx) <= 1e-9 * L2 ** 0.5:
                        return v
        return None
    out, stack = [], list(tris)
    while stack:
        a, b, c = stack.pop()
        for p, q, r in ((a, b, c), (b, c, a), (c, a, b)):
            v = on(p, q)
            if v is not None:
                stack += [(p, v, r), (v, q, r)]
                break
        else:
            out.append((a, b, c))
    return out


def solid(top, z_floor):
    """Close the stone: walls straight down from the top's open edges to z_floor, and a floor."""
    import shapely
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    E = set()
    for tr in top:
        for i in range(3):
            E.add((tr[i], tr[(i + 1) % 3]))
    rim = [(p, q) for p, q in E if (q, p) not in E]       # the girdle, walked with the stone on its left
    tris = [list(t) for t in top]
    for p, q in rim:
        P, Q = (p[0], p[1], z_floor), (q[0], q[1], z_floor)
        tris += [[P, Q, q], [P, q, p]]
    body = unary_union([Polygon([(x, y) for x, y, _ in t]) for t in top]).buffer(0)
    pts = list({(p[0], p[1]) for p, _ in rim})
    flo = []
    for t in shapely.constrained_delaunay_triangles(body).geoms:
        flo.append(tuple(tuple(c) for c in list(t.exterior.coords)[:3]))
    snap = {}
    for x, y in pts:
        snap[(round(x, 9), round(y, 9))] = (x, y)
    flo = [tuple(snap.get((round(x, 9), round(y, 9)), (x, y)) for x, y in t) for t in flo]
    flo = tfix(flo, pts)
    tris += [ccw([(x, y, z_floor) for x, y in t], up=False) for t in flo]
    return tris, len(rim)
