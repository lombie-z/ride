"""altar_spire (H): the cage, the crown of pinnacles and the needle, z 100 to the tip at 160. Origin on the axis at z 0. Shapes in _altar.py."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _altar as X  # noqa: E402

NAME = 'altar_spire'
kit = X.A.begin()
g = X.glow_mats(kit)
objs = X.tower_part(kit, NAME, X.stone_mats('spire'), [g[k] for k in X.GLOW_SLOTS])
X.A.finish(kit, NAME, budget=14000, eye=(-70, -40, 90), look_at=(0, 0, 128), fov=50)
X.lite_row(kit, NAME, 'spire', objs)
