"""wall_bay_window H: a lancet of stained glass, 15 x 45, saints in it, blue and white, as concept-boss-reliquary-ride. Emissive. The glass's picture is drawn here (the great saint in it is
wall_bay_statue's own shape, from _saint_low.npz, cut into panes); the mullions are real, so they hold at the pixel. _wall.py has the frame.

    blender --background --factory-startup --python art/boss/assets/wall_bay_window.py       glb, stills, turnaround; LITE=1 for the phones' glb.
"""
import math
import os
import subprocess
import sys

import bmesh
import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import _wall as W  # noqa: E402

A, B = W.A, W.B
NAME = 'wall_bay_window'
LITE = W.LITE
GLASS_X = 4.7
WALL_X = 3.5
LW = 7.5           # half its width
SILL = 3.0
LSPRING = 48.0 - 1.304 * LW   # so the point's at 48: 45 tall
MULL = 3.7
GLASS_BOOST = float(os.environ.get('GLASS_BOOST', 3.0))
TW, TH = 512, 1024


def figure(h, w):
    """The saint's front, an image (shade 0..1, mask) by a small z-buffer over her triangles: h x w, her height filling it."""
    d = np.load(os.path.join(HERE, '_saint_low.npz'))
    v, f = d['v'], d['f']
    y, z, x = v[:, 1], v[:, 2], v[:, 0]
    z0, z1 = 2.5, 48.0
    s = (h - 1) / (z1 - z0)
    px = (w - 1) / 2 - y * s            # the rider's left is +y: at the image's left
    py = (z1 - z) * s
    zb = np.full((h, w), 1e9)
    shade = np.zeros((h, w))
    tri = v[f]
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
    light = np.array([-0.72, 0.28, 0.63])
    lam = np.clip(n @ light, 0, 1)
    for k, (a, b, c) in enumerate(f):
        xs = px[[a, b, c]]
        ys = py[[a, b, c]]
        x0, x1 = int(max(0, math.floor(xs.min()))), int(min(w - 1, math.ceil(xs.max())))
        y0, y1 = int(max(0, math.floor(ys.min()))), int(min(h - 1, math.ceil(ys.max())))
        if x1 < x0 or y1 < y0:
            continue
        gy, gx = np.mgrid[y0:y1 + 1, x0:x1 + 1]
        den = (ys[1] - ys[2]) * (xs[0] - xs[2]) + (xs[2] - xs[1]) * (ys[0] - ys[2])
        if abs(den) < 1e-9:
            continue
        l0 = ((ys[1] - ys[2]) * (gx - xs[2]) + (xs[2] - xs[1]) * (gy - ys[2])) / den
        l1 = ((ys[2] - ys[0]) * (gx - xs[2]) + (xs[0] - xs[2]) * (gy - ys[2])) / den
        l2 = 1 - l0 - l1
        ins = (l0 >= -0.01) & (l1 >= -0.01) & (l2 >= -0.01)
        dep = l0 * x[a] + l1 * x[b] + l2 * x[c]
        sub = zb[y0:y1 + 1, x0:x1 + 1]
        better = ins & (dep < sub)
        sub[better] = dep[better]
        shade[y0:y1 + 1, x0:x1 + 1][better] = lam[k]
    return shade, zb < 1e8


def voronoi(u, v, pts):
    """Which point's nearest each pixel, and how near the next one is (for the leads). u, v 1-D pixels' coords."""
    best, second, idx = np.full(u.shape, 1e9, np.float32), np.full(u.shape, 1e9, np.float32), np.zeros(u.shape, np.int32)
    for i, (px, py) in enumerate(pts):
        d = np.hypot(u - px, v - py).astype(np.float32)
        nearer = d < best
        second = np.where(nearer, best, np.minimum(second, d))
        idx = np.where(nearer, i, idx)
        best = np.minimum(best, d)
    return idx, second - best


