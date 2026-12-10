"""wall_bay_statue H: niche, hooded saint on a plinth, a helix of cold arc light in her hands. 48 tall, 14 wide, as concept-boss-ride's right. See _saint.py, _wall.py.
Her mesh and maps come from _saint_make.py. This lights them and the bay, and exports.

    blender --background --factory-startup --python art/boss/assets/wall_bay_statue.py          wall_bay_statue.glb, stills, turnaround
    LITE=1 blender ... the same                                                                  wall_bay_statue.lite.glb
"""
import math
import os
import subprocess
import sys

import bmesh
import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import _saint as S  # noqa: E402
import _wall as W  # noqa: E402

A, B = W.A, W.B
NAME = 'wall_bay_statue'
INDEX = 0                    # its place in the row's pattern
HELIX_BOOST = float(os.environ.get('HELIX_BOOST', 5.0))
HALO_BOOST = float(os.environ.get('HALO_BOOST', 3.0))
SAINT_EXPOSURE = float(os.environ.get('SAINT_EXPOSURE', 1.5))
LITE = W.LITE
kit = A.begin()
kit._tex.clear()
scene = bpy.context.scene
m = B.mats(kit)

# The stone: frame, plinth, in the bay's flat frame, then laid on the ring.
bm = bmesh.new()
W.frame(bm, W.DEPTH)
W.quad(bm, (W.DEPTH, -W.W, 0), (W.DEPTH, W.W, 0), (W.DEPTH, W.W, W.TOP), (W.DEPTH, -W.W, W.TOP), W.DARK)
W.box(bm, -3.9, 10.6, -8.3, 8.3, 0.0, 1.1)
W.box(bm, -3.4, 10.2, -7.7, 7.7, 1.1, 2.5)
if not LITE:
    W.box(bm, -3.65, 10.4, -8.0, 8.0, 1.1, 1.45)  # a moulding on its shoulder
W.bend(bm)
stone_slots = W.stone_slots(kit)
me = kit.mesh_from(NAME + '_stone', bm, stone_slots, smooth=False, recalc=False)
stone = A.obj(me)
W.smart_uv(stone, margin=0.006)

# The saint.
d = np.load(os.path.join(HERE, '_saint_low.npz'))
sv, sf, suv = d['v'].copy(), d['f'], d['uv']
sv[:, 0] += S.PROUD
sm = bpy.data.meshes.new('saint')
sm.from_pydata(sv.tolist(), [], sf.tolist())
sm.update()
sm.polygons.foreach_set('use_smooth', [True] * len(sm.polygons))
ul = sm.uv_layers.new(name='UVMap')
ul.data.foreach_set('uv', suv.ravel())
W.bend_mesh(sm)
saint = A.obj(sm, name='saint')
if LITE:
    mod = saint.modifiers.new('d', 'DECIMATE')
    mod.ratio = 0.55
    bpy.context.view_layer.objects.active = saint
    saint.select_set(True)
    bpy.ops.object.modifier_apply(modifier='d')
    saint.select_set(False)

# The glow: helix, halo, the pier's lamp.
HEL, HAL, LAMP = 0, 1, 2
g = bmesh.new()


def tube_into(b, pts, radii, n, mat, closed=False):
    if closed:
        pts = list(pts)
    V, F = S.tube(pts, radii, n)
    vs = [b.verts.new(tuple(p)) for p in V]
    faces = F if not closed else F[:-2]
    for q in faces:
        b.faces.new([vs[i] for i in q]).material_index = mat
    if closed:
        L = len(pts)
        for k in range(n):
            j = (k + 1) % n
            b.faces.new((vs[(L - 1) * n + k], vs[(L - 1) * n + j], vs[j], vs[k])).material_index = mat


s0, s1, rungs = S.helix_lines(cx=-0.35 + S.PROUD, steps=40 if LITE else 64)
for line in (s0, s1):
    env = np.minimum(1.0, np.minimum(np.arange(len(line)), len(line) - 1 - np.arange(len(line))) / 3.0) * 0.55 + 0.45
    tube_into(g, line, 0.29 * env, 4 if LITE else 6, HEL)
for a, b_ in (rungs[::2] if LITE else rungs):
    tube_into(g, [a, (a + b_) / 2, b_], [0.13, 0.13, 0.13], 3 if LITE else 4, HEL)
c, r = S.halo_at()
c = (c[0] + S.PROUD, c[1], c[2])
n_halo = 28 if LITE else 44
ring = [(c[0], c[1] + r * math.cos(2 * math.pi * i / n_halo), c[2] + r * math.sin(2 * math.pi * i / n_halo)) for i in range(n_halo)]
tube_into(g, ring, [0.26] * n_halo, 4, HAL, closed=True)
W.pier_lamp(g)
for f in list(g.faces):
    if f.material_index == 0 and all(v.co.z > 46 for v in f.verts) and all(v.co.y < -9 for v in f.verts):
        f.material_index = LAMP
