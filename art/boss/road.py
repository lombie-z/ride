"""The final boss's roads (art/boss/ASSETS.md, SITE.md). Numpy only: runs in Blender or plain python3
(python3 art/boss/road.py checks every join and clearance, prints the summary, writes art/out/boss-road.json).

Two things:

1. run_in(): the alarm run, from the bike's spot in the core's plaza to the ring. One line in the core's RoadPath format, as art/core/road_sections.py:
   `points` [x, y] every `step` 2 m along the ride's own 3D line, `length`, `width`, and per point `heights`, `roll`, `surface`, `fog`, plus `s0` where it
   starts on the (spliced) core's road, `air`, `events`, `stop`. It's in the core's frame, sunk as the hall and chamber are on the site, so the join's exact.

2. The ring as a graph, since the player isn't on one line any more. Everything on it is an arc with its own `s`:
     lane    L1.in L1.out L2.in L2.out L3.in L3.out: closed circles. theta 0 at +X, anticlockwise from above (the plan's legend, and concept-boss-ride: altar
             on the left), s = r * theta. So theta is the one number that says who's ahead of whom across lanes and levels.
     ramp    one way, in the direction of travel: from a lane at theta0 to the next level's lane, sampled every 2 m as RoadPath.
     gantry  boss only: L1's inner lane to the altar and back.
     wall    boss only (stage two): a lane on a wall's face, roll -90.
   A split is where the player can leave a level: the lanes it leaves from, the ramps on offer, and `decide`, the s after which the choice is locked.

The model (SITE.md): the fight's state is (arc, s). ride.drive.s stays what it is everywhere else, the one odometer: speed, blur, sound and the camera read it as
ever. lay() is how the two meet: from (arc, s) and the choices so far it lays the next few hundred metres of graph as one RoadPath, so the site can keep a rolling
Path under ride.drive.s and nothing else has to know. Choosing a ramp re-lays from the split on. The boss has his own (arc, s) on the same graph.

Numbers are local to the ring (z 0 on L1's deck, centred on the ring's axis) until WORLD says where it stands.
"""
import json
import math
import os
import struct

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
STEP = 2.0
ROAD_W = 11.8                # kit.ROAD_W: one lane
LANE = ROAD_W / 2            # a lane's centre, off a level's centreline
GRAVITY = 24.0               # lib/ride.ts JUMP.gravity

# --- Speeds (m/s), what the leans and leaps are worked out for; SITE.md has what they mean. ------------------------------------------------------------
SPEED = {'run': 38.0, 'ring': 44.0, 'ramp': 36.0, 'chase': 72.0, 'shrine': 46.0, 'copy': 58.0, 'spider': 30.0}
LEAN_RING = math.radians(7)  # what the camera takes of a lane's lean: the images' horizons are near level, and a whole fight at the 25 the tunnel's bends get would keep the altar out of frame
LEAN_RAMP = math.radians(12)
LEAN_MAX = math.radians(15)  # the spiral's: concept-boss-alarm-run's horizon

# --- The ring's fixed sizes (ASSETS.md) ----------------------------------------------------------------------------------------------------------------
LEVELS = {1: {'R': 140.0, 'z': 0.0}, 2: {'R': 178.0, 'z': 30.0}, 3: {'R': 216.0, 'z': 60.0}}
GAP_M = 38.0 - 2 * ROAD_W    # 14.4: the open slot between two levels' decks, the ramp's width and rails with 1 m to spare
PIT_R = 122.0                # the pit's rim: 6 m of lit shelf inside L1's inner edge, as the plan draws it
FLOOR_Z = -40.0              # the pit's floor, under all three rings
WALL_R = 232.0               # the road-side face of the wall over L3: 4 m of shelf past the road's edge, then statues right beside you, as concept-boss-ride
NICHE_R = 252.0              # the back of the wall's niches
SHELL_R = 285.0              # the buttresses' outside: 570 m across
SPRING_Z = 120.0             # where the dome springs: 60 m over L3, statues 48 and windows 48 tall, as big beside the road as concept-boss-ride has them
DOME_Z = 190.0               # the crown, over L1's deck
OCULUS_R = 28.0
ALTAR_TOP = 160.0            # the spire's tip, over L1's deck (200 m from the pit's floor)
ALTAR_BASE_R, ALTAR_BODY_R = 42.0, 22.0
RISER = {1: LEVELS[2]['R'] - ROAD_W - 0.6, 2: LEVELS[3]['R'] - ROAD_W - 0.6}   # the server-lit wall from a level's back up to the next level's deck: its face's radius, by the lower level
BAYS = 64                    # the wall over L3: statue, servers, window, servers, 16 times, as the plan
PORTAL_BAYS = (43, 44, 45)   # the three bays the run-in comes through, 241.9 to 258.75 degrees: it crosses the wall's depth at 17 degrees
DOME_RIBS = 24
DECK_SEGS = 48
DEG = math.pi / 180


def lane_r(level, lane):
    return LEVELS[level]['R'] + (LANE if lane == 'out' else -LANE)


def wrap(a):
    return a % (2 * math.pi)


# --- Ramps -----------------------------------------------------------------------------------------------------------------------------------------------
# The plan's five places, measured off concept-boss-plan (its crease over L2 says each joins all three), one of two kinds. At an `ends` place, L1's outer lane
# can climb to L2's inner and L3's inner lane can come down to L2's outer. At a `mid` place, L2's outer lane can climb to L3's inner and L2's inner can come down to L1's
# outer. Both arrive on L2 or leave it, so L2 is the hub, and a split on it is the three-way the follow shows.
PLACES = [(35.0, 'ends'), (145.0, 'mid'), (218.0, 'ends'), (270.0, 'mid'), (322.0, 'ends')]
RAMP_ARC = 46.0              # degrees each runs over, centred on its place: the most that fits 270 between 218 and 322 (52 apart)
SHIFT = 0.21                 # the share of it level at each end, before it starts to climb and after it's done
ACROSS = 0.36                # the share of it each end's move across the deck takes: it's well out over the slot by the time it lifts (at SHIFT), and R 35 at its tightest
_KINDS = {
    # name: (from level, from lane, to level, to lane)
    'up12': (1, 'out', 2, 'in'),
    'up23': (2, 'out', 3, 'in'),
    'down21': (2, 'in', 1, 'out'),
    'down32': (3, 'in', 2, 'out'),
}
_AT_PLACE = {'ends': ('up12', 'down32'), 'mid': ('up23', 'down21')}


def _ease(t):
    t = np.clip(t, 0.0, 1.0)
    return t * t * t * (t * (6 * t - 15) + 10)


def _rise(t, a=SHIFT, blend=0.22):
    """0 to 1 over a..1-a: straight in the middle, eased over `blend` of it at each end (peak slope only 1/(1-blend) the mean)."""
    u = np.clip((t - a) / (1 - 2 * a), 0.0, 1.0)
    b = blend
    k = 1.0 / (1.0 - b)
    return np.where(u < b, k * u * u / (2 * b), np.where(u > 1 - b, 1 - k * (1 - u) ** 2 / (2 * b), k * (u - b / 2)))


