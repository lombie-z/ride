"""What the spider's assets share (art/boss/ASSETS.md group Spider; art/boss/SITE.md phase three). Legs here; spider_leg_*.py each call leg(name).

One leg, in its own glb, a chain of nodes, nothing shared, no skeleton:

    hip (mesh hip to knee) > knee (mesh knee to target, with the socket's knob) > target (mesh target to ankle) > ankle (mesh ankle to tip) > tip (empty)

Each node sits at its joint, with no rotation at rest, so all a joint does is turn about its own origin. At rest the whole leg lies in one plane, tip towards +X, up +Y (three's axes: Blender's
XZ plane). So the bend's about local Z, positive lifts, the hip's yaw about local Y points it, and it needs no mirror: the other side's the same leg, yawed round. Break by taking `target` off `knee`.

Extras, on each node, as three reads them (userData), in three's axes:
    eyes   flat list of 9 per eye, along that node's segment, in its rest frame: x, y (a point on the leg's axis), dx, dy (the axis there), r (the leg's radius there),
           phi (radians round the leg from what faces the camera; it stays on the near side), size (half-width in m), tilt (radians off upright, with the leg's own slant added at draw), seed.
    target also has socket_size: its big eye's half-width, its pose is 'stare'. The knob it sits on is the end of knee's mesh, so it stays when the rest is broken away.
    hip    also has length, the leg's whole length.
"""
import json
import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.abspath(os.path.join(HERE, '..')))
import _bossmats as B  # noqa: E402
import _common as A  # noqa: E402
import road as R  # noqa: E402

# Which of road.py's legs each asset is (its pair's the next along), how thick it is, how many eyes it carries.
LEGS = {
    'spider_leg_front': {'index': 0, 'girth': 1.0, 'eyes': 44, 'seed': 11},
    'spider_leg_mid_a': {'index': 2, 'girth': 0.74, 'eyes': 31, 'seed': 23},
    'spider_leg_mid_b': {'index': 4, 'girth': 0.74, 'eyes': 31, 'seed': 37},
    'spider_leg_back': {'index': 6, 'girth': 0.86, 'eyes': 44, 'seed': 53},
}
# Share of the leg's length -> radius (m): swelling from the hip, thickest past the knee's rise, running to a needle.
GIRTH = [(0.0, 0.62), (0.08, 0.86), (0.2, 1.14), (0.32, 1.2), (0.5, 1.1), (0.68, 0.86), (0.82, 0.52), (0.92, 0.25), (1.0, 0.035)]
DS = 0.62       # m between rings
SIDES = 10
SOCKET_SIZE = 1.5   # the target's eye, half-width at girth 1


def lerp_table(table, t):
    for (a, ra), (b, rb) in zip(table, table[1:]):
        if t <= b:
            k = (t - a) / (b - a)
            k = k * k * (3 - 2 * k)
            return ra + (rb - ra) * k
    return table[-1][1]


def wob(x, seed=0.0):
    """A steady wander, about -1 to 1."""
    return (math.sin(x * 1.13 + seed) + 0.6 * math.sin(x * 2.47 + seed * 1.7) + 0.35 * math.sin(x * 5.31 + seed * 2.3)) / 1.95


