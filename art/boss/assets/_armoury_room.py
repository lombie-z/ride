"""The Armoury put together from its exported glbs (and the core's beacons, the bike), as PLACE says, lit as the site is: no lamps, EEVEE. Stills from the rider's seat, each with its pixel-7, and one beside the image.

  blender --background --factory-startup --python art/boss/assets/_armoury_room.py [-- lite]
"""
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import _armoury as R  # noqa: E402
import _common as A  # noqa: E402

LITE = 'lite' in sys.argv
OUT = A.STILLS
SUF = '.lite' if LITE else ''


def imp(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    return [o for o in bpy.data.objects if o not in before]


def place(path, loc, sy=1.0, s=1.0):
    root = bpy.data.objects.new('P', None)
    bpy.context.scene.collection.objects.link(root)
    for o in imp(path):
        if o.parent is None:
            o.parent = root
    root.location = loc
    root.scale = (s, s * sy, s)


def shot(name, eye, look, fov, bike=None):
    scene = bpy.context.scene
    cam = scene.camera
    cam.location = eye
    cam.rotation_mode = 'QUATERNION'
    cam.rotation_quaternion = (Vector(look) - Vector(eye)).normalized().to_track_quat('-Z', 'Y')
    cam.data.angle_y = math.radians(fov)
    p = os.path.join(OUT, name + '.png')
    scene.render.filepath = p
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(p)
    W, H = im.size
    px = np.array(im.pixels[:], np.float32).reshape(H, W, 4)
    out = px[np.ix_((np.arange(H) // 7) * 7, (np.arange(W) // 7) * 7)]
    i2 = bpy.data.images.new(name + '-px7', W, H)
    i2.pixels.foreach_set(out.ravel())
    i2.filepath_raw = os.path.join(OUT, name + '-px7.png')
    i2.file_format = 'PNG'
    i2.save()


def main():
    A.begin()
    scene = bpy.context.scene
    for name, places in R.PLACE.items():
        for loc, sy in places:
            place(os.path.join(A.OUT, name + SUF + '.glb') if os.path.exists(os.path.join(A.OUT, name + SUF + '.glb')) else os.path.join(A.OUT, name + '.glb'), loc, sy)
    for b in R.BEACONS:
        place(os.path.join(A.OUT, 'light_beacon_red.glb'), b, 1.0, R.BEACON_SCALE)
    # The bike, parked at the stop.
    bike = bpy.data.objects.new('Bike', None)
    scene.collection.objects.link(bike)
    for o in imp(os.path.join(A._kit.ROOT_DIR, 'public', 'models', 'bike5.glb')):
        if o.parent is None:
            o.parent = bike
    bike.location = (R.STOP, 0, 0)
    w = bpy.data.worlds.new('Ambient')
    w.use_nodes = True
    w.node_tree.nodes['Background'].inputs['Color'].default_value = (0.016, 0.026, 0.055, 1)
    scene.world = w
    scene.render.engine = 'BLENDER_EEVEE'
    scene.eevee.taa_render_samples = 16
    scene.render.resolution_x, scene.render.resolution_y = 1280, 720
    scene.view_settings.view_transform = 'Standard'
    scene.view_settings.look = 'None'
    scene.render.image_settings.file_format = 'PNG'
    cam = bpy.data.objects.new('Cam', bpy.data.cameras.new('Cam'))
    scene.collection.objects.link(cam)
    cam.data.sensor_fit = 'VERTICAL'
    cam.data.clip_start = 0.05
    cam.data.clip_end = 1000
    scene.camera = cam
    e = Vector(R.EYE)
    p = math.radians(R.PITCH)
    tag = 'armoury_room' + ('_lite' if LITE else '')
    shot(tag + '_seat', e, e + Vector((math.cos(p), 0, math.sin(p))), R.FOV)
    if LITE:
        return
    bike.hide_render = True
    for nm, ex, look, fov in (('door', (1.5, 0, 1.45), (32, 0, 3.0), 82.0), ('under', (30.0, 0, 1.45), (70, 0, 2.5), 82.0), ('back', (58.0, 3, 1.45), (70, -3, 2.5), 82.0), ('left', (18, 0, 1.45), (30, 14.6, 4.5), 70.0), ('right', (18, 0, 1.45), (29, -14, 5.0), 70.0)):
        shot('armoury_room_' + nm, Vector(ex), Vector(look), fov)


main()
