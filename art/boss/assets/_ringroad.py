"""The Ring road group's shared builder (art/boss/ASSETS.md): decks, barriers, piers, the outrigger, the pit's rim, the server walls and the ramps. Each asset's own script
is one line on this, so a seam can't drift between them. Sizes come from art/boss/road.py and nowhere else.

Polar throughout: a piece spans theta 0 upward from +X and its two end sections are the same (r, z) list, so a piece joins its neighbour exactly.
All light is painted (paint(), vertex colours) and is periodic in the piece's own span, so it doesn't step at a seam.
"""
import math
import os
import sys

import bmesh
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.abspath(os.path.join(HERE, '..')))
import _bossmats as B  # noqa: E402
import _common as A  # noqa: E402
import road as R  # noqa: E402

DEG = math.pi / 180
HW = R.ROAD_W                 # a deck's half width: 11.8
SEG = 7.5 * DEG               # a deck piece
BAR = 3.75 * DEG              # a barrier piece
DEPTH = 2.5                   # the deck's
BAR_TOP = 0.70                # the concrete's top; the rail's is 1.1
BEACON = (1.24, 1.72)         # the red lamp, over the rail
AMB = (0.075, 0.095, 0.14)    # the stills' ambient: the ring's cold dark


def _rot_z(th):
    return Matrix.Rotation(th, 3, 'Z')


def pol(r, th, z):
    return Vector((r * math.cos(th), r * math.sin(th), z))


class Mesher:
    """Quads with their own verts (flat faces, hard edges, as everything here's seen at 1/7), explicit UVs or metric box ones.

    `kinds`: one per mat index a face asks for, each (material slot, band, tint). So a piece can have many looks in as few materials as it can: a material is a draw call per
    instanced batch, and these are batched per sector. `band` (lo, hi): where in the atlas that kind's image is, along `axis` (0 u, 1 v); tiling runs along the other. `tint` multiplies its vertex paint."""

    def __init__(self, kit, mats, kinds=None, axis=1):
        self.kit, self.mats, self.axis = kit, mats, axis
        self.kinds = kinds or [(i, None, (1, 1, 1)) for i in range(len(mats))]
        self.bm = bmesh.new()
        self.uv = self.bm.loops.layers.uv.new('UVMap')
        self.auto = []
        self.metric = set()
        self.tints = None
        self.vfn = {}       # kind -> fn(co) -> the other UV axis, for a kind that runs a gradient by height

    def face(self, pts, mat, uvs=None, n=None, metric=False):
        pts = [Vector(p) for p in pts]
        if n is not None:
            nn = Vector((0, 0, 0))
            for a, b in zip(pts, pts[1:] + pts[:1]):
                nn += a.cross(b)
            if nn.dot(Vector(n)) < 0:
                pts = pts[::-1]
                uvs = uvs[::-1] if uvs else None
        f = self.bm.faces.new([self.bm.verts.new(p) for p in pts])
        f.material_index = mat
        if uvs:
            for lp, u in zip(f.loops, uvs):
                lp[self.uv].uv = u
            if metric:
                self.metric.add(f)
        else:
            self.auto.append(f)
        return f

    def box(self, c, size, mat, rot=None):
        self.auto += self.kit.add_box(self.bm, c, size, mat, rot)

    def beam(self, p0, p1, w, h, mat):
        a, b = Vector(p0), Vector(p1)
        d = b - a
        q = d.to_track_quat('X', 'Z')
        self.box((a + b) / 2, (d.length, w, h), mat, q.to_matrix())

    def lit(self, faces, nm):
        """Faces just made by box(): at a glow's cell, not the metric UVs."""
        for f in faces:
            self.auto.remove(f)
            for lp, u in zip(f.loops, cell(nm)):
                lp[self.uv].uv = u

    def strip(self, prof, th0, th1, n, mat, closed=False, per_m=0.25):
        """A (r, z) polyline swept along an arc, its faces outward if the polyline runs anticlockwise in (r, z)."""
        pairs = list(zip(prof, prof[1:] + (prof[:1] if closed else [])))
        for (r0, z0), (r1, z1) in pairs:
            dr, dz = r1 - r0, z1 - z0
            ln = math.hypot(dr, dz)
            arc = max(abs(r0), abs(r1)) * (th1 - th0)
            ku = max(1, round(arc * per_m)) / max(arc, 1e-6)   # a whole number of tiles a piece, so tiling sets meet at a seam
            for i in range(n):
                a, b = th0 + (th1 - th0) * i / n, th0 + (th1 - th0) * (i + 1) / n
                mid = (a + b) / 2
                nrm = Vector((dz * math.cos(mid), dz * math.sin(mid), -dr))
                ua, ub = arc * ku * i / n, arc * ku * (i + 1) / n
                self.face([pol(r0, a, z0), pol(r0, b, z0), pol(r1, b, z1), pol(r1, a, z1)], mat,
                          [(ua, 0), (ub, 0), (ub, ln * per_m), (ua, ln * per_m)], n=nrm, metric=True)

    def cap(self, prof, th, mat, sign):
        self.face([pol(r, th, z) for r, z in prof], mat, n=Vector((-math.sin(th), math.cos(th), 0)) * sign)

    def done(self, name):
        bm = self.bm
        bm.normal_update()
        for f in self.auto:
            nn = f.normal
            ax = max(range(3), key=lambda k: abs(nn[k]))
            for lp in f.loops:
                c = lp.vert.co
                lp[self.uv].uv = ((c.y, c.z) if ax == 0 else (c.x, c.z) if ax == 1 else (c.x, c.y))
                lp[self.uv].uv *= B.UV_PER_M
            self.metric.add(f)
        bm.verts.index_update()
        tints = np.ones((len(bm.verts), 3))
        ax = self.axis
        for f in bm.faces:
            if f.material_index in self.vfn:
                fn = self.vfn[f.material_index]
                for lp in f.loops:
                    lp[self.uv].uv[1 - ax] = fn(lp.vert.co)
                self.metric.add(f)
            slot, band, tint = self.kinds[f.material_index]
            f.material_index = slot
            for v in f.verts:
                tints[v.index] = tint
            if band:
                lo, hi = band
                if f in self.metric:
                    vals = [lp[self.uv].uv[ax] for lp in f.loops]
                    v0, v1 = min(vals), max(vals)
                    for lp in f.loops:
                        t = (lp[self.uv].uv[ax] - v0) / max(v1 - v0, 1e-6)
                        lp[self.uv].uv[ax] = lo + (hi - lo) * t
                else:
                    for lp in f.loops:
                        lp[self.uv].uv[ax] = lo + (hi - lo) * lp[self.uv].uv[ax]
        self.tints = tints
        return self.kit.mesh_from(name, bm, self.mats, smooth=False, recalc=False)


def paint(kit, me, fn, tints=None):
    n = len(me.vertices)
    co, no = np.zeros(n * 3), np.zeros(n * 3)
    me.vertices.foreach_get('co', co)
    me.vertex_normals.foreach_get('vector', no)
    c = fn(co.reshape(-1, 3), no.reshape(-1, 3))
    kit.set_vcol_rgb(me, c * tints if tints is not None else c)


# The lit things, one small image: a material for the lot, each face at its cell. Linear values over GLOW_S, as _bossmats' strengths.
GLOW_S = 5.0
_CELLS = {'red': (1.0, 0.03, 0.025), 'hot': (0.5, 0.07, 0.055), 'warm': (0.32, 0.17, 0.065), 'cold': (0.3, 0.36, 0.46), 'led': (0.28, 0.48, 0.7), 'arc': (0.06, 0.11, 0.24)}
_NAMES = list(_CELLS)


def tex_glow():
    def enc(c):
        c = np.asarray(c, float)
        return np.where(c <= 0.0031308, 12.92 * c, 1.055 * c ** (1 / 2.4) - 0.055)

    out = np.zeros((64, 64, 3))
    for i, nm in enumerate(_NAMES):
        r, c = divmod(i, 4)
        out[r * 16:(r + 1) * 16, c * 16:(c + 1) * 16] = enc(_CELLS[nm])
    return out


def glow_material(kit):
    kit.register_texture('ring_glow', tex_glow, jpeg=False)
    return B.material('City5BossRingGlowRed', base='ring_glow', orm=(1.0, 0.4, 0.0), emission='ring_glow', strength=GLOW_S, vcol=False)