W.bend(g)
helix_m = B.glow('City5BossWallHelixLed', (0.28, 0.5, 1.0), 2.0)
halo_m = B.glow('City5BossWallHaloLed', (0.3, 0.5, 1.0), 1.5)
glow_mats = [helix_m, halo_m, m['strip_cold']]
gme = kit.mesh_from(NAME + '_glow', g, glow_mats, smooth=True)
glow = A.obj(gme)

# The light. Bake-only: neighbours and the room.
W.cycles(320 if not LITE else 128)
extra = W.neighbours(INDEX)
W.room(scene)
for mat, boost in ((helix_m, HELIX_BOOST), (halo_m, HALO_BOOST)):
    mat.node_tree.nodes['Principled BSDF'].inputs['Emission Strength'].default_value *= boost

tag = NAME + ('_lite' if LITE else '')
W.atlas(tag, stone, 512 if LITE else 1024, exposure=1.4)

# Her own light: on her normal map and stone.
bake_saint = bpy.data.materials.new('City5BossWallSaintLightBake')
bake_saint.use_nodes = True
nt = bake_saint.node_tree
pr = nt.nodes['Principled BSDF']
pr.inputs['Base Color'].default_value = (0.8, 0.8, 0.8, 1)
pr.inputs['Roughness'].default_value = 0.85
nm = nt.nodes.new('ShaderNodeNormalMap')
nm.uv_map = 'UVMap'
it = nt.nodes.new('ShaderNodeTexImage')
it.image = B._image('wall_saint_n', data=True)
uvn = nt.nodes.new('ShaderNodeUVMap')
uvn.uv_map = 'UVMap'
nt.links.new(uvn.outputs['UV'], it.inputs['Vector'])
nt.links.new(it.outputs['Color'], nm.inputs['Color'])
nt.links.new(nm.outputs['Normal'], pr.inputs['Normal'])
saint.data.materials.append(bake_saint)
if not LITE:
    bimg = B._image('wall_saint_base')
    size = bimg.size[0]
    bpx = np.array(bimg.pixels[:], np.float32).reshape(bimg.size[1], size, -1)[..., :3]
    base_lin = np.where(bpx <= 0.04045, bpx / 12.92, ((bpx + 0.055) / 1.055) ** 2.4)
    L = W.bake_pass(saint, size, 'DIFFUSE', {'DIRECT', 'INDIRECT'})
    lit = L.max(axis=2)
    print(f'BAKE saint: light percentiles 50/90/99/99.9 = {np.percentile(lit, 50):.3f} {np.percentile(lit, 90):.3f} {np.percentile(lit, 99):.3f} {np.percentile(lit, 99.9):.3f}')
    L = W.tame(L)
    v = L * base_lin * SAINT_EXPOSURE
    v = v / (1.0 + v * 0.45)
    W.save_jpg('wall_saint_light', W.srgb(np.clip(v, 0, 1)))

# Bake's done: what's left is the piece.
for o in extra:
    bpy.data.objects.remove(o)
for o in list(bpy.context.scene.objects):
    if o.type == 'LIGHT':
        bpy.data.objects.remove(o)
for mat, boost in ((helix_m, HELIX_BOOST), (halo_m, HALO_BOOST)):
    mat.node_tree.nodes['Principled BSDF'].inputs['Emission Strength'].default_value /= boost
scene.render.engine = 'BLENDER_EEVEE'
stone.data.materials.clear()
stone.data.materials.append(W.lit_stone('StatueStone' + ('Lite' if LITE else ''), tag))
for p in stone.data.polygons:
    p.material_index = 0
saint.data.materials.clear()
saint.data.materials.append(B.material('City5BossWallSaint', base='wall_saint_base', normal='wall_saint_n', orm=(1.0, 0.62, 0.0), emission='wall_saint_light', strength=1.0, vcol=False))

AMB = (0.014, 0.018, 0.032)
tris = W.finish(kit, NAME, 12000, eye=W.pt(-10.0, -34.0, 1.45), look_at=W.pt(3.0, 0.0, 22.0), fov=70.0, ambient=AMB)
print('SAINT TRIS', len(saint.data.polygons), 'STONE', kit.tris(stone.data), 'GLOW', kit.tris(glow.data), 'ALL', tris)
if not LITE:
    # The turnaround: square on, three quarters both ways, side, from the road's far side at her middle's height. And the approval still, up at her, from the lane.
    frames = []
    for i, (y, x) in enumerate(((0.0, -62.0), (-38.0, -50.0), (38.0, -50.0), (-62.0, -14.0), (62.0, -14.0))):
        n = f'{NAME}-turn{i}'
        A.still(n, eye=W.pt(x, y, 24.0), look_at=W.pt(4.0, 0.0, 26.0), fov=50.0, ambient=AMB)
        frames.append(os.path.join(A.STILLS, n + '.png'))
    subprocess.run(['/opt/homebrew/bin/magick', 'montage', *frames, '-tile', '5x1', '-geometry', '640x360+2+2', '-background', 'black', os.path.join(A.STILLS, NAME + '-turnaround.png')], check=False)
    A.still(NAME + '-approval', eye=W.pt(-16.0, -24.0, 1.45), look_at=W.pt(4.0, 0.0, 25.0), fov=75.0, ambient=AMB)
