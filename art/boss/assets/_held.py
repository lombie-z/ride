"""What the Held group shares (weapon_fire, weapon_taser, boss_hands): the poses, the shape helpers, the paint-and-bake, the lite export, the stills.

Frames.
  Grip frame: a weapon's own, origin on its handle's axis in the middle of the fist. Blender +Z along the barrel to the muzzle, -Y the side that faces
  the rider, +X the rider's right. Exported, three's axes: +Y to the muzzle, +Z to the rider.
  Camera space: as hands.glb. Built in Blender with the camera at the origin looking down +Y, Z up; exported Y up, so -Z ahead, +Y up in three.
  Bike frame: bike5.glb's mesh with its parked lean taken off: +X ahead, +Y left, Z up, the road at 0.

Poses are grip frame -> camera space. Raised is fitted to concept-boss-armoury at fov 82; Bars to bike5's grips with the eye where the site puts it
(RiderEye less 0.22 back, 0.07 down: bike frame (-0.14, 0, 1.45)), at RING_PITCH.
"""
import math
import os
import subprocess
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import _bossmats as B  # noqa: E402
import _common as A  # noqa: E402

BLENDER_CHECK = True
TEX_DIR = B.BOSS_TEX
EYE = Vector((-0.14, 0.0, 1.45))      # bike frame
FOV = 82.0
HALT_PITCH = 6.0                      # the armoury's still (art/boss/blockout.py)
RING_PITCH = 3.0                      # SITE.md
GRIP_R = 0.016                        # the handle under the fist, both weapons
GRIP_LEN = {'fire': 0.445, 'taser': 0.31}   # grip to muzzle, grip to the tines' tips: as long as the image's screen spacing says at this lens


def warp(bm, xy, z_up, z_down=None):
    """Pull a part-built weapon to the image's proportions: above the fist narrower by xy and shorter by z_up; below it shorter by z_down."""
    for v in bm.verts:
        v.co = warp_point(v.co, xy, z_up, z_down)


def warp_point(p, xy, z_up, z_down=None):
    """xy and z_up may be numbers, or functions of the height z."""
    x, y, z = p
    if z > 0.06:
        k = xy(z) if callable(xy) else xy
        return Vector((x * k, y * k, z_up(z) if callable(z_up) else 0.06 + (z - 0.06) * z_up))
    if z_down and z < -0.06:
        return Vector((x, y, -0.06 + (z + 0.06) * z_down))
    return Vector((x, y, z))


def bike_to_cam(pitch):
    """Bike frame -> camera space, the camera looking `pitch` degrees down."""
    basis = Matrix(((0, -1, 0, 0), (1, 0, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1)))
    return Matrix.Rotation(math.radians(pitch), 4, 'X') @ basis @ Matrix.Translation(-EYE)


def _frame(grip, axis, side_hint, roll):
    """Grip frame -> camera space: its +Z along axis, its +X as near side_hint as that allows, then rolled about the axis (degrees)."""
    z = Vector(axis).normalized()
    x = (Vector(side_hint) - z * Vector(side_hint).dot(z)).normalized()
    y = z.cross(x)
    m = Matrix((x, y, z)).transposed().to_4x4()
    m = m @ Matrix.Rotation(math.radians(roll), 4, 'Z')
    m.translation = grip
    return m


def _fit(grip_tan, depth, tip_tan, length):
    """A grip at screen tangents grip_tan and this depth, a point `length` along the weapon at screen tangents tip_tan: where it must be, by depth."""
    G = Vector((grip_tan[0] * depth, depth, grip_tan[1] * depth))
    d = Vector((tip_tan[0], 1.0, tip_tan[1]))
    # |t d - G| = length, the far root.
    a = d.dot(d)
    b = -2 * d.dot(G)
    c = G.dot(G) - length * length
    t = (-b + math.sqrt(b * b - 4 * a * c)) / (2 * a)
    return G, ((d * t) - G).normalized()


def pose_raised(which):
    """Off the image: screen tangents are (px - centre) / 541 at its 941 high, if its lens is the stills' fov 82."""
    if which == 'fire':
        G, ax = _fit((0.84, -0.33), 0.32, (0.66, 0.56), GRIP_LEN['fire'])
        return _frame(G, ax, (1, 0, 0), -30.0)
    G, ax = _fit((-0.93, -0.27), 0.32, (-0.635, 0.53), GRIP_LEN['taser'])
    return _frame(G, ax, (1, 0, 0), 8.0)


