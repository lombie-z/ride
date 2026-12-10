"""alarm_gate_slam (H): the gate of concept-boss-alarm-run (art/boss/ASSETS.md). Two hydraulic leaves, 12 high, in a frame that stands from deck to the deck above, a 5 m gap off-centre.

Origin on the helix's centreline (not on the weaving line), +X along the road, +Y left, deck top at z 0. As built the gap's y 0.1 to 5.1, centred on the line's +2.6 weave: mirror it in y (scale -1) for a -2.6 gate.
Clip `alarm_gate_slam`, 1 s, for scrubbing by the ride's s: leaves up (foot 8 over the road), falling, raked, long leaf down at 0.78, short at 0.84, then two bounces. At 0.77 (s - 17, where the image stands) they're a fraction and 1.6 m off the road, as it has them; shut by s - 13.
Nodes: gate_frame (static), gate_leaf_long, gate_leaf_short (keyed, carrying their rods), gate_lamps (static), gate_gap_glow (rides the long leaf), gate_floor_glow (rises through the deck as they fall), sparks_* (empties on the leaves' feet).
"""
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _alarm as S  # noqa: E402

NAME = 'alarm_gate_slam'
A = S.A
kit = A.begin()
P = S.paints(kit)
M = S.B.mats(kit)
bpy = S.bpy
TRAVEL = 8.0
H = 12.0
FOOT = 0.06
LONG = (-7.9, 0.1)
SHORT = (5.1, 9.9)
RAM_L, RAM_S = -5.45, 8.9
RAM_X = -1.55
LAMP_C = (-1.62, 2.6, 13.7)
LAMP_L = (-1.75, -4.25, 10.9)
LAMP_S = (-1.75, 7.35, 10.9)
SPAN = (-12.1, 14.1)


def clip_x(poly, lo, hi):
    """A polygon (y, z) clipped to lo <= y <= hi."""
    def cut(pts, keep, at):
        out = []
        for a, b in zip(pts, pts[1:] + pts[:1]):
            ka, kb = keep(a[0]), keep(b[0])
            if ka:
                out.append(a)
            if ka != kb:
                t = (at - a[0]) / (b[0] - a[0])
                out.append((at, a[1] + (b[1] - a[1]) * t))
        return out
    p = cut(poly, lambda y: y >= lo, lo)
    return cut(p, lambda y: y <= hi, hi) if p else p


