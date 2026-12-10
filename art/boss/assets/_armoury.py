"""What the Armoury group's assets share (armoury_front_shell, _back_shell, _shutter, _exit_shutter, _lockers, _cages, _racks, _bench, _crates), as art/core/assets/_bulkhead.py
does for its group: the sizes, the geometry of every piece, where each stands in the room, and how each is lit.

concept-boss-armoury is one fixed view: the bike halts 14 m short of the shutter. So the whole room is built at once in Cycles with real lamps (art/boss/assets/_armoury_bake.py), and each piece's
light, wet sheen and floor reflections are baked FROM THE RIDER'S SEAT into art/boss/tex/armoury_<part>.jpg, which goes in as emission. No lamps at runtime, as the contract says.
The asset scripts only call asset(name). Faces marked detail=1 are what the phone version (.lite.glb) leaves out; UVs and bakes are the same for both.

Room frame: X from the door, +X in, +Y left, z 0 the floor. Each piece's own origin is its row's in ASSETS.md; PLACE below says where each goes in the room.
"""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import _bossmats as BM  # noqa: E402  (puts art/core and art/core/assets on the path)
import _common as A  # noqa: E402

F, WF, HF = 32.0, 15.0, 17.0      # Front bay: door to shutter, half width to the wall's centre, height.
BK, WB, HB = 38.0, 12.0, 9.0      # Back room.
WI, BI = WF - 0.4, WB - 0.4       # Their inner faces.
OPEN_W, OPEN_H = 20.0, 6.0        # The shutter's opening. (The user's call, to match the image: 8 left the curtain only the top of the frame.)
CURTAIN_H = HF - OPEN_H + 0.5     # Its foot at the opening's top, its head just past the lid.
STOP = F - 14.0                   # Where the bike halts.
EYE = (STOP - 0.14, 0.0, 1.45)    # art/boss/blockout.py's seat.
PITCH, FOV = -6.0, 82.0           # Its shot 'b': six degrees down.
LOCKER_W, LOCKER_H, LOCKER_D = 2.4, 5.6, 1.6
CAGE_L, CAGE_H, CAGE_D = 20.0, 8.4, 2.4
RACK_L, RACK_H, RACK_D = 34.0, 6.4, 1.2

# Where each goes: name -> [(location, scale y)]. (Racks and the mirrored row: scale y -1.) The core's light_beacon_red stands on these, scale 3.
PLACE = {
    'armoury_front_shell': [((0, 0, 0), 1)],
    'armoury_back_shell': [((F, 0, 0), 1)],
    'armoury_shutter': [((F, 0, OPEN_H), 1)],
    'armoury_exit_shutter': [((F + BK, 0, 0), 1)],
    'armoury_lockers': [((12.4, WI, 0), 1)],
    'armoury_cages': [((10.6, -WI, 0), 1)],
    'armoury_racks': [((F + 2, BI, 0), 1), ((F + 2, -BI, 0), -1)],
    'armoury_bench': [((F + 22, -8.0, 0), 1)],
    'armoury_crates': [((20.6, -9.6, 0), 1), ((F + 11, -9.2, 0), 1)],
}
BEACONS = [(29.8, 11.0, 7.8), (29.8, -11.0, 7.0)]  # (Lower than the blockout's 8.5: at its six degrees down that's out of the top of the frame.)
BEACON_SCALE = 3.0
GLOW = {'strip': 'strip_cold', 'red': 'alarm_red', 'redhot': 'alarm_red_hot', 'redbake': 'alarm_red'}


