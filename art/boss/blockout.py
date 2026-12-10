"""The final boss in grey, true size, on art/boss/road.py: the alarm run, armoury, ring, wall, dome, altar, and what's left of it in phase three. Every piece goes by its
name in art/boss/ASSETS.md through art/core/assetkit.py, so once assets land (BOSS_ASSETS=1) they stand in without anything else changing.

  blender --background --factory-startup --python art/boss/blockout.py                      builds art/out/boss-blockout.glb, art/out/boss-asset-counts.json
  blender --background --factory-startup --python art/boss/blockout.py -- stills [a,b|all]  and the rider's-eye stills, raw, in art/renders/boss/raw

then python3 art/boss/sheet.py for the look, the drawings and art/renders/boss/sheet.png. Grey and a dim blue light only: this is for the layout's approval, not its look.

Groups (City5.<name>), so the site can load and swap them: Run, Armoury, RingL1, RingL2, RingL3, Risers, Ramps, Gantries, Wall, Dome, Altar, Ruin (phase three: hidden
till then), Boss (the proxies, parked where they first show). ChamberProxy is stills-only and isn't exported.
"""
import json
import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
CORE = os.path.abspath(os.path.join(HERE, '..', 'core'))
sys.path[:0] = [CORE, HERE]
sys.dont_write_bytecode = True
if not os.environ.get('BOSS_ASSETS'):
    os.environ['SECTIONS_BLOCKOUT'] = '1'
import assetkit  # noqa: E402
import blockout as CB  # noqa: E402  (art/core/blockout.py: the stand-ins of the assets it reuses)
import kit  # noqa: E402
import road as R  # noqa: E402
import run_plan as PLAN  # noqa: E402

RAW = os.path.join(kit.ROOT_DIR, 'art', 'renders', 'boss', 'raw')
yaw = CB.yaw
MAT = {}
RED_LAMPS = []
WHITE_LAMPS = []


def mats():
    if not MAT:
        m = CB._m(kit)
        MAT.update({
            'grey': m['grey'],
            'dark': m['dark'],
            'hazard': m['hazard'],
            'red': kit.material('City5BlockoutAlarmRed', (1.0, 0.08, 0.05), 0.4, vcol=False, emission=(1.0, 0.06, 0.04), strength=6.0),
            'pale': kit.material('City5BlockoutPale', (0.55, 0.56, 0.58), 0.7, vcol=False),
            'glass': kit.material('City5BlockoutGlass', (0.1, 0.16, 0.3), 0.5, vcol=False, emission=(0.25, 0.42, 0.95), strength=0.32),
            'arc': kit.material('City5BlockoutArc', (0.5, 0.7, 1.0), 0.4, vcol=False, emission=(0.45, 0.7, 1.0), strength=2.2),
            'candle': kit.material('City5BlockoutCandle', (1.0, 0.7, 0.35), 0.4, vcol=False, emission=(1.0, 0.62, 0.26), strength=5.0),
            'eye': kit.material('City5BlockoutEye', (0.85, 0.72, 0.68), 0.6, vcol=False, emission=(0.55, 0.42, 0.38), strength=0.22),
            'iris': kit.material('City5BlockoutIris', (0.7, 0.05, 0.04), 0.4, vcol=False, emission=(0.8, 0.05, 0.04), strength=0.9),
        })
    return MAT


SLOTS = ('grey', 'dark', 'hazard', 'red', 'pale', 'glass', 'arc', 'candle', 'eye', 'iris')
IDX = {k: i for i, k in enumerate(SLOTS)}


def mesh(name, fn):
    m = mats()
    bm = bmesh.new()
    fn(bm)
    me = kit.mesh_from(name, bm, [m[k] for k in SLOTS], recalc=True)
    return me


def P(name, fn):
    return assetkit.use(kit, name, lambda: mesh(name, fn))


def wedge(bm, ri, ro, a0, a1, z0, z1, mat='grey', n=None, dz=0.0):
    """A curved box: radii ri..ro, angles a0..a1 (radians), heights z0..z1, the whole thing falling dz over its angle."""
    n = n or max(1, int(abs(a1 - a0) / (2.5 * R.DEG)))
    rings = []
    for i in range(n + 1):
        t = i / n
        a = a0 + (a1 - a0) * t
        c, s = math.cos(a), math.sin(a)
        h = dz * t
        rings.append([bm.verts.new((r * c, r * s, z + h)) for r, z in ((ri, z0), (ro, z0), (ro, z1), (ri, z1))])
    idx = IDX[mat]
    for p, q in zip(rings, rings[1:]):
        for k in range(4):
            j = (k + 1) % 4
            bm.faces.new((p[k], p[j], q[j], q[k])).material_index = idx
    bm.faces.new(list(reversed(rings[0]))).material_index = idx
    bm.faces.new(rings[-1]).material_index = idx


def rbox(bm, r, a, z, size, mat='grey'):
    """A box out at radius r, angle a, its x radial: size (radial, along the arc, high), z its base."""
    kit.add_box(bm, (r * math.cos(a), r * math.sin(a), z + size[2] / 2), size, IDX[mat], rot=Matrix.Rotation(a, 3, 'Z'))


def box(bm, c, size, mat='grey'):
    kit.add_box(bm, c, size, IDX[mat])


def beam(bm, p0, p1, w, h, mat='grey'):
    a, b = Vector(p0), Vector(p1)
    d = b - a
    q = d.to_track_quat('X', 'Z')
    res = bmesh.ops.create_cube(bm, size=1.0)
    M = Matrix.Translation((a + b) / 2) @ q.to_matrix().to_4x4() @ Matrix.Diagonal((d.length, w, h, 1.0))
    bmesh.ops.transform(bm, matrix=M, verts=res['verts'])
    for v in res['verts']:
        for f in v.link_faces:
            f.material_index = IDX[mat]


# --- The ring ------------------------------------------------------------------------------------------------------------------------------------------------
def _ramp_crossings(lv, r_edge):
    """Which 3.75 degree barrier segments a ramp crosses at this level and edge: left out."""
    z = R.LEVELS[lv]['z']
    out = set()
    for a in R.ARCS.values():
        if a.kind != 'ramp':
            continue
        s = a.sam
        for r, th, zz in zip(s['r'], s['th'], s['z']):
            if abs(zz - z) < 3.0 and abs(r - r_edge) < 6.6:
                out.add(int((th % (2 * math.pi)) / (3.75 * R.DEG)))
    return out