def pose_bars(which):
    """On the grip of the bars, bike frame. Muzzle straight ahead and up a little, off the switch block: the weapon lies low at the frame's edge."""
    s = -1 if which == 'fire' else 1  # the rider's right is -Y on the bike
    b0, b1 = Vector((0.405, s * 0.40, 0.96)), Vector((0.28, s * 0.56, 0.905))
    G = b0.lerp(b1, 0.42) + Vector((0.0, 0.0, 0.052))
    ax = Vector((1.0, s * -0.02, 0.30)).normalized()
    # (In the bike's frame: the tank's side, its +X, out and up.)
    hint = Vector((0.0, s * 1.0, 0.0)) if which == 'fire' else Vector((0.0, -1.0, 0.0))
    z = ax
    x = (hint - z * hint.dot(z)).normalized()
    y = z.cross(x)
    m = Matrix((x, y, z)).transposed().to_4x4()
    m = m @ Matrix.Rotation(math.radians(-55.0 if which == 'fire' else 40.0), 4, 'Z')
    m.translation = G
    return m


# ----------------------------------------------------------------- shape helpers, on a bmesh, all with their faces' material_index set
def lathe(bm, profile, cx=0.0, cy=0.0, seg=16, mat=0, cap=(True, True)):
    """(r, z) rings about a Z axis at (cx, cy)."""
    rings = []
    for r, z in profile:
        rings.append([bm.verts.new((cx + r * math.cos(math.tau * (i + 0.5) / seg), cy + r * math.sin(math.tau * (i + 0.5) / seg), z)) for i in range(seg)])
    for a, b in zip(rings, rings[1:]):
        for i in range(seg):
            j = (i + 1) % seg
            bm.faces.new((a[i], a[j], b[j], b[i])).material_index = mat
    if cap[0] and profile[0][0] > 1e-4:
        bm.faces.new(list(reversed(rings[0]))).material_index = mat
    if cap[1] and profile[-1][0] > 1e-4:
        bm.faces.new(rings[-1]).material_index = mat
    return rings


def lathe_axis(bm, profile, origin, axis, seg=12, mat=0, cap=(True, True)):
    """(r, t) rings along any axis from origin."""
    z = Vector(axis).normalized()
    x = Vector((1, 0, 0)) if abs(z.x) < 0.9 else Vector((0, 1, 0))
    x = (x - z * x.dot(z)).normalized()
    y = z.cross(x)
    o = Vector(origin)
    rings = []
    for r, t in profile:
        rings.append([bm.verts.new(o + z * t + (x * math.cos(math.tau * (i + 0.5) / seg) + y * math.sin(math.tau * (i + 0.5) / seg)) * r) for i in range(seg)])
    for a, b in zip(rings, rings[1:]):
        for i in range(seg):
            j = (i + 1) % seg
            bm.faces.new((a[i], a[j], b[j], b[i])).material_index = mat
    if cap[0] and profile[0][0] > 1e-4:
        bm.faces.new(list(reversed(rings[0]))).material_index = mat
    if cap[1] and profile[-1][0] > 1e-4:
        bm.faces.new(rings[-1]).material_index = mat
    return rings


def block(bm, centre, size, mat=0, chamfer=0.0, rot=None):
    """A box, its edges chamfered once."""
    res = bmesh.ops.create_cube(bm, size=1.0)
    vs = res['verts']
    M = Matrix.Translation(Vector(centre))
    if rot is not None:
        M = M @ rot.to_4x4()
    M = M @ Matrix.Diagonal((*size, 1.0))
    bmesh.ops.transform(bm, matrix=M, verts=vs)
    if chamfer > 0:
        edges = list({e for v in vs for e in v.link_edges})
        out = bmesh.ops.bevel(bm, geom=list(vs) + edges, offset=chamfer, offset_type='OFFSET', segments=1, profile=0.5, affect='EDGES', clamp_overlap=True)
        faces = {f for v in vs if v.is_valid for f in v.link_faces} | set(out.get('faces', []))
    else:
        faces = {f for v in vs for f in v.link_faces}
    for f in faces:
        if f.is_valid:
            f.material_index = mat


def rivet(bm, pos, normal, r=0.004, h=0.0025, mat=0, seg=6):
    lathe_axis(bm, [(r, -0.001), (r, h * 0.5), (r * 0.55, h)], pos, normal, seg=seg, mat=mat, cap=(False, True))


