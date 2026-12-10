"""dome_oculus: the rose window and its ring, the arc light's source, as concept-boss-arena's top: twelve lancets round a white hub, twelve roundels round those, a heavy dark collar the
ribs die into, and the shaft of light falling from it past the spire. Origin at its centre, at the base of the collar (z 188.49 over L1's deck, where the blockout puts it); it looks down -Z.
Two objects: dome_oculus (window and ring), dome_oculus_shaft (the light, see-through, not writing depth)."""
import math
import os
import sys

import bmesh
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _bossmats as B  # noqa: E402
import _common as A  # noqa: E402
import _dome as D  # noqa: E402

NAME = 'dome_oculus'
kit = A.begin()
B.mats(kit)

GLASS_R = 24.6
GLASS_Z = 2.7


def tex_rose():
    """The rose, 1024: 12-fold, drawn from the middle out. Blue, ice and white, a little violet, as the windows. Past white on the site, so bloom has something to take."""
    n = 1024
    rng = np.random.default_rng(11)
    yy, xx = np.mgrid[0:n, 0:n]
    x = ((xx + 0.5) / n - 0.5) * 2
    y = (0.5 - (yy + 0.5) / n) * 2
    rho = np.hypot(x, y)
    th = np.arctan2(y, x) % (2 * math.pi)
    fold = 12
    sec = math.pi * 2 / fold
    k = np.floor(th / sec).astype(int) % fold
    a = th - (k + 0.5) * sec                # off the sector's middle, radians
    m = GLASS_R                             # metres per unit of rho
    LEAD = np.array([0.006, 0.008, 0.014])
    BLUE = np.array([0.08, 0.20, 0.78])
    DEEP = np.array([0.035, 0.08, 0.42])
    MID = np.array([0.22, 0.46, 1.0])
    ICE = np.array([0.70, 0.87, 1.0])
    WHITE = np.array([1.0, 1.0, 1.0])
    VIOLET = np.array([0.40, 0.24, 0.92])
    out = np.zeros((n, n, 3)) + DEEP * 0.6
    xs = rho * np.sin(a) * m                # metres across the sector
    rs = rho * np.cos(a)                    # along it, in rho

    # Spandrels between things: small panes, deep.
    jit = rng.random(64)
    tile = jit[(np.floor(rho * 26).astype(int) * 7 + np.floor(th * 40).astype(int)) % 64]
    out = DEEP * (0.7 + 1.1 * tile)[..., None] + VIOLET * (0.35 * (tile > 0.8))[..., None]

    # The inner band: twelve lancets, points outward.
    r0, r1 = 0.15, 0.49
    t = np.clip((rs - r0) / (r1 - r0), 0, 1)
    half = (0.5 * sec) * (r0 + (r1 - r0) * 0.45) * m * 0.92
    rho_a = 1.6
    wid = (np.sqrt(np.maximum(rho_a ** 2 - (1.25 * t) ** 2, 0)) - (rho_a - 1)) * half
    lan = (np.abs(xs) < np.maximum(wid, 0)) & (rs > r0) & (rs < r1)
    alt = (k % 2 == 0)
    col = np.where(alt[..., None], ICE, MID)
    grad = (1.15 - 0.55 * t)[..., None]
    out[lan] = (col * grad)[lan]
    # Each lancet's own bits: a white heart low down, cross-leads.
    heart = lan & (t < 0.4) & (np.abs(xs) < wid * 0.5)
    out[heart] = WHITE
    for tt in (0.4, 0.68):
        out[lan & (np.abs(t - tt) < 0.012)] = LEAD
    out[lan & (np.abs(xs) < 0.14) & (t > 0.4)] = LEAD
    out[(np.abs(np.abs(xs) - np.maximum(wid, 0)) < 0.2) & (rs > r0) & (rs < r1 + 0.012)] = LEAD

    # The outer band: twelve roundels, each a quatrefoil.
    cr = 0.715
    rad = cr * math.sin(sec / 2) * 0.96
    dx, dy = rho * np.sin(a), rs - cr
    d = np.hypot(dx, dy)
    ang = np.arctan2(dy, dx)
    rnd = d < rad
    out[rnd] = (MID * (0.9 + 0.3 * np.cos(ang * 8)[..., None]))[rnd]
    out[rnd & (k % 2 == 1)] = BLUE * 1.1
    foil = d < rad * (0.52 + 0.2 * np.abs(np.cos(ang * 2)))
    out[foil] = ICE
    out[d < rad * 0.28] = WHITE
    out[np.abs(d - rad) < 0.012] = LEAD
    out[rnd & (np.abs(d - rad * (0.52 + 0.2 * np.abs(np.cos(ang * 2)))) < 0.008)] = LEAD
    # Between roundels, out at the rim: a small white trefoil.
    tx = rho * np.sin(np.abs(a) - sec / 2)
    tre = np.hypot(tx, rho * np.cos(np.abs(a) - sec / 2) - 0.88) < 0.038
    out[tre] = ICE

    # The rim: thirty-six cells.
    rim = (rho > 0.935)
    cell = np.floor(th / (2 * math.pi / 36)).astype(int)
    out[rim] = np.where((cell % 3 == 0)[..., None], ICE, BLUE * 1.2)[rim]
    out[rim & (np.abs((th / (2 * math.pi / 36)) % 1 - 0.5) > 0.42)] = LEAD
    # The hub.
    hub = rho < 0.135
    out[hub] = WHITE
    out[hub & (np.abs(np.cos(th * 3)) < 0.14) & (rho > 0.03)] = ICE * 0.85
    # Rings of lead, and the spokes (the tracery stands over these).
    for rr, w in ((0.15, 0.012), (0.5, 0.014), (0.93, 0.014)):
        out[np.abs(rho - rr) < w] = LEAD
    out[(np.abs(xs) < 0.28) & (np.abs(a) > sec * 0.46) & (rho > 0.15)] = LEAD
    # Falling off a little to the rim: the middle's the source.
    out *= (1.12 - 0.42 * rho ** 1.5)[..., None]
    out[rho > 1.0] = LEAD
    return np.clip(out, 0, 1)


