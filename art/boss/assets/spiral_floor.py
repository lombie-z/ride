"""spiral_floor: the shaft's foot (art/boss/ASSETS.md). Origin on the helix's axis, at the floor's top, 6 under the last lap's deck there, placed unturned. Grated rings round a cold well, with the shaft's mist standing in it: a soft cold column that closes the void off at the bottom, as the image's pale deeps do."""
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _alarm as S  # noqa: E402

NAME = 'spiral_floor'
A = S.A
kit = A.begin()
S.paints(kit)
m = S.B.mats(kit)
EDGE = 57.0
WELL = 20.0
g = S.Geo(NAME, ['iron', 'plate_b', 'dark', 'concrete'])
N = 24
for i in range(N):
    a0, a1 = 2 * math.pi * i / N, 2 * math.pi * (i + 1) / N

    def ring(r0, r1, z0, z1, paint, lod=0):
        p = [(r0 * math.cos(a0), r0 * math.sin(a0), z0), (r1 * math.cos(a0), r1 * math.sin(a0), z1), (r1 * math.cos(a1), r1 * math.sin(a1), z1), (r0 * math.cos(a1), r0 * math.sin(a1), z0)]
        return g.face(p, paint, n=(0, 0, 1), lod=lod)
    ring(WELL + 3, 38, -0.6, 0, 'plate_b')
    ring(38, EDGE, 0, 0, 'concrete')
    ring(WELL, WELL + 3, -3.0, -0.6, 'iron')
    # The walls of the foot, so nothing shows under the last lap.
    am = (a0 + a1) / 2
    g.face([(EDGE * math.cos(a0), EDGE * math.sin(a0), 0), (EDGE * math.cos(a1), EDGE * math.sin(a1), 0), (EDGE * math.cos(a1), EDGE * math.sin(a1), 6.0), (EDGE * math.cos(a0), EDGE * math.sin(a0), 6.0)], 'dark', n=(-math.cos(am), -math.sin(am), 0))
# Girders across it, low.
for k in range(6):
    a = 2 * math.pi * k / 6
    c, s = math.cos(a), math.sin(a)
    g.box((29 * c, 29 * s, 0.5), (34.0, 0.8, 1.2), 'iron', rot=S.Matrix.Rotation(a, 3, 'Z'), skip=('-z',))
me = g.done()
o = S.obj(me)
for k in range(12):
    a = 2 * math.pi * (k + 0.5) / 12
    S.lamp((46 * math.cos(a), 46 * math.sin(a), 6), (1.0, 0.05, 0.035), 900.0, size=1.0)
S.lamp((0, 0, -2), (0.6, 0.78, 1.0), 16000.0, size=6.0)
S.world((0.03, 0.04, 0.06))
S.bake(kit, 'alarm_spiral_floor', [o], size=256, exposure=1.3, samples=32)
S.clear_lamps()
S.final(me, S.lit('City5BossSpiralFloor', 'alarm_spiral_floor', rough=0.45, metal=0.3))


def tex_well():
    """The well's glow and the mist's rise: rows top down; pale cold, fading out at the top and bottom edges."""
    n = 128
    v = np.linspace(0, 1, n)[:, None]
    u = np.linspace(0, 1, n)[None, :]
    cloud = kit.vnoise(n, 5, 81, 3)
    a = np.clip(np.clip(1.25 - 0.95 * (1 - v) ** 0.6, 0, 1) * np.clip((1 - v) * 14, 0, 1) * (0.4 + 0.8 * cloud) * 0.3, 0, 1)
    rgb = np.ones((n, n, 3)) * np.array([0.42, 0.5, 0.62]) * (0.7 + 0.5 * cloud[..., None])
    _ = u
    return np.clip(np.dstack([rgb, a * 0.8]), 0, 1)


kit.register_texture('alarm_shaft_mist', tex_well, jpeg=False)
mist = S.B.material('City5BossShaftMist', base='alarm_shaft_mist', orm=(1.0, 1.0, 0.0), emission='alarm_shaft_mist', strength=0.42, vcol=False, alpha_tex=True, spec=0.0)
bm = S.bmesh.new()
uvl = bm.loops.layers.uv.new('UVMap')
SIDES = 12
for rad, top, u0 in ((WELL + 7.0, 96.0, 0.0), (14.0, 72.0, 0.37)):
    for i in range(SIDES):
        a0, a1 = 2 * math.pi * i / SIDES, 2 * math.pi * (i + 1) / SIDES
        f = bm.faces.new([bm.verts.new(p) for p in ((rad * math.cos(a0), rad * math.sin(a0), -2), (rad * math.cos(a1), rad * math.sin(a1), -2), (rad * math.cos(a1), rad * math.sin(a1), top), (rad * math.cos(a0), rad * math.sin(a0), top))])
        for lp, uv in zip(f.loops, ((u0 + i / SIDES, 1), (u0 + (i + 1) / SIDES, 1), (u0 + (i + 1) / SIDES, 0), (u0 + i / SIDES, 0))):
            lp[uvl].uv = (uv[0] * 2, 1 - uv[1])
mm = S.bpy.data.meshes.new(NAME + '_mist')
bm.to_mesh(mm)
bm.free()
mm.materials.append(mist)
S.obj(mm, NAME + '_mist')
A.finish(kit, NAME, budget=400, eye=(0, -44, 18), look_at=(0, 0, 0), fov=70.0, ambient=(0.016, 0.026, 0.055))
