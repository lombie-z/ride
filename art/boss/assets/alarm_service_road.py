"""alarm_service_road: from under the bridge's kerb down to the spiral (art/boss/ASSETS.md), 8 wide at the stairs' slope, flaring to the spiral's 11.8 where it meets the first deck. Built in place, in the core's frame: put it at the origin, unturned.
Hazard kerbs, a red rail, on trestles standing in the pit's mist, which lies round it in sheets (a Mist material: see-through, unsorted)."""
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')))
import _alarm as S  # noqa: E402
import road as Rd  # noqa: E402

NAME = 'alarm_service_road'
A = S.A
kit = A.begin()
P = S.paints(kit)
bpy = S.bpy
r = Rd.get_run()
q = Rd.RUN
pl = r['plan']
lip = r['p']['lip']
cx, cy, cz, a_first = S.helix_true(Rd)
# The straight runs on to where the line really starts to turn.
h_seq = r['axis_h']
i0 = int(np.searchsorted(pl, r['p']['helix0'] - 8.0))
j = i0 + int(np.nonzero(np.abs(h_seq[i0:] - h_seq[i0]) > 1e-3)[0][0]) - 1
P0, P1 = lip + 4.0, float(pl[j])
HEAD = float(h_seq[i0])
ux, uy = math.cos(HEAD), math.sin(HEAD)
nx, ny = -uy, ux
BASE = Rd.run_world(float(np.interp(P0, pl, r['axis_u'])), float(np.interp(P0, pl, r['axis_v'])), 0.0)


def at(p, off, z):
    """A point p along the road, off to its left, z over the road's own height there; local to the object at BASE."""
    u, v = float(np.interp(p, pl, r['axis_u'])), float(np.interp(p, pl, r['axis_v']))
    x, y, zz = Rd.run_world(u, v, road_h(p))
    return (x + nx * off - BASE[0], y + ny * off - BASE[1], zz + z - BASE[2])


def road_h(p):
    # The stairs' slope, on down to the helix's own height where it starts.
    return q['land_z'] - (p - lip) * q['slope'] if p <= r['p']['helix0'] else float(np.interp(p, pl, r['z']))


def half(p):
    t = np.clip((p - (P1 - 10.0)) / 10.0, 0, 1)
    return 4.0 + 1.9 * t * t * (3 - 2 * t)


N = max(4, int(round((P1 - P0) / 8.0)))
ps = [P0 + (P1 - P0) * i / N for i in range(N + 1)]
g = S.Geo(NAME, ['plate_a', 'plate_b', 'plate_c', 'iron', 'hazard', 'black', 'railpaint', 'line', 'dark'])
for i, (a, b) in enumerate(zip(ps, ps[1:])):
    ha, hb = half(a), half(b)
    shade = ['plate_a', 'plate_b', 'plate_c'][(i * 2) % 3]
    # Its deck, each slab its own island, so a long strip still gets its pixels.
    g.face([at(a + 0.04, -ha, 0), at(b - 0.04, -hb, 0), at(b - 0.04, 0, 0), at(a + 0.04, 0, 0)], shade, n=(0, 0, 1))
    g.face([at(a + 0.04, 0, 0), at(b - 0.04, 0, 0), at(b - 0.04, hb, 0), at(a + 0.04, ha, 0)], ['plate_b', 'plate_c', 'plate_a'][(i * 2) % 3], n=(0, 0, 1))
    g.face([at(a, -ha, -0.05), at(b, -hb, -0.05), at(b, hb, -0.05), at(a, ha, -0.05)], 'dark', 1, n=(0, 0, 1))
    g.face([at(a, -ha, -1.4), at(b, -hb, -1.4), at(b, hb, -1.4), at(a, ha, -1.4)], 'iron', 1, n=(0, 0, -1))
    # The dash, every other slab.
    if i % 2 == 0:
        m, e = a + (b - a) * 0.2, a + (b - a) * 0.85
        g.face([at(m, -0.16, 0.012), at(e, -0.16, 0.012), at(e, 0.16, 0.012), at(m, 0.16, 0.012)], 'line', n=(0, 0, 1))
    # Kerbs, both sides: black, yellow blocks, a rail.
    for sgn in (-1, 1):
        ia, ib = sgn * ha, sgn * hb
        oa, ob = sgn * (ha + 0.5), sgn * (hb + 0.5)
        road_side = (nx * -sgn, ny * -sgn, 0)
        out_side = (nx * sgn, ny * sgn, 0)
        g.face([at(a, ia, 0), at(b, ib, 0), at(b, ib, 0.95), at(a, ia, 0.95)], 'black', n=road_side)
        g.face([at(a, ia, 0.95), at(b, ib, 0.95), at(b, ob, 0.95), at(a, oa, 0.95)], 'black', n=(0, 0, 1))
        g.face([at(a, oa, -1.4), at(b, ob, -1.4), at(b, ob, 0.95), at(a, oa, 0.95)], 'iron', n=out_side)
        for k in range(3):
            m0, m1 = a + (b - a) * (0.05 + k / 3), a + (b - a) * (0.24 + k / 3)
            lean = (b - a) * 0.07
            i0_ = sgn * (half(m0) - 0.012)
            i1_ = sgn * (half(m1) - 0.012)
            g.face([at(m0, i0_, 0.1), at(m1, i1_, 0.1), at(m1 + lean, i1_, 0.87), at(m0 + lean, i0_, 0.87)], 'hazard', n=road_side)
        ra, rb = sgn * (ha + 0.25), sgn * (hb + 0.25)
        g.tube([at(a, ra, 1.72), at(b, rb, 1.72)], 0.085, 3, 'railpaint')
        g.tube([at(a, ra, 1.3), at(b, rb, 1.3)], 0.05, 3, 'railpaint', 1)
        g.beam(at(a, ra, 0.95), at(a, ra, 1.76), 0.11, 0.11, 'iron', 1)
    # Trestles, into the mist.
    if i % 2 == 1:
        for sgn in (-1, 1):
            top = at(a, sgn * 3.6, -1.4)
            base = (top[0] + nx * sgn * 1.4, top[1] + ny * sgn * 1.4, -46.0 - BASE[2] + r['end']['z'])
            g.beam(top, base, 0.7, 0.7, 'iron')
        t0, t1 = at(a, -3.6, -6.0), at(a, 3.6, -6.0)
        g.beam(t0, t1, 0.5, 0.5, 'iron', 1)
