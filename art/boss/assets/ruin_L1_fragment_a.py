"""ruin_L1_fragment_a: a deck piece left on L1's piers, the smaller, its outer edge's barrier and a lamp still on it, slumped in toward the pit. As concept-boss-spider's lower right. 7.5 degrees,
origin on the ring's axis at L1's top, spanning 0 upward from +X, so it's turned into place. Struts reach both pier rows at both its ends, so any segment does."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _ruin as Z  # noqa: E402

o = Z.L1_OUT
plan = [(136.5, 0.9, True), (141.0, 0.3, True), (146.0, 1.1, True), (o, 0.6, False), (o, 2.5, False), (o, 4.4, False), (o, 6.5, True),
        (147.5, 5.9, True), (144.5, 6.6, True), (140.5, 5.2, True), (135.5, 5.9, True), (137.5, 3.5, True)]
Z.l1_fragment('ruin_L1_fragment_a', 121, plan, tilt_radial=0.3, tilt_along=-0.09, budget=800, rails=[('out', 0.9, 6.2)], lamps=[('out', 1.3)],
              girders=[(1.7, 133.0, 155.5, 0.2, 2.8), (5.1, 150.5, 131.5, 0.0, 3.2)])
