"""wall_bay_servers: three organ-pipe rack stacks, 48 high, stepped, cold LEDs, under the bay's arch. As concept-boss-arena's and -ride's racks. (_wall.py has the frame.)

    blender --background --factory-startup --python art/boss/assets/wall_bay_servers.py     glb and stills; LITE=1 for the phones' glb.
"""
import os
import sys

import bmesh
import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _wall as W  # noqa: E402

A, B = W.A, W.B
NAME = 'wall_bay_servers'
LITE = W.LITE
kit = A.begin()
kit._tex.clear()
scene = bpy.context.scene
m = B.mats(kit)
BACK = 13.0
RACK_BOOST = float(os.environ.get('RACK_BOOST', 3.0))


def tex_rack():
    """Four different tiers' faces, one over another, each 5 wide by 11 high: rack units full of rows of dashes, chunky enough to last at 1/7, the odd unit dim, a white one now and then. Cold."""
    w, h = 256, 1024
    rng = np.random.default_rng(11)
    out = np.ones((h, w, 3)) * np.array([0.01, 0.014, 0.028])
    units = 16                   # 4 racks a tier
    rh = h // units
    blue, white = np.array([0.3, 0.56, 1.0]), np.array([0.82, 0.92, 1.0])
    for u in range(units):
        y0 = u * rh
        out[y0:y0 + 4, :] = np.array([0.045, 0.05, 0.07])    # the rack's rail
        level = rng.choice([0.4, 0.75, 1.0, 1.0, 1.0])
        cols = rng.choice([2, 3, 3, 4])
        cw = w // cols
        rows = 6
        for c in range(cols):
            for r in range(rows):
                if rng.random() < 0.14:
                    continue
                ry = y0 + 9 + r * ((rh - 10) // rows)
                x0, x1 = c * cw + 7, c * cw + cw - 7
                length = rng.uniform(0.55, 1.0)
                col = white if rng.random() < 0.07 else blue
                out[ry:ry + 6, x0:int(x0 + (x1 - x0) * length)] = col * level * rng.uniform(0.75, 1.0)
    return np.clip(out, 0, 1)


kit.register_texture('wall_rack', tex_rack)
rack = B.material('City5BossWallRackLed', base=(0.008, 0.01, 0.018), orm=(1.0, 0.42, 0.2), emission='wall_rack', strength=1.7, vcol=False)

s = bmesh.new()   # stone and steel
g = bmesh.new()   # the LED faces, and the pier's lamp
W.frame(s, BACK)
W.quad(s, (BACK, -W.W, 0), (BACK, W.W, 0), (BACK, W.W, W.TOP), (BACK, -W.W, W.TOP), W.DARK)
uv_rows = []


def led(y0, y1, z0, z1, x, flip_u, flip_v, band):
    vs = [g.verts.new(p) for p in ((x, y1, z0), (x, y1, z1), (x, y0, z1), (x, y0, z0))]
    f = g.faces.new(vs)
    f.material_index = 1
    u = (1, 0) if flip_u else (0, 1)
    b0, b1 = band / 4, (band + 1) / 4
    v = (b1, b0) if flip_v else (b0, b1)
    uv_rows.append((f, [(u[1], v[0]), (u[1], v[1]), (u[0], v[1]), (u[0], v[0])]))


# Three stacks, stepped back as they rise, the middle the tallest: as an organ's front. (y centre, tiers' heights, head, how far out at the foot.)
STACKS = ((-6.35, (0.9, 11.0, 21.0, 31.0, 41.0), 44.0, 1.5), (0.0, (0.9, 11.5, 22.5, 33.5, 44.8), 48.0, 0.9), (6.35, (0.9, 11.0, 21.0, 31.0, 41.0), 44.0, 1.5))
HW = 2.85
for k, (yc, zs, head, x0) in enumerate(STACKS):
    n = len(zs) - 1
    for i in range(n):
        x = x0 + i * 0.75
        z0, z1 = zs[i], zs[i + 1]
        W.box(s, x, BACK, yc - HW, yc + HW, z0, z1, W.IRON)
        led(yc - HW + 0.32, yc + HW - 0.32, z0 + 0.34, z1 - 0.34, x - 0.04, (i + k) % 2 == 1, False, (i * 3 + k * 2 + (k == 2)) % 4)
        # The ledge over it, which breaks the stack into tiers when all else has gone to a blur.
        W.box(s, x - 0.42, x + 0.3, yc - HW - 0.14, yc + HW + 0.14, z1 - 0.32, z1 + 0.14, W.GOTHIC)
        if i == 0:
            W.box(s, x - 0.42, x + 0.3, yc - HW - 0.14, yc + HW + 0.14, 0.0, z0 + 0.3, W.GOTHIC)
    # The head: a pipe's point, a steep gable.
    x = x0 + (n - 1) * 0.75
    top = zs[-1]
    a = [s.verts.new(p) for p in ((x, yc - HW, top), (x, yc + HW, top), (x, yc, head))]
    b_ = [s.verts.new(p) for p in ((BACK, yc - HW, top), (BACK, yc + HW, top), (BACK, yc, head))]
    s.faces.new((a[1], a[2], a[0])).material_index = W.GOTHIC if False else W.IRON
    s.faces.new((a[0], a[2], b_[2], b_[0])).material_index = W.IRON
    s.faces.new((a[2], a[1], b_[1], b_[2])).material_index = W.IRON
W.pier_lamp(g)
for f in g.faces:
    if not any(f is q for q, _ in uv_rows):
        f.material_index = 0

# UVs on the LEDs before bending.
ul = g.loops.layers.uv.new('UVMap')
for f, uvs in uv_rows:
    for lp, uv in zip(f.loops, uvs):
        lp[ul].uv = uv
W.bend(s)
W.bend(g)
stone_slots = W.stone_slots(kit)
me = kit.mesh_from(NAME + '_stone', s, stone_slots, recalc=False)
stone = A.obj(me)
W.smart_uv(stone)
gme = kit.mesh_from(NAME + '_glow', g, [m['strip_cold'], rack], recalc=False)
glow = A.obj(gme)

W.cycles(256 if not LITE else 96)
extra = W.neighbours(1)
W.room(scene)
pr = rack.node_tree.nodes['Principled BSDF']
pr.inputs['Emission Strength'].default_value *= RACK_BOOST
tag = NAME + ('_lite' if LITE else '')
W.atlas(tag, stone, 256 if LITE else 512, exposure=1.4)
for o in extra:
    bpy.data.objects.remove(o)
for o in list(scene.objects):
    if o.type == 'LIGHT':
        bpy.data.objects.remove(o)
pr.inputs['Emission Strength'].default_value /= RACK_BOOST
scene.render.engine = 'BLENDER_EEVEE'
stone.data.materials.clear()
stone.data.materials.append(W.lit_stone('ServersStone' + ('Lite' if LITE else ''), tag, orm=(1.0, 0.55, 0.35)))
for p in stone.data.polygons:
    p.material_index = 0
AMB = (0.014, 0.018, 0.032)
tris = W.finish(kit, NAME, 2500, eye=W.pt(-10.0, -30.0, 1.45), look_at=W.pt(3.0, 0.0, 24.0), fov=70.0, ambient=AMB)
print('TRIS', tris, 'STONE', kit.tris(stone.data), 'GLOW', kit.tris(glow.data))
if not LITE:
    A.still(NAME + '-front', eye=W.pt(-62.0, 0.0, 24.0), look_at=W.pt(4.0, 0.0, 28.0), fov=50.0, ambient=AMB)
