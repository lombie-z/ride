"""What the alarm spiral's assets share (art/boss/ASSETS.md, group "Alarm spiral"; concept-boss-alarm-run): the helix's numbers, a little geometry on bmesh, and the light.

The light's baked. Each asset is modelled with "paint" materials (the core's tiling textures, box-projected, for Cycles only), lit by real lamps with the shaft round it, and
the diffuse result goes into one atlas, used as both base and emission on one final material. That's what the site shows: no lamps at runtime, and the shaft's dim ambient
can't wash out or lose a red wall. The pieces repeat, so the lamps repeat with them: one set per 10 degrees, the seam's continuous.

Geo tags faces with lod=1 for what the phone version drops; its atlas stays the same.
"""
import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import _bossmats as B  # noqa: E402
import _common as A  # noqa: E402

sys.path.insert(0, os.path.abspath(os.path.join(HERE, '..')))

R_H = 48.0
HALF = 5.9
RI, RO = R_H - HALF, R_H + HALF
LAP = 24.0
SEG = math.radians(10.0)
DZ = -LAP / 36.0
Z_PER_RAD = LAP / (2 * math.pi)
SLOPE = LAP / (2 * math.pi * R_H)
WALL_R = RO + 0.4       # the wall's face
BACK_R = RO + 1.6       # its back
DECK_D = 1.5


def road_z(x):
    """The deck's height under a point x along the tangent, from a piece's origin on the helix's centreline."""
    return -Z_PER_RAD * math.atan2(x, R_H)


def rail_z(a):
    """How far the helix has fallen at angle a."""
    return a / SEG * DZ


def polar(r, a, z):
    """A point on the helix's frame: r, angle a, z over the deck there (falling with it)."""
    return (r * math.cos(a), r * math.sin(a), z + rail_z(a))


def helix_true(R):
    """Where the helix really stands: (centre x, y, the deck's z at its first angle, in the core's frame; first angle). road.py's helix_centre is taken at p_helix0, on the straight, a few metres
    short of where its line starts to turn, because the kerb comes on the swerve's arc and the descent's run from the arc's end. So it's off along the heading by that much, and a deck
    laid on it strays up to that far from the line. This fits the line's own axis, which is what the site rides."""
    r = R.get_run()
    h = r['axis_h']
    i = int(np.searchsorted(r['fx'], r['s_helix0'] - 8.0))
    h0 = h[i]
    j = i + int(np.nonzero(np.abs(h[i:] - h0) > 1e-3)[0][0]) - 1
    u, v = r['axis_u'][j], r['axis_v'][j]
    cu, cv = u - math.sin(h0) * R_H, v + math.cos(h0) * R_H
    x, y, z = R.run_world(cu, cv, r['z'][j])
    return x, y, z, h0 - math.pi / 2