class Mesh:
    """A bmesh with a slot name and a detail flag per face."""

    def __init__(self):
        self.bm = bmesh.new()
        self.detail = self.bm.faces.layers.int.new('detail')
        self.slots = []

    def face(self, pts, slot, d=0):
        f = self.bm.faces.new([self.bm.verts.new(p) for p in pts])
        return self._tag(f, slot, d)

    def _tag(self, f, slot, d):
        if slot not in self.slots:
            self.slots.append(slot)
        f.material_index = self.slots.index(slot)
        f[self.detail] = d
        return f

    def box(self, lo, hi, slot, d=0, skip=''):
        """lo, hi: opposite corners. skip: faces to leave out, of 'xXyYzZ' (lower case the low side)."""
        (x0, y0, z0), (x1, y1, z1) = lo, hi
        if 'x' not in skip:
            self.face(((x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1)), slot, d)
        if 'X' not in skip:
            self.face(((x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)), slot, d)
        if 'y' not in skip:
            self.face(((x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)), slot, d)
        if 'Y' not in skip:
            self.face(((x1, y1, z0), (x0, y1, z0), (x0, y1, z1), (x1, y1, z1)), slot, d)
        if 'z' not in skip:
            self.face(((x0, y1, z0), (x1, y1, z0), (x1, y0, z0), (x0, y0, z0)), slot, d)
        if 'Z' not in skip:
            self.face(((x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)), slot, d)

    def plate(self, pts, y0, y1, slot, d=0, back=True):
        """A silhouette, (x, z) anticlockwise as seen from -Y, between y0 and y1 (y1 > y0)."""
        self.face([(x, y0, z) for x, z in pts], slot, d)
        if back:
            self.face([(x, y1, z) for x, z in reversed(pts)], slot, d)
        n = len(pts)
        for i in range(n):
            a, b = pts[i], pts[(i + 1) % n]
            self.face(((a[0], y0, a[1]), (a[0], y1, a[1]), (b[0], y1, b[1]), (b[0], y0, b[1])), slot, d)

    def cyl(self, p0, p1, r, n, slot, d=0, caps=True, r1=None):
        p0, p1 = Vector(p0), Vector(p1)
        ax = (p1 - p0).normalized()
        u = ax.cross(Vector((0, 0, 1)) if abs(ax.z) < 0.9 else Vector((1, 0, 0))).normalized()
        v = ax.cross(u)
        r1 = r if r1 is None else r1
        ra = [self.bm.verts.new(p0 + (u * math.cos(2 * math.pi * i / n) + v * math.sin(2 * math.pi * i / n)) * r) for i in range(n)]
        rb = [self.bm.verts.new(p1 + (u * math.cos(2 * math.pi * i / n) + v * math.sin(2 * math.pi * i / n)) * r1) for i in range(n)]
        for i in range(n):
            j = (i + 1) % n
            self._tag(self.bm.faces.new((ra[i], ra[j], rb[j], rb[i])), slot, d)
        if caps:
            self._tag(self.bm.faces.new(list(reversed(ra))), slot, d)
            self._tag(self.bm.faces.new(rb), slot, d)

    def lathe(self, cx, cy, z0, prof, n, slot, d=0):
        """Round z, prof bottom to top as (r, z), its last r 0 closing it."""
        rings = []
        for r, z in prof:
            if r <= 1e-5:
                rings.append(self.bm.verts.new((cx, cy, z0 + z)))
            else:
                rings.append([self.bm.verts.new((cx + r * math.cos(2 * math.pi * i / n), cy + r * math.sin(2 * math.pi * i / n), z0 + z)) for i in range(n)])
        self._tag(self.bm.faces.new(list(reversed(rings[0]))), slot, d)
        for a, b in zip(rings, rings[1:]):
            for i in range(n):
                j = (i + 1) % n
                if isinstance(b, list):
                    self._tag(self.bm.faces.new((a[i], a[j], b[j], b[i])), slot, d)
                else:
                    self._tag(self.bm.faces.new((a[i], a[j], b)), slot, d)
        if isinstance(rings[-1], list):
            self._tag(self.bm.faces.new(rings[-1]), slot, d)


