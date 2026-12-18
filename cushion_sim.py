"""Velvet cushion for the badge case, made by cloth simulation.

The velvet top is one sheet, sewn down along the walls and along the quilting seams.
It starts slack, lying under every badge, and air pressure inflates it: each quilted
cell domes up into a pillow, and where a badge is in the way the velvet wraps up round
its real underside.  The folds, puckers and pocket wrinkles all come out of the
simulation rather than being drawn by hand.

Run inside Blender after build_case.py has built the scene:
    S = {}; exec(compile(open(p).read(), p, 'exec'), S); S['make'](ns)
where ns is build_case.py's namespace.
"""
import time
import bpy
import bmesh
import numpy as np
from math import pi
from mathutils import Vector
from mathutils.kdtree import KDTree

# ---------------------------------------------------------------- tuning
H = 0.07             # cloth resolution (scene units; 1 unit = 1.5 cm, so ~1 mm) -> ~15k verts
Z_WALL_PIN = 0.60    # velvet tucked into the wall here
Z_SEAM_PIN = 0.66    # quilting stitches pull the velvet down to here
Z_START = 0.66       # slack sheet height before inflation
EDGE_IN = 0.012      # the sewn edge sits this far inside the leather wall
Z_PRISM_BOT = 0.70   # underside of the badge rims (the velvet meets the badges here)
Z_PRISM_TOP = 1.00
FRAMES = 80
SETTLE = 75          # frame that gets baked (pressure ramped by 40, settled by ~65)

CLOTH = dict(quality=12, mass=0.2, air_damping=6.0,
             tension_stiffness=40.0, compression_stiffness=40.0, shear_stiffness=20.0,
             bending_stiffness=1.2, tension_damping=10.0, compression_damping=10.0,
             shear_damping=10.0, bending_damping=0.8,
             use_pressure=True, uniform_pressure_force=50.0, pressure_factor=1.0,
             shrink_min=-0.02)
RAMP = 40            # frames over which the air goes in (a sudden blast tunnels through the badges)
SMOOTH_ITERS = 400   # Taubin passes that iron the sim's crumples out of the baked cushion


# ---------------------------------------------------------------- sheet
def _sheet_points(ns, h):
    B = ns['B']
    hw, hd, rc = ns['HW_IN'], ns['HD_IN'], ns['RC_IN']
    loops = [B['uniform'](ns['rr_points'](hw, hd, rc, EDGE_IN, seg=40), h)]
    ex = h * 0.5
    lines = [B['resample']([(c, -(hd - ex)), (c, hd - ex)], h, closed=False) for c in ns['QUILT_X']]
    lines.append(B['resample']([(-(hw - ex), 0.0), (hw - ex, 0.0)], h, closed=False))
    fx, fy = ns['hex_fill'](-hw - 0.05, hw + 0.05, -hd - 0.05, hd + 0.05, h)
    dw = -ns['rr_sdf'](fx, fy, hw, hd, rc)
    dseam = np.min(np.stack([np.abs(fx - c) for c in ns['QUILT_X']] + [np.abs(fy)]), 0)
    ok = (dw > 0.55 * h - EDGE_IN) & (dseam > 0.55 * h)
    return loops, lines, fx[ok], fy[ok]


