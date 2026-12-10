"""alarm_floor_trap: a floor plate that lifts, and the grate under it (art/boss/ASSETS.md, concept-boss-alarm-run). Origin on the helix's centreline, +X along the road, +Y left, deck top at z 0, placed on the deck's slope already.

As built the plate's on the left, y -0.3 to 4.7, x -6 to 2: mirror it in y for a trap on the right. The line's own weave goes by on the other side, over the grate. It's hinged at its near edge, x -6, and its far edge lifts 3.3: that's how the image has it, a wedge rising away from you with ribs down its open side. (The table's row says hinged at its far edge. See the report.)
Clip `alarm_floor_trap`, 1 s, for scrubbing: flat to 0.08, up with a kick, over by 0.5, settled at 0.72. Nodes: trap_plate (keyed), trap_static (grate's rim), trap_grate, trap_hot, sparks_trap (empty, on the plate's far corner).
"""
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _alarm as S  # noqa: E402

NAME = 'alarm_floor_trap'
A = S.A
kit = A.begin()
P = S.paints(kit)
M = S.B.mats(kit)
bpy = S.bpy
L, W = 8.0, 5.0
X0 = -6.0
YC = 2.2
LIFT = math.radians(24.0)
REST = math.atan(S.SLOPE)
TOP = 0.14
HINGE_Z = S.road_z(X0) + 0.08

g = S.Geo('trap_plate', ['plate_c', 'plate_a', 'iron', 'hazard', 'black', 'dark'])
# The plate, on top, three panels; its thick edge.
for k in range(3):
    x0, x1 = L * k / 3 + 0.03, L * (k + 1) / 3 - 0.03
    g.face([(x0, -W / 2, TOP), (x1, -W / 2, TOP), (x1, W / 2, TOP), (x0, W / 2, TOP)], 'plate_c' if k != 1 else 'plate_a', n=(0, 0, 1))
g.box((L / 2, 0, TOP - 0.15), (L + 0.02, W + 0.02, 0.28), 'iron', skip=('+z',))
# Hazard along the near edge, the one that shows it's a plate at all while it's flat, and blocks down its open side.
for k in range(5):
    y0, y1 = -W / 2 + W * k / 5 + 0.05, -W / 2 + W * (k + 0.55) / 5
    g.face([(0.12, y0, TOP + 0.012), (0.82, y0 + 0.35, TOP + 0.012), (0.82, y1 + 0.35, TOP + 0.012), (0.12, y1, TOP + 0.012)], 'hazard', n=(0, 0, 1))
for k in range(5):
    x0, x1 = 1.2 + k * 1.34, 1.2 + k * 1.34 + 0.72
    for sy in (-1, 1):
        y = sy * (W / 2 - 0.08)
        g.face([(x0, y, TOP + 0.012), (x1, y, TOP + 0.012), (x1, y - sy * 0.28, TOP + 0.012), (x0, y - sy * 0.28, TOP + 0.012)], 'hazard', n=(0, 0, 1), lod=1 if sy > 0 else 0)
# Under: the wedge. Its sides are solid triangles, deep enough to reach the road when it's up, ribbed; that's the shape in the image. (Flat, they lie in the deck.)
depth = L * math.sin(LIFT)
for sy in (-1, 1):
    y = sy * (W / 2 - 0.06)
    g.face([(0.0, y, 0.0), (L, y, 0.0), (L, y, -depth)], 'iron', n=(0, sy, 0))
    for k in range(5):
        x = 1.4 + k * 1.3
        d = x * math.sin(LIFT)
        yo = y + sy * 0.09
        g.face([(x - 0.13, yo, 0), (x + 0.13, yo, 0), (x + 0.13, yo, -d * 1.0), (x - 0.13, yo, -d * 1.0)], 'plate_a', n=(0, sy, 0), lod=1 if sy > 0 else 0)
    # The bottom edge's rail.
    g.beam((0.4, y + sy * 0.1, -0.4 * math.sin(LIFT)), (L, y + sy * 0.1, -depth), 0.2, 0.2, 'iron', 1)
