"""The altar's turnaround and approval stills, for the user: from the exported glbs, in the room's blockout, with the look the boss's sheet puts on (fog to the arena's blue, bloom), and the same at the scene's pixel.

    blender --background --factory-startup --python art/boss/assets/_altar_stills.py -- [arena,ride,taser,turn|all] [tag]
    ALTAR_HELIX=green ...   the helix in the image's green (tag it)

-> art/renders/assets/altar_<shot>[-tag].png, -px7.png, and beside the user's image: altar_<shot>[-tag]-vs.png
"""
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _altar as X  # noqa: E402

A = X.A
kit = A.begin()
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
import road as R  # noqa: E402

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
ONLY = (argv[0] if argv else 'all').split(',')
TAG = ('-' + argv[1]) if len(argv) > 1 else ''
RAW = os.path.join(os.environ.get('ALTAR_RAW', '/tmp'), 'altar_raw')
os.makedirs(RAW, exist_ok=True)
scene = bpy.context.scene
ROWS = ['altar_base', 'altar_body', 'altar_helix', 'altar_spire', 'pit_floor']
SUFFIX = '.lite' if os.environ.get('ALTAR_LITE') else ''


def imp(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    return [o for o in bpy.data.objects if o not in before]


W0 = Vector(R.world(0, 0, 0))
root = bpy.data.objects.new('AltarRoot', None)
scene.collection.objects.link(root)
root.location = W0
mine = []
for n in ROWS:
    new = imp(os.path.join(A.OUT, n + SUFFIX + '.glb'))
    for o in new:
        if o.parent is None:
            o.parent = root
        if n == 'pit_floor' and o.parent is root:
            o.location.z += X.FLOOR_Z
    mine += new
for name, degs in (('gantry_wide', (0, 90, 180, 270)), ('gantry_thin', (45, 135, 225, 315))):
    for d in degs:
        new = imp(os.path.join(A.OUT, name + SUFFIX + '.glb'))
        for o in new:
            if o.parent is None:
                piv = bpy.data.objects.new(f'{name}_{d}', None)
                scene.collection.objects.link(piv)
                piv.parent = root
                piv.rotation_euler = (0, 0, math.radians(d))
                o.parent = piv
                mine.append(piv)
        mine += new
mist = [o for o in mine if o.type == 'MESH' and any(m and 'Mist' in m.name for m in o.data.materials)]

# The helix's other colour, on what's imported.
(hc, hs), (hh, hhs) = X.helix_colours()
for m in bpy.data.materials:
    if 'AltarHelix' in m.name and m.use_nodes and 'Principled BSDF' in m.node_tree.nodes:
        hot = 'Hot' in m.name
        p = m.node_tree.nodes['Principled BSDF']
        p.inputs['Emission Color'].default_value = (*(hh if hot else hc), 1)
        p.inputs['Emission Strength'].default_value = hhs if hot else hs

# The room: the blockout less the altar's own stand-ins and the bosses.
room = imp(os.path.join(kit.ROOT_DIR, 'art', 'out', 'boss-blockout.glb'))
KEEP = ('City5.Dome', 'City5.Wall', 'City5.RingL', 'City5.Risers', 'City5.Ramps')
for o in list(room):
    keep = o.parent is not None and o.parent.name.startswith(KEEP)
    if o.type == 'MESH' and not keep:
        o.hide_render = True

# As the blockout's stills: dim blue from above, for the room.
w = bpy.data.worlds.new('Ambient')
w.use_nodes = True
w.node_tree.nodes['Background'].inputs['Color'].default_value = (0.016, 0.026, 0.055, 1)
scene.world = w
sun = bpy.data.objects.new('Sun', bpy.data.lights.new('Sun', 'SUN'))
scene.collection.objects.link(sun)
sun.rotation_euler = (math.radians(25), math.radians(-10), 0)
sun.data.color = (0.5, 0.65, 1.0)
sun.data.energy = 0.32
sun.data.use_shadow = False
sun.data.specular_factor = 0.0
glow = bpy.data.objects.new('AltarGlow', bpy.data.lights.new('AltarGlow', 'POINT'))
scene.collection.objects.link(glow)
glow.location = R.world(0, 0, 70)
glow.data.color = (0.45, 0.65, 1.0)
glow.data.energy = 3.5e5
glow.data.use_shadow = False
glow.data.shadow_soft_size = 10.0
glow.data.specular_factor = 0.0
# (The lamps are for the grey room. On the altar's own near-black stone they barely show: its light's in its map.)

cam = bpy.data.objects.new('Cam', bpy.data.cameras.new('Cam'))
scene.collection.objects.link(cam)
cam.data.clip_start = 0.5
cam.data.clip_end = 3000
cam.data.sensor_fit = 'VERTICAL'
scene.camera = cam
scene.render.engine = 'BLENDER_EEVEE'
scene.eevee.taa_render_samples = 32
scene.render.resolution_x, scene.render.resolution_y = 1280, 720
scene.view_settings.look = 'None'
scene.render.image_settings.file_format = 'PNG'
scene.render.image_settings.color_mode = 'RGB'

m = bpy.data.materials.new('FogPass')
m.use_nodes = True
nt = m.node_tree
nt.nodes.clear()
cd = nt.nodes.new('ShaderNodeCameraData')
mr = nt.nodes.new('ShaderNodeMapRange')
mr.clamp = True
e = nt.nodes.new('ShaderNodeEmission')
o_ = nt.nodes.new('ShaderNodeOutputMaterial')
nt.links.new(cd.outputs['View Distance'], mr.inputs['Value'])
nt.links.new(mr.outputs['Result'], e.inputs['Color'])
nt.links.new(e.outputs['Emission'], o_.inputs['Surface'])
vl = bpy.context.view_layer


def look(eye, tgt, roll=0.0):
    eye = Vector(eye)
    d = (Vector(tgt) - eye).normalized()
    cam.rotation_mode = 'QUATERNION'
    cam.rotation_quaternion = d.to_track_quat('-Z', 'Y')
    cam.location = eye


def rider(arc, deg, look_deg, pitch):
    """As art/boss/blockout.py's stills: the eye on a lane, its lean, looking look_deg into the bend."""
    c_, f, t, up, rt = R.arc_frame(arc, R.ARCS[arc].length * deg / 360.0)
    xx = Vector(t).normalized()
    zz = (Vector(up) - xx * Vector(up).dot(xx)).normalized()
    yy = zz.cross(xx)
    e_ = Vector(f) + zz * R.EYE_H - xx * 0.14
    pt = math.radians(pitch)
    la = math.radians(look_deg)
    hv = xx * math.cos(la) + yy * math.sin(la)
    d = hv * math.cos(pt) - zz * math.sin(pt)
    u = zz * math.cos(pt) + hv * math.sin(pt)
    zc = -d
    xc = u.cross(zc)
    cm = Matrix((xc, u, zc)).transposed().to_4x4()
    cm.translation = e_
    cam.rotation_mode = 'XYZ'
    cam.matrix_world = cm
    vl.update()


def shoot(name, near=60, far=700, clip=0.5):
    cam.data.clip_start = clip
    vl.update()
    scene.view_settings.view_transform = 'Standard'
    vl.material_override = None
    for o in mist:
        o.hide_render = False
    scene.render.filepath = os.path.join(RAW, name + '.png')
    bpy.ops.render.render(write_still=True)
    scene.view_settings.view_transform = 'Raw'
    mr.inputs['From Min'].default_value = near
    mr.inputs['From Max'].default_value = far
    vl.material_override = m
    for o in mist:
        o.hide_render = True
    hid = (sun.hide_render, glow.hide_render)
    sun.hide_render = glow.hide_render = True
    scene.render.filepath = os.path.join(RAW, name + '-fog.png')
    bpy.ops.render.render(write_still=True)
    sun.hide_render, glow.hide_render = hid
    vl.material_override = None


SHOTS = {
    # concept-boss-arena's framing, 240 m out: the tip at 13% of the frame's height, the foot at 93%.
    'arena': lambda: (look(R.world(0, -240, 92), R.world(0, 0, 60)), setattr(cam.data, 'angle_y', math.radians(60.4)), shoot('arena' + TAG, 150, 1000, clip=24.0)),
    # concept-boss-ride, as the game can have it (SITE.md): L3, inner lane, look 42, fov 90: 210 m from the axis, the altar to the left.
    'ride': lambda: (rider('L3.in', 66, 42.0, 3.0), setattr(cam.data, 'angle_y', math.radians(90)), shoot('ride' + TAG)),
    # L3's outer lane, 222 m, and the same look: the farthest a rider gets. Its rail cuts more of the base.
    'ride_out': lambda: (rider('L3.out', 200, 42.0, 3.0), setattr(cam.data, 'angle_y', math.radians(90)), shoot('ride_out' + TAG)),
    # L1 and L2, riding: the other levels' read.
    'ride_L1': lambda: (rider('L1.in', 120, 42.0, 3.0), setattr(cam.data, 'angle_y', math.radians(90)), shoot('ride_L1' + TAG)),
    'ride_L2': lambda: (rider('L2.out', 70, 42.0, 3.0), setattr(cam.data, 'angle_y', math.radians(90)), shoot('ride_L2' + TAG)),
    # The taser, as the sheet's h: L1's inner lane, 134 m, camera turned in 90, fov 76, looking up 4.
    'taser': lambda: (rider('L1.in', 92, 90.0, -4.0), setattr(cam.data, 'angle_y', math.radians(76)), shoot('taser' + TAG)),
}
shots = list(SHOTS) if 'all' in ONLY else [s for s in ONLY if s in SHOTS]
for s in shots:
    SHOTS[s]()
    print('SHOT', s)

if 'all' in ONLY or 'turn' in ONLY:
    # The turnaround: the tower alone (with its gantries' heads), four sides and one above, long lens, no room.
    for o in bpy.data.objects:
        if o in room:
            o.hide_render = True
    sun.hide_render = glow.hide_render = True
    w.node_tree.nodes['Background'].inputs['Color'].default_value = (0.03, 0.045, 0.08, 1)
    cam.data.angle_y = math.radians(30)
    for i, d in enumerate((270.0, 315.0, 0.0, 90.0, 180.0)):
        look(Vector(R.world(0, 0, 60)) + Vector((math.cos(math.radians(d)) * 420, math.sin(math.radians(d)) * 420, 28)), R.world(0, 0, 62))
        scene.render.resolution_x, scene.render.resolution_y = 720, 720
        vl.material_override = None
        for o in mist:
            o.hide_render = True
        scene.view_settings.view_transform = 'Standard'
        scene.render.filepath = os.path.join(RAW, f'turn{i}{TAG}.png')
        bpy.ops.render.render(write_still=True)
    # (Stored raw: _altar_post.py lays them out.)
print('DONE')