def leaf(name, y0, y1, ram_y):
    w = y1 - y0
    yc = (y0 + y1) / 2
    g = S.Geo(name, ['leaf', 'iron', 'hazard', 'black', 'chrome', 'dark'])
    g.box((0, 0, H / 2), (1.2, w, H), 'leaf', skip=('-z',))
    # The foot: a heavy slab, proud both ways.
    g.box((0, 0, 0.26), (1.75, w + 0.08, 0.52), 'iron')
    g.box((-0.7, 0, 0.62), (0.3, w, 0.18), 'iron', skip=('+x',))
    # The hazard band: black, and big slanted yellow stripes, five across the long leaf, as the image's.
    z0, z1 = 0.74, 2.62
    fx = -0.615
    g.face([(fx, -w / 2, z0), (fx, w / 2, z0), (fx, w / 2, z1), (fx, -w / 2, z1)], 'black', n=(-1, 0, 0))
    pitch, width = 1.86, 0.98
    lean = z1 - z0
    k = -3
    fx2 = -0.625
    while True:
        y = -w / 2 + k * pitch
        if y - lean > w / 2:
            break
        # Leaning toward the gap, as the image's lean in to its middle.
        poly = clip_x([(y, z0), (y + width, z0), (y + width + lean * 0.86, z1), (y + lean * 0.86, z1)], -w / 2 + 0.05, w / 2 - 0.05)
        if len(poly) >= 3:
            g.face([(fx2, a, b) for a, b in poly], 'hazard', n=(-1, 0, 0))
        k += 1
    g.box((-0.66, 0, z1 + 0.09), (0.12, w, 0.18), 'iron', skip=('+x',))
    # Seams across it, and its edges: heavy plate, as the image's.
    for z, h in ((5.3, 0.22), (8.9, 0.22), (11.72, 0.56)):
        g.box((-0.65, 0, z), (0.14, w, h), 'iron', skip=('+x',))
    for y in (-w / 2 + 0.26, w / 2 - 0.26):
        g.box((-0.69, y, 7.2), (0.2, 0.52, 9.1), 'iron', skip=('+x',))
    # Bolts down the edges and along the seams: close up only.
    for y in (-w / 2 + 0.26, w / 2 - 0.26):
        for j in range(9):
            g.box((-0.82, y, 3.2 + j * 0.98), (0.08, 0.17, 0.17), 'iron', 1, skip=('+x', '-z'))
    for z in (5.3, 8.9):
        for j in range(int(w // 0.95)):
            g.box((-0.74, -w / 2 + 0.7 + j * 0.95, z), (0.07, 0.15, 0.15), 'iron', 1, skip=('+x', '-z'))
    # Its rod and the block that takes it: this much comes down out of the cylinder.
    ry = ram_y - yc
    g.box((-1.03, ry, 5.0), (0.96, 1.12, 1.5), 'iron', skip=('+x',))
    g.box((-1.03, ry, 5.0), (1.1, 0.5, 0.42), 'iron', 1, skip=('+x',))
    g.tube([(RAM_X, ry, 5.5), (RAM_X, ry, 13.8)], 0.2, 8, 'chrome')
    return g.done(), yc


def lantern(g, c, r=0.55, h=1.3):
    """A caged red lantern: a glowing body, a hot band, dark rings and bars, caps."""
    x, y, z = c
    n = 8

    def ring(rr, zz):
        return [(x + rr * math.cos(2 * math.pi * i / n), y + rr * math.sin(2 * math.pi * i / n), z + zz) for i in range(n)]

    def band(a, b, paint, lod=0):
        for i in range(n):
            j = (i + 1) % n
            am = 2 * math.pi * (i + 0.5) / n
            g.face((a[i], a[j], b[j], b[i]), paint, lod, n=(math.cos(am), math.sin(am), 0))
    zs = [-h / 2, -0.2, 0.2, h / 2]
    rows = [ring(r, zz) for zz in zs]
    band(rows[0], rows[1], 'glow')
    band(rows[1], rows[2], 'hot')
    band(rows[2], rows[3], 'glow')
    # Caps.
    g.face(ring(r * 1.1, h / 2 + 0.16), 'cage', n=(0, 0, 1))
    band(ring(r * 0.7, h / 2), ring(r * 1.1, h / 2 + 0.16), 'cage')
    g.face(ring(r * 1.1, -h / 2 - 0.16), 'cage', n=(0, 0, -1))
    band(ring(r * 1.1, -h / 2 - 0.16), ring(r * 0.7, -h / 2), 'cage')
    # Rings and bars, proud, seen at the pixel as a darker cross on the glow.
    for zz in (-0.28, 0.28):
        band(ring(r * 1.05, zz - 0.05), ring(r * 1.05, zz + 0.05), 'cage')
    for i in range(6):
        am = 2 * math.pi * (i + 0.25) / 6
        ca, sa = math.cos(am), math.sin(am)
        px, py = x + r * 1.05 * ca, y + r * 1.05 * sa
        g.face(((px - sa * 0.06, py + ca * 0.06, z - h / 2), (px + sa * 0.06, py - ca * 0.06, z - h / 2), (px + sa * 0.06, py - ca * 0.06, z + h / 2), (px - sa * 0.06, py + ca * 0.06, z + h / 2)), 'cage', 1, n=(ca, sa, 0))


P['glow'] = M['alarm_red']
P['hot'] = M['alarm_red_hot']
P['cage'] = S.B.material('City5BossLampCage', base=(0.03, 0.012, 0.012), orm=(1.0, 0.5, 0.5), emission=(1.0, 0.06, 0.04), strength=0.12, vcol=False)
gl = S.Geo('gate_lamps', ['glow', 'hot', 'cage'])
lantern(gl, LAMP_C, r=0.62, h=1.5)
lantern(gl, LAMP_L)
lantern(gl, LAMP_S)
lamps_me = gl.done()

# --- The frame ------------------------------------------------------------------------------------------------------------------------------------------------------
f = S.Geo('gate_frame', ['iron', 'concrete', 'chrome', 'pipe', 'black', 'hazard', 'wall'])
# Guides at the leaves' outer ends.
f.box((0, 10.3, 7.5), (1.8, 0.8, 15.0), 'iron', skip=('-z',))
f.box((0, -8.3, 7.5), (1.8, 0.8, 15.0), 'iron', skip=('-z',))
f.box((-0.98, 10.3, 7.5), (0.16, 0.36, 14.8), 'iron', 1, skip=('+x', '-z'))
# Piers: the big column beyond each leaf. The one on the void side carries the frame and its stencil, as the image's S-3 column; the other's lost in the wall until it's mirrored.
for y0, y1 in ((10.7, 14.1), (-12.1, -8.7)):
    yc, w = (y0 + y1) / 2, y1 - y0
    f.box((0, yc, 9.25), (2.8, w, 24.5), 'concrete')
    f.box((-1.46, yc, 12.1), (0.12, w * 0.8, 0.3), 'iron', 1, skip=('+x',))
    f.box((-1.46, yc, 3.2), (0.12, w * 0.8, 0.3), 'iron', 1, skip=('+x',))
    # Its bracket back to the deck, on whichever side is over the void.
    s = 1 if y0 > 0 else -1
    f.beam((0, y0 + s * 0.6 if s > 0 else y1 - 0.6, -3.0), (0, s * 5.7, -1.5), 1.0, 0.8, 'iron')
# The header over the leaves, the crosshead above that takes the cylinders' tops.
yc, w = (SPAN[0] + SPAN[1]) / 2, SPAN[1] - SPAN[0]
f.box((0, yc, 13.6), (2.2, w, 2.8), 'wall')
f.box((-1.16, yc, 12.3), (0.14, w, 0.22), 'iron', skip=('+x',))
f.box((-1.16, yc, 14.9), (0.14, w, 0.22), 'iron', skip=('+x',))
f.box((0, yc, 20.9), (1.8, w, 1.4), 'iron', skip=('+z',))
# Cylinders, with their glands and clamps.
for y in (RAM_L, RAM_S):
    f.tube([(RAM_X, y, 13.7), (RAM_X, y, 20.2)], 0.52, 8, 'iron')
    f.box((RAM_X, y, 14.1), (1.3, 1.4, 1.0), 'iron', skip=('+x',))
    f.box((RAM_X, y, 19.8), (1.3, 1.4, 0.8), 'iron', 1, skip=('+x',))
    f.box((RAM_X, y, 17.0), (1.18, 1.18, 0.3), 'iron', 1)
# The lantern's housing: a bolted square round it, set out from the header.
lx, ly, lz = LAMP_C
for (dy, dz, sy, sz) in ((0, 1.25, 2.9, 0.6), (0, -1.25, 2.9, 0.6), (-1.2, 0, 0.5, 2.0), (1.2, 0, 0.5, 2.0)):
    f.box((-1.45, ly + dy, lz + dz), (0.9, sy, sz), 'iron', skip=('+x',))
f.face([(-1.13, ly - 1.2, lz - 1.1), (-1.13, ly + 1.2, lz - 1.1), (-1.13, ly + 1.2, lz + 1.1), (-1.13, ly - 1.2, lz + 1.1)], 'black', n=(-1, 0, 0))
for dy in (-1.3, 1.3):
    for dz in (-1.25, 1.25):
        f.box((-1.95, ly + dy, lz + dz), (0.12, 0.26, 0.26), 'iron', 1, skip=('+x',))
# The side lanterns' hangers.
for c in (LAMP_L, LAMP_S):
    f.beam((c[0], c[1], c[2] + 0.8), (-1.1, c[1], 12.4), 0.2, 0.2, 'iron')
# Conduits along the header, and up to the wall as the image's top right.
for z, x, r, lod in ((15.5, -0.5, 0.34, 0), (16.2, -0.3, 0.24, 1)):
    f.tube([(x, SPAN[0], z), (x, SPAN[1], z)], r, 6, 'pipe', lod)
f.tube([(-1.0, -6.0, 15.2), (-1.0, -6.7, 20.2)], 0.24, 6, 'pipe', 1)
f.tube([(-1.0, 6.8, 15.2), (-1.0, 8.2, 20.2)], 0.2, 6, 'pipe', 1)
# The sill they land on, across the deck: black, with yellow at its edges.
sill = [-1.05, 1.05]
for k in range(6):
    y0, y1 = -5.9 + k * 11.8 / 6, -5.9 + (k + 1) * 11.8 / 6
    paint = 'hazard' if k % 2 == 0 else 'black'
    f.face([(sill[0], y0, S.road_z(sill[0]) + 0.1), (sill[1], y0, S.road_z(sill[1]) + 0.1), (sill[1], y1, S.road_z(sill[1]) + 0.1), (sill[0], y1, S.road_z(sill[0]) + 0.1)], paint, n=(0, 0, 1))
frame_me = f.done()

long_me, long_yc = leaf('gate_leaf_long', *LONG, RAM_L)
short_me, short_yc = leaf('gate_leaf_short', *SHORT, RAM_S)
frame_o = S.obj(frame_me)
long_o = S.obj(long_me, loc=(0, long_yc, FOOT))
short_o = S.obj(short_me, loc=(0, short_yc, FOOT))
long_o.rotation_mode = short_o.rotation_mode = 'XYZ'

# --- The bake: slammed, on a deck with the wall beside it, its lanterns, the sparks' glow at the feet, the cold through the gap, and the bike's headlight. -------------
ctx_me = S.Geo('ctx', ['plate_a'])
ctx_me.face([(-40, -7, S.road_z(-40)), (40, -7, S.road_z(40)), (40, 7, S.road_z(40)), (-40, 7, S.road_z(-40))], 'plate_a', n=(0, 0, 1))
ctx_o = S.obj(ctx_me.done(), 'ctx')
S.lamp((LAMP_C[0] - 0.9, LAMP_C[1], LAMP_C[2]), (1.0, 0.04, 0.025), 900.0, 0.5)
S.lamp((LAMP_L[0] - 0.5, LAMP_L[1], LAMP_L[2]), (1.0, 0.04, 0.025), 420.0, 0.4)
S.lamp((LAMP_S[0] - 0.5, LAMP_S[1], LAMP_S[2]), (1.0, 0.04, 0.025), 420.0, 0.4)
S.lamp((-2.2, -5.7, 0.7), (1.0, 0.42, 0.1), 46.0, 0.2)
S.lamp((-2.2, 9.5, 0.7), (1.0, 0.42, 0.1), 46.0, 0.2)
S.lamp((3.0, 2.6, 6.0), (0.6, 0.78, 1.0), 900.0, 1.0)
S.lamp((-16.0, -1.0, 2.2), (1.0, 0.86, 0.72), 5200.0, 0.5, shadow=True)
S.lamp((-10.0, 15.0, 14.0), (0.5, 0.65, 0.95), 700.0, 3.0, shadow=False)
S.lamp((-10.0, -15.0, 14.0), (0.5, 0.65, 0.95), 700.0, 3.0, shadow=False)
S.lamp((-5.0, -10.4, 7.0), (1.0, 0.05, 0.03), 500.0, 0.5)
S.lamp((-5.0, 12.4, 7.0), (1.0, 0.05, 0.03), 500.0, 0.5)
S.world((0.04, 0.05, 0.07))
S.bake(kit, 'alarm_gate_lit', [frame_o, long_o, short_o], size=1024, exposure=1.25, samples=64)
bpy.data.objects.remove(ctx_o)
S.clear_lamps()
gate_mat = S.lit('City5BossGateLit', 'alarm_gate_lit', rough=0.5, metal=0.35)
for o in (frame_o, long_o, short_o):
    S.final(o.data, gate_mat)
lamps_o = S.obj(lamps_me)


# --- The light through the gap, and on the wet road. Own light, unbaked: Mist, so they're drawn see-through. ------------------------------------------------------
def tex_glow():
    """256 x 256. Left half the gap's curtain: a cold slit, hottest low and in its middle. Right half the road's streaks: top cold, bottom red, long along the road (v)."""
    n = 256
    out = np.zeros((n, n, 4), np.float32)
    h = n // 2
    uu = np.linspace(-1, 1, h)[None, :]
    vv = np.linspace(0, 1, n)[:, None]
    core = np.exp(-(uu / 0.3) ** 2)
    a = np.clip(core * (0.1 + 0.9 * vv ** 1.6) * 0.8, 0, 0.85)
    out[:, :h, :3] = np.array([0.76, 0.87, 1.0])
    out[:, :h, 3] = a
    nz = kit.vnoise(n, 16, 91, 3)
    streak = np.repeat(nz[:1, :], n, axis=0)   # columns of constant value: lines along v
    streak = streak * 0.75 + 0.25 * nz
    half = n // 2
    for r0, col in ((0, (0.75, 0.87, 1.0)), (half, (1.0, 0.09, 0.05))):
        v = np.linspace(0, 1, half)[:, None]
        u = np.linspace(-1, 1, h)[None, :]
        fade = np.sin(np.pi * v) ** 1.2 * np.exp(-(u / 0.42) ** 2) * (0.42 if r0 == 0 else 0.6)
        s = kit.smoothstep(0.42, 0.68, streak[r0:r0 + half, h:])
        out[r0:r0 + half, h:, :3] = col
        out[r0:r0 + half, h:, 3] = np.clip(fade * (0.15 + 0.85 * s) * 0.95, 0, 1)
    return out


kit.register_texture('alarm_gate_glow', tex_glow, jpeg=False)
glow_mat = S.B.material('City5BossGateGlowMist', base='alarm_gate_glow', orm=(1.0, 1.0, 0.0), emission='alarm_gate_glow', strength=1.15, vcol=False, alpha_tex=True, spec=0.0)


def card(name, faces):
    """faces: [(corners, uvs)]."""
    bm = S.bmesh.new()
    uvl = bm.loops.layers.uv.new('UVMap')
    for pts, uvs in faces:
        fa = bm.faces.new([bm.verts.new(p) for p in pts])
        for lp, uv in zip(fa.loops, uvs):
            lp[uvl].uv = uv
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(glow_mat)
    return me


# The curtain, behind the leaves, in the leaf's frame.
gap0, gap1 = LONG[1] - long_yc, SHORT[0] - long_yc
curtain = card('gate_gap_glow', [([(0.75, gap0, 0), (0.75, gap1, 0), (0.75, gap1, H + 2.0), (0.75, gap0, H + 2.0)], [(0, 0), (0.5, 0), (0.5, 1), (0, 1)])])
curtain_o = S.obj(curtain, parent=long_o)


def strip(x0, x1, y0, y1, seg, row):
    """A card lying on the road from x0 to x1, conforming to its fall. row: 0 cold, 1 red."""
    out = []
    v0, v1 = (0.5, 1.0) if row == 0 else (0.0, 0.5)
    for i in range(seg):
        a, b = x0 + (x1 - x0) * i / seg, x0 + (x1 - x0) * (i + 1) / seg
        ta, tb = i / seg, (i + 1) / seg
        out.append(([(a, y0, S.road_z(a) + 0.13), (b, y0, S.road_z(b) + 0.13), (b, y1, S.road_z(b) + 0.13), (a, y1, S.road_z(a) + 0.13)],
                    [(0.5, v0 + (v1 - v0) * ta), (0.5, v0 + (v1 - v0) * tb), (1.0, v0 + (v1 - v0) * tb), (1.0, v0 + (v1 - v0) * ta)]))
    return out


floor_faces = strip(-13.0, 1.2, 0.9, 4.3, 5, 0) + strip(-9.0, -1.2, -6.0, -2.2, 3, 1) + strip(-8.0, -1.2, 5.0, 6.0, 2, 1)
floor_o = S.obj(card('gate_floor_glow', floor_faces))

# The FX's points, on the leaves' feet: outer corner, and the corner at the gap.
for nm, parent, y, yc in (('sparks_long_out', long_o, -6.0, long_yc), ('sparks_long_gap', long_o, LONG[1] - 0.15, long_yc), ('sparks_short_out', short_o, SHORT[1] - 0.1, short_yc), ('sparks_short_gap', short_o, SHORT[0] + 0.15, short_yc)):
    S.empty(nm, (-0.95, y - yc, 0.05), parent=parent)


# --- The slam -------------------------------------------------------------------------------------------------------------------------------------------------------
def fall(t, ts, tl, bounce):
    """How far it's come down: falling hard, landing at tl, two short bounces."""
    if t <= ts:
        return 0.0, 0.0
    if t <= tl:
        u = (t - ts) / (tl - ts)
        return TRAVEL * u * u, math.sin(math.pi * min(u * 1.0, 1.0))
    v = t - tl
    if v < 0.055:
        return TRAVEL - bounce * 4 * (v / 0.055) * (1 - v / 0.055), 0.0
    if v < 0.09:
        w = (v - 0.055) / 0.035
        return TRAVEL - 0.2 * bounce * 4 * w * (1 - w), 0.0
    return TRAVEL, 0.0


def pose(t):
    dl, rl = fall(t, 0.12, 0.78, 0.38)
    ds, rs = fall(t, 0.18, 0.84, 0.3)
    glow_z = -0.5 * (1 - np.clip((t - 0.4) / 0.3, 0, 1))
    return {long_o: {'location': (0, long_yc, FOOT + TRAVEL - dl), 'rotation_euler': (math.radians(2.0) * rl, 0, 0)},
            short_o: {'location': (0, short_yc, FOOT + TRAVEL - ds), 'rotation_euler': (math.radians(-2.2) * rs, 0, 0)},
            floor_o: {'location': (0, 0, glow_z)}}


frames = S.keyed(pose, NAME, 1.0)
scene = bpy.context.scene

# The stills: what the rider has at s - 17 (t 0.77), and the turnaround the hero's approval needs. Lit as on the site. The deck and wall stand in for its surroundings, for the stills only.
AMB = (0.016, 0.026, 0.055)
scene.frame_set(round(0.77 * frames))
eye = (-17.0, 2.0, 1.6)
look = (0.0, 1.0, 6.0)
A.still(NAME, eye=eye, look_at=look, fov=82.0, ambient=AMB)
views = {'front': ((-22.0, 1.0, 5.0), (0, 1.0, 8.0)), 'three_q': ((-17.0, 15.0, 6.0), (0, 1.0, 9.0)), 'side': ((-2.0, 34.0, 8.0), (0, 1.0, 9.0)), 'back': ((20.0, -4.0, 8.0), (0, 1.0, 9.0)), 'low': ((-6.5, 2.6, 1.3), (0, 2.0, 8.0))}
for k, (e, l) in views.items():
    A.still(f'{NAME}-{k}', eye=e, look_at=l, fov=60.0, ambient=AMB)
for lab, tt in (('open', 0.0), ('mid', 0.55), ('shut', 1.0)):
    scene.frame_set(round(tt * frames))
    A.still(f'{NAME}-{lab}', eye=eye, look_at=look, fov=82.0, ambient=AMB)
scene.frame_set(frames)
tris = A._check(kit, NAME, 4000)
path = A.export(NAME, animations=True)
print(f'ASSET {NAME}: {tris} tris (budget 4000), {os.path.getsize(path)} bytes -> {path}')
S.lite_export(NAME, animations=True)