def ramp_samples(kind, theta0=0.0):
    """One ramp, from its lane at theta0 (radians), over RAMP_ARC. In the slot between the decks while it climbs, so it never pokes through either or sits over a lane."""
    l0, la, l1, lb = _KINDS[kind]
    r0, r1 = lane_r(l0, la), lane_r(l1, lb)
    z0, z1 = LEVELS[l0]['z'], LEVELS[l1]['z']
    # The slot it climbs in: between the lower level's outer edge and the upper's inner.
    lo = min(l0, l1)
    rmid = LEVELS[lo]['R'] + ROAD_W + GAP_M / 2
    t = np.linspace(0.0, 1.0, 1200)
    across0 = _ease(t / ACROSS)
    across1 = _ease((t - (1 - ACROSS)) / ACROSS)
    r = r0 + (rmid - r0) * across0 + (r1 - rmid) * across1
    z = z0 + (z1 - z0) * _rise(t)
    th = theta0 + t * RAMP_ARC * DEG
    x, y = r * np.cos(th), r * np.sin(th)
    d = np.sqrt(np.diff(x) ** 2 + np.diff(y) ** 2 + np.diff(z) ** 2)
    s = np.concatenate([[0.0], np.cumsum(d)])
    n = int(round(s[-1] / STEP))
    si = np.linspace(0.0, s[-1], n + 1)
    out = {k: np.interp(si, s, v) for k, v in (('x', x), ('y', y), ('z', z), ('r', r), ('th', th))}
    out['length'] = float(s[-1])
    out['fx'] = si
    head = np.unwrap(np.arctan2(np.gradient(out['y']), np.gradient(out['x'])))
    plan = np.maximum(np.hypot(np.gradient(out['x']), np.gradient(out['y'])), 1e-3)
    kappa = np.gradient(head) / plan
    out['roll'] = -np.clip(np.arctan(SPEED['ring'] ** 2 * kappa / 9.8), -LEAN_RAMP, LEAN_RAMP)
    out['surface'] = np.zeros(n + 1, int)
    return out


# --- The graph ------------------------------------------------------------------------------------------------------------------------------------------
class Arc:
    def __init__(self, id_, kind, length, closed=False, boss=False, **more):
        self.id, self.kind, self.length, self.closed, self.boss = id_, kind, length, closed, boss
        self.__dict__.update(more)


def _lean(r, v):
    return -min(LEAN_RING, math.atan(v * v / (9.8 * r)))


def build_graph():
    arcs, splits = {}, []
    for lv, d in LEVELS.items():
        for la in ('in', 'out'):
            r = lane_r(lv, la)
            arcs[f'L{lv}.{la}'] = Arc(f'L{lv}.{la}', 'lane', 2 * math.pi * r, closed=True, level=lv, lane=la, r=r, z=d['z'], roll=_lean(r, SPEED['ring']))
    for i, (deg, typ) in enumerate(PLACES):
        th0 = wrap((deg - RAMP_ARC / 2) * DEG)
        options = {}
        for kind in _AT_PLACE[typ]:
            l0, la, l1, lb = _KINDS[kind]
            sam = ramp_samples(kind, th0)
            rid = f'ramp.{i}.{kind}'
            frm, to = f'L{l0}.{la}', f'L{l1}.{lb}'
            th1 = wrap(th0 + RAMP_ARC * DEG)
            arcs[rid] = Arc(rid, 'ramp', sam['length'], sam=sam, kind_name=kind, place=i, frm=frm, frm_s=lane_r(l0, la) * th0, to=to, to_s=lane_r(l1, lb) * th1, level=l0, to_level=l1)
            options.setdefault(l0, []).append({'lane': frm, 's': lane_r(l0, la) * th0, 'ramp': rid, 'to': to, 'to_s': lane_r(l1, lb) * th1})
        for lv, opts in options.items():
            splits.append({'id': f'split.{i}.L{lv}', 'place': i, 'kind': typ, 'theta': th0, 'level': lv, 'options': opts,
                           # (Where the pointer's fork shows, and where it's locked: 6 s and 2 s short, at the ring's cruise.)
                           'show': 8.0 * SPEED['ring'], 'decide': 2.0 * SPEED['ring']})
    # Stage two: on the wall beside each level, boss only. L3's is the wall itself, the others the server walls.
    for lv in (1, 2, 3):
        r = RISER.get(lv, WALL_R) - 0.2
        z = LEVELS[lv]['z'] + 9.0
        arcs[f'wall.L{lv}'] = Arc(f'wall.L{lv}', 'wall', 2 * math.pi * r, closed=True, boss=True, level=lv, r=r, z=z, roll=-math.pi / 2)
    # To the altar: the plan's four straight gantries, from L1's inner lane to the altar's platform. He pivots on his tracks to take one (he's the only thing that can).
    for name, deg in (('E', 0.0), ('N', 90.0), ('W', 180.0), ('S', 270.0)):
        th = deg * DEG
        r0, r1 = lane_r(1, 'in'), ALTAR_BASE_R + 6.0
        arcs[f'gantry.{name}'] = Arc(f'gantry.{name}', 'gantry', r0 - r1, boss=True, theta=th, r0=r0, r1=r1, z=0.0, frm='L1.in', frm_s=r0 * th)
    return arcs, splits


ARCS, SPLITS = build_graph()


def arc_at(arc, s):
    """(x, y, z, heading of plan travel, roll, slope) on an arc, ring-local. Closed lanes wrap."""
    if isinstance(arc, str):
        arc = ARCS[arc]
    if arc.kind in ('lane', 'wall'):
        th = (s / arc.r) % (2 * math.pi)
        return arc.r * math.cos(th), arc.r * math.sin(th), arc.z, th + math.pi / 2, arc.roll, 0.0
    if arc.kind == 'gantry':
        r = arc.r0 + (arc.r1 - arc.r0) * s / arc.length
        return r * math.cos(arc.theta), r * math.sin(arc.theta), arc.z, arc.theta + math.pi, 0.0, 0.0
    sam = arc.sam
    g = lambda v, q: float(np.interp(q, sam['fx'], sam[v]))  # noqa: E731
    a, b = s - 2.0, s + 2.0
    xa, ya, za, xb, yb, zb = g('x', a), g('y', a), g('z', a), g('x', b), g('y', b), g('z', b)
    return g('x', s), g('y', s), g('z', s), math.atan2(yb - ya, xb - xa), g('roll', s), math.atan2(zb - za, max(math.hypot(xb - xa, yb - ya), 1e-3))


