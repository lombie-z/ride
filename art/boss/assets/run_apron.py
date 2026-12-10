"""run_apron: the throat's road on over the shelf to L3 (group Armoury, so it goes with the run). Origin at the throat's line at the wall (blockout: base(p['wall'])), +X along it, z 0 L3's top, as long as the line has left.

Only what the deck doesn't cover: it starts at the tunnel's last piece (x 2) and narrows along the deck's outer edge till it's the kerb's strip at the line's end, so nothing lies on the deck. The right-hand kerb runs on straight from the tunnel's walk to where L3's barrier starts again, hazard, with a deflector round the foot of bay 46's pier, which stands 3.4 m off the rider's line. Painted as the tunnel is (_alarm.py), baked, red off the tunnel at its near end going to the ring's cold blue.

    blender --background --factory-startup --python art/boss/assets/run_apron.py
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')))
import _alarm as S  # noqa: E402
import numpy as np  # noqa: E402
import road as R  # noqa: E402

NAME = 'run_apron'
A = S.A
kit = A.begin()
P = S.paints(kit)
bpy = S.bpy
r = R.get_run()
X0 = float(np.interp(r['p']['wall'], r['plan'], r['axis_u'])) - r['ring']['u']     # where the origin stands, ring-local
Y0 = float(np.interp(r['p']['wall'], r['plan'], r['axis_v'])) - r['ring']['v']
LEN = r['length'] - r['s_wall']
EDGE_R = R.LEVELS[3]['R'] + R.ROAD_W - 0.15
START = 2.0          # the tunnel's last piece ends here
ROAD = 5.9
KERB = 7.9
PIER_X = 231.7 * math.cos(math.radians(258.75)) - X0   # bay 46's pier


def inner(x):
    """The deck's outer edge, across the road from the line, at x along it. (y here's + to the left of the line.)"""
    xr = x + X0
    return min(ROAD, -math.sqrt(EDGE_R ** 2 - xr ** 2) - Y0)


g = S.Geo(NAME, ['plate_a', 'plate_b', 'plate_c', 'hazard', 'black', 'line', 'dark'])
xs = [START + (LEN - START) * i / 12 for i in range(13)]
for i, (a, b) in enumerate(zip(xs, xs[1:])):
    ya, yb = inner(a), inner(b)
    g.face([(a, -ROAD, 0), (b, -ROAD, 0), (b, yb, 0), (a, ya, 0)], ('plate_a', 'plate_c', 'plate_b')[i % 3], n=(0, 0, 1))
# Chevrons on the road, the way the ramps have them, and a hazard band where it leaves the tunnel.
for x in (11.0, 19.0):
    w = min(inner(x) - 0.6, 3.2)
    for sgn, lim in ((1, w), (-1, 3.2)):
        g.face([(x - 2.4, sgn * lim, 0.012), (x + 0.8, 0, 0.012), (x + 2.0, 0, 0.012), (x - 1.2, sgn * lim, 0.012)], 'line', n=(0, 0, 1))
ys = np.linspace(-ROAD, inner(START), 8)
for i, (a, b) in enumerate(zip(ys, ys[1:])):
    g.face([(START, a, 0.01), (START + 1.4, a + 0.9, 0.01), (START + 1.4, b + 0.9, 0.01), (START, b, 0.01)], 'hazard' if i % 2 else 'black', n=(0, 0, 1))
# The right-hand kerb: stripes, slanted, big enough for the pixel. Its face to the road; a break under the pier, whose foot's the deflector's.
step = 2.4
x = START
i = 0
while x < LEN - 0.01:
    x1 = min(x + step, LEN)
    if not (PIER_X - 8.0 < x and x1 < PIER_X + 8.0):
        off = 1.0 if x + 1.0 < LEN and x1 + 1.0 < LEN else 0.0
        g.face([(x, -ROAD, 0.3), (x1, -ROAD, 0.3), (x1 + off, -KERB, 0.3), (x + off, -KERB, 0.3)], 'hazard' if i % 2 else 'black', n=(0, 0, 1))
        g.face([(x, -ROAD, 0.0), (x1, -ROAD, 0.0), (x1, -ROAD, 0.3), (x, -ROAD, 0.3)], 'black', n=(0, 1, 0))
    x = x1
    i += 1
# The deflector: to the pier's foot and away, its top hazard.
tip, foot0, foot1 = (PIER_X, -2.9), (PIER_X - 8.0, -ROAD), (PIER_X + 8.0, -ROAD)
g.face([(foot0[0], foot0[1], 0.3), (tip[0], tip[1], 0.3), (tip[0] + 1.6, tip[1], 0.3), (foot1[0], foot1[1], 0.3), (foot1[0], -KERB, 0.3), (foot0[0], -KERB, 0.3)], 'hazard', n=(0, 0, 1))
g.face([(foot0[0], foot0[1], 0.0), (tip[0], tip[1], 0.0), (tip[0], tip[1], 0.3), (foot0[0], foot0[1], 0.3)], 'black', n=(0.3, 1, 0))
g.face([(tip[0], tip[1], 0.0), (tip[0] + 1.6, tip[1], 0.0), (tip[0] + 1.6, tip[1], 0.3), (tip[0], tip[1], 0.3)], 'black', n=(0, 1, 0))
g.face([(tip[0] + 1.6, tip[1], 0.0), (foot1[0], foot1[1], 0.0), (foot1[0], foot1[1], 0.3), (tip[0] + 1.6, tip[1], 0.3)], 'black', n=(-0.3, 1, 0))
me = g.done()
o = S.obj(me)
S.world((0.03, 0.045, 0.08))
S.lamp((1.0, 0.0, 6.0), (1.0, 0.05, 0.03), 380.0, 0.5)
S.lamp((3.0, -4.0, 4.0), (1.0, 0.05, 0.03), 120.0, 0.5)
for x, y in ((26.0, 8.0), (50.0, 2.0), (72.0, -2.0)):
    S.lamp((x, y, 26.0), (0.5, 0.68, 1.0), 2400.0, 3.0, shadow=False)
S.bake(kit, 'run_apron', [o], size=512, exposure=1.3, samples=64)
S.clear_lamps()
S.final(me, S.lit('City5BossRunApronWet', 'run_apron', rough=0.32, metal=0.45))
AMB = (0.016, 0.026, 0.055)
A.finish(kit, NAME, budget=500, eye=(-2.0, 0.0, 1.45), look_at=(40.0, -2.0, 0.0), fov=70.0, ambient=AMB)
