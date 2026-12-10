"""The stairwell (art/core/ASSETS.md: moments 1 to 7), laid along art/core/road_sections.py, by the table's names: each piece's glb if it's
landed in art/out/assets, else its grey stand-in (art/core/blockout.py). So a re-run picks up whatever's arrived. Exports art/out/city5-stair.glb.

  blender --background --factory-startup --python art/core/stair.py        (STAIR_LEN, FLOOD_LEN, LAB_DOOR_S, HALL_X: road_sections.py)

The moving pieces aren't in the glb: they're empties, City5.Moving.<name>.<i>, each with the asset, its place and the stretch of road its
clip's scrubbed over. Shared meshes export as GPU instances. What differs from lap to lap is all in art/core/stair_plan.py.
"""
import math
import os
import sys

import bpy
from mathutils import Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import assetkit  # noqa: E402
import blockout as B  # noqa: E402
import road_sections as R  # noqa: E402
import stair_plan as PLAN  # noqa: E402

SLOPE_A = math.atan(R.SLOPE)
ROAD = None
STOPS = {}
EVENTS = []
MOVING = []
LAMPS = []         # (x, y, z, colour, power): for the stills only (the site paints its light in)
RED, GREEN, WHITE = (1.0, 0.1, 0.05), (0.25, 1.0, 0.35), (0.9, 1.0, 0.92)
SHOTS = {}


def build(kit):
    global ROAD
    ROAD = R.stair()
    return {}


def _p(k, A, Bc, z):
    x, y = R.canon_world(k, A, Bc)
    return (float(x), float(y), float(z))


def _level(z, drop):
    """B4 at the top, B12 at the foot."""
    return min(12, 4 + int(-z / (drop / 9.0)))


def _lamp(loc, col, power):
    LAMPS.append((loc[0], loc[1], loc[2], col, power))