def lay(arc, s, length, choices=None):
    """The next `length` m of graph from (arc, s) as one line in RoadPath's samples: what goes under ride.drive.s on the site. `choices`: {split id: ramp id}; else stays."""
    choices = choices or {}
    out = {'x': [], 'y': [], 'z': [], 'roll': [], 'arc': [], 's': []}
    cur = ARCS[arc]
    done = 0.0
    while done <= length:
        x, y, z, _h, r, _sl = arc_at(cur, s)
        for k, v in (('x', x), ('y', y), ('z', z), ('roll', r), ('arc', cur.id), ('s', s)):
            out[k].append(v)
        ns = s + STEP
        if cur.kind == 'lane':
            nxt = None
            for sp in SPLITS:
                if sp['id'] not in choices:
                    continue
                for o in sp['options']:
                    if o['lane'] == cur.id and o['ramp'] == choices[sp['id']] and _crossed(cur, s, ns, o['s']):
                        nxt = o
            if nxt:
                over = _ahead(cur, s, nxt['s'])
                cur = ARCS[nxt['ramp']]
                ns = STEP - over
        elif cur.kind == 'ramp' and ns >= cur.length:
            over = ns - cur.length
            ns = cur.to_s + over
            cur = ARCS[cur.to]
        s = ns
        done += STEP
    return {k: (np.array(v) if k != 'arc' else v) for k, v in out.items()}


def _ahead(arc, s, target):
    return (target - s) % arc.length


def _crossed(arc, s0, s1, target):
    return _ahead(arc, s0, target) < (s1 - s0)


# --- Phase three: one level left ---------------------------------------------------------------------------------------------------------------------------
SURVIVOR = 2                 # L2. It's the only level with a drop on both sides, as concept-boss-spider, and every ramp already joins it, so anyone anywhere can reach it
SECTOR = 7.5                 # L1 and L3 fall a deck segment at a time, in order from the player's back round to their front
COLLAPSE_SECONDS = 14.0      # end to end, once it starts
OUTRIGGER = 8.0              # L2's stays stick out this far past each deck edge, 8 m under it: what's left to plant legs on once the rest has gone


def collapse_order(theta_player):
    """(level, segment, delay in s, 0 at the player's back): the fall runs both ways round from behind them and meets ahead."""
    out = []
    for lv in (1, 3):
        for i in range(DECK_SEGS):
            mid = (i + 0.5) * SECTOR * DEG
            away = abs(((mid - theta_player + math.pi) % (2 * math.pi)) - math.pi)   # 0 at the player, pi across
            out.append((lv, i, (1 - away / math.pi) * COLLAPSE_SECONDS))
    return out


def way_to_survivor(arc_id, s):
    """Where a player still on L1 or L3 when it starts has to go: the next ramp on to L2, forced, the fall on their heels. (arc, s from here, ramp id)."""
    cur = ARCS[arc_id]
    if cur.level == SURVIVOR:
        return None
    best = None
    for sp in SPLITS:
        if sp['level'] != cur.level:
            continue
        for o in sp['options']:
            s_on = o['s'] * cur.r / ARCS[o['lane']].r   # (the same theta on this lane; the lane changes on the way)
            d = (s_on - s) % cur.length
            if best is None or d < best[0]:
                best = (d, o['ramp'])
    return best


# The shrine's wreck: where stage one ends, at a fixed place so that stage two's restart and the ending know where it is. On the plan's long clear stretch (59 to 121 degrees
# have no ramps), on L2's outer lane, so it survives phase three and leaves L2's inner lane free to ride past and to stop on.
WRECK_THETA = 92.0 * DEG
WRECK = {'arc': 'L2.out', 'theta': WRECK_THETA, 'length': 30.0, 'stop_arc': 'L2.in', 'stop_s': lane_r(2, 'in') * (WRECK_THETA - 16.0 / lane_r(2, 'in')), 'step_off_room': 16.0}

# --- The boss's proxies: sizes the layout has to pass (ASSETS.md) ---------------------------------------------------------------------------------------------
SHRINE = {'w': 10.0, 'l': 8.0, 'h': 22.0, 'niche_floor': 8.0, 'niche_w': 4.6, 'niche_h': 6.5, 'halo_r': 4.4, 'halo_z': 19.5, 'head_z': 12.0}
BIKE = {'w': 1.2, 'l': 2.6, 'h': 2.4}
SPIDER = {'body_z': 10.0, 'body_w': 6.0, 'body_l': 5.0, 'span': 40.0, 'legs': 8}
EYE_H, VIEW_PITCH, VIEW_FOV = 1.45, 8.0, 82.0  # the sections' stills' framing (art/core/render_sections.py)
SPIDER_LOOK = 4.0            # degrees into the bend the camera looks in phase three: with him about 24 m ahead, it keeps the near back leg's circle on screen
# The broken platforms phase three's ruin keeps on the rider's right: (degrees, which), and each kind's piers (radius, degrees on from its start). art/boss/assets/_ruin.py builds them.
PLATFORMS = ((0, 'b'), (30, 'a'), (75, 'a'), (120, 'a'), (150, 'b'), (180, 'a'), (195, 'b'), (285, 'b'), (315, 'a'))
PLATFORM_PIERS = {'a': ((208.0, 0.0), (224.0, 7.5)), 'b': ((208.0, 0.0), (224.0, 7.5), (208.0, 15.0))}


def shrine_on(lane):
    """How he sits in a lane: (his inner edge, outer edge) as radii, lateral room left on the other lane."""
    r = lane
    return r - SHRINE['w'] / 2, r + SHRINE['w'] / 2


# The spider's rig: eight independent legs, ring-local (along the road, across it) of each hip, knee, target (where the circle's pinned: a joint with an eye on it), ankle, tip.
# Along: + ahead. Across: + to the ring's outside. Heights over L2's deck; tips on the deck's edges or under it on the outriggers.
def spider_legs(body_z=None):
    bz = SPIDER['body_z'] if body_z is None else body_z
    out = []
    # Per pair, from the front: where on the body, how far it reaches, knee height, where its tip plants, and how far from knee to tip its target sits: spread down the
    # leg so no two circles sit on top of each other from behind.
    for along, reach, knee_z, tip_z, frac in ((5.0, 20.0, 20.0, -8.0, 0.1), (2.0, 13.0, 15.0, 0.0, 0.5), (-1.5, 13.0, 15.0, 0.0, 0.2), (-5.0, 20.0, 20.0, -8.0, 0.4)):
        for side in (-1, 1):
            spread = along * 1.9
            hip = (along * 0.5, side * SPIDER['body_w'] * 0.45, bz + 0.5)
            knee = (along * 0.9, side * reach * 0.55, bz + (knee_z - SPIDER['body_z']))
            tip = (spread, side * reach, tip_z)
            target = tuple(knee[k] + frac * (tip[k] - knee[k]) for k in range(3))
            ankle = tuple(knee[k] + 0.8 * (tip[k] - knee[k]) for k in range(3))
            out.append({'leg': len(out), 'hip': hip, 'knee': knee, 'target': target, 'ankle': ankle, 'tip': tip})
    return out


# How he goes as legs break: legs left -> body height (m), its tilt toward the missing side is SITE.md's (it's by which ones have gone), share of his speed.
SPIDER_LIMP = [(8, 10.0, 1.0), (7, 9.0, 0.88), (6, 7.8, 0.76), (5, 6.5, 0.64), (4, 5.2, 0.52), (3, 4.0, 0.4), (2, 2.9, 0.28), (1, 2.0, 0.18), (0, 1.2, 0.08)]
RAMMABLE_BELOW = 3.0         # the bike and rider stand 2.4: a body under this, with its belly at most 1 m off the deck, is what a ram can hit, so from 2 legs left


