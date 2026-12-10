"""wall_portal: three bays (43, 44, 45) where the run comes through. A great gothic arch the height of the wall's own arches, a raised iron gate with hazard along its foot, a tympanum of cold lancets
with the arena's helix in the middle one, and under it a low hall with the throat's iron head in its far corner. Stays in phase three. _wall.py has the frame and the light.

The road: road.py's run is the straight y -221.9 (ring-local), heading +X, crossing the wall at 17 degrees; the throat's tunnel (16 wide, 11 high) stands on it up to x -72. So nothing here comes inside
|y + 221.9| < 8 under z 11.6 on that line, except one thing: the black plate that ends the throat's stub at x -135 faces the ring only (no back face), so it's what you see looking in once the run's
dropped, and it isn't there for the rider coming out. The stub's walls stand 10.4 off the line, so the tunnel fits inside them. The far jamb is bay 46's own pier, as every bay carries the one at its angle-0 edge.

    blender --background --factory-startup --python art/boss/assets/wall_portal.py     glb and stills; LITE=1 for the phones' glb.
"""
import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _wall as W  # noqa: E402

A, B, R = W.A, W.B, W.R
NAME = 'wall_portal'
LITE = W.LITE
GLOW_BOOST = float(os.environ.get('GLOW_BOOST', 3.0))

PHI = R.PORTAL_BAYS[0] * W.A_BAY     # where the asset's angle 0 stands on the ring
PW = 3 * W.W                         # half the three bays, along the face
Y0 = 2 * W.W                         # portal-centred y to _wall's flat frame
AW = PW - W.PIER_W / 2 - 0.35        # the arch's half width
ORD = ((0.0, 1.3, -0.9, 0.1), (-1.2, 0.0, 0.1, 1.3), (-2.4, -1.2, 1.3, 2.5))  # its three orders: from off, to off, x front, x back
RAD = W.ARCH_R * AW
CY = RAD - AW
SPRING = 58.2 - math.sqrt((RAD + 1.3) ** 2 - CY ** 2)   # so the outer order's point stops under the string course, level with the bays' own points
LINTEL, LINTEL_TOP = 22.0, 25.5      # the raised gate's foot and head: 22 clear over the road
TYMP_X = 6.0
BACK_X = R.NICHE_R - R.WALL_R        # the hall's back wall
N = 16 if LITE else 28
# The throat's stub, ring-local.
LINE_Y = -221.9
Y_IN, Y_OUT = LINE_Y + 10.4, LINE_Y - 10.4
X_END, X_FRAME = -135.0, -104.0
STUB_H = 12.6
GLASS_Y, GLASS_Z = (-30.0, 30.0), (25.0, 55.0)   # what the tympanum's picture covers
# (y centre, half width, spring, sill) of the lancets over the gate.
LANCETS = ((0.0, 5.6, 43.2), (14.6, 5.0, 37.1), (-14.6, 5.0, 37.1), (24.4, 3.2, 29.0), (-24.4, 3.2, 29.0))
SILL = 26.7


def L(x, y, z):
    """Ring-local to the asset's own frame."""
    c, s = math.cos(-PHI), math.sin(-PHI)
    return (x * c - y * s, x * s + y * c, z)


def flat_of(x, y):
    """Ring-local (x, y) to the flat frame's (x into the wall, y along it)."""
    th = math.atan2(y, x) % (2 * math.pi)
    return math.hypot(x, y) - W.FACE, (th - PHI - 1.5 * W.A_BAY) * W.FACE


def poly(bm, pts, mat, toward):
    """A one-sided polygon facing a point."""
    p = [Vector(q) for q in pts]
    n = Vector()
    for a, b in zip(p, p[1:] + p[:1]):
        n += a.cross(b)
    mid = sum(p, Vector()) / len(p)
    if n.dot(Vector(toward) - mid) < 0:
        p.reverse()
    f = bm.faces.new([bm.verts.new(q) for q in p])
    f.material_index = mat
    return f


def segs(a, b, n):
    return [a + (b - a) * i / n for i in range(n + 1)]


