"""One dark, moody scene per achievement badge, for animation.

Run inside Blender (achievement_badges.blend):
    ONLY = ['Beta']            # optional: limit to some badges
    exec(open(r'...\\build_float_scenes.py').read())

Each scene "Float · <title>" holds:
  * the badge as linked duplicates of the case's badge meshes (same mesh data and
    materials as the case, so edits to the badge show in both), standing upright;
  * FL_<key>_Anchor  - move this to place the badge;
    FL_<key>_Float   - the float.  Drivers on its location/rotation read its custom
                       properties (bob, drift, sway, nod, roll, loop, phase); nothing is
                       keyframed or baked.  All periods divide `loop`, so the motion
                       loops seamlessly over the scene's 240 frames;
  * a small Gobo Studio spot (film-noir blinds) raking across the badge and the wall,
    with a faint haze volume so the beam reads;
  * two thin rim strips behind the badge in the badge's own colour and a dim top kicker;
  * a dark curved backdrop, an 85 mm camera with depth of field, Cycles + AgX.
Re-running rebuilds the listed scenes (only objects this script tagged are removed).
"""
import importlib
import math

import bmesh
import bpy
from mathutils import Matrix, Vector

lm = importlib.import_module('bl_ext.user_default.gobo_studio.light_manager')
gvol = importlib.import_module('bl_ext.user_default.gobo_studio.volumetrics')

SRC = 'Kanto Case'
TAG = 'float_scene'
BADGES = [  # key, card title, accent (the card's accent colour)
    ('Member', 'Member', '#5470ff'),
    ('Beta', 'Beta Tester', '#c160ff'),
    ('FirstPack', 'First Pack', '#ff5a36'),
    ('GemMint', 'Gem Mint', '#ff5aa5'),
    ('Packs10', '10 Packs', '#2fc650'),
    ('Packs100', '100 Packs', '#2fc4e0'),
    ('Packs1000', '1K Packs', '#14b866'),
    ('Collector', 'Collector', '#ff3352'),
]
CFG = dict(
    centre=(0.0, 0.0, 2.3),            # badge centre
    cam=(0.0, -21.0, 2.55), lens=85.0, fstop=1.2,
    gobo_preset='abstract.noir_blinds',
    gobo_loc=(-4.5, -12.0, 5.5), gobo_aim=(0.0, 0.0, 2.3),
    gobo_energy=20000.0, gobo_size=16.0, gobo_blend=0.3, gobo_color=(0.80, 0.87, 1.0),
    haze=0.03,
    rim_energy=450.0, rim_x=3.0, rim_y=2.4, rim_z=2.6, rim_spread=35.0,
    top_energy=120.0,
    glint_energy=520.0,       # reflection-only card in front: what the stones and metal mirror
    world=(0.0022, 0.0024, 0.0034),
    loop=240,
)
CFG.update(globals().get('CFG_OVERRIDE', {}))


def lin(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]


def rim_colour(h):
    c = [0.78 * v + 0.22 for v in lin(h)]          # a little toward white
    m = max(c)
    return [v / m for v in c]


def aim(obj, target):
    d = Vector(target) - obj.location
    obj.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()


def tag(o, key):
    o[TAG] = key
    return o


# ------------------------------------------------------------ shared data
def world():
    w = bpy.data.worlds.get('FL_World') or bpy.data.worlds.new('FL_World')
    if w.node_tree is None:
        w.use_nodes = True
    bg = next(n for n in w.node_tree.nodes if n.type == 'BACKGROUND')
    bg.inputs['Color'].default_value = (*CFG['world'], 1.0)
    bg.inputs['Strength'].default_value = 1.0
    return w