def in_frame(dx, dy, dz, fov=VIEW_FOV, pitch=VIEW_PITCH, aspect=16 / 9):
    """Is a point (metres ahead, to the left, up from the eye) in the rider's frame? Its screen position -1..1 (x, y) too."""
    p = math.radians(pitch)
    cz = dx * math.cos(p) - dz * math.sin(p)   # along the view
    cy = dx * math.sin(p) + dz * math.cos(p)   # up in the view
    f = 1.0 / math.tan(math.radians(fov) / 2)
    if cz <= 0.1:
        return False, 9.0, 9.0
    sx = -dy / cz * f / aspect
    sy = cy / cz * f
    return abs(sx) <= 1 and abs(sy) <= 1, sx, sy


def spider_view(range_m=(24.0, 70.0), look=SPIDER_LOOK):
    """From the road, at every range the fight keeps, both lanes: is each leg's target on screen (with its sway), and how big's a 2.4 m circle round it at 720p?"""
    R, res = lane_r(SURVIVOR, 'in'), {}
    worst = []
    for lane_off in (-LANE, LANE):
        for D in np.arange(range_m[0], range_m[1] + 1, 4.0):
            ri = LEVELS[SURVIVOR]['R'] + lane_off
            for leg in spider_legs():
                for sway in (-2.5, 2.5):
                    tx = leg['target'][0] + D
                    ty = leg['target'][1]    # across: + outside
                    a = tx / ri              # how far round the ring it is from the rider, so where it sits off his heading
                    rt = LEVELS[SURVIVOR]['R'] + ty + sway
                    dx = rt * math.sin(a)
                    dy = rt * math.cos(a) - ri
                    dz = leg['target'][2] - EYE_H
                    c, n = math.cos(math.radians(look)), math.sin(math.radians(look))
                    ok, sx, sy = in_frame(dx * c - dy * n, -dx * n - dy * c, dz)
                    worst.append((ok, D, leg['leg'], round(sx, 2), round(sy, 2)))
                    px = 2.4 * (1 / math.tan(math.radians(VIEW_FOV) / 2)) * 360 / max(math.hypot(dx, dy), 1)
                    res.setdefault(float(D), []).append(px)
    misses = [w for w in worst if not w[0]]
    return {'all_on_screen': not misses, 'misses': misses[:6], 'miss_nearest_range': min((m[1] for m in misses), default=None), 'circle_px_720p': {d: (round(min(v), 1), round(max(v), 1)) for d, v in res.items()}}


# --- Where it all stands: the core's frame ---------------------------------------------------------------------------------------------------------------
def _gltf_nodes(path):
    with open(path, 'rb') as fh:
        fh.seek(12)
        size = struct.unpack('<I', fh.read(4))[0]
        fh.read(4)
        g = json.loads(fh.read(size))
    return {n.get('name'): n for n in g['nodes']}


def core_end():
    """The bike's spot, from the core's built glb, and the spliced road's length there (lib/sections.ts spliceCore), so this moves when the core does."""
    nodes = _gltf_nodes(os.path.join(ROOT, 'art', 'out', 'city5.glb'))
    road = nodes['City5.RoadPath']['extras']
    bm = nodes['City5.BikeMark']
    t = bm['translation']
    bx, by = t[0], -t[2]
    yaw = math.radians(bm['extras']['YAW'])
    with open(os.path.join(ROOT, 'public', 'models', 'sections', 'road.json')) as fh:
        sec = json.load(fh)
    stair, flood = sec['stair'], sec['flood']
    end = flood['points'][-1]
    pts = np.array(road['points'])
    head = int(round(stair['s0'] / road['step']))
    tail = head + int(np.argmin(np.hypot(pts[head:, 0] - end[0], pts[head:, 1] - end[1])))
    s0 = stair['s0'] + stair['length'] + flood['length'] + (road['length'] - tail * road['step'])
    depth = flood['heights'][-1]
    # The chamber's frame's road's end (kit.along(ROAD_LEN)): the bike parks 3 m to its right (chamber.py BIKE).
    return {'x': bx, 'y': by + 3.0, 'bike_x': bx, 'bike_y': by, 'yaw': yaw, 's0': s0, 'z': depth, 'core_road_len': road['length']}


# --- The alarm run ------------------------------------------------------------------------------------------------------------------------------------------
# In (u, v, z): the chamber's frame at the road's end (chamber.py: u along the road, v left), z over the plaza's deck. The bike's spot is (0, -3), facing -8 degrees.
RUN = {
    'straight0': 17.0,        # on from the bike's spot, gathering
    'R0': 24.0,               # the swerve right, off the bridge
    'head': -66.0,            # between the rack towers at (41.6, -64.6) and (66.6, -69) to the pit (chamber.py)
    'kerb_v': -14.0,          # the kerb's outer face: the steel plate that drops over it lifts the bike 1.4 m, it leaves there
    'plate_len': 9.0,
    'plate_h': 1.4,
    'land_z': -8.0,           # the service road under the bridge's level: the leap lands on it, it falls at the stairs' slope to:
    'slope': 5.0 / 12.0,
    'helix_z': -36.0,         # 4 m under the pit's floor (chamber.py PIT_Z -32): the core's chamber drops here, in the mist
    'helix_R': 48.0,          # the tight spiral, turning left, open void on the left, as concept-boss-alarm-run
    'laps': 3,
    'lap_drop': 24.0,         # room for 22 m clear under the turn above
    'approach': 66.0,         # level, heading +X, from the spiral's foot to the armoury's door
    'front_bay': 32.0,        # armoury: door to shutter
    'stop_short': 14.0,       # the halt, this far short of the shutter: as in concept-boss-armoury
    'back_bay': 38.0,         # shutter to exit shutter
    'throat': 106.0,          # exit shutter to the wall's face, through the shell: the armoury stands outside the ring, so it's a room of its own and loads with the run
}
# The spiral's hazards, by how far down it, not evenly and not simply turn about: a chicane of gates, a pair of traps running into a gate, stretches with nothing.
# side: which side of the road's centre the line goes, + left: the gate's gap there, the trap's plate on the other side.
# fall: over how many metres of the ride a gate's leaves come down; land: where the long leaf hits, against the rider crossing it, so they shut just as they're slipped through.
# jam: how far of its travel the short leaf gets (a gate that sticks, sparking). lift: over how many metres a trap's plate comes up.
GATE_PLAN = (
    {'at': 0.13, 'side': -1, 'fall': 30.0, 'land': -3.0, 'jam': 1.0},
    {'at': 0.37, 'side': 1, 'fall': 34.0, 'land': -2.0, 'jam': 1.0},
    {'at': 0.43, 'side': -1, 'fall': 18.0, 'land': -1.0, 'jam': 0.55},
    {'at': 0.66, 'side': -1, 'fall': 24.0, 'land': -3.0, 'jam': 1.0},
    {'at': 0.93, 'side': -1, 'fall': 20.0, 'land': -1.0, 'jam': 1.0},
)
TRAP_PLAN = (
    {'at': 0.05, 'side': 1, 'lift': 37.0},
    {'at': 0.31, 'side': -1, 'lift': 24.0},
    {'at': 0.58, 'side': 1, 'lift': 30.0},
    {'at': 0.62, 'side': -1, 'lift': 18.0},
    {'at': 0.84, 'side': 1, 'lift': 28.0},
)


