"""The boss's shared materials, by name: one material however many assets use it, so a landing asset can't drift from the rest.
Owned by the surfaces group (art/boss/ASSETS.md). Everyone else calls it, and may add lines to mats() below. Names don't change.

    import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import _bossmats as B           # (also puts art/core and art/core/assets on the path, for _common)
    import _common as A
    kit = A.begin()
    m = B.mats(kit)                 # call after A.begin()
    me = kit.mesh_from('gantry_wide', bm, [m['wet_plate'], m['cast_iron'], m['hazard_worn'], m['strip_cold']])
    kit.box_uvs(me, B.UV_PER_M)     # all tiling sets here are 4 m to an image: 0.25 UV per metre
    kit.bake_light(me, [...], ambient=(...))   # solid materials multiply by the AO vertex colours, as the kit's do

Your own material, on a Principled node, which glTF exports as is and three reads without site code:

    B.material('City5BossThing', base=(0.2, 0.2, 0.2), normal=None, orm=(1, 0.5, 0.2), emission=None)

    base      (r, g, b), or a texture's name. A name resolves art/boss/tex/<name>.jpg, then art/core/tex/<name>.jpg, then kit's generated.
    normal    a texture's name (art/boss/tex/<name>.jpg, OpenGL, green up), or None.
    orm       a texture's name (R occlusion, G roughness, B metal: glTF's own packing), or numbers (occlusion, roughness, metal).
    emission  (r, g, b) with strength=, or a texture's name, or None.
    vcol      True multiplies base by the 'AO' vertex colours (kit.bake_light); False for glow.
    Same name twice returns the same material, in the same scene.

Name endings: the site lets `Led`, `Red`, `Panel`, `Screen`, `Code` past white, and treats names with `Wet`, `Floor` or `Asphalt` as floors that
take their shine from the road's mirror. Used here only where that's what's wanted.

Flattening an asset's surfaces, AO, wear and wet into its own maps: _bossbake.py.

Each surface looks for its own art/boss/tex/<name>.jpg, _n.jpg and _orm.jpg first and otherwise falls back to the core texture beside it,
so nothing here moves when the sets land. An asset that's already been exported has to be exported again to carry the new textures.
"""
import os
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
BOSS_TEX = os.path.abspath(os.path.join(HERE, '..', 'tex'))
_core = os.path.abspath(os.path.join(HERE, '..', '..', 'core'))
for _p in (os.path.join(_core, 'assets'), _core):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import kit as _kit  # noqa: E402

PREFIX = 'City5Boss'
UV_PER_M = 0.25  # The tiling sets are 4 m to an image.


def _image(tex, data=False):
    """A texture by name, once per scene: art/boss/tex first, then the core's (or the kit's generated)."""
    path = os.path.join(BOSS_TEX, tex + '.jpg')
    if not os.path.exists(path):
        return _kit.TEX(tex)
    name = f'{PREFIX}Tex_{tex}'
    img = bpy.data.images.get(name)
    if img is None:
        img = bpy.data.images.load(path)
        img.name = name
        img.pack()
    if data:
        img.colorspace_settings.name = 'Non-Color'
    return img


def has(tex):
    return os.path.exists(os.path.join(BOSS_TEX, tex + '.jpg'))


def _occlusion_socket(nt):
    """glTF's occlusion goes in by a node group of this exact name: Blender's exporter looks for it. No effect on Cycles or Eevee."""
    g = bpy.data.node_groups.get('glTF Material Output')
    if g is None:
        g = bpy.data.node_groups.new('glTF Material Output', 'ShaderNodeTree')
        g.interface.new_socket('Occlusion', in_out='INPUT', socket_type='NodeSocketFloat')
    n = nt.nodes.new('ShaderNodeGroup')
    n.node_tree = g
    return n.inputs['Occlusion']


