"""What wall_bay_statue, wall_bay_window and wall_bay_servers share: the bay's frame and how its light's painted. (art/boss/ASSETS.md's Wall group.)

The flat frame: each bay is built straight, x into the wall from its road-side face (r 232), y along it (0 the bay's middle, +y the way the angle grows: the rider's left, looking at the wall),
z up from L3's top. bend() lays it on the ring, spanning angle 0 to 5.625 degrees about the axis, as the row asks. A bay carries the pier at its angle-0 edge and not the other, so bays side by
side make a whole row; the portal's jambs stand for the pier at its two ends.

The light (as the altar's): the site has no lamps, so each bay's stone is one atlas, base and light. bake() lights it with Cycles, its own glass or helix and the neighbours' as they really stand,
and the light goes on as the stone's emission. `art/boss/tex/<name>_base.jpg`, `<name>_light.jpg`.
"""
import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.abspath(os.path.join(HERE, '..')))
import _bossmats as B  # noqa: E402
import _common as A  # noqa: E402
import road as R  # noqa: E402

LITE = bool(os.environ.get('LITE'))
A_BAY = 2 * math.pi / R.BAYS
FACE = R.WALL_R
W = A_BAY * FACE / 2         # half the bay, along the face
DEPTH = R.NICHE_R - R.WALL_R
TOP = R.SPRING_Z - 60.0      # 60: the bay's height over L3
PIER_W = 3.0
ARCH_W = W - PIER_W / 2
ARCH_SPRING = 45.0
ARCH_R = 1.35                # of the half width: the pointed arch's radius
GOTHIC, DARK, IRON = 0, 1, 2  # the stone mesh's slots


def bend_co(p):
    r = FACE + p[0]
    a = A_BAY / 2 + p[1] / FACE
    return (r * math.cos(a), r * math.sin(a), p[2])


def pt(x, y, z):
    return Vector(bend_co((x, y, z)))


def bend(bm):
    for v in bm.verts:
        v.co = bend_co(v.co)


def bend_mesh(me):
    for v in me.vertices:
        v.co = bend_co(v.co)
    me.update()


