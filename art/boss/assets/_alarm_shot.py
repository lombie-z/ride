"""The alarm spiral as the rider sees it: whatever's landed in art/out/assets, placed on art/boss/road.py's run, with the bike, from the rider's seat, and set beside the image.
Not an asset, a check. Writes art/renders/assets/alarm_shot-<shot>.png, -px7.png and -ref.png.

  blender --background --factory-startup --python art/boss/assets/_alarm_shot.py -- gate,trap,void [lite]
"""
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.abspath(os.path.join(HERE, '..')))
sys.dont_write_bytecode = True
import _bossmats as B  # noqa: E402,F401
import _alarm as AL  # noqa: E402
import _common as A  # noqa: E402
import road as R  # noqa: E402

args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
WANT = (args[0] if args else 'gate,trap,void').split(',')
LITE = len(args) > 1 and args[1] == 'lite'
kit = A.begin()
scene = bpy.context.scene
scene.render.fps = 48
OUT = os.path.join(kit.ROOT_DIR, 'art', 'out', 'assets')
ROOTS = {}


def load(name):
    """The glb's nodes, as imported: returned by name, with whatever animation it has."""
    p = os.path.join(OUT, name + ('.lite' if LITE and os.path.exists(os.path.join(OUT, name + '.lite.glb')) else '') + '.glb')
    if not os.path.exists(p):
        p = os.path.join(OUT, name + '.glb')
    if not os.path.exists(p):
        print('not landed:', name)
        return None
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=p)
    return [o for o in bpy.data.objects if o not in before]


def template(name):
    """The meshes of a static piece: (mesh, local matrix)."""
    objs = load(name)
    if objs is None:
        return []
    bpy.context.view_layer.update()
    parts = [(o.data, o.matrix_world.copy()) for o in objs if o.type == 'MESH']
    for o in objs:
        o.hide_render = True
        o.hide_viewport = True
    return parts


def put(parts, m, name='p'):
    for me, local in parts:
        o = bpy.data.objects.new(name, me)
        scene.collection.objects.link(o)
        o.matrix_world = m @ local


def yawz(loc, a, scale=1.0, mirror=False):
    S = Matrix.Diagonal((scale, -scale if mirror else scale, scale, 1.0))
    return Matrix.Translation(Vector(loc)) @ Matrix.Rotation(a, 4, 'Z') @ S


def posed(name, t, dur=1.0):
    """An animated piece at clip time t: its meshes flattened to where they are then, for placing."""
    objs = load(name)
    if objs is None:
        return []
    scene.frame_set(int(round(t * dur * scene.render.fps)))
    bpy.context.view_layer.update()
    parts = [(o.data, o.matrix_world.copy()) for o in objs if o.type == 'MESH']
    for o in objs:
        o.hide_render = True
        o.hide_viewport = True
        if o.animation_data:
            o.animation_data_clear()
    return parts


r = R.get_run()
q = R.RUN
plan, au, av, ah = r['plan'], r['axis_u'], r['axis_v'], r['axis_h']
cx, cy, cz, a0 = AL.helix_true(R)
c = (cx, cy, cz)
print('helix: true centre', c, 'road.py', R.run_world(r['helix_centre'][0], r['helix_centre'][1], q['helix_z']), 'first angle', math.degrees(a0))
seg = math.radians(10)
dz = -q['lap_drop'] / 36.0
turn = 2 * math.pi * q['laps'] - math.radians(q['head'])
n = int(math.ceil(turn / seg))

deck, rail, wall = template('spiral_deck_10'), template('spiral_rail_in_10'), template('spiral_wall_10')
beacon = template('light_beacon_red')
for k in range(n):
    a = a0 + k * seg
    z = c[2] + k * dz
    m = yawz((c[0], c[1], z), a)
    put(deck, m)
    put(rail, m)
    if k < n - 2:
        put(wall, m)
    if k % 4 == 0:
        ri = q['helix_R'] - R.LANE - 0.3
        put(beacon, Matrix.Translation((c[0] + ri * math.cos(a), c[1] + ri * math.sin(a), z + 0.95)) @ Matrix.Diagonal((2.4, 2.4, 2.4, 1.0)))
