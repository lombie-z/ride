"""wall_under: the wall below L3, down to the pit's floor, and L3's shelf. 7.5 degrees, origin on the axis at the floor, L3's top at z 100. It hardly shows till L3 falls, then it's the wall all round the last fight: a plinth,
a pilaster at each piece's edge, one tall blind arch with server slits of cold light in it, corbels under the shelf. Baked as the bays are (_wall.py).

    blender --background --factory-startup --python art/boss/assets/wall_under.py
"""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _wall as W  # noqa: E402

A, B, R = W.A, W.B, W.R
NAME = 'wall_under'
SPAN = 7.5 * R.DEG
TOP = R.LEVELS[3]['z'] - R.FLOOR_Z       # L3's top, over the floor
SHELF = TOP - 0.04                       # (a hair under the deck and the bays' floors, so they stand on it)
EDGE = R.LEVELS[3]['R'] + R.ROAD_W - 0.15   # into the deck's edge a little: after the fall a stub or the lip shows, never a gap
ST, DK, IR = W.GOTHIC, W.DARK, W.IRON
HALF = SPAN * R.WALL_R / 2
BLIND_W, BLIND_SPRING, BLIND_BOT = 9.5, 74.0, 10.0
ROOMP = (-40.0, 0.0, 60.0)


def co(x, y, z):
    """x into the wall from its face, y along it from the piece's middle, z up from the floor."""
    r = R.WALL_R + x
    a = SPAN / 2 + y / R.WALL_R
    return (r * math.cos(a), r * math.sin(a), z)


def poly(bm, pts, mat, toward=ROOMP):
    """A one-sided polygon facing a point; flat coordinates, bent after."""
    p = [Vector(q) for q in pts]
    n = Vector()
    for a, b in zip(p, p[1:] + p[:1]):
        n += a.cross(b)
    mid = sum(p, Vector()) / len(p)
    if n.dot(Vector(toward) - mid) < 0:
        p.reverse()
    f = bm.faces.new([bm.verts.new(q) for q in p])
    f.material_index = mat
    return f


kit = A.begin()
kit._tex.clear()
scene = bpy.context.scene
m = B.mats(kit)
s = bmesh.new()
g = bmesh.new()
ys = [-HALF + 2 * HALF * i / 3 for i in range(4)]
for a, b in zip(ys, ys[1:]):
    # The plinth, its slope, the wall, and the shelf's top, lip and underside.
    poly(s, ((-1.3, a, 0.0), (-1.3, b, 0.0), (-1.3, b, 7.0), (-1.3, a, 7.0)), ST)
    poly(s, ((-1.3, a, 7.0), (-1.3, b, 7.0), (0.0, b, 8.6), (0.0, a, 8.6)), ST, (-40.0, 0.0, 90.0))
    poly(s, ((0.0, a, 8.6), (0.0, b, 8.6), (0.0, b, SHELF), (0.0, a, SHELF)), DK)
    edge = EDGE - R.WALL_R
    poly(s, ((edge, a, SHELF), (edge, b, SHELF), (0.2, b, SHELF), (0.2, a, SHELF)), ST, (-2.0, 0.0, 200.0))
    poly(s, ((edge, a, SHELF - 2.4), (edge, b, SHELF - 2.4), (edge, b, SHELF), (edge, a, SHELF)), IR, (-40.0, 0.0, TOP))
    poly(s, ((edge, a, SHELF - 2.4), (edge, b, SHELF - 2.4), (0.0, b, SHELF - 2.4), (0.0, a, SHELF - 2.4)), DK, (-20.0, 0.0, 40.0))
# The pilaster at its angle-0 edge (the next piece's stands at the other).
y = -HALF
W.box(s, -1.5, 0.0, y - 1.6, y + 1.6, 7.0, SHELF - 2.4, ST)
# Corbels: what carries the shelf.
for yc in (-HALF * 0.34, HALF * 0.34):
    for sgn in (-1, 1):
        pass
    p0, p1 = (-4.3, SHELF - 2.4), (0.0, SHELF - 9.0)
    for yy in (yc,):
        poly(s, ((p0[0], yy - 0.8, p0[1]), (p1[0], yy - 0.8, p1[1]), (p1[0], yy + 0.8, p1[1]), (p0[0], yy + 0.8, p0[1])), IR, (-40.0, yc, 40.0))
        poly(s, ((p0[0], yy - 0.8, p0[1]), (p1[0], yy - 0.8, p1[1]), (0.0, yy - 0.8, p0[1])), IR, (-1.0, yc - 20.0, 90.0))
        poly(s, ((p0[0], yy + 0.8, p0[1]), (p1[0], yy + 0.8, p1[1]), (0.0, yy + 0.8, p0[1])), IR, (-1.0, yc + 20.0, 90.0))