def rib_at(bm, inner, outer, x0, x1, mat, centre):
    """_wall.rib, round a centre that needn't be the bay's."""
    for (a, b), (c, d) in zip(zip(inner, inner[1:]), zip(outer, outer[1:])):
        poly(bm, ((x0, a[0], a[1]), (x0, c[0], c[1]), (x0, d[0], d[1]), (x0, b[0], b[1])), mat, (x0 - 30.0, centre[0], centre[1]))
        c0 = ((x0 + x1) / 2, centre[0], centre[1])
        poly(bm, ((x0, a[0], a[1]), (x0, b[0], b[1]), (x1, b[0], b[1]), (x1, a[0], a[1])), mat, c0)
        m = ((x0 + x1) / 2, (c[0] + d[0]) / 2, (c[1] + d[1]) / 2)
        out = Vector(m) + (Vector(m) - Vector(c0))
        poly(bm, ((x0, c[0], c[1]), (x1, c[0], c[1]), (x1, d[0], d[1]), (x0, d[0], d[1])), mat, tuple(out))


# --- The picture over the gate ----------------------------------------------------------------------------------------------------------------------------------------
def tex_glass():
    """u across 60 m, v up 30, rows top down. Five lancets of quarries, deep blue with ice and a little white; the arena's helix up the middle one (the plan's own mark); two roundels; the rest the stone's dark."""
    rng = np.random.default_rng(43)
    H, Wd = 512, 1024
    yy, xx = np.mgrid[0:H, 0:Wd]
    my = GLASS_Y[0] + (xx + 0.5) / Wd * (GLASS_Y[1] - GLASS_Y[0])
    mz = GLASS_Z[1] - (yy + 0.5) / H * (GLASS_Z[1] - GLASS_Z[0])
    deep = np.array([0.025, 0.07, 0.42])
    blue = np.array([0.06, 0.17, 0.72])
    violet = np.array([0.15, 0.09, 0.56])
    ice = np.array([0.42, 0.66, 1.0])
    white = np.array([0.9, 0.96, 1.0])
    lead = np.array([0.006, 0.007, 0.012])
    out = np.ones((H, Wd, 3), np.float32) * np.array([0.012, 0.016, 0.03])
    # Quarries, big enough to hold at the pixel.
    qy, qz = 1.7, 2.3
    r0 = rng.random((60, 60))
    row = np.floor(mz / qz).astype(int) % 60
    col = np.floor((my + 40) / qy).astype(int) % 60
    pick = r0[row, col]
    panes = np.where((pick < 0.08)[..., None], white * 0.8, np.where((pick < 0.3)[..., None], ice * 0.72, np.where((pick < 0.82)[..., None], blue, np.where((pick < 0.92)[..., None], deep, violet))))
    leads = ((mz / qz) % 1 < 0.075) | (((my + 40) / qy) % 1 < 0.09)
    for yc, w, spr in LANCETS:
        rad = W.ARCH_R * w
        cy = rad - w
        d = np.abs(my - yc)
        ins = np.where(mz <= spr, d < w, (d + cy) ** 2 + (mz - spr) ** 2 < rad * rad) & (mz > SILL - 0.3)
        out[ins] = panes[ins]
        out[ins & leads] = lead
    # The helix: two strands and their rungs, up the middle lancet. Past everything else in it: it's what you see from across the pit.
    z0, z1, amp, period = SILL + 1.0, 49.0, 3.5, 15.0
    on = (mz > z0) & (mz < z1) & (np.abs(my) < 5.3)
    out[on] = np.minimum(out[on], np.array([0.05, 0.13, 0.55]))
    ph = 2 * np.pi * (mz - z0) / period
    s1, s2 = amp * np.sin(ph), -amp * np.sin(ph)
    rungs = on & (np.abs(my) < amp * np.abs(np.sin(ph))) & (((mz - z0) / 2.1) % 1 < 0.2)
    out[rungs] = ice * 0.85
    out[on & (np.abs(my - s2) < 0.42)] = ice
    out[on & (np.abs(my - s1) < 0.55)] = white
    # The roundels, between the lancets' heads.
    for sgn in (-1, 1):
        d = np.hypot(my - sgn * 8.0, mz - 47.2)
        out[d < 2.5] = ice * 0.7
        out[d < 1.5] = blue
        out[(d > 1.45) & (d < 1.65)] = lead
        out[d < 0.6] = white
    return np.clip(out, 0, 1)


kit = A.begin()
kit._tex.clear()
scene = bpy.context.scene
m = B.mats(kit)
if not LITE or not B.has('wall_portal_glass'):
    W.save_jpg('wall_portal_glass', np.asarray(W.srgb(tex_glass()[::-1]), np.float32))