def build_sheet(ns, coll, mat, h=H):
    from mathutils.geometry import delaunay_2d_cdt
    hw, hd, rc = ns['HW_IN'], ns['HD_IN'], ns['RC_IN']
    loops, lines, fx, fy = _sheet_points(ns, h)
    verts, edges = [], []

    def add(pts, closed):
        s = len(verts)
        verts.extend(Vector((p[0], p[1])) for p in pts)
        n = len(pts)
        for i in range(n if closed else n - 1):
            edges.append((s + i, s + (i + 1) % n))
    for L in loops:
        add(L, True)
    for ln in lines:
        add(ln, False)
    verts.extend(Vector((a, b)) for a, b in zip(fx, fy))
    vco, _e, fo, _ov, _oe, _of = delaunay_2d_cdt(verts, edges, [], 0, 1e-6)
    X = np.array([v.x for v in vco])
    Y = np.array([v.y for v in vco])
    T = np.array([f for f in fo if len(f) == 3], dtype=np.int64)
    T = T[ns['rr_sdf'](X[T].mean(1), Y[T].mean(1), hw, hd, rc) < EDGE_IN]
    used = np.unique(T)
    remap = np.full(len(X), -1, dtype=np.int64)
    remap[used] = np.arange(len(used))
    T, X, Y = remap[T], X[used], Y[used]
    ax, ay = X[T[:, 0]], Y[T[:, 0]]
    area = (X[T[:, 1]] - ax) * (Y[T[:, 2]] - ay) - (X[T[:, 2]] - ax) * (Y[T[:, 1]] - ay)
    T[area < 0] = T[area < 0][:, ::-1]                       # every face up: pressure pushes up

    on_wall = ns['rr_sdf'](X, Y, hw, hd, rc) > EDGE_IN - 1e-4
    xlim, ylim = hw - 0.5 * h - 1e-6, hd - 0.5 * h - 1e-6
    on_seam = np.zeros(len(X), bool)
    for c in ns['QUILT_X']:
        on_seam |= (np.abs(X - c) < 1e-5) & (np.abs(Y) <= ylim)
    on_seam |= (np.abs(Y) < 1e-5) & (np.abs(X) <= xlim)
    on_seam &= ~on_wall
    return X, Y, T, on_wall, on_seam


# ---------------------------------------------------------------- start shape
def start_heights(ns, X, Y, on_wall, on_seam, pockets):
    """Slack sheet: flat, just under every badge rim, pinned along the wall and seams."""
    z = np.full(len(X), Z_START)
    z[on_wall] = Z_WALL_PIN
    z[on_seam] = Z_SEAM_PIN
    return z


# ---------------------------------------------------------------- colliders
def colliders(ns, coll, pockets):
    """One solid prism per badge: its outline from the rim's underside up past its face.
    The velvet only ever shows where it meets the rim, so the domed backs of the mirrored
    gems need not be modelled; a closed prism is also far harder to tunnel through."""
    B = ns['B']
    out = []
    for P in pockets:
        from mathutils.geometry import tessellate_polygon
        ring = B['uniform'](P["poly"], 0.03)
        area = sum(ring[i - 1][0] * ring[i][1] - ring[i][0] * ring[i - 1][1] for i in range(len(ring)))
        if area < 0:
            ring = ring[::-1]                                  # counter-clockwise: sides face out
        bm = bmesh.new()
        lo = [bm.verts.new((x, y, Z_PRISM_BOT)) for x, y in ring]
        hi = [bm.verts.new((x, y, Z_PRISM_TOP)) for x, y in ring]
        n = len(ring)
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((lo[i], lo[j], hi[j], hi[i]))
        for tri in tessellate_polygon([[Vector((x, y, 0.0)) for x, y in ring]]):
            a_, b_, c_ = tri
            (ax, ay), (bx, by), (cx, cy) = ring[a_], ring[b_], ring[c_]
            up = (bx - ax) * (cy - ay) - (cx - ax) * (by - ay) > 0
            t = (a_, b_, c_) if up else (a_, c_, b_)
            bm.faces.new([hi[k] for k in t])                     # top faces up
            bm.faces.new([lo[k] for k in reversed(t)])           # bottom faces down
        me = bpy.data.meshes.new("SimCol_" + P["name"])
        bm.to_mesh(me)
        bm.free()
        ob = bpy.data.objects.new("SimCol_" + P["name"], me)
        coll.objects.link(ob)
        ob.modifiers.new("Collision", 'COLLISION')
        ob.collision.thickness_outer = 0.02
        ob.collision.cloth_friction = 8.0
        ob.collision.damping = 1.0
        ob.hide_render = True
        out.append(ob)
    return out


