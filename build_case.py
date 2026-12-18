"""Kanto badge case - a leatherette presentation box for the eight badges.

  * base and lid  -> rounded-rectangle shells swept from a cross-section profile:
                     leatherette outside, velvet on the inner walls, saddle stitching
  * cushion       -> one quilted velvet pillow with eight puffy cells; every badge is pressed
                     into it, so the fabric hugs the badge's underside and rolls up round its rim.
                     build() makes a quick stand-in; cushion_sim.py then replaces it with a cloth
                     simulation (velvet sewn at the walls and seams, inflated round the badges)
                     and adds the quilting stitches.  Run it after build(), before export_glb().
  * lid lining    -> a smooth padded satin pillow, rolled down into the walls
  * hardware      -> two knuckle hinges on the back, a clasp on the front
  * badges        -> built with build_badges.py (must sit next to this file).  Set BADGE_SET =
                     'achievements' in the exec namespace to fill the case with the achievement
                     set from build_achievement_badges.py instead (exported as achievements_case.glb)

Run inside Blender 5.x (Text Editor > Run Script, or exec through the Blender MCP).
It builds or rebuilds its own scene, "Kanto Case"; the badge studio scene is untouched.
export_glb() writes web/kanto_case.glb (lid closed) for the three.js viewer.
"""
import os
import bpy
import bmesh
import numpy as np
from math import cos, sin, pi, radians, degrees
from mathutils import Matrix, Vector
from mathutils import noise as mnoise
from mathutils.bvhtree import BVHTree
from mathutils.geometry import delaunay_2d_cdt

try:
    HERE = os.path.dirname(os.path.abspath(__file__))
except NameError:
    HERE = r"C:\Users\koenb\Desktop\KANTO 3D BADGES"


BADGE_SET = globals().get("BADGE_SET", "kanto")      # 'kanto', 'achievements' or 'achievements_enamel'
GLB_NAME = {"kanto": "kanto_case.glb", "achievements": "achievements_case.glb",
            "achievements_enamel": "achievements_enamel_case.glb"}[BADGE_SET]
# the achievement set is cut as octagons (build_octagon_badges.py) on top of the enamel set's helpers;
# 'achievements_enamel' builds the earlier enamel-pin version of the same eight badges
BADGE_FILES = {"kanto": ["build_badges.py"],
               "achievements": ["build_badges.py", "build_achievement_badges.py", "build_octagon_badges.py"],
               "achievements_enamel": ["build_badges.py", "build_achievement_badges.py"]}[BADGE_SET]


def _load_badge_lib():
    ns = {"__name__": "kanto_badges_lib"}
    for f in BADGE_FILES:               # each set reuses (and overrides) the helpers of the ones before
        p = os.path.join(HERE, f)
        ns["__file__"] = p
        exec(compile(open(p, encoding="utf-8").read(), p, "exec"), ns)
    return ns


B = _load_badge_lib()

SCENE = "Kanto Case"
ROOT = "Kanto Case"
MODEL = "Case Model"      # everything exported to the GLB
BADGES = "Case Badges"    # badge parts (inside MODEL)
STAGE = "Case Stage"      # floor, lights, camera: Blender renders only

PITCH = 2.6               # distance between pocket centres (also the quilting grid)
MARGIN = 0.25             # cushion between the outer pockets and the walls
T_WALL = 0.22             # wall thickness
HB, HL = 0.9, 0.62        # base / lid height
Z_MID = 0.80              # badge mid-plane
Z_FLOOR = 0.30            # inner floor of the base, hidden under the cushion
RC = 0.55                 # outer corner radius
LID_OPEN = 102.0          # lid angle for the Blender render (degrees)
CASE_RES = 0.03           # enamel triangle size for the case badges (lighter for the web)

Z_SEAM = 0.60             # cushion height where the velvet tucks into the walls
PUFF = 0.27               # cushion crown above the seam
CREASE = 0.42             # the quilting creases sink to this fraction of the puff
BULGE = 0.04              # swell of the cushion round each pressed-in badge
S0 = 0.012                # the fabric wall stands this far out from a badge's outline
LIP = 0.16                # width of the roll from a badge's rim up to the cushion crown
EDGE_SINK = 0.035         # the fabric meets a badge's rim this far below its mid-plane
LINING_PUFF = 0.12        # satin pillow in the lid
HINGE_R = 0.07            # hinge barrel radius; the lid turns about the barrel axis

# ---- real-world scale and textures
# One model unit is 1.5 cm: a badge is ~3 cm across and the case 17 x 9 x 2.3 cm, like a real
# keepsake box. Surface textures are tileable BlendKit scans (see SOURCES) mapped at their true
# physical tile size, so leather grain, velvet pile and satin weave come out at life size.
UNIT_M = 0.015
TEX_DIR = os.path.join(HERE, "textures")
_BK = os.path.join(os.path.expanduser("~"), "blenderkit_data", "materials")
SOURCES = {   # BlendKit asset, physical size of one texture tile, colour the case uses
    # leather: the scan is sofa upholstery; a small box is wrapped in a finer-grained skin, so its
    # grain is taken at 0.25 m per tile (about 1.5 mm pebbles) with the sofa's creases filtered out
    "leather": dict(asset="Leather Red 02 (Poly Haven, Rob Tuytel)", tile_m=0.25, size=2048, flatten=1.0,
                    color=r"leather-red-02_e31e094f-d9eb-4879-a4ef-1527923b478e\textures_4k\leather_red_02_coll1_8k.jpg",
                    rough=r"leather-red-02_e31e094f-d9eb-4879-a4ef-1527923b478e\textures_4k\leather_red_02_rough_8k.jpg",
                    normal=r"leather-red-02_e31e094f-d9eb-4879-a4ef-1527923b478e\textures_4k\leather_red_02_nor_gl_8k.exr",
                    normal_dx=False, tint="#2a1f52", contrast=0.32),
    "velvet": dict(asset="Plain Purple Velvet (FibreGuard)", tile_m=0.282, size=2048, flatten=1.0,
                   color=r"plain-purple-vel_8d91bc6f-ade0-4674-9121-3f23d2b3a7f3\textures_4k\Plain_Purple_Velvet_12103116_BASE.jpg",
                   rough=r"plain-purple-vel_8d91bc6f-ade0-4674-9121-3f23d2b3a7f3\textures_4k\Plain_Purple_Velvet_12103116_ROUGH.jpg",
                   normal=r"plain-purple-vel_8d91bc6f-ade0-4674-9121-3f23d2b3a7f3\textures_4k\Plain_Purple_Velvet_12103116_NRM.jpg",
                   normal_dx=True, tint="#22123f", contrast=1.0),
    # satin: at 0.8 m a tile the lid showed only a fifth of the scan, blown up into soft smudgy
    # streaks; at 0.25 m (like the other fabrics) the grain reads as a fine woven sheen
    "satin": dict(asset="Satin Fabric (chroma 3D)", tile_m=0.25, size=1024,
                  color=r"satin-fabric_71424bd6-9711-48bd-a3d2-d77efe9c0446\textures_2k\satin_fabric_07_color.jpg",
                  rough=r"satin-fabric_71424bd6-9711-48bd-a3d2-d77efe9c0446\textures_2k\satin_fabric_07_roughness.jpg",
                  normal=r"satin-fabric_71424bd6-9711-48bd-a3d2-d77efe9c0446\textures_2k\satin_fabric_07_normal.jpg",
                  normal_dx=True, tint="#3b2b7c", contrast=1.0),
}
HDRI = os.path.join(os.path.expanduser("~"), "blenderkit_data", "hdrs",
                    "studio-small-08_a6502ff7-deac-43ae-9694-d550bb456f5f",
                    "studio-small-08_2K_8510ee00-6e55-45e6-b1bf-02da2ee944a8.exr")   # Poly Haven, Sergej Majboroda

