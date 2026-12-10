"""The thin rider in his niche (art/boss/_rider.py is the model): pale, cable-rooted, red line. True size: the base model at S.RIDER_K, 5.5 m stood, so seated on the throne his head's at 12 with his feet on the niche's step.
Origin: the seat, facing +X; goes on reliquary's RiderSeat. Rider_Head turns. Run: blender --background --factory-startup --python art/boss/assets/rider_thin.py"""
import os
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _shrine as S  # noqa: E402
import _common as A  # noqa: E402
import _rider as Rd  # noqa: E402

NAME = 'rider_thin'
TEX = 'rider_thin_bake'
kit = A.begin()
bpy.data.objects.remove(bpy.data.objects['City5'])
mats = S.bake_materials(kit)
root, obs = Rd.build(mats)
Rd.seated(obs)
k = S.RIDER_K
root.scale = (k, k, k)
bpy.context.view_layer.update()

# The cables he's rooted by, base units in his own frame (behind him is -X): spine and skull to the niche's back wall, the throne's foot; shins to the floor.
c = S.G()
backx = -1.05
for z, y, r, m in ((0.72, 0.03, 0.022, 'cable'), (0.6, -0.05, 0.026, 'cable'), (0.45, 0.06, 0.03, 'cable_red'), (0.32, -0.06, 0.024, 'cable'), (0.84, 0.0, 0.024, 'cable_red')):
    c.tube([(-0.09, y, z), (-0.24, y * 1.8, z + 0.05), (-0.62, y * 5.0, z + 0.45), (backx, y * 8, z + 0.95)], r, m, 5, 3)
for z0, y, r in ((1.02, 0.02, 0.018), (1.02, -0.02, 0.02)):
    c.tube([(-0.12, y, z0), (-0.3, y * 3, z0 + 0.1), (-0.65, y * 12, z0 + 0.42), (backx, y * 24, z0 + 0.7)], r, 'cable', 5, 3)
for o in (-1, 1):
    c.tube([(0.47, o * 0.14, -0.2), (0.32, o * 0.2, -0.32), (0.1, o * 0.24, -0.34)], 0.014, 'cable_red' if o > 0 else 'cable', 5, 3)
cob = S.link_part('Rider_Cables', c, mats, centre=(0, 0, 0))
cob.parent = root

objs = [o for o in bpy.context.scene.objects if o.type == 'MESH']
# The bake's own light: as he sits in the niche, warm low from the candles left and right of his feet and the rows either side, cold from over the vault. In his frame at his scale (the mesh is scaled).
lights = []
for y in (-2.0, 2.0):
    lights.append((Vector((1.5, y, -1.3)), S.WARM, 90.0))
    lights.append((Vector((2.2, y * 1.3, 1.2)), S.WARM, 80.0))
lights.append((Vector((3.2, 0.0, 2.8)), (0.75, 0.82, 1.0), 60.0))
made = S.add_lights(lights, ambient=0.09, cold=0.25)
if os.environ.get('PREVIEW'):
    sys.exit(0)
S.unwrap(objs, 60, 0.006)
S.bake(objs, TEX, size=1024, samples=32)
for o in made:
    bpy.data.objects.remove(o)
S.final_materials(objs, TEX, kit, rough=0.55, metal=0.1, strength=1.3)
Rd.visor_card(obs['Rider_Head'])
tris = A._check(kit, NAME, 12000)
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
