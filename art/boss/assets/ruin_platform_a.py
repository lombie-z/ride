"""ruin_platform_a: a slab of L3 come down on its kept piers, to about the rider's level: art/boss/ASSETS.md's platforms row. 7.5 degrees, on 2 piers, slumped hard toward the pit. Origin on the ring's axis at L3's top, spanning 0 upward from +X, turned to a multiple of 15."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _ruin as Z  # noqa: E402

o = Z.L3_OUT
plan = [(210.2, 1.3, True), (214.0, 0.5, True), (219.5, 1.6, True), (o, 0.9, True), (o, 3.4, False), (o, 6.2, True),
        (222.0, 5.6, True), (217.5, 6.6, True), (212.5, 5.3, True), (209.8, 6.1, True), (210.8, 3.7, True)]
Z.platform('ruin_platform_a', 631, plan, tilt_radial=0.36, tilt_along=-0.07, budget=800, lamps=(1.3,), rail=(1.0, 6.0),
           supports=((208.0, 0.0, ((211.0, 1.4), (215.0, 0.7), (211.5, 3.4))), (224.0, 7.5, ((225.5, 6.0), (220.0, 6.3), (224.5, 3.9)))),
           girders=((1.9, 208.8, 229.5, 0.2, 2.6), (5.0, 229.0, 209.2, 0.2, 3.0)))
