"""Bakes the altar's light with Cycles, across the whole tower at once: what its glass, its helix and the oculus overhead throw on its own stone. One map a row, written to art/boss/tex/altar_<row>_light.jpg,
which the rows then wear as their stone's emission (no lamps at runtime).

    blender --background --factory-startup --python art/boss/assets/_altar_bake.py [-- samples]
"""
import math
import os
import sys

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _altar as X  # noqa: E402

A, B = X.A, X.B
argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
SAMPLES = int(argv[0]) if argv else 96
if len(argv) > 1 and argv[1] == 'lite':
    X.use_lite()
SIZES = {'altar_base': 1024, 'altar_body': 1024, 'altar_spire': 1024, 'gantry_wide': 512, 'gantry_thin': 512, 'pit_floor': 512}
EXPOSURE = {'altar_base': 0.024, 'altar_body': 0.012, 'altar_spire': 0.02, 'gantry_wide': 0.05, 'gantry_thin': 0.05, 'pit_floor': 0.02}

kit = A.begin()
scene = bpy.context.scene
scene.render.engine = 'CYCLES'
prefs = bpy.context.preferences.addons['cycles'].preferences
try:
    prefs.compute_device_type = 'METAL'
    prefs.get_devices()
    for d in prefs.devices:
        d.use = True
    scene.cycles.device = 'GPU'
except Exception as e:  # noqa: BLE001
    print('bake on the CPU:', e)
scene.cycles.samples = SAMPLES
scene.cycles.use_denoising = False
scene.cycles.max_bounces = 3
scene.render.bake.use_pass_direct = True
scene.render.bake.use_pass_indirect = True
scene.render.bake.use_pass_color = False
scene.render.bake.margin = 6

# The cold room round it: a dim world.
w = bpy.data.worlds.new('Room')
w.use_nodes = True
w.node_tree.nodes['Background'].inputs['Color'].default_value = (0.05, 0.08, 0.16, 1)
w.node_tree.nodes['Background'].inputs['Strength'].default_value = 1.0
scene.world = w

# The oculus, straight overhead, the arc light's source.
oc = bpy.data.objects.new('Oculus', bpy.data.lights.new('Oculus', 'AREA'))
oc.data.shape = 'DISK'
oc.data.size = 56.0
oc.data.energy = 6.0e5
oc.data.color = (0.62, 0.78, 1.0)
oc.location = (0, 0, 188)
scene.collection.objects.link(oc)

# What the pit's mist would throw up on the foot, for the legs' rims: a pale ring on the floor, in the bake only.
pool = X.bmesh.new()
X.lath(pool, [(50.0, -39.0), (72.0, -39.0)], 32, cap_top=False, cap_bottom=False)
ploom = B.glow('City5BossAltarBakePool', (0.5, 0.62, 0.85), 7.0)
pool_o = A.obj(kit.mesh_from('altar_pool', pool, [ploom]))

# Everything lit gives its light with its true strength, boosted so the near stone reads: the bake's own numbers, set against the stills.
g = X.glow_mats(kit)
BOOST = 22.0
for k_, m in g.items():
    p = m.node_tree.nodes['Principled BSDF']
    # (The helix's spill's kept low: it's to be the one strong colour on the helix, not on all the stone round it.)
    p.inputs['Emission Strength'].default_value *= BOOST * (0.3 if k_.startswith('helix') else 1.0)
stone = B.material('City5BossAltarBakeStone', base=(0.42, 0.44, 0.48), orm=(1.0, 0.8, 0.0), vcol=False)
saint = stone

objs = {}
for name in ('altar_base', 'altar_body', 'altar_helix', 'altar_spire'):
    parts = X.tower_part(kit, name, [stone, saint], [g[k] for k in X.GLOW_SLOTS])
    if name != 'altar_helix':
        objs[name] = parts[0]

# The gantries and the floor, as what they block and bounce.
for wide in (True, False):
    for deg in ((0, 90, 180, 270) if wide else (45, 135, 225, 315)):
        s_, g_ = X.bmesh.new(), X.bmesh.new()
        X.build_gantry(s_, g_, wide)
        me = kit.mesh_from(f'gantry_{deg}', s_, [stone, stone])
        o = A.obj(me)
        if deg in (0, 45):
            X.smart_uv(o, margin=0.006)
            objs['gantry_wide' if wide else 'gantry_thin'] = o
        o.rotation_euler = (0, 0, math.radians(deg))
        g_.free()
s_ = X.bmesh.new()
X.build_floor(s_)
fl = kit.mesh_from('pit_floor', s_, [stone], recalc=False)
flo = A.obj(fl, loc=(0, 0, X.FLOOR_Z))
X.floor_uv(fl)
objs['pit_floor'] = flo

os.makedirs(B.BOSS_TEX, exist_ok=True)


def srgb(x):
    return np.where(x <= 0.0031308, 12.92 * x, 1.055 * np.power(np.maximum(x, 1e-6), 1 / 2.4) - 0.055)


nt = stone.node_tree
for name, o in objs.items():
    size = 512 if X.LITE else SIZES[name]
    if X.LITE and name == 'pit_floor':
        continue      # (Its UVs are planar: the phone's floor wears the same map.)
    pool_o.hide_render = name == 'pit_floor'
    img = bpy.data.images.new(name + '_bake', size, size, float_buffer=True, alpha=False)
    node = nt.nodes.new('ShaderNodeTexImage')
    node.image = img
    uvn = nt.nodes.new('ShaderNodeUVMap')
    uvn.uv_map = 'UVMap'
    nt.links.new(uvn.outputs['UV'], node.inputs['Vector'])
    nt.nodes.active = node
    for x in bpy.context.selected_objects:
        x.select_set(False)
    bpy.context.view_layer.objects.active = o
    o.select_set(True)
    o.data.uv_layers.active = o.data.uv_layers['UVMap']
    bpy.ops.object.bake(type='DIFFUSE', pass_filter={'DIRECT', 'INDIRECT'}, margin=6, use_clear=True, use_selected_to_active=False)
    px = np.array(img.pixels[:], np.float32).reshape(size, size, 4)[..., :3]
    L = px.max(axis=2)
    lit = L[L > 1e-4]
    print(f'BAKE {name}: percentiles 50/90/99/99.9 = {np.percentile(lit, 50):.3f} {np.percentile(lit, 90):.3f} {np.percentile(lit, 99):.3f} {np.percentile(lit, 99.9):.3f}')
    # A soft shoulder: the highlights kept, the dark lifted little.
    # Most of the light's colour taken out: the stone's lit cold, not blue.
    lum = (px * np.array([0.2126, 0.7152, 0.0722])).sum(axis=2, keepdims=True)
    px = px * 0.35 + lum * np.array([0.5, 0.66, 1.0]) * 0.65
    v = px * EXPOSURE[name]
    v = v / (1.0 + v * 0.55)
    out = np.ones((size, size, 4), np.float32)
    out[..., :3] = srgb(np.clip(v, 0, 1))
    res = bpy.data.images.new(name + '_light', size, size, alpha=False)
    res.pixels.foreach_set(out.ravel())
    path = os.path.join(B.BOSS_TEX, 'altar_' + name.replace('altar_', '') + ('_lite' if X.LITE else '') + '_light.jpg')
    res.filepath_raw = path
    res.file_format = 'JPEG'
    scene.render.image_settings.quality = 90
    res.save()
    print('BAKED', path)
    nt.nodes.remove(node)
    nt.nodes.remove(uvn)
