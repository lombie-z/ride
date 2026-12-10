"""The reliquary's parts, shared by reliquary.py and reliquary_wreck.py: one builder for every panel, so what falls off him is what lies in the wreck.

Blender z up, +X his forward, the niche at his back (-X), +Y to the left of someone chasing him. Origin on the road under his middle. Sizes from concept-boss-reliquary-sheet at 42.5 px/m,
held to ASSETS.md's 10 x 8 x 22, niche floor 8, opening 4.6 x 6.5, halo r 4.4 at 19.5. The light's baked with Cycles into one atlas (base and emission), the glows use _bossmats'.
"""
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import _bossmats as B  # noqa: E402

SLOTS = ('iron', 'plate', 'frame', 'stone', 'dark', 'hazard', 'tread', 'cable', 'cable_red', 'cable_rust', 'chrome', 'wax', 'tar',
         'flame', 'flame_hot', 'flood', 'red', 'red_hot', 'arc', 'arc_hot', 'visor', 'bone', 'sinew', 'helmet')
I = {k: i for i, k in enumerate(SLOTS)}
GLOWS = {'flame': 'candle_flame', 'flame_hot': 'candle_flame', 'flood': 'floodlight', 'red': 'alarm_red', 'red_hot': 'alarm_red_hot', 'arc': 'halo', 'arc_hot': 'arc_hot', 'visor': 'visor'}
TEX_DIR = os.path.abspath(os.path.join(HERE, '..', 'tex'))

WARM = (1.0, 0.56, 0.22)
REAR, FRONT, LEFT, RIGHT = -90.0, 90.0, 180.0, 0.0  # Turn that faces a panel (built facing -y, x to its viewer's right) out of that side.


def turn(deg, x=0.0, y=0.0, z=0.0):
    return Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.radians(deg), 4, 'Z')


