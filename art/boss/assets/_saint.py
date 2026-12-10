"""The hooded saint for wall_bay_statue: her shape. A scan of the Pudicitia (SMK KAS199, CC0: art/boss/LICENSES.md) from the shoulders down and her face, under a hood and mantle
made here, her raised arm hidden, clasped hands and sleeves added, a helix in her hands.

All in the bay's flat frame (art/boss/assets/_wall.py): x into the wall from its face, y along it (+ is the rider's left looking at it), z up from L3's top.
_saint_make.py runs it once and keeps the result in _saint_low.npz with its baked maps; wall_bay_statue.py only reads that, plus helix() and halo() here.
"""
import math

import numpy as np

D0 = 6.0                    # the scan's body centre, in from the wall's face
SX, SY, SZ = 0.31, 0.30, 0.351   # scan units to metres: a little slimmer than she is, so tall
Z0 = 2.5                    # the plinth's top
PROUD = -2.5                # all of her comes this far forward when placed: she stands out past the piers, as the images have her, or the piers hide her from the lane
CUT = 104.0                 # scan z: what's kept of the body, under the mantle from here up
HX, HY, HZ = 19.5, 19.0, 107.0   # scan: the neck, the head's pivot
HEAD_S = 0.345
HEAD_AT = (7.25, 0.05, 39.2)  # where the neck goes
HEAD_TILT = math.radians(13)
HEAD_YAW = math.radians(-19)   # (she looks to the rider's right as scanned; brought to the front)

# Crown to the hem's top: z, half width, half depth, centre x, half-angle of the opening at the front (degrees).
TAB = np.array([
    (48.0, 0.15, 0.2, 8.9, 0.0),
    (47.6, 1.05, 1.4, 8.4, 0.0),
    (46.9, 2.2, 2.85, 7.5, 0.0),
    (46.5, 2.7, 3.5, 7.15, 9.0),
    (45.9, 3.0, 3.95, 6.9, 18.0),
    (45.0, 3.2, 4.25, 6.85, 29.0),
    (43.5, 3.35, 4.45, 6.85, 45.0),
    (42.0, 3.45, 4.5, 6.9, 47.0),
    (40.6, 3.7, 4.55, 6.95, 43.0),
    (39.6, 4.4, 4.7, 7.0, 31.0),
    (38.7, 5.6, 5.05, 7.0, 19.0),
    (37.6, 6.6, 5.4, 6.95, 11.0),
    (36.0, 7.0, 5.7, 6.9, 7.0),
    (33.0, 7.2, 5.85, 6.8, 6.0),
    (31.0, 7.25, 5.95, 6.8, 12.0),
    (28.0, 7.25, 6.0, 6.8, 30.0),
    (24.0, 7.2, 6.0, 6.8, 52.0),
    (20.0, 7.1, 6.0, 6.8, 72.0),
    (15.0, 7.0, 6.0, 6.8, 90.0),
])
_z = TAB[::-1, 0]


def tab(z):
    return [np.interp(z, _z, TAB[::-1, k]) for k in (1, 2, 3, 4)]


def scan_to_flat(v):
    """Scan (x, y, z) to the flat frame: she faces -y in the scan, -x here."""
    out = np.empty_like(v, dtype=np.float64)
    out[:, 0] = D0 + (v[:, 1] - 17.0) * SY
    s = -(v[:, 0] - 20.3) * SX
    # Her hem's far corner runs out wide at the foot: brought in under the 14.
    a = np.abs(s)
    s = np.sign(s) * np.where(a > 6.9, 6.9 + (a - 6.9) * 0.25, a)
    out[:, 1] = s
    out[:, 2] = Z0 + v[:, 2] * SZ
    return out


