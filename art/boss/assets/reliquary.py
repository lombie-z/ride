"""The reliquary: the shrine on its wheel and tracks, in breakable panels (art/boss/ASSETS.md, Boss). concept-boss-reliquary-sheet, -reliquary-ride.

Exports art/out/assets/reliquary.glb and .lite.glb, root `Reliquary`. +X forward, origin on the road under his middle. Under the root:
  Wheel                      spin about its local Blender Y (three's local -Z): spin_sign * distance / radius, both in extras
  TrackL_Belt, TrackR_Belt   morph target 0 (`advance`): morphTargetInfluences[0] = (distance / pitch) % 1, pitch in the node's extras. The belt walks for real.
  TrackL_Rear, _Front, ...   the same as the wheel
  Panel_*                    extras: break (tier 1 to 4), fly (outward, his frame). Origin at its centre: drop it, tumble it, hide it.
  Tower, Chassis, Niche      what stays till the wreck. Reds behind the panels show once they're off.
  Cables, CablesTrail        CablesTrail is apart so it can sway. Spark_0.. empties at its ends.
  RiderSeat, HaloMount       empties for rider_thin.glb (faces -X, scale in extras) and reliquary_halo.glb.

Run: blender --background --factory-startup --python art/boss/assets/reliquary.py   (PREVIEW=dir: only the outline stills, unbaked; NOBAKE=1: reuse the atlas)
"""
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _shrine as S  # noqa: E402
import _common as A  # noqa: E402

NAME = 'reliquary'
TEX = 'reliquary_bake'
kit = A.begin()
bpy.data.objects.remove(bpy.data.objects['City5'])
mats = S.bake_materials(kit)

ps = S.parts(seed=3)
trail_ends = ps.pop('_trail_ends')
lights = []
objs = []
for name, d in ps.items():
    g = d['g']
    lights += g.lights
    o = S.link_part(name, g, mats)
    if d['break']:
        o['break'] = d['break']
        o['fly'] = list(d['fly'])
    objs.append(o)

# What turns: each about its own centre.
g = S.big_wheel()
wheel = S.link_part('Wheel', g, mats, centre=(0, 0, 0))
wheel.location = S.HUB
wheel['radius'] = S.WHEEL_R
wheel['spin_sign'] = 1
objs.append(wheel)
for side, sn in ((1, 'L'), (-1, 'R')):
    y = side * S.TRACK_Y
    # (Sprockets' outer faces are +Y in their own frame: the right side's turned over.)
    for x, end in ((S.TRACK_REAR, 'Rear'), (S.TRACK_FRONT, 'Front')):
        g = S.sprocket()
        o = S.link_part(f'Track{sn}_{end}', g, mats, centre=(0, 0, 0))
        o.location = (x, y, S.TRACK_R)
        if side < 0:
            o.rotation_euler = (0, 0, math.pi)
        o['radius'] = S.TRACK_R - 0.3
        o['spin_sign'] = side
        objs.append(o)
    verts, faces, mats_i, nxt = S.belt_links(y)
    me = bpy.data.meshes.new(f'Track{sn}_Belt')
    # Local about the track's middle.
    mid = Vector((0.5 * (S.TRACK_REAR + S.TRACK_FRONT), y, S.TRACK_R))
    me.from_pydata([v - mid for v in verts], [], faces)
    for s in S.SLOTS:
        me.materials.append(mats[s])
    for p, mi in zip(me.polygons, mats_i):
        p.material_index = mi
    me.update()
    # (Winding out: a from_pydata belt's normals were in, and baked black. Face order and vertex order stay, so the morph holds.)
    bm_ = bmesh.new()
    bm_.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm_, faces=bm_.faces[:])
    bm_.to_mesh(me)
    bm_.free()
    o = bpy.data.objects.new(f'Track{sn}_Belt', me)
    bpy.context.scene.collection.objects.link(o)
    o.location = mid
    o.shape_key_add(name='Basis')
    k = o.shape_key_add(name='advance')
    for i, v in enumerate(nxt):
        k.data[i].co = v - mid
    o['pitch'] = S.track_total() / S.LINKS
    objs.append(o)

# Fix normals of the belts by recalculating against the basis: from_pydata winding is consistent; check it stays out.
root = bpy.data.objects.new('Reliquary', None)
bpy.context.scene.collection.objects.link(root)
for o in objs:
    o.parent = root
