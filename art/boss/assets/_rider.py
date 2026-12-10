"""The thin rider: one model, for the niche (rider_thin, pale, cable-rooted, 2.55 x) and the copy on bike5 (rider_copy, the same segments in clean black, 0.83 x).

A chain of rigid segments, each its own object with its origin at its joint, in a hierarchy (glTF nodes, no skin): Rider_Pelvis > Rider_Spine > Rider_Head; > Rider_UpperArmL > Rider_ForearmL > Rider_HandL; ...
Any joint turns by its node's rotation, the head (`Rider_Head`) above all. Base units: stands 2.14 at scale 1. Facing +X, z up, origin on the seat under his pelvis. No shoulder plates, no armour.
"""
import math
import os
import sys

import bpy
from mathutils import Matrix, Quaternion, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _shrine as S  # noqa: E402

G = S.G

# Lengths: from the joint above, in base units.
PELVIS_Z = 0.1
SPINE = 0.60
SHOULDER_Z, SHOULDER_Y = 0.52, 0.205
NECK = 0.12
HEAD_R = (0.145, 0.135, 0.17)
HIP_Y, HIP_Z = 0.1, -0.02
ARM_U, ARM_F, HAND = 0.37, 0.36, 0.2
LEG_U, LEG_L = 0.48, 0.5
HEAD_C = NECK + HEAD_R[2] - 0.01


SUIT = False   # rider_copy: the same segments and joints with the suit's volume on them, ribs smoothed over: at the pixel, a body, not a stick.


def limb(g, l, stations, m='bone', sides=6):
    """Along -Z from the joint. stations: (fraction, rx, ry)."""
    rings = []
    if SUIT:
        sides = 8
    for f, rx, ry in stations:
        if SUIT:
            rx, ry = rx * 1.3 + 0.006, ry * 1.3 + 0.006
        rings.append([g.bm.verts.new((rx * math.cos(2 * math.pi * i / sides), ry * math.sin(2 * math.pi * i / sides), -f * l)) for i in range(sides)])
    for a, b in zip(rings, rings[1:]):
        for i in range(sides):
            j = (i + 1) % sides
            g._face((a[i], a[j], b[j], b[i]), m, True)
    g._face(rings[0], m)
    g._face(rings[-1][::-1], m)


def ball(g, c, r, m='bone', sides=6, rows=4, scale=(1, 1, 1)):
    c = Vector(c)
    rings = []
    for j in range(1, rows):
        a = math.pi * j / rows
        rings.append([g.bm.verts.new(c + Vector((scale[0] * r * math.sin(a) * math.cos(2 * math.pi * i / sides), scale[1] * r * math.sin(a) * math.sin(2 * math.pi * i / sides), scale[2] * r * math.cos(a)))) for i in range(sides)])
    top = g.bm.verts.new(c + Vector((0, 0, r * scale[2])))
    bot = g.bm.verts.new(c - Vector((0, 0, r * scale[2])))
    for a, b in zip(rings, rings[1:]):
        for i in range(sides):
            j = (i + 1) % sides
            g._face((a[i], a[j], b[j], b[i]), m, True)
    for i in range(sides):
        j = (i + 1) % sides
        g._face((top, rings[0][i], rings[0][j]), m, True)
        g._face((bot, rings[-1][j], rings[-1][i]), m, True)


def pelvis():
    g = G()
    ball(g, (0, 0, -0.03), 0.1, 'bone', 8, 4, (0.72, 1.12, 0.55))
    g.tube([(-0.06, 0, -0.05), (-0.09, 0, -0.1)], 0.018, 'bone', 4, 1)
    for o in (-1, 1):
        g.tube([(-0.05, o * 0.04, 0.0), (-0.03, o * 0.125, 0.04), (0.05, o * 0.135, 0.0)], 0.016, 'bone', 4, 2)
    return g


