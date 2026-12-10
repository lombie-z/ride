"""The Collapse group in place, from the rider's seat, for judging against concept-boss-spider: the group's own glbs placed as the blockout's place_ruin does (gap centres for the ramp stubs),
L2's deck and rail, piers, the wall as what's landed from the Ring road and Wall groups or else plain stand-ins. Not an asset: nothing's exported. Writes art/renders/assets/ruin_context-*.png.

  blender --background --factory-startup --python art/boss/assets/_ruin_context.py [-- lite]
"""
import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _ruin as Z  # noqa: E402

R = Z.R
RR = Z.RR
A = Z.A
kit = Z.kit
LITE = 'lite' in sys.argv
scene = bpy.context.scene
col = scene.collection


def have(name):
    return os.path.exists(os.path.join(A.OUT, name + '.glb'))


def ring(name):
    """A Ring road piece, from its own builder, whether it's been exported yet or not."""
    before = set(scene.objects)
    RR.make(kit, name)
    o = next(iter(set(scene.objects) - before))
    me = o.data
    bpy.data.objects.remove(o)
    return [(me, Matrix.Identity(4))]


def load(name):
    """The meshes of a glb, with their own matrices (a node's own, relative to its origin)."""
    file = os.path.join(A.OUT, name + ('.lite.glb' if LITE and os.path.exists(os.path.join(A.OUT, name + '.lite.glb')) else '.glb'))
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=file)
    new = [o for o in bpy.data.objects if o not in before]
    bpy.context.view_layer.update()
    parts = [(o.data, o.matrix_world.copy()) for o in new if o.type == 'MESH']
    for o in new:
        bpy.data.objects.remove(o)
    return parts


def put(parts, M, tag='x'):
    for me, m in parts:
        o = bpy.data.objects.new(tag, me)
        col.objects.link(o)
        o.matrix_world = M @ m


def yaw(deg, z=0.0, x=0.0, y=0.0):
    return Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.radians(deg), 4, 'Z')


