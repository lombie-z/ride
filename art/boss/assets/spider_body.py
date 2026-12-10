"""The spider's body, hero (art/boss/ASSETS.md; art/reference/concept-boss-spider.webp): the torn bike and rider on a mass of sinew, dripping. Mass 6 wide, 5 long, z 8.5 to 13.5 over the deck at full height;
the rider's head at 14.6. Origin at the mass's centre, so z 11 with road.py's body_z at 10: place it 1 up from that. +X the way he walks, +Y left; the rider and bike face back at you, turned as the image has them.

Nodes, flat under the root, all with this frame's axes:
    sinew        the mass and what clutches the bike and rider. Four materials by how much each glows: deep, meat, hot, tendon
    bike         torn fairing, wheel, forks, loose cables; `headlight` is its lit lens, its own mesh
    rider        the rider, neck down
    rider_head   helmet, red visor. Origin at the neck, so the site can turn it to look at the player
    drips        the long drips, origin at the mass's underside (z -1.5). Scale its Y down in three as he sags: at 1.2 m they'd be through the deck
    hip_0 .. 7   empties, where each leg's hip goes: road.py's legs' index, extras asset (which glb) and side

blender --background --factory-startup --python art/boss/assets/spider_body.py [-- nostill | quick]     (quick: the near and far stills only, no glb)
"""
import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.abspath(os.path.join(HERE, '..')))
import _bossmats as B  # noqa: E402
import _common as A  # noqa: E402
import road as R  # noqa: E402

NAME = 'spider_body'
BUDGET = 15000
ARGS = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []

BS = 2.4                        # The bike and rider's scale. At life size the helmet's under one block at pixel 7 and the mass swallows them. The image has the bike as long as the mass, its wheel as tall: this is what gets that. (He'd stand 4.3.)
BIKE_YAW = math.radians(218)    # Its nose back at you, 38 degrees off to your right, from how round the front wheel looks in the image.
BIKE_PITCH = math.radians(10)   # Nose down, into the mass.
HEAD_TOP = 3.6                  # 14.6 over the deck
rng = np.random.default_rng(66)


class Part:
    """A mesh being built: its faces, and a colour for each vertex."""

    def __init__(self, name):
        self.name, self.bm, self.cols, self.uvs = name, bmesh.new(), {}, {}

    def v(self, p, c, uv=None):
        vert = self.bm.verts.new(p)
        self.cols[vert] = c
        if uv:
            self.uvs[vert] = uv
        return vert

    def face(self, vs, mat=0):
        f = self.bm.faces.new(vs)
        f.material_index = mat
        return f


def frames(path):
    """Parallel transport along a line: (point, tangent, a, b) for each."""
    pts = [Vector(p) for p in path]
    out = []
    a = None
    for i, p in enumerate(pts):
        t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        if a is None:
            a = t.cross(Vector((0.13, 0.27, 0.95))).normalized()
        a = (a - t * a.dot(t)).normalized()
        out.append((p, t, a, t.cross(a).normalized()))
    return out


def tube(part, path, radii, colour, sides=6, mat=0, squash=1.0, caps=True, M=None):
    """A swept tube. radii per point, or a function of its share along. colour(share, angle) or an (r, g, b)."""
    fr = frames(path)
    n = len(fr)
    rings = []
    along = 0.0
    ustart = float(rng.random())   # (Each its own stretch of the fibres.)
    for i, (p, _t, a, b) in enumerate(fr):
        if i:
            along += (p - fr[i - 1][0]).length
        u = i / max(n - 1, 1)
        r = radii(u) if callable(radii) else radii[i]
        ring = []
        for k in range(sides):
            ang = 2 * math.pi * k / sides
            q = p + a * (math.cos(ang) * r) + b * (math.sin(ang) * r * squash)
            if M is not None:
                q = M @ q
            ring.append(part.v(q, colour(u, ang) if callable(colour) else colour, uv=(ustart + 0.35 * k / sides, along * 0.22)))
        rings.append(ring)
    for x, y in zip(rings, rings[1:]):
        for k in range(sides):
            m = (k + 1) % sides
            part.face((x[k], x[m], y[m], y[k]), mat)
    if caps:
        part.face(list(reversed(rings[0])), mat)
        part.face(rings[-1], mat)


def curve(a, c, b, n):
    """Quadratic, a to b through c's pull."""
    a, c, b = Vector(a), Vector(c), Vector(b)
    return [(1 - t) ** 2 * a + 2 * t * (1 - t) * c + t * t * b for t in (i / (n - 1) for i in range(n))]


def noise3(p, f=1.0, s=0.0):
    return (math.sin(p.x * f * 1.3 + s) * math.cos(p.y * f * 1.7 - s * 0.7) + math.sin(p.y * f * 2.1 + p.z * f * 1.1 + s * 1.3) * 0.7 + math.cos(p.z * f * 2.9 + p.x * f * 2.3 + s * 2.1) * 0.5) / 2.2


# --- Colours -----------------------------------------------------------------------------------------------------------------------------------------------------------------
RAW = (0.95, 0.2, 0.2)
MEAT = (0.62, 0.1, 0.11)
DEEP = (0.26, 0.03, 0.04)
BLACKRED = (0.12, 0.012, 0.016)


def mix(a, b, t):
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


# --- The bike, in its own frame at life size (x nose, y left, z up, ground 0), then BS, yaw, pitch ---------------------------------------------------------------------------
# From where you ride you see its nose and its right side (-y): that's the side that's torn furthest.
def bike_matrix():
    # Put so the rider's helmet tops out at HEAD_TOP. (Helmet top in its frame: 1.87.)
    R_ = Matrix.Rotation(BIKE_YAW, 4, 'Z') @ Matrix.Rotation(BIKE_PITCH, 4, 'Y') @ Matrix.Diagonal((BS, BS, BS, 1.0))
    head = R_ @ Vector((-0.02, 0, 1.87))
    return Matrix.Translation(Vector((0.2, 0.3, HEAD_TOP - head.z))) @ R_


BM = bike_matrix()
BM_INV = BM.inverted()
FW = (1.12, 0.24)   # The front wheel's centre, hung off long forks: low, out in front of the mass.
FW_R = 0.47
SLOT = {'fairing': 0, 'metal': 1, 'tyre': 2, 'seat': 3, 'gore': 4}    # The bike's materials.
FLESH = {'deep': 0, 'meat': 1, 'hot': 2, 'tendon': 3}                 # The sinew's: each glows its own amount, so the dark stays dark and the top strands read in any light.
BLOOD = (0.36, 0.012, 0.018)
# Leg of the rider, each side s (x, y * s, z): thigh, shin. The sinew's wraps follow these.
THIGH = ((-0.24, 0.12, 0.88), (-0.02, 0.34, 0.88), (0.13, 0.46, 0.74))
SHIN = ((0.13, 0.46, 0.74), (0.02, 0.54, 0.46), (-0.07, 0.6, 0.24))


def wheel(part, M, centre, radius, width, spoke_mat, tyre_mat, seg=20, spokes=5, disc=False):
    """Tyre, rim, disc, spokes: the side faces out at +-y. The silhouette's what counts: fat, round, a lit sidewall, a bright rim round the dark. Blood smeared where it's turned through the mass."""
    cx, cz = centre
    prof = [(0.70, -0.32, 0.5), (0.86, -0.46, 1.0), (0.97, -0.34, 0.75), (1.0, 0.0, 0.42), (0.97, 0.34, 0.75), (0.86, 0.46, 1.0), (0.70, 0.32, 0.5)]
    rings = []
    for rr, w, tone in prof:
        ring = []
        for k in range(seg):
            a = 2 * math.pi * k / seg
            smear = max(0.0, math.sin(a * 3.0 + 1.4) * 0.6 + math.sin(a * 7.0 + w * 9) * 0.6)
            c = mix((tone, tone, tone * 1.05), (0.75, 0.05, 0.06), min(1.0, smear * 0.9))
            ring.append(part.v(M @ Vector((cx + math.cos(a) * radius * rr, w * width, cz + math.sin(a) * radius * rr)), c))
        rings.append(ring)
    for a, b in zip(rings, rings[1:]):
        for k in range(seg):
            m = (k + 1) % seg
            part.face((a[k], a[m], b[m], b[k]), tyre_mat)
    # Rim: a lit ring inside the tyre, and spokes across it, each side.
    for side in (-1, 1):
        a = [part.v(M @ Vector((cx + math.cos(2 * math.pi * k / seg) * radius * 0.74, side * width * 0.5, cz + math.sin(2 * math.pi * k / seg) * radius * 0.74)), (1.0, 1.0, 1.0)) for k in range(seg)]
        b = [part.v(M @ Vector((cx + math.cos(2 * math.pi * k / seg) * radius * 0.65, side * width * 0.42, cz + math.sin(2 * math.pi * k / seg) * radius * 0.65)), (0.62, 0.62, 0.68)) for k in range(seg)]
        for k in range(seg):
            m = (k + 1) % seg
            part.face((a[k], a[m], b[m], b[k]), spoke_mat)
        for k in range(spokes):
            ang = 2 * math.pi * k / spokes + side * 0.3
            ang2 = ang + 0.2
            q = [Vector((cx + math.cos(ang) * radius * 0.66, side * width * 0.42, cz + math.sin(ang) * radius * 0.66)),
                 Vector((cx + math.cos(ang2) * radius * 0.66, side * width * 0.42, cz + math.sin(ang2) * radius * 0.66)),
                 Vector((cx + math.cos(ang2 - 1.0) * radius * 0.12, side * width * 0.3, cz + math.sin(ang2 - 1.0) * radius * 0.12)),
                 Vector((cx + math.cos(ang - 1.0) * radius * 0.12, side * width * 0.3, cz + math.sin(ang - 1.0) * radius * 0.12))]
            part.face([part.v(M @ p, (1.0, 1.0, 1.0)) for p in q], SLOT['seat'])
        if disc:
            # The brake disc: a bright washer on its hub, the brightest thing low down.
            n = 12
            o = [part.v(M @ Vector((cx + math.cos(2 * math.pi * k / n) * radius * 0.42, side * width * 0.46, cz + math.sin(2 * math.pi * k / n) * radius * 0.42)), (1.0, 1.0, 1.0)) for k in range(n)]
            i_ = [part.v(M @ Vector((cx + math.cos(2 * math.pi * k / n) * radius * 0.24, side * width * 0.46, cz + math.sin(2 * math.pi * k / n) * radius * 0.24)), (0.78, 0.78, 0.84)) for k in range(n)]
            for k in range(n):
                m = (k + 1) % n
                part.face((o[k], o[m], i_[m], i_[k]), spoke_mat)
    # The hub.
    tube(part, [(cx, -width * 0.3, cz), (cx, width * 0.3, cz)], [radius * 0.16, radius * 0.16], (1.0, 1.0, 1.0), sides=8, mat=SLOT['seat'], M=M)