def chest():
    """Spine, ribs, what's in them. The sheet: a cage, visibly empty below it."""
    g = G()
    if SUIT:
        z = [(-0.02, 0.092, 0.13), (0.1, 0.078, 0.112), (0.22, 0.092, 0.14), (0.36, 0.115, 0.175), (0.48, 0.11, 0.195), (0.56, 0.075, 0.165), (0.61, 0.045, 0.065)]
        rings = []
        for zz, rx, ry in z:
            rings.append([g.bm.verts.new((rx * math.cos(2 * math.pi * i / 12), ry * math.sin(2 * math.pi * i / 12), zz)) for i in range(12)])
        for a, b in zip(rings, rings[1:]):
            for i in range(12):
                j = (i + 1) % 12
                g._face((a[i], a[j], b[j], b[i]), 'bone', True)
        # One clean seam up the back, one down the front: nothing else on him.
        g.tube([(-0.09, 0, 0.1), (-0.105, 0, 0.3), (-0.095, 0, 0.56)], 0.006, 'sinew', 4, 2)
        for o in (-1, 1):
            ball(g, (0, o * SHOULDER_Y, SHOULDER_Z), 0.04, 'bone', 8, 4)
        return g
    # The dark inside and the waist's sinew.
    z = [(0.0, 0.06, 0.085), (0.12, 0.05, 0.072), (0.22, 0.066, 0.105), (0.36, 0.08, 0.142), (0.5, 0.075, 0.15), (0.57, 0.05, 0.11), (0.62, 0.03, 0.04)]
    rings = []
    for zz, rx, ry in z:
        rings.append([g.bm.verts.new((rx * math.cos(2 * math.pi * i / 8) - 0.006, ry * math.sin(2 * math.pi * i / 8), zz)) for i in range(8)])
    for a, b in zip(rings, rings[1:]):
        for i in range(8):
            j = (i + 1) % 8
            g._face((a[i], a[j], b[j], b[i]), 'sinew', True)
    # Vertebrae.
    for i in range(12):
        zz = 0.02 + i * 0.048
        g.box((-0.075, 0, zz), (0.05, 0.05, 0.034), 'bone')
    # The ribs: from the spine round to the breastbone, falling as they go.
    for i in range(9):
        f = i / 8
        zz = 0.235 + f * 0.27
        w = 0.11 + 0.052 * math.sin(math.pi * (0.25 + 0.72 * f))
        for o in (-1, 1):
            g.tube([(-0.075, o * 0.02, zz + 0.012), (-0.045, o * w * 0.86, zz + 0.012), (0.03, o * w, zz - 0.025), (0.082, o * (0.03 + w * 0.3), zz - 0.05)], 0.0085, 'bone', 4, 2)
    g.box((0.092, 0, 0.385), (0.012, 0.036, 0.24), 'bone')
    # Clavicles and the ball of each shoulder, nothing more.
    for o in (-1, 1):
        g.tube([(0.07, o * 0.02, 0.53), (0.03, o * 0.1, 0.56), (-0.01, o * (SHOULDER_Y - 0.01), SHOULDER_Z + 0.015)], 0.012, 'bone', 4, 2)
        ball(g, (0, o * SHOULDER_Y, SHOULDER_Z), 0.034, 'bone', 6, 4)
        g.tube([(-0.075, o * 0.02, 0.56), (-0.07, o * 0.09, 0.53), (-0.03, o * 0.15, 0.49)], 0.012, 'bone', 4, 2)  # the blade
    return g