# ---------------------------------------------------------------- run
def setup(ns, h=H, frames=FRAMES, cloth=None):
    t0 = time.time()
    sc = bpy.context.scene
    pockets = ns['POCKETS']
    work = bpy.data.collections.get("Cushion Sim") or bpy.data.collections.new("Cushion Sim")
    if work.name not in sc.collection.children:
        sc.collection.children.link(work)
    for o in list(work.objects):
        me = o.data
        bpy.data.objects.remove(o)
        if me and me.users == 0:
            bpy.data.meshes.remove(me)

    X, Y, T, on_wall, on_seam = build_sheet(ns, work, None, h)
    Z = start_heights(ns, X, Y, on_wall, on_seam, pockets)
    me = bpy.data.meshes.new("Cushion_Sheet")
    me.from_pydata(np.stack([X, Y, Z], 1).tolist(), [], T.tolist())
    me.validate()
    sheet = bpy.data.objects.new("Cushion_Sheet", me)
    work.objects.link(sheet)
    # life-size UVs from the flat layout, so the pile follows the fabric
    uv = me.uv_layers.new(name="UVMap")
    lv = np.empty(len(me.loops), np.int64)
    me.loops.foreach_get('vertex_index', lv)
    k = ns['UNIT_M'] / ns['SOURCES']["velvet"]["tile_m"]
    uv.data.foreach_set('uv', (np.stack([X, Y], 1)[lv] * k).ravel())
    vg = sheet.vertex_groups.new(name="pin")
    vg.add([int(i) for i in np.nonzero(on_wall | on_seam)[0]], 1.0, 'REPLACE')

    cols = colliders(ns, work, pockets)
    mod = sheet.modifiers.new("Cloth", 'CLOTH')
    cs = mod.settings
    for key, val in dict(CLOTH, **(cloth or {})).items():
        setattr(cs, key, val)
    cs.vertex_group_mass = "pin"
    cs.effector_weights.gravity = 0.0
    cc = mod.collision_settings
    cc.use_collision = True
    cc.collision_quality = 10
    cc.distance_min = 0.006
    cc.use_self_collision = False
    cc.collection = work
    pc = mod.point_cache
    pc.frame_start, pc.frame_end = 1, frames
    sc.frame_start, sc.frame_end = 1, frames

    P = cs.uniform_pressure_force                     # let the air in gently
    cs.uniform_pressure_force = 0.0
    cs.keyframe_insert("uniform_pressure_force", frame=1)
    cs.uniform_pressure_force = P
    cs.keyframe_insert("uniform_pressure_force", frame=RAMP)
    sc.frame_set(1)
    sheet["trace"] = []
    return sheet, {"verts": len(X), "tris": len(T), "setup_s": round(time.time() - t0, 1)}


def advance(sheet, to_frame, budget=240.0):
    """Step the simulation frame by frame (the cache keeps earlier frames) until to_frame
    or until the time budget runs out; returns how far it got and how much it still moves."""
    t0 = time.time()
    sc = bpy.context.scene
    f = sc.frame_current
    prev = None
    trace = []
    while f < to_frame and time.time() - t0 < budget:
        f += 1
        sc.frame_set(f)
        if f % 5 == 0 or f == to_frame:
            ev = sheet.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
            co = np.empty(len(ev.vertices) * 3)
            ev.vertices.foreach_get('co', co)
            co = co.reshape(-1, 3)
            mv = np.abs(co - prev).max(1) if prev is not None else None
            trace.append((f, round(float(co[:, 2].max()), 3),
                          None if mv is None else round(float(mv.max()), 4),
                          None if mv is None else round(float(np.percentile(mv, 99)), 4)))
            prev = co
    return {"frame": f, "trace": trace, "secs": round(time.time() - t0, 1)}


