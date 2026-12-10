"""Bakes the Armoury's light: builds the whole room, real lamps and all, in Cycles, and bakes every piece's look from the rider's seat into art/boss/tex/armoury_<part>.jpg.

  blender --background --factory-startup --python art/boss/assets/_armoury_bake.py [-- part,part] [-- preview]

The bake's view is the rider's camera, so the wet floor's reflections, the sheen on the shutter, all view-dependent light, are right where the bike halts: that's the shot that matters, and the ride in
along the centreline holds up. Then run each art/boss/assets/armoury_*.py to carry them.
"""
import math
import os
import sys

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import _armoury as R  # noqa: E402
import _common as A  # noqa: E402

SAMPLES = int(os.environ.get('BAKE_SAMPLES', 256))
CORE_TEX = os.path.abspath(os.path.join(HERE, '..', '..', 'core', 'tex'))
RENDERS = os.path.abspath(os.path.join(HERE, '..', '..', 'renders', 'assets'))
_imgs = {}


def img(name):
    if name not in _imgs:
        _imgs[name] = bpy.data.images.load(os.path.join(CORE_TEX, name + '.jpg'))
    return _imgs[name]


class G:
    """A little node graph helper."""

    def __init__(self, name):
        self.m = bpy.data.materials.new(name)
        self.m.use_nodes = True
        self.nt = self.m.node_tree
        self.p = self.nt.nodes['Principled BSDF']
        self.tc = self.nt.nodes.new('ShaderNodeTexCoord')
        self.bake = self.nt.nodes.new('ShaderNodeTexImage')
        self.bake.name = 'BakeTarget'

    def n(self, kind, **ins):
        nd = self.nt.nodes.new(kind)
        for k, v in ins.items():
            setattr(nd, k, v)
        return nd

    def link(self, a, b):
        self.nt.links.new(a, b)

    def math(self, op, a, b=None, clamp=False):
        nd = self.n('ShaderNodeMath', operation=op, use_clamp=clamp)
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                nd.inputs[i].default_value = v
            else:
                self.link(v, nd.inputs[i])
        return nd.outputs[0]

    def noise(self, scale, detail=4.0, rough=0.55, stretch=None):
        v = self.tc.outputs['Object']
        if stretch:
            mp = self.n('ShaderNodeMapping')
            mp.inputs['Scale'].default_value = stretch
            self.link(v, mp.inputs['Vector'])
            v = mp.outputs[0]
        nd = self.n('ShaderNodeTexNoise')
        nd.inputs['Scale'].default_value = scale
        nd.inputs['Detail'].default_value = detail
        nd.inputs['Roughness'].default_value = rough
        self.link(v, nd.inputs['Vector'])
        return nd.outputs[0]

    def ramp(self, f, a, b):
        nd = self.n('ShaderNodeMapRange')
        nd.interpolation_type = 'SMOOTHSTEP'
        nd.inputs['From Min'].default_value = a
        nd.inputs['From Max'].default_value = b
        self.link(f, nd.inputs['Value'])
        return nd.outputs[0]

    def tex(self, name, per_m):
        mp = self.n('ShaderNodeMapping')
        mp.inputs['Scale'].default_value = (per_m, per_m, per_m)
        self.link(self.tc.outputs['Object'], mp.inputs['Vector'])
        it = self.n('ShaderNodeTexImage')
        it.image = img(name)
        it.projection = 'BOX'
        it.projection_blend = 0.3
        self.link(mp.outputs[0], it.inputs['Vector'])
        return it.outputs['Color']

    def mix(self, f, a, b):
        nd = self.n('ShaderNodeMix', data_type='RGBA')
        if isinstance(f, (int, float)):
            nd.inputs['Factor'].default_value = f
        else:
            self.link(f, nd.inputs['Factor'])
        for sock, v in ((nd.inputs['A'], a), (nd.inputs['B'], b)):
            if isinstance(v, (tuple, list)):
                sock.default_value = (*v, 1)
            else:
                self.link(v, sock)
        return nd.outputs['Result']

    def mul(self, a, col):
        nd = self.n('ShaderNodeMix', data_type='RGBA', blend_type='MULTIPLY')
        nd.inputs['Factor'].default_value = 1.0
        self.link(a, nd.inputs['A'])
        if isinstance(col, (tuple, list)):
            nd.inputs['B'].default_value = (*col, 1)
        else:
            self.link(col, nd.inputs['B'])
        return nd.outputs['Result']

    def set_rough(self, f, lo, hi):
        nd = self.n('ShaderNodeMapRange')
        nd.inputs['To Min'].default_value = lo
        nd.inputs['To Max'].default_value = hi
        self.link(f, nd.inputs['Value'])
        self.link(nd.outputs[0], self.p.inputs['Roughness'])

    def stripes(self, period, sign_z=1):
        """0 or 1: bold 45 degree bands in any axis-aligned plane."""
        sp = self.n('ShaderNodeSeparateXYZ')
        self.link(self.tc.outputs['Object'], sp.inputs[0])
        s = self.math('ADD', self.math('ADD', sp.outputs[0], sp.outputs[1]), self.math('MULTIPLY', sp.outputs[2], sign_z))
        return self.math('LESS_THAN', self.math('FRACT', self.math('DIVIDE', s, period)), 0.5)

    def lattice(self, period, width):
        """0 or 1: diamond wire on an axis-aligned plane."""
        sp = self.n('ShaderNodeSeparateXYZ')
        self.link(self.tc.outputs['Object'], sp.inputs[0])
        a = self.math('ADD', sp.outputs[0], sp.outputs[2])
        b = self.math('SUBTRACT', sp.outputs[0], sp.outputs[2])
        wa = self.math('LESS_THAN', self.math('ABSOLUTE', self.math('SUBTRACT', self.math('FRACT', self.math('DIVIDE', a, period)), 0.5)), width)
        wb = self.math('LESS_THAN', self.math('ABSOLUTE', self.math('SUBTRACT', self.math('FRACT', self.math('DIVIDE', b, period)), 0.5)), width)
        return self.math('MAXIMUM', wa, wb)