def head():
    """Neck, ring collar, a smooth dome to a ridge, a dark face, one red line. From the neck's base."""
    g = G()
    g.cyl((0, 0, 0), (0.005, 0, NECK), 0.05 if SUIT else 0.042, 0.045 if SUIT else 0.038, 8, 'bone' if SUIT else 'sinew')
    for i in range(0 if SUIT else 3):
        g.cyl((0.003 * i, 0, 0.02 + i * 0.03), (0.003 * i, 0, 0.033 + i * 0.03), 0.05, 0.05, 8, 'bone')
    cz = HEAD_C
    rx, ry, rz = HEAD_R
    if SUIT:
        rx, ry, rz = rx * 0.9, ry * 0.9, rz * 0.9   # (Same head, sized to a body rather than a skeleton.)
    nu, nv = 18, 12
    rows = []

    def pt(u, v, off=0.0):
        a = 2 * math.pi * u
        e = math.pi * (v - 0.5)
        return Vector(((rx + off) * math.cos(e) * math.cos(a), (ry + off) * math.cos(e) * math.sin(a), cz + (rz + off) * math.sin(e)))

    for j in range(nv + 1):
        rows.append([g.bm.verts.new(pt(i / nu, j / nv)) for i in range(nu)])
    for j in range(nv):
        for i in range(nu):
            k = (i + 1) % nu
            # The face's dark: the front third, from the jaw to over the brow.
            az = min(i, nu - 1 - i)
            face = az < 4 and 2 <= j <= 6
            g._face((rows[j][i], rows[j][k], rows[j + 1][k], rows[j + 1][i]), 'dark' if face else 'helmet', True)

    def strip(e0, e1, a0, a1, off, m, n=10):
        lo, hi = [], []
        for i in range(n + 1):
            u = (a0 + (a1 - a0) * i / n) / 360
            lo.append(g.bm.verts.new(pt(u, 0.5 + e0 / 180, off)))
            hi.append(g.bm.verts.new(pt(u, 0.5 + e1 / 180, off)))
        for i in range(n):
            g._face((lo[i], lo[i + 1], hi[i + 1], hi[i]), m, True)

    strip(-13, 13, -62, 62, 0.003, 'dark')       # The visor's slot.
    strip(-8.5, 8.5, -56, 56, 0.008, 'red')      # Its fringe, red.
    strip(-5.0, 5.0, -52, 52, 0.012, 'visor')    # The line.
    # Brow ridge over it, a keel along the crown, the seam behind the jaw.
    strip(13, 17, -65, 65, 0.008, 'bone', 8)
    for side in (-1, 1):
        strip(-36, -30, side * 30, side * 95, 0.004, 'bone', 5)
    g.tube([pt(0.0, 0.85, 0.006), pt(0.0, 1.0, 0.012), pt(0.5, 0.86, 0.008), pt(0.5, 0.6, 0.004)], 0.011, 'bone', 4, 3)
    # A collar plate low on the skull at the back where the cables root.
    g.box((-rx * 0.78, 0, cz - 0.06), (0.05, 0.11, 0.09), 'iron')
    return g


def upper_arm():
    g = G()
    limb(g, ARM_U, [(0.0, 0.034, 0.034), (0.3, 0.04, 0.036), (0.75, 0.027, 0.027), (1.0, 0.031, 0.031)])
    ball(g, (0, 0, -ARM_U), 0.03, 'bone', 6, 3)
    return g


def forearm():
    g = G()
    limb(g, ARM_F, [(0.0, 0.029, 0.029), (0.25, 0.03, 0.033), (0.8, 0.019, 0.023), (1.0, 0.02, 0.027)], sides=6)
    g.cyl((0, 0.013, -0.02), (0, -0.013, -ARM_F + 0.01), 0.008, 0.008, 4, 'bone')
    return g


def hand():
    """Long-fingered, the fingers curling toward its -X (down, when the forearm's forward)."""
    g = G()
    k = 1.7 if SUIT else 1.0
    g.box((0, 0, -0.045), (0.024 * (1.8 if SUIT else 1.0), 0.066 if SUIT else 0.06, 0.09), 'bone')
    for i, o in enumerate((-0.024, -0.008, 0.008, 0.024)):
        l = 0.125 if 0 < i < 3 else 0.105
        g.tube([(0, o, -0.085), (-0.012, o * 1.1, -0.085 - l * 0.45), (-0.04, o * 1.15, -0.085 - l * 0.8), (-0.075, o * 1.15, -0.085 - l * 0.95)], 0.0065 * k, 'bone', 4, 2, end_r=0.0045 * k)
    g.tube([(-0.002, 0.03, -0.02), (-0.03, 0.05, -0.06), (-0.055, 0.04, -0.1)], 0.0075 * k, 'bone', 4, 2, end_r=0.005 * k)
    return g