# --- Geometry ---------------------------------------------------------------------------------------------------------------------------------------------------------
class Geo:
    """A bmesh with named paints as material slots and a lod tag per face."""

    def __init__(self, name, paints):
        self.name = name
        self.paints = list(paints)
        self.bm = bmesh.new()
        self.lod_layer = self.bm.faces.layers.int.new('lod')

    def _tag(self, faces, paint, lod, smooth=False):
        i = self.paints.index(paint)
        for f in faces:
            f.material_index = i
            f[self.lod_layer] = lod
            f.smooth = smooth
        return faces

    def face(self, pts, paint, lod=0, smooth=False, n=None):
        """A polygon; n: which way it must face (the bake lights a face from its front)."""
        f = self.bm.faces.new([self.bm.verts.new(p) for p in pts])
        if n is not None:
            f.normal_update()
            if f.normal.dot(Vector(n)) < 0:
                f.normal_flip()
        return self._tag([f], paint, lod, smooth)

    def box(self, c, size, paint, lod=0, rot=None, skip=()):
        """A box by centre and size. skip: faces left out by their outward direction ('-x', '+z', ...), so what's never seen costs nothing."""
        hx, hy, hz = size[0] / 2, size[1] / 2, size[2] / 2
        M = Matrix.Translation(Vector(c))
        if rot is not None:
            M = M @ rot.to_4x4()
        v = [M @ Vector((sx * hx, sy * hy, sz * hz)) for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)]
        faces = {'-x': (0, 1, 3, 2), '+x': (4, 6, 7, 5), '-y': (0, 4, 5, 1), '+y': (2, 3, 7, 6), '-z': (0, 2, 6, 4), '+z': (1, 5, 7, 3)}
        out = []
        for k, idx in faces.items():
            if k in skip:
                continue
            out += self.face([tuple(v[i]) for i in idx], paint, lod)
        return out

    def beam(self, a, b, w, h, paint, lod=0):
        """A box along a line, w across (horizontally), h up."""
        a, b = Vector(a), Vector(b)
        t = b - a
        L = t.length
        q = t.to_track_quat('X', 'Z')
        return self.box(tuple((a + b) / 2), (L, w, h), paint, lod, rot=q.to_matrix())

    def arcbox(self, ri, ro, a0, a1, z0, z1, paint, n=3, lod=0, skip=()):
        """A curved box, radii ri..ro, angles a0..a1, falling with the helix. skip: 'in', 'out', 'top', 'bot', 'a0', 'a1'."""
        rows = []
        for i in range(n + 1):
            a = a0 + (a1 - a0) * i / n
            rows.append([polar(r, a, z) for r, z in ((ri, z0), (ro, z0), (ro, z1), (ri, z1))])
        names = ['bot', 'out', 'top', 'in']
        out = []
        for i, (p, q) in enumerate(zip(rows, rows[1:])):
            am = a0 + (a1 - a0) * (i + 0.5) / n
            radial = Vector((math.cos(am), math.sin(am), 0))
            dirs = {'bot': Vector((0, 0, -1)), 'top': Vector((0, 0, 1)), 'out': radial, 'in': -radial}
            for k in range(4):
                if names[k] in skip:
                    continue
                j = (k + 1) % 4
                out += self.face((p[k], p[j], q[j], q[k]), paint, lod, n=dirs[names[k]])
        along0 = Vector((-math.sin(a0), math.cos(a0), 0)) * (1 if a1 > a0 else -1)
        along1 = Vector((-math.sin(a1), math.cos(a1), 0)) * (1 if a1 > a0 else -1)
        if 'a0' not in skip:
            out += self.face(rows[0], paint, lod, n=-along0)
        if 'a1' not in skip:
            out += self.face(rows[-1], paint, lod, n=along1)
        return out

    def tube(self, path, r, sides, paint, lod=0, caps=False, arc=None, up=Vector((0, 0, 1))):
        """A tube along a path; arc=(from, to) in radians about the path, for the half that's seen. Smooth."""
        path = [Vector(p) for p in path]
        rings = []
        n = sides if arc is None else sides + 1
        for i, p in enumerate(path):
            t = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized()
            side = t.cross(up)
            if side.length < 1e-6:
                side = t.cross(Vector((1, 0, 0)))
            side.normalize()
            u = side.cross(t).normalized()
            ring = []
            for k in range(n):
                th = (2 * math.pi * k / sides) if arc is None else arc[0] + (arc[1] - arc[0]) * k / sides
                ring.append(self.bm.verts.new(p + side * (r * math.cos(th)) + u * (r * math.sin(th))))
            rings.append(ring)
        out = []
        for i, (a, b) in enumerate(zip(rings, rings[1:])):
            mid = (path[i] + path[i + 1]) / 2
            for k in range(sides):
                j = (k + 1) % n
                f = self.bm.faces.new((a[k], a[j], b[j], b[k]))
                f.normal_update()
                if f.normal.dot(f.calc_center_median() - mid) < 0:
                    f.normal_flip()
                out.append(f)
        if caps and arc is None:
            out.append(self.bm.faces.new(list(reversed(rings[0]))))
            out.append(self.bm.faces.new(rings[-1]))
        return self._tag(out, paint, lod, smooth=True)

    def done(self):
        me = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(me)
        self.bm.free()
        for p in self.paints:
            me.materials.append(PAINTS[p])
        return me


