"""The forked taser, as concept-boss-armoury's left hand: a long stepped handle, a caged coil glowing through its window, a riveted flange, a stud, and two chunky square tines.
Origin: the grip, on the handle's axis in the middle of the fist. +Z to the tines, -Y faces the rider (art/boss/assets/_held.py). Parent it to ArmL in boss_hands.glb.
Nodes: ArcPoint (the bolt's origin: in the fork's mouth, +Z out of it), ArcTipL, ArcTipR, ArcRoot.L, ArcRoot.R (where the rungs land on each tine). The bolts are the FX group's (fx/arc-strike). Run: blender --background --factory-startup --python art/boss/assets/weapon_taser.py
"""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _held as H  # noqa: E402
import _bossmats as B  # noqa: E402
import _common as A  # noqa: E402

NAME = 'weapon_taser'
kit = A.begin()
P = H.register(H.weapon_paints())
SLOTS = list(P)
S = {k: i for i, k in enumerate(SLOTS)}
ARC = len(SLOTS)        # cold blue, the shared glow
HOT = ARC + 1
bm = bmesh.new()
GRIP = H.GRIP_R

# ---- the handle: long, stepped, below the fist
H.lathe(bm, [(0.016, -0.205), (0.0225, -0.2), (0.0235, -0.172), (0.0205, -0.168)], seg=14, mat=S['worn'])
H.lathe(bm, [(0.0205, -0.168), (0.0215, -0.16), (0.0215, -0.128), (0.0195, -0.124), (0.0215, -0.12), (0.0215, -0.094), (0.0205, -0.088)], seg=14, mat=S['black'], cap=(False, False))
H.lathe(bm, [(0.0205, -0.088), (0.0195, -0.05), (GRIP, -0.045), (GRIP, 0.045), (0.0195, 0.05), (0.024, 0.062)], seg=14, mat=S['black'], cap=(False, False))
# the lower flange
H.lathe(bm, [(0.024, 0.062), (0.03, 0.07), (0.043, 0.074), (0.043, 0.092), (0.037, 0.096)], seg=16, mat=S['steel'], cap=(False, True))
for k in range(8):
    a = math.tau * k / 8 + 0.39
    H.rivet(bm, (0.043 * math.cos(a), 0.043 * math.sin(a), 0.083), (math.cos(a), math.sin(a), 0), r=0.0034, mat=S['worn'])

# ---- the cage: a shell with a window each side (rider's and far), the coil in it
Z0, Z1 = 0.096, 0.205
W = 0.38   # the window's half-width, radians
for z0, z1 in ((Z0, Z0 + 0.012), (Z1 - 0.012, Z1)):
    H.lathe(bm, [(0.031, z0), (0.038, z0), (0.038, z1), (0.031, z1)], seg=16, mat=S['steel'])
for a0, a1 in ((-math.pi / 2 + W, math.pi / 2 - W), (math.pi / 2 + W, 3 * math.pi / 2 - W)):
    H.arc_wall(bm, 0, 0, 0.031, 0.037, a0, a1, Z0 + 0.012, Z1 - 0.012, seg=5, mat=S['black'])
H.lathe(bm, [(0.012, Z0), (0.012, Z1)], seg=8, mat=S['black'], cap=(False, False))
# the coil, ribs of light
n = 7
for k in range(n):
    z = Z0 + 0.016 + (Z1 - Z0 - 0.032) * k / (n - 1)
    H.lathe(bm, [(0.012, z - 0.004), (0.0185, z - 0.0035), (0.0185, z + 0.0035), (0.012, z + 0.004)], seg=10, mat=ARC, cap=(False, False))
# the pods on its flanks
for s in (-1, 1):
    H.lathe_axis(bm, [(0.017, 0.0), (0.017, 0.012), (0.012, 0.016)], (s * 0.034, 0, 0.15), (s, 0, 0), seg=10, mat=S['steel'])

# ---- the upper flange, wide and riveted, and the threaded stud
H.lathe(bm, [(0.031, Z1), (0.05, 0.209), (0.05, 0.228), (0.04, 0.234), (0.023, 0.234)], seg=16, mat=S['steel'], cap=(True, False))
for k in range(8):
    a = math.tau * k / 8 + 0.39
    H.rivet(bm, (0.05 * math.cos(a), 0.05 * math.sin(a), 0.2185), (math.cos(a), math.sin(a), 0), r=0.0038, mat=S['worn'])
H.lathe(bm, [(0.023, 0.234), (0.019, 0.238), (0.0215, 0.242), (0.019, 0.246), (0.0215, 0.25), (0.019, 0.254), (0.0215, 0.258), (0.017, 0.264)], seg=12, mat=S['worn'], cap=(False, True))