def smooth_path(pts, per=6):
    """Catmull-Rom through pts."""
    P = [Vector(p) for p in pts]
    P = [P[0] * 2 - P[1]] + P + [P[-1] * 2 - P[-2]]
    out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        for k in range(per):
            t = k / per
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (-p0 + 3 * p1 - 3 * p2 + p3) * t * t * t))
    out.append(P[-2].copy())
    return out


def tube(bm, pts, radius, sides=6, mat=0, ribs=0.0, cap=(True, True)):
    """A tube along pts (parallel-transported rings). ribs: every other ring's this much fatter: the corrugated hose."""
    pts = [Vector(p) for p in pts]
    n = len(pts)
    ref = None
    rings = []
    for i in range(n):
        t = (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized()
        if ref is None:
            ref = Vector((0, 0, 1)) if abs(t.z) < 0.9 else Vector((1, 0, 0))
        ref = (ref - t * ref.dot(t)).normalized()
        b = t.cross(ref)
        r = (radius(i / (n - 1)) if callable(radius) else radius) + (ribs if i % 2 else 0.0)
        rings.append([bm.verts.new(pts[i] + (ref * math.cos(math.tau * k / sides) + b * math.sin(math.tau * k / sides)) * r) for k in range(sides)])
    for a, c in zip(rings, rings[1:]):
        for k in range(sides):
            m = (k + 1) % sides
            bm.faces.new((a[k], a[m], c[m], c[k])).material_index = mat
    if cap[0]:
        bm.faces.new(list(reversed(rings[0]))).material_index = mat
    if cap[1]:
        bm.faces.new(rings[-1]).material_index = mat


def arc_wall(bm, cx, cy, r_in, r_out, a0, a1, z0, z1, seg=4, mat=0):
    """A curved wall, closed at its ends: part of a cylinder's shell."""
    def ring(z):
        out = [bm.verts.new((cx + r_out * math.cos(a0 + (a1 - a0) * i / seg), cy + r_out * math.sin(a0 + (a1 - a0) * i / seg), z)) for i in range(seg + 1)]
        inn = [bm.verts.new((cx + r_in * math.cos(a0 + (a1 - a0) * i / seg), cy + r_in * math.sin(a0 + (a1 - a0) * i / seg), z)) for i in range(seg, -1, -1)]
        return out + inn
    a, b = ring(z0), ring(z1)
    n = len(a)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((a[i], a[j], b[j], b[i])).material_index = mat
    bm.faces.new(list(reversed(a))).material_index = mat
    bm.faces.new(b).material_index = mat


# ----------------------------------------------------------------- paint: Cycles materials that only exist to be baked
class Paint:
    """A throwaway material whose colour, roughness and metal go to an Emission, one at a time, to be baked: glTF wants plain images."""

    def __init__(self, name, base, metal=0.0, rough=0.5, dark=(0.02, 0.018, 0.016), tarnish=0.35, tarnish_scale=14.0, wear=(0.5, 0.46, 0.4), wear_amount=1.0, wear_metal=1.0,
                 speck=(0.05, 0.03, 0.02), speck_amount=0.2, rough_var=0.2, stripes=None, stripe_colour=(0.02, 0.02, 0.018), blotch=None):
        self.mat = bpy.data.materials.new('Authoring' + name)
        self.mat.use_nodes = True
        nt = self.nt = self.mat.node_tree
        nt.nodes.clear()
        n = nt.nodes
        out = n.new('ShaderNodeOutputMaterial')
        self.em = n.new('ShaderNodeEmission')
        nt.links.new(self.em.outputs[0], out.inputs['Surface'])
        tc = n.new('ShaderNodeTexCoord').outputs['Object']

        def noise(scale, detail=4.0, rough_=0.55):
            t = n.new('ShaderNodeTexNoise')
            t.inputs['Scale'].default_value = scale
            t.inputs['Detail'].default_value = detail
            t.inputs['Roughness'].default_value = rough_
            nt.links.new(tc, t.inputs['Vector'])
            return t.outputs['Fac']

        def ramp(sock, a, b):
            m = n.new('ShaderNodeMapRange')
            m.interpolation_type = 'SMOOTHSTEP'
            m.inputs['From Min'].default_value = a
            m.inputs['From Max'].default_value = b
            nt.links.new(sock, m.inputs['Value'])
            return m.outputs['Result']

        def mix(a, b, f):
            m = n.new('ShaderNodeMix')
            m.data_type = 'RGBA'
            for sock, v in (('A', a), ('B', b)):
                inp = m.inputs[sock] if sock not in ('A', 'B') else None
            ia, ib = m.inputs[6], m.inputs[7]
            for inp, v in ((ia, a), (ib, b)):
                if isinstance(v, tuple):
                    inp.default_value = (*v, 1)
                else:
                    nt.links.new(v, inp)
            if isinstance(f, (int, float)):
                m.inputs[0].default_value = f
            else:
                nt.links.new(f, m.inputs[0])
            return m.outputs[2]

        def mfac(a, b, f):
            m = n.new('ShaderNodeMix')
            m.data_type = 'FLOAT'
            for inp, v in ((m.inputs[2], a), (m.inputs[3], b)):
                if isinstance(v, (int, float)):
                    inp.default_value = v
                else:
                    nt.links.new(v, inp)
            if isinstance(f, (int, float)):
                m.inputs[0].default_value = f
            else:
                nt.links.new(f, m.inputs[0])
            return m.outputs[0]

        def math_(op, a, b=None):
            m = n.new('ShaderNodeMath')
            m.operation = op
            for inp, v in ((m.inputs[0], a), (m.inputs[1], b)):
                if v is None:
                    continue
                if isinstance(v, (int, float)):
                    inp.default_value = v
                else:
                    nt.links.new(v, inp)
            return m.outputs[0]

        # Edges: how far the bevelled normal differs from the true one. Paint goes first there.
        bev = n.new('ShaderNodeBevel')
        bev.samples = 8
        bev.inputs['Radius'].default_value = 0.0035
        geo = n.new('ShaderNodeNewGeometry')
        dot = n.new('ShaderNodeVectorMath')
        dot.operation = 'DOT_PRODUCT'
        nt.links.new(bev.outputs[0], dot.inputs[0])
        nt.links.new(geo.outputs['True Normal'], dot.inputs[1])
        edge = ramp(math_('SUBTRACT', 1.0, dot.outputs['Value']), 0.006, 0.05)
        fine = noise(170.0, 5.0, 0.6)
        mid = noise(30.0, 5.0, 0.6)
        big = noise(tarnish_scale, 3.0, 0.5)

        col = (*base,)
        col_sock = None
        if stripes:
            sx = n.new('ShaderNodeSeparateXYZ')
            nt.links.new(tc, sx.inputs[0])
            if stripes['kind'] == 'tank':
                ax = math_('SUBTRACT', sx.outputs['X'], stripes['cx'])
                ay = math_('SUBTRACT', sx.outputs['Y'], stripes['cy'])
                ang = math_('MULTIPLY', math_('ARCTAN2', ay, ax), stripes['r'])
                s = math_('ADD', ang, sx.outputs['Z'])
            else:
                s = math_('ADD', sx.outputs['X'], sx.outputs['Z'])
            fr = math_('FRACT', math_('DIVIDE', s, stripes['pitch']))
            stripe = math_('GREATER_THAN', fr, 0.5)
            col_sock = mix(base, stripe_colour, stripe)
        c0 = col_sock if col_sock is not None else base
        if blotch:
            # (The bracer's paint: big worn islands of it on black.)
            bl = ramp(noise(blotch['scale'], 5.0, 0.62), blotch['at'], blotch['at'] + 0.05)
            c0 = mix(blotch['under'], c0, bl)
        c1 = mix(c0, dark, math_('MULTIPLY', ramp(big, 0.48, 0.66), tarnish))
        specks = math_('MULTIPLY', ramp(fine, 0.60, 0.68), speck_amount * 4 if speck_amount else 0.0)
        c2 = mix(c1, speck, math_('MINIMUM', specks, 1.0))
        chip_edge = math_('MULTIPLY', edge, ramp(mid, 0.38, 0.6))
        chips = math_('MINIMUM', math_('MULTIPLY', chip_edge, wear_amount * 1.6), 1.0)
        self.colour = mix(c2, wear, chips)
        r0 = mfac(rough - rough_var * 0.5, rough + rough_var * 0.5, big)
        self.rough = mfac(r0, min(rough + 0.25, 1.0), specks)
        self.metal = mfac(metal, wear_metal, chips)
        self.met_is_float = True
        self.tex = n.new('ShaderNodeTexImage')
        self.tex.select = True
        n.active = self.tex

    def to(self, what):
        s = {'colour': self.colour, 'rough': self.rough, 'metal': self.metal}[what]
        self.nt.links.new(s, self.em.inputs['Color'])


def weapon_paints():
    return {
        'steel': Paint('Steel', (0.055, 0.052, 0.05), metal=1.0, rough=0.36, wear=(0.42, 0.39, 0.35), tarnish=0.6, speck=(0.09, 0.05, 0.03), speck_amount=0.18),
        'worn': Paint('Worn', (0.17, 0.155, 0.135), metal=1.0, rough=0.34, dark=(0.05, 0.04, 0.03), tarnish=0.8, wear=(0.62, 0.58, 0.52), speck=(0.05, 0.03, 0.02), speck_amount=0.25),
        'brass': Paint('Brass', (0.52, 0.36, 0.13), metal=1.0, rough=0.33, dark=(0.14, 0.09, 0.04), tarnish=0.7, wear=(0.8, 0.62, 0.3), speck=(0.08, 0.05, 0.02), speck_amount=0.1),
        'tank': Paint('Tank', (0.3, 0.24, 0.17), metal=0.75, rough=0.32, dark=(0.1, 0.07, 0.05), tarnish=0.85, tarnish_scale=9.0, wear=(0.6, 0.55, 0.48), speck=(0.025, 0.018, 0.014), speck_amount=0.14),
        'gold': Paint('Gold', (0.33, 0.25, 0.11), metal=0.85, rough=0.42, dark=(0.07, 0.05, 0.03), tarnish=0.75, wear=(0.66, 0.55, 0.32), speck=(0.03, 0.02, 0.015), speck_amount=0.25),
        'hose': Paint('Hose', (0.085, 0.065, 0.04), metal=0.75, rough=0.34, dark=(0.02, 0.018, 0.015), tarnish=0.6, wear=(0.2, 0.15, 0.08), wear_amount=0.4, wear_metal=1.0, speck_amount=0.0),
        'black': Paint('Black', (0.02, 0.019, 0.018), metal=0.6, rough=0.32, wear=(0.3, 0.27, 0.23), wear_amount=0.8, tarnish=0.3, speck=(0.05, 0.03, 0.02), speck_amount=0.1),
        'bright': Paint('Bright', (0.3, 0.3, 0.32), metal=1.0, rough=0.32, dark=(0.1, 0.1, 0.11), tarnish=0.6, wear=(0.85, 0.85, 0.88), wear_amount=0.8, speck=(0.08, 0.07, 0.07), speck_amount=0.12),
        'face': Paint('Face', (0.6, 0.53, 0.38), metal=0.0, rough=0.4, dark=(0.2, 0.15, 0.1), tarnish=0.5, wear=(0.6, 0.53, 0.38), wear_amount=0.0, wear_metal=0.0, speck_amount=0.05),
    }


def hazard_paint(name, stripes):
    return Paint(name, (0.5, 0.33, 0.035), metal=0.0, rough=0.5, dark=(0.13, 0.09, 0.03), tarnish=0.6, wear=(0.42, 0.38, 0.33), wear_amount=1.6, wear_metal=1.0,
                 speck=(0.04, 0.03, 0.02), speck_amount=0.3, stripes=stripes)


def uv_atlas(ob, margin=0.004):
    """UVs by islands, for the bake."""
    bpy.ops.object.select_all(action='DESELECT')
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(52), island_margin=margin, area_weight=0.0, scale_to_bounds=True)
    bpy.ops.object.mode_set(mode='OBJECT')
    ob.data.uv_layers[0].name = 'UVMap'