def _trace(seq, x, y, h, step=0.25):
    xs, ys, hs = [x], [y], [h]
    for sg in seq:
        if sg[0] == 'S':
            n = max(1, round(abs(sg[1]) / step))
            for _i in range(n):
                x += sg[1] / n * math.cos(h)
                y += sg[1] / n * math.sin(h)
                xs.append(x)
                ys.append(y)
                hs.append(h)
        else:
            R, d = sg[1], sg[2]
            n = max(2, round(abs(d) * R / step))
            st = d / n
            ln = 2 * R * math.sin(abs(st) / 2)
            for _i in range(n):
                h += st / 2
                x += ln * math.cos(h)
                y += ln * math.sin(h)
                h += st / 2
                xs.append(x)
                ys.append(y)
                hs.append(h)
    return np.array(xs), np.array(ys), np.array(hs)


def _smooth(a, sigma, dx):
    k = int(4 * sigma / dx)
    if k < 1:
        return np.asarray(a, float).copy()
    w = np.exp(-0.5 * (np.arange(-k, k + 1) * dx / sigma) ** 2)
    w /= w.sum()
    return np.convolve(np.pad(a, k, mode='edge'), w, mode='valid')


def run_in():
    end = core_end()
    q = RUN
    h0 = end['yaw']
    d_head = math.radians(q['head']) - h0
    # The way off the bridge, in (u, v), first without knowing how far the descent runs.
    x0, y0 = 0.0, -3.0
    pre = [('S', q['straight0']), ('A', q['R0'], d_head)]
    xs, ys, hs = _trace(pre, x0, y0, h0)
    # On at the head to the kerb's outer face.
    hh = hs[-1]
    to_kerb = (q['kerb_v'] - ys[-1]) / math.sin(hh)
    if to_kerb < 0:
        # (The arc's already over the kerb: find it on the arc.)
        i_kerb = int(np.nonzero(ys <= q['kerb_v'])[0][0])
        to_kerb = 0.0
    descend = (q['land_z'] - q['helix_z']) / q['slope']
    L0 = to_kerb + descend
    seq = pre + [('S', L0)]
    xs, ys, hs = _trace(seq, x0, y0, h0)
    dx = 0.25
    plan = np.concatenate([[0.0], np.cumsum(np.hypot(np.diff(xs), np.diff(ys)))])
    i_kerb = int(np.nonzero(ys <= q['kerb_v'])[0][0])
    p_lip = plan[i_kerb]
    p_land0 = p_lip
    # The spiral: three laps and the turn from the head round to +X.
    turn = 2 * math.pi * q['laps'] - math.radians(q['head'])
    helix_len = q['helix_R'] * turn
    level = q['approach'] + q['front_bay'] + q['back_bay'] + q['throat']
    # From the wall's face it runs on to where it's tangent to L3's outer lane: that's the ring's place. The line's straight there.
    r_lane = lane_r(3, 'out')
    tangent = math.sqrt(WALL_R ** 2 - r_lane ** 2)
    seq2 = seq + [('A', q['helix_R'], turn), ('S', level + tangent)]
    xs, ys, hs = _trace(seq2, x0, y0, h0)
    plan = np.concatenate([[0.0], np.cumsum(np.hypot(np.diff(xs), np.diff(ys)))])
    p_helix0 = p_lip + descend
    p_helix1 = p_helix0 + helix_len
    p_door = p_helix1 + q['approach']
    p_shutter = p_door + q['front_bay']
    p_exit = p_shutter + q['back_bay']
    p_wall = p_exit + q['throat']
    # Heights.
    z = np.zeros_like(plan)
    a = plan < p_lip - q['plate_len']
    b = (plan >= p_lip - q['plate_len']) & (plan < p_lip)
    z[a] = 0.0
    z[b] = q['plate_h'] * (plan[b] - (p_lip - q['plate_len'])) / q['plate_len']
    c = (plan >= p_lip) & (plan < p_helix0)
    z[c] = q['land_z'] - (plan[c] - p_lip) * q['slope']
    d = (plan >= p_helix0) & (plan < p_helix1)
    z[d] = q['helix_z'] - (plan[d] - p_helix0) * q['lap_drop'] / (2 * math.pi * q['helix_R'])
    zfloor = q['helix_z'] - helix_len * q['lap_drop'] / (2 * math.pi * q['helix_R'])
    z[plan >= p_helix1] = zfloor
    # The weave: threading the gates' gaps and past the traps, on the spiral.
    gs = [p_helix0 + helix_len * g['at'] for g in GATE_PLAN]
    ts = [p_helix0 + helix_len * t['at'] for t in TRAP_PLAN]
    wv = np.zeros_like(plan)
    for g, p in zip(GATE_PLAN, gs):
        wv += g['side'] * 2.6 * np.exp(-0.5 * ((plan - p) / 22.0) ** 2)
    for t, p in zip(TRAP_PLAN, ts):
        wv += t['side'] * 3.0 * np.exp(-0.5 * ((plan - p) / 18.0) ** 2)
    nx, ny = -np.sin(hs), np.cos(hs)
    X, Y = xs + nx * wv, ys + ny * wv
    # The leap: off the plate's lip under JUMP.gravity, at what the bike has by then (an alarm's kick: SITE.md).
    V = 26.0
    fly = z.copy()
    ii = int(np.searchsorted(plan, p_lip))
    tr = q['plate_h'] - 0.5 * GRAVITY * ((plan - p_lip) / V) ** 2
    j = ii
    while j < len(plan) and tr[j] > z[j]:
        fly[j] = tr[j]
        j += 1
    tag = np.zeros_like(plan)
    tag[ii:j] = 3
    d3 = np.sqrt(np.diff(X) ** 2 + np.diff(Y) ** 2 + np.diff(fly) ** 2)
    s3 = np.concatenate([[0.0], np.cumsum(d3)])
    n = int(round(s3[-1] / STEP))
    si = np.linspace(0.0, s3[-1], n + 1)
    res = {k: np.interp(si, s3, v) for k, v in (('u', X), ('v', Y), ('z', z), ('fly', fly), ('plan', plan), ('tag', tag), ('axis_u', xs), ('axis_v', ys), ('axis_h', hs))}
    head = np.unwrap(np.arctan2(np.gradient(res['v']), np.gradient(res['u'])))
    ds = np.maximum(np.hypot(np.gradient(res['u']), np.gradient(res['v'])), 1e-3)
    kappa = _smooth(np.gradient(head) / ds, 3.0, STEP)
    roll = -np.clip(np.arctan(q_speed() ** 2 * kappa / 9.8), -LEAN_MAX, LEAN_MAX)
    roll = _smooth(roll, 3.0, STEP)
    roll[res['tag'] > 2.5] *= 0.3
    # Everything by its s on this line.
    s_of = lambda p: float(np.interp(p, res['plan'], si))  # noqa: E731
    road = dict(res)
    road.update({'fx': si, 'length': float(si[-1]), 'roll': roll, 'surface': np.where(res['tag'] > 2.5, 3, 0).astype(int), 'fog': np.zeros_like(si), 'end': end,
                 's_helix0': s_of(p_helix0), 's_helix1': s_of(p_helix1), 's_door': s_of(p_door), 's_shutter': s_of(p_shutter), 's_exit': s_of(p_exit), 's_wall': s_of(p_wall),
                 'gates': [s_of(p) for p in gs], 'traps': [s_of(p) for p in ts], 'p': {'lip': p_lip, 'helix0': p_helix0, 'helix1': p_helix1, 'door': p_door, 'shutter': p_shutter, 'exit': p_exit, 'wall': p_wall},
                 'helix_centre': _centre(xs, ys, hs, plan, p_helix0, q['helix_R']), 'z_level': zfloor, 'air': [[float(si[np.nonzero(res['tag'] > 2.5)[0][0]]), float(si[np.nonzero(res['tag'] > 2.5)[0][-1]] + STEP)]],
                 'stop_s': s_of(p_shutter - q['stop_short'])})
    # The ring's place: where the line ends it's tangent to L3's outer lane at theta 270, heading +X.
    ue, ve = res['u'][-1], res['v'][-1]
    road['ring'] = {'u': float(ue), 'v': float(ve + r_lane), 'x': float(end['x'] + ue), 'y': float(end['y'] + ve + r_lane), 'z_L1': float(end['z'] + zfloor - LEVELS[3]['z']), 'join_s': lane_r(3, 'out') * 1.5 * math.pi}
    return road


