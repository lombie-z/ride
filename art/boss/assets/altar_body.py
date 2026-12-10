"""altar_body (H): the reactor's body, z 16 to 100, glowing cold, tracery, and the towers on the terrace round it. Origin on the axis at z 0. Shapes in _altar.py."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _altar as X  # noqa: E402

NAME = 'altar_body'
kit = X.A.begin()
g = X.glow_mats(kit)
objs = X.tower_part(kit, NAME, X.stone_mats('body'), [g[k] for k in X.GLOW_SLOTS])
X.A.finish(kit, NAME, budget=30000, eye=(-104, -76, 1.45), look_at=(0, 0, 50), fov=70)
X.lite_row(kit, NAME, 'body', objs)