glass = B.material('City5BossWallPortalPanel', base='wall_portal_glass', orm=(1.0, 0.35, 0.0), emission='wall_portal_glass', strength=1.15, vcol=False)
hazard = B.material('City5BossWallPortalHazard', base='hazard_worn', orm='hazard_worn_orm' if B.has('hazard_worn_orm') else (1.0, 0.55, 0.15), emission='hazard_worn', strength=0.62, vcol=False)
slit = B.material('City5BossWallPortalSlitPanel', base='wall_portal_glass', orm=(1.0, 0.35, 0.0), emission='wall_portal_glass', strength=0.5, vcol=False)
arc_line = B.glow('City5BossWallPortalArcLed', (0.3, 0.52, 1.0), 2.2)   # (its own: the shared arc is past white, and this has to stay blue)
black = B.material('City5BossWallPortalBlack', base=(0.0, 0.0, 0.0), orm=(1.0, 1.0, 0.0), vcol=False, spec=0.0)
black.use_backface_culling = True    # (No back face: glTF's doubleSided false. The rider comes out through this.)

s = bmesh.new()   # stone and iron
g = bmesh.new()   # what's lit: the lancets, strips
h = bmesh.new()   # the hazard paint, metres
u_g = g.loops.layers.uv.new('UVMap')
u_h = h.loops.layers.uv.new('UVMap')
GLASS, STRIP, BLACK, ARC, SLIT = 0, 1, 2, 3, 4
ST, DK, IR = W.GOTHIC, W.DARK, W.IRON
ROOM = W.ROOM
HAZ_UV = 0.1     # a tile to 10 m: stripes about 1.7 wide, chunky enough for the pixel


def glass_uv(y, z):
    return ((y - GLASS_Y[0]) / (GLASS_Y[1] - GLASS_Y[0]), (z - GLASS_Z[0]) / (GLASS_Z[1] - GLASS_Z[0]))


_near = (PHI + W.PIER_W / 2 / W.FACE)
Y_ON_NEAR_JAMB = (Y_IN / math.tan(_near), Y_IN)   # where the stub's near wall crosses the near pier's side


def nearest(pts, uvs, co):
    """(poly may have reversed its corners: match each by where it is.)"""
    return min(zip(pts, uvs), key=lambda q: (Vector(q[0]) - co).length)[1]


def glow_face(pts, uvs=None, mat=GLASS, toward=ROOM):
    f = poly(g, pts, mat, toward)
    if uvs:
        for lp in f.loops:
            lp[u_g].uv = nearest(pts, uvs, lp.vert.co)
    return f


def hazard_face(pts, along, up, toward=ROOM):
    """pts: a quad; along/up: its corners' metres, for the stripes."""
    f = poly(h, pts, 0, toward)
    uvs = [(a * HAZ_UV, b * HAZ_UV) for a, b in zip(along, up)]
    for lp in f.loops:
        lp[u_h].uv = nearest(pts, uvs, lp.vert.co)
    return f


# --- The near pier, the same as every bay's ------------------------------------------------------------------------------------------------------------------------------
W.pier(s)
W.pier_lamp(g)
bmesh.ops.translate(s, vec=(0, -PW + W.W, 0), verts=s.verts)
bmesh.ops.translate(g, vec=(0, -PW + W.W, 0), verts=g.verts)
# (Its core's as deep as a bay's only over the throat: below that it stops where the throat's wall comes across.)
PIER_BACK = flat_of(*Y_ON_NEAR_JAMB)[0] - 0.4
for v in s.verts:
    if v.co.x > PIER_BACK:
        v.co.x = PIER_BACK
for f in g.faces:
    f.material_index = STRIP

# --- The face: spandrels, three orders round the arch, the string course, the top --------------------------------------------------------------------------------------
pts = W.arch(AW, SPRING, N, off=1.3)
span = PW - W.PIER_W / 2
for i, ((ya, za), (yb, zb)) in enumerate(zip(pts, pts[1:])):
    ta, tb = i / N, (i + 1) / N
    poly(s, ((0, ya, za), (0, yb, zb), (0, span * (2 * tb - 1), W.TOP), (0, span * (2 * ta - 1), W.TOP)), DK, ROOM)
orders = ORD if not LITE else (ORD[0], (-2.4, 0.0, 0.1, 2.5))
for off0, off1, x0, x1 in orders:
    rib_at(s, W.arch(AW, SPRING, N, off=off0), W.arch(AW, SPRING, N, off=off1), x0, x1, ST if x0 != 0.1 or LITE else DK, (0.0, SPRING))
