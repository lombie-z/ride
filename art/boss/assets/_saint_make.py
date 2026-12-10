"""Makes the saint's mesh and maps once, from the scan. Everything else reads what this leaves: art/boss/assets/_saint_low.npz, art/boss/tex/wall_saint_base.jpg, wall_saint_n.jpg.

    SAINT_SCAN=<a 300k-triangle npz of the scan, v and f> blender --background --factory-startup --python art/boss/assets/_saint_make.py

(The source is the 2M-triangle STL in art/boss/LICENSES.md, taken to 300k with a Decimate modifier: not kept here, it's 100 MB.)
"""
import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import _saint as S  # noqa: E402
import _wall as W  # noqa: E402

B, A = W.B, W.A
SRC = os.environ['SAINT_SCAN']
BODY_TRIS = int(os.environ.get('BODY_TRIS', 4200))
HEAD_TRIS = int(os.environ.get('HEAD_TRIS', 520))
SIZE = int(os.environ.get('SAINT_SIZE', 1024))


def mesh(name, v, f, smooth=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata(np.asarray(v).tolist(), [], np.asarray(f).tolist() if isinstance(f, np.ndarray) else f)
    me.update()
    me.polygons.foreach_set('use_smooth', [smooth] * len(me.polygons))
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    return o


def subset(v, f, mask):
    ff = f[mask]
    keep, inv = np.unique(ff, return_inverse=True)
    return v[keep], inv.reshape(-1, 3)


def largest(v, f):
    """The largest connected piece."""
    parent = np.arange(len(v))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a
    for a, b, c in f:
        ra, rb, rc = find(a), find(b), find(c)
        parent[rb] = ra
        parent[rc] = ra
    roots = np.array([find(i) for i in range(len(v))])
    u, c = np.unique(roots, return_counts=True)
    m = roots[f[:, 0]] == u[np.argmax(c)]
    return subset(v, f, m)


def decimate(o, tris, back_weight=None):
    """To about `tris` triangles. back_weight: spend less on what faces the wall."""
    now = len(o.data.polygons)
    m = o.modifiers.new('d', 'DECIMATE')
    m.ratio = min(1.0, tris / now)
    bpy.context.view_layer.objects.active = o
    o.select_set(True)
    bpy.ops.object.modifier_apply(modifier='d')
    o.select_set(False)
    print('decimated', o.name, now, '->', len(o.data.polygons))


def join(name, objs):
    """All into one mesh object, as triangles and quads, smooth."""
    bm = bmesh.new()
    for o in objs:
        bm.from_mesh(o.data)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    res = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(res)
    return res


def cloth(name, cols, rows_up, rows_low, fine, body_bvh):
    """The hood and mantle: outer grid, the hood's inner shell, the rim between them, a turned edge on the lower fronts."""
    P, Ax, us = S.mantle_grid(cols, rows_up, rows_low, fine)
    # Stands clear of her: a ray in from outside to her surface.
    nr, nc, _ = P.shape
    for i in range(nr):
        for j in range(nc):
            if P[i, j, 2] > 39.5:
                continue
            ax = Vector(Ax[i, j])
            p = Vector(P[i, j])
            d = p - ax
            ln = d.length
            if ln < 1e-3:
                continue
            n = d / ln
            hit = body_bvh.ray_cast(ax + n * 14.0, -n, 14.0)
            if hit[0] is not None:
                rs = (hit[0] - ax).length
                if ln < rs + 0.22:
                    P[i, j] = list(ax + n * (rs + 0.22))
    V = P.reshape(-1, 3).tolist()
    F = []
    idx = lambda i, j: i * nc + j  # noqa: E731
    for i in range(nr - 1):
        for j in range(nc - 1):
            F.append((idx(i, j), idx(i + 1, j), idx(i + 1, j + 1), idx(i, j + 1)))
    # The hood's inside: the same rows, in from the outer, down to the collar.
    rows_in = [i for i in range(nr) if 38.4 < P[i, 0, 2]]
    stride = 1 if fine else 2
    cols_in = sorted(set(list(range(0, nc, stride)) + [nc - 1]))
    base = len(V)
    for i in rows_in:
        for j in cols_in:
            ax = Ax[i, j]
            p = P[i, j]
            d = p - ax
            ln = max(np.linalg.norm(d), 1e-3)
            V.append((ax + d * max(0.15, (1 - 0.52 / ln))).tolist())
    ii = lambda a, b: base + a * len(cols_in) + b  # noqa: E731
    for a in range(len(rows_in) - 1):
        for b in range(len(cols_in) - 1):
            F.append((ii(a, b), ii(a, b + 1), ii(a + 1, b + 1), ii(a + 1, b)))
    # The rim: outer edge to inner edge, both sides.
    for a in range(len(rows_in) - 1):
        i0, i1 = rows_in[a], rows_in[a + 1]
        F.append((idx(i0, 0), ii(a, 0), ii(a + 1, 0), idx(i1, 0)))
        L = len(cols_in) - 1
        F.append((idx(i0, nc - 1), idx(i1, nc - 1), ii(a + 1, L), ii(a, L)))
    # A turned edge down the lower fronts, for the thickness of the cloth.
    base2 = len(V)
    low = [i for i in range(nr) if P[i, 0, 2] <= 38.6]
    for i in low:
        for j in (0, nc - 1):
            ax, p = Ax[i, j], P[i, j]
            d = p - ax
            ln = max(np.linalg.norm(d), 1e-3)
            V.append((ax + d * (1 - 0.35 / ln)).tolist())
    for a in range(len(low) - 1):
        F.append((idx(low[a], 0), base2 + a * 2, base2 + (a + 1) * 2, idx(low[a + 1], 0)))
        F.append((idx(low[a], nc - 1), idx(low[a + 1], nc - 1), base2 + (a + 1) * 2 + 1, base2 + a * 2 + 1))
    return mesh(name, V, F)


def arm_objs(name, fine):
    V, F = [], []
    for pv, pf in S.arms(fine):
        b = len(V)
        V += [list(p) for p in pv]
        F += [tuple(i + b for i in q) for q in pf]
    return mesh(name, V, F)


kit = A.begin()
scene = bpy.context.scene
data = np.load(SRC)
v, f = data['v'].astype(np.float64), data['f'].astype(np.int64)
c = v[f].mean(1)

# Her body: to the cut, what's in her raised hand's way goes under the mantle.
bv, bf = largest(*subset(v, f, c[:, 2] < S.CUT))
bv = S.scan_to_flat(bv)
# Her face and head, cut away from her hand and veil.
face = (((c[:, 0] - 19.2) / 5.9) ** 2 + ((c[:, 2] - 113.4) / 8.1) ** 2 < 1.0) & (c[:, 1] < 21.0)   # her face alone: the hood's in its edges' way
hv, hf = largest(*subset(v, f, face))
hv = S.head_to_flat(hv)

hi_body = mesh('hi_body', bv, bf)
hi_head = mesh('hi_head', hv, hf)
bvh = BVHTree.FromPolygons(bv.tolist(), bf.tolist())

# Low: the same shapes, far fewer triangles.
lo_body = mesh('lo_body', bv, bf)
decimate(lo_body, BODY_TRIS)
lo_head = mesh('lo_head', hv, hf)
decimate(lo_head, HEAD_TRIS)
lo_cloth = cloth('lo_cloth', 44, 15, 12, False, bvh)
lo_arms = arm_objs('lo_arms', False)


def outward(o):
    """Made surfaces only: the scan's patches keep their own winding (an open patch has no outside to find)."""
    me = o.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(me)
    bm.free()


outward(lo_cloth)
outward(lo_arms)
low = join('saint', [lo_body, lo_head, lo_cloth, lo_arms])
for o in (lo_body, lo_head, lo_cloth, lo_arms):
    bpy.data.objects.remove(o)
# Triangles, so what's baked is what's drawn.
bm = bmesh.new()
bm.from_mesh(low.data)
bmesh.ops.triangulate(bm, faces=bm.faces[:])
bm.to_mesh(low.data)
bm.free()
low.data.polygons.foreach_set('use_smooth', [True] * len(low.data.polygons))
print('LOW', len(low.data.polygons))

hi_cloth = cloth('hi_cloth', 176, 60, 48, True, bvh)
hi_arms = arm_objs('hi_arms', True)
for o in (hi_cloth, hi_arms):
    outward(o)
    o.data.polygons.foreach_set('use_smooth', [True] * len(o.data.polygons))
hi = join('hi', [hi_body, hi_head, hi_cloth, hi_arms])
for o in (hi_body, hi_head, hi_cloth, hi_arms):
    bpy.data.objects.remove(o)

W.smart_uv(low, margin=0.004, angle=58.0)

W.cycles(32)
stone = bpy.data.materials.new('City5BossWallSaintBake')
stone.use_nodes = True
pr = stone.node_tree.nodes['Principled BSDF']
pr.inputs['Base Color'].default_value = (0.5, 0.5, 0.5, 1)
low.data.materials.append(stone)
hi.data.materials.append(stone)

# Normal: high on low.
img = bpy.data.images.new('n_bake', SIZE, SIZE, float_buffer=True, alpha=False)
img.colorspace_settings.name = 'Non-Color'
nt = stone.node_tree
n = nt.nodes.new('ShaderNodeTexImage')
n.image = img
nt.nodes.active = n
for x in bpy.context.selected_objects:
    x.select_set(False)
hi.select_set(True)
low.select_set(True)
bpy.context.view_layer.objects.active = low
bpy.ops.object.bake(type='NORMAL', normal_space='TANGENT', use_selected_to_active=True, cage_extrusion=0.32, max_ray_distance=0.7, margin=8, use_clear=True)
pxn = np.array(img.pixels[:], np.float32).reshape(SIZE, SIZE, 4)[..., :3].copy()
W.save_jpg('wall_saint_n', np.clip(pxn, 0, 1))
print('normal baked')
hi.select_set(False)
low.select_set(False)
bpy.data.objects.remove(hi)
nt.nodes.remove(n)

# Her stone, worn, stained down its folds by its own occlusion.
ao = W.bake_pass(low, SIZE, 'AO', set())
ao = np.clip(ao, 0, 1)
stone_img = None
if B.has('saint_stone'):
    m2 = bpy.data.materials.new('City5BossWallSaintBakeStone')
    m2.use_nodes = True
    t2 = m2.node_tree
    tc = t2.nodes.new('ShaderNodeTexCoord')
    mp = t2.nodes.new('ShaderNodeMapping')
    mp.inputs['Scale'].default_value = (0.2, 0.2, 0.2)
    t2.links.new(tc.outputs['Object'], mp.inputs['Vector'])
    it = t2.nodes.new('ShaderNodeTexImage')
    it.image = B._image('saint_stone')
    it.projection = 'BOX'
    it.projection_blend = 0.3
    t2.links.new(mp.outputs['Vector'], it.inputs['Vector'])
    t2.links.new(it.outputs['Color'], t2.nodes['Principled BSDF'].inputs['Base Color'])
    low.data.materials[0] = m2
    col = W.bake_pass(low, SIZE, 'DIFFUSE', {'COLOR'})
else:
    col = np.full((SIZE, SIZE, 3), 0.42, np.float32)
# The found stone's grain is for near walls: at her size, most of it goes, her folds carry her.
mean = col.reshape(-1, 3).mean(axis=0)
col = mean + (col - mean) * 0.35
base = col * (0.28 + 0.72 * ao ** 1.3)
W.save_jpg('wall_saint_base', W.srgb(np.clip(base, 0, 1)))

# Keep the mesh, loop by loop.
me = low.data
vv = np.zeros(len(me.vertices) * 3, np.float32)
me.vertices.foreach_get('co', vv)
ff = np.zeros(len(me.polygons) * 3, np.int32)
me.polygons.foreach_get('vertices', ff)
uv = np.zeros(len(me.loops) * 2, np.float32)
me.uv_layers['UVMap'].data.foreach_get('uv', uv)
np.savez_compressed(os.path.join(HERE, '_saint_low.npz'), v=vv.reshape(-1, 3), f=ff.reshape(-1, 3), uv=uv.reshape(-1, 2))
print('SAINT', len(me.polygons), 'tris saved')
_ = math
