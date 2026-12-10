"""gantry_wide: r 122 to 46, 11.8 between its rails (the shrine rides it, 0.9 to spare a side), thin deck, truss, a pier, lamps on its rails. Origin on the axis at z 0, along +X. Shapes in _altar.py."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _altar as X  # noqa: E402

NAME = 'gantry_wide'
kit = X.A.begin()
objs = X.gantry_part(kit, NAME)
X.A.finish(kit, NAME, budget=3000, eye=(150, -46, 1.45), look_at=(84, 0, -8), fov=70)
X.lite_gantry(kit, NAME, objs)
