"""The fire gun, as concept-boss-armoury's right hand: heavy lab gear. Stepped barrel, riveted clamp, gauge, valve, two blocks, a fat hazard-banded tank with its hose over the top.
Origin: the grip, on the handle's axis in the middle of the fist. +Z to the muzzle, +X the tank's side, -Y faces the rider (art/boss/assets/_held.py). Parent it to ArmR in boss_hands.glb.
Nodes: FlamePoint (the pilot flame's foot, +Z along the stream). Run: blender --background --factory-startup --python art/boss/assets/weapon_fire.py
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

NAME = 'weapon_fire'
kit = A.begin()
P = H.register({**H.weapon_paints()})
TX, TY = 0.082, 0.03     # the tank's axis
TANK_R = 0.035
P['hazard_tank'] = H.hazard_paint('HazardTank', dict(kind='tank', cx=TX, cy=TY, r=TANK_R, pitch=0.052))
P['hazard_block'] = H.hazard_paint('HazardBlock', dict(kind='plane', pitch=0.036))
H.register(P)
SLOTS = list(P)
S = {k: i for i, k in enumerate(SLOTS)}
bm = bmesh.new()

# ---- the rod, butt to muzzle: handle, collars, barrel in steps
H.lathe(bm, [(0.016, -0.094), (0.0235, -0.09), (0.0235, -0.072), (0.021, -0.068)], seg=14, mat=S['brass'])                 # the butt's collar
H.lathe(bm, [(0.021, -0.068), (0.0195, -0.05), (GRIP := H.GRIP_R, -0.045), (GRIP, 0.045), (0.0195, 0.05), (0.0195, 0.058)], seg=14, mat=S['black'], cap=(False, False))    # under the fist
H.lathe(bm, [(0.0195, 0.058), (0.027, 0.062), (0.027, 0.082), (0.021, 0.086), (0.021, 0.36)], seg=12, mat=S['steel'], cap=(False, True))
barrel = [(0.031, 0.385), (0.036, 0.39), (0.036, 0.43), (0.031, 0.435)]
H.lathe(bm, barrel, seg=8, mat=S['gold'])                                                                                # the sleeve below the barrel, blocky
H.lathe(bm, [(0.031, 0.435), (0.030, 0.505), (0.034, 0.509), (0.034, 0.528), (0.028, 0.532)], seg=16, mat=S['steel'], cap=(False, False))
H.lathe(bm, [(0.028, 0.532), (0.024, 0.536), (0.024, 0.56), (0.033, 0.564), (0.033, 0.578), (0.028, 0.582)], seg=16, mat=S['worn'], cap=(False, False))
H.lathe(bm, [(0.028, 0.582), (0.029, 0.60), (0.024, 0.605), (0.015, 0.605)], seg=16, mat=S['brass'], cap=(False, False))
H.lathe(bm, [(0.015, 0.605), (0.012, 0.598)], seg=12, mat=S['black'], cap=(False, True))

# ---- the riveted clamp over the barrel and the tank's neck
H.block(bm, (0.025, 0.012, 0.372), (0.135, 0.07, 0.034), mat=S['worn'], chamfer=0.005)
for x in (-0.03, 0.0, 0.05, 0.075):
    H.rivet(bm, (x, -0.0235, 0.372), (0, -1, 0), r=0.0045, mat=S['brass'])

# ---- the rail: a flat riveted plate up the rider's side
H.block(bm, (-0.006, -0.03, 0.245), (0.05, 0.012, 0.2), mat=S['steel'], chamfer=0.003)
for z in (0.16, 0.2, 0.25, 0.31):
    for x in (-0.024, 0.012):
        H.rivet(bm, (x, -0.036, z), (0, -1, 0), r=0.0038, mat=S['worn'])
H.block(bm, (-0.006, -0.016, 0.335), (0.04, 0.03, 0.03), mat=S['steel'], chamfer=0.003)

# ---- the gauge and its pipe
GX, GZ = 0.033, 0.318
H.lathe_axis(bm, [(0.013, 0.0), (0.0285, 0.002), (0.0285, 0.014), (0.0235, 0.016)], (GX, -0.03, GZ), (0, -1, 0), seg=14, mat=S['brass'], cap=(False, False))
H.lathe_axis(bm, [(0.0235, 0.016), (0.0, 0.0145)], (GX, -0.03, GZ), (0, -1, 0), seg=14, mat=S['face'], cap=(False, False))
H.block(bm, (GX + 0.004, -0.0448, GZ + 0.006), (0.0025, 0.0012, 0.018), mat=S['black'], rot=Matrix.Rotation(-0.6, 3, 'Y'))
H.tube(bm, [(GX + 0.003, -0.018, GZ - 0.01), (GX + 0.016, -0.022, 0.165)], 0.0115, sides=8, mat=S['steel'])              # down from the gauge
H.lathe_axis(bm, [(0.016, 0.0), (0.019, 0.003), (0.019, 0.024), (0.014, 0.028)], (GX + 0.016, -0.022, 0.172), (0, 0, -1), seg=10, mat=S['brass'])
# its corrugated hose, down behind the thumb
H.tube(bm, H.smooth_path([(GX + 0.016, -0.022, 0.148), (GX + 0.022, -0.026, 0.115), (GX + 0.018, -0.03, 0.08), (0.04, -0.03, 0.03)], per=10), 0.0105, sides=6, mat=S['hose'], ribs=0.0008)

# ---- the valve, out to the left
H.lathe_axis(bm, [(0.012, 0.0), (0.012, 0.012), (0.019, 0.015), (0.019, 0.024), (0.024, 0.026), (0.024, 0.04), (0.018, 0.044)], (-0.03, -0.012, 0.302), (-1, 0, 0), seg=12, mat=S['brass'])

# ---- the blocks: the big one left of the rail, half steel, half hazard; the gold one over the fist
H.block(bm, (-0.05, -0.008, 0.184), (0.026, 0.074, 0.112), mat=S['worn'], chamfer=0.005)
H.block(bm, (-0.025, -0.008, 0.182), (0.03, 0.078, 0.104), mat=S['hazard_block'], chamfer=0.004)
for z in (0.142, 0.226):
    H.rivet(bm, (-0.05, -0.0455, z), (0, -1, 0), r=0.004, mat=S['brass'])
    H.rivet(bm, (-0.063, -0.03, z), (-1, 0, 0), r=0.004, mat=S['brass'])
H.block(bm, (0.012, -0.022, 0.108), (0.066, 0.05, 0.06), mat=S['gold'], chamfer=0.005)
H.rivet(bm, (-0.012, -0.0475, 0.126), (0, -1, 0), r=0.004, mat=S['steel'])
H.rivet(bm, (0.036, -0.0475, 0.09), (0, -1, 0), r=0.004, mat=S['steel'])
H.block(bm, (0.03, -0.004, 0.16), (0.09, 0.03, 0.022), mat=S['steel'], chamfer=0.003)      # a strap across to the tank

def _z(z):  # (the image's spacing: a long barrel over a compact body)
    return 0.06 + (z - 0.06) * 0.55 if z <= 0.372 else 0.2316 + (z - 0.372) * 0.914


def _xy(z):
    return 0.75 + 0.2 * min(max((z - 0.37) / 0.03, 0.0), 1.0)


H.warp(bm, _xy, _z)

# ---- the tank: fat, with a hazard band and hoops (not warped: its own proportions, off the image)
SEG = 22
R = TANK_R
H.lathe(bm, [(0.015, 0.012), (0.025, 0.019), (0.032, 0.03), (R, 0.044), (R, 0.086)], cx=TX, cy=TY, seg=SEG, mat=S['tank'], cap=(True, False))
H.lathe(bm, [(R + 0.003, 0.086), (R + 0.003, 0.097)], cx=TX, cy=TY, seg=SEG, mat=S['steel'])
H.lathe(bm, [(R, 0.097), (R, 0.15)], cx=TX, cy=TY, seg=SEG, mat=S['hazard_tank'], cap=(False, False))
H.lathe(bm, [(R + 0.002, 0.15), (R + 0.002, 0.156)], cx=TX, cy=TY, seg=SEG, mat=S['steel'])
H.lathe(bm, [(R, 0.156), (R, 0.172), (0.032, 0.186), (0.025, 0.197), (0.015, 0.204)], cx=TX, cy=TY, seg=SEG, mat=S['tank'], cap=(False, True))
for k in range(8):
    a = math.tau * k / 8 + 0.2
    H.rivet(bm, (TX + (R + 0.003) * math.cos(a), TY + (R + 0.003) * math.sin(a), 0.0915), (math.cos(a), math.sin(a), 0), r=0.003, mat=S['brass'])
# necks: brass stacks top and bottom
NECK = 0.256
H.lathe(bm, [(0.012, 0.204), (0.0125, 0.214), (0.018, 0.217), (0.018, 0.226), (0.0125, 0.229), (0.0125, 0.24), (0.017, 0.243), (0.017, 0.254), (0.0125, NECK)], cx=TX, cy=TY, seg=12, mat=S['brass'])
H.lathe(bm, [(0.01, -0.038), (0.016, -0.035), (0.016, -0.022), (0.012, -0.019), (0.012, -0.004), (0.018, -0.002), (0.018, 0.014)], cx=TX, cy=TY, seg=12, mat=S['brass'])
# the hoop's clamp on the far side, that the hose runs through
H.block(bm, (TX + 0.034, TY + 0.026, 0.0915), (0.03, 0.026, 0.026), mat=S['worn'], chamfer=0.004)

# ---- the hoses: the arc over the top and down behind the tank; off the tank's foot and off the butt into the sleeve
H.tube(bm, H.smooth_path([(TX + 0.004, TY, NECK - 0.006), (TX + 0.02, TY + 0.002, 0.284), (TX + 0.052, TY + 0.008, 0.285), (TX + 0.07, TY + 0.02, 0.235), (TX + 0.065, TY + 0.028, 0.16), (TX + 0.05, TY + 0.028, 0.07), (TX + 0.03, TY + 0.02, 0.0), (TX + 0.008, TY + 0.006, -0.028)], per=14), 0.0095, sides=6, mat=S['hose'], ribs=0.0008)
# (One loop from the tank's foot to the butt, under the wrist: so it's whole in either pose, not tied to the sleeve.)
H.tube(bm, H.smooth_path([(TX, TY, -0.036), (TX + 0.012, TY - 0.008, -0.062), (TX + 0.05, TY - 0.05, -0.1), (TX + 0.055, TY - 0.09, -0.145), (0.08, -0.075, -0.178), (0.03, -0.03, -0.165), (0.004, -0.004, -0.128), (0, 0, -0.092)], per=12), 0.0115, sides=6, mat=S['hose'], ribs=0.0008)

me = H.mesh_of(NAME, bm, [P[k].mat for k in SLOTS])
H.shade(me)
ob = A.obj(me, NAME)
root = kit.root
bpy.data.objects.remove(root)
MUZZLE = H.GRIP_LEN['fire']
flame = H.empty('FlamePoint', (0, 0, MUZZLE), parent=ob)

tris = H.tris([ob])
print('TRIS', tris, flush=True)

H.uv_atlas(ob)
H.bake([ob], 'weapon_fire')
baked = B.material('City5BossWeaponFire', base='weapon_fire', orm='weapon_fire_orm', vcol=False)
H.swap_baked(ob, SLOTS, baked)

# ---- stills: the gun alone, at the image's framing and round it
stills = os.path.join(kit.ROOT_DIR, 'art', 'renders', 'assets')
scene = bpy.context.scene
pose = H.pose_raised('fire')
ob.matrix_world = pose
H.stand_in_world(scene)
ls = H.stand_in_lights()
fl = H.preview_flame(pose, (0, 0, MUZZLE - 0.002))
fl_lamp = H.lamp('FlameLamp', (pose @ Vector((0, 0, MUZZLE + 0.05))), (1.0, 0.55, 0.3), 1.4, 0.02)
cam = H.camera_at()
H.render(os.path.join(stills, NAME + '.png'))
# the turnaround: bright enough to read the shape, about the weapon's own middle
ob.matrix_world = Matrix.Identity(4)
fl.matrix_world = Matrix.Identity(4)
fl_lamp.location = (0, 0, MUZZLE + 0.05)
for o in ls:
    bpy.data.objects.remove(o)
H.lamp('K', (0.8, -1.2, 1.2), (1.0, 0.92, 0.85), 60.0, 0.5)
H.lamp('R', (-1.2, 1.0, 0.4), (0.6, 0.7, 1.0), 40.0, 0.5)
H.stand_in_world(scene, 'ring')
paths = []
c = Vector((0.03, 0.0, 0.12))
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
bpy.data.objects.remove(fl)

for o in list(bpy.context.scene.objects):
    if o.type == 'LIGHT':
        bpy.data.objects.remove(o)
ob.matrix_world = Matrix.Identity(4)
tris = kit.tris(me)
if tris > 8000:
    raise RuntimeError(f'{NAME}: {tris} over 8000')
path = A.export(NAME)
print(f'ASSET {NAME}: {tris} tris, {os.path.getsize(path)} bytes -> {path}', flush=True)
H.export_lite(NAME, [ob])
