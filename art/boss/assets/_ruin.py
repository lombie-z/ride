"""What the Collapse group's assets share (art/boss/ASSETS.md): the torn deck, its brackets, what hangs off it, the painted light, the stills, the phone version.
Each ruin_*.py / collapse_chunks.py is a few lines over this.

The look is concept-boss-spider: flat decks with their rails still on top, black shards hanging under them, snapped girders poking past the tear, seen as silhouettes
against the lit mist. So the money's in the outline. Fine things (rebar, posts) are skipped on the phones first.

Light is painted, in the frame the ring pieces are built in: origin on the ring's axis, so the altar's and oculus's light stays right however a piece is turned.
"""
import math
import os
import random
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import _bossmats as B  # noqa: E402
import _common as A  # noqa: E402

sys.path.insert(0, os.path.abspath(os.path.join(HERE, '..')))
import road as R  # noqa: E402

kit = A.begin()
import _ringroad as RR  # noqa: E402  (The ring's own section and its pictures: a torn deck is that deck.)

# One atlas, one material, for every piece in the group (a material's a draw call per instanced batch), and the ring's own glow material for what's lit.
KINDS = ('deck', 'face', 'plate', 'kerb', 'break', 'conc', 'iron', 'rust', 'stone', 'dark', 'lamp', 'hot', 'slit')
KIND = {k: i for i, k in enumerate(KINDS)}
ALIAS = {'face_in': 'face', 'face_out': 'face', 'haz': 'kerb'}
ROWS = (('deck', 128), ('face', 128), ('plate', 64), ('kerb', 32), ('break', 48), ('conc', 32), ('iron', 32), ('rust', 16), ('stone', 16), ('dark', 16))
BAND = {}
_y = 0
for _n, _h in ROWS:
    BAND[_n] = (1 - (_y + _h) / 512 + 0.004, 1 - _y / 512 - 0.004)
    _y += _h
GLOW = {'lamp': 'red', 'hot': 'hot', 'slit': 'warm'}
HW = R.ROAD_W
DECK_DEPTH = RR.DEPTH
RAIL_H = 1.1
BLOCK_H = RR.BAR_TOP
BEACON = RR.BEACON
SEG = 7.5
_made = []


def _atlas():
    """The ring's own pictures, cut to bands: the deck's, the barrier's road face, the ramp's plate turned along u, its hazard; then the break, and solid bands for the iron and the dark."""
    L2 = R.LEVELS[2]['R']
    deck = RR.tex_deck(2)[0]()[::4]
    bar = RR.tex_barrier((L2 + HW + 0.3) * RR.BAR)[0]()
    face = bar[:128]
    conc = bar[128:192][::2]
    plate_src = RR.tex_plate()[0]()
    cp = int(512 * RR.PLATE_U)
    plate = plate_src[:, np.linspace(0, cp - 1, 64).astype(int)].transpose(1, 0, 2)
    uu = (np.arange(512) + 0.5) / 512
    vk = (np.arange(32) + 0.5) / 32
    bu, bv = np.meshgrid(uu, vk)
    gk = 0.72 + 0.5 * RR._grain(32, 512, 85, 8, 3)
    kerb = np.where((((bu * 3 + bv * 0.3) % 1.0) < 0.6)[..., None], np.array([0.86, 0.63, 0.07]), np.array([0.035, 0.035, 0.035])) * gk[..., None]
    grit = RR._grain(48, 512, 301, 14, 4)
    brk = (0.72 + 0.5 * grit)[..., None] * np.array([0.3, 0.31, 0.33])
    brk[RR._grain(48, 512, 302, 12, 2) > 0.7] *= 0.62
    iron = bar[192:224] * np.array([0.42, 0.42, 0.44])
    rust = (0.55 + 0.9 * RR._grain(16, 512, 303, 16, 3))[..., None] * np.array([0.34, 0.2, 0.1])
    stone = (0.7 + 0.6 * RR._grain(16, 512, 304, 10, 3))[..., None] * np.array([0.085, 0.09, 0.105])
    dark = np.full((16, 512, 3), 0.014)
    return np.clip(np.concatenate([deck, face, plate, kerb, brk, conc, iron, rust, stone, dark], axis=0), 0, 1)


def _atlas_e():
    """Its light, as the ring's pictures carry theirs: cold over everything. Tops of deck less: they're wet and black."""
    b = _atlas()[::2, ::2]
    k = np.ones((256, 1))
    y = 0
    for n, h in ROWS:
        h2 = h // 2
        k[y:y + h2] = {'deck': 0.5, 'break': 1.15, 'stone': 0.8, 'dark': 0.3}.get(n, 1.0)
        y += h2
    return np.clip(b * k[:, None] * np.array([0.34, 0.38, 0.46]), 0, 1)


def _atlas_orm():
    out = np.ones((128, 128, 3))
    y = 0
    for n, h in ROWS:
        h2 = h // 4
        rough, metal = {'deck': (0.34, 0.0), 'face': (0.62, 0.0), 'plate': (0.34, 0.55), 'kerb': (0.55, 0.1), 'break': (0.85, 0.0), 'conc': (0.6, 0.0), 'iron': (0.48, 0.8), 'rust': (0.68, 0.4), 'stone': (0.6, 0.0), 'dark': (0.5, 0.2)}[n]
        out[y:y + h2, :, 1] = rough
        out[y:y + h2, :, 2] = metal
        y += h2
    return out


def mats(_lv=None):
    if not _made:
        kit.register_texture('ruin_atlas', _atlas)
        kit.register_texture('ruin_atlas_e', _atlas_e)
        kit.register_texture('ruin_atlas_orm', _atlas_orm)
        ruin = B.material('City5BossRuin', base='ruin_atlas', orm='ruin_atlas_orm', emission='ruin_atlas_e', strength=1.0)
        RR._orm_data(kit, 'ruin_atlas_orm')
        _made.extend([ruin, RR.glow_material(kit)])
    return _made


def pol(r, deg, z=0.0):
    a = math.radians(deg)
    return Vector((r * math.cos(a), r * math.sin(a), z))


