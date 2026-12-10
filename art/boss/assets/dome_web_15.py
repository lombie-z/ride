"""dome_web_15: 15 degrees of vault between two ribs, angle 0 up from +X: at its foot a pointed arch over a dim twin lancet, above that tiers of leaded glass, deep blue low down and ice by
the rose, as concept-boss-arena and -ride. Iron tiers, mullions and the arch stand off it. Origin on the ring's axis at z 0 (L1's deck); turned into place every 15 degrees."""
import math
import os
import sys

import bmesh
import numpy as np
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _bossmats as B  # noqa: E402
import _common as A  # noqa: E402
import _dome as D  # noqa: E402
import road as R  # noqa: E402

NAME = 'dome_web_15'
kit = A.begin()
B.mats(kit)

APEX_R = 168.0                                  # the arch's point
TIERS = (165.0, 112.0, 89.0, 66.0, 46.0)        # the iron tiers across the web, painted
STAND = (165.0, 112.0, 66.0)                    # the ones that also stand off it: at pixel 7 from across the ring more than this crawl
# Each band of glass, wall side first: (r_out, r_in, panes across, rows)
BANDS = ((D.A_, 165.0, 8, 7), (165.0, 112.0, 8, 4), (112.0, 89.0, 6, 2), (89.0, 66.0, 6, 2), (66.0, 46.0, 4, 2), (46.0, D.TOP_R, 2, 2))
IRON = np.array([0.15, 0.19, 0.27])


def arch_x(r, shrink=0.0):
    """Half the arch's width, as a share of the web's half-width (1 is the rib), at radius r: two-centred, its point at APEX_R."""
    t = np.clip((D.A_ - np.asarray(r, float)) / (D.A_ - APEX_R), 0, 1)
    h = 1.9
    rho = (1 + h * h) / 2
    return np.clip(np.sqrt(np.maximum(rho * rho - (h * t) ** 2, 0)) - (rho - 1), 0, 1) * (1 - shrink)


def tex_web():
    """The web's picture: u 0..15 degrees, v wall to oculus, all its light painted."""
    n = 512
    rng = np.random.default_rng(7)
    yy, xx = np.mgrid[0:n, 0:n]
    v = 1 - (yy + 0.5) / n
    xi = 2 * (xx + 0.5) / n - 1
    r, z = D.sample_r(v)
    hw = r * math.sin(D.WEB / 2)
    lat = xi * hw                                # metres off the web's middle
    arc = v * D.ARC
    heat = np.clip(1 - (r - D.TOP_R) / (D.A_ - D.TOP_R), 0, 1)
    glow = 0.14 + 0.36 * heat ** 1.1 + 0.45 * heat ** 5

    out = np.zeros((n, n, 3)) + np.array([0.012, 0.016, 0.026])
    table = rng.random((64, 64))
    table2 = rng.random((64, 64))
    for b, (ro, ri, cols, rws) in enumerate(BANDS):
        a0, a1 = D.v_of_r(ro) * D.ARC, D.v_of_r(ri) * D.ARC
        band = (arc >= a0) & (arc < a1)
        cx = (xi + 1) / 2 * cols
        cy = (arc - a0) / (a1 - a0) * rws
        ix, iy = np.floor(cx).astype(int), np.floor(cy).astype(int)
        # Distance to a pane's edge, in metres.
        fx = np.minimum(cx - ix, ix + 1 - cx) * (2 * hw / cols)
        fy = np.minimum(cy - iy, iy + 1 - cy) * ((a1 - a0) / rws)
        pane = band & (fx > 0.34) & (fy > 0.3)
        rv = table[(ix + b * 11) % 64, (iy + b * 5) % 64]
        rv2 = table2[(ix + b * 7) % 64, (iy + b * 13) % 64]
        col = D.pane_colour(rv, heat)
        # A few panes violet, a few dark or gone.
        col = np.where((rv2 > 0.9)[..., None], np.array([0.36, 0.24, 0.86]), col)
        lum = glow * (0.78 + 0.42 * rv) * np.where(rv2 > 0.03, 1.0, 0.4)
        out[pane] = (col * lum[..., None])[pane]
        out[band & ~pane] = IRON * 0.42
    # The arch: inside it, dark stone and a twin lancet; its line lit.
    ax = arch_x(r)
    ins = (np.abs(xi) < ax) & (r > APEX_R - 2)
    stone = np.array([0.018, 0.023, 0.034]) * (0.8 + 0.5 * D.fbm(n, 12, 41, 3))[..., None]
    out[ins] = stone[ins]
    for s in (-1, 1):
        # Each light of the pair: a lancet of its own, its point under the arch's.
        c = s * 0.34
        top = D.A_ - 0.76 * (D.A_ - APEX_R)
        t = np.clip((D.A_ - r) / (D.A_ - top), 0, 1)
        rho = 2.0
        wid = np.clip(np.sqrt(np.maximum(rho ** 2 - (1.73 * t) ** 2, 0)) - 1.0, 0, 1) * 0.22
        la = (np.abs(xi - c) < wid) & (r > top) & (v > 0.02)
        rowh = 5.2
        q = np.floor(arc / rowh).astype(int)
        qx = np.floor((xi - c + 1) * 8).astype(int)
        val = 0.55 + 0.75 * table[(qx + (s > 0) * 9) % 64, q % 64]
        lead = (np.abs((arc / rowh) % 1 - 0.5) > 0.44) | (np.abs(xi - c) < 0.012)
        col = D.pane_colour(table2[(qx + 3) % 64, q % 64], np.full_like(r, 0.28))
        pic = col * (val * 0.38 * (~lead))[..., None]
        out[la] = pic[la]
    # (Dark under the arch's own line and beside the ribs, where they shade it.)
    edge = 1 - np.abs(xi)
    out *= np.clip(0.35 + edge * hw / 3.0, 0, 1)[..., None]
    # The iron that stands off the web, in the picture so the geometry over it takes the same colour. Near the middle value: dark on the glass, pale on the stone.
    lit = IRON * np.ones((n, n, 1)) * 0.55     # (dark on the glass, the tiers; only the arch carries a lit line, as the images')
    x_line = np.abs(np.abs(xi) - ax) * hw
    arch_line = (x_line < 1.1) & (r > APEX_R - 1.0)
    out[arch_line] = IRON * 1.15
    inner = np.abs(np.abs(xi) - arch_x(r, 0.16)) * hw
    arch_in = (inner < 0.4) & (r > APEX_R + 8)
    out[arch_in] = IRON * 0.6
    for tr in TIERS:
        tier = np.abs(arc - D.v_of_r(tr) * D.ARC) < 1.05
        out[tier] = lit[tier]
    for k in MULLIONS:
        mul = (np.abs(xi - k[0]) * hw < 0.62) & (r < k[1]) & (r > k[2])
        out[mul] = lit[mul]
    return np.clip(out, 0, 1)