# The arc: a line of cold light round the arch, on the middle order. It's what draws the shape from across the pit.
a0, a1 = W.arch(AW, SPRING, N, off=-0.85), W.arch(AW, SPRING, N, off=-0.15)
for (p0, p1), (q0, q1) in zip(zip(a0, a0[1:]), zip(a1, a1[1:])):
    glow_face(((0.06, p0[0], p0[1]), (0.06, q0[0], q0[1]), (0.06, q1[0], q1[1]), (0.06, p1[0], p1[1])), mat=ARC)
for sgn in (-1, 1):
    y0, y1 = sgn * (AW - 0.85), sgn * (AW - 0.15)
    glow_face(((0.06, y0, 4.0), (0.06, y1, 4.0), (0.06, y1, SPRING - 0.5), (0.06, y0, SPRING - 0.5)), mat=ARC)
# The arch's underside, back to the tympanum.
inner = W.arch(AW, SPRING, N, off=-2.4)
for (ya, za), (yb, zb) in zip(inner, inner[1:]):
    poly(s, ((2.5, ya, za), (TYMP_X, ya, za), (TYMP_X, yb, zb), (2.5, yb, zb)), DK, (4.0, 0.0, SPRING))
ys = segs(-span, PW, 6)
for a, b in zip(ys, ys[1:]):
    W.box(s, -1.0, 0.0, a, b, W.TOP - 1.5, W.TOP, ST)
    poly(s, ((0, a, W.TOP), (0, b, W.TOP), (BACK_X, b, W.TOP), (BACK_X, a, W.TOP)), DK, (10.0, 0.0, 200.0))

# --- The jambs, each order carried down to the road --------------------------------------------------------------------------------------------------------------------
for sgn in (-1, 1):
    for off0, off1, x0, _x1 in orders:
        ya, yb = sgn * (AW + off0), sgn * (AW + off1)
        W.box(s, x0, TYMP_X, min(ya, yb), max(ya, yb), 0.0, SPRING, ST if x0 != 0.1 or LITE else DK)
        hazard_face(((x0 - 0.03, ya, 0.25), (x0 - 0.03, yb, 0.25), (x0 - 0.03, yb, 3.6), (x0 - 0.03, ya, 3.6)), (ya, yb, yb, ya), (0.25, 0.25, 3.6, 3.6))
    # The opening's own side of the jamb, the hazard turned round it.
    y = sgn * (AW - 2.4)
    hazard_face(((1.3, y - sgn * 0.03, 0.25), (TYMP_X, y - sgn * 0.03, 0.25), (TYMP_X, y - sgn * 0.03, 3.6), (1.3, y - sgn * 0.03, 3.6)), (1.3, TYMP_X, TYMP_X, 1.3), (0.25, 0.25, 3.6, 3.6), toward=(3.0, 0.0, 2.0))
    # The capital, iron, all the way round the orders.
    ya, yb = sgn * (AW - 2.7), sgn * (AW + 1.6)
    W.box(s, -1.4, TYMP_X, min(ya, yb), max(ya, yb), SPRING - 0.4, SPRING + 0.8, IR)
    if not LITE:
        prof = [(0.95, 0.0), (0.95, 3.7), (0.6, 4.4), (0.6, SPRING - 0.4)]
        for yc, x in ((AW + 0.65, -1.15), (AW - 0.6, -0.15), (AW - 1.8, 1.05)):
            W.column(s, x, sgn * yc, prof, 6, ST)

# --- The gate, raised: an iron beam across, hazard along its foot, teeth; the tympanum over it ---------------------------------------------------------------------------
ty = AW - 2.4
bays = 4 if LITE else 6
ys = segs(-ty, ty, bays)
for a, b in zip(ys, ys[1:]):
    W.box(s, 0.9, TYMP_X, a, b, LINTEL, LINTEL_TOP, IR)
    hazard_face(((0.87, a, LINTEL + 0.15), (0.87, b, LINTEL + 0.15), (0.87, b, LINTEL + 2.2), (0.87, a, LINTEL + 2.2)), (a, b, b, a), (0.0, 0.0, 2.05, 2.05))
