"""The shrine fallen on L2's outer lane: split, its panels strewn over 30 m, the niche whole with its floor 6 up, facing the inner lane's stop, cables hanging. concept-boss-stage2's left, without the old knight.
The same panels as reliquary.py's, from _shrine.parts. Origin on the road under its middle, +X with the traffic, +Y to the inner lane: nothing past y 5.2, so the inner lane's clear.
Objects: Niche (the ending walks to it), Heap (the rest), Cables. Spark_* empties for the FX. Run: blender --background --factory-startup --python art/boss/assets/reliquary_wreck.py"""
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _shrine as S  # noqa: E402
import _common as A  # noqa: E402

NAME = 'reliquary_wreck'
TEX = 'reliquary_wreck_bake'
kit = A.begin()
bpy.data.objects.remove(bpy.data.objects['City5'])
mats = S.bake_materials(kit)
S.CANDLE_KEEP, S.FLAME_KEEP = 0.34, 0.16
ps = S.parts(seed=3, lite=True)
ps.pop('_trail_ends')
rng = random.Random(21)
Y_MAX, Y_MIN = 5.2, -5.7


def bbox(g):
    vs = [v.co for v in g.bm.verts]
    lo = Vector([min(c[i] for c in vs) for i in range(3)])
    hi = Vector([max(c[i] for c in vs) for i in range(3)])
    return lo, hi


def laid(target, g, x, y, eul, sink=0.06, z=None):
    """Puts part g (as built) with its middle at (x, y), turned, resting on the road (or its underside at z)."""
    lo, hi = bbox(g)
    c = (lo + hi) / 2
    # eul: (yaw, tip, roll). A panel's built facing -y: yaw 180 faces it to +Y, the inner lane, who's looking. Tip 90 lays it flat, face up.
    r = Matrix.Rotation(math.radians(eul[0]), 4, 'Z') @ Matrix.Rotation(math.radians(-eul[1]), 4, 'X') @ Matrix.Rotation(math.radians(eul[2]), 4, 'Y')
    m = r @ Matrix.Translation(-c)
    pts = [m @ v.co for v in g.bm.verts]
    base = (z if z is not None else 0.0) - min(p.z for p in pts) - sink
    # Kept on the outer lane: the inner lane's clear, the rail's not gone through.
    lo_y, hi_y = y + min(p.y for p in pts), y + max(p.y for p in pts)
    if hi_y > Y_MAX:
        y -= hi_y - Y_MAX
    elif lo_y < Y_MIN:
        y += Y_MIN - lo_y
    target.add(g, Matrix.Translation((x, y, base)) @ m)
    return Matrix.Translation((x, y, base)) @ m


def shell(g, r, ang, l, seed):
    """A bent riveted plate: an arc of armour, as the heap in stage2's image, about its own centre, lying open side down. Black with gold at its edges from the bake's wear."""
    rn = random.Random(seed)
    n = 8
    rings = []
    t = 0.13
    for i in range(n + 1):
        a = -ang / 2 + ang * i / n
    outer0, inner0, outer1, inner1 = [], [], [], []
    for i in range(n + 1):
        a = -ang / 2 + ang * i / n
        j = rn.uniform(-0.04, 0.04)
        outer0.append(g.bm.verts.new((r * math.sin(a), -l / 2, r * math.cos(a) + j)))
        outer1.append(g.bm.verts.new((r * math.sin(a), l / 2 + rn.uniform(-0.3, 0.3) * (i % 2), r * math.cos(a) + j)))
        inner0.append(g.bm.verts.new(((r - t) * math.sin(a), -l / 2, (r - t) * math.cos(a) + j)))
        inner1.append(g.bm.verts.new(((r - t) * math.sin(a), l / 2, (r - t) * math.cos(a) + j)))
    for i in range(n):
        g._face((outer0[i], outer0[i + 1], outer1[i + 1], outer1[i]), 'plate')
        g._face((inner0[i + 1], inner0[i], inner1[i], inner1[i + 1]), 'dark')
        g._face((outer0[i], inner0[i], inner0[i + 1], outer0[i + 1]), 'frame')
        g._face((outer1[i + 1], inner1[i + 1], inner1[i], outer1[i]), 'frame')
    for o in (outer0, outer1):
        pass
    g._face((outer0[0], outer1[0], inner1[0], inner0[0]), 'frame')
    g._face((inner0[-1], inner1[-1], outer1[-1], outer0[-1]), 'frame')
    for i in range(1, n):
        a = -ang / 2 + ang * i / n
        for y in (-l / 2 + 0.2, -l / 4, l / 4, l / 2 - 0.2):
            g.rivet((r * math.sin(a), y, r * math.cos(a)), (math.sin(a), 0, math.cos(a)), 0.07, 'frame')