# ---- the fork: arm up and out from the flange, a knuckle, then the square tine
for s in (-1, 1):
    # the arm: short, up out of the flange
    a0, a1 = Vector((s * 0.022, 0, 0.226)), Vector((s * 0.048, 0, 0.253))
    d = a1 - a0
    rot = Matrix.Rotation(math.atan2(d.x, d.z), 3, 'Y')
    H.block(bm, (a0 + a1) / 2, (0.014, 0.024, d.length), mat=S['bright'], rot=rot, chamfer=0.002)
    # the knuckle: dark, wide
    H.block(bm, (s * 0.052, 0, 0.258), (0.034, 0.032, 0.03), mat=S['steel'], chamfer=0.005)
    # the tine: a tapered square bar, long, its tip slanted, thick at the root
    xi0, xo0 = s * 0.04, s * 0.06      # inner and outer at the root
    xi1, xo1 = s * 0.044, s * 0.061       # at the tip
    z0, z1i, z1o = 0.268, 0.452, 0.47
    y0, y1 = 0.014, 0.011
    b = [Vector(v) for v in ((xi0, -y0, z0), (xo0, -y0, z0), (xo0, y0, z0), (xi0, y0, z0))]
    t = [Vector(v) for v in ((xi1, -y1, z1i), (xo1, -y1, z1o), (xo1, y1, z1o), (xi1, y1, z1i))]
    vb = [bm.verts.new(v) for v in b]
    vt = [bm.verts.new(v) for v in t]
    for i in range(4):
        j = (i + 1) % 4
        bm.faces.new((vb[i], vb[j], vt[j], vt[i])).material_index = S['bright']
    bm.faces.new(list(reversed(vb))).material_index = S['steel']
    bm.faces.new(vt).material_index = S['bright']
    # the inner edge, lit: a strip a little proud of the bar, facing the other tine
    ei0, ei1 = Vector((xi0 - s * 0.0015, 0, z0 + 0.004)), Vector((xi1 - s * 0.0015, 0, z1i - 0.004))
    d = ei1 - ei0
    H.block(bm, (ei0 + ei1) / 2, (0.003, 0.008, d.length), mat=HOT, rot=Matrix.Rotation(math.atan2(d.x, d.z), 3, 'Y'))
    # the band round its root
    H.block(bm, (s * 0.05, 0, 0.278), (0.03, 0.031, 0.008), mat=S['worn'], chamfer=0.002)

XY, UP, DOWN = 0.72, 0.62, 0.45
H.warp(bm, XY, UP, DOWN)
me = H.mesh_of(NAME, bm, [P[k].mat for k in SLOTS] + [B.glow('City5BossTaserCoilLed', (0.25, 0.42, 1.0), 1.5), B.glow('City5BossTaserEdgeLed', (0.5, 0.68, 1.0), 1.5)])
H.shade(me)
ob = A.obj(me, NAME)
bpy.data.objects.remove(kit.root)
W = lambda x, z: H.warp_point((x, 0, z), XY, UP, DOWN)  # noqa: E731
# ArcPoint: the bolt's origin, in the fork's mouth, level with the tips, its +Z straight out of the fork. Everything the taser fires starts here: the rungs between the tines and the long strike across the pit.
H.empty('ArcPoint', W(0, 0.45), parent=ob)
H.empty('ArcTipL', W(-0.052, 0.462), parent=ob)
H.empty('ArcTipR', W(0.052, 0.462), parent=ob)
H.empty('ArcRoot.L', W(-0.04, 0.3), parent=ob)
H.empty('ArcRoot.R', W(0.04, 0.3), parent=ob)

print('TRIS', H.tris([ob]), flush=True)
H.uv_atlas(ob)
H.bake([ob], 'weapon_taser')
baked = B.material('City5BossWeaponTaser', base='weapon_taser', orm='weapon_taser_orm', vcol=False)
H.swap_baked(ob, SLOTS, baked)

stills = os.path.join(kit.ROOT_DIR, 'art', 'renders', 'assets')
scene = bpy.context.scene
pose = H.pose_raised('taser')
ob.matrix_world = pose
H.stand_in_world(scene)
ls = H.stand_in_lights()
rungs = [(W(-0.042, z), W(0.042, z + 0.012)) for z in (0.33, 0.39, 0.44)]
pa = H.preview_arc(pose, rungs)
arc_lamp = H.lamp('ArcLamp', pose @ (W(0, 0.385) + Vector((0, -0.02, 0))), (0.5, 0.65, 1.0), 1.2, 0.02)
cam = H.camera_at()
H.render(os.path.join(stills, NAME + '.png'))
ob.matrix_world = Matrix.Identity(4)
pa.matrix_world = Matrix.Identity(4)
arc_lamp.location = W(0, 0.385) + Vector((0, -0.02, 0))
for o in ls:
    bpy.data.objects.remove(o)
H.lamp('K', (0.8, -1.2, 1.2), (1.0, 0.92, 0.85), 60.0, 0.5)
H.lamp('R', (-1.2, 1.0, 0.4), (0.6, 0.7, 1.0), 40.0, 0.5)
H.stand_in_world(scene, 'ring')
paths = []
c = Vector((0.0, 0.0, 0.07))
for i, (az, el) in enumerate(((-90, 8), (-30, 15), (30, 15), (90, 8), (180, 10), (-60, 55))):
    a, e = math.radians(az), math.radians(el)
    d = 2.0
    loc = c + Vector((d * math.cos(e) * math.cos(a), d * math.cos(e) * math.sin(a), d * math.sin(e)))
    bpy.data.objects.remove(cam)
    cam = H.camera_at(loc, c, lens=70)
    p = os.path.join(kit.ROOT_DIR, 'art', 'out', f'_{NAME}_t{i}.png')
    H.render(p, res=(640, 720), samples=16, px7=False)
    paths.append(p)
H.sheet(paths, os.path.join(stills, NAME + '-turn.png'), cols=6)
for p in paths:
    os.remove(p)
bpy.data.objects.remove(cam)
bpy.data.objects.remove(pa)
for o in list(bpy.context.scene.objects):
    if o.type == 'LIGHT':
        bpy.data.objects.remove(o)
ob.matrix_world = Matrix.Identity(4)
tris = kit.tris(me)
if tris > 6000:
    raise RuntimeError(f'{NAME}: {tris} over 6000')
path = A.export(NAME)
print(f'ASSET {NAME}: {tris} tris, {os.path.getsize(path)} bytes -> {path}', flush=True)
H.export_lite(NAME, [ob])