def material(name, base=(0.5, 0.5, 0.5), normal=None, orm=None, emission=None, strength=1.0, vcol=True, normal_strength=1.0, alpha=1.0, alpha_tex=False, spec=0.5, uv='UVMap'):
    if not name.startswith(PREFIX):
        name = PREFIX + name
    old = bpy.data.materials.get(name)
    if old is not None:
        return old
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes['Principled BSDF']
    if 'Specular IOR Level' in p.inputs:
        p.inputs['Specular IOR Level'].default_value = spec
    uvn = nt.nodes.new('ShaderNodeUVMap')
    uvn.uv_map = uv

    def tex_node(tex, data=False):
        it = nt.nodes.new('ShaderNodeTexImage')
        it.image = _image(tex, data)
        nt.links.new(uvn.outputs['UV'], it.inputs['Vector'])
        return it

    # Base, in the same wiring as kit.material: image times the AO vertex colours.
    col = None
    if isinstance(base, str):
        it = tex_node(base)
        col = it.outputs['Color']
        if alpha_tex:
            nt.links.new(it.outputs['Alpha'], p.inputs['Alpha'])
    else:
        p.inputs['Base Color'].default_value = (*base, 1)
    if vcol:
        ca = nt.nodes.new('ShaderNodeVertexColor')
        ca.layer_name = 'AO'
        mix = nt.nodes.new('ShaderNodeMix')
        mix.data_type = 'RGBA'
        mix.blend_type = 'MULTIPLY'
        mix.inputs['Factor'].default_value = 1.0
        if col is not None:
            nt.links.new(col, mix.inputs['A'])
        else:
            mix.inputs['A'].default_value = (*base, 1)
        nt.links.new(ca.outputs['Color'], mix.inputs['B'])
        nt.links.new(mix.outputs['Result'], p.inputs['Base Color'])
    elif col is not None:
        nt.links.new(col, p.inputs['Base Color'])

    # Normal: OpenGL convention, as glTF wants.
    if normal:
        nm = nt.nodes.new('ShaderNodeNormalMap')
        nm.uv_map = uv
        nm.inputs['Strength'].default_value = normal_strength
        nt.links.new(tex_node(normal, data=True).outputs['Color'], nm.inputs['Color'])
        nt.links.new(nm.outputs['Normal'], p.inputs['Normal'])

    # Occlusion, roughness, metal.
    if isinstance(orm, str):
        sep = nt.nodes.new('ShaderNodeSeparateColor')
        nt.links.new(tex_node(orm, data=True).outputs['Color'], sep.inputs['Color'])
        nt.links.new(sep.outputs['Green'], p.inputs['Roughness'])
        nt.links.new(sep.outputs['Blue'], p.inputs['Metallic'])
        nt.links.new(sep.outputs['Red'], _occlusion_socket(nt))
    else:
        _, rough, metal = orm or (1.0, 0.6, 0.0)
        p.inputs['Roughness'].default_value = rough
        p.inputs['Metallic'].default_value = metal

    if isinstance(emission, str):
        nt.links.new(tex_node(emission).outputs['Color'], p.inputs['Emission Color'])
        p.inputs['Emission Strength'].default_value = strength
    elif emission:
        p.inputs['Emission Color'].default_value = (*emission, 1)
        p.inputs['Emission Strength'].default_value = strength

    if alpha < 1 or alpha_tex:
        if not alpha_tex:
            p.inputs['Alpha'].default_value = alpha
        if hasattr(m, 'surface_render_method'):
            m.surface_render_method = 'BLENDED'
        m.use_backface_culling = False
    return m


def surface(name, tex, core, colour, orm, normal_strength=1.0, spec=0.5):
    """A tiling set: art/boss/tex/<tex>.jpg, _n.jpg, _orm.jpg as each lands, until then the core's texture and the numbers given."""
    return material(name, base=tex if has(tex) else (core or colour), normal=tex + '_n' if has(tex + '_n') else None,
                    orm=tex + '_orm' if has(tex + '_orm') else orm, normal_strength=normal_strength, spec=spec)


def glow(name, colour, strength, base=None):
    return material(name, base=base or tuple(min(c, 1.0) for c in colour), orm=(1.0, 0.4, 0.0), emission=colour, strength=strength, vcol=False)