def bake_to_cushion(ns, sheet):
    """Freeze the simulated sheet into Case_Cushion (same material, life-size UVs)."""
    dg = bpy.context.evaluated_depsgraph_get()
    ev = sheet.evaluated_get(dg)
    me = bpy.data.meshes.new_from_object(ev)
    old = bpy.data.objects.get("Case_Cushion")
    mat = old.data.materials[0] if old else bpy.data.materials["KC_Velvet"]
    coll = old.users_collection[0] if old else bpy.data.collections[ns['MODEL']]
    if old:
        oldme = old.data
        old.data = me
        bpy.data.meshes.remove(oldme)
        ob = old
    else:
        ob = bpy.data.objects.new("Case_Cushion", me)
        coll.objects.link(ob)
    me.name = "Case_Cushion"
    me.materials.clear()
    me.materials.append(mat)
    me.shade_smooth()
    for vg in list(ob.vertex_groups):
        ob.vertex_groups.remove(vg)
    return ob


def velvet_thread(ns):
    """Tone-on-tone quilting thread: a shade darker than the velvet, so the seam reads but doesn't shout."""
    m = bpy.data.materials.get("KC_Thread_Velvet") or ns['B']['principled']("KC_Thread_Velvet", "#3b3070", rough=0.8)
    bs = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    bs.inputs['Sheen Weight'].default_value = 0.6
    bs.inputs['Sheen Tint'].default_value = (0.55, 0.47, 0.85, 1.0)
    return m


def seam_stitches(ns, mat, coll, pitch=0.2, length=0.13, width=0.032, height=0.008):
    """Quilting stitches sunk into the seam valleys (the pile half buries them)."""
    from mathutils.bvhtree import BVHTree
    cu = bpy.data.objects["Case_Cushion"]
    bvh = BVHTree.FromObject(cu, bpy.context.evaluated_depsgraph_get())
    hw, hd = ns['HW_IN'], ns['HD_IN']
    runs = [((c, -hd + 0.12), (c, hd - 0.12)) for c in ns['QUILT_X']]
    runs.append(((-hw + 0.12, 0.0), (hw - 0.12, 0.0)))
    bm = bmesh.new()
    for a, b in runs:
        a, b = Vector(a), Vector(b)
        n = int((b - a).length / pitch)
        t2 = (b - a).normalized()
        for i in range(n + 1):
            p = a + (b - a) * (i / n)
            if any(abs(p.x - c) < 0.08 for c in ns['QUILT_X']) and abs(p.y) < 0.08 and (a.y == b.y):
                continue                                     # no double stitch where seams cross
            hit = bvh.ray_cast(Vector((p.x, p.y, 3.0)), Vector((0, 0, -1)))
            if hit[0] is None:
                continue
            c = hit[0]
            nr = hit[1].normalized()
            t = Vector((t2.x, t2.y, 0.0))
            t = (t - nr * t.dot(nr)).normalized()
            bvec = nr.cross(t)
            tip0 = bm.verts.new(c - t * (length / 2) - nr * 0.003)
            tip1 = bm.verts.new(c + t * (length / 2) - nr * 0.003)
            rings = []
            for f in (-0.22, 0.22):
                o = c + t * (length * f)
                rings.append([bm.verts.new(o + bvec * (width / 2)), bm.verts.new(o + nr * height),
                              bm.verts.new(o - bvec * (width / 2)), bm.verts.new(o - nr * (height * 0.3))])
            A, C = rings
            for j in range(4):
                j1 = (j + 1) % 4
                bm.faces.new((tip0, A[j1], A[j]))
                bm.faces.new((A[j], A[j1], C[j1], C[j]))
                bm.faces.new((C[j], C[j1], tip1))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    old = bpy.data.objects.get("Case_Stitch_Cushion")
    if old:
        m = old.data
        bpy.data.objects.remove(old)
        bpy.data.meshes.remove(m)
    me = bpy.data.meshes.new("Case_Stitch_Cushion")
    bm.to_mesh(me)
    bm.free()
    me.shade_smooth()
    me.materials.append(mat)
    ob = bpy.data.objects.new("Case_Stitch_Cushion", me)
    coll.objects.link(ob)
    return ob


