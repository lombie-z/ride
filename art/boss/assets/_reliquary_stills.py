"""The reliquary's approval stills, from the exported glbs, lit only by what's painted (as the site): blender --background --factory-startup --python art/boss/assets/_reliquary_stills.py -- <outdir> [shots]
Then python3 art/boss/assets/_reliquary_post.py <outdir> for the bloom, the pixel, and the sheets beside the user's images."""
import json
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
ASSETS = os.path.join(ROOT, 'art', 'out', 'assets')
argv = sys.argv[sys.argv.index('--') + 1:]
OUT = argv[0]
WANT = set(argv[1].split(',')) if len(argv) > 1 else None
LITE = os.environ.get('LITE')
os.makedirs(OUT, exist_ok=True)
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
scene = bpy.context.scene
sfx = '.lite' if LITE else ''


def imp(name):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(ASSETS, name))
    return [o for o in bpy.data.objects if o not in before]


boss = bpy.data.collections.new('Boss')
scene.collection.children.link(boss)


def to_boss(objs):
    for o in objs:
        for c in o.users_collection:
            c.objects.unlink(o)
        boss.objects.link(o)


rel = imp(f'reliquary{sfx}.glb')
halo = imp(f'reliquary_halo.glb')
rider = imp(f'rider_thin{sfx}.glb')
rr = next(o for o in rider if o.name == 'Rider')
rr.location = next(o for o in rel if o.name == 'RiderSeat').location
rr.rotation_mode = 'XYZ'
rr.rotation_euler = (0, 0, math.pi)
h = next(o for o in halo if o.parent is None)
h.location = (0, 0, 19.5)
to_boss(rel + halo + rider)
root = next(o for o in rel if o.name == 'Reliquary')
# Placed as a whole.
holder = bpy.data.objects.new('Holder', None)
boss.objects.link(holder)
for o in (root, rr, h):
    o.parent = holder
    o.matrix_parent_inverse = Matrix.Identity(4)
inst = bpy.data.objects.new('Mirror', None)
inst.instance_type = 'COLLECTION'
inst.instance_collection = boss
inst.scale = (1, 1, -1)
scene.collection.objects.link(inst)
tris = sum(len(p.vertices) - 2 for o in boss.objects if o.type == 'MESH' for p in o.data.polygons)
print('ON SCREEN TRIS', tris)
import _stills_env as E  # noqa: E402
E.OUT, E.WANT, E.inst = OUT, WANT, inst
shot, eye_at, forward, cam = E.shot, E.eye_at, E.forward, E.cam
holder.location = (0, 0, 0)
# The turnaround: long lens at chest height, with the road and his reflection.
tc = Vector((0, 0, 10.6))
for nm, az in (('turn_back', 180), ('turn_backq', 135), ('turn_side', 90), ('turn_frontq', 45), ('turn_front', 0)):
    a = math.radians(az)
    shot(nm, tc + Vector((math.cos(a) * 50, math.sin(a) * 50, -3.0)), tc, 30, res=(1100, 1000))
# The sheet's three views: ortho, 42.5 px/m, ground at y 980 of 1024.
oz = (980 - 512) / 42.5
for nm, ey in (('sheet_back', (-60, 0, oz)), ('sheet_side', (0, -60, oz)), ('sheet_front', (60, 0, oz))):
    shot(nm, ey, (0, 0, oz), res=(512, 1024), ortho=1024 / 42.5, env_on=False)
# Close: the niche.
shot('close_niche', (-13.5, 2.0, 7.5), (-3.2, 0, 11.2), 42, res=(1100, 1000))
# The image's framing: over the bars, the next lane, 19 m off, he's on the road's bend.
holder.rotation_euler = (0, 0, math.radians(16))
e = Vector((-19.0, 5.7, 1.45))
shot('ride', e, forward(e, 0.0, 12.5), 82, res=(1672, 941))
holder.rotation_euler = (0, 0, 0)
# From behind at 32 m. Full, and at the scene's block for real: drawn at 1/7, no smoothing, no AA.
for nm, lat, yaw in (('b32', 0.0, 0.0), ('b32_lane', -11.8, 8.0)):
    e = eye_at(32, lat)
    shot(nm, e, forward(e, yaw, 5.0), 82)
    if not (WANT and nm not in WANT):
        pass
wheel = next((o for o in rel if o.name == 'Wheel'), None)
belts = [o for o in rel if o.name.endswith('_Belt')]
sprockets = [o for o in rel if o.name.startswith('Track') and not o.name.endswith('_Belt')]
pitch = belts[0].get('pitch', 0.37) if belts else 0.37
for nm, lat, yaw in (('b32', 0.0, 0.0), ('b32_lane', -11.8, 8.0), ('b45', 0.0, 0.0), ('b20', 0.0, 0.0)):
    dist = {'b45': 45.0, 'b20': 20.0}.get(nm, 32.0)
    for i in range(8):
        # In motion: the bike's bob and sway, him a little away and back, the belt and wheel on, 45 m/s at 1/30 s.
        ds = i * 1.5
        e = Vector((-dist + 0.5 * math.sin(i * 1.3), lat + 0.28 * math.sin(i * 2.1), 1.45 + 0.06 * math.sin(i * 1.7)))
        if wheel:
            wheel.rotation_mode = 'XYZ'
            wheel.rotation_euler = (0, ds / 2.95, 0)
        for b in belts:
            if b.data.shape_keys:
                b.data.shape_keys.key_blocks[-1].value = (ds / pitch) % 1
        shot(f'{nm}_f{i}', e, forward(e, yaw + 0.5 * math.sin(i), 5.0 + 0.3 * math.sin(i * 0.9)), 82, res=(183, 103), samples=1)

# It comes apart: the panels off by tier, from behind at 32 m and three-quarter, with his reds showing. (Panel_ extras: break.)
wheel_ = wheel
panels = [o for o in rel if o.name.startswith('Panel_') and o.get('break')]
print('PANELS', sorted((o.name, o['break']) for o in panels))
for tier in (2, 3, 4):
    for o in panels:
        hide = o['break'] <= tier
        o.hide_render = hide
        for c in o.children_recursive:
            c.hide_render = hide
    e = Vector((-30.0, 8.0, 1.45))
    shot(f'broken{tier}', e, Vector((0, 0, 9.5)), 56, res=(1000, 1000))
for o in panels:
    o.hide_render = False