def _cycles(scene, samples=48):
    scene.render.engine = 'CYCLES'
    prefs = bpy.context.preferences.addons['cycles'].preferences
    try:
        prefs.compute_device_type = 'METAL'
        prefs.get_devices()
        for d in prefs.devices:
            d.use = True
        scene.cycles.device = 'GPU'
    except Exception as e:  # noqa: BLE001
        print('no GPU:', e)
    scene.cycles.samples = samples
    scene.cycles.use_denoising = False


def _save(name, rgb, size):
    img = bpy.data.images.new(name + '_out', size, size, alpha=False)
    px = np.ones((size, size, 4), np.float32)
    px[..., :3] = np.clip(rgb, 0, 1)
    img.pixels.foreach_set(px.ravel())
    os.makedirs(TEX_DIR, exist_ok=True)
    img.filepath_raw = os.path.join(TEX_DIR, name + '.jpg')
    img.file_format = 'JPEG'
    bpy.context.scene.render.image_settings.quality = 90
    img.save()
    bpy.data.images.remove(img)


def lin2srgb(c):
    c = np.clip(c, 0, None)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(c, 1 / 2.4) - 0.055)


def bake(obs, tex, size=1024, ao_dist=0.05):
    """Bake every Paint slot on these objects, to art/boss/tex/<tex>.jpg (base, AO worked in) and <tex>_orm.jpg. Slots that aren't Paint (glows) are left out of it."""
    scene = bpy.context.scene
    _cycles(scene, 32)
    w = bpy.data.worlds.new('BakeWorld')
    w.use_nodes = True
    w.light_settings.distance = ao_dist
    scene.world = w
    paints = {}
    for ob in obs:
        for m in ob.data.materials:
            if m and m.name.startswith('Authoring'):
                paints[m.name] = m
    imgs = {}
    for what in ('colour', 'rough', 'metal', 'ao'):
        img = bpy.data.images.new(f'{tex}_{what}', size, size, alpha=False, float_buffer=True)
        img.colorspace_settings.name = 'Non-Color'
        imgs[what] = img
    bpy.ops.object.select_all(action='DESELECT')
    for ob in obs:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]
    allm = {m.name: m for ob in obs for m in ob.data.materials if m}
    # (Glow slots get a throwaway image node too: the baker wants one active on every slot.)
    for what in ('colour', 'rough', 'metal', 'ao'):
        for m in allm.values():
            nt = m.node_tree
            t = nt.nodes.get('BakeTarget')
            if t is None:
                t = nt.nodes.new('ShaderNodeTexImage')
                t.name = 'BakeTarget'
            if m.name in paints:
                t.image = imgs[what]
            else:
                t.image = imgs.setdefault('_skip', bpy.data.images.new('skip', 4, 4, alpha=False))
            nt.nodes.active = t
        if what != 'ao':
            for m in paints.values():
                PAINTS_BY_MAT[m.name].to(what)
            scene.cycles.samples = 16
            bpy.ops.object.bake(type='EMIT', margin=6, use_clear=True)
        else:
            scene.cycles.samples = 48
            bpy.ops.object.bake(type='AO', margin=6, use_clear=True)
        print('baked', tex, what, flush=True)
    def arr(what):
        im = imgs[what]
        a = np.empty(size * size * 4, np.float32)
        im.pixels.foreach_get(a)
        return a.reshape(size, size, 4)[..., :3]
    col, ro, me, ao = arr('colour'), arr('rough'), arr('metal'), arr('ao')
    ao1 = ao[..., :1]
    _save(tex, lin2srgb(col * (0.5 + 0.5 * ao1)), size)
    _save(tex + '_orm', np.concatenate([ao1, ro[..., :1], me[..., :1]], axis=2), size)
    return imgs