# --- The pieces ------------------------------------------------------------------------------------------------------------------------------------------------
def front_shell():
    m = Mesh()
    # Side walls, and the bold verticals and the rail that break them up.
    for s in (1, -1):
        def yr(a, b):
            return (min(s * a, s * b), max(s * a, s * b))
        ya, yb = yr(WI, WF + 0.4)
        m.box((0, ya, 0), (F, yb, HF), 'wall', skip='z')
        for x in (6.0, 13.0, 20.0, 27.0):
            ya, yb = yr(WI - 0.7, WI)
            m.box((x - 0.6, ya, 0), (x + 0.6, yb, HF), 'steel', skip='zZ' + ('Y' if s > 0 else 'y'))
        ya, yb = yr(WI - 0.45, WI)
        m.box((0, ya, 9.2), (F - 0.4, yb, 9.9), 'steel', skip=('Y' if s > 0 else 'y'))
        for k, z in enumerate((10.5, 11.1, 12.9)):
            y = s * (WI - 0.28 - 0.06 * k)
            m.cyl((0.4, y, z), (F - 0.4, y, z), 0.2 if k < 2 else 0.32, 6, 'cable' if k == 1 else 'steel', d=1)
        # A slit of alarm red above the stores, as the image's top corners.
        z0 = 7.35 if s > 0 else 8.9
        ys = s * (WI - 0.8)
        m.face(((22.0, ys, z0), (30.5, ys, z0), (30.5, ys, z0 + 0.3), (22.0, ys, z0 + 0.3)) if s > 0 else
               ((30.5, ys, z0), (22.0, ys, z0), (22.0, ys, z0 + 0.3), (30.5, ys, z0 + 0.3)), 'red')
    # Over the lockers, up the left wall, a blind tier of the same doors: the image's wall of lockers runs far higher than the row's 5.6 m.
    for i in range(8):
        x0, x1 = 12.4 + i * LOCKER_W + 0.06, 12.4 + (i + 1) * LOCKER_W - 0.06
        m.box((x0, WI - 0.75, 6.85), (x1, WI, 10.9), 'paint3', skip='Y')
        m.face(((x0 + 0.5, WI - 0.77, 9.7), (x1 - 0.5, WI - 0.77, 9.7), (x1 - 0.5, WI - 0.77, 10.4), (x0 + 0.5, WI - 0.77, 10.4)), 'groove', d=1)
    # The wall round the shutter: its two sides, the lintel behind the curtain, and the deep guide columns that frame it.
    for s in (1, -1):
        ya, yb = (OPEN_W / 2, WF) if s > 0 else (-WF, -OPEN_W / 2)
        m.box((F - 0.4, ya, 0), (F + 0.4, yb, HF), 'wall', skip='zZ')
        ya, yb = (OPEN_W / 2, OPEN_W / 2 + 1.7) if s > 0 else (-OPEN_W / 2 - 1.7, -OPEN_W / 2)
        m.box((F - 1.5, ya, 0), (F + 0.45, yb, HF), 'frame', skip='zZ')
        # A red strip up the column's corner, either side of the way through: what the image's floor shows as its two long red streaks. Only for the bake: it's left out of the export
        # (d=2), its glow on the column and its streaks on the floor stay. As a lit object it read as neon, which the image hasn't got.
        yi = s * (OPEN_W / 2 - 0.02)
        m.face(((F - 1.42, yi, 0.9), (F - 0.85, yi, 0.9), (F - 0.85, yi, OPEN_H - 0.7), (F - 1.42, yi, OPEN_H - 0.7)) if s > 0 else
               ((F - 0.85, yi, 0.9), (F - 1.42, yi, 0.9), (F - 1.42, yi, OPEN_H - 0.7), (F - 0.85, yi, OPEN_H - 0.7)), 'redbake', d=2)
        ca, cb = (OPEN_W / 2 + 1.7, OPEN_W / 2 + 2.3) if s > 0 else (-OPEN_W / 2 - 2.3, -OPEN_W / 2 - 1.7)
        m.box((F - 0.95, ca, 0), (F - 0.4, cb, HF), 'frame', skip='zZX')
        yc = s * (OPEN_W / 2 + 0.85)
        m.cyl((F - 1.72, yc, 0.0), (F - 1.72, yc, HF), 0.17, 6, 'steel', d=1, caps=False)
        ya, yb = (yc - 0.7, yc + 0.7)
        m.box((F - 2.0, ya, 10.8), (F - 1.5, yb, 12.3), 'steel', d=1, skip='X')
    m.box((F + 0.2, -OPEN_W / 2 - 0.1, OPEN_H), (F + 0.9, OPEN_W / 2 + 0.1, HF), 'frame', skip='zZX')
    m.box((F - 0.05, -OPEN_W / 2, OPEN_H - 0.28), (F + 0.45, OPEN_W / 2, OPEN_H), 'frame', skip='ZX', d=1)
    # Under the left beacon: an arm from the wall, a plate, its conduit. Under the right one: a pole from the floor. (Image.)
    bx, by, bz = BEACONS[0]
    m.box((bx - 0.2, by - 0.22, bz - 0.5), (F - 0.4, by + 0.22, bz - 0.12), 'steel', skip='X')
    m.box((bx - 0.75, by - 0.75, bz - 0.14), (bx + 0.75, by + 0.75, bz), 'steel')
    m.cyl((F - 0.55, by, bz - 0.4), (F - 0.55, by, 0.0), 0.15, 6, 'steel', d=1, caps=False)
    bx, by, bz = BEACONS[1]
    m.cyl((bx, by, 0.0), (bx, by, bz - 0.1), 0.2, 8, 'steel', caps=False)
    m.box((bx - 0.75, by - 0.75, bz - 0.14), (bx + 0.75, by + 0.75, bz), 'steel')
    m.box((bx - 0.6, by - 0.6, 0.0), (bx + 0.6, by + 0.6, 0.2), 'steel', d=1, skip='z')
    # Hanging gear on the wall to the shutter's left, two rails of dark slung shapes.
    for z, n, ln in ((6.9, 5, 2.6), (3.8, 5, 2.7)):
        m.box((F - 0.75, 12.35, z), (F - 0.55, WI - 0.2, z + 0.18), 'steel', d=1, skip='X')
        for i in range(n):
            y = 12.6 + i * (WI - 0.55 - 12.6) / (n - 1)
            w = 0.21
            k = 1.0 if i % 2 else 0.82
            m.box((F - 1.0, y - w, z - ln * k), (F - 0.65, y + w, z), 'vest', skip='zZX')
    # Conduit and a box to the shutter's right, on the red wall.
    for y in (-13.0, -13.5):
        m.cyl((F - 0.55, y, 0.0), (F - 0.55, y, HF), 0.13, 6, 'steel', d=1, caps=False)
    m.box((F - 0.8, -14.0, 4.6), (F - 0.4, -12.6, 6.0), 'steel', d=1, skip='X')
    # The lid, its beams, one row of cold strips for the sheen on the wet.
    m.box((0, -WF, HF), (F, WF, HF + 0.6), 'frame', skip='Z')
    for x in (3.2, 9.6, 16.0, 22.4, 28.8):
        m.box((x - 0.45, -WI, HF - 1.3), (x + 0.45, WI, HF), 'steel', skip='yYZ')
    m.box((19.4, -5.0, HF - 1.55), (20.6, 5.0, HF - 1.3), 'frame', d=1, skip='Z')
    m.face(((19.5, -4.8, HF - 1.56), (19.5, 4.8, HF - 1.56), (20.5, 4.8, HF - 1.56), (20.5, -4.8, HF - 1.56)), 'strip')
    # The way in, 16.8 wide and 11 high, its reveal.
    m.box((-0.4, 8.4, 0), (0.4, WF, HF), 'wall', skip='zZ')
    m.box((-0.4, -WF, 0), (0.4, -8.4, HF), 'wall', skip='zZ')
    m.box((-0.4, -8.4, 11.0), (0.4, 8.4, HF), 'wall', skip='Z')
    for s in (1, -1):
        ya, yb = (8.4, 9.4) if s > 0 else (-9.4, -8.4)
        m.box((0.4, ya, 0), (0.9, yb, 11.6), 'steel', skip='z')
        ya, yb = (8.4, 8.75) if s > 0 else (-8.75, -8.4)
        m.box((0.9, ya, 0.0), (1.0, yb, 1.6), 'hazard', d=1, skip='z')
    m.box((0.4, -9.4, 11.0), (0.9, 9.4, 11.6), 'steel')
    return [{'mesh': m}]


def front_floor():
    m = Mesh()
    m.face(((0, -WF, 0), (F + 0.4, -WF, 0), (F + 0.4, WF, 0), (0, WF, 0)), 'floor')
    return {'mesh': m, 'uv': ('floor', 0.0, -WF, F + 0.4, WF), 'tex': 'armoury_front_floor', 'size': 1024, 'wet': True}