pitch = 7.0 if LITE else 3.5
for yt in np.arange(-ty + pitch / 2, ty, pitch):
    a, b, tip, z0, z1 = yt - 0.95, yt + 0.95, yt, LINTEL, LINTEL - 1.7
    c = (1.0, yt, z1 - 3.0)
    poly(s, ((1.0, a, z0), (1.0, b, z0), (1.0, tip, z1)), IR, (-20.0, yt, z0))
    poly(s, ((1.0, a, z0), (1.0, tip, z1), (2.2, tip, z1), (2.2, a, z0)), IR, (1.6, yt - 5.0, z1))
    poly(s, ((1.0, b, z0), (1.0, tip, z1), (2.2, tip, z1), (2.2, b, z0)), IR, (1.6, yt + 5.0, z1))

# The tympanum: strips under the arch, all one picture.
rr = RAD - 2.4
y1 = math.sqrt(rr ** 2 - (LINTEL_TOP - SPRING) ** 2) - CY
yg = sorted(set(round(v, 4) for v in segs(-y1, y1, 10 if LITE else 18)) | {0.0})
zg = [SPRING + math.sqrt(max(rr ** 2 - (abs(v) + CY) ** 2, 0.0)) for v in yg]
for (ya, za), (yb, zb) in zip(zip(yg, zg), zip(yg[1:], zg[1:])):
    q = ((TYMP_X, ya, LINTEL_TOP), (TYMP_X, yb, LINTEL_TOP), (TYMP_X, yb, zb), (TYMP_X, ya, za))
    glow_face(q, [glass_uv(p[1], p[2]) for p in q])
# Real stone round each lancet, so they hold when the light's blown out.
nl = 6 if LITE else 10
for yc, w, spr in LANCETS:
    a0 = [(yc + y, z) for y, z in W.arch(w, spr, nl)]
    a1 = [(yc + y, z) for y, z in W.arch(w, spr, nl, off=0.75)]
    ib = [(yc - w, SILL), *a0, (yc + w, SILL)]
    ob = [(yc - w - 0.75, SILL - 0.75), *a1, (yc + w + 0.75, SILL - 0.75)]
    rib_at(s, ib, ob, TYMP_X - 0.9, TYMP_X, ST, (yc, spr - 4.0))
    W.box(s, TYMP_X - 0.9, TYMP_X, yc - w, yc + w, SILL - 0.75, SILL, ST)
if not LITE:
    for yc, w, spr in LANCETS:
        for y in (yc - w / 3, yc + w / 3) if w > 4 else (yc,):
            W.box(s, TYMP_X - 0.6, TYMP_X, y - 0.22, y + 0.22, SILL, spr + (W.ARCH_R * w * 0.62), IR)

# --- The hall under it ------------------------------------------------------------------------------------------------------------------------------------------------
HALL_R = PW - W.PIER_W / 2 - 0.06   # (just in front of bay 46's pier's core)
_x, Y_BACK0 = flat_of(-math.sqrt(R.NICHE_R ** 2 - Y_OUT ** 2), Y_OUT)
n_hall = 5 if LITE else 8
ys = segs(-ty, HALL_R, n_hall)
for a, b in zip(ys, ys[1:]):
    poly(s, ((TYMP_X, a, LINTEL), (TYMP_X, b, LINTEL), (BACK_X, b, LINTEL), (BACK_X, a, LINTEL)), DK, (12.0, 0.0, 0.0))
    poly(s, ((0.0, a, -0.05), (0.0, b, -0.05), (BACK_X, b, -0.05), (BACK_X, a, -0.05)), DK, (12.0, 0.0, 30.0))
ys = segs(Y_BACK0, HALL_R, n_hall)
for a, b in zip(ys, ys[1:]):
    poly(s, ((BACK_X, a, -0.05), (BACK_X, b, -0.05), (BACK_X, b, LINTEL), (BACK_X, a, LINTEL)), DK, ROOM)
poly(s, ((TYMP_X, HALL_R, -0.05), (BACK_X, HALL_R, -0.05), (BACK_X, HALL_R, LINTEL), (TYMP_X, HALL_R, LINTEL)), DK, (12.0, 0.0, 10.0))
# The back wall's arcade: pilasters, a lancet of the same light between each, the same bay all along.
pil = [Y_BACK0 + 2.0 + i * (HALL_R - 2.0 - Y_BACK0 - 2.0) / 5 for i in range(6)]
for yc in pil:
    W.box(s, BACK_X - 1.5, BACK_X, yc - 0.85, yc + 0.85, 0.0, LINTEL, ST)
