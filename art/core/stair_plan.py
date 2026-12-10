"""What each lap of the stairwell is, so it reads as going down through different places, not round the same one six times. art/core/stair.py builds from this; the road's own line (road_sections.py) doesn't change.

A lap's a level, four sides. Its character is in AIR (what the site's fog and fill do, by side), WALLS (what the shaft's walls are) and SIDES (one row a side: its rails, lamps, pipes, what's on its walls).

  B5    0-3    As built: the concept's look, tidy, red strips, windows. The first shot.
  B6    4-7    The plant floor: thin cold air, white tube light, pipes everywhere, windows. The first shutter.
  B7    8-11   The break: red air, flickering strips, rails gone and bent, rubble, the torn flight.
  B8    12-15  The blackout: near black, the strips dead, a green window, one failing tube, a beacon. A long quiet, ended by a beam out of the dark.
  B9    16-19  The crush: pale steam, riveted walls, every lamp hard on, beams and pipes on your head.
  B10   20-23  The drowned level: green air, green cages for red strips, cables down, slime, rails going.
  B11   24-25  Into the fog and the water, as built.

A row's fields (anything left out is DEFAULT's):
  strips  one letter per strip, in the order wall top, wall foot, left rail top, left rail foot, right rail top, right rail foot: o lit, f flickers, x dead, . none
  left, right  the rails, wall's side and void's side: rail, none, stub (only its top third), foot (only its last third), bent (the void's side only: stub and a wrecked rail hanging out)
  pipes   along the left wall, down the flight: cluster, high (a cluster higher up), big, bigs, tray, bundle
  over    over the road's edges: wall (a big pipe, wall's side), void (a big pipe, void's side)
  beams   low beams across the flight, by b (+6 is the top of the flight, -6 its foot)
  lbeam   a low beam over the way off its landing
  wall    on the left wall: (piece, b, metres over the landing)
  end     on the wall the flight runs at: (piece, a, metres over the landing)
  plate   the level's stencil: ('end', a, over, scale) or ('wall', b, over, scale)
  pools   light on the wet steps and landing: (colour, where, across, long, wide). where is flight or landing; across is metres left of the flight's centre (+ the wall's side)
  trim    the landing's hazard strip
  corner  the rail round the landing's inner corner
  rubble  broken concrete piled in the landing's outer corner
  dangle  cables hanging down the left wall, at these b
"""

# The air: (side, its colour, fog from, fog to, the fill light's colour, how much of it, how much of the core's green reflection). Between two knots it blends; the road's own `fog` still thickens the last of it.
BASE = ('#0d4021', 18, 170, '#cfead2', 1.0, 1.0)
PLANT = ('#2a4c46', 26, 210, '#e8f6f2', 2.8, 0.35)
BREAK = ('#2c0a06', 14, 125, '#ff4630', 1.6, 0.1)
BLACK = ('#030a07', 9, 90, '#7a9a85', 0.45, 0.14)
CRUSH = ('#6a8a78', 3, 58, '#e6efe4', 2.0, 0.2)
DROWN = ('#06572a', 9, 112, '#58ff88', 1.2, 1.3)
AIR = (
    (0.0, *BASE),
    (3.7, *BASE),
    (4.5, *PLANT),
    (7.3, *PLANT),
    (8.2, *BREAK),
    (11.5, *BREAK),
    (12.2, *BLACK),
    (15.3, *BLACK),
    (16.0, *CRUSH),
    (19.5, *CRUSH),
    (20.2, *DROWN),
    (24.0, *DROWN),
    (25.0, *BASE),
)

# The shaft's walls, by lap: stained is the asset's own; the rest are the same panel in another of the kit's surfaces.
WALLS = ('stained', 'wet', 'rust', 'stained', 'steel', 'stained', 'stained')

DEFAULT = dict(strips='oooooo', left='rail', right='rail', pipes=('cluster',), over=(), beams=(), lbeam=False, wall=(), end=(), plate=None, pools=(), trim=True, corner=True, rubble=False, dangle=())

