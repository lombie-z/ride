"""ruin_platform_pier: an L3 pier kept for the fall, snapped at z 41 (81 tall), the same stone and section as ring_pier_L3. Base centre, +X outward. Stands where that pier stood: art/boss/ASSETS.md, the platforms' row."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _ruin as Z  # noqa: E402

Z.platform_pier('ruin_platform_pier')
