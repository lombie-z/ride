"""spiral_lid: the shaft's top (art/boss/ASSETS.md). Origin on the helix's axis, the lid's underside at z 0, placed unturned at the first lap's top plus 26 (2 over a lap's rise): a dark ring of girders round a cold skylight, and the drum down to the first lap's wall, its foot falling as the wall's top falls, opened at the last 44 degrees for the service road to come in."""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')))
import _alarm as S  # noqa: E402
import road as Rd  # noqa: E402

NAME = 'spiral_lid'
A = S.A
kit = A.begin()
S.paints(kit)
m = S.B.mats(kit)
A0 = S.helix_true(Rd)[3]               # the helix's first angle
RW = S.BACK_R
EDGE = 57.0
OC = 15.0                              # the skylight's radius

g = S.Geo(NAME, ['iron', 'wall', 'dark', 'black'])
N = 24
# The underside, and the top.
for i in range(N):
    a0, a1 = 2 * math.pi * i / N, 2 * math.pi * (i + 1) / N
    for r0, r1 in ((OC, 34.0), (34.0, EDGE)):
        p = [(r0 * math.cos(a0), r0 * math.sin(a0), 0), (r1 * math.cos(a0), r1 * math.sin(a0), 0), (r1 * math.cos(a1), r1 * math.sin(a1), 0), (r0 * math.cos(a1), r0 * math.sin(a1), 0)]
        g.face(p, 'dark', n=(0, 0, -1))
        if r0 > OC:
            g.face([(x, y, 1.0) for x, y, _ in p], 'black', n=(0, 0, 1))
# Radial girders, every 30 degrees.
for k in range(12):
    a = 2 * math.pi * k / 12
    c, s = math.cos(a), math.sin(a)
    g.box(((OC + RW) / 2 * c, (OC + RW) / 2 * s, -0.7), (RW - OC, 0.8, 1.4), 'iron', rot=S.Matrix.Rotation(a, 3, 'Z'), skip=('+z',), lod=1 if k % 2 else 0)
# The drum, from the lid to the first lap's wall top; opened for the road.
LAPZ = -26.0
for i in range(N):
    t0, t1 = i / N, (i + 1) / N
    a0, a1 = A0 + 2 * math.pi * t0, A0 + 2 * math.pi * t1

    def foot(t):
        # The wall's top: 24 less 2 over its own deck, falling a lap's 24 as it turns: 26 under the lid is the deck's height there.
        if t > 0.875:
            return -2.0   # the way in: open from here on, 24 of height for the road
        return -4.0 - 24.0 * t
    p = [(S.WALL_R * math.cos(a0), S.WALL_R * math.sin(a0), foot(t0)), (S.WALL_R * math.cos(a1), S.WALL_R * math.sin(a1), foot(t1)),
         (S.WALL_R * math.cos(a1), S.WALL_R * math.sin(a1), 0), (S.WALL_R * math.cos(a0), S.WALL_R * math.sin(a0), 0)]
    am = (a0 + a1) / 2
    g.face(p, 'wall', n=(-math.cos(am), -math.sin(am), 0))
    g.face([(x * S.BACK_R / S.WALL_R, y * S.BACK_R / S.WALL_R, z) for x, y, z in p], 'wall', n=(math.cos(am), math.sin(am), 0))
# The skylight's roof, from outside: the road in looks down on it.
RT = OC / math.cos(math.pi / 12)
g.face([(RT * math.cos(math.pi * k / 6), RT * math.sin(math.pi * k / 6), 1.02) for k in range(12)], 'black', n=(0, 0, 1))
me = g.done()
o = S.obj(me)
# The skylight's cold light is its own, unbaked: a ring of strip and a pale disc.
gl = S.Geo(NAME + '_light', ['dark'])
LN = 24
bm = gl.bm
verts = [bm.verts.new((OC * math.cos(2 * math.pi * i / LN), OC * math.sin(2 * math.pi * i / LN), 0.05)) for i in range(LN)]
f = bm.faces.new(verts)
f.normal_update()
if f.normal.z > 0:
    f.normal_flip()
lme = gl.done()
lme.materials.clear()
lme.materials.append(m['glass_ice'])
lo = S.obj(lme, NAME + '_light')
for k in range(3):
    S.lamp((0, 0, -6 - k * 22), (0.6, 0.75, 1.0), 9000.0, size=4.0)
for k in range(12):
    a = 2 * math.pi * (k + 0.5) / 12
    S.lamp((46 * math.cos(a), 46 * math.sin(a), -9), (1.0, 0.05, 0.035), 900.0, size=1.0)
S.world((0.03, 0.04, 0.06))
S.bake(kit, 'alarm_spiral_lid', [o], size=256, exposure=1.4, samples=32)
S.clear_lamps()
S.final(me, S.lit('City5BossSpiralLid', 'alarm_spiral_lid', rough=0.7, metal=0.2))
A.finish(kit, NAME, budget=400, eye=(0, -46, -26), look_at=(0, 0, 0), fov=80.0, ambient=(0.016, 0.026, 0.055))