class K:
    """A bmesh with what a broken thing is made of. `lite`: the phone version, the same outline without the fine things."""

    def __init__(self, seed, lite=False, lv=2):
        self.bm = bmesh.new()
        self.gain = self.bm.faces.layers.float.new('gain')
        self.has_uv = self.bm.faces.layers.int.new('has_uv')
        self.kind = self.bm.faces.layers.int.new('kind')
        self.uv = self.bm.loops.layers.uv.new('UVMap')
        self.rnd = random.Random(seed)
        self.lite = lite
        self.lv = lv

    def f(self, vs, mat, g=1.0, uvs=None):
        fc = self.bm.faces.new(vs)
        fc[self.kind] = KIND[ALIAS.get(mat, mat)]
        fc[self.gain] = g
        if uvs:
            for lp, u in zip(fc.loops, uvs):
                lp[self.uv].uv = u
            fc[self.has_uv] = 1
        return fc

    def vs(self, pts):
        return [self.bm.verts.new(p) for p in pts]

    def prism(self, top, bot, top_mat='deck', bot_mat='stone', sides='break', gain=1.0, cap_bot=True, top_uvs=None):
        """A closed slab from two loops. `sides`: one material or one per edge."""
        t, b = self.vs(top), self.vs(bot)
        n = len(t)
        self.f(t, top_mat, uvs=top_uvs)
        if cap_bot:
            self.f(list(reversed(b)), bot_mat)
        for i in range(n):
            j = (i + 1) % n
            m = sides if isinstance(sides, str) else sides[i]
            self.f((t[i], b[i], b[j], t[j]), m, gain if m == 'break' else 1.0)
        return t, b

    def beam(self, a, b, w, h, mat='iron', up=(0, 0, 1), twist=0.0, taper=1.0, gain=1.0):
        """A box section from a to b: `taper` scales the far end, as a torn end."""
        a, b = Vector(a), Vector(b)
        d = (b - a).normalized()
        s = d.cross(Vector(up))
        if s.length < 1e-4:
            s = d.orthogonal()
        s.normalize()
        u = s.cross(d).normalized()
        if twist:
            q = Matrix.Rotation(twist, 3, d)
            s2, u2 = q @ s, q @ u
        else:
            s2, u2 = s, u
        def ring(p, sa, ua, k):
            return [p + (sa * x + ua * y) * k for x, y in ((-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2))]
        r0, r1 = self.vs(ring(a, s, u, 1.0)), self.vs(ring(b, s2, u2, taper))
        for i in range(4):
            j = (i + 1) % 4
            self.f((r0[i], r0[j], r1[j], r1[i]), mat, gain)
        self.f(list(reversed(r0)), mat, gain)
        self.f(r1, mat, gain)

    def tube(self, pts, r, mat='rust', sides=3, gain=1.0):
        """A thin bar through pts: no caps."""
        pts = [Vector(p) for p in pts]
        rings = []
        for i, p in enumerate(pts):
            d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
            s = d.orthogonal().normalized()
            u = d.cross(s).normalized()
            rings.append(self.vs([p + (s * math.cos(2 * math.pi * k / sides) + u * math.sin(2 * math.pi * k / sides)) * r for k in range(sides)]))
        for a, b in zip(rings, rings[1:]):
            for k in range(sides):
                n = (k + 1) % sides
                self.f((a[k], a[n], b[n], b[k]), mat, gain)

    def shard(self, p, r, length, lean=(0.0, 0.0), mat='dark', gain=1.0):
        """A black spike hanging from p: three faces, no base (its top's in what it hangs from). The shape concept-boss-spider hangs off every deck."""
        p = Vector(p)
        a0 = self.rnd.uniform(0, 6.28)
        base = self.vs([p + Vector((math.cos(a0 + k * 2.094) * r * (0.75 + 0.5 * ((k * 7) % 3) / 2), math.sin(a0 + k * 2.094) * r, 0.25)) for k in range(3)])
        tip = self.bm.verts.new(p + Vector((lean[0], lean[1], -length)))
        for k in range(3):
            self.f((base[k], tip, base[(k + 1) % 3]), mat, gain)

    def rebar(self, p, d, length, mat='rust', r=0.09):
        """Bent bar out of a break: the fine thing, half of it goes on the phones."""
        rnd = self.rnd
        d = Vector(d).normalized()
        side = d.orthogonal().normalized()
        bend = (d + side * rnd.uniform(-0.8, 0.8) + Vector((0, 0, rnd.uniform(-0.8, 0.0)))).normalized()
        p = Vector(p)
        keep = rnd.random()
        if self.lite and keep < 0.75:
            return
        self.tube([p - d * 0.2, p + d * length * 0.55, p + d * length * 0.55 + bend * length * 0.45], r, mat)

    def chunk(self, c, size, mat='break', top='deck', rot=None, n=6, thick=None, gain=1.0, cap_bot=True, uv0=None):
        """A broken slab: an irregular n-gon, thick. rot: a matrix about c. uv0: where on the deck's picture its middle is."""
        rnd = self.rnd
        u0, v0 = uv0 if uv0 else (rnd.uniform(0.25, 0.75), rnd.uniform(0.35, 0.65))
        uvs = []
        a0 = rnd.uniform(0, 6.28)
        th = thick if thick is not None else size[2]
        c = Vector(c)
        rot = rot or Matrix.Identity(3)
        tp, bt = [], []
        for i in range(n):
            a = a0 + (i + rnd.uniform(-0.3, 0.3)) * 6.283 / n
            k = rnd.uniform(0.62, 1.12)
            x, y = math.cos(a) * size[0] * k, math.sin(a) * size[1] * k
            pull = rnd.uniform(0.72, 1.0)
            tp.append(c + rot @ Vector((x, y, th / 2)))
            bt.append(c + rot @ Vector((x * pull, y * pull, -th / 2 + rnd.uniform(-0.2, 0.2) * th)))
            uvs.append((u0 + x / (2 * HW), v0 + y / 24.0))
        return self.prism(tp, bt, top_mat=top, bot_mat='stone', sides=mat, gain=gain, cap_bot=cap_bot, top_uvs=uvs if top == 'deck' else None)

    def strip(self, pts, mat='haz', g=1.0):
        self.f(self.vs(pts), mat, g)

    def box(self, c, sz, mat, rot=None, g=1.0):
        rot = rot or Matrix.Identity(3)
        res = bmesh.ops.create_cube(self.bm, size=1.0)
        M = Matrix.Translation(Vector(c)) @ rot.to_4x4() @ Matrix.Diagonal((sz[0], sz[1], sz[2], 1.0))
        bmesh.ops.transform(self.bm, matrix=M, verts=res['verts'])
        for v in res['verts']:
            for fc in v.link_faces:
                fc[self.kind] = KIND[ALIAS.get(mat, mat)]
                fc[self.gain] = g

    def lamp(self, p, tilt=None, deg=0.0):
        """The ring barrier's red lamp, still lit: p is its post's foot, on the barrier's top (z RAIL's BLOCK_H). A post, the head and its hot band, a cap."""
        p = Vector(p)
        rot = (tilt or Matrix.Identity(3)) @ Matrix.Rotation(math.radians(deg), 3, 'Z')
        z0, z1 = BEACON[0] - BLOCK_H, BEACON[1] - BLOCK_H

        def at(z):
            return p + rot @ Vector((0, 0, z))
        self.box(at(z0 / 2), (0.34, 0.34, z0), 'dark', rot)
        self.box(at((z0 + z1) / 2), (0.5, 0.5, z1 - z0), 'lamp', rot)
        if not self.lite:
            self.box(at((z0 + z1) / 2 + 0.02), (0.52, 0.52, 0.2), 'hot', rot)

    def barrier(self, lv, side, d0, d1, step=1.875, back=True, torn0=False, torn1=False, slits=True):
        """The ring's barrier, the same section and picture, from d0 to d1 degrees. side 'in' or 'out'. torn: that end's lower, its end a break."""
        sg = 1 if side == 'out' else -1
        edge = R.LEVELS[lv]['R'] + sg * HW
        rr = lambda o: edge + sg * o  # noqa: E731
        rnd = self.rnd
        n = max(1, int(round(abs(d1 - d0) / step)))
        lo, hi = sorted((d0, d1))
        rows = []
        for i in range(n + 1):
            d = lo + (hi - lo) * i / n
            torn = (i == 0 and (torn0 if d0 < d1 else torn1)) or (i == n and (torn1 if d0 < d1 else torn0))
            h = BLOCK_H * (rnd.uniform(0.3, 0.75) if torn else 1.0)
            rows.append((d, self.vs([pol(rr(0), d, 0.0), pol(rr(0), d, h), pol(rr(0.6), d, h), pol(rr(0.6), d, -DECK_DEPTH if back else 0.0)]), h))
        face = f'face_{side}'
        for (da, a, ha), (db, b, hb) in zip(rows, rows[1:]):
            ua, ub = da / 3.75, db / 3.75
            self.f((a[0], b[0], b[1], a[1]) if sg > 0 else (b[0], a[0], a[1], b[1]), face, uvs=((ua, 0), (ub, 0), (ub, hb / 0.62), (ua, ha / 0.62)) if sg > 0 else ((ub, 0), (ua, 0), (ua, ha / 0.62), (ub, hb / 0.62)))
            self.f((a[1], b[1], b[2], a[2]), 'conc')
            if back:
                self.f((a[2], b[2], b[3], a[3]), 'conc')
        for (_d, r_, _h), flip in ((rows[0], False), (rows[-1], True)):
            self.f(list(reversed(r_)) if flip else r_, 'break', 0.8)
        if slits and not self.lite:
            k = math.ceil(lo / 3.75)
            while (k + 0.76) * 3.75 < hi - 0.3:
                tc = (k + 0.76) * 3.75
                if tc > lo + 0.3:
                    dt = math.degrees(0.95 / edge)
                    rf = rr(-0.012)
                    self.f(self.vs([pol(rf, tc - dt, 0.24), pol(rf, tc + dt, 0.24), pol(rf, tc + dt, 0.46), pol(rf, tc - dt, 0.46)]), 'slit')
                    if back:
                        rb = rr(0.612)
                        dt = math.degrees(1.25 / edge)
                        self.f(self.vs([pol(rb, tc - dt, 0.12), pol(rb, tc + dt, 0.12), pol(rb, tc + dt, 0.46), pol(rb, tc - dt, 0.46)]), 'slit')
                k += 1

    def rail(self, lv, side, d0, d1, post_every=6.0, tail0=None, tail1=None):
        """Its two rails, on posts, at the ring's heights. tail0/1: torn ends, points off the run's ends (the top rail's)."""
        sg = 1 if side == 'out' else -1
        r = R.LEVELS[lv]['R'] + sg * (HW + 0.3)
        arc = abs(d1 - d0) / 57.296 * r
        n = max(1, int(round(arc / post_every)))
        run = [pol(r, d0 + (d1 - d0) * i / n, 1.03) for i in range(n + 1)]
        path = ([Vector(p) for p in tail0] if tail0 else []) + run + ([Vector(p) for p in tail1] if tail1 else [])
        self.tube(path, 0.1, 'iron', sides=4 if not self.lite else 3, gain=1.7)
        if not self.lite:
            self.tube([p + Vector((0, 0, -0.17)) for p in run], 0.075, 'iron', sides=3, gain=1.7)
        for i, p in enumerate(run):
            if self.lite and i % 2:
                continue
            self.beam((p.x, p.y, BLOCK_H - 0.03), (p.x, p.y, 1.03), 0.15, 0.15, 'iron', up=(1, 0, 0), gain=1.6)

    def mesh(self, name):
        bm = self.bm
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        bmesh.ops.split_edges(bm, edges=bm.edges[:])
        bm.verts.ensure_lookup_table()
        bm.verts.index_update()
        gain = np.ones(len(bm.verts))
        bm.normal_update()
        lay = self.uv
        for fc in bm.faces:
            for v in fc.verts:
                gain[v.index] = fc[self.gain] or 1.0
            kind = KINDS[fc[self.kind]]
            if kind in GLOW:
                fc.material_index = 1
                for lp, u in zip(fc.loops, RR.cell(GLOW[kind])):
                    lp[lay].uv = u
                continue
            fc.material_index = 0
            lo, hi = BAND[kind]
            if fc[self.has_uv]:
                for lp in fc.loops:
                    u, v = lp[lay].uv
                    cv = min(max(v, 0.0), 1.0)
                    if kind == 'deck':
                        lp[lay].uv = (min(max(u, 0.0), 1.0), lo + (hi - lo) * cv)
                    elif kind == 'plate':
                        # (Its band has it turned: along the plate is along u.)
                        lp[lay].uv = (v, lo + (hi - lo) * min(max(u, 0.0), 1.0))
                    else:
                        lp[lay].uv = (u, lo + (hi - lo) * cv)
                continue
            # Metric box mapping, as the ring's: tiling along u, each face across its band.
            ax = max(range(3), key=lambda j: abs(fc.normal[j]))
            vals = []
            for lp in fc.loops:
                c = lp.vert.co
                a_, b_ = ((c.y, c.z) if ax == 0 else (c.x, c.z) if ax == 1 else (c.x, c.y))
                vals.append((a_ * B.UV_PER_M, b_))
            v0 = min(q[1] for q in vals)
            v1 = max(q[1] for q in vals)
            for lp, (ua, vb) in zip(fc.loops, vals):
                lp[lay].uv = (ua, lo + (hi - lo) * (vb - v0) / max(v1 - v0, 1e-6))
        me = kit.mesh_from(name, bm, mats(), recalc=False)
        return me, gain