# The far end, and the wedge's belly (a dark sheet, so nothing shows through).
g.face([(L, -W / 2, 0), (L, W / 2, 0), (L, W / 2, -depth), (L, -W / 2, -depth)], 'iron', n=(1, 0, 0))
g.face([(0, -W / 2, 0), (0, W / 2, 0), (L, W / 2, -depth), (L, -W / 2, -depth)], 'dark', n=(0, 0, -1), lod=1)
# The ram.
g.beam((L * 0.82, -0.4, -0.2), (L * 0.55, -0.4, -2.2), 0.5, 0.5, 'iron', 1)
plate_me = g.done()

st = S.Geo('trap_static', ['iron', 'black', 'hazard'])
GX0, GX1, GY0, GY1 = -7.0, 3.2, -3.1, 4.9
rim = 0.32


def zr(x):
    return S.road_z(x) + 0.14


# The rim round the pit, proud of the deck by a little.
segx = 5
for i in range(segx):
    a, b = GX0 + (GX1 - GX0) * i / segx, GX0 + (GX1 - GX0) * (i + 1) / segx
    for y0, y1 in ((GY0 - rim, GY0), (GY1, GY1 + rim)):
        st.face([(a, y0, zr(a)), (b, y0, zr(b)), (b, y1, zr(b)), (a, y1, zr(a))], 'iron', n=(0, 0, 1))
for x0, x1 in ((GX0 - rim, GX0), (GX1, GX1 + rim)):
    st.face([(x0, GY0 - rim, zr(x0)), (x1, GY0 - rim, zr(x1)), (x1, GY1 + rim, zr(x1)), (x0, GY1 + rim, zr(x0))], 'iron', n=(0, 0, 1))
static_me = st.done()
plate_o = S.obj(plate_me)
plate_o.location = (X0, YC, HINGE_Z)
plate_o.rotation_euler = (0, REST - LIFT, 0)
static_o = S.obj(static_me)
ctx = S.Geo('ctx', ['plate_a', 'wall'])
ctx.face([(-40, -8, S.road_z(-40)), (40, -8, S.road_z(40)), (40, 8, S.road_z(40)), (-40, 8, S.road_z(-40))], 'plate_a', n=(0, 0, 1))
ctx.face([(-40, -6.3, -3), (40, -6.3, -3), (40, -6.3, 24), (-40, -6.3, 24)], 'wall', n=(0, 1, 0))
ctx_o = S.obj(ctx.done(), 'ctx')
S.lamp((-1.0, 7.5, 2.4), (1.0, 0.045, 0.03), 420.0, 0.4)
S.lamp((-1.0, -5.0, 3.0), (1.0, 0.05, 0.03), 1100.0, 0.5)
S.lamp((-4.0, -9.0, 2.0), (0.9, 0.5, 0.42), 900.0, 0.5)
S.lamp((3.0, 2.0, 8.0), (1.0, 0.06, 0.04), 1300.0, 0.5)
S.lamp((1.0, 2.2, 0.4), (1.0, 0.36, 0.08), 70.0, 0.2)   # The pit's own glow, up inside the wedge.
S.lamp((-18.0, -2.0, 2.0), (1.0, 0.86, 0.72), 2200.0, 0.5)
S.world((0.04, 0.05, 0.07))
S.bake(kit, 'alarm_trap_lit', [plate_o, static_o], size=512, exposure=1.8, samples=48)
bpy.data.objects.remove(ctx_o)
S.clear_lamps()
trap_mat = S.lit('City5BossTrapLitWet', 'alarm_trap_lit', rough=0.3, metal=0.5)
S.final(plate_me, trap_mat)
S.final(static_me, trap_mat)


def tex_grate():
    """256 x 256, tiling over 2.4 m: a honeycomb grate. Webs of worn steel, lit from the side; black under the holes, red in the deep."""
    n = 256
    yy, xx = np.mgrid[0:n, 0:n] / n
    # Hex cells: distance to the nearest of two offset lattices, in tile units of 3 x 3.46 cells... tiling.
    cols, rows = 4, 7
    hx = xx * cols
    hy = yy * rows
    best = np.full((n, n), 9.0)
    for oy, ox in ((0.0, 0.0), (1.0, 0.5)):
        gx = (hx - ox) % 1.0 - 0.5
        gy = (hy - oy) % 2.0 - 1.0
        d = np.maximum(np.abs(gx) * 1.0, np.abs(gx) * 0.5 + np.abs(gy) * 0.866 * 0.5774 * 1.0)
        best = np.minimum(best, d)
    web = kit.smoothstep(0.34, 0.42, best)
    wear = 0.6 + 0.5 * kit.vnoise(n, 12, 94, 3)
    steel = np.array([0.42, 0.3, 0.28]) * wear[..., None]
    deep = np.array([0.2, 0.01, 0.008]) * (0.3 + 1.1 * kit.vnoise(n, 5, 95, 2))[..., None]
    return np.clip(deep * (1 - web[..., None]) + steel * web[..., None], 0, 1)