def arch(w, spring, n, r=ARCH_R, off=0.0):
    """A pointed arch's points, (y, z), left to right: -w at the spring to the point to +w. n even. off: the same arcs' centres, that much further out, for mouldings."""
    rad = r * w
    cy = rad - w
    a_top = math.acos(-cy / (rad + off))
    left = []
    for i in range(n // 2 + 1):
        a = math.pi + (a_top - math.pi) * i / (n // 2)
        left.append((cy + (rad + off) * math.cos(a), spring + (rad + off) * math.sin(a)))
    return left + [(-y, z) for y, z in reversed(left[:-1])]


def box(bm, x0, x1, y0, y1, z0, z1, mat=GOTHIC):
    return B_box(bm, x0, x1, y0, y1, z0, z1, mat)


def B_box(bm, x0, x1, y0, y1, z0, z1, mat):
    vs = [bm.verts.new((x, y, z)) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
    for q in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)):
        bm.faces.new([vs[i] for i in q]).material_index = mat


ROOM = (-40.0, 0.0, 25.0)


def quad(bm, a, b, c, d, mat=GOTHIC, toward=ROOM, away=False):
    """A one-sided quad facing `toward` (or away from it): these are open surfaces, so normals can't be worked out after."""
    p = [Vector(q) for q in (a, b, c, d)]
    n = (p[2] - p[0]).cross(p[3] - p[1])
    mid = sum(p, Vector()) / 4
    if (n.dot(Vector(toward) - mid) < 0) != away:
        p.reverse()
    f = bm.faces.new([bm.verts.new(q) for q in p])
    f.material_index = mat
    return f


def column(bm, x, y, profile, seg, mat=GOTHIC):
    rings = []
    for r, z in profile:
        rings.append([bm.verts.new((x + r * math.cos(2 * math.pi * (i + 0.5) / seg), y + r * math.sin(2 * math.pi * (i + 0.5) / seg), z)) for i in range(seg)])
    for a, b in zip(rings, rings[1:]):
        for i in range(seg):
            j = (i + 1) % seg
            bm.faces.new((a[i], a[j], b[j], b[i])).material_index = mat


def pier(bm):
    """The clustered pier at the bay's angle-0 edge: a core, a big shaft and two small to the road, base and capital, running on up to the dome."""
    y = -W
    box(bm, 0.0, DEPTH, y - PIER_W / 2, y + PIER_W / 2, 0.0, TOP, DARK)
    prof = [(1.95, 0.0), (1.95, 1.3), (1.5, 2.2), (1.3, 3.0), (1.3, 42.6), (1.85, 43.6), (1.85, 44.6), (1.3, 45.6), (1.3, TOP)]
    column(bm, -0.3, y, prof if not LITE else [prof[0], prof[1], prof[3], prof[4], prof[5], prof[6], prof[7], prof[8]], 6 if LITE else 8)
    if not LITE:
        p2 = [(0.75, 0.0), (0.75, 1.3), (0.5, 2.2), (0.5, 42.8), (0.8, 43.6), (0.8, 44.6), (0.5, 45.4), (0.5, TOP)]
        for k in (-1, 1):
            column(bm, 0.05, y + k * 1.7, p2, 6)
    box(bm, -1.55, -0.95, y - 0.55, y + 0.55, 46.2, 47.6, IRON)  # the lamp's bracket


def pier_lamp(bm):
    """Its lamp, as the images' lanterns on the capitals: a cold point high on each pier."""
    y = -W
    box(bm, -1.85, -1.5, y - 0.22, y + 0.22, 46.3, 47.5, 0)


def frame(bm, back_depth):
    """Pier, the arch's face to the top, its soffit back to back_depth, the string course, the floor."""
    pier(bm)
    n = 10 if LITE else 16
    pts = arch(ARCH_W, ARCH_SPRING, n)
    # Spandrels: the face between the arch and the bay's top, between the piers' cores.
    for i, ((ya, za), (yb, zb)) in enumerate(zip(pts, pts[1:])):
        ta, tb = i / n, (i + 1) / n
        quad(bm, (0, ya, za), (0, yb, zb), (0, ARCH_W * (2 * tb - 1), TOP), (0, ARCH_W * (2 * ta - 1), TOP), DARK)
    # The soffit, the arch's underside back into the wall.
    for (ya, za), (yb, zb) in zip(pts, pts[1:]):
        quad(bm, (0, ya, za), (back_depth, ya, za), (back_depth, yb, zb), (0, yb, zb), DARK, toward=(back_depth / 2, 0.0, 20.0))
    # Mouldings round the arch: stepped ribs, standing off the face, catching the light.
    rib(bm, arch(ARCH_W, ARCH_SPRING, n), arch(ARCH_W, ARCH_SPRING, n, off=0.85), -0.75, 0.05, GOTHIC)
    if not LITE:
        rib(bm, arch(ARCH_W, ARCH_SPRING, n, off=-0.95), arch(ARCH_W, ARCH_SPRING, n), 0.05, 0.9, GOTHIC)
    # Over the arch: a string course, then the top the dome's ribs stand on.
    box(bm, -1.0, 0.0, -W + PIER_W / 2, W, TOP - 1.5, TOP, GOTHIC)
    quad(bm, (0, -W, TOP), (0, W, TOP), (back_depth, W, TOP), (back_depth, -W, TOP), DARK, toward=(0.0, 0.0, 200.0))
    # The floor, in to the back.
    quad(bm, (0, -W, 0.02), (back_depth, -W, 0.02), (back_depth, W, 0.02), (0, W, 0.02), DARK, toward=(0.0, 0.0, 200.0))


def rib(bm, inner, outer, x0, x1, mat, spring=ARCH_SPRING):
    """A moulding between two matching curves: face, and its two edges."""
    for (a, b), (c, d) in zip(zip(inner, inner[1:]), zip(outer, outer[1:])):
        quad(bm, (x0, a[0], a[1]), (x0, c[0], c[1]), (x0, d[0], d[1]), (x0, b[0], b[1]), mat)
        centre = ((x0 + x1) / 2, 0.0, spring)
        quad(bm, (x0, a[0], a[1]), (x0, b[0], b[1]), (x1, b[0], b[1]), (x1, a[0], a[1]), mat, toward=centre)
        quad(bm, (x0, c[0], c[1]), (x1, c[0], c[1]), (x1, d[0], d[1]), (x0, d[0], d[1]), mat, toward=centre, away=True)


def stone_slots(kit):
    """The three stones a bay's built of, for the bake: each its surface's picture, box-projected."""
    out = []
    for i, (tex, col, rough) in enumerate((('gothic_stone', (0.3, 0.31, 0.33), 0.72), ('dark_stone', (0.1, 0.105, 0.12), 0.55), ('cast_iron', (0.08, 0.08, 0.085), 0.5))):
        m = bpy.data.materials.new(f'City5BossWallBake{i}')
        m.use_nodes = True
        nt = m.node_tree
        p = nt.nodes['Principled BSDF']
        p.inputs['Roughness'].default_value = 0.9
        if B.has(tex):
            tc = nt.nodes.new('ShaderNodeTexCoord')
            mp = nt.nodes.new('ShaderNodeMapping')
            mp.inputs['Scale'].default_value = (B.UV_PER_M, B.UV_PER_M, B.UV_PER_M)
            nt.links.new(tc.outputs['Object'], mp.inputs['Vector'])
            it = nt.nodes.new('ShaderNodeTexImage')
            it.image = B._image(tex)
            it.projection = 'BOX'
            it.projection_blend = 0.25
            nt.links.new(mp.outputs['Vector'], it.inputs['Vector'])
            nt.links.new(it.outputs['Color'], p.inputs['Base Color'])
        else:
            p.inputs['Base Color'].default_value = (*col, 1)
        out.append(m)
    return out


def smart_uv(o, margin=0.006, angle=60.0):
    me = o.data
    if 'UVMap' not in me.uv_layers:
        me.uv_layers.new(name='UVMap')
    me.uv_layers.active = me.uv_layers['UVMap']
    for x in bpy.context.selected_objects:
        x.select_set(False)
    bpy.context.view_layer.objects.active = o
    o.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(angle), island_margin=margin, area_weight=0.0, correct_aspect=True, scale_to_bounds=False)
    bpy.ops.object.mode_set(mode='OBJECT')
    o.select_set(False)


