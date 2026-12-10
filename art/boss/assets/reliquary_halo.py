"""The halo: ring r 4.4 tipped a little toward his back, with its stalks down to the tower, cold blue, jagged arc crawling on it, ArcPoint_* empties for the FX. Origin: the ring's centre, on reliquary's HaloMount. +X his forward.
As the sheet: a riveted metal hoop, worn, with the arc showing on it from anywhere. Run: blender --background --factory-startup --python art/boss/assets/reliquary_halo.py"""
import math
import os
import random
import sys

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _bossmats as B  # noqa: E402
import _common as A  # noqa: E402

NAME = 'reliquary_halo'
R, TILT = 4.4, math.radians(3)
kit = A.begin()
bpy.data.objects.remove(bpy.data.objects['City5'])
import _shrine as S  # noqa: E402
rng = random.Random(11)
mats = {k: None for k in S.SLOTS}
bm_ = B.mats(kit)
metal = B.material('City5BossHaloMetal', base=(0.1, 0.095, 0.1), orm=(1.0, 0.4, 0.75), emission=(0.1, 0.14, 0.28), strength=0.8, vcol=False)
for k in S.SLOTS:
    mats[k] = metal
mats['arc'] = B.glow('City5BossHaloRingLed', (0.16, 0.3, 1.0), 2.0)   # (Cold blue on the ring: _bossmats' halo at 4.5 clips to white.)
mats['arc_hot'] = bm_['arc_hot']
q = Matrix.Rotation(TILT, 3, 'Y')   # (Barely tipped, his back up: from the road it's already the sheet's ellipse by being 18 m overhead.)


def on(a, off=0.0, up=0.0):
    return q @ Vector(((R + off) * math.cos(a), (R + off) * math.sin(a), up))


def glow(s):
    return 'arc' if s else 'arc_hot'


g = S.G()
n = 32
# The hoop: a square-ish section, its outer face lit by the arc. Thick enough for one block of the pixel at 32 m.
prof = [(0.0, 0.17), (0.17, 0.0), (0.0, -0.17), (-0.17, 0.0)]
rings = []
for i in range(n):
    a = 2 * math.pi * i / n
    rings.append([g.bm.verts.new(on(a, x, z)) for x, z in prof])
for i in range(n):
    a, b = rings[i], rings[(i + 1) % n]
    for k in range(4):
        j = (k + 1) % 4
        g._face((a[k], a[j], b[j], b[k]), 'iron')
# The glow: one jagged ribbon on the hoop's outer edge, crawling, not even. As one line at the pixel; the hoop's dark behind it close to.
pts = []
for i in range(44):
    a = 2 * math.pi * i / 44
    pts.append((a, rng.uniform(-0.13, 0.13), rng.uniform(0.0, 0.05)))
low = [g.bm.verts.new(on(a, off + 0.14, u - 0.11)) for a, u, off in pts]
hi = [g.bm.verts.new(on(a, off + 0.14, u + 0.11)) for a, u, off in pts]
for i in range(len(pts)):
    j = (i + 1) % len(pts)
    g._face((low[i], low[j], hi[j], hi[i]), 'arc')
# Bolts off it: jagged ribbons, as the sheet's. Crossed quads so they read from anywhere.
points = []
for i in range(10):
    a = 2 * math.pi * (i + rng.uniform(-0.2, 0.2)) / 10
    points.append(a)
    p = on(a, 0.15, 0.0)
    d = (on(a, 1.0, 0.0) - on(a, 0.0, 0.0)).normalized()
    d = (d + Vector((rng.uniform(-0.4, 0.4), rng.uniform(-0.4, 0.4), rng.uniform(-0.55, 0.65)))).normalized()
    seg = 5
    wid = 0.11
    side = d.cross(Vector((0, 0, 1))).normalized()
    a0, b0 = None, None
    for s in range(seg + 1):
        j = Vector((rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3))) if s else Vector()
        c = p + d * (s * rng.uniform(0.3, 0.42)) + j
        w = wid * (1 - s / (seg + 1))
        a1 = g.bm.verts.new(c - side * w)
        b1 = g.bm.verts.new(c + side * w)
        if a0:
            g._face((a0, b0, b1, a1), 'arc_hot' if s < 3 else 'arc')
        a0, b0 = a1, b1
