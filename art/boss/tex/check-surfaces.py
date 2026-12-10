"""Each set tiled, as the site lights it (dim ambient, vertex colours, no lamps), at full size and pixel 7: a wall of panels, 3 tiles each, from 40 m, and the
road from the rider's seat with cold and red spill painted in. Writes to the folder given.

    blender --background --factory-startup --python art/boss/tex/check-surfaces.py -- <out>
"""
import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'assets')))
import _bossmats as B  # noqa: E402
import _common as A  # noqa: E402

OUT = sys.argv[sys.argv.index('--') + 1]
A.STILLS = OUT
kit = A.begin()
m = B.mats(kit)
WALL = ['gothic_stone', 'dark_stone', 'saint_stone', 'barrier_concrete', 'hazard_worn', 'cast_iron', 'worn_plate', 'candle_wax', 'glass_tile', 'wet_plate', 'tread_plate', 'wet_asphalt']


def panel(name, mat, w, h, at, up=True):
    bm = bmesh.new()
    mx = Matrix.Translation(at) @ (Matrix.Rotation(math.pi / 2, 4, 'X') if up else Matrix.Identity(4))
    bmesh.ops.create_grid(bm, x_segments=16, y_segments=16, size=0.5, matrix=mx @ Matrix.Diagonal((w, h, 1, 1)))
    me = kit.mesh_from(name, bm, [mat])
    uv = me.uv_layers.new(name='UVMap')
    for li, l in enumerate(me.loops):
        co = me.vertices[l.vertex_index].co
        uv.data[li].uv = (co.x * B.UV_PER_M, (co.z if up else co.y) * B.UV_PER_M)
    return me


def clear():
    for o in list(bpy.context.scene.objects):
        bpy.data.objects.remove(o)


# The wall.
for i, k in enumerate(WALL):
    x = (i % 4 - 1.5) * 13
    z = (1 - i // 4) * 13 + 13
    me = panel('w' + k, m[k], 12, 12, (x, 0, z))
    kit.bake_light(me, [], ambient=(0.75, 0.78, 0.9))
    A.obj(me)
A.still('surfaces-wall', eye=(0, -46, 13), look_at=(0, 0, 13), fov=45, ambient=(0.14, 0.17, 0.22))
clear()

# The road: wet asphalt, then plate, then tread; a stone wall on the left, concrete and hazard on the right.
def spill(me):
    kit.bake_light(me, [((-4, y, 3.0), (1.0, 0.05, 0.04), 14.0, 1.6) for y in (18, 60, 100)] + [((6, y, 8.0), (0.4, 0.6, 1.0), 26.0, 1.3) for y in (35, 85)], ambient=(0.2, 0.24, 0.32))

for k, y in (('wet_asphalt', 30), ('wet_plate', 90), ('tread_plate', 150)):
    me = panel('f' + k, m[k], 24, 60, (0, y, 0), up=False)
    spill(me)
    A.obj(me)
for k, x, y in (('gothic_stone', -12, 30), ('saint_stone', -12, 90), ('cast_iron', -12, 150), ('barrier_concrete', 12, 30), ('hazard_worn', 12, 90), ('worn_plate', 12, 150)):
    me = panel('s' + k, m[k], 60, 18, (0, 0, 9))
    me.transform(Matrix.Translation((x, y, 0)) @ Matrix.Rotation(math.pi / 2, 4, 'Z'))
    spill(me)
    A.obj(me)
A.still('surfaces-road', eye=(0, -2, 1.45), look_at=(0, 40, 1.2), fov=70, ambient=(0.14, 0.17, 0.22))

# The same again with a raking light, only to see that the normal maps go the right way (they catch from the same side on all).
s = bpy.data.objects.new('Sun', bpy.data.lights.new('Sun', 'SUN'))
s.data.energy = 3.0
s.rotation_euler = (math.radians(70), 0, math.radians(30))
bpy.context.scene.collection.objects.link(s)
A.still('surfaces-road-raked', eye=(0, -2, 1.45), look_at=(0, 40, 1.2), fov=70, ambient=(0.14, 0.17, 0.22))
