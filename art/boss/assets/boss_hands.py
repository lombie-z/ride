"""The rider's gloved hands, on the weapons, as concept-boss-armoury, in build-hands.py's way: each hand a field of tapered capsules, its fingers curled until they touch what they hold,
meshed with surface nets, decimated. No rig: a fixed mesh per pose.

Nodes (camera space, as hands.glb: parent `Hands` to the camera):
  Hands > ArmR, ArmL          each at its weapon's grip. Parent weapon_fire.glb under ArmR, weapon_taser.glb under ArmL, at identity. Move these two to pose them.
    ArmR > ArmR_Raised, ArmR_Bars    the hand and sleeve in each pose; show one. Rigid with the weapon.
  Hands > PoseR_Raised, PoseR_Bars, PoseL_Raised, PoseL_Bars     where ArmR, ArmL go. Slerp between them, swap the mesh at the halfway, when it's moving fastest.
The bars move against the camera (it looks into the bend and the bike takes only part of that): each Pose?_Bars carries extras.bike_matrix, the same pose in bike5's own frame (three's axes,
column order), to be put through bike.matrixWorld and camera.matrixWorldInverse each frame. Its own transform is right only with the camera square on the bike at pitch 3.

Run: blender --background --factory-startup --python art/boss/assets/boss_hands.py      (after the two weapons: its stills bring them in)
"""
import math
import os
import subprocess
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _held as H  # noqa: E402
import _bossmats as B  # noqa: E402
import _common as A  # noqa: E402

NAME = 'boss_hands'
BUDGET = 20000
VOXEL = float(os.environ.get('HELD_VOXEL', 0.2))   # cm
HS = 1.18                                           # the gauntleted fist's size over the plain anatomy: what the image's fist is
HAND_TRIS = 3300                                    # each hand's field; its sleeve comes on top
F32 = np.float32

# ---------------------------------------------------------------- the field's maths, from art/build-hands.py


def nrm(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v)


def rot_x(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]], float)


def rot_y(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]], float)


def rot_z(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]], float)


rad = math.radians


def sstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def smin(a, b, k):
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0.0, 1.0)
    return b * (1.0 - h) + a * h - k * h * (1.0 - h)


def frame_from(axis, hint):
    y = nrm(axis)
    z = nrm(np.asarray(hint, float) - (np.dot(hint, y)) * y)
    x = np.cross(y, z)
    return np.stack([x, y, z], 1)


def sd_round_cone(P, a, b, r1, r2):
    a = np.asarray(a, F32)
    b = np.asarray(b, F32)
    ba = b - a
    l2 = float(ba @ ba)
    rr = r1 - r2
    a2 = l2 - rr * rr
    il2 = 1.0 / l2
    pa = P - a
    y = pa @ ba
    z = y - l2
    x = pa * F32(l2) - y[:, None] * ba
    x2 = np.einsum('ij,ij->i', x, x)
    y2 = y * y * l2
    z2 = z * z * l2
    k = math.copysign(1.0, rr) * rr * rr * x2 if rr != 0 else np.zeros_like(x2)
    d1 = np.sqrt(x2 + z2) * il2 - r2
    d2 = np.sqrt(x2 + y2) * il2 - r1
    d3 = (np.sqrt(np.maximum(x2 * a2 * il2, 0)) + y * rr) * il2 - r1
    return np.where(np.sign(z) * a2 * z2 > k, d1, np.where(np.sign(y) * a2 * y2 < k, d2, d3)).astype(F32)


def local(P, a, M):
    return (P - np.asarray(a, F32)) @ np.asarray(M, F32)


def sd_aniso_cone(P, a, b, r1, r2, hint, sx=1.0, sz=1.0):
    a = np.asarray(a, float)
    b = np.asarray(b, float)
    M = frame_from(b - a, hint)
    L = float(np.linalg.norm(b - a))
    Q = local(P, a, M) / np.array([sx, 1, sz], F32)
    return sd_round_cone(Q, (0, 0, 0), (0, L, 0), r1, r2) * F32(min(sx, sz))


def sd_ellipsoid(P, c, radii):
    Q = P - np.asarray(c, F32)
    r = np.asarray(radii, F32)
    k0 = np.linalg.norm(Q / r, axis=1)
    k1 = np.maximum(np.linalg.norm(Q / (r * r), axis=1), 1e-6)
    return (k0 * (k0 - 1.0) / k1).astype(F32)


def sd_tube(P, a, b, r1, r2, hint, sx=1.0, sz=1.0, rnd=0.15):
    a = np.asarray(a, float)
    b = np.asarray(b, float)
    M = frame_from(b - a, hint)
    L = float(np.linalg.norm(b - a))
    Q = local(P, a, M)
    t = np.clip(Q[:, 1] / L, 0, 1)
    r = r1 + (r2 - r1) * t
    rho = np.sqrt((Q[:, 0] / sx) ** 2 + (Q[:, 2] / sz) ** 2) * F32(min(sx, sz))
    dr = rho - (r * F32(min(sx, sz)) - rnd)
    dy = np.abs(Q[:, 1] - L / 2) - (L / 2 - rnd)
    out = np.sqrt(np.maximum(dr, 0) ** 2 + np.maximum(dy, 0) ** 2)
    return (out + np.minimum(np.maximum(dr, dy), 0) - rnd).astype(F32)


def sd_capsule(P, a, b, r):
    a = np.asarray(a, F32)
    ba = np.asarray(b, F32) - a
    h = np.clip(((P - a) @ ba) / float(ba @ ba), 0, 1)
    return np.linalg.norm(P - a - h[:, None] * ba, axis=1) - F32(r)


