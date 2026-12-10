"""The Wall group's stills from the rider's seat, whole row in place: what's landed on the ring, around it, the site's look-into-the-bend (42 degrees, fov 90), a rough bloom, and the same at the pixel.

    blender --background --factory-startup --python art/boss/assets/_wall_stills.py      art/renders/assets/wall_row-<shot>.png, -px7.png, -ref.png beside the user's image
"""
import math
import os
import subprocess
import sys

import bpy
import numpy as np
from mathutils import Euler, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import _wall as W  # noqa: E402

A, B, R = W.A, W.B, W.R
kit = A.begin()
scene = bpy.context.scene
ROOT = A.OUT
REF = os.path.join(kit.ROOT_DIR, 'art', 'reference')
MAGICK = '/opt/homebrew/bin/magick'


def imported(name):
    p = os.path.join(ROOT, name + '.glb')
    if not os.path.exists(p):
        return None
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=p)
    new = [o for o in bpy.data.objects if o not in before]
    bpy.context.view_layer.update()
    parts = [(o.data, o.matrix_world.copy()) for o in new if o.type == 'MESH']
    for o in new:
        bpy.data.objects.remove(o)
    return parts


def place(parts, rz=0.0, z=0.0):
    if not parts:
        return
    M = Euler((0, 0, rz)).to_matrix().to_4x4()
    M.translation = (0, 0, z)
    for me, local in parts:
        o = bpy.data.objects.new(me.name, me)
        scene.collection.objects.link(o)
        o.matrix_world = M @ local


kinds = [imported(n) for n in ('wall_bay_statue', 'wall_bay_servers', 'wall_bay_window')]
pat = (0, 1, 2, 1)
a = W.A_BAY
for i in range(R.BAYS):
    if i in R.PORTAL_BAYS:
        continue
    place(kinds[pat[i % 4]], i * a)
deck = imported('ring_deck_L3')
for i in range(48):
    place(deck, i * 7.5 * R.DEG)
for nm in ('ring_barrier_L3_out', 'ring_barrier_L3_in'):
    b = imported(nm)
    for i in range(96):
        place(b, i * 3.75 * R.DEG)
for nm, n, step in (('dome_rib', 24, 15.0), ('dome_web_15', 24, 15.0)):
    b = imported(nm)
    for i in range(n):
        place(b, i * step * R.DEG, -60.0)
for nm in ('altar_base', 'altar_body', 'altar_helix', 'altar_spire'):
    place(imported(nm), 0.0, -60.0)
# The shelf from the road to the wall's face, and whatever's under: a dark ground, for now.
mat = bpy.data.materials.new('City5Ground')
mat.use_nodes = True
mat.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.01, 0.012, 0.016, 1)
mat.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = 0.3
bpy.ops.mesh.primitive_circle_add(vertices=128, radius=R.WALL_R + 2, fill_type='NGON', location=(0, 0, -0.25))
g = bpy.context.object
g.data.materials.append(mat)

w = bpy.data.worlds.new('Amb')
w.use_nodes = True
w.node_tree.nodes['Background'].inputs['Color'].default_value = (0.012, 0.018, 0.034, 1)
scene.world = w
scene.render.engine = 'BLENDER_EEVEE'
scene.render.resolution_x, scene.render.resolution_y = 1280, 720
scene.view_settings.view_transform = 'Standard'
scene.view_settings.look = 'None'
cam = bpy.data.objects.new('C', bpy.data.cameras.new('C'))
scene.collection.objects.link(cam)
scene.camera = cam
cam.data.sensor_fit = 'VERTICAL'
cam.data.clip_end = 3000
cam.data.clip_start = 0.1
# Fog: as the site's ring, 60 to 700, cold, in the compositor's place: skipped here. (This is the art, not the grade.)


def shot(tag, r, theta_deg, look_deg, fov, pitch, ref=None, h=1.45):
    th = math.radians(theta_deg)
    e = Vector((r * math.cos(th), r * math.sin(th), h))
    # Forward along the lane (anticlockwise), turned look_deg to the left, into the bend... the wall's on the right.
    fwd = Vector((-math.sin(th), math.cos(th), 0))
    side = Vector((-math.cos(th), -math.sin(th), 0))   # to the left, inward
    lk = math.radians(look_deg)
    d = fwd * math.cos(lk) + side * math.sin(lk)
    d.z = math.tan(math.radians(pitch))
    cam.location = e
    cam.rotation_mode = 'QUATERNION'
    cam.rotation_quaternion = d.normalized().to_track_quat('-Z', 'Y')
    cam.data.angle_y = math.radians(fov)
    p = os.path.join(A.STILLS, f'wall_row-{tag}')
    scene.render.filepath = p + '-raw.png'
    bpy.ops.render.render(write_still=True)
    subprocess.run([MAGICK, p + '-raw.png', '(', '+clone', '-level', '45%,100%', '-blur', '0x14', ')', '-compose', 'screen', '-composite', p + '.png'], check=False)
    subprocess.run([MAGICK, p + '.png', '-filter', 'point', '-resize', '14.2857%', '-filter', 'point', '-resize', '700%', p + '-px7.png'], check=False)
    os.remove(p + '-raw.png')
    if ref:
        subprocess.run([MAGICK, os.path.join(REF, ref), '-resize', '1280x720!', p + '.png', p + '-px7.png', '-append', '-resize', '50%', p + '-ref.png'], check=False)
    print('SHOT', p)


# Riding L3's outer lane: wall on the right. Looking forward and out, as concept-boss-ride's right half: look -22 turns toward the wall.
shot('ride', 221.9, 100.0, -6.0, 75.0, 12.0, 'concept-boss-ride.webp')
# The site's own: 42 into the bend, fov 90: the wall's far side across the pit.
shot('bend', 221.9, 100.0, 42.0, 90.0, 3.0, 'concept-boss-arena.webp')
# Inner lane, looking along the wall.
shot('inner', 210.1, 100.0, -18.0, 80.0, 16.0, 'concept-boss-reliquary-ride.webp')
_ = np
