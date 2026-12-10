"""ruin_L3_stub_a: what's left of L3's outer lane on its brackets, 6 m deep. 7.5 degrees, origin on the ring's axis at L3's top, spanning 0 upward from +X, so it's turned into place."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _ruin as Z  # noqa: E402

Z.l3_stub('ruin_L3_stub_a', 412, [(7.5, 6.0), (6.4, 8.2), (5.2, 4.4), (4.0, 8.6), (2.9, 5.0), (1.7, 7.4), (0.7, 4.2), (0.0, 6.0)], arm=11.5, budget=600,
          barrier=(0.0, 5.2), rail=(0.0, 4.6), tail=[Z.pol(228.0, 5.2, 2.4), Z.pol(226.6, 5.8, 3.4), Z.pol(224.6, 6.0, 2.8)])