def _cg(matvec, rhs, x0, tol=1e-10, maxit=3000):
    """Conjugate gradients for the (symmetric, positive) pocket systems."""
    x = x0.copy()
    r = rhs - matvec(x)
    p = r.copy()
    rs = r @ r
    for _ in range(maxit):
        Ap = matvec(p)
        al = rs / (p @ Ap)
        x += al * p
        r -= al * Ap
        rs2 = r @ r
        if rs2 < tol * tol * len(x):
            break
        p = r + (rs2 / rs) * p
        rs = rs2
    return x


def relax_keys(ns, margin=0.32, dome=0.07, fade=0.14, cushion="Case_Cushion"):
    """One shape key per badge, "Relax_<name>": its pocket with the badge lifted out.

    Under a badge the velvet is pressed flat, ~3 mm below the roll round its rim.  Lifted
    away, the padding springs back into a soft pillow: inside the badge's own quilted cell,
    out to `margin` past its edge, the surface is refilled smoothly from the velvet around it
    (harmonic fill) and domed by `dome`.  The change fades to nothing over `fade` before the
    edge of that area, and the stitched seams stay put.  The web viewer blends these in as a
    badge lifts (glTF morph targets), so the velvet follows it up and keeps only a soft dent."""
    ob = bpy.data.objects[cushion]
    me = ob.data
    if me.shape_keys:
        ob.shape_key_clear()
    n = len(me.vertices)
    co = np.empty(n * 3)
    me.vertices.foreach_get('co', co)
    co = co.reshape(-1, 3)
    x, y, z = co[:, 0], co[:, 1], co[:, 2]
    ev = np.empty(len(me.edges) * 2, np.int64)
    me.edges.foreach_get('vertices', ev)
    a, b = ev[0::2], ev[1::2]
    deg = np.bincount(ev, minlength=n).astype(float)
    bm = bmesh.new()
    bm.from_mesh(me)
    wall = np.array([v.is_boundary for v in bm.verts])
    bm.free()
    qx = np.asarray(ns['QUILT_X'], float)
    seam = (np.min(np.abs(x[:, None] - qx[None]), 1) < 1e-4) | (np.abs(y) < 1e-4)
    pinned = wall | (seam & (np.abs(z - Z_SEAM_PIN) < 1e-4))
    xs = np.concatenate([[-1e9], qx, [1e9]])
    ob.shape_key_add(name="Basis", from_mix=False)
    report = {}
    for P in ns['POCKETS']:
        d = ns['poly_sdist'](x, y, P['poly'])
        k = np.searchsorted(xs, P['cx'])
        cell = (x > xs[k - 1]) & (x < xs[k]) & (np.sign(y) == np.sign(P['cy']))
        free = (d < margin) & cell & ~pinned
        fi = np.where(free)[0]
        em = free[a] | free[b]
        aa, bb = a[em], b[em]

        def matvec(u):
            U = np.zeros(n)
            U[fi] = u
            s = np.bincount(aa, U[bb], n) + np.bincount(bb, U[aa], n)
            return deg[fi] * u - s[fi]
        def refill(f):                                           # harmonic fill from the ring
            ff = np.where(free, 0.0, f)
            rhs = (np.bincount(aa, ff[bb], n) + np.bincount(bb, ff[aa], n))[fi]
            return _cg(matvec, rhs, f[fi])
        phi = _cg(matvec, deg[fi], np.zeros(len(fi)))            # uniform pressure -> dome
        phi /= phi.max()
        s = np.clip((margin - d[fi]) / fade, 0.0, 1.0)
        s = (s * s * (3.0 - 2.0 * s))[:, None]
        # the velvet that was rolled up the badge wall also slides back out flat (x, y),
        # otherwise its folds would stay folded under the smoothed height
        H = np.stack([refill(x), refill(y), refill(z) + dome * phi], 1)
        Dv = (H - co[fi]) * s
        D = Dv[:, 2]
        new = co.copy()
        new[fi] += Dv
        key = ob.shape_key_add(name="Relax_" + P['name'], from_mix=False)
        key.data.foreach_set('co', new.ravel())
        key.value = 0.0
        report[P['name']] = dict(verts=len(fi), rise=round(float(D.max()), 3), sink=round(float(D.min()), 3),
                                 peak=round(float((z[fi] + D).max()), 3))
    me.update()
    return report