heap = S.G()
# The body stands where it fell: chassis down on one track, turned, deck low. Niche in the same frame, its floor 6 up, its mouth to the inner lane's stop.
body = Matrix.Translation((-2.0, 0.1, -2.0)) @ Matrix.Rotation(math.radians(-8), 4, 'Z') @ Matrix.Rotation(math.radians(5), 4, 'Y') @ Matrix.Rotation(math.radians(5), 4, 'X')
heap.add(ps['Chassis']['g'], body)
niche = S.G()
niche.add(ps['Niche']['g'], body)
for k in ('Panel_RearLowerL', 'Panel_DeckRowL', 'Panel_RearLowerR'):
    if k in ps:
        niche.add(ps[k]['g'], body)
# The tower, split off and thrown forward: it lies along the road on its side, its top ahead, its broken end against the chassis.
laid(heap, ps['Tower']['g'], 7.4, -1.4, (0, 0, 80), sink=1.4)
# Her panel, the big one, on the heap's slope toward you, as the image's; the front's big saint face up beyond it.
laid(heap, ps['Panel_RearTop']['g'], 9.6, 3.0, (205, 62, -8), sink=0.1)
laid(heap, ps['Panel_FrontTop']['g'], 13.0, -3.4, (140, 80, 6), sink=0.1)
# The wheel down on its side behind him, one belt off and slack.
laid(heap, S.big_wheel(), -11.0, -1.8, (20, 0, 78), sink=0.1)
# The rest, strewn over the 30 m, mostly showing their faces to the inner lane. (name, x, y, (yaw, tip, roll))
for name, x, y, e in (('Panel_RearUpperL', -13.2, 2.6, (195, 68, 6)), ('Panel_RearUpperR', 4.6, 3.0, (170, 58, -10)), ('Panel_FlankL', 12.0, 1.5, (120, 84, 0)), ('Panel_FlankR', -6.8, 3.1, (215, 55, 12)),
                      ('Panel_FrontL', 8.6, 3.2, (180, 74, 10)), ('Panel_FrontR', -13.0, -3.8, (70, 78, 0)), ('Panel_FairingL', -9.5, 3.5, (200, 40, 25)), ('Panel_FairingR', 0.6, 4.2, (150, 30, -24)),
                      ('Panel_FloodL', 15.2, 2.6, (40, 50, 0)), ('Panel_FloodR', -15.0, -2.0, (0, 60, 30)), ('Panel_BeaconHighL', 3.8, -5.0, (90, 88, 0)), ('Panel_BeaconHighR', -12.0, 4.4, (20, 86, 0)),
                      ('Panel_FrontHazardL', 14.0, 3.8, (195, 66, 0)), ('Panel_FrontHazardR', -8.5, -5.0, (80, 70, 8)), ('Panel_Shoulders', 14.0, 0.2, (30, 30, 8)), ('Panel_DeckRowR', 2.5, -4.6, (6, 12, 12))):
    if name in ps:
        laid(heap, ps[name]['g'], x, y, e)
# Shells of plate, as the image's heap: banked on the body and the tower's inner side, the big ones first.
for i, (x, y, r, ang, l, e) in enumerate(((3.2, 2.6, 3.0, 1.7, 4.0, (20, 14, 8)), (-5.2, 2.2, 2.7, 1.9, 3.6, (-30, 18, -10)), (7.0, 1.4, 2.5, 1.6, 3.4, (70, 22, 10)), (-9.0, 1.2, 2.4, 1.7, 3.0, (10, 26, 18)),
                                         (11.0, 0.5, 2.3, 1.6, 3.0, (110, 22, -14)), (-13.8, 0.8, 1.9, 1.5, 2.6, (-20, 20, 24)), (14.6, -0.2, 1.7, 1.5, 2.4, (40, 16, 8)), (0.0, 4.2, 1.7, 1.4, 2.4, (150, 30, -18)), (-2.2, -4.6, 2.0, 1.5, 2.8, (80, 16, 6)), (5.6, 3.6, 1.5, 1.6, 2.0, (12, 34, 22)))):
    sg = S.G()
    shell(sg, r, ang, l, i)
    laid(heap, sg, x, y, e, sink=0.1)
# Small bits.
for i in range(70):
    x = rng.uniform(-15, 15)
    y = rng.uniform(-5.4, 4.8)
    s = rng.uniform(0.2, 0.75) * (0.5 + 0.5 * (1 - abs(x) / 15))
    heap.box((x, y, s * 0.3), (s * rng.uniform(0.8, 1.8), s, s * rng.uniform(0.25, 0.7)), rng.choice(('iron', 'iron', 'plate', 'dark')), Euler((rng.uniform(-0.6, 0.6), rng.uniform(-0.6, 0.6), rng.uniform(0, 6))).to_matrix())

# Cables hanging from the niche's floor and the torn ends, to the road.
c = S.G()
for i, y0 in enumerate((-2.0, -1.4, -0.8, -0.2, 0.4, 1.0, 1.6, 2.1)):
    a = body @ Vector((-4.1, y0, 7.9))
    a2 = body @ Vector((-4.9, y0 * 1.1, 6.9))
    f = Vector((a.x - rng.uniform(1.4, 3.2), min(a.y + y0 * 0.5 + rng.uniform(0.0, 0.9), 4.2), 0.14))
    c.tube([a, a2, (a2 + f) / 2 + Vector((-0.3, 0, -0.3)), f, f + Vector((-rng.uniform(0.6, 2.4), rng.uniform(-0.5, 0.5), 0))], rng.uniform(0.08, 0.15), 'cable_red' if i in (2, 6) else 'cable', 5, 3)