def place(kit, _pieces):
    road = ROAD
    EVENTS.clear()
    MOVING.clear()
    LAMPS.clear()
    n, mo = road['n'], road['mo']
    deck = road['deck']
    drop = -deck
    p = lambda name: B.piece(kit, name)  # noqa: E731
    G = 'Stair'
    Y = R.canon_yaw

    # --- The long flight (moments 1, 2): out of the lab's door frame, straight on along the shaft's diagonal, over the void to the far landing.
    x0 = R.LIP_X
    for i in range(R.LONG_FLIGHTS):
        x = x0 + i * R.FLIGHT_RUN
        z = -i * R.FLIGHT_DROP
        p('stair_flight_12').put((x, 0, z), B.yaw(0.0), grp=G)
        for d in (1, -1):
            p('rail_12').put((x, d * R.RAIL_D, z), B.yaw(0.0), grp=G)
            # Red strips on the rails' kick plates, streaking past.
            for t in (3.0, 9.0):
                zs = z - t * R.SLOPE + 0.5
                rot = B.yaw(0.0, SLOPE_A) if d < 0 else B.yaw(math.pi, -SLOPE_A)
                p('light_red_strip').put((x + t, d * (R.RAIL_D + 0.02) if d < 0 else d * (R.RAIL_D - 0.02), zs), rot, grp=G)
                _lamp((x + t, d * 5.2, zs + 0.5), RED, 55)
        # The big pipes on the left, on down the flight, close over the rail.
        p('pipe_big_12').put((x, 7.4, z + 1.5), B.yaw(0.0, SLOPE_A), grp=G)
        p('pipe_big_12').put((x, 8.5, z + 3.1), B.yaw(0.0, SLOPE_A), grp=G)
    # The corridor's walls, from the door frame to where the shaft opens: pipes left, B4 and its window right.
    CW = 9.0
    cor_end = R.CX - (R.WALL * math.sqrt(2) - CW)     # the walls meet the shaft's, CW either side of its corner
    span = cor_end - (R.DOOR_S + 8.0)
    xm = (cor_end + R.DOOR_S + 8.0) / 2
    for zb in (-32.0, -16.0, 0.0, 16.0):
        p('stair_wall_panel').put((xm, -CW, zb), B.yaw(0.0), (span / 16.0, 1.0, 1.0), grp=G)
        p('stair_wall_panel').put((xm, CW, zb), B.yaw(math.pi), (span / 16.0, 1.0, 1.0), grp=G)
    B.stencil(kit, 4).put((cor_end - 1.8, -CW + 0.05, 5.6), B.yaw(0.0), grp=G)
    p('panel_green_data').put((cor_end - 2.2, -CW, 2.0), B.yaw(0.0), grp=G)
    p('junction_box').put((cor_end - 4.6, -CW, 1.6), B.yaw(0.0), grp=G)
    p('light_red_strip').put((cor_end - 6.0, -CW, 0.9), B.yaw(0.0), grp=G)
    _lamp((cor_end - 2.2, -CW + 1.2, 2.5), GREEN, 40)
    _lamp((cor_end - 5.5, -CW + 1, 1.4), RED, 60)
    p('pipe_cluster_12').put((cor_end, CW, 2.0), B.yaw(math.pi), grp=G)
    p('pipe_cluster_12').put((cor_end, CW, 5.4), B.yaw(math.pi), grp=G)
    # A big riser and its elbow, as in the image's left.
    for zb in (-8.0, 4.0):
        p('pipe_big_12').put((cor_end - 2.0, CW - 1.2, zb), B.yaw(0.0, -math.pi / 2), grp=G)
    p('pipe_elbow').put((cor_end - 2.0, CW - 1.2, 16.0), B.yaw(0.0, -math.pi / 2, 0.0), grp=G)
    _lamp((x0 + 4, 5.2, 3.0), RED, 260)
    _lamp((x0 + 22, 5.2, -5.0), RED, 200)

    # --- The shaft's walls: 3 panels a side (they overlap at the joins), stacked down to under the last landing. The corridor cuts the two near walls'
    # corner panels for its height.
    top = 16.0
    rows = []
    z = top
    while z > R.z_side(n) - 32.0:
        rows.append(z)
        z -= 16.0
    panels = _wall_panels(kit)
    for w in range(4):
        for zb in rows:
            for Bc in (-14.0, 0.0, 14.0):
                b = Bc
                if zb >= -16.0:
                    if w == 1 and Bc == -14.0:   # the south wall, by the corner the corridor's through
                        continue
                    if w == 2 and Bc == 14.0:
                        continue
                    if w == 1 and Bc == 0.0:
                        b = -1.3
                    if w == 2 and Bc == 0.0:
                        b = 1.3
                # The way out, through the wall ahead of the last side.
                z_out = R.z_side(n - 1) - R.FLIGHT_DROP
                if w == n % 4 and Bc == 14.0 and zb + 16.0 > z_out - 10.0 and zb < z_out + 12.0:
                    continue
                panels[_wall_of(zb)].put(_p(w, R.WALL, b, zb), B.yaw(Y(w, math.pi / 2)), grp=G)
    # Its lid.
    for A_ in (-14.0, 0.0, 14.0):
        for B_ in (-22.0, -8.0, 6.0):
            x, y = R.world(A_, B_)
            p('stair_wall_panel').put((float(x) , float(y), 32.0), B.yaw(R.YAW) @ B.yaw(0.0, 0.0, -math.pi / 2), grp=G)

    # --- Above the road, what the first shot looks across: the flights it never rides, the far corner's apex at the top of the frame.
    def dress_landing(k, z_):
        p('stair_landing').put(_p(k, R.SIDE_A, -R.SIDE_A, z_), B.yaw(Y(k)), grp=G)

    for k, zt in ((-1, 5.0), (0, 0.0)):
        p('stair_flight_12').put(_p(k, R.SIDE_A, R.VOID, zt), B.yaw(Y(k, -math.pi / 2)), grp=G)
        p('rail_12').put(_p(k, R.SIDE_A - R.RAIL_D, R.VOID, zt), B.yaw(Y(k, -math.pi / 2)), grp=G)
        dress_landing(k, zt - R.FLIGHT_DROP)
    p('stair_landing').put(_p(3, R.SIDE_A, R.SIDE_A, 5.0), B.yaw(Y(3)), grp=G)   # (the north-west one, at the top of that flight)
    # On the far walls either side of the apex: B5 as in the image, its door, its tube, its fan, its window.
    B.stencil(kit, 5).put(_p(3, R.WALL - 0.05, -6.0, -6.0), B.yaw(Y(3, math.pi / 2)), grp=G)
    B.stencil(kit, 5).put(_p(0, R.WALL - 0.05, 12.0, -6.0), B.yaw(Y(0, math.pi / 2)), grp=G)
    p('door_steel').put(_p(3, R.WALL, -13.0, 0.0), B.yaw(Y(3, math.pi / 2)), grp=G)
    p('wall_fan').put(_p(0, R.WALL, 16.0, 4.0), B.yaw(Y(0, math.pi / 2)), grp=G)
    p('panel_green_data').put(_p(3, R.WALL, -2.0, -2.5), B.yaw(Y(3, math.pi / 2)), grp=G)
    p('light_ceiling_tube').put(_p(3, R.WALL - 0.4, -13.0, 8.0), B.yaw(Y(3, math.pi / 2)) @ B.yaw(0.0, 0.0, math.pi / 2), grp=G)
    _lamp(_p(3, R.WALL - 3, -13.0, 7.0), WHITE, 500)
    _lamp(_p(3, R.WALL - 1.5, -2.0, -2.5), GREEN, 50)
    # (Red strips on those far walls, and the dressed flights' own, as the image's run round the ring.)
    for k, zt in ((-1, 5.0), (0, 0.0)):
        for b_ in (-4.0, 4.0):
            zs = zt - (R.VOID - b_) * R.SLOPE
            p('light_red_strip').put(_p(k, R.WALL, b_, zs + 3.0), B.yaw(Y(k, math.pi / 2), -SLOPE_A), grp=G)
            p('light_red_strip').put(_p(k, R.SIDE_A - R.RAIL_D + 0.03, b_, zs + 0.5), B.yaw(Y(k, -math.pi / 2), SLOPE_A), grp=G)
            _lamp(_p(k, R.WALL - 2.0, b_, zs + 3.0), RED, 160)

    # --- The ring: per side, its flight, rails, the landing it comes down on, and what stair_plan.py's row for it says.
    torn = mo['torn']
    p('stair_landing').put(_p(0, R.SIDE_A, R.SIDE_A, R.Z0), B.yaw(Y(0)), grp=G)
    # Moment 3: the ramp, mirrored to bank to its left (the asset banks right; here the wall's on the left, the void's on the right).
    p('stair_wall_ramp').put(_p(0, R.SIDE_A, R.RAMP_B, R.Z0), B.yaw(Y(0, -math.pi / 2)), (1.0, -1.0, 1.0), grp=G)
    B.stencil(kit, 5).put(_p(0, R.WALL - 0.05, -2.0, R.Z0 + 3.0), B.yaw(Y(0, math.pi / 2)), grp=G)
    _lamp(_p(0, R.WALL - 4.0, 2.0, R.Z0 + 5.0), RED, 500)
    strip = _strips(kit)
    pools = {c: B.pool(kit, c) for c in ('red', 'green', 'white', 'flick')}
    tube_flick = _variant(kit, p('light_ceiling_tube'), 'flick', {'City5Panel': _flicker('City5Panel', 'City5FlickPanel')})
    rubble = _rubble(kit)
    for k in range(n):
        row = {**PLAN.DEFAULT, **PLAN.SIDES.get(k, {})}
        zt = R.z_side(k)
        zf = zt - R.FLIGHT_DROP
        h = Y(k, -math.pi / 2)
        last = k == n - 1

        def on_steps(b_, zt=zt):
            """The steps' noses at b."""
            return zt - (R.VOID - b_) * R.SLOPE

        if k == torn:
            p('stair_flight_torn').put(_p(k, R.SIDE_A, R.VOID, zt), B.yaw(h), grp=G)
            # The landing's free edges, and the wrecked rail.
            # (Out over the gap on the void's side, clear of the line off the edge.)
            p('rail_bent').put(_p(k, R.SIDE_A - R.RAIL_D, R.VOID, zt), B.yaw(Y(k)), (1.0, -1.0, 1.0), grp=G)
        else:
            p('stair_flight_12').put(_p(k, R.SIDE_A, R.VOID, zt), B.yaw(h), grp=G)
            for d, kind in ((-1, row['right']), (1, row['left'])):
                a_ = R.SIDE_A + d * R.RAIL_D
                if kind == 'rail':
                    p('rail_12').put(_p(k, a_, R.VOID, zt), B.yaw(h), grp=G)
                elif kind in ('stub', 'bent'):
                    p('rail_12').put(_p(k, a_, R.VOID, zt), B.yaw(h), (0.34, 1.0, 1.0), grp=G)
                elif kind == 'foot':
                    p('rail_12').put(_p(k, a_, -2.0, on_steps(-2.0)), B.yaw(h), (0.34, 1.0, 1.0), grp=G)
                if kind == 'bent':
                    p('rail_bent').put(_p(k, a_, 2.0, on_steps(2.0)), B.yaw(Y(k)), (1.0, -1.0, 1.0), grp=G)
        p('stair_landing').put(_p(k, R.SIDE_A, -R.SIDE_A, zf), B.yaw(Y(k)), grp=G)
        if row['trim']:
            p('hazard_trim').put(_p(k, 8.0, -R.WALL + 1.2, zf), B.yaw(Y(k)), grp=G)
        # The rail round the landing's inner corner: the 2 m of edge a flight leaves free on each side.
        if not last and k + 1 != torn and row['corner']:
            p('rail_flat_16').put(_p(k, R.VOID, -R.VOID, zf), B.yaw(Y(k)), (2.1 / 16.0, 1.0, 1.0), grp=G)
            p('rail_flat_16').put(_p(k, R.VOID, -R.VOID, zf), B.yaw(h), (2.1 / 16.0, 1.0, 1.0), grp=G)

        # The left wall, down the flight.
        down = B.yaw(Y(k, math.pi / 2), -SLOPE_A)
        for what in row['pipes']:
            if what == 'cluster':
                p('pipe_cluster_12').put(_p(k, R.WALL, -R.VOID, zf + 1.9), down, grp=G)
            elif what == 'high':
                p('pipe_cluster_12').put(_p(k, R.WALL, -R.VOID, zf + 5.4), down, grp=G)
            elif what in ('big', 'bigs'):
                p('pipe_big_12').put(_p(k, R.WALL - 1.0, -R.VOID, zf + 2.4), down, grp=G)
                if what == 'bigs':
                    p('pipe_big_12').put(_p(k, R.WALL - 1.0, -R.VOID, zf + 4.2), down, grp=G)
            elif what == 'tray':
                p('cable_tray_12').put(_p(k, R.WALL, -R.VOID, zf + 5.0), down, grp=G)
            elif what == 'bundle':
                p('cable_bundle_12').put(_p(k, R.WALL - 0.5, -R.VOID, zf + 7.2), down, grp=G)
        # Strips: on the wall over the pipes, on each rail's kick. Lit, flickering or dead, as its row has them.
        where = (('wall', 3.0), ('wall', -3.0), ('left', 3.0), ('left', -3.0), ('right', 3.0), ('right', -3.0))
        for (side, b), state in zip(where, row['strips']):
            if state == '.' or (side != 'wall' and k == torn):
                continue
            kind = row[side] if side != 'wall' else 'rail'
            # (No rail there, no strip on it.)
            if kind == 'none' or (kind in ('stub', 'bent') and b < 0) or (kind == 'foot' and b > 0):
                continue
            zs = on_steps(b)
            if side == 'wall':
                strip[state].put(_p(k, R.WALL, b, zs + 4.0), B.yaw(Y(k, math.pi / 2), -SLOPE_A), grp=G)
            elif side == 'left':
                strip[state].put(_p(k, R.SIDE_A + R.RAIL_D - 0.03, b, zs + 0.3), B.yaw(Y(k, math.pi / 2), -SLOPE_A), grp=G)
            else:
                strip[state].put(_p(k, R.SIDE_A - R.RAIL_D + 0.03, b, zs + 0.3), B.yaw(h, SLOPE_A), grp=G)
            if state in 'of':
                _lamp(_p(k, R.WALL - 1.5 if side == 'wall' else R.SIDE_A, b, zs + 2.5), RED, 90 if state == 'o' else 40)
        # What's on the left wall, and on the wall ahead.
        for name, b, over in row['wall']:
            _on_wall(p, tube_flick, k, b, zf + over, name, road, G)
        for name, a_, over in row['end']:
            if name == 'light_ceiling_tube':
                p(name).put(_p(k, a_, -R.WALL + 0.4, zf + over), B.yaw(Y(k)) @ B.yaw(0.0, 0.0, math.pi / 2), grp=G)
                _lamp(_p(k, a_, -R.WALL + 3.0, zf + over - 1.0), WHITE, 300)
            else:
                p(name).put(_p(k, a_, -R.WALL, zf + over), B.yaw(Y(k)), grp=G)
        for b in row['dangle']:
            p('cable_bundle_12').put(_p(k, R.WALL - 0.7, b, on_steps(b) + 13.0), B.yaw(Y(k, math.pi / 2), math.radians(84.0)), grp=G)
        # The level's plate.
        lvl = _level(zf, drop)
        if row['plate']:
            at, c, over, size = row['plate']
            if at == 'end':
                B.stencil(kit, lvl).put(_p(k, c, -R.WALL + 0.05, zf + over), B.yaw(Y(k)), size, grp=G)
                _lamp(_p(k, c, -R.WALL + 3.0, zf + over + 0.8), WHITE, 60)
            else:
                B.stencil(kit, lvl).put(_p(k, R.WALL - 0.05, c, zf + over), B.yaw(Y(k, math.pi / 2)), size, grp=G)
                _lamp(_p(k, R.WALL - 3.0, c, zf + over + 0.8), WHITE, 60)
        # Overhead, on the road's edges, and across it.
        for side in row['over']:
            if side == 'wall':
                p('pipe_big_12').put(_p(k, R.SIDE_A + 3.5, R.VOID, zt + 7.0), B.yaw(h, SLOPE_A), grp=G)
            else:
                p('pipe_big_12').put(_p(k, R.SIDE_A - 6.8, R.VOID, zt + 1.6), B.yaw(h, SLOPE_A), grp=G)
        for b in row['beams']:
            p('stair_beam_low').put(_p(k, R.SIDE_A, b, on_steps(b) + 1.0 + 5.5 + 0.7), B.yaw(h), grp=G)
        if row['lbeam']:
            p('stair_beam_low').put(_p(k, R.SIDE_A, -R.VOID - 1.0, zf + 1.0 + 5.5 + 0.7), B.yaw(h), grp=G)
        # Light on the wet: a pool down the steps, or on the landing.
        for colour, where_, across, long_, wide in row['pools']:
            if where_ == 'flight':
                pools[colour].put(_p(k, R.SIDE_A + across, 0.0, on_steps(0.0) + 0.08), B.yaw(h, SLOPE_A), (long_, wide, 1.0), grp=G)
            else:
                pools[colour].put(_p(k, R.SIDE_A + across, -R.SIDE_A, zf + 0.05), B.yaw(h), (long_, wide, 1.0), grp=G)
        if row['rubble']:
            rubble.put(_p(k, R.WALL - 3.2, -R.WALL + 3.2, zf), B.yaw(Y(k, 0.7)), grp=G)

    # Sparks: stair_plan.py's, at their places.
    for k, a_, b, over in PLAN.SPARKS:
        if k >= n:
            continue
        at = _p(k, a_, b, R.z_side(k) - (R.VOID - b) * R.SLOPE + over)
        EVENTS.append({'kind': 'sparks', 's': round(R.s_of_side(road, k, b), 1), 'at': [round(v, 2) for v in at]})
    # What moves.
    for k, name, b, a_, b_ in PLAN.MOVES:
        # (The plan's for today's 26 sides; a stairwell of another length keeps what fits, its torn flight wherever road_sections.py puts it.)
        k = torn if name == 'flight_collapse' else k
        if k >= n:
            continue
        zt = R.z_side(k)
        h = Y(k, -math.pi / 2)
        if name == 'flight_collapse':
            MOVING.append({'name': name, 'loc': _p(k, R.SIDE_A, R.VOID, zt), 'yaw': h, 's': _s_window(road, k, a_, b_)})
        elif name == 'debris_set':
            at = (R.SIDE_A if k == torn else 6.0, 0.0, zt - 8.0)
            MOVING.append({'name': name, 'loc': _p(k, *at), 'yaw': h, 's': _s_window(road, k, a_, b_)})
        else:
            up = {'beam_swing': 13.0, 'shutter_slam': 12.5}[name]
            MOVING.append({'name': name, 'loc': _p(k, R.SIDE_A, b, zt - (R.VOID - b) * R.SLOPE + up), 'yaw': h, 's': _s_window(road, k, a_, b_)})
    # The air, by side, for the site's fog and fill.
    EVENTS.extend(_air(road))
    EVENTS.sort(key=lambda e: e['s'])

    # --- Moment 7: the way out. The last side's landing, on through the wall: flights between walls, under a lid, down into the water, into the tube.
    k = n - 1
    zt = R.z_side(k) - R.FLIGHT_DROP
    m = road['m_out']
    h = Y(k, -math.pi / 2)
    B0 = -R.WALL
    for i in range(m):
        Bc = B0 - i * R.FLIGHT_RUN
        zi = zt - i * R.FLIGHT_DROP
        p('stair_flight_12').put(_p(k, R.SIDE_A, Bc, zi), B.yaw(h), grp=G)
        for d in (1, -1):
            p('rail_12').put(_p(k, R.SIDE_A + d * R.RAIL_D, Bc, zi), B.yaw(h), grp=G)
        # Walls and lid, at the slope; green caged lamps, the glow growing.
        for d, face in ((1, math.pi), (-1, 0.0)):
            for up in (0.0, 8.0):
                p('stair_wall_panel').put(_p(k, R.SIDE_A + d * 8.0, Bc - 8.0, zi - 8.0 - up), B.yaw(h + face), grp=G)
            p('light_green_cage').put(_p(k, R.SIDE_A + d * 7.9, Bc - 6.0, zi + 1.0), B.yaw(h + face), grp=G)
            _lamp(_p(k, R.SIDE_A + d * 6.5, Bc - 6.0, zi + 1.0), GREEN, 160 + 90 * i)
        # (A panel laid flat: its 16 high runs across, from the right wall to the left, its face down.)
        p('stair_wall_panel').put(_p(k, R.SIDE_A - 8.0, Bc - 6.0, zi - 2.5 + 9.0), B.yaw(h, SLOPE_A) @ B.yaw(0.0, 0.0, -math.pi / 2), grp=G)
    # The tube's first rings, as the flood's (its own glb takes over at the join; black beyond them).
    xe, ye = road['end']
    he = road['heading_out']
    cs, sn = math.cos(he), math.sin(he)
    pts = []
    RINGS = 10
    for i in range(-2, RINGS):
        x, y = xe + cs * i * R.RING, ye + sn * i * R.RING
        p('tube_ring_8').put((x, y, deck), B.yaw(he), grp=G)
        pts.append((x, y, he))
    pts.append((xe + cs * RINGS * R.RING, ye + sn * RINGS * R.RING, he))
    half = math.sqrt(R.TUBE_R ** 2 - (R.TUBE_ZC - R.WATER_UP) ** 2) + 0.2
    B.water_ribbon(kit, 'City5.Water', pts, half, deck + R.WATER_UP, G)
    ex, ey = xe + cs * RINGS * R.RING, ye + sn * RINGS * R.RING
    nx, ny = -sn * 10, cs * 10
    B.card(kit, 'City5.Seal', [(ex + nx, ey + ny, deck - 5), (ex - nx, ey - ny, deck - 5), (ex - nx, ey - ny, deck + 16), (ex + nx, ey + ny, deck + 16)], kit.MAT['dark'], G)
    # The shaft's foot: its glow, what the fog goes green from.
    glow = bpy.data.materials.get('City5ShaftGlow') or kit.material('City5ShaftGlow', (0.05, 0.4, 0.15), 0.5, vcol=False, emission=(0.2, 1.0, 0.4), strength=1.3)
    w0, w1 = R.world(-R.WALL, -R.WALL), R.world(R.WALL, -R.WALL)
    w2, w3 = R.world(R.WALL, R.WALL), R.world(-R.WALL, R.WALL)
    zg = rows[-1] + 2.0
    B.card(kit, 'City5.ShaftGlow', [(float(w0[0]), float(w0[1]), zg), (float(w1[0]), float(w1[1]), zg), (float(w2[0]), float(w2[1]), zg), (float(w3[0]), float(w3[1]), zg)], glow, G)
    for i in range(8):
        LAMPS.append((R.CX, R.CY, zg + 8.0 + i * 16.0, GREEN, 900))

    # The stops, and what moves.
    STOPS.update({'lab_doors': {'s': R.LAB_STOP_S, 'doors_s': R.DOOR_S}})
    for i, mv in enumerate(MOVING):
        e = bpy.data.objects.new(f'City5.Moving.{mv["name"]}.{i}', None)
        bpy.context.scene.collection.objects.link(e)
        e.parent = kit.group(G)
        e.location = mv['loc']
        e.rotation_euler = (0, 0, mv['yaw'])
        e['asset'] = mv['name']
        e['s0'], e['s1'] = mv['s']
    SHOTS.update(_shots(road))