def paint(me, gain, inward=None, floor=0.42, rays=8, dist=6.0, ao_floor=0.42, k=1.0):
    """The ring's painted light (its _sky: the oculus from above, the altar on what faces the pit), then ray AO, then the face's gain. Origin on the axis, unless `inward` says which way the pit is."""
    n = len(me.vertices)
    co = np.zeros(n * 3)
    no = np.zeros(n * 3)
    me.vertices.foreach_get('co', co)
    me.vertex_normals.foreach_get('vector', no)
    co, no = co.reshape(-1, 3), no.reshape(-1, 3)
    out = RR._sky(co, no, inward=inward, floor=floor) * k
    if rays:
        bvh = BVHTree.FromPolygons([v.co.copy() for v in me.vertices], [tuple(p.vertices) for p in me.polygons])
        rng = np.random.default_rng(5)
        dirs = rng.normal(size=(rays, 3))
        dirs /= np.linalg.norm(dirs, axis=1)[:, None]
        for i in range(n):
            nv = Vector(no[i])
            o = Vector(co[i]) + nv * 0.03
            hits = 0
            for dd in dirs:
                dv = Vector(dd)
                if dv.dot(nv) < 0:
                    dv = -dv
                if bvh.ray_cast(o, (dv + nv * 0.3).normalized(), dist)[0] is not None:
                    hits += 1
            out[i] *= ao_floor + (1 - ao_floor) * (1 - hits / rays)
    out *= gain[:, None]
    kit.set_vcol_rgb(me, out)


# --- Stills -----------------------------------------------------------------------------------------------------------------------------------------------------
def _backdrop(kind, centre):
    """What's behind a piece in the fight: the pit's lit mist or the dark wall. For the stills only: the site's own. Not exported."""
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=24, radius=1500.0)
    bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new('Backdrop')
    bm.to_mesh(me)
    bm.free()
    ca = me.color_attributes.new('Col', 'FLOAT_COLOR', 'POINT')
    for i, v in enumerate(me.vertices):
        e = v.co.z / 1500.0
        if kind == 'mist':
            k = max(0.0, 1.0 - abs(e - 0.0) * 1.9) ** 1.2
            c = (0.012 + 0.2 * k, 0.018 + 0.3 * k, 0.03 + 0.46 * k)
        else:
            c = (0.008, 0.01, 0.016)
        ca.data[i].color = (*c, 1)
    m = bpy.data.materials.new('BackdropMat')
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.remove(nt.nodes['Principled BSDF'])
    em = nt.nodes.new('ShaderNodeEmission')
    at = nt.nodes.new('ShaderNodeAttribute')
    at.attribute_name = 'Col'
    nt.links.new(at.outputs['Color'], em.inputs['Color'])
    nt.links.new(em.outputs['Emission'], nt.nodes['Material Output'].inputs['Surface'])
    me.materials.append(m)
    o = bpy.data.objects.new('Backdrop', me)
    bpy.context.scene.collection.objects.link(o)
    o.location = centre
    return o


STILL_AMBIENT = RR.AMB   # The ring's stills': the ring's cold dark.