def head_to_flat(v):
    """The face's patch, turned and tipped into the hood."""
    p = (v - np.array([HX, HY, HZ])) * HEAD_S
    x, y, z = p[:, 1].copy(), -p[:, 0].copy(), p[:, 2].copy()
    c, s = math.cos(HEAD_YAW), math.sin(HEAD_YAW)
    x, y = c * x - s * y, s * x + c * y
    c, s = math.cos(HEAD_TILT), math.sin(HEAD_TILT)
    x, z = c * x + s * z * -1.0, s * x * 1.0 + c * z
    return np.stack((x + HEAD_AT[0], y + HEAD_AT[1], z + HEAD_AT[2]), axis=1)


def smooth(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def folds(th, z, fine):
    """How far the cloth stands out at angle th and height z: long folds hanging from the shoulders, drifting a little as they fall."""
    drift = (37.0 - z) * 0.035
    th = th + 0.22 * np.sin(3.0 * th + 1.0) + 0.1 * np.sin(5.0 * th + z * 0.1)   # (so they don't come at even spacings)
    f = 0.62 * (0.5 + 0.5 * np.sin(7.0 * th + 0.8 + drift * 2.0)) ** 1.6
    f += 0.34 * (0.5 + 0.5 * np.sin(13.0 * th + 2.1 - drift * 3.0)) ** 1.5
    f += 0.14 * (0.5 + 0.5 * np.sin(23.0 * th + 4.4 + drift * 4.0))
    if fine:
        f += 0.05 * np.sin(41.0 * th + 1.7 + 3.0 * np.sin(5.0 * th + z * 0.13) + np.sin(z * 0.9) * 1.4)
    return f


def mantle_grid(cols, rows_up, rows_low, fine=False):
    """The hood and mantle as a grid: (rows, cols, xyz). Column 0 and the last are the front's two edges; u runs round the back."""
    t = np.linspace(0.0, 1.0, cols + 1)
    us = 0.5 - 0.5 * np.cos(np.pi * t)    # close together at the front, wide round the back
    w = np.minimum(us, 1 - us) * 2
    hem = np.interp(w, [0.0, 0.1, 0.3, 0.55, 1.0], [15.5, 14.2, 19.5, 27.0, 29.0])
    # Rows: even by surface round the hood, more at the shoulder.
    up = np.concatenate((np.linspace(48.0, 46.9, 4)[:-1], np.linspace(46.9, 37.6, rows_up)))
    out = []
    for z in up:
        out.append(np.full(cols + 1, z))
    for v in np.linspace(0, 1, rows_low + 1)[1:]:
        out.append(37.6 + (hem - 37.6) * v ** 1.1)
    Z = np.array(out)
    P = np.empty((*Z.shape, 3))
    Axis = np.empty((*Z.shape, 3))
    for i in range(Z.shape[0]):
        for j in range(Z.shape[1]):
            z = Z[i, j]
            a, b, dc, g = tab(z)
            g = math.radians(g)
            th = g + (2 * math.pi - 2 * g) * us[j]
            lo = smooth(40.0, 33.0, z)
            amp = 0.12 + 0.95 * lo + 0.45 * smooth(26.0, 15.0, z)
            f = folds(th, z, fine) * amp
            # The cowl: a sag or two round the neck, front and sides.
            cowl = 0.3 * math.sin((z - 37.2) * 2.3) * smooth(36.5, 38.2, z) * (1 - smooth(40.6, 42.0, z))
            # The wings of the sleeves pull in a little at their points.
            pinch = 1 - 0.1 * smooth(22.0, 14.5, z)
            r = 1.0 + (f + cowl) / max(min(a, b), 0.6) if z < 46.5 else 1.0
            P[i, j] = (dc - b * r * math.cos(th), a * r * pinch * math.sin(th), z)
            Axis[i, j] = (dc, 0.0, z)
    return P, Axis, us


def tube(pts, radii, n=6, flat=1.0):
    """Rings round a path: list of rings of points, faces between them, closed ends. Returns (verts, faces)."""
    pts = np.array(pts, float)
    V, F = [], []
    up = np.array([0.0, 0.0, 1.0])
    for i, p in enumerate(pts):
        t = pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]
        t /= np.linalg.norm(t)
        s = np.cross(t, up)
        if np.linalg.norm(s) < 1e-3:
            s = np.cross(t, np.array([1.0, 0.0, 0.0]))
        s /= np.linalg.norm(s)
        u = np.cross(s, t)
        for k in range(n):
            a = 2 * math.pi * k / n
            V.append(p + s * math.cos(a) * radii[i] + u * math.sin(a) * radii[i] * flat)
    for i in range(len(pts) - 1):
        for k in range(n):
            j = (k + 1) % n
            F.append((i * n + k, i * n + j, (i + 1) * n + j, (i + 1) * n + k))
    F.append(tuple(reversed(range(n))))
    F.append(tuple((len(pts) - 1) * n + k for k in range(n)))
    return V, F