def backdrop_mesh():
    me = bpy.data.meshes.get('FL_Cyc')
    if me:
        return me
    wall_y, r, h, w, front = 6.0, 3.0, 18.0, 22.0, -26.0
    prof = [(front, 0.0), (wall_y - r, 0.0)]
    for i in range(1, 16):
        a = math.pi / 2 * i / 16
        prof.append((wall_y - r + r * math.sin(a), r - r * math.cos(a)))
    prof += [(wall_y, r), (wall_y, h)]
    bm = bmesh.new()
    rows = [[bm.verts.new((x, y, z)) for (y, z) in prof] for x in (-w, w)]
    for i in range(len(prof) - 1):
        f = bm.faces.new((rows[0][i], rows[0][i + 1], rows[1][i + 1], rows[1][i]))
        f.smooth = True
    me = bpy.data.meshes.new('FL_Cyc')
    bm.to_mesh(me)
    bm.free()
    if me.polygons[0].normal.z < 0:        # floor faces up
        me.flip_normals()
    return me


def backdrop_material():
    m = bpy.data.materials.get('FL_Backdrop')
    if m:
        return m
    m = bpy.data.materials.new('FL_Backdrop')
    if m.node_tree is None:
        m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial'); out.location = (600, 0)
    bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled'); bsdf.location = (300, 0)
    bsdf.inputs['Roughness'].default_value = 0.62
    tc = nt.nodes.new('ShaderNodeTexCoord'); tc.location = (-700, 0)
    nz = nt.nodes.new('ShaderNodeTexNoise'); nz.location = (-480, 120)   # plaster-like mottling
    nz.inputs['Scale'].default_value = 0.9
    nz.inputs['Detail'].default_value = 8.0
    nz.inputs['Roughness'].default_value = 0.62
    ramp = nt.nodes.new('ShaderNodeValToRGB'); ramp.location = (-240, 160)
    ramp.color_ramp.elements[0].color = (0.030, 0.030, 0.034, 1)
    ramp.color_ramp.elements[1].color = (0.062, 0.060, 0.066, 1)
    fine = nt.nodes.new('ShaderNodeTexNoise'); fine.location = (-480, -160)
    fine.inputs['Scale'].default_value = 60.0
    fine.inputs['Detail'].default_value = 6.0
    bump = nt.nodes.new('ShaderNodeBump'); bump.location = (40, -180)
    bump.inputs['Strength'].default_value = 0.08
    nt.links.new(tc.outputs['Object'], nz.inputs['Vector'])
    nt.links.new(tc.outputs['Object'], fine.inputs['Vector'])
    nt.links.new(nz.outputs['Fac'], ramp.inputs['Fac'])
    nt.links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])
    nt.links.new(fine.outputs['Fac'], bump.inputs['Height'])
    nt.links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
    nt.links.new(bsdf.outputs[0], out.inputs['Surface'])
    return m


# ------------------------------------------------------------ per scene
def remove_scene(name):
    old = bpy.data.scenes.get(name)
    if not old:
        return
    for win in bpy.context.window_manager.windows:
        if win.scene == old:
            win.scene = bpy.data.scenes[SRC]
    for o in list(old.objects):
        if o.get(TAG) is not None or o.gobo_studio.role != 'NONE':
            bpy.data.objects.remove(o, do_unlink=True)
    for c in list(old.collection.children_recursive):
        if not c.all_objects:
            bpy.data.collections.remove(c)
    bpy.data.scenes.remove(old)


def render_settings(sc, key):
    sc.render.engine = 'CYCLES'
    c = sc.cycles
    c.device = 'GPU'
    c.samples = 256
    c.use_adaptive_sampling = True
    c.adaptive_threshold = 0.01
    c.use_denoising = True
    try:
        c.denoiser = 'OPTIX'
    except TypeError:
        pass
    c.max_bounces = 12
    c.diffuse_bounces = 3
    c.glossy_bounces = 6
    c.transmission_bounces = 12
    c.transparent_max_bounces = 8
    c.volume_bounces = 0
    c.caustics_reflective = False     # else the metal backs throw the rim colour all over the wall
    c.caustics_refractive = False
    c.blur_glossy = 0.5
    r = sc.render
    r.resolution_x, r.resolution_y, r.resolution_percentage = 1920, 1080, 100
    r.fps = 24
    sc.frame_start, sc.frame_end = 1, CFG['loop']
    sc.frame_current = 1
    r.use_motion_blur = True
    r.motion_blur_shutter = 0.5
    r.filepath = '//renders/float/%s/%s_' % (key, key)
    r.image_settings.file_format = 'PNG'
    sc.view_settings.view_transform = 'AgX'
    for look in ('AgX - Medium High Contrast', 'Medium High Contrast'):
        try:
            sc.view_settings.look = look
            break
        except TypeError:
            pass
    sc.view_settings.exposure = 0.0