def cell(nm):
    """The UVs of a glow's cell: a kind's explicit square, mid-cell, so mips don't bleed."""
    r, c = divmod(_NAMES.index(nm), 4)
    u, v = (c + 0.5) / 4, 1 - (r + 0.5) / 4
    return [(u, v)] * 4


def _polar(co, span):
    r = np.hypot(co[:, 0], co[:, 1])
    th = np.arctan2(co[:, 1], co[:, 0])
    return r, th, np.minimum(np.abs(th), np.abs(span - th))


def _sky(co, no, inward=None, floor=0.5):
    """What falls on everything: the oculus's cold light from above, and the altar's on what faces the pit."""
    up = np.clip(no[:, 2], -1, 1)
    r = np.maximum(np.hypot(co[:, 0], co[:, 1]), 1e-3) if inward is None else None
    rad = (co[:, :2] / r[:, None]) if inward is None else np.tile(np.asarray(inward[:2], float), (len(co), 1))
    facing = np.clip(-(no[:, :2] * rad).sum(1), 0, 1)
    k = floor + (1 - floor) * (0.5 + 0.5 * up)
    return k[:, None] * np.array([0.72, 0.78, 0.92]) + facing[:, None] * np.array([0.1, 0.17, 0.32])


# --- Textures (at most 512, tiling along the road, generated at build so each piece's marks fit its own true length) ----------------------------------------
def _grain(h, w, seed, cells=6, oct_=4):
    """Tileable noise of any aspect, by resampling the kit's square tile."""
    kit = A._kit
    n = kit.vnoise(512, cells, seed, oct_)
    return n[np.ix_((np.arange(h) * 512 // h), (np.arange(w) * 512 // w))]


def _gauss_wrap(x, c, s):
    d = np.abs(x - c)
    d = np.minimum(d, 1 - d)
    return np.exp(-0.5 * (d / s) ** 2)


def tex_deck(lv):
    """u across, inner edge to outer; v along. 23.6 m by this level's segment length."""
    Rr = R.LEVELS[lv]['R']
    L = Rr * SEG
    dashes = {1: 2, 2: 3, 3: 3}[lv]

    def layers(n):
        rng = np.random.default_rng(100 + lv)
        u = (np.arange(n) + 0.5) / n
        v = 1 - (np.arange(n) + 0.5) / n
        uu, vv = np.meshgrid(u, v)
        xm = (uu - 0.5) * 2 * HW   # metres off the centreline
        lam = np.zeros((n, n))     # worn tyre lines
        # (Each lane: a bright polished centre where everything rides, dark rubber either side, and thin grooves on both, as -ride's.)
        cols = np.zeros(n)
        for c in (-5.9, 5.9):
            for off, wd, amp in ((0.0, 0.34, 1.0), (-1.05, 0.3, 0.8), (1.05, 0.3, 0.8), (-2.5, 0.22, 0.45), (2.5, 0.22, 0.45)):
                cols += amp * np.exp(-0.5 * (((u - 0.5) * 2 * HW - c - off) / wd) ** 2)
        fine = rng.random(n)
        fine = np.convolve(np.tile(fine, 3), np.ones(3) / 3, mode='same')[n:2 * n]
        lam = np.tile(cols[None, :], (n, 1)) * (0.65 + 0.7 * _grain(n, n, 11, 3, 2))
        streak = np.tile(fine[None, :], (n, 1)) * (0.5 + 0.8 * _grain(n, n, 13, 2, 2))
        # (Puddles run along the road, not across it: the noise averaged along v, wrapping, so it still tiles.)
        pg = _grain(n, n, 20 + lv, 7, 3)
        pg = np.mean([np.roll(pg, k, axis=0) for k in range(0, n // 3, max(1, n // 48))], axis=0)
        pg = (pg - pg.mean()) / max(pg.std(), 1e-6)
        puddle = A._kit.smoothstep(0.55, 1.5, pg)
        return uu, vv, xm, lam, streak, puddle

    def paintmask(n):
        uu, vv, xm, *_ = layers(n)
        wear = A._kit.smoothstep(0.26, 0.5, _grain(n, n, 31, 18, 3))
        # The lane line: 3 on, the rest off, a whole number of them in a piece.
        lane = (np.abs(xm) < 0.2) & (((vv * dashes) % 1.0) < 3.2 / (L / dashes))
        edge = (np.abs(np.abs(xm) - (HW - 0.75)) < 0.09)
        return lane, edge, wear

    def base():
        n = 512
        uu, vv, xm, lam, streak, puddle = layers(n)
        rng = np.random.default_rng(7 + lv)
        g = 0.72 + 0.5 * _grain(n, n, 40, 8, 4)
        spk = rng.random((n, n)) * 0.16 + 0.92
        c = (g * spk)[..., None] * np.array([0.125, 0.128, 0.135])
        c *= (1 - 0.34 * np.clip(lam, 0, 1) - 0.24 * A._kit.smoothstep(0.55, 0.85, streak))[..., None]   # rubber
        c *= (1 - 0.3 * puddle)[..., None]                                                              # darker under water
        lane, edge, wear = paintmask(n)
        yel = np.array([0.72, 0.53, 0.13]) * spk[..., None]
        a = (lane * (0.35 + 0.65 * wear))[..., None]
        c = c * (1 - a) + yel * a
        a = (edge * (0.25 + 0.55 * wear))[..., None]
        c = c * (1 - a) + yel * 0.85 * a
        # The gutter along each edge, its drains.
        gut = np.abs(xm) > HW - 0.42
        c[gut] *= 0.42
        for vc in (0.22, 0.72):
            on = (np.abs(((vv - vc + 0.5) % 1.0) - 0.5) * L < 0.75) & gut
            bars = ((vv * L * 3.2) % 1.0) < 0.45
            c[on & bars] = np.array([0.012, 0.012, 0.014])
            c[on & ~bars] = np.array([0.2, 0.2, 0.2])
        return np.clip(c, 0, 1)

    def orm():
        n = 256
        uu, vv, xm, lam, streak, puddle = layers(n)
        rough = 0.46 + 0.14 * _grain(n, n, 50, 12, 3)
        rough = rough - 0.2 * np.clip(lam, 0, 1) - 0.1 * A._kit.smoothstep(0.5, 0.8, streak)
        rough = rough * (1 - puddle) + (0.08 + 0.05 * _grain(n, n, 51, 16, 2)) * puddle
        lane, edge, wear = paintmask(n)
        rough[lane | edge] = np.maximum(rough[lane | edge], 0.42)
        gut = np.abs(xm) > HW - 0.42
        rough[gut] = 0.7
        out = np.ones((n, n, 3))
        out[..., 1] = np.clip(rough, 0.05, 1)
        out[..., 2] = 0.0
        return out

    def emit():
        """Painted light, what the wet surface holds, so it reads under any environment and where there's no road mirror (phones): the oculus's cold sheen long down the lanes and puddles,
        a narrow red beside each post, amber under each slit. Values are the image's own (sRGB)."""
        n = 256
        uu, vv, xm, lam, streak, puddle = layers(n)
        kit = A._kit
        c = np.zeros((n, n, 3))
        cold = np.array([0.55, 0.72, 1.0])
        sheen = 0.045 + 0.15 * np.clip(lam, 0, 1) * (0.4 + 1.0 * _grain(n, n, 60, 4, 3)) + 0.1 * puddle * (0.5 + 0.8 * _grain(n, n, 61, 5, 2)) + 0.07 * kit.smoothstep(0.5, 0.8, streak)
        c += sheen[..., None] * cold
        lane, edge, wear = paintmask(n)
        c += (lane * (0.35 + 0.65 * wear))[..., None] * np.array([0.34, 0.24, 0.05]) + (edge * (0.25 + 0.55 * wear))[..., None] * np.array([0.2, 0.14, 0.03])
        wet = 0.4 + 0.6 * puddle + 0.4 * np.clip(lam, 0, 1)
        for side in (-1, 1):
            band = np.exp(-0.5 * ((xm - side * (HW - 1.1)) / 0.8) ** 2)
            for lamp in (0.012, 0.512):
                c += (band * _gauss_wrap(vv, lamp, 2.4 / L) * wet)[..., None] * np.array([0.42, 0.02, 0.015])
            for slit in (0.19, 0.69):
                c += (band * _gauss_wrap(vv, slit, 1.5 / L) * wet)[..., None] * np.array([0.24, 0.13, 0.05])
        c[:, :4] = 0.0   # (The deck's sides and underside are mapped here: they hold no light.)
        return np.clip(c, 0, 1)

    return base, orm, emit


def tex_barrier(L):
    """512 x 256, and its light. Upper half (v 0.5 to 1): the road face of one piece, u along it, L m; 0.62 m tall. Weathered concrete, then the hazard paint a stretch after its lamp post, worn through.
    Lower half: bands for the rest of it. One material."""
    def base():
        h, w = 128, 512
        um = (np.arange(w) + 0.5) / w * L
        zm = (1 - (np.arange(h) + 0.5) / h) * 0.62
        uu, zz = np.meshgrid(um, zm)
        g = 0.74 + 0.5 * _grain(h, w, 70, 6, 4)
        runs = _grain(h, w, 71, 30, 2)[:1].repeat(h, axis=0)
        c = g[..., None] * np.array([0.3, 0.3, 0.3])
        c *= (1 - 0.45 * A._kit.smoothstep(0.5, 0.75, runs) * (0.4 + 0.6 * (1 - zz / 0.62)))[..., None]
        # The paint: slanted bands, a whole number of them over 40% of the piece.
        pitch = max(0.9, L * 0.42 / max(3, round(L * 0.42 / 1.45)))
        start, stop = 0.75, 0.75 + L * 0.42
        band = (((uu + zz * 1.2) / pitch) % 1.0) < 0.52
        area = (uu > start) & (uu < stop)
        wear = A._kit.smoothstep(0.3, 0.52, _grain(h, w, 72, 14, 3))
        yel = np.array([0.8, 0.58, 0.07])[None, None, :] * g[..., None]
        blk = np.array([0.035, 0.035, 0.035])[None, None, :] * g[..., None]
        paint_ = np.where(band[..., None], yel, blk)
        a = (area * (0.45 + 0.55 * wear))[..., None]
        c = c * (1 - a) + paint_ * a
        # Grime at the foot.
        c *= (0.55 + 0.45 * A._kit.smoothstep(0.0, 0.22, zz))[..., None]
        # Below it: plain concrete with wet runs (v 0.25 to 0.5), pale iron for the rails (0.125 to 0.25), near black for the post (under).
        g2 = 0.74 + 0.5 * _grain(h // 2, w, 73, 7, 4)
        p2 = g2[..., None] * np.array([0.34, 0.34, 0.345])
        p2 *= (1 - 0.4 * A._kit.smoothstep(0.5, 0.78, _grain(h // 2, w, 74, 30, 2)[:1].repeat(h // 2, axis=0)))[..., None]
        p3 = (0.8 + 0.4 * _grain(h // 4, w, 75, 12, 2))[..., None] * np.array([0.36, 0.38, 0.42])
        p4 = (0.8 + 0.4 * _grain(h // 4, w, 76, 12, 2))[..., None] * np.array([0.05, 0.05, 0.055])
        return np.clip(np.concatenate([c, p2, p3, p4], axis=0), 0, 1)

    def emit():
        """The same picture's light, painted (sRGB): cold over everything, the red post's wash at both ends so it carries across a seam, the slit's amber."""
        b = base()
        h, w = b.shape[:2]
        u = (np.arange(w) + 0.5) / w
        out = b * np.array([0.3, 0.33, 0.4])
        out[h // 2:] *= 0.62
        d_lamp = np.minimum(u, 1 - u) * L
        d_slit = np.abs(u - 0.76) * L
        face = np.zeros((h, 1, 1))
        face[:h // 2] = 1.0
        out = out + face * np.exp(-0.5 * (d_lamp / 1.2) ** 2)[None, :, None] * np.array([0.14, 0.008, 0.006])
        out = out + face * np.exp(-0.5 * (d_slit / 1.5) ** 2)[None, :, None] * np.array([0.17, 0.09, 0.035])
        return np.clip(out, 0, 1)
    return base, emit


RACK_U, STONE_U = 0.76, 0.88    # the server wall's one atlas, by column: racks, lit stone, dark stone


def tex_rack():
    """The server wall's atlas, 512, emission and base. A rack stack's face, one image a stack, 20 m tall: runs of cold LED blocks big enough to last at 1/7, a white unit now and then,
    a bright bar every so often, on a low cold glow. Then its stone, lit from the racks: brightest low down, then the same darker."""
    def base():
        n = 512
        rng = np.random.default_rng(90)
        wr = int(n * RACK_U)
        out = np.ones((n, wr, 3)) * np.array([0.012, 0.024, 0.055])
        # As -arena's: tall thin columns of small dashes, mostly dim, in a dark frame, so from far a stack is a soft cold column with a few sharp points in it, not a screen.
        cols, rows = 6, 34
        cw, rh = wr // cols, n // rows
        blue, white = np.array([0.34, 0.6, 1.0]), np.array([0.82, 0.92, 1.0])
        lit = [c for c in range(cols) if c not in (0, 3)]   # (Two dark columns: the rack's own uprights.)
        for c in lit:
            x0, x1 = c * cw + cw // 6, (c + 1) * cw - cw // 6
            # The column's own soft glow, low and stronger toward its foot: what's left of it at the scene's pixel.
            out[:, x0:x1] += np.linspace(0.03, 0.09, n)[:, None, None] * blue
            on = rng.random() < 0.6
            for r in range(rows):
                if rng.random() < 0.3:
                    on = not on
                if not on:
                    continue
                y0, y1 = r * rh + rh // 4, (r + 1) * rh - rh // 4
                roll = rng.random()
                b, col = (0.85, white) if roll < 0.05 else (rng.uniform(0.3, 0.6), blue)
                out[y0:y1, x0:x1] = col * b
                out[y0:y1, x0:x1][:, ::8] *= 0.4
        fall = np.linspace(0.42, 0.9, n)[:, None, None]        # (rows run top down: lit from low)
        ws = int(n * STONE_U) - wr
        g = (0.75 + 0.5 * _grain(n, ws, 91, 8, 3))[..., None]
        st = g * fall * np.array([0.15, 0.19, 0.27])
        wd = n - int(n * STONE_U)
        gd = (0.75 + 0.5 * _grain(n, wd, 92, 8, 3))[..., None]
        dk = gd * fall * np.array([0.06, 0.08, 0.13])
        dk[:, -5:] = blue * 0.9                                 # (The last few columns, past the dark band's end: the sill's strip reads this.)
        return np.clip(np.concatenate([out, st, dk], axis=1), 0, 1)
    return base


PLATE_U, KERB_U = 0.72, 0.86   # the ramp's atlas, by column: plate to here, its kerb's hazard to the next, then plain iron, which the truss and rails tint


def tex_plate():
    """The ramp's one atlas, 12 m along a tile, v along. Plate, 11.8 across: wet ribbed plate, the plan's hazard edges and white chevrons pointing the way. Then the kerbs' slanted hazard. Then iron."""
    def layers(n):
        v = 1 - (np.arange(n) + 0.5) / n
        cp = int(n * PLATE_U)
        ck = int(n * KERB_U)
        return v, cp, ck

    def base():
        n = 512
        v, cp, ck = layers(n)
        vv, uu = np.meshgrid(v, (np.arange(cp) + 0.5) / cp, indexing='ij')
        xm, ym = (uu - 0.5) * 11.8, vv * 12.0
        g = 0.7 + 0.55 * _grain(n, cp, 80, 7, 4)
        c = g[..., None] * np.array([0.16, 0.165, 0.175])
        ribs = ((ym / 0.6) % 1.0) < 0.3
        c[ribs] *= 0.45
        # Chevrons, two to a tile, down the middle.
        wear = 0.45 + 0.55 * A._kit.smoothstep(0.28, 0.5, _grain(n, cp, 81, 14, 3))
        for yc in (2.0, 8.0):
            d = ym - yc + np.abs(xm) * 0.7
            on = (d > 0) & (d < 0.6) & (np.abs(xm) < 1.5)
            a = (on * wear)[..., None]
            c = c * (1 - a) + a * np.array([0.72, 0.74, 0.72])
        # The edges: a metre of slanted hazard each side.
        edge = np.abs(xm) > 5.0
        band = (((ym + np.abs(xm)) / 3.0) % 1.0) < 0.5
        paint_ = np.where(band[..., None], np.array([0.85, 0.62, 0.07]), np.array([0.03, 0.03, 0.03])) * g[..., None]
        c = np.where(edge[..., None], paint_, c)
        # The kerb's: bold enough for 1/7, five to a tile.
        wk = ck - cp
        vk, uk = np.meshgrid(v, (np.arange(wk) + 0.5) / wk, indexing='ij')
        gk = 0.72 + 0.5 * _grain(n, wk, 85, 8, 3)
        bk = ((vk * 5 + uk * 0.2) % 1.0) < 0.62
        kc = np.where(bk[..., None], np.array([0.86, 0.63, 0.07]), np.array([0.035, 0.035, 0.035])) * gk[..., None]
        kc *= (0.55 + 0.45 * A._kit.smoothstep(0.3, 0.5, _grain(n, wk, 86, 16, 3)))[..., None]
        # Iron.
        wi = n - ck
        ic = (0.7 + 0.6 * _grain(n, wi, 87, 8, 3))[..., None] * np.array([0.42, 0.43, 0.46])
        return np.clip(np.concatenate([c, kc, ic], axis=1), 0, 1)

    def orm():
        n = 256
        v, cp, ck = layers(n)
        rough = 0.3 + 0.2 * _grain(n, cp, 82, 10, 3)
        puddle = A._kit.smoothstep(0.52, 0.66, _grain(n, cp, 83, 4, 3))
        rough = rough * (1 - puddle) + 0.1 * puddle
        rough[((v * 12 / 0.6) % 1.0) < 0.3, :] = 0.62
        out = np.ones((n, n, 3))
        out[:, :cp, 1] = np.clip(rough, 0.05, 1)
        out[:, :cp, 2] = 0.55
        out[:, cp:ck, 1] = 0.55
        out[:, cp:ck, 2] = 0.1
        out[:, ck:, 1] = 0.48
        out[:, ck:, 2] = 0.8
        return out
    def emit():
        return np.clip(base()[::2, ::2] * np.array([0.3, 0.33, 0.4]), 0, 1)
    return base, orm, emit


def _orm_data(kit, *names):
    for nm in names:
        if nm in kit._tex:
            kit._tex[nm].colorspace_settings.name = 'Non-Color'


# --- Deck -----------------------------------------------------------------------------------------------------------------------------------------------------
def ring_deck(kit, lv):
    m = B.mats(kit)
    b, o, e = tex_deck(lv)
    nb, no, ne = f'ring_deck_L{lv}', f'ring_deck_L{lv}_orm', f'ring_deck_L{lv}_e'
    kit.register_texture(nb, b)
    kit.register_texture(no, o)
    kit.register_texture(ne, e)
    deck = B.material(f'City5BossDeckL{lv}WetAsphalt', base=nb, orm=no, emission=ne, strength=1.0)
    _orm_data(kit, no)
    # (One material: the sides and underside sit in the gutter's dark band of the same image.)
    M = Mesher(kit, [deck], kinds=[(0, None, (1, 1, 1)), (0, None, (0.55, 0.55, 0.6))])
    Rr = R.LEVELS[lv]['R']
    cols = [Rr - HW, Rr - HW / 2, Rr, Rr + HW / 2, Rr + HW]
    n = 4   # 1.9 degrees a chord: the barrier's every other vertex lies on these
    for c0, c1 in zip(cols, cols[1:]):
        for j in range(n):
            a, b_ = SEG * j / n, SEG * (j + 1) / n
            u0, u1 = (c0 - cols[0]) / (2 * HW), (c1 - cols[0]) / (2 * HW)
            M.face([pol(c0, a, 0), pol(c1, a, 0), pol(c1, b_, 0), pol(c0, b_, 0)], 0, [(u0, j / n), (u1, j / n), (u1, (j + 1) / n), (u0, (j + 1) / n)], n=(0, 0, 1))
    # Its two sides and its underside, in the shared stone.
    M.strip([(Rr + HW, -DEPTH), (Rr + HW, 0.0)], 0, SEG, n, 1)
    M.strip([(Rr - HW, 0.0), (Rr - HW, -DEPTH)], 0, SEG, n, 1)
    M.strip([(Rr - HW, -DEPTH), (Rr + HW, -DEPTH)], 0, SEG, n, 1)
    for f in M.bm.faces:
        if f.material_index == 1:
            for lp in f.loops:
                lp[M.uv].uv = (0.004, 0.42)
    me = M.done(f'ring_deck_L{lv}')

    def light(co, no_):
        r, _th, _d = _polar(co, SEG)
        k = _sky(co, no_, floor=0.42)
        # Under the barriers' lee, a touch darker at each edge.
        k *= (0.72 + 0.28 * np.clip((HW - np.abs(r - Rr)) / 3.0, 0, 1))[:, None]
        return k
    paint(kit, me, light, M.tints)
    A.obj(me)
    return dict(budget=400, eye=pol(Rr + 2.0, -5.0 / Rr, 1.45), look_at=pol(Rr + 2.0, SEG * 0.8, 0.0), fov=70.0)


# --- Barrier ---------------------------------------------------------------------------------------------------------------------------------------------------
def ring_barrier(kit, lv, side):
    m = B.mats(kit)
    Rr = R.LEVELS[lv]['R']
    sg = 1 if side == 'out' else -1
    edge = Rr + sg * HW
    L = (edge + sg * 0.3) * BAR
    nb = f'ring_barrier_L{lv}_{side}'
    bb, be = tex_barrier(L)
    kit.register_texture(nb, bb)
    kit.register_texture(nb + '_e', be)
    face = B.material(f'City5BossBarrierL{lv}{side.capitalize()}Face', base=nb, orm=(1.0, 0.62, 0.0), emission=nb + '_e', strength=1.0)
    FACE, CONC, IRON, LAMP, HOT, SLIT, DARK = range(7)
    W = (1, 1, 1)
    M = Mesher(kit, [face, glow_material(kit)], kinds=[(0, (0.5, 1.0), W), (0, (0.26, 0.49), W), (0, (0.135, 0.24), W), (1, None, W), (1, None, W), (1, None, W), (0, (0.01, 0.115), W)])

    def rr(o):
        return edge + sg * o

    # (Written so the strip's normals come out away from the concrete: an outer barrier's offsets run +r, an inner's -r.)
    def sweep(prof, mat, n=2, closed=False):
        p = [(rr(o), z) for o, z in prof]
        if sg < 0:
            p = p[::-1]
        M.strip(p, 0, BAR, n, mat, closed=closed)

    # The road face, its own picture. Four chords, for the lamp's and slit's light to show on.
    n = 4
    for i in range(n):
        a, b_ = BAR * i / n, BAR * (i + 1) / n
        M.face([pol(rr(0), a, 0), pol(rr(0), b_, 0), pol(rr(0), b_, 0.62), pol(rr(0), a, 0.62)], FACE, [(i / n, 0), ((i + 1) / n, 0), ((i + 1) / n, 1), (i / n, 1)], n=pol(-sg, (a + b_) / 2, 0))
    # A low skirt on the road, the shoulder, the top and the back, down the deck's side.
    prof = [(0.6, -DEPTH), (0.6, 0.62), (0.52, BAR_TOP), (0.08, BAR_TOP), (0.0, 0.62)]
    sweep(prof, CONC)
    sweep([(0.0, 0.17), (-0.16, 0.17), (-0.16, 0.0)], CONC)
    # Caps for where a run ends at a ramp's or gantry's mouth.
    cap = [(rr(o), z) for o, z in [(0.6, -DEPTH), (0.6, 0.62), (0.52, BAR_TOP), (0.08, BAR_TOP), (0.0, 0.62), (0.0, -DEPTH)]]
    M.cap(cap if sg > 0 else cap[::-1], 0.0, CONC, -1)
    M.cap(cap if sg > 0 else cap[::-1], BAR, CONC, 1)
    # Two rails, thick enough for the scene's pixel.
    rail_o = 0.3

    def rail(zc, s):
        sq = [(rail_o - s, zc - s), (rail_o + s, zc - s), (rail_o + s, zc + s), (rail_o - s, zc + s)]
        sweep(sq, IRON, n=2, closed=True)
    rail(1.1 - 0.075, 0.075)
    rail(0.86, 0.055)
    # Posts, the rest of the way along.
    ri = rr(rail_o)
    for fr in (0.34, 0.62, 0.88):
        th = BAR * fr
        M.box(pol(ri, th, (BAR_TOP + 1.03) / 2), (0.15, 0.15, 1.03 - BAR_TOP), IRON, _rot_z(th))
    # The lamp's post, a rib down the road face, and the lamp: at this piece's start, wholly inside it.
    th = 0.42 / edge
    M.box(pol(ri, th, (BAR_TOP + BEACON[0]) / 2), (0.34, 0.34, BEACON[0] - BAR_TOP), DARK, _rot_z(th))
    M.box(pol(rr(0.02), th, 0.33), (0.2, 0.5, 0.66), IRON, _rot_z(th))
    z0, z1 = BEACON
    n0 = len(M.auto)
    M.box(pol(ri, th, (z0 + z1) / 2), (0.44, 0.44, z1 - z0), LAMP, _rot_z(th))
    M.lit(M.auto[n0:], 'red')
    n0 = len(M.auto)
    M.box(pol(ri, th, (z0 + z1) / 2 + 0.02), (0.46, 0.46, 0.15), HOT, _rot_z(th))
    M.lit(M.auto[n0:], 'hot')
    M.box(pol(ri, th, z1 + 0.03), (0.5, 0.5, 0.06), DARK, _rot_z(th))
    # The slit: road face and, wider, the back, which is what shows across the slot: -arena's dotted rings.
    tc = BAR * 0.76
    dt = 0.95 / edge
    q = [pol(rr(-0.012), tc - dt, 0.24), pol(rr(-0.012), tc + dt, 0.24), pol(rr(-0.012), tc + dt, 0.46), pol(rr(-0.012), tc - dt, 0.46)]
    M.face(q, SLIT, cell('warm'), n=pol(-sg, tc, 0))
    dt = 1.25 / edge
    q = [pol(rr(0.612), tc - dt, 0.12), pol(rr(0.612), tc + dt, 0.12), pol(rr(0.612), tc + dt, 0.46), pol(rr(0.612), tc - dt, 0.46)]
    M.face(q, SLIT, cell('warm'), n=pol(sg, tc, 0))
    me = M.done(nb)

    def light(co, no_):
        r, thv, _d = _polar(co, BAR)
        k = _sky(co, no_, floor=0.55)
        # The red lamp on the concrete and rail near it; the slit on what's round it. Both by arc distance, so across the seam from the piece before it too.
        d_lamp = np.minimum(np.abs(thv - th), np.abs(thv - th - BAR)) * edge
        d_lamp = np.minimum(d_lamp, np.abs(thv - th + BAR) * edge)
        k = k + np.exp(-0.5 * (d_lamp / 2.0) ** 2)[:, None] * np.array([0.75, 0.05, 0.04])
        d_slit = np.abs(thv - tc) * edge
        k = k + (np.exp(-0.5 * (d_slit / 1.6) ** 2) * (co[:, 2] < 0.9))[:, None] * np.array([0.45, 0.27, 0.12])
        return k
    paint(kit, me, light, M.tints)
    A.obj(me)
    # From the rider's seat in the lane beside it, a little up the road.
    lane = Rr + sg * 5.9
    return dict(budget=240, eye=pol(lane, -3.5 / lane, 1.45), look_at=pol(edge, BAR * 0.62, 0.6), fov=62.0)


# --- Pier ------------------------------------------------------------------------------------------------------------------------------------------------------
def ring_pier(kit, lv):
    m = B.mats(kit)
    STONE, DARK = 0, 1
    M = Mesher(kit, [m['gothic_stone']], kinds=[(0, None, (1, 1, 1)), (0, None, (0.4, 0.41, 0.46))])
    H = R.LEVELS[lv]['z'] - DEPTH - R.FLOOR_Z
    h, c = 1.7, 0.42

    def oct_(s, sx=1.0):
        a, b_ = h * s, (h - c) * s
        return [(a * sx, -b_), (a * sx, b_), (b_ * sx, a), (-b_ * sx, a), (-a * sx, b_), (-a * sx, -b_), (-b_ * sx, -a), (b_ * sx, -a)]

    def prism(z0, s0, z1, s1, mat=STONE, sx0=1.0, sx1=1.0):
        p0, p1 = oct_(s0, sx0), oct_(s1, sx1)
        for i in range(8):
            j = (i + 1) % 8
            nm = Vector((p0[j][1] - p0[i][1], p0[i][0] - p0[j][0], 0))
            M.face([(*p0[i], z0), (*p0[j], z0), (*p1[j], z1), (*p1[i], z1)], mat, n=nm)

    # The plinth: two steps and a batter, as a gothic base.
    M.box((0, 0, 1.1), (5.6, 5.6, 2.2), DARK)
    prism(2.2, 1.45, 4.2, 1.0)
    # The shaft, to the capital's foot: chamfered, 3.4 across.
    cap_h = 6.5
    prism(4.2, 1.0, H - cap_h, 1.0)
    # Four engaged colonnettes up its faces: what gives it vertical lines at the scene's pixel.
    for x, y in ((h, 0), (-h, 0), (0, h), (0, -h)):
        zc = (4.2 + H - cap_h) / 2
        M.box((x, y, zc), (0.5 if x else 0.9, 0.9 if x else 0.5, H - cap_h - 4.2), STONE)
    # Tie bands, one every 30 m of height: -reliquary-ride's banded columns.
    n_band = max(1, int((H - 12) // 30))
    for k in range(n_band):
        z = H - cap_h - 3.0 - k * 30.0
        M.box((0, 0, z), (4.5, 4.5, 1.0), DARK)
    # The capital: it flares along the radius, and arms rake out to the deck's underside.
    prism(H - cap_h, 1.0, H - 1.0, 1.25, sx0=1.0, sx1=1.5)
    M.box((0, 0, H - 0.5), (6.6, 4.8, 1.0), DARK)
    for s in (-1, 1):
        # (Rows stand 8 off the level's centre, so 3.5 m is all there is before the deck's edge: past it they'd be in the ramps' slot.)
        M.beam((s * 1.1, 0, H - cap_h - 4.0), (s * 3.5, 0, H - 0.3), 1.0, 1.2, DARK)
    me = M.done(f'ring_pier_L{lv}')

    def light(co, no_):
        k = _sky(co, no_, inward=(1.0, 0.0), floor=0.4)   # (Turned into place with +X outward: its -X faces the pit.)
        fall = 0.55 + 0.45 * np.clip(co[:, 2] / max(H, 1.0), 0, 1) ** 0.7
        return k * fall[:, None]
    paint(kit, me, light, M.tints)
    A.obj(me)
    return dict(budget=300, eye=(-46.0 - H * 0.25, -22.0 - H * 0.2, H * 0.34), look_at=(0, 0, H * 0.52), fov=70.0)


# --- Outrigger -------------------------------------------------------------------------------------------------------------------------------------------------
def ring_outrigger(kit):
    m = B.mats(kit)
    IRON, DARK = 0, 1
    M = Mesher(kit, [m['cast_iron']], kinds=[(0, None, (1, 1, 1)), (0, None, (0.6, 0.6, 0.65))])
    Rr = R.LEVELS[R.SURVIVOR]['R']
    ri, ro = Rr - HW - R.OUTRIGGER, Rr + HW + R.OUTRIGGER
    # A girder whose top is 8 under the deck, what the legs' tips stand on; deepest under the deck, thinning to a plate at each end.
    top = -R.OUTRIGGER
    w = 1.3
    pts = [(ri, top), (ro, top), (ro, top - 0.7), (Rr + HW - 2.0, top - 2.3), (Rr - HW + 2.0, top - 2.3), (ri, top - 0.7)]
    for sy in (-1, 1):
        M.face([(r, sy * w, z) for r, z in pts], IRON, n=(0, sy, 0))
    for (r0, z0), (r1, z1) in zip(pts, pts[1:] + pts[:1]):
        M.face([(r0, -w, z0), (r1, -w, z1), (r1, w, z1), (r0, w, z0)], IRON, n=(z1 - z0, 0, r0 - r1))
    # End plates: broader, so a planted foot has somewhere to be.
    for r in (ri + 1.2, ro - 1.2):
        M.box((r, 0, top - 0.12), (2.4, 3.4, 0.24), DARK)
    # The stays: from the deck's edges out to the beam's ends, and in to its deep middle.
    for sg in (-1, 1):
        edge = Rr + sg * (HW - 0.7)
        M.beam((edge, 0, -DEPTH - 0.1), (Rr + sg * (HW + R.OUTRIGGER - 1.0), 0, top + 0.3), 0.9, 0.9, DARK)
        M.beam((edge, 0, -DEPTH - 0.1), (Rr + sg * (HW - 6.5), 0, top + 0.3), 0.9, 0.9, DARK)
    me = M.done('ring_outrigger_L2')
    paint(kit, me, lambda co, no_: _sky(co, no_, floor=0.45) * 0.9, M.tints)
    A.obj(me)
    return dict(budget=200, eye=(Rr - 34.0, -30.0, -2.0), look_at=(Rr, 0, -8.0), fov=60.0)


# --- Pit's rim -------------------------------------------------------------------------------------------------------------------------------------------------
def pit_rim(kit):
    m = B.mats(kit)
    STONE, DARK, STRIP, ARC = 0, 1, 2, 3
    M = Mesher(kit, [m['gothic_stone'], glow_material(kit)], kinds=[(0, None, (1, 1, 1)), (0, None, (0.32, 0.33, 0.38)), (1, None, (1, 1, 1)), (1, None, (1, 1, 1))])
    r0, r1 = R.PIT_R, R.LEVELS[1]['R'] - HW
    n = 4
    # The shelf: flush with L1's deck, so the shrine rolls from the road on to a gantry's head. Its edge is the deck's edge, chord for chord.
    M.strip([(r0, 0.0), (r1, 0.0)][::-1], 0, SEG, n, STONE)
    # The wall to the floor: a stone lip, then dark.
    M.strip([(r0, R.FLOOR_Z), (r0, -3.0)][::-1], 0, SEG, n, DARK)
    M.strip([(r0, -3.0), (r0, 0.0)][::-1], 0, SEG, n, STONE)
    # Ribs down the wall, one a bay and one between.
    for fr in (0.0, 0.5):
        th = SEG * (fr + 0.04)
        M.box(pol(r0 - 0.5, th, (R.FLOOR_Z - 3.0) / 2), (1.0, 1.6, -R.FLOOR_Z - 3.0), STONE, _rot_z(th))
    # Lit: panels set in the shelf, a band round the lip and, lower, tall slits in the dark, as -arena's wall of the pit.
    for fr in (0.27, 0.77):
        th = SEG * fr
        dt = 1.5 / r0
        a, b_ = th - dt, th + dt
        ra, rb = r0 + 1.0, r0 + 1.9
        M.face([pol(ra, a, 0.015), pol(ra, b_, 0.015), pol(rb, b_, 0.015), pol(rb, a, 0.015)], STRIP, cell('cold'), n=(0, 0, 1))
        rf = r0 - 0.02
        M.face([pol(rf, a, -1.6), pol(rf, b_, -1.6), pol(rf, b_, -0.6), pol(rf, a, -0.6)], STRIP, cell('cold'), n=pol(-1, th, 0))
        dt = 1.0 / r0
        a, b_ = th - dt, th + dt
        M.face([pol(rf, a, -30.0), pol(rf, b_, -30.0), pol(rf, b_, -9.0), pol(rf, a, -9.0)], ARC, cell('arc'), n=pol(-1, th, 0))
    me = M.done('pit_rim')

    def light(co, no_):
        k = _sky(co, no_, floor=0.5)
        return k * (0.35 + 0.65 * np.clip((co[:, 2] - R.FLOOR_Z) / -R.FLOOR_Z, 0, 1))[:, None]
    paint(kit, me, light, M.tints)
    A.obj(me)
    # From L1's inner lane, looking in over the barrier.
    return dict(budget=300, eye=pol(r1 + 5.0, -8.0 / r1, 2.4), look_at=pol(r0, SEG * 0.55, -6.0), fov=70.0)


# --- Server wall -------------------------------------------------------------------------------------------------------------------------------------------------
def riser_bay(kit, lv):
    kit.register_texture('ring_rack', tex_rack())
    rack = B.material('City5BossRiserRackLed', base='ring_rack', orm=(1.0, 0.5, 0.0), emission='ring_rack', strength=1.2, vcol=True)
    STONE, DARK, RACK, STRIP = 0, 1, 2, 3
    W = (1, 1, 1)
    M = Mesher(kit, [rack], axis=0, kinds=[(0, (RACK_U + 0.004, STONE_U - 0.004), W), (0, (STONE_U + 0.004, 0.982), W), (0, (0.0, RACK_U - 0.004), W), (0, None, W)])
    rf = R.RISER[lv]                                # the face: the ramps' rails run 0.5 m off it, so nothing stands proud of it
    z1 = R.LEVELS[lv + 1]['z'] - R.LEVELS[lv]['z'] - 0.3
    rb = rf + 0.8                                   # the racks' faces, set back (blockout's thickness)
    M.vfn = {STONE: lambda c: min(max(c.z / z1, 0.01), 0.99), DARK: lambda c: min(max(c.z / z1, 0.01), 0.99)}   # (the image's stone is lit from low)
    pil = 1.5                                       # the pilaster between stacks
    stacks = 3
    bay = SEG / stacks
    pil_th = pil / rf
    z_s, z_h, z_p = 2.4, 22.5, 26.0                 # sill, rack's head, the point of its arch

    def front(th0, th1, z0, z2, mat, uvm=0.25):
        p = [pol(rf, th0, z0), pol(rf, th1, z0), pol(rf, th1, z2), pol(rf, th0, z2)]
        d = (th1 - th0) * rf * uvm
        M.face(p, mat, [(0, 0), (d, 0), (d, (z2 - z0) * uvm), (0, (z2 - z0) * uvm)], n=pol(-1, (th0 + th1) / 2, 0), metric=True)

    for k in range(stacks):
        t0 = k * bay
        tp = t0 + pil_th      # the pilaster's edge
        t1 = (k + 1) * bay
        tm = (tp + t1) / 2
        # The pilaster, the sill's and head's stone.
        front(t0, tp, 0.0, z1, STONE)
        front(tp, t1, 0.0, z_s, DARK)
        M.face([pol(rf, tp, z_h), pol(rf, tm, z_p), pol(rf, tm, z1), pol(rf, tp, z1)], DARK, n=pol(-1, tm, 0))
        M.face([pol(rf, tm, z_p), pol(rf, t1, z_h), pol(rf, t1, z1), pol(rf, tm, z1)], DARK, n=pol(-1, tm, 0))
        # The reveal round the opening, so the set-back shows.
        M.face([pol(rf, tp, z_s), pol(rf, t1, z_s), pol(rb, t1, z_s), pol(rb, tp, z_s)], STONE, n=(0, 0, 1))
        M.face([pol(rf, tp, z_s), pol(rb, tp, z_s), pol(rb, tp, z_h), pol(rf, tp, z_h)], STONE, n=pol(0, tp, 0) + Vector((-math.sin(tp), math.cos(tp), 0)))
        M.face([pol(rf, t1, z_s), pol(rb, t1, z_s), pol(rb, t1, z_h), pol(rf, t1, z_h)], STONE, n=Vector((math.sin(t1), -math.cos(t1), 0)))
        M.face([pol(rf, tp, z_h), pol(rb, tp, z_h), pol(rb, tm, z_p), pol(rf, tm, z_p)], STONE, n=(0, 0, -1))
        M.face([pol(rf, tm, z_p), pol(rb, tm, z_p), pol(rb, t1, z_h), pol(rf, t1, z_h)], STONE, n=(0, 0, -1))
        # The rack, its tiers' stone bands in front, and the arch's dark above. Odd stacks read their image the other way up, so three don't match.
        fl = k % 2
        v0, v1 = (1, 0) if fl else (0, 1)
        u0, u1 = (1, 0) if k == 2 else (0, 1)
        M.face([pol(rb, tp, z_s), pol(rb, t1, z_s), pol(rb, t1, z_h), pol(rb, tp, z_h)], RACK, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)], n=pol(-1, tm, 0))
        M.face([pol(rb, tp, z_h), pol(rb, t1, z_h), pol(rb, tm, z_p)], DARK, n=pol(-1, tm, 0))
        # Its bright bar, as -arena's: on the sill's front, what's left at the scene's pixel from far.
        dt = (t1 - tp) * 0.17
        rs = rf - 0.02
        M.face([pol(rs, tm - dt, 1.05), pol(rs, tm + dt, 1.05), pol(rs, tm + dt, 1.45), pol(rs, tm - dt, 1.45)], STRIP, [(0.996, 0.5)] * 4, n=pol(-1, tm, 0))
    # The wall's top and bottom and back, for what sees them.
    M.strip([(rf, 0.0), (rb + 0.2, 0.0), (rb + 0.2, z1), (rf, z1)], 0, SEG, 2, DARK)   # (Behind the racks' plane: a chord of this at rb would stand in front of them.)
    # A string course in the rack's height: breaks the stacks into tiers.
    for k in range(stacks):
        tp = k * bay + pil_th
        t1 = (k + 1) * bay
        tm = (tp + t1) / 2
        for z in (9.0, 15.8):
            M.box(pol(rb - 0.28, tm, z), (0.5, (t1 - tp) * rb, 0.5), DARK, _rot_z(tm))
    me = M.done(f'riser_bay_L{lv}{lv + 1}')

    def light(co, no_):
        r, _th, _d = _polar(co, SEG)
        k = _sky(co, no_, floor=0.55)
        # The racks' own light on the reveals and bands.
        near = (r > rf + 0.05).astype(float)
        return k * (0.6 + 0.4 * np.clip(co[:, 2] / z1, 0, 1))[:, None] + (near * 0.7)[:, None] * np.array([0.16, 0.3, 0.6])
    paint(kit, me, light, M.tints)
    A.obj(me)
    lane = R.LEVELS[lv]['R'] + 5.9
    return dict(budget=900, eye=pol(lane, -14.0 / lane, 1.45), look_at=pol(rf, SEG * 0.72, 11.0), fov=78.0)


# --- Ramp ------------------------------------------------------------------------------------------------------------------------------------------------------
LOW_THICK, THICK, TRUSS = 0.04, 1.2, 3.4
KERB_O, KERB_W, KERB_H = 5.86, 0.34, 0.5


def _over_deck(re, z):
    """Is this point over a level's lanes (and near its height)? (level's z, or None.)"""
    for d in R.LEVELS.values():
        if d['R'] - HW < re < d['R'] + HW and abs(z - d['z']) < 3.7:
            return d['z']
    return None


def _kerb_ok(re, z):
    """A kerb or rail can stand here if it's clear of every lane: a stayer rides through the plate where it lies on a deck. On a deck's very edge counts as clear: that's the barrier's line."""
    for d in R.LEVELS.values():
        if d['R'] - HW + 0.4 < re < d['R'] + HW - 0.4 and z > d['z'] - DEPTH - 1.3 and z < d['z'] + 3.0:
            return False
    return True


def _runs(flags, min_len):
    out, i, n = [], 0, len(flags)
    while i < n:
        if flags[i]:
            j = i
            while j + 1 < n and flags[j + 1]:
                j += 1
            if j - i >= min_len:
                out.append((i, j))
            i = j + 1
        else:
            i += 1
    return out


def ramp(kit, kind, lite=False):
    m = B.mats(kit)
    kit.register_texture('ring_plate', tex_plate()[0])
    kit.register_texture('ring_plate_orm', tex_plate()[1])
    kit.register_texture('ring_plate_e', tex_plate()[2])
    plate = B.material('City5BossRampWetPlate', base='ring_plate', orm='ring_plate_orm', emission='ring_plate_e', strength=1.0)
    _orm_data(kit, 'ring_plate_orm')
    PLATE, IRON, DARK, KERB, LAMP, HOT = range(6)
    W = (1, 1, 1)
    iron = (KERB_U + 0.01, 0.99)
    M = Mesher(kit, [plate, glow_material(kit)], axis=0,
               kinds=[(0, (0.0, PLATE_U - 0.004), W), (0, iron, W), (0, iron, (0.3, 0.31, 0.36)), (0, (PLATE_U + 0.004, KERB_U - 0.004), W), (1, None, W), (1, None, W)])
    sam = R.ramp_samples(kind, 0.0)
    stride = 3 if lite else 2     # 2 m samples
    idx = list(range(0, len(sam['x']), stride))
    if idx[-1] != len(sam['x']) - 1:
        idx.append(len(sam['x']) - 1)
    rs, ts, zs, ss = sam['r'][idx], sam['th'][idx], sam['z'][idx], sam['fx'][idx]
    N = len(idx)

    def edge(o, i):
        return rs[i] + o

    # The plate: lying on a deck it's a sheet with paint on it; off a deck, full thickness.
    def thick(re, z):
        zl = _over_deck(re, z)
        if zl is None or z < zl - 0.2:
            return THICK
        return float(np.clip(z - zl + 0.04, LOW_THICK, THICK))
    tk = {o: [thick(edge(o, i), zs[i]) for i in range(N)] for o in (-5.9, 5.9)}
    for i in range(N - 1):
        a, b_ = i, i + 1
        v0, v1 = ss[a] / 12.0, ss[b_] / 12.0
        nh = Vector((0, 0, 1))
        M.face([pol(edge(-5.9, a), ts[a], zs[a] + 0.05), pol(edge(5.9, a), ts[a], zs[a] + 0.05), pol(edge(5.9, b_), ts[b_], zs[b_] + 0.05), pol(edge(-5.9, b_), ts[b_], zs[b_] + 0.05)],
               PLATE, [(0, v0), (1, v0), (1, v1), (0, v1)], n=nh)
        for o, sg in ((-5.9, -1), (5.9, 1)):
            ta, tb = zs[a] + 0.05 - tk[o][a], zs[b_] + 0.05 - tk[o][b_]
            M.face([pol(edge(o, a), ts[a], ta), pol(edge(o, b_), ts[b_], tb), pol(edge(o, b_), ts[b_], zs[b_] + 0.05), pol(edge(o, a), ts[a], zs[a] + 0.05)],
                   DARK, n=pol(sg, ts[a], 0))
        ga, gb = zs[a] + 0.05 - min(tk[-5.9][a], tk[5.9][a]), zs[b_] + 0.05 - min(tk[-5.9][b_], tk[5.9][b_])
        M.face([pol(edge(-5.9, a), ts[a], ga), pol(edge(5.9, a), ts[a], ga), pol(edge(5.9, b_), ts[b_], gb), pol(edge(-5.9, b_), ts[b_], gb)], DARK, n=(0, 0, -1))

    # The truss: each side deep where it's over the open slot, none over a deck, running in smoothly. A straight chord per bay, diagonals alternating.
    def depth_of(o):
        raw = np.array([0.0 if _over_deck(edge(o, i) - np.sign(o) * 1.2, zs[i]) is not None else TRUSS for i in range(N)])
        kk = 5
        pad = np.pad(raw, kk, mode='edge')
        sm = np.convolve(pad, np.ones(2 * kk + 1) / (2 * kk + 1), mode='valid')
        return np.minimum(raw, sm)
    bay = 3 if lite else 2       # sections
    for o in (-5.6, 5.6):
        D = depth_of(o)
        k = 0
        for i in range(0, N - bay, bay):
            j = i + bay
            if D[i] < 0.5 or D[j] < 0.5:
                continue
            ta, tb = zs[i] - THICK, zs[j] - THICK
            la, lb = ta - D[i], tb - D[j]
            pa, pb = edge(o, i), edge(o, j)
            M.beam(pol(pa, ts[i], la), pol(pb, ts[j], lb), 0.42, 0.5, IRON)
            if k % 2:
                M.beam(pol(pa, ts[i], ta), pol(pb, ts[j], lb), 0.3, 0.3, IRON)
            else:
                M.beam(pol(pa, ts[i], la), pol(pb, ts[j], tb), 0.3, 0.3, IRON)
            if not lite and o > 0:
                # A cross girder at each panel, under the deck.
                M.beam(pol(edge(-5.6, i), ts[i], la), pol(edge(5.6, i), ts[i], la), 0.3, 0.34, IRON)
            k += 1
    # The kerbs and rails: where each side's clear of the lanes. A run grows out of the deck over its first metres, so nothing rises in a stayer's way.
    ok = {sg: [_kerb_ok(edge(sg * (KERB_O + KERB_W / 2), i), zs[i]) for i in range(N)] for sg in (-1, 1)}
    rail_every = 1  # section

    def side_runs(sg):
        return _runs(ok[sg], 3)

    sec = {}
    for sg in (-1, 1):
        for (i0, i1) in side_runs(sg):
            sts = list(range(i0, i1 + 1))
            # (The side that's along a deck's edge from the very start or end leads on 12 m along that edge: the barrier's bins are left out whole, up to 11 m short of a ramp's mouth.)
            lead0 = i0 == 0
            lead1 = i1 == N - 1
            rows = []
            if lead0:
                r_e = rs[0]
                dth = 12.0 / (r_e + sg * KERB_O)
                rows.append((rs[0], ts[0] - dth, zs[0], -12.0))
                rows.append((rs[0], ts[0] - dth / 2, zs[0], -6.0))
            for i in sts:
                rows.append((rs[i], ts[i], zs[i], ss[i]))
            if lead1:
                r_e = rs[-1]
                dth = 12.0 / (r_e + sg * KERB_O)
                rows.append((rs[-1], ts[-1] + dth / 2, zs[-1], ss[-1] + 6.0))
                rows.append((rs[-1], ts[-1] + dth, zs[-1], ss[-1] + 12.0))
            sec[(sg, i0)] = rows
            # The kerb grows over 10 m where it starts mid-deck, and sinks the same where it ends.
            for a, b_ in zip(rows, rows[1:]):
                ka = min(1.0, (a[3] - rows[0][3]) / 10.0) if not lead0 else 1.0
                kb = min(1.0, (b_[3] - rows[0][3]) / 10.0) if not lead0 else 1.0
                ka = min(ka, (rows[-1][3] - a[3]) / 10.0) if not lead1 else ka
                kb = min(kb, (rows[-1][3] - b_[3]) / 10.0) if not lead1 else kb
                ra, ta, za, sa = a
                rb, tb, zb, sb = b_
                h0, h1 = KERB_H * ka, KERB_H * kb
                i_a, o_a = ra + sg * KERB_O, ra + sg * (KERB_O + KERB_W)
                i_b, o_b = rb + sg * KERB_O, rb + sg * (KERB_O + KERB_W)
                u0, u1 = sa / 12.0, sb / 12.0
                M.face([pol(i_a, ta, za), pol(i_b, tb, zb), pol(i_b, tb, zb + h1 + 0.05), pol(i_a, ta, za + h0 + 0.05)], KERB, [(0, u0), (0, u1), (1, u1), (1, u0)], n=pol(-sg, ta, 0))
                M.face([pol(i_a, ta, za + h0 + 0.05), pol(i_b, tb, zb + h1 + 0.05), pol(o_b, tb, zb + h1 + 0.05), pol(o_a, ta, za + h0 + 0.05)], KERB, [(0.9, u0), (0.9, u1), (1, u1), (1, u0)], n=(0, 0, 1))
                M.face([pol(o_a, ta, za - 0.3), pol(o_b, tb, zb - 0.3), pol(o_b, tb, zb + h1 + 0.05), pol(o_a, ta, za + h0 + 0.05)], KERB, [(0, u0), (0, u1), (1, u1), (1, u0)], n=pol(sg, ta, 0))
            # The rail over it and its posts and lamps. Stops short of the kerb's ends where it's growing.
            live = [q for q in rows if lead0 or q[3] - rows[0][3] >= 10.0]
            live = [q for q in live if lead1 or rows[-1][3] - q[3] >= 10.0]
            if len(live) < 2:
                continue
            rr_ = live[::rail_every]
            if rr_[-1] is not live[-1]:
                rr_.append(live[-1])
            ro = sg * 6.05
            for a, b_ in zip(rr_, rr_[1:]):
                M.beam(pol(a[0] + ro, a[1], a[2] + 1.03), pol(b_[0] + ro, b_[1], b_[2] + 1.03), 0.15, 0.15, IRON)
            post_step = 8.0 if not lite else 16.0
            lamp_step = 26.0
            next_p, next_l = live[0][3], live[0][3] + 2.0
            for q in live:
                if q[3] >= next_p:
                    M.box(pol(q[0] + ro, q[1], q[2] + 0.8), (0.15, 0.15, 0.55), IRON, _rot_z(q[1]))
                    next_p = q[3] + post_step
                if q[3] >= next_l:
                    M.box(pol(q[0] + ro, q[1], q[2] + 0.85), (0.3, 0.3, 0.7), DARK, _rot_z(q[1]))
                    n0 = len(M.auto)
                    M.box(pol(q[0] + ro, q[1], q[2] + 1.42), (0.46, 0.46, 0.46), LAMP, _rot_z(q[1]))
                    M.lit(M.auto[n0:], 'red')
                    if not lite:
                        n0 = len(M.auto)
                        M.box(pol(q[0] + ro, q[1], q[2] + 1.44), (0.48, 0.48, 0.18), HOT, _rot_z(q[1]))
                        M.lit(M.auto[n0:], 'hot')
                    next_l = q[3] + lamp_step
    me = M.done(f'ramp_{kind}')

    def light(co, no_):
        k = _sky(co, no_, floor=0.5)
        return k
    paint(kit, me, light, M.tints)
    A.obj(me)
    # From the rider's seat on it, part way up.
    i = int(len(sam['x']) * 0.2)
    j = int(len(sam['x']) * 0.52)
    return dict(budget=4000, eye=pol(sam['r'][i], sam['th'][i], sam['z'][i] + 1.45), look_at=pol(sam['r'][j], sam['th'][j], sam['z'][j] + 1.0), fov=80.0)


# --- Running them ----------------------------------------------------------------------------------------------------------------------------------------------
def make(kit, name, lite=False):
    if name.startswith('ring_deck_L'):
        return ring_deck(kit, int(name[-1]))
    if name.startswith('ring_barrier_L'):
        return ring_barrier(kit, int(name[14]), name.rsplit('_', 1)[1])
    if name.startswith('ring_pier_L'):
        return ring_pier(kit, int(name[-1]))
    if name == 'ring_outrigger_L2':
        return ring_outrigger(kit)
    if name == 'pit_rim':
        return pit_rim(kit)
    if name.startswith('riser_bay_L'):
        return riser_bay(kit, int(name[-2]))
    if name.startswith('ramp_'):
        return ramp(kit, name[5:], lite)
    raise KeyError(name)


ALL = ['ring_deck_L1', 'ring_deck_L2', 'ring_deck_L3',
       'ring_barrier_L1_in', 'ring_barrier_L1_out', 'ring_barrier_L2_in', 'ring_barrier_L2_out', 'ring_barrier_L3_in', 'ring_barrier_L3_out',
       'ring_pier_L1', 'ring_pier_L2', 'ring_pier_L3', 'ring_outrigger_L2', 'pit_rim', 'riser_bay_L12', 'riser_bay_L23',
       'ramp_up12', 'ramp_up23', 'ramp_down21', 'ramp_down32']


def build(name):
    """The contract, for one asset: its glb, its stills and, over 500 triangles, its phone version."""
    kit = A.begin()
    args = make(kit, name)
    budget = args.pop('budget')
    tris = sum(kit.tris(o.data) for o in A._meshes())
    A.finish(kit, name, budget=budget, ambient=AMB, **args)
    if tris > 500:
        A._kit._tex.clear()   # (They belong to the scene begin() throws away.)
        kit = A.begin()
        make(kit, name, lite=True)
        lt = sum(kit.tris(o.data) for o in A._meshes())
        path = A.export(name + '.lite')
        args2 = {k: v for k, v in args.items()}
        A.still(name + '.lite', ambient=AMB, **args2)
        print(f'ASSET {name}.lite: {lt} tris ({lt / tris:.0%}) -> {path}')