def cycles(samples=64):
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    prefs = bpy.context.preferences.addons['cycles'].preferences
    try:
        prefs.compute_device_type = 'METAL'
        prefs.get_devices()
        for d in prefs.devices:
            d.use = True
        scene.cycles.device = 'GPU'
    except Exception as e:  # noqa: BLE001
        print('bake on the CPU:', e)
    scene.cycles.samples = samples
    scene.cycles.use_denoising = False
    scene.cycles.max_bounces = 4
    scene.render.bake.margin = 8
    scene.render.image_settings.quality = 90


def srgb(x):
    return np.where(x <= 0.0031308, 12.92 * x, 1.055 * np.power(np.maximum(x, 1e-6), 1 / 2.4) - 0.055)


def save_jpg(name, rgb):
    """rgb is sRGB-encoded already, rows x cols x 3, Blender's rows (bottom up)."""
    os.makedirs(B.BOSS_TEX, exist_ok=True)
    h, w = rgb.shape[:2]
    res = bpy.data.images.new(name + '_save', w, h, alpha=False)
    px = np.ones((h, w, 4), np.float32)
    px[..., :3] = np.clip(rgb, 0, 1)
    res.pixels.foreach_set(px.ravel())
    res.filepath_raw = os.path.join(B.BOSS_TEX, name + '.jpg')
    res.file_format = 'JPEG'
    bpy.context.scene.render.image_settings.quality = 90
    res.save()
    bpy.data.images.remove(res)
    # A new file of the same name must be read fresh.
    old = bpy.data.images.get(f'{B.PREFIX}Tex_{name}')
    if old:
        bpy.data.images.remove(old)