def centreline(index):
    """The leg at rest, in its own plane, from road.py's joints: a dense line (x along, y up, hip at 0) and where on it each joint falls."""
    leg = R.spider_legs()[index]
    hip = np.array(leg['hip'])
    tip = np.array(leg['tip'])
    plan = (tip - hip)[:2]
    plan = plan / np.linalg.norm(plan)

    def flat(p):
        d = np.array(p) - hip
        return np.array([float(d[:2] @ plan), float(d[2])])

    knee, target, tip2 = flat(leg['knee']), flat(leg['target']), flat(leg['tip'])
    frac = np.linalg.norm(target - knee) / np.linalg.norm(tip2 - knee)
    # Up off the body in an arch, then the long bowed run down: concept-boss-spider's are arcs, not sticks.
    c1 = np.array([knee[0] * 0.42, knee[1] * 0.68])   # (Out of the body more than up: up, the femurs stand in front of the rider from behind.)
    pts = []
    n1 = 90
    for i in range(n1):
        u = i / n1
        pts.append((1 - u) ** 2 * np.zeros(2) + 2 * u * (1 - u) * c1 + u * u * knee)
    run = tip2 - knee
    out = np.array([run[1], -run[0]]) / np.linalg.norm(run)
    if out[1] < 0 and out[0] < 0:
        out = -out
    if out[0] < 0:
        out = -out
    c2 = (knee + tip2) / 2 + out * np.linalg.norm(run) * 0.2
    n2 = 240
    for i in range(n2 + 1):
        u = i / n2
        pts.append((1 - u) ** 2 * knee + 2 * u * (1 - u) * c2 + u * u * tip2)
    pts = np.array(pts)
    # Round the knee over: a moving average, the ends held.
    kernel = np.hanning(41)
    kernel = kernel / kernel.sum()
    smooth = pts.copy()
    for ax in range(2):
        v = np.convolve(np.pad(pts[:, ax], 20, mode='edge'), kernel, mode='valid')
        smooth[:, ax] = v
    ramp = np.clip(np.minimum(np.arange(len(pts)), np.arange(len(pts))[::-1]) / 30.0, 0, 1)[:, None]
    pts = pts * (1 - ramp) + smooth * ramp
    pts[0], pts[-1] = np.zeros(2), tip2
    # By arc length, evenly.
    seg = np.linalg.norm(np.diff(pts, axis=0), axis=1)
    s = np.concatenate([[0], np.cumsum(seg)])
    L = float(s[-1])
    # Joints: the knee at the arch's top, the target and ankle by share of what's left, as road.py has them.
    i_knee = int(np.argmax(pts[:, 1]))
    s_knee = float(s[i_knee])
    s_target = s_knee + frac * (L - s_knee)
    s_ankle = s_knee + 0.8 * (L - s_knee)
    return pts, s, L, {'hip': 0.0, 'knee': s_knee, 'target': s_target, 'ankle': s_ankle, 'tip': L}


def on_line(pts, s, at):
    i = int(np.searchsorted(s, at))
    i = min(max(i, 1), len(pts) - 1)
    k = (at - s[i - 1]) / max(s[i] - s[i - 1], 1e-6)
    p = pts[i - 1] + (pts[i] - pts[i - 1]) * k
    d = pts[i] - pts[i - 1]
    return p, d / max(np.linalg.norm(d), 1e-6)


def scatter_eyes(spec, L, radius, joints):
    """The eyes down a leg: big ones nearly its width, in a line, long axis along it, smaller ones crammed in round them, single file down the needle, as concept-boss-spider.
    (s, phi, size, tilt, seed). The target's own stands apart: nothing crowds it."""
    rng = np.random.default_rng(spec['seed'])
    sk = joints['target']
    keep_off = SOCKET_SIZE * spec['girth'] * 1.1
    eyes = []
    s = 3.2   # (The first of the femur's bare: it's what stands between you and the rider.)
    while s < L - 0.25:
        r = radius(s)
        if abs(s - sk) < keep_off:
            s = sk + keep_off + 0.02  # (Past it: floats can land just short and go round for ever.)
            continue
        if r < 0.42:
            hw = max(r * 1.2, 0.14)
            eyes.append((s, float(rng.uniform(-0.25, 0.25)), hw, float(rng.uniform(-0.2, 0.2)), float(rng.random())))
            s += hw * 1.5
            continue
        # Not a string of beads: sizes that differ, flesh between them, off to either side.
        hw = r * float(rng.uniform(0.66, 1.1))
        eyes.append((s, float(rng.uniform(-0.5, 0.5)), hw, float(rng.uniform(-0.3, 0.3)), float(rng.random())))
        s += hw * float(rng.uniform(1.25, 2.0))
    # Fill with small ones until the leg's count, at the shoulders of the big ones.
    big = list(eyes)
    guard = 0
    while len(eyes) < spec['eyes'] and guard < 400:
        guard += 1
        b = big[int(rng.integers(len(big)))]
        if b[2] < 0.45:
            continue
        s2 = b[0] + b[2] * float(rng.uniform(-1.1, 1.1))
        side = float(rng.choice((-1, 1)))
        if abs(s2 - sk) < keep_off or s2 > L - 0.4 or s2 < 1.0:
            continue
        hw2 = radius(s2) * float(rng.uniform(0.34, 0.5))
        phi = side * float(rng.uniform(0.72, 1.05))
        if any(abs(e[0] - s2) < (e[2] + hw2) * 0.55 and abs(e[1] - phi) < 0.7 for e in eyes):
            continue
        eyes.append((s2, phi, hw2, float(rng.uniform(-0.8, 0.8)), float(rng.random())))
    return sorted(eyes, key=lambda e: e[0])[:spec['eyes']]