def thigh():
    g = G()
    limb(g, LEG_U, [(0.0, 0.066, 0.062), (0.25, 0.066, 0.06), (0.75, 0.04, 0.04), (1.0, 0.042, 0.044)], sides=8)
    ball(g, (0.018, 0, -LEG_U), 0.04, 'bone', 6, 3)
    return g


def shin():
    g = G()
    limb(g, LEG_L, [(0.0, 0.04, 0.042), (0.25, 0.046, 0.044), (0.75, 0.024, 0.026), (1.0, 0.026, 0.03)], sides=7)
    g.cyl((-0.016, 0, -0.03), (-0.012, 0, -LEG_L + 0.02), 0.012, 0.009, 4, 'sinew')
    return g


def foot():
    """Toes +X, the sole 0.05 under the ankle."""
    g = G()
    ball(g, (0, 0, -0.012), 0.03, 'bone', 6, 3)
    if SUIT:
        # A plain boot, shut.
        g.beam((-0.06, 0, -0.04), (0.2, 0, -0.045), 0.1, 0.06, 'bone')
        g.cyl((0, 0, 0.05), (0, 0, -0.03), 0.046, 0.05, 8, 'bone')
        return g
    g.beam((-0.04, 0, -0.04), (0.12, 0, -0.04), 0.075, 0.03, 'bone')
    for i, o in enumerate((-0.03, -0.012, 0.006, 0.024)):
        g.beam((0.12, o, -0.042), (0.21 - 0.01 * i, o * 1.15, -0.048), 0.014, 0.014, 'bone')
    return g


SEGMENTS = [
    # name, parent, joint offset from the parent, builder
    ('Rider_Pelvis', None, (0, 0, PELVIS_Z), pelvis),
    ('Rider_Spine', 'Rider_Pelvis', (0, 0, 0.0), chest),
    ('Rider_Head', 'Rider_Spine', (0, 0, SPINE), head),
    ('Rider_UpperArmL', 'Rider_Spine', (0, SHOULDER_Y, SHOULDER_Z), upper_arm),
    ('Rider_ForearmL', 'Rider_UpperArmL', (0, 0, -ARM_U), forearm),
    ('Rider_HandL', 'Rider_ForearmL', (0, 0, -ARM_F), hand),
    ('Rider_UpperArmR', 'Rider_Spine', (0, -SHOULDER_Y, SHOULDER_Z), upper_arm),
    ('Rider_ForearmR', 'Rider_UpperArmR', (0, 0, -ARM_U), forearm),
    ('Rider_HandR', 'Rider_ForearmR', (0, 0, -ARM_F), hand),
    ('Rider_ThighL', 'Rider_Pelvis', (0, HIP_Y, HIP_Z), thigh),
    ('Rider_ShinL', 'Rider_ThighL', (0, 0, -LEG_U), shin),
    ('Rider_FootL', 'Rider_ShinL', (0, 0, -LEG_L), foot),
    ('Rider_ThighR', 'Rider_Pelvis', (0, -HIP_Y, HIP_Z), thigh),
    ('Rider_ShinR', 'Rider_ThighR', (0, 0, -LEG_U), shin),
    ('Rider_FootR', 'Rider_ShinR', (0, 0, -LEG_L), foot),
]


def build(mats):
    """Makes the segments' objects under a `Rider` root (the seat), in bind pose. Returns the root and {name: object}."""
    root = bpy.data.objects.new('Rider', None)
    bpy.context.scene.collection.objects.link(root)
    obs = {}
    for name, parent, off, fn in SEGMENTS:
        g = fn()
        o = S.link_part(name, g, mats, centre=(0, 0, 0))
        g.free()
        o.rotation_mode = 'QUATERNION'
        o.location = off
        o.parent = obs[parent] if parent else root
        obs[name] = o
    return root, obs