def obj(me, name=None, loc=(0, 0, 0), rot_z=0.0, parent=None):
    o = bpy.data.objects.new(name or me.name, me)
    bpy.context.scene.collection.objects.link(o)
    o.location = loc
    o.rotation_euler = (0, 0, rot_z)
    if parent is not None:
        o.parent = parent
    return o


def empty(name, loc, parent=None):
    e = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(e)
    e.empty_display_size = 0.3
    e.location = loc
    if parent is not None:
        e.parent = parent
    return e


# --- Paint: what the bake sees ---------------------------------------------------------------------------------------------------------------------------------------
PAINTS = {}


def _tex_node(nt, kit, tex, coord, scale, blend=0.2):
    mp = nt.nodes.new('ShaderNodeMapping')
    mp.inputs['Scale'].default_value = (scale, scale, scale)
    nt.links.new(coord, mp.inputs['Vector'])
    it = nt.nodes.new('ShaderNodeTexImage')
    it.image = kit.TEX(tex)
    it.projection = 'BOX'
    it.projection_blend = blend
    nt.links.new(mp.outputs['Vector'], it.inputs['Vector'])
    return it


def paint(kit, name, tex=None, scale=0.25, tint=(1, 1, 1), tex2=None, scale2=0.2, tint2=(1, 1, 1), mask=0.0, emit=None, strength=0.0):
    """A bake-only material: tex (box-projected, in the object's frame, so neighbours agree) times tint; tex2 over it in noisy patches; a little of its own light (hazard paint keeps its colour under the red)."""
    m = bpy.data.materials.new('City5BossBake' + name)
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes['Principled BSDF']
    p.inputs['Roughness'].default_value = 0.85
    p.inputs['Metallic'].default_value = 0.0
    tc = nt.nodes.new('ShaderNodeTexCoord')
    obj_co = tc.outputs['Object']
    col = None
    if tex:
        a = _tex_node(nt, kit, tex, obj_co, scale)
        mul = nt.nodes.new('ShaderNodeMix')
        mul.data_type = 'RGBA'
        mul.blend_type = 'MULTIPLY'
        mul.inputs['Factor'].default_value = 1.0
        nt.links.new(a.outputs['Color'], mul.inputs['A'])
        mul.inputs['B'].default_value = (*tint, 1)
        col = mul.outputs['Result']
        if tex2:
            b = _tex_node(nt, kit, tex2, obj_co, scale2)
            mul2 = nt.nodes.new('ShaderNodeMix')
            mul2.data_type = 'RGBA'
            mul2.blend_type = 'MULTIPLY'
            mul2.inputs['Factor'].default_value = 1.0
            nt.links.new(b.outputs['Color'], mul2.inputs['A'])
            mul2.inputs['B'].default_value = (*tint2, 1)
            nz = nt.nodes.new('ShaderNodeTexNoise')
            nz.inputs['Scale'].default_value = 0.55
            nz.inputs['Detail'].default_value = 5.0
            nt.links.new(obj_co, nz.inputs['Vector'])
            mr = nt.nodes.new('ShaderNodeMapRange')
            mr.inputs['From Min'].default_value = 0.52 - mask * 0.12
            mr.inputs['From Max'].default_value = 0.6 - mask * 0.12
            nt.links.new(nz.outputs['Fac'], mr.inputs['Value'])
            mx = nt.nodes.new('ShaderNodeMix')
            mx.data_type = 'RGBA'
            nt.links.new(mr.outputs['Result'], mx.inputs['Factor'])
            nt.links.new(col, mx.inputs['A'])
            nt.links.new(mul2.outputs['Result'], mx.inputs['B'])
            col = mx.outputs['Result']
    if col is not None:
        nt.links.new(col, p.inputs['Base Color'])
    else:
        p.inputs['Base Color'].default_value = (*tint, 1)
    if emit:
        p.inputs['Emission Color'].default_value = (*emit, 1)
        p.inputs['Emission Strength'].default_value = strength
    PAINTS[name] = m
    return m