# ---------------------------------------------------------------- anatomy (right hand, H space, cm: origin at the wrist, +y distal, +z dorsal, +x ulnar). A big gloved hand.
FINGERS = {
    'index': dict(mcp=(-2.45, 9.05, 0.20), splay=7, L=(3.95, 2.35, 1.40), R=(1.14, 1.06, 0.98, 0.93)),
    'middle': dict(mcp=(-0.42, 9.40, 0.30), splay=1, L=(4.35, 2.75, 1.50), R=(1.17, 1.09, 1.01, 0.95)),
    'ring': dict(mcp=(1.50, 9.00, 0.22), splay=-5, L=(4.05, 2.60, 1.42), R=(1.12, 1.05, 0.97, 0.91)),
    'pinky': dict(mcp=(3.20, 8.05, 0.02), splay=-12, L=(3.20, 1.95, 1.30), R=(1.02, 0.96, 0.90, 0.85)),
}
ORDER = ('index', 'middle', 'ring', 'pinky')
THUMB = dict(cmc=(-1.95, 1.55, -0.55), L=(4.45, 3.05, 1.80), R=(1.65, 1.28, 1.18, 1.08, 1.04))


class Hand:
    """R: H -> grip frame (columns), t: the wrist in the grip frame (cm), target(P): distance to what it holds (grip frame, cm)."""

    def __init__(self, R, g_h, target, thumb_target, elbow_dir):
        self.R = np.asarray(R, float)
        self.t = -self.R @ np.asarray(g_h, float)
        # (Solved at plain size, in a world shrunk to suit; the mesh is scaled up about the grip after.)
        self.target = lambda P: target(P * F32(HS)) / F32(HS)
        self.thumb_target = np.asarray(thumb_target, float) / HS
        self.v = nrm(self.R.T @ nrm(elbow_dir))
        self.curl = {}
        for name in ORDER:
            self.curl[name] = self.wrap(name)
        self.fch = {n: self.finger(n, self.curl[n]) for n in ORDER}
        self.solve_thumb()
        self.tch = self.thumb(self.thumb_c)
        bend = math.degrees(math.acos(np.clip(np.dot(-self.v, (0, 1, 0)), -1, 1)))
        print('GRIP', {k: tuple(round(math.degrees(a)) for a in v) for k, v in self.curl.items()}, f'thumb c {self.thumb_c:.2f} miss {self.miss:.2f} cm; wrist bend {bend:.0f}', flush=True)

    def finger(self, name, angles):
        f = FINGERS[name]
        mcp, pip, dip = angles
        conv = {'index': -2, 'middle': 0, 'ring': 2, 'pinky': 4}[name]
        F0 = rot_z(rad(f['splay'] + conv)) @ rot_x(-mcp)
        F1 = F0 @ rot_x(-pip)
        F2 = F1 @ rot_x(-dip)
        J0 = np.asarray(f['mcp'], float)
        J1 = J0 + F0[:, 1] * f['L'][0]
        J2 = J1 + F1[:, 1] * f['L'][1]
        J3 = J2 + F2[:, 1] * f['L'][2]
        return [J0, J1, J2, J3], [F0, F1, F2], f['R']

    def wrap(self, name):
        """Round what it holds a joint at a time: each flexes till its own segment touches, so the finger lies along the surface, not just its tip."""
        got = [rad(4), rad(6), rad(2)]
        for i, top in enumerate((rad(92), rad(112), rad(80))):
            for a in np.linspace(got[i], top, 45):
                got[i] = a
                J, F, R = self.finger(name, got)
                if self.seg_clear(J[i], J[i + 1], R[i], R[i + 1]) < -0.15:
                    break
        return tuple(got)

    def seg_clear(self, a, b, ra, rb):
        s = np.linspace(0, 1, 9)
        pts = np.outer(1 - s, a) + np.outer(s, b)
        return float((self.target(self.to_grip(pts).astype(F32)) - (ra * (1 - s) + rb * s) * 0.97).min())

    def thumb(self, c, prm=None):
        ra, pa, roll = prm if prm is not None else self.thumb_prm
        T0 = rot_z(rad(ra)) @ rot_x(-rad(pa)) @ rot_y(rad(roll))
        T1 = T0 @ rot_x(-rad(8 + 38 * c))
        T2 = T1 @ rot_x(-rad(4 + 58 * c))
        J0 = np.asarray(THUMB['cmc'], float)
        J1 = J0 + T0[:, 1] * THUMB['L'][0]
        J2 = J1 + T1[:, 1] * THUMB['L'][1]
        J3 = J2 + T2[:, 1] * THUMB['L'][2]
        return [J0, J1, J2, J3], [T0, T1, T2], THUMB['R']

    def to_grip(self, P):
        return (np.asarray(P, float) @ self.R.T) + self.t

    def clearance(self, joints, frames, radii):
        pts, rs = [], []
        for i in range(len(joints) - 1):
            for s in np.linspace(0, 1, 9):
                pts.append(joints[i] * (1 - s) + joints[i + 1] * s)
                rs.append(radii[i] * (1 - s) + radii[i + 1] * s)
        d = self.target(self.to_grip(np.array(pts)).astype(F32)) - np.array(rs) * 0.97
        return float(d.min())

    def solve_thumb(self):
        rest = np.array([35.0, 40.0, -60.0])
        J, F, R = self.fch['index']
        idx_pts = np.array([J[i] * (1 - s) + J[i + 1] * s for i in range(3) for s in np.linspace(0, 1, 6)])
        idx_r = np.array([R[i] * (1 - s) + R[i + 1] * s for i in range(3) for s in np.linspace(0, 1, 6)])

        def cost(prm, c):
            TJ, TF, TR = self.thumb(c, prm)
            e = np.linalg.norm(self.to_grip(TJ[3]) - self.thumb_target)
            pen = 40.0 * max(0.0, -self.clearance(TJ, TF, TR))
            pts = np.array([TJ[i] * (1 - s) + TJ[i + 1] * s for i in (1, 2) for s in np.linspace(0, 1, 6)])
            rr = np.array([TR[i] * (1 - s) + TR[i + 1] * s for i in (1, 2) for s in np.linspace(0, 1, 6)])
            dd = np.linalg.norm(pts[:, None] - idx_pts[None], axis=2) - rr[:, None] - idx_r[None]
            pen += 20.0 * max(0.0, -dd.min())
            return e + pen + 0.04 * np.sum(((np.asarray(prm) - rest) / 30.0) ** 2)
        best = (1e9, None, None)
        for ra in np.linspace(-10, 80, 7):
            for pa in np.linspace(-10, 100, 8):
                for roll in np.linspace(-160, 40, 8):
                    for c in np.linspace(0.0, 1.0, 4):
                        k = cost((ra, pa, roll), c)
                        if k < best[0]:
                            best = (k, np.array([ra, pa, roll]), c)
        rng = np.random.default_rng(1)
        k0, prm, c = best
        for it in range(600):
            sc = 8.0 * (1 - it / 600) + 0.5
            p2 = prm + rng.normal(0, sc, 3)
            c2 = float(np.clip(c + rng.normal(0, sc / 60), 0, 1))
            k = cost(p2, c2)
            if k < k0:
                k0, prm, c = k, p2, c2
        self.thumb_prm, self.thumb_c = tuple(prm), c
        TJ, _, _ = self.thumb(c)
        self.miss = float(np.linalg.norm(self.to_grip(TJ[3]) - self.thumb_target))

    def sdf(self, P):
        """The glove: plain heavy leather, knuckles raised, no quilting. The cuff's stub runs into the sleeve."""
        P = np.asarray(P, F32)
        Z = np.array([0, 0, 1.0])
        v = self.v
        metas = [((-1.75, 1.55, -0.05), FINGERS['index']['mcp'], 1.38, 1.22),
                 ((-0.45, 1.35, 0.05), FINGERS['middle']['mcp'], 1.42, 1.25),
                 ((0.85, 1.45, 0.0), FINGERS['ring']['mcp'], 1.38, 1.20),
                 ((1.85, 1.75, -0.08), FINGERS['pinky']['mcp'], 1.30, 1.09)]
        d = None
        for a, b, r1, r2 in metas:
            di = sd_aniso_cone(P, a, b, r1, r2, Z, 1.0, 0.9)
            d = di if d is None else smin(d, di, 1.5)
        d = smin(d, sd_ellipsoid(P, (0.35, 4.6, -0.35), (3.3, 3.8, 1.35)), 1.0)
        d = smin(d, sd_ellipsoid(P, (2.55, 3.4, -0.65), (1.35, 2.7, 1.15)), 0.8)
        d_palm = d
        # the heel of the hand, closing the fist: thenar and hypothenar, wrapping up round what's held
        d = smin(d, sd_ellipsoid(P, (-1.2, 4.2, -2.6), (2.3, 3.3, 2.2)), 1.8)
        d = smin(d, sd_ellipsoid(P, (2.2, 4.6, -2.5), (1.7, 3.0, 2.0)), 1.8)
        w0 = sd_aniso_cone(P, (0.0, 1.9, -0.15), (0, 0, 0), 2.72, 2.68, Z, 1.28, 0.88)
        w1 = sd_aniso_cone(P, (0, 0, 0), v * 6.5, 2.68, 2.7, Z, 1.28, 0.88)
        d = smin(d, smin(w0, w1, 1.0), 1.5)
        TJ, TF, TR = self.tch
        d = smin(d, sd_aniso_cone(P, TJ[0], TJ[1], TR[0], TR[1], TF[0][:, 2], 1.08, 0.90), 1.35)
        dt = None
        for i in (1, 2):
            di = sd_aniso_cone(P, TJ[i], TJ[i + 1], TR[i], TR[i + 1] if i == 1 else TR[4], TF[i][:, 2], 1.0, 0.88)
            dt = di if dt is None else smin(dt, di, 0.25)
        d = smin(d, dt, (0.35 + 0.85 * sstep(2.2, 0.0, d_palm)).astype(F32))
        pad = np.zeros(len(P), F32)
        for name in ORDER:
            J, F, R = self.fch[name]
            df = sd_aniso_cone(P, J[0] - F[0][:, 1] * 0.8, J[1], R[0] * 1.02, R[1], F[0][:, 2], 1.0, 0.92)
            for i in (1, 2):
                df = smin(df, sd_aniso_cone(P, J[i], J[i + 1], R[i], R[i + 1], F[i][:, 2], 1.0, 0.92), 0.22)
            d = smin(d, df, (0.18 + 0.75 * sstep(1.8, -0.2, d_palm)).astype(F32))
            # the knuckle: a dome off the back of the hand
            fl = math.acos(np.clip(np.dot(F[0][:, 1], (0, 1, 0)), -1, 1))
            kd = nrm(np.array([0, 0, 1.0]) + math.sin(fl) * np.array([0, 1.0, 0]) * 0.9)
            K = J[0] + kd * R[0] * 0.88 + np.array([0, 0.15, 0])
            pad = np.maximum(pad, 0.5 * sstep(1.5, 0.6, np.linalg.norm(P - K.astype(F32), axis=1)))
        d = d - pad
        cuff = sd_tube(P, v * 1.0, v * 7.0, 2.85, 3.3, Z, 1.25, 0.95, rnd=0.2)
        return np.minimum(d, cuff)

    def grad(self, P, eps=0.02):
        g = np.zeros_like(P)
        for i in range(3):
            o = np.zeros(3, F32)
            o[i] = eps
            g[:, i] = (self.sdf(P + o) - self.sdf(P - o)) / (2 * eps)
        return g

    def project(self, V, iters=1, chunk=200000):
        V = V.astype(F32).copy()
        for _ in range(iters):
            for s in range(0, len(V), chunk):
                Pc = V[s:s + chunk]
                d = self.sdf(Pc)
                g = self.grad(Pc)
                gg = np.maximum(np.einsum('ij,ij->i', g, g), 1e-4)
                V[s:s + chunk] = Pc - (d / gg)[:, None] * g
        return V

    def bounds(self):
        pts = [np.zeros(3), self.v * 8.0]
        for name in ORDER:
            pts += list(self.fch[name][0])
        pts += list(self.tch[0])
        pts = np.array(pts)
        return pts.min(0) - 4.4, pts.max(0) + 4.4