def tex_glass():
    """The whole lancet, u across 15 m and v up 45. Rows top down here. The great saint in the middle light, painted glass, pale on deep blue, leaded over; the side lights' quarries, blue and ice and a
    little white, dimmer than she is; a small saint in each light of the head."""
    rng = np.random.default_rng(23)
    H, Wd = TH, TW
    mpu, mpv = 15.0 / Wd, 45.0 / H
    yy, xx = np.mgrid[0:H, 0:Wd]
    my = (xx + 0.5) * mpu - 7.5
    mz = 48.0 - (yy + 0.5) * mpv
    out = np.zeros((H, Wd, 3), np.float32)
    deep = np.array([0.025, 0.07, 0.42])
    blue = np.array([0.06, 0.17, 0.72])
    violet = np.array([0.15, 0.09, 0.56])
    ice = np.array([0.42, 0.66, 1.0])
    white = np.array([0.9, 0.96, 1.0])
    lead = np.array([0.006, 0.007, 0.012])

    fh = 720
    shade, mask = figure(fh, int(fh * 15.0 / 45.5))

    def sample(cx, top, height):
        gx = ((my - cx) / (height * 15.0 / 45.5) + 0.5) * (shade.shape[1] - 1)
        gz = (top - mz) / height * (shade.shape[0] - 1)
        on = (gx >= 0) & (gx <= shade.shape[1] - 1) & (gz >= 0) & (gz <= shade.shape[0] - 1)
        gi, gj = np.clip(gz.astype(int), 0, shade.shape[0] - 1), np.clip(gx.astype(int), 0, shade.shape[1] - 1)
        return mask[gi, gj] & on, np.clip((shade[gi, gj] - 0.22) / 0.7, 0.0, 1.0) ** 2.0

    def paint(fig, t, region, pane_tone=None):
        """Her, on `region`: from shadow's blue to white, and a dark line round her."""
        col = (ice * 0.26)[None, None, :] * (1 - t[..., None]) + (white * 0.86)[None, None, :] * t[..., None]   # (mostly blue-white, so she keeps her hood and folds at 1/7, close to)
        out[fig & region] = col[fig & region]
        edge = fig ^ (np.roll(fig, 2, 0) & np.roll(fig, -2, 0) & np.roll(fig, 2, 1) & np.roll(fig, -2, 1))
        out[edge & region] = lead

    # Side lights: tall quarries.
    r0 = rng.random((80, 12))
    row = np.floor(mz / 1.9).astype(int) % 80
    col = np.floor((my + 7.5) / 0.95).astype(int) % 12
    pick = r0[row, col]
    side = np.where((pick < 0.1)[..., None], white * 0.8, np.where((pick < 0.42)[..., None], ice * 0.72, np.where((pick < 0.88)[..., None], blue, violet)))
    out[:] = side
    out[((mz / 1.9) % 1 < 0.06) | (((my + 7.5) / 0.95) % 1 < 0.07)] = lead

    # The middle light under its arch: deep panes round her, one colour a pane; her over them; the leads over both.
    rad = W.ARCH_R * MULL
    cy = rad - MULL
    spring = 30.0
    in_arch = np.where(mz <= spring, np.abs(my) < MULL, (np.abs(my) + cy) ** 2 + (mz - spring) ** 2 < rad * rad)
    pts = [(rng.uniform(-MULL, MULL), rng.uniform(SILL, 36.0)) for _ in range(100)]
    m = np.where(in_arch)
    idx, edge = voronoi(my[m].astype(np.float32), mz[m].astype(np.float32), pts)
    c = rng.random(len(pts))
    vals = np.where((c < 0.55)[:, None], deep, np.where((c < 0.85)[:, None], blue, np.where((c < 0.96)[:, None], violet, ice * 0.55)))
    out[m] = vals[idx].astype(np.float32)
    nim = (np.hypot(my, mz - 29.2) < 3.0) & in_arch
    out[nim] = out[nim] * 0.5 + ice * 0.5
    fig, t = sample(0.0, 33.4, 29.5)
    paint(fig, t, in_arch)
    leads = np.zeros((H, Wd), bool)
    leads[m] = edge < 0.075
    out[leads & ~fig] = lead
    out[leads & fig] = out[leads & fig] * 0.66 + lead * 0.34   # (full-strength lines on her read as cracks)

    # The head: two small lights, a small saint in each, between the mullions, over the middle light's arch.
    for sgn in (-1, 1):
        cx = sgn * MULL / 2
        lit = (np.abs(my - cx) < MULL / 2) & (mz > spring + 0.5) & ~in_arch
        out[lit] = np.where(((np.floor(mz[lit] / 1.5) + np.floor((my[lit] + 8) / 0.9)) % 3 == 0)[..., None], violet, blue)
        f2, t2 = sample(cx, 46.0, 10.8)
        paint(f2, t2, lit)
    return np.clip(out, 0, 1)


