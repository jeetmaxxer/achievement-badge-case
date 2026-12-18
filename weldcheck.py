"""Open-edge count of a stone after a weld like Blender's (merge within 2e-5, drop zero-area tris)."""
from collections import Counter
def weld_bad(tris, dist=2e-5):
    pts, idx, out = [], {}, []
    def vid(p):
        key = tuple(round(c / dist) for c in p)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    k = (key[0] + dx, key[1] + dy, key[2] + dz)
                    if k in idx:
                        q = pts[idx[k]]
                        if sum((a - b) ** 2 for a, b in zip(p, q)) <= dist * dist:
                            return idx[k]
        idx[key] = len(pts); pts.append(p); return idx[key]
    for tr in tris:
        a, b, c = (vid(tuple(p)) for p in tr)
        if len({a, b, c}) < 3: continue
        A, B, C = pts[a], pts[b], pts[c]
        u = [B[i] - A[i] for i in range(3)]; v = [C[i] - A[i] for i in range(3)]
        n = (u[1]*v[2]-u[2]*v[1], u[2]*v[0]-u[0]*v[2], u[0]*v[1]-u[1]*v[0])
        if sum(x*x for x in n) < 1e-16: continue
        out.append((a, b, c))
    E = Counter()
    for a, b, c in out:
        for e in ((a, b), (b, c), (c, a)): E[tuple(sorted(e))] += 1
    return sum(1 for v in E.values() if v != 2)
if __name__ == '__main__':
    import json, sys
    d = json.load(open(sys.argv[1]))
    for tag, D in d.items():
        for i, g in enumerate(D['gems']):
            print(tag, i, weld_bad(g['tris']))