def back_floor():
    m = Mesh()
    m.face(((0.4, -WB, 0), (BK, -WB, 0), (BK, WB, 0), (0.4, WB, 0)), 'floor')
    return {'mesh': m, 'uv': ('floor', 0.4, -WB, BK, WB), 'tex': 'armoury_back_floor', 'size': 1024, 'wet': True}


def back_shell():
    m = Mesh()
    for s in (1, -1):
        ya, yb = (BI, WB + 0.4) if s > 0 else (-WB - 0.4, -BI)
        m.box((0.4, ya, 0), (BK, yb, HB), 'wall', skip='z')
        for i in range(7):
            x = 2.0 + i * 5.6
            ya, yb = (BI - 0.3, BI) if s > 0 else (-BI, -BI + 0.3)
            m.box((x - 0.3, ya, RACK_H), (x + 0.3, yb, HB), 'steel', d=1, skip='Z' + ('Y' if s > 0 else 'y'))
    m.box((0.4, -WB, HB), (BK, WB, HB + 0.6), 'frame', skip='Z')
    for x in (4.4, 10.0, 15.6, 21.2, 26.8, 32.4):
        m.box((x - 0.25, -BI, HB - 0.7), (x + 0.25, BI, HB), 'steel', skip='yYZ')
    # The strip lights, across the room, with their housings. (A few, as under the image's shutter.)
    for x, y, ln in ((7.0, 6.5, 5.0), (7.0, -6.5, 5.0), (13.0, 7.5, 4.0), (13.0, -2.6, 5.0), (19.0, 0.4, 5.0), (31.0, -1.0, 4.5)):
        z = HB - 0.75
        m.box((x - 0.4, y - ln / 2, z), (x + 0.4, y + ln / 2, HB - 0.7), 'frame', d=1, skip='Z')
        m.face(((x - 0.3, y - ln / 2 + 0.1, z - 0.02), (x - 0.3, y + ln / 2 - 0.1, z - 0.02), (x + 0.3, y + ln / 2 - 0.1, z - 0.02), (x + 0.3, y - ln / 2 + 0.1, z - 0.02)), 'strip')
    # The far red lamp, small, left of centre.
    m.box((BK - 3.4, 3.0, 7.0), (BK - 3.0, 3.8, 7.4), 'redhot')
    m.cyl((BK - 3.2, 3.4, 7.4), (BK - 3.2, 3.4, HB - 0.7), 0.07, 5, 'steel', d=1, caps=False)
    return [{'mesh': m}]


def _curtain(m, W, H, foot_h, pitch, depth, rail=0.24, skin='curtain', foot='hazard'):
    """A roller's slats, foot at z 0, across y +/- W/2, front to -X; the bottom rail and the painted foot."""
    y0, y1 = -W / 2, W / 2
    back = 0.05
    # Bottom rail.
    m.box((-depth - 0.22, y0, 0), (back + 0.1, y1, rail), 'steel')
    # The painted foot, a flat plate.
    m.face(((-depth - 0.1, y1, rail), (-depth - 0.1, y0, rail), (-depth - 0.1, y0, rail + foot_h), (-depth - 0.1, y1, rail + foot_h)), foot)
    m.face(((-depth - 0.1, y1, rail + foot_h), (-depth - 0.1, y0, rail + foot_h), (-depth, y0, rail + foot_h + 0.08), (-depth, y1, rail + foot_h + 0.08)), 'steel')
    z = rail + foot_h + 0.08
    prev_x = -depth
    while z < H - 1e-3:
        # Each slat: out, face, back in, the groove.
        a = min(z + pitch * 0.14, H)
        b = min(z + pitch * 0.72, H)
        c = min(z + pitch * 0.86, H)
        e = min(z + pitch, H)
        xo, xi = -depth, -depth * 0.45
        for (x0, z0), (x1, z1), slot in (((xi, z), (xo, a), skin), ((xo, a), (xo, b), skin), ((xo, b), (xi, c), skin), ((xi, c), (xi, e), 'groove')):
            if z1 > z0 + 1e-4:
                m.face(((x0, y1, z0), (x0, y0, z0), (x1, y0, z1), (x1, y1, z1)), slot)
        prev_x = xi
        z = e
    m.face(((prev_x, y0, H), (prev_x, y1, H), (back, y1, H), (back, y0, H)), 'groove')
    # The back, plain.
    m.face(((back, y0, 0), (back, y1, 0), (back, y1, H), (back, y0, H)), skin)


def shutter():
    m = Mesh()
    _curtain(m, OPEN_W, CURTAIN_H, 1.25, 0.46, 0.2)
    return [{'mesh': m, 'uv': ('sheet', OPEN_W, CURTAIN_H), 'tex': 'armoury_shutter', 'size': 1024}]


def exit_shutter():
    m = Mesh()
    _curtain(m, 24.0, HB, 1.3, 0.6, 0.22, skin='curtain2', foot='hazard3')
    return [{'mesh': m, 'uv': ('sheet', 24.0, HB), 'tex': 'armoury_exit_shutter', 'size': 512}]