# (xi, from r, to r): the mullions standing off the glass.
MULLIONS = ()
kit.register_texture('dome_web', tex_web)
web = B.material('City5BossDomeWebPanel', base=(0.02, 0.025, 0.035), orm=(1.0, 0.65, 0.0), emission='dome_web', strength=1.0, vcol=False, spec=0.15)


def phi_of(xi):
    return (xi + 1) / 2 * D.WEB


def bar(bm, uvl, pts, w, d):
    """A bar standing off the vault along pts [(r, xi)], in a section of 3 faces, its UVs where it stands on the picture."""
    frames, uvs = [], []
    for i, (r, xi) in enumerate(pts):
        phi = phi_of(xi)
        a, b = pts[max(i - 1, 0)], pts[min(i + 1, len(pts) - 1)]
        pa, pb = D.on_vault(a[0], phi_of(a[1])), D.on_vault(b[0], phi_of(b[1]))
        t = (pb - pa).normalized()
        p = D.on_vault(r, phi)
        into = (D.on_vault(r, phi, 1.0) - p).normalized()
        side = t.cross(into).normalized()
        frames.append((p, side, into))
        uvs.append(((xi + 1) / 2, D.v_of_r(r)))
    prof = [(-w / 2, -0.2), (-w / 2, d * 0.7), (0.0, d), (w / 2, d * 0.7), (w / 2, -0.2)]

    def lay(i, k):
        return uvs[i]
    D.strip(bm, frames, lambda i: prof, 0, uv=lay, uvl=uvl)


def build(lod=1.0):
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new('UVMap')
    # The skin: rows on the curve, past the wall's face at the foot so no gap shows.
    st = D.rows(max_len=18.0 / lod, max_turn=11.0 / lod)
    cols = 3 if lod > 0.8 else 2
    grid = []
    for i in range(-1, len(st)):
        if i < 0:
            r, z, v = D.A_ + 5.0, R.SPRING_Z - 2.5, 0.0
        else:
            r, z, _nr, _nz, v = st[i]
        grid.append([(bm.verts.new((r * math.cos(c / cols * D.WEB), r * math.sin(c / cols * D.WEB), z)), (c / cols, v)) for c in range(cols + 1)])
    for a, b in zip(grid, grid[1:]):
        for c in range(cols):
            f = bm.faces.new((a[c][0], a[c + 1][0], b[c + 1][0], b[c][0]))
            f.material_index = 0
            f.normal_update()
            if f.normal.dot(Vector((0, 0, -1)) + Vector((-f.calc_center_median().x, -f.calc_center_median().y, 0)).normalized()) < 0:
                f.normal_flip()
            uvm = {a[c][0]: a[c][1], a[c + 1][0]: a[c + 1][1], b[c + 1][0]: b[c + 1][1], b[c][0]: b[c][1]}
            for lp in f.loops:
                lp[uvl].uv = uvm[lp.vert]
    # The arch, each side, foot at the rib to its point.
    n_arch = 9 if lod > 0.8 else 6
    for s in (-1, 1):
        ts = np.linspace(0, 1, n_arch) ** 0.85
        pts = []
        for t in ts:
            r = D.A_ - 1.0 - (D.A_ - 1.0 - APEX_R) * t
            pts.append((r, s * float(arch_x(r))))
        bar(bm, uvl, pts, 2.4, 3.2)
    # The tiers.
    seg = 3 if lod > 0.8 else 2
    deps = (2.4, 1.9, 1.3)
    for tr, dp in zip(STAND, deps):
        bar(bm, uvl, [(tr, -1 + 2 * i / seg) for i in range(seg + 1)], max(0.9, 2.1 * tr / 165.0), dp)
    # The mullions.
    for xi, r0, r1 in MULLIONS:
        if lod <= 0.8 and xi != 0.0:
            continue
        rs = np.linspace(r0, r1, 6 if lod > 0.8 else 4)
        bar(bm, uvl, [(float(r), xi) for r in rs], 1.2, 1.2)
    return kit.mesh_from(NAME, bm, [web], recalc=False)


me = build(1.0)
A.obj(me)
A.finish(kit, NAME, budget=1500, eye=(125.0, -130.0, 80.0), look_at=(135.0, 18.0, 165.0), fov=70.0, ambient=(0.016, 0.026, 0.055))
for o in list(A._meshes()):
    A.bpy.data.objects.remove(o)
lite = build(0.6)
A.obj(lite)
print(f'ASSET {NAME}.lite: {kit.tris(lite)} tris (full {kit.tris(me)})')
A.export(NAME + '.lite')