class G:
    """A bmesh with the shapes the machine's made of. Light points go with the geometry when it's merged into another."""

    def __init__(self):
        self.bm = bmesh.new()
        self.lights = []

    def free(self):
        self.bm.free()

    def add(self, other, m=None):
        me = bpy.data.meshes.new('tmp')
        other.bm.to_mesh(me)
        if m is not None:
            me.transform(m)
        self.bm.from_mesh(me)
        bpy.data.meshes.remove(me)
        for p, c, e in other.lights:
            self.lights.append(((m @ Vector(p)) if m is not None else Vector(p), c, e))

    def _face(self, vs, m, smooth=False):
        f = self.bm.faces.new(vs)
        f.material_index = I[m]
        f.smooth = smooth
        return f

    def light(self, p, c=WARM, e=20.0):
        self.lights.append((Vector(p), c, e))

    def box(self, c, s, m, rot=None):
        c = Vector(c)
        hx, hy, hz = s[0] / 2, s[1] / 2, s[2] / 2
        cs = [(-hx, -hy, -hz), (hx, -hy, -hz), (hx, hy, -hz), (-hx, hy, -hz), (-hx, -hy, hz), (hx, -hy, hz), (hx, hy, hz), (-hx, hy, hz)]
        vs = [self.bm.verts.new(c + (rot @ Vector(p) if rot else Vector(p))) for p in cs]
        for q in ((3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
            self._face([vs[i] for i in q], m)

    def beam(self, a, b, w, h, m):
        """A square bar from a to b."""
        a, b = Vector(a), Vector(b)
        d = b - a
        rot = d.normalized().to_track_quat('Z', 'Y').to_matrix()
        self.box((a + b) / 2, (w, h, d.length), m, rot)

    def prism(self, pts, y0, y1, m):
        """A polygon in (x, z), from y0 to y1."""
        a = [self.bm.verts.new((x, y0, z)) for x, z in pts]
        b = [self.bm.verts.new((x, y1, z)) for x, z in pts]
        self._face(a, m)
        self._face(b[::-1], m)
        n = len(pts)
        for i in range(n):
            j = (i + 1) % n
            self._face((a[i], b[i], b[j], a[j]), m)

    def slab(self, corners, t, m):
        """Four corners (world), thickened along their normal."""
        cs = [Vector(c) for c in corners]
        n = (cs[1] - cs[0]).cross(cs[2] - cs[0]).normalized() * t
        a = [self.bm.verts.new(c) for c in cs]
        b = [self.bm.verts.new(c + n) for c in cs]
        self._face(a, m)
        self._face(b[::-1], m)
        for i in range(len(cs)):
            j = (i + 1) % len(cs)
            self._face((a[i], b[i], b[j], a[j]), m)

    def ring(self, outer, inner, y0, y1, m):
        """A frame between two outlines with the same count, closed, from y0 (its face) back to y1."""
        n = len(outer)
        o0 = [self.bm.verts.new((x, y0, z)) for x, z in outer]
        i0 = [self.bm.verts.new((x, y0, z)) for x, z in inner]
        o1 = [self.bm.verts.new((x, y1, z)) for x, z in outer]
        i1 = [self.bm.verts.new((x, y1, z)) for x, z in inner]
        for k in range(n):
            q = (k + 1) % n
            self._face((o0[k], o0[q], i0[q], i0[k]), m)
            self._face((o1[k], o0[k], o0[q], o1[q]), m)
            self._face((i0[k], i0[q], i1[q], i1[k]), m)
            self._face((o1[q], o1[k], i1[k], i1[q]), m)

    def cyl(self, a, b, r0, r1=None, sides=8, m='iron', smooth=True, caps=True):
        a, b = Vector(a), Vector(b)
        r1 = r0 if r1 is None else r1
        q = (b - a).normalized().to_track_quat('Z', 'Y').to_matrix()
        ra = [self.bm.verts.new(a + q @ Vector((r0 * math.cos(2 * math.pi * i / sides), r0 * math.sin(2 * math.pi * i / sides), 0))) for i in range(sides)]
        rb = [self.bm.verts.new(b + q @ Vector((r1 * math.cos(2 * math.pi * i / sides), r1 * math.sin(2 * math.pi * i / sides), 0))) for i in range(sides)]
        for i in range(sides):
            j = (i + 1) % sides
            self._face((ra[i], ra[j], rb[j], rb[i]), m, smooth)
        if caps:
            self._face(ra[::-1], m)
            self._face(rb, m)

    def spindle(self, p, r, h, m, sides=4):
        """A flame: narrow foot, widest a third up, a point."""
        p = Vector(p)
        foot = self.bm.verts.new(p)
        top = self.bm.verts.new(p + Vector((0, 0, h)))
        ring = [self.bm.verts.new(p + Vector((r * math.cos(2 * math.pi * i / sides + 0.4), r * math.sin(2 * math.pi * i / sides + 0.4), h * 0.34))) for i in range(sides)]
        for i in range(sides):
            j = (i + 1) % sides
            self._face((foot, ring[j], ring[i]), m, True)
            self._face((top, ring[i], ring[j]), m, True)

    def spike(self, p, r, l, m, up=False):
        """A drip or a finial: four-sided, to a point below it (or above)."""
        p = Vector(p)
        tip = self.bm.verts.new(p + Vector((0, 0, l if up else -l)))
        ring = [self.bm.verts.new(p + Vector((r * math.cos(2 * math.pi * i / 4 + 0.78), r * math.sin(2 * math.pi * i / 4 + 0.78), 0))) for i in range(4)]
        for i in range(4):
            j = (i + 1) % 4
            self._face((tip, ring[i], ring[j]), m, True)

    def rivet(self, p, n=(0, -1, 0), r=0.055, m='plate'):
        p = Vector(p)
        n = Vector(n)
        q = n.to_track_quat('Z', 'Y').to_matrix()
        tip = self.bm.verts.new(p + n * r * 0.7)
        ring = [self.bm.verts.new(p + q @ Vector((r * math.cos(2 * math.pi * i / 6), r * math.sin(2 * math.pi * i / 6), 0))) for i in range(6)]
        for i in range(6):
            self._face((tip, ring[i], ring[(i + 1) % 6]), m, True)

    def tube(self, pts, r, m='cable', sides=5, seg=4, end_r=None):
        """A Catmull-Rom hose through pts."""
        pts = [Vector(p) for p in pts]
        ctrl = [pts[0] * 2 - pts[1]] + pts + [pts[-1] * 2 - pts[-2]]
        path = []
        for i in range(1, len(ctrl) - 2):
            p0, p1, p2, p3 = ctrl[i - 1:i + 3]
            for k in range(seg):
                t = k / seg
                path.append(0.5 * ((2 * p1) + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (3 * p1 - p0 - 3 * p2 + p3) * t * t * t))
        path.append(pts[-1])
        up = Vector((0.13, 0.37, 0.92))
        rings = []
        n = len(path)
        for i, p in enumerate(path):
            t = (path[min(i + 1, n - 1)] - path[max(i - 1, 0)]).normalized()
            side = t.cross(up)
            if side.length < 1e-4:
                side = t.cross(Vector((1, 0, 0)))
            side.normalize()
            up = side.cross(t).normalized()
            rr = r if end_r is None else r + (end_r - r) * i / (n - 1)
            rings.append([self.bm.verts.new(p + (side * math.cos(2 * math.pi * k / sides) + up * math.sin(2 * math.pi * k / sides)) * rr) for k in range(sides)])
        for a, b in zip(rings, rings[1:]):
            for k in range(sides):
                j = (k + 1) % sides
                self._face((a[k], a[j], b[j], b[k]), m, True)
        self._face(rings[0][::-1], m)
        self._face(rings[-1], m)

    def lathe_y(self, prof, seg, m, c=(0, 0, 0), caps=True, smooth=False):
        """Rings round the Y axis through c: prof is (radius, y) pairs."""
        c = Vector(c)
        rings = [[self.bm.verts.new(c + Vector((r * math.cos(2 * math.pi * i / seg), y, r * math.sin(2 * math.pi * i / seg)))) for i in range(seg)] for r, y in prof]
        for a, b in zip(rings, rings[1:]):
            for i in range(seg):
                j = (i + 1) % seg
                self._face((a[i], a[j], b[j], b[i]), m, smooth)
        if caps:
            if prof[0][0] > 0:
                self._face(rings[0], m)
            if prof[-1][0] > 0:
                self._face(rings[-1][::-1], m)

    def to_mesh(self, name):
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces[:])
        self.bm.normal_update()
        me = bpy.data.meshes.new(name)
        self.bm.to_mesh(me)
        return me


# --- Outlines --------------------------------------------------------------------------------------------------------------------------------------------------------
def arch_pts(w, spring, tip, n=5, z0=0.0):
    """A two-centred pointed arch, closed along its foot: (x, z), from the foot on the left, over, to the foot on the right."""
    h = w / 2
    t = tip - spring
    c = (t * t - h * h) / w
    R = c + w / 2
    end = math.atan2(t, -c)
    left = [(-h, z0), (-h, z0 + spring)]
    for i in range(1, n):
        a = math.pi + (end - math.pi) * i / n
        left.append((c + R * math.cos(a), z0 + spring + R * math.sin(a)))
    left.append((0.0, z0 + tip))
    right = [(-x, z) for x, z in left[-2::-1]]
    return left + right


def gable_pts(w, spring, tip, n=5, z0=0.0):
    """The same count as arch_pts, the same order, with straight sides to the tip: the gable over an arch."""
    h = w / 2
    left = [(-h, z0), (-h, z0 + spring)]
    for i in range(1, n):
        f = i / n
        left.append((-h * (1 - f), z0 + spring + (tip - spring) * f))
    left.append((0.0, z0 + tip))
    right = [(-x, z) for x, z in left[-2::-1]]
    return left + right


# --- The saint ------------------------------------------------------------------------------------------------------------------------------------------------------
def saint(g, W, H, seed=0, m='stone'):
    """Hooded, hands together, in low relief on the plane y = 0, bulging to -y. Foot at z = 0. From the sheet: a tall teardrop of cloth, a dark hood mouth, pale face, narrow shoulders."""
    rng = random.Random(seed)
    # z, half-width, depth, as fractions of W, H
    st = [(0.0, 0.39, 0.2), (0.16, 0.4, 0.23), (0.34, 0.42, 0.27), (0.5, 0.45, 0.31), (0.6, 0.46, 0.33), (0.67, 0.44, 0.33), (0.73, 0.38, 0.31), (0.79, 0.33, 0.33), (0.85, 0.3, 0.34), (0.91, 0.26, 0.31), (0.96, 0.17, 0.24), (0.99, 0.07, 0.12), (1.0, 0.01, 0.03)]
    n = 12
    ph = rng.uniform(0, 3)
    rows = []
    for zf, hw, dp in st:
        row = []
        for i in range(n + 1):
            u = -1 + 2 * i / n
            d = dp * W * math.sqrt(max(0.0, 1 - u * u)) ** 0.8
            if zf < 0.6:  # the robe's folds, deeper at the foot
                d += 0.07 * W * (1 - zf / 0.75) * math.sin(u * 7.5 + ph + zf * 2.0) * (1 - abs(u) * 0.5)
            if 0.74 < zf < 0.93:  # the hood's mouth
                d -= 0.2 * W * math.exp(-((u / 0.5) ** 2)) * math.sin((zf - 0.74) / 0.19 * math.pi)
            row.append(g.bm.verts.new((u * hw * W, -d, zf * H)))
        rows.append(row)
    for k, (a, b) in enumerate(zip(rows, rows[1:])):
        for i in range(n):
            g._face((a[i], a[i + 1], b[i + 1], b[i]), m, True)
        g._face((b[0], b[n], a[n], a[0]), m)   # (Its flat back: closed, so its normals can be told.)
    g._face(rows[0], m)
    g._face(rows[-1][::-1], m)
    # The hood's mouth: a dark oval sunk in the cloth, its rim standing proud of it.
    fz, fw, fh = 0.835 * H, 0.12 * W, 0.078 * H
    ox, oz = 0.165 * W, 0.098 * H
    oval = [(ox * math.cos(2 * math.pi * i / 10), oz * math.sin(2 * math.pi * i / 10)) for i in range(10)]
    centre = g.bm.verts.new((0, -0.205 * W, fz))
    ovs = [g.bm.verts.new((x, -0.25 * W, fz + z)) for x, z in oval]
    for i in range(10):
        g._face((centre, ovs[i], ovs[(i + 1) % 10]), 'dark', True)
    # (A close under it: the rim's a tube, over the head and down to the shoulders.)
    g.tube([(-0.26 * W, -0.27 * W, 0.72 * H), (-0.2 * W, -0.28 * W, fz - 0.02 * H), (-0.12 * W, -0.29 * W, fz + 0.08 * H), (0, -0.3 * W, fz + 0.1 * H), (0.12 * W, -0.29 * W, fz + 0.08 * H), (0.2 * W, -0.28 * W, fz - 0.02 * H), (0.26 * W, -0.27 * W, 0.72 * H)], 0.03 * W, m, 5, 2)
    y0 = -0.21 * W
    rings = []
    for j in range(5):
        v = -1 + 2 * j / 4
        k = math.sqrt(max(0.02, 1 - v * v))
        rings.append([g.bm.verts.new((fw * k * math.cos(math.pi * i / 4), y0 - 0.09 * W * k * math.sin(math.pi * i / 4), fz + v * fh)) for i in range(5)])
    for a, b in zip(rings, rings[1:]):
        for i in range(4):
            g._face((a[i], a[i + 1], b[i + 1], b[i]), m, True)
        g._face((b[0], b[4], a[4], a[0]), m)
    g._face(rings[0], m)
    g._face(rings[-1][::-1], m)
    # Forearms from the elbows to hands together on the chest, the hands pointing up.
    hy = -0.36 * W
    for o in (-1, 1):
        g.tube([(o * 0.33 * W, -0.22 * W, 0.55 * H), (o * 0.2 * W, -0.32 * W, 0.49 * H), (o * 0.05 * W, hy - 0.02 * W, 0.53 * H)], 0.05 * W, m, 5, 2, end_r=0.042 * W)
        g.beam((o * 0.018 * W, hy - 0.05 * W, 0.515 * H), (o * 0.006 * W, hy - 0.05 * W, 0.665 * H), 0.05 * W, 0.08 * W, m)


# --- Candles, wax ---------------------------------------------------------------------------------------------------------------------------------------------------
CANDLE_KEEP, FLAME_KEEP = 1.0, 1.0   # The wreck keeps a few of the candles, burnt down, and fewer of the flames.
_keep = random.Random(77)


def candle(g, x, y, z, r, h, hot=False):
    if _keep.random() > CANDLE_KEEP:
        return
    if CANDLE_KEEP < 1.0:
        h *= _keep.uniform(0.35, 0.8)
    g.cyl((x, y, z), (x, y, z + h), r, r * 0.92, 6, 'wax', True, True)
    # Flames big enough to hit a block of the pixel at 32 m in a row, with what's round them.
    if _keep.random() < FLAME_KEEP:
        g.spindle((x, y, z + h + 0.01), r * 0.64, 0.2 + r * 0.7, 'flame_hot' if hot else 'flame', 4)


def candle_row(g, x0, x1, y, z, rng, tall=1.25, short=0.42, peak=None, step=0.37, r=(0.11, 0.15), rows=2, light=True, energy=15.0):
    """A row along x at depth y: tall in its middle (or at peak), short at its ends, two staggered ranks. As the sheet: a heap of them rather than a line."""
    pk = (x0 + x1) / 2 if peak is None else peak
    span = max(abs(x1 - pk), abs(x0 - pk), 0.01)
    for k in range(rows):
        x = x0 + (step / 2 if k else 0.0)
        while x <= x1:
            f = 1 - abs(x - pk) / span
            h = (short + (tall - short) * f ** 1.3) * rng.uniform(0.72, 1.08) * (0.72 if k == 0 else 1.0)
            candle(g, x + rng.uniform(-0.03, 0.03), y + (0.0 if k == 0 else 0.26) + rng.uniform(-0.03, 0.03), z, rng.uniform(*r), h, hot=rng.random() < 0.3)
            x += step * rng.uniform(0.9, 1.12)
    if light and FLAME_KEEP >= 1.0:
        n = max(1, round((x1 - x0) / 1.1))
        for i in range(n):
            g.light(((x0 + (x1 - x0) * (i + 0.5) / n), y - 0.9, z + tall * 0.9 + 0.2), WARM, energy)


def wax_curtain(g, x0, x1, y, z, rng, drop=0.55, m='wax'):
    """Melted wax over a ledge's lip: a skin, and rounded fingers of uneven length hanging from it. On the plane y."""
    x = x0
    skin = rng.uniform(0.06, 0.12)
    top, low = [g.bm.verts.new((x0, y, z + 0.04))], [g.bm.verts.new((x0, y, z - skin))]

    def step(px, d):
        top.append(g.bm.verts.new((px, y, z + 0.04)))
        low.append(g.bm.verts.new((px, y - 0.012, z - d)))
        g._face((top[-2], top[-1], low[-1], low[-2]), m, True)

    while x < x1 - 0.1:
        gap = rng.uniform(0.04, 0.24)
        w = rng.uniform(0.05, 0.11)
        d = drop * rng.choice((0.35, 0.5, 0.7, 1.0, 1.45)) * rng.uniform(0.8, 1.2)
        x = min(x + gap, x1)
        step(x, skin * rng.uniform(0.8, 1.3))
        x = min(x + w * 0.15, x1)
        step(x, d * 0.86)
        x = min(x + w * 0.35, x1)
        step(x, d)
        x = min(x + w * 0.35, x1)
        step(x, d * 0.97)
        x = min(x + w * 0.15, x1)
        step(x, d * 0.8)
    if x < x1:
        step(x1, skin)


def ledge(g, x0, x1, y_out, y_in, z, rng, thick=0.24, drop=0.6, tar=True, curtain=True, dense=1.0):
    """A tray: iron under a skin of wax, its lip hung with wax and tar. Its top is at z, its lip at y_out."""
    g.box(((x0 + x1) / 2, (y_out + y_in) / 2, z - thick / 2), (x1 - x0, y_in - y_out, thick), 'plate')
    g.box(((x0 + x1) / 2, (y_out + y_in) / 2, z + 0.015), (x1 - x0 - 0.02, y_in - y_out - 0.02, 0.03), 'wax')
    if curtain:
        wax_curtain(g, x0, x1, y_out - 0.015, z, rng, drop)
    n = int((x1 - x0) * 3.2 * dense)
    for _ in range(n):
        x = rng.uniform(x0, x1)
        g.spike((x, y_out - 0.01, z - thick * 0.5), rng.uniform(0.025, 0.045), rng.uniform(0.25, drop * 1.7), 'wax')
    if tar:
        for _ in range(int(n * 0.45)):
            g.spike((rng.uniform(x0, x1), y_out + 0.05, z - thick), rng.uniform(0.03, 0.05), rng.uniform(0.4, drop * 2.8), 'tar')


# --- A shrine panel ---------------------------------------------------------------------------------------------------------------------------------------------------
def saint_panel(w, spring, tip, rng, seed=0, depth=0.55, shelf=None, finials=True):
    """A gabled frame round a recess with a saint in it. Facing -y, x across, foot at z = 0. shelf: the candles on a tray at its foot, its width. Gable's top at tip + 0.55."""
    g = G()
    inner = arch_pts(w, spring, tip)
    outer = gable_pts(w + 0.54, spring, tip + 0.55)
    g.prism(outer, 0.06, depth, 'iron')
    g.prism(inner, 0.0, 0.06, 'dark')
    g.ring(outer, inner, -0.34, 0.06, 'frame')
    # A second, thin moulding on the gable's face: reads as a lit edge.
    mid = gable_pts(w + 0.22, spring, tip + 0.2)
    g.ring(outer, mid, -0.42, -0.3, 'plate')
    g.box((0, -0.22, 0.09), (w + 0.7, 0.62, 0.18), 'frame')
    # Pilasters, each side: a plain pier and its rivets.
    for o in (-1, 1):
        g.box((o * (w / 2 + 0.2), -0.42, spring * 0.5), (0.2, 0.14, spring), 'plate')
        for i in range(int(spring / 0.55)):
            g.rivet((o * (w / 2 + 0.2), -0.49, 0.3 + i * 0.55), r=0.05)
        if finials:
            g.spike((o * (w / 2 + 0.27), -0.2, spring + 0.02), 0.13, 0.55, 'plate', up=True)
    if finials:
        g.spike((0, -0.2, tip + 0.5), 0.13, 0.75, 'plate', up=True)
    saint(g, w * 0.8, (spring + (tip - spring) * 0.76), seed)
    if shelf:
        sx = shelf / 2
        ledge(g, -sx, sx, -0.98, -0.1, 0.0, rng, drop=0.42)
        candle_row(g, -sx + 0.08, sx - 0.08, -0.74, 0.03, rng)
    return g


def flood_lamp(side):
    """A floodlight on a bracket, tipped down and out, face to the rear. Built where it goes."""
    g = G()
    c = Vector((-3.55, side * 5.1, 16.4))
    q = Matrix.Rotation(math.radians(side * 22), 3, 'Z') @ Matrix.Rotation(math.radians(-14), 3, 'Y')
    g.box(c, (0.34, 1.2, 0.96), 'plate', q)
    g.box(c + q @ Vector((-0.2, 0, 0)), (0.06, 1.0, 0.76), 'flood', q)
    for o in (-1, 1):
        g.box(c + q @ Vector((-0.22, 0, o * 0.5)), (0.12, 1.26, 0.09), 'iron', q)
        g.box(c + q @ Vector((-0.22, o * 0.62, 0)), (0.12, 0.09, 1.06), 'iron', q)
    g.beam(c + q @ Vector((0.16, 0, 0)), (-2.9, side * 4.1, 16.6), 0.2, 0.2, 'iron')
    g.beam((-2.9, side * 4.1, 15.7), (-3.2, side * 4.85, 16.1), 0.13, 0.13, 'iron')
    return g


def beacon(c, r=0.3, h=0.62, post=0.0):
    """A red alarm lamp: an iron foot, a hot dome in a ring, on a post of that height under it."""
    g = G()
    c = Vector(c)
    if post:
        g.cyl(c - Vector((0, 0, post)), c, 0.19, 0.17, 8, 'iron')
        for f in (0.2, 0.55, 0.85):
            g.cyl(c - Vector((0, 0, post * (1 - f))), c - Vector((0, 0, post * (1 - f) - 0.12)), 0.25, 0.25, 8, 'plate')
    g.cyl(c, c + Vector((0, 0, 0.12)), r * 1.1, r * 1.1, 8, 'plate')
    g.cyl(c + Vector((0, 0, 0.12)), c + Vector((0, 0, 0.12 + h)), r, r * 0.8, 8, 'red')
    g.cyl(c + Vector((0, 0, 0.2)), c + Vector((0, 0, 0.12 + h * 0.85)), r * 0.62, r * 0.42, 6, 'red_hot')
    g.cyl(c + Vector((0, 0, 0.12 + h)), c + Vector((0, 0, 0.18 + h)), r * 0.86, r * 0.5, 8, 'plate')
    g.light(c + Vector((0, 0, 0.5)), (1.0, 0.03, 0.02), 6.0)
    return g


def vent(g, x, y, z, w, h, side=-1):
    """A red-lit grille in a rear or front face, at plane x, louvres over the glow."""
    g.box((x, y, z), (0.14, w + 0.26, h + 0.26), 'iron')
    g.box((x + side * 0.08, y, z), (0.04, w, h), 'red')
    n = 7
    for i in range(n):
        g.box((x + side * 0.14, y, z - h / 2 + (i + 0.5) * h / n), (0.08, w, h / n * 0.46), 'plate')
    g.light((x + side * 0.8, y, z), (1.0, 0.04, 0.02), 5.0)


# --- Things that turn -------------------------------------------------------------------------------------------------------------------------------------------------
WHEEL_R, WHEEL_W = 2.95, 2.2
HUB = Vector((-1.4, 0.0, WHEEL_R))
TRACK_Y, TRACK_W, TRACK_R = 3.3, 2.05, 1.3
TRACK_REAR, TRACK_FRONT = 0.1, 2.6
LINKS = 36


def big_wheel():
    """About its own centre, Y its axle. As the sheet's side view: steel-shod rim, a deep ring, spokes, a boss."""
    g = G()
    R, w = WHEEL_R, WHEEL_W
    g.lathe_y([(R - 0.16, -w / 2), (R - 0.16, w / 2)], 36, 'iron', caps=False)
    for o in (-1, 1):
        g.lathe_y([(R - 0.1, o * w / 2), (R - 0.72, o * (w / 2 - 0.02)), (R - 0.9, o * (w / 2 - 0.16)), (R - 1.0, o * (w / 2 - 0.28)), (0.62, o * (w / 2 - 0.34)), (0.62, o * (w / 2 + 0.05)), (0.3, o * (w / 2 + 0.2)), (0.0, o * (w / 2 + 0.2))], 24, 'plate', caps=False)
        for i in range(10):
            a = 2 * math.pi * i / 10
            ca, sa = math.cos(a), math.sin(a)
            g.beam((0.55 * ca, o * (w / 2 - 0.22), 0.55 * sa), ((R - 0.95) * ca, o * (w / 2 - 0.15), (R - 0.95) * sa), 0.24, 0.18, 'frame')
        for i in range(20):
            a = 2 * math.pi * (i + 0.5) / 20
            g.rivet(((R - 0.44) * math.cos(a), o * (w / 2 + 0.0), (R - 0.44) * math.sin(a)), (0, o, 0), 0.08, 'frame')
    # The shoe: staggered plates round the rim, like the sheet's stacked tread.
    n = 28
    for i in range(n):
        a = 2 * math.pi * i / n
        rot = Matrix.Rotation(-a, 3, 'Y')
        rr = R - 0.1
        c = Vector((rr * math.cos(a), 0, rr * math.sin(a)))
        off = 0.26 if i % 2 else -0.26
        g.box(c + Vector((0, off, 0)), (0.2, w * 0.72, 0.58), 'tread', rot)
        g.box(c + Vector((0, -off * 3.1, 0)) * 1.0, (0.13, w * 0.2, 0.5), 'tread', rot)
    return g


def sprocket(r=TRACK_R - 0.3):
    """A track's end wheel, about its centre, Y its axle: outer face to +Y."""
    g = G()
    w = TRACK_W * 0.8
    g.lathe_y([(r, -w / 2), (r, w / 2), (r - 0.12, w / 2 + 0.06), (r * 0.5, w / 2 + 0.03), (r * 0.42, w / 2 + 0.16), (0, w / 2 + 0.16)], 16, 'plate')
    g.lathe_y([(r * 0.82, w / 2 + 0.01), (r * 0.82, w / 2 + 0.07)], 16, 'iron', caps=False)
    for o in (-1, 1):
        g.lathe_y([(r * 0.82, o * (w / 2)), (r * 0.6, o * (w / 2))], 16, 'iron', caps=False)
    for i in range(6):
        a = 2 * math.pi * i / 6
        g.cyl((r * 0.68 * math.cos(a), w / 2 + 0.02, r * 0.68 * math.sin(a)), (r * 0.68 * math.cos(a), w / 2 + 0.1, r * 0.68 * math.sin(a)), r * 0.11, r * 0.11, 6, 'iron')
        g.rivet((r * 0.38 * math.cos(a + 0.5), w / 2 + 0.1, r * 0.38 * math.sin(a + 0.5)), (0, 1, 0), 0.06, 'frame')
    return g


def track_point(s, xa=TRACK_REAR, xb=TRACK_FRONT, R=TRACK_R):
    """A stadium, the way the belt runs when he goes forward (+X): back along the road, up round the rear, forward over the top, down round the front. (x, z), tangent."""
    straight = xb - xa
    arc = math.pi * R
    total = 2 * straight + 2 * arc
    s = s % total
    if s < straight:
        return Vector((xb - s, 0, 0)), Vector((-1, 0, 0)), Vector((0, 0, -1))
    s -= straight
    if s < arc:
        a = s / R
        return Vector((xa - R * math.sin(a), 0, R - R * math.cos(a))), Vector((-math.cos(a), 0, math.sin(a))), Vector((-math.sin(a), 0, -math.cos(a)))
    s -= arc
    if s < straight:
        return Vector((xa + s, 0, 2 * R)), Vector((1, 0, 0)), Vector((0, 0, 1))
    s -= straight
    a = s / R
    return Vector((xb + R * math.sin(a), 0, R + R * math.cos(a))), Vector((math.cos(a), 0, -math.sin(a))), Vector((math.sin(a), 0, math.cos(a)))


def track_total():
    return 2 * (TRACK_FRONT - TRACK_REAR) + 2 * math.pi * TRACK_R


def belt_links(seat_y, links=LINKS):
    """The links' faces and the morph: each vertex of link k goes to the same vertex of link k + 1 as the key runs 0 to 1, so the belt runs for real, one pitch per loop, with no site code but one line.
    Returns (verts, faces, mat indices, next-position verts). The links are in the road's frame at y = seat_y, origin on the road under the track's middle."""
    total = track_total()
    pitch = total / links
    tl, tw = pitch * 0.86, TRACK_W
    # One link, in (along, across, out of the road) space: a shoe, a raised grouser bar, a guide horn inside.
    boxes = [((0.0, 0.0, 0.0), (tl, tw, 0.2), 'tread'), ((0.02, 0.0, -0.16), (tl * 0.34, tw * 0.94, 0.13), 'tread'), ((-pitch * 0.42, 0.0, 0.04), (pitch * 0.2, tw * 0.5, 0.13), 'iron')]
    verts, faces, mats = [], [], []
    per = 0
    for k in range(links):
        p, t, out = track_point(k * pitch)
        p = p + Vector((0, seat_y, 0)) - Vector((0, 0, 0))
        # Local axes: along t, across Y, normal out of the belt.
        base = len(verts)
        for c, s, m in boxes:
            b0 = len(verts)
            for sx, sy, sz in ((-1, -1, -1), (1, -1, -1), (1, 1, -1), (-1, 1, -1), (-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1)):
                la = c[0] + sx * s[0] / 2
                ac = c[1] + sy * s[1] / 2
                no = c[2] + sz * s[2] / 2
                # (no < 0: out toward the road, the grouser. The belt's centre line is 0.1 inside the stadium.)
                verts.append(p + t * la + Vector((0, ac, 0)) - out * (no - 0.12))
            for q in ((3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
                faces.append([b0 + i for i in q])
                mats.append(I[m])
        per = len(verts) - base
    nxt = [verts[(i + per) % len(verts)] for i in range(len(verts))]
    return verts, faces, mats, nxt


# --- The whole machine, in parts ---------------------------------------------------------------------------------------------------------------------------------------
def cable_colour(rng):
    r = rng.random()
    return 'cable_red' if r < 0.22 else 'cable_rust' if r < 0.32 else 'cable'


def parts(seed=3, lite=False):
    """Every part: {name: {'g': G, 'break': tier (0 stays), 'fly': outward (x, y, z)}}. Tier 1 goes first; tier 4 is what falls last on L2 at the wreck."""
    rng = random.Random(seed)
    out = {}

    def part(name, g, tier=0, fly=(0, 0, 1)):
        out[name] = {'g': g, 'break': tier, 'fly': fly}

    sd = lite and 4 or 5
    # --- Rear: the gabled saints either side of the niche, the big one over it.
    for side, sname in ((1, 'L'), (-1, 'R')):
        wy = side * 3.48
        x_lower, x_upper = -3.9, -3.62
        # (A rear panel's x runs to -Y, so a panel's own +x is on the machine's -Y.)
        g = G()
        g.add(saint_panel(1.5, 2.3, 3.28, rng, 10 + side), turn(REAR, x_lower, wy, 9.45))
        # The row on the deck in front of this panel, wide as the deck: the bottom row of light.
        row = G()
        ledge(row, -1.42, 1.5, -1.0, -0.05, 0.0, rng, drop=0.55)
        candle_row(row, -1.32, 1.4, -0.72, 0.03, rng, tall=0.98, short=0.42, peak=-side * 0.45 + 0.04, energy=15.0)
        g.add(row, turn(REAR, x_lower, wy, 9.3))
        part(f'Panel_RearLower{sname}', g, 3, (-1, side * 0.4, 0.2))

        g = G()
        g.add(saint_panel(1.62, 2.95, 4.28, rng, 20 + side), turn(REAR, x_upper, wy, 13.75))
        row = G()
        ledge(row, -1.22, 1.22, -1.0, -0.05, 0.0, rng, drop=0.5)
        candle_row(row, -1.12, 1.12, -0.74, 0.03, rng, tall=0.85, short=0.36, energy=13.0)
        g.add(row, turn(REAR, x_upper, wy, 13.55))
        part(f'Panel_RearUpper{sname}', g, 2, (-1, side * 0.5, 0.35))

        # --- Flanks: two saints stacked, a long row of candles the whole length of the deck.
        fy = side * 4.08
        fang = LEFT if side > 0 else RIGHT
        g = G()
        g.add(saint_panel(1.6, 2.3, 3.28, rng, 30 + side), turn(fang, -2.0, fy, 9.5))
        g.add(saint_panel(1.6, 2.7, 3.95, rng, 40 + side), turn(fang, -2.2, fy - side * 0.2, 13.65))
        row = G()
        ledge(row, -1.45, 1.45, -0.72, -0.05, 0.0, rng, drop=0.5)
        candle_row(row, -1.35, 1.35, -0.5, 0.03, rng, tall=0.85, short=0.38, rows=1, energy=10.0)
        g.add(row, turn(fang, -2.2, fy - side * 0.2, 13.5))
        part(f'Panel_Flank{sname}', g, 2, (0, side, 0.3))

        g = G()
        row = G()
        ledge(row, -4.0, 3.6, -1.0, -0.05, 0.0, rng, drop=0.62)
        candle_row(row, -3.85, 3.45, -0.74, 0.03, rng, tall=1.0, short=0.42, peak=side * -1.3, energy=14.0)
        g.add(row, turn(fang, -0.2, side * 4.12, 9.3))
        part(f'Panel_DeckRow{sname}', g, 1, (0, side, 0.1))

        # --- Hazard fairings, either side of the wheel at his back: the sheet's two.
        g = G()
        ty, tyo = side * 1.2, side * 2.45
        by, byo = side * 1.2, side * 3.15
        z_top, z_mid, z_bot = 8.0, 5.9, 5.0
        mid_o = tyo + (byo - tyo) * (z_top - z_mid) / (z_top - z_bot)
        x_top, x_bot = -3.2, -4.3
        x_mid = x_top + (x_bot - x_top) * (z_top - z_mid) / (z_top - z_bot)
        g.slab([(x_top, ty, z_top), (x_top, tyo, z_top), (x_mid, mid_o, z_mid), (x_mid, by, z_mid)], 0.14 * side, 'hazard')
        g.slab([(x_mid, by, z_mid), (x_mid, mid_o, z_mid), (x_bot, byo, z_bot), (x_bot, by, z_bot)], 0.14 * side, 'plate')
        for f in (0.1, 0.5, 0.9):
            yy = by + (byo - by) * f
            g.rivet((x_bot - 0.02, yy, z_bot + 0.2), (-1, 0, 0.3), 0.08)
            g.rivet((x_mid - 0.02, yy, z_mid - 0.15), (-1, 0, 0.3), 0.08)
        g.box((x_mid - 0.03, (by + mid_o) / 2, z_mid), (0.16, abs(mid_o - by) + 0.2, 0.14), 'frame')
        part(f'Panel_Fairing{sname}', g, 1, (-1, side * 0.5, -0.2))

        # --- Hazard plates on his front, either side of the wheel's arch.
        g = G()
        g.slab([(3.95, side * 1.35, 5.6), (3.95, side * 2.35, 5.6), (3.95, side * 2.35, 3.6), (3.95, side * 1.35, 3.6)], -0.12 * side, 'hazard')
        for z in (3.8, 5.4):
            for y in (1.5, 2.2):
                g.rivet((4.06, side * y, z), (1, 0, 0), 0.07)
        # And on his side, ahead of the wheel, as the sheet's side view.
        g.slab([(2.1, side * 4.42, 6.7), (3.35, side * 4.42, 6.7), (3.35, side * 4.42, 3.4), (2.1, side * 4.42, 3.4)], 0.12 * side, 'hazard')
        g.box((2.72, side * 4.02, 5.05), (1.1, 0.72, 3.2), 'iron')
        for z in (3.6, 6.3):
            for x in (2.2, 3.15):
                g.rivet((x, side * 4.55, z), (0, side, 0), 0.07)
        part(f'Panel_FrontHazard{sname}', g, 1, (1, side * 0.4, 0.1))

        # --- Front saints.
        g = G()
        g.add(saint_panel(1.6, 2.35, 3.45, rng, 50 + side), turn(FRONT, 2.15, side * 3.0, 10.6))
        g.add(saint_panel(1.5, 2.45, 3.6, rng, 60 + side), turn(FRONT, 1.3, side * 3.0, 14.6))
        row = G()
        ledge(row, -1.15, 1.15, -0.95, -0.05, 0.0, rng, drop=0.5)
        candle_row(row, -1.05, 1.05, -0.7, 0.03, rng, tall=0.85, short=0.38, energy=11.0)
        g.add(row, turn(FRONT, 2.15, side * 3.0, 14.4))
        part(f'Panel_Front{sname}', g, 3, (1, side * 0.5, 0.3))

        # --- The lamps: bracket, floodlight; tall beacons at the shoulders; low beacons by the fairings.
        part(f'Panel_Flood{sname}', flood_lamp(side), 1, (-0.4, side, 0.4))
        g = beacon((-3.1, side * 4.72, 17.75), 0.34, 0.7, post=2.5)
        g.beam((-3.1, side * 4.72, 15.8), (-3.1, side * 4.05, 15.4), 0.16, 0.16, 'iron')
        part(f'Panel_BeaconHigh{sname}', g, 1, (-0.4, side, 0.5))
        part(f'Panel_BeaconLow{sname}', beacon((-3.55, side * 3.62, 7.75), 0.3, 0.58), 1, (-1, side * 0.3, 0.5))
        g = beacon((1.75, side * 4.5, 13.3), 0.28, 0.55, post=1.6)
        g.add(beacon((3.45, side * 4.35, 9.4), 0.3, 0.55))
        part(f'Panel_BeaconFront{sname}', g, 1, (0.5, side, 0.5))

    # --- The big saint over the niche, the wide row under her.
    g = G()
    g.add(saint_panel(2.5, 2.95, 4.35, rng, 7, depth=0.7), turn(REAR, -3.2, 0, 16.12))
    row = G()
    ledge(row, -2.25, 2.25, -1.02, -0.05, 0.0, rng, drop=0.6)
    candle_row(row, -2.15, 2.15, -0.76, 0.03, rng, tall=1.15, short=0.4, energy=15.0)
    g.add(row, turn(REAR, -3.2, 0, 15.92))
    part('Panel_RearTop', g, 4, (-1, 0, 0.5))
    g = G()
    g.add(saint_panel(2.2, 2.75, 4.05, rng, 8, depth=0.7), turn(FRONT, 0.55, 0, 15.6))
    row = G()
    ledge(row, -1.85, 1.85, -1.0, -0.05, 0.0, rng, drop=0.7)
    candle_row(row, -1.75, 1.75, -0.74, 0.03, rng, tall=1.05, short=0.42, energy=13.0)
    g.add(row, turn(FRONT, 0.75, 0, 15.3))
    part('Panel_FrontTop', g, 4, (1, 0, 0.5))

    # --- Candles on the shoulders by the big saint.
    g = G()
    for side in (1, -1):
        row = G()
        ledge(row, -0.55, 0.55, -0.7, -0.05, 0.0, rng, drop=0.35, tar=False, dense=0.5)
        candle_row(row, -0.45, 0.45, -0.46, 0.03, rng, tall=0.9, short=0.5, rows=1, energy=14.0)
        g.add(row, turn(REAR, -3.0, side * 2.05, 18.0))
    part('Panel_Shoulders', g, 2, (-1, 0, 0.8))

    # --- The tower behind all that: dark frame and machinery, what's left when the panels are off. Niche left open.
    c = G()
    for side in (1, -1):
        y0, y1 = sorted((side * 2.85, side * 4.05))
        c.prism([(-3.6, 9.2), (3.35, 9.2), (2.6, 13.0), (1.1, 18.2), (-3.6, 18.2)], y0, y1, 'iron')
        # Girders across the panels' joints, tan, riveted: frame round each saint from the sheet.
        for z in (9.28, 13.45, 18.05):
            c.box((-3.72, side * 3.48, z), (0.5, 2.5, 0.3), 'frame')
        for y in (2.68, 4.28):
            c.box((-3.72, side * y, 13.7), (0.46, 0.34, 9.0), 'frame')
            for i in range(14):
                c.rivet((-3.96, side * y, 9.5 + i * 0.62), (-1, 0, 0), 0.06, 'plate')
        # Pipes up the flanks.
        for x in (-0.55, 0.05, 0.6):
            c.cyl((x, side * 4.12, 9.2), (x, side * 4.12, 16.4 - x * 2), 0.11, 0.11, 6, 'chrome' if x < 0 else 'iron')
        # Boxes on the flanks, with the deck's clutter.
        for x, z, s in ((1.2, 10.4, 1.0), (0.2, 11.8, 0.8), (1.7, 9.8, 0.7)):
            c.box((x, side * 4.2, z), (s * 1.1, 0.4, s), 'plate')
            c.box((x, side * 4.42, z), (s * 0.7, 0.05, s * 0.55), 'dark')
    # Over the niche: a gabled block, narrower than the saint's frame so the outline's hers.
    t = G()
    t.prism(gable_pts(4.3, 2.5, 5.9, 2, 14.65), 0.0, 3.55, 'iron')
    c.add(t, turn(REAR, -3.0, 0, 0))
    c.prism([(-0.4, 9.2), (3.35, 9.2), (1.9, 14.65), (-0.4, 14.65)], -2.85, 2.85, 'iron')
    # The mast and spire, the halo's stalks' foot.
    c.cyl((-1.6, 0, 20.5), (-1.6, 0, 22.0), 0.2, 0.07, 6, 'iron')
    c.box((-1.6, 0, 21.0), (0.6, 0.6, 0.4), 'plate')
    # Reds behind the panels, revealed when they go.
    for side in (1, -1):
        for x, z in ((-3.45, 11.0), (-3.45, 15.5)):
            c.box((x - 0.2, side * 3.48, z), (0.1, 1.0, 1.8), 'red')
        c.box((-1.8, side * 4.08, 11.0), (1.2, 0.1, 1.6), 'red')
    part('Tower', c)

    # --- The chassis: deck, belly, track hulls, drive, rams.
    c = G()
    for side in (1, -1):
        c.box((-0.1, side * 3.5, 8.6), (7.5, 2.4, 1.2), 'plate')  # the deck's wings, each side of the niche
        c.box((-0.2, side * 4.15, 8.15), (7.8, 1.2, 0.3), 'iron')
        for i in range(12):
            c.rivet((-3.9 + i * 0.68, side * 4.76, 8.3), (0, side, 0), 0.06)
        # Grilles and boxes on its back edge.
        for y, w in ((3.0, 1.1), (4.2, 0.9)):
            c.box((-3.86, side * y, 8.6), (0.08, w, 0.8), 'dark')
            for k in range(5):
                c.box((-3.92, side * y, 8.28 + k * 0.16), (0.05, w, 0.05), 'plate')
        # The belly block under the deck at each side, its red vent.
        c.box((-1.375, side * 3.2, 7.05), (3.55, 2.3, 1.9), 'iron')
        c.box((1.875, side * 3.2, 6.0), (2.95, 2.3, 4.0), 'iron')
        # A skirt outside the track's top, ahead of the wheel, down to the fender: from behind, his lower half's one mass, not two legs. Rams on it; the wheel stays clear.
        c.box((1.2, side * 4.42, 5.2), (1.6, 0.2, 3.9), 'iron')
        c.box((0.42, side * 4.05, 5.7), (0.3, 0.9, 2.9), 'iron')
        for z in (3.6, 4.6, 5.6, 6.6):
            for x in (0.6, 1.8):
                c.rivet((x, side * 4.53, z), (0, side, 0), 0.07)
        for x in (0.75, 1.25, 1.75):
            c.cyl((x, side * 4.62, 3.25), (x, side * 4.62, 6.9), 0.13, 0.13, 6, 'chrome' if x == 1.25 else 'plate')
            c.cyl((x, side * 4.62, 5.0), (x, side * 4.62, 6.9), 0.19, 0.19, 6, 'iron')
        c.box((1.25, side * 4.62, 6.95), (1.3, 0.42, 0.22), 'frame')
        # Ribs on the tower's flank ahead of the saints: something for the wash to catch.
        for x, top in ((0.1, 15.6), (1.25, 13.9)):
            c.box((x, side * 4.1, (9.3 + top) / 2), (0.28, 0.14, top - 9.3), 'frame')
        for z, x0, x1 in ((11.6, -0.3, 2.55), (13.7, -0.3, 1.9)):
            c.box(((x0 + x1) / 2, side * 4.11, z), (x1 - x0, 0.13, 0.24), 'plate')
        vent(c, -3.17, side * 3.12, 6.55, 1.25, 1.15, -1)
        vent(c, 3.37, side * 3.0, 7.2, 1.25, 1.0, 1)
        # The track's hull, its fender, and the ram from hull to deck.
        y = side * TRACK_Y
        c.box((1.6, y, TRACK_R), (TRACK_FRONT - TRACK_REAR, TRACK_W * 0.86, 1.4), 'iron')
        c.box((1.6, y, 3.0), (TRACK_FRONT - TRACK_REAR + 2.5, TRACK_W + 0.22, 0.34), 'plate')
        c.box((TRACK_REAR - 1.42, y, 2.72), (0.5, TRACK_W + 0.2, 0.34), 'plate', Matrix.Rotation(math.radians(-32), 3, 'Y'))
        c.box((TRACK_FRONT + 1.42, y, 2.72), (0.5, TRACK_W + 0.2, 0.34), 'plate', Matrix.Rotation(math.radians(32), 3, 'Y'))
        for i in range(10):
            c.rivet((-0.6 + i * 0.46, side * (TRACK_Y + TRACK_W / 2 + 0.11), 3.05), (0, side, 0), 0.06)
        for yy in (2.65, 3.95):
            for xx in (0.7, 2.5):
                c.cyl((xx, side * yy, 3.4), (xx, side * yy, 5.2), 0.2, 0.2, 8, 'iron')
                c.cyl((xx, side * yy, 4.0), (xx, side * yy, 5.2), 0.3, 0.3, 8, 'plate')
                c.cyl((xx, side * yy, 3.35), (xx, side * yy, 4.0), 0.13, 0.13, 6, 'chrome')
        # The struts under the belly's overhang, back of the track: from the sheet's dark drive, what you see past the wheel.
        c.beam((-2.7, side * 2.75, 6.1), (TRACK_REAR - 0.4, side * 2.75, 2.5), 0.34, 0.34, 'iron')
        c.beam((-2.7, side * 3.75, 6.1), (TRACK_REAR - 0.4, side * 3.75, 2.5), 0.34, 0.34, 'iron')
        c.box((-2.7, y, 6.0), (0.7, 1.6, 0.5), 'plate')
        c.cyl((-1.1, side * 2.1, 3.0), (TRACK_REAR, side * 2.5, 2.2), 0.3, 0.3, 8, 'iron')
        # Axle housing from the hull to the big wheel's hub, the main ram: pale rod, hex knuckle, as the sheet's side view.
        hy = side * (WHEEL_W / 2 + 0.38)
        c.cyl((HUB.x, side * 0.9, HUB.z), (HUB.x, side * 2.5, HUB.z), 0.42, 0.42, 8, 'iron')
        c.cyl((HUB.x, hy - side * 0.2, HUB.z), (HUB.x, hy + side * 0.2, HUB.z), 0.74, 0.74, 6, 'frame')
        top = Vector((0.9, side * (WHEEL_W / 2 + 0.38), 6.1))
        mid = HUB + (top - HUB) * 0.48
        c.cyl(Vector((HUB.x, hy, HUB.z)), mid, 0.2, 0.2, 8, 'chrome')
        c.cyl(mid - (top - HUB).normalized() * 0.25, top, 0.38, 0.34, 8, 'plate')
        c.box(top, (0.9, 0.5, 0.6), 'frame')
        # A second ram behind it, a truss to the hub: the depth under him.
        c.beam((HUB.x, hy, HUB.z), (-2.5, side * 1.55, 7.8), 0.3, 0.3, 'iron')
    c.box((2.0, 0, 6.9), (3.0, 4.6, 2.2), 'iron')   # the belly's middle, ahead of the wheel
    c.box((2.75, 0, 4.5), (1.8, 2.5, 2.6), 'iron')
    c.box((1.7, 0, 8.6), (4.2, 5.0, 1.2), 'plate')
    for side in (1, -1):
        c.box((3.6, side * 1.8, 4.5), (0.5, 1.3, 2.7), 'iron')
    # Front machinery, the sheet's right view: boxes in the cascade.
    c.box((3.5, 0, 6.5), (0.5, 1.5, 1.5), 'plate')
    c.box((3.76, 0, 6.5), (0.05, 1.05, 1.0), 'dark')
    for side in (1, -1):
        c.box((3.5, side * 1.65, 7.1), (0.5, 1.0, 1.4), 'plate')
    part('Chassis', c)

    # --- The niche: frame, walls, throne. Stays whole, in the wreck too.
    n = G()
    x_front, x_back = -4.05, -0.45
    nw, nh, spring = 4.6, 6.5, 4.5
    z0 = 8.0
    inner = arch_pts(nw, spring, nh, 6, z0)
    mid = arch_pts(nw + 0.46, spring + 0.1, nh + 0.28, 6, z0)
    outer = gable_pts(nw + 1.26, spring + 0.25, nh + 0.95, 6, z0)
    # (These outlines are x across, z up, y depth: turned so -y goes to -X.)
    fr = G()
    fr.ring(mid, inner, 0.5, 1.15, 'plate')
    fr.ring(outer, mid, 0.0, 0.9, 'frame')
    for o in (-1, 1):
        for i in range(10):
            fr.rivet((o * (nw / 2 + 0.85), -0.02, 0.3 + z0 + i * 0.5), (0, -1, 0), 0.07)
    # The recess' walls and vault.
    wall_in = arch_pts(nw - 0.02, spring, nh - 0.02, 6, z0)
    wall_out = arch_pts(nw + 0.2, spring + 0.05, nh + 0.15, 6, z0)
    fr.ring(wall_out, wall_in, 1.0, x_back - x_front, 'dark')
    fr.prism(wall_out, x_back - x_front, x_back - x_front + 0.2, 'dark')
    # Nested arches of cable and rib up the back wall, spreading from behind the throne, the sheet's cage.
    d = x_back - x_front - 0.02
    for k, (w, tip, sp) in enumerate(((3.9, 5.9, 3.9), (3.2, 5.2, 3.3), (2.5, 4.6, 2.7), (1.8, 4.0, 2.2))):
        pts = arch_pts(w, sp, tip, 4, z0 + 0.3)
        path = [Vector((x, d - 0.05, z)) for x, z in pts]
        fr.tube(path, 0.09 if k % 2 else 0.11, 'chrome' if k % 2 else 'cable', 5, 2)
    for o in (-1.5, -0.95, -0.5, 0.5, 0.95, 1.5):
        fr.tube([(o * 1.05, d - 0.3, z0 + 5.4), (o, d - 0.45, z0 + 3.6), (o * 0.62, d - 0.55, z0 + 2.2), (o * 0.34, d - 0.7, z0 + 1.2)], 0.075, 'cable_red' if abs(o) == 0.95 else 'cable', 5, 3)
    # Over his head the cage shows: pale rods fanning up the vault.
    for o in (-1.0, -0.55, 0.0, 0.55, 1.0):
        fr.tube([(o * 0.5, d - 0.5, z0 + 3.3), (o * 0.95, d - 0.4, z0 + 4.5), (o * 1.25, d - 0.3, z0 + 5.55)], 0.07, 'chrome', 5, 2)
    n.add(fr, turn(REAR, x_front, 0, 0))
    n.light((-1.5, 0, z0 + 5.6), (0.55, 0.7, 1.0), 26.0)
    # Floor, lip, the niche's lit sill, a tray of wax at each jamb's foot.
    n.box((-2.2, 0, z0 - 0.25), (3.8, nw + 0.9, 0.5), 'plate')
    n.box((-4.05, 0, z0 - 0.18), (0.4, nw + 0.6, 0.36), 'frame')
    for i in range(11):
        n.rivet((-4.26, -2.5 + i * 0.5, z0 - 0.18), (-1, 0, 0), 0.07, 'plate')
    # The throne: a step, a seat, a tall spined back, arms on posts: all dark so he's the pale thing.
    seat_z, seat_x = SEAT[2], SEAT[0]
    n.box((seat_x - 0.5, 0, z0 + 0.05), (3.2, 3.2, 0.1), 'iron')
    n.box((seat_x + 0.25, 0, (z0 + 0.1 + seat_z) / 2), (1.1, 2.0, seat_z - z0 - 0.1), 'iron')
    n.box((seat_x + 0.05, 0, seat_z - 0.09), (1.5, 2.2, 0.18), 'iron')
    n.box((seat_x + 0.95, 0, seat_z + 1.25), (0.32, 1.7, 2.9), 'iron')
    for o in (-1, 1):
        n.box((seat_x + 0.95, o * 0.75, seat_z + 2.95), (0.36, 0.25, 0.9), 'iron')
        n.box((seat_x - 0.1, o * 1.28, seat_z + 0.72), (1.9, 0.28, 0.18), 'iron')
        n.box((seat_x - 0.85, o * 1.28, seat_z + 0.32), (0.22, 0.24, 0.72), 'iron')
        n.box((seat_x + 0.55, o * 1.28, seat_z + 0.2), (0.3, 0.3, 1.2), 'iron')
    # Small candles left and right of him on the niche floor: enough warm light to find him.
    for o in (-1, 1):
        row = G()
        candle_row(row, -0.45, 0.45, -0.1, 0.0, rng, tall=0.75, short=0.4, rows=1, energy=16.0, r=(0.09, 0.12))
        n.add(row, turn(REAR, -3.75, o * 2.02, z0 + 0.0))
    part('Niche', n)

    # --- Cables. On the outside of the tower, all sides, a mass of them on his front.
    c = G()
    rside = lite and 7 or 12
    for side in (1, -1):
        for i in range(rside):
            x = rng.uniform(-3.8, 3.0)
            top = 18.0 - max(0, x + 0.8) * 1.5 + rng.uniform(-1.8, 0.4)
            yo = side * (4.25 + rng.uniform(0.0, 0.25))
            sag = rng.uniform(0.15, 0.65)
            c.tube([(x, side * 3.9, top), (x + rng.uniform(-0.2, 0.2), yo + side * sag * 0.6, top - 2.5), (x + rng.uniform(-0.4, 0.4), yo + side * sag, top - 5.0), (x + rng.uniform(-0.5, 0.5), yo + side * sag * 0.4, 9.0), (x + rng.uniform(-0.4, 0.4), side * 4.0, 7.2)], rng.uniform(0.05, 0.11), cable_colour(rng), sd, 3)
        # Over the wheel's arch, into the belly, the sheet's side view.
        for i in range(lite and 3 or 6):
            y = side * rng.uniform(1.3, 2.7)
            c.tube([(rng.uniform(0.0, 2.2), y, 8.0), (rng.uniform(1.8, 2.6), y, 6.8), (rng.uniform(2.4, 3.0), y * rng.uniform(1.0, 1.2), 5.2), (rng.uniform(1.0, 2.0), y * 1.1, 3.8)], rng.uniform(0.07, 0.13), cable_colour(rng), sd, 3)
    # His front's cascade.
    for i in range(lite and 14 or 26):
        y = rng.uniform(-1.3, 1.3)
        z = rng.uniform(10.6, 14.2)
        fx = lambda zz: 3.35 - (zz - 9.2) * 1.45 / 5.45 + 0.12  # noqa: E731  (the block's front face)
        c.tube([(fx(z) - 0.15, y * 1.3, z), (fx(z) + 0.1, y * 1.15, z - 0.8), (fx(10.0) + 0.1, y * 0.95, 9.9), (3.72, y * 1.0, 8.4), (3.82, y * 1.3, 6.2), (3.7, y * 1.5, 4.5)], rng.uniform(0.07, 0.14), cable_colour(rng), sd, 3)
    # Crown of cables: the shoulders to the gables, over the top. The sheet's black and red swags.
    for i in range(lite and 8 or 14):
        o = 1 if i % 2 else -1
        y0 = o * rng.uniform(0.4, 1.8)
        c.tube([(rng.uniform(-3.3, -2.0), y0, 20.2 - abs(y0) * 0.6), (rng.uniform(-3.2, -3.0), y0 + o * 1.0, 19.3), (-3.15, o * rng.uniform(2.4, 3.6), rng.uniform(18.0, 18.6)), (-3.4, o * rng.uniform(3.0, 4.2), 17.2)], rng.uniform(0.05, 0.1), cable_colour(rng), sd, 3)
    # Loose loops hanging off the wings at his back, out past the panels: his outline's untidy edge, as the sheet.
    for side in (1, -1):
        for x, ztop, zb, off in ((-3.3, 14.8, 8.8, 0.8), (-3.6, 12.6, 7.2, 0.7), (-2.8, 16.2, 10.0, 0.95)):
            c.tube([(x, side * 4.15, ztop), (x - 0.15, side * (4.3 + off * 0.8), (ztop + zb) / 2 + 1.0), (x - 0.1, side * (4.3 + off), (ztop + zb) / 2 - 0.8), (x, side * 4.5, zb)], 0.085, 'cable', sd, 4)
        for x, z, l in ((-3.5, 8.0, 3.0), (-2.2, 8.0, 3.6), (0.4, 8.0, 3.2)):
            c.tube([(x, side * 4.4, z), (x, side * 4.5, z - l * 0.5), (x + 0.1, side * 4.42, z - l)], 0.06, 'tar', 4, 2)
    part('Cables', c)

    # --- What trails from his feet over the back, on to the road. Separate: the site can sway it; its ends drag sparks.
    c = G()
    trail_ends = []
    tn = [(-0.95, 0.12), (-0.55, 0.16), (-0.2, 0.11), (0.28, 0.17), (0.68, 0.12), (1.0, 0.14)]
    for i, (y0, r) in enumerate(tn):
        far = -7.6 - rng.uniform(0.0, 2.4)
        y1 = y0 * 1.5 + rng.uniform(-0.2, 0.2)
        wa, wb = rng.uniform(-1.0, 1.0), rng.uniform(-1.1, 1.1)
        pts = [(-3.3, y0 * 0.9, z0 + 0.35), (-4.42, y0, z0 - 0.15), (-4.66, y0 * 1.05, z0 - 2.8), (-4.78, y1 * 0.9, 2.4), (-5.3, y1 * 1.2, 0.5), (-6.0, y1 * 1.5 + wa * 0.5, r), (far * 0.92, y1 * 1.7 + wa, r), (far * 1.02, y1 * 1.5 + wb, r), (far * 1.1, y1 * 1.2 + wb * 1.6, r)]
        c.tube(pts, r, 'cable_red' if i in (1, 4) else 'cable', 6, 3, end_r=r * 0.7)
        trail_ends.append(pts[-1])
    part('CablesTrail', c)
    out['_trail_ends'] = trail_ends

    return out


# Where he sits. The rider's own origin, his pelvis on the seat, in the machine's frame, and his scale. He faces -X.
RIDER_K = 2.75
SEAT = (-2.3, 0.0, 9.39)


# --- Lighting and baking ---------------------------------------------------------------------------------------------------------------------------------------------
def _n(nt, kind, **kw):
    n = nt.nodes.new(kind)
    for k, v in kw.items():
        setattr(n, k, v)
    return n


def proc_mat(name, base, dirt=None, wear=None, rough=0.55, bump=0.5, emit=None, emit_e=0.0, streak=False, stripes=False, scale=5.0):
    """A Cycles material to bake from: base, blotched with dirt by noise, worn at the edges (pointiness). Metal stays off: the bake's diffuse is what's kept."""
    m = bpy.data.materials.new(f'City5BossBake_{name}')
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes['Principled BSDF']
    p.inputs['Roughness'].default_value = rough
    p.inputs['Metallic'].default_value = 0.0
    tc = _n(nt, 'ShaderNodeNewGeometry')
    mp = _n(nt, 'ShaderNodeMapping')
    mp.inputs['Scale'].default_value = (scale, scale, scale * (0.14 if streak else 1.0))
    nt.links.new(tc.outputs['Position'], mp.inputs['Vector'])
    noise = _n(nt, 'ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = 1.0
    noise.inputs['Detail'].default_value = 7.0
    noise.inputs['Roughness'].default_value = 0.6
    nt.links.new(mp.outputs['Vector'], noise.inputs['Vector'])
    ramp = _n(nt, 'ShaderNodeMapRange')
    ramp.inputs['From Min'].default_value = 0.38
    ramp.inputs['From Max'].default_value = 0.62
    nt.links.new(noise.outputs['Fac'], ramp.inputs['Value'])
    col = None
    if stripes:
        # Bold diagonal hazard, mirrored across the machine: yellow and black, a metre across a pair, chipped.
        sep = _n(nt, 'ShaderNodeSeparateXYZ')
        nt.links.new(tc.outputs['Position'], sep.inputs[0])
        ab = _n(nt, 'ShaderNodeMath', operation='ABSOLUTE')
        nt.links.new(sep.outputs['Y'], ab.inputs[0])
        add = _n(nt, 'ShaderNodeMath', operation='ADD')
        nt.links.new(ab.outputs[0], add.inputs[0])
        nt.links.new(sep.outputs['Z'], add.inputs[1])
        fr = _n(nt, 'ShaderNodeMath', operation='FRACT')
        mul = _n(nt, 'ShaderNodeMath', operation='MULTIPLY')
        mul.inputs[1].default_value = 1.0 / 1.25
        nt.links.new(add.outputs[0], mul.inputs[0])
        nt.links.new(mul.outputs[0], fr.inputs[0])
        lt = _n(nt, 'ShaderNodeMath', operation='LESS_THAN')
        lt.inputs[1].default_value = 0.5
        nt.links.new(fr.outputs[0], lt.inputs[0])
        mix = _n(nt, 'ShaderNodeMix', data_type='RGBA')
        mix.inputs['A'].default_value = (0.018, 0.016, 0.014, 1)
        mix.inputs['B'].default_value = (*base, 1)
        nt.links.new(lt.outputs[0], mix.inputs['Factor'])
        col = mix.outputs['Result']
    else:
        c = _n(nt, 'ShaderNodeMix', data_type='RGBA')
        c.inputs['A'].default_value = (*base, 1)
        c.inputs['B'].default_value = (*(dirt or base), 1)
        nt.links.new(ramp.outputs['Result'], c.inputs['Factor'])
        col = c.outputs['Result']
    if dirt and stripes:
        c2 = _n(nt, 'ShaderNodeMix', data_type='RGBA')
        c2.inputs['B'].default_value = (*dirt, 1)
        mr = _n(nt, 'ShaderNodeMapRange')
        mr.inputs['From Min'].default_value = 0.56
        mr.inputs['From Max'].default_value = 0.68
        nt.links.new(noise.outputs['Fac'], mr.inputs['Value'])
        nt.links.new(mr.outputs['Result'], c2.inputs['Factor'])
        nt.links.new(col, c2.inputs['A'])
        col = c2.outputs['Result']
    if wear:
        w = _n(nt, 'ShaderNodeMix', data_type='RGBA')
        w.inputs['B'].default_value = (*wear, 1)
        # Worn at the edges: a bevel's normal against the true one finds them whatever the vertex density (pointiness only knows corners).
        bev = _n(nt, 'ShaderNodeBevel', samples=4)
        bev.inputs['Radius'].default_value = 0.05
        dot = _n(nt, 'ShaderNodeVectorMath', operation='DOT_PRODUCT')
        nt.links.new(bev.outputs['Normal'], dot.inputs[0])
        nt.links.new(tc.outputs['True Normal'], dot.inputs[1])
        pt = _n(nt, 'ShaderNodeMapRange')
        pt.inputs['From Min'].default_value = 0.985
        pt.inputs['From Max'].default_value = 0.9
        nt.links.new(dot.outputs['Value'], pt.inputs['Value'])
        nt.links.new(pt.outputs['Result'], w.inputs['Factor'])
        nt.links.new(col, w.inputs['A'])
        col = w.outputs['Result']
    nt.links.new(col, p.inputs['Base Color'])
    if bump:
        bp = _n(nt, 'ShaderNodeBump')
        bp.inputs['Strength'].default_value = bump
        bp.inputs['Distance'].default_value = 0.05
        nt.links.new(noise.outputs['Fac'], bp.inputs['Height'])
        nt.links.new(bp.outputs['Normal'], p.inputs['Normal'])
    if emit:
        p.inputs['Emission Color'].default_value = (*emit, 1)
        p.inputs['Emission Strength'].default_value = emit_e
    return m


def bake_materials(kit):
    """Slot name -> material: procedural for the baked, the _bossmats glow for the glows."""
    bm = B.mats(kit)
    m = {
        'iron': proc_mat('iron', (0.05, 0.043, 0.036), (0.13, 0.065, 0.03), (0.34, 0.25, 0.14)),
        'plate': proc_mat('plate', (0.17, 0.12, 0.075), (0.055, 0.042, 0.03), (0.55, 0.42, 0.25), scale=3.5),
        'frame': proc_mat('frame', (0.42, 0.32, 0.2), (0.15, 0.1, 0.06), (0.72, 0.58, 0.38), scale=3.0),
        'stone': proc_mat('stone', (0.62, 0.53, 0.4), (0.3, 0.24, 0.17), None, bump=0.3, streak=True, scale=2.2),
        'dark': proc_mat('dark', (0.012, 0.011, 0.012), None, None, bump=0.0),
        'hazard': proc_mat('hazard', (0.86, 0.56, 0.05), (0.04, 0.035, 0.03), (0.4, 0.3, 0.15), stripes=True, scale=4.0),
        'tread': proc_mat('tread', (0.11, 0.095, 0.08), (0.17, 0.11, 0.07), (0.6, 0.54, 0.44)),
        'cable': proc_mat('cable', (0.018, 0.018, 0.021), None, None, bump=0.0),
        'cable_red': proc_mat('cable_red', (0.24, 0.015, 0.012), None, None, bump=0.0),
        'cable_rust': proc_mat('cable_rust', (0.22, 0.11, 0.045), None, None, bump=0.0),
        'chrome': proc_mat('chrome', (0.6, 0.57, 0.52), (0.25, 0.2, 0.15), None, bump=0.1),
        'wax': proc_mat('wax', (0.8, 0.66, 0.42), (0.66, 0.5, 0.28), None, bump=0.2, emit=(1.0, 0.6, 0.26), emit_e=0.3, scale=8.0),
        'tar': proc_mat('tar', (0.006, 0.006, 0.007), None, None, bump=0.0),
        'bone': proc_mat('bone', (0.72, 0.7, 0.65), (0.6, 0.57, 0.52), None, bump=0.2, scale=14.0),
        'sinew': proc_mat('sinew', (0.4, 0.37, 0.34), (0.3, 0.27, 0.25), None, bump=0.25, scale=20.0),
        'helmet': proc_mat('helmet', (0.34, 0.33, 0.33), (0.2, 0.19, 0.19), (0.62, 0.6, 0.58), bump=0.1, scale=9.0),
    }
    for k, v in GLOWS.items():
        m[k] = bm[v]
    return m


def link_part(name, g, mats, centre=None):
    """Makes the object: origin at centre (the mesh's middle if None)."""
    me = g.to_mesh(name)
    for s in SLOTS:
        me.materials.append(mats[s])
    me.update()
    n = len(me.vertices)
    if centre is None:
        if n:
            lo = Vector([min(v.co[i] for v in me.vertices) for i in range(3)])
            hi = Vector([max(v.co[i] for v in me.vertices) for i in range(3)])
            centre = (lo + hi) / 2
        else:
            centre = Vector()
    centre = Vector(centre)
    me.transform(Matrix.Translation(-centre))
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    o.location = centre
    return o


def add_lights(lights, ambient=0.1, cold=0.75, scene=None, keep_warm=1.0):
    """The bake's light: warm points at the candle rows, reds at the beacons, a cold wash from the oculus and the windows, a little fill."""
    scene = scene or bpy.context.scene
    made = []
    for i, (p, c, e) in enumerate(lights):
        d = bpy.data.lights.new(f'L{i}', 'POINT')
        d.energy = e * keep_warm
        d.color = c
        d.shadow_soft_size = 0.3
        o = bpy.data.objects.new(f'L{i}', d)
        o.location = p
        scene.collection.objects.link(o)
        made.append(o)
    for rot, col, e in (((math.radians(35), math.radians(-25), 0), (0.45, 0.62, 1.0), cold), ((math.radians(70), 0, math.radians(120)), (0.35, 0.5, 1.0), cold * 0.45), ((math.radians(70), 0, math.radians(-110)), (0.35, 0.5, 1.0), cold * 0.45)):
        d = bpy.data.lights.new('Sun', 'SUN')
        d.energy = e
        d.color = col
        d.angle = math.radians(14)
        o = bpy.data.objects.new('Sun', d)
        o.rotation_euler = rot
        scene.collection.objects.link(o)
        made.append(o)
    w = bpy.data.worlds.new('Fill')
    w.use_nodes = True
    w.node_tree.nodes['Background'].inputs['Color'].default_value = (0.32, 0.42, 0.7, 1)
    w.node_tree.nodes['Background'].inputs['Strength'].default_value = ambient
    scene.world = w
    return made


def setup_cycles(samples=64):
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    try:
        prefs = bpy.context.preferences.addons['cycles'].preferences
        prefs.compute_device_type = 'METAL'
        prefs.get_devices()
        for d in prefs.devices:
            d.use = d.type != 'CPU'
        scene.cycles.device = 'GPU'
    except Exception as e:  # noqa: BLE001
        print('no GPU:', e)
    scene.cycles.samples = samples
    scene.cycles.use_denoising = False
    scene.cycles.max_bounces = 4
    return scene


# How much of the atlas each kind of surface gets, relative to its size: what shows, and shows detail, against what's uniform or hidden. What matters at 2048 is the saints, frames and stripes.
IMPORTANCE = {'stone': 1.7, 'hazard': 2.4, 'frame': 1.25, 'plate': 1.0, 'bone': 1.6, 'helmet': 1.6, 'sinew': 0.8, 'iron': 0.42, 'tread': 0.75, 'wax': 0.45, 'chrome': 0.5, 'dark': 0.12, 'cable': 0.22, 'cable_red': 0.26, 'cable_rust': 0.26, 'tar': 0.1}


def unwrap(objs, angle=62.0, margin=0.003):
    """One UV set across all the objects: smart project, the glows' faces to a point (a new UV layer maps every face over the whole image), each island scaled by what it's worth, packed."""
    from bpy_extras.bmesh_utils import bmesh_linked_uv_islands
    glow = {I[k] for k in GLOWS}
    for o in bpy.context.scene.objects:
        o.select_set(False)
    for o in objs:
        if 'UVMap' not in o.data.uv_layers:
            o.data.uv_layers.new(name='UVMap')
        for p in o.data.polygons:
            p.select = p.material_index not in glow
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.context.scene.tool_settings.use_uv_select_sync = True
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(angle), island_margin=margin, area_weight=0.0, correct_aspect=True, scale_to_bounds=False)
    for o in objs:
        bm = bmesh.from_edit_mesh(o.data)
        uv = bm.loops.layers.uv['UVMap']
        for f in bm.faces:
            if f.material_index in glow:
                for lp in f.loops:
                    lp[uv].uv = (0.999, 0.999)
        for island in bmesh_linked_uv_islands(bm, uv):
            faces = list(island)
            if not faces or faces[0].material_index in glow:
                continue
            weight = {}
            for f in faces:
                k = SLOTS[f.material_index]
                weight[k] = weight.get(k, 0.0) + f.calc_area()
            k = IMPORTANCE.get(max(weight, key=weight.get), 1.0)
            pts = [lp[uv].uv.copy() for f in faces for lp in f.loops]
            cx = sum(p.x for p in pts) / len(pts)
            cy = sum(p.y for p in pts) / len(pts)
            for f in faces:
                for lp in f.loops:
                    c = lp[uv].uv
                    lp[uv].uv = (cx + (c.x - cx) * k, cy + (c.y - cy) * k)
        bmesh.update_edit_mesh(o.data)
    bpy.ops.uv.pack_islands(rotate=True, scale=True, margin_method='FRACTION', margin=margin)
    bpy.ops.object.mode_set(mode='OBJECT')


def bake(objs, tex_name, size=2048, samples=96, margin=8):
    """Bakes the light on everything in the scene into `objs`' shared atlas, art/boss/tex/<tex_name>.jpg."""
    scene = setup_cycles(samples)
    img = bpy.data.images.new(tex_name, size, size, alpha=False)
    img.colorspace_settings.name = 'sRGB'
    # An active image node in every material on them (the glows too: nothing lands from them, their faces have no island).
    mats = {m for o in objs for m in o.data.materials if m}
    added = []
    for m in mats:
        n = m.node_tree.nodes.new('ShaderNodeTexImage')
        n.image = img
        m.node_tree.nodes.active = n
        added.append((m, n))
    for o in bpy.context.scene.objects:
        o.select_set(False)
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    scene.render.bake.use_pass_direct = True
    scene.render.bake.use_pass_indirect = True
    scene.render.bake.use_pass_diffuse = True
    scene.render.bake.use_pass_glossy = False
    scene.render.bake.use_pass_transmission = False
    scene.render.bake.use_pass_emit = True
    scene.render.bake.margin = margin
    scene.render.bake.use_clear = True
    bpy.ops.object.bake(type='COMBINED')
    for m, n in added:
        m.node_tree.nodes.remove(n)
    os.makedirs(TEX_DIR, exist_ok=True)
    path = os.path.join(TEX_DIR, tex_name + '.jpg')
    scene.render.image_settings.file_format = 'JPEG'
    scene.render.image_settings.quality = 90
    scene.render.image_settings.color_mode = 'RGB'
    img.save_render(path, scene=scene)
    bpy.data.images.remove(img)
    return path


def final_materials(objs, tex_name, kit, rough=0.5, metal=0.25, strength=1.0):
    """Swaps the bake materials for the site's: atlas as base and emission (one material), the glows as _bossmats has them. Unused slots go."""
    bm = B.mats(kit)
    atlas = B.material(f'City5Boss{tex_name.title().replace("_", "")}', base=tex_name, orm=(1.0, rough, metal), emission=tex_name, strength=strength, vcol=False)
    for o in objs:
        me = o.data
        names = list(me.materials)
        used = sorted({p.material_index for p in me.polygons})
        new = []
        remap = {}
        for i in used:
            s = SLOTS[i]
            target = bm[GLOWS[s]] if s in GLOWS else atlas
            if target not in new:
                new.append(target)
            remap[i] = new.index(target)
        idx = [remap[p.material_index] for p in me.polygons]
        me.materials.clear()   # (This zeroes every face's index: so they're set after.)
        for t in new:
            me.materials.append(t)
        for p, i in zip(me.polygons, idx):
            p.material_index = i
        _ = names
    for m in list(bpy.data.materials):
        if m.name.startswith('City5BossBake_') and m.users == 0:
            bpy.data.materials.remove(m)


def preview(tag, views, res=(960, 720), samples=32, bg=(0.035, 0.038, 0.045), target=(0, 0, 11), out=None):
    """A quick Cycles look at the machine with the bake's light, no unwrap or bake: for its outline. views: (name, eye), plus a long lens."""
    scene = setup_cycles(samples)
    scene.render.resolution_x, scene.render.resolution_y = res
    scene.view_settings.view_transform = 'Standard'
    scene.view_settings.look = 'None'
    if scene.world:
        scene.world.node_tree.nodes['Background'].inputs['Color'].default_value = (*bg, 1) if False else scene.world.node_tree.nodes['Background'].inputs['Color'].default_value
    cam = bpy.data.objects.new('C', bpy.data.cameras.new('C'))
    scene.collection.objects.link(cam)
    scene.camera = cam
    for vname, eye, fov in views:
        cam.location = eye
        cam.rotation_mode = 'QUATERNION'
        cam.rotation_quaternion = (Vector(target) - Vector(eye)).normalized().to_track_quat('-Z', 'Y')
        cam.data.sensor_fit = 'VERTICAL'
        cam.data.angle_y = math.radians(fov)
        scene.render.filepath = os.path.join(out, f'{tag}_{vname}.png')
        bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(cam)