kit.register_texture('alarm_trap_grate', tex_grate, jpeg=True)
grate_mat = S.B.material('City5BossTrapGrate', base='alarm_trap_grate', orm=(1.0, 0.38, 0.5), emission='alarm_trap_grate', strength=1.0, vcol=False)
bm = S.bmesh.new()
uvl = bm.loops.layers.uv.new('UVMap')
for i in range(segx):
    a, b = GX0 + (GX1 - GX0) * i / segx, GX0 + (GX1 - GX0) * (i + 1) / segx
    fa = bm.faces.new([bm.verts.new(p) for p in ((a, GY0, zr(a) - 0.02), (b, GY0, zr(b) - 0.02), (b, GY1, zr(b) - 0.02), (a, GY1, zr(a) - 0.02))])
    for lp, (x, y) in zip(fa.loops, ((a, GY0), (b, GY0), (b, GY1), (a, GY1))):
        lp[uvl].uv = (y / 2.4, x / 2.4)
gme = bpy.data.meshes.new('trap_grate')
bm.to_mesh(gme)
bm.free()
gme.materials.append(grate_mat)
S.obj(gme)
# The hot slits in the pit, under where the plate lies: they show only when it's up.
hot = S.B.glow('City5BossTrapHotRed', (1.0, 0.3, 0.06), 3.2)
bm = S.bmesh.new()
for x0, x1, y0, y1 in ((-0.4, 1.8, 3.4, 3.75), (-2.2, -0.4, 1.0, 1.25), (0.4, 1.7, 0.2, 0.42)):
    bm.faces.new([bm.verts.new(p) for p in ((x0, y0, zr(x0)), (x1, y0, zr(x1)), (x1, y1, zr(x1)), (x0, y1, zr(x0)))])
hme = bpy.data.meshes.new('trap_hot')
bm.to_mesh(hme)
bm.free()
hme.materials.append(hot)
S.obj(hme)
S.empty('sparks_trap', (L, -W / 2 + 0.1, -0.05), parent=plate_o)


def pose(t):
    if t < 0.08:
        u = 0.0
    elif t < 0.5:
        k = (t - 0.08) / 0.42
        u = 1.08 * (1 - (1 - k) ** 3)
    elif t < 0.72:
        k = (t - 0.5) / 0.22
        u = 1.08 - 0.08 * (k * k * (3 - 2 * k))
    else:
        u = 1.0
    return {plate_o: {'rotation_euler': (0, REST - LIFT * u, 0)}}


frames = S.keyed(pose, NAME, 1.0)
scene = bpy.context.scene
scene.frame_set(round(0.8 * frames))
AMB = (0.016, 0.026, 0.055)
A.still(NAME, eye=(-16.0, -3.0, 2.8), look_at=(0.0, 1.0, 0.6), fov=82.0, ambient=AMB)
A.still(NAME + '-side', eye=(-2.0, -14.0, 4.0), look_at=(-2.0, 2.0, 1.0), fov=60.0, ambient=AMB)
A.still(NAME + '-back', eye=(14.0, 6.0, 5.0), look_at=(-1.0, 2.0, 1.0), fov=60.0, ambient=AMB)
scene.frame_set(0)
A.still(NAME + '-flat', eye=(-16.0, -3.0, 2.8), look_at=(0.0, 1.0, 0.6), fov=82.0, ambient=AMB)
scene.frame_set(frames)
tris = A._check(kit, NAME, 1200)
path = A.export(NAME, animations=True)
print(f'ASSET {NAME}: {tris} tris (budget 1200), {os.path.getsize(path)} bytes -> {path}')
if tris > 500:
    S.lite_export(NAME, animations=True)
