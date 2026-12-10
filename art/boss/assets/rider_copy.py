"""The perfect copy: rider_thin's segments (art/boss/_rider.py) in clean black, on bike5. The player's size: his eye comes out at bike5's RiderEye. Unbaked: nothing on him's worn, the site's env map does the gloss.
Origin: on the seat. Posed in the bike's own frame: parent it under bike5.glb's `Bike5` node (which carries the stand lean) at `bike_seat` (in the root's extras) and he goes where the bike goes. Rider_Head turns. Run: blender --background --factory-startup --python art/boss/assets/rider_copy.py"""
import os
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _bossmats as B  # noqa: E402
import _common as A  # noqa: E402
import _rider as Rd  # noqa: E402
import _shrine as S  # noqa: E402

NAME = 'rider_copy'
K = 0.86
BIKE_SEAT = (-0.3, 0.0, 0.76)
GRIP = (0.42, 0.42, 0.96)
PEG = (-0.12, 0.27, 0.32)
kit = A.begin()
bpy.data.objects.remove(bpy.data.objects['City5'])
mats = S.bake_materials(kit)
Rd.SUIT = True
root, obs = Rd.build(mats)
Rd.on_bike(obs, K, BIKE_SEAT, GRIP, PEG)
root.scale = (K, K, K)
root['bike_seat'] = list(BIKE_SEAT)
bm = B.mats(kit)
suit = B.material('City5BossCopySuit', base=(0.012, 0.012, 0.014), orm=(1.0, 0.28, 0.55), vcol=False)
under = B.material('City5BossCopyUnder', base=(0.004, 0.004, 0.005), orm=(1.0, 0.6, 0.2), vcol=False)
gloss = B.material('City5BossCopyHelmet', base=(0.01, 0.01, 0.012), orm=(1.0, 0.1, 0.85), vcol=False)
MAP = {'bone': suit, 'sinew': under, 'helmet': gloss, 'dark': under, 'iron': under, 'red': bm['alarm_red'], 'visor': bm['visor']}
objs = [o for o in bpy.context.scene.objects if o.type == 'MESH']
for o in objs:
    me = o.data
    used = sorted({p.material_index for p in me.polygons})
    new, remap = [], {}
    for i in used:
        t = MAP[S.SLOTS[i]]
        if t not in new:
            new.append(t)
        remap[i] = new.index(t)
    idx = [remap[p.material_index] for p in me.polygons]
    me.materials.clear()
    for t in new:
        me.materials.append(t)
    for p, i in zip(me.polygons, idx):
        p.material_index = i
Rd.visor_card(obs['Rider_Head'], 1.5)
tris = A._check(kit, NAME, 15000)
path = A.export(NAME)
print(f'ASSET {NAME}: {tris} tris, {os.path.getsize(path)} bytes -> {path}')
for o in objs:
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.select_all(action='DESELECT')
    o.select_set(True)
    md = o.modifiers.new('D', 'DECIMATE')
    md.ratio = 0.6
    bpy.ops.object.modifier_apply(modifier=md.name)
lt = sum(kit.tris(o.data) for o in objs)
path = A.export(NAME + '.lite')
print(f'ASSET {NAME}.lite: {lt} tris ({lt / tris:.2f}), {os.path.getsize(path)} bytes -> {path}')