def still(name, eye, look, fov=82.0, backdrop='mist', ambient=STILL_AMBIENT):
    os.makedirs(A.STILLS, exist_ok=True)
    scene = bpy.context.scene
    bd = _backdrop(backdrop, eye) if backdrop else None
    cam = bpy.data.objects.new('StillCam', bpy.data.cameras.new('StillCam'))
    scene.collection.objects.link(cam)
    e, lk = Vector(eye), Vector(look)
    cam.location = e
    cam.rotation_mode = 'QUATERNION'
    cam.rotation_quaternion = (lk - e).normalized().to_track_quat('-Z', 'Y')
    cam.data.sensor_fit = 'VERTICAL'
    cam.data.angle_y = math.radians(fov)
    cam.data.clip_start = 0.05
    cam.data.clip_end = 4000.0
    scene.camera = cam
    w = bpy.data.worlds.new('Ambient')
    w.use_nodes = True
    w.node_tree.nodes['Background'].inputs['Color'].default_value = (*ambient, 1)
    scene.world = w
    scene.render.engine = 'BLENDER_EEVEE'
    scene.render.resolution_x, scene.render.resolution_y = 1280, 720
    scene.view_settings.view_transform = 'Standard'
    scene.view_settings.look = 'None'
    scene.render.image_settings.file_format = 'PNG'
    p = os.path.join(A.STILLS, name + '.png')
    scene.render.filepath = p
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(p)
    W, H = img.size
    px = np.array(img.pixels[:], np.float32).reshape(H, W, 4)
    k = 7
    out = px[np.ix_((np.arange(H) // k) * k, (np.arange(W) // k) * k)]
    im2 = bpy.data.images.new(name + '-px7', W, H)
    im2.pixels.foreach_set(out.ravel())
    im2.filepath_raw = os.path.join(A.STILLS, name + '-px7.png')
    im2.file_format = 'PNG'
    im2.save()
    bpy.data.objects.remove(cam)
    if bd:
        bpy.data.objects.remove(bd)


def clear():
    for o in list(bpy.context.scene.objects):
        if o.type == 'MESH':
            me = o.data
            bpy.data.objects.remove(o)
            bpy.data.meshes.remove(me)     # (So the phone version's nodes keep the same names.)


def deliver(name, build, budget, shots, animations=False, after=None):
    """build(lite) links the piece's objects. The stills, the full glb, and the phones' if it's over 500. shots: [(suffix, eye, look, fov, backdrop)]."""
    build(False)
    ms = [o for o in bpy.context.scene.objects if o.type == 'MESH']
    tris = A._check(kit, name, budget)
    for suffix, eye, look, fov, bd in shots:
        still(name + suffix, eye, look, fov, bd)
    if after:
        after()
    path = A.export(name, animations=animations)
    print(f'ASSET {name}: {tris} tris (budget {budget}), {os.path.getsize(path)} bytes -> {path}')
    _ = ms
    clear()
    if tris > 500:
        build(True)
        lt = sum(kit.tris(o.data) for o in bpy.context.scene.objects if o.type == 'MESH')
        if after:
            after()
        lp = A.export(name + '.lite', animations=animations)
        print(f'ASSET {name}.lite: {lt} tris, {lt / tris:.0%} of full, {os.path.getsize(lp)} bytes -> {lp}')


# --- L3's stubs ------------------------------------------------------------------------------------------------------------------------------------------------
L3_R = R.LEVELS[3]['R']
L3_OUT = L3_R + HW            # 227.8
WALL = R.WALL_R


def deck_uv(lv, p):
    """Where a point in the piece's frame falls on the deck's picture: across, inner edge to outer; along, a piece's length to 1."""
    Rr = R.LEVELS[lv]['R']
    r = math.hypot(p[0], p[1])
    th = math.degrees(math.atan2(p[1], p[0]))
    return ((r - (Rr - HW)) / (2 * HW), th / SEG)


def l3_stub(name, seed, inner, arm, budget, barrier=(0.0, 7.5), rail=(0.0, 7.5), lamp=True, hang=None, tail=None, lip_len=(1.6, 5.0), lamp_arm=5.7):
    """inner: (degrees, depth from the outer edge) down from 7.5 to 0. arm: how far the brackets reach from the deck's outer edge."""

    def build(lite):
        k = K(seed, lite, lv=3)
        rnd = k.rnd
        o_d = (0.0, 1.875, 3.75, 5.625, 7.5)
        top = [pol(L3_OUT, d) for d in o_d] + [pol(L3_OUT - dp, d) for d, dp in inner]
        low = [pol(L3_OUT, d, -DECK_DEPTH) for d in o_d]
        for d, dp in inner:
            low.append(pol(L3_OUT - dp + rnd.uniform(0.5, min(1.6, dp * 0.4)), d, -DECK_DEPTH + rnd.uniform(0.0, 0.7)))
        sides = ['stone'] * 4 + ['break'] * (len(inner) + 1)
        k.prism(top, low, top_mat='deck', bot_mat='stone', sides=sides, gain=BREAK_GAIN, top_uvs=[deck_uv(3, p) for p in top])
        # The brackets: arm out of the wall, strut under it, plate on the wall. These are what's left holding it, and they run on past the tear.
        for d in (1.6, 5.7):
            reach = arm * rnd.uniform(0.86, 1.08)
            root, tipr = WALL + 0.3, L3_OUT - reach
            dd = d + rnd.uniform(-0.5, 0.5)
            k.beam(pol(root, d, -3.15), pol(tipr, dd, -3.15 - reach * rnd.uniform(0.02, 0.09)), 0.95, 1.1, 'iron', taper=0.7, gain=1.5)
            k.beam(pol(root, d, -14.5), pol(L3_OUT - reach * 0.62, d + (dd - d) * 0.6, -3.5), 0.8, 0.8, 'iron', gain=1.3)
            k.beam(pol(root + 0.1, d, -15.5), pol(root + 0.1, d, -2.0), 2.0, 0.5, 'iron', up=(math.cos(math.radians(d)), math.sin(math.radians(d)), 0))
            if not lite:
                k.beam(pol(L3_OUT - reach * 0.33, d, -3.6), pol(L3_OUT - reach * 0.33, d, -9.0), 0.4, 0.4, 'rust', gain=1.0)
            if d == lamp_arm:
                # The fallen edge's lamp, hanging off the arm's tip by its cable, still lit: the deck hides the barrier's own from below, and this is the red point the concept has on every remain.
                tip = pol(tipr + 0.8, dd, -3.6 - reach * 0.05)
                low_ = tip + Vector((0.3, -0.2, -3.4))
                k.tube([tip, tip + Vector((0.2, 0.0, -1.7)), low_], 0.07, 'dark', sides=3)
                k.box(low_ + Vector((0, 0, -0.3)), (0.62, 0.62, 0.6), 'lamp', Matrix.Rotation(0.3, 3, 'Y'))
                if not lite:
                    k.box(low_ + Vector((0, 0, -0.3)), (0.66, 0.66, 0.22), 'hot', Matrix.Rotation(0.3, 3, 'Y'))
        # A waler along the arms: the ledge's one straight line, the neighbours' run on from it.
        k.beam(pol(L3_OUT - 1.4, -0.05, -3.4), pol(L3_OUT - 1.4, 7.55, -3.4), 0.7, 0.8, 'iron', gain=1.2)
        # What hangs off the lip, black, and the rebar fringe.
        for d, dp in inner:
            for j in range(1 if lite else 2):
                t = rnd.uniform(-0.25, 0.25)
                p = pol(L3_OUT - dp + rnd.uniform(0.7, 1.4), d + t, -DECK_DEPTH + 0.1)
                k.shard(p, rnd.uniform(0.5, 0.95), rnd.uniform(*lip_len) * (1.0 if j == 0 else 0.6), lean=(rnd.uniform(-0.5, 0.5), rnd.uniform(-0.5, 0.5)))
            k.rebar(pol(L3_OUT - dp + 0.1, d + rnd.uniform(-0.3, 0.3), -1.3), (-math.cos(math.radians(d)), -math.sin(math.radians(d)), rnd.uniform(-0.5, 0.1)), rnd.uniform(1.6, 3.2))
        if hang:
            # A slab that's let go at one edge and hangs off its bars.
            d, dp, w, ln, ang = hang
            hr = L3_OUT - dp
            c = pol(hr, d, -DECK_DEPTH)
            radial = Vector((math.cos(math.radians(d)), math.sin(math.radians(d)), 0))
            tang = Vector((-radial.y, radial.x, 0))
            dn = (radial * -math.cos(ang) + Vector((0, 0, -math.sin(ang)))).normalized()
            nrm = tang.cross(dn).normalized()
            a0, a1 = c - tang * w / 2, c + tang * w / 2
            b0, b1 = a0 + dn * ln * 0.8 + tang * 1.0, a1 + dn * ln * 1.1 - tang * 1.8
            mid = (b0 + b1) / 2 + dn * 1.4 + tang * 0.6
            t = nrm * 0.5
            k.prism([p + t for p in (a0, a1, b1, mid, b0)], [p - t for p in (a0, a1, b1, mid, b0)], top_mat='stone', bot_mat='stone', sides='break', gain=0.42)
            k.shard(mid, 0.5, 2.4)
        # The barrier along the wall side, and its rail, torn where the deck went.
        if barrier:
            k.barrier(3, 'out', barrier[0], barrier[1], torn1=barrier[1] < 7.5, torn0=barrier[0] > 0.0)
        if rail:
            k.rail(3, 'out', rail[0], rail[1], tail1=tail)
        if lamp:
            k.lamp(pol(L3_OUT + 0.3, barrier[0] + 0.11 + (0.0 if barrier[0] == 0 else 0.3), BLOCK_H))
        me, gain = k.mesh(name)
        paint(me, gain)
        A.obj(me)

    # From where the rider sees it: L2's outer lane, 30 m under it, looking up and out. Then the same from close, and over the pit.
    r2 = R.lane_r(2, 'out')
    dz = R.LEVELS[2]['z'] - R.LEVELS[3]['z'] + 1.45
    shots = [('', pol(r2, -7.0, dz), pol(L3_OUT - 4, 3.75, -5.0), 82.0, 'wall'),
             ('-close', pol(L3_OUT - 34, -1.0, -8.0), pol(L3_OUT - 3, 4.0, -3.0), 62.0, 'wall'),
             ('-over', pol(L3_OUT - 30, 15.0, 7.0), pol(L3_OUT - 3, 3.75, -1.0), 62.0, 'wall')]
    deliver(name, build, budget, shots)


BREAK_GAIN = 0.62


# --- L1's fragments ----------------------------------------------------------------------------------------------------------------------------------------------
L1_R = R.LEVELS[1]['R']
L1_IN, L1_OUT = L1_R - HW, L1_R + HW
PIER_TOP = -2.5


def l1_fragment(name, seed, plan, tilt_radial, tilt_along, budget, rails, lamps, n_shards=11, girders=()):
    """plan: (r, degrees, torn edge to the next point?) round the slab, anticlockwise from above. Tilted as a whole about its middle. Left on L1's piers: the struts run down to
    both rows at both its ends (r 132 and 148, at 0 and 7.5 degrees), a little past the capitals' tops, so it stands right on either turn of the row, even or odd.
    rails: (side, d0, d1). lamps: (side, deg). girders: (deg, r0, r1, drop0, drop1): snapped beams through it at their own angle."""

    def build(lite):
        k = K(seed, lite, lv=1)
        rnd = k.rnd
        rs = [p[0] for p in plan]
        ds = [p[1] for p in plan]
        mid_r, mid_d = (min(rs) + max(rs)) / 2, (min(ds) + max(ds)) / 2
        pivot = pol(mid_r, mid_d, -0.4)
        radial = Vector((math.cos(math.radians(mid_d)), math.sin(math.radians(mid_d)), 0))
        along = Vector((-radial.y, radial.x, 0))
        M3 = Matrix.Rotation(tilt_radial, 3, along) @ Matrix.Rotation(tilt_along, 3, radial)
        M4 = Matrix.Translation(pivot) @ M3.to_4x4() @ Matrix.Translation(-pivot)

        def T(p):
            return pivot + M3 @ (Vector(p) - pivot)
        top, bot, sides, uvs = [], [], [], []
        for r, d, torn in plan:
            top.append(T(pol(r, d, 0.0)))
            uvs.append(deck_uv(1, pol(r, d)))
            pull = rnd.uniform(0.4, 1.5) if torn else 0.0
            rr = r + (mid_r - r) / max(abs(mid_r - r), 1e-3) * pull
            dd = d + (mid_d - d) / max(abs(mid_d - d), 1e-3) * (pull / r * 57.3)
            bot.append(T(pol(rr, dd, -DECK_DEPTH + (rnd.uniform(0.0, 0.8) if torn else 0.0))))
            sides.append('break' if torn else 'stone')
        k.prism(top, bot, top_mat='deck', bot_mat='stone', sides=sides, gain=BREAK_GAIN, top_uvs=uvs)
        # Rails on it, torn at the ends where the deck went. Built level, then tipped with the slab.
        for side, d0, d1 in rails:
            sg = 1 if side == 'out' else -1
            rb = L1_R + sg * (HW + 0.3)
            m0 = len(k.bm.verts)
            k.barrier(1, side, d0, d1, torn0=True, torn1=True)
            k.rail(1, side, d0, d1, post_every=5.0,
                   tail1=[pol(rb - sg * 0.4, d1 + 0.5, 1.6), pol(rb - sg * 1.3, d1 + 1.0, 1.4)])
            k.bm.verts.ensure_lookup_table()
            bmesh.ops.transform(k.bm, matrix=M4, verts=k.bm.verts[m0:])
        for side, d in lamps:
            sg = 1 if side == 'out' else -1
            k.lamp(T(pol(L1_R + sg * (HW + 0.3), d, BLOCK_H - 0.02)), tilt=M3, deg=d)
        # Struts down to the two rows' capitals. Tree-like, as the concept's: they lean in to the slab.
        for r_p, d_p in ((132.0, 0.0), (148.0, 0.0), (132.0, 7.5), (148.0, 7.5)):
            u_r = min(max(r_p, min(rs) + 2.0), max(rs) - 2.0)
            u_d = min(max(d_p, min(ds) + 0.8), max(ds) - 0.8)
            u_r = u_r + (mid_r - u_r) * 0.2
            u_d = u_d + (mid_d - u_d) * 0.25
            k.beam(pol(r_p, d_p, PIER_TOP - 1.4), T(pol(u_r, u_d, -DECK_DEPTH + 0.2)), 1.0, 1.0, 'iron', gain=1.0)
        # The girders: through it and on past the tear, at their own angles.
        for d, r0, r1, dr0, dr1 in girders:
            k.beam(T(pol(r0, d, -DECK_DEPTH - 0.2 - dr0)), T(pol(r1, d + rnd.uniform(-0.8, 0.8), -DECK_DEPTH - 0.2 - dr1)), 0.9, 1.3, 'iron', up=(0, 0, 1), taper=0.6, twist=rnd.uniform(-0.3, 0.3), gain=1.4)
        # Black spikes hang straight down, whatever the slab's doing: the concept's outline, short ones and a few long.
        d_lo, d_hi = min(ds), max(ds)
        r_lo, r_hi = min(rs), max(rs)
        for i in range(n_shards if not lite else int(n_shards * 0.65)):
            r = rnd.uniform(r_lo + 1.0, r_hi - 1.0)
            d = rnd.uniform(d_lo + 0.3, d_hi - 0.3)
            ln = rnd.uniform(1.8, 4.0) if i % 3 else rnd.uniform(5.5, 10.0)
            k.shard(T(pol(r, d, -DECK_DEPTH + 0.15)), rnd.uniform(0.55, 1.15) * (1.15 if ln > 5 else 1.0), ln, lean=(rnd.uniform(-0.7, 0.7), rnd.uniform(-0.7, 0.7)))
        for (r, d, torn) in plan:
            if torn:
                out = (Vector(pol(r, d)) - Vector(pol(mid_r, mid_d))).normalized()
                k.rebar(T(pol(r, d, -1.2)), (out.x, out.y, rnd.uniform(-0.6, 0.0)), rnd.uniform(1.6, 3.2))
        me, gain = k.mesh(name)
        paint(me, gain)
        A.obj(me)

    # L2's inner lane, 30 m up: where the rider looks down on it. Then level with it, as the concept's lower right, its spikes against the mist.
    r2 = R.lane_r(2, 'in')
    z2 = R.LEVELS[2]['z'] + 1.45
    shots = [('', pol(r2, -11.0, z2), pol(L1_R, 3.75, -3.0), 82.0, 'mist'),
             ('-close', pol(L1_R + 40, 18.0, 3.0), pol(L1_R, 3.75, -4.0), 62.0, 'mist'),
             ('-over', pol(L1_R - 26, -7.0, 9.0), pol(L1_R, 3.75, -3.0), 62.0, 'mist')]
    deliver(name, build, budget, shots)


# --- Where the ramps tore off L2 --------------------------------------------------------------------------------------------------------------------------------
L2_R = R.LEVELS[2]['R']
GAP_HALF = 5 * 3.75 / 2       # L2's barrier's left out over 5 of its 3.75 degree pieces at each ramp: 18.75 degrees.
RAMP_SKEW = 28.0              # degrees off the road's line: as the ramps come in, so the tongue's a slip road, not a pier
RAMP_LEN = 22.0


def ramp_stub(name, seed, inner, budget):
    """A tongue of ramp hanging off L2's edge, its plate, its yellow kerbs, its truss snapped under it, and the barrier's two torn ends either side of it, filling the gap the ramp left.
    Centred on angle 0 (+X): turned to the gap's centre, not the crossing's (road: 50.625, 129.375, 234.375, 253.125, 339.375 for both edges).
    Its tongue points back along the ring (theta falling), as the ramps that arrive here do: 6 of the 10. A leaving one's the mirror, and there's no ramp left to tell them apart by."""
    side = 'in' if inner else 'out'
    d = -1.0 if inner else 1.0
    edge = L2_R + d * HW
    root = math.degrees(0.5 * 11.8 / math.sin(math.radians(RAMP_SKEW)) / edge)   # half its root along the edge, degrees

    def build(lite):
        k = K(seed, lite, lv=2)
        rnd = k.rnd
        jag = [0.32, 0.82, 0.58, 1.0, 0.5, 0.26]
        n = len(jag)
        al = math.radians(RAMP_SKEW)

        def P(u, t, z=0.0):
            """u -1..1 across its root, t 0..1 out along the tongue."""
            th = u * root
            b = pol(edge - d * 0.02, th)
            rad = Vector((math.cos(math.radians(th)), math.sin(math.radians(th)), 0))
            tan = Vector((-rad.y, rad.x, 0))
            dr = rad * d * math.sin(al) - tan * math.cos(al)
            dist = t * RAMP_LEN
            sag = dist * 0.05 + 0.0035 * dist * dist
            return b + dr * dist + Vector((0, 0, z - sag))

        top, bot = [], []
        for i in range(n):
            u = -1 + 2 * i / (n - 1)
            ln = jag[i]
            top.append(k.vs([P(u, ln * s) for s in (0.0, 0.5, 1.0)]))
            bot.append(k.vs([P(u, ln * s, -1.25) for s in (0.0, 0.5, max(0.72, 1.0 - rnd.uniform(0.05, 0.2)))]))
        for i, (a, b, c, e) in enumerate(zip(top, top[1:], bot, bot[1:])):
            u0, u1 = i / (n - 1), (i + 1) / (n - 1)
            for s in (0, 1):
                v = lambda ln, ss: ln * ss * RAMP_LEN / 12.0  # noqa: E731
                k.f((a[s], b[s], b[s + 1], a[s + 1]), 'plate', uvs=((u0, v(jag[i], s / 2)), (u1, v(jag[i + 1], s / 2)), (u1, v(jag[i + 1], (s + 1) / 2)), (u0, v(jag[i], (s + 1) / 2))))
                k.f((e[s], c[s], c[s + 1], e[s + 1]), 'stone')
            k.f((a[2], c[2], e[2], b[2]), 'break', BREAK_GAIN)
        for s in (0, 1):
            k.f((top[0][s], bot[0][s], bot[0][s + 1], top[0][s + 1]), 'stone')
            k.f((top[-1][s], top[-1][s + 1], bot[-1][s + 1], bot[-1][s]), 'stone')
        # The kerbs, the plan's yellow, along the tongue's two sides, a rail on each that's lost its far end.
        for u, reach in ((-0.93, 0.34), (0.93, 0.3)):
            ku = reach * RAMP_LEN * B.UV_PER_M
            a0, b0 = P(u, 0.0), P(u, reach)
            up = Vector((0, 0, 0.55))
            nrm = (P(u + 0.05, 0.0) - P(u - 0.05, 0.0)).normalized() * 0.17
            k.f(k.vs([a0 - nrm, b0 - nrm, b0 - nrm + up, a0 - nrm + up]), 'kerb', 1.2, uvs=((0, 0), (ku, 0), (ku, 1), (0, 1)))
            k.f(k.vs([b0 + nrm, a0 + nrm, a0 + nrm + up, b0 + nrm + up]), 'kerb', 1.2, uvs=((ku, 0), (0, 0), (0, 1), (ku, 1)))
            k.f(k.vs([a0 - nrm + up, b0 - nrm + up, b0 + nrm + up, a0 + nrm + up]), 'kerb', 1.2, uvs=((0, 0.9), (ku, 0.9), (ku, 1), (0, 1)))
            k.f(k.vs([b0 - nrm, b0 + nrm, b0 + nrm + up, b0 - nrm + up]), 'break', BREAK_GAIN)
            k.tube([P(u, 0.0, 1.03), P(u, reach * 0.55, 1.03), P(u, reach, 1.03), P(u, reach * 1.35, 0.4) + Vector((rnd.uniform(-0.6, 0.6), rnd.uniform(-0.6, 0.6), -0.8)),
                    P(u, reach * 1.6, -0.2) + Vector((rnd.uniform(-1.0, 1.0), rnd.uniform(-1.0, 1.0), -2.6))], 0.09, 'iron', sides=4, gain=1.7)
            k.beam(P(u, reach * 0.5, 0.5), P(u, reach * 0.5, 1.03), 0.15, 0.15, 'iron', up=(1, 0, 0), gain=1.6)
        # A plate of it peeled up where it tore, on its hinge: the deck hides everything lower from the seat, so this is what says the ramp went. Plate on its underside, the break to the road.
        hinge0, hinge1 = P(-0.62, 0.42), P(0.5, 0.5)
        run = (hinge1 - hinge0).normalized()
        out = (P(0.0, 1.0) - P(0.0, 0.0)).normalized()
        lift = (out * 0.52 + Vector((0, 0, 0.85))).normalized()
        L_ = 5.2
        tipa, tipb, tipc = hinge0 + lift * L_ * 0.8 + run * 1.0, (hinge0 + hinge1) / 2 + lift * L_ * 1.15 - run * 0.6, hinge1 + lift * L_ * 0.72 - run * 1.2
        pts = [hinge0, hinge1, tipc, tipb, tipa]
        nrm = run.cross(lift).normalized() * 0.45
        k.prism([p + nrm for p in pts], [p - nrm for p in pts], top_mat='plate', bot_mat='break', sides='break', gain=BREAK_GAIN + 0.25)
        k.rebar(tipb, lift, rnd.uniform(1.6, 2.4), r=0.11)
        k.rebar(tipa, lift + run * -0.6, rnd.uniform(1.4, 2.2), r=0.11)
        # The truss under it: top chords past the tear, bottom chords hanging further, diagonals between. This is what the rider sees it by, against the mist.
        for u, far, fall in (((0.46, 1.34, 3.2),) if lite else ((-0.5, 1.12, 1.4), (0.46, 1.34, 3.2))):
            k.beam(P(u, 0.0, -1.3), P(u, far, -1.3) + Vector((0, 0, -fall * 0.3)), 0.7, 0.85, 'iron', taper=0.65, gain=1.5)
            lo0 = P(u, -0.02, -4.7)
            lo1 = P(u, far * 0.74, -4.7) + Vector((0, 0, -fall))
            k.beam(lo0, lo1, 0.55, 0.65, 'iron', taper=0.7, gain=1.4)
            for s0, s1 in (((0.0, 0.26), (0.52, 0.78)) if lite else ((0.0, 0.26), (0.26, 0.52), (0.52, 0.78))):
                a = P(u, s0 * far, -1.4) + Vector((0, 0, -fall * 0.3 * s0))
                b = lo0.lerp(lo1, min(1.0, s1 / 0.74))
                k.beam(a, b, 0.36, 0.36, 'iron', up=(1, 0, 0), gain=1.3)
        # Black spikes and bars off the tear.
        for i in range(n):
            u = -1 + 2 * i / (n - 1)
            ln = jag[i]
            for _j in range(2):
                if lite and _j:
                    rnd.random()
                    continue
                k.shard(P(u + rnd.uniform(-0.1, 0.1), ln * rnd.uniform(0.72, 0.98), -1.1), rnd.uniform(0.4, 0.8), rnd.uniform(1.6, 6.0), lean=(rnd.uniform(-0.5, 0.5), rnd.uniform(-0.5, 0.5)))
            k.rebar(P(u, ln * 0.95, -0.6), P(u, 1.4) - P(u, 0.2), rnd.uniform(1.5, 3.0))
        # The barrier either side, running out from the ring's own to where it tore: its last lamp leaning out, still lit.
        bar = edge + d * 0.3
        for sign in (-1, 1):
            d_far = sign * GAP_HALF
            d_tear = sign * (root + 0.4 + rnd.uniform(0.0, 0.5))
            if sign < 0:
                k.barrier(2, side, d_far, d_tear, torn1=True)
            else:
                k.barrier(2, side, d_tear, d_far, torn0=True)
            hang_a = pol(bar + d * 1.6, d_tear + sign * -0.45, 0.4)
            hang_b = pol(bar + d * 3.8, d_tear + sign * -0.8, -1.6)
            k.rail(2, side, d_far, d_tear, tail1=[hang_a, hang_b])
            lean_axis = Vector((-math.sin(math.radians(d_tear)), math.cos(math.radians(d_tear)), 0))
            k.lamp(pol(bar, d_tear - sign * 0.3, BLOCK_H - 0.03), tilt=Matrix.Rotation(d * 0.42, 3, lean_axis), deg=d_tear)
            # Under its last bit, spikes off where the deck's edge cracked.
            for j in range(1 if lite else 2):
                dd = sign * (root + 0.3 + j * 1.3)
                k.shard(pol(edge + d * 0.7, dd, -DECK_DEPTH + 0.2), 0.5, rnd.uniform(1.2, 3.2), lean=(rnd.uniform(-0.3, 0.3), rnd.uniform(-0.3, 0.3)))
        me, gain = k.mesh(name)
        paint(me, gain)
        A.obj(me)

    r_lane = R.lane_r(2, side)
    far = R.lane_r(2, 'out' if inner else 'in')
    shots = [('', pol(r_lane, -8.5, 1.45), pol(edge + d * 4.0, 0.0, -1.5), 82.0, 'mist'),
             ('-close', pol(far, -5.0, 1.45), pol(edge + d * 3.0, 1.0, -2.0), 62.0, 'mist'),
             ('-over', pol(edge + d * 36.0, 9.0, -4.0), pol(edge + d * 4.0, 0.0, -3.0), 62.0, 'mist')]
    deliver(name, build, budget, shots)


# --- What fell, on the pit's floor --------------------------------------------------------------------------------------------------------------------------------
def rx(a, b):
    return Matrix.Rotation(a, 3, 'Z') @ Matrix.Rotation(b, 3, 'X')


def debris_pile(name, seed, budget):
    """A heap about 44 across: whole deck slabs on end in the middle, leaning on each other, smaller ones run out from it. Seen from 70 m up, so it's tops and edges. No undersides."""

    def build(lite):
        k = K(seed, lite, lv=2)
        rnd = k.rnd
        tops = ('deck', 'deck', 'break')
        # (x, y, half-sizes, rotation about z, tilt, z)
        for x, y, sx, sy, a, t, z in (
            (-2.5, 1.0, 11.0, 6.5, 0.4, 1.02, 7.0), (5.0, -3.0, 9.5, 6.0, 2.1, 0.86, 6.0), (-3.5, -6.5, 8.0, 5.5, 3.9, 0.66, 4.8), (4.5, 6.5, 8.5, 5.0, 5.2, 0.72, 5.0),
            (-13.0, 3.5, 7.5, 5.5, 1.1, 0.34, 2.0), (13.5, 2.0, 7.0, 6.0, 4.5, 0.3, 1.8), (1.0, 15.0, 6.5, 4.5, 2.9, 0.26, 1.4), (-1.5, -16.0, 7.5, 4.5, 0.3, 0.32, 1.5),
            (-18.5, -7.0, 4.5, 3.5, 5.6, 0.2, 0.7), (18.0, -9.0, 4.0, 3.0, 2.4, 0.22, 0.7), (15.5, 12.0, 3.5, 2.8, 1.5, 0.16, 0.6), (-16.0, 13.0, 4.5, 2.6, 3.5, 0.24, 0.8), (6.0, -19.0, 3.2, 2.4, 0.9, 0.18, 0.5),
        ):
            n = 6 if sx > 6 else 5
            k.chunk((x, y, z), (sx, sy, 2.5), mat='break', top=tops[int(rnd.random() * 3) % 3], rot=rx(a, t), n=n, thick=2.5, gain=BREAK_GAIN, cap_bot=False)
        # Barrier blocks in it, the hazard's yellow catching: the one colour in the heap.
        for x, y, a, ln, t in ((9.0, 11.0, 0.7, 9.0, 0.5), (-11.0, -11.0, 2.4, 8.0, 0.35), (-7.0, 8.5, 4.4, 7.0, 0.7)):
            c = Vector((x, y, 2.6))
            dv = Vector((math.cos(a), math.sin(a), 0))
            k.beam(c - dv * ln / 2 + Vector((0, 0, -1.8 * t)), c + dv * ln / 2 + Vector((0, 0, 1.8 * t)), 1.1, 1.0, 'kerb', up=(0.3, 0.2, 1), gain=0.9)
        # Girders, snapped, sticking out of it at all angles: the outline's spikes.
        for (x, y, z), (x2, y2, z2) in (((-2.0, 3.0, 3.0), (-9.5, 9.5, 17.5)), ((4.0, -5.0, 3.0), (14.5, -8.5, 13.0)), ((1.0, -1.5, 2.5), (5.0, 2.5, 19.0)), ((-8.0, -5.0, 1.5), (-16.5, -15.0, 8.0))):
            k.beam((x, y, z), (x2, y2, z2), 0.95, 1.2, 'iron', taper=0.55, twist=rnd.uniform(-0.5, 0.5), gain=1.5)
        # Rails, bent, lying over it.
        for pts in (((-20.0, 5.0, 1.6), (-13.0, 8.5, 4.2), (-8.0, 14.0, 6.2), (-2.0, 15.5, 3.4)), ((10.0, -14.0, 2.0), (15.0, -11.0, 5.4), (19.5, -4.0, 3.6), (21.0, 2.0, 0.8))):
            k.tube(pts, 0.14, 'iron', sides=3, gain=1.5)
        for i in range(8):
            a = rnd.uniform(0, 6.28)
            r = rnd.uniform(3.0, 14.0)
            k.rebar((r * math.cos(a), r * math.sin(a), rnd.uniform(1.5, 8.0)), (math.cos(a), math.sin(a), rnd.uniform(0.2, 1.2)), rnd.uniform(2.0, 4.0), r=0.13)
        me, gain = k.mesh(name)
        # Turned any way on the floor, so no altar side: it stays dim, what the mist doesn't hide.
        paint(me, gain, inward=(0.6, 0.8, 0), floor=0.3, k=0.8)
        A.obj(me)

    # From L2, 70 m up; then from the floor, over its top.
    shots = [('', (-62.0, -22.0, 71.45), (0.0, 0.0, 3.0), 82.0, 'mist'),
             ('-close', (-44.0, -30.0, 22.0), (0.0, 0.0, 5.0), 62.0, 'mist')]
    deliver(name, build, budget, shots)


# --- What falls with the deck segments ----------------------------------------------------------------------------------------------------------------------------
CHUNK_DUR = 3.0
CHUNK_FPS = 24
CHUNK_GRAVITY = 24.0
_EDGE = L2_R + HW


def _chunk1(k):
    # A big piece of deck, its barrier, rail and lamp still on, as a deck segment's outer edge.
    k.chunk(pol(_EDGE - 5.5, 0, -1.25), (8.5, 6.0, 2.5), n=8, thick=2.5, gain=BREAK_GAIN, uv0=(0.76, 0.3))
    k.barrier(2, 'out', -2.4, 2.4, torn0=True, torn1=True, step=1.2)
    k.rail(2, 'out', -2.4, 2.4, post_every=4.5)
    k.lamp(pol(_EDGE + 0.3, 1.9, BLOCK_H - 0.03), deg=1.9)
    for a in (0.5, 2.4, 3.9, 5.2):
        k.rebar(pol(_EDGE - 5.5, 0, -1.2) + Vector((math.cos(a) * 7.5, math.sin(a) * 5.0, 0)), (math.cos(a), math.sin(a), -0.2), k.rnd.uniform(1.8, 3.0), r=0.12)
    for a in (0.8, 2.2, 3.5, 4.8, 5.8):
        k.shard(pol(_EDGE - 5.5, 0, -2.2) + Vector((math.cos(a) * 4.5, math.sin(a) * 3.2, 0)), 0.8, k.rnd.uniform(1.5, 4.0))


def _chunk2(k):
    # Deck with its lane line and tyre lines, the road on it.
    k.chunk((0, 0, -1.25), (6.5, 5.0, 2.5), n=7, thick=2.5, gain=BREAK_GAIN, uv0=(0.5, 0.4))
    for a in (0.2, 1.8, 3.0, 4.4):
        k.rebar((math.cos(a) * 5.8, math.sin(a) * 4.4, -1.3), (math.cos(a), math.sin(a), 0.1), k.rnd.uniform(1.8, 3.0), r=0.12)
    for a in (1.0, 2.6, 4.2):
        k.shard((math.cos(a) * 3.2, math.sin(a) * 2.4, -2.2), 0.7, k.rnd.uniform(1.5, 3.2))


def _chunk3(k):
    # A long run of barrier off the deck's edge, hazard side showing, rail torn past both ends.
    k.barrier(2, 'out', -2.2, 2.2, torn0=True, torn1=True, step=1.1, back=True)
    k.chunk(pol(_EDGE - 1.6, 0, -1.2), (2.2, 6.6, 2.0), n=6, thick=2.4, top='conc', gain=BREAK_GAIN)
    k.rail(2, 'out', -2.2, 2.2, post_every=3.6,
           tail0=[pol(_EDGE + 1.8, -3.6, 0.4), pol(_EDGE + 0.9, -2.9, 1.0)], tail1=[pol(_EDGE - 0.4, 2.9, 1.9), pol(_EDGE - 1.8, 3.6, 2.8)])
    k.lamp(pol(_EDGE + 0.3, -1.8, BLOCK_H - 0.03), deg=-1.8)


def _chunk4(k):
    # A wedge of deck, its girder through it and out past the tear.
    k.chunk((0, 0, -1.25), (5.5, 3.6, 2.5), n=6, thick=2.5, gain=BREAK_GAIN)
    k.beam((-5.5, -1.0, -3.0), (9.5, 1.2, -3.4), 1.0, 1.3, 'iron', taper=0.6, twist=0.3, gain=1.5)
    k.beam((-3.0, 2.5, -3.0), (-3.5, -7.0, -3.3), 0.8, 1.0, 'iron', taper=0.6, gain=1.5)
    for a in (0.6, 2.2, 3.8, 5.0):
        k.rebar((math.cos(a) * 4.8, math.sin(a) * 3.0, -1.2), (math.cos(a), math.sin(a), -0.2), k.rnd.uniform(1.5, 2.6), r=0.11)


def _chunk5(k):
    # A smaller slab with its broken face up.
    k.chunk((0, 0, -1.0), (3.8, 3.0, 2.0), n=6, thick=2.0, top='break', gain=BREAK_GAIN)
    for a in (0.4, 1.8, 3.2, 4.6):
        k.rebar((math.cos(a) * 3.2, math.sin(a) * 2.4, -1.0), (math.cos(a), math.sin(a), 0.2), k.rnd.uniform(1.4, 2.4), r=0.11)


def _chunk6(k):
    # Steel: two girders of a truss still bolted, a diagonal between, a ramp's yellow kerb on one.
    k.beam((-6.0, -1.0, 0.0), (6.0, -1.8, 0.4), 0.8, 1.05, 'iron', taper=0.7, gain=1.5)
    k.beam((-5.0, 2.2, -1.0), (5.5, 2.6, -0.3), 0.8, 1.05, 'iron', taper=0.7, twist=0.4, gain=1.5)
    k.beam((-4.0, -1.1, 0.0), (0.0, 2.3, -0.8), 0.45, 0.45, 'rust', gain=1.2)
    k.beam((0.0, 2.3, -0.8), (3.5, -1.5, 0.2), 0.45, 0.45, 'rust', gain=1.2)
    k.beam((3.5, -1.5, 0.2), (5.0, 2.5, -0.4), 0.45, 0.45, 'rust', gain=1.2)
    k.beam((-6.0, -1.0, 0.75), (-0.5, -1.25, 0.9), 0.42, 0.55, 'kerb', gain=1.2)


CHUNKS = (_chunk1, _chunk2, _chunk3, _chunk4, _chunk5, _chunk6)
# Where each stands in the cluster (none overlaps; only the clip cares), when it lets go, how it turns: the deck's middle, then its ends.
CHUNK_PLACES = [(0.0, 0.0, 0.0), (-16.0, 9.0, 3.0), (17.0, -8.0, 2.0), (-14.0, -12.0, -2.0), (13.0, 12.0, 4.0), (1.0, -19.0, 1.0)]
CHUNK_DELAYS = [0.0, 0.12, 0.05, 0.22, 0.3, 0.16]


def collapse_chunks(name, budget):
    placed = []

    def build(lite):
        placed.clear()
        for i, make in enumerate(CHUNKS):
            k = K(900 + i, lite, lv=2)
            make(k)
            nm = f'collapse_chunk_{i + 1}'
            me, gain = k.mesh(nm)
            pts = [v.co for v in me.vertices]
            lo = Vector([min(p[j] for p in pts) for j in range(3)])
            hi = Vector([max(p[j] for p in pts) for j in range(3)])
            me.transform(Matrix.Translation(-(lo + hi) / 2))
            me.update()
            # Lit all round, since they turn over.
            paint(me, gain, inward=(0.7, 0.7, 0), floor=0.6, rays=6)
            o = A.obj(me, nm, loc=CHUNK_PLACES[i])
            o.rotation_mode = 'QUATERNION'
            placed.append(o)

    def keys():
        # One clip, named as the asset, a slot per node, as debris_set: they fall under the ride's gravity from where they stand. Take a node alone, or scrub the clip.
        for a in list(bpy.data.actions):
            bpy.data.actions.remove(a)
        rnd = random.Random(77)
        scene = bpy.context.scene
        scene.render.fps = CHUNK_FPS
        frames = round(CHUNK_DUR * CHUNK_FPS)
        scene.frame_start, scene.frame_end = 0, frames
        action = bpy.data.actions.new(name)
        for i, o in enumerate(placed):
            ad = o.animation_data_create()
            ad.action = action
            ad.action_slot = action.slots.new('OBJECT', o.name)
            axis = Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-0.4, 0.4))).normalized()
            spin = math.radians(rnd.uniform(70, 170))
            vx, vy = rnd.uniform(-2.2, 2.2), rnd.uniform(-2.2, 2.2)
            place = Vector(CHUNK_PLACES[i])
            prev = None
            for f in range(frames + 1):
                u = max(0.0, f / CHUNK_FPS - CHUNK_DELAYS[i])
                o.location = place + Vector((vx * u, vy * u, -0.5 * CHUNK_GRAVITY * u * u))
                q = Quaternion(axis, spin * u)
                if prev is not None and prev.dot(q) < 0:
                    q = -q
                prev = q.copy()
                o.rotation_quaternion = q
                o.keyframe_insert('location', frame=f)
                o.keyframe_insert('rotation_quaternion', frame=f)
        scene.frame_set(0)

    deliver(name, build, budget, [('', (-30.0, -34.0, 8.0), (0.0, -4.0, 1.0), 74.0, 'mist')], animations=True, after=keys)