def visor_card(head, scale=1.0):
    """A soft red bloom on the line, in the head's frame: at the scene's 1/7 the line itself is thinner than a block and comes and goes. This card is as tall as a block at 32 m on rider_thin, so one's always red. Blended, past white."""
    import numpy as np
    name = 'rider_visor_glow'
    path = os.path.join(S.TEX_DIR, name + '.png')
    img = bpy.data.images.get(name)
    if img is None:
        W, H = 96, 48
        u = np.abs(np.linspace(-1, 1, W))[None, :]
        v = np.abs(np.linspace(-1, 1, H))[:, None]
        a = np.exp(-(u / 0.62) ** 2 - (v / 0.56) ** 2) * (1 - u ** 2) * (1 - v ** 2) * 0.72
        px = np.zeros((H, W, 4), np.float32)
        px[..., 0] = 1.0
        px[..., 1] = 0.05
        px[..., 2] = 0.035
        px[..., 3] = a
        img = bpy.data.images.new(name, W, H, alpha=True)
        img.pixels.foreach_set(px.ravel())
        img.filepath_raw = path
        img.file_format = 'PNG'
        img.save()
        img.pack()
    m = bpy.data.materials.new('City5BossVisorGlowRed')
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes['Principled BSDF']
    it = nt.nodes.new('ShaderNodeTexImage')
    it.image = img
    uvn = nt.nodes.new('ShaderNodeUVMap')
    uvn.uv_map = 'UVMap'
    nt.links.new(uvn.outputs['UV'], it.inputs['Vector'])
    nt.links.new(it.outputs['Color'], p.inputs['Base Color'])
    nt.links.new(it.outputs['Alpha'], p.inputs['Alpha'])
    p.inputs['Emission Color'].default_value = (1.0, 0.06, 0.04, 1)
    p.inputs['Emission Strength'].default_value = 1.5
    p.inputs['Roughness'].default_value = 1.0
    m.surface_render_method = 'BLENDED'
    m.use_backface_culling = True
    hw, hh = 0.27 * scale, 0.128 * scale
    x = HEAD_R[0] + 0.022
    z = HEAD_C
    me = bpy.data.meshes.new('Rider_VisorGlow')
    me.from_pydata([(x, hw, z - hh), (x, -hw, z - hh), (x, -hw, z + hh), (x, hw, z + hh)], [], [(1, 0, 3, 2)])
    me.materials.append(m)
    uv = me.uv_layers.new(name='UVMap')
    lp = {1: (0, 0), 0: (1, 0), 3: (1, 1), 2: (0, 1)}
    for i, l in enumerate(me.loops):
        uv.data[i].uv = lp[l.vertex_index]
    me.update()
    o = bpy.data.objects.new('Rider_VisorGlow', me)
    bpy.context.scene.collection.objects.link(o)
    o.parent = head
    return o


def rot(axis, deg):
    return Quaternion(Vector(axis), math.radians(deg))


def seated(obs):
    """The throne: upright, hands on the arms, feet flat. Facing +X; the machine turns him round. As the sheet."""
    q = {
        'Rider_Spine': rot((0, 1, 0), -3),
        'Rider_Head': rot((0, 1, 0), 5),
        'Rider_ThighL': rot((0, 1, 0), -88) @ rot((1, 0, 0), 7),
        'Rider_ThighR': rot((0, 1, 0), -88) @ rot((1, 0, 0), -7),
        'Rider_ShinL': rot((1, 0, 0), -7) @ rot((0, 1, 0), 92),
        'Rider_ShinR': rot((1, 0, 0), 7) @ rot((0, 1, 0), 92),
        'Rider_UpperArmL': rot((1, 0, 0), 24) @ rot((0, 1, 0), -14),
        'Rider_UpperArmR': rot((1, 0, 0), -24) @ rot((0, 1, 0), -14),
        'Rider_ForearmL': rot((1, 0, 0), -18) @ rot((0, 1, 0), -76),
        'Rider_ForearmR': rot((1, 0, 0), 18) @ rot((0, 1, 0), -76),
        'Rider_HandL': rot((0, 1, 0), 8),
        'Rider_HandR': rot((0, 1, 0), 8),
    }
    for k, v in q.items():
        obs[k].rotation_quaternion = v
    bpy.context.view_layer.update()