seat = bpy.data.objects.new('RiderSeat', None)
seat.location = S.SEAT
seat.rotation_euler = (0, 0, math.pi)
seat['scale'] = S.RIDER_K
halo = bpy.data.objects.new('HaloMount', None)
halo.location = (0, 0, 19.5)
for e in (seat, halo):
    bpy.context.scene.collection.objects.link(e)
    e.parent = root
for i, p in enumerate(trail_ends):
    e = bpy.data.objects.new(f'Spark_{i}', None)
    e.location = p
    bpy.context.scene.collection.objects.link(e)
    e.parent = root

# Under the deck: what the candles spill on the fairings, the wheel and tracks at his back; the same on his front.
for y in (-2.6, 0.0, 2.6):
    lights.append((Vector((-6.2, y, 6.0)), S.WARM, 42.0))
    lights.append((Vector((-5.2, y * 1.3, 2.0)), S.WARM, 16.0))
    lights.append((Vector((6.5, y, 6.0)), S.WARM, 26.0))
for side in (-1, 1):
    lights.append((Vector((-1.4, side * 5.6, 4.0)), S.WARM, 30.0))
    lights.append((Vector((2.5, side * 6.2, 3.2)), S.WARM, 22.0))
# A broad warm wash, as the sheet has: the frames and saints should be pale at any distance, not only by their candles.
for p, e in (((-11, 0, 18), 330.0), ((-11, 5, 12), 240.0), ((-11, -5, 12), 240.0), ((0, 13, 14), 340.0), ((0, -13, 14), 340.0), ((12, 0, 15), 340.0), ((-10, 0, 3.5), 240.0), ((-8, 5, 7), 130.0), ((-8, -5, 7), 130.0), ((-8.5, 0, 11), 260.0), ((0, 11, 3.5), 200.0), ((0, -11, 3.5), 200.0), ((10, 0, 4), 200.0)):
    lights.append((Vector(p), (1.0, 0.72, 0.46), e))
for side in (-1, 1):
    lights.append((Vector((-3.6, side * 3.3, 1.5)), S.WARM, 34.0))
made = S.add_lights(lights, keep_warm=0.7)
tris = sum(kit.tris(o.data) for o in objs)
print(f'RELIQUARY {tris} tris, {len(objs)} objects, {len(lights)} lights')

if os.environ.get('PREVIEW'):
    out = os.environ['PREVIEW']
    os.makedirs(out, exist_ok=True)
    S.preview('rel', [('back', (-70, 0, 11), 21), ('side', (0, 70, 11), 21), ('front', (70, 0, 11), 21), ('q', (-36, 24, 7), 30)], out=out)
    sys.exit(0)

if not os.environ.get('NOBAKE'):
    S.unwrap(objs)
    S.bake(objs, TEX, size=int(os.environ.get('BAKE_SIZE', 2048)), samples=int(os.environ.get('BAKE_SAMPLES', 96)))
else:
    S.unwrap(objs)
for o in made:
    bpy.data.objects.remove(o)
S.final_materials(objs, TEX, kit)

tris = A._check(kit, NAME, 60000)
path = A.export(NAME, animations=True)
print(f'ASSET {NAME}: {tris} tris, {os.path.getsize(path)} bytes -> {path}')

# The phone's: about 60%, same outline. Belts and glows are left alone; the rest collapses.
target = 0.6
for o in objs:
    if o.data.shape_keys or o.name in ('Wheel',) or o.name.startswith('Track'):
        continue
    bpy.context.view_layer.objects.active = o
    md = o.modifiers.new('D', 'DECIMATE')
    md.decimate_type = 'COLLAPSE'
    md.ratio = 0.52 if o.name.startswith(('Cables',)) else 0.55
    md.use_collapse_triangulate = True
    bpy.ops.object.select_all(action='DESELECT')
    o.select_set(True)
    bpy.ops.object.modifier_apply(modifier=md.name)
lt = sum(kit.tris(o.data) for o in objs)
path = A.export(NAME + '.lite', animations=True)
print(f'ASSET {NAME}.lite: {lt} tris ({lt / tris:.2f}), {os.path.getsize(path)} bytes -> {path}')
_ = random