# --- The platforms on the rider's right: what's left of L3 that the seat can see -----------------------------------------------------------------------------------
# concept-boss-spider's right side: long decks on a tree of struts, a rail along their tops, their spikes under them. L3's piers stay where they stood (rows at r 208 on 15k degrees, r 224 on 15k + 7.5),
# snapped at z 32, with a slab come down on them to about the rider's level: any higher and the seat only ever sees its underside, any lower and L2's barrier hides it.
# Clear of the spider: he plants at most at r 197.8 and at worst reaches 206.4 mid-stride; everything here's outside 206.5 (platform() raises if not).
# Not at the wreck (the ending looks past it, 92 degrees), not by the portal (the next rider's headlight, and L3's join, 235 to 275).
PLATFORMS = R.PLATFORMS
PLATFORM_PIERS = R.PLATFORM_PIERS
PIER_SNAP_Z = 32.0             # over L1's deck
PLATFORM_DROP = -20.0          # the slab's middle, under L3's deck top
CLEAR_R = 206.5


def platform_pier(name):
    """A kept L3 pier: the same plinth, shaft, colonnettes and bands as ring_pier_L3, in its stone, snapped at z 41. Base centre, +X outward."""
    H = PIER_SNAP_Z - R.FLOOR_Z
    h, c = 1.7, 0.42

    def build(lite):
        m = B.mats(kit)
        STONE, DARK = 0, 1
        M = RR.Mesher(kit, [m['gothic_stone']], kinds=[(0, None, (1, 1, 1)), (0, None, (0.4, 0.41, 0.46))])

        def oct_(s):
            a, b_ = h * s, (h - c) * s
            return [(a, -b_), (a, b_), (b_, a), (-b_, a), (-a, b_), (-a, -b_), (-b_, -a), (b_, -a)]

        def prism(z0, s0, z1, s1, jag=None):
            p0, p1 = oct_(s0), oct_(s1)
            for i in range(8):
                j = (i + 1) % 8
                nm = Vector((p0[j][1] - p0[i][1], p0[i][0] - p0[j][0], 0))
                M.face([(*p0[i], z0), (*p0[j], z0), (*p1[j], z1 + (jag[j] if jag else 0)), (*p1[i], z1 + (jag[i] if jag else 0))], STONE, n=nm)

        M.box((0, 0, 1.1), (5.6, 5.6, 2.2), DARK)
        prism(2.2, 1.45, 4.2, 1.0)
        top_z = H - 3.0
        prism(4.2, 1.0, top_z, 1.0)
        # The snap: the shaft's last 3 m, torn to a slant, its core showing.
        jag = [2.8, 3.6, 1.4, 0.2, -0.9, 0.3, 1.8, 0.7]
        prism(top_z, 1.0, top_z, 0.92, jag=[v + 3.0 - 3.0 for v in jag])
        pts = [(x, y, top_z + jag[i]) for i, (x, y) in enumerate(oct_(0.92))]
        hub = (0.5, 0.2, top_z + 0.2)
        for i in range(8):
            M.face([pts[i], pts[(i + 1) % 8], hub], DARK, n=(0, 0, 1))
        # Colonnettes, each stopping where it broke.
        for (x, y), lose in (((h, 0), 0.2), ((-h, 0), 5.5), ((0, h), 2.2), ((0, -h), 8.0)):
            z1 = top_z - lose
            M.box((x, y, (4.2 + z1) / 2), (0.5 if x else 0.9, 0.9 if x else 0.5, z1 - 4.2), STONE)
        n_band = max(1, int((H - 12) // 30))
        for k_ in range(n_band):
            M.box((0, 0, H - 9.5 - k_ * 30.0), (4.5, 4.5, 1.0), DARK)
        # The collar the slab's struts land on: what was its capital's plate, slid down.
        M.box((0, 0, H - 2.4), (5.4, 5.0, 1.1), DARK)
        # Its bars, bent out of the snap.
        for a, ln in ((0.5, 2.6), (2.2, 2.0), (4.0, 3.0)):
            ca, sa = math.cos(a), math.sin(a)
            M.beam((ca * 1.0, sa * 1.0, top_z + 0.6), (ca * 1.5, sa * 1.5, top_z + 3.0), 0.16, 0.16, DARK)
            M.beam((ca * 1.5, sa * 1.5, top_z + 3.0), (ca * (1.5 + ln * 0.8), sa * (1.5 + ln * 0.8), top_z + 3.0 + ln * 0.35), 0.16, 0.16, DARK)
        me = M.done(name)

        def light(co, no_):
            k = RR._sky(co, no_, inward=(1.0, 0.0), floor=0.4)
            fall = 0.55 + 0.45 * np.clip(co[:, 2] / (R.LEVELS[3]['z'] - R.FLOOR_Z - DECK_DEPTH), 0, 1) ** 0.7
            return k * fall[:, None]
        RR.paint(kit, me, light, M.tints)
        A.obj(me)

    # From L2's outer lane, its top against the wall.
    shots = [('', (-58.0, -40.0, R.LEVELS[2]['z'] + 1.45 - R.FLOOR_Z), (0.0, 0.0, H * 0.72), 70.0, 'wall'),
             ('-close', (-22.0, -15.0, H - 6.0), (0.0, 0.0, H - 2.0), 62.0, 'wall')]
    deliver(name, build, 300, shots)


def platform(name, seed, plan, tilt_radial, tilt_along, budget, lamps, rail, supports, span=7.5, n_shards=16, girders=()):
    """A slab of L3 come down on its kept piers, spanning 0 upward from +X, origin on the axis at L3's top like the rest. High on its wall side, so its top shows from the seat and its rail and lamp stand along its far edge.
    supports: (pier r, pier deg, ((r, deg) where each strut meets the slab))."""

    def build(lite):
        k = K(seed, lite, lv=3)
        rnd = k.rnd
        rs = [p[0] for p in plan]
        ds = [p[1] for p in plan]
        mid_r, mid_d = (min(rs) + max(rs)) / 2, (min(ds) + max(ds)) / 2
        pivot = pol(mid_r, mid_d, PLATFORM_DROP)
        radial = Vector((math.cos(math.radians(mid_d)), math.sin(math.radians(mid_d)), 0))
        along = Vector((-radial.y, radial.x, 0))
        M3 = Matrix.Rotation(tilt_radial, 3, along) @ Matrix.Rotation(tilt_along, 3, radial)
        drop = Vector((0, 0, PLATFORM_DROP))

        def T(p):
            q = Vector(p) + drop
            return pivot + M3 @ (q - pivot)
        top, bot, sides, uvs = [], [], [], []
        for r, d, torn in plan:
            top.append(T(pol(r, d, 0.0)))
            uu, vv = deck_uv(3, pol(r, d))
            uvs.append((uu, vv * SEG / span))
            pull = rnd.uniform(0.5, 1.8) if torn else 0.0
            rr = r + (mid_r - r) / max(abs(mid_r - r), 1e-3) * pull
            dd = d + (mid_d - d) / max(abs(mid_d - d), 1e-3) * (pull / r * 57.3)
            bot.append(T(pol(rr, dd, -DECK_DEPTH + (rnd.uniform(0.0, 0.9) if torn else 0.0))))
            sides.append('break' if torn else 'stone')
        k.prism(top, bot, top_mat='deck', bot_mat='stone', sides=sides, gain=1.0, top_uvs=uvs)
        # Its wall-side barrier and rail, tipped with it, torn at both ends: the line it's known by from the road.
        d0, d1 = rail
        rb = L3_R + HW + 0.3
        m0 = len(k.bm.verts)
        k.barrier(3, 'out', d0, d1, torn0=True, torn1=True)
        k.rail(3, 'out', d0, d1, post_every=7.5, tail1=[pol(rb - 0.4, d1 + 0.5, 1.7), pol(rb - 1.4, d1 + 1.0, 1.5)])
        k.bm.verts.ensure_lookup_table()
        M4 = Matrix.Translation(pivot) @ M3.to_4x4() @ Matrix.Translation(drop - pivot)
        bmesh.ops.transform(k.bm, matrix=M4, verts=k.bm.verts[m0:])
        for d in lamps:
            k.lamp(T(pol(rb, d, BLOCK_H - 0.02)), tilt=M3, deg=d)
        # The tree: from each kept pier's collar, struts fan up to the slab's underside. Both rows' tops, whichever way the slab's tipped.
        z_land = PIER_SNAP_Z - 2.4 - R.LEVELS[3]['z']
        for r_p, d_p, fans in supports:
            for i, (u_r, u_d) in enumerate(fans):
                if lite and i == 2:
                    continue
                u_r = min(max(u_r, min(rs) + 0.8), max(rs) - 0.8)
                u_d = min(max(u_d, min(ds) + 0.5), max(ds) - 0.5)
                k.beam(pol(r_p + (u_r - r_p) * 0.05, d_p + (u_d - d_p) * 0.05, z_land), T(pol(u_r, u_d, -DECK_DEPTH + 0.2)), 1.05, 1.05, 'iron', up=(1, 0, 0), gain=1.6)
        # A cross girder and braces under it, and the girders on past the tear.
        for d, r0, r1, dr0, dr1 in girders:
            k.beam(T(pol(r0, d, -DECK_DEPTH - 0.2 - dr0)), T(pol(r1, d + rnd.uniform(-0.6, 0.6), -DECK_DEPTH - 0.2 - dr1)), 0.95, 1.4, 'iron', taper=0.6, twist=rnd.uniform(-0.3, 0.3), gain=1.5)
        # Black spikes straight down: the concept's outline. Longest at the pit-side lip, where the seat sees them.
        d_lo, d_hi = min(ds), max(ds)
        r_lo, r_hi = min(rs), max(rs)
        for i in range(n_shards if not lite else int(n_shards * 0.6)):
            lip = i % 2 == 0
            r = r_lo + rnd.uniform(0.4, 3.0) if lip else rnd.uniform(r_lo + 2.0, r_hi - 1.0)
            d = rnd.uniform(d_lo + 0.3, d_hi - 0.3)
            ln = rnd.uniform(5.0, 11.0) if i % 3 == 0 else rnd.uniform(2.0, 4.5)
            k.shard(T(pol(r, d, -DECK_DEPTH + 0.15)), rnd.uniform(0.6, 1.2) * (1.15 if ln > 5 else 1.0), ln, lean=(rnd.uniform(0.0, 0.7), rnd.uniform(-0.7, 0.7)))
        for (r, d, torn) in plan[::2]:
            if torn and r > r_lo + 0.3:
                out = (Vector(pol(r, d)) - Vector(pol(mid_r, mid_d))).normalized()
                k.rebar(T(pol(r, d, -1.2)), (out.x, out.y, rnd.uniform(-0.6, 0.0)), rnd.uniform(1.4, 2.8))
        me, gain = k.mesh(name)
        paint(me, gain)
        vs = [v.co for v in me.vertices]
        rmin = min(math.hypot(v.x, v.y) for v in vs)
        print(f'CLEAR {name}: inner r {rmin:.2f}, lowest z over L1 {min(v.z for v in vs) + 60.0:.1f}, highest {max(v.z for v in vs) + 60.0:.1f}')
        if rmin < CLEAR_R:
            raise RuntimeError(f'{name}: inside the spider\'s clearance, r {rmin:.2f}')
        A.obj(me)

    r2 = R.lane_r(2, 'out')
    dz = R.LEVELS[2]['z'] - R.LEVELS[3]['z'] + 1.45
    mid = span / 2
    shots = [('', pol(r2, mid - 20.0, dz), pol(216.0, mid, PLATFORM_DROP + 1.0), 82.0, 'mist'),
             ('-close', pol(190.0, mid - 9.0, dz + 3.0), pol(216.0, mid, PLATFORM_DROP), 62.0, 'mist')]
    deliver(name, build, budget, shots)