# The nose's skin: (x, half-width, top, bottom) from its mask back. A half fairing with a blunt mask round the lens and a hood over it, opening to the shoulders.
SHELL = [(0.98, 0.175, 1.09, 0.89), (0.95, 0.225, 1.15, 0.85), (0.87, 0.26, 1.21, 0.8), (0.76, 0.285, 1.25, 0.76), (0.63, 0.305, 1.28, 0.72), (0.5, 0.32, 1.28, 0.69), (0.37, 0.335, 1.26, 0.66), (0.25, 0.34, 1.22, 0.63), (0.14, 0.335, 1.16, 0.6), (0.04, 0.325, 1.1, 0.58)]
# Where it's been ripped away: (x, angle, x radius, angle radius). Angle 0 is its left (+y), 90 its top, 180 its right, the side you see, 270 under.
TEARS = [(0.36, math.radians(212), 0.27, math.radians(52)), (0.66, math.radians(150), 0.13, math.radians(22)), (0.16, math.radians(135), 0.15, math.radians(42)), (0.3, math.radians(-30), 0.22, math.radians(45)), (0.6, math.radians(280), 0.12, math.radians(28))]


def shell_at(x):
    for a, b in zip(SHELL, SHELL[1:]):
        if x >= b[0]:
            t = (x - b[0]) / max(a[0] - b[0], 1e-5)
            return tuple(b[i] + (a[i] - b[i]) * t for i in (1, 2, 3))
    return SHELL[-1][1:]


def shell_point(x, ang, out=0.0):
    hw, top, bot = shell_at(x)
    c, s = math.cos(ang), math.sin(ang)
    px, pz = math.copysign(abs(c) ** 0.8, c), math.copysign(abs(s) ** 0.8, s)
    return Vector((x, px * (hw + out), (top + bot) / 2 + pz * ((top - bot) / 2 + out)))


def tear(x, ang):
    """Above 0: the skin's gone. Noisy, so its edge is ripped rather than cut."""
    v = -2.0
    for cx, ca, rx, ra in TEARS:
        da = (ang - ca + math.pi) % (2 * math.pi) - math.pi
        v = max(v, 1 - ((x - cx) / rx) ** 2 - (da / ra) ** 2)
    return v + 0.5 * noise3(Vector((x * 3.1, math.cos(ang) * 1.7, math.sin(ang) * 1.7)), 5.3, 1.1)


def skin_colour(x, ang):
    """Grime on it, in the vertex colours. The blood and bare metal are whole faces in their own materials (skin_slot), so they keep a hard edge at pixel 7 and don't go grey with the paint's glow."""
    grime = 0.82 + 0.18 * noise3(Vector((x, math.cos(ang), math.sin(ang))), 6.1, 0.4)
    return (grime, grime, grime * 0.98)


def skin_slot(x, ang):
    t = tear(x, ang)
    p = Vector((x, math.cos(ang), math.sin(ang)))
    if t > -0.2:
        return SLOT['metal']
    fleck = noise3(p, 21.3, 0.6)
    if t + 0.3 * fleck > -0.58:                                         # Round the tears.
        return SLOT['gore']
    if noise3(p, 7.7, 2.2) + 0.5 * noise3(p, 15.1, 0.9) > 0.34:         # Splashes.
        return SLOT['gore']
    if -math.sin(ang) + 0.3 * fleck > 0.8 or x + 0.1 * fleck < 0.14:     # Its underside, and its torn back.
        return SLOT['gore']
    return SLOT['fairing']


def fairing_shell(part, M):
    """The nose, ripped: its faces gone where tear() says, one triangle at a time so the edge is jagged. Its back edge is torn off unevenly, to a few long shreds rather than a row of teeth."""
    sides = 26
    rings = []
    last_i = len(SHELL) - 1
    for i, st in enumerate(SHELL):
        ring = []
        for k in range(sides):
            a = 2 * math.pi * k / sides
            x = st[0]
            if i >= last_i - 1:
                x += float(rng.uniform(-0.1, 0.05)) * (1 if i == last_i else 0.4)
            ring.append(part.v(M @ shell_point(x, a), skin_colour(x, a)))
        rings.append(ring)
    for i in range(last_i):
        x0, x1 = SHELL[i][0], SHELL[i + 1][0]
        for k in range(sides):
            m = (k + 1) % sides
            a0, a1 = 2 * math.pi * k / sides, 2 * math.pi * (k + 1) / sides
            xa, aa = x0 * 0.67 + x1 * 0.33, a0 * 0.33 + a1 * 0.67
            xb, ab = x0 * 0.33 + x1 * 0.67, a0 * 0.67 + a1 * 0.33
            if tear(xa, aa) <= 0:
                part.face((rings[i][k], rings[i][m], rings[i + 1][m]), skin_slot(xa, aa))
            if tear(xb, ab) <= 0:
                part.face((rings[i][k], rings[i + 1][m], rings[i + 1][k]), skin_slot(xb, ab))
    # The mask's face: black round the lens.
    bezel = [part.v(M @ shell_point(0.985, 2 * math.pi * k / sides, -0.012), (0.3, 0.3, 0.3)) for k in range(sides)]
    c = part.v(M @ Vector((0.992, 0, 0.99)), (0.3, 0.3, 0.3))
    for k in range(sides):
        m = (k + 1) % sides
        part.face((rings[0][k], rings[0][m], bezel[m], bezel[k]), SLOT['seat'])
        part.face((bezel[k], bezel[m], c), SLOT['seat'])
    # Shreds off the back.
    last = rings[-1]
    inv = M.inverted()
    for k in range(0, sides, 3):
        m = (k + 1) % sides
        lo = inv @ ((Vector(last[k].co) + Vector(last[m].co)) * 0.5)
        ln = float(rng.uniform(0.08, 0.42))
        tip = lo + Vector((-ln, math.copysign(0.05, lo.y), -ln * 0.5))
        part.face((last[m], last[k], part.v(M @ tip, (0.9, 0.9, 0.88))), SLOT['gore'] if k % 2 else SLOT['fairing'])


def panel(part, M, side, x0, x1, top0, top1, y0, depth, flare=0.12, nz=4, holes=()):
    """A torn plate off the fairing's side, hanging, peeling out at its foot. depth: how far down each column goes before it's ripped off, so a few big uneven shreds. White at its top, its foot and hard runs down it in blood."""
    nx = len(depth) - 1
    grid = []
    ph = float(rng.uniform(0, 6))
    for i, d in enumerate(depth):
        u = i / nx
        x = x0 + (x1 - x0) * u
        top = top0 + (top1 - top0) * u
        rip = float(rng.uniform(-0.07, 0.05))
        row = []
        for j in range(nz + 1):
            v = j / nz
            y = side * (y0 + flare * v * v + 0.022 * math.sin(u * 9 + v * 5 + ph))
            tone = 0.84 + 0.16 * math.sin(u * 7 + v * 4 + ph)
            row.append(part.v(M @ Vector((x, y, top + rip - d * v)), (tone, tone, tone * 0.98)))
        grid.append(row)
    for i in range(nx):
        for j in range(nz):
            if (i, j) in holes:
                continue
            u, v = (i + 0.5) / nx, (j + 0.5) / nz
            runs = math.sin(u * 15 + ph) + 0.6 * math.sin(u * 31 + ph * 2)
            gore = (runs > 0.55 and v > 0.2) or v + 0.25 * math.sin(u * 23 + ph) > 0.72
            part.face((grid[i][j], grid[i + 1][j], grid[i + 1][j + 1], grid[i][j + 1]), SLOT['gore'] if gore else SLOT['fairing'])


