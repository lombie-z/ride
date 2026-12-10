"""What dome_rib, dome_web_15 and dome_oculus share: the vault's curve (the blockout's, so the three meet and meet the wall), a frame along it, and the painted light.

The site has no lamps, and vertex colours only multiply a dim hemisphere, so the dome's light is painted: each piece's whole surface is one emissive picture (kit.material's emit_tex),
laid out by where it is on the vault. u across, v from the wall (0) to the oculus (1).
"""
import math
import os
import sys

import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, '..')))
import road as R  # noqa: E402

A_, B_ = R.WALL_R, R.DOME_Z - R.SPRING_Z
WEB = 15.0 * R.DEG
TOP_R = R.OCULUS_R - 1.0     # where the vault stops, in under the oculus's ring


def dome_z(r):
    """The blockout's dome_prof: the vault's surface over radius r."""
    return R.SPRING_Z + B_ * math.sqrt(max(0.0, 1 - (r / A_) ** 2))


OCULUS_BASE = dome_z(R.OCULUS_R) - 1.0    # where the blockout puts dome_oculus

# A fine table of the curve, wall to oculus, by arc length.
_t = np.linspace(0.0, math.acos(TOP_R / A_), 1200)
_r, _z = A_ * np.cos(_t), R.SPRING_Z + B_ * np.sin(_t)
_arc = np.concatenate(([0.0], np.cumsum(np.hypot(np.diff(_r), np.diff(_z)))))
ARC = float(_arc[-1])


def inward(t):
    """Unit normal (radial, up) of the vault at ellipse angle t, facing into the room."""
    n = np.array([-math.cos(t) / A_, -math.sin(t) / B_])
    n /= np.linalg.norm(n)
    return float(n[0]), float(n[1])


def v_of_r(r):
    """How far up the vault radius r is, 0 at the wall, 1 at the top."""
    t = math.acos(min(1.0, r / A_))
    return float(np.interp(t, _t, _arc)) / ARC


def sample_r(v):
    """Radius and height for an array of v."""
    a = np.asarray(v) * ARC
    t = np.interp(a, _arc, _t)
    return A_ * np.cos(t), R.SPRING_Z + B_ * np.sin(t)


def rows(max_len=16.0, max_turn=10.0, r_min=TOP_R):
    """Stations along the curve, close where it turns (the haunch is tight: 21 m radius at the spring) and long on the flat. Each: (r, z, nr, nz, v)."""
    out = []
    last_i, last_t = 0, 0.0
    for i in range(len(_t)):
        if _r[i] < r_min:
            break
        if i == 0 or _arc[i] - _arc[last_i] >= max_len or math.degrees(_slope(_t[i]) - _slope(last_t)) >= max_turn:
            out.append(i)
            last_i, last_t = i, _t[i]
    t_end = math.acos(r_min / A_)
    res = []
    for i in out:
        n = inward(_t[i])
        res.append((float(_r[i]), float(_z[i]), n[0], n[1], float(_arc[i]) / ARC))
    if res[-1][0] - r_min > 1.0:
        n = inward(t_end)
        res.append((r_min, dome_z(r_min), n[0], n[1], v_of_r(r_min)))
    return res


def _slope(t):
    # The turn of the normal, in radians, so rows() can step by it.
    n = inward(t)
    return math.atan2(n[0], n[1]) * -1


def on_vault(r, phi, depth=0.0):
    """A point on the vault at radius r, angle phi, `depth` metres into the room."""
    t = math.acos(min(1.0, r / A_))
    nr, nz = inward(t)
    rr = r + nr * depth
    return Vector((rr * math.cos(phi), rr * math.sin(phi), dome_z(r) + nz * depth))


def strip(bm, frames, profile, mat=0, uv=None, uvl=None, close=False):
    """Skin a profile along frames. frames: [(point, side, into_room)]; profile(i) -> [(a, b)], a along side, b into the room. Faces turned away from the profile's middle.
    uv(i, k) -> (u, v) for each corner, if a layer's given."""
    rings = []
    for i, (p, side, into) in enumerate(frames):
        rings.append([bm.verts.new(p + side * a + into * b) for a, b in profile(i)])
    n = len(rings[0])
    faces = []
    for i in range(len(rings) - 1):
        a, b = rings[i], rings[i + 1]
        mid = sum((v.co for v in a), Vector()) / n
        for k in range(n if close else n - 1):
            j = (k + 1) % n
            f = bm.faces.new((a[k], a[j], b[j], b[k]))
            f.material_index = mat
            f.normal_update()
            if f.normal.dot(f.calc_center_median() - mid) < 0:
                f.normal_flip()
            faces.append((f, i, k))
            if uvl is not None and uv is not None:
                keys = {a[k]: (i, k), a[j]: (i, j), b[j]: (i + 1, j), b[k]: (i + 1, k)}
                for lp in f.loops:
                    lp[uvl].uv = uv(*keys[lp.vert])
    return faces


def fbm(n, cells, seed, octaves=3):
    from kit import vnoise
    return vnoise(n, cells, seed, octaves)


def pane_colour(rng_val, heat):
    """Stained glass in the dome's tiers, cold: deep blue low down, going to ice by the rose. rng_val and heat are arrays 0..1."""
    deep = np.array([0.07, 0.17, 0.56])
    mid = np.array([0.26, 0.47, 0.92])
    ice = np.array([0.70, 0.85, 1.00])
    k = np.clip(heat * 0.9 + (rng_val - 0.5) * 0.32, 0, 1)[..., None]
    c = deep * np.clip(1 - k * 2, 0, 1) + mid * (1 - np.abs(k * 2 - 1)) + ice * np.clip(k * 2 - 1, 0, 1)
    return c