def paints(kit):
    """The run's paints, as the image has them: dark worn steel, not orange; rust in patches; yellow that holds under the red."""
    steel = dict(tex='riveted_steel', scale=0.15, tex2='heavy_rust', scale2=0.13)
    paint(kit, 'plate_a', tex='dark_steel', scale=0.2, tint=(0.34, 0.33, 0.34))
    paint(kit, 'plate_b', tex='dark_steel', scale=0.23, tint=(0.2, 0.195, 0.205))
    paint(kit, 'plate_c', tex='dark_steel', scale=0.18, tint=(0.48, 0.47, 0.48))
    paint(kit, 'tread', tex='riveted_steel', scale=1.1, tint=(0.09, 0.09, 0.09))
    paint(kit, 'wall', tint=(0.5, 0.48, 0.46), tint2=(0.26, 0.23, 0.21), mask=-1.0, **steel)
    paint(kit, 'leaf', tex='riveted_steel', scale=0.3, tint=(0.66, 0.6, 0.55), tex2='heavy_rust', scale2=0.2, tint2=(0.3, 0.25, 0.22), mask=-0.3)
    paint(kit, 'rust', tex='heavy_rust', scale=0.25, tint=(0.4, 0.36, 0.33))
    paint(kit, 'iron', tex='dark_steel', scale=0.5, tint=(0.34, 0.33, 0.33))
    paint(kit, 'concrete', tex='wet_concrete', scale=0.14, tint=(0.5, 0.49, 0.47), tex2='rust', scale2=0.16, tint2=(0.2, 0.16, 0.14), mask=-0.5)
    paint(kit, 'dark', tint=(0.018, 0.018, 0.02))
    paint(kit, 'pipe', tex='dark_steel', scale=0.5, tint=(0.24, 0.23, 0.23))
    paint(kit, 'chrome', tint=(0.09, 0.09, 0.1))
    paint(kit, 'hazard', tex='dark_steel', scale=0.7, tint=(1.3, 0.9, 0.14), tex2='heavy_rust', scale2=0.5, tint2=(0.3, 0.23, 0.13), mask=-0.2, emit=(0.8, 0.52, 0.05), strength=0.05)
    paint(kit, 'black', tex='dark_steel', scale=0.7, tint=(0.06, 0.06, 0.06))
    paint(kit, 'line', tex='dark_steel', scale=0.6, tint=(0.95, 0.95, 0.95), emit=(0.8, 0.8, 0.78), strength=0.025)
    paint(kit, 'railpaint', tint=(0.3, 0.09, 0.07), emit=(1.0, 0.07, 0.05), strength=0.05)
    return PAINTS