def coll(sc, name):
    c = bpy.data.collections.new(name)
    sc.collection.children.link(c)
    return c


def float_rig(key, phase, c):
    anchor = tag(bpy.data.objects.new('FL_%s_Anchor' % key, None), key)
    anchor.empty_display_type = 'PLAIN_AXES'
    anchor.empty_display_size = 1.4
    anchor.location = CFG['centre']
    c.objects.link(anchor)
    fl = tag(bpy.data.objects.new('FL_%s_Float' % key, None), key)
    fl.empty_display_type = 'CIRCLE'
    fl.empty_display_size = 1.1
    fl.parent = anchor
    c.objects.link(fl)
    props = [  # name, value, min, max, description
        ('bob', 0.14, 0.0, 2.0, "Up-down travel (units, either way)"),
        ('drift', 0.05, 0.0, 2.0, "Side-to-side travel (units)"),
        ('sway', 10.0, 0.0, 90.0, "Turn left/right (degrees)"),
        ('nod', 4.0, 0.0, 45.0, "Tip toward/away from camera (degrees)"),
        ('roll', 3.0, 0.0, 45.0, "Tilt in its own plane (degrees)"),
        ('loop', float(CFG['loop']), 24.0, 2400.0, "Frames for one full cycle (the motion repeats exactly)"),
        ('phase', phase, 0.0, 1.0, "Where in the cycle frame 0 starts (0-1)"),
    ]
    for name, val, lo, hi, desc in props:
        fl[name] = val
        fl.id_properties_ui(name).update(min=lo, max=hi, soft_min=lo, soft_max=hi, description=desc)
    exprs = [
        ('location', 0, "drift*sin(2*pi*(frame/loop + phase + 0.25))"),
        ('location', 2, "bob*sin(2*pi*(2*frame/loop + phase))"),
        ('rotation_euler', 0, "radians(nod)*sin(2*pi*(2*frame/loop + phase + 0.15))"),
        ('rotation_euler', 1, "radians(roll)*sin(2*pi*(3*frame/loop + phase + 0.4))"),
        ('rotation_euler', 2, "radians(sway)*sin(2*pi*(frame/loop + phase))"),
    ]
    simple = True
    for path, idx, ex in exprs:
        d = fl.driver_add(path, idx).driver
        d.type = 'SCRIPTED'
        for name in ('bob', 'drift', 'sway', 'nod', 'roll', 'loop', 'phase'):
            if name in ex:
                v = d.variables.new()
                v.name = name
                v.type = 'SINGLE_PROP'
                v.targets[0].id_type = 'OBJECT'
                v.targets[0].id = fl
                v.targets[0].data_path = '["%s"]' % name
        d.expression = ex
        simple = simple and d.is_simple_expression
    return anchor, fl, simple


def badge_copy(key, fl, c):
    src = bpy.data.objects['Case_Badge_%s' % key]
    up = Matrix.Rotation(math.radians(90.0), 4, 'X')    # tray face (+Z) -> toward camera (-Y)
    out = []
    for ch in src.children:
        o = tag(ch.copy(), key)                         # shares mesh data and materials
        o.name = 'FL_' + ch.name
        c.objects.link(o)
        o.parent = fl
        o.matrix_parent_inverse = Matrix.Identity(4)
        o.matrix_basis = up @ ch.matrix_basis
        out.append(o)
    return out


def area(name, key, c, loc, target, size, size_y, energy, colour, spread=180.0, reflection_only=False, only=None):
    ld = bpy.data.lights.new(name, 'AREA')
    ld.shape = 'RECTANGLE'
    ld.size, ld.size_y = size, size_y
    ld.energy = energy
    ld.color = colour
    o = tag(bpy.data.objects.new(name, ld), key)
    c.objects.link(o)
    o.location = loc
    aim(o, target)
    ld.spread = math.radians(spread)
    o.visible_camera = False
    if only is not None:              # light linking: lights (and shows in) only these objects
        o.light_linking.receiver_collection = only
    if reflection_only:               # lights nothing; only seen in glossy/refraction
        o.visible_diffuse = False
        o.visible_volume_scatter = False
    return o