def tube(bm, ring_at, s0, s1, ds, sides, colour, lump=None, caps=True):
    """Rings from s0 to s1, each (centre, normal in the plane, radius), closed at each end by a run-in, so a bend at the joint shows no gap. Vertex colours through colour(s, ang). (Plane is Blender's XZ.)"""
    n = max(2, int(math.ceil((s1 - s0) / ds)))
    rings = []
    cols = {}
    for i in range(n + 1):
        s = s0 + (s1 - s0) * i / n
        c, d, r = ring_at(s)
        # (d's in plane; the ring's axes are its normal in the plane and Blender's Y.)
        nx, ny = -d[1], d[0]
        ring = []
        for k in range(sides):
            a = 2 * math.pi * k / sides
            rr = r * (lump(s, a) if lump else 1.0)
            v = bm.verts.new((c[0] + nx * math.cos(a) * rr, math.sin(a) * rr, c[1] + ny * math.cos(a) * rr))
            ring.append(v)
            cols[v] = colour(s, a)
        rings.append(ring)
    for a, b in zip(rings, rings[1:]):
        for k in range(sides):
            m = (k + 1) % sides
            bm.faces.new((a[k], a[m], b[m], b[k]))
    if caps:
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])
    return cols


def apply_cols(kit, me, bm_cols, order):
    vals = np.array([bm_cols[v] for v in order], float)
    kit.set_vcol_rgb(me, vals)