if not LITE or not B.has('wall_window_glass'):
    img = W.srgb(tex_glass()[::-1])   # (Blender's rows: bottom up)
else:
    img = None
kit = A.begin()
kit._tex.clear()
scene = bpy.context.scene
m = B.mats(kit)
if img is not None:
    W.save_jpg('wall_window_glass', np.asarray(img, np.float32))
glass = B.material('City5BossWallWindowPanel', base='wall_window_glass', orm=(1.0, 0.35, 0.0), emission='wall_window_glass', strength=1.15, vcol=False)

s = bmesh.new()
g = bmesh.new()
ul = g.loops.layers.uv.new('UVMap')
W.frame(s, WALL_X)
n = 10 if LITE else 14
outer = W.arch(W.ARCH_W, W.ARCH_SPRING, n)
inner = W.arch(LW, LSPRING, n)
# The wall round the lancet: from the bay's arch and jambs in to the lancet's edge.
ob = [(-W.ARCH_W, 0.0), *outer, (W.ARCH_W, 0.0)]
ib = [(-LW, SILL), *inner, (LW, SILL)]
for (a, b_), (c, d) in zip(zip(ob, ob[1:]), zip(ib, ib[1:])):
    W.quad(s, (WALL_X, *a), (WALL_X, *b_), (WALL_X, *d), (WALL_X, *c), W.DARK)
W.quad(s, (WALL_X, -W.ARCH_W, 0.0), (WALL_X, -LW, SILL), (WALL_X, LW, SILL), (WALL_X, W.ARCH_W, 0.0), W.DARK)
# Its reveal, back to the glass, and the moulding round it.
for a, b_ in zip(ib, ib[1:]):
    W.quad(s, (WALL_X, *a), (WALL_X, *b_), (GLASS_X, *b_), (GLASS_X, *a), W.GOTHIC, toward=(GLASS_X, 0.0, 25.0))
W.quad(s, (WALL_X, -LW, SILL), (WALL_X, LW, SILL), (GLASS_X, LW, SILL), (GLASS_X, -LW, SILL), W.GOTHIC, toward=(GLASS_X, 0.0, 25.0))
rim_o = W.arch(LW, LSPRING, n, off=0.8)
W.rib(s, inner, rim_o, WALL_X - 0.8, WALL_X, W.GOTHIC, spring=LSPRING)
for sgn in (-1, 1):
    W.box(s, WALL_X - 0.8, WALL_X, min(sgn * LW, sgn * (LW + 0.8)), max(sgn * LW, sgn * (LW + 0.8)), SILL - 0.8, LSPRING, W.GOTHIC)
W.box(s, WALL_X - 1.1, WALL_X + 0.2, -LW - 1.0, LW + 1.0, SILL - 1.1, SILL, W.GOTHIC)   # the sill

# The mullions: real, so the three lights hold at the pixel. Dark iron-and-stone, a little in front of the glass.
BAR = 0.34
top_at = LSPRING + math.sqrt((W.ARCH_R * LW) ** 2 - (MULL + (W.ARCH_R - 1) * LW) ** 2)
for y in (-MULL, MULL):
    W.box(s, GLASS_X - 0.7, GLASS_X + 0.05, y - BAR, y + BAR, SILL, top_at, W.IRON)
