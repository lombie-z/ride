"""altar_base (H): the gothic buttressed foot, r 48, pit's floor to z 16, gantry heads, stair, saints. Origin on the axis at z 0. Shapes in _altar.py."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _altar as X  # noqa: E402

NAME = 'altar_base'
kit = X.A.begin()
g = X.glow_mats(kit)
objs = X.tower_part(kit, NAME, X.stone_mats('base'), [g[k] for k in X.GLOW_SLOTS])
X.A.finish(kit, NAME, budget=20000, eye=(-90, -60, 1.45), look_at=(0, 0, 4), fov=62)
X.lite_row(kit, NAME, 'base', objs)