put(template('spiral_lid'), Matrix.Translation((c[0], c[1], c[2] + q['lap_drop'] + 2.0)))
put(template('spiral_floor'), Matrix.Translation((c[0], c[1], c[2] - q['laps'] * q['lap_drop'] - q['lap_drop'] * abs(math.radians(q['head'])) / (2 * math.pi) - 6.0)))
put(template('alarm_service_road'), Matrix.Identity(4))


def centre(s):
    """The helix's centreline under s, heading: the origin of a gate or trap (the weave's on the line, not on them)."""
    g = lambda k: float(np.interp(s, r['fx'], r[k]))  # noqa: E731
    return R.run_world(g('axis_u'), g('axis_v'), g('z')), g('axis_h')


def window(s, s0, s1):
    return max(0.0, min(1.0, (s - s0) / (s1 - s0)))


# The bike.
before = set(bpy.data.objects)
bpy.ops.import_scene.gltf(filepath=os.path.join(kit.ROOT_DIR, 'public', 'models', 'bike5.glb'))
imp = set(bpy.data.objects) - before
bike = bpy.data.objects.new('BikeRoot', None)
scene.collection.objects.link(bike)
for o in imp:
    if o.parent is None:
        o.parent = bike

bike_lamp = bpy.data.objects.new('BikeLamp', bpy.data.lights.new('BikeLamp', 'POINT'))
scene.collection.objects.link(bike_lamp)
bike_lamp.data.color = (1.0, 0.4, 0.35)
bike_lamp.data.energy = 26.0
bike_lamp.data.use_shadow = False
w = bpy.data.worlds.new('Ambient')
w.use_nodes = True
w.node_tree.nodes['Background'].inputs['Color'].default_value = (0.012, 0.018, 0.034, 1)
scene.world = w
scene.render.engine = 'BLENDER_EEVEE'
scene.eevee.taa_render_samples = 16
scene.render.resolution_x, scene.render.resolution_y = 1280, 720
scene.view_settings.view_transform = 'Standard'
scene.view_settings.look = 'None'
cam = bpy.data.objects.new('Cam', bpy.data.cameras.new('Cam'))
scene.collection.objects.link(cam)
cam.data.clip_start = 0.05
cam.data.clip_end = 3000
cam.data.sensor_fit = 'VERTICAL'
scene.camera = cam


SHOTS = {
    'gate': {'run': r['gates'][1] - 17.0, 'look': 14.0, 'pitch': 2.0, 'ref': 'concept-boss-alarm-run', 'gate': 1},
    'gate_b': {'run': r['gates'][2] - 17.0, 'look': 14.0, 'pitch': 2.0, 'gate': 2},
    'gate_far': {'run': r['gates'][1] - 38.0, 'look': 22.0, 'pitch': 5.0, 'gate': 1},
    'gate_thru': {'run': r['gates'][1] - 3.5, 'look': 4.0, 'pitch': 3.0, 'gate': 1},
    'trap': {'run': r['traps'][1] - 16.0, 'look': 10.0, 'pitch': 7.0, 'ref': 'concept-boss-alarm-run', 'trap': 1},
    'trap_b': {'run': r['traps'][2] - 16.0, 'look': 10.0, 'pitch': 7.0, 'trap': 2},
    'void': {'run': r['traps'][0] + 44.0, 'look': 26.0, 'pitch': 3.0, 'ref': 'concept-boss-alarm-run'},
    'kerb': {'run': r['air'][0][0] - 22.0, 'look': 0.0, 'pitch': 3.0, 'plate': 0.0},
    'kerb_down': {'run': r['air'][0][0] - 10.0, 'look': 0.0, 'pitch': 5.0, 'plate': 1.0},
    'dive': {'run': r['air'][0][0] + 22.0, 'look': 0.0, 'pitch': 14.0},
    'mouth': {'run': r['s_helix0'] - 10.0, 'look': 8.0, 'pitch': 8.0},
    'tunnel': {'run': r['s_helix1'] + 22.0, 'look': 0.0, 'pitch': 3.0, 'tunnel': True},
}

