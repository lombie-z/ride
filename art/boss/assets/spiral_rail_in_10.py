"""spiral_rail_in_10: one of the alarm spiral's repeating pieces (art/boss/ASSETS.md; built and baked in _alarm_spiral.py). Origin on the helix's axis, its top at angle 0, spanning 10 degrees anticlockwise and falling 0.67."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _alarm as S  # noqa: E402
import _alarm_spiral as P  # noqa: E402

NAME = 'spiral_rail_in_10'
A = S.A
kit = A.begin()
P.bake_piece(kit, 'rail', 256, 1.9, 'alarm_spiral_rail', 'City5BossSpiralRail', 0.5, 0.3)
A.finish(kit, NAME, budget=200, eye=(46.5, -7.5, 1.45), look_at=(50.0, 6.5, 3.0), fov=70.0, ambient=(0.016, 0.026, 0.055))
if sum(kit.tris(o.data) for o in S.bpy.context.scene.objects if o.type == 'MESH') > 500:
    S.lite_export(NAME)
