"""The Ring road group, placed as the layout places it, from the rider's seat: art/renders/assets/ring_road-<shot>-raw.png and -fog.png, for _ring_post.py. Not an asset: this checks the joins and the read.
Run: blender --background --factory-startup --python art/boss/assets/_ring_check.py -- [shot ...]
Uses the builders directly, so it shows what the scripts export. Placing rule as art/boss/blockout.py's place_ring()."""
import json
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import _ringroad as RR  # noqa: E402

A, R = RR.A, RR.R
DEG = math.pi / 180
RAW = os.path.join(A.STILLS, 'ring_road_raw')


def lane(arc, deg):
    return R.ARCS[arc].r * deg * DEG


# eye: on an arc at s; look: degrees off its heading (+ left, into the ring).
SHOTS = {
    'L3in_bend': dict(arc='L3.in', s=lane('L3.in', 66), look=42, fov=90, pitch=3, ref='concept-boss-ride', title='L3 inner, looking 42 into the bend, fov 90'),
    'L2_ahead': dict(arc='L2.in', s=lane('L2.in', 70), look=8, fov=82, pitch=5, ref='concept-boss-reliquary-ride', title='L2 inner lane ahead: barrier left, lane, the free lane'),
    'L2out_barrier': dict(arc='L2.out', s=lane('L2.out', 70), look=-10, fov=82, pitch=5, ref='concept-boss-reliquary-ride', title='L2 outer lane: the barrier close on the right'),
    'L1out_riser': dict(arc='L1.out', s=lane('L1.out', 170), look=-28, fov=82, pitch=-2, ref='concept-boss-arena', title='L1 outer, looking across the slot at the server wall'),
    'L2_split': dict(arc='L2.out', s=lane('L2.out', 145 - 23) - 44, look=-6, fov=86, pitch=5, title='a split on L2 outer: up23 peels off right'),
    'ramp_on': dict(arc='ramp.1.up23', s=72, look=8, fov=86, pitch=3, title='on a ramp: L2 to L3, in the slot'),
    'ramp_top': dict(arc='ramp.3.down21', s=8, look=0, fov=86, pitch=6, title='top of down21: the plate starts on L2 inner'),
    'over': dict(eye=(0, -226, 92), at=(0, 0, 18), fov=84, ref='concept-boss-arena', title='over the whole, from L3 (a free camera)'),
    'under': dict(eye=(170 * math.cos(-40 * DEG), 170 * math.sin(-40 * DEG), -28), at=(178 * math.cos(-5 * DEG), 178 * math.sin(-5 * DEG), 26), fov=80, ref='concept-boss-spider', title='from the pit floor: piers, outriggers'),
    'top_seam': dict(eye=(178, -34, 42), at=(178, 22, 30), fov=62, title='a run of L2 pieces from above: are the seams there?'),
    'side_seam': dict(eye=(191.5, -44, 33), at=(189.5, 12, 30.3), fov=48, title='along L2 outer barrier from the slot: four seams in frame'),
    'ramp_mouth': dict(arc='L2.out', s=lane('L2.out', 145 - 23) - 8, look=-30, fov=82, pitch=8, title='the mouth of up23: the barrier stops, the kerb takes over'),
    'plan': dict(eye=(0, 0, 330), at=(0, 0, 0), fov=70, up=(0, 1, 0), title='from above'),
}


def ramp_crossings(lv, r_edge):
    z = R.LEVELS[lv]['z']
    out = set()
    for a in R.ARCS.values():
        if a.kind != 'ramp':
            continue
        s = a.sam
        for r, th, zz in zip(s['r'], s['th'], s['z']):
            if abs(zz - z) < 3.0 and abs(r - r_edge) < 6.6:
                out.add(int((th % (2 * math.pi)) / (3.75 * DEG)))
    return out


