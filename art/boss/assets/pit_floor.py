"""pit_floor: disc r 234, wet black, its light baked, mist cards over it (the site's Mist: soft, no depth). Origin on the axis, on the pit's floor. Shapes in _altar.py."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _altar as X  # noqa: E402

NAME = 'pit_floor'
kit = X.A.begin()
objs = X.floor_part(kit)
X.A.finish(kit, NAME, budget=2500, eye=(-120, -40, 42), look_at=(0, 0, 6), fov=70)
for o in objs:
    X.bpy.data.objects.remove(o)
objs = X.floor_part(kit, lite=True)
tris = sum(kit.tris(o.data) for o in objs)
print(f'ASSET {NAME}.lite: {tris} tris -> {X.A.export(NAME + ".lite")}')