def tex_shaft():
    """256 x 512, two beams side by side, to keep the planes from matching: soft across, streaked along (the streaks run to the rose since the cards widen as they fall), fading down."""
    h, w = 512, 256
    out = np.ones((h, w, 4))
    out[..., 0], out[..., 1], out[..., 2] = 0.72, 0.84, 1.0
    vv = np.arange(h)[:, None] / (h - 1)    # 0 at the rose
    for b, seed in ((0, 61), (1, 62)):
        cw = w // 2
        u = (np.arange(cw)[None, :] + 0.5) / cw * 2 - 1
        across = np.exp(-(np.abs(u) / 0.58) ** 2) * (1 - np.abs(u)) ** 0.3
        rng = np.random.default_rng(seed)
        pts = rng.random(40)
        streak = np.interp((u[0] + 1) / 2 * 39, np.arange(40), pts)
        streak2 = np.interp((u[0] + 1) / 2 * 15, np.arange(16), rng.random(16))
        s = (0.22 + 1.1 * streak ** 2.2 + 0.4 * streak2 ** 2)[None, :]
        down = np.clip(1 - vv, 0, 1) ** 2.0
        start = np.clip(vv / 0.10, 0, 1)          # (out from under the rose, not over it)
        a = across * s * down * start * 0.38
        out[:, b * cw:(b + 1) * cw, 3] = np.clip(a, 0, 1)
    return out


kit.register_texture('dome_rose', tex_rose)
kit.register_texture('dome_shaft', tex_shaft, jpeg=False)
glass = kit.material('City5BossOculusRosePanel', (0.2, 0.25, 0.4), 0.3, 0.0, vcol=False, tex='dome_rose', emission=(1, 1, 1), strength=1.45, emit_tex=True, spec=0.3)
iron = kit.material('City5BossOculusIron', (0.02, 0.022, 0.03), 0.45, 0.2, vcol=False, emission=(0.05, 0.07, 0.115), strength=1.0)
reveal = kit.material('City5BossOculusReveal', (0.2, 0.25, 0.35), 0.45, 0.0, vcol=False, emission=(0.42, 0.56, 0.86), strength=1.0)
collar = kit.material('City5BossOculusCollar', (0.03, 0.033, 0.042), 0.45, 0.2, vcol=False, emission=(0.05, 0.065, 0.1), strength=1.0)
shaft = kit.material('City5BossOculusShaftMist', (0.72, 0.84, 1.0), 1.0, vcol=False, tex='dome_shaft', alpha_tex=True, emission=(1, 1, 1), strength=1.0, emit_tex=True, spec=0.0)