def _aim(d, pole):
    """A rotation taking the bone's -Z to d, its +X toward the pole."""
    z = -d.normalized()
    x = (pole - z * pole.dot(z)).normalized()
    y = z.cross(x)
    return Matrix((x, y, z)).transposed().to_quaternion()


def _two_bone(a, t, l1, l2, pole):
    """Where the middle joint goes between a and t."""
    d = t - a
    dist = min(d.length, (l1 + l2) * 0.999)
    x = (l1 * l1 - l2 * l2 + dist * dist) / (2 * dist)
    h = math.sqrt(max(0.0, l1 * l1 - x * x))
    n = d.normalized()
    p = (pole - n * pole.dot(n)).normalized()
    return a + n * x + p * h


def on_bike(obs, k, seat, grip, peg):
    """Sits him on bike5, in the bike's frame (upright, before its 5 degree stand lean). seat: where his origin is; grip, peg: (x, |y|, z) in the same frame. k: his scale."""
    def local(p):
        return (Vector(p) - Vector(seat)) / k

    q_pelvis = rot((0, 1, 0), 14)
    q_spine = rot((0, 1, 0), 30)
    q_head = rot((0, 1, 0), -36)
    obs['Rider_Pelvis'].rotation_quaternion = q_pelvis
    obs['Rider_Spine'].rotation_quaternion = q_spine
    obs['Rider_Head'].rotation_quaternion = q_head
    pelvis_at = Vector((0, 0, PELVIS_Z))
    chest_q = q_pelvis @ q_spine
    for o, sn in ((1, 'L'), (-1, 'R')):
        # The arm.
        sh = pelvis_at + chest_q @ Vector((0, o * SHOULDER_Y, SHOULDER_Z))
        t = local((grip[0], o * grip[1], grip[2]))
        # Wrist short of the grip by the palm.
        wrist = t + Vector((-0.06, -o * 0.0, 0.05))
        el = _two_bone(sh, wrist, ARM_U, ARM_F, Vector((-0.3, o * 0.9, -0.5)))
        qu = _aim(el - sh, Vector((1, 0, 0)))
        qf = _aim(wrist - el, Vector((0, 0, 1)))
        # The hand goes on along the grip, inward, fingers over it.
        qh = _aim(Vector((0.72, -o * 0.55, -0.42)), Vector((0, 0, 1)))
        obs[f'Rider_UpperArm{sn}'].rotation_quaternion = chest_q.inverted() @ qu
        obs[f'Rider_Forearm{sn}'].rotation_quaternion = qu.inverted() @ qf
        obs[f'Rider_Hand{sn}'].rotation_quaternion = qf.inverted() @ qh
        # The leg.
        hip = pelvis_at + q_pelvis @ Vector((0, o * HIP_Y, HIP_Z))
        ank = local((peg[0], o * peg[1], peg[2]))
        kn = _two_bone(hip, ank, LEG_U, LEG_L, Vector((1, o * 0.25, 0.7)))
        qt = _aim(kn - hip, Vector((1, 0, 0)))
        qs = _aim(ank - kn, Vector((1, 0, 0)))
        obs[f'Rider_Thigh{sn}'].rotation_quaternion = q_pelvis.inverted() @ qt
        obs[f'Rider_Shin{sn}'].rotation_quaternion = qt.inverted() @ qs
        obs[f'Rider_Foot{sn}'].rotation_quaternion = qs.inverted() @ rot((0, 1, 0), 18)
    bpy.context.view_layer.update()