def bake_pass(o, size, kind, pass_filter):
    """Bakes one pass of o's materials to a float image; returns its pixels (rows bottom up, 3 channels). Every slot takes the same target."""
    img = bpy.data.images.new(f'{o.name}_{kind}_bake', size, size, float_buffer=True, alpha=False)
    img.colorspace_settings.name = 'Non-Color' if kind == 'NORMAL' else 'Linear Rec.709'
    added = []
    for m in o.data.materials:
        nt = m.node_tree
        n = nt.nodes.new('ShaderNodeTexImage')
        n.image = img
        uvn = nt.nodes.new('ShaderNodeUVMap')
        uvn.uv_map = 'UVMap'
        nt.links.new(uvn.outputs['UV'], n.inputs['Vector'])
        nt.nodes.active = n
        added.append((nt, n, uvn))
    for x in bpy.context.selected_objects:
        x.select_set(False)
    bpy.context.view_layer.objects.active = o
    o.select_set(True)
    o.data.uv_layers.active = o.data.uv_layers['UVMap']
    bpy.ops.object.bake(type=kind, pass_filter=pass_filter, margin=8, use_clear=True, use_selected_to_active=False)
    px = np.array(img.pixels[:], np.float32).reshape(size, size, 4)[..., :3].copy()
    for nt, n, uvn in added:
        nt.nodes.remove(n)
        nt.nodes.remove(uvn)
    bpy.data.images.remove(img)
    o.select_set(False)
    return px


def glow_plane(name, corners, colour, strength):
    """A bake-only emitter: a neighbour's glass or rack, as a plane."""
    bm = bmesh.new()
    bm.faces.new([bm.verts.new(c) for c in corners])
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes['Principled BSDF']
    p.inputs['Base Color'].default_value = (0, 0, 0, 1)
    p.inputs['Emission Color'].default_value = (*colour, 1)
    p.inputs['Emission Strength'].default_value = strength
    me.materials.append(m)
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    return o


# The bays' order along the wall: statue, servers, window, servers.
GLASS_COL, GLASS_POWER = (0.42, 0.62, 1.0), 9.0
RACK_COL, RACK_POWER = (0.3, 0.52, 1.0), 2.2


def neighbours(me_index):
    """Bake-only: the glass and racks either side of a bay, by where it stands in the row (0 statue, 1 servers, 2 window, 3 servers), as planes at their real places."""
    out = []
    for k in (-3, -2, -1, 1, 2, 3):
        kind = (me_index + k) % 4
        off = k * 2 * W
        if kind == 2:
            out.append(glow_plane(f'n{k}', [bend_co((4.5, off + y, z)) for y, z in ((-7.5, 3.0), (7.5, 3.0), (7.5, 40.0), (-7.5, 40.0))], GLASS_COL, GLASS_POWER))
        elif kind in (1, 3):
            out.append(glow_plane(f'n{k}', [bend_co((2.0, off + y, z)) for y, z in ((-9.0, 1.0), (9.0, 1.0), (9.0, 46.0), (-9.0, 46.0))], RACK_COL, RACK_POWER))
        # Its pier: what stops the neighbour's light coming through the corner.
        b = bmesh.new()
        B_box(b, -1.2, DEPTH, off - W - 1.5, off - W + 1.5, 0.0, TOP, 0)
        bend(b)
        mb = bpy.data.meshes.new(f'np{k}')
        b.to_mesh(mb)
        b.free()
        o = bpy.data.objects.new(f'np{k}', mb)
        bpy.context.scene.collection.objects.link(o)
        out.append(o)
    return out