def fender(part, M):
    """The mudguard: a pale arc over the tyre, torn and bloodied at its tail."""
    n = 8
    cx, cz = FW
    rows = []
    for t in np.linspace(math.radians(32), math.radians(150), n):
        r = FW_R * 1.1
        c, s = math.cos(float(t)), math.sin(float(t))
        rows.append([part.v(M @ Vector((cx + c * r * ry, y, cz + s * r * ry)), (0.88, 0.87, 0.85)) for y, ry in ((-0.13, 0.95), (0.0, 1.05), (0.13, 0.95))])
    for i, (a, b) in enumerate(zip(rows, rows[1:])):
        for k in range(2):
            part.face((a[k], a[k + 1], b[k + 1], b[k]), SLOT['gore'] if i >= n - 3 else SLOT['fairing'])


def blood_on_skin(part, M):
    """Runs down the nose and splats on it, standing just proud: hard dark red on white, what holds at pixel 7 as a stain."""
    for k in range(9):
        ang = float(rng.uniform(math.radians(95), math.radians(235)))
        x0 = float(rng.uniform(0.6, 0.93))
        ln = float(rng.uniform(0.25, 0.5))
        w = float(rng.uniform(0.018, 0.04))
        n = 4
        l_, r_ = [], []
        for i in range(n):
            u = i / (n - 1)
            x = x0 - ln * u
            a2 = ang + 0.5 * u * (1 if ang > math.radians(180) else 1)
            c = shell_point(x, a2, 0.008)
            ww = w * (1 - 0.8 * u)
            q = Vector((0, -math.sin(a2), math.cos(a2)))
            l_.append(part.v(M @ (c + q * ww), (1.0, 1.0, 1.0)))
            r_.append(part.v(M @ (c - q * ww), (1.0, 1.0, 1.0)))
        for i in range(n - 1):
            part.face((l_[i], r_[i], r_[i + 1], l_[i + 1]), SLOT['gore'])
    for k in range(11):
        x = float(rng.uniform(0.3, 0.95))
        a = float(rng.uniform(math.radians(60), math.radians(240)))
        r = float(rng.uniform(0.02, 0.055))
        c = part.v(M @ shell_point(x, a, 0.01), (1.0, 1.0, 1.0))
        ring = []
        for i in range(5):
            t = 2 * math.pi * i / 5
            ring.append(part.v(M @ shell_point(x + math.cos(t) * r, a + math.sin(t) * r * 4 * float(rng.uniform(0.7, 1.3)), 0.01), (1.0, 1.0, 1.0)))
        for i in range(5):
            part.face((ring[i], ring[(i + 1) % 5], c), SLOT['gore'])


def cable(part, M, a, b, sag, r, col, mat, end=True):
    """A loose cable: a slack, kinked line from where it's torn out, a plug on its end."""
    pts = curve(a, ((Vector(a) + Vector(b)) * 0.5) + Vector(sag), b, 8)
    for i in range(1, 7):
        pts[i] = pts[i] + Vector((math.sin(i * 1.9 + a[0] * 9) * 0.018, math.cos(i * 2.3 + a[1] * 9) * 0.018, 0))
    tube(part, pts, [r] * len(pts), col, sides=3, mat=mat, caps=False, M=M)
    if end:
        d = (pts[-1] - pts[-2]).normalized()
        tube(part, [pts[-1], pts[-1] + d * 0.055], [r * 1.9, r * 1.6], (0.75, 0.75, 0.78), sides=4, mat=mat, M=M)


def make_bike(M, mats):
    part = Part('bike')
    MAT = SLOT
    fairing_shell(part, M)
    blood_on_skin(part, M)
    # What's left of the belly panels: a big white rag hanging over the mass on the side you see, a smaller one behind it, one each on the far side.
    panel(part, M, -1, 0.52, -0.3, 0.74, 0.86, 0.335, [0.32, 0.62, 0.4, 0.78, 0.48, 0.56, 0.9, 0.36], flare=0.13, holes=((3, 1), (5, 2)))
    panel(part, M, -1, -0.24, -0.66, 0.84, 0.76, 0.3, [0.2, 0.46, 0.26, 0.5, 0.2], flare=0.1, nz=3, holes=((1, 2),))
    panel(part, M, 1, 0.46, -0.22, 0.74, 0.84, 0.335, [0.28, 0.5, 0.74, 0.34, 0.66, 0.3], flare=0.12, nz=3)
    fender(part, M)
    # Front wheel, hung off long forks: bright stanchions, the eye's way from the lens to the tyre.
    wheel(part, M, FW, FW_R, 0.25, MAT['metal'], MAT['tyre'], seg=24, spokes=5, disc=True)
    for side in (-1, 1):
        tube(part, [(0.62, side * 0.15, 0.92), (0.82, side * 0.16, 0.62), (0.98, side * 0.165, 0.42)], [0.05, 0.055, 0.055], (1.0, 1.0, 1.0), sides=6, mat=MAT['metal'], M=M)
        tube(part, [(0.95, side * 0.165, 0.47), (FW[0], side * 0.165, FW[1])], [0.072, 0.062], (0.2, 0.2, 0.23), sides=6, mat=MAT['metal'], M=M)
        # Mirror stalk: bent, its head still on.
        tube(part, [(0.62, side * 0.3, 1.2), (0.66, side * 0.46, 1.27)], [0.012, 0.012], (0.1, 0.1, 0.1), sides=3, mat=MAT['seat'], caps=False, M=M)
        tube(part, [(0.67, side * 0.42, 1.27), (0.65, side * 0.53, 1.28)], [0.04, 0.03], (0.3, 0.3, 0.33), sides=4, mat=MAT['seat'], M=M)
    # Bars: to hold on to.
    tube(part, [(0.32, -0.42, 1.14), (0.36, 0, 1.08), (0.32, 0.42, 1.14)], [0.03, 0.04, 0.03], (0.1, 0.1, 0.1), sides=5, mat=MAT['seat'], M=M)
    # Screen: a short smoked blade over the hood.
    tube(part, [(0.78, 0, 1.22), (0.66, 0, 1.33), (0.56, 0, 1.36)], [0.13, 0.155, 0.1], (0.3, 0.33, 0.4), sides=6, mat=MAT['seat'], squash=0.22, M=M)
    # Inside the tears: black guts, and the bare frame across them, so what shows through's dark with metal in it.
    tube(part, [(0.86, 0, 1.0), (0.55, 0, 0.98), (0.18, 0, 0.9)], [0.13, 0.2, 0.23], (0.5, 0.5, 0.55), sides=6, mat=MAT['seat'], squash=1.25, M=M)
    for side in (-1, 1):
        tube(part, [(0.62, side * 0.05, 1.0), (0.32, side * 0.28, 0.92), (-0.1, side * 0.24, 0.72), (-0.42, side * 0.18, 0.78)], [0.035, 0.04, 0.04, 0.03], (1.0, 1.0, 1.0), sides=4, mat=MAT['metal'], M=M)
    # Tank and tail: dark, torn open.
    tube(part, [(0.32, 0, 0.98), (0.06, 0, 1.04), (-0.2, 0, 0.98)], [0.17, 0.24, 0.19], (0.28, 0.28, 0.32), sides=8, mat=MAT['metal'], M=M)
    tube(part, [(-0.2, 0, 0.92), (-0.5, 0, 0.92), (-0.86, 0, 1.08)], [0.17, 0.14, 0.05], (0.3, 0.3, 0.34), sides=6, mat=MAT['seat'], M=M)
    # Engine: a block in the guts, exhaust.
    tube(part, [(0.1, 0, 0.42), (0.1, 0, 0.78)], [0.25, 0.22], (0.3, 0.3, 0.34), sides=6, mat=MAT['metal'], M=M)
    tube(part, [(0.05, 0.22, 0.42), (-0.4, 0.28, 0.38), (-0.92, 0.3, 0.62)], [0.05, 0.06, 0.08], (0.55, 0.55, 0.58), sides=6, mat=MAT['metal'], M=M)
    # Rear wheel: mostly buried, what's seen of it's a dark arc.
    wheel(part, M, (-0.68, 0.32), 0.38, 0.17, MAT['metal'], MAT['tyre'], seg=14, spokes=0)
    # Cables: torn out of the opened nose and the frame, hanging free in the gap between the wheel and the mass and down over it. Black mostly, a pale one, a dull red one, a plug on the end. (Thicker than the drips.)
    runs = [((0.66, -0.2, 0.78), (0.6, -0.34, -0.02), 'seat', (0.3, 0.3, 0.33)), ((0.6, -0.26, 0.74), (0.52, -0.46, -0.3), 'metal', (0.6, 0.58, 0.5)), ((0.54, -0.28, 0.72), (0.68, -0.3, 0.12), 'gore', (1.0, 1.0, 1.0)),
            ((0.46, -0.3, 0.74), (0.42, -0.56, -0.42), 'seat', (0.25, 0.25, 0.28)), ((0.38, -0.3, 0.76), (0.24, -0.54, -0.1), 'seat', (0.7, 0.7, 0.75)), ((0.28, -0.32, 0.74), (0.16, -0.62, -0.5), 'gore', (1.0, 1.0, 1.0)),
            ((0.16, -0.32, 0.72), (0.02, -0.66, -0.26), 'seat', (0.3, 0.3, 0.33)), ((-0.02, -0.33, 0.7), (-0.2, -0.7, -0.5), 'metal', (0.32, 0.32, 0.36)), ((0.32, 0.3, 0.72), (0.2, 0.5, -0.4), 'seat', (0.3, 0.3, 0.33))]
    for k, (a, b, slot, col) in enumerate(runs):
        cable(part, M, a, b, (float(rng.uniform(-0.06, 0.06)), a[1] * 0.3, float(rng.uniform(-0.1, 0.0))), 0.024 + 0.006 * (k % 2), col, MAT[slot])
    # Blood strings off the rags' shreds and the tyre: short, this part isn't scaled.
    for x, y, z, ln in ((0.3, -0.42, 0.14, 0.5), (0.05, -0.44, 0.08, 0.5), (-0.1, -0.43, 0.3, 0.6), (0.42, -0.43, 0.38, 0.5), (-0.45, -0.39, 0.5, 0.75), (FW[0] - 0.04, 0.0, FW[1] - FW_R, 0.34)):
        tube(part, [(x, y, z + 0.02), (x, y, z - ln * 0.4), (x + 0.006, y, z - ln)], [0.024, 0.009, 0.004], (1.0, 1.0, 1.0), sides=3, mat=MAT['gore'], caps=False, M=M)
    return part, MAT