# The blind arch: a moulding standing off the wall, and its slits.
n = 6
arc = W.arch(BLIND_W, BLIND_SPRING, n)
arc_o = W.arch(BLIND_W, BLIND_SPRING, n, off=1.3)
inner = [(-BLIND_W, BLIND_BOT), *arc, (BLIND_W, BLIND_BOT)]
outer = [(-BLIND_W - 1.3, BLIND_BOT), *arc_o, (BLIND_W + 1.3, BLIND_BOT)]
for (a, b_), (c, d) in zip(zip(inner, inner[1:]), zip(outer, outer[1:])):
    poly(s, ((-0.7, a[0], a[1]), (-0.7, c[0], c[1]), (-0.7, d[0], d[1]), (-0.7, b_[0], b_[1])), ST)
    poly(s, ((-0.7, a[0], a[1]), (-0.7, b_[0], b_[1]), (0.0, b_[0], b_[1]), (0.0, a[0], a[1])), DK, (-0.35, 0.0, 60.0))
poly(s, ((-0.7, -BLIND_W - 1.3, BLIND_BOT - 1.2), (-0.7, BLIND_W + 1.3, BLIND_BOT - 1.2), (-0.7, BLIND_W + 1.3, BLIND_BOT), (-0.7, -BLIND_W - 1.3, BLIND_BOT)), ST)
for yc, z1 in ((-5.4, 68.0), (0.0, 76.0), (5.4, 68.0)):
    # In runs, as the racks' are, so it's a wall of servers in the dark and not a row of lines.
    z = BLIND_BOT + 4.0
    k = 0
    while z < z1:
        dz = (9.0, 5.0, 13.0, 6.0)[(k + int(yc)) % 4]
        poly(g, ((-0.05, yc - 0.55, z), (-0.05, yc + 0.55, z), (-0.05, yc + 0.55, min(z + dz, z1)), (-0.05, yc - 0.55, min(z + dz, z1))), 0)
        z += dz + 2.2
        k += 1
for bm in (s, g):
    for v in bm.verts:
        v.co = co(*v.co)
slots = W.stone_slots(kit)
me = kit.mesh_from(NAME + '_stone', s, slots, recalc=False)
stone = A.obj(me)
W.smart_uv(stone, margin=0.01)
gme = kit.mesh_from(NAME + '_glow', g, [B.glow('City5BossWallUnderLed', (0.2, 0.4, 1.0), 1.1)], recalc=False)
glow = A.obj(gme)
W.cycles(96)
W.room(scene, sun=0.8, centre=0.25)
W.atlas(NAME, stone, 512, exposure=1.2)
for o in list(scene.objects):
    if o.type == 'LIGHT':
        bpy.data.objects.remove(o)
scene.render.engine = 'BLENDER_EEVEE'
stone.data.materials.clear()
stone.data.materials.append(W.lit_stone('UnderStone', NAME))
for p in stone.data.polygons:
    p.material_index = 0
def join_all(active, name):
    """One mesh, several materials, so it stays the one node in the arena's glb that its stand-in was."""
    for o in bpy.context.scene.objects:
        o.select_set(o.type == 'MESH')
    bpy.context.view_layer.objects.active = active
    bpy.ops.object.join()
    active.name = name
    active.data.name = name
    active.select_set(False)


join_all(stone, NAME)
mid = (co(0, 0, 50.0))
eye = (mid[0] * 0.3, mid[1] * 0.3, 70.0)
tris = sum(kit.tris(o.data) for o in A._meshes())
A.finish(kit, NAME, budget=200, eye=eye, look_at=mid, fov=45.0, ambient=(0.014, 0.018, 0.032))
print('TRIS', tris)
