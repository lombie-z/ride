"""ruin_L3_stub_c: what's left of L3's outer lane on its brackets, 3 m deep: a ledge, the arms bare past it. 7.5 degrees, origin on the ring's axis at L3's top, spanning 0 upward from +X, so it's turned into place."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _ruin as Z  # noqa: E402

Z.l3_stub('ruin_L3_stub_c', 513, [(7.5, 3.0), (6.0, 4.6), (4.6, 1.7), (3.2, 4.8), (2.0, 2.2), (0.9, 3.6), (0.0, 3.0)], arm=9.5, budget=600,
          barrier=(1.4, 7.5), rail=(2.2, 7.5), lamp=False, lip_len=(1.2, 3.6), lamp_arm=1.6)