def make_lens(M, mat):
    part = Part('headlight')
    # One wide lens, rounded off, as the image has it. Its own mesh, the site's lit part.
    hw, hh = 0.15, 0.08
    x, z = 0.998, 0.992
    c = part.v(M @ Vector((x + 0.008, 0, z)), (1, 1, 1))
    ring = []
    n = 16
    for k in range(n):
        a = 2 * math.pi * k / n
        ca, sa = math.cos(a), math.sin(a)
        ring.append(part.v(M @ Vector((x, math.copysign(abs(ca) ** 0.5, ca) * hw, z + math.copysign(abs(sa) ** 0.5, sa) * hh)), (1, 1, 1)))
    for k in range(n):
        part.face((ring[k], ring[(k + 1) % n], c), 0)
    return part


# --- The rider -----------------------------------------------------------------------------------------------------------------------------------------------------------------
def armour(u, ang):
    return mix((0.5, 0.52, 0.58), (0.17, 0.17, 0.2), 0.5 + 0.5 * math.sin(ang * 3 + u * 9))


def make_rider(M):
    part = Part('rider')
    # (Seat at x -0.15, z 0.85.) Hips, up the spine, leaning on to the bars. Blood soaked up from the hips to the chest.
    spine = [(-0.28, 0, 0.9), (-0.25, 0, 1.08), (-0.18, 0, 1.28), (-0.1, 0, 1.44), (-0.06, 0, 1.53)]
    tube(part, spine, [0.17, 0.155, 0.19, 0.2, 0.07], lambda u, a: mix(armour(u, a), BLOOD, max(0.0, 0.95 - u * 2.1)), sides=12, squash=0.72, M=M)
    # Shoulders, the plates on them.
    for s in (-1, 1):
        tube(part, [(-0.1, s * 0.12, 1.45), (-0.08, s * 0.26, 1.46), (-0.06, s * 0.33, 1.42)], [0.09, 0.115, 0.075], armour, sides=8, M=M)
        # Arm to the bar.
        tube(part, [(-0.06, s * 0.33, 1.42), (0.03, s * 0.42, 1.24), (0.16, s * 0.38, 1.17), (0.3, s * 0.39, 1.16)], [0.075, 0.062, 0.058, 0.05], armour, sides=7, M=M)
        tube(part, [(0.28, s * 0.39, 1.16), (0.36, s * 0.39, 1.16)], [0.06, 0.05], (0.1, 0.1, 0.12), sides=6, M=M)
        # Thigh, knee out, shin hanging, boot off to the side: he's hanging off it, his legs over the mass, as the image.
        tube(part, [(p[0], s * p[1], p[2]) for p in THIGH], [0.11, 0.095, 0.075], lambda u, a: mix(armour(u, a), BLOOD, 0.35 * u + 0.25), sides=8, M=M)
        tube(part, [(p[0], s * p[1], p[2]) for p in SHIN], [0.075, 0.07, 0.055], lambda u, a: mix(armour(u, a), BLOOD, 0.3 + 0.35 * u), sides=8, M=M)
        tube(part, [(-0.12, s * 0.6, 0.22), (0.09, s * 0.62, 0.15)], [0.06, 0.055], (0.1, 0.1, 0.12), sides=6, M=M)
    return part


def make_head(M_neck, mats):
    """Helmet, in the neck's frame: 0.34 tall, the face plate and the wide red bar. 1 = visor."""
    part = Part('rider_head')
    profile = [(0.0, 0.0), (0.09, 0.0), (0.135, 0.05), (0.15, 0.12), (0.152, 0.2), (0.135, 0.28), (0.09, 0.335), (0.0, 0.355)]
    seg = 14
    rings = []
    for r, z in profile:
        ring = []
        for k in range(seg):
            a = 2 * math.pi * k / seg
            x = math.cos(a)
            # Longer to the front, pointing +x, a chin.
            stretch = 1.16 if x > 0 else 1.0
            chin = 0.03 * max(0.0, x) * max(0.0, 1 - z / 0.14)
            ring.append(part.v(M_neck @ Vector((x * r * stretch + chin, math.sin(a) * r * 0.94, z)), (0.62, 0.64, 0.68) if z > 0.2 or x < 0.4 else (0.34, 0.34, 0.38)))
        rings.append(ring)
    for a, b in zip(rings, rings[1:]):
        for k in range(seg):
            m = (k + 1) % seg
            part.face((a[k], a[m], b[m], b[k]), 0)
    part.face(list(reversed(rings[0])), 0)
    # The visor: a dark band round the front and the bright bar in it, standing proud so it holds at pixel 7. Bigger than life: it's six pixels from where you sit.
    def band(z0, z1, half, out, mat, col):
        n = 6
        a0 = [part.v(M_neck @ Vector((math.cos(t) * (0.152 * 1.16 + out), math.sin(t) * (0.152 * 0.94 + out), z0)), col) for t in np.linspace(-half, half, n)]
        a1 = [part.v(M_neck @ Vector((math.cos(t) * (0.15 * 1.16 + out), math.sin(t) * (0.15 * 0.94 + out), z1)), col) for t in np.linspace(-half, half, n)]
        for k in range(n - 1):
            part.face((a0[k], a0[k + 1], a1[k + 1], a1[k]), mat)

    band(0.09, 0.28, 1.15, 0.006, 0, (0.03, 0.03, 0.035))
    band(0.115, 0.255, 1.04, 0.014, 1, (1, 1, 1))     # (Taller than life too: much under a block high at 24 m and it comes and goes.)
    return part


# --- The sinew ---------------------------------------------------------------------------------------------------------------------------------------------------------------------
# Three things make it read as the image's knot rather than sticks on a lump: every strand curves; it's thin against black, the lump itself nearly black and strands going in depth (AO hard on what's under);
# and a few pale tendons over the red. The nose, lens and front wheel are kept clear, bar a few strands that cross on purpose.
LEG_NEAR = BM @ Vector((0.0, -0.52, 0.5))
TENDON = (1.0, 0.76, 0.66)
HOT = (1.0, 0.16, 0.14)


def mass_point(d, fine=True):
    """Where the mass's surface is in direction d (unit): not a ball. A shelf under the bike, as wide as the hips, bellying down to where the hanging wedges start. Cut back in front of the wheel, so that hangs clear of it, and dished where the rider's near leg lies over it."""
    d = Vector(d)
    zn = max(-1.0, min(1.0, d.z))
    rho = math.sqrt(max(0.0, 1 - zn * zn))
    hx, hy = (d.x / rho, d.y / rho) if rho > 1e-5 else (0.0, 0.0)
    jag = 1 + 0.2 * noise3(d, 3.1, 0.7) + (0.16 * noise3(d, 8.3, 3.1) if fine else 0.0)
    rim = 0.55 * noise3(d, 1.9, 4.2)        # (So the shelf's edge isn't a line.)
    if zn >= 0:
        z, rad = -0.3 + rim + 0.95 * zn, rho ** 0.8
    else:
        z, rad = -0.3 + rim * (1 + zn) + zn * 1.1, rho ** 1.15
        z -= 0.45 * max(0.0, noise3(d, 6.7, 2.0)) ** 1.2 * -zn
    da = (math.atan2(hy, hx) - BIKE_YAW + math.pi) % (2 * math.pi) - math.pi
    rad *= 1 - 0.55 * math.exp(-((da / 0.7) ** 2))
    near = math.exp(-((((math.atan2(hy, hx) % (2 * math.pi)) - math.pi) / 1.0) ** 2))
    rad *= 1 - 0.14 * near
    p = Vector((hx * rad * 2.5 * jag, hy * rad * 3.0 * jag, z + (0.12 * noise3(d, 9.1, 1.1) if fine else 0.0)))
    p.z -= 0.55 * near
    if zn > 0:
        p.z -= 0.5 * zn * math.exp(-(((p.x - LEG_NEAR.x) ** 2 + (p.y - LEG_NEAR.y) ** 2) / 2.6))
    return p