W.box(s, GLASS_X - 0.7, GLASS_X + 0.05, -BAR * 0.8, BAR * 0.8, 34.6, 47.9, W.IRON)
ca = W.arch(MULL, 30.0, 8 if LITE else 12)
W.rib(s, W.arch(MULL, 30.0, 8 if LITE else 12, off=-0.35), W.arch(MULL, 30.0, 8 if LITE else 12, off=0.25), GLASS_X - 0.7, GLASS_X + 0.05, W.IRON, spring=30.0)
if not LITE:
    # Saddle bars across the side lights: dark, thin, every 7.5 m.
    for z in np.arange(10.5, 40.0, 7.5):
        for sgn in (-1, 1):
            W.box(s, GLASS_X - 0.34, GLASS_X + 0.04, min(sgn * MULL, sgn * LW), max(sgn * MULL, sgn * LW), z - 0.13, z + 0.13, W.IRON)

# The glass: strips under the arch's points, flat UVs so its picture's true. (The picture's left is the rider's left: +y.)


def gl_face(pts):
    # Facing the room: going round so its normal's -x.
    vs = [g.verts.new((GLASS_X, y, z)) for y, z in pts]
    f = g.faces.new(vs)
    f.material_index = 0
    for lp, (y, z) in zip(f.loops, pts):
        lp[ul].uv = (0.5 - y / (2 * LW), (z - SILL) / (48.0 - SILL))
    return f


for (ya, za), (yb, zb) in zip(inner, inner[1:]):
    p = [(ya, SILL), (ya, za), (yb, zb), (yb, SILL)]   # y rising, z up: with x into the wall, this winding faces -x
    gl_face(p)
W.pier_lamp(g)
for f in g.faces:
    if len(f.verts) == 4 and min(v.co.z for v in f.verts) > 46.0 and max(v.co.y for v in f.verts) < -W.W + 1.0:
        f.material_index = 1
W.bend(s)
W.bend(g)
stone_slots = W.stone_slots(kit)
me = kit.mesh_from(NAME + '_stone', s, stone_slots, recalc=False)
stone = A.obj(me)
W.smart_uv(stone)
gme = kit.mesh_from(NAME + '_glow', g, [glass, m['strip_cold']], recalc=False)
glow = A.obj(gme)

W.cycles(256 if not LITE else 96)
extra = W.neighbours(2)
W.room(scene)
pr = glass.node_tree.nodes['Principled BSDF']
pr.inputs['Emission Strength'].default_value *= GLASS_BOOST
tag = NAME + ('_lite' if LITE else '')
W.atlas(tag, stone, 512 if LITE else 1024, exposure=1.4)
for o in extra:
    bpy.data.objects.remove(o)
for o in list(scene.objects):
    if o.type == 'LIGHT':
        bpy.data.objects.remove(o)
pr.inputs['Emission Strength'].default_value /= GLASS_BOOST
scene.render.engine = 'BLENDER_EEVEE'
stone.data.materials.clear()
stone.data.materials.append(W.lit_stone('WindowStone' + ('Lite' if LITE else ''), tag))
for p in stone.data.polygons:
    p.material_index = 0
AMB = (0.014, 0.018, 0.032)
tris = W.finish(kit, NAME, 2500, eye=W.pt(-10.0, -30.0, 1.45), look_at=W.pt(4.0, 0.0, 26.0), fov=70.0, ambient=AMB)
print('TRIS', tris, 'STONE', kit.tris(stone.data), 'GLOW', kit.tris(glow.data))
if not LITE:
    frames = []
    for i, (y, x) in enumerate(((0.0, -62.0), (-38.0, -50.0), (38.0, -50.0))):
        name = f'{NAME}-turn{i}'
        A.still(name, eye=W.pt(x, y, 24.0), look_at=W.pt(4.0, 0.0, 28.0), fov=50.0, ambient=AMB)
        frames.append(os.path.join(A.STILLS, name + '.png'))
    subprocess.run(['/opt/homebrew/bin/magick', 'montage', *frames, '-tile', '3x1', '-geometry', '640x360+2+2', '-background', 'black', os.path.join(A.STILLS, NAME + '-turnaround.png')], check=False)
    A.still(NAME + '-approval', eye=W.pt(-16.0, -30.0, 1.45), look_at=W.pt(4.0, 0.0, 26.0), fov=75.0, ambient=AMB)