PAINTS_BY_MAT = {}


def register(paints):
    for p in paints.values():
        PAINTS_BY_MAT[p.mat.name] = p
    return paints


def swap_baked(ob, paint_names, baked, keep_after=None):
    """Swap the bake's throwaway slots for the one baked material; glow slots stay."""
    me = ob.data
    old = list(me.materials)
    mapping = []
    new = [baked]
    for m in old:
        if m.name.startswith('Authoring'):
            mapping.append(0)
        else:
            if m not in new:
                new.append(m)
            mapping.append(new.index(m))
    idx = np.zeros(len(me.polygons), np.int32)
    me.polygons.foreach_get('material_index', idx)
    me.materials.clear()
    for m in new:
        me.materials.append(m)
    me.polygons.foreach_set('material_index', np.array(mapping, np.int32)[idx])


def shade(me, angle=38.0):
    for p in me.polygons:
        p.use_smooth = True
    me.set_sharp_from_angle(angle=math.radians(angle))


def mesh_of(name, bm, mats, recalc=True):
    me = bpy.data.meshes.new(name)
    if recalc:
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    return me


def empty(name, loc=(0, 0, 0), parent=None, matrix=None):
    o = bpy.data.objects.new(name, None)
    o.empty_display_size = 0.02
    bpy.context.scene.collection.objects.link(o)
    if parent:
        o.parent = parent
    if matrix is not None:
        o.matrix_local = matrix
    else:
        o.location = loc
    return o