def build_leg(kit, name, lite=False):
    spec = LEGS[name]
    flesh = B.material('City5BossSpiderFlesh', base=(0.78, 0.5, 0.5), orm=(1.0, 0.38, 0.0), emission=(0.45, 0.2, 0.2), strength=0.22, spec=0.6)
    pts, s_arr, L, joints = centreline(spec['index'])
    g = spec['girth']

    def base_r(s):
        return lerp_table(GIRTH, s / L) * g

    eyes = scatter_eyes(spec, L, base_r, joints)
    bigs = [e for e in eyes if e[2] > 0.3 and abs(e[1]) < 0.6]
    socket = SOCKET_SIZE * g
    st = joints['target']
    sides = 8 if lite else SIDES
    ds = DS * 1.3 if lite else DS

    def radius(s):
        r = base_r(s)
        # It swells round each big eye: the silhouette's lumps are where they sit. And the knob the target's eye sits in.
        k = sum(0.2 * math.exp(-(((s - e[0]) / (e[2] * 0.85)) ** 2)) for e in bigs)
        r *= 1 + min(k, 0.28)
        r = max(r, socket * 0.92 * math.exp(-(((s - st) / (socket * 0.72)) ** 2)))
        # The joints pinch in, a little: where it's seen to bend.
        for j in ('knee', 'ankle'):
            r *= 1 - 0.14 * math.exp(-(((s - joints[j]) / 0.5) ** 2))
        return r

    def ring_at(s):
        c, d = on_line(pts, s_arr, s)
        return c, d, radius(s)

    def lump(s, a):
        return 1 + 0.06 * math.cos(3 * a + wob(s * 0.8, spec['seed'])) + 0.04 * math.sin(5 * a - s * 1.3)

    def colour(s, a):
        # Pale, dusty flesh on the swells, wet dark red in the creases, darker underneath. (a 0 faces out along the plane's normal; the sprites do the rest.)
        r0 = base_r(s)
        swell = max(0.0, min(1.0, (radius(s) / max(r0, 1e-3) - 1.0) / 0.18))
        crease = 1 - swell
        seam = abs(wob(s * 1.7 + a * 1.9, spec['seed'] * 0.3))
        tone = 0.72 + 0.28 * swell
        if seam < 0.09 or crease > 0.92:
            tone *= 0.42
        joint = 0.0
        for j in ('knee', 'ankle', 'target'):
            joint = max(joint, math.exp(-(((s - joints[j]) / (socket * 0.6 if j == 'target' else 0.42)) ** 2)))
        under = 0.72 + 0.28 * max(0.0, math.cos(a))
        t = tone * under
        col = np.array([t * 0.98, t * (0.72 - 0.28 * (1 - swell)), t * (0.70 - 0.3 * (1 - swell))])
        dark = np.array([0.34, 0.035, 0.05])
        return tuple(col * (1 - 0.9 * joint) + dark * 0.9 * joint)

    order = ['hip', 'knee', 'target', 'ankle', 'tip']
    objs = {}
    for a, b in zip(order, order[1:]):
        s0, s1 = joints[a], joints[b]
        bm = bmesh.new()
        # Past the joint at each end, so a bend closes on flesh. The knob's all on knee's end.
        over_a = 0.0 if a == 'hip' else min(0.5, radius(s0) * 0.5)
        over_b = 0.0 if b == 'tip' else min(0.5, radius(s1) * 0.5)
        if a == 'target':
            over_a = socket * 0.55
        if b == 'target':
            over_b = socket * 0.85
        cols = tube(bm, ring_at, s0 - over_a, s1 + over_b, ds, sides, colour, lump)
        bm.verts.ensure_lookup_table()
        order_v = list(bm.verts)
        col_list = [cols[v] for v in order_v]
        p0, _d = on_line(pts, s_arr, s0)
        # Into the node's frame.
        for v in bm.verts:
            v.co.x -= p0[0]
            v.co.z -= p0[1]
        me = kit.mesh_from(f'{name}.{a}', bm, [flesh], smooth=True)
        kit.set_vcol_rgb(me, np.array(col_list, float))
        objs[a] = A.obj(me, a)
        objs[a]['s0'] = round(s0, 3)
    tip_empty = bpy.data.objects.new('tip', None)
    bpy.context.scene.collection.objects.link(tip_empty)
    objs['tip'] = tip_empty
    # The chain.
    prev = None
    for a in order:
        p, _d = on_line(pts, s_arr, joints[a])
        o = objs[a]
        o.location = (p[0], 0, p[1]) if prev is None else (p[0] - prev[0], 0, p[1] - prev[1])
        if a != 'hip':
            o.parent = objs[order[order.index(a) - 1]]
        prev = p
    # The eyes on what they ride on, in three's axes (Blender's x, z).
    for a, b in zip(order, order[1:]):
        p0, _d = on_line(pts, s_arr, joints[a])
        flat = []
        for s, phi, size, tilt, seed in eyes:
            if joints[a] <= s < joints[b]:
                c, d = on_line(pts, s_arr, s)
                flat += [round(float(c[0] - p0[0]), 3), round(float(c[1] - p0[1]), 3), round(float(d[0]), 3), round(float(d[1]), 3), round(radius(s), 3), round(phi, 3), round(size, 3), round(tilt, 3), round(seed, 3)]
        if flat:
            objs[a]['eyes'] = flat
    objs['target']['socket_size'] = round(socket, 3)
    objs['hip']['length'] = round(L, 3)
    kit_tris = sum(kit.tris(o.data) for o in objs.values() if o.type == 'MESH')
    return objs, kit_tris, L, joints, len(eyes)


def clear():
    """Empties the scene without A.begin(): that drops the kit's images from under it, and the lighter version's made in the same run."""
    for o in list(bpy.context.scene.objects):
        bpy.data.objects.remove(o)


def leg(name, budget=3000):
    kit = A.begin()
    objs, tris, L, joints, n_eyes = build_leg(kit, name)
    hi = max(p for p in joints.values())
    if 'nostill' in (sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []):
        A._check(kit, name, budget)
        A.export(name)
        print(f'ASSET {name}: {tris} tris')
    else:
        A.finish(kit, name, budget=budget, eye=(-hi * 0.2, -hi * 1.05, 8.0), look_at=(hi * 0.3, 0, 4.0), fov=60.0, ambient=(0.14, 0.17, 0.26))
    print(json.dumps({'leg': name, 'length': round(L, 2), 'eyes': n_eyes, 'joints': {k: round(v, 2) for k, v in joints.items()}}))
    clear()
    objs, tris2, *_rest = build_leg(kit, name, lite=True)
    A.export(name + '.lite')
    print(f'ASSET {name}.lite: {tris2} tris ({tris2 / tris:.0%})')
    _ = Vector