def mats(kit):
    return {
        # The ring, the spiral, the armoury's floor. (Names with Wet and Asphalt: the site takes their shine from the road's mirror.)
        'wet_asphalt': surface('City5BossWetAsphalt', 'wet_asphalt', 'asphalt', (0.05, 0.05, 0.055), (1.0, 0.25, 0.0)),
        'wet_plate': surface('City5BossWetPlate', 'wet_plate', 'riveted_steel', (0.09, 0.09, 0.1), (1.0, 0.3, 0.25)),
        'tread_plate': surface('City5BossWetTreadPlate', 'tread_plate', 'riveted_steel', (0.08, 0.08, 0.085), (1.0, 0.32, 0.3)),
        'barrier_concrete': surface('City5BossBarrierConcrete', 'barrier_concrete', 'wet_concrete', (0.2, 0.2, 0.2), (1.0, 0.5, 0.0)),
        'hazard_worn': surface('City5BossHazardWorn', 'hazard_worn', None, (0.55, 0.42, 0.08), (1.0, 0.55, 0.15)),
        # The cathedral.
        'gothic_stone': surface('City5BossGothicStone', 'gothic_stone', 'concrete', (0.22, 0.23, 0.25), (1.0, 0.72, 0.0)),
        'dark_stone': surface('City5BossDarkStone', 'dark_stone', 'concrete', (0.06, 0.065, 0.075), (1.0, 0.55, 0.0)),
        'saint_stone': surface('City5BossSaintStone', 'saint_stone', 'concrete', (0.55, 0.53, 0.48), (1.0, 0.6, 0.0)),
        # Metal: the frames and trusses; the shrine's plates, brown-gold and worn through.
        'cast_iron': surface('City5BossCastIron', 'cast_iron', 'dark_steel', (0.05, 0.05, 0.05), (1.0, 0.5, 0.55)),
        'worn_plate': surface('City5BossWornPlate', 'worn_plate', 'rust', (0.22, 0.17, 0.11), (1.0, 0.55, 0.25)),
        # Candle wax: pale and warm, with a little of the flames' light held in it. Drips run with UV v.
        'candle_wax': material('City5BossCandleWax', base='candle_wax' if has('candle_wax') else (0.82, 0.72, 0.52), normal='candle_wax_n' if has('candle_wax_n') else None,
                               orm='candle_wax_orm' if has('candle_wax_orm') else (1.0, 0.45, 0.0), emission=(1.0, 0.56, 0.2), strength=0.22),
        # Flesh, for the spider (no found texture: its eyes are sprites, this is what's between them).
        'flesh_pale': material('City5BossFleshPale', base=(0.42, 0.25, 0.25), orm=(1.0, 0.42, 0.0), spec=0.6),
        'sinew': material('City5BossSinew', base=(0.2, 0.025, 0.025), orm=(1.0, 0.3, 0.0), spec=0.6),
        'blood': material('City5BossBlood', base=(0.09, 0.006, 0.006), orm=(1.0, 0.14, 0.0), spec=0.7),
        # From the kit, unchanged.
        'cable': kit.MAT['cable'],
        'dark': kit.MAT['dark'],

        # Cold blue: the arc, the halo, the saints' helixes, the servers. (Led: past white.)
        'arc': glow('City5BossArcLed', (0.42, 0.62, 1.0), 6.0),
        'arc_hot': glow('City5BossArcHotLed', (0.82, 0.9, 1.0), 9.0),
        'halo': glow('City5BossHaloLed', (0.32, 0.5, 1.0), 4.5),
        'reactor': glow('City5BossReactorPanel', (0.5, 0.72, 1.0), 3.2),
        'helix': glow('City5BossHelixLed', (0.55, 0.78, 1.0), 4.0),
        'server_led': glow('City5BossServerLed', (0.4, 0.68, 1.0), 3.5),
        'server_led_white': glow('City5BossServerWhiteLed', (0.8, 0.9, 1.0), 3.0),
        # Stained glass: 'glass_tile' is a leaded tile for the dome's tiers; the windows' own saints are theirs, in these colours.
        'glass_tile': material('City5BossGlassTilePanel', base='stained_glass' if has('stained_glass') else (0.2, 0.32, 0.8), orm=(1.0, 0.4, 0.0),
                               emission='stained_glass' if has('stained_glass') else (0.2, 0.32, 0.8), strength=2.2, vcol=False),
        'glass_blue': glow('City5BossGlassBluePanel', (0.1, 0.24, 0.95), 2.4),
        'glass_ice': glow('City5BossGlassIcePanel', (0.55, 0.78, 1.0), 2.8),
        'glass_violet': glow('City5BossGlassVioletPanel', (0.34, 0.2, 0.9), 2.2),
        'glass_white': glow('City5BossGlassWhitePanel', (0.9, 0.95, 1.0), 3.2),
        'lead': material('City5BossLead', base=(0.012, 0.013, 0.016), orm=(1.0, 0.55, 0.6), vcol=False),
        # Strip lights on the ring's rails and in the shell.
        'strip_cold': glow('City5BossStripPanel', (0.72, 0.84, 1.0), 3.0),
        'strip_warm': glow('City5BossRailLampPanel', (1.0, 0.72, 0.42), 2.6),

        # Warm: the candles on him.
        'candle_flame': glow('City5BossCandleFlameLed', (1.0, 0.58, 0.18), 5.0),
        'candle_hot': glow('City5BossCandleHotLed', (1.0, 0.86, 0.58), 7.0),
        'floodlight': glow('City5BossFloodPanel', (1.0, 0.95, 0.82), 4.0),

        # Red: the alarm points, the visor. (Red: past white.)
        'alarm_red': glow('City5BossAlarmGlowRed', (1.0, 0.018, 0.014), 1.2, base=(0.6, 0.012, 0.01)),
        'alarm_red_hot': glow('City5BossAlarmHotRed', (1.0, 0.055, 0.047), 4.7, base=(1.0, 0.25, 0.2)),
        'visor': glow('City5BossVisorRed', (1.0, 0.04, 0.03), 7.0),
        'post_lamp_red': glow('City5BossPostLampRed', (1.0, 0.03, 0.025), 5.0),

        # The fire gun's pilot.
        'pilot_flame': glow('City5BossPilotLed', (0.35, 0.55, 1.0), 5.0),
    }
