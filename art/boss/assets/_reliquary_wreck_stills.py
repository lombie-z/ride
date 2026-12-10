"""The wreck's and the copy's stills, from the exported glbs: blender --background --factory-startup --python art/boss/assets/_reliquary_wreck_stills.py -- <outdir> Then _reliquary_post2 in the same tool."""
import math
import os
import sys

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
ASSETS = os.path.join(ROOT, 'art', 'out', 'assets')
argv = sys.argv[sys.argv.index('--') + 1:]
OUT = argv[0]
os.makedirs(OUT, exist_ok=True)
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
scene = bpy.context.scene
LITE = '.lite' if os.environ.get('LITE') else ''


def imp(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    return [o for o in bpy.data.objects if o not in before]


boss = bpy.data.collections.new('Boss')
scene.collection.children.link(boss)
new = imp(os.path.join(ASSETS, f'reliquary_wreck{LITE}.glb'))
for o in new:
    for c in o.users_collection:
        c.objects.unlink(o)
    boss.objects.link(o)
inst = bpy.data.objects.new('Mirror', None)
inst.instance_type = 'COLLECTION'
inst.instance_collection = boss
inst.scale = (1, 1, -1)
scene.collection.objects.link(inst)
print('WRECK TRIS', sum(len(p.vertices) - 2 for o in new if o.type == 'MESH' for p in o.data.polygons))
import _stills_env as E  # noqa: E402
E.OUT, E.WANT, E.inst = OUT, None, inst
shot, forward = E.shot, E.forward
# The wreck on the outer lane, you on the inner: stage two's image's view, and the stop 16 m short.
e = Vector((-22.0, 11.8, 1.45))
shot('w_ride', e, forward(e, -22.0, 7.0), 82, res=(1672, 941))
e = Vector((-16.0, 11.8, 1.45))
shot('w_stop', e, forward(e, -30.0, 12.0), 82)
e = Vector((-34.0, 11.8, 1.45))
shot('w_far', e, forward(e, -14.0, 5.0), 82)
tc = Vector((0, 0, 3.5))
for nm, ey in (('w_side', (0, 44, 5.0)), ('w_q', (-30, 26, 9.0)), ('w_top', (0, 0.1, 62)), ('w_q2', (30, 24, 8.0))):
    shot(nm, ey, tc, 34)
for i in range(4):
    e = Vector((-30.0 + i * 1.5, 11.8 + 0.2 * math.sin(i * 2.1), 1.45 + 0.06 * math.sin(i * 1.7)))
    shot(f'w_far_f{i}', e, forward(e, -16.0, 5.0), 82, res=(183, 103), samples=1)
# The copy, on bike5, from behind at 26 m: hide the wreck and stand him on the road.
for o in new:
    o.hide_render = True
inst.hide_render = True
boss2 = imp(os.path.join(ROOT, 'public', 'models', 'bike5.glb'))
bike = bpy.data.objects['Bike5']
ri = imp(os.path.join(ASSETS, f'rider_copy{LITE}.glb'))
r = next(o for o in ri if o.name == 'Rider')
r.parent = bike
r.location = tuple(r['bike_seat'])
bpy.context.view_layer.update()
E.inst = None
# (Lit a little for the look: on the site his gloss is the env map and the hemi light; there are none here.)
w2 = bpy.data.worlds.new('Fill')
w2.use_nodes = True
w2.node_tree.nodes['Background'].inputs['Color'].default_value = (0.22, 0.27, 0.42, 1)
scene.world = w2
sun = bpy.data.lights.new('S', 'SUN')
sun.energy = 1.4
sun.color = (0.7, 0.8, 1.0)
so = bpy.data.objects.new('S', sun)
so.rotation_euler = (1.0, 0.0, 2.3)
scene.collection.objects.link(so)
import builtins  # noqa: E402
_ = builtins
for nm, e, look, fov, res in (('copy_close', (-3.5, 1.9, 1.3), (0, 0, 1.0), 42, (1280, 720)), ('copy_side', (0.1, 6.0, 1.2), (0, 0, 1.0), 26, (1280, 720)), ('copy_back', (-26, 0, 1.45), None, 82, (1280, 720))):
    ee = Vector(e)
    E.shot(nm, ee, Vector(look) if look else forward(ee, 0, 5), fov, res=res)
