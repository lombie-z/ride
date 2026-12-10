"""ruin_platform_b: a slab of L3 come down on its kept piers, to about the rider's level: art/boss/ASSETS.md's platforms row. 15 degrees, 56 m long, on 3 piers, its rail still along the far edge: the long ones in the concept. Origin on the ring's axis at L3's top, spanning 0 upward from +X, turned to a multiple of 15."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _ruin as Z  # noqa: E402

o = Z.L3_OUT
plan = [(209.0, 0.6, True), (213.5, -0.3, True), (218.5, 0.8, True), (o, -0.2, True), (o, 3.6, False), (o, 7.4, False), (o, 11.2, False), (o, 15.1, True),
        (223.0, 15.7, True), (218.5, 13.7, True), (213.5, 15.2, True), (209.2, 13.4, True), (211.5, 11.4, True), (208.8, 9.0, True), (212.5, 7.2, True), (209.0, 5.2, True), (211.8, 3.1, True)]
Z.platform('ruin_platform_b', 732, plan, tilt_radial=0.24, tilt_along=0.05, budget=800, lamps=(0.6, 7.6, 14.3), rail=(0.1, 14.8), span=15.0, n_shards=20,
           supports=((208.0, 0.0, ((211.0, 1.2), (215.0, 0.6), (212.0, 3.2))), (224.0, 7.5, ((225.5, 5.2), (225.5, 9.8), (219.5, 7.5))), (208.0, 15.0, ((211.0, 13.8), (215.5, 14.3), (212.5, 11.6)))),
           girders=((1.6, 209.0, 230.0, 0.2, 3.2), (6.0, 228.5, 209.5, 0.1, 0.3), (10.4, 229.5, 209.5, 2.4, 0.2), (13.2, 210.0, 230.5, 0.2, 2.8)))
