"""ruin_L1_fragment_b: a deck piece left on L1's piers, the whole width, both rails, tipped along the road. As concept-boss-spider's lower right. 7.5 degrees,
origin on the ring's axis at L1's top, spanning 0 upward from +X, so it's turned into place. Struts reach both pier rows at both its ends, so any segment does."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _ruin as Z  # noqa: E402

i, o = Z.L1_IN, Z.L1_OUT
plan = [(i, 0.6, True), (133.5, 0.1, True), (138.0, 1.4, True), (143.5, -0.3, True), (148.0, 0.9, True), (o, 0.3, True), (o, 3.5, False), (o, 6.7, True),
        (148.5, 7.5, True), (144.5, 5.9, True), (140.0, 7.2, True), (135.0, 5.7, True), (131.5, 6.9, True), (i, 6.0, True), (i, 3.2, False)]
Z.l1_fragment('ruin_L1_fragment_b', 222, plan, tilt_radial=-0.1, tilt_along=0.2, budget=800, rails=[('out', 0.6, 6.4), ('in', 1.2, 5.6)], lamps=[('out', 5.9), ('in', 1.7)], n_shards=14,
              girders=[(2.0, 124.5, 150.0, 2.4, 0.0), (5.4, 155.5, 133.0, 2.5, 0.2), (3.5, 133.0, 149.0, 0.2, 0.2)])
