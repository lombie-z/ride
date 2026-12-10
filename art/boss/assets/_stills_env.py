"""What _reliquary_stills.py and _reliquary_wreck_stills.py share: a dark stretch of ring (wet road with a mirror under it, barrier, red post lamps, piers and lancets), no lamps, a camera. Not an asset."""
import math
import os

import bpy
from mathutils import Matrix, Vector

scene = bpy.context.scene
OUT = None
WANT = None
inst = None
env = None


# The road: a wet sheet over the mirror, a lane line, barriers' lamps.
def plain(name, col, em=None, e=0.0, alpha=1.0, rough=0.4):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes['Principled BSDF']
    p.inputs['Base Color'].default_value = (*col, 1)
    p.inputs['Roughness'].default_value = rough
    if em:
        p.inputs['Emission Color'].default_value = (*em, 1)
        p.inputs['Emission Strength'].default_value = e
    if alpha < 1:
        p.inputs['Alpha'].default_value = alpha
        m.surface_render_method = 'BLENDED'
    return m


def box(name, c, s, mat, parent=None):
    bpy.ops.mesh.primitive_cube_add(size=1, location=c)
    o = bpy.context.active_object
    o.name = name
    o.scale = s
    o.data.materials.append(mat)
    for col in o.users_collection:
        col.objects.unlink(o)
    env.objects.link(o)
    return o


env = bpy.data.collections.new('Env')
scene.collection.children.link(env)
road = plain('Road', (0.008, 0.009, 0.012), alpha=0.86)
box('Road', (0, 0, -0.01), (900, 80, 0.02), road)
line = plain('Line', (0.3, 0.26, 0.1), (0.5, 0.42, 0.15), 0.25, alpha=0.9)
box('LaneL', (0, 11.8, 0.01), (900, 0.25, 0.02), line)
box('LaneR', (0, -11.8, 0.01), (900, 0.25, 0.02), line)
wall = plain('Wall', (0.01, 0.012, 0.02), (0.012, 0.018, 0.035), 1.0)
red = plain('RedLamp', (1, 0.05, 0.03), (1, 0.04, 0.03), 6.0)
glass = plain('Glass', (0.1, 0.18, 0.5), (0.1, 0.17, 0.55), 1.0)
glass2 = plain('Glass2', (0.3, 0.4, 0.6), (0.3, 0.4, 0.7), 1.0)
barr = plain('Barrier', (0.02, 0.02, 0.025), (0.01, 0.012, 0.02), 1.0)
for side in (-1, 1):
    box('Barrier', (0, side * 12.6, 0.55), (900, 0.5, 1.1), barr)
    for i in range(-30, 40):
        box('Post', (i * 15 + 3, side * 12.6, 1.6), (0.5, 0.5, 0.5), red)
    for i in range(-8, 12):
        x = i * 34
        box('Pier', (x, side * 60, 40), (9, 8, 120), wall)
        box('Lancet', (x + 17, side * 62, 42), (11, 1.0, 62), glass if i % 3 else glass2)
box('Far', (260, 0, 50), (2, 400, 200), wall)
for y in (-44, -14, 14, 44):
    box('Lancet', (258, y, 55), (1, 14, 70), glass if y % 28 else glass2)
w = bpy.data.worlds.new('Dark')
w.use_nodes = True
w.node_tree.nodes['Background'].inputs['Color'].default_value = (0.012, 0.018, 0.035, 1)
scene.world = w
scene.render.engine = 'BLENDER_EEVEE'
scene.view_settings.view_transform = 'Standard'
scene.view_settings.look = 'None'
scene.render.image_settings.file_format = 'PNG'
scene.eevee.taa_render_samples = 16
cam = bpy.data.objects.new('Cam', bpy.data.cameras.new('Cam'))
scene.collection.objects.link(cam)
scene.camera = cam
cam.data.clip_end = 3000
cam.data.clip_start = 0.05
cam.data.sensor_fit = 'VERTICAL'
cam.rotation_mode = 'QUATERNION'


def shot(name, eye, look, fov=None, res=(1280, 720), ortho=None, samples=16, env_on=True, roll=0.0):
    if WANT and name.split('_f')[0] not in WANT:
        return
    cam.location = eye
    d = (Vector(look) - Vector(eye)).normalized()
    cam.rotation_quaternion = d.to_track_quat('-Z', 'Y') @ Matrix.Rotation(roll, 4, 'Z').to_quaternion()
    if ortho:
        cam.data.type = 'ORTHO'
        cam.data.ortho_scale = ortho
    else:
        cam.data.type = 'PERSP'
        cam.data.angle_y = math.radians(fov)
    scene.render.resolution_x, scene.render.resolution_y = res
    scene.eevee.taa_render_samples = samples
    scene.render.filter_size = 1.5 if samples > 1 else 0.01
    env.hide_render = False
    for o in env.objects:
        o.hide_render = not env_on
    if inst:
        inst.hide_render = not env_on
    scene.render.filepath = os.path.join(OUT, name + '.png')
    bpy.ops.render.render(write_still=True)


def eye_at(dist, lateral=0.0, h=1.45):
    return Vector((-dist, lateral, h))


def forward(eye, yaw_deg=0.0, pitch_deg=5.0):
    a, p = math.radians(yaw_deg), math.radians(pitch_deg)
    return eye + Vector((math.cos(a) * math.cos(p), math.sin(a) * math.cos(p), math.sin(p))) * 10


