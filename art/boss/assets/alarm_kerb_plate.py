"""alarm_kerb_plate: the steel plate that drops over the bridge's kerb (art/boss/ASSETS.md). Built in place, in the core's frame: put it at the origin, unturned. 10 wide, 9 long, 1.4 at its lip.
It stands on its hinge at the kerb, its hazard face to the rider, until the alarm; clip `alarm_kerb_plate`, 0.4 s, it falls toward them and bangs down as the ramp. Nodes: kerb_plate_hinge (static empty at the lip, along the road), kerb_plate (keyed, rotates about local Y), sparks_kerb (empty at its foot). Exported at the clip's end: flat.
"""
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')))
import _alarm as S  # noqa: E402
import road as Rd  # noqa: E402

NAME = 'alarm_kerb_plate'
A = S.A
kit = A.begin()
P = S.paints(kit)
bpy = S.bpy
r = Rd.get_run()
q = Rd.RUN
lip = r['p']['lip']
L, HW, RISE = q['plate_len'], 5.0, q['plate_h']
pl = r['plan']
u0, v0 = np.interp(lip - L, pl, r['axis_u']), np.interp(lip - L, pl, r['axis_v'])
u1, v1 = np.interp(lip, pl, r['axis_u']), np.interp(lip, pl, r['axis_v'])
HEAD = math.atan2(v1 - v0, u1 - u0)
HINGE = Rd.run_world(u1, v1, RISE)
SL = math.atan2(RISE, L)
PLEN = math.hypot(L, RISE)

g = S.Geo('kerb_plate', ['plate_c', 'plate_a', 'iron', 'hazard', 'black'])


def top(x, y, lift=0.0):
    """On the plate's top: x back from the lip along its length (0..PLEN), y across."""
    return (-x * math.cos(SL) - lift * math.sin(SL) * -1 * 0, y, -x * math.sin(SL) + lift * math.cos(SL))


# The top: black, big yellow chevrons pointing the way, as the images paint what's about to hit you.
g.face([top(0, -HW), top(0, HW), top(PLEN, HW), top(PLEN, -HW)], 'black', n=(0, 0, 1))
for k in range(3):
    x = 1.0 + k * 2.9
    w = 1.25
    for sy in (-1, 1):
        g.face([top(x, 0, 0.012), top(x + w, 0, 0.012), top(x + w + 3.4, sy * (HW - 0.12), 0.012), top(x + 3.4, sy * (HW - 0.12), 0.012)], 'hazard', n=(0, 0, 1))
# The heavy edges and the lip's nose.
for sy in (-1, 1):
    g.beam(top(0, sy * (HW - 0.1), -0.22), top(PLEN, sy * (HW - 0.1), -0.22), 0.34, 0.5, 'iron')
g.beam(top(0, -HW - 0.1, -0.2), top(0, HW + 0.1, -0.2), 0.6, 0.5, 'iron')
g.beam(top(PLEN, -HW, -0.14), top(PLEN, HW, -0.14), 0.28, 0.3, 'iron')
# Stiffeners under, seen as it stands up and from the road below.
for y in (-2.5, 0.0, 2.5):
    g.beam(top(0.5, y, -0.45), top(PLEN - 0.5, y, -0.2), 0.3, 0.55, 'iron', 1)
for x in (2.8, 5.8):
    g.beam(top(x, -HW, -0.35), top(x, HW, -0.35), 0.26, 0.42, 'iron', 1)
g.face([top(0, -HW, -0.1), top(PLEN, -HW, -0.1), top(PLEN, HW, -0.1), top(0, HW, -0.1)], 'black', n=(0, 0, -1))
# The same chevrons under it: this is the face the rider has while it stands.
for k in range(3):
    x = PLEN - 1.0 - k * 2.9
    w = 1.25
    for sy in (-1, 1):
        g.face([top(x, 0, -0.112), top(x - w, 0, -0.112), top(x - w - 3.4, sy * (HW - 0.12), -0.112), top(x - 3.4, sy * (HW - 0.12), -0.112)], 'hazard', n=(0, 0, -1))
# The hinge's barrel, across the lip.
g.tube([(0.12, -HW + 0.2, -0.1), (0.12, HW - 0.2, -0.1)], 0.3, 6, 'iron')
me = g.done()

hinge = S.empty('kerb_plate_hinge', HINGE)
hinge.rotation_euler = (0, 0, HEAD)
plate = S.obj(me, parent=hinge)
plate.rotation_mode = 'XYZ'
sp = S.empty('sparks_kerb', top(PLEN, 0), parent=plate)

# Bake flat on a bridge deck, in the plaza's dim light and the alarm's first red.
gx, gy, gz = HINGE
c, s = math.cos(HEAD), math.sin(HEAD)
bpy.context.view_layer.update()
# (No deck in this bake: its underside's seen too, while it stands, lit from the plaza as its top will be.)
S.lamp((gx - 5 * c, gy - 5 * s, gz - 9), (0.8, 0.85, 0.95), 2400.0, 2.0, shadow=False)
S.lamp((gx - 12 * c, gy - 12 * s, gz + 7), (0.75, 0.82, 0.95), 2600.0, 2.0)
S.lamp((gx - 3 * c + 8 * s, gy - 3 * s - 8 * c, gz + 3), (1.0, 0.05, 0.03), 800.0, 0.5)
S.lamp((gx - 3 * c - 8 * s, gy - 3 * s + 8 * c, gz + 3), (1.0, 0.05, 0.03), 800.0, 0.5)
S.world((0.05, 0.06, 0.08))
S.bake(kit, 'alarm_kerb_lit', [plate], size=256, exposure=1.3, samples=48)
S.clear_lamps()
S.final(me, S.lit('City5BossKerbPlate', 'alarm_kerb_lit', rough=0.45, metal=0.35))
STOW = math.radians(92.0)


def pose(t):
    if t < 0.28:
        a = STOW * (1 - (t / 0.28) ** 2)
    else:
        v = t - 0.28
        a = math.radians(5.0) * 4 * (v / 0.075) * (1 - v / 0.075) if v < 0.075 else (math.radians(1.2) * 4 * ((v - 0.075) / 0.045) * (1 - (v - 0.075) / 0.045) if v < 0.12 else 0.0)
    return {plate: {'rotation_euler': (0, max(a, 0.0), 0)}}


frames = S.keyed(pose, NAME, 0.4)
scene = bpy.context.scene
AMB = (0.03, 0.04, 0.06)
near = (gx - 34 * c, gy - 34 * s, gz - RISE + 1.45)
look = (gx, gy, gz + 2.5)
scene.frame_set(0)
A.still(NAME + '-stood', eye=near, look_at=look, fov=70.0, ambient=AMB)
scene.frame_set(round(0.2 * 48))
A.still(NAME + '-falling', eye=near, look_at=look, fov=70.0, ambient=AMB)
scene.frame_set(frames)
A.still(NAME, eye=(gx - 22 * c, gy - 22 * s, gz - RISE + 1.45), look_at=(gx, gy, gz), fov=70.0, ambient=AMB)
tris = A._check(kit, NAME, 300)
path = A.export(NAME, animations=True)
print(f'ASSET {NAME}: {tris} tris (budget 300), {os.path.getsize(path)} bytes -> {path}')