for ya, yb in zip(pil, pil[1:]):
    yc = (ya + yb) / 2
    w = 1.25                         # (slits: the hall's to stay dark, so the throat's mouth and the road are what it's about)
    pa = W.arch(w, 13.6, 4)
    bot = 3.0
    for (y0, z0), (y2, z2) in zip(pa, pa[1:]):
        q = ((BACK_X - 0.04, yc + y0, bot), (BACK_X - 0.04, yc + y2, bot), (BACK_X - 0.04, yc + y2, z2), (BACK_X - 0.04, yc + y0, z0))
        # (A rectangle of the side lancet's quarries, so no edge of its arch shows.)
        uvs = [glass_uv(14.6 + p[1] - yc, 27.5 + (p[2] - bot) * 0.6) for p in q]
        glow_face(q, uvs, mat=SLIT)
# Iron over it, with a strip under each beam: the hall's own light.
for k, yc in enumerate(pil):
    if LITE and k % 2:
        continue
    W.box(s, TYMP_X, BACK_X, yc - 0.55, yc + 0.55, LINTEL - 1.8, LINTEL, IR)
    glow_face(((TYMP_X + 1.5, yc - 0.3, LINTEL - 1.84), (BACK_X - 2.0, yc - 0.3, LINTEL - 1.84), (BACK_X - 2.0, yc + 0.3, LINTEL - 1.84), (TYMP_X + 1.5, yc + 0.3, LINTEL - 1.84)), mat=STRIP, toward=(12.0, yc, 0.0))
# The threshold, painted, a little under the run's road where that's laid.
ys = segs(-ty, ty, 6 if LITE else 12)
for a, b in zip(ys, ys[1:]):
    hazard_face(((0.15, a, -0.03), (0.15, b, -0.03), (1.75, b, -0.03), (1.75, a, -0.03)), (a, b, b, a), (0.0, 0.0, 1.6, 1.6), toward=(1.0, 0.0, 30.0))

for bm in (s, g, h):
    bmesh.ops.translate(bm, vec=(0, Y0, 0), verts=bm.verts)
    W.bend(bm)

# --- The throat's head, in the hall's far corner. Straight, on the road's line, so it's ring-local from here on. -------------------------------------------------------------
into = L(-118.0, LINE_Y, 6.0)
out = L(-60.0, LINE_Y, 6.0)
poly(s, (L(X_END, Y_IN, -0.09), L(X_FRAME, Y_IN, -0.09), L(X_FRAME, Y_IN, STUB_H), L(X_END, Y_IN, STUB_H)), DK, into)
poly(s, (L(X_END, Y_OUT, -0.09), L(X_FRAME, Y_OUT, -0.09), L(X_FRAME, Y_OUT, STUB_H), L(X_END, Y_OUT, STUB_H)), DK, into)
poly(s, (L(X_END, Y_IN, STUB_H), L(X_FRAME, Y_IN, STUB_H), L(X_FRAME, Y_OUT, STUB_H), L(X_END, Y_OUT, STUB_H)), DK, into)
poly(s, (L(X_END, Y_IN, -0.09), L(X_FRAME, Y_IN, -0.09), L(X_FRAME, Y_OUT, -0.09), L(X_END, Y_OUT, -0.09)), DK, L(-118.0, LINE_Y, 6.0))
poly(g, (L(X_END, Y_IN, -0.1), L(X_END, Y_OUT, -0.1), L(X_END, Y_OUT, STUB_H + 0.1), L(X_END, Y_IN, STUB_H + 0.1)), BLACK, L(-60.0, LINE_Y, 6.0))
# What's over and round the frame: stone, to the hall's ceiling and out to the walls.
poly(s, (L(X_FRAME, Y_OUT, 15.0), L(X_FRAME, Y_IN, 15.0), L(X_FRAME, Y_IN, LINTEL), L(X_FRAME, Y_OUT, LINTEL)), DK, out)
x_b = -math.sqrt(R.NICHE_R ** 2 - Y_OUT ** 2)
poly(s, (L(X_FRAME, Y_OUT, -0.05), L(x_b, Y_OUT, -0.05), L(x_b, Y_OUT, LINTEL), L(X_FRAME, Y_OUT, LINTEL)), DK, L(-100.0, LINE_Y, 6.0))
xf, yf = flat_of(X_FRAME, Y_IN)
pw = W.bend_co((xf, -ty + Y0, 0.0))
poly(s, (L(X_FRAME, Y_IN, -0.05), (pw[0], pw[1], -0.05), (pw[0], pw[1], LINTEL), L(X_FRAME, Y_IN, LINTEL)), DK, L(-70.0, -212.0, 8.0))