def make_mass(part):
    bm2 = bmesh.new()
    bmesh.ops.create_icosphere(bm2, subdivisions=2, radius=1.0)
    vmap = {}
    for v in bm2.verts:
        d = v.co.normalized()
        p = mass_point(d)
        # Nearly black: it's the dark between the strands, not a thing of its own.
        c = mix(BLACKRED, DEEP, min(1.0, max(0.0, 0.35 + 1.0 * noise3(d, 7.3, 1.7))))
        vmap[v] = part.v(p, c, uv=(math.atan2(d.y, d.x) / (2 * math.pi) * 3.0, p.z * 0.25))
    for f in bm2.faces:
        part.face([vmap[v] for v in f.verts])
    bm2.free()


def on_mass(rng_, zmin=-1.0, zmax=1.0, k=0.96):
    while True:
        d = Vector(rng_.normal(size=3)).normalized()
        if zmin <= d.z <= zmax:
            return mass_point(d) * k


VIEW = Vector((1.0, -0.03, 0.33)).normalized()     # The way you look at him, from the deck.
WHEEL_W, LENS_W = BM @ Vector((FW[0], 0, FW[1])), BM @ Vector((0.98, 0, 1.0))


def kept_clear(pts, sight=True):
    """Does this line stay off the wheel, the nose's front and the lens, and from your side not cross in front of them?"""
    pts = [Vector(p) for p in pts]
    dense = list(pts) + [a.lerp(b, 0.5) for a, b in zip(pts, pts[1:])]
    for p in dense:
        q = BM_INV @ p
        if abs(q.y) < 0.21 and (q.x - FW[0]) ** 2 + (q.z - FW[1]) ** 2 < (FW_R * 1.22) ** 2:
            return False
        if q.x > 0.7 and abs(q.y) < 0.36 and 0.7 < q.z < 1.4:
            return False
        if sight:
            for c, r in ((WHEEL_W, FW_R * BS * 1.02), (LENS_W, 0.8)):
                d = p - c
                t = d.dot(VIEW)
                if t < 0.2 and (d - VIEW * t).length < r:
                    return False
    return True


def wander(a, c, b, n, amp, f=1.0):
    """A curve with slow bends in it, its ends where they were put."""
    pts = curve(a, c, b, n)
    axis = Vector(b) - Vector(a)
    if axis.length < 1e-3:
        return pts
    t = axis.normalized()
    p1 = t.cross(Vector((0.31, 0.53, 0.79))).normalized()
    p2 = t.cross(p1)
    ph1, ph2 = float(rng.uniform(0, 6.28)), float(rng.uniform(0, 6.28))
    k = amp * min(1.0, axis.length / 1.6)
    for i in range(1, n - 1):
        u = i / (n - 1)
        env = math.sin(math.pi * u) ** 0.6
        pts[i] = pts[i] + (p1 * math.sin(u * f * 6.28 + ph1) + p2 * 0.7 * math.cos(u * f * 7.3 + ph2)) * k * env
    return pts


def lit(col, hi=None):
    """Its own value range: a wet crest down one side, near black under it. The crest's at a different turn on each, so half of them catch whichever way you look."""
    hi = hi or mix(col, (1.0, 0.62, 0.55), 0.3)
    lo = mix(col, BLACKRED, 0.8)
    ph = float(rng.uniform(0, 6.28))

    def f(_u, ang):
        return mix(lo, hi, max(0.0, math.cos(ang - ph)) ** 1.4)

    return f


def rounded(pts):
    """Its corners taken off."""
    p = [Vector(q) for q in pts]
    return [p[0]] + [p[i] * 0.5 + (p[i - 1] + p[i + 1]) * 0.25 for i in range(1, len(p) - 1)] + [p[-1]]


def flesh_slot(col):
    if col == TENDON:
        return FLESH['tendon']
    if col in (HOT, RAW):
        return FLESH['hot']
    return FLESH['meat'] if col == MEAT else FLESH['deep']


def sinew(part, pts, r0, col, hi=None, sides=3, end=0.15, spindle=False):
    """A strand down a line: tapering, swelling a little, thin where it lets go. spindle: thin at both ends, for what lies in the mass: a blunt start's a chip of straw."""
    def rad(u):
        wob_ = 1 + 0.22 * math.sin(u * 11 + r0 * 40)
        if spindle:
            return r0 * max(0.08, math.sin(math.pi * (0.04 + 0.92 * u) ** 0.8)) ** 0.8 * wob_
        return r0 * (1.0 - (1.0 - end) * u) * wob_

    tube(part, rounded(pts), rad, lit(col, hi), sides=sides, caps=False, mat=flesh_slot(col))