SIDES = {
    # --- B5: as built.
    0: dict(strips='..oooo', left='none', pipes=(), plate=('end', 15.0, 5.2, 1.0)),
    1: dict(wall=(('panel_green_data', -13.0, 2.4), ('junction_box', -9.5, 2.0)), pools=(('red', 'flight', 3.0, 9.0, 4.5),)),
    2: dict(wall=(('wall_fan', -14.0, 5.0),), plate=('end', 15.0, 5.2, 1.0), pools=(('red', 'landing', -1.0, 8.0, 5.0),)),
    3: dict(wall=(('door_steel', -14.0, 0.0), ('light_ceiling_tube', -14.0, 8.0)), pools=(('white', 'landing', 3.0, 9.0, 6.0),)),
    # --- B6: the plant floor. Cold tube light, pipes, windows; hardly a strip.
    4: dict(strips='oo..xx', pipes=('bigs',), plate=('wall', -2.0, 5.5, 1.5), wall=(('pipe_valve', 3.0, 4.2),), pools=(('white', 'flight', -1.0, 7.0, 5.0),), trim=False),
    5: dict(strips='xxxxoo', wall=(('panel_green_data', -13.0, 2.4), ('panel_green_data', -9.6, 2.4), ('junction_box', -6.8, 2.0), ('light_ceiling_tube', -11.0, 8.0)), pools=(('white', 'landing', 3.0, 11.0, 7.0),)),
    6: dict(strips='..xx..', pipes=('cluster', 'tray'), wall=(('wall_fan', -14.0, 6.0), ('wall_ladder', -9.0, 0.0)), end=(('door_steel', 12.0, 0.0), ('light_ceiling_tube', 12.0, 8.0)), pools=(('white', 'landing', -3.0, 8.0, 6.0),), plate=('end', 18.5, 8.0, 1.2)),
    7: dict(strips='ox....', pipes=('high', 'big'), wall=(('pipe_valve', -2.0, 7.0), ('light_ceiling_tube', 1.0, 11.0)), pools=(('white', 'flight', 2.5, 6.0, 5.0),)),
    # --- B7: the break. Red air, strips going, the rails coming off.
    8: dict(strips='fo..xf', right='stub', plate=('end', 12.0, 3.5, 1.3), wall=(('pipe_broken', 1.0, 5.5), ('light_beacon_red', -9.0, 4.0)), rubble=True, pools=(('red', 'flight', -1.5, 10.0, 6.0),), corner=False),
    9: dict(strips='ffxxfx', right='foot', pipes=('high',), wall=(('junction_box', -2.0, 7.2), ('light_beacon_red', -12.0, 3.0)), pools=(('red', 'landing', 0.0, 10.0, 6.0),), trim=False),
    10: dict(strips='ox....', pipes=(), plate=('wall', -12.0, 4.5, 1.6), pools=(('red', 'landing', 2.0, 9.0, 5.0),)),
    11: dict(strips='xfxx..', right='bent', left='foot', pipes=('bundle',), rubble=True, wall=(('junction_box', 2.5, 7.8),), dangle=(-3.0,), pools=(('red', 'flight', 3.0, 7.0, 3.5),), corner=False, trim=False),
    # --- B8: the blackout. Dead strips, near black, then a window, then one failing tube, then a beacon and a beam.
    12: dict(strips='fxxxxx', pipes=('cluster',), plate=('end', 15.0, 5.2, 1.0), trim=False),
    13: dict(strips='xxxxxx', pipes=(), wall=(('light_ceiling_flick', -3.0, 9.5),), pools=(('flick', 'flight', 3.0, 9.0, 6.0),), trim=False),
    14: dict(strips='xx....', right='none', pipes=(), wall=(('panel_green_data', -13.0, 2.4), ('panel_green_data', -13.0, 6.4)), pools=(('green', 'landing', 3.0, 8.0, 5.0),), trim=False, corner=False),
    15: dict(strips='xxxxfx', pipes=('cluster',), wall=(('light_beacon_red', 2.0, 7.6),), pools=(('red', 'flight', 1.0, 8.0, 5.0),), trim=False),
    # --- B9: the crush. Everything on, everything low, steam.
    16: dict(wall=(('pipe_broken', 1.0, 5.5), ('light_beacon_red', -9.0, 5.0)), pipes=('high', 'tray'), over=('wall', 'void'), beams=(3.2, -2.8), lbeam=True, plate=('end', 12.0, 6.0, 1.0), pools=(('red', 'flight', 0.0, 9.0, 6.0),)),
    17: dict(strips='ooxo.o', wall=(('pipe_broken', -2.0, 4.7), ('pipe_valve', -9.0, 7.0)), pipes=('bigs',), over=('void',), lbeam=True),
    18: dict(strips='oooofo', pipes=('cluster', 'tray'), over=('wall',), wall=(('light_beacon_red', -11.0, 4.0),), plate=('wall', -9.0, 8.0, 1.2), pools=(('red', 'landing', 1.0, 9.0, 5.0),)),
    19: dict(strips='ffoofo', pipes=('high',), wall=(('pipe_broken', 1.0, 5.5), ('pipe_valve', -13.0, 7.0)), lbeam=True),
    # --- B10: the drowned level. Green for red, cables down, the rails going, not much overhead.
    20: dict(strips='xx.x..', right='foot', pipes=('bundle',), wall=(('light_green_cage', 3.0, 8.0), ('light_green_cage', -3.0, 5.0)), dangle=(0.5, -9.0), plate=('end', 17.0, 3.2, 1.3), pools=(('green', 'flight', 3.0, 10.0, 5.0),), trim=False),
    21: dict(strips='xxxx..', left='none', pipes=('tray',), wall=(('pipe_broken', -3.0, 4.3), ('light_green_cage', -12.0, 5.0)), beams=(-1.0,), pools=(('green', 'landing', 2.0, 9.0, 6.0),), trim=False),
    22: dict(strips='f.....', right='stub', pipes=(), wall=(('door_steel', -14.0, 0.0), ('light_ceiling_flick', -14.0, 8.0)), dangle=(3.0,), pools=(('flick', 'landing', 3.0, 8.0, 5.0),), plate=('wall', 1.0, 8.5, 1.2), corner=False),
    23: dict(strips='xoxx..', right='foot', pipes=('cluster',), wall=(('light_green_cage', 2.0, 8.0),), pools=(('green', 'flight', 1.0, 8.0, 5.0),)),
    # --- B11: on down, as built.
    24: dict(strips='oo.x.o', pipes=('bigs',), plate=('end', 15.0, 5.2, 1.0), beams=(2.5,), wall=(('light_green_cage', -11.0, 5.0),)),
    25: dict(strips='xo.o.o', pipes=()),
}