def rbox(x0, x1, y0, y1, z0, z1, mat):
    c = [L(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
    vs = [s.verts.new(p) for p in c]
    for q in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)):
        s.faces.new([vs[i] for i in q]).material_index = mat


# The frame: iron, posts and lintel, 16.6 clear, and every front of it hazard.
fx0, fx1 = X_FRAME - 1.6, X_FRAME + 0.4
hz = X_FRAME + 0.44
clear = 8.3
for ya, yb in ((Y_OUT, LINE_Y - clear), (LINE_Y + clear, Y_IN)):
    rbox(fx0, fx1, ya, yb, 0.0, STUB_H, IR)
    hazard_face((L(hz, ya, 0.2), L(hz, yb, 0.2), L(hz, yb, STUB_H - 0.1), L(hz, ya, STUB_H - 0.1)), (ya, yb, yb, ya), (0.2, 0.2, STUB_H, STUB_H), toward=out)
rbox(fx0, fx1, Y_OUT, Y_IN, STUB_H, 15.0, IR)
hazard_face((L(hz, Y_OUT, STUB_H + 0.15), L(hz, Y_IN, STUB_H + 0.15), L(hz, Y_IN, 14.8), L(hz, Y_OUT, 14.8)), (Y_OUT, Y_IN, Y_IN, Y_OUT), (0.0, 0.0, 2.05, 2.05), toward=out)
# A band of the cold light over it.
q = (L(X_FRAME + 0.05, LINE_Y - 7.0, 16.6), L(X_FRAME + 0.05, LINE_Y + 7.0, 16.6), L(X_FRAME + 0.05, LINE_Y + 7.0, 20.2), L(X_FRAME + 0.05, LINE_Y - 7.0, 20.2))
glow_face(q, [(0.72, 0.42), (0.86, 0.42), (0.86, 0.5), (0.72, 0.5)], toward=out)
# Lights down the stub: over the tunnel's roof while that's there, so only seen once it's gone.
for x in (-112.0, -120.0, -128.0):
    for o in (-5.0, 5.0):
        glow_face((L(x, LINE_Y + o - 0.5, STUB_H - 0.03), L(x + 3.0, LINE_Y + o - 0.5, STUB_H - 0.03), L(x + 3.0, LINE_Y + o + 0.5, STUB_H - 0.03), L(x, LINE_Y + o + 0.5, STUB_H - 0.03)), mat=STRIP, toward=into)

# --- Materials, the bake -----------------------------------------------------------------------------------------------------------------------------------------------
stone_slots = W.stone_slots(kit)
me = kit.mesh_from(NAME + '_stone', s, stone_slots, recalc=False)
stone = A.obj(me)
W.smart_uv(stone)
gme = kit.mesh_from(NAME + '_glow', g, [glass, m['strip_cold'], black, arc_line, slit], recalc=False)
glow = A.obj(gme)
hme = kit.mesh_from(NAME + '_hazard', h, [hazard], recalc=False)
paint = A.obj(hme)

W.cycles(128 if not LITE else 64)
extra = []
# The neighbours as they stand: a window each side, racks past them, bay 46's pier.
for name, y0, y1 in (('nw0', -PW - W.W - 7.5, -PW - W.W + 7.5), ('nw1', PW + W.W - 7.5, PW + W.W + 7.5)):
    extra.append(W.glow_plane(name, [W.bend_co((4.5, Y0 + y, z)) for y, z in ((y0, 3.0), (y1, 3.0), (y1, 40.0), (y0, 40.0))], W.GLASS_COL, W.GLASS_POWER))
for name, y0, y1 in (('nr0', -PW - 3 * W.W - 9.0, -PW - 3 * W.W + 9.0), ('nr1', PW + 3 * W.W - 9.0, PW + 3 * W.W + 9.0)):
    extra.append(W.glow_plane(name, [W.bend_co((2.0, Y0 + y, z)) for y, z in ((y0, 1.0), (y1, 1.0), (y1, 46.0), (y0, 46.0))], W.RACK_COL, W.RACK_POWER))