def eval_chunks(fn, P, chunk=300000):
    out = np.empty(len(P), F32)
    for s in range(0, len(P), chunk):
        out[s:s + chunk] = fn(P[s:s + chunk])
    return out


def sample_grid(fn, lo, hi, h, factor=4):
    n = np.ceil((hi - lo) / h).astype(int) + 1
    n = ((n - 1 + factor - 1) // factor) * factor + 1
    nc = (n - 1) // factor + 1
    axes_c = [lo[i] + np.arange(nc[i]) * h * factor for i in range(3)]
    G = np.stack(np.meshgrid(*axes_c, indexing='ij'), -1).reshape(-1, 3).astype(F32)
    Dc = eval_chunks(fn, G).reshape(nc)
    near = np.abs(Dc) < h * 7.5
    nd = near.copy()
    for ax in range(3):
        nd |= np.roll(near, 1, ax) | np.roll(near, -1, ax)
    ci = [np.clip(np.rint(np.arange(n[i]) / factor).astype(int), 0, nc[i] - 1) for i in range(3)]
    F = Dc[np.ix_(*ci)].copy()
    NEAR = nd[np.ix_(*ci)]
    idx = np.nonzero(NEAR)
    P = (lo + h * np.stack(idx, 1)).astype(F32)
    F[idx] = eval_chunks(fn, P)
    return F


def surface_nets(F, lo, h):
    inside = F < 0
    nx, ny, nz = F.shape
    corners = [(i, j, k) for k in (0, 1) for j in (0, 1) for i in (0, 1)]

    def cs(a, b, c):
        return inside[a:nx - 1 + a, b:ny - 1 + b, c:nz - 1 + c]
    s = sum(cs(*c).astype(np.int8) for c in corners)
    active = (s > 0) & (s < 8)
    cidx = -np.ones(active.shape, np.int64)
    ai = np.nonzero(active)
    cidx[ai] = np.arange(len(ai[0]))
    base = np.stack(ai, 1).astype(F32)
    acc = np.zeros_like(base)
    cnt = np.zeros(len(base), F32)
    edges = [((0, 0, 0), (1, 0, 0)), ((0, 1, 0), (1, 1, 0)), ((0, 0, 1), (1, 0, 1)), ((0, 1, 1), (1, 1, 1)),
             ((0, 0, 0), (0, 1, 0)), ((1, 0, 0), (1, 1, 0)), ((0, 0, 1), (0, 1, 1)), ((1, 0, 1), (1, 1, 1)),
             ((0, 0, 0), (0, 0, 1)), ((1, 0, 0), (1, 0, 1)), ((0, 1, 0), (0, 1, 1)), ((1, 1, 0), (1, 1, 1))]
    for oa, ob in edges:
        Fa = F[ai[0] + oa[0], ai[1] + oa[1], ai[2] + oa[2]]
        Fb = F[ai[0] + ob[0], ai[1] + ob[1], ai[2] + ob[2]]
        m = (Fa < 0) != (Fb < 0)
        t = np.where(m, Fa / np.where(m, Fa - Fb, 1), 0)
        pos = base + np.asarray(oa, F32) + t[:, None] * (np.asarray(ob, F32) - np.asarray(oa, F32))
        acc[m] += pos[m]
        cnt[m] += 1
    V = lo + h * (acc / cnt[:, None])
    quads = []
    dims = [nx, ny, nz]
    for axis in range(3):
        sl0 = [slice(0, nx), slice(0, ny), slice(0, nz)]
        sl1 = list(sl0)
        sl0[axis] = slice(0, dims[axis] - 1)
        sl1[axis] = slice(1, dims[axis])
        ch = inside[tuple(sl0)] != inside[tuple(sl1)]
        o1, o2 = [(1, 2), (2, 0), (0, 1)][axis]
        ii = np.nonzero(ch)
        keep = (ii[o1] >= 1) & (ii[o2] >= 1) & (ii[o1] < dims[o1] - 1) & (ii[o2] < dims[o2] - 1)
        ii = [a[keep] for a in ii]
        flip = inside[tuple(ii)]

        def cell(d1, d2):
            c = [ii[0].copy(), ii[1].copy(), ii[2].copy()]
            c[o1] = c[o1] - d1
            c[o2] = c[o2] - d2
            return cidx[c[0], c[1], c[2]]
        q = np.stack([cell(1, 1), cell(0, 1), cell(0, 0), cell(1, 0)], 1)
        q[~flip] = q[~flip][:, ::-1]
        quads.append(q)
    return V.astype(F32), np.concatenate(quads)


def relax(V, Q, hand, iters=3, lam=0.5):
    e = np.concatenate([Q[:, [0, 1]], Q[:, [1, 2]], Q[:, [2, 3]], Q[:, [3, 0]]])
    for _ in range(iters):
        acc = np.zeros_like(V)
        deg = np.zeros(len(V), F32)
        np.add.at(acc, e[:, 0], V[e[:, 1]])
        np.add.at(acc, e[:, 1], V[e[:, 0]])
        np.add.at(deg, e[:, 0], 1)
        np.add.at(deg, e[:, 1], 1)
        V = V + lam * (acc / np.maximum(deg, 1)[:, None] - V)
        V = hand.project(V)
    return V


def glove_mesh(hand):
    lo, hi = hand.bounds()
    F = sample_grid(hand.sdf, lo, hi, VOXEL)
    V, Q = surface_nets(F, lo.astype(F32), F32(VOXEL))
    V = relax(V, Q, hand)
    me = bpy.data.meshes.new('GloveTmp')
    me.from_pydata(V.tolist(), [], Q.tolist())
    me.validate()
    ob = bpy.data.objects.new('GloveTmp', me)
    bpy.context.scene.collection.objects.link(ob)
    mod = ob.modifiers.new('Decimate', 'DECIMATE')
    mod.decimate_type = 'COLLAPSE'
    mod.ratio = min(1.0, HAND_TRIS / (2.0 * len(Q)))
    mod.use_collapse_triangulate = True
    dg = bpy.context.evaluated_depsgraph_get()
    me2 = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    bpy.data.objects.remove(ob)
    bpy.data.meshes.remove(me)
    return me2


# ---------------------------------------------------------------- the sleeve, in H space (cm), down the forearm: strap and buckle, crumpled leather, the worn bracer
def ell(M, c, a, rx, rz):
    return c + M[:, 0] * math.cos(a) * rx + M[:, 2] * math.sin(a) * rz


def build_sleeve(bm, hand, S, length=38.0):
    v = hand.v
    M = frame_from(v, (0, 0, 1.0))
    SX, SZ = 1.22, 0.95

    def kk(s):
        # (The sleeve is scaled up with the hand by HS: at the wrist it must clear the cuff, further up it's pulled back in.)
        return 1.0 - 0.12 * min(max((s - 10.0) / 5.0, 0.0), 1.0)

    def rings(prof, sides, mat, wobble=0.0, seed=0, a0=0.0):
        rng = np.random.default_rng(seed)
        rr = []
        for s, r in prof:
            c = v * s
            wob = rng.normal(0, wobble, sides) if wobble else np.zeros(sides)
            ph = rng.uniform(0, 6.28)
            rr.append([bm.verts.new(ell(M, c, a0 + math.tau * k / sides, (r + wob[k] + wobble * math.sin(3 * math.tau * k / sides + ph)) * SX * kk(s), (r + wob[k]) * SZ * kk(s))) for k in range(sides)])
        for a, b in zip(rr, rr[1:]):
            for k in range(sides):
                m = (k + 1) % sides
                bm.faces.new((a[k], a[m], b[m], b[k])).material_index = mat
        return rr

    # the crumpled leather from the cuff to the bracer, and on under it
    prof = [(5.0, 3.15), (6.6, 3.6), (8.0, 3.55), (9.6, 4.0), (11.0, 3.95), (12.6, 4.4), (14.0, 4.35), (16.0, 4.75)]
    rings(prof, 14, S['leather'], wobble=0.09, seed=2)
    # the strap at the wrist, and the buckle on the back of it
    rr = rings([(2.0, 3.05), (2.25, 3.42), (4.55, 3.5), (4.8, 3.2)], 14, S['strap'])
    bm.faces.new(list(reversed(rr[0]))).material_index = S['strap']
    bm.faces.new(rr[-1]).material_index = S['strap']
    # a second strap further up
    rr = rings([(8.3, 3.55), (8.5, 3.98), (10.0, 4.05), (10.2, 3.75)], 14, S['band'])
    c = ell(M, v * 3.4, math.pi / 2 - 0.25, 3.5 * SX, 3.5 * SZ)
    n = nrm(M[:, 2] * 0.95 + M[:, 0] * -0.25)
    H.block(bm, Vector(c + n * 0.2), (1.8, 1.8, 0.5), mat=S['strap'], chamfer=0.14, rot=Matrix((M[:, 0], v, n)).transposed())
    for a in (-1.9, -0.9, 0.0, 0.9, 1.9, 3.0):
        p = ell(M, v * 3.4, a, 3.5 * SX, 3.5 * SZ)
        d = nrm(M[:, 0] * math.cos(a) / SX + M[:, 2] * math.sin(a) / SZ)
        H.rivet(bm, Vector(p), Vector(d), r=0.34, h=0.2, mat=S['brass'], seg=6)
    # the bracer: a hard shell with a thick lip, flaring to the elbow
    s0 = 13.0
    pr = [(s0 - 0.7, 5.0), (s0 - 0.5, 5.7), (s0 + 0.9, 5.75), (s0 + 1.1, 5.4)]
    rr = rings(pr, 20, S['shell'])
    bm.faces.new(list(reversed(rr[0]))).material_index = S['shell']
    pr = [(s0 + 1.1, 5.4), (s0 + 7.0, 5.85), (s0 + 8.2, 6.0)]
    rings(pr, 20, S['shell'])
    pr = [(s0 + 8.2, 6.0), (s0 + 8.4, 6.35), (s0 + 9.8, 6.4), (s0 + 10.0, 6.1)]
    rings(pr, 20, S['band'])
    rr = rings([(s0 + 10.0, 6.1), (s0 + 17.0, 6.6), (length, 7.1)], 20, S['shell'])
    bm.faces.new(rr[-1]).material_index = S['shell']
    # its plate, over the back of the forearm, standing proud, with rivets
    for a0, a1, t0, t1 in ((0.75, 2.4, 2.0, 7.2), (3.9, 5.5, 2.0, 7.2)):
        seg = 6
        verts = []
        for s, grow in ((s0 + t0, 0.42), (s0 + t1, 0.42)):
            r = 5.4 + (5.85 - 5.4) * (s - s0 - 1.1) / 5.9
            verts.append([bm.verts.new(ell(M, v * s, a0 + (a1 - a0) * k / seg, (r + grow) * SX * kk(s), (r + grow) * SZ * kk(s))) for k in range(seg + 1)])
        base = []
        for s in (s0 + t0, s0 + t1):
            r = 5.4 + (5.85 - 5.4) * (s - s0 - 1.1) / 5.9
            base.append([bm.verts.new(ell(M, v * s, a0 + (a1 - a0) * k / seg, (r - 0.1) * SX * kk(s), (r - 0.1) * SZ * kk(s))) for k in range(seg + 1)])
        for k in range(seg):
            bm.faces.new((verts[0][k], verts[0][k + 1], verts[1][k + 1], verts[1][k])).material_index = S['plate']
            bm.faces.new((base[0][k], base[0][k + 1], verts[0][k + 1], verts[0][k])).material_index = S['plate']
            bm.faces.new((verts[1][k], verts[1][k + 1], base[1][k + 1], base[1][k])).material_index = S['plate']
        bm.faces.new((base[0][0], verts[0][0], verts[1][0], base[1][0])).material_index = S['plate']
        bm.faces.new((verts[0][seg], base[0][seg], base[1][seg], verts[1][seg])).material_index = S['plate']
        for t, a in ((t0 + 0.7, a0 + 0.2), (t0 + 0.7, a1 - 0.2), (t1 - 0.7, a0 + 0.2), (t1 - 0.7, a1 - 0.2)):
            s = s0 + t
            r = 5.4 + (5.85 - 5.4) * (s - s0 - 1.1) / 5.9 + 0.42
            d = nrm(M[:, 0] * math.cos(a) / SX + M[:, 2] * math.sin(a) / SZ)
            H.rivet(bm, Vector(ell(M, v * s, a, r * SX * kk(s), r * SZ * kk(s))), Vector(d), r=0.4, h=0.26, mat=S['brass'], seg=6)


# ---------------------------------------------------------------- one arm: hand and sleeve in the grip frame
def camera_of(which, pose):
    return pose


def raised_hand(which):
    """Palm to the rider, thumb up the barrel, knuckles beyond: the image. Built as a right hand; the left is built in the mirror."""
    pose = H.pose_raised(which)
    Mirror = Matrix.Diagonal((-1, 1, 1, 1))
    if which == 'taser':
        pose = Mirror @ pose @ Mirror
    W = pose.to_3x3()
    Wi = W.inverted()
    # (Camera-space hints, into the grip frame.)
    distal = Wi @ Vector((-0.7, 0.5, 0.42))
    elbow = pose.inverted() @ Vector((0.275, 0.17, -0.17))
    x0 = np.array([0, 0, -1.0])
    y0 = np.array(distal)
    y0 = nrm(y0 - y0.dot(x0) * x0)
    z0 = np.cross(x0, y0)
    R0 = np.stack([x0, y0, z0], 1)
    R = R0 @ rot_z(rad(16))
    g_h = (0.3, 7.8, -3.0)

    def target(P):
        return sd_capsule(P, (0, 0, -9.0), (0, 0, 9.0), H.GRIP_R * 100)
    # the thumb lies across the rod's near side, over the fingers, from the top
    near = np.array(Wi @ Vector((0.45, -0.8, 0.0)))
    near = nrm(near - near.dot((0, 0, 1)) * np.array((0, 0, 1)))
    tip = near * (H.GRIP_R * 100 + 1.15) + np.array((0, 0, 3.6))
    wrist = -R @ np.asarray(g_h)
    e = np.array(elbow) * 100 - wrist
    return Hand(R, g_h, target, tip, e)


def bars_hand(which):
    """Over the bar, knuckles up and ahead: the fingers wrap the bar and the weapon's handle together; the handle lies on the bar under the palm."""
    pose = H.pose_bars(which)     # grip -> bike
    Mirror = Matrix.Diagonal((1, -1, 1, 1))
    Swap = Matrix(((-1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1)))  # (the grip frame's mirror)
    if which == 'taser':
        pose = Mirror @ pose @ Swap
    Wi = pose.to_3x3().inverted()
    PI = pose.inverted()
    b0, b1 = Vector((0.405, -0.40, 0.96)), Vector((0.28, -0.56, 0.905))
    a = PI @ b0
    b = PI @ b1
    bar_x = nrm(np.array(b - a))
    dorsal = np.array(Wi @ Vector((-0.42, 0.0, 0.9)))
    z0 = nrm(dorsal - dorsal.dot(bar_x) * bar_x)
    y0 = np.cross(z0, bar_x)
    R = np.stack([bar_x, y0, z0], 1)
    g_h = (0.1, 6.3, -3.0)
    A_, B_ = np.array(a) * 100, np.array(b) * 100
    ax = (A_ - B_) / np.linalg.norm(A_ - B_)

    def target(P):
        rod = sd_capsule(P, (0, 0, -9.0), (0, 0, 9.0), H.GRIP_R * 100)
        bar = sd_capsule(P, A_ + ax * 10, B_ - ax * 6, 2.95)
        return np.minimum(rod, bar)
    # the thumb under the bar's inner end
    cen = A_ * 0.35 + B_ * 0.65 + ax * 5.5
    tip = cen - z0 * 3.2 + y0 * -1.2
    wrist = -R @ np.asarray(g_h)
    elbow = PI @ Vector((-0.2, -0.5, 1.18))
    e = np.array(elbow) * 100 - wrist
    return Hand(R, g_h, target, tip, e)


kit = A.begin()
bpy.data.objects.remove(kit.root)
PAINTS = H.register({
    'leather': H.Paint('Leather', (0.19, 0.125, 0.06), metal=0.0, rough=0.45, rough_var=0.25, dark=(0.012, 0.011, 0.012), tarnish=0.2, wear=(0.2, 0.14, 0.08), wear_amount=0.5, wear_metal=0.2, speck=(0.03, 0.02, 0.012), speck_amount=0.1,
                       blotch=dict(scale=46.0, at=0.64, under=(0.013, 0.012, 0.013))),
    'strap': H.Paint('Strap', (0.3, 0.21, 0.08), metal=0.75, rough=0.42, dark=(0.025, 0.02, 0.015), tarnish=0.9, wear=(0.55, 0.42, 0.2), speck=(0.02, 0.015, 0.012), speck_amount=0.3),
    'brass': H.Paint('HandBrass', (0.48, 0.34, 0.13), metal=1.0, rough=0.35, dark=(0.12, 0.08, 0.04), tarnish=0.6, wear=(0.75, 0.6, 0.3)),
    'shell': H.Paint('Shell', (0.4, 0.28, 0.1), metal=0.45, rough=0.46, dark=(0.1, 0.07, 0.03), tarnish=0.3, tarnish_scale=20.0, wear=(0.55, 0.42, 0.2), speck=(0.02, 0.015, 0.012), speck_amount=0.2,
                     blotch=dict(scale=34.0, at=0.5, under=(0.008, 0.008, 0.008))),
    'band': H.Paint('Band', (0.03, 0.027, 0.025), metal=0.8, rough=0.3, wear=(0.5, 0.4, 0.2), wear_amount=1.4),
    'plate': H.Paint('Plate', (0.3, 0.21, 0.08), metal=0.8, rough=0.36, dark=(0.08, 0.055, 0.025), tarnish=0.65, tarnish_scale=26.0, wear=(0.66, 0.54, 0.3), speck=(0.02, 0.015, 0.012), speck_amount=0.3),
})
SLOTS = list(PAINTS)
SI = {k: i for i, k in enumerate(SLOTS)}


def arm_mesh(name, hand, mirror):
    """Glove and sleeve, into the grip frame in metres; mirrored in X for the left."""
    gl = glove_mesh(hand)
    bm = bmesh.new()
    bm.from_mesh(gl)
    bpy.data.meshes.remove(gl)
    for f in bm.faces:
        f.material_index = SI['leather']
        f.smooth = True
    n0 = len(bm.faces)
    build_sleeve(bm, hand, SI)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    R, t = hand.R, hand.t
    for v in bm.verts:
        p = (R @ np.array(v.co)) + t
        v.co = Vector(p * 0.01 * HS)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    if mirror:
        for v in bm.verts:
            v.co.x = -v.co.x
        bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
    bm.normal_update()
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for k in SLOTS:
        me.materials.append(PAINTS[k].mat)
    H.shade(me, 48.0)
    print(name, 'tris', kit.tris(me), flush=True)
    return me


root = H.empty('Hands')
arms = {}
meshes = []
for side, which in (('R', 'fire'), ('L', 'taser')):
    arm = H.empty('Arm' + side, parent=root, matrix=H.pose_raised(which))
    arms[side] = arm
    for pose_name, fn in (('Raised', raised_hand), ('Bars', bars_hand)):
        me = arm_mesh(f'Arm{side}_{pose_name}', fn(which), side == 'L')
        o = bpy.data.objects.new(me.name, me)
        bpy.context.scene.collection.objects.link(o)
        o.parent = arm
        meshes.append(o)
cam_ring = H.bike_to_cam(H.RING_PITCH)
To3 = Matrix(((1, 0, 0, 0), (0, 0, 1, 0), (0, -1, 0, 0), (0, 0, 0, 1)))   # Blender -> three's axes
for side, which in (('R', 'fire'), ('L', 'taser')):
    H.empty('Pose' + side + '_Raised', parent=root, matrix=H.pose_raised(which))
    pb = H.pose_bars(which)
    e = H.empty('Pose' + side + '_Bars', parent=root, matrix=cam_ring @ pb)
    m3 = To3 @ pb @ To3.inverted()
    e['bike_matrix'] = [round(m3[r][c], 6) for c in range(4) for r in range(4)]

total = H.tris(meshes)
print('TRIS', total, flush=True)
if total > BUDGET:
    raise RuntimeError(f'{NAME}: {total} over {BUDGET}')

# ---- UVs and the bake: all four together, the poses moved apart so they don't shade each other
bpy.ops.object.select_all(action='DESELECT')
for o in meshes:
    o.select_set(True)
bpy.context.view_layer.objects.active = meshes[0]
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.003, area_weight=0.0, scale_to_bounds=True)
bpy.ops.object.mode_set(mode='OBJECT')
for o in meshes:
    o.data.uv_layers[0].name = 'UVMap'
