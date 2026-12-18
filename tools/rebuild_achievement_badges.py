"""Rebuild only the achievement badges inside the finished case, then export web/achievements_case.glb.

Run inside Blender with achievement_badges.blend open (the Blender MCP: exec this file).  The cushion, lid and
textures stay as they are, so use it only when the badges' outlines are unchanged (materials, relief, the ring and
its corner guards); after an outline change rebuild the whole case so the pockets follow.  Then run
tools/compress_achievements.sh for the web copy.
"""
import bpy, bmesh, io, contextlib, time

HERE = r"C:\Users\koenb\Desktop\KANTO 3D BADGES"
p = HERE + r"\build_case.py"
ns = {"__name__": "kc_rebuild", "__file__": p, "BADGE_SET": "achievements"}
exec(compile(open(p, encoding="utf-8").read(), p, "exec"), ns)
B = ns['B']

t0 = time.time()
sc = bpy.data.scenes[ns['SCENE']]
win = bpy.context.window or bpy.context.window_manager.windows[0]
win.scene = sc
coll = bpy.data.collections[ns['BADGES']]


def transforms():
    return {o.name: (tuple(round(v, 5) for v in o.location), tuple(round(v, 5) for v in o.scale),
                     o.parent.name if o.parent else None)
            for o in coll.objects if o.type == 'EMPTY' and o.name.startswith("Case_Badge_")}


before = transforms()
for o in list(coll.objects):
    bpy.data.objects.remove(o, do_unlink=True)
for me in [m for m in bpy.data.meshes if m.users == 0]:
    bpy.data.meshes.remove(me)
for cu in [c for c in bpy.data.curves if c.users == 0]:
    bpy.data.curves.remove(cu)
M = ns['case_materials']()
ns['build_badges'](coll, M)
after = transforms()

checks = {}
dg = bpy.context.evaluated_depsgraph_get()
for o in coll.objects:
    if o.type != 'MESH' or o.name.endswith("_Rear") or not any(k in o.name for k in ("_Guards", "_Ring", "_Emblem", "_Body")):
        continue
    me = o.evaluated_get(dg).to_mesh()
    bm = bmesh.new()
    bm.from_mesh(me)
    checks[o.name] = dict(v=len(bm.verts), f=len(bm.faces), mats=[m.name for m in o.data.materials],
                          nonmanifold=sum(1 for e in bm.edges if not e.is_manifold),
                          zmax=round(max(v.co.z for v in bm.verts), 4))
    bm.free()
    o.evaluated_get(dg).to_mesh_clear()

buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    out = ns['export_glb']()
dups = sorted(o.name for o in coll.objects if '.0' in o.name)
result = {"export": out, "same_transforms": before == after, "dup_names": dups[:10], "checks": checks,
          "secs": round(time.time() - t0, 1)}