def smears(mat, red=0.5, inner=True):
    """The wet deck's reflections, in the bake's own light: long streaks along the arc, heavy under the kerb's lamp and along the wall. Periodic in 10 degrees, so the seam holds."""
    nt = mat.node_tree
    p = nt.nodes['Principled BSDF']
    tc = nt.nodes.new('ShaderNodeTexCoord')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tc.outputs['Object'], sep.inputs['Vector'])

    def math_node(op, a, b=None):
        n = nt.nodes.new('ShaderNodeMath')
        n.operation = op
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                nt.links.new(v, n.inputs[i])
        return n.outputs[0]

    r = math_node('SQRT', math_node('ADD', math_node('MULTIPLY', sep.outputs['X'], sep.outputs['X']), math_node('MULTIPLY', sep.outputs['Y'], sep.outputs['Y'])))
    a = math_node('MULTIPLY', math_node('ARCTAN2', sep.outputs['Y'], sep.outputs['X']), 36.0)
    co = nt.nodes.new('ShaderNodeCombineXYZ')
    nt.links.new(math_node('MULTIPLY', r, 1.9), co.inputs['X'])
    nt.links.new(math_node('MULTIPLY', math_node('COSINE', a), 0.55), co.inputs['Y'])
    nt.links.new(math_node('MULTIPLY', math_node('SINE', a), 0.55), co.inputs['Z'])
    nz = nt.nodes.new('ShaderNodeTexNoise')
    nz.inputs['Scale'].default_value = 1.0
    nz.inputs['Detail'].default_value = 3.5
    nt.links.new(co.outputs['Vector'], nz.inputs['Vector'])
    streak = nt.nodes.new('ShaderNodeMapRange')
    streak.inputs['From Min'].default_value = 0.56
    streak.inputs['From Max'].default_value = 0.72
    nt.links.new(nz.outputs['Fac'], streak.inputs['Value'])
    # Across the road: near the kerb's lamp, and again along the wall's.
    band = nt.nodes.new('ShaderNodeValToRGB')
    u = nt.nodes.new('ShaderNodeMapRange')
    u.inputs['From Min'].default_value = RI
    u.inputs['From Max'].default_value = RO
    nt.links.new(r, u.inputs['Value'])
    nt.links.new(u.outputs['Result'], band.inputs['Fac'])
    ramp = band.color_ramp
    ramp.elements[0].position = 0.0
    ramp.elements[0].color = (0.25, 0.25, 0.25, 1)
    ramp.elements[1].position = 1.0
    ramp.elements[1].color = (1.0, 1.0, 1.0, 1)
    for pos, v in ((0.2, 1.0), (0.42, 0.26), (0.62, 0.22)):
        e = ramp.elements.new(pos)
        e.color = (v, v, v, 1)
    # Along it: under the lamp, at the piece's middle.
    along = math_node('ADD', 0.45, math_node('MULTIPLY', 0.55, math_node('MULTIPLY', 0.5, math_node('SUBTRACT', 1.0, math_node('COSINE', a)))))
    glow = math_node('MULTIPLY', math_node('MULTIPLY', streak.outputs['Result'], band.outputs['Color']), along)
    p.inputs['Emission Color'].default_value = (1.0, 0.035, 0.022, 1)
    nt.links.new(math_node('MULTIPLY', glow, red), p.inputs['Emission Strength'])


# --- The bake ---------------------------------------------------------------------------------------------------------------------------------------------------------
LAMPS = []


def lamp(loc, colour, power, size=0.25, shadow=True):
    o = bpy.data.objects.new('BakeLamp', bpy.data.lights.new('BakeLamp', 'POINT'))
    bpy.context.scene.collection.objects.link(o)
    o.location = loc
    o.data.color = colour
    o.data.energy = power
    o.data.shadow_soft_size = size
    o.data.use_shadow = shadow
    LAMPS.append(o)
    return o


def clear_lamps():
    for o in LAMPS:
        bpy.data.objects.remove(o)
    LAMPS.clear()


def world(col=(0.02, 0.03, 0.05)):
    w = bpy.data.worlds.new('BakeWorld')
    w.use_nodes = True
    w.node_tree.nodes['Background'].inputs['Color'].default_value = (*col, 1)
    bpy.context.scene.world = w


def _gpu():
    try:
        prefs = bpy.context.preferences.addons['cycles'].preferences
        prefs.compute_device_type = 'METAL'
        prefs.get_devices()
        for d in prefs.devices:
            d.use = True
        bpy.context.scene.cycles.device = 'GPU'
    except Exception as e:  # noqa: BLE001
        print('bake on the CPU:', e)


def smart_uv(objs, margin=0.008):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(50), island_margin=margin, area_weight=0.0, correct_aspect=True, scale_to_bounds=False)
    bpy.ops.object.mode_set(mode='OBJECT')
    for o in objs:
        uv = o.data.uv_layers.active
        uv.name = 'UVMap'