bp = bmesh.new()
W.B_box(bp, -1.2, W.DEPTH, Y0 + PW - 1.5, Y0 + PW + 1.5, 0.0, W.TOP, 0)
W.bend(bp)
mb = bpy.data.meshes.new('np46')
bp.to_mesh(mb)
bp.free()
op = bpy.data.objects.new('np46', mb)
scene.collection.objects.link(op)
extra.append(op)
W.room(scene)
for mt in (glass, m['strip_cold'], arc_line):
    mt.node_tree.nodes['Principled BSDF'].inputs['Emission Strength'].default_value *= GLOW_BOOST
tag = NAME + ('_lite' if LITE else '')
paint.hide_render = True
W.atlas(tag, stone, 512 if LITE else 1024, exposure=1.4)
paint.hide_render = False
for o in extra:
    bpy.data.objects.remove(o)
for o in list(scene.objects):
    if o.type == 'LIGHT':
        bpy.data.objects.remove(o)
for mt in (glass, m['strip_cold'], arc_line):
    mt.node_tree.nodes['Principled BSDF'].inputs['Emission Strength'].default_value /= GLOW_BOOST
scene.render.engine = 'BLENDER_EEVEE'
stone.data.materials.clear()
stone.data.materials.append(W.lit_stone('PortalStone' + ('Lite' if LITE else ''), tag))
for p in stone.data.polygons:
    p.material_index = 0
AMB = (0.014, 0.018, 0.032)


# --- The road's check: nothing but the one-sided plate on the tunnel's line ---------------------------------------------------------------------------------------------------
def road_clear():
    c, s_ = math.cos(PHI), math.sin(PHI)
    worst_tunnel, worst_rider = None, 1e9
    for o in (stone, glow, paint):
        o_me = o.data
        o_me.calc_loop_triangles()
        vs = np.array([v.co[:] for v in o_me.vertices])
        for t in o_me.loop_triangles:
            if o is glow and o_me.materials[t.material_index] is black:
                continue
            a, b, c3 = vs[list(t.vertices)]
            for u in np.linspace(0, 1, 9):
                for v in np.linspace(0, 1 - u, 9 - int(u * 8)):
                    p = a + (b - a) * u + (c3 - a) * v
                    x, y, z = p[0] * c - p[1] * s_, p[0] * s_ + p[1] * c, p[2]
                    if 0.02 < z < 11.6 and x > -190.0 and x < 5.0:
                        off = abs(y - LINE_Y)
                        if x < -72.0 and off < 8.0:
                            worst_tunnel = (round(x, 1), round(y, 1), round(z, 1))
                        if x >= -72.0:
                            worst_rider = min(worst_rider, off)
    print('ROAD inside the tunnel\'s line:', worst_tunnel, '; past the tunnel, the nearest thing to the rider\'s line under z 11.6:', round(worst_rider, 2), 'm')


road_clear()
parts = {'STONE': kit.tris(stone.data), 'GLOW': kit.tris(glow.data), 'HAZARD': kit.tris(paint.data)}
def join_all(active, name):
    """One mesh, several materials, so it stays the one node in the arena's glb that its stand-in was."""
    for o in bpy.context.scene.objects:
        o.select_set(o.type == 'MESH')
    bpy.context.view_layer.objects.active = active
    bpy.ops.object.join()
    active.name = name
    active.data.name = name
    active.select_set(False)


join_all(stone, NAME)
tris = W.finish(kit, NAME, 8000, eye=L(-30.0, -150.0, 1.45), look_at=L(-90.0, -230.0, 24.0), fov=75.0, ambient=AMB)
print('TRIS', tris, parts)
if not LITE:
    # From across the pit, the row's own distance; from the road coming round on L3; coming out; and looking back in with the run gone.
    A.still(NAME + '-far', eye=L(-20.0, 60.0, 1.45), look_at=L(-80.0, -225.0, 26.0), fov=40.0, ambient=AMB)
    A.still(NAME + '-front', eye=L(-60.0, -130.0, 6.0), look_at=L(-85.0, -240.0, 26.0), fov=62.0, ambient=AMB)
    A.still(NAME + '-round', eye=L(-221.9 * math.cos(math.radians(24)), -221.9 * math.sin(math.radians(24)), 1.45), look_at=L(-90.0, -225.0, 14.0), fov=70.0, ambient=AMB)
    A.still(NAME + '-out', eye=L(-90.0, LINE_Y, 1.45), look_at=L(-30.0, LINE_Y, 6.0), fov=82.0, ambient=AMB)
    A.still(NAME + '-back', eye=L(-20.0, -216.0, 1.45), look_at=L(-105.0, -222.0, 8.0), fov=70.0, ambient=AMB)