def lockers():
    """On the left wall: wall at y 0, doors to -Y, along +X from x 0."""
    m = Mesh()
    D, H = LOCKER_D, LOCKER_H
    N = 8
    Lw = LOCKER_W
    m.box((0, -D, 0), (N * Lw, 0, H), 'groove', skip='zY')
    # The sloped cornice over them, as in the image's left.
    top = H + 1.15
    m.face(((0, -D - 0.28, H), (N * Lw, -D - 0.28, H), (N * Lw, -D - 0.28, H + 0.26), (0, -D - 0.28, H + 0.26)), 'steel')
    m.face(((0, -D - 0.28, H), (0, -D, H), (N * Lw, -D, H), (N * Lw, -D - 0.28, H)), 'frame')
    m.face(((0, -D - 0.28, H + 0.26), (N * Lw, -D - 0.28, H + 0.26), (N * Lw, 0, top), (0, 0, top)), 'paint')
    m.face(((0, -D - 0.28, H), (0, -D - 0.28, H + 0.26), (0, 0, top), (0, 0, H)), 'frame')
    for i in range(N):
        x0 = i * Lw + 0.06
        x1 = (i + 1) * Lw - 0.06
        y = -D - 0.05
        # Kick plate, lower door, upper door.
        m.box((x0, y, 0), (x1, -D, 0.22), 'steel', d=1, skip='zZY')
        slot = 'paint' if i % 3 else 'paint2'
        m.box((x0, y - 0.03, 0.28), (x1, -D, 1.74), slot, skip='Y')
        m.box((x0, y - 0.03, 1.82), (x1, -D, H - 0.1), slot, skip='Y')
        # The hazard band over the upper door, as the image: bold enough to carry at pixel 7.
        m.face(((x0, y - 0.05, 3.8), (x1, y - 0.05, 3.8), (x1, y - 0.05, 4.5), (x0, y - 0.05, 4.5)), 'hazard2')
        # Louvres: a dark recess, slats across it.
        for zc, n in ((5.02, 3), (2.28, 3), (0.72, 2)):
            cx = (x0 + x1) / 2
            hw = 0.72
            hh = n * 0.095
            m.face(((cx - hw, y - 0.05, zc - hh), (cx + hw, y - 0.05, zc - hh), (cx + hw, y - 0.05, zc + hh), (cx - hw, y - 0.05, zc + hh)), 'groove')
            for k in range(n):
                z = zc - hh + (k + 0.5) * 2 * hh / n
                m.face(((cx - hw, y - 0.05, z - 0.06), (cx + hw, y - 0.05, z - 0.06), (cx + hw, y - 0.1, z + 0.03), (cx - hw, y - 0.1, z + 0.03)), slot)
                m.face(((cx - hw, y - 0.1, z + 0.03), (cx + hw, y - 0.1, z + 0.03), (cx + hw, y - 0.05, z + 0.06), (cx - hw, y - 0.05, z + 0.06)), 'steel', d=1)
        # The handle.
        hx = x1 - 0.42
        m.box((hx - 0.1, y - 0.1, 3.0), (hx + 0.1, y - 0.03, 3.5), 'groove', d=1, skip='Y')
    return [{'mesh': m}]


def _helmet(m, x, y, z, face=1, d=0):
    r = 0.76
    m.lathe(x, y, z, [(r * 0.84, 0.0), (r, 0.5), (r * 0.94, 0.95), (r * 0.62, 1.32), (0.0, 1.46)], 8, 'helmet', d=d)
    # A T slit in the visor, proud of the dome: red catching in it.
    fy = y + face * (r * 0.97)
    for a, b, c, e in ((-0.5, 0.5, 0.68, 0.82),):
        sp = [(x + a, fy, z + c), (x + b, fy, z + c), (x + b, fy, z + e), (x + a, fy, z + e)]
        m.face(sp if face < 0 else list(reversed(sp)), 'visor', d=d if b > 0.2 else 1)


def _vest(m, x, y, top, h=2.9, w=2.1, face=1):
    """A hung plate carrier, seen from +Y: its back in y, straps and pouches."""
    t = top
    b = top - h
    hw = w / 2
    # Silhouette (x, z), anticlockwise as seen from -Y, but built as seen from the front: the neck's cut, the shoulders, the waist.
    pts = [(x - hw * 0.86, b), (x + hw * 0.86, b), (x + hw * 0.92, b + h * 0.35), (x + hw, t - h * 0.2), (x + hw * 0.62, t), (x + hw * 0.28, t), (x + hw * 0.18, t - h * 0.18),
           (x - hw * 0.18, t - h * 0.18), (x - hw * 0.28, t), (x - hw * 0.62, t), (x - hw, t - h * 0.2), (x - hw * 0.92, b + h * 0.35)]
    m.plate(pts, y - 0.22, y + 0.22, 'vest')
    # Hanger, and two rows of pouches: pale edges in the image.
    m.cyl((x, y, t + 0.02), (x, y, t + 0.34), 0.05, 4, 'steel', d=1, caps=False)
    for k, (zc, hh) in enumerate(((b + h * 0.2, h * 0.14), (b + h * 0.5, h * 0.12))):
        a = 0.03 * k
        for px in (x - hw * 0.46, x + hw * 0.46):
            m.box((px - hw * 0.34 + a, y + 0.22, zc - hh), (px + hw * 0.34 - a, y + 0.42, zc + hh), 'vest2', d=1, skip='y')