W = 4 * PITCH + 2 * MARGIN + 2 * T_WALL
D = 2 * PITCH + 2 * MARGIN + 2 * T_WALL
HW, HD = W / 2, D / 2
HW_IN, HD_IN, RC_IN = HW - T_WALL, HD - T_WALL, RC - T_WALL
TOP = HB + HL
CEIL = TOP - 0.12         # inside of the lid top


def slot_xy(i):
    col, row = i % 4, i // 4
    return ((col - 1.5) * PITCH, (0.5 - row) * PITCH)


# ================================================================ 2D helpers
def rr_points(hw, hd, rc, d=0.0, seg=10):
    """Rounded rectangle (half sizes hw, hd, corner radius rc) grown outward by d. CCW."""
    pts = []
    for cx, cy, a0 in ((hw - rc, hd - rc, 0.0), (-(hw - rc), hd - rc, pi / 2),
                       (-(hw - rc), -(hd - rc), pi), (hw - rc, -(hd - rc), 1.5 * pi)):
        for i in range(seg + 1):
            a = a0 + (pi / 2) * i / seg
            pts.append((cx + (rc + d) * cos(a), cy + (rc + d) * sin(a)))
    return pts


def parc(c, r, a0, a1, n):
    """Profile arc in (d, z), end points included."""
    return [(c[0] + r * cos(a0 + (a1 - a0) * i / n), c[1] + r * sin(a0 + (a1 - a0) * i / n))
            for i in range(n + 1)]


def rr_sdf(x, y, hw, hd, rc):
    """Signed distance to a rounded rectangle (negative inside)."""
    qx = np.abs(x) - (hw - rc)
    qy = np.abs(y) - (hd - rc)
    return (np.hypot(np.maximum(qx, 0.0), np.maximum(qy, 0.0))
            + np.minimum(np.maximum(qx, qy), 0.0) - rc)


def poly_sdist(x, y, poly):
    """Signed distance from points to a closed polygon (positive outside)."""
    P = np.asarray(poly, float)
    ax, ay = P[:, 0], P[:, 1]
    bx, by = np.roll(ax, -1), np.roll(ay, -1)
    ex, ey = bx - ax, by - ay
    l2 = np.maximum(ex * ex + ey * ey, 1e-12)
    dy_safe = np.where(np.abs(ey) < 1e-12, 1e-12, ey)
    d2 = np.empty(len(x))
    ins = np.empty(len(x), bool)
    for s in range(0, len(x), 2048):
        X = x[s:s + 2048, None]
        Y = y[s:s + 2048, None]
        t = np.clip(((X - ax) * ex + (Y - ay) * ey) / l2, 0.0, 1.0)
        dx = X - (ax + t * ex)
        dy = Y - (ay + t * ey)
        d2[s:s + 2048] = np.min(dx * dx + dy * dy, axis=1)
        cross = ((ay > Y) != (by > Y)) & (X < ex * (Y - ay) / dy_safe + ax)
        ins[s:s + 2048] = (np.count_nonzero(cross, axis=1) % 2) == 1
    d = np.sqrt(d2)
    return np.where(ins, -d, d)


def ease(t, p):
    """0 -> 1 quarter-sine raised to p: p < 1 rolls over steeply at 0 (a stuffed edge)."""
    return np.sin(np.clip(t, 0.0, 1.0) * (pi / 2)) ** p


def noise2(x, y, sc, seed):
    return np.fromiter((mnoise.noise(Vector((a * sc + seed, b * sc - seed, seed * 0.37)))
                        for a, b in zip(x, y)), float, len(x))


def hex_fill(x0, x1, y0, y1, res):
    xs, ys = [], []
    y, row = y0, 0
    while y <= y1:
        x = x0 + (res * 0.5 if row % 2 else 0.0)
        while x <= x1:
            xs.append(x)
            ys.append(y)
            x += res
        y += res * 0.866
        row += 1
    return np.array(xs), np.array(ys)


def field_mesh(name, loops, lines, fx, fy, keep, zfn, coll, mat):
    """Constrained Delaunay mesh through the given contour loops, guide lines and fill points;
    faces whose centre fails keep(cx, cy) are dropped, heights come from zfn(X, Y)."""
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
    T = T[keep(X[T].mean(1), Y[T].mean(1))]
    used = np.unique(T)
    remap = np.full(len(X), -1, dtype=np.int64)
    remap[used] = np.arange(len(used))
    T = remap[T]
    X, Y = X[used], Y[used]
    Z = zfn(X, Y)
    # orient every triangle upward
    ax, ay = X[T[:, 0]], Y[T[:, 0]]
    area = (X[T[:, 1]] - ax) * (Y[T[:, 2]] - ay) - (X[T[:, 2]] - ax) * (Y[T[:, 1]] - ay)
    T[area < 0] = T[area < 0][:, ::-1]
    me = bpy.data.meshes.new(name)
    me.from_pydata(np.stack([X, Y, Z], 1).tolist(), [], T.tolist())
    me.validate()
    me.shade_smooth()
    me.materials.append(mat)
    return B['new_obj'](name, me, coll)


def place(ob, mat4, parent=None):
    """Set a world transform; with a parent, keep it through the parent inverse."""
    ob.matrix_world = mat4
    if parent is not None:
        ob.parent = parent
        ob.matrix_parent_inverse = parent.matrix_world.inverted()
        ob.matrix_world = mat4