def q_speed():
    return SPEED['run']


def _centre(xs, ys, hs, plan, p, R):
    # (From where the line really starts to turn: p can be a little short of that, on the straight.)
    i = int(np.searchsorted(plan, p - 8.0))
    h = hs[i]
    i += int(np.nonzero(np.abs(hs[i:] - h) > 1e-3)[0][0]) - 1
    return float(xs[i] - math.sin(h) * R), float(ys[i] + math.cos(h) * R)


RUN_ROAD = None


def get_run():
    global RUN_ROAD
    if RUN_ROAD is None:
        RUN_ROAD = run_in()
    return RUN_ROAD


def world(xr, yr, zr):
    """Ring-local to the core's frame."""
    g = get_run()['ring']
    return g['x'] + xr, g['y'] + yr, g['z_L1'] + zr


def run_world(u, v, z):
    e = get_run()['end']
    return e['x'] + u, e['y'] + v, e['z'] + z


def run_centre(s):
    """The road's own centre at s m along the line, numpy, in the core's frame: where a piece modelled on the helix's centreline goes, whichever way the line's weaving."""
    r = get_run()
    fx = r['fx']
    p = run_world(np.interp(s, fx, r['axis_u']), np.interp(s, fx, r['axis_v']), np.interp(s, fx, r['fly']))
    return np.array([p[0], p[1], r['end']['z'] + np.interp(s, fx, r['z'])])


def run_frame(s):
    """(contact, flying point, travel, up, right), numpy, in the core's frame, s m along the run: as road_sections.at()."""
    r = get_run()
    fx = r['fx']
    g = lambda q: np.array(run_world(np.interp(q, fx, r['u']), np.interp(q, fx, r['v']), np.interp(q, fx, r['fly'])))  # noqa: E731
    p = g(s)
    t = g(s + 3.0) - g(s - 3.0)
    t /= max(np.linalg.norm(t), 1e-6)
    right0 = np.cross(t, [0, 0, 1.0])
    right0 /= max(np.linalg.norm(right0), 1e-6)
    up0 = np.cross(right0, t)
    rl = float(np.interp(s, fx, r['roll']))
    up = up0 * math.cos(rl) + right0 * math.sin(rl)
    right = right0 * math.cos(rl) - up0 * math.sin(rl)
    c = np.array([p[0], p[1], r['end']['z'] + np.interp(s, fx, r['z'])])
    return c, p, t, up, right


def arc_frame(arc, s):
    """The same on the ring."""
    x, y, z, h, rl, sl = arc_at(arc, s)
    p = np.array(world(x, y, z))
    t = np.array([math.cos(h) * math.cos(sl), math.sin(h) * math.cos(sl), math.sin(sl)])
    right0 = np.cross(t, [0, 0, 1.0])
    right0 /= np.linalg.norm(right0)
    up0 = np.cross(right0, t)
    up = up0 * math.cos(rl) + right0 * math.sin(rl)
    right = right0 * math.cos(rl) - up0 * math.sin(rl)
    return p, p, t, up, right