def bake(kit, tex, objs, size=512, exposure=1.0, samples=48, margin=8, after=None):
    """Bakes the diffuse light (and paint's own) on objs into one atlas and returns it as rows x cols x 3, tone-mapped and sRGB, registered as kit texture `tex`."""
    scene = bpy.context.scene
    smart_uv(objs)
    scene.render.engine = 'CYCLES'
    _gpu()
    scene.cycles.samples = samples
    scene.cycles.use_denoising = False
    img = bpy.data.images.new('_bake_' + tex, size, size, float_buffer=True, alpha=False)
    seen = set()
    for o in objs:
        for m in o.data.materials:
            if m.name in seen:
                continue
            seen.add(m.name)
            n = m.node_tree.nodes.new('ShaderNodeTexImage')
            n.image = img
            m.node_tree.nodes.active = n
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    scene.render.bake.margin = margin
    bpy.ops.object.bake(type='COMBINED', pass_filter={'DIRECT', 'INDIRECT', 'DIFFUSE', 'EMIT'}, use_clear=True, margin=margin, target='IMAGE_TEXTURES', save_mode='INTERNAL')
    px = np.array(img.pixels[:], np.float32).reshape(size, size, 4)[::-1, :, :3]   # top down
    if after:
        px = after(px)
    x = 1.0 - np.exp(-np.maximum(px, 0.0) * exposure)
    srgb = np.where(x <= 0.0031308, 12.92 * x, 1.055 * np.power(np.maximum(x, 1e-6), 1 / 2.4) - 0.055)
    srgb = np.clip(srgb, 0, 1)
    kit.register_texture(tex, lambda: srgb, jpeg=True)
    for o in objs:
        for m in o.data.materials:
            for n in list(m.node_tree.nodes):
                if n.type == 'TEX_IMAGE' and n.image == img:
                    m.node_tree.nodes.remove(n)
    bpy.data.images.remove(img)
    return srgb


def final(me, mat):
    """Everything on the mesh to its one lit material."""
    me.materials.clear()
    me.materials.append(mat)
    idx = np.zeros(len(me.polygons), np.int32)
    me.polygons.foreach_set('material_index', idx)
    me.update()


def lit(name, tex, rough=0.55, metal=0.3, strength=1.0):
    """The final material: the atlas as base and as emission."""
    return B.material(name, base=tex, orm=(1.0, rough, metal), emission=tex, strength=strength, vcol=False)


def lite_export(name, animations=False):
    """The phone version: what's tagged lod=1 goes; the same atlas, silhouette and nodes."""
    before = after = 0
    for o in list(bpy.context.scene.objects):
        if o.type != 'MESH':
            continue
        me = o.data
        before += sum(len(p.vertices) - 2 for p in me.polygons)
        bm = bmesh.new()
        bm.from_mesh(me)
        layer = bm.faces.layers.int.get('lod')
        if layer is not None:
            kill = [f for f in bm.faces if f[layer] > 0]
            bmesh.ops.delete(bm, geom=kill, context='FACES')
        bm.to_mesh(me)
        bm.free()
        after += sum(len(p.vertices) - 2 for p in me.polygons)
    path = A.export(name + '.lite', animations=animations)
    print(f'ASSET {name}.lite: {after} tris of {before} ({after / max(before, 1):.0%}), {os.path.getsize(path)} bytes -> {path}')
    return after


def keyed(objs_fn, name, dur, fps=48):
    """One clip, named as the asset: objs_fn(t) -> {object: {'location': ..., 'rotation_euler': ..., 'scale': ...}}, sampled at fps."""
    scene = bpy.context.scene
    scene.render.fps = fps
    frames = round(dur * fps)
    scene.frame_start, scene.frame_end = 0, frames
    action = bpy.data.actions.new(name)
    slots = {}
    for f in range(frames + 1):
        for o, props in objs_fn(f / fps).items():
            if o not in slots:
                ad = o.animation_data_create()
                ad.action = action
                ad.action_slot = action.slots.new('OBJECT', o.name)
                slots[o] = True
            for k, v in props.items():
                setattr(o, k, v)
                o.keyframe_insert(k, frame=f)
    return frames