for i in range(14):
    x0 = rng.uniform(1.0, 5.0)
    y0 = rng.uniform(-4.0, 2.0)
    z0 = rng.uniform(4.5, 8.0)
    c.tube([(x0, y0, z0), (x0 + rng.uniform(0.5, 1.8), y0 + rng.uniform(-1.0, 1.0), z0 * 0.6), (x0 + rng.uniform(1.0, 3.2), y0 + rng.uniform(-1.2, 1.2), 0.4), (x0 + rng.uniform(2.0, 5.0), y0 + rng.uniform(-1.5, 1.5), 0.12)], rng.uniform(0.05, 0.12), S.cable_colour(rng), 5, 3)
for i in range(6):
    x0 = rng.uniform(-8, 9)
    y0 = rng.uniform(-4.5, 3)
    c.tube([(x0, y0, rng.uniform(0.5, 1.5)), (x0 + 1, y0 + rng.uniform(-1, 1), 0.3), (x0 + rng.uniform(2, 3), y0 + rng.uniform(-1, 1), 0.12)], 0.08, 'cable', 5, 3)

objs = []
for name, g in (('Niche', niche), ('Heap', heap), ('Cables', c)):
    objs.append(S.link_part(name, g, mats, centre=(0, 0, 0)))
root = bpy.data.objects.new('ReliquaryWreck', None)
bpy.context.scene.collection.objects.link(root)
for o in objs:
    o.parent = root
for i, p in enumerate(((-3.5, 2.8, 1.5), (4.5, 3.0, 1.0), (-0.5, -1.0, 6.5), (9.0, -1.0, 3.5), (-9.5, -1.0, 2.0), (-5.0, 3.2, 0.5))):
    e = bpy.data.objects.new(f'Spark_{i}', None)
    e.location = p
    bpy.context.scene.collection.objects.link(e)
    e.parent = root
e = bpy.data.objects.new('NicheMouth', None)
e.location = body @ Vector((-4.1, 0, 8.0))
bpy.context.scene.collection.objects.link(e)
e.parent = root
print('NICHE FLOOR', (body @ Vector((-3.0, 0, 8.0))).z)
_ys = [(o.matrix_world @ v.co).y for o in objs for v in o.data.vertices]
_xs = [(o.matrix_world @ v.co).x for o in objs for v in o.data.vertices]
print('WRECK Y', round(min(_ys), 2), round(max(_ys), 2), 'X', round(min(_xs), 2), round(max(_xs), 2))

# Its light: cold from above, the embers in the heap, the few candles still going by the niche.
lights = [(Vector((-5.2, y, 7.2)), S.WARM, 18.0) for y in (-3.4, 3.4)]
lights += [(Vector(p), (1.0, 0.32, 0.08), e_) for p, e_ in (((-3.5, 2.8, 1.5), 14.0), ((4.5, 3.0, 1.0), 16.0), ((9.0, -1.0, 3.5), 8.0), ((-9.5, -1.0, 2.0), 10.0))]
lights.append((Vector((-5.0, 1.0, 11.0)), (0.5, 0.65, 1.0), 60.0))
for p, e_ in (((-14, 9, 6), 500.0), ((2, 11, 6), 500.0), ((16, 8, 6), 420.0), ((-6, 8, 13), 320.0)):
    lights.append((Vector(p), (0.6, 0.72, 1.0), e_))
made = S.add_lights(lights, ambient=0.2, cold=2.6)
tris = sum(kit.tris(o.data) for o in objs)
print(f'WRECK {tris} tris')
if os.environ.get('PREVIEW'):
    out = os.environ['PREVIEW']
    os.makedirs(out, exist_ok=True)
    S.preview('wreck', [('inner', (-22, 16, 2.2), 46), ('side', (0, 34, 3), 42), ('top', (-1, 2, 50), 40)], target=(0, 0, 3), out=out)
    sys.exit(0)
S.unwrap(objs)
S.bake(objs, TEX, size=2048, samples=int(os.environ.get('BAKE_SAMPLES', 24)))
for o in made:
    bpy.data.objects.remove(o)
S.final_materials(objs, TEX, kit)
tris = A._check(kit, NAME, 40000)
path = A.export(NAME)
print(f'ASSET {NAME}: {tris} tris, {os.path.getsize(path)} bytes -> {path}')
for o in objs:
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.select_all(action='DESELECT')
    o.select_set(True)
    md = o.modifiers.new('D', 'DECIMATE')
    md.ratio = 0.58
    bpy.ops.object.modifier_apply(modifier=md.name)
lt = sum(kit.tris(o.data) for o in objs)
path = A.export(NAME + '.lite')
print(f'ASSET {NAME}.lite: {lt} tris ({lt / tris:.2f}), {os.path.getsize(path)} bytes -> {path}')
_ = bmesh