# --- Checks ------------------------------------------------------------------------------------------------------------------------------------------------
def check():
    """The joins and clearances. Raises if the layout's broken."""
    out = {}
    r = get_run()
    e = r['end']
    # The bike's spot.
    assert abs(r['u'][0]) < 1e-6 and abs(r['v'][0] + 3.0) < 1e-6, (r['u'][0], r['v'][0])
    # Its heading matches the parked bike's within 1 degree.
    h = math.atan2(r['v'][3] - r['v'][0], r['u'][3] - r['u'][0])
    assert abs(h - e['yaw']) < math.radians(1.0), (h, e['yaw'])
    # The join on to L3: exact, heading +X.
    x, y, z, hh, _r, _sl = arc_at('L3.out', r['ring']['join_s'])
    wx, wy, wz = world(x, y, z)
    ex, ey, ez = run_world(r['u'][-1], r['v'][-1], r['z'][-1])
    gap = math.hypot(wx - ex, wy - ey) + abs(wz - ez)
    assert gap < 0.05, gap
    assert abs(math.sin(hh)) < 1e-6
    out['join_L3_gap_m'] = round(gap, 4)
    # The spiral clears the ring's shell, on plan: they're never needed together but the site's free to hold both.
    hc = r['helix_centre']
    d = math.hypot(hc[0] - r['ring']['u'], hc[1] - r['ring']['v'])
    clearance = d - (SHELL_R + RUN['helix_R'] + LANE + 8.0)
    assert clearance > -1.0, clearance
    out['spiral_to_shell_m'] = round(clearance, 1)
    # The armoury's outside the ring's shell.
    ex = float(np.interp(r['p']['exit'], r['plan'], r['axis_u'])) - r['ring']['u']
    ey = float(np.interp(r['p']['exit'], r['plan'], r['axis_v'])) - r['ring']['v']
    assert math.hypot(ex, ey) > SHELL_R, math.hypot(ex, ey)
    out['exit_shutter_past_shell_m'] = round(math.hypot(ex, ey) - SHELL_R, 1)
    # Off the bridge: it passes the kerb's piers (chamber.py, every 22 m from u -26, half 1.5, at v -15.2) and between the rack towers (13 m square).
    i = int(np.argmin(np.abs(r['v'] + 15.2)))
    u_pier = r['u'][i]
    piers = [-26 + 22 * k for k in range(4)]
    near = min(abs(u_pier - p) - 1.5 for p in piers)
    assert near > 4.0, near      # (the service road's 8 m wide here)
    out['pier_clear_m'] = round(near, 1)
    before = r['fx'] < r['s_helix0']
    dd = np.hypot(r['u'][before] - 41.6, r['v'][before] - -64.6)
    out['tower_41.6_axis_m'] = round(float(dd.min()), 1)         # (13 m square, seen across this line 8.6 either side; the deck's 4)
    assert dd.min() > 12.0, dd.min()
    dd = np.hypot(r['u'][before] - 66.6, r['v'][before] - -69.0)
    over = float(r['z'][before][dd < 9.2].max()) if (dd < 9.2).any() else None
    out['under_tower_66.6_road_z'] = over                        # (its base is at -27: under it, with the rider's 2.5, or past it)
    assert over is None or over + 2.5 < -27.0, over
    # Ramps: their ends on the lanes, tangent; in the slot while they climb; slopes.
    slopes, leans, lens = {}, {}, {}
    for a in ARCS.values():
        if a.kind != 'ramp':
            continue
        s = a.sam
        e0 = arc_at(a.frm, a.frm_s)
        e1 = arc_at(a.to, a.to_s)
        assert math.hypot(s['x'][0] - e0[0], s['y'][0] - e0[1]) + abs(s['z'][0] - e0[2]) < 0.01, a.id
        assert math.hypot(s['x'][-1] - e1[0], s['y'][-1] - e1[1]) + abs(s['z'][-1] - e1[2]) < 0.01, a.id
        dz = np.gradient(s['z'], s['fx'])
        k = a.kind_name
        slopes[k] = round(math.degrees(math.asin(np.abs(dz).max())), 1)
        lens[k] = round(a.length, 1)
        lo = min(a.level, a.to_level)
        zl, zu = LEVELS[lo]['z'], LEVELS[lo + 1]['z']
        lower_edge = LEVELS[lo]['R'] + ROAD_W
        upper_edge = LEVELS[lo + 1]['R'] - ROAD_W
        mid = (s['z'] > zl + 0.5) & (s['z'] < zu - 0.5)
        # (A stayer's lane centre is 5.9 in from the deck's edge and a bike's half a metre wide: the ramp's edge may overhang the deck a little low down, not much.)
        assert (s['r'][mid] - LANE).min() > lower_edge - 3.2, (a.id, (s['r'][mid] - LANE).min(), lower_edge)
        assert (s['r'][mid] + LANE).max() < upper_edge + 3.2, (a.id, (s['r'][mid] + LANE).max(), upper_edge)
        plan = np.hypot(np.gradient(s['x']), np.gradient(s['y']))
        hd = np.unwrap(np.arctan2(np.gradient(s['y']), np.gradient(s['x'])))
        leans[k] = round(float(1 / max(np.abs(np.gradient(hd) / plan).max(), 1e-6)), 1)
    out['ramp_len_m'] = lens
    out['ramp_peak_slope_deg'] = slopes
    out['ramp_tightest_R_m'] = leans
    # No two ramps overlap in a slot.
    spans = {}
    for a in ARCS.values():
        if a.kind == 'ramp':
            lo = min(a.level, a.to_level)
            th0 = PLACES[a.place][0] - RAMP_ARC / 2
            spans.setdefault(lo, []).append((th0, th0 + RAMP_ARC, a.id))
    for lo, sp in spans.items():
        sp.sort()
        for p, n in zip(sp, sp[1:]):
            assert p[1] <= n[0] + 1e-6, (p, n)
    # A lay across a ramp and back: one continuous line.
    for sp_id, ramp in (('split.3.L2', 'ramp.3.up23'), ('split.1.L2', 'ramp.1.down21')):
        sp = next(s for s in SPLITS if s['id'] == sp_id)
        o = next(q for q in sp['options'] if q['ramp'] == ramp)
        ln = lay(o['lane'], o['s'] - 40.0, 320.0, {sp_id: ramp})
        jump = np.sqrt(np.diff(ln['x']) ** 2 + np.diff(ln['y']) ** 2 + np.diff(ln['z']) ** 2)
        assert jump.max() < STEP * 1.2 and jump.min() > STEP * 0.8, (sp_id, jump.max(), jump.min())
        assert ramp in ln['arc'], sp_id
    # The shrine: a lane's his, the other's free.
    for lv in LEVELS:
        i0, o0 = shrine_on(lane_r(lv, 'in'))
        pass_room = (LEVELS[lv]['R'] + ROAD_W) - o0   # across the free lane, for a pass on his outside, when he's in the inner lane
        assert pass_room > 8.0, pass_room
    out['shrine_passing_room_m'] = round(pass_room, 1)
    # On a ramp, between its rails (+/-6.1).
    out['shrine_ramp_rail_room_m'] = round(6.1 - SHRINE['w'] / 2, 2)
    # Overhead: nothing is over a lane. Each deck stands clear of the one above on plan (GAP_M), so the 30 m between levels never bears on him, only the slot's upper edge.
    for lo in (1, 2):
        i_up = LEVELS[lo + 1]['R'] - ROAD_W
        o_lo = lane_r(lo, 'out') + SHRINE['w'] / 2
        assert o_lo < i_up, (o_lo, i_up)
    out['shrine_under_next_level'] = {'level_gap_m': LEVELS[2]['z'] - LEVELS[1]['z'], 'height_m': SHRINE['h'], 'margin_if_stacked_m': LEVELS[2]['z'] - LEVELS[1]['z'] - 2.5 - SHRINE['h'], 'next_deck_overhead': False}
    # The gantries' lane: he fits, the plan's 'thin' can't be under a shrine.
    out['shrine_on_gantry_room_m'] = round((ROAD_W - SHRINE['w']) / 2, 2)
    # From the road: at what range all of him's in the frame (pitch 8, fov 82).
    Dfull = None
    for D in np.arange(8.0, 80.0, 1.0):
        if in_frame(D, 0, SHRINE['h'] - EYE_H)[0]:
            Dfull = float(D)
            break
    out['shrine_whole_in_frame_from_m'] = Dfull
    nh = SHRINE['head_z'] - EYE_H
    px = {}
    for D in (25.0, 40.0, 60.0):
        ok, _sx, sy = in_frame(D, 0, nh)
        ok0, _a, sy0 = in_frame(D, 0, SHRINE['niche_floor'] - EYE_H)
        px[D] = {'in_frame': ok, 'figure_px_720': round((sy - sy0) * 360, 0), 'px_at_1_7th': round((sy - sy0) * 360 / 7, 1)}
    out['niche_figure_from_behind'] = px
    # The spider.
    sv = spider_view()
    out['spider_targets'] = {k: sv[k] for k in ('all_on_screen', 'miss_nearest_range')}
    out['spider_circle_px_720'] = sv['circle_px_720p']
    ok, _x, sy = in_frame(30.0, 0.0, SPIDER['body_z'] - EYE_H)
    out['spider_body_sy_at_30m'] = round(sy, 2)
    Dbody = next((float(D) for D in np.arange(4.0, 60.0, 1.0) if in_frame(D, 0, SPIDER['body_z'] + 2.0 - EYE_H)[0]), None)
    out['spider_body_in_frame_from_m'] = Dbody
    # What he spans: the deck and past both edges.
    out['spider_over_edges_m'] = round(SPIDER['span'] / 2 - ROAD_W, 1)
    # The ram: bike and rider 2.4 high, so what's hit has to be under that once he's down.
    out['spider_body_when_down_m'] = SPIDER_LIMP[-1][1]
    # Reach to the ending: at most a lap.
    out['L2_lap_s_at_cruise'] = round(2 * math.pi * LEVELS[2]['R'] / SPEED['ring'], 1)
    out['most_forced_ride_to_L2_s'] = round(max(way_to_survivor(f'L{lv}.{la}', s)[0] for lv in (1, 3) for la in ('in', 'out') for s in np.arange(0.0, ARCS[f'L{lv}.{la}'].length, 20.0)) / SPEED['ring'], 1)
    return out