def cages():
    """On the right wall: wall at y 0, facing +Y, along +X from x 0. Four bays, 5 long."""
    m = Mesh()
    L, H, D = CAGE_L, CAGE_H, CAGE_D
    m.face(((L, 0.02, 0), (0, 0.02, 0), (0, 0.02, H), (L, 0.02, H)), 'mesh')
    # Ends and lid.
    m.box((-0.16, 0, 0), (0.0, D, H), 'frame', skip='zZyX')
    m.box((L, 0, 0), (L + 0.16, D, H), 'frame', skip='zZyx')
    m.box((0, 0, H - 0.26), (L, D, H), 'steel', skip='y')
    # Front posts and shelves.
    for i in range(5):
        x = i * L / 4
        m.box((x - 0.14, D - 0.28, 0), (x + 0.14, D, H), 'steel', skip='zZy')
        m.box((x - 0.1, 0.02, 0), (x + 0.1, 0.3, H), 'frame', d=1, skip='zZy')
    for z, slot, d_ in ((4.75, 'steel', 0), (1.75, 'steel', 0)):
        m.box((0, 0.02, z - 0.18), (L, D, z), slot, d=d_, skip='y')
    # A low rail and a shelf lip.
    m.box((0, D - 1.2, 4.45), (L, D - 1.1, 4.52), 'steel', d=1, skip='y')
    for i in range(4):
        x = i * 5.0
        # Helmets up top, three to a bay, on the shelf at 5.55; hung vests under, two to a bay, off the rail at 5.05.
        for k in range(3):
            _helmet(m, x + 0.9 + k * 1.6, 1.42, 4.75, d=1 if i == 0 else 0)
        for k, dx in enumerate((1.3, 3.7)):
            _vest(m, x + dx, 1.25, 4.2, h=2.45, w=2.0)
        # Bottom shelf's clutter.
        m.box((x + 0.5, 0.2, 0.0), (x + 2.3, 1.7, 1.0), 'crate', d=1, skip='zy')
        m.box((x + 2.7, 0.2, 0.0), (x + 4.3, 1.9, 1.3 - 0.1 * i), 'crate', d=1, skip='zy')
    # The small red lamp on the shelf's lip (image).
    m.box((16.6, D, 4.42), (16.98, D + 0.06, 4.72), 'redhot')
    return [{'mesh': m}]


def _rifle(m, x, y, z0=1.95, h=3.5, d=0):
    """One long gun on end, muzzle up, seen from -Y: wood stock below, black above. Flat with a little depth; it's far away."""
    k = h / 3.5
    m.face(((x - 0.28, y, z0), (x + 0.28, y, z0), (x + 0.2, y, z0 + 1.05 * k), (x - 0.12, y, z0 + 1.05 * k)), 'wood', d=d)
    m.face(((x - 0.12, y, z0 + 1.05 * k), (x + 0.2, y, z0 + 1.05 * k), (x + 0.26, y, z0 + 1.7 * k), (x + 0.1, y, z0 + 2.05 * k), (x - 0.12, y, z0 + 2.05 * k)), 'gun', d=d)
    m.face(((x - 0.09, y, z0 + 2.05 * k), (x + 0.09, y, z0 + 2.05 * k), (x + 0.06, y, z0 + h), (x - 0.05, y, z0 + h)), 'gun', d=d)
    m.face(((x + 0.14, y - 0.01, z0 + 1.1 * k), (x + 0.3, y - 0.01, z0 + 1.15 * k), (x + 0.26, y - 0.01, z0 + 0.7 * k), (x + 0.14, y - 0.01, z0 + 0.7 * k)), 'gun', d=1)


def racks():
    """Along +X from x 0, wall at y 0, faces -Y. Mirror (scale y -1) for the other wall. Six bays, 5.6 long."""
    m = Mesh()
    L, H, D = RACK_L, RACK_H, RACK_D
    bays = 'RRLRRL'
    m.face(((0, -0.05, 0), (L, -0.05, 0), (L, -0.05, H), (0, -0.05, H)), 'rackback')
    m.box((0, -D, H - 0.34), (L, 0, H), 'frame', skip='Y')
    m.box((0, -D, 1.5), (L, -0.05, 1.72), 'steel', skip='zY')
    for i in range(7):
        x = min(i * 5.6 + 0.17, L - 0.17)
        m.box((x - 0.17, -D, 0), (x + 0.17, 0, H), 'steel', skip='zZY')
    for i, b in enumerate(bays):
        x0 = i * 5.6 + 0.34
        x1 = (i + 1) * 5.6 - 0.02
        if b == 'R':
            # The rail, the rifles, a cabinet under.
            m.box((x0, -D * 0.9, 4.65), (x1, -0.5, 4.8), 'steel', d=1, skip='zZY')
            n = 7
            for k in range(n):
                _rifle(m, x0 + (k + 0.5) * (x1 - x0) / n, -D * 0.62, d=1 if k % 3 == 1 else 0)
            m.box((x0, -D, 0), (x1, -0.1, 1.5), 'crate', skip='zZY')
            m.box((x0 + 0.3, -D - 0.03, 0.75), ((x0 + x1) / 2 - 0.1, -D, 1.35), 'groove', d=1, skip='zZY')
            m.box(((x0 + x1) / 2 + 0.1, -D - 0.03, 0.75), (x1 - 0.3, -D, 1.35), 'groove', d=1, skip='zZY')
        else:
            # A locked lattice door to the floor, a lit edge of frame.
            m.face(((x0, -D + 0.05, 0), (x1, -D + 0.05, 0), (x1, -D + 0.05, H - 0.34), (x0, -D + 0.05, H - 0.34)), 'mesh')
    # Gas bottles at the near end, stood out in front.
    for x, y, h, slot in ((1.0, -D - 0.85, 3.4, 'cyl'), (2.5, -D - 0.75, 3.0, 'cyl'), (4.0, -D - 0.85, 3.4, 'cyl2'), (17.8, -D - 0.8, 3.0, 'cyl')):
        m.lathe(x, y, 0.0, [(0.6, 0.0), (0.6, h - 0.5), (0.22, h - 0.14), (0.22, h)], 8, slot, d=1 if x > 10 else 0)
    # A wheeled cabinet pushed out from a bay, for the broken line along the row.
    m.box((23.0, -D - 2.0, 0.3), (27.2, -D, 2.1), 'crate', skip='zY')
    m.box((23.3, -D - 2.03, 0.9), (27.0, -D - 2.0, 1.8), 'groove', d=1, skip='zY')
    return [{'mesh': m}]