# Sheared pipes that blow: (side, b). Matches the pipe_broken rows above.
STEAM = ((8, 1.0), (16, 1.0), (17, -2.0), (19, 1.0), (21, -3.0))

# Where it sparks: (side, a, b, over the steps at b).
SPARKS = ((8, 19.0, -1.0, 6.5), (9, 20.5, -2.0, 6.5), (11, 12.0, 4.0, 3.0), (11, 20.5, 2.5, 7.0), (15, 20.5, 2.0, 7.0), (18, 12.0, -2.0, 7.0), (19, 18.0, 4.0, 8.0), (22, 20.0, 3.0, 6.5))

# What moves, in the order it's met: (side, asset, b, from, to). from and to are metres of road around the flight's middle over which its clip's scrubbed: the smaller the span, the more sudden.
# The road's turning all the way, so a piece is only in frame, up and to the right, from about 30 m short of it to about 14: what it does has to happen then.
# debris_set falls over the void's edge, except with the torn flight.
MOVES = (
    (3, 'debris_set', 0.0, -45.0, 25.0),
    (7, 'shutter_slam', 0.0, -32.0, -18.0),
    (10, 'flight_collapse', None, -70.0, -8.0),
    (10, 'debris_set', 0.0, -50.0, 40.0),
    (12, 'debris_set', 0.0, -32.0, 34.0),
    (15, 'beam_swing', 0.0, -30.0, -14.0),
    (17, 'beam_swing', 2.0, -58.0, -24.0),
    (18, 'shutter_slam', 0.0, -30.0, -16.0),
    (19, 'beam_swing', 0.0, -46.0, -16.0),
    (22, 'shutter_slam', 0.0, -26.0, -14.0),
    (23, 'beam_swing', 2.5, -36.0, -12.0),
)