def main():
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    only = argv or list(SHOTS)
    kit = A.begin()
    scene = bpy.context.scene
    me = {}
    for name in RR.ALL:
        before = set(bpy.data.objects)
        RR.make(kit, name)
        new = [o for o in bpy.data.objects if o not in before]
        me[name] = new[0].data
        bpy.data.objects.remove(new[0])

    def put(name, loc, yaw_):
        o = bpy.data.objects.new(name + '.i', me[name])
        scene.collection.objects.link(o)
        o.location = loc
        o.rotation_euler = (0, 0, yaw_)
        return o

    for lv, d in R.LEVELS.items():
        z = d['z']
        for i in range(R.DECK_SEGS):
            put(f'ring_deck_L{lv}', (0, 0, z), i * 7.5 * DEG)
        for side, sg in (('in', -1), ('out', 1)):
            r = d['R'] + sg * (R.ROAD_W + 0.3)
            skip = ramp_crossings(lv, r)
            if lv == 1 and side == 'in':
                for deg in (0, 90, 180, 270):
                    k = int(deg / 3.75)
                    skip |= {(k - 1) % 96, k % 96}
            for i in range(96):
                if i not in skip and (lv != 3 or side != 'out' or not (i * 3.75 > 250 and i * 3.75 < 270)):
                    put(f'ring_barrier_L{lv}_{side}', (0, 0, z), i * 3.75 * DEG)
        for k in range(24):
            for off in (-8.0, 8.0):
                a = (k + 0.5 * (off > 0)) * 15 * DEG
                put(f'ring_pier_L{lv}', ((d['R'] + off) * math.cos(a), (d['R'] + off) * math.sin(a), R.FLOOR_Z), a)
    for lv in R.RISER:
        for i in range(R.DECK_SEGS):
            put(f'riser_bay_L{lv}{lv + 1}', (0, 0, R.LEVELS[lv]['z']), i * 7.5 * DEG)
    for i in range(R.DECK_SEGS):
        put('ring_outrigger_L2', (0, 0, R.LEVELS[2]['z']), i * 7.5 * DEG)
        put('pit_rim', (0, 0, 0), i * 7.5 * DEG)
    for kind in R._KINDS:
        for deg, typ in R.PLACES:
            if kind in R._AT_PLACE[typ]:
                put(f'ramp_{kind}', (0, 0, 0), (deg - R.RAMP_ARC / 2) * DEG)
    # Stand-ins for what's not this group's, for scale and fog only: the floor, the wall over L3.
    bm = RR.bmesh.new()
    kit.lathe(bm, [(0.1, R.FLOOR_Z), (R.WALL_R + 2, R.FLOOR_Z)], seg=96)
    kit.lathe(bm, [(R.WALL_R, R.FLOOR_Z), (R.WALL_R, 60.0)], seg=96, cap_bottom=False, cap_top=False)
    kit.lathe(bm, [(R.WALL_R, 60.0), (R.WALL_R, R.SPRING_Z), (R.OCULUS_R + 60, R.DOME_Z - 4), (R.OCULUS_R, R.DOME_Z)], seg=96, cap_bottom=False, cap_top=False)
    stand = kit.mesh_from('Stand', bm, [kit.material('City5StandIn', (0.012, 0.018, 0.032), 0.8, vcol=False)], recalc=False)
    o = bpy.data.objects.new('Stand', stand)
    scene.collection.objects.link(o)

    # What's landed of the other groups, for what the road reflects and how it sits. Context only.
    def context(name, loc, yaws):
        path = os.path.join(A.OUT, name + '.glb')
        if not os.path.exists(path):
            return
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=path)
        new = [o for o in bpy.data.objects if o not in before and o.type == 'MESH']
        for o in new:
            for i, y in enumerate(yaws):
                c = o if i == 0 else bpy.data.objects.new(o.name + f'.{i}', o.data)
                if i:
                    scene.collection.objects.link(c)
                c.parent = None
                c.location = loc
                c.rotation_mode = 'XYZ'
                c.rotation_euler = (0, 0, y)
    for n_ in ('altar_base', 'altar_body', 'altar_helix', 'altar_spire'):
        context(n_, (0, 0, 0), [0.0])
    context('gantry_wide', (0, 0, 0), [k * 90 * DEG for k in range(4)])
    context('gantry_thin', (0, 0, 0), [(45 + k * 90) * DEG for k in range(4)])
    context('pit_floor', (0, 0, R.FLOOR_Z), [0.0])
    context('dome_rib', (0, 0, 0), [k * 15 * DEG for k in range(24)])
    context('dome_web_15', (0, 0, 0), [k * 15 * DEG for k in range(24)])

    scene.render.engine = 'BLENDER_EEVEE'
    scene.eevee.taa_render_samples = 24
    scene.eevee.use_raytracing = True   # the road's mirror, near enough
    scene.render.resolution_x, scene.render.resolution_y = 1280, 720
    scene.view_settings.look = 'None'
    w = bpy.data.worlds.new('Ambient')
    w.use_nodes = True
    w.node_tree.nodes['Background'].inputs['Color'].default_value = (*RR.AMB, 1)
    scene.world = w
    cam = bpy.data.objects.new('Cam', bpy.data.cameras.new('Cam'))
    scene.collection.objects.link(cam)
    cam.data.clip_start = 0.1
    cam.data.clip_end = 2000
    cam.data.sensor_fit = 'VERTICAL'
    scene.camera = cam
    # The fog: as art/boss/blockout.py's pass.
    fm = bpy.data.materials.new('FogPass')
    fm.use_nodes = True
    nt = fm.node_tree
    nt.nodes.clear()
    cd, mr, em, ou = nt.nodes.new('ShaderNodeCameraData'), nt.nodes.new('ShaderNodeMapRange'), nt.nodes.new('ShaderNodeEmission'), nt.nodes.new('ShaderNodeOutputMaterial')
    mr.clamp = True
    nt.links.new(cd.outputs['View Distance'], mr.inputs['Value'])
    nt.links.new(mr.outputs['Result'], em.inputs['Color'])
    nt.links.new(em.outputs['Emission'], ou.inputs['Surface'])
    mr.inputs['From Min'].default_value = 60
    mr.inputs['From Max'].default_value = 700
    os.makedirs(RAW, exist_ok=True)
    vl = bpy.context.view_layer
    meta = {}
    for name in only:
        sp = SHOTS[name]
        if 'arc' in sp:
            x, y, z, h, rl, sl = R.arc_at(sp['arc'], sp['s'])
            f = Vector((math.cos(h) * math.cos(sl), math.sin(h) * math.cos(sl), math.sin(sl)))
            up0 = Vector((0, 0, 1))
            side = up0.cross(f).normalized()   # left
            up = f.cross(side).normalized()
            eye = Vector((x, y, z)) + up * 1.45 - f * 0.4
            la, p = sp['look'] * DEG, sp['pitch'] * DEG
            hv = f * math.cos(la) + side * math.sin(la)
            d = hv * math.cos(p) - up * math.sin(p)
            u = up
        else:
            eye = Vector(sp['eye'])
            d = (Vector(sp['at']) - eye).normalized()
            u = Vector(sp.get('up', (0, 0, 1)))
        zc = -d
        xc = u.cross(zc).normalized()
        yc = zc.cross(xc)
        cm = Matrix((xc, yc, zc)).transposed().to_4x4()
        cm.translation = eye
        cam.matrix_world = cm
        cam.data.angle_y = sp['fov'] * DEG
        vl.update()
        scene.view_settings.view_transform = 'Standard'
        vl.material_override = None
        scene.render.filepath = os.path.join(RAW, f'{name}.png')
        bpy.ops.render.render(write_still=True)
        scene.view_settings.view_transform = 'Raw'
        vl.material_override = fm
        scene.render.filepath = os.path.join(RAW, f'{name}-fog.png')
        bpy.ops.render.render(write_still=True)
        vl.material_override = None
        meta[name] = {'title': sp['title'], 'ref': sp.get('ref')}
        print('STILL', name)
    path = os.path.join(RAW, 'titles.json')
    old = json.load(open(path)) if os.path.exists(path) else {}
    old.update(meta)
    json.dump(old, open(path, 'w'))


main()