def ring_bar(bm, r, z_top, w, d, seg, mat=1):
    """A round bar of tracery, hanging d under the glass."""
    prof = [(r - w / 2, z_top), (r - w / 2, z_top - d * 0.7), (r, z_top - d), (r + w / 2, z_top - d * 0.7), (r + w / 2, z_top)]
    rings = [[bm.verts.new((rr * math.cos(i / seg * 2 * math.pi), rr * math.sin(i / seg * 2 * math.pi), z)) for rr, z in prof] for i in range(seg)]
    for i in range(seg):
        a, b = rings[i], rings[(i + 1) % seg]
        for k in range(len(prof) - 1):
            f = bm.faces.new((a[k], a[k + 1], b[k + 1], b[k]))
            f.material_index = mat
            f.normal_update()
            if f.normal.z > 0.0:
                f.normal_flip()


def path_bar(bm, pts, z_top, w, d, mat=1, closed=False):
    """Tracery along a line in the glass's plane, hanging d under it."""
    side_up = Vector((0, 0, -1))
    n = len(pts)
    frames = []
    for i, p in enumerate(pts):
        if closed:
            t = (pts[(i + 1) % n] - pts[(i - 1) % n]).normalized()
        else:
            t = (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized()
        s = t.cross(side_up).normalized()
        frames.append((Vector((p.x, p.y, z_top)), s, side_up))
    if closed:
        frames.append(frames[0])
    prof = [(-w / 2, 0.0), (-w / 2, d * 0.7), (0.0, d), (w / 2, d * 0.7), (w / 2, 0.0)]
    D.strip(bm, frames, lambda i: prof, mat)


def build(lod=1.0):
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new('UVMap')
    seg = 72 if lod > 0.8 else 40
    # The rose.
    kit.lathe(bm, [(0.02, GLASS_Z), (11.0, GLASS_Z), (GLASS_R + 0.3, GLASS_Z)], seg=seg, cap_top=False, cap_bottom=False, mat=0)
    for f in bm.faces:
        if f.material_index == 0:
            f.normal_update()
            if f.normal.z > 0:
                f.normal_flip()
            for lp in f.loops:
                c = lp.vert.co
                lp[uvl].uv = (0.5 + c.x / (2 * GLASS_R), 0.5 + c.y / (2 * GLASS_R))
    # The ring: collar under the vault's end, stepping in to a lit reveal at the glass.
    outer = [(33.5, 1.0), (32.6, 0.45), (31.0, 0.0), (28.0, 0.0), (27.0, 0.75)]
    inner = [(27.0, 0.75), (25.7, 0.85), (25.0, 2.1), (24.5, GLASS_Z + 0.05)]
    kit.lathe(bm, outer, seg=seg, cap_top=False, cap_bottom=False, mat=2)
    kit.lathe(bm, inner, seg=seg, cap_top=False, cap_bottom=False, mat=3)
    for f in bm.faces:
        if f.material_index in (2, 3):
            f.normal_update()
            if f.normal.dot(Vector((-f.calc_center_median().x, -f.calc_center_median().y, -8.0)).normalized()) < 0:
                f.normal_flip()
    # Keystones, where the ribs die into it.
    for i in range(24 if lod > 0.8 else 0):
        a = i * 15 * D.R.DEG
        kit.add_box(bm, (32.0 * math.cos(a), 32.0 * math.sin(a), 0.3), (5.0, 2.6, 1.0), 2, rot=Matrix.Rotation(a, 3, 'Z'))
    # Tracery: hanging under the glass, not so deep it hides it from the road's low look.
    zt = GLASS_Z
    fold = 12
    ring_bar(bm, 0.15 * GLASS_R, zt, 0.75, 0.8, 24 if lod > 0.8 else 16)
    ring_bar(bm, 0.5 * GLASS_R, zt, 1.0, 1.0, seg)
    ring_bar(bm, 0.93 * GLASS_R, zt, 1.0, 1.0, seg)
    for i in range(fold):
        a = i * 2 * math.pi / fold
        d = Vector((math.cos(a), math.sin(a), 0))
        path_bar(bm, [d * (0.15 * GLASS_R), d * (0.93 * GLASS_R)], zt, 0.75, 0.9)
        # The roundel over each sector.
        mid = a + math.pi / fold
        c = Vector((math.cos(mid), math.sin(mid), 0)) * (0.715 * GLASS_R)
        rad = 0.715 * GLASS_R * math.sin(math.pi / fold) * 0.96
        nr = 14 if lod > 0.8 else 8
        pts = [c + Vector((math.cos(j / nr * 2 * math.pi), math.sin(j / nr * 2 * math.pi), 0)) * rad for j in range(nr)]
        path_bar(bm, pts, zt, 0.55, 0.65, closed=True)
    return kit.mesh_from(NAME, bm, [glass, iron, collar, reveal], recalc=False)


def build_shaft(lod=1.0):
    """Crossed planes through the axis: from anywhere round the ring a few of them face you, adding up to a beam with rays in it. It falls past the spire to about L2's height."""
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new('UVMap')
    planes = []
    # (half width at the rose, half width at the foot, how far down, which beam)
    nw = 7 if lod > 0.8 else 5
    for i in range(nw):
        planes.append((i * math.pi / nw, 16.0, 62.0, 172.0, i % 2, (-1) ** i * 7.0))
    nc = 4 if lod > 0.8 else 3
    for i in range(nc):
        planes.append(((i + 0.5) * math.pi / nc, 9.0, 26.0, 150.0, (i + 1) % 2, (-1) ** i * 3.5))
    nrows, cols = (5, 4) if lod > 0.8 else (4, 2)    # (enough that the rays run straight: a card's a trapezoid, and its two triangles bend them)
    # (Each plane just off the axis, pinwheeled, or they'd all add up to a hard line down the middle.)
    for ang, w0, w1, drop, beam, off in planes:
        ca, sa = math.cos(ang), math.sin(ang)
        ox, oy = -sa * off, ca * off
        grid = []
        for j in range(nrows + 1):
            t = j / nrows
            hw = w0 + (w1 - w0) * t
            z = GLASS_Z - 0.3 - drop * t
            grid.append([bm.verts.new((ox + ca * hw * (2 * c / cols - 1), oy + sa * hw * (2 * c / cols - 1), z)) for c in range(cols + 1)])
        for j in range(nrows):
            for c in range(cols):
                f = bm.faces.new((grid[j][c], grid[j][c + 1], grid[j + 1][c + 1], grid[j + 1][c]))
                f.material_index = 0
                uvm = {grid[j][c]: (c, j), grid[j][c + 1]: (c + 1, j), grid[j + 1][c + 1]: (c + 1, j + 1), grid[j + 1][c]: (c, j + 1)}
                for lp in f.loops:
                    cc, jj = uvm[lp.vert]
                    lp[uvl].uv = ((beam + cc / cols) / 2, 1 - jj / nrows)
    return kit.mesh_from(NAME + '_shaft', bm, [shaft], recalc=False)


me, sh = build(1.0), build_shaft(1.0)
A.obj(me)
A.obj(sh)
A.finish(kit, NAME, budget=8000, eye=(-70.0, -40.0, -55.0), look_at=(0.0, 0.0, -14.0), fov=60.0, ambient=(0.016, 0.026, 0.055))
print('window', kit.tris(me), 'shaft', kit.tris(sh))
for o in list(A._meshes()):
    A.bpy.data.objects.remove(o)
lite, shl = build(0.6), build_shaft(0.6)
A.obj(lite)
A.obj(shl)
print(f'ASSET {NAME}.lite: {kit.tris(lite) + kit.tris(shl)} tris (full {kit.tris(me) + kit.tris(sh)})')
A.export(NAME + '.lite')
