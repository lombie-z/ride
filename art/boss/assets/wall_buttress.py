"""wall_buttress: the outside fin, seen only through broken glass. r 252 to 285, 6 thick at its foot, stepping back as it rises, with a pinnacle on its lower stage: origin on the axis, at z 25 (the wall's foot from out there), along +X, 90 high. All it has to do is stand dark against what's behind it with a gothic outline.

    blender --background --factory-startup --python art/boss/assets/wall_buttress.py
"""
import os
import sys

import bmesh
import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _wall as W  # noqa: E402

A, B, R = W.A, W.B, W.R
NAME = 'wall_buttress'
ST, DK = W.GOTHIC, W.DARK
PROFILE = [(R.NICHE_R, 0.0), (R.SHELL_R, 0.0), (R.SHELL_R, 26.0), (281.0, 32.0), (281.0, 46.0), (275.0, 54.0), (275.0, 68.0), (266.0, 78.0), (259.0, 90.0), (R.NICHE_R, 90.0)]


def face(bm, pts, mat, n):
    f = bm.faces.new([bm.verts.new(p) for p in pts])
    f.material_index = mat
    f.normal_update()
    if f.normal.dot(Vector(n)) < 0:
        f.normal_flip()
    return f


def stage(bm, profile, half, mat, closed=True):
    face(bm, [(r, half, z) for r, z in profile], mat, (0, 1, 0))
    face(bm, [(r, -half, z) for r, z in profile], mat, (0, -1, 0))
    for (r0, z0), (r1, z1) in zip(profile, profile[1:] + profile[:1]):
        if abs(r0 - r1) < 1e-3 and abs(r0 - R.NICHE_R) < 1e-3:
            continue   # (against the wall)
        face(bm, [(r0, -half, z0), (r0, half, z0), (r1, half, z1), (r1, -half, z1)], mat, (z1 - z0, 0, r0 - r1))


kit = A.begin()
kit._tex.clear()
scene = bpy.context.scene
B.mats(kit)
s = bmesh.new()
stage(s, PROFILE, 2.2, ST)
# The foot's stage, wider, with a sloped head, and the pinnacle over it.
stage(s, [(R.NICHE_R, 0.0), (R.SHELL_R + 0.6, 0.0), (R.SHELL_R + 0.6, 20.0), (R.NICHE_R, 28.0)], 3.0, DK)
cx, h = 282.5, 1.5
base, top, tip = 25.0, 34.0, 41.0
vs = [(cx - h, -h), (cx + h, -h), (cx + h, h), (cx - h, h)]
for a, b_ in zip(vs, vs[1:] + vs[:1]):
    n = ((a[0] + b_[0]) / 2 - cx, (a[1] + b_[1]) / 2, 0.0)
    face(s, [(a[0], a[1], base), (b_[0], b_[1], base), (b_[0], b_[1], top), (a[0], a[1], top)], ST, n)
    face(s, [(a[0], a[1], top), (b_[0], b_[1], top), (cx, 0.0, tip)], ST, (n[0], n[1], 1.0))
slots = W.stone_slots(kit)
me = kit.mesh_from(NAME + '_stone', s, slots, recalc=False)
stone = A.obj(me)
W.smart_uv(stone, margin=0.012)
W.cycles(48)
W.room(scene, sun=0.5, centre=0.1, world=(0.02, 0.03, 0.055))
W.atlas(NAME, stone, 256, exposure=1.2)
for o in list(scene.objects):
    if o.type == 'LIGHT':
        bpy.data.objects.remove(o)
scene.render.engine = 'BLENDER_EEVEE'
stone.data.materials.clear()
stone.data.materials.append(W.lit_stone('ButtressStone', NAME))
for p in stone.data.polygons:
    p.material_index = 0
A.finish(kit, NAME, budget=300, eye=(268.0, -75.0, 40.0), look_at=(268.0, 0.0, 45.0), fov=70.0, ambient=(0.014, 0.018, 0.032))