me = g.done()
o = S.obj(me, loc=BASE)
for i, p in enumerate(ps):
    if i % 2 == 0:
        for sgn in (-1, 1):
            a = at(p, sgn * (half(p) + 0.3), 2.3)
            S.lamp((a[0] + BASE[0], a[1] + BASE[1], a[2] + BASE[2]), (1.0, 0.05, 0.03), 75.0, 0.3)
    a = at(p, 0, 12.0)
    S.lamp((a[0] + BASE[0], a[1] + BASE[1], a[2] + BASE[2]), (0.55, 0.68, 0.95), 500.0, 3.0, shadow=False)
    a = at(p, 0, -18.0)
    S.lamp((a[0] + BASE[0], a[1] + BASE[1], a[2] + BASE[2]), (0.55, 0.68, 0.95), 900.0, 3.0, shadow=False)
S.world((0.05, 0.065, 0.09))
S.bake(kit, 'alarm_service_road_lit', [o], size=512, exposure=1.3, samples=48)
S.clear_lamps()
S.final(me, S.lit('City5BossServiceRoadWet', 'alarm_service_road_lit', rough=0.28, metal=0.5))


def tex_mist():
    """256 x 256: soft cloud, fading to nothing at every edge."""
    n = 256
    c = kit.vnoise(n, 5, 83, 4)
    uu = np.linspace(-1, 1, n)
    edge = np.clip(1 - np.abs(uu), 0, 1)[None, :] * np.clip(1 - np.abs(uu), 0, 1)[:, None]
    a = np.clip(kit.smoothstep(0.3, 0.72, c) * np.clip(edge * 3.0, 0, 1) * 0.5, 0, 1)
    rgb = np.ones((n, n, 3)) * np.array([0.42, 0.48, 0.58]) * (0.75 + 0.4 * c[..., None])
    return np.dstack([rgb, a])


kit.register_texture('alarm_pit_mist', tex_mist, jpeg=False)
mist = S.B.material('City5BossPitMist', base='alarm_pit_mist', orm=(1.0, 1.0, 0.0), emission='alarm_pit_mist', strength=0.24, vcol=False, alpha_tex=True, spec=0.0)
bm = S.bmesh.new()
uvl = bm.loops.layers.uv.new('UVMap')
floor_z = q['helix_z'] + r['end']['z'] - BASE[2]
mid = (P0 + P1) / 2
cen = at(mid, 0, 0)
sheets = [(0.0, -2.0, 130, 110, 0.0), (20.0, -5.0, 100, 70, 0.3), (-14.0, -9.0, 120, 90, 0.55), (6.0, -13.0, 80, 60, 0.15)]
for ox, dz, sx, sy, shift in sheets:
    c0 = (cen[0] + ux * ox, cen[1] + uy * ox, floor_z + dz)
    rx, ry = (ux * sx / 2, uy * sx / 2), (nx * sy / 2, ny * sy / 2)
    pts = [(c0[0] + a * rx[0] + b * ry[0], c0[1] + a * rx[1] + b * ry[1], c0[2]) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    f = bm.faces.new([bm.verts.new(p) for p in pts])
    for lp, uv in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
        lp[uvl].uv = uv
# Two ribbons beside the road, hanging from under its edges: the fog it's dropping into, as seen from the seat.
for sgn in (-1, 1):
    for frac0, frac1 in ((0.05, 0.6), (0.45, 1.0)):
        a, b = P0 + (P1 - P0) * frac0, P0 + (P1 - P0) * frac1
        pts = [at(a, sgn * 16.0, -19.0), at(b, sgn * 16.0, -19.0), at(b, sgn * 13.0, -3.0), at(a, sgn * 13.0, -3.0)]
        f = bm.faces.new([bm.verts.new(p) for p in pts])
        for lp, uv in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
            lp[uvl].uv = uv
mm = bpy.data.meshes.new(NAME + '_mist')
bm.to_mesh(mm)
bm.free()
mm.materials.append(mist)
S.obj(mm, NAME + '_mist', loc=BASE)
AMB = (0.03, 0.04, 0.06)
w0 = at(P0 - 2.0, 0, 1.45)
w1 = at(P0 + 30.0, 0, -1.0)
e = (w0[0] + BASE[0], w0[1] + BASE[1], w0[2] + BASE[2])
l = (w1[0] + BASE[0], w1[1] + BASE[1], w1[2] + BASE[2])
A.finish(kit, NAME, budget=1000, eye=e, look_at=l, fov=82.0, ambient=AMB)
s0 = at(mid, -55.0, -8.0)
A.still(NAME + '-side', eye=(s0[0] + BASE[0], s0[1] + BASE[1], s0[2] + BASE[2]), look_at=(cen[0] + BASE[0], cen[1] + BASE[1], cen[2] + BASE[2]), fov=60.0, ambient=AMB)
if kit.tris(me) > 500:
    S.lite_export(NAME)
