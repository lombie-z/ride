"""What each lap of the alarm spiral is, so it's a way down, not three of the same: art/boss/blockout.py's place_run builds from this. All by k, the 10 degree piece it's at (115 of them, 36 a lap, each 8.4 m of road). The road and the hazards (road.py GATE_PLAN, TRAP_PLAN) don't change; for reference the gates stand at k 15, 42.6, 49.5, 76, 107, the traps at 5.8, 35.7, 66.7, 71.3, 96.6.

  S-1  k 0-36    The alarm's just gone: all lit, all whole, the concept's look. One short shadow.
  S-2  k 36-72   The power going: lit through the chicane, then a long dark stretch by cold work lamps, the lanterns dead, the pipes off the wall, the rail starting to go.
  S-3  k 72-115  Wrecked: the rail torn right out over the void, sheared pipes blowing, sparks, cables down, dark but for what's burning; then lit again for the last gate.

Spacing's by hand: runs of nothing and places where three things happen at once. Every list is in the order it's met.
"""

# The air: (k, its colour, fog from, fog to, the fill light's colour, how much of it). Blends between knots; the site's own alarm red from either end.
ALARM = ('#1c0503', 14, 240, '#ff7a5c', 1.0)
POWER = ('#07080b', 7, 120, '#6c7ea0', 0.3)
SMOKE = ('#2c1206', 6, 110, '#ff8a48', 0.9)
AIR = (
    (0, *ALARM), (50, *ALARM), (53, *POWER), (64, *POWER), (68, *ALARM), (78, *ALARM), (82, *SMOKE), (96, *SMOKE), (99, *ALARM), (101, *SMOKE), (105, *SMOKE), (107, *ALARM), (115, *ALARM),
)

# How lit the steel is: anything not listed is as baked. dim and dark are the same pieces with the bake's light turned down, the lane dashes worn off; dim's wall has lost its cables, dark's its pipes.
LIGHT = (
    (19, 26, 'dim'),
    (50, 52, 'dim'),
    (52, 64, 'dark'),
    (64, 66, 'dim'),
    (80, 84, 'dim'),
    (84, 94, 'dark'),
    (94, 96, 'dim'),
    (101, 105, 'dim'),
)

# The kerb: kerb has lost its rail, gap everything, bent is the rail wrenched out over the void.
RAIL = {
    54: 'kerb', 55: 'kerb', 56: 'kerb', 61: 'bent', 62: 'kerb',
    80: 'bent', 81: 'gap', 82: 'gap', 83: 'gap', 84: 'gap', 85: 'bent', 86: 'kerb', 87: 'kerb', 88: 'kerb',
    91: 'gap', 92: 'gap', 93: 'kerb', 100: 'kerb', 101: 'kerb',
}

# Lanterns on the kerb: (k, size). Dead: (k, size, 'dead'). As built they stood every 4.
KERB_LAMPS = (
    (0, 1), (3, 1), (8, 1.4), (12, 1), (17, 1), (21, 1, 'dead'), (28, 1), (31, 1.4), (35, 1),
    (38, 1), (41, 1), (44, 1.4), (48, 1), (52, 1, 'dead'), (56, 1, 'dead'), (60, 1, 'dead'), (65, 1), (69, 1.4), (72, 1),
    (75, 1), (78, 1.4), (86, 1, 'dead'), (90, 1), (96, 1.4), (99, 1), (103, 1, 'dead'), (106, 1), (110, 1.4), (113, 1),
)

# Big lanterns high on the wall, the concept's: (k, over the deck, size).
WALL_LAMPS = ((6, 6.5, 2.6), (24, 6.0, 2.0), (39, 6.5, 2.6), (68, 5.5, 2.6), (78, 5.0, 3.0), (97, 5.5, 2.6), (104, 7.0, 2.0))

# Cold work lamps on the wall, in the dark: (k, over the deck, failing or not).
WORK_LAMPS = ((54, 8.0, True), (59, 7.5, False), (63, 8.2, True), (90, 7.5, True))

# Light on the wet deck: (colour, k, how far out from the road's centre, long, wide).
POOLS = (
    ('red', 13, 3.0, 12, 5), ('red', 30, -2.0, 10, 5),
    ('white', 54, 3.5, 11, 6), ('white', 59, 2.5, 14, 7), ('white', 63, 3.5, 9, 5), ('red', 68, 2.0, 12, 6),
    ('amber', 82, -3.5, 6, 3.5), ('amber', 88, 3.5, 9, 5), ('white', 90, 3.0, 10, 6), ('red', 97, 2.0, 14, 6), ('amber', 103, 3.0, 8, 5),
)

# Great square piers in the void, floor to the deck above: (k, what's sprayed on it). They break the view across the shaft.
PIERS = ((9, 'S1'), (27, None), (33, 'chevrons'), (47, 'S2'), (58, None), (64, 'chevrons'), (79, 'S3'), (88, None), (93, 'chevrons'), (110, None))

# Sprayed on the wall: (k, what, over the deck, size).
STENCILS = ((3, 'S1', 5.0, 1.0), (22, 'chevrons', 4.2, 0.8), (40, 'S2', 6.0, 1.0), (74, 'S3', 5.0, 1.3), (100, 'chevrons', 5.0, 1.0))

# A beam across the road from the wall to a pier, 11 over the deck.
BEAMS = (27, 58, 93)

# What's on the wall: (k, piece, over the deck). Long pieces run along the wall, the rest face the road.
WALL_PIECES = (
    (10, 'cable_tray_12', 10.0), (11.4, 'cable_tray_12', 10.0),
    (29, 'pipe_big_12', 8.0), (30.4, 'pipe_big_12', 8.0),
    (44, 'pipe_cluster_12', 9.0), (45.4, 'pipe_cluster_12', 9.0),
    (37, 'junction_box', 3.0),
    (70, 'wall_fan', 8.0),
    (98, 'pipe_cluster_12', 8.0), (99.4, 'pipe_cluster_12', 8.0),
)

# Cables hanging down the wall, by k.
DANGLES = (53, 56, 62, 82, 87, 89, 102)

# Sheared pipes that blow, at the road, as it comes: (k, over the deck).
STEAM = ((31, 3.0), (60, 2.5), (83, 3.0), (90, 3.0), (103, 3.0))

# Where it sparks: (k, where, over the deck). wall or kerb.
SPARKS = ((22, 'wall', 7.0), (55, 'kerb', 1.0), (61, 'kerb', 1.0), (80, 'kerb', 1.0), (85, 'kerb', 1.0), (88, 'wall', 5.0), (92, 'kerb', 1.0), (105, 'wall', 8.0))

# What moves, the stairwell's own pieces: (k, asset, from, to): metres of road either side of it its clip's scrubbed over. A debris_set falls into the void on the left.
MOVES = (
    (33, 'debris_set', -40.0, 30.0),
    (58, 'beam_swing', -38.0, -12.0),
    (83, 'debris_set', -45.0, 35.0),
    (87, 'shutter_slam', -36.0, -22.0),
    (93, 'beam_swing', -60.0, -18.0),
    (103, 'shutter_slam', -30.0, -18.0),
)
