"""gantry_thin: r 122 to 46, 4.6 wide, a thin deck, truss, a pier, lamps on its rails. Origin on the axis at z 0, along +X. Shapes in _altar.py."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _altar as X  # noqa: E402

NAME = 'gantry_thin'
kit = X.A.begin()
objs = X.gantry_part(kit, NAME)
X.A.finish(kit, NAME, budget=1000, eye=(142, -40, 1.45), look_at=(84, 0, -8), fov=70)
X.lite_gantry(kit, NAME, objs)