placed = []
for name in WANT:
    sp = SHOTS[name]
    for o in placed:
        bpy.data.objects.remove(o)
    placed = []
    objs_before = set(bpy.data.objects)
    s = sp['run']
    # Every gate and trap as the scrub has them at this s (site's windows: road.py payload_run).
    for i, g in enumerate(r['gates']):
        if abs(g - s) > 120:
            continue
        t = window(s, g - 60.0, g - 4.0)
        loc, h = centre(g)
        put(posed('alarm_gate_slam', t), yawz(loc, h, mirror=i % 2 == 0), 'gate')
        st = load('alarm_stencil')
        if st:
            pick = [o for o in st if o.type == 'MESH' and o.name.startswith('stencil_S' + str(min(i, 2) + 1))]
            for o in st:
                o.hide_render = True
                o.hide_viewport = True
            # On the void-side pier: its front's at x -1.4, its middle at y 12.4 as built, 10.4 when the gate's mirrored.
            mm = yawz(loc, h) @ Matrix.Translation((-1.41, 10.4 if i % 2 == 0 else 12.4, 7.5)) @ Matrix.Rotation(math.pi / 2, 4, 'Z')
            put([(o.data, Matrix.Identity(4)) for o in pick], mm, 'stencil')
    for i, g in enumerate(r['traps']):
        if abs(g - s) > 120:
            continue
        t = window(s, g - 45.0, g - 8.0)
        loc, h = centre(g)
        put(posed('alarm_floor_trap', t), yawz(loc, h, mirror=i % 2 == 0), 'trap')
    if 'plate' in sp:
        put(posed('alarm_kerb_plate', sp['plate'], dur=0.4), Matrix.Identity(4), 'plate')
    if sp.get('tunnel'):
        base = lambda p: R.run_world(np.interp(p, plan, au), np.interp(p, plan, av), r['z_level'])  # noqa: E731
        tn = template('run_tunnel_12')
        p1 = r['p']['helix1']
        for i in range(int((r['p']['door'] - p1) // 12)):
            put(tn, Matrix.Translation(base(p1 + i * 12.0)), 'tunnel')
    placed = [o for o in bpy.data.objects if o not in objs_before]
    scene.frame_set(0)
    c_, f, t, up, rt = R.run_frame(s)
    xx = Vector(t).normalized()
    zz = (Vector(up) - xx * Vector(up).dot(xx)).normalized()
    yy = zz.cross(xx)
    m = Matrix((xx, yy, zz)).transposed().to_4x4()
    m.translation = Vector(f)
    look = sp.get('look', 0.0)
    turn_b = math.radians(look) * 0.62
    bike.matrix_world = Matrix.Translation(Vector(f)) @ Matrix.Rotation(turn_b, 4, Vector(zz)) @ Matrix.Translation(-Vector(f)) @ m
    eye = Vector(f) + zz * R.EYE_H - xx * 0.14
    pitch = math.radians(sp.get('pitch', R.VIEW_PITCH))
    la = math.radians(look)
    hv = xx * math.cos(la) + yy * math.sin(la)
    d = hv * math.cos(pitch) - zz * math.sin(pitch)
    u = zz * math.cos(pitch) + hv * math.sin(pitch)
    zc = -d
    xc = u.cross(zc)
    cm = Matrix((xc, u, zc)).transposed().to_4x4()
    cm.translation = eye
    cam.matrix_world = cm
    cam.data.angle_y = math.radians(sp.get('fov', R.VIEW_FOV))
    bike_lamp.location = Vector(f) + zz * 2.2 - xx * 0.8
    if os.environ.get('ALARM_NOBIKE'):
        bike.hide_render = True
        for o in bike.children_recursive:
            o.hide_render = True
    stem = os.path.join(A.STILLS, f'alarm_shot-{name}')
    scene.render.filepath = stem + '.raw.png'
    bpy.ops.render.render(write_still=True)
    print('SHOT', name, 's', round(s, 1))