def stand_mat(name, c, emit=None, s=1.0):
    """Unlit: the still's stand-in ambient is for judging the group's painted light, and would wash a stand-in out."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes['Principled BSDF']
    p.inputs['Base Color'].default_value = (0, 0, 0, 1)
    p.inputs['Emission Color'].default_value = (*(emit or c), 1)
    p.inputs['Emission Strength'].default_value = s
    return m


DECK = stand_mat('StandDeck', (0.012, 0.013, 0.018))
GREY = stand_mat('StandGrey', (0.018, 0.022, 0.032))
HAZ = stand_mat('StandHaz', (0.16, 0.12, 0.02))
WALL = stand_mat('StandWall', (0.016, 0.021, 0.034))
GLASS = stand_mat('StandGlass', (0.07, 0.15, 0.5))
RED = stand_mat('StandRed', (1, 0.03, 0.02), None, 4.0)


def wedge_mesh(name, ri, ro, a0, a1, z0, z1, mat, n=None):
    bm = bmesh.new()
    n = n or max(1, int(abs(a1 - a0) / 2.5))
    rows = []
    for i in range(n + 1):
        a = a0 + (a1 - a0) * i / n
        rows.append([bm.verts.new(Z.pol(r, a, z)) for r, z in ((ri, z0), (ro, z0), (ro, z1), (ri, z1))])
    for p, q in zip(rows, rows[1:]):
        for k in range(4):
            j = (k + 1) % 4
            bm.faces.new((p[k], p[j], q[j], q[k]))
    bm.faces.new(list(reversed(rows[0])))
    bm.faces.new(rows[-1])
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    return [(me, Matrix.Identity(4))]


def box_mesh(name, c, s, mat):
    bm = bmesh.new()
    res = bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.transform(bm, matrix=Matrix.Translation(c) @ Matrix.Diagonal((*s, 1)), verts=res['verts'])
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    return [(me, Matrix.Identity(4))]


L2 = R.LEVELS[2]
L2Z = L2['z']
EDGE_IN, EDGE_OUT = L2['R'] - R.ROAD_W, L2['R'] + R.ROAD_W

# --- What the ruin stands in ----------------------------------------------------------------------------------------------------------------------------------
deck = ring('ring_deck_L2')
for i in range(48):
    put(deck, yaw(i * 7.5, L2Z))
GAP_CENTRES = {}
for side, r_e in (('in', EDGE_IN - 0.3), ('out', EDGE_OUT + 0.3)):
    skip = set()
    centres = []
    for a in R.ARCS.values():
        if a.kind != 'ramp':
            continue
        segs = set()
        for r, th, zz in zip(a.sam['r'], a.sam['th'], a.sam['z']):
            if abs(zz - L2Z) < 3.0 and abs(r - r_e) < 6.6:
                segs.add(int((th % (2 * math.pi)) / (3.75 * R.DEG)))
        if segs:
            skip |= segs
            centres.append((min(segs) + max(segs) + 1) / 2 * 3.75)
    GAP_CENTRES[side] = centres
    b = ring(f'ring_barrier_L2_{side}')
    for i in range(96):
        if i not in skip:
            put(b, yaw(i * 3.75, L2Z))
print('GAP CENTRES', GAP_CENTRES)
for lv in (1, 2):
    d = R.LEVELS[lv]
    pp = ring(f'ring_pier_L{lv}')
    for k in range(24):
        for off in (-8.0, 8.0):
            a = (k + 0.5 * (off > 0)) * 15
            p = Z.pol(d['R'] + off, a, R.FLOOR_Z)
            put(pp, Matrix.Translation(p) @ Matrix.Rotation(math.radians(a), 4, 'Z'))
ot = ring('ring_outrigger_L2')
for i in range(48):
    put(ot, yaw(i * 7.5, L2Z))
wall = wedge_mesh('wall', R.WALL_R, R.WALL_R + 2, 0, 5.625, R.FLOOR_Z, R.SPRING_Z, WALL, n=1)
real_wall = all(have(n) for n in ('wall_bay_statue', 'wall_bay_servers', 'wall_bay_window'))
if real_wall:
    bays = [load('wall_bay_statue'), load('wall_bay_servers'), load('wall_bay_window')]
    for i in range(64):
        if i not in R.PORTAL_BAYS:
            put(bays[(0, 1, 2, 1)[i % 4]], yaw(i * 5.625, R.LEVELS[3]['z']))
    if have('wall_portal'):
        put(load('wall_portal'), yaw(R.PORTAL_BAYS[0] * 5.625, R.LEVELS[3]['z']))
glass = wedge_mesh('glass', R.WALL_R - 0.5, R.WALL_R, 1.1, 4.5, R.LEVELS[3]['z'] + 8, R.SPRING_Z - 8, GLASS, n=1)
for i in range(64):
    if real_wall:
        put(wedge_mesh('wu', R.WALL_R, R.WALL_R + 2, 0, 5.625, R.FLOOR_Z, R.LEVELS[3]['z'], WALL, n=1), yaw(i * 5.625))
    else:
        put(wall, yaw(i * 5.625))
        if i % 4 == 2 and not 42 <= i <= 46:
            put(glass, yaw(i * 5.625))
# Lower windows: the server walls' blue, as the concept's far side.
rim = ring('pit_rim')
for i in range(48):
    put(rim, yaw(i * 7.5))
if have('pit_floor'):
    put(load('pit_floor'), Matrix.Translation((0, 0, R.FLOOR_Z)))
else:
    put(wedge_mesh('floor', 0.5, R.WALL_R + 2, 0, 360, R.FLOOR_Z - 0.4, R.FLOOR_Z, DECK, n=96), Matrix.Identity(4))
altar = [n for n in ('altar_base', 'altar_body', 'altar_helix', 'altar_spire') if have(n)]
for n in altar:
    put(load(n), Matrix.Identity(4))
if not altar:
    put(wedge_mesh('altar', 1, 48, 0, 360, R.FLOOR_Z, 160, stand_mat('StandAltar', (0.05, 0.1, 0.2)), n=48), Matrix.Identity(4))
if have('dome_rib') and have('dome_web_15'):
    rib, web = load('dome_rib'), load('dome_web_15')
    for i in range(24):
        put(rib, yaw(i * 15.0))
        put(web, yaw(i * 15.0))
if have('dome_oculus'):
    put(load('dome_oculus'), Matrix.Translation((0, 0, R.DOME_Z - 12.0)))
# The pit's mist, in rising bands (the FX group's own, later): what the fragments stand against in the concept.
for r_m, z1, al in ((60.0, 30.0, 0.5), (118.0, 10.0, 0.42), (160.0, -6.0, 0.34), (205.0, 8.0, 0.3), (229.0, 26.0, 0.2), (229.2, 34.0, 0.2), (229.4, 42.0, 0.17), (229.6, 50.0, 0.12)):
    m_card = bpy.data.materials.new('MistCard')
    m_card.use_nodes = True
    pn = m_card.node_tree.nodes['Principled BSDF']
    pn.inputs['Base Color'].default_value = (0, 0, 0, 1)
    pn.inputs['Emission Color'].default_value = (0.2, 0.32, 0.52, 1)
    pn.inputs['Emission Strength'].default_value = 1.0
    pn.inputs['Alpha'].default_value = al
    m_card.surface_render_method = 'BLENDED'
    put(wedge_mesh('mist', r_m, r_m + 0.1, 0, 360, R.FLOOR_Z, z1, m_card, n=64), Matrix.Identity(4))

# --- The ruin ------------------------------------------------------------------------------------------------------------------------------------------------
rng = np.random.default_rng(9)
stubs = [load(f'ruin_L3_stub_{k}') for k in 'abc']
frags = [load(f'ruin_L1_fragment_{k}') for k in 'ab']
counts = {'L3': 0, 'L1': 0, 'ramp': 0, 'pile': 0}
for i in range(R.DECK_SEGS):
    v = rng.random()
    deg = i * 7.5
    pick = int(rng.integers(0, 3))
    if any(deg == d_ for d_, _k in Z.PLATFORMS):
        pick = 2   # (The shallow stub over a platform, to leave its wall clear in these stills. Not needed for clearance.)
    if not (R.PORTAL_BAYS[0] * 5.625 - 8 < deg < R.PORTAL_BAYS[-1] * 5.625 + 12):
        if v < 0.72:
            put(stubs[pick], yaw(deg, R.LEVELS[3]['z'] + float(rng.uniform(-0.4, 0.0))))
            counts['L3'] += 1
    else:
        put(stubs[1], yaw(deg, R.LEVELS[3]['z']))
        counts['L3'] += 1
    if rng.random() < 0.34:
        put(frags[int(rng.integers(0, 2))], yaw(deg, float(rng.uniform(-1.0, 0.0))))
        counts['L1'] += 1
# The platforms on the rider's right, on the piers that stood there.
kept = load('ruin_platform_pier')
slabs = {k: load(f'ruin_platform_{k}') for k in 'ab'}
for deg, kind in Z.PLATFORMS:
    put(slabs[kind], yaw(deg, R.LEVELS[3]['z']))
    for r_p, d_d in Z.PLATFORM_PIERS[kind]:
        d_p = deg + d_d
        put(kept, Matrix.Translation(Z.pol(r_p, d_p, R.FLOOR_Z)) @ Matrix.Rotation(math.radians(d_p), 4, 'Z'))
for side in ('in', 'out'):
    s = load(f'ruin_ramp_stub_{side}')
    for deg in GAP_CENTRES[side]:
        put(s, yaw(deg, L2Z))
        counts['ramp'] += 1
pl = load('ruin_debris_pile')
for i in range(30):
    th = rng.uniform(0, 2 * math.pi)
    r = rng.uniform(R.PIT_R + 2, R.WALL_R - 15)
    put(pl, Matrix.Translation((r * math.cos(th), r * math.sin(th), R.FLOOR_Z)) @ Matrix.Rotation(float(rng.uniform(0, 6)), 4, 'Z'))
    counts['pile'] += 1
print('PLACED', counts, 'tris', sum(kit.tris(o.data) for o in scene.objects if o.type == 'MESH'))


def view(deg, lane, look=0.0, pitch=6.0, fov=82.0, level=2):
    """On a lane at theta deg, facing along the travel (anticlockwise), `look` degrees to the left, pitched up."""
    r = R.lane_r(level, lane)
    z = R.LEVELS[level]['z'] + 1.45
    e = Z.pol(r, deg, z)
    h = math.radians(deg + 90 + look)
    p = math.radians(pitch)
    d = Vector((math.cos(h) * math.cos(p), math.sin(h) * math.cos(p), math.sin(p)))
    return e, e + d * 50, fov


suffix = '-lite' if LITE else ''
SHOTS = {
    # Riding L2 at a ramp's old place: the stub ahead on each edge, the concept's spot on the road.
    'ride': view(110.0, 'in', look=2.0, pitch=7.0),
    # Near a gap: the torn barrier, close.
    'gap': view(121.0, 'in', look=20.0, pitch=-4.0, fov=82.0),
    'gap_out': view(115.0, 'out', look=-22.0, pitch=-4.0, fov=82.0),
    # Across the pit, inward: L1's fragments and the piles.
    'pit': view(100.0, 'in', look=78.0, pitch=-4.0, fov=82.0),
    # Outward and up: L3's ledge on the wall.
    'ledge': view(30.0, 'out', look=-46.0, pitch=24.0, fov=88.0),
    # The concept's own framing: down the road, a little to the right.
    'concept': view(136.0, 'in', look=-14.0, pitch=8.0, fov=88.0),
    'concept2': view(136.0, 'out', look=-24.0, pitch=6.0, fov=88.0),
    # A free camera over it all.
    'over': (Z.pol(226, -90.0, 92.0), Z.pol(0, 0.0, 44.0), 84.0),
}
only = [a for a in sys.argv[sys.argv.index('--') + 1:] if a in SHOTS] if '--' in sys.argv else []
for name, (e, l, f) in SHOTS.items():
    if only and name not in only:
        continue
    Z.still(f'ruin_context-{name}{suffix}', e, l, f, 'wall')
