"""The bakes' recipe (art/boss/ASSETS.md): one asset's tiled surfaces, painted light, AO, curvature wear and wet roughness flattened by Cycles into one set of maps on its own UVs, and one material. Worth it on
heroes seen close; the tiling sets alone are enough for anything repeated at a distance. Light baked across several pieces at once is another job: see _altar_bake.py, _armoury_bake.py.

    import _bossbake
    ... build the mesh, slots from _bossmats, kit.box_uvs, kit.bake_light ...
    o = A.obj(me)
    _bossbake.bake(o, 'weapon_thing', size=1024)   # before A.finish
    A.finish(kit, 'weapon_thing', budget=...)

Writes art/boss/tex/bake/<name>.jpg, _n.jpg, _orm.jpg (512 for anything repeated, 1024 for heroes, as the contract says). Slots that glow (no vertex colours, as _bossmats.glow) stay as they are; `keep` names any others,
but a kept slot with a texture won't survive, since the tile UVs go: give those their own mesh. Afterwards the mesh has one UV set and no vertex colours, so it isn't lit twice in three.
"""
import math
import os
import sys

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _bossmats as B  # noqa: E402

OUT = os.path.join(B.BOSS_TEX, 'bake')


def _target(name, size):
    img = bpy.data.images.new(f'_bake_{name}', size, size, float_buffer=True)
    img.colorspace_settings.name = 'Non-Color'
    return img


def _pixels(img):
    size = img.size[0]
    a = np.zeros(size * size * 4, np.float32)
    img.pixels.foreach_get(a)
    return a.reshape(size, size, 4)[..., :3]


def _save(name, rgb, srgb=False):
    size = rgb.shape[0]
    img = bpy.data.images.new(f'_save_{name}', size, size)
    px = np.ones((size, size, 4), np.float32)
    px[..., :3] = np.clip(rgb, 0, 1) ** (1 / 2.2 if srgb else 1)
    img.pixels.foreach_set(px.ravel())
    os.makedirs(OUT, exist_ok=True)
    img.filepath_raw = os.path.join(OUT, name + '.jpg')
    img.file_format = 'JPEG'
    img.save()
    bpy.data.images.remove(img)


def _smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def bake(o, name, size=512, samples=16, wear=0.5, wet=0.35, keep=(), ao_dist=1.5):
    """wear: how far edges brighten and go rough (0 to 1). wet: how much roughness falls on upward faces out in the open (0 to 1). ao_dist: metres, about a tenth of the piece."""
    me = o.data
    scene = bpy.context.scene
    engine = scene.render.engine
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = samples
    scene.cycles.use_denoising = False
    if scene.world is None:
        scene.world = bpy.data.worlds.new('Bake')
    scene.world.light_settings.distance = ao_dist
    for other in bpy.context.selected_objects:
        other.select_set(False)
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    # Its own island layout, beside the tile UVs the materials still read.
    uv = me.uv_layers.new(name='UVBake')
    me.uv_layers.active = uv
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.012)
    bpy.ops.object.mode_set(mode='OBJECT')

    mats = [m for m in me.materials if m]
    def glows(m):
        return m.name in keep or not any(n.type == 'VERTEX_COLOR' for n in m.node_tree.nodes)

    def run(kind, img, **kw):
        for m in mats:
            nodes = m.node_tree.nodes
            n = nodes.get('_bake') or nodes.new('ShaderNodeTexImage')
            n.name = '_bake'
            n.image = img
            nodes.active = n
        bpy.ops.object.bake(type=kind, margin=8, uv_layer='UVBake', **kw)

    col = _target('col', size)
    run('DIFFUSE', col, pass_filter={'COLOR'})
    rough = _target('rough', size)
    run('ROUGHNESS', rough)
    nor = _target('nor', size)
    run('NORMAL', nor, normal_space='TANGENT')
    ao = _target('ao', size)
    run('AO', ao)

    # Curvature, facing up and metal, by a temporary emission shader per material: R edge, G up, B metal.
    restore = []
    for m in mats:
        nt = m.node_tree
        p = nt.nodes['Principled BSDF']
        out = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL')
        geo = nt.nodes.new('ShaderNodeNewGeometry')
        bev = nt.nodes.new('ShaderNodeBevel')
        bev.samples = 8
        bev.inputs['Radius'].default_value = ao_dist * 0.03
        dot = nt.nodes.new('ShaderNodeVectorMath')
        dot.operation = 'DOT_PRODUCT'
        nt.links.new(bev.outputs[0], dot.inputs[0])
        nt.links.new(geo.outputs['True Normal'], dot.inputs[1])
        up = nt.nodes.new('ShaderNodeSeparateXYZ')
        nt.links.new(geo.outputs['True Normal'], up.inputs[0])
        com = nt.nodes.new('ShaderNodeCombineColor')
        nt.links.new(dot.outputs['Value'], com.inputs[0])
        nt.links.new(up.outputs['Z'], com.inputs[1])
        mi = p.inputs['Metallic']
        if mi.is_linked:
            nt.links.new(mi.links[0].from_socket, com.inputs[2])
        else:
            com.inputs[2].default_value = mi.default_value
        em = nt.nodes.new('ShaderNodeEmission')
        nt.links.new(com.outputs[0], em.inputs['Color'])
        nt.links.new(em.outputs[0], out.inputs['Surface'])
        restore.append((nt, p, out, (geo, bev, dot, up, com, em)))
    extra = _target('extra', size)
    run('EMIT', extra)
    for nt, p, out, temp in restore:
        nt.links.new(p.outputs[0], out.inputs['Surface'])
        for n in temp:
            nt.nodes.remove(n)
    for m in mats:
        m.node_tree.nodes.remove(m.node_tree.nodes['_bake'])

    # Compose.
    c, r, n, a, e = (_pixels(i) for i in (col, rough, nor, ao, extra))
    a = a[..., 0]
    edge = _smooth(0.015, 0.18, 1 - e[..., 0])
    up = np.clip(e[..., 1], 0, 1) * a
    base = c * (0.45 + 0.55 * a)[..., None] * (1 + 1.3 * wear * edge)[..., None]
    rg = np.clip(r[..., 0] * (1 - wet * up) + 0.18 * wear * edge, 0.05, 1)
    _save(name, base, srgb=True)
    _save(name + '_n', n)
    _save(name + '_orm', np.stack((1 - (1 - a) * 0.5, rg, e[..., 2]), -1))
    for i in (col, rough, nor, ao, extra):
        bpy.data.images.remove(i)

    # One material, and one UV set.
    tag = ''.join(w.capitalize() for w in name.split('_'))
    baked = B.material(f'{B.PREFIX}{tag}Baked', base=f'bake/{name}', normal=f'bake/{name}_n', orm=f'bake/{name}_orm', vcol=False)
    idx = [i for i, m in enumerate(me.materials) if m and not glows(m)]
    if idx:
        me.materials.append(baked)
        new = len(me.materials) - 1
        flat = set(idx)
        for poly in me.polygons:
            if poly.material_index in flat:
                poly.material_index = new
        for i in reversed(idx):
            me.materials.pop(index=i)
    if 'UVMap' in me.uv_layers:
        me.uv_layers.remove(me.uv_layers['UVMap'])
    me.uv_layers['UVBake'].name = 'UVMap'
    if 'AO' in me.color_attributes:
        me.color_attributes.remove(me.color_attributes['AO'])
    scene.render.engine = engine
    return baked