def bench():
    """7 long, 3 wide, centred on its base. It's a heavy work table with a clutter of small things, seen far off."""
    m = Mesh()
    L, W = 7.0, 3.0
    m.box((-L / 2, -W / 2, 1.72), (L / 2, W / 2, 1.96), 'wood')
    m.box((-L / 2 + 0.15, -W / 2 + 0.15, 1.52), (L / 2 - 0.15, W / 2 - 0.15, 1.72), 'steel', skip='Z')
    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = sx * (L / 2 - 0.45), sy * (W / 2 - 0.4)
            m.box((x - 0.2, y - 0.2, 0.0), (x + 0.2, y + 0.2, 1.52), 'steel', skip='zZ')
    m.box((-L / 2 + 0.45, -W / 2 + 0.3, 0.42), (L / 2 - 0.45, W / 2 - 0.3, 0.56), 'steel', d=1)
    # On it: a toolbox, an ammo tin, cases, papers.
    m.box((-2.6, -0.7, 1.96), (-1.0, 0.7, 2.68), 'crate')
    m.box((-0.5, 0.3, 1.96), (0.6, 1.1, 2.3), 'gun')
    m.box((1.2, -1.0, 1.96), (2.9, -0.1, 2.4), 'crate', d=1)
    m.face(((-0.6, -1.1, 1.98), (0.5, -1.0, 1.98), (0.4, -0.2, 1.98), (-0.7, -0.3, 1.98)), 'pale')
    m.cyl((2.0, 0.65, 1.96), (2.0, 0.65, 2.7), 0.22, 6, 'cyl', d=1)
    # A crate under, for mass.
    m.box((-1.0, -0.9, 0.56), (1.6, 0.9, 1.5), 'crate', d=1, skip='z')
    return [{'mesh': m}]


def _crate(m, x0, y0, z0, x1, y1, z1, ribs=2, d=0):
    """A hard case: body, a lip of lid, ribs up the faces, a dark seam."""
    lid = min(0.34, (z1 - z0) * 0.25)
    m.box((x0, y0, z0), (x1, y1, z1 - lid), 'crate', skip='zZ')
    m.box((x0 - 0.05, y0 - 0.05, z1 - lid - 0.07), (x1 + 0.05, y1 + 0.05, z1 - lid), 'groove', d=1, skip='Z')
    m.box((x0 - 0.05, y0 - 0.05, z1 - lid), (x1 + 0.05, y1 + 0.05, z1), 'crate', skip='z')
    for k in range(ribs):
        xr = x0 + (k + 0.5) * (x1 - x0) / ribs
        for a, b, skip in ((y0 - 0.06, y0, 'zZY'), (y1, y1 + 0.06, 'zZy')):
            m.box((xr - 0.13, a, z0 + 0.05), (xr + 0.13, b, z1 - lid - 0.1), 'steel', d=1, skip=skip)


def crates():
    """A stack, x 0 to 8.8 along the wall, centred on y 0: two long cases, one up on them, a short one beside."""
    m = Mesh()
    _crate(m, 0.0, -1.2, 0.0, 3.0, 1.2, 1.6, ribs=3)
    _crate(m, 3.2, -1.2, 0.0, 6.2, 1.2, 1.6, ribs=3)
    _crate(m, 0.3, -1.05, 1.6, 3.0, 1.05, 3.05, ribs=2)
    _crate(m, 6.6, -1.2, 0.0, 8.8, 1.2, 1.25, ribs=2)
    return [{'mesh': m}]


# name -> what it builds; budget; lit-map size; the row's tri ceiling.
PIECES = {
    'armoury_front_shell': {'build': lambda: [dict(front_shell()[0], tex='armoury_front_shell', size=1024), front_floor()], 'budget': 6000},
    'armoury_back_shell': {'build': lambda: [dict(back_shell()[0], tex='armoury_back_shell', size=512), back_floor()], 'budget': 3000},
    'armoury_shutter': {'build': shutter, 'budget': 1500},
    'armoury_exit_shutter': {'build': exit_shutter, 'budget': 1200},
    'armoury_lockers': {'build': lambda: [dict(lockers()[0], tex='armoury_lockers', size=1024)], 'budget': 3000},
    'armoury_cages': {'build': lambda: [dict(cages()[0], tex='armoury_cages', size=1024)], 'budget': 2500},
    'armoury_racks': {'build': lambda: [dict(racks()[0], tex='armoury_racks', size=1024)], 'budget': 2500},
    'armoury_bench': {'build': lambda: [dict(bench()[0], tex='armoury_bench', size=512)], 'budget': 800},
    'armoury_crates': {'build': lambda: [dict(crates()[0], tex='armoury_crates', size=512)], 'budget': 600},
}


# --- Turning a piece into meshes, UVs -------------------------------------------------------------------------------------------------------------------------
def _uv_smart(o, margin=0.012):
    bpy.ops.object.select_all(action='DESELECT')
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=margin, area_weight=0.0, scale_to_bounds=True)
    bpy.ops.object.mode_set(mode='OBJECT')