def deck_piece(lv):
    Rr = R.LEVELS[lv]['R']
    a = 7.5 * R.DEG

    def fn(bm):
        wedge(bm, Rr - R.ROAD_W, Rr + R.ROAD_W, 0, a, -2.5, 0.0)
        # The lane line, 3 on 6 off, as paint.
        arc = Rr * a
        n = int(arc // 9)
        for i in range(n):
            a0 = (i + 0.2) * a / n
            wedge(bm, Rr - 0.12, Rr + 0.12, a0, a0 + 3.0 / Rr, 0.0, 0.03, 'pale', n=1)
    return P(f'ring_deck_L{lv}', fn)


def _barrier(lv, side):
    Rr = R.LEVELS[lv]['R']
    r = Rr + (R.ROAD_W + 0.3 if side == 'out' else -R.ROAD_W - 0.3)
    a = 3.75 * R.DEG

    def fn(bm):
        wedge(bm, r - 0.3, r + 0.3, 0, a, 0.0, 0.75, 'dark')
        wedge(bm, r - 0.05, r + 0.05, 0, a, 0.75, 1.1, 'grey')
        rbox(bm, r, 0.0, 1.1, (0.3, 0.3, 0.4), 'red')
    return P(f'ring_barrier_L{lv}_{side}', fn), r


def place_ring():
    for lv, d in R.LEVELS.items():
        g = f'RingL{lv}'
        z = d['z']
        p = deck_piece(lv)
        for i in range(R.DECK_SEGS):
            p.put(R.world(0, 0, z), yaw(i * 7.5 * R.DEG), grp=g)
        for side in ('in', 'out'):
            b, r = _barrier(lv, side)
            skip = _ramp_crossings(lv, r)
            if lv == 1 and side == 'in':
                # (The gantries' mouths.)
                for deg in (0, 90, 180, 270):
                    k = int(deg / 3.75)
                    skip |= {(k - 1) % 96, k % 96}
            for i in range(96):
                if i not in skip and (lv != 3 or side != 'out' or not (i * 3.75 > 250 and i * 3.75 < 270)):
                    b.put(R.world(0, 0, z), yaw(i * 3.75 * R.DEG), grp=g)
        # Piers: two rows, from the pit's floor. Each deck stands on its own.
        h = z - 2.5 - R.FLOOR_Z

        def pier(bm, h=h):
            box(bm, (0, 0, h / 2), (3.4, 3.4, h))
        pp = P(f'ring_pier_L{lv}', pier)
        for k in range(24):
            for off in (-8.0, 8.0):
                a = (k + 0.5 * (off > 0)) * 15 * R.DEG
                x, y = (d['R'] + off) * math.cos(a), (d['R'] + off) * math.sin(a)
                pp.put(R.world(x, y, R.FLOOR_Z), yaw(a), grp=f'Piers{lv}')
    # The server walls: from a level's back up to the next deck.
    for lv, r in R.RISER.items():
        z0, z1 = R.LEVELS[lv]['z'], R.LEVELS[lv + 1]['z']

        def riser(bm, r=r, z0=z0, z1=z1):
            wedge(bm, r, r + 0.8, 0, 7.5 * R.DEG, 0.0, z1 - z0 - 0.3)
            for j in range(3):
                a = (j + 0.5) * 2.5 * R.DEG
                rbox(bm, r - 0.25, a, 3.0, (0.5, 4.5, z1 - z0 - 7.0), 'dark')
        p = P(f'riser_bay_L{lv}{lv + 1}', riser)
        for i in range(R.DECK_SEGS):
            p.put(R.world(0, 0, z0), yaw(i * 7.5 * R.DEG), grp='Risers')
    # L2's outriggers: what its stays leave past each edge, 8 m under it.
    def outrig(bm):
        Rr = R.LEVELS[R.SURVIVOR]['R']
        ri, ro = Rr - R.ROAD_W - R.OUTRIGGER, Rr + R.ROAD_W + R.OUTRIGGER
        rbox(bm, (ri + ro) / 2, 0.0, -9.0, (ro - ri, 2.4, 2.0))
    p = P('ring_outrigger_L2', outrig)
    for i in range(R.DECK_SEGS):
        p.put(R.world(0, 0, R.LEVELS[R.SURVIVOR]['z']), yaw(i * 7.5 * R.DEG), grp='RingL2')
    # Ramps: four kinds, each one mesh, turned to its places.
    for kind in R._KINDS:
        sam = R.ramp_samples(kind, 0.0)

        def ramp(bm, sam=sam):
            idx = range(0, len(sam['x']), 3)
            pts = [(sam['r'][i], sam['th'][i], sam['z'][i]) for i in idx] + [(sam['r'][-1], sam['th'][-1], sam['z'][-1])]
            rows = []
            for r, th, z in pts:
                c, s = math.cos(th), math.sin(th)
                rows.append([bm.verts.new(((r + o) * c, (r + o) * s, z + h)) for o, h in ((-5.9, -1.2), (5.9, -1.2), (5.9, 0.02), (-5.9, 0.02))])
            for p0, p1 in zip(rows, rows[1:]):
                for k in range(4):
                    j = (k + 1) % 4
                    bm.faces.new((p0[k], p0[j], p1[j], p1[k])).material_index = IDX['grey']
            bm.faces.new(list(reversed(rows[0])))
            bm.faces.new(rows[-1])
            # Rails, hazard kerbs (the plan's yellow).
            for o in (-6.1, 6.1):
                for (r0, t0, z0), (r1, t1, z1) in zip(pts, pts[1:]):
                    beam(bm, ((r0 + o) * math.cos(t0), (r0 + o) * math.sin(t0), z0 + 0.5), ((r1 + o) * math.cos(t1), (r1 + o) * math.sin(t1), z1 + 0.5), 0.3, 1.1, 'hazard')
        p = P(f'ramp_{kind}', ramp)
        for i, (deg, typ) in enumerate(R.PLACES):
            if kind in R._AT_PLACE[typ]:
                p.put(R.world(0, 0, 0), yaw((deg - R.RAMP_ARC / 2) * R.DEG), grp='Ramps')
    # The pit's rim, shelf and floor.
    def rim(bm):
        wedge(bm, R.PIT_R, R.LEVELS[1]['R'] - R.ROAD_W, 0, 7.5 * R.DEG, -2.5, -0.2)
        wedge(bm, R.PIT_R - 0.6, R.PIT_R, 0, 7.5 * R.DEG, R.FLOOR_Z, 1.0, 'dark')
    p = P('pit_rim', rim)
    for i in range(R.DECK_SEGS):
        p.put(R.world(0, 0, 0), yaw(i * 7.5 * R.DEG), grp='RingL1')

    def floor(bm):
        kit.lathe(bm, [(0.1, 0.0), (R.WALL_R + 2, 0.0)], seg=96, mat=IDX['dark'])
        bmesh.ops.translate(bm, vec=(0, 0, -0.2), verts=bm.verts)
    P('pit_floor', floor).put(R.world(0, 0, R.FLOOR_Z), grp='Altar')


def place_wall():
    a = 360.0 / R.BAYS * R.DEG

    def frame(bm):
        for e in (0.0, a):
            rbox(bm, R.WALL_R + (R.NICHE_R - R.WALL_R) / 2, e, 0.0, (R.NICHE_R - R.WALL_R, 3.0, R.SPRING_Z - 60.0), 'grey')
        wedge(bm, R.NICHE_R, R.NICHE_R + 2.0, 0, a, 0.0, R.SPRING_Z - 60.0, 'dark')
        wedge(bm, R.WALL_R, R.NICHE_R, 0, a, R.SPRING_Z - 60.0 - 8.0, R.SPRING_Z - 60.0)

    def statue(bm):
        frame(bm)
        m = a / 2
        rbox(bm, R.WALL_R + 10.0, m, 0.0, (10.0, 16.0, 2.5))
        rbox(bm, R.WALL_R + 10.0, m, 2.5, (7.0, 14.0, 32.0), 'pale')
        rbox(bm, R.WALL_R + 10.0, m, 34.5, (5.0, 10.0, 8.0), 'pale')
        rbox(bm, R.WALL_R + 9.0, m, 42.5, (4.0, 5.5, 5.5), 'pale')
        rbox(bm, R.WALL_R + 4.8, m, 11.0, (0.4, 3.0, 18.0), 'arc')

    def window(bm):
        frame(bm)
        m = a / 2
        rbox(bm, R.WALL_R + 12.0, m, 3.0, (0.6, 15.0, 40.0), 'glass')
        rbox(bm, R.WALL_R + 12.0, m, 43.0, (0.6, 9.0, 5.0), 'glass')

    def servers(bm):
        frame(bm)
        for i in range(3):
            am = (i + 0.5) * a / 3
            rbox(bm, R.WALL_R + 8.0, am, 0.0, (12.0, 5.6, 48.0), 'dark')
            rbox(bm, R.WALL_R + 1.9, am, 3.0, (0.2, 3.6, 40.0), 'glass')

    kinds = (P('wall_bay_statue', statue), P('wall_bay_servers', servers), P('wall_bay_window', window))
    pat = (0, 1, 2, 1)
    for i in range(R.BAYS):
        if i in R.PORTAL_BAYS:
            continue
        kinds[pat[i % 4]].put(R.world(0, 0, 60.0), yaw(i * a), grp='Wall')

    def portal(bm):
        # Three bays wide: jambs, a lintel over the road's line, the throat's mouth behind.
        aa = len(R.PORTAL_BAYS) * a
        rbox(bm, R.WALL_R + 10, 0.0, 0.0, (20, 3.0, 60.0))
        rbox(bm, R.WALL_R + 10, aa, 0.0, (20, 3.0, 60.0))
        wedge(bm, R.WALL_R, R.NICHE_R + 2, 0, aa, 12.0, 60.0)
    P('wall_portal', portal).put(R.world(0, 0, 60.0), yaw(R.PORTAL_BAYS[0] * a), grp='Wall')

    def under(bm):
        wedge(bm, R.WALL_R, R.WALL_R + 2.0, 0, 7.5 * R.DEG, 0.0, 100.0, 'dark')
        wedge(bm, R.LEVELS[3]['R'] + R.ROAD_W, R.WALL_R, 0, 7.5 * R.DEG, 97.5, 99.8)
    p = P('wall_under', under)
    for i in range(R.DECK_SEGS):
        p.put(R.world(0, 0, R.FLOOR_Z), yaw(i * 7.5 * R.DEG), grp='Wall')

    def fin(bm):
        rbox(bm, (R.NICHE_R + R.SHELL_R) / 2, 0.0, 0.0, (R.SHELL_R - R.NICHE_R, 6.0, 90.0))
    p = P('wall_buttress', fin)
    for i in range(16):
        if i != 10:   # (the throat comes through there)
            p.put(R.world(0, 0, 25.0), yaw((i * 22.5 + 11.25) * R.DEG), grp='Wall')


def dome_prof(r):
    return R.SPRING_Z + (R.DOME_Z - R.SPRING_Z) * math.sqrt(max(0.0, 1 - (r / R.WALL_R) ** 2))


def place_dome():
    rs = list(np.linspace(R.WALL_R + 2, R.OCULUS_R, 16))

    def rib(bm):
        for r0, r1 in zip(rs, rs[1:]):
            beam(bm, (r0, 0, dome_prof(min(r0, R.WALL_R)) - 1.5), (r1, 0, dome_prof(r1) - 1.5), 3.0, 4.0)
    p = P('dome_rib', rib)
    for i in range(R.DOME_RIBS):
        p.put(R.world(0, 0, 0), yaw(i * 15 * R.DEG), grp='Dome')

    def web(bm):
        n = 8
        for r0, r1 in zip(rs, rs[1:]):
            z0, z1 = dome_prof(min(r0, R.WALL_R)), dome_prof(r1)
            row0 = [bm.verts.new((r0 * math.cos(i * 15 * R.DEG / n), r0 * math.sin(i * 15 * R.DEG / n), z0)) for i in range(n + 1)]
            row1 = [bm.verts.new((r1 * math.cos(i * 15 * R.DEG / n), r1 * math.sin(i * 15 * R.DEG / n), z1)) for i in range(n + 1)]
            for i in range(n):
                bm.faces.new((row0[i], row0[i + 1], row1[i + 1], row1[i])).material_index = IDX['dark']
        # Tiers of ribs across it.
        for rr in (200.0, 150.0, 95.0, 55.0):
            wedge(bm, rr - 1.2, rr + 1.2, 0, 15 * R.DEG, dome_prof(rr) - 3.5, dome_prof(rr) - 1.0, 'grey', n=4)
    p = P('dome_web_15', web)
    for i in range(R.DOME_RIBS):
        p.put(R.world(0, 0, 0), yaw(i * 15 * R.DEG), grp='Dome')

    def oculus(bm):
        for a0 in range(0, 360, 45):
            wedge(bm, R.OCULUS_R - 5.0, R.OCULUS_R + 1.0, a0 * R.DEG, (a0 + 45) * R.DEG, 0.0, 3.0, 'grey', n=4)
        kit.lathe(bm, [(0.1, 2.0), (R.OCULUS_R - 5.0, 2.0)], seg=32, mat=IDX['glass'])
    P('dome_oculus', oculus).put(R.world(0, 0, dome_prof(R.OCULUS_R) - 1.0), grp='Dome')


def place_altar():
    def lath(bm, prof, seg=16):
        kit.lathe(bm, prof, seg=seg)

    def base(bm):
        lath(bm, [(R.ALTAR_BASE_R + 6, -40.0), (R.ALTAR_BASE_R + 6, -6.0), (R.ALTAR_BASE_R + 6, 0.0), (R.ALTAR_BASE_R - 8, 0.0), (R.ALTAR_BASE_R - 12, 16.0)], seg=8)
        for i in range(8):
            rbox(bm, R.ALTAR_BASE_R + 1, i * 45 * R.DEG + 22.5 * R.DEG, 0.0, (8.0, 8.0, 30.0))

    def body(bm):
        lath(bm, [(R.ALTAR_BODY_R + 4, 16.0), (R.ALTAR_BODY_R, 24.0), (R.ALTAR_BODY_R - 1.5, 62.0), (R.ALTAR_BODY_R - 4.0, 92.0), (R.ALTAR_BODY_R - 8, 100.0)], seg=12)
        # The glowing heart, set in it.
        for i in range(4):
            rbox(bm, R.ALTAR_BODY_R - 1.0, i * 90 * R.DEG, 30.0, (1.0, 10.0, 30.0), 'arc')

    def helix(bm):
        # The ramp round the body, two turns, as the concepts: nobody rides it.
        path = [(R.ALTAR_BODY_R + 5.0, t * 4 * math.pi, 20.0 + t * 76.0) for t in np.linspace(0, 1, 49)]
        for (r0, a0, z0), (r1, a1, z1) in zip(path, path[1:]):
            beam(bm, (r0 * math.cos(a0), r0 * math.sin(a0), z0), (r1 * math.cos(a1), r1 * math.sin(a1), z1), 5.0, 1.0, 'pale')

    def spire(bm):
        lath(bm, [(R.ALTAR_BODY_R - 8, 100.0), (9.0, 104.0), (6.0, 128.0), (3.0, 146.0), (0.3, R.ALTAR_TOP)], seg=8)
        for i in range(8):
            rbox(bm, 13.5, i * 45 * R.DEG, 96.0, (2.0, 2.0, 22.0))

    P('altar_base', base).put(R.world(0, 0, 0), grp='Altar')
    P('altar_body', body).put(R.world(0, 0, 0), grp='Altar')
    P('altar_helix', helix).put(R.world(0, 0, 0), grp='Altar')
    P('altar_spire', spire).put(R.world(0, 0, 0), grp='Altar')

    r0, r1 = R.PIT_R, R.ALTAR_BASE_R + 4.0

    def wide(bm):
        # Road width, or the shrine can't cross: thin in depth, a truss under, one pier.
        box(bm, ((r0 + r1) / 2, 0, -0.6), (r0 - r1, R.ROAD_W, 1.2))
        for o in (-6.0, 6.0):
            box(bm, ((r0 + r1) / 2, o, 0.4), (r0 - r1, 0.3, 1.0), 'dark')
            box(bm, ((r0 + r1) / 2, o * 0.8, -3.0), (r0 - r1, 0.5, 3.0), 'dark')
        box(bm, ((r0 + r1) / 2, 0, (R.FLOOR_Z - 4.0) / 2), (5.0, 8.0, -R.FLOOR_Z - 4.0))

    def thin(bm):
        box(bm, ((r0 + r1) / 2, 0, -0.4), (r0 - r1, 4.6, 0.8))
        for o in (-2.3, 2.3):
            box(bm, ((r0 + r1) / 2, o, 0.5), (r0 - r1, 0.15, 1.0), 'dark')
    w, t = P('gantry_wide', wide), P('gantry_thin', thin)
    for deg in (0, 90, 180, 270):
        w.put(R.world(0, 0, 0), yaw(deg * R.DEG), grp='Gantries')
    for deg in (45, 135, 225, 315):
        t.put(R.world(0, 0, 0), yaw(deg * R.DEG), grp='Gantries')


# --- The alarm run ------------------------------------------------------------------------------------------------------------------------------------------
RUN_DRESS = {'steam': [], 'sparks': [], 'moves': []}


def _height(co, dz):
    """How far a point of a spiral piece stands over its deck, and its radius and angle."""
    a = math.atan2(co.y, co.x)
    return co.z - a / (10 * R.DEG) * dz, math.hypot(co.x, co.y), a


def _cut(me, gone):
    """A piece without the faces `gone(centre)` picks: the rest keep their place on the atlas."""
    bm = bmesh.new()
    bm.from_mesh(me)
    kill = [f for f in bm.faces if gone(f.calc_center_median())]
    bmesh.ops.delete(bm, geom=kill, context='FACES')
    bm.to_mesh(me)
    bm.free()


def _spiral_variants(pd, pi_, pw, dz):
    """The three pieces, each with its light turned down and with what's come off it. Same atlas, same bake, instanced as ever. A deck's seen lit wet, so it keeps more of its base than a wall."""
    ri, ro = R.RUN['helix_R'] - R.LANE, R.RUN['helix_R'] + R.LANE
    kerb_top = 0.95
    wall_r = ro + 0.4

    def lit(piece, light, tag, cut=None):
        src = piece.parts[0][0].materials[0] if piece.parts else None
        remap = {}
        if light and src is not None:
            k = {'dim': 0.5, 'dark': 0.2}[light]
            remap = {src.name: assetkit.copy_material(src, src.name + {'dim': 'Dim', 'dark': 'Dark'}[light], k, base=k)}
        if not light and not cut:
            return piece
        return assetkit.variant(kit, piece, f'{light}{tag}' or 'v', remap, cut)

    def no_line(me, _l):
        _cut(me, lambda co: 0.004 < _height(co, dz)[0] < 0.03 and ri + 1.7 < _height(co, dz)[1] < ri + 2.3)

    def kerb(me, _l):
        _cut(me, lambda co: _height(co, dz)[0] > kerb_top + 0.02)

    def bent(me, _l):
        # The rails and posts wrenched out over the void and dropping: the more the higher up and the further along.
        for v in me.vertices:
            h, r, a = _height(v.co, dz)
            if h <= kerb_top + 0.02:
                continue
            t = a / (10 * R.DEG)
            pull = (h - kerb_top) * (0.8 + 3.2 * t)
            r2 = r - pull
            v.co.x, v.co.y = r2 * math.cos(a), r2 * math.sin(a)
            v.co.z -= 0.55 * pull * pull

    def bare(me, _l):
        _cut(me, lambda co: _height(co, dz)[1] < wall_r - 0.03 and 0.7 < _height(co, dz)[0] < 5.4)

    def nocable(me, _l):
        _cut(me, lambda co: _height(co, dz)[1] < wall_r - 0.03 and 9.0 < _height(co, dz)[0] < 14.0)

    # (Only the ones wanted: each is a mesh in the file.)
    class Made(dict):
        def __init__(self, fn):
            super().__init__()
            self.fn = fn

        def __missing__(self, key):
            self[key] = self.fn(*key)
            return self[key]

    return (
        Made(lambda li, w: lit(pd, li, 'Worn' if w else '', no_line if w else None)),
        Made(lambda li, c: lit(pi_, li, c, {'': None, 'kerb': kerb, 'bent': bent}[c])),
        Made(lambda li, c: lit(pw, li, c, {'': None, 'bare': bare, 'nocable': nocable}[c])),
    )


def _pier_piece(pw):
    """A great square pier in the void, one lap high, on the wall's own atlas: its faces mapped on to the bake's biggest plain stretch. Origin at its foot's centre; its road face toward +X."""
    me = pw.parts[0][0]
    uv = me.uv_layers.active.data
    biggest = max(me.polygons, key=lambda f: f.area)
    us = [uv[i].uv.x for i in biggest.loop_indices]
    vs = [uv[i].uv.y for i in biggest.loop_indices]
    u0, u1, v0, v1 = min(us), max(us), min(vs), max(vs)
    w, d, H = 3.2, 5.0, R.RUN['lap_drop']
    bm = bmesh.new()
    lay = bm.loops.layers.uv.new('UVMap')
    pts = [(sx * w / 2, sy * d / 2) for sx, sy in ((1, 1), (-1, 1), (-1, -1), (1, -1))]
    for i in range(4):
        (x0, y0), (x1, y1) = pts[i - 1], pts[i]
        f = bm.faces.new([bm.verts.new(p) for p in ((x0, y0, 0.0), (x1, y1, 0.0), (x1, y1, H), (x0, y0, H))])
        for lp, (a, b) in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
            lp[lay].uv = (u0 + (u1 - u0) * a, v0 + (v1 - v0) * b)
    bm.normal_update()
    res = kit.mesh_from('spiral_pier', bm, [me.materials[0]], recalc=False)
    return assetkit.Piece(kit, 'spiral_pier', [(res, Matrix.Identity(4), 'spiral_pier')], pw.source)


def _alarm_stencil(which):
    """One of art/boss/assets/alarm_stencil.py's plates, by its name: S1, S2, S3, chevrons."""
    key = f'_stencil_{which}'
    if key in assetkit._pieces:
        return assetkit._pieces[key]
    p = None
    if assetkit.have('alarm_stencil'):
        whole = assetkit.use(kit, 'alarm_stencil', lambda: None)
        parts = [q for q in whole.parts if q[2] == f'stencil_{which}' or q[2].startswith(f'stencil_{which}.')]
        if parts:
            p = assetkit.Piece(kit, f'stencil_{which}', parts, 'asset')
    if p is None:
        p = CB.stencil(kit, 5)
    assetkit._pieces[key] = p
    return p


def _place_spiral_dress(r, c, a0, dz, Rh, n, seg, pw, q):
    """What's on the spiral besides the road: art/boss/run_plan.py's lists. Its effects and moving pieces go to the site as RUN_DRESS (public/models/boss/run_dress.json)."""
    G = 'RunDress'
    ri, ro = Rh - R.LANE, Rh + R.LANE
    wall_r = ro + 0.4
    pitch = math.atan(q['lap_drop'] / (2 * math.pi * Rh))
    RUN_DRESS.update({'steam': [], 'sparks': [], 'moves': []})
    RUN_DRESS['air'] = []

    def at(k, radius, over=0.0):
        a = a0 + k * seg
        return (c[0] + radius * math.cos(a), c[1] + radius * math.sin(a), c[2] + k * dz + over), a

    def along(a):
        """Heading down the road at angle a, its slope with it."""
        return yaw(a + math.pi / 2, pitch)

    def road_s(k):
        return float(np.interp(r['p']['helix0'] + Rh * k * seg, r['plan'], r['fx'])) + r['end']['s0']

    three = lambda p: [round(p[0], 2), round(p[2], 2), round(-p[1], 2)]  # noqa: E731
    p_ = lambda name: CB.piece(kit, name)  # noqa: E731
    get = bpy.data.materials.get
    b = p_('light_beacon_red')
    dead = assetkit.variant(kit, b, 'dead', {k: v for k, v in {'City5LampGlowRed': assetkit.copy_material(get('City5LampGlowRed'), 'City5LampDeadGlow', 0.05), 'City5LampHotRed': assetkit.copy_material(get('City5LampHotRed'), 'City5LampDeadHot', 0.015)}.items() if v})
    for row in PLAN.KERB_LAMPS:
        k, size = row[0], row[1]
        loc, _a = at(k, ri - 0.25, 0.9)
        if len(row) > 2:
            dead.put(loc, (0.0, 0.0, 0.0), size, grp=G)
        else:
            b.put(loc, (0.0, 0.0, 0.0), size, grp=G)
            RED_LAMPS.append((loc[0], loc[1], loc[2] + 1.0, 200.0 * size))
    for k, over, size in PLAN.WALL_LAMPS:
        loc, a = at(k, wall_r - 0.4, over)
        b.put(loc, yaw(a), size, grp=G)
        RED_LAMPS.append((loc[0] - math.cos(a) * 2, loc[1] - math.sin(a) * 2, loc[2], 300.0))
    # Work lamps: faces the road, across it.
    work = p_('light_white_cage')
    work_flick = assetkit.variant(kit, work, 'flick', {k: v for k, v in {'City5Panel': assetkit.copy_material(get('City5Panel'), 'City5FlickPanel')}.items() if v})
    for k, over, failing in PLAN.WORK_LAMPS:
        loc, a = at(k, wall_r, over)
        (work_flick if failing else work).put(loc, yaw(a + math.pi / 2), grp=G)
        WHITE_LAMPS.append((loc[0] - math.cos(a) * 3, loc[1] - math.sin(a) * 3, loc[2], 220.0))
    # Light on the wet.
    pools = {}
    for colour, k, out, long_, wide in PLAN.POOLS:
        pools.setdefault(colour, CB.pool(kit, colour))
        loc, a = at(k + 0.5, Rh + out, 0.06)
        pools[colour].put(loc, along(a), (long_, wide, 1.0), grp=G)
    # Piers, in the void, beams across to them.
    pier = _pier_piece(pw)
    pier_r = ri - 0.5 - 2.0
    for k, what in PLAN.PIERS:
        loc, a = at(k, pier_r, -2.0)
        pier.put(loc, yaw(a), grp=G)
        if what:
            spot, _ = at(k, pier_r + 1.66, 5.2)
            _alarm_stencil(what).put(spot, yaw(a + math.pi / 2), 1.1, grp=G)
    for k, what, over, size in PLAN.STENCILS:
        loc, a = at(k, wall_r - 0.06, over)
        _alarm_stencil(what).put(loc, yaw(a - math.pi / 2), size, grp=G)
    for k in PLAN.BEAMS:
        loc, a = at(k, (pier_r + wall_r) / 2, 11.0)
        p_('stair_beam_low').put(loc, yaw(a + math.pi / 2), (1.0, (wall_r - pier_r) / 14.0, 1.0), grp=G)
    # On the wall.
    for k, name, over in PLAN.WALL_PIECES:
        if name in ('pipe_big_12', 'pipe_cluster_12', 'cable_tray_12'):
            loc, a = at(k, wall_r - (1.0 if name == 'pipe_big_12' else 0.1), over)
            # (Their backs to the wall, which is on the road's right: mirrored for a cluster or a tray, whose fronts are modelled to the left.)
            p_(name).put(loc, along(a), (1.0, -1.0, 1.0) if name != 'pipe_big_12' else 1.0, grp=G)
        else:
            loc, a = at(k, wall_r, over)
            p_(name).put(loc, yaw(a + math.pi / 2), grp=G)
    for k in PLAN.DANGLES:
        loc, a = at(k, wall_r - 0.6, 15.0)
        p_('cable_bundle_12').put(loc, yaw(a + math.pi / 2, math.radians(85.0)), grp=G)
    # Sheared pipes that blow.
    for k, over in PLAN.STEAM:
        loc, a = at(k, wall_r - 0.5, over)
        p_('pipe_broken').put(loc, yaw(a + math.pi), grp=G)
        RUN_DRESS['steam'].append({'s': round(road_s(k), 1), 'at': three(loc), 'dir': [round(-math.cos(a), 3), 0.12, round(math.sin(a), 3)]})
    for k, where, over in PLAN.SPARKS:
        loc, _a = at(k, ri + 0.3 if where == 'kerb' else wall_r - 0.5, over)
        RUN_DRESS['sparks'].append({'s': round(road_s(k), 1), 'at': three(loc)})
    for k, haze, near, far, light, fill in PLAN.AIR:
        RUN_DRESS['air'].append({'s': round(road_s(k), 1), 'haze': haze, 'near': near, 'far': far, 'light': light, 'fill': fill})
    # (What's only here at the pixel's size needn't bring its full texture.)
    for img in bpy.data.images:
        for name, size in (('larm_stencil', 256), ('eavy_rust', 128), ('limy_concrete', 128), ('ark_steel', 128), ('aint_grey', 128), ('et_concrete', 128)):
            if name in img.name and img.size[0] > size:
                img.scale(size, size)
    # What moves, the stairwell's own: over the road's centre, as they're modelled, or falling in the void.
    for k, asset, a_, b_ in PLAN.MOVES:
        s = road_s(k)
        if asset == 'debris_set':
            loc, a = at(k, ri - 8.0, 6.0)
        else:
            loc, a = at(k, Rh, {'beam_swing': 13.0, 'shutter_slam': 12.5}[asset])
        RUN_DRESS['moves'].append({'asset': asset, 'at': three(loc), 'yaw': round(a + math.pi / 2, 4), 'from': round(s + a_, 1), 'to': round(s + b_, 1)})
    _merge_dress(G)


def _merge_dress(group):
    """All of the spiral's dressing as one mesh in the Run group: a draw call a material, not one for each piece in each of the site's cells. Lamps and all keep their materials, so they still pulse and fail by name."""
    holder = kit.group(group)
    objs = [o for o in holder.children if o.type == 'MESH']
    for o in objs:
        o.data = o.data.copy()
    bpy.context.view_layer.update()
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    merged = bpy.context.view_layer.objects.active
    world = merged.matrix_world.copy()
    merged.parent = kit.group('Run')
    merged.matrix_world = world
    merged.name = f'{kit.PREFIX}.spiral_dress.i'
    bpy.data.objects.remove(holder)
    del kit._groups[group]


def place_run():
    r = R.get_run()
    q = R.RUN
    e = r['end']
    # The plate over the kerb, then the service road down: one strip, on the axis.
    lip = r['p']['lip']
    h = r['p']['helix0']
    plan, au, av, ah = r['plan'], r['axis_u'], r['axis_v'], r['axis_h']

    def strip(p0, p1, zf, name, half=4.0, rail=True, mat='grey'):
        def fn(bm):
            ps = np.linspace(p0, p1, max(2, int((p1 - p0) / 6.0) + 1))
            rows = []
            for p in ps:
                u, v, hh = (np.interp(p, plan, c) for c in (au, av, ah))
                nx, ny = -math.sin(hh), math.cos(hh)
                z = zf(p)
                x, y, zz = R.run_world(u, v, z)
                rows.append([(x + nx * o, y + ny * o, zz + d) for o, d in ((-half, -0.6), (half, -0.6), (half, 0.0), (-half, 0.0))])
            vs = [[bm.verts.new(c) for c in row] for row in rows]
            for a, b in zip(vs, vs[1:]):
                for k in range(4):
                    j = (k + 1) % 4
                    bm.faces.new((a[k], a[j], b[j], b[k])).material_index = IDX[mat]
            bm.faces.new(list(reversed(vs[0])))
            bm.faces.new(vs[-1])
            if rail:
                for a, b in zip(rows, rows[1:]):
                    for k in (2, 3):
                        beam(bm, (a[k][0], a[k][1], a[k][2] + 0.6), (b[k][0], b[k][1], b[k][2] + 0.6), 0.2, 1.2, 'dark')
        return P(name, fn)

    land_z = q['land_z']
    strip(lip - q['plate_len'], lip, lambda p: q['plate_h'] * (p - (lip - q['plate_len'])) / q['plate_len'], 'alarm_kerb_plate', half=5.0, rail=False, mat='hazard').put((0, 0, 0), grp='Run')
    strip(lip + 4.0, h, lambda p: land_z - (p - lip) * q['slope'], 'alarm_service_road').put((0, 0, 0), grp='Run')
    # The spiral: pieces of 10 degrees, turned and dropped.
    Rh = q['helix_R']
    seg = 10 * R.DEG
    dz = -q['lap_drop'] / 36.0

    def deck(bm):
        wedge(bm, Rh - R.LANE, Rh + R.LANE, 0, seg, -1.5, 0.0, n=2, dz=dz)

    def rail_in(bm):
        wedge(bm, Rh - R.LANE - 0.5, Rh - R.LANE, 0, seg, 0.0, 0.9, 'hazard', n=2, dz=dz)
        wedge(bm, Rh - R.LANE - 0.28, Rh - R.LANE - 0.2, 0, seg, 0.9, 1.5, 'grey', n=2, dz=dz)

    def wall_out(bm):
        wedge(bm, Rh + R.LANE + 0.4, Rh + R.LANE + 1.6, 0, seg, -2.0, q['lap_drop'] + 2.0, 'grey', n=2, dz=dz)
        wedge(bm, Rh + R.LANE - 0.5, Rh + R.LANE + 0.4, 0, seg, 0.0, 1.0, 'dark', n=2, dz=dz)
    pd, pi_, pw = P('spiral_deck_10', deck), P('spiral_rail_in_10', rail_in), P('spiral_wall_10', wall_out)
    c = R.run_world(r['helix_centre'][0], r['helix_centre'][1], q['helix_z'])
    i0 = int(np.searchsorted(plan, h))
    a0 = ah[i0] - math.pi / 2
    turn = 2 * math.pi * q['laps'] - math.radians(q['head'])
    n = int(math.ceil(turn / seg))
    # Each piece as art/boss/run_plan.py has it: how lit, what's left of its rail and pipes.
    decks, rails, walls = _spiral_variants(pd, pi_, pw, dz)
    light_of = lambda k: next((w for k0, k1, w in PLAN.LIGHT if k0 <= k < k1), '')  # noqa: E731
    for k in range(n):
        a = a0 + k * seg
        z = c[2] + k * dz
        loc = (c[0], c[1], z)
        light = light_of(k)
        # (Each variant's a draw call in every cell it's in, so few of them: the lane's only worn where it's dim or dark, the wall's only stripped in the dark.)
        decks[(light, bool(light))].put(loc, yaw(a), grp='Run')
        rail = PLAN.RAIL.get(k, '')
        if rail != 'gap':
            # (The few wrecked ones go in with the dressing, _merge_dress.)
            rails[('dark' if light == 'dark' or rail else light and 'dark', rail)].put(loc, yaw(a), grp='RunDress' if rail else 'Run')
        if k < n - 2:
            walls[(light, {'dim': 'nocable', 'dark': 'bare'}.get(light, ''))].put(loc, yaw(a), grp='Run')
    _place_spiral_dress(r, c, a0, dz, Rh, n, seg, pw, q)
    # The wall's lid over the first lap, and the shaft's foot.
    def lid(bm):
        wedge(bm, 0.5, Rh + R.LANE + 2, 0, 2 * math.pi, 0.0, 1.0, 'dark', n=36)
    P('spiral_lid', lid).put((c[0], c[1], c[2] + q['lap_drop'] + 2.0), grp='Run')
    P('spiral_floor', lid).put((c[0], c[1], c[2] - q['laps'] * q['lap_drop'] - q['lap_drop'] * abs(math.radians(q['head'])) / (2 * math.pi) - 6.0), grp='Run')
    # The gates and traps, on their marks, as they are mid-slam.
    def gate(bm):
        # Two leaves across the road, their gap off-centre: origin on the road's centre, +Y to its left, standing 12 high, hazard along the feet. Gap's +2.6: mirrored for the other side.
        box(bm, (0, 5.0, 6.0), (1.2, 4.8, 12.0))
        box(bm, (0, -2.7, 6.0), (1.2, 7.2, 12.0))
        box(bm, (-0.7, 5.0, 2.4), (0.2, 4.8, 1.6), 'hazard')
        box(bm, (-0.7, -2.7, 2.4), (0.2, 7.2, 1.6), 'hazard')
        box(bm, (0, 0, 13.0), (2.0, 12.0, 2.0), 'dark')

    def trap(bm):
        # A floor plate lifted, hinged on its far edge, a grate pit under: origin at the road's centre, on the side it blocks.
        beam(bm, (-5, 2.2, 0.0), (1.0, 2.2, 2.6), 5.0, 0.4, 'grey')
        box(bm, (-3, 2.2, 0.03), (8, 5.0, 0.06), 'dark')
    gp, tp = P('alarm_gate_slam', gate), P('alarm_floor_trap', trap)
    # (Both modelled on the road's centre: the line weaves through the gate's gap, and past the plate.)
    for g, s in zip(R.GATE_PLAN, r['gates']):
        _c, _f, t, _u, _r = R.run_frame(s)
        h_ = math.atan2(t[1], t[0])
        gp.put(tuple(R.run_centre(s)), yaw(h_), (1.0, float(g['side']), 1.0), grp='RunMoving')
    for tr, s in zip(R.TRAP_PLAN, r['traps']):
        _c, _f, t, _u, _r = R.run_frame(s)
        h_ = math.atan2(t[1], t[0])
        tp.put(tuple(R.run_centre(s)), yaw(h_), (1.0, -float(tr['side']), 1.0), grp='RunMoving')

    # The level run to the armoury, the armoury, the throat: all heading +X on the line.
    beacon = CB.piece(kit, 'light_beacon_red')

    def tunnel(bm):
        box(bm, (6, 0, -0.5), (12, 16, 1.0))
        for o in (-8.0, 8.0):
            box(bm, (6, o, 5.5), (12, 0.8, 11.0))
        box(bm, (6, 0, 11.3), (12, 16.8, 0.6), 'dark')
    tn = P('run_tunnel_12', tunnel)
    base = lambda p: R.run_world(np.interp(p, plan, au), np.interp(p, plan, av), r['z_level'])  # noqa: E731
    p1 = r['p']['helix1']
    for i in range(int((r['p']['door'] - p1) // 12)):
        tn.put(base(p1 + i * 12.0), grp='Run')
        if i % 3 == 1:
            lo = base(p1 + i * 12.0 + 6)
            beacon.put((lo[0], lo[1] + 7.2, lo[2] + 5), grp='Run')
            RED_LAMPS.append((lo[0], lo[1] + 5.5, lo[2] + 5, 180.0))
    door = base(r['p']['door'])
    place_armoury(door, base, r, beacon)
    # The throat, from the exit shutter to the wall's face: straight, sealed by the exit shutter till it bursts.
    px = r['p']['exit']
    for i in range(int(q['throat'] // 12) + 1):
        tn.put(base(px + i * 12.0), grp='Armoury')
    # Its deck and rails on over the shelf, to where it meets L3's road (and the road's edge is left open).
    d = R.ROAD_W

    def apron(bm):
        L = r['length'] - r['s_wall']
        box(bm, (L / 2, 0, -0.5), (L, d + 4.0, 1.0))
    P('run_apron', apron).put(base(r['p']['wall']), grp='Armoury')


def place_armoury(door, base, r, beacon):
    """concept-boss-armoury: a wet red-lit bay, lockers left, cages right, a half-raised shutter ahead with the racks behind it."""
    q = R.RUN
    F, Bk = q['front_bay'], q['back_bay']

    def shell_front(bm):
        W, H = 15.0, 17.0
        box(bm, (F / 2, 0, -0.5), (F, 2 * W, 1.0))
        box(bm, (F / 2, 0, H + 0.3), (F, 2 * W, 0.6), 'dark')
        for o in (-W, W):
            box(bm, (F / 2, o, H / 2), (F, 0.8, H))
        # The way in, and the far wall round the shutter's opening (20 wide, 6 high).
        for o in (-1, 1):
            box(bm, (0, o * 12, H / 2), (0.8, 6, H))
            box(bm, (F, o * 12.5, H / 2), (0.8, 5, H))
        box(bm, (0, 0, 14), (0.8, 18, 6))
        box(bm, (F, 0, 11.5), (0.8, 20, 11), 'grey')

    def lockers(bm):
        for i in range(8):
            box(bm, (i * 2.4 + 1.2, 0, 2.8), (2.2, 1.6, 5.6), 'dark' if i % 3 else 'grey')
        box(bm, (9.6, 0.1, 3.2), (19.2, 1.7, 0.8), 'hazard')

    def cages(bm):
        for i in range(4):
            box(bm, (i * 5 + 2.5, 0, 4.2), (4.6, 2.4, 8.4), 'dark')
            for z in (2.2, 4.4, 6.6):
                box(bm, (i * 5 + 2.5, 0, z), (4.6, 2.5, 0.15))

    def crates(bm):
        for i, (x, y, w, h) in enumerate(((0, 0, 3, 1.6), (3.2, 0, 3, 1.6), (0.2, 0.2, 2.6, 3.0), (6.6, 0, 2.2, 1.2))):
            box(bm, (x + w / 2, y, h / 2), (w, 2.4, h), 'dark' if i % 2 else 'grey')

    def shutter(bm):
        # 20 wide, its origin at its foot. It stands half raised, its foot 6 up, hazard along it. The site raises it (ASSETS.md).
        box(bm, (0, 0, 5.5), (0.5, 20, 11.0))
        box(bm, (-0.3, 0, 0.6), (0.1, 20, 1.2), 'hazard')

    def shell_back(bm):
        W, H = 12.0, 9.0
        box(bm, (Bk / 2, 0, -0.5), (Bk, 2 * W, 1.0))
        box(bm, (Bk / 2, 0, H + 0.3), (Bk, 2 * W, 0.6), 'dark')
        for o in (-W, W):
            box(bm, (Bk / 2, o, H / 2), (Bk, 0.8, H))
        for x in (10.0, 20.0, 30.0):
            box(bm, (x, 0, H - 0.4), (2.8, 0.5, 0.2), 'pale')

    def racks(bm):
        for i in range(6):
            box(bm, (i * 5.6 + 2.8, 0, 3.0), (5.0, 1.0, 6.0), 'dark')
            for k in range(6):
                box(bm, (i * 5.6 + 0.8 + k * 0.8, -0.6, 2.8), (0.12, 0.12, 3.2), 'pale')

    def bench(bm):
        box(bm, (0, 0, 1.0), (7, 3, 2), 'grey')

    def exit_shutter(bm):
        box(bm, (0, 0, 4.5), (0.6, 24, 9.0))
        box(bm, (-0.35, 0, 1.2), (0.1, 24, 1.4), 'hazard')

    G = 'Armoury'
    x0, y0, z0 = door
    P('armoury_front_shell', shell_front).put(door, grp=G)
    lk = P('armoury_lockers', lockers)
    lk.put((x0 + 2, y0 + 13.8, z0), grp=G)
    cg = P('armoury_cages', cages)
    cg.put((x0 + 7, y0 - 13.2, z0), grp=G)
    cr = P('armoury_crates', crates)
    cr.put((x0 + 22, y0 - 11.6, z0), grp=G)
    cr.put((x0 + 3, y0 - 10.4, z0), grp=G)
    P('armoury_shutter', shutter).put((x0 + F, y0, z0 + 6), grp=G)
    for o in (-11.0, 11.0):
        beacon.put((x0 + F - 2.2, y0 + o, z0 + 8.5), (0.0, 0.0, 0.0), 3.0, grp=G)
        RED_LAMPS.append((x0 + F - 3.5, y0 + o, z0 + 9.5, 240.0))
    bx = x0 + F
    P('armoury_back_shell', shell_back).put((bx, y0, z0), grp=G)
    rk = P('armoury_racks', racks)
    rk.put((bx + 2, y0 + 11.0, z0), grp=G)
    rk.put((bx + 2, y0 - 11.0, z0), grp=G)
    P('armoury_bench', bench).put((bx + 18, y0, z0), grp=G)
    P('armoury_exit_shutter', exit_shutter).put((bx + Bk, y0, z0), grp=G)
    RED_LAMPS.append((bx + 16, y0, z0 + 6, 120.0))
    WHITE_LAMPS.extend([(bx + 10, y0, z0 + 7.5, 700.0), (bx + 26, y0, z0 + 7.5, 700.0)])


# --- Phase three's ruin ----------------------------------------------------------------------------------------------------------------------------------------
def place_ruin():
    rng = np.random.default_rng(9)
    g = 'Ruin'
    a = 7.5 * R.DEG

    def stub3(bm, depth, name=None):
        # L3's outer edge, what stays on the wall's brackets.
        o = R.LEVELS[3]['R'] + R.ROAD_W
        wedge(bm, o - depth, o, 0, a, -2.5, 0.0)
        wedge(bm, o - depth * 0.55, o, a * 0.2, a * 0.8, -5.0, -2.5, 'dark')

    p3 = [P(f'ruin_L3_stub_{k}', lambda bm, d=d: stub3(bm, d)) for k, d in (('a', 6.0), ('b', 11.0), ('c', 3.0))]

    def frag(bm, wd, lean=0.0):
        Rr = R.LEVELS[1]['R']
        wedge(bm, Rr - wd, Rr + wd, 0.1 * a, 0.75 * a, -2.5, 0.0)
    p1 = [P(f'ruin_L1_fragment_{k}', lambda bm, d=d: frag(bm, d)) for k, d in (('a', 7.0), ('b', 12.0))]
    for i in range(R.DECK_SEGS):
        v = rng.random()
        th = i * a
        if not (R.PORTAL_BAYS[0] * 5.625 - 8 < i * 7.5 < R.PORTAL_BAYS[-1] * 5.625 + 12):
            if v < 0.72:
                p3[int(rng.integers(0, 3))].put(R.world(0, 0, R.LEVELS[3]['z'] + float(rng.uniform(-0.4, 0.0))), yaw(th), grp=g)
        else:
            # (What the next rider's headlight comes out on: the shelf before the portal stands.)
            p3[1].put(R.world(0, 0, R.LEVELS[3]['z']), yaw(th), grp=g)
        if rng.random() < 0.34:
            tilt = Matrix.Rotation(float(rng.uniform(-0.2, 0.2)), 3, 'X')
            p1[int(rng.integers(0, 2))].put(R.world(0, 0, float(rng.uniform(-3.0, 0.0))), yaw(th) @ tilt if False else yaw(th), grp=g)

    # The platforms on the rider's right: slabs of L3 come down on the piers that stood there, what the concept's fall leaves standing.
    def slab(bm, span):
        Rr, drop = R.LEVELS[3]['R'], -20.0
        wedge(bm, Rr - R.ROAD_W, Rr + R.ROAD_W, 0, span * R.DEG, drop - 2.5, drop)

    slabs = {'a': P('ruin_platform_a', lambda bm: slab(bm, 7.5)), 'b': P('ruin_platform_b', lambda bm: slab(bm, 15.0))}
    kept = P('ruin_platform_pier', lambda bm: box(bm, (0, 0, 36.0), (3.4, 3.4, 72.0)))
    for deg, kind in R.PLATFORMS:
        slabs[kind].put(R.world(0, 0, R.LEVELS[3]['z']), yaw(deg * R.DEG), grp=g)
        for r_p, along in R.PLATFORM_PIERS[kind]:
            t = (deg + along) * R.DEG
            kept.put(R.world(r_p * math.cos(t), r_p * math.sin(t), R.FLOOR_Z), yaw(t), grp=g)

    # Where the ramps left L2's edges: torn stubs, one each.
    def stub_r(bm, inner):
        Rr = R.LEVELS[2]['R']
        e = Rr - R.ROAD_W if inner else Rr + R.ROAD_W
        d = -1 if inner else 1
        rbox(bm, e + d * 3.0, 0.0, -1.2, (6.0, 16.0, 1.2), 'hazard')
        rbox(bm, e + d * 6.0, 0.05, -1.2, (2.0, 8.0, 1.2), 'grey')
    pi_ = P('ruin_ramp_stub_in', lambda bm: stub_r(bm, True))
    po = P('ruin_ramp_stub_out', lambda bm: stub_r(bm, False))
    for ar in R.ARCS.values():
        if ar.kind != 'ramp':
            continue
        s = ar.sam
        edge = R.LEVELS[2]['R'] + (-R.ROAD_W if ar.kind_name in ('up12', 'down21') else R.ROAD_W)
        k = int(np.argmin(np.abs(s['r'] - edge)))
        (pi_ if edge < R.LEVELS[2]['R'] else po).put(R.world(0, 0, R.LEVELS[2]['z']), yaw(float(s['th'][k])), grp=g)

    # What fell, on the pit's floor.
    def pile(bm):
        for k in range(14):
            x, y, s = rng.uniform(-22, 22), rng.uniform(-14, 14), rng.uniform(3.0, 12.0)
            kit.add_box(bm, (x, y, s / 3), (s, s * rng.uniform(0.5, 1.2), s * rng.uniform(0.2, 0.5)), IDX['grey'], rot=Matrix.Rotation(float(rng.uniform(0, 3)), 3, 'Z') @ Matrix.Rotation(float(rng.uniform(-0.5, 0.5)), 3, 'X'))
    pl = P('ruin_debris_pile', pile)
    for i in range(30):
        th = rng.uniform(0, 2 * math.pi)
        r = rng.uniform(R.PIT_R + 2, R.WALL_R - 15)
        pl.put(R.world(r * math.cos(th), r * math.sin(th), R.FLOOR_Z), yaw(float(rng.uniform(0, 6))), grp=g)


# --- The proxies ------------------------------------------------------------------------------------------------------------------------------------------------
def reliquary_fn(bm):
    """concept-boss-reliquary-sheet. +X his forward; the niche at his back (-X), facing you. Origin on the road under his middle. 10 wide, 8 long, 22 tall with the halo."""
    S = R.SHRINE
    w, l = S['w'], S['l']
    # The tracks, either side at his front, the big wheel in the middle at his back.
    for o in (-1, 1):
        box(bm, (1.0, o * (w / 2 - 1.2), 1.2), (l - 2.0, 2.4, 2.4), 'dark')
    kit.add_box(bm, (-2.0, 0, 2.2), (4.4, 2.2, 4.4), IDX['dark'])
    # The chassis, its hazard skirts.
    box(bm, (0, 0, 4.0), (l, w, 3.6))
    for o in (-1, 1):
        box(bm, (-l / 2 - 0.1, o * 3.2, 3.6), (0.2, 1.6, 2.4), 'hazard')
        box(bm, (-l / 2 - 0.1, o * 2.3, 5.4), (0.2, 0.8, 0.8), 'red')
    # The candle ledge, all round.
    box(bm, (0, 0, 6.2), (l + 1.0, w + 0.6, 0.8), 'grey')
    # The shrine: side towers either side of the niche.
    for o in (-1, 1):
        box(bm, (0, o * 3.5, 10.3), (l - 1.6, 2.8, 7.4), 'pale')
        box(bm, (0, o * 3.5, 15.2), (l - 2.6, 2.4, 2.4), 'pale')
    # The central tower over the niche, and behind it, walling it in.
    n0, nh, nw = S['niche_floor'], S['niche_h'], S['niche_w']
    box(bm, (1.2, 0, n0 + nh / 2 - 1.4), (l - 3.0, nw, nh + 2.8))
    box(bm, (0, 0, n0 + nh + 2.6), (l - 2.0, 5.0, 5.2), 'pale')
    box(bm, (0, 0, n0 + nh + 6.2), (3.0, 2.2, 2.0), 'pale')
    # The niche's floor, jambs: open to -X.
    box(bm, (-l / 2 + 1.0, 0, n0 - 0.4), (2.0, nw + 0.6, 0.8))
    for o in (-1, 1):
        box(bm, (-l / 2 + 0.6, o * (nw / 2 + 0.2), n0 + nh / 2), (1.2, 0.4, nh))
    # The thin rider, seated, facing back at you, the visor's red bar.
    fx = -l / 2 + 1.2
    box(bm, (fx, 0, n0 + 1.6), (0.8, 1.3, 2.2), 'pale')       # the torso
    box(bm, (fx - 0.9, 0, n0 + 0.5), (1.6, 1.1, 0.5), 'pale')  # the thighs
    box(bm, (fx - 1.7, 0, n0 - 0.6), (0.4, 0.9, 1.6), 'pale')  # the shins, feet over the edge
    box(bm, (fx, 0, S['head_z'] - 0.5), (0.9, 0.9, 1.0), 'pale')  # the head
    box(bm, (fx - 0.47, 0, S['head_z'] - 0.45), (0.06, 0.8, 0.22), 'red')
    # Its cables, trailing to the road behind.
    for o in (-0.9, 0.0, 0.9):
        beam(bm, (fx - 0.2, o * 0.5, n0 + 0.3), (-l / 2 - 2.2, o, 0.4), 0.28, 0.28, 'dark')
    # The candles: a warm line along each ledge, as a stand-in.
    for x, y, zc, dy in ((-l / 2 - 0.2, 3.5, 7.0, 2.6), (-l / 2 - 0.2, -3.5, 7.0, 2.6), (-l / 2 + 0.9, 3.5, 14.4, 2.2), (-l / 2 + 0.9, -3.5, 14.4, 2.2), (-l / 2 + 0.9, 0, 15.6, 3.6)):
        box(bm, (x, y, zc), (0.3, dy, 1.0), 'candle')
    # Lamps on stalks, the halo ring.
    for o in (-1, 1):
        box(bm, (-l / 2, o * 5.2, 13.0), (0.6, 1.0, 0.8), 'pale')
        box(bm, (-l / 2 + 0.5, o * 5.0, 17.0), (0.5, 0.5, 1.0), 'red')
    n = 24
    rr = S['halo_r']
    for i in range(n):
        a0, a1 = i * 2 * math.pi / n, (i + 1) * 2 * math.pi / n
        beam(bm, (rr * math.cos(a0), rr * math.sin(a0), S['halo_z'] + 0.4 * math.sin(a0)), (rr * math.cos(a1), rr * math.sin(a1), S['halo_z'] + 0.4 * math.sin(a1)), 0.3, 0.3, 'arc')
    box(bm, (0, 0, S['h'] - 1.0), (0.6, 0.6, 2.0))


def wreck_fn(bm):
    """The shrine after stage one: down on one track, split, shrine panels off, on L2's outer lane. The niche is still whole, tipped, its floor 6 up, reachable: the ending's. Origin as his. 30 long with what's strewn."""
    S = R.SHRINE
    box(bm, (0, 0, 2.0), (10.0, 10.0, 4.0))
    kit.add_box(bm, (0, 0, 6.5), (7.0, 8.0, 7.0), IDX['grey'], rot=Matrix.Rotation(0.2, 3, 'X'))
    kit.add_box(bm, (-3.8, 0, 7.6), (0.4, S['niche_w'] + 0.8, S['niche_h'] + 0.4), IDX['dark'], rot=Matrix.Rotation(0.12, 3, 'Y'))
    box(bm, (-5.0, 0, 5.8), (2.0, S['niche_w'], 0.6))
    for i, (x, y, s) in enumerate(((-11, 2, 4.5), (-7, -5, 3.6), (7, 3, 6.0), (12, -3, 5.0), (-14, -2, 3.0), (15, 2, 3.2))):
        kit.add_box(bm, (x, y, s * 0.28), (s, s * 0.9, s * 0.5), IDX['pale' if i % 2 else 'grey'], rot=Matrix.Rotation(i * 1.1, 3, 'Z') @ Matrix.Rotation(0.3 * ((i % 3) - 1), 3, 'X'))
    # Cables hanging out of the niche: what takes you.
    for o in (-1.2, -0.3, 0.6, 1.4):
        beam(bm, (-4.8, o, 8.0), (-7.0, o * 1.6, 0.3), 0.26, 0.26, 'dark')
    box(bm, (-5.0, 0, 7.0), (0.3, 3.0, 0.8), 'candle')


def copy_fn(bm):
    """The perfect copy, when a bike's own mesh isn't to hand: bike5's size, with the rider."""
    B = R.BIKE
    box(bm, (0, 0, 0.75), (B['l'], B['w'] * 0.6, 1.1), 'dark')
    box(bm, (-0.15, 0, 1.75), (0.6, 0.55, 1.1), 'pale')
    box(bm, (0.05, 0, 2.5), (0.34, 0.3, 0.34), 'pale')
    box(bm, (0.23, 0, 2.5), (0.03, 0.26, 0.08), 'red')


def spider_fn(bm, body_z=None, keep=None):
    """concept-boss-spider. The body, the torn bike and rider on it, eight legs of eyes, each its own chain (ASSETS.md: spider_leg_*), the target's eye at its joint the largest. Origin on L2's centreline, +X ahead, +Y left."""
    S = R.SPIDER
    bz = S['body_z'] if body_z is None else body_z
    box(bm, (0, 0, bz - 0.4), (S['body_l'], S['body_w'] * 0.7, 3.6), 'iris')
    for k in range(5):
        box(bm, (-2 + k, (k - 2) * 0.5, bz - 3.0 - k * 0.6), (0.3, 0.3, 3.0 + k * 1.2), 'iris')
    # The torn bike and rider, on top, facing back at you.
    box(bm, (0, 0, bz + 2.2), (2.8, 0.9, 1.4), 'pale')
    box(bm, (-1.5, 0, bz + 1.6), (1.4, 0.6, 1.4), 'dark')
    box(bm, (0.2, 0, bz + 3.6), (0.5, 0.6, 1.4), 'pale')
    box(bm, (0.2, 0, bz + 4.6), (0.42, 0.4, 0.42), 'pale')
    box(bm, (0.0, 0, bz + 4.6), (0.04, 0.34, 0.1), 'red')
    for leg in R.spider_legs(bz):
        if keep is not None and leg['leg'] not in keep:
            continue
        def flip(p):
            # (road.py's across is + outside, to the right; this frame's Y is + left.)
            return (p[0], -p[1], p[2])
        hip, knee, ankle, tip, target = (flip(leg[k]) for k in ('hip', 'knee', 'ankle', 'tip', 'target'))
        beam(bm, hip, knee, 1.8, 1.8, 'eye')
        beam(bm, knee, ankle, 1.3, 1.3, 'eye')
        beam(bm, ankle, tip, 0.5, 0.5, 'eye')
        # Eyes down its length, the backs of them to you, and the target's.
        for a, b, n, size in ((hip, knee, 3, 1.1), (knee, ankle, 4, 0.8)):
            for t in np.linspace(0.15, 0.9, n):
                c = Vector(a).lerp(Vector(b), float(t))
                box(bm, (c.x - 0.75, c.y, c.z), (0.1, size * 1.5, size), 'pale')
                box(bm, (c.x - 0.82, c.y, c.z), (0.06, size * 0.6, size * 0.6), 'iris')
        c = Vector(target)
        box(bm, (c.x - 1.0, c.y, c.z), (0.1, 3.0, 2.2), 'pale')
        box(bm, (c.x - 1.08, c.y, c.z), (0.06, 1.3, 1.3), 'iris')


def place_proxies():
    g = 'Boss'
    x, y, z, h, _r, _s = R.arc_at('L3.in', R.lane_r(3, 'in') * 300 * R.DEG)
    P('reliquary', reliquary_fn).put(R.world(x, y, z), yaw(h), grp=g)
    x, y, z, h, _r, _s = R.arc_at('L2.out', R.lane_r(2, 'out') * R.WRECK_THETA)
    P('reliquary_wreck', wreck_fn).put(R.world(x, y, z), yaw(h), grp='Ruin')
    x, y, z, h, _r, _s = R.arc_at('L2.in', R.lane_r(2, 'in') * 200 * R.DEG)
    P('spider_rig', spider_fn).put(R.world(x * R.LEVELS[2]['R'] / R.lane_r(2, 'in'), y * R.LEVELS[2]['R'] / R.lane_r(2, 'in'), z), yaw(h), grp='Ruin')


def place_chamber_proxy():
    """For the stills of the way out of the plaza: chamber.py's bridge, kerbs, piers, stair, plinth, towers, wall and sphere, in grey, sunk with the road."""
    g = 'ChamberProxy'
    e = R.get_run()['end']

    def fn(bm):
        box(bm, (23, 0, -0.5), (98, 26, 1.0))
        box(bm, (23 - 49 + 22, 0, -0.5), (0.1, 0.1, 0.1))
        for o in (-1, 1):
            box(bm, (9.5, o * 13.5, -15.5), (71, 1.0, 33))
            for u in (-26, -4, 18, 40):
                box(bm, (u, o * 15.2, -16), (3.0, 3.2, 32.0))
            box(bm, (71, o * 30, -10.4), (2.0, 40, 43.2))
            box(bm, (121, o * 50, -10.4), (100, 1.0, 43.2))
        for k in range(20):
            box(bm, (50.5 + k, 0, 0.56 * k / 2 + 0.28 * k / 2), (1.0, 17, 0.56 * k + 0.2))
        box(bm, (121, 0, 11.0), (100, 100, 0.5))
        for u, v, zb, h in ((41.6, 64.6, -44.5, 120), (66.6, 69.0, -27, 90), (81.6, 67, -25, 90), (112, 72, -12, 90), (0, 84, -40, 120)):
            for o in (-1, 1):
                box(bm, (u, o * v, zb + h / 2), (13, 13, h))
        kit.lathe(bm, [(1.0, -32), (130, -32), (130, 180), (10, 180)], seg=48, cx=92, mat=IDX['dark'])
        bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=16, radius=42.0, matrix=Matrix.Translation((92, 0, 66.6)))
    me = mesh('chamber_proxy', fn)
    o = kit.static('chamber_proxy', me, g)
    o.location = (e['x'], e['y'], e['z'])
    return o


# --- Build ------------------------------------------------------------------------------------------------------------------------------------------------------
def build_all(proxies=True):
    kit.begin()
    mats()
    place_ring()
    place_wall()
    place_dome()
    place_altar()
    place_run()
    place_ruin()
    if proxies:
        place_proxies()
    else:
        # (Published, what moves is the site's own; only the wreck stands where it fell.)
        x, y, z, h, _r, _s = R.arc_at('L2.out', R.lane_r(2, 'out') * R.WRECK_THETA)
        P('reliquary_wreck', wreck_fn).put(R.world(x, y, z), yaw(h), grp='Wreck')


# The phone version's budget (about 300k drawn): what repeats most and is only seen far off. Group; meshes drawing at least this many triangles; how much of them to keep (0.6 of that again past 50k).
PHONE_THIN = (('Wall', 15000, 0.5), ('Ruin', 10000, 0.5), ('Piers1', 5000, 0.6), ('Piers2', 5000, 0.6), ('Piers3', 5000, 0.6))


def thin_for_phones():
    """Decimates each mesh once, so its instances stay instances."""
    groups = {o.name.rsplit('.', 1)[-1]: o for o in kit.root.children}
    for group, least, keep in PHONE_THIN:
        users = {}
        for o in groups[group].children_recursive:
            if o.type == 'MESH':
                users.setdefault(o.data, []).append(o)
        for data, objs in users.items():
            before = kit.tris(data)
            drawn = before * len(objs)
            if drawn < least:
                continue
            mod = objs[0].modifiers.new('thin', 'DECIMATE')
            mod.ratio = keep * (0.6 if drawn > 50000 else 1)
            depsgraph = bpy.context.evaluated_depsgraph_get()
            thin = bpy.data.meshes.new_from_object(objs[0].evaluated_get(depsgraph))
            objs[0].modifiers.remove(mod)
            for o in objs:
                o.data = thin
            print('THIN', group, 'x', len(objs), before, '->', kit.tris(thin))


def publish():
    """What the site loads: run(.lite).glb (Run, RunMoving, Armoury) and arena(.lite).glb (the rest), by BOSS_ASSETS=1, in public/models/boss. What moves on its own (the reliquary, the spider) is copied there by art/boss/publish.py."""
    lite = '.lite' if os.environ.get('BOSS_LITE') else ''
    if lite:
        thin_for_phones()
    out = os.path.join(kit.ROOT_DIR, 'public', 'models', 'boss')
    os.makedirs(out, exist_ok=True)
    groups = {o.name: o for o in kit.root.children}
    # What on the spiral the site does itself: components/three/run-dress.tsx.
    with open(os.path.join(out, 'run_dress.json'), 'w') as fh:
        json.dump(RUN_DRESS, fh, separators=(',', ':'))
    run = [g for n, g in groups.items() if n.rsplit('.', 1)[-1] in ('Run', 'RunMoving', 'Armoury')]
    for name, chosen in (('run', run), ('arena', [g for g in groups.values() if g not in run])):
        for o in bpy.context.view_layer.objects:
            o.select_set(False)
        kit.root.select_set(True)
        for g in chosen:
            g.select_set(True)
            for o in g.children_recursive:
                o.select_set(True)
        path = os.path.join(out, f'{name}{lite}.glb')
        bpy.ops.export_scene.gltf(filepath=path, export_format='GLB', use_selection=True, export_apply=True,
                                  export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=7,
                                  export_draco_position_quantization=14, export_draco_normal_quantization=8,
                                  export_vertex_color='NONE', export_materials='EXPORT', export_gpu_instances=True, export_yup=True, export_cameras=False, export_lights=False)
        meshes = [o for o in bpy.context.selected_objects if o.type == 'MESH']
        print('PUBLISHED', path, os.path.getsize(path), 'objects', len(meshes), 'tris', sum(kit.tris(o.data) for o in meshes), 'groups', [g.name for g in chosen])


def export():
    path = os.path.join(kit.ROOT_DIR, 'art', 'out', 'boss-blockout.glb')
    road_e = bpy.data.objects.new('City5.BossRoad', None)
    bpy.context.scene.collection.objects.link(road_e)
    road_e.parent = kit.root
    road_e['run'] = json.dumps(R.payload_run(), separators=(',', ':'))
    road_e['ring'] = json.dumps(R.payload_ring(), separators=(',', ':'))
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    for o in kit.root.children_recursive:
        o.select_set(True)
    kit.root.select_set(True)
    bpy.ops.export_scene.gltf(filepath=path, export_format='GLB', use_selection=True, export_apply=True,
                              export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=7,
                              export_draco_position_quantization=14, export_draco_normal_quantization=8,
                              export_vertex_color='NONE', export_materials='EXPORT', export_gpu_instances=True, export_yup=True, export_cameras=False, export_lights=False, export_extras=True)
    meshes = [o for o in kit.root.children_recursive if o.type == 'MESH']
    print('BOSS objects', len(meshes), 'unique', len({o.data.name for o in meshes}), 'tris drawn', sum(kit.tris(o.data) for o in meshes), 'glb', os.path.getsize(path))
    cs = {k: {'n': v['n'], 'tris': v['tris'], 'groups': v['groups'], 'source': v['source']} for k, v in sorted(assetkit.counts().items())}
    with open(os.path.join(kit.ROOT_DIR, 'art', 'out', 'boss-asset-counts.json'), 'w') as fh:
        json.dump(cs, fh, indent=0)
    print(json.dumps({k: v['n'] for k, v in cs.items()}))
    with open(os.path.join(kit.ROOT_DIR, 'art', 'out', 'boss-road.json'), 'w') as fh:
        json.dump({'run': R.payload_run(), 'ring': R.payload_ring()}, fh, separators=(',', ':'))


# --- Stills -----------------------------------------------------------------------------------------------------------------------------------------------------
UP, BACK = R.EYE_H, 0.14


def shots():
    r = R.get_run()
    L = R.lane_r
    th = lambda arc, deg: R.ARCS[arc].r * deg * R.DEG  # noqa: E731
    sp1 = next(a for a in R.ARCS if a == 'ramp.1.up23')
    s_split = R.ARCS[sp1].frm_s
    # One a lap's character, on the spiral: the same place in the frame, by how far down it.
    down = {f'r{i}': {'title': f'alarm spiral, {at:.0%} down', 'run': r['s_helix0'] + (r['s_helix1'] - r['s_helix0']) * at, 'look': 16.0, 'pitch': 6.0} for i, at in enumerate((0.18, 0.25, 0.52, 0.56, 0.72, 0.8, 0.88, 0.98))}
    return {
        **down,
        'a0': {'title': 'off the bridge: the plate over the kerb', 'run': r['air'][0][0] - 14.0, 'chamber': True},
        'a1': {'title': 'the dive for the pit', 'run': r['air'][0][0] + 22.0, 'chamber': True, 'pitch': 14.0},
        'a2': {'title': 'alarm spiral: a gate slamming', 'run': r['gates'][1] - 16.0, 'ref': 'concept-boss-alarm-run', 'look': 16.0, 'pitch': 6.0},
        'a3': {'title': 'alarm spiral: a floor trap, the void left', 'run': r['traps'][2] - 18.0, 'look': 22.0, 'pitch': 6.0},
        'b': {'title': 'armoury halt: weapons in hand', 'run': r['stop_s'], 'parked': True, 'ref': 'concept-boss-armoury', 'pitch': 6.0, 'fov': 82.0, 'weapons': True},
        'c': {'title': 'the exit shutter gone: the wall ahead', 'run': r['s_wall'] - 12.0, 'hide': ['armoury_exit_shutter'], 'pitch': 2.0, 'look': 22.0, 'fog': (60, 700)},
        'c2': {'title': 'bursting on to the ring: L3, the altar comes in', 'run': r['s_wall'] + 30.0, 'hide': ['armoury_exit_shutter'], 'look': 40.0, 'fov': 88.0, 'pitch': 3.0, 'fog': (60, 700)},
        'd': {'title': 'riding L3 with the altar: look into the bend 42, fov 90', 'arc': 'L3.in', 's': th('L3.in', 66), 'look': 42.0, 'fov': 90.0, 'pitch': 3.0, 'ref': 'concept-boss-ride', 'bosses': [('reliquary', 'L3.out', 34.0)], 'fog': (60, 700)},
        'd2': {'title': 'behind him, 34 m: the niche, the free lane', 'arc': 'L2.in', 's': th('L2.in', 40), 'ref': 'concept-boss-reliquary-ride', 'fov': 82.0, 'pitch': 5.0, 'bosses': [('reliquary', 'L2.out', 34.0)], 'look': 8.0, 'fog': (60, 700)},
        'e1': {'title': 'L1, inner lane: the lowest, 19 s a lap', 'arc': 'L1.in', 's': th('L1.in', 120), 'look': 42.0, 'fov': 90.0, 'pitch': 3.0, 'fog': (60, 700)},
        'e2': {'title': 'L2, outer lane: the hub', 'arc': 'L2.out', 's': th('L2.out', 70), 'look': 42.0, 'fov': 90.0, 'pitch': 3.0, 'fog': (60, 700)},
        'e3': {'title': 'L3, outer lane: the wall beside you', 'arc': 'L3.out', 's': th('L3.out', 160), 'look': 42.0, 'fov': 90.0, 'pitch': 3.0, 'fog': (60, 700)},
        'f': {'title': 'a split, on L2: stay, up by the right, down by the left', 'arc': 'L2.out', 's': s_split - 40.0, 'look': 6.0, 'fov': 86.0, 'pitch': 5.0, 'fog': (60, 700)},
        'g': {'title': 'on a ramp: L2 to L3, in the slot', 'arc': 'ramp.1.up23', 's': 72.0, 'look': 10.0, 'fov': 86.0, 'pitch': 3.0, 'fog': (60, 700)},
        'h': {'title': 'the taser: camera turned in 90, he stands at the altar', 'arc': 'L1.in', 's': th('L1.in', 92), 'look': 90.0, 'fov': 76.0, 'pitch': -4.0, 'weapons': True, 'bosses': [('reliquary', 'gantry.N', 62.0)], 'fog': (60, 700)},
        'i': {'title': 'stage two: the copy, the wreck on the right', 'arc': 'L2.in', 's': L(2, 'in') * R.WRECK_THETA - 40.0, 'ref': 'concept-boss-stage2', 'ruin_part': ['reliquary_wreck'], 'bosses': [('copy', 'L2.in', 26.0)], 'look': 14.0, 'fog': (60, 700)},
        'j': {'title': 'phase three: one level, the spider over it, 28 m', 'arc': 'L2.in', 's': th('L2.in', 200), 'ref': 'concept-boss-spider', 'ruin': True, 'bosses': [('spider', 'L2.c', 28.0)], 'pitch': 6.0, 'fog': (60, 700)},
        'j3': {'title': 'phase three, last: legs gone, he is down, ram him', 'arc': 'L2.in', 's': th('L2.in', 200), 'ruin': True, 'bosses': [('spider_down', 'L2.c', 32.0)], 'pitch': 6.0, 'fog': (60, 700)},
        'j2': {'title': 'phase three: what is left, looking in across the pit', 'arc': 'L2.in', 's': th('L2.in', 330), 'ruin': True, 'look': 48.0, 'fov': 88.0, 'pitch': 8.0, 'fog': (80, 800)},
        'k': {'title': 'the end stop: L2 inner lane at the wreck, the niche', 'arc': 'L2.in', 's': R.WRECK['stop_s'], 'parked': True, 'ruin': True, 'look': -22.0, 'pitch': -14.0, 'fov': 76.0, 'fog': (60, 700)},
        'o': {'title': 'over the whole, from L3 (a free camera)', 'eye': R.world(0, -226, 92.0), 'lookat': R.world(0, 0, 44.0), 'fov': 84.0, 'ref': 'concept-boss-arena', 'fog': (150, 1000)},
        'o2': {'title': 'the same after the fall (a free camera)', 'eye': R.world(0, -226, 92.0), 'lookat': R.world(0, 0, 44.0), 'fov': 84.0, 'ruin': True, 'fog': (150, 1000)},
    }


def fog_material():
    m = bpy.data.materials.new('FogPass')
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    cam = nt.nodes.new('ShaderNodeCameraData')
    a = nt.nodes.new('ShaderNodeMapRange')
    a.clamp = True
    e = nt.nodes.new('ShaderNodeEmission')
    o = nt.nodes.new('ShaderNodeOutputMaterial')
    nt.links.new(cam.outputs['View Distance'], a.inputs['Value'])
    nt.links.new(a.outputs['Result'], e.inputs['Color'])
    nt.links.new(e.outputs['Emission'], o.inputs['Surface'])
    return m, a


def stills(only):
    os.makedirs(RAW, exist_ok=True)
    scene = bpy.context.scene
    scene.render.engine = 'BLENDER_EEVEE'
    scene.eevee.taa_render_samples = 16
    scene.render.resolution_x, scene.render.resolution_y = 1280, 720
    scene.view_settings.look = 'None'
    w = bpy.data.worlds.new('Ambient')
    w.use_nodes = True
    w.node_tree.nodes['Background'].inputs['Color'].default_value = (0.016, 0.026, 0.055, 1)
    scene.world = w
    cam = bpy.data.objects.new('Cam', bpy.data.cameras.new('Cam'))
    scene.collection.objects.link(cam)
    cam.data.clip_start = 0.05
    cam.data.clip_end = 3000
    cam.data.sensor_fit = 'VERTICAL'
    scene.camera = cam
    # The bike.
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(kit.ROOT_DIR, 'public', 'models', 'bike5.glb'))
    imp = set(bpy.data.objects) - before
    bike = bpy.data.objects.new('BikeRoot', None)
    scene.collection.objects.link(bike)
    for o in imp:
        if o.parent is None:
            o.parent = bike
    # Dim blue from above, no shadows: the blockout's only light on the ring. Red from the alarm's lamps in the run.
    sun = bpy.data.objects.new('Sun', bpy.data.lights.new('Sun', 'SUN'))
    scene.collection.objects.link(sun)
    sun.rotation_euler = (math.radians(25), math.radians(-10), 0)
    sun.data.color = (0.5, 0.65, 1.0)
    sun.data.energy = 0.32
    sun.data.use_shadow = False
    lamps = []
    for i, (x, y, z, p) in enumerate(RED_LAMPS):
        o = bpy.data.objects.new(f'Red{i}', bpy.data.lights.new(f'Red{i}', 'POINT'))
        scene.collection.objects.link(o)
        o.location = (x, y, z)
        o.data.color = (1.0, 0.06, 0.04)
        o.data.energy = p * 4
        o.data.use_shadow = False
        lamps.append(o)
    for i, (x, y, z, p) in enumerate(WHITE_LAMPS):
        o = bpy.data.objects.new(f'White{i}', bpy.data.lights.new(f'White{i}', 'POINT'))
        scene.collection.objects.link(o)
        o.location = (x, y, z)
        o.data.color = (0.85, 0.95, 1.0)
        o.data.energy = p
        o.data.use_shadow = False
        lamps.append(o)
    # The arc's light at the altar, for the ring's stills; and the candle lamp that goes with him.
    altar = bpy.data.objects.new('Altar', bpy.data.lights.new('Altar', 'POINT'))
    scene.collection.objects.link(altar)
    altar.location = R.world(0, 0, 70.0)
    altar.data.color = (0.45, 0.65, 1.0)
    altar.data.energy = 3.5e5
    altar.data.use_shadow = False
    altar.data.shadow_soft_size = 10.0
    candle = bpy.data.objects.new('Candle', bpy.data.lights.new('Candle', 'POINT'))
    scene.collection.objects.link(candle)
    candle.data.color = (1.0, 0.62, 0.3)
    candle.data.use_shadow = False
    weapons = _weapons(cam)
    fogm, fog_map = fog_material()
    vl = bpy.context.view_layer
    groups = {g: kit.group(g) for g in list(kit._groups)}
    proxy = place_chamber_proxy()
    SH = shots()
    titles = {k: v['title'] for k, v in SH.items()}
    refs = {k: v.get('ref') for k, v in SH.items()}
    p_rel = assetkit._pieces.get('reliquary')
    placed = []
    for name, sp in SH.items():
        if only and name not in only:
            continue
        for o in placed:
            bpy.data.objects.remove(o)
        placed = []
        ruin = sp.get('ruin', False)
        for g, e in groups.items():
            off = (ruin and g in ('RingL1', 'RingL3', 'Risers', 'Ramps', 'Gantries', 'Piers3')) or (not ruin and g == 'Ruin') or g == 'Boss' or (g == 'RunMoving' and 'run' not in sp)
            for c in e.children_recursive:
                c.hide_render = off
        for o in kit.group('Ruin').children_recursive:
            if not ruin:
                o.hide_render = not any(o.name.split('.')[1] == n for n in sp.get('ruin_part', []))
            elif 'spider_rig' in o.name:
                o.hide_render = True
        for hn in sp.get('hide', []):
            for o in bpy.data.objects:
                if hn in o.name:
                    o.hide_render = True
        proxy.hide_render = not sp.get('chamber')
        bike.hide_render = 'eye' in sp
        for o in bike.children_recursive:
            o.hide_render = 'eye' in sp
        if 'eye' in sp:
            eye = Vector(sp['eye'])
            d = (Vector(sp['lookat']) - eye).normalized()
            cam.rotation_mode = 'QUATERNION'
            cam.rotation_quaternion = d.to_track_quat('-Z', 'Y')
            cam.location = eye
        else:
            if 'run' in sp:
                c_, f, t, up, rt = R.run_frame(sp['run'])
            else:
                c_, f, t, up, rt = R.arc_frame(sp['arc'], sp['s'])
            if sp.get('parked'):
                t = np.array([t[0], t[1], 0.0])
                t /= np.linalg.norm(t)
                up = np.array([0, 0, 1.0])
            xx = Vector(t).normalized()
            zz = (Vector(up) - xx * Vector(up).dot(xx)).normalized()
            yy = zz.cross(xx)
            m = Matrix((xx, yy, zz)).transposed().to_4x4()
            m.translation = Vector(f)
            # (The bike's body takes a share of the look, a slide into the bend, so the dash stays in the shot: SITE.md.)
            turn = math.radians(sp.get('look', 0.0)) * (0.0 if abs(sp.get('look', 0.0)) > 60 or sp.get('parked') else 0.62)
            bike.matrix_world = Matrix.Translation(Vector(f)) @ Matrix.Rotation(turn, 4, Vector(zz)) @ Matrix.Translation(-Vector(f)) @ m
            eye = Vector(f) + zz * UP - xx * BACK
            pitch = math.radians(sp.get('pitch', R.VIEW_PITCH))
            la = math.radians(sp.get('look', 0.0))
            hv = xx * math.cos(la) + yy * math.sin(la)   # + is to the rider's left, into the ring
            d = hv * math.cos(pitch) - zz * math.sin(pitch)
            u = zz * math.cos(pitch) + hv * math.sin(pitch)
            zc = -d
            xc = u.cross(zc)
            cm = Matrix((xc, u, zc)).transposed().to_4x4()
            cm.translation = eye
            cam.matrix_world = cm
        cam.data.angle_y = math.radians(sp.get('fov', R.VIEW_FOV))
        for o in weapons:
            o.hide_render = not sp.get('weapons')
        for o in lamps:
            o.hide_render = (o.location - eye).length > 160
        candle.hide_render = True
        altar.hide_render = 'run' in sp and sp['run'] < R.get_run()['s_wall'] - 20
        sun.data.energy = 0.32 if 'run' not in sp else (0.9 if sp.get('chamber') else 0.22)
        sun.hide_render = False
        for kindn, arc, ahead in sp.get('bosses', []):
            placed += _place_boss(kindn, arc, ahead, sp, candle)
        vl.update()
        scene.view_settings.view_transform = 'Standard'
        vl.material_override = None
        scene.render.image_settings.file_format = 'PNG'
        scene.render.image_settings.color_mode = 'RGB'
        scene.render.filepath = os.path.join(RAW, f'{name}.png')
        bpy.ops.render.render(write_still=True)
        scene.view_settings.view_transform = 'Raw'
        near, far = sp.get('fog', (20, 240))
        fog_map.inputs['From Min'].default_value = near
        fog_map.inputs['From Max'].default_value = far
        vl.material_override = fogm
        hidden = [(o, o.hide_render) for o in lamps]
        for o in lamps:
            o.hide_render = True
        scene.render.filepath = os.path.join(RAW, f'{name}-fog.png')
        bpy.ops.render.render(write_still=True)
        vl.material_override = None
        for o, h in hidden:
            o.hide_render = h
        print('STILL', name)
    with open(os.path.join(RAW, 'titles.json'), 'w') as fh:
        json.dump({'titles': titles, 'refs': refs}, fh)
    _ = p_rel


def _weapons(cam):
    """In the rider's hands, for the armoury's and taser's stills: the fire gun on the right, the taser on the left, boxes at their size. Camera space as hands.glb: -Z ahead, +Y up."""
    def gun(bm):
        beam(bm, (0.0, -0.2, 0.0), (0.0, 0.5, -0.32), 0.09, 0.09)    # barrel, tipped up and ahead
        box(bm, (0.1, 0.0, 0.02), (0.14, 0.34, 0.14), 'pale')        # the tank beside it
        box(bm, (0.0, -0.28, 0.08), (0.06, 0.22, 0.08), 'dark')      # the grip
        box(bm, (0.0, 0.52, -0.34), (0.05, 0.1, 0.05), 'candle')

    def taser(bm):
        beam(bm, (0.0, -0.24, 0.0), (0.0, 0.26, -0.2), 0.07, 0.07)
        for o in (-0.06, 0.06):
            beam(bm, (o * 0.5, 0.26, -0.2), (o * 1.6, 0.56, -0.34), 0.025, 0.04, 'pale')
        box(bm, (0.0, 0.42, -0.27), (0.14, 0.02, 0.02), 'arc')
    out = []
    for name, fn, loc in (('weapon_fire', gun, (0.62, -0.38, -1.05)), ('weapon_taser', taser, (-0.62, -0.38, -1.05))):
        p = P(name, fn)
        for me, _lm, _n in p.parts:
            o = bpy.data.objects.new(name, me)
            bpy.context.scene.collection.objects.link(o)
            o.parent = cam
            o.location = loc
            out.append(o)
    return out


def _place_boss(kindn, arc, ahead, sp, candle):
    """A proxy `ahead` m on from the rider, measured along the rider's lane."""
    out = []
    a = sp.get('arc')
    r0 = R.ARCS[a].r if a and R.ARCS[a].kind == 'lane' else 178.0
    th = sp['s'] / r0 + ahead / r0
    if arc == 'L2.c':
        Rr = R.LEVELS[2]['R']
        x, y, z = Rr * math.cos(th), Rr * math.sin(th), R.LEVELS[2]['z']
        h = th + math.pi / 2
    elif arc.startswith('gantry'):
        x, y, z, h, _r, _s = R.arc_at(arc, ahead)
    else:
        x, y, z, h, _r, _s = R.arc_at(arc, R.ARCS[arc].r * th)
    M = Matrix.Translation(R.world(x, y, z)) @ Matrix.Rotation(h, 4, 'Z')
    name = {'reliquary': 'reliquary', 'copy': 'boss_copy', 'spider': 'spider_rig', 'spider_down': 'spider_down'}[kindn]
    fn = {'reliquary': reliquary_fn, 'copy': copy_fn, 'spider': spider_fn, 'spider_down': lambda bm: spider_fn(bm, body_z=R.SPIDER_LIMP[-1][1] + 0.9, keep=[])}[kindn]
    p = P(name, fn)
    for me, _lm, _n in p.parts:
        o = bpy.data.objects.new(name + '.still', me)
        bpy.context.scene.collection.objects.link(o)
        o.matrix_world = M
        out.append(o)
    if kindn == 'spider':
        # Where each leg's circle's pinned, this frame: world position through the camera, as the site will (SITE.md). The sheet draws them.
        from bpy_extras.object_utils import world_to_camera_view
        bpy.context.view_layer.update()
        scene = bpy.context.scene
        out_t = []
        for leg in R.spider_legs():
            t = leg['target']
            w = M @ Vector((t[0], -t[1], t[2]))
            q = world_to_camera_view(scene, scene.camera, w)
            out_t.append({'leg': leg['leg'], 'x': q.x, 'y': 1 - q.y, 'dist': q.z})
        with open(os.path.join(RAW, 'j-targets.json'), 'w') as fh:
            json.dump(out_t, fh)
    if kindn == 'reliquary':
        candle.hide_render = False
        candle.location = M @ Vector((-8.0, 0, 11.0))
        candle.data.energy = 1800.0
    return out


if __name__ == '__main__':
    args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    build_all(proxies=not (args and args[0] == 'publish'))
    if args and args[0] == 'publish':
        publish()
    elif args and args[0] == 'stills':
        only = args[1].split(',') if len(args) > 1 and args[1] != 'all' else None
        stills(only)
    else:
        export()
