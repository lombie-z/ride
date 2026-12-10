"""What a broken leg ends in (art/boss/ASSETS.md, spider_stump; SITE.md: on a hit, break at the target, drop what's below, swap this in). Two nodes, each with its origin at the joint, at radius 1:
scale it by the leg's size there (target's socket_size).

    stump      Stays on the leg, as a child of `knee` at target's position. Points along +X: raw flesh torn into flaps, a splinter of pale bone, sinews hanging down. Twitching's the site's.
    break_cap  Goes with what falls, as a child of `target`. The same tear, facing -X, to close the piece's top end.

blender --background --factory-startup --python art/boss/assets/spider_stump.py
"""
import math
import os
import sys

import bmesh
import numpy as np
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _bossmats as B  # noqa: E402
import _common as A  # noqa: E402

NAME = 'spider_stump'
RAW = (0.72, 0.14, 0.14)
DARK = (0.3, 0.03, 0.04)
BONE = (0.95, 0.88, 0.76)


class Painter:
    """Faces and a colour per vertex."""

    def __init__(self):
        self.bm = bmesh.new()
        self.cols = {}

    def v(self, p, c):
        vert = self.bm.verts.new(p)
        self.cols[vert] = c
        return vert

    def face(self, vs):
        return self.bm.faces.new(vs)


def ring(pt, x, r, n, col, wobble=None):
    out = []
    for k in range(n):
        a = 2 * math.pi * k / n
        rr = r * (1 + (wobble(a) if wobble else 0))
        out.append(pt.v((x, math.cos(a) * rr, math.sin(a) * rr), col))
    return out


def band(pt, a, b):
    n = len(a)
    for k in range(n):
        m = (k + 1) % n
        pt.face((a[k], a[m], b[m], b[k]))


def strand(pt, start, end, r0, sag, col, sides=3, segs=3):
    """A tapering sinew, hanging: start to end, drooping."""
    s, e = Vector(start), Vector(end)
    rings = []
    for i in range(segs + 1):
        t = i / segs
        p = s.lerp(e, t) + Vector((0, 0, -sag * math.sin(t * math.pi)))
        r = max(r0 * (1 - t * 0.85), 0.012)
        ring_v = []
        for k in range(sides):
            a = 2 * math.pi * k / sides
            ring_v.append(pt.v((p.x, p.y + math.cos(a) * r, p.z + math.sin(a) * r), col))
        rings.append(ring_v)
    for a, b in zip(rings, rings[1:]):
        band(pt, a, b)
    pt.face(list(reversed(rings[0])))
    pt.face(rings[-1])


def tear(pt, sign, seed, depth=0.5):
    """A short collar of flesh running out into flaps, its end raw, with a dark hollow where the leg was. sign: which way along X."""
    rng = np.random.default_rng(seed)
    n = 9
    collar = ring(pt, -0.12 * sign, 0.86, n, RAW)
    lip = ring(pt, 0.18 * sign, 0.92, n, RAW, wobble=lambda a: 0.05 * math.sin(3 * a + seed))
    band(pt, collar, lip)
    # Flaps: each a torn tongue off the lip, its own length.
    for k in range(n):
        m = (k + 1) % n
        a0, b0 = lip[k], lip[m]
        ln = float(rng.uniform(0.22, 1.0)) * depth * 1.8
        mid = (Vector(a0.co) + Vector(b0.co)) * 0.5
        rad = Vector((0, mid.y, mid.z)).normalized()
        tip = mid + Vector((sign * ln, 0, 0)) + rad * float(rng.uniform(-0.1, 0.25))
        t = pt.v(tip, DARK if rng.random() < 0.5 else RAW)
        pt.face((a0, b0, t))
    # The hollow: a dark throat, set back.
    throat = ring(pt, -0.05 * sign, 0.42, 6, DARK)
    c = pt.v((0.1 * sign, 0, 0), RAW)
    for k in range(6):
        pt.face((throat[k], throat[(k + 1) % 6], c))
    return lip


def build(kit, part):
    pt = Painter()
    if part == 'stump':
        tear(pt, 1, 3, depth=0.6)
        # Back into the knob, so it sits in it whatever the angle.
        back = ring(pt, -0.6, 0.72, 9, DARK)
        collar = ring(pt, -0.12, 0.85, 9, RAW)
        band(pt, back, collar)
        pt.face(list(reversed(back)))
        # A splinter of bone, out of the middle: a thin white thing, what catches at pixel 7.
        base = [pt.v((0.0, 0.16 * math.cos(a), 0.16 * math.sin(a) + 0.08), BONE) for a in (0.0, 2.1, 4.2)]
        tip = pt.v((1.25, 0.1, 0.34), BONE)
        for k in range(3):
            pt.face((base[k], base[(k + 1) % 3], tip))
        # Sinews, hanging.
        for y, z, xe, ze, r0 in ((0.5, -0.3, 0.9, -1.5, 0.11), (-0.35, -0.45, 0.6, -2.0, 0.13), (0.1, -0.6, 1.1, -1.1, 0.09), (-0.6, 0.1, 1.2, -0.9, 0.08)):
            strand(pt, (0.1, y, z), (xe, y * 1.05, ze), r0, 0.22, DARK if r0 > 0.1 else RAW)
    else:
        tear(pt, -1, 9, depth=0.45)
        back = ring(pt, 0.5, 0.7, 9, DARK)
        collar = ring(pt, 0.12, 0.85, 9, RAW)
        band(pt, collar, back)
        pt.face(list(back))
        for y, z, xe, ze, r0 in ((0.4, -0.3, -0.8, -0.9, 0.09), (-0.4, 0.2, -1.0, -0.6, 0.08)):
            strand(pt, (-0.05, y, z), (xe, y, ze), r0, 0.2, RAW)
    bm = pt.bm
    order = list(bm.verts)
    cols = [pt.cols[v] for v in order]
    flesh = B.material('City5BossSpiderFlesh', base=(0.78, 0.5, 0.5), orm=(1.0, 0.38, 0.0), emission=(0.45, 0.2, 0.2), strength=0.22, spec=0.6)
    me = kit.mesh_from(f'{NAME}.{part}', bm, [flesh], smooth=False)
    kit.set_vcol_rgb(me, np.array(cols, float))
    return me


kit = A.begin()
stump = A.obj(build(kit, 'stump'), 'stump')
cap = A.obj(build(kit, 'break_cap'), 'break_cap')
tris = kit.tris(stump.data) + kit.tris(cap.data)
if tris > 400:
    raise RuntimeError(f'{NAME}: {tris} tris over its 400')
# (Side by side for the still, then back on the joint for the glb.)
cap.location = (0, 3.2, 0)
A.still(NAME, eye=(1.8, -4.5, 1.3), look_at=(0.5, 1.4, -0.1), fov=50.0, ambient=(0.16, 0.2, 0.3))
cap.location = (0, 0, 0)
path = A.export(NAME)
print(f'ASSET {NAME}: {tris} tris (budget 400), {os.path.getsize(path)} bytes -> {path}')