def cleanup():
    work = bpy.data.collections.get("Cushion Sim")
    if not work:
        return
    for o in list(work.objects):
        me = o.data
        bpy.data.objects.remove(o)
        if me and me.users == 0:
            bpy.data.meshes.remove(me)
    bpy.data.collections.remove(work)


def smooth_cushion(ns, iters=SMOOTH_ITERS, lam=0.6, mu=-0.64, clear=0.06, ramp=0.14, cushion="Case_Cushion"):
    """Iron out the sheet's crumples and folds (Taubin smoothing: the domes keep their shape;
    400 passes plump them by ~0.5 mm, which reads as a well-stuffed cushion).
    The pockets round the badges, the stitched seams and the sewn edge at the walls stay put:
    the smoothing fades in from `clear` past a badge's outline over `ramp`, and from the seams."""
    ob = bpy.data.objects[cushion]
    me = ob.data
    if me.shape_keys:
        ob.shape_key_clear()
    n = len(me.vertices)
    co = np.empty(n * 3)
    me.vertices.foreach_get('co', co)
    co = co.reshape(-1, 3)
    x, y = co[:, 0], co[:, 1]
    ev = np.empty(len(me.edges) * 2, np.int64)
    me.edges.foreach_get('vertices', ev)
    a, b = ev[0::2], ev[1::2]
    deg = np.maximum(np.bincount(ev, minlength=n), 1).astype(float)[:, None]
    bm = bmesh.new()
    bm.from_mesh(me)
    wall = np.array([v.is_boundary for v in bm.verts])
    bm.free()
    step = lambda t: (lambda c: c * c * (3.0 - 2.0 * c))(np.clip(t, 0.0, 1.0))
    qx = np.asarray(ns['QUILT_X'], float)
    dseam = np.minimum(np.min(np.abs(x[:, None] - qx[None]), 1), np.abs(y))
    dpock = np.min(np.stack([ns['poly_sdist'](x, y, P['poly']) for P in ns['POCKETS']]), 0)
    w = (step((dseam - 0.04) / 0.2) * step((dpock - clear) / ramp) * ~wall)[:, None]

    def lap(p):
        s = np.zeros_like(p)
        for k in range(3):
            s[:, k] = np.bincount(a, p[b, k], n) + np.bincount(b, p[a, k], n)
        return s / deg - p
    rough0 = float(np.abs(lap(co)[:, 2])[w[:, 0] > 0.5].mean())
    new = co.copy()
    for _ in range(iters):
        new += w * lam * lap(new)
        new += w * mu * lap(new)
    me.vertices.foreach_set('co', new.ravel())
    me.update()
    d = np.linalg.norm(new - co, axis=1)
    return dict(moved=int((d > 1e-5).sum()), max_shift=round(float(d.max()), 4),
                rough_before=round(rough0, 5),
                rough_after=round(float(np.abs(lap(new)[:, 2])[w[:, 0] > 0.5].mean()), 5))


def finish(ns, sheet, thread_mat=None):
    """Bake a settled sheet into Case_Cushion, iron it, stitch the seams, drop the sim scaffolding."""
    cu = bake_to_cushion(ns, sheet)
    cu.hide_render = False
    cu.hide_viewport = False
    smooth_cushion(ns)
    mat = thread_mat or velvet_thread(ns)
    seam_stitches(ns, mat, cu.users_collection[0])
    relax_keys(ns)
    cleanup()
    bpy.context.scene.frame_set(1)
    return cu


def make(ns, budget=230.0):
    """Whole cushion in one go (several minutes).  Over MCP, call setup/advance in chunks
    instead, then finish(): each advance() call returns when its time budget runs out."""
    sheet, info = setup(ns)
    while advance(sheet, SETTLE, budget)["frame"] < SETTLE:
        pass
    return finish(ns, sheet)