def tris(obs):
    n = 0
    for o in obs:
        o.data.calc_loop_triangles()
        n += len(o.data.loop_triangles)
    return n


def export_lite(name, obs, ratio=0.6, angle=None):
    """<name>.lite.glb: about 60% of the triangles, decimated (the bake's UVs carry over)."""
    mods = []
    for o in obs:
        d = o.modifiers.new('Lite', 'DECIMATE')
        d.decimate_type = 'COLLAPSE'
        d.ratio = ratio
        d.use_collapse_triangulate = True
        mods.append((o, d))
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    total = 0
    for o in obs:
        ev = o.evaluated_get(dg)
        m = ev.to_mesh()
        m.calc_loop_triangles()
        total += len(m.loop_triangles)
        ev.to_mesh_clear()
    path = A.export(name + '.lite')
    for o, d in mods:
        o.modifiers.remove(d)
    print(f'LITE {name}: {total} tris, {os.path.getsize(path)} bytes -> {path}', flush=True)
    return total


# ----------------------------------------------------------------- stills: the image's lens, stand-in light (the site's own has yet to be seen on these)
def stand_in_world(scene, tint='armoury'):
    """The room's reflection: what the metal has to look at. Red from the lamps high either side, a cold strip ahead, dark overall."""
    w = bpy.data.worlds.new('StandIn')
    w.use_nodes = True
    nt = w.node_tree
    bg = nt.nodes['Background']
    tc = nt.nodes.new('ShaderNodeTexCoord')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tc.outputs['Generated'], sep.inputs[0])
    remap = nt.nodes.new('ShaderNodeMapRange')
    remap.inputs['From Min'].default_value = -1.0
    nt.links.new(sep.outputs['Z'], remap.inputs['Value'])
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    nt.links.new(remap.outputs['Result'], ramp.inputs['Fac'])
    cr = ramp.color_ramp
    stops = [(0.0, (0.03, 0.012, 0.012)), (0.42, (0.1, 0.035, 0.03)), (0.55, (0.4, 0.14, 0.11)), (0.7, (1.0, 0.36, 0.28)), (0.85, (0.3, 0.17, 0.15)), (1.0, (0.13, 0.11, 0.11))]
    if tint == 'ring':
        stops = [(0.0, (0.008, 0.012, 0.02)), (0.45, (0.03, 0.05, 0.09)), (0.6, (0.22, 0.32, 0.6)), (0.8, (0.5, 0.65, 1.0)), (1.0, (0.1, 0.14, 0.25))]
    cr.elements[0].position, cr.elements[0].color = stops[0][0], (*stops[0][1], 1)
    cr.elements[1].position, cr.elements[1].color = stops[-1][0], (*stops[-1][1], 1)
    for p, c in stops[1:-1]:
        e = cr.elements.new(p)
        e.color = (*c, 1)
    nt.links.new(ramp.outputs['Color'], bg.inputs['Color'])
    bg.inputs['Strength'].default_value = 1.0
    # (Seen in the metal, not by the camera.)
    lp = nt.nodes.new('ShaderNodeLightPath')
    dark = nt.nodes.new('ShaderNodeBackground')
    dark.inputs['Color'].default_value = (0.012, 0.008, 0.009, 1) if tint != 'ring' else (0.02, 0.022, 0.028, 1)
    mix = nt.nodes.new('ShaderNodeMixShader')
    nt.links.new(lp.outputs['Is Camera Ray'], mix.inputs[0])
    nt.links.new(bg.outputs[0], mix.inputs[1])
    nt.links.new(dark.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], nt.nodes['World Output'].inputs['Surface'])
    scene.world = w