def _uv_floor(me, spec):
    _, x0, y0, x1, y1 = spec
    uv = me.uv_layers.new(name='UVMap')
    for lo in me.loops:
        c = me.vertices[lo.vertex_index].co
        uv.data[lo.index].uv = ((c.x - x0) / (x1 - x0), (c.y - y0) / (y1 - y0))


def _uv_sheet(me, spec):
    """A roller's texture: the front across the most of it, by height; the back in a strip above."""
    _, W, H = spec
    uv = me.uv_layers.new(name='UVMap')
    for p in me.polygons:
        back = p.normal.x > 0.5
        for li in p.loop_indices:
            c = me.vertices[me.loops[li].vertex_index].co
            u = 0.01 + 0.98 * (c.y + W / 2) / W
            v = (0.78 + 0.2 * c.z / H) if back else (0.01 + 0.75 * c.z / H)
            uv.data[li].uv = (u, v)


def build_part(name, part, kind, loc=(0, 0, 0), scale_y=1):
    """A part's object, its faces' slots mapped to `kind(slot, part)`'s materials (slot -> material, one per distinct)."""
    m = part['mesh']
    me = bpy.data.meshes.new(part.get('tex', name))
    m.bm.normal_update()
    m.bm.to_mesh(me)
    m.bm.free()
    for p in me.polygons:
        p.use_smooth = False
    o = bpy.data.objects.new(part.get('tex', name), me)
    bpy.context.scene.collection.objects.link(o)
    o.location = loc
    if scale_y != 1:
        o.scale = (1, scale_y, 1)
    uvs = part.get('uv')
    if uvs is None:
        _uv_smart(o)
    elif uvs[0] == 'floor':
        _uv_floor(me, uvs)
    else:
        _uv_sheet(me, uvs)
    kind(me, m.slots, part)
    return o


def strip_detail(o, level=1):
    """The phone version (level 1): the faces marked detail gone; same UVs, same textures. Level 2: only what's just there for the bake, gone from every export."""
    me = o.data
    bm = bmesh.new()
    bm.from_mesh(me)
    lay = bm.faces.layers.int.get('detail')
    if lay is not None:
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if f[lay] >= level], context='FACES')
    bm.to_mesh(me)
    bm.free()


def asset_materials(me, slots, part):
    """The exported look: the baked light in emission, nothing for the site's dim fill to add; the lamps by the shared glow materials."""
    tex = part['tex']
    glows = BM.mats(_kit_ref[0])
    name = f'City5BossArmoury{"".join(w.capitalize() for w in tex.split("_")[1:])}' + ('Wet' if part.get('wet') else '')
    if BM.has(tex):
        baked = BM.material(name, base=(0.012, 0.012, 0.012), orm=(1.0, 0.3 if part.get('wet') else 0.7, 0.0), emission=tex, strength=1.0, vcol=False, spec=0.2)
    else:
        baked = BM.material(name, base=(0.2, 0.2, 0.2), orm=(1.0, 0.7, 0.0), vcol=False)  # Not baked yet: grey, so it's obvious.
    order = [baked]
    idx = {}
    for i, s in enumerate(slots):
        if s in GLOW:
            g = glows[GLOW[s]]
            if g not in order:
                order.append(g)
            idx[i] = order.index(g)
        else:
            idx[i] = 0
    for mt in order:
        me.materials.append(mt)
    for p in me.polygons:
        p.material_index = idx[p.material_index]


_kit_ref = [None]


# Each piece's own still, in its own frame: (eye, look, fov). The rider's-distance one, beside the image, is _armoury_room.py's.
STILLS = {
    'armoury_front_shell': ((17.86, 0, 1.45), (27.8, 0, 0.4), 82.0),
    'armoury_back_shell': ((-3.0, 0, 1.45), (38.0, 0, 3.0), 70.0),
    'armoury_shutter': ((-15.0, 0, 1.45 - OPEN_H), (0, 0, 4.5), 62.0),
    'armoury_exit_shutter': ((-20.0, 0, 1.45), (0, 0, 4.0), 62.0),
    'armoury_lockers': ((17.5, -10.0, 1.45), (9.0, 0, 3.0), 72.0),
    'armoury_cages': ((17.0, 10.0, 1.45), (10.0, 0, 3.8), 72.0),
    'armoury_racks': ((8.0, -8.0, 1.45), (15.0, 0, 3.0), 72.0),
    'armoury_bench': ((-7.0, -6.0, 1.45), (0, 0, 1.2), 42.0),
    'armoury_crates': ((11.5, 7.5, 1.45), (4.2, 0, 1.2), 50.0),
}


def asset(name):
    """Exports a piece, lit by the bake, and its phone version, and its still."""
    kit = A.begin()
    _kit_ref[0] = kit
    spec = PIECES[name]
    objs = [build_part(name, p, asset_materials) for p in spec['build']()]
    for o in objs:
        strip_detail(o, 2)
        o.select_set(False)
    e, look, fov = STILLS[name]
    A.finish(kit, name, budget=spec['budget'], eye=e, look_at=look, fov=fov, ambient=(0.1, 0.13, 0.11))
    full = sum(kit.tris(o.data) for o in objs)
    if full > 500:
        for o in objs:
            strip_detail(o)
        lite = sum(kit.tris(o.data) for o in objs)
        path = A.export(name + '.lite')
        print(f'ASSET {name}.lite: {lite} tris, {lite / full:.0%} of {full}, {os.path.getsize(path)} bytes -> {path}')
    else:
        print(f'ASSET {name}: {full} tris, under 500: no phone version')