def arms(fine=False):
    """Sleeves coming in to the chest, and the clasped hands. (verts, faces) lists, in pieces."""
    parts = []
    n_sleeve, n_finger = (12, 10) if fine else (8, 5)
    C = (-0.1, 0.0, 32.3)
    for side in (1, -1):
        s = side
        parts.append(tube([(3.0, s * 6.9, 27.6), (2.1, s * 5.6, 29.0), (1.3, s * 4.0, 30.3), (0.7, s * 2.6, 31.2), (0.45, s * 2.05, 31.55), (0.72, s * 1.72, 31.72), (0.82, s * 1.65, 31.8)],
                          [1.55, 1.75, 1.6, 1.32, 1.28, 1.0, 0.3], n_sleeve))
        # Wrist and the back of the hand.
        parts.append(tube([(0.6, s * 1.95, 31.7), (0.25, s * 1.35, 32.0), (C[0] - 0.42, s * 0.72, C[2] + 0.15), (C[0] - 0.7, s * 0.42, C[2] + 0.1)], [0.6, 0.72, 0.82, 0.55], n_sleeve - 2, flat=0.95))
        # Four fingers across, laced with the other hand's, and a thumb over the top.
        for k in range(4):
            z = C[2] + 0.56 - k * 0.37 + (0.18 if s > 0 else 0.0)
            parts.append(tube([(C[0] - 0.72, s * 0.52, z), (C[0] - 1.0, s * 0.02, z + 0.02), (C[0] - 0.9, -s * 0.52, z - 0.03), (C[0] - 0.42, -s * 0.8, z - 0.08)], [0.24, 0.215, 0.19, 0.14], n_finger))
        parts.append(tube([(C[0] - 0.1, s * 1.05, C[2] + 0.72), (C[0] - 0.68, s * 0.5, C[2] + 0.98), (C[0] - 0.9, s * 0.02, C[2] + 0.95)], [0.3, 0.25, 0.19], n_finger))
    return parts


def helix_lines(turns=2.3, z_top=31.0, z_bot=13.2, cx=-0.35, rs=2.15, rd=1.35, steps=64):
    """Her helix: two strands' points, and the rungs' ends. Narrows at each end, into her hands above."""
    t = np.linspace(0.0, 1.0, steps + 1)
    env = (np.sin(np.pi * np.clip(t, 0, 1)) ** 0.42) * 0.96 + 0.04
    a = 2 * math.pi * turns * t + 0.5
    z = z_top + (z_bot - z_top) * t
    s0 = np.stack((cx - np.sin(a) * rd * env, np.cos(a) * rs * env, z), axis=1)
    s1 = np.stack((cx + np.sin(a) * rd * env, -np.cos(a) * rs * env, z), axis=1)
    rungs = []
    every = max(1, steps // 15)
    for i in range(every, steps - every + 1, every):
        rungs.append((s0[i], s1[i]))
    return s0, s1, rungs


def halo_at():
    """The halo's centre and radius, behind the hood: -ride's."""
    return (11.6, 0.0, 43.6), 5.4