for i, o in enumerate(meshes):
    o.location = (i * 3.0, 0, 0)
bpy.context.view_layer.update()
H.bake(meshes, 'boss_hands')
for o in meshes:
    o.location = (0, 0, 0)
baked = B.material('City5BossHandsGlove', base='boss_hands', orm='boss_hands_orm', vcol=False)
for o in meshes:
    H.swap_baked(o, SLOTS, baked)

# ---- stills
stills = os.path.join(kit.ROOT_DIR, 'art', 'renders', 'assets')
scene = bpy.context.scene
bpy.context.view_layer.update()
keep = [o for o in scene.objects]


def bring(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    return [o for o in bpy.data.objects if o not in before]


out = os.path.join(kit.ROOT_DIR, 'art', 'out', 'assets')
fire = bring(os.path.join(out, 'weapon_fire.glb'))
taser = bring(os.path.join(out, 'weapon_taser.glb'))
for group, side in ((fire, 'R'), (taser, 'L')):
    for o in group:
        if o.parent is None:
            o.parent = arms[side]
            o.matrix_local = Matrix.Identity(4)
bike = bring(os.path.join(kit.ROOT_DIR, 'public', 'models', 'bike5.glb'))
bike_main = next(o for o in bike if o.name == 'Bike5')
L = bike_main.matrix_world.copy()
bike_tops = [(o, L.inverted() @ o.matrix_world) for o in bike if o.parent is None]


def place_bike(pitch):
    M = H.bike_to_cam(pitch)
    for o, m in bike_tops:
        o.matrix_world = M @ m


def room():
    """The Armoury group's own room, from its glbs, where its PLACE says: its light is painted. Room frame -> bike frame: the bike stands at STOP."""
    import _armoury as Ro
    root_ = bpy.data.objects.new('Room', None)
    scene.collection.objects.link(root_)

    def put(name, loc, sy=1.0, k=1.0):
        holder = bpy.data.objects.new('P', None)
        scene.collection.objects.link(holder)
        holder.parent = root_
        for o in bring(os.path.join(out, name + '.glb')):
            if o.parent is None:
                o.parent = holder
        holder.location = loc
        holder.scale = (k, k * sy, k)
    for name, places in Ro.PLACE.items():
        for loc, sy in places:
            put(name, loc, sy)
    for b_ in Ro.BEACONS:
        put('light_beacon_red', b_, 1.0, Ro.BEACON_SCALE)
    return root_, Matrix.Translation((-Ro.STOP, 0, 0))


def set_pose(side, m):
    arms[side].matrix_local = m


def show(pose_name):
    for o in meshes:
        o.hide_render = not o.name.endswith(pose_name)


def clear_lights():
    for o in list(scene.objects):
        if o.type == 'LIGHT':
            bpy.data.objects.remove(o)


def bloom(path):
    """A little of what the site's post does, for the approval stills: the bright parts bleed."""
    tmp = path[:-4] + '-b.png'
    subprocess.run(['magick', path, '(', '+clone', '-channel', 'RGB', '-level', '62%,100%', '+channel', '-blur', '0x14', ')', '-compose', 'Screen', '-composite', tmp], check=True)
    os.replace(tmp, path)
    w, h = 1280, 720
    subprocess.run(['magick', path, '-filter', 'point', '-sample', f'{w // 7}x{h // 7}!', '-sample', f'{w // 7 * 7}x{h // 7 * 7}!', '-background', 'black', '-extent', f'{w}x{h}', path[:-4] + '-px7.png'], check=True)


def flame_and_arc():
    pf = H.pose_raised('fire')
    pt = H.pose_raised('taser')
    return pf, pt


W_T = lambda x, z: H.warp_point((x, 0, z), 0.72, 0.62, 0.45)  # noqa: E731  # (weapon_taser.py's)
rungs = [(W_T(-0.042, z), W_T(0.042, z + 0.012)) for z in (0.33, 0.39, 0.44)]

# 1. raised, the image's framing
back, back_m = room()
place_bike(H.HALT_PITCH)
show('Raised')
set_pose('R', H.pose_raised('fire'))
set_pose('L', H.pose_raised('taser'))
H.stand_in_world(scene)
back.matrix_world = H.bike_to_cam(H.HALT_PITCH) @ back_m
ls_ = H.stand_in_lights()
fl = H.preview_flame(H.pose_raised('fire'), (0, 0, H.GRIP_LEN['fire'] - 0.002))
pa = H.preview_arc(H.pose_raised('taser'), rungs)
H.lamp('FlameLamp', H.pose_raised('fire') @ Vector((0.0, -0.03, H.GRIP_LEN['fire'] + 0.03)), (1.0, 0.55, 0.3), 0.5, 0.02)
H.lamp('ArcLamp', H.pose_raised('taser') @ Vector((0, -0.03, 0.22)), (0.5, 0.65, 1.0), 0.25, 0.02)
cam = H.camera_at()
p = os.path.join(stills, NAME + '.png')
H.render(p, samples=48)
bloom(p)

# 2. on the bars, the same place
show('Bars')
set_pose('R', H.bike_to_cam(H.HALT_PITCH) @ H.pose_bars('fire'))
set_pose('L', H.bike_to_cam(H.HALT_PITCH) @ H.pose_bars('taser'))
fl.hide_render = pa.hide_render = True
p = os.path.join(stills, NAME + '-bars.png')
H.render(p, samples=32)
bloom(p)

# 3. halfway up: the swap's moment
show('Raised')
def lerp_pose(a, b, t):
    la, ra, _ = a.decompose()
    lb, rb, _ = b.decompose()
    return Matrix.Translation(la.lerp(lb, t)) @ ra.slerp(rb, t).to_matrix().to_4x4()
set_pose('R', lerp_pose(H.bike_to_cam(H.HALT_PITCH) @ H.pose_bars('fire'), H.pose_raised('fire'), 0.5))
set_pose('L', lerp_pose(H.bike_to_cam(H.HALT_PITCH) @ H.pose_bars('taser'), H.pose_raised('taser'), 0.5))
p = os.path.join(stills, NAME + '-mid.png')
H.render(p, samples=24)
bloom(p)

# 4. riding the ring: on the bars, cold light, its lens (fov 90, pitch 3), no room behind
for o in [back] + list(back.children_recursive):
    o.hide_render = True
clear_lights()
H.stand_in_world(scene, 'ring')
H.lamp('Sky', (0.0, 1.5, 2.5), (0.5, 0.65, 1.0), 40.0, 0.8)
H.lamp('Near', (0.0, -0.3, 0.8), (0.75, 0.82, 1.0), 2.0, 0.4)
place_bike(H.RING_PITCH)
show('Bars')
set_pose('R', cam_ring @ H.pose_bars('fire'))
set_pose('L', cam_ring @ H.pose_bars('taser'))
bpy.data.objects.remove(cam)
cam = H.camera_at(fov=90.0)
p = os.path.join(stills, NAME + '-ring.png')
H.render(p, samples=32)
bloom(p)

# 5. the strike: camera turned in, fov 76, the left hand raised, the bolt leaving the fork's mouth for the altar in the middle of the view (a preview of fx/arc-strike, not exported)
for o in bike + fire:
    o.hide_render = True
for o in meshes:
    o.hide_render = not o.name == 'ArmL_Raised'
fl.hide_render = True
set_pose('L', H.pose_raised('taser'))
pa.hide_render = False
pa.matrix_world = H.pose_raised('taser')
arc_o = H.pose_raised('taser') @ W_T(0, 0.45)
t0 = Vector((arc_o.x / arc_o.y, arc_o.z / arc_o.y))
t1 = Vector((0.02, 0.1))
d0, d1 = arc_o.y, 150.0
rng = np.random.default_rng(5)
bm = bmesh.new()
pts = []
N = 22
for i in range(N + 1):
    u = i / N
    d = 1.0 / ((1 - u) / d0 + u / d1)
    tt = t0.lerp(t1, u)
    j = 0.0 if i in (0, N) else 0.035 * (1.0 + 0.4 * rng.uniform(-1, 1))
    pts.append(Vector(((tt.x + rng.uniform(-1, 1) * j) * d, d, (tt.y + rng.uniform(-1, 1) * j) * d)))
H.tube(bm, pts, lambda u: 0.0028 / ((1 - u) / d0 + u / d1), sides=4, mat=0)
bolt = H.mesh_of('PreviewBolt', bm, [H.glow_material('Bolt', (0.5, 0.65, 1.0), 2.2)])
bolt_o = bpy.data.objects.new('PreviewBolt', bolt)
scene.collection.objects.link(bolt_o)
bpy.data.objects.remove(cam)
cam = H.camera_at(fov=76.0)
p = os.path.join(stills, NAME + '-strike.png')
H.render(p, samples=24)
bloom(p)

# ---- beside the image, full and at the pixel
ref = os.path.join(kit.ROOT_DIR, 'art', 'reference', 'concept-boss-armoury.webp')
tmp = os.path.join(kit.ROOT_DIR, 'art', 'out', '_boss_hands_ref.png')
tmp7 = os.path.join(kit.ROOT_DIR, 'art', 'out', '_boss_hands_ref7.png')
subprocess.run(['magick', ref, '-resize', '1280x720!', tmp], check=True)
subprocess.run(['magick', tmp, '-filter', 'point', '-sample', '182x102!', '-sample', '1274x714!', '-background', 'black', '-extent', '1280x720', tmp7], check=True)
H.sheet([tmp, os.path.join(stills, NAME + '.png'), tmp7, os.path.join(stills, NAME + '-px7.png')], os.path.join(stills, NAME + '-vs-image.png'), cols=2)
os.remove(tmp)
os.remove(tmp7)

# ---- the file: what's exported is the hands alone
for o in bpy.data.objects:
    if o not in keep:
        bpy.data.objects.remove(o)
for o in list(bpy.data.objects):
    if o.type == 'LIGHT' or o.type == 'CAMERA':
        bpy.data.objects.remove(o)
for side, which in (('R', 'fire'), ('L', 'taser')):
    set_pose(side, H.pose_raised(which))
for o in meshes:
    o.hide_render = False
path = A.export(NAME)
print(f'ASSET {NAME}: {total} tris, {os.path.getsize(path)} bytes -> {path}', flush=True)
H.export_lite(NAME, meshes)