def build(key, title, accent, index):
    name = 'Float · %s' % title
    remove_scene(name)
    sc = bpy.data.scenes.new(name)
    render_settings(sc, key)
    sc.world = world()
    sc.unit_settings.system = bpy.data.scenes[SRC].unit_settings.system
    c_badge = coll(sc, 'FL %s Badge' % key)
    c_light = coll(sc, 'FL %s Lights' % key)
    c_set = coll(sc, 'FL %s Set' % key)

    anchor, fl, simple = float_rig(key, (index * 0.37) % 1.0, c_badge)
    badge_copy(key, fl, c_badge)

    cyc = tag(bpy.data.objects.new('FL_%s_Backdrop' % key, backdrop_mesh()), key)
    if not cyc.data.materials:
        cyc.data.materials.append(backdrop_material())
    c_set.objects.link(cyc)

    cd = bpy.data.cameras.new('FL_%s_Cam' % key)
    cd.lens = CFG['lens']
    cd.sensor_width = 36.0
    cd.clip_start, cd.clip_end = 0.5, 200.0
    cd.dof.use_dof = True
    cd.dof.focus_object = anchor
    cd.dof.aperture_fstop = CFG['fstop']
    cd.dof.aperture_blades = 7
    cam = tag(bpy.data.objects.new('FL_%s_Cam' % key, cd), key)
    c_set.objects.link(cam)
    cam.location = CFG['cam']
    aim(cam, CFG['centre'])
    sc.camera = cam

    rim = rim_colour(accent)
    cx, cy_, cz = CFG['centre']
    for side in (-1, 1):
        area('FL_%s_Rim_%s' % (key, 'L' if side < 0 else 'R'), key, c_light,
             (side * CFG['rim_x'], CFG['rim_y'], CFG['rim_z']), (cx, cy_ - 0.8, cz),
             0.22, 3.6, CFG['rim_energy'], rim, spread=CFG['rim_spread'], only=c_badge)
    area('FL_%s_Top' % key, key, c_light, (0.0, 1.2, 7.5), (cx, cy_, cz), 4.0, 1.2,
         CFG['top_energy'], (0.85, 0.9, 1.0), only=c_badge)
    area('FL_%s_Glint' % key, key, c_light, (1.5, -11.0, 6.5), (cx, cy_, cz), 7.0, 3.0,
         CFG['glint_energy'], (0.92, 0.95, 1.0), reflection_only=True, only=c_badge)

    # the gobo (Gobo Studio builds it in the window's scene)
    win = bpy.context.window_manager.windows[0]
    prev = win.scene
    win.scene = sc
    with bpy.context.temp_override(window=win):
        lo = lm.create_gobo(bpy.context, CFG['gobo_preset'], location=CFG['gobo_loc'], aim_point=CFG['gobo_aim'])
        lo.name = 'FL_%s_Gobo' % key
        ld = lo.data
        ld.energy = CFG['gobo_energy']
        ld.spot_size = math.radians(CFG['gobo_size'])
        ld.spot_blend = CFG['gobo_blend']
        ld.color = CFG['gobo_color']
        vol = None
        if CFG['haze'] > 0:
            vol = gvol.create_volume(bpy.context, lo)
            vol.material_slots[0].material.node_tree.nodes[gvol.VOL_NODE].inputs['Density'].default_value = CFG['haze']
    win.scene = prev
    for o in (lo, lo.gobo_studio.mask, vol):
        if o is not None:
            tag(o, key)
    return dict(scene=sc.name, simple_drivers=simple, gobo=lo.name)


ONLY = globals().get('ONLY')
REPORT = []
for i, (key, title, accent) in enumerate(BADGES):
    if ONLY and key not in ONLY:
        continue
    REPORT.append(build(key, title, accent, i))