def solid(name, col, rough, metal, tex=None, per_m=0.3, rough_hi=None, rust=0.0, spec=0.5):
    g = G('Bk' + name)
    c = g.mul(g.tex(tex, per_m), col) if tex else None
    if rust:
        nz = g.noise(0.5, 6.0, 0.6)
        mask = g.math('MULTIPLY', g.ramp(nz, 0.5, 0.68), rust)
        base = c if c is not None else (*col,)
        c = g.mix(mask, base, g.mul(g.tex('heavy_rust', 0.45), (0.5, 0.36, 0.26)))
    if c is not None:
        g.link(c, g.p.inputs['Base Color'])
    else:
        g.p.inputs['Base Color'].default_value = (*col, 1)
    g.p.inputs['Metallic'].default_value = metal
    g.p.inputs['Specular IOR Level'].default_value = spec
    if rough_hi is not None:
        g.set_rough(g.noise(0.7, 5.0, 0.6), rough, rough_hi)
    else:
        g.p.inputs['Roughness'].default_value = rough
    return g


def floor_mat(name='BkFloor'):
    g = G(name)
    sp = g.n('ShaderNodeSeparateXYZ')
    g.link(g.tc.outputs['Object'], sp.inputs[0])
    # Puddles: large patches of still water; damp plate between. Grazing, the damp stretches lamps into the image's long streaks.
    puddle = g.ramp(g.noise(2.2, 7.0, 0.62, stretch=(0.7, 1.0, 1.0)), 0.45, 0.57)
    g.p.inputs['Metallic'].default_value = 0.0
    sp_nd = g.n('ShaderNodeMapRange')
    sp_nd.inputs['To Min'].default_value = 0.3
    sp_nd.inputs['To Max'].default_value = 0.6
    g.link(puddle, sp_nd.inputs['Value'])
    g.link(sp_nd.outputs[0], g.p.inputs['Specular IOR Level'])
    nd = g.n('ShaderNodeMapRange')
    nd.inputs['To Min'].default_value = 0.28
    nd.inputs['To Max'].default_value = 0.07
    g.link(puddle, nd.inputs['Value'])
    g.link(nd.outputs[0], g.p.inputs['Roughness'])
    # Dark, stained plate, seams every 8 m; an oily sheen. (Coat: it boosts what the wet shows at this angle.)
    col = g.mul(g.tex('wet_concrete', 0.22), (0.085, 0.075, 0.065))
    seam = g.math('LESS_THAN', g.math('FRACT', g.math('DIVIDE', sp.outputs[0], 8.0)), 0.012)
    seam2 = g.math('LESS_THAN', g.math('FRACT', g.math('DIVIDE', sp.outputs[1], 8.0)), 0.012)
    col = g.mix(g.math('MAXIMUM', seam, seam2), col, (0.006, 0.006, 0.006))
    if name == 'BkFloor':
        # The threshold's hazard band before the opening: in the room's frame, on the front floor only.
        band = g.math('MULTIPLY', g.math('GREATER_THAN', sp.outputs[0], R.F - 5.3), g.math('LESS_THAN', sp.outputs[0], R.F - 1.7))
        band = g.math('MULTIPLY', band, g.math('LESS_THAN', g.math('ABSOLUTE', sp.outputs[1]), R.OPEN_W / 2))
        st = g.stripes(1.5, 0)
        wear = g.ramp(g.noise(1.5, 4.0, 0.6), 0.36, 0.6)
        hz = g.mix(st, (0.012, 0.012, 0.012), (0.26, 0.17, 0.022))
        col = g.mix(g.math('MULTIPLY', band, g.math('ADD', 0.45, g.math('MULTIPLY', wear, 0.55))), col, hz)
    g.link(col, g.p.inputs['Base Color'])
    # A little wobble: small bumps that break a reflection up, more in the damp.
    bump = g.n('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.06
    bump.inputs['Distance'].default_value = 0.03
    g.link(g.noise(2.4, 3.0, 0.5), bump.inputs['Height'])
    g.link(bump.outputs[0], g.p.inputs['Normal'])
    return g


def materials():
    M = {}
    M['wall'] = solid('Wall', (0.3, 0.28, 0.26), 0.34, 0.6, tex='riveted_steel', per_m=0.2, rough_hi=0.6, rust=0.8)
    M['steel'] = solid('Steel', (0.42, 0.42, 0.42), 0.26, 0.9, tex='dark_steel', per_m=0.35, rough_hi=0.48, rust=0.55)
    M['rackback'] = solid('RackBack', (0.012, 0.012, 0.012), 0.85, 0.0, spec=0.05)  # (Dark: the strips overhead are strong, 0.04 came out pale grey.)
    M['frame'] = solid('Frame', (0.08, 0.08, 0.08), 0.62, 0.35, tex='dark_steel', per_m=0.35)
    M['groove'] = solid('Groove', (0.012, 0.011, 0.01), 0.9, 0.0, spec=0.05)
    M['curtain'] = solid('Curtain', (1.0, 0.9, 0.82), 0.14, 0.3, tex='dark_steel', per_m=0.16, rough_hi=0.42, rust=0.75)
    M['curtain2'] = solid('Curtain2', (0.4, 0.4, 0.42), 0.3, 0.6, tex='dark_steel', per_m=0.2, rough_hi=0.5, rust=0.5)
    M['paint'] = solid('Paint', (0.22, 0.22, 0.2), 0.28, 0.25, tex='paint_grey', per_m=0.25, rough_hi=0.55, rust=0.9)
    M['paint3'] = solid('Paint3', (0.09, 0.085, 0.08), 0.32, 0.4, tex='paint_grey', per_m=0.25, rough_hi=0.6, rust=0.9)
    M['paint2'] = solid('Paint2', (0.14, 0.13, 0.12), 0.28, 0.25, tex='paint_grey', per_m=0.25, rough_hi=0.55, rust=0.9)
    M['cable'] = solid('Cable', (0.015, 0.015, 0.015), 0.4, 0.1)
    M['helmet'] = solid('Helmet', (0.1, 0.1, 0.105), 0.2, 0.6, rough_hi=0.32)
    M['visor'] = solid('Visor', (0.1, 0.012, 0.01), 0.1, 0.2)
    M['visor'].p.inputs['Emission Color'].default_value = (1.0, 0.03, 0.02, 1)
    M['visor'].p.inputs['Emission Strength'].default_value = 0.05
    M['vest'] = solid('Vest', (0.05, 0.045, 0.036), 0.55, 0.0, rough_hi=0.75, rust=0.15)
    M['vest2'] = solid('Vest2', (0.022, 0.02, 0.016), 0.5, 0.0, rough_hi=0.7)
    M['wood'] = solid('Wood', (0.06, 0.027, 0.011), 0.34, 0.0)
    M['gun'] = solid('Gun', (0.022, 0.022, 0.022), 0.5, 0.3)
    M['crate'] = solid('Crate', (0.18, 0.2, 0.16), 0.34, 0.45, tex='paint_grey', per_m=0.3, rough_hi=0.6, rust=0.35)
    M['cyl'] = solid('Cyl', (0.11, 0.1, 0.085), 0.45, 0.7, rust=0.45)
    M['cyl2'] = solid('Cyl2', (0.15, 0.03, 0.02), 0.45, 0.4, rust=0.3)
    M['pale'] = solid('Pale', (0.5, 0.48, 0.42), 0.8, 0.0)
    # Hazard: bold yellow and black, worn back to rust.
    for key, per, k in (('hazard', 1.55, 1.0), ('hazard2', 1.05, 1.0), ('hazard3', 1.55, 0.4)):
        g = G('Bk' + key)
        st = g.stripes(per)
        wear = g.ramp(g.noise(0.9, 6.0, 0.62), 0.32, 0.56)
        paint = g.mix(st, (0.012, 0.012, 0.012), (0.56 * k, 0.37 * k, 0.04 * k))
        g.link(g.mix(wear, g.mul(g.tex('heavy_rust', 0.4), (0.3, 0.22, 0.16)), paint), g.p.inputs['Base Color'])
        g.p.inputs['Metallic'].default_value = 0.05
        g.set_rough(g.noise(0.9, 5.0, 0.6), 0.25, 0.6)
        M[key] = g
    # Chain link, two weights: on the cages it's lit, in the far racks heavy so it doesn't alias away.
    for key, per, wd in (('mesh', 0.62, 0.05), ('mesh2', 1.0, 0.06)):
        g = G('Bk' + key)
        w = g.lattice(per, wd)
        g.link(g.mix(w, (0.008, 0.008, 0.008), (0.38, 0.36, 0.34)), g.p.inputs['Base Color'])
        g.p.inputs['Metallic'].default_value = 0.8
        g.p.inputs['Roughness'].default_value = 0.42
        M[key] = g
    M['floor'] = floor_mat()
    # The lamps. Their emission's what the strip's and alarm's shared materials show.
    for key, col, st_ in (('redbake', (1.0, 0.018, 0.014), 7.0), ('strip', (0.72, 0.84, 1.0), 7.0), ('red', (1.0, 0.018, 0.014), 8.0), ('redhot', (1.0, 0.055, 0.047), 5.0)):
        g = G('Bk' + key)
        g.p.inputs['Base Color'].default_value = (*col, 1)
        g.p.inputs['Emission Color'].default_value = (*col, 1)
        g.p.inputs['Emission Strength'].default_value = st_
        M[key] = g
    return M


def lamp(name, loc, col, energy, radius=0.3, kind='POINT', size=None, rot=None):
    d = bpy.data.lights.new(name, kind)
    d.color = col
    d.energy = energy
    if kind == 'POINT':
        d.shadow_soft_size = radius
    if kind == 'AREA':
        d.shape = 'RECTANGLE'
        d.size, d.size_y = size
    o = bpy.data.objects.new(name, d)
    bpy.context.scene.collection.objects.link(o)
    o.location = loc
    if rot:
        o.rotation_euler = rot
    return o


LAMP_RED = float(os.environ.get('LAMP_RED', 5200.0))
LAMP_FILL = float(os.environ.get('LAMP_FILL', 1.0))


def lamps():
    # The two beacons, what lights the room: hard, saturated, at the ends of the shutter wall.
    for i, b in enumerate(R.BEACONS):
        p = (b[0] - 0.3, b[1], b[2] + 0.5 * R.BEACON_SCALE * 0.55)
        lamp(f'Beacon{i}', p, (1.0, 0.03, 0.022), LAMP_RED, radius=0.6).visible_glossy = False
    # Red slits spill less.
    lamp('SlitL', (26.0, R.WI - 1.0, 7.5), (1.0, 0.03, 0.02), 500.0, radius=0.5)
    lamp('SlitR', (26.0, -R.WI + 1.0, 9.1), (1.0, 0.03, 0.02), 500.0, radius=0.5)
    for y in (10.15, -10.15):
        lamp(f'Edge{y}', (R.F - 1.6, y * 0.93, R.OPEN_H / 2), (1.0, 0.03, 0.02), 110.0, radius=0.3).visible_glossy = False
    # A cold strip over the bay and a dim warm-white fill: what makes the hazard paint and the white wet sheen (the image's not only red).
    lamp('Sheen', (20.0, 0.0, R.HF - 1.7), (0.78, 0.86, 1.0), 1500.0 * LAMP_FILL, kind='AREA', size=(1.0, 9.6), rot=(0, 0, 0)).visible_glossy = False
    for nm, y, e in (('FillL', 7.0, 120.0), ('FillR', -7.0, 60.0)):
        lamp(nm, (20.0, y, 7.0), (1.0, 0.86, 0.68), e * LAMP_FILL, radius=1.5).visible_glossy = False
    # The back room's strips, a real lamp on each.
    for x, y, ln in ((7.0, 6.5, 5.0), (7.0, -6.5, 5.0), (13.0, 7.5, 4.0), (13.0, -2.6, 5.0), (19.0, 0.4, 5.0), (31.0, -1.0, 4.5)):
        lamp(f'Strip{x}{y}', (R.F + x, y, R.HB - 0.95), (0.78, 0.88, 1.0), 1700.0, kind='AREA', size=(0.6, ln)).visible_glossy = False
    # What gets under the lintel, so the back room's light doesn't stop dead on a line across the floor.
    lamp('Spill', (R.F + 2.0, 0.0, R.OPEN_H - 0.8), (0.78, 0.88, 1.0), 240.0, radius=1.0).visible_glossy = False
    lamp('FarRed', (R.F + R.BK - 3.2, 3.4, 7.0), (1.0, 0.03, 0.02), 220.0, radius=0.25)


def build_room(mats):
    def kind(me, slots, part):
        for s in slots:
            me.materials.append(mats[s].m)
    objs = {}
    for name, places in R.PLACE.items():
        for k, (loc, sy) in enumerate(places):
            for p in R.PIECES[name]['build']():
                o = R.build_part(name, p, kind, loc=loc, scale_y=sy)
                # One bake per texture: a second placement's only context.
                if k == 0:
                    objs[p['tex']] = (o, p['size'])
    # The core's beacons, for what shows in the wet.
    bpy.ops.import_scene.gltf(filepath=os.path.join(A.OUT, 'light_beacon_red.glb'))
    bo = [o for o in bpy.context.selected_objects if o.type == 'MESH']
    for i, b in enumerate(R.BEACONS):
        for o in bo:
            c = o.copy()
            bpy.context.scene.collection.objects.link(c)
            c.location = b
            c.rotation_euler = (0, 0, 0)
            c.scale = (R.BEACON_SCALE,) * 3
    for o in bo:
        bpy.data.objects.remove(o)
    return objs


def camera():
    cam = bpy.data.objects.new('Seat', bpy.data.cameras.new('Seat'))
    bpy.context.scene.collection.objects.link(cam)
    e = Vector(R.EYE)
    d = Vector((math.cos(math.radians(R.PITCH)), 0, math.sin(math.radians(R.PITCH))))
    cam.location = e
    cam.rotation_mode = 'QUATERNION'
    cam.rotation_quaternion = d.to_track_quat('-Z', 'Y')
    cam.data.sensor_fit = 'VERTICAL'
    cam.data.angle_y = math.radians(R.FOV)
    cam.data.clip_start = 0.05
    bpy.context.scene.camera = cam
    return cam


def setup():
    A.begin()
    R._kit_ref[0] = A._kit
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    prefs = bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type = 'METAL'
    prefs.get_devices()
    for d in prefs.devices:
        d.use = True
    scene.cycles.device = 'GPU'
    scene.cycles.samples = SAMPLES
    scene.cycles.use_denoising = False
    scene.cycles.max_bounces = 5
    scene.cycles.glossy_bounces = 3
    scene.cycles.diffuse_bounces = 3
    scene.cycles.sample_clamp_indirect = 8.0
    scene.view_settings.view_transform = 'Standard'
    scene.view_settings.look = 'None'
    w = bpy.data.worlds.new('Amb')
    w.use_nodes = True
    w.node_tree.nodes['Background'].inputs['Color'].default_value = (0.01, 0.012, 0.016, 1)
    scene.world = w
    mats = materials()
    objs = build_room(mats)
    lamps()
    camera()
    return mats, objs


def bake_one(tex, o, size, mats):
    im = bpy.data.images.new(tex, size, size, alpha=False, float_buffer=False)
    for g in mats.values():
        g.bake.image = im
        g.nt.nodes.active = g.bake
    bpy.ops.object.select_all(action='DESELECT')
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    bpy.context.scene.render.bake.view_from = 'ACTIVE_CAMERA'
    bpy.ops.object.bake(type='COMBINED', pass_filter={'EMIT', 'DIRECT', 'INDIRECT', 'COLOR', 'DIFFUSE', 'GLOSSY', 'TRANSMISSION'}, margin=8, use_clear=True,
                        target='IMAGE_TEXTURES')
    im.file_format = 'JPEG'
    im.filepath_raw = os.path.join(R.BM.BOSS_TEX, tex + '.jpg')
    os.makedirs(R.BM.BOSS_TEX, exist_ok=True)
    bpy.context.scene.render.image_settings.quality = 90
    im.save()
    print('BAKED', tex, size, '->', im.filepath_raw)


def preview(path, res=(1280, 720), samples=96):
    scene = bpy.context.scene
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.render.resolution_x, scene.render.resolution_y = res
    scene.render.image_settings.file_format = 'PNG'
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)


def main():
    args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    only = args[0].split(',') if args and args[0] not in ('preview', 'all') else None
    mats, objs = setup()
    if 'preview' in args:
        os.makedirs(RENDERS, exist_ok=True)
        preview(os.path.join(RENDERS, 'armoury_cycles_preview.png'))
        return
    for tex, (o, size) in objs.items():
        if only and tex not in only:
            continue
        bake_one(tex, o, size, mats)


main()
