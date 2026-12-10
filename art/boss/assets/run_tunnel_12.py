"""run_tunnel_12: the service tunnel (art/boss/ASSETS.md), 12 long, 16 wide, 11 high. Origin on the floor at its near end, on the centre, +X along it. It tiles along X. Riveted, pipes down both walls and over, a portal rib each 12 m, red from the beacons (light_beacon_red placed at y +7.2, z 5, every third piece, as the blockout has)."""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _alarm as S  # noqa: E402

NAME = 'run_tunnel_12'
A = S.A
kit = A.begin()
P = S.paints(kit)
bpy = S.bpy
L, HW, HH = 12.0, 8.0, 11.0
g = S.Geo(NAME, ['plate_a', 'plate_b', 'plate_c', 'wall', 'iron', 'pipe', 'dark', 'black', 'line', 'concrete'])
# The road, three runs of plate, staggered; the walk either side.
for y0, y1, cuts, shades in ((-5.9, -2.0, (0, 6, 12), ('plate_a', 'plate_c')), (-2.0, 2.0, (0, 3, 9, 12), ('plate_b', 'plate_c', 'plate_b')), (2.0, 5.9, (0, 6, 12), ('plate_c', 'plate_a'))):
    for (a, b), sh in zip(zip(cuts, cuts[1:]), shades):
        g.face([(a + 0.03, y0 + 0.03, 0), (b - 0.03, y0 + 0.03, 0), (b - 0.03, y1 - 0.03, 0), (a + 0.03, y1 - 0.03, 0)], sh, n=(0, 0, 1))
g.face([(0, -5.9, -0.02), (L, -5.9, -0.02), (L, 5.9, -0.02), (0, 5.9, -0.02)], 'dark', n=(0, 0, 1))
for k in range(2):
    m0, m1 = 1.5 + k * 6, 4.5 + k * 6
    g.face([(m0, -0.16, 0.012), (m1, -0.16, 0.012), (m1, 0.16, 0.012), (m0, 0.16, 0.012)], 'line', n=(0, 0, 1))
for sgn in (-1, 1):
    # The walk, raised.
    g.face([(0, sgn * 5.9, 0.3), (L, sgn * 5.9, 0.3), (L, sgn * HW, 0.3), (0, sgn * HW, 0.3)], 'concrete', n=(0, 0, 1))
    g.face([(0, sgn * 5.9, 0), (L, sgn * 5.9, 0), (L, sgn * 5.9, 0.3), (0, sgn * 5.9, 0.3)], 'black', n=(0, -sgn, 0))
    # The wall.
    g.face([(0, sgn * HW, 0.3), (L, sgn * HW, 0.3), (L, sgn * HW, HH), (0, sgn * HW, HH)], 'wall', n=(0, -sgn, 0))
    # A belt along it.
    g.box((L / 2, sgn * (HW - 0.12), 7.2), (L, 0.24, 0.5), 'iron', skip=('+y' if sgn > 0 else '-y',))
# The roof.
g.face([(0, -HW, HH), (L, -HW, HH), (L, HW, HH), (0, HW, HH)], 'dark', n=(0, 0, -1))
# The portal: posts, beam, knees. What passes at speed.
for sgn in (-1, 1):
    g.box((0.6, sgn * (HW - 0.45), HH / 2 + 0.15), (1.2, 0.9, HH - 0.3), 'iron', skip=('-z', '+z', '+y' if sgn > 0 else '-y'))
    g.beam((0.6, sgn * (HW - 0.8), 7.9), (0.6, sgn * (HW - 3.0), HH - 0.7), 0.8, 0.8, 'iron', 1)
g.box((0.6, 0, HH - 0.5), (1.2, 2 * HW, 1.0), 'iron', skip=('+z',))
# Pipes: the fat bundle on the right wall, as the image's; two and a tray on the left; one overhead.
for z, r, sides, lod in ((1.55, 0.52, 6, 0), (2.6, 0.48, 6, 0), (3.55, 0.42, 6, 0), (4.3, 0.28, 4, 1)):
    g.tube([(0, -HW + r + 0.25, z), (L, -HW + r + 0.25, z)], r, sides, 'pipe', lod)
for z, r, lod in ((2.4, 0.36, 0), (3.2, 0.26, 1)):
    g.tube([(0, HW - r - 0.25, z), (L, HW - r - 0.25, z)], r, 5, 'pipe', lod)
g.box((L / 2, HW - 0.55, 8.6), (L, 0.8, 0.14), 'iron', 1, skip=('+y',))
g.tube([(0, 3.5, HH - 1.3), (L, 3.5, HH - 1.3)], 0.42, 5, 'pipe')
g.tube([(0, 4.5, HH - 1.1), (L, 4.5, HH - 1.1)], 0.22, 4, 'pipe', 1)
# Clamps over the bundle.
g.box((6.0, -HW + 0.55, 3.0), (0.3, 0.9, 4.4), 'iron', 1, skip=('-y',))
# Cables, sagging, high on the right.
for z, sag, rc, lod in ((8.2, 0.4, 0.08, 0), (8.8, 0.55, 0.06, 1)):
    path = [(x, -HW + 0.2, z - sag * 4 * (x / L) * (1 - x / L)) for x in (0, 4, 8, L)]
    g.tube(path, rc, 3, 'dark', lod)
me = g.done()
o = S.obj(me)
ctx = []
for k in range(-3, 5):
    if k != 0:
        ctx.append(S.obj(me, 'ctx', loc=(k * L, 0, 0)))
for k in range(-3, 5):
    x = (k + 0.5) * L
    S.lamp((x, 6.2, 5.2), (1.0, 0.05, 0.03), 420.0, 0.5)
    S.lamp((x, -5.8, 5.6), (1.0, 0.05, 0.03), 260.0, 0.5)
    S.lamp((x, 0, 8.5), (0.7, 0.62, 0.6), 240.0, 2.0, shadow=False)
S.world((0.03, 0.035, 0.05))
S.bake(kit, 'alarm_run_tunnel', [o], size=512, exposure=1.3, samples=48)
for c in ctx:
    bpy.data.objects.remove(c)
S.clear_lamps()
S.final(me, S.lit('City5BossRunTunnelWet', 'alarm_run_tunnel', rough=0.32, metal=0.45))
AMB = (0.016, 0.026, 0.055)
A.finish(kit, NAME, budget=800, eye=(-7.0, 2.0, 1.45), look_at=(12.0, 0.0, 3.2), fov=82.0, ambient=AMB)
if kit.tris(me) > 500:
    S.lite_export(NAME)
