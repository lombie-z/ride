"""altar_helix: the ramp round the body, two turns, r 27, lit edge; nobody rides it. Origin on the axis at z 0. Shapes in _altar.py.

ALTAR_HELIX=green makes it in the image's green, to stills only: altar_helix-green.png; the glb's always the palette's blue unless ALTAR_HELIX_EXPORT=1 says otherwise."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _altar as X  # noqa: E402

NAME = 'altar_helix'
kit = X.A.begin()
g = X.glow_mats(kit)
s = X.stone_mats('helix')
objs = X.tower_part(kit, NAME, s, [g[k] for k in X.GLOW_SLOTS])
if X.HELIX_GREEN and not os.environ.get('ALTAR_HELIX_EXPORT'):
    X.A.still(NAME + '-green', eye=(-104, -76, 1.45), look_at=(0, 0, 58), fov=62)
    print('ASSET altar_helix green: stills only')
else:
    X.A.finish(kit, NAME, budget=6000, eye=(-104, -76, 1.45), look_at=(0, 0, 58), fov=62)
    # Its lite: built again, half the rings, half the posts.
    for o in objs:
        X.bpy.data.objects.remove(o)
    X.use_lite()
    s_, g_ = X.bmesh.new(), X.bmesh.new()
    X.build_helix(s_, g_, step=X.HELIX_LITE_STEP)
    me = kit.mesh_from(NAME + '_stone', s_, X.stone_mats('helix'))
    o = X.A.obj(me)
    X.smart_uv(o)
    me2 = kit.mesh_from(NAME + '_glow', g_, [g[k] for k in X.GLOW_SLOTS])
    X.A.obj(me2)
    tris = kit.tris(me) + kit.tris(me2)
    print(f'ASSET {NAME}.lite: {tris} tris -> {X.A.export(NAME + ".lite")}')