def _wall_of(zb):
    """Which lap's walls a row of panels, zb at its foot, stands beside."""
    if zb >= -16.0:
        return 'stained'
    k = (R.Z0 - (zb + 8.0)) / R.FLIGHT_DROP
    return PLAN.WALLS[min(max(int(k // 4), 0), len(PLAN.WALLS) - 1)]


def _variant(kit, base, suffix, remap):
    """A piece again with some of its materials swapped: by name, name to material. None of them there (a grey stand-in), the piece as it is."""
    return assetkit.variant(kit, base, suffix, {k: v for k, v in remap.items() if v is not None})


def _wall_panels(kit):
    p = B.piece(kit, 'stair_wall_panel')
    B.piece(kit, 'rail_12')    # (Brings the rust and the riveted steel in.)
    B.piece(kit, 'stair_flight_12')
    get = bpy.data.materials.get
    return {
        'stained': p,
        'wet': _variant(kit, p, 'wet', {'City5StainedConcrete': get('City5WetConcrete')}),
        'rust': _variant(kit, p, 'rust', {'City5StainedConcrete': get('City5SectionRust')}),
        'steel': _variant(kit, p, 'steel', {'City5StainedConcrete': get('City5RivetedSteel')}),
    }


def _flicker(name, new):
    """A lamp's material under a new name for the site to flicker (core-sections.tsx goes by `Flick`): the name keeps its ending, the site's glow."""
    return assetkit.copy_material(bpy.data.materials.get(name), new)


def _strips(kit):
    """The red strip three ways: lit, failing, dead."""
    s = B.piece(kit, 'light_red_strip')
    get = bpy.data.materials.get
    return {
        'o': s,
        'f': _variant(kit, s, 'flick', {'City5LampGlowRed': _flicker('City5LampGlowRed', 'City5FlickGlowRed'), 'City5LampHotRed': _flicker('City5LampHotRed', 'City5FlickHotRed')}),
        'x': _variant(kit, s, 'dead', {'City5LampGlowRed': assetkit.copy_material(get('City5LampGlowRed'), 'City5LampDeadGlow', 0.05), 'City5LampHotRed': assetkit.copy_material(get('City5LampHotRed'), 'City5LampDeadHot', 0.015)}),
    }


def _rubble(kit):
    """debris_set's chunks heaped in a corner, about 6 m across, standing on z 0."""
    whole = assetkit.use(kit, 'debris_set', lambda: B.piece(kit, 'stair_beam_low').parts[0][0])
    heap = ((0.0, 0.0, 0.9, 0.3), (2.6, 0.8, 0.5, 1.4), (-0.6, 2.4, 0.6, 2.5), (1.4, -2.0, 0.4, 4.0), (-2.4, -0.6, 0.45, 5.2))
    parts = []
    for (me, _l, name), (x, y, z, turn) in zip(whole.parts, heap):
        parts.append((me, Matrix.Translation((x, y, z)) @ Matrix.Rotation(turn, 4, 'Z') @ Matrix.Rotation(turn * 0.6, 4, 'X'), name))
    return assetkit.Piece(kit, 'stair_rubble', parts, whole.source)


def _on_wall(p, tube_flick, k, b, z, name, road, G):
    """One of a side's wall pieces, by its row in stair_plan.py, on the wall to its left."""
    Y = R.canon_yaw
    face = B.yaw(Y(k, math.pi / 2))
    tube = face @ B.yaw(0.0, 0.0, math.pi / 2)
    if name == 'light_ceiling_tube':
        p(name).put(_p(k, R.WALL - 0.4, b, z), tube, grp=G)
        _lamp(_p(k, R.WALL - 3, b, z - 1.0), WHITE, 300)
    elif name == 'light_ceiling_flick':
        tube_flick.put(_p(k, R.WALL - 0.4, b, z), tube, grp=G)
        _lamp(_p(k, R.WALL - 3, b, z - 1.0), WHITE, 120)
    elif name == 'pipe_broken':
        # A sheared pipe at the wall, its mouth across the road, that blows as the rider's on it.
        loc = _p(k, R.WALL - 0.2, b, z)
        p(name).put(loc, B.yaw(Y(k, math.pi)), grp=G)
        EVENTS.append({'kind': 'steam', 's': round(R.s_of_side(road, k, b, 3.5), 1), 'at': [round(v, 2) for v in loc], 'dir': round(Y(k, math.pi), 4)})
    elif name == 'pipe_valve':
        p(name).put(_p(k, R.WALL - 1.4, b, z), B.yaw(Y(k, -math.pi / 2)), grp=G)
    elif name == 'light_beacon_red':
        p(name).put(_p(k, R.WALL - 0.05, b, z), face @ B.yaw(0.0, 0.0, -math.pi / 2), grp=G)
        _lamp(_p(k, R.WALL - 3.0, b, z), RED, 200)
    elif name == 'light_green_cage':
        p(name).put(_p(k, R.WALL, b, z), face, grp=G)
        _lamp(_p(k, R.WALL - 2.0, b, z), GREEN, 160)
    elif name == 'panel_green_data':
        p(name).put(_p(k, R.WALL, b, z), face, grp=G)
        _lamp(_p(k, R.WALL - 2.0, b, z), GREEN, 80)
    else:
        p(name).put(_p(k, R.WALL, b, z), face, grp=G)


def _air(road):
    """stair_plan.py's AIR with each knot's place on the road. The site blends between them (lib/sections.ts stairAir)."""
    out = []
    n = road['n']
    for side, haze, near, far, light, fill, env in PLAN.AIR:
        k = min(int(side), n - 2)
        s0, s1 = R.s_of_side(road, k), R.s_of_side(road, k + 1)
        out.append({'kind': 'air', 's': round(s0 + (s1 - s0) * (side - k), 1), 'haze': haze, 'near': near, 'far': far, 'light': light, 'fill': fill, 'env': env})
    return out


def _s_window(road, k, a, b):
    s = R.s_of_side(road, k)
    return [round(s + a, 1), round(s + b, 1)]


def _shots(road):
    mo, n = road['mo'], road['n']
    air = road['air'][0]
    s_hug = R.s_of_side(road, mo['hug'], -R.SIDE_A + 0.0, -4.9)
    shots = {
        'm1': {'s': R.LIP_X - R.DOOR_S - 0.4, 'level': True, 'title': '1 doors open, the top of the long flight'},
        'm2': {'s': 36.0, 'title': '2 down the steps, pipes on the left'},
        'm3': {'s': 80.0, 'title': '3 on the wall, past B5'},
        'm4': {'s': R.s_of_side(road, mo['hug']) - 2.0, 'title': '4 by the rail round a landing'},
        'm5a': {'s': air[0] - 3.0, 'title': '5 the torn flight, the gap ahead'},
        'm5b': {'s': air[0] + 8.0, 'title': '5 over the gap'},
        'm6': {'s': R.s_of_side(road, mo['tight'] + 3, 4.0), 'title': '6 tighter: beams, pipes, steam'},
        'm7': {'s': road['length'] - 58.0, 'title': '7 fog, the glow, the last flight'},
        'm7b': {'s': road['length'] - 14.0, 'title': '7 into the black water'},
    }
    # One a level, the same spot on a flight: what differs lap by lap.
    for k_ in (2, 6, 9, 11, 14, 17, 21, 24):
        shots[f'k{k_}'] = {'s': R.s_of_side(road, k_, 4.0), 'title': f'side {k_}, near the top of its flight'}
    _ = s_hug, n
    return shots


def payload(s0=R.DOOR_S):
    road = ROAD
    pay = R.payload(road, s0)
    pay['events'] = [dict(e, s=round(e['s'] + s0, 1)) for e in EVENTS]
    pay['moments'] = road['mo']
    return pay


def export(kit, path):
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    for o in kit.root.children_recursive:
        o.select_set(True)
    kit.root.select_set(True)
    bpy.ops.export_scene.gltf(filepath=path, export_format='GLB', use_selection=True, export_apply=True,
                              export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=7,
                              export_draco_position_quantization=14, export_draco_normal_quantization=8,
                              export_draco_texcoord_quantization=10, export_draco_color_quantization=8,
                              export_vertex_color='ACTIVE', export_image_format='AUTO', export_image_quality=80,
                              export_gpu_instances=True, export_yup=True, export_cameras=False, export_lights=False, export_extras=True)


def road_empty(kit, pay):
    e = bpy.data.objects.new('City5.RoadPath', None)
    bpy.context.scene.collection.objects.link(e)
    e.parent = kit.root
    for k, v in pay.items():
        e[k] = v


def report(kit, name, path):
    meshes = [o for o in kit.root.children_recursive if o.type == 'MESH']
    uniq = {o.data.name: o.data for o in meshes}
    cs = assetkit.counts()
    grey = sorted(k for k, v in cs.items() if v['source'] == 'blockout')
    print(name.upper(), 'objects', len(meshes), 'unique', len(uniq), 'tris drawn', sum(kit.tris(o.data) for o in meshes), 'tris unique', sum(kit.tris(m) for m in uniq.values()),
          'glb', os.path.getsize(path) if os.path.exists(path) else None)
    print('still grey:', grey)
    print('placements:', {k: v['n'] for k, v in sorted(cs.items())})


def main():
    import kit
    kit.begin()
    place(kit, build(kit))
    road_empty(kit, payload())
    out = os.path.join(kit.ROOT_DIR, 'art', 'out', 'city5-stair.glb')
    export(kit, out)
    report(kit, 'stair', out)


if __name__ == '__main__':
    main()