def fork(part, pts, r0, col, hi=None, spread=0.6, n=4):
    """A branch off a strand, so it spreads like a root rather than ends."""
    i = int(rng.integers(max(1, len(pts) // 3), max(2, len(pts) - 1)))
    a = Vector(pts[i])
    t = (Vector(pts[min(i + 1, len(pts) - 1)]) - Vector(pts[i - 1])).normalized()
    d = (t + Vector(rng.normal(size=3)) * 0.8).normalized()
    b = a + d * spread * float(rng.uniform(0.6, 1.3))
    line = wander(a, a + d * spread * 0.5 + Vector((0, 0, -0.1)), b, n, 0.1)
    if kept_clear(line):
        sinew(part, line, r0, col, hi)


def lying(part, n, zmin, zmax, r_lo, r_hi, cols, lift=1.03, spans=(0.5, 1.3), rings=7, forks=0.0, sides=3, drop=0.35):
    """Strands over the mass, on its surface and curving along it, running mostly downhill and letting go at their ends."""
    made = 0
    guard = 0
    while made < n and guard < n * 8:
        guard += 1
        d0 = Vector(rng.normal(size=3)).normalized()
        if not (zmin <= d0.z <= zmax):
            continue
        d1 = (d0 + Vector(rng.normal(size=3)) * float(rng.uniform(*spans)) * 0.6 + Vector((0, 0, -drop))).normalized()
        d2 = (d0 + d1 + Vector(rng.normal(size=3)) * 0.35).normalized()
        side_ = d0.cross(d1).normalized()
        curl, turns, ph = float(rng.uniform(0.12, 0.3)), float(rng.uniform(0.7, 1.2)), float(rng.uniform(0, 6.28))
        pts = []
        for i in range(rings):
            u = i / (rings - 1)
            # (Quadratic on directions, then out to the surface.)
            q = ((1 - u) ** 2 * d0 + 2 * u * (1 - u) * d2 + u * u * d1)
            q = (q + side_ * curl * math.sin(u * 6.28 * turns + ph) * math.sin(math.pi * u) ** 0.5).normalized()
            p = mass_point(q, fine=False) * (lift - 0.2 * (2 * u - 1) ** 4)     # (Both ends go back into it: what stands free's a quill.)
            pts.append(p)
        if not kept_clear(pts):
            continue
        made += 1
        r0 = float(rng.uniform(r_lo, r_hi))
        col = cols[int(rng.integers(len(cols)))]
        sinew(part, pts, r0, col, sides=sides, spindle=True)
        if rng.random() < forks:
            fork(part, pts, r0 * 0.6, col, spread=0.75)


def wedges(part, n):
    """The heavy flesh hanging off its underside, the mass's silhouette: uneven tapered tongues, streaked. Their tips are where the long drips start."""
    tips = []
    for k in range(n):
        for _try in range(8):
            az = 2 * math.pi * (k + float(rng.uniform(-0.4, 0.4))) / n
            rr = float(rng.uniform(0.3, 0.88))
            top = Vector((math.cos(az) * rr * 2.15, math.sin(az) * rr * 2.5, -0.95))
            ln = float(rng.uniform(1.0, 1.65))
            tip = top + Vector((float(rng.uniform(-0.3, 0.3)), float(rng.uniform(-0.3, 0.3)), -ln))
            tip.z = max(tip.z, -2.55)
            pts = wander(top + Vector((0, 0, 0.25)), top.lerp(tip, 0.5) + Vector((float(rng.uniform(-0.2, 0.2)), float(rng.uniform(-0.2, 0.2)), 0)), tip, 6, 0.14, f=0.7)
            if kept_clear(pts):
                break
        else:
            continue
        w = float(rng.uniform(0.42, 0.72))
        ph = float(rng.uniform(0, 6.28))
        tone = RAW if k % 2 else MEAT

        def col(u, a, ph=ph, tone=tone):
            streak = math.cos(a * 2 + ph + u * 3)
            return mix(mix(BLACKRED, DEEP, 0.5), tone, min(1.0, max(0.0, streak + 0.15) * 1.4))

        tube(part, pts, lambda u, w=w: w * min(1.0, 0.25 + u * 3.5) * (1 - u) ** 1.0 + 0.02, col, sides=5, caps=False, squash=float(rng.uniform(0.6, 0.95)), mat=FLESH['meat'])
        tips.append(tip)
    return tips


def flows(part, tips, each):
    """The knot's grain: long curved strands off the mass's shoulders, running down over it and drawing together into each hanging tongue. Thick and dark first, thin and hot on top; now and then a pale one."""
    cols = [DEEP, MEAT, DEEP, MEAT, RAW, MEAT, HOT, RAW, HOT, HOT]
    for tip in tips:
        azt = math.atan2(tip.y, tip.x)
        foot = Vector((tip.x * 0.22, tip.y * 0.22, -1.0)).normalized()
        for j in range(each):
            layer = j / max(each - 1, 1)
            for _try in range(4):
                az = azt + float(rng.normal()) * 0.7
                zs = float(rng.uniform(-0.1, 0.8))
                rh = math.sqrt(1 - zs * zs)
                d0 = Vector((math.cos(az) * rh, math.sin(az) * rh, zs))
                side_ = d0.cross(Vector((0, 0, 1))).normalized()
                curl, turns, ph = float(rng.uniform(0.1, 0.3)), float(rng.uniform(0.6, 1.3)), float(rng.uniform(0, 6.28))
                lift = 0.98 + 0.14 * layer
                pts = []
                for i in range(7):
                    u = i / 6
                    q = (d0.lerp(foot, u ** 1.3) + side_ * curl * math.sin(u * 6.28 * turns + ph) * (1 - u * 0.6)).normalized()
                    p = mass_point(q, fine=False) * (lift - 0.18 * max(0.0, 1 - u * 3))
                    k = max(0.0, (u - 0.45) / 0.55)
                    pts.append(p.lerp(tip + Vector((0, 0, 0.22 * (1 - layer))), k * k * (3 - 2 * k)))
                if kept_clear(pts):
                    break
            else:
                continue
            r0 = 0.15 - 0.1 * layer + float(rng.uniform(-0.012, 0.012))
            col = TENDON if rng.random() < 0.08 and layer > 0.6 else cols[int(layer * 9.99)]
            sinew(part, pts, r0, col, spindle=True)


def wrap(part, M, path, rad0, rad1, turns, r0, col, n=12, hi=None):
    """Sinew wound round a limb, in the bike's frame: it's what binds him in."""
    pts = curve(*path, n)
    fr = frames(pts)
    ph = float(rng.uniform(0, 6.28))
    out = []
    for i, (p, _t, a, b) in enumerate(fr):
        u = i / (n - 1)
        th = ph + turns * 6.283 * u
        rr = (rad0 + (rad1 - rad0) * u) * 1.12
        out.append(M @ (p + a * math.cos(th) * rr + b * math.sin(th) * rr))
    tube(part, out, lambda u: r0 * (1 - 0.5 * u), lit(col, hi), sides=3, caps=False, mat=flesh_slot(col))


def make_sinew(M_bike, hips):
    part = Part('sinew')
    make_mass(part)
    tips = wedges(part, 12)
    # Over the mass, deepest first: thick and dark, then red, then thin and hot on top. What's on top of what's what makes the depth, with the AO.
    lying(part, 14, -0.75, 1.0, 0.13, 0.22, [DEEP, MEAT, DEEP], lift=0.99, rings=5, sides=4, spans=(0.5, 1.1))
    flows(part, tips, 8)
    lying(part, 58, -0.9, 1.0, 0.04, 0.075, [HOT, RAW, MEAT, HOT], lift=1.13, rings=6, spans=(0.3, 0.7), forks=0.0, drop=0.2)
    # The hips: no socket to see, just the mass's sinew pulling into each, so each leg's torn out of it.
    for h in hips:
        c = Vector(h)
        for k in range(4):
            for _try in range(10):
                s = on_mass(rng, -0.6, 0.6, k=0.9)
                e = c + Vector(rng.normal(size=3)) * 0.3
                line = wander(s, (s + e) * 0.5 + Vector((0, 0, 0.3)), e, 5, 0.14)
                if (s - c).length < 2.6 and kept_clear(line):
                    sinew(part, line, float(rng.uniform(0.1, 0.18)), RAW if k % 2 else MEAT, sides=3, end=0.3)
                    break
    # What climbs the bike: up from the mass on to its frame, tank and tail, through the rags and into the tears. In the bike's frame, life size: where they grip.
    grips = [(-0.2, s * 0.15, 1.08) for s in (-1, 1)] + [(-0.3, s * 0.1, 0.98) for s in (-1, 1)] + [(0.02, s * 0.3, 0.9) for s in (-1, 1)] + [(0.0, s * 0.36, 0.6) for s in (-1, 1)]
    grips += [(0.25, -0.3, 0.8), (0.36, -0.25, 0.82), (0.45, -0.28, 0.76), (0.18, -0.32, 0.9), (-0.42, -0.2, 1.0), (-0.62, -0.1, 1.04), (-0.78, 0.0, 1.08), (0.1, 0.0, 1.22), (0.25, 0.3, 0.82)]
    for k in range(32):
        g = grips[k % len(grips)]
        end = M_bike @ (Vector(g) + Vector(rng.normal(size=3)) * 0.04)
        for _try in range(6):
            s = on_mass(rng, 0.0, 0.85)
            pts = wander(s, (s + end) * 0.5 + Vector((0, 0, float(rng.uniform(0.0, 0.5)))), end, 7, 0.16)
            if kept_clear(pts):
                break
        else:
            continue
        r0 = float(rng.uniform(0.05, 0.095))
        col = HOT if rng.random() < 0.35 else (RAW if rng.random() < 0.6 else MEAT)
        sinew(part, pts, r0, col)
        if k % 3 == 0:
            fork(part, pts, r0 * 0.55, col, spread=0.5)
    # In over the big rag, out through its holes: threaded.
    for g0, g1 in (((0.26, -0.44, 0.1), (0.1, -0.3, 0.6)), ((-0.06, -0.47, 0.05), (-0.04, -0.32, 0.52)), ((0.4, -0.45, 0.25), (0.3, -0.28, 0.66)), ((0.12, -0.47, 0.32), (0.34, -0.3, 0.76)), ((-0.2, -0.46, 0.2), (-0.12, -0.3, 0.8))):
        a, b = M_bike @ Vector(g0), M_bike @ Vector(g1)
        s = on_mass(rng, -0.3, 0.3)
        s = a + (s - a) * 0.5
        sinew(part, wander(s, a, b, 7, 0.08) , 0.07, HOT, sides=3)
    # What binds him: wound round his thighs and shins, thicker on the side you see, and over his hips; up from the mass to his knees and boots, into his belly. All in the bike's frame.
    for s, wraps in ((-1, 3), (1, 1)):
        th = [Vector((p[0], s * p[1], p[2])) for p in THIGH]
        sh = [Vector((p[0], s * p[1], p[2])) for p in SHIN]
        for _ in range(wraps):
            wrap(part, M_bike, th, 0.11, 0.08, float(rng.uniform(1.6, 2.6)), 0.085, HOT if rng.random() < 0.6 else RAW)
            wrap(part, M_bike, sh, 0.075, 0.056, float(rng.uniform(1.8, 2.8)), 0.075, RAW if rng.random() < 0.6 else HOT)
        for _ in range(3):
            end = M_bike @ (sh[int(rng.integers(3))] + Vector(rng.normal(size=3)) * 0.04)
            m = on_mass(rng, 0.0, 0.9)
            m = end + (m - end).normalized() * min((m - end).length, 1.8)
            sinew(part, wander(m, (m + end) * 0.5, end, 6, 0.14), float(rng.uniform(0.06, 0.1)), RAW, end=0.25)
    wrap(part, M_bike, [Vector((-0.34, 0, 0.84)), Vector((-0.27, 0, 1.0)), Vector((-0.2, 0, 1.18))], 0.2, 0.2, 2.6, 0.07, HOT, n=14)
    for k, g in enumerate(((-0.02, -0.1, 1.2), (0.0, 0.1, 1.25), (-0.04, -0.03, 1.38), (-0.06, 0.14, 1.32), (-0.05, -0.2, 1.08), (0.0, 0.2, 1.05))):
        end = M_bike @ Vector(g)
        low = M_bike @ Vector((float(rng.uniform(-0.3, 0.1)), g[1] * 1.6, 0.72))
        sinew(part, wander(low, (low + end) * 0.5 + (M_bike.to_3x3() @ Vector((0.12, 0, 0))), end, 6, 0.09), 0.055, HOT if k % 2 else RAW, end=0.3)
    # A few pale tendons, big ones, forking down over the mass on the side you see: the values the image has under the rag.
    for g0, g1 in (((0.1, -0.44, 0.22), (-0.02, -0.58, -0.5)), ((0.34, -0.42, 0.1), (0.3, -0.5, -0.55)), ((-0.3, -0.42, 0.42), (-0.36, -0.6, -0.42)), ((0.52, -0.34, 0.4), (0.56, -0.36, -0.48))):
        a, b = M_bike @ Vector(g0), M_bike @ Vector(g1)
        b.z = max(b.z, -2.5)
        pts = wander(a, a.lerp(b, 0.5) + Vector((-0.2, 0.0, 0.1)), b, 7, 0.14)
        sinew(part, pts, 0.11, TENDON, hi=(1.0, 0.92, 0.84), sides=4, end=0.12)
        fork(part, pts, 0.06, TENDON, hi=(1.0, 0.9, 0.82), spread=0.8)
        fork(part, pts, 0.05, TENDON, hi=(1.0, 0.9, 0.82), spread=0.6)
    # A few strands across the wheel: it's held too.
    for g0, g1 in (((FW[0] - 0.24, -0.15, FW[1] - 0.3), (FW[0] - 0.6, -0.2, FW[1] - 0.05)), ((FW[0] - 0.05, -0.16, FW[1] - 0.48), (FW[0] - 0.62, -0.25, FW[1] - 0.32)), ((FW[0] + 0.05, 0.15, FW[1] - 0.45), (FW[0] - 0.55, 0.2, FW[1] - 0.3))):
        a, b = M_bike @ Vector(g0), M_bike @ Vector(g1)
        sinew(part, wander(b, (a + b) * 0.5, a, 5, 0.08), 0.06, RAW, end=0.25)
    # Spiky dead branches, out the sides, black against the arena: the image's left. Bent, not poles.
    for k in range(8):
        d = Vector((float(rng.uniform(-0.8, 0.8)), float(rng.choice((-1, 1))) * float(rng.uniform(0.6, 1.0)), float(rng.uniform(-0.6, 0.15)))).normalized()
        a = mass_point(d) * 0.9
        b = a + d * float(rng.uniform(0.6, 1.35)) + Vector((0, 0, float(rng.uniform(-0.8, 0.0))))
        pts = wander(a, a.lerp(b, 0.5) + Vector((0, 0, 0.18)), b, 5, 0.12)
        if not kept_clear(pts):
            continue
        tube(part, rounded(pts), lambda u: 0.085 * (1 - 0.9 * u), lit(DEEP, MEAT), sides=3, caps=False, mat=FLESH['deep'])
        fork(part, pts, 0.04, DEEP, hi=MEAT, spread=0.65, n=3)
    return part, tips


def make_drips(tips, n_med, n_thin):
    """Long thin ones, of every length, off the wedges' tips and the belly; a few heavier. Red enough to show on the arena's dark, darker down them; beads on some, a drop or two let go. The image's are half as long again as the mass is tall."""
    part = Part('drips')
    root_z = -1.5
    top_col, low_col = (0.8, 0.07, 0.07), (0.36, 0.02, 0.025)

    def col(u, _a):
        return mix(top_col, low_col, min(1.0, u * 1.4))

    def one(top, ln, r0, sides=3):
        dx, dy = float(rng.uniform(-0.05, 0.05)), float(rng.uniform(-0.05, 0.05))
        pts = [top + Vector((0, 0, 0.3)), top + Vector((dx * 0.4, dy * 0.4, -ln * 0.2)), top + Vector((dx, dy, -ln * 0.55)), top + Vector((dx * 1.2, dy * 1.2, -ln))]
        tube(part, pts, [r0, r0 * 0.42, r0 * 0.26, r0 * 0.14], col, sides=sides, caps=False)
        return pts[-1]

    made = []
    for k, t in enumerate(tips):
        if k % 2:
            # A heavy one: what's still there at 24 m, where a block's 0.4 m and the thin ones only twinkle.
            ln = float(rng.uniform(3.2, 6.2))
            pts = [t + Vector((0, 0, 0.35)), t + Vector((0, 0, -ln * 0.35)), t + Vector((float(rng.uniform(-0.04, 0.04)), float(rng.uniform(-0.04, 0.04)), -ln * 0.7)), t + Vector((float(rng.uniform(-0.06, 0.06)), float(rng.uniform(-0.06, 0.06)), -ln))]
            tube(part, pts, [float(rng.uniform(0.16, 0.22)), 0.1, 0.075, 0.03], col, sides=3, caps=False)
            made.append(pts[-1])
        else:
            made.append(one(t, float(rng.uniform(1.4, 4.8)), float(rng.uniform(0.06, 0.095))))
    for k in range(n_med):
        d = Vector((float(rng.uniform(-0.8, 0.8)), float(rng.uniform(-0.85, 0.85)), float(rng.uniform(-1.0, -0.5)))).normalized()
        made.append(one(mass_point(d) * 0.9, float(rng.uniform(1.8, 4.6)), float(rng.uniform(0.06, 0.085))))
    for k in range(n_thin):
        if k % 3 == 0:
            t = tips[int(rng.integers(len(tips)))] + Vector((float(rng.uniform(-0.2, 0.2)), float(rng.uniform(-0.2, 0.2)), 0.3))
        else:
            d = Vector((float(rng.uniform(-0.85, 0.85)), float(rng.uniform(-0.9, 0.9)), float(rng.uniform(-1.0, -0.4)))).normalized()
            t = mass_point(d) * 0.88
        made.append(one(t, float(rng.uniform(0.7, 4.4)) ** 1.0 * (0.6 if k % 2 else 1.0), float(rng.uniform(0.04, 0.06))))
    # Beads on the ends of some; and drops, fallen off.
    for k, e in enumerate(made):
        if k % 4 == 0:
            tube(part, [e + Vector((0, 0, 0.1)), e + Vector((0, 0, -0.1)), e + Vector((0, 0, -0.2))], [0.014, 0.05, 0.012], low_col, sides=3, caps=False)
        elif k % 4 == 2:
            g = e + Vector((0, 0, -float(rng.uniform(0.4, 1.4))))
            tube(part, [g + Vector((0, 0, 0.16)), g + Vector((0, 0, -0.06)), g + Vector((0, 0, -0.14))], [0.01, 0.045, 0.01], low_col, sides=3, caps=False)
    for v in part.bm.verts:
        v.co.z -= root_z
    return part, root_z


# --- Shading: painted light. AO from everything against everything, hard where the strands lie on each other: the black between them is what makes the knot ------------------------------
def finish_part(kit, part, mats, smooth=True, bvh=None, ao=True, floor=0.45):
    bm = part.bm
    order = list(bm.verts)
    cols = np.array([part.cols[v] for v in order], float)
    me = kit.mesh_from(part.name, bm, mats, smooth=smooth, recalc=True)
    if ao and bvh is not None:
        dirs = rng.normal(size=(10, 3))
        dirs /= np.linalg.norm(dirs, axis=1)[:, None]
        for i, v in enumerate(me.vertices):
            n = v.normal
            o = v.co + n * 0.05
            hit = 0
            for d in dirs:
                d = Vector(d)
                if d.dot(n) < 0:
                    d = -d
                if bvh.ray_cast(o, d, 1.2)[0] is not None:
                    hit += 1
            cols[i] *= floor + (1 - floor) * (1 - hit / 10) ** 1.3
    kit.set_vcol_rgb(me, cols)
    if part.uvs:
        lay = me.uv_layers.new(name='UVMap')
        uv_by_vert = [part.uvs.get(v, (0.0, 0.0)) for v in order]
        for lp in me.loops:
            lay.data[lp.index].uv = uv_by_vert[lp.vertex_index]
    return me


def tex_fibres():
    """512, tiling: wet fibres running along V, pale tendon among the red, dark in the gaps. Multiplied by the vertex colours, which carry the value: this only breaks it up, close to."""
    n = 512
    r = np.random.default_rng(13)
    # Each column's own brightness, at several widths, wandering slowly up the V.
    out = np.zeros((n, n))
    for cells, amp in ((24, 0.5), (64, 0.3), (160, 0.2)):
        lat = r.random((cells, 16))
        ys = np.arange(n) / n * 16
        y0 = ys.astype(int)
        fy = (ys - y0)[:, None]
        col = lat[:, y0 % 16] * (1 - fy.T) + lat[:, (y0 + 1) % 16] * fy.T   # cells x n
        xs = np.arange(n) / n * cells
        x0 = xs.astype(int)
        fx = xs - x0
        out += amp * (col[x0 % cells] * (1 - fx)[:, None] + col[(x0 + 1) % cells] * fx[:, None])
    v = np.clip((out.T - 0.5) * 2.4 + 0.5, 0, 1)   # rows x columns
    # Dark gaps, red, then pale along the crests. (Near white on the whole, so the pale tendons' colours get through.)
    dark, red, pale = np.array((0.35, 0.16, 0.16)), np.array((0.92, 0.72, 0.7)), np.array((1.0, 0.96, 0.92))
    k = v[..., None]
    rgb = np.where(k < 0.6, dark + (red - dark) * (k / 0.6), red + (pale - red) * ((k - 0.6) / 0.4))
    rgba = np.concatenate([rgb, np.ones((n, n, 1))], axis=2)
    return np.clip(rgba, 0, 1)


def build(kit, lite=False):
    hips = []
    empties = []
    # Road.py's hips, in this frame: x along, y left (its across is + right), z from body_z 10 to this origin at 11.
    for leg in R.spider_legs():
        h = leg['hip']
        hips.append((h[0], -h[1], h[2] - R.SPIDER['body_z'] - 1.0))
    M_bike = BM

    kit.register_texture('spider_fibres', tex_fibres)
    flesh_mats = [
        B.material('City5BossSpiderSinew', base='spider_fibres', orm=(1.0, 0.3, 0.0), emission=(0.3, 0.02, 0.02), strength=0.06, spec=0.6),
        B.material('City5BossSpiderSinewMeat', base='spider_fibres', orm=(1.0, 0.3, 0.0), emission=(0.42, 0.03, 0.03), strength=0.09, spec=0.6),
        B.material('City5BossSpiderSinewHot', base='spider_fibres', orm=(1.0, 0.26, 0.0), emission=(0.9, 0.07, 0.06), strength=0.24, spec=0.7),
        B.material('City5BossSpiderTendon', base='spider_fibres', orm=(1.0, 0.28, 0.0), emission=(0.95, 0.55, 0.46), strength=0.34, spec=0.7),
    ]
    drip_mat = B.material('City5BossSpiderDrip', base=(1.0, 1.0, 1.0), orm=(1.0, 0.14, 0.0), emission=(0.5, 0.02, 0.02), strength=0.22, spec=0.8)
    fairing = B.material('City5BossSpiderFairing', base=(0.92, 0.92, 0.94), orm=(1.0, 0.32, 0.0), emission=(0.9, 0.88, 0.84), strength=0.36, spec=0.6)
    gore = B.material('City5BossSpiderGore', base=(0.42, 0.018, 0.024), orm=(1.0, 0.2, 0.0), emission=(0.42, 0.015, 0.02), strength=0.2, spec=0.7)
    metal = B.material('City5BossSpiderMetal', base=(0.72, 0.72, 0.78), orm=(1.0, 0.38, 0.25), emission=(0.62, 0.63, 0.7), strength=0.3)   # (Little metalness: no environment on the ring to reflect, it goes black.)
    tyre = B.material('City5BossSpiderTyre', base=(0.14, 0.14, 0.16), orm=(1.0, 0.55, 0.0), emission=(0.03, 0.03, 0.036), strength=0.4)
    seat = B.material('City5BossSpiderBlack', base=(0.06, 0.06, 0.07), orm=(1.0, 0.45, 0.2))
    plate = B.material('City5BossSpiderArmour', base=(0.5, 0.52, 0.58), orm=(1.0, 0.36, 0.55), emission=(0.2, 0.22, 0.28), strength=0.3)
    m = B.mats(kit)
    lens_mat = m['floodlight']
    visor_mat = m['visor']

    bike_part, _ = make_bike(M_bike, None)
    lens_part = make_lens(M_bike, None)
    rider_part = make_rider(M_bike)
    neck_w = M_bike @ Vector((-0.04, 0, 1.51))
    # The head: its own frame at the neck, facing the way the player comes: -X in this frame, whatever the bike's doing. (Its mesh is built with nose along +x, so turned.)
    R_head = Matrix.Rotation(math.pi, 4, 'Z') @ Matrix.Rotation(math.radians(6), 4, 'Y') @ Matrix.Diagonal((BS, BS, BS, 1.0))
    head_part = make_head(R_head, None)
    sinew_part, tips = make_sinew(M_bike, hips)
    drip_part, drip_z = make_drips(tips, 4, 40)

    # AO: all against all, in the mass's frame. (BVH from everything but the drips.)
    def world_tris(p, off=None):
        vs = [Vector(v.co) + (off or Vector()) for v in p.bm.verts]
        idx = {v: i for i, v in enumerate(p.bm.verts)}
        return vs, [tuple(idx[x] for x in f.verts) for f in p.bm.faces]

    all_v, all_f = [], []
    for p, off in ((sinew_part, None), (bike_part, None), (rider_part, None), (head_part, Vector(neck_w))):
        vs, fs = world_tris(p, off)
        base = len(all_v)
        all_v += vs
        all_f += [tuple(i + base for i in f) for f in fs]
    bvh = BVHTree.FromPolygons(all_v, all_f)

    objs = {}
    objs['sinew'] = A.obj(finish_part(kit, sinew_part, flesh_mats, bvh=bvh, ao=True, floor=0.1), 'sinew')
    objs['bike'] = A.obj(finish_part(kit, bike_part, [fairing, metal, tyre, seat, gore], bvh=bvh, ao=True, smooth=True, floor=0.35), 'bike')
    objs['headlight'] = A.obj(finish_part(kit, lens_part, [lens_mat], ao=False), 'headlight')
    objs['rider'] = A.obj(finish_part(kit, rider_part, [plate], bvh=bvh, ao=True), 'rider')
    head_me = finish_part(kit, head_part, [plate, visor_mat], ao=False)
    objs['rider_head'] = A.obj(head_me, 'rider_head', loc=tuple(neck_w))
    objs['drips'] = A.obj(finish_part(kit, drip_part, [drip_mat], ao=False), 'drips', loc=(0, 0, drip_z))
    names = ['spider_leg_front', 'spider_leg_mid_a', 'spider_leg_mid_b', 'spider_leg_back']
    for i, h in enumerate(hips):
        e = bpy.data.objects.new(f'hip_{i}', None)
        bpy.context.scene.collection.objects.link(e)
        e.location = h
        e['asset'] = names[i >> 1]
        e['side'] = 1 if R.spider_legs()[i]['hip'][1] > 0 else -1
        empties.append(e)
    # Silence linters on the unused.
    _ = Euler
    return objs


kit = A.begin()
objs = build(kit)
tris = sum(kit.tris(o.data) for o in objs.values() if o.type == 'MESH')
print('PARTS', {k: kit.tris(o.data) for k, o in objs.items()})
# How the body's seen: from the deck about 24 m back and below, as the image has it. Near and far, at pixel 7, is what the approval sheet compares.
CLOSE = {'eye': (-11.0, 0.9, -3.4), 'look_at': (0.0, -0.1, 0.1), 'fov': 42.0}
FAR = {'eye': (-30.0, 2.0, -10.0), 'look_at': (0, 0, 0.0), 'fov': 42.0}
if 'nostill' in ARGS:
    A._check(kit, NAME, BUDGET)
    path = A.export(NAME)
    print(f'ASSET {NAME}: {tris} tris (budget {BUDGET}), {os.path.getsize(path)} bytes -> {path}')
else:
    # The turnaround: from where you ride (0, -X looking on), round, with a cold light over and a warm one under so the form shows. (Only for these: the glb has no lamps.)
    sun = bpy.data.objects.new('TurnSun', bpy.data.lights.new('TurnSun', 'SUN'))
    bpy.context.scene.collection.objects.link(sun)
    sun.data.energy = 2.4
    sun.data.color = (0.68, 0.8, 1.0)
    sun.rotation_euler = Euler((math.radians(50), 0, math.radians(120)))
    fill = bpy.data.objects.new('TurnFill', bpy.data.lights.new('TurnFill', 'SUN'))
    bpy.context.scene.collection.objects.link(fill)
    fill.data.energy = 1.0
    fill.data.color = (0.7, 0.75, 1.0)
    fill.rotation_euler = Euler((math.radians(115), 0, math.radians(-90)))
    amb = (0.018, 0.026, 0.05)
    A.still(f'{NAME}-close', ambient=amb, **CLOSE)
    A.still(f'{NAME}-far', ambient=amb, **FAR)
    if 'quick' in ARGS:
        print('QUICK', tris)
        raise SystemExit(0)
    for az in (0, 60, 90, 180, 270):
        a = math.radians(az)
        eye = (-math.cos(a) * 15.5, -math.sin(a) * 15.5, 2.2)
        A.still(f'{NAME}-turn-{az:03d}', eye=eye, look_at=(0, 0, 0.2), fov=50.0, ambient=amb)
    bpy.data.objects.remove(sun)
    bpy.data.objects.remove(fill)
    A.finish(kit, NAME, budget=BUDGET, ambient=(0.08, 0.11, 0.2), **FAR)
# The phone's: the same, each mesh cut to about 60%. Nothing thin's lost: a collapse goes for what's flat.
for o in objs.values():
    if o.type == 'MESH' and o.name not in ('headlight',):
        d = o.modifiers.new('Lite', 'DECIMATE')
        d.ratio = 0.6
bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get()
lite = 0
for o in objs.values():
    if o.type == 'MESH':
        ev = o.evaluated_get(dg)
        me2 = ev.to_mesh()
        me2.calc_loop_triangles()
        lite += len(me2.loop_triangles)
        ev.to_mesh_clear()
A.export(NAME + '.lite')
print(f'ASSET {NAME}.lite: {lite} tris ({lite / tris:.0%})')