# ================================================================ shells
def rr_shell(name, profile, coll, mats, inner, tiles, seg=16):
    """Sweep a closed cross-section around the case outline: each profile point (d, z) becomes
    a ring offset d from the outer face at height z; the first and last rings are capped.
    inner(p0, p1) -> True puts that band (and an adjoining cap) in the second material.
    UVs wrap the bands like a covering: u runs round the case (a whole number of texture tiles,
    so the join is seamless), v runs along the cross-section; the caps are mapped flat.
    tiles = physical texture tile size (m) of each material."""
    bm = bmesh.new()
    rings = [[bm.verts.new((x, y, z)) for x, y in rr_points(HW, HD, RC, d, seg)] for d, z in profile]
    n = len(rings[0])
    where = {}
    for k, R in enumerate(rings):
        for j, v in enumerate(R):
            where[v] = (k, j)
    outer = rr_points(HW, HD, RC, 0.0, seg)
    s = [0.0]
    for j in range(n):
        a, b = outer[j], outer[(j + 1) % n]
        s.append(s[-1] + ((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2) ** 0.5)
    per = s[-1]
    p = [0.0]
    for a, b in zip(profile[:-1], profile[1:]):
        p.append(p[-1] + ((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2) ** 0.5)
    for k, (A, Bv) in enumerate(zip(rings[:-1], rings[1:])):
        mi = 1 if inner(profile[k], profile[k + 1]) else 0
        for j in range(n):
            j1 = (j + 1) % n
            bm.faces.new((A[j], A[j1], Bv[j1], Bv[j])).material_index = mi
    caps = [bm.faces.new(rings[0]), bm.faces.new(rings[-1][::-1])]
    caps[0].material_index = 1 if inner(profile[0], profile[1]) else 0
    caps[1].material_index = 1 if inner(profile[-2], profile[-1]) else 0
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    uvl = bm.loops.layers.uv.new("UVMap")
    for f in bm.faces:
        sc = UNIT_M / tiles[f.material_index]
        if f in caps:
            for lp in f.loops:
                lp[uvl].uv = (lp.vert.co.x * sc, lp.vert.co.y * sc)
            continue
        su = max(1, round(per * sc)) / per
        js = [where[lp.vert][1] for lp in f.loops]
        wrap = 0 in js and n - 1 in js
        for lp in f.loops:
            k, j = where[lp.vert]
            u = per if (wrap and j == 0) else s[j]
            lp[uvl].uv = (u * su, p[k] * sc)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.shade_smooth()
    me.set_sharp_from_angle(angle=radians(35))
    for m in mats:
        me.materials.append(m)
    return B['new_obj'](name, me, coll)


def _is_inner(p0, p1):
    return p0[0] <= -T_WALL + 1e-6 and p1[0] <= -T_WALL + 1e-6


# ================================================================ stitching
def _under_hardware(c):
    """The wall stitching stops short of the clasp and the hinge leaves."""
    if c.y < 0:
        return abs(c.x) < 0.52
    return abs(abs(c.x) - (HW - 2.3)) < 0.6


def stitches(name, rows, coll, mat, pitch=0.2, length=0.15, width=0.034, height=0.016):
    # life size: 3 mm stitch pitch, 2.2 mm stitches of 0.5 mm thread
    """Saddle stitching: one small lozenge of thread per stitch.
    rows: list of (2D loop along the case, z, 'up' | 'out')."""
    bm = bmesh.new()
    for loop2d, z, kind in rows:
        pts = B['uniform'](loop2d, pitch)
        n = len(pts)
        for i in range(n):
            p0, p1 = Vector(pts[i - 1]), Vector(pts[(i + 1) % n])
            t2 = (p1 - p0).normalized()
            c = Vector((pts[i][0], pts[i][1], z))
            if kind == 'out' and _under_hardware(c):
                continue
            t = Vector((t2.x, t2.y, 0.0))
            nr = Vector((0.0, 0.0, 1.0)) if kind == 'up' else Vector((t2.y, -t2.x, 0.0))
            b = nr.cross(t)
            tip0 = bm.verts.new(c - t * (length / 2) - nr * 0.004)
            tip1 = bm.verts.new(c + t * (length / 2) - nr * 0.004)
            rings = []
            for f in (-0.22, 0.22):
                o = c + t * (length * f)
                rings.append([bm.verts.new(o + b * (width / 2)), bm.verts.new(o + nr * height),
                              bm.verts.new(o - b * (width / 2)), bm.verts.new(o - nr * (height * 0.3))])
            A, C = rings
            for j in range(4):
                j1 = (j + 1) % 4
                bm.faces.new((tip0, A[j1], A[j]))
                bm.faces.new((A[j], A[j1], C[j1], C[j]))
                bm.faces.new((C[j], C[j1], tip1))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.shade_smooth()
    me.materials.append(mat)
    return B['new_obj'](name, me, coll)


# ================================================================ materials
def _bump(nt, b, height_out, strength, distance, socket='Normal'):
    bump = nt.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = strength
    bump.inputs['Distance'].default_value = distance
    nt.links.new(height_out, bump.inputs['Height'])
    nt.links.new(bump.outputs['Normal'], b.inputs[socket])


def _bsdf(m):
    return next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')


def _noise_bump(m, scale, strength, distance, detail=3.0):
    nt, b = m.node_tree, _bsdf(m)
    tc = nt.nodes.new('ShaderNodeTexCoord')
    nz = nt.nodes.new('ShaderNodeTexNoise')
    nz.inputs['Scale'].default_value = scale
    nz.inputs['Detail'].default_value = detail
    nt.links.new(tc.outputs['Object'], nz.inputs['Vector'])
    _bump(nt, b, nz.outputs['Fac'], strength, distance)


# ---------------------------------------------------------------- textures from the BlendKit scans
def _pixels(path):
    im = bpy.data.images.load(path, check_existing=True)
    w, h = im.size
    a = np.empty(w * h * 4, np.float32)
    im.pixels.foreach_get(a)
    return a.reshape(h, w, 4)[:, :, :3]


def _crop(a, frac, size):
    """Centre crop covering `frac` of the tile, resampled (bilinear) to size x size."""
    h, w = a.shape[:2]
    cw, ch = max(8, int(round(w * frac))), max(8, int(round(h * frac)))
    c = a[(h - ch) // 2:(h - ch) // 2 + ch, (w - cw) // 2:(w - cw) // 2 + cw]
    ys, xs = np.linspace(0, ch - 1, size), np.linspace(0, cw - 1, size)
    y0, x0 = np.floor(ys).astype(int), np.floor(xs).astype(int)
    y1, x1 = np.minimum(y0 + 1, ch - 1), np.minimum(x0 + 1, cw - 1)
    fy, fx = (ys - y0)[:, None, None], (xs - x0)[None, :, None]
    top = c[y0][:, x0] * (1 - fx) + c[y0][:, x1] * fx
    bot = c[y1][:, x0] * (1 - fx) + c[y1][:, x1] * fx
    return top * (1 - fy) + bot * fy


def _lowpass(a, cells=48):
    """Very soft, tile-safe blur: block means, then wrap-around bilinear back up."""
    h = a.shape[0]
    k = h // cells
    m = a[:cells * k, :cells * k].reshape(cells, k, cells, k, -1).mean((1, 3))
    t = (np.arange(h) + 0.5) / k - 0.5
    i0 = np.floor(t).astype(int)
    f = (t - i0).astype(np.float32)
    i0, i1 = i0 % cells, (i0 + 1) % cells
    fy, fx = f[:, None, None], f[None, :, None]
    top = m[i0][:, i0] * (1 - fx) + m[i0][:, i1] * fx
    bot = m[i1][:, i0] * (1 - fx) + m[i1][:, i1] * fx
    return top * (1 - fy) + bot * fy


def _save(rgb, path, non_color):
    h, w = rgb.shape[:2]
    name = os.path.basename(path)
    old = bpy.data.images.get(name)
    if old:
        bpy.data.images.remove(old)
    im = bpy.data.images.new(name + "__tmp", w, h, alpha=False)
    px = np.concatenate([np.clip(rgb, 0, 1), np.ones((h, w, 1), np.float32)], 2).astype(np.float32)
    im.pixels.foreach_set(px.ravel())
    im.filepath_raw = path
    im.file_format = 'PNG' if path.endswith(".png") else 'JPEG'
    im.save(quality=92)
    bpy.data.images.remove(im)


def case_texture(kind, channel):
    """Life-size texture for the case, made once from the BlendKit scan and kept in textures/."""
    path = os.path.join(TEX_DIR, f"{kind}_{channel}." + ("png" if channel == "normal" else "jpg"))
    if not os.path.exists(path):
        S = SOURCES[kind]
        os.makedirs(TEX_DIR, exist_ok=True)
        a = _crop(_pixels(os.path.join(_BK, S[channel])), 1.0, S["size"])   # the whole (tileable) tile
        fl = S.get("flatten", 0.0)       # how much of the scan's large blotches to take out
        if channel == "color":            # keep the scan's fine light and shade, re-dye it
            L = a @ np.array([0.2126, 0.7152, 0.0722], np.float32)
            low = np.maximum(_lowpass(L[..., None])[..., 0], 1e-4)
            t = (L / low) * (low / max(L.mean(), 1e-4)) ** (1.0 - fl)
            a = np.array(B['hexcol'](S["tint"])[:3], np.float32) ** (1 / 2.2) * (t ** S["contrast"])[..., None]
        elif channel == "rough":
            r = a[..., :1]
            r = r - fl * (_lowpass(r) - r.mean())
            a = np.repeat(r, 3, 2)
        elif channel == "normal":
            if S["normal_dx"]:
                a[..., 1] = 1.0 - a[..., 1]   # DirectX -> OpenGL (glTF) green
            if fl:                            # drop the upholstery's big wrinkles, keep the grain
                xy = a[..., :2] - fl * (_lowpass(a[..., :2]) - 0.5)
                z = np.sqrt(np.clip(1.0 - ((xy - 0.5) * 2) ** 2 @ np.ones(2, np.float32), 0, 1))
                a = np.concatenate([xy, (z * 0.5 + 0.5)[..., None]], 2)
        _save(a, path, channel != "color")
    im = bpy.data.images.load(path, check_existing=True)
    im.colorspace_settings.name = 'sRGB' if channel == "color" else 'Non-Color'
    return im


def tex_material(name, kind, normal_strength=1.0, maps=("color", "rough", "normal"), **vals):
    m = B['principled'](name, "#ffffff", rough=0.5)
    nt, b = m.node_tree, _bsdf(m)
    uv = nt.nodes.new('ShaderNodeUVMap')
    uv.location = (-900, 0)
    nodes = {}
    for k, ch in enumerate(maps):
        t = nt.nodes.new('ShaderNodeTexImage')
        t.image = case_texture(kind, ch)
        t.location = (-600, 300 - 300 * k)
        nt.links.new(uv.outputs['UV'], t.inputs['Vector'])
        nodes[ch] = t
    nt.links.new(nodes["color"].outputs['Color'], b.inputs['Base Color'])
    if "rough" in nodes:
        nt.links.new(nodes["rough"].outputs['Color'], b.inputs['Roughness'])
    if "normal" in nodes:
        nm = nt.nodes.new('ShaderNodeNormalMap')
        nm.location = (-250, -350)
        nm.inputs['Strength'].default_value = normal_strength
        nt.links.new(nodes["normal"].outputs['Color'], nm.inputs['Color'])
        nt.links.new(nm.outputs['Normal'], b.inputs['Normal'])
    for k, v in vals.items():
        b.inputs[k].default_value = B['hexcol'](v) if isinstance(v, str) else v
    return m


def set_uvs(ob, kind):
    """Life-size UVs projected straight down (cushion, lining): one UV unit = one texture tile."""
    me = ob.data
    while me.uv_layers:
        me.uv_layers.remove(me.uv_layers[0])
    layer = me.uv_layers.new(name="UVMap")
    co = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get('co', co)
    lv = np.empty(len(me.loops), np.int64)
    me.loops.foreach_get('vertex_index', lv)
    P = co.reshape(-1, 3)[lv] * (UNIT_M / SOURCES[kind]["tile_m"])
    layer.data.foreach_set('uv', P[:, :2].ravel())


def case_materials():
    M = B['base_materials']()
    lea = tex_material("KC_Leather", "leather", 0.32, **{'Coat Weight': 0.2, 'Coat Roughness': 0.35,
                                                        'Sheen Weight': 0.1, 'Sheen Tint': "#8a78d0"})
    vel = tex_material("KC_Velvet", "velvet", 0.45, **{'Sheen Weight': 1.0, 'Sheen Roughness': 0.35,
                                                      'Sheen Tint': "#9a86e0", 'Specular IOR Level': 0.15})
    # satin: the scan's normal and roughness maps hold nothing but JPEG block noise (a few grey
    # levels in 8 px squares), which glints as a blocky pattern at grazing angles. Real satin's
    # weave is far too fine to see; its look is the padding, the sheen and an even gloss.
    sat = tex_material("KC_Satin", "satin", maps=("color",), **{'Metallic': 0.45, 'Roughness': 0.3,
                                                                'Sheen Weight': 0.5, 'Sheen Tint': "#d4c8ff"})
    thr = B['principled']("KC_Thread", "#5b4c9c", rough=0.75)
    _bsdf(thr).inputs['Sheen Weight'].default_value = 0.5
    hw = B['principled']("KC_Hardware", "#d9d5cc", metallic=1.0, rough=0.14)
    nickel = bpy.data.materials.get("Polished Nickel")      # BlendKit (Abin Suresh), renders only
    floor = B['principled']("KC_Floor", "#0c0a16", rough=0.75)
    return dict(M, leather=lea, velvet=vel, satin=sat, thread=thr, hardware=nickel or hw,
                hardware_web=hw, floor=floor)


# materials the glTF exporter can't read, and what the web file gets instead
EXPORT_SUBST = {"Polished Nickel": "KC_Hardware"}


# ================================================================ scene
def case_scene():
    sc = bpy.data.scenes.get(SCENE) or bpy.data.scenes.new(SCENE)
    win = bpy.context.window or bpy.context.window_manager.windows[0]
    win.scene = sc
    sc.render.engine = 'CYCLES'
    try:
        sc.cycles.device = 'GPU'
    except Exception:
        pass
    sc.cycles.samples = 128
    sc.cycles.use_denoising = True
    sc.render.resolution_x, sc.render.resolution_y = 1920, 1080
    sc.render.resolution_percentage = 100
    vt = [e.identifier for e in sc.view_settings.bl_rna.properties['view_transform'].enum_items]
    sc.view_settings.view_transform = 'Khronos PBR Neutral' if 'Khronos PBR Neutral' in vt else 'Standard'
    sc.frame_start = sc.frame_end = 1
    # studio HDRI (BlendKit / Poly Haven) lights and reflects; the camera sees a dark backdrop
    w = bpy.data.worlds.get("Case World") or bpy.data.worlds.new("Case World")
    sc.world = w
    if w.node_tree is None:
        try:
            w.use_nodes = True
        except Exception:
            pass
    nt = w.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputWorld')
    mix = nt.nodes.new('ShaderNodeMixShader')
    lp = nt.nodes.new('ShaderNodeLightPath')
    dark = nt.nodes.new('ShaderNodeBackground')
    dark.inputs['Color'].default_value = (0.012, 0.009, 0.025, 1.0)
    env = nt.nodes.new('ShaderNodeBackground')
    env.inputs['Strength'].default_value = 0.9
    if os.path.exists(HDRI):
        tex = nt.nodes.new('ShaderNodeTexEnvironment')
        tex.image = bpy.data.images.load(HDRI, check_existing=True)
        nt.links.new(tex.outputs['Color'], env.inputs['Color'])
    nt.links.new(lp.outputs['Is Camera Ray'], mix.inputs['Fac'])
    nt.links.new(env.outputs['Background'], mix.inputs[1])
    nt.links.new(dark.outputs['Background'], mix.inputs[2])
    nt.links.new(mix.outputs['Shader'], out.inputs['Surface'])
    return sc


def export_hdri(path=None, width=1024):
    """Half-size Radiance .hdr of the photographed studio HDRI.  Not used by the web viewer any more:
    its badges mirrored the room (doorway, stands, rails); web/studio.hdr comes from make_studio.mjs."""
    path = path or os.path.join(HERE, "web", "studio.hdr")
    src = bpy.data.images.load(HDRI, check_existing=True)
    w, h = src.size
    a = np.empty(w * h * 4, np.float32)
    src.pixels.foreach_get(a)
    a = a.reshape(h, w, 4)
    k = w // width
    a = a[:h // k * k, :w // k * k].reshape(h // k, k, w // k, k, 4).mean((1, 3))
    im = bpy.data.images.new("studio_web", a.shape[1], a.shape[0], alpha=False, float_buffer=True)
    im.pixels.foreach_set(a.astype(np.float32).ravel())
    im.filepath_raw = path
    im.file_format = 'HDR'
    im.save()
    bpy.data.images.remove(im)
    return {"path": path, "bytes": os.path.getsize(path)}


def stage(coll, M):
    me = bpy.data.meshes.new("Case_Floor")
    s = 400.0
    me.from_pydata([(-s, -s, 0), (s, -s, 0), (s, s, 0), (-s, s, 0)], [], [(0, 1, 2, 3)])
    me.materials.append(M['floor'])
    B['new_obj']("Case_Floor", me, coll, None, (0, 0, -0.001))
    lid_c = (0.0, HD + 0.5, HB + 3.0)
    B['area_light']("Case_Key", coll, (-9.0, -9.0, 14.0), (0, 0, 0.8), 1800, 8.0)
    B['area_light']("Case_LidGlow", coll, (0.0, -7.0, 5.5), lid_c, 300, 10.0, color=(0.85, 0.78, 1.0))
    B['area_light']("Case_Rim", coll, (0.0, 12.0, 11.0), (0, 0, 1.0), 1200, 14.0, 3.0, color=(0.8, 0.75, 1.0))
    cam = B['camera']("Case_Cam", coll, (0.0, -18.5, 12.0), lens=38.0)
    B['look_at'](cam, (0.0, 1.2, 2.7))
    return cam


# ================================================================ badges
def build_badges(coll, M):
    """Build each badge into its slot; returns a list of pocket records."""
    old_res = B['RES']
    B['RES'] = CASE_RES
    out = []
    try:
        for i, (name, fn, s) in enumerate(B['LAYOUT']):
            emp = bpy.data.objects.new("Case_Badge_" + name, None)
            emp.empty_display_type = 'PLAIN_AXES'
            emp.empty_display_size = 0.4
            emp["badge"] = name
            coll.objects.link(emp)
            outline = fn(coll, emp, M)
            B['add_back'](coll, emp, mirror=name in B['BACK_MIRRORED'])
            x, y = slot_xy(i)
            emp.location = (x, y, Z_MID)
            emp.scale = (s, s, s)
            out.append({"name": name, "emp": emp, "cx": x, "cy": y,
                        "poly": [(x + s * px, y + s * py) for px, py in outline]})
    finally:
        B['RES'] = old_res
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    for P in out:
        verts, polys = [], []
        for o in P["emp"].children:
            if o.type != 'MESH':
                continue
            oe = o.evaluated_get(dg)
            me = oe.to_mesh()
            mw = o.matrix_world
            k = len(verts)
            verts.extend(mw @ v.co for v in me.vertices)
            polys.extend([k + i for i in p.vertices] for p in me.polygons)
            oe.to_mesh_clear()
        P["bvh"] = BVHTree.FromPolygons(verts, polys)
        xs = [p[0] for p in P["poly"]]
        ys = [p[1] for p in P["poly"]]
        P["box"] = (min(xs), max(xs), min(ys), max(ys))
        per = sum(((P["poly"][i][0] - P["poly"][i - 1][0]) ** 2 + (P["poly"][i][1] - P["poly"][i - 1][1]) ** 2) ** 0.5
                  for i in range(len(P["poly"])))
        P["waves"] = max(8, round(per / 0.3))
    return out


def underside(P, x, y):
    """Height of the badge's underside above each point (inf where the badge isn't overhead)."""
    z = np.full(len(x), np.inf)
    up = Vector((0.0, 0.0, 1.0))
    for k in range(len(x)):
        hit = P["bvh"].ray_cast(Vector((x[k], y[k], -1.0)), up)
        if hit[0] is not None:
            z[k] = hit[0].z
    return z


# ================================================================ cushion
QUILT_X = (-PITCH, 0.0, PITCH)


def gathers(X, Y, n1, dwp, wavelength, amp, reach):
    """Fabric gathered where it is tucked into the walls: folds run in from the wall, with
    uneven spacing and depth, and die out `reach` away from it."""
    wfb = 1.0 / (1.0 + np.exp(((HD_IN - np.abs(Y)) - (HW_IN - np.abs(X))) / 0.06))
    k = 2 * pi / wavelength
    fold = lambda u, sd: ((0.5 + 0.5 * np.sin(u * k + 3.2 * noise2(u, u * 0 + sd, 0.55, sd))) ** 2
                          * (0.35 + 0.65 * (0.5 + 0.5 * noise2(u, u * 0 - sd, 1.3, sd + 2.0))))
    wav = wfb * fold(X, 4.0) + (1 - wfb) * fold(Y, 9.0)
    tuck = (1.0 - np.exp(-dwp / 0.022)) * np.exp(-dwp / reach)
    return amp * tuck * wav * (0.75 + 0.5 * n1)


def cushion_z(X, Y, pockets):
    dw = -rr_sdf(X, Y, HW_IN, HD_IN, RC_IN)
    dwp = np.maximum(dw, 0.0)
    pw = ease(dw / 0.5, 0.55)                          # stuffed roll down into the walls
    dcr = np.min(np.stack([np.abs(X - c) for c in QUILT_X] + [np.abs(Y)]), 0)
    # quilting: each cell domes up from a pinched stitch line; the stitches pucker it slightly
    along = np.where(np.abs(Y) < np.min(np.stack([np.abs(X - c) for c in QUILT_X]), 0), X, Y)
    pucker = 1.0 + 0.12 * np.sin(along * (2 * pi / 0.22)) * np.exp(-dcr / 0.05)
    pc = CREASE + (1.0 - CREASE) * ease(dcr / 0.95, 0.5) / pucker
    n1 = noise2(X, Y, 0.9, 3.1)
    n2 = noise2(X, Y, 3.7, 8.4)
    top = Z_SEAM + PUFF * pw * pc + pw * (0.008 * n1 + 0.0025 * n2)
    top -= gathers(X, Y, n1, dwp, 0.34, 0.016, 0.15)
    edge = Z_MID - EDGE_SINK
    pad = S0 + LIP + 0.4
    near = []
    for P in pockets:              # pass 1: the stuffing a badge pushes aside swells up round it
        x0, x1, y0, y1 = P["box"]
        m = np.nonzero((X > x0 - pad) & (X < x1 + pad) & (Y > y0 - pad) & (Y < y1 + pad))[0]
        s = poly_sdist(X[m], Y[m], P["poly"]) - S0
        top[m] += BULGE * np.exp(-((s - 0.13) / 0.16) ** 2) * (s > 0) * pw[m]
        near.append((P, m, s))
    z = top.copy()
    for P, m, s in near:           # pass 2: press each badge in
        xm, ym = X[m], Y[m]
        g = ease(s / LIP, 0.6)
        th = np.arctan2(ym - P["cy"], xm - P["cx"])
        u = np.clip(s / 0.05, 0.0, None)
        crinkle = 0.007 * (0.5 + 0.5 * np.sin(P["waves"] * th + 2.0 * n1[m])) * u * np.exp(1.0 - u)
        lip = edge + (top[m] - edge) * g - crinkle
        floor = np.full(len(xm), edge)
        inside = s <= 0.0
        floor[inside] = np.minimum(edge, underside(P, xm[inside], ym[inside]) - 0.004)
        z[m] = np.minimum(z[m], np.where(inside, floor, lip))
    return z


def build_cushion(coll, mat, pockets):
    loops, lines = [], []
    wall_d = (-0.006, 0.006, 0.016, 0.03, 0.05, 0.08, 0.12, 0.17, 0.24, 0.32)
    for dw in wall_d:
        loops.append(B['uniform'](rr_points(HW_IN, HD_IN, RC_IN, -dw, seg=24), 0.04))
    rings = (-0.1, -0.05, -0.02, 0.0, S0, S0 + 0.006, S0 + 0.016, S0 + 0.032, S0 + 0.055,
             S0 + 0.085, S0 + 0.125, S0 + 0.17)
    for P in pockets:
        for d in rings:
            L = B['offset'](P["poly"], d, miter_limit=1.6) if d else P["poly"]
            loops.append(B['uniform'](L, 0.03))
    # quilting creases: the pinch line plus guides either side
    ylim, xlim = HD_IN - 0.33, HW_IN - 0.33
    for o in (0.0, -0.02, 0.02, -0.05, 0.05, -0.1, 0.1):
        for c in QUILT_X:
            lines.append(B['resample']([(c + o, -ylim), (c + o, ylim)], 0.03, closed=False))
        lines.append(B['resample']([(-xlim, o), (xlim, o)], 0.03, closed=False))
    fx, fy = hex_fill(-HW_IN, HW_IN, -HD_IN, HD_IN, 0.06)
    dw = -rr_sdf(fx, fy, HW_IN, HD_IN, RC_IN)
    dcr = np.min(np.stack([np.abs(fx - c) for c in QUILT_X] + [np.abs(fy)]), 0)
    ok = (dw > 0.36) & (dcr > 0.13)
    for P in pockets:
        x0, x1, y0, y1 = P["box"]
        m = ok & (fx > x0 - 0.3) & (fx < x1 + 0.3) & (fy > y0 - 0.3) & (fy < y1 + 0.3)
        s = poly_sdist(fx[m], fy[m], P["poly"])
        bad = (s > -0.13) & (s < S0 + 0.2)
        idx = np.nonzero(m)[0]
        ok[idx[bad]] = False
    keep = lambda cx, cy: rr_sdf(cx, cy, HW_IN, HD_IN, RC_IN) < 0.006
    return field_mesh("Case_Cushion", loops, lines, fx[ok], fy[ok], keep,
                      lambda X, Y: cushion_z(X, Y, pockets), coll, mat)


# ================================================================ lid lining
def lining_z(X, Y):
    """One smooth padded pillow: a stuffed roll down into each wall and a faint crown.
    The roll is the product of the two wall profiles, not a distance to the rounded corner:
    that distance has a ridge running in from each corner, which showed as a diagonal fold."""
    L = 0.75
    pw = ease((HW_IN - np.abs(X)) / L, 0.6) * ease((HD_IN - np.abs(Y)) / L, 0.6)
    crown = np.clip(1.0 - (X / HW_IN) ** 2, 0.0, 1.0) * np.clip(1.0 - (Y / HD_IN) ** 2, 0.0, 1.0)
    return LINING_PUFF * pw * (0.85 + 0.15 * crown)


def exact_normals(ob, zfn, eps=1e-4):
    """Shade a height-field mesh with the field's own normals, not the facet average."""
    me = ob.data
    co = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get('co', co)
    X, Y = co[0::3], co[1::3]
    gx = (zfn(X + eps, Y) - zfn(X - eps, Y)) / (2 * eps)
    gy = (zfn(X, Y + eps) - zfn(X, Y - eps)) / (2 * eps)
    n = np.stack([-gx, -gy, np.ones_like(gx)], 1)
    n /= np.linalg.norm(n, axis=1)[:, None]
    me.normals_split_custom_set_from_vertices(n.tolist())
    return ob


def build_lining(coll, mat):
    loops = [B['uniform'](rr_points(HW_IN, HD_IN, RC_IN, -dw, seg=24), 0.045)
             for dw in (-0.006, 0.008, 0.022, 0.045, 0.08, 0.13, 0.2, 0.3)]
    fx, fy = hex_fill(-HW_IN, HW_IN, -HD_IN, HD_IN, 0.065)
    ok = -rr_sdf(fx, fy, HW_IN, HD_IN, RC_IN) > 0.34
    keep = lambda cx, cy: rr_sdf(cx, cy, HW_IN, HD_IN, RC_IN) < 0.006
    ob = field_mesh("Case_Lining", loops, [], fx[ok], fy[ok], keep, lining_z, coll, mat)
    return exact_normals(ob, lining_z)


# ================================================================ hardware
def plate(name, hx, hz, coll, M, loc, facing, parent=None, t=0.004):
    """Rounded metal plate standing on a wall; facing +1 = back (+Y) wall, -1 = front wall."""
    ob = B['metal'](name, [rr_points(hx, hz, min(hx, hz) * 0.45, seg=6)], coll, None, M['hardware'],
                    ext=t, bev=0.004, z=0.0)
    place(ob, Matrix.Translation(loc) @ Matrix.Rotation(facing * pi / 2, 4, 'X'), parent)
    return ob


def barrel(name, p0, p1, radius, coll, mat, segs=64, edge=0.3):
    """Smooth metal cylinder from p0 to p1 with softly rounded rims (hinge barrels, clasp button).
    64 sides, so its highlights stay round instead of breaking into facets."""
    a, b = Vector(p0), Vector(p1)
    L = (b - a).length
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs,
                          radius1=radius, radius2=radius, depth=L)
    bm.normal_update()
    rim = [e for e in bm.edges if len(e.link_faces) == 2
           and abs(e.link_faces[0].normal.dot(e.link_faces[1].normal)) < 0.5]
    bmesh.ops.bevel(bm, geom=rim, offset=min(radius, L / 2) * edge, segments=3, profile=0.5,
                    affect='EDGES')
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    q = Vector((0.0, 0.0, 1.0)).rotation_difference((b - a).normalized())
    me.transform(Matrix.Translation((a + b) / 2) @ q.to_matrix().to_4x4())
    me.shade_smooth()
    me.materials.append(mat)
    ob = B['new_obj'](name, me, coll, None)
    B['weighted_normals'](ob)
    return ob


def build_hardware(coll, M, pivot):
    # life size: 15 mm hinges with 2 mm barrels, a 13 mm push clasp
    for sx, tag in ((-1, "L"), (1, "R")):
        x0 = sx * (HW - 2.3)
        plate(f"Case_Hinge_{tag}_Leaf_Base", 0.5, 0.15, coll, M, (x0, HD + 0.009, HB - 0.175), 1)
        plate(f"Case_Hinge_{tag}_Leaf_Lid", 0.5, 0.15, coll, M, (x0, HD + 0.009, HB + 0.175), 1, pivot)
        build_knuckles(tag, x0, coll, M, pivot)
    plate("Case_Clasp_Base", 0.44, 0.13, coll, M, (0.0, -HD - 0.009, HB - 0.17), -1)
    plate("Case_Clasp_Lid", 0.3, 0.12, coll, M, (0.0, -HD - 0.009, HB + 0.15), -1, pivot)
    return build_button(coll, M)


def build_knuckles(tag, x0, coll, M, pivot):
    for k, (a, b) in enumerate(((-0.5, -0.174), (-0.164, 0.164), (0.174, 0.5))):
        kn = barrel(f"Case_Hinge_{tag}_Knuckle_{k}", (x0 + a, HD + HINGE_R, HB), (x0 + b, HD + HINGE_R, HB),
                    HINGE_R, coll, M['hardware'])
        if k == 1:
            place(kn, kn.matrix_world.copy(), pivot)


def build_button(coll, M):
    btn = barrel("Case_Clasp_Button", (0.0, -HD - 0.016, HB - 0.17), (0.0, -HD - 0.042, HB - 0.17),
                 0.075, coll, M['hardware'], edge=0.45)
    return btn


# ================================================================ build
def build():
    sc = case_scene()
    B['purge_coll'](ROOT)
    root = bpy.data.collections.new(ROOT)
    sc.collection.children.link(root)
    model = bpy.data.collections.new(MODEL)
    root.children.link(model)
    bcoll = bpy.data.collections.new(BADGES)
    model.children.link(bcoll)
    stg = bpy.data.collections.new(STAGE)
    root.children.link(stg)
    M = case_materials()

    pockets = build_badges(bcoll, M)
    globals()['POCKETS'] = pockets          # the cushion simulation (cushion_sim.py) needs them

    # ---- base shell: bottom, outer wall, rim, velvet inner wall down to the hidden floor
    rb, ri = 0.07, 0.04
    base_prof = ([(-(T_WALL + 0.12), 0.0)]
                 + parc((-rb, rb), rb, -pi / 2, 0.0, 8)
                 + parc((-rb, HB - rb), rb, 0.0, pi / 2, 8)
                 + parc((-(T_WALL - ri), HB - ri), ri, pi / 2, pi, 8)
                 + [(-T_WALL, Z_FLOOR), (-(T_WALL + 0.12), Z_FLOOR)])
    TILES = [SOURCES["leather"]["tile_m"], SOURCES["velvet"]["tile_m"]]
    rr_shell("Case_Base", base_prof, model, [M['leather'], M['velvet']], _is_inner, TILES)
    set_uvs(build_cushion(model, M['velvet'], pockets), "velvet")
    stitches("Case_Stitch_Base", [(rr_points(HW, HD, RC, 0.0, seg=24), HB - 0.2, 'out')], model, M['thread'])

    # ---- lid, hung on the hinge barrel axis along the back
    pivot = bpy.data.objects.new("Lid_Pivot", None)
    pivot.empty_display_type = 'ARROWS'
    model.objects.link(pivot)
    pivot.location = (0.0, HD + HINGE_R, HB)
    bpy.context.view_layer.update()
    rt = 0.12
    lid_prof = (parc((-rt, TOP - rt), rt, pi / 2, 0.0, 10)       # the top cap is the whole flat top
                + parc((-ri, HB + ri), ri, 0.0, -pi / 2, 8)
                + parc((-(T_WALL - ri), HB + ri), ri, -pi / 2, -pi, 8)
                + [(-T_WALL, CEIL), (-(T_WALL + 0.12), CEIL)])
    lid = rr_shell("Case_Lid", lid_prof, model, [M['leather'], M['velvet']], _is_inner, TILES)
    place(lid, lid.matrix_world.copy(), pivot)
    st = stitches("Case_Stitch_Lid", [(rr_points(HW, HD, RC, -0.3, seg=24), TOP, 'up'),
                                      (rr_points(HW, HD, RC, 0.0, seg=24), HB + 0.2, 'out')], model, M['thread'])
    place(st, st.matrix_world.copy(), pivot)
    lining = build_lining(model, M['satin'])           # built facing up, hung facing down
    set_uvs(lining, "satin")
    place(lining, Matrix.Translation((0.0, 0.0, CEIL)) @ Matrix.Rotation(pi, 4, 'X'), pivot)

    build_hardware(model, M, pivot)

    cam = stage(stg, M)
    sc.camera = cam
    set_lid(LID_OPEN)
    cus = bpy.data.objects["Case_Cushion"].data
    lin = bpy.data.objects["Case_Lining"].data
    return {"size": (round(W, 3), round(D, 3), round(TOP, 3)),
            "cushion": (len(cus.vertices), len(cus.polygons)),
            "lining": (len(lin.vertices), len(lin.polygons))}


def set_lid(deg):
    bpy.data.objects["Lid_Pivot"].rotation_euler = (-radians(deg), 0.0, 0.0)


# ================================================================ export
def _flat_copy(m):
    """Copy of a material with every procedural input unplugged (glTF keeps plain values only)."""
    name = m.name + "_flat"
    old = bpy.data.materials.get(name)
    if old:
        bpy.data.materials.remove(old)
    c = m.copy()
    c.name = name
    nt = c.node_tree
    keep = {n for n in nt.nodes if n.type in ('BSDF_PRINCIPLED', 'OUTPUT_MATERIAL')}
    for n in list(nt.nodes):
        if n not in keep:
            nt.nodes.remove(n)
    return c


def export_glb(path=None):
    path = path or os.path.join(HERE, "web", GLB_NAME)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    sc = bpy.data.scenes[SCENE]
    win = bpy.context.window or bpy.context.window_manager.windows[0]
    win.scene = sc
    angle = degrees(-bpy.data.objects["Lid_Pivot"].rotation_euler.x)    # set_lid takes degrees
    if not bpy.data.materials.get("KC_Hardware"):       # only used by the web file, so it can get purged
        hw = B['principled']("KC_Hardware", "#d9d5cc", metallic=1.0, rough=0.14)
        hw.use_fake_user = True
    model = bpy.data.collections[MODEL]
    obs = list(model.all_objects)
    flats, swapped, data_swapped = {}, [], []
    try:
        set_lid(0.0)
        _swap_and_export(path, sc, obs, flats, swapped, data_swapped)
    finally:
        for ob, i in swapped:
            slot = ob.material_slots[i]
            slot.material = None
            slot.link = 'DATA'
        for me, i, m in data_swapped:
            me.materials[i] = m
        for m in flats.values():
            bpy.data.materials.remove(m)
        set_lid(angle)
    return {"path": path, "bytes": os.path.getsize(path)}


def _swap_and_export(path, sc, obs, flats, swapped, data_swapped):
    for ob in obs:
        if ob.type != 'MESH':
            continue
        for i, slot in enumerate(ob.material_slots):
            m = slot.material
            if not m or not m.node_tree:
                continue
            if m.name in EXPORT_SUBST:
                sub = bpy.data.materials[EXPORT_SUBST[m.name]]
            elif any(n.type == 'GROUP' or n.type == 'BUMP' for n in m.node_tree.nodes):
                if m.name not in flats:
                    flats[m.name] = _flat_copy(m)
                sub = flats[m.name]
            else:
                continue
            if ob.modifiers or len(ob.material_slots) > 1:
                # an evaluated (modified) mesh carries the data materials, so swap those
                if not any(me is ob.data and k == i for me, k, _m in data_swapped):
                    data_swapped.append((ob.data, i, m))
                    ob.data.materials[i] = sub
            else:
                slot.link = 'OBJECT'
                slot.material = sub
                swapped.append((ob, i))
    for o in sc.objects:
        o.select_set(False)
    for o in obs:
        o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=path, export_format='GLB', use_selection=True,
                              export_apply=True, export_animations=False, export_cameras=False,
                              export_lights=False, export_yup=True, export_extras=True,
                              export_image_format='WEBP', export_image_quality=90)


if __name__ == "__main__":
    INFO = build()