def lamp(name, loc, colour, energy, size=0.5, kind='POINT'):
    d = bpy.data.lights.new(name, kind)
    d.color = colour
    d.energy = energy
    d.shadow_soft_size = size
    o = bpy.data.objects.new(name, d)
    o.location = loc
    bpy.context.scene.collection.objects.link(o)
    return o


def stand_in_lights(extra=True):
    """The armoury's two red lamps, a cold wash from the back room under the shutter. Camera space. Stills only: export leaves them out."""
    out = [lamp('LampR', (1.3, 1.1, 1.0), (1.0, 0.09, 0.05), 24.0, 0.25),
           lamp('LampL', (-1.3, 1.1, 1.0), (1.0, 0.09, 0.05), 24.0, 0.25),
           lamp('Fill', (0.3, -0.1, 0.5), (1.0, 0.88, 0.78), 8.0, 0.5), lamp('FillL', (-0.3, -0.1, 0.5), (1.0, 0.88, 0.78), 6.0, 0.5),
           lamp('Back', (0.0, 3.0, 0.2), (0.7, 0.8, 1.0), 16.0, 0.8)]
    return out


def glow_material(name, colour, strength):
    m = bpy.data.materials.new('Preview' + name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    o = nt.nodes.new('ShaderNodeOutputMaterial')
    e = nt.nodes.new('ShaderNodeEmission')
    e.inputs['Color'].default_value = (*colour, 1)
    e.inputs['Strength'].default_value = strength
    nt.links.new(e.outputs[0], o.inputs['Surface'])
    return m


def preview_flame(parent_matrix, at):
    """Still only: what the FX group's flame stands for, so the shot can be judged. Never exported."""
    bm = bmesh.new()
    prof_b = [(0.009, 0.0), (0.014, 0.012), (0.011, 0.03), (0.004, 0.045), (0.0005, 0.055)]
    lathe(bm, [(r, z + at[2]) for r, z in prof_b], cx=at[0], cy=at[1], seg=8, mat=0)
    prof_o = [(0.007, 0.022), (0.015, 0.04), (0.012, 0.07), (0.006, 0.095), (0.0005, 0.125)]
    lathe(bm, [(r, z + at[2]) for r, z in prof_o], cx=at[0] + 0.004, cy=at[1], seg=8, mat=1)
    me = mesh_of('PreviewFlame', bm, [glow_material('FlameBlue', (0.25, 0.42, 1.0), 1.1), glow_material('FlameOrange', (1.0, 0.36, 0.06), 1.0)])
    o = bpy.data.objects.new('PreviewFlame', me)
    bpy.context.scene.collection.objects.link(o)
    o.matrix_world = parent_matrix
    return o


def preview_arc(parent_matrix, rungs, seed=3):
    """Still only: the FX group's arc. Jagged ribbons between the tines. Never exported."""
    rng = np.random.default_rng(seed)
    bm = bmesh.new()
    for a, b in rungs:
        a, b = Vector(a), Vector(b)
        pts = [a]
        for i in range(1, 8):
            t = i / 8
            pts.append(a.lerp(b, t) + Vector((0, rng.uniform(-0.006, 0.006), rng.uniform(-0.018, 0.018))))
        pts.append(b)
        tube(bm, pts, 0.0009, sides=4, mat=0)
    me = mesh_of('PreviewArc', bm, [glow_material('ArcHot', (0.5, 0.65, 1.0), 2.0)])
    o = bpy.data.objects.new('PreviewArc', me)
    bpy.context.scene.collection.objects.link(o)
    o.matrix_world = parent_matrix
    return o


def camera_at(loc=(0, 0, 0), look=(0, 1, 0), fov=FOV, lens=None):
    cd = bpy.data.cameras.new('StillCam')
    cd.clip_start = 0.02
    cd.clip_end = 400
    cd.sensor_fit = 'VERTICAL'
    if lens:
        cd.lens = lens
    else:
        cd.angle_y = math.radians(fov)
    c = bpy.data.objects.new('StillCam', cd)
    bpy.context.scene.collection.objects.link(c)
    c.location = loc
    c.rotation_mode = 'QUATERNION'
    c.rotation_quaternion = (Vector(look) - Vector(loc)).normalized().to_track_quat('-Z', 'Y')
    bpy.context.scene.camera = c
    return c


def render(path, res=(1280, 720), samples=64, px7=True):
    """Cycles, denoised; and the same at the scene's pixel, as _common.still does."""
    scene = bpy.context.scene
    _cycles(scene, samples)
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 6
    scene.render.resolution_x, scene.render.resolution_y = res
    scene.render.resolution_percentage = 100
    scene.view_settings.view_transform = 'Standard'
    scene.view_settings.look = 'None'
    scene.render.image_settings.file_format = 'PNG'
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    if px7:
        k = 7
        w, h = res
        subprocess.run(['magick', path, '-filter', 'point', '-sample', f'{w // k}x{h // k}!', '-sample', f'{w // k * k}x{h // k * k}!', '-background', 'black', '-extent', f'{w}x{h}', path[:-4] + '-px7.png'], check=True)
    print('STILL', path, flush=True)


def sheet(paths, out, cols=3, labels=None):
    """A contact sheet of stills."""
    args = ['magick', 'montage'] + paths + ['-tile', f'{cols}x', '-geometry', '+4+4', '-background', '#111', out]
    subprocess.run(args, check=True)
    print('SHEET', out, flush=True)
