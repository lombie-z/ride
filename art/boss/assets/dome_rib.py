"""dome_rib: one rib, wall to oculus, along +X, ogive in section (its nose pointing into the room), heavy at the springing and thin by the rose, as concept-boss-arena. Comes down the
wall's head on a corbel with its lamp. Origin on the ring's axis at z 0 (L1's deck); turned into place every 15 degrees."""
import os
import sys

import bmesh
import numpy as np
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _bossmats as B  # noqa: E402
import _common as A  # noqa: E402
import _dome as D  # noqa: E402
import road as R  # noqa: E402

NAME = 'dome_rib'
kit = A.begin()
m = B.mats(kit)


def tex_rib():
    """The rib's painted light: u round its section (0.5 is the nose), v wall to oculus. Lit by its lamp at the foot and by the rose at the top, dim on the way."""
    h, w = 512, 128
    yy, xx = np.mgrid[0:h, 0:w]
    v = 1 - (yy + 0.5) / h
    u = (xx + 0.5) / w
    nose = np.exp(-(((u - 0.5) / 0.13) ** 2))
    flank = 0.42 + 0.3 * np.exp(-(((u - 0.5) / 0.3) ** 2))
    light = 0.11 + 0.20 * np.exp(-v / 0.24) + 0.45 * np.exp(-v / 0.045) + 0.34 * np.clip((v - 0.5) / 0.5, 0, 1) ** 1.5   # (by the rose nearer the glass's value: 24 dark lines 2 px apart would crawl)
    tone = (flank + nose * 0.75) * light
    # Stains down it, and bands where the tiers tie in.
    stain = 0.72 + 0.5 * D.fbm(512, 8, 31, 3)[np.ix_(yy[:, 0], (xx[0] * 4) % 512)]
    bands = np.ones_like(v)
    for r in (165.0, 112.0, 66.0, 200.0):
        vb = D.v_of_r(r)
        bands *= 1 - 0.5 * (np.abs(v - vb) < 0.006)
    col = np.array([0.55, 0.66, 0.90]) * (tone * stain * bands)[..., None]
    return np.clip(col, 0, 1)


kit.register_texture('dome_rib', tex_rib)
iron = B.material('City5BossDomeRibPanel', base=(0.05, 0.055, 0.07), orm=(1.0, 0.45, 0.2), emission='dome_rib', strength=1.0, vcol=False, spec=0.35)
lamp = m['strip_cold']


def build(lod=1.0):
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new('UVMap')
    rows = D.rows(max_len=16.0 / lod, max_turn=10.0 / lod)
    # Down the wall's head on a corbel (the wall's bays keep z 112 to 120 clear of their openings).
    foot = [(R.WALL_R, 112.4, -1.0, 0.0, 0.0), (R.WALL_R, 116.2, -1.0, 0.0, 0.0)]
    st = foot + rows
    side = Vector((0, 1, 0))
    frames = [(Vector((r, 0, z)), side, Vector((nr, 0, nz))) for r, z, nr, nz, _v in st]

    def size(i):
        r = st[i][0]
        k = max(0.0, (r - 30.0) / (R.WALL_R - 30.0))
        w = 2.6 + 6.4 * k ** 0.8
        d = 1.15 + 6.0 * k ** 1.6
        if i == 0:
            return w * 0.5, 0.5
        if i == 1:
            return w * 0.86, d * 0.62
        return w, d

    def prof(i):
        w, d = size(i)
        return [(-w / 2, -0.8), (-w / 2, d * 0.34), (-w * 0.24, d * 0.76), (0.0, d), (w * 0.24, d * 0.76), (w / 2, d * 0.34), (w / 2, -0.8)]

    us = (0.0, 0.2, 0.38, 0.5, 0.62, 0.8, 1.0)
    D.strip(bm, frames, prof, 0, uv=lambda i, k: (us[k], st[i][4]), uvl=uvl)
    # The lamp on the corbel's nose, two bars, as the images' clusters.
    d0, d1 = size(0)[1], size(1)[1]
    for z in (113.6, 115.6):
        nose = d0 + (d1 - d0) * (z - 112.4) / (116.2 - 112.4)
        kit.add_box(bm, (R.WALL_R - nose - 0.3 + 1.6, 0.0, z), (3.2, 3.6, 1.25), 1)
    for f in bm.faces:
        if f.material_index == 1:
            for lp in f.loops:
                lp[uvl].uv = (0, 0)
    me = kit.mesh_from(NAME, bm, [iron, lamp], recalc=False)
    return me


me = build(1.0)
A.obj(me)
A.finish(kit, NAME, budget=900, eye=(120.0, -150.0, 80.0), look_at=(130.0, 0.0, 165.0), fov=70.0, ambient=(0.016, 0.026, 0.055))
for o in list(A._meshes()):
    A.bpy.data.objects.remove(o)
lite = build(0.45)
A.obj(lite)
print(f'ASSET {NAME}.lite: {kit.tris(lite)} tris (full {kit.tris(me)})')
A.export(NAME + '.lite')