# Stalks: two down from each side to the tower's shoulders (the tower's at his back half, around z -1.5 from here).
for side in (-1, 1):
    a = math.pi / 2 * side
    for ax, foot in ((a + side * 0.42, (-2.4, side * 1.3, -2.7)), (a - side * 0.42, (-0.6, side * 1.0, -2.0))):
        g.beam(on(ax, -0.05, 0.0), foot, 0.17, 0.17, 'iron')
        c = on(ax, -0.05, 0.0)
        g.box(c, (0.42, 0.42, 0.42), 'iron')
me = g.to_mesh(NAME)
for s in S.SLOTS:
    me.materials.append(mats[s])
# Only slots used.
used = sorted({p.material_index for p in me.polygons})
new, remap = [], {}
for i in used:
    t = mats[S.SLOTS[i]]
    if t not in new:
        new.append(t)
    remap[i] = new.index(t)
idx = [remap[p.material_index] for p in me.polygons]
me.materials.clear()
for t in new:
    me.materials.append(t)
for p, i in zip(me.polygons, idx):
    p.material_index = i
o = bpy.data.objects.new('Halo', me)
bpy.context.scene.collection.objects.link(o)
for i, a in enumerate(points):
    e = bpy.data.objects.new(f'ArcPoint_{i}', None)
    e.location = on(a, 0.2, 0.0)
    bpy.context.scene.collection.objects.link(e)
    e.parent = o
# A soft blue band round it: the ribbon's thinner than a block of the pixel at 32 m and would come and go. Its top wanders, like what's crawling on it. Blended, past white.
import numpy as np  # noqa: E402
W_, H_ = 4, 32
v_ = np.abs(np.linspace(-1, 1, H_))[:, None]
px = np.zeros((H_, W_, 4), np.float32)
px[..., 0], px[..., 1], px[..., 2] = 0.2, 0.38, 1.0
px[..., 3] = np.repeat(np.exp(-(v_ / 0.6) ** 2) * 0.72, W_, axis=1)
img = bpy.data.images.new('reliquary_halo_aura', W_, H_, alpha=True)
img.pixels.foreach_set(px.ravel())
img.filepath_raw = os.path.join(S.TEX_DIR, 'reliquary_halo_aura.png')
img.file_format = 'PNG'
img.save()
img.pack()
am = bpy.data.materials.new('City5BossHaloAuraLed')
am.use_nodes = True
nt = am.node_tree
pn = nt.nodes['Principled BSDF']
it = nt.nodes.new('ShaderNodeTexImage')
it.image = img
nt.links.new(it.outputs['Color'], pn.inputs['Base Color'])
nt.links.new(it.outputs['Alpha'], pn.inputs['Alpha'])
pn.inputs['Emission Color'].default_value = (0.18, 0.34, 1.0, 1)
pn.inputs['Emission Strength'].default_value = 1.5
pn.inputs['Roughness'].default_value = 1.0
am.surface_render_method = 'BLENDED'
am.use_backface_culling = False
vs, fs, us = [], [], []
ns = 34
for i in range(ns):
    a = 2 * math.pi * i / ns
    t = rng.uniform(0.4, 0.62)
    b = rng.uniform(0.4, 0.62)
    vs += [tuple(on(a, 0.14, -b)), tuple(on(a, 0.14, t))]
for i in range(ns):
    j = (i + 1) % ns
    fs.append((2 * i, 2 * j, 2 * j + 1, 2 * i + 1))
ame = bpy.data.meshes.new('HaloAura')
ame.from_pydata(vs, [], fs)
ame.materials.append(am)
uvl = ame.uv_layers.new(name='UVMap')
for li, lp in enumerate(ame.loops):
    uvl.data[li].uv = (0.5, 0.0 if lp.vertex_index % 2 == 0 else 1.0)
ame.update()
ao = bpy.data.objects.new('HaloAura', ame)
bpy.context.scene.collection.objects.link(ao)
ao.parent = o
tris = A._check(kit, NAME, 800)
path = A.export(NAME)
print(f'ASSET {NAME}: {tris} tris, {os.path.getsize(path)} bytes -> {path}')