def payload_run():
    r = get_run()
    e = r['end']
    world_xy = [[round(e['x'] + float(a), 3), round(e['y'] + float(b), 3)] for a, b in zip(r['u'], r['v'])]
    # A clip's t over the event's window: long leaf starts at 0.12 and lands at 0.78 (boss-run.tsx); plate's up by 0.5.
    ev = []
    for g, s in zip(GATE_PLAN, r['gates']):
        span = g['fall'] / 0.66
        w0 = s + g['land'] - 0.78 * span
        ev.append({'kind': 'gate', 'asset': 'alarm_gate_slam', 's': round(s, 1), 'window': [round(w0, 1), round(w0 + span, 1)], 'side': g['side'], 'jam': g['jam']})
    for t, s in zip(TRAP_PLAN, r['traps']):
        ev.append({'kind': 'trap', 'asset': 'alarm_floor_trap', 's': round(s, 1), 'window': [round(s - 8.0 - t['lift'], 1), round(s - 8.0, 1)], 'side': t['side']})
    return {
        'points': world_xy, 'length': round(r['length'], 2), 'step': STEP, 'width': ROAD_W,
        'heights': [round(float(e['z'] + z), 3) for z in r['z']], 'roll': [round(float(v), 4) for v in r['roll']],
        'surface': [int(v) for v in r['surface']], 'fog': [0.0 for _v in r['fx']], 's0': round(e['s0'], 2),
        'air': [[round(a + e['s0'], 1), round(b + e['s0'], 1)] for a, b in r['air']],
        'events': [dict(v, s=round(v['s'] + e['s0'], 1), window=[round(w + e['s0'], 1) for w in v['window']]) for v in sorted(ev, key=lambda q: q['s'])],
        'stop': {'s': round(e['s0'] + r['stop_s'], 2), 'shutter_s': round(e['s0'] + r['s_shutter'], 2), 'what': 'armoury'},
        'marks': {k: round(e['s0'] + r[k], 2) for k in ('s_helix0', 's_helix1', 's_door', 's_shutter', 's_exit', 's_wall')},
        'chamber_drops_at': round(e['s0'] + r['s_helix0'], 2),
    }


def payload_ring():
    g = get_run()['ring']
    arcs = {}
    for a in ARCS.values():
        d = {'kind': a.kind, 'length': round(a.length, 3), 'closed': a.closed}
        if a.boss:
            d['boss'] = True
        if a.kind in ('lane', 'wall'):
            d.update(level=a.level, r=round(a.r, 3), z=round(g['z_L1'] + a.z, 3), roll=round(a.roll, 4))
            if a.kind == 'lane':
                d['lane'] = a.lane
        elif a.kind == 'gantry':
            d.update(theta=round(a.theta, 5), r0=round(a.r0, 3), r1=round(a.r1, 3), z=round(g['z_L1'] + a.z, 3), frm=a.frm, frm_s=round(a.frm_s, 3))
        else:
            s = a.sam
            d.update(frm=a.frm, frm_s=round(a.frm_s, 3), to=a.to, to_s=round(a.to_s, 3), step=STEP,
                     points=[[round(g['x'] + float(x), 3), round(g['y'] + float(y), 3)] for x, y in zip(s['x'], s['y'])],
                     heights=[round(g['z_L1'] + float(z), 3) for z in s['z']], roll=[round(float(v), 4) for v in s['roll']])
        arcs[a.id] = d
    return {
        'centre': [round(g['x'], 3), round(g['y'], 3)], 'z_L1': round(g['z_L1'], 3), 'direction': 'anticlockwise', 'theta0': '+X',
        'join': {'arc': 'L3.out', 's': round(g['join_s'], 3)},
        'arcs': arcs,
        'splits': [{k: (round(v, 4) if isinstance(v, float) else v) for k, v in s.items()} for s in SPLITS],
        'speed': SPEED,
        'wreck': {k: (round(v, 3) if isinstance(v, float) else v) for k, v in WRECK.items()},
        'phase3': {'survivor': SURVIVOR, 'collapse_seconds': COLLAPSE_SECONDS, 'limp': SPIDER_LIMP, 'rammable_below': RAMMABLE_BELOW, 'legs': spider_legs()},
    }


def summary():
    r = get_run()
    q = RUN
    return {
        'run_in': {'length_m': round(r['length'], 1), 'to_halt_m': round(r['stop_s'], 1), 'to_halt_s_at_run_speed': round(r['stop_s'] / SPEED['run'], 1),
                   'spiral_m': round(r['s_helix1'] - r['s_helix0'], 1), 'drop_m': round(-r['z_level'], 1), 'kerb_air': r['air'], 'tightest_lean_deg': round(float(np.degrees(np.abs(r['roll']).max())), 1),
                   'lateral_on_spiral_ms2': round(SPEED['run'] ** 2 / q['helix_R'], 1), 's0_on_core_road': round(r['end']['s0'], 2)},
        'ring': {'centre': r['ring'], 'radii': {k: v['R'] for k, v in LEVELS.items()}, 'pit_across': 2 * PIT_R, 'road_face_across': 2 * WALL_R, 'outside_across': 2 * SHELL_R,
                 'laps_m': {a.id: round(a.length) for a in ARCS.values() if a.kind == 'lane'}, 'lap_s_L1_L3_at_ring_speed': [round(ARCS['L1.in'].length / SPEED['ring'], 1), round(ARCS['L3.out'].length / SPEED['ring'], 1)],
                 'splits': [s['id'] for s in SPLITS]},
        'checks': check(),
    }


if __name__ == '__main__':
    os.makedirs(os.path.join(ROOT, 'art', 'out'), exist_ok=True)
    with open(os.path.join(ROOT, 'art', 'out', 'boss-road.json'), 'w') as fh:
        json.dump({'run': payload_run(), 'ring': payload_ring()}, fh, separators=(',', ':'))
    print(json.dumps(summary(), indent=1, default=float))