def room(scene, sun=1.0, centre=0.16, world=(0.012, 0.018, 0.035)):
    """The cold room: the arc light down from the oculus, across the pit and on to the wall; what comes back from the altar and the road."""
    w = bpy.data.worlds.new('Room')
    w.use_nodes = True
    w.node_tree.nodes['Background'].inputs['Color'].default_value = (*world, 1)
    w.node_tree.nodes['Background'].inputs['Strength'].default_value = 1.0
    scene.world = w
    mid = A_BAY / 2
    inward = Vector((-math.cos(mid), -math.sin(mid), 0.0))
    # A sun's rotation points its -Z along the light.
    for name, elev, power, col in (('Oculus', 32.0, sun, (0.6, 0.76, 1.0)), ('Altar', 2.0, centre, (0.42, 0.62, 1.0))):
        lamp = bpy.data.lights.new(name, 'SUN')
        lamp.energy = power
        lamp.color = col
        lamp.angle = math.radians(14)
        o = bpy.data.objects.new(name, lamp)
        scene.collection.objects.link(o)
        d = inward * math.cos(math.radians(elev)) + Vector((0, 0, math.sin(math.radians(elev))))
        o.rotation_mode = 'QUATERNION'
        o.rotation_quaternion = (d.normalized()).to_track_quat('Z', 'Y')


def tame(L, passes=2):
    """A bake's fireflies, gone: anything far over its neighbours comes down to them, and a very light blur over the grain."""
    out = L.copy()
    for _ in range(passes):
        n = (np.roll(out, 1, 0) + np.roll(out, -1, 0) + np.roll(out, 1, 1) + np.roll(out, -1, 1)) / 4
        hot = out.max(axis=2) > n.max(axis=2) * 1.6 + 0.02
        out[hot] = n[hot]
        out = out * 0.7 + n * 0.3
    return out


def atlas(name, o, size, base_tint=1.0, exposure=1.0, ao_power=1.0, keep_base=None):
    """Bakes o's base (its own stones' pictures times its own occlusion) and light, writes both, returns base and light's names. Run with everything that lights it in the scene."""
    if keep_base is None:
        col = bake_pass(o, size, 'DIFFUSE', {'COLOR'})
        mean = col.reshape(-1, 3).mean(axis=0)
        col = mean * 0.25 + col.mean(axis=2, keepdims=True) * 0.75 * (mean / max(mean.mean(), 1e-4)) * 0.25 + col * 0.55  # (the found stones' grain, quieter, less blue)
        ao = bake_pass(o, size, 'AO', set())
        base = col * (0.3 + 0.7 * ao ** ao_power) * base_tint
    else:
        base = keep_base
    L = tame(bake_pass(o, size, 'DIFFUSE', {'DIRECT', 'INDIRECT'}))
    lit = L.max(axis=2)
    print(f'BAKE {name}: light percentiles 50/90/99/99.9 = {np.percentile(lit, 50):.3f} {np.percentile(lit, 90):.3f} {np.percentile(lit, 99):.3f} {np.percentile(lit, 99.9):.3f}')
    v = L * base * exposure
    v = v / (1.0 + v * 0.55)
    if keep_base is None:
        save_jpg(name + '_base', srgb(np.clip(base, 0, 1)))
    save_jpg(name + '_light', srgb(np.clip(v, 0, 1)))
    return name + '_base', name + '_light'


def lit_stone(name, tex, orm=(1.0, 0.72, 0.0), normal=None):
    return B.material(f'City5BossWall{name}', base=tex + '_base', normal=normal, orm=orm, emission=tex + '_light', strength=1.0, vcol=False)


def finish(kit, name, budget, **still):
    """The contract's end. Lite runs just export <name>.lite.glb. LITE=1 reruns the script for that."""
    tris = sum(kit.tris(o.data) for o in A._meshes())
    if LITE:
        A._check(kit, name, budget)
        path = A.export(name + '.lite')
        print(f'ASSET {name}.lite: {tris} tris -> {path}')
        return tris
    A.finish(kit, name, budget=budget, **still)
    return tris
