"""ruin_L3_stub_b: what's left of L3's outer lane on its brackets, 11 m deep, the deepest: the shelf before the portal is a row of these. 7.5 degrees, origin on the ring's axis at L3's top,
spanning 0 upward from +X, so it's turned into place. Tiles with itself; ends are capped breaks where it doesn't."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _ruin as Z  # noqa: E402

Z.l3_stub('ruin_L3_stub_b', 311, [(7.5, 10.0), (6.6, 13.0), (5.6, 8.4), (4.3, 14.0), (3.2, 9.5), (2.1, 12.6), (1.0, 8.0), (0.0, 10.0)], arm=16.5, budget=600,
          hang=(3.2, 11.5, 7.0, 7.0, 1.05))
