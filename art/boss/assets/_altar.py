"""The altar group's shapes, shared by its rows (altar_base, altar_body, altar_helix, altar_spire, gantry_wide, gantry_thin, pit_floor): a thin script each, this does the work.

Why they share: the tower's stone is lit by its own glass, so its light's baked with Cycles across all of it at once (_altar_bake.py) into one emissive map per row, and each
row must rebuild exactly the geometry and UVs that bake saw. Change a shape here, run _altar_bake.py, then the rows.

Frame: ring-local, z 0 on L1's deck, axis at the origin; the numbers below are the ones traced off concept-boss-arena and concept-boss-ride at the fixed sizes (ASSETS.md).

    blender --background --factory-startup --python art/boss/assets/_altar_bake.py        the lightmaps -> art/boss/tex/altar_*_light.jpg
    blender --background --factory-startup --python art/boss/assets/altar_body.py         one row: <name>.glb, <name>.lite.glb, stills
    ALTAR_HELIX=green ...                                                                 the image's green on the helix
"""
import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import _bossmats as B  # noqa: E402
import _common as A  # noqa: E402

FLOOR_Z = -40.0
TOP = 160.0
BASE_R = 48.0
BODY_R = 22.0
HELIX_R = 27.0
GANTRY_R0, GANTRY_R1 = 122.0, 46.0
ROAD_W = 11.8
HELIX_GREEN = os.environ.get('ALTAR_HELIX') == 'green'
HELIX_LITE_STEP = 13.0
LITE = False       # The phone's copy: the same outline, built with fewer sides and no small tracery (its own UVs, its own 512 bake).


def use_lite():
    global LITE
    LITE = True


# --- Small shapes ------------------------------------------------------------------------------------------------------------------------------------------
def rad(d):
    return math.radians(d)


def pol(r, deg, z=0.0):
    a = rad(deg)
    return Vector((r * math.cos(a), r * math.sin(a), z))


def plane(deg, apo):
    """A vertical plane facing out at `deg`: f(u, v, n) is u across it (anticlockwise), v up, n out from it. `apo` is its distance from the axis, or a function of v (a battered wall)."""
    a = rad(deg)
    rx, ry, tx, ty = math.cos(a), math.sin(a), -math.sin(a), math.cos(a)

    def f(u, v, n=0.0):
        d = (apo(v) if callable(apo) else apo) + n
        return Vector((rx * d + tx * u, ry * d + ty * u, v))
    return f


def lath(bm, prof, seg=8, x=0.0, y=0.0, phase=0.0, mat=0, cap_top=True, cap_bottom=True):
    rings = []
    for r, z in prof:
        rings.append([bm.verts.new((x + r * math.cos(phase + 2 * math.pi * i / seg), y + r * math.sin(phase + 2 * math.pi * i / seg), z)) for i in range(seg)])
    for p, q in zip(rings, rings[1:]):
        for i in range(seg):
            j = (i + 1) % seg
            bm.faces.new((p[i], p[j], q[j], q[i])).material_index = mat
    if cap_bottom and prof[0][0] > 1e-3:
        bm.faces.new(list(reversed(rings[0]))).material_index = mat
    if cap_top and prof[-1][0] > 1e-3:
        bm.faces.new(rings[-1]).material_index = mat
    return rings


def octa(bm, prof, phase_deg=22.5, mat=0, **kw):
    """A lathe with eight sides whose flats face 0, 45, ...: prof is (apothem, z)."""
    k = 1 / math.cos(rad(22.5))
    return lath(bm, [(a * k, z) for a, z in prof], 8, phase=rad(phase_deg), mat=mat, **kw)


def box(bm, f, u0, u1, v0, v1, n0, n1, mat=0):
    """A box in a plane's frame."""
    vs = [bm.verts.new(f(u, v, n)) for u, v, n in ((u0, v0, n0), (u1, v0, n0), (u1, v1, n0), (u0, v1, n0), (u0, v0, n1), (u1, v0, n1), (u1, v1, n1), (u0, v1, n1))]
    for ids in ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
        bm.faces.new([vs[i] for i in ids]).material_index = mat


def arch(a, z0, zs, H, n=5):
    """A pointed arch's outline, (u, v), from the bottom left up over the apex to the bottom right: half-width a, springing at zs, apex H above it."""
    if LITE:
        n = max(2, (n + 1) // 2)
    c = (H * H - a * a) / (2 * a)
    R_ = a + c
    phi = math.atan2(H, c)
    right = [(-c + R_ * math.cos(phi * i / n), zs + R_ * math.sin(phi * i / n)) for i in range(n + 1)]
    return [(-a, z0)] + [(-x, z) for x, z in right] + list(reversed(right))[1:] + [(a, z0)]


def ribbon(bm, pts, w, d, f, mat=0, n0=0.0, caps=True):
    """A bar of width w and depth d following a polyline (u, v) in a plane, its corners mitred: arches, mullions."""
    pts = [Vector(p) for p in pts]
    rings = []
    for i, p in enumerate(pts):
        a = (p - pts[max(i - 1, 0)])
        b = (pts[min(i + 1, len(pts) - 1)] - p)
        a = a.normalized() if a.length > 1e-6 else b.normalized()
        b = b.normalized() if b.length > 1e-6 else a
        t = (a + b)
        t = t.normalized() if t.length > 1e-6 else a
        nrm = Vector((-t.y, t.x))
        k = 1 / max(abs(nrm.dot(Vector((-a.y, a.x)))), 0.35)
        o = nrm * (w / 2 * k)
        rings.append([bm.verts.new(f(*(p - o), n0)), bm.verts.new(f(*(p + o), n0)), bm.verts.new(f(*(p + o), n0 + d)), bm.verts.new(f(*(p - o), n0 + d))])
    for p, q in zip(rings, rings[1:]):
        for i in range(4):
            j = (i + 1) % 4
            bm.faces.new((p[i], p[j], q[j], q[i])).material_index = mat
    if caps:
        bm.faces.new(list(reversed(rings[0]))).material_index = mat
        bm.faces.new(rings[-1]).material_index = mat


def panel(bm, pts, f, n=0.0, mat=0):
    bm.faces.new([bm.verts.new(f(u, v, n)) for u, v in pts]).material_index = mat


def spandrels(bm, pts, f, top, n=0.0, mat=0):
    """The wall round an arch's head, up to `top`, either side: a fan from each top corner, so the concave edge stays true."""
    mid = len(pts) // 2
    left = pts[1:mid + 1]    # springing to apex
    right = pts[mid:-1]      # apex to springing
    a = abs(pts[0][0])
    for arc, corner, apex_top in ((left, (-a, top), (0.0, top)), (right, (a, top), (0.0, top))):
        vs = [bm.verts.new(f(u, v, n)) for u, v in arc]
        c = bm.verts.new(f(*corner, n))
        t = bm.verts.new(f(*apex_top, n))
        for p, q in zip(vs, vs[1:]):
            bm.faces.new((c, p, q)).material_index = mat
        # (Apex to the middle of the top.)
        tip = vs[-1] if arc is left else vs[0]
        bm.faces.new((c, tip, t)).material_index = mat


def pinnacle(bm, x, y, z0, zs, tip, w, seg=4, phase=0.0, mat=0, collar=1.35, finial=True, gablets=False):
    """A gothic pinnacle: a shaft of width w to zs, a collar, a spike to `tip`."""
    if LITE:
        seg, gablets, finial = 4, False, False
    k = 1 / math.cos(math.pi / seg)
    r = w / 2 * k
    h = tip - zs
    prof = [(r, z0), (r, zs), (r * collar, zs + 0.02 * h + 0.1), (r * collar, zs + 0.06 * h + 0.3), (r * 0.82, zs + 0.08 * h + 0.3), (r * 0.26, zs + 0.72 * h), (r * 0.42, zs + 0.75 * h), (r * 0.1, zs + 0.78 * h), (0.0, tip)]
    if not finial:
        del prof[6:8]
    rings = lath(bm, prof, seg, x=x, y=y, phase=phase, mat=mat, cap_top=False)
    apex = bm.verts.new((x, y, tip))
    for i in range(seg):
        j = (i + 1) % seg
        v = rings[-2]
        bm.faces.new((v[i], v[j], apex)).material_index = mat
    # (The last ring's a point: gone, the apex stands for it.)
    bmesh.ops.delete(bm, geom=rings[-1], context='VERTS')
    if gablets:
        for i in range(seg):
            ang = phase + 2 * math.pi * (i + 0.5) / seg
            d = w / 2 * 1.0
            cx, cy = x + math.cos(ang) * d, y + math.sin(ang) * d
            tx, ty = -math.sin(ang) * w * 0.42, math.cos(ang) * w * 0.42
            ox, oy = math.cos(ang) * 0.35, math.sin(ang) * 0.35
            zg = zs - w * 0.75
            vs = [bm.verts.new((cx - tx - ox, cy - ty - oy, zg)), bm.verts.new((cx + tx - ox, cy + ty - oy, zg)), bm.verts.new((cx - ox, cy - oy, zg + w * 1.5)),
                  bm.verts.new((cx - tx + ox, cy - ty + oy, zg)), bm.verts.new((cx + tx + ox, cy + ty + oy, zg)), bm.verts.new((cx + ox, cy + oy, zg + w * 1.5))]
            for ids in ((3, 4, 5), (0, 3, 5, 2), (4, 1, 2, 5)):
                bm.faces.new([vs[q] for q in ids]).material_index = mat


def tube(bm, path, r, sides=6, mat=0):
    """Tapered if r is a list. A plain ring frame down a 3-D path: cables, ribs."""
    rs = r if isinstance(r, (list, tuple)) else [r] * len(path)
    rings = []
    for i, p in enumerate(path):
        t = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized()
        side = t.cross(Vector((0, 0, 1)))
        if side.length < 1e-4:
            side = Vector((1, 0, 0))
        side.normalize()
        up = side.cross(t).normalized()
        rings.append([bm.verts.new(p + side * (rs[i] * math.cos(2 * math.pi * k / sides)) + up * (rs[i] * math.sin(2 * math.pi * k / sides))) for k in range(sides)])
    for p, q in zip(rings, rings[1:]):
        for i in range(sides):
            j = (i + 1) % sides
            bm.faces.new((p[i], p[j], q[j], q[i])).material_index = mat
    bm.faces.new(list(reversed(rings[0]))).material_index = mat
    bm.faces.new(rings[-1]).material_index = mat


def radial_bar(bm, deg, section, path, mat=0):
    """A bar in the radial plane at `deg`: path is (r, z), section is half-width across and half-depth radially at each step: (ht, hr). Faces out, with a chamfered outer edge."""
    rx, ry = math.cos(rad(deg)), math.sin(rad(deg))
    tx, ty = -ry, rx
    rings = []
    for i, (r, z) in enumerate(path):
        a = path[max(i - 1, 0)]
        b = path[min(i + 1, len(path) - 1)]
        dr, dz = b[0] - a[0], b[1] - a[1]
        ln = math.hypot(dr, dz) or 1.0
        nr, nz = dz / ln, -dr / ln       # normal in the radial plane, pointing out and up
        ht, hr = section[i]
        pts = [(-ht, -hr), (ht, -hr), (ht, hr * 0.45), (ht * 0.42, hr), (-ht * 0.42, hr), (-ht, hr * 0.45)]
        rings.append([bm.verts.new((rx * (r + nr * h) + tx * u, ry * (r + nr * h) + ty * u, z + nz * h)) for u, h in pts])
    for p, q in zip(rings, rings[1:]):
        for i in range(6):
            j = (i + 1) % 6
            bm.faces.new((p[i], p[j], q[j], q[i])).material_index = mat
    bm.faces.new(list(reversed(rings[0]))).material_index = mat
    bm.faces.new(rings[-1]).material_index = mat


def saint(bm, x, y, z, h, deg, mat=1, seg=8):
    """A hooded figure h tall on (x, y, z), facing out along deg: hem, robe, shoulders, hood. An elliptical lathe that leans its hood forward."""
    if LITE:
        seg = 5
    a = rad(deg)
    fx, fy = math.cos(a), math.sin(a)
    sx, sy = -fy, fx
    #        z/h   across deep  forward
    rings_ = [(0.00, 0.25, 0.23, 0.00), (0.30, 0.185, 0.16, 0.00), (0.52, 0.19, 0.14, 0.01), (0.70, 0.25, 0.15, 0.01), (0.76, 0.2, 0.13, 0.02), (0.80, 0.105, 0.105, 0.03), (0.88, 0.125, 0.135, 0.045), (0.95, 0.085, 0.1, 0.02), (1.00, 0.015, 0.02, -0.04)]
    rings = []
    for zf, ac, de, fw in rings_:
        rings.append([bm.verts.new((x + sx * h * ac * math.cos(2 * math.pi * i / seg) + fx * h * (de * math.sin(2 * math.pi * i / seg) + fw),
                                    y + sy * h * ac * math.cos(2 * math.pi * i / seg) + fy * h * (de * math.sin(2 * math.pi * i / seg) + fw), z + zf * h)) for i in range(seg)])
    for p, q in zip(rings, rings[1:]):
        for i in range(seg):
            j = (i + 1) % seg
            bm.faces.new((p[i], p[j], q[j], q[i])).material_index = mat
    bm.faces.new(list(reversed(rings[0]))).material_index = mat
    bm.faces.new(rings[-1]).material_index = mat


# --- Materials --------------------------------------------------------------------------------------------------------------------------------------------
def helix_colours():
    """The helix's two glows, as the site sees them (Led: its own strength, past white, no tone map). The default's the palette: the one strong colour, cold blue. The other's the image's green."""
    if HELIX_GREEN:
        return ((0.24, 0.72, 0.10), 1.7), ((0.72, 1.0, 0.42), 2.4)
    return ((0.045, 0.2, 1.0), 1.8), ((0.2, 0.44, 1.0), 2.0)


def tex_glass():
    """The reactor's glass, 90 degrees of it by the body's height: cold and pale, brightest at the heart low down, a tree of dark veins up through it (concept-boss-ride's)."""
    W, H = 512, 1024
    rng = np.random.default_rng(11)
    yy = np.arange(H)[:, None] / H     # 0 at the top row: v 1
    z = 1 - yy
    xx = np.arange(W)[None, :] / W
    # Light: a band up the middle of each 45 degrees' lancet, hot at z ~ 25% and at the top of each tier.
    bands = 0.55 + 0.45 * np.cos(4 * math.pi * (xx - 0.25)) ** 2
    heart = np.exp(-((z - 0.2) / 0.2) ** 2) * 0.9 + np.exp(-((z - 0.72) / 0.16) ** 2) * 0.55 + 0.42
    from kit import crack_walk, vnoise  # noqa: E402
    n = vnoise(W, 8, 12, 3)
    n = n[np.ix_(np.arange(H) % W, np.arange(W))]
    lum = bands * heart * (0.82 + 0.3 * n)
    veins = np.zeros((H, W))

    def grow(y, x, ang, length, width, depth):
        steps = int(length / 9)
        for _ in range(steps):
            ang += rng.normal(0, 0.14)
            ny, nx = y - math.cos(ang) * 9, x + math.sin(ang) * 9
            for t in np.linspace(0, 1, 7):
                py, px = y + (ny - y) * t, x + (nx - x) * t
                w = int(width)
                for dy in range(-w, w + 1):
                    for dx in range(-w, w + 1):
                        if dx * dx + dy * dy <= w * w + 1:
                            veins[int(py + dy) % H, int(px + dx) % W] = 1.0
            y, x = ny, nx
        if depth > 0 and width > 1:
            for s in (-1, 1):
                grow(y, x, ang + s * rng.uniform(0.35, 0.75), length * rng.uniform(0.62, 0.8), width * 0.72, depth - 1)
    for cx in (128.0, 384.0):
        grow(H * 0.97, cx, rng.normal(0, 0.05), 260, 7, 4)
        grow(H * 0.62, cx, rng.normal(0, 0.05), 190, 5, 3)
    glow = veins.copy()
    for _ in range(4):
        glow = (glow + np.roll(glow, 2, 0) + np.roll(glow, -2, 0) + np.roll(glow, 2, 1) + np.roll(glow, -2, 1)) / 5
    v = np.clip(lum, 0, 1.4)
    pale = np.array([0.42, 0.52, 0.74])
    hot = np.array([0.76, 0.88, 1.0])
    t = np.clip(v - 0.6, 0, 1)[..., None] * 1.3
    rgb = (v[..., None] * pale) * (1 - t) + hot * t
    # Veins: dark through the glass, with a pale halo either side.
    rgb = rgb * (1 + 0.5 * glow[..., None])
    rgb = rgb * (1 - 0.92 * veins[..., None]) + veins[..., None] * np.array([0.025, 0.03, 0.06])
    _ = crack_walk
    return np.clip(rgb, 0, 1)


def _lightmap(name):
    return name if B.has(name) else None


def stone_mats(row):
    """A row's stone, lit by its own baked map: base near black, the light its emission. The saints' the same map, paler."""
    lite = '_lite' if LITE else ''
    cap = row.capitalize() + ('Lite' if LITE else '')
    lm = _lightmap(f'altar_{row}{lite}_light') if row != 'helix' else None
    em, s_stone, s_pale = (lm, 1.0, 4.5) if lm else ((0.02, 0.03, 0.06), 1.0, 1.0)
    return [B.material(f'City5BossAltar{cap}Stone', base=(0.05, 0.055, 0.065), orm=(1.0, 0.42, 0.55), emission=em, strength=s_stone, vcol=False),
            B.material(f'City5BossAltar{cap}Saint', base=(0.3, 0.3, 0.3), orm=(1.0, 0.6, 0.0), emission=em, strength=s_pale, vcol=False)]


_GLOW = {}


def glow_mats(kit):
    if _GLOW:
        return _GLOW
    (hc, hs), (hh, hhs) = helix_colours()
    kit.register_texture('altar_glass', tex_glass)
    _GLOW.update({
        'glass': kit.material('City5BossAltarReactorPanel', (0.0, 0.0, 0.0), 0.3, vcol=False, tex='altar_glass', emission=(1, 1, 1), strength=1.9, emit_tex=True),
        'window': B.glow('City5BossAltarWindowPanel', (0.3, 0.42, 0.68), 0.8),
        'pale': B.glow('City5BossAltarHotPanel', (0.62, 0.76, 1.0), 1.7),
        'helix': B.glow('City5BossAltarHelixLed', hc, hs),
        'helix_hot': B.glow('City5BossAltarHelixHotLed', hh, hhs),
        'helix_dim': B.glow('City5BossAltarHelixDimLed', hc, hs * 0.5),
    })
    return _GLOW


GLOW_SLOTS = ['glass', 'window', 'pale', 'helix', 'helix_hot', 'helix_dim']
G = {k: i for i, k in enumerate(GLOW_SLOTS)}
STONE, PALE = 0, 1


PORTAL_HW = 9.6
PORTAL_A0, PORTAL_A1 = 30.4, 39.6       # the niche's back, the portal's front


# --- The base: pit's floor to z 16 --------------------------------------------------------------------------------------------------------------------------
def wall_apo(z):
    """The drum's battered wall, apothem by height: 40 at the floor (r 43.3 at its corners, where the legs take it on to 48), 36.5 at the terrace."""
    return np.interp(z, (FLOOR_Z, -6.0, 16.0), (40.0, 37.8, 36.5))


def build_base(s, g):
    # The drum and its foot.
    octa(s, [(42.0, FLOOR_Z - 0.5), (42.0, FLOOR_Z + 2.0), (40.0, FLOOR_Z + 3.0), (37.8, -6.0)], mat=STONE, cap_top=False)
    tt = math.tan(rad(22.5))
    for i in range(8):
        deg = i * 45.0
        fw = plane(deg, wall_apo)
        hz = [(-6.0, 37.8 * tt), (14.8, 36.5 * tt)]
        if i % 2 == 0:
            # At a portal, the wall stops either side: its niche goes back through it.
            for sg in (-1, 1):
                panel(s, [(sg * PORTAL_HW, -6.0), (sg * hz[0][1], -6.0), (sg * hz[1][1], 14.8), (sg * PORTAL_HW, 14.8)], fw, 0.0, STONE)
            top = plane(deg, 0.0)
            box(s, top, -36.6 * tt, 36.6 * tt, 16.4, 16.8, 24.0, PORTAL_A0)      # the terrace behind the niche
            for sg in (-1, 1):
                u0, u1 = sorted((sg * PORTAL_HW, sg * 37.6 * tt))
                box(s, top, u0, u1, 14.8, 16.8, PORTAL_A0, 37.6)
        else:
            panel(s, [(-hz[0][1], -6.0), (hz[0][1], -6.0), (hz[1][1], 14.8), (-hz[1][1], 14.8)], fw, 0.0, STONE)
            box(s, plane(deg, 0.0), -37.6 * tt, 37.6 * tt, 14.8, 16.8, 24.0, 37.6)
    # Parapet: a low wall on the terrace's edge, with a stone gablet each face.
    for i in range(8):
        deg = i * 45
        f = plane(deg, 36.3)
        hw = 36.3 * math.tan(rad(22.5))
        if i % 2 == 0:
            box(s, f, -hw, -PORTAL_HW, 16.8, 18.0, -0.8, 0.8)
            box(s, f, PORTAL_HW, hw, 16.8, 18.0, -0.8, 0.8)
        else:
            box(s, f, -hw, hw, 16.8, 18.0, -0.8, 0.8)
    for i in range(8):
        deg = i * 45.0
        cardinal = i % 2 == 0
        fw = plane(deg, wall_apo)
        # Lower tier, under the deck: three tall lancets each face, what's seen across the pit from above.
        for u in (-9.6, 0.0, 9.6):
            shift = lambda p, u=u: [(a + u, b) for a, b in p]  # noqa: E731
            pts = arch(2.5, -36.0, -17.0, 8.5, 3)
            panel(g, shift(pts), fw, 0.15, G['window'])
            ribbon(s, shift(pts), 0.9, 1.1, fw, STONE)
            ribbon(s, [(u, -36.0), (u, -9.5)], 0.45, 0.6, fw, STONE, n0=0.15)
            for z_ in () if LITE else (-31.0, -26.0, -21.0, -16.0):
                ribbon(s, [(u - 2.5, z_), (u + 2.5, z_)], 0.32, 0.35, fw, STONE, n0=0.15)
        # String course at the deck.
        fc = plane(deg, wall_apo)
        hw = 38.0 * math.tan(rad(22.5))
        box(s, fc, -hw, hw, -6.6, -5.0, 0.0, 1.0)
        # Upper tier, on the terrace's wall: two lancets each side of the portal.
        us = (-12.0, 12.0) if cardinal else (-7.5, 7.5)
        for u in us:
            shift = lambda p, u=u: [(a + u, b) for a, b in p]  # noqa: E731
            pts = arch(1.7, 1.0, 8.8, 4.2, 3)
            panel(g, shift(pts), fw, 0.12, G['window'])
            ribbon(s, shift(pts), 0.7, 0.7, fw, STONE)
            ribbon(s, [(u, 1.0), (u, 12.6)], 0.4, 0.45, fw, STONE, n0=0.12)
        # Wall buttresses between, each side of the face's middle.
        for u in (-4.0, 4.0) if not cardinal else (-14.6, 14.6):
            box(s, fw, u - 0.8, u + 0.8, -5.0, 14.5, 0.0, 1.2)
    # The eight great legs, at the corners: from the towers' feet, out and down to r 48 on the floor (concept-boss-arena's bell).
    for i in range(8):
        deg = 22.5 + i * 45
        path, sec = [], []
        for t in np.linspace(0, 1, 7 if LITE else 11):
            r = 37.4 + 7.0 * t ** 1.5
            z = 17.5 - (17.5 - FLOOR_Z) * t ** 0.95
            path.append((r, z))
            sec.append((2.8 + 3.0 * t, 2.2 + 1.4 * t))
        radial_bar(s, deg, sec, path, STONE)
    # The four portals.
    for deg in (0, 90, 180, 270):
        _portal(s, g, deg)
    # The four small doors, at the diagonals.
    for deg in (45, 135, 225, 315):
        _door(s, g, deg)
    # Saints on the terrace, hooded, facing out, either side of each portal and small door.
    for k in range(8):
        for off in (-13.5, 13.5):
            d = k * 45.0 + off + (0.0 if k % 2 == 0 else 0.0)
            p = pol(34.4, d)
            saint(s, p.x, p.y, 16.8, 8.6, d, PALE)
    # The great cables, drooping from the terrace to the floor, as concept-boss-ride's flanks.
    for k in range(8):
        d0 = k * 45.0 + 11.0
        d1 = k * 45.0 + 19.0
        pts = []
        for t in np.linspace(0, 1, 7 if LITE else 12):
            r = 37.8 + (45.0 - 37.8) * t ** 0.6
            z = 15.0 + (FLOOR_Z + 1.0 - 15.0) * t ** 1.6
            pts.append(pol(r + 1.2 * math.sin(math.pi * t), d0 + (d1 - d0) * t, z))
        tube(s, pts, 0.62, 4 if LITE else 5, STONE)


def _rim(g, path, deg, w, mat):
    """A thin strip facing out down a path: a lit edge."""
    rx, ry = math.cos(rad(deg)), math.sin(rad(deg))
    tx, ty = -ry, rx
    prev = None
    for p in path:
        cur = (g.verts.new((p.x - tx * w, p.y - ty * w, p.z)), g.verts.new((p.x + tx * w, p.y + ty * w, p.z)))
        if prev:
            g.faces.new((prev[0], prev[1], cur[1], cur[0])).material_index = mat
        prev = cur


def _portal(s, g, deg):
    """As concept-boss-ride's front: a gabled arch, a saint in a lit niche, a stair down to the gantry's head."""
    hw = PORTAL_HW
    A0, A1 = PORTAL_A0, PORTAL_A1
    f = plane(deg, 0.0)
    # The gantry's head: the shrine's landing, flush with the gantry at z 0, on a corbel.
    box(s, f, -7.6, 7.6, -7.0, -0.03, 38.0, 48.0)
    box(s, f, -8.2, 8.2, -9.5, -7.0, 38.0, 44.0)
    # The two piers and the wall over the arch.
    a, zf, zs, H = 6.2, 6.5, 14.0, 10.0
    outer = arch(a, zf, zs, H, 6)
    box(s, f, -hw, -a, -6.0, zs + H, A0, A1)
    box(s, f, a, hw, -6.0, zs + H, A0, A1)
    box(s, f, -a, a, -6.0, zf, A0, A1)      # under the niche's floor
    # Tunnel of the arch, front to back, and the wall round its head at the portal's front.
    arc = outer[1:-1]
    for p, q in zip(arc, arc[1:]):
        vs = [s.verts.new(f(p[0], p[1], A0)), s.verts.new(f(q[0], q[1], A0)), s.verts.new(f(q[0], q[1], A1)), s.verts.new(f(p[0], p[1], A1))]
        s.faces.new(vs).material_index = STONE
    spandrels(s, outer, f, zs + H, A1, STONE)
    # The gable: a steep front over the arch and a roof back to the terrace, hollow, its coping proud.
    apex = zs + H + 9.0
    tri = [(-hw - 0.4, zs + H - 0.6), (hw + 0.4, zs + H - 0.6), (0.0, apex)]
    fr = [s.verts.new(f(u, v, A1 + 0.05)) for u, v in tri]
    bk = [s.verts.new(f(u, v, A0)) for u, v in tri]
    s.faces.new(fr).material_index = STONE
    s.faces.new(list(reversed(bk))).material_index = STONE
    s.faces.new((fr[1], bk[1], bk[2], fr[2])).material_index = STONE
    s.faces.new((bk[0], fr[0], fr[2], bk[2])).material_index = STONE
    for a_, b_ in (((-hw - 0.5, zs + H - 1.1), (0.0, apex + 0.5)), ((hw + 0.5, zs + H - 1.1), (0.0, apex + 0.5))):
        ribbon(s, [a_, b_], 0.9, 0.9, f, STONE, n0=A1)
    # A hot quatrefoil's eye in the gable, as the image's.
    eye = [(1.05 * math.cos(2 * math.pi * k / 8), zs + H + 3.2 + 1.05 * math.sin(2 * math.pi * k / 8)) for k in range(8)]
    panel(g, [(u * 0.8, v) for u, v in eye], f, A1 + 0.32, G['window'])
    # Arch mouldings.
    ribbon(s, outer, 1.0, 1.0, f, STONE, n0=A1 - 0.1)
    ribbon(s, arch(a - 1.0, zf, zs, H - 1.3, 6), 0.55, 0.7, f, STONE, n0=A1 - 2.4)
    # The niche: dark, its arch's edge lit, a pale figure in it and her halo: the image's read, a bright saint in a black arch.
    panel(s, arch(a, zf, zs, H, 6), f, A0 + 0.05, STONE)
    ribbon(g, arch(a - 0.5, zf, zs, H - 0.7, 6)[1:-1], 0.22, 0.12, f, G['window'], n0=A0 + 0.1, caps=False)
    box(s, f, -a, a, zf - 0.25, zf, A0, A1 + 0.5)
    p = plane(deg, 0.0)(0.0, 0.0, A0 + 2.4)
    saint(s, p.x, p.y, zf, 11.0, deg, PALE)
    # The glow at her feet, as the image's: it's what lights her, in the bake.
    box(g, f, -3.0, 3.0, zf + 0.02, zf + 0.12, A0 + 4.6, A0 + 7.6, G['pale'])
    ring = [(0.0 + 2.7 * math.cos(2 * math.pi * k / 10), zf + 9.7 + 2.7 * math.sin(2 * math.pi * k / 10)) for k in range(11)]
    ribbon(g, ring, 0.34, 0.2, f, G['pale'], n0=A0 + 0.8, caps=False)
    # What she holds: the helix, small and in its colour.
    hand = [(0.55 * math.sin(k * 1.1), zf + 3.4 + k * 0.42) for k in range(9)]
    ribbon(g, hand, 0.34, 0.2, f, G['helix_hot'], n0=A0 + 4.65, caps=False)
    # The stair: thirteen steps from the landing to the niche's floor, r 46 to r 39.6; a lit dash up the middle.
    n = 7 if LITE else 13
    for i in range(n):
        z1 = zf * (i + 1) / n
        ra = 46.0 - 6.4 * i / n
        rb = 46.0 - 6.4 * (i + 1) / n
        box(s, f, -5.6, 5.6, 0.0, z1, A1, ra if i == 0 else ra)
        _ = rb
        if i % 3 == 0:
            for u in (-1.0, 1.0):
                box(g, f, u - 0.28, u + 0.28, z1 + 0.01, z1 + 0.05, rb + 0.2, ra - 0.2, G['pale'])
    # Cheek walls, with a small pinnacle at each foot, as the image's.
    for u in (-6.4, 6.4):
        vs = [[s.verts.new(f(u + o, v, n_)) for n_, v in ((A1, zf + 2.0), (46.6, 1.2), (46.6, 0.0), (A1, 0.0))] for o in (-0.8, 0.8)]
        for i in range(4):
            j = (i + 1) % 4
            s.faces.new((vs[0][i], vs[1][i], vs[1][j], vs[0][j])).material_index = STONE
        s.faces.new(vs[0]).material_index = STONE
        s.faces.new(list(reversed(vs[1]))).material_index = STONE
        q = f(u, 0.0, 46.6)
        if not LITE:
            pinnacle(s, q.x, q.y, 1.2, 3.8, 7.2, 1.5, 4, phase=rad(deg + 45), mat=STONE, finial=False)
    # Pinnacles on the portal's shoulders.
    for u in (-hw, hw):
        q = f(u, 0.0, A1 - 0.4)
        pinnacle(s, q.x, q.y, 22.0, 27.0, 38.0, 2.1, 4, phase=rad(deg + 45), mat=STONE, gablets=False)


def _door(s, g, deg):
    f = plane(deg, 0.0)
    # A thin gantry's head, its door, a small gable breaking the parapet.
    box(s, f, -3.6, 3.6, -5.0, -0.03, 38.0, 48.0)
    pts = arch(2.2, 0.0, 6.4, 4.2, 3)
    box(s, f, -3.6, 3.6, -0.03, 14.0, 37.0, 39.0)
    panel(g, pts, f, 39.05, G['window'])
    ribbon(s, pts, 0.7, 0.7, f, STONE, n0=38.9)
    tri = [(-4.0, 13.5), (4.0, 13.5), (0.0, 23.0)]
    vs = [[s.verts.new(f(u, v, n)) for u, v in tri] for n in (36.0, 38.9)]
    for i in range(3):
        j = (i + 1) % 3
        s.faces.new((vs[0][i], vs[0][j], vs[1][j], vs[1][i])).material_index = STONE
    s.faces.new(vs[1]).material_index = STONE
    s.faces.new(list(reversed(vs[0]))).material_index = STONE


# --- The body: z 16 to 100 ---------------------------------------------------------------------------------------------------------------------------------
def body_apo(z):
    """The stone screen's apothem by height: r 22 at its corners low down, in a little to the cornice."""
    return float(np.interp(z, (16.0, 24.0, 60.0, 100.0), (21.5, 19.6, 18.6, 17.0)))


CORE_R = 13.6


def build_body(s, g):
    # The reactor: the glowing core, its glass wrapped four times round. (UVs set here: u round it, v up.)
    glass_rings = []
    seg = 16 if LITE else 24
    zs = [18.0, 40.0, 60.0, 80.0, 102.0]
    for z in zs:
        rc = float(np.interp(z, (18.0, 102.0), (CORE_R, CORE_R - 2.4)))
        glass_rings.append([g.verts.new((rc * math.cos(2 * math.pi * i / seg), rc * math.sin(2 * math.pi * i / seg), z)) for i in range(seg)])
    uv = g.loops.layers.uv.new('UVMap')
    for ia, (p, q) in enumerate(zip(glass_rings, glass_rings[1:])):
        for i in range(seg):
            j = (i + 1) % seg
            f_ = g.faces.new((p[i], p[j], q[j], q[i]))
            f_.material_index = G['glass']
            u0, u1 = i * 4.0 / seg, (i + 1) * 4.0 / seg
            v0, v1 = (zs[ia] - 16) / 86.0, (zs[ia + 1] - 16) / 86.0
            for lp, co in zip(f_.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
                lp[uv].uv = co
    # Its collar on the terrace.
    octa(s, [(27.0, 16.8), (27.0, 18.4), (24.0, 19.0), (21.6, 23.4), (21.6, 24.2), (19.6, 24.6), (13.0, 24.6)], phase_deg=22.5, mat=STONE, cap_top=False)
    # The eight faces' screens: two tiers of lancet, tracery, and the wall round their heads.
    for i in range(8):
        deg = i * 45.0
        f = plane(deg, body_apo)
        _screen(s, f, 24.6, 40.0, 17.0, 60.0, 0)
        _screen(s, f, 62.0, 75.0, 18.0, 96.0, 1)
        # Sill and string.
        fh = lambda z_: body_apo(z_) * math.tan(rad(22.5))  # noqa: E731
        box(s, f, -fh(60), fh(60), 59.4, 62.0, -0.5, 0.9)
        box(s, f, -fh(97), fh(97), 96.0, 100.0, -0.5, 0.8)
    # The piers at the corners, stepping in, with a set-off at each string.
    k = 1 / math.cos(rad(22.5))
    for i in range(8):
        deg = 22.5 + i * 45
        for z0, z1, w0, w1, o in ((24.0, 60.0, 3.4, 2.9, 1.1), (60.0, 100.0, 2.8, 2.3, 0.8)):
            f0 = pol(body_apo(z0) * k + o, deg, z0)
            f1 = pol(body_apo(z1) * k + o, deg, z1)
            a = rad(deg)
            rx, ry, tx, ty = math.cos(a), math.sin(a), -math.sin(a), math.cos(a)
            vs = [[s.verts.new((c.x + rx * dr * w + tx * dt * w, c.y + ry * dr * w + ty * dt * w, c.z)) for dr, dt in ((-1.3, -0.5), (0.5, -0.5), (0.5, 0.5), (-1.3, 0.5))]
                  for c, w in ((f0, w0), (f1, w1))]
            for q in range(4):
                j = (q + 1) % 4
                s.faces.new((vs[0][q], vs[0][j], vs[1][j], vs[1][q])).material_index = STONE
            s.faces.new(list(reversed(vs[0]))).material_index = STONE
            s.faces.new(vs[1]).material_index = STONE
    # The towers round it, on the terrace, outside the helix: concept-boss-ride's stepping pinnacles, tallest inward.
    for i in range(8):
        deg = 22.5 + i * 45
        q = pol(33.6, deg)
        pinnacle(s, q.x, q.y, 16.8, 50.0, 76.0, 4.4, 8, phase=rad(deg + 22.5), mat=STONE, gablets=True)
        # A slit of light up its outer face, low, so it stands off the dark behind.
        ribbon(g, [(0.0, 24.0), (0.0, 42.0)], 0.5, 0.12, plane(deg, 33.6), G['window'], n0=2.24)
        for off, r_, zsh, zt, w in ((-12.5, 33.4, 31.0, 50.0, 3.3), (12.5, 33.4, 33.0, 55.0, 3.3)):
            d = deg + off
            q = pol(r_, d)
            pinnacle(s, q.x, q.y, 16.4, zsh, zt, w, 4, phase=rad(d + 45), mat=STONE, gablets=True)


def _screen(s, f, z0, zs, H, top, tier):
    """One lancet in a face of the body: its frame, mullion, two sub-arches and a roundel's worth of tracery, and the wall round its head."""
    hw0 = body_apo(z0) * math.tan(rad(22.5))
    a = hw0 - 1.6 + (0.0 if tier == 0 else -0.2)
    outer = arch(a, z0, zs, H, 6)
    spandrels(s, outer, f, top, 0.0, STONE)
    for sg in (-1, 1):
        panel(s, [(sg * a, z0), (sg * (hw0 + 0.4), z0), (sg * (hw0 + 0.4), top), (sg * a, top)], f, 0.0, STONE)
    ribbon(s, outer, 1.15, 1.25, f, STONE, n0=-0.5)
    ribbon(s, [(0.0, z0), (0.0, zs)], 0.8, 1.0, f, STONE, n0=-0.4)
    if LITE:
        return
    for sgn in (-1, 1):
        sub = [(u + sgn * a / 2, v) for u, v in arch(a / 2 - 0.2, zs - 1.0, zs, H * 0.52, 3)[1:-1]]
        ribbon(s, sub, 0.5, 0.7, f, STONE, n0=-0.3, caps=False)
    # A transom through it, low down: the panes' bar.
    for z_ in ((z0 + 7.0,) if tier == 0 else (z0 + 5.0,)):
        ribbon(s, [(-a, z_), (a, z_)], 0.42, 0.6, f, STONE, n0=-0.3)


# --- The helix: two turns, z 22 to 96 --------------------------------------------------------------------------------------------------------------------------
HELIX = {'r': HELIX_R, 'turns': 2.0, 'z0': 22.0, 'z1': 96.0, 'start': 62.0, 'in': -3.0, 'out': 3.4}


def build_helix(s, g, step=8.0):
    H = HELIX
    n = int(round(H['turns'] * 360.0 / step))
    # Section, (radial off r, up off the deck): the strips the ribbon's built from, each its own material.
    OUT = H['out']
    IN = H['in']
    strips_g = [
        ('helix', [(IN + 0.25, 0.0), (OUT - 0.25, 0.0)]),                                     # the deck, the broad band
        # The outer face: broad, a little round, what reads at pixel 7. Shaded in three as a tube's lit from above.
        ('helix_dim', [(OUT - 0.2, -3.6), (OUT + 0.35, -1.6)]),
        ('helix', [(OUT + 0.35, -1.6), (OUT + 0.35, 1.2)]),
        ('helix_top', [(OUT + 0.35, 1.2), (OUT - 0.2, 3.1)]),
        ('helix_hot', [(OUT - 0.5, 3.1), (OUT + 0.25, 3.1), (OUT + 0.25, 3.8), (OUT - 0.5, 3.8)]),     # the lit edge, a bar along its top
        ('helix_hot', [(OUT - 0.5, -4.2), (OUT + 0.15, -4.2), (OUT + 0.15, -3.6), (OUT - 0.5, -3.6)]),  # and its foot
        ('helix', [(OUT - 0.5, 0.0), (OUT - 0.5, 3.1)]),                                      # inside the parapet
        ('helix', [(IN, -1.8), (IN, 1.2)]),
        ('helix_hot', [(IN - 0.2, 1.2), (IN + 0.2, 1.2), (IN + 0.2, 1.7), (IN - 0.2, 1.7)]),
        ('helix', [(IN + 0.25, 0.0), (IN + 0.25, 1.2)]),
    ]
    strips_s = [
        [(IN, -1.8), (-0.4, -3.6), (OUT - 0.5, -4.2)],                                        # the iron underside
    ]

    def point(t, ro, up):
        a = rad(H['start']) + t * H['turns'] * 2 * math.pi
        z = H['z0'] + (H['z1'] - H['z0']) * t + up
        # (Its ends draw in and go into the body: under the cornice, behind the towers.)
        e = min(t, 1 - t) / 0.055
        r = H['r'] + ro - 8.0 * (1 - min(e, 1.0)) ** 2
        return (r * math.cos(a), r * math.sin(a), z)
    ts = np.linspace(0, 1, n + 1)
    for name, sec in strips_g:
        rings = [[g.verts.new(point(t, *p)) for p in sec] for t in ts]
        closed = len(sec) > 2
        m = len(sec)
        slot = G['helix'] if name == 'helix_top' else G[name]
        for p, q in zip(rings, rings[1:]):
            for i in range(m if closed else m - 1):
                j = (i + 1) % m
                g.faces.new((p[i], p[j], q[j], q[i])).material_index = slot
        if closed:
            g.faces.new(list(reversed(rings[0]))).material_index = slot
            g.faces.new(rings[-1]).material_index = slot
    for sec in strips_s:
        rings = [[s.verts.new(point(t, *p)) for p in sec] for t in ts]
        for p, q in zip(rings, rings[1:]):
            for i in range(len(sec) - 1):
                s.faces.new((p[i], p[i + 1], q[i + 1], q[i])).material_index = STONE
    # Dark posts across the lit band: the rail's rhythm, as the images'. And a hot strip along its belly, seen from the low rings.
    m_posts = (2 if LITE else 4) * int(H['turns'] * 360 / 45)
    for i in range(1, m_posts):
        t = i / m_posts
        a = rad(H['start']) + t * H['turns'] * 2 * math.pi
        deg = math.degrees(a)
        z = H['z0'] + (H['z1'] - H['z0']) * t
        f = plane(deg, H['r'])
        box(s, f, -0.42, 0.42, z - 4.1, z + 3.7, OUT + 0.1, OUT + 0.75)
    belly = [point(t, 0.2, -3.82) for t in ts]
    belly2 = [point(t, 1.1, -3.96) for t in ts]
    vs = [(g.verts.new(a), g.verts.new(b)) for a, b in zip(belly, belly2)]
    for p, q in zip(vs, vs[1:]):
        g.faces.new((p[0], p[1], q[1], q[0])).material_index = G['helix_hot']
    # Brackets back to the body's piers, each 45 degrees.
    nb = int(H['turns'] * 8)
    for i in range(nb + 1):
        deg = 22.5 + 45.0 * round((H['start'] - 22.5) / 45.0) + 45.0 * i
        t = (deg - H['start']) / (H['turns'] * 360.0)
        if t < 0 or t > 1:
            continue
        z = H['z0'] + (H['z1'] - H['z0']) * t
        f = plane(deg, 0.0)
        path = [(19.5, z - 3.6), (21.6, z - 2.6), (H['r'] + IN + 0.1, z - 1.4)]
        radial_bar(s, deg, [(0.7, 0.6), (0.6, 0.5), (0.5, 0.45)], path, STONE)
        _ = f


# --- The spire: the crown of pinnacles to the tip at z 160 -----------------------------------------------------------------------------------------------------
def build_spire(s, g):
    # The lantern in the cage: the glass carried on up. (Plain light: too small here for veins.)
    lath(g, [(6.4, 100.0), (5.4, 112.0), (4.6, 122.0), (4.2, 125.0)], 12, mat=G['window'], cap_bottom=False)
    # Shoulder pinnacles on the body's piers, past the cage's shoulders.
    k = 1 / math.cos(rad(22.5))
    for i in range(8):
        deg = 22.5 + i * 45
        q = pol(body_apo(100.0) * k + 0.6, deg)
        pinnacle(s, q.x, q.y, 99.0, 110.0, 128.5, 2.5, 8, phase=rad(deg + 22.5), mat=STONE, gablets=True)
    # The cage: eight stone ribs at the corners, from the cornice in to the crown's ring, an ogive: and between them a pointed arch on each face, leaning in. concept-boss-arena's outline.
    def cage_r(z_):
        t = min(max((z_ - 100.0) / 22.0, 0.0), 1.0)
        return 8.0 + (18.6 - 8.0) * (1 - t ** 1.7)
    nc = 6 if LITE else 10
    prof = [(cage_r(100.0 + 22.0 * t), 100.0 + 22.0 * t) for t in np.linspace(0, 1, nc)]
    for i in range(8):
        deg = 22.5 + i * 45.0
        radial_bar(s, deg, [(1.05 - 0.45 * j / (nc - 1), 0.95 - 0.35 * j / (nc - 1)) for j in range(nc)], prof, STONE)
        fa = plane(i * 45.0, lambda z_: cage_r(z_) * math.cos(rad(22.5)))
        pts = arch(5.6, 100.0, 106.0, 13.6, 5)
        # (The arch narrows with the cage: pulled in towards the top.)
        pts = [(u * max(cage_r(v) / 18.6, 0.5), v) for u, v in pts]
        ribbon(s, pts, 0.75, 0.7, fa, STONE, n0=-0.4)
        ribbon(s, [(0.0, 100.0), (0.0, 119.2)], 0.42, 0.45, fa, STONE, n0=-0.3)
    # The crown's ring, its gablets and pinnacles.
    octa(s, [(6.0, 120.6), (9.0, 121.4), (9.0, 124.8), (8.0, 125.4), (7.2, 125.4), (7.0, 126.0)], phase_deg=22.5, mat=STONE, cap_top=False)
    for i in range(8):
        deg = i * 45.0
        f = plane(deg, 8.8)
        tri = [(-2.3, 124.6), (2.3, 124.6), (0.0, 131.5)]
        vs = [[s.verts.new(f(u, v, n)) for u, v in tri] for n in (-0.3, 0.4)]
        for q in range(3):
            j = (q + 1) % 3
            s.faces.new((vs[0][q], vs[0][j], vs[1][j], vs[1][q])).material_index = STONE
        s.faces.new(vs[1]).material_index = STONE
        s.faces.new(list(reversed(vs[0]))).material_index = STONE
        q_ = pol(9.3, 22.5 + deg)
        pinnacle(s, q_.x, q_.y, 124.0, 130.0, 139.5, 1.5, 4, phase=rad(deg + 22.5 + 45), mat=STONE, finial=False)
    # The drum above: narrow, lit slits, a collar.
    octa(s, [(7.0, 125.0), (6.4, 127.0), (4.3, 140.0), (5.2, 140.4), (5.2, 141.8), (3.4, 142.2), (3.0, 147.0), (3.9, 147.4), (3.9, 148.2), (2.5, 148.6)], phase_deg=22.5, mat=STONE, cap_top=False)
    for i in range(8):
        deg = i * 45.0
        apo = lambda z_: float(np.interp(z_, (127.0, 140.0), (6.4, 4.3)))  # noqa: E731
        f = plane(deg, apo)
        panel(g, arch(1.05, 128.0, 134.5, 3.6, 2), f, 0.06, G['window'])
        fa = plane(deg, lambda z_: float(np.interp(z_, (142.2, 147.0), (3.4, 3.0))))
        panel(g, arch(0.6, 142.8, 144.8, 1.4, 1), fa, 0.05, G['window'])
    # Small pinnacles round the top lantern, and the needle: thick enough to hold a pixel as long as it can, collared.
    for i in range(4):
        q_ = pol(4.0, 45.0 + i * 90.0)
        pinnacle(s, q_.x, q_.y, 147.0, 149.2, 152.6, 0.9, 4, phase=rad(45 + i * 90), mat=STONE, finial=False)
    lath(s, [(2.7, 148.4), (1.55, 151.0), (2.05, 151.3), (2.05, 151.9), (1.25, 152.2), (0.82, 155.2), (1.2, 155.4), (1.2, 155.9), (0.62, 156.2), (0.3, 158.6), (0.0, TOP)], 8, phase=rad(22.5), mat=STONE, cap_top=False)


# --- The gantries -------------------------------------------------------------------------------------------------------------------------------------------
def build_gantry(s, g, wide, lite=False):
    """r 122 to 46 along +X, top at z 0: a thin deck, a truss under, a pier, lamps on its rails. Wide: 11.8 between rails, the shrine's road."""
    lite = lite or LITE
    r0, r1 = GANTRY_R0, GANTRY_R1
    hw = ROAD_W / 2 if wide else 2.3
    L = r0 - r1
    f = plane(0.0, 0.0)  # n is +X, u is +Y, v is z
    # Deck, plate on stringers.
    box(s, f, -hw - 0.3, hw + 0.3, -0.5, 0.0, r1, r0, 0)
    fasc = 1.3 if wide else 0.8
    for u in (-hw - 0.3, hw + 0.3):
        box(s, f, u - 0.14, u + 0.14, -fasc, 0.05, r1, r0, 1)
    # Rails: posts, top and mid bars, a lamp each 12 m (wide), 16 m (thin).
    step = (6.0 if wide else 8.0) * (2.0 if lite else 1.0)
    for u in (-hw - 0.14, hw + 0.14):
        for k in range(int(L / step) + 1):
            x = r1 + k * step
            box(s, f, u - 0.07, u + 0.07, 0.0, 1.15, x - 0.07, x + 0.07, 1)
        box(s, f, u - 0.06, u + 0.06, 1.05, 1.17, r1, r0, 1)
        if wide and not lite:
            box(s, f, u - 0.04, u + 0.04, 0.6, 0.68, r1, r0, 1)
        lamp = 12.0 if wide else 16.0
        for k in range(int(L / lamp)):
            x = r1 + (k + 0.5) * lamp
            side = 1 if u > 0 else -1
            box(g, f, u - 0.1 * side, u + 0.1 * side, 1.18, 1.42, x - 0.85, x + 0.85, G['pale'])
    # The truss: a Warren under each edge, the bottom chord hanging low in the middle, as the image's. Its depth's what shows.
    depth = 4.2 if wide else 2.4
    bay = (6.0 if wide else 9.5) * (1.7 if lite else 1.0)
    n = int(round(L / bay))
    us = (-hw * 0.74, hw * 0.74) if wide else (-hw * 0.82, hw * 0.82)
    if lite:
        us = (-hw * 0.74, hw * 0.74)
    w = 0.42 if wide else 0.26

    def chord(t):
        return -0.5 - depth * (0.5 + 0.5 * math.sin(math.pi * t) ** 0.6)
    for u in us:
        top, bot = [], []
        for k in range(n + 1):
            t = k / n
            x = r1 + L * t
            top.append((x, -0.5))
            bot.append((x, chord(t)))
        ribbon(s, [(p[0], p[1]) for p in bot], w, w, lambda a, b, c=0.0, u=u: Vector((a, u + c - w / 2, b)), 1)
        for k in range(n):
            xa, za = (top[k] if k % 2 == 0 else bot[k])
            xb, zb = (bot[k + 1] if k % 2 == 0 else top[k + 1])
            ribbon(s, [(xa, za), (xb, zb)], w * 0.7, w * 0.7, lambda a, b, c=0.0, u=u: Vector((a, u + c - w / 2, b)), 1)
    # The pier: a gothic portal at mid-span, on the floor. Two legs and an arch between them, the image's.
    xm = (r0 + r1) / 2 + 3.0
    span = hw * 0.74 + 0.6 if wide else hw + 0.5
    leg = 1.7 if wide else 1.0
    deep = 2.4 if wide else 1.4
    for u in (-span, span):
        box(s, f, u - leg / 2, u + leg / 2, FLOOR_Z, -0.5 - depth * 0.92, xm - deep / 2, xm + deep / 2, 0)
        box(s, f, u - leg * 0.85, u + leg * 0.85, FLOOR_Z, FLOOR_Z + 3.0, xm - deep * 0.85, xm + deep * 0.85, 0)
    fx = lambda a, b, c=0.0: Vector((xm - deep / 2 + c, a, b))  # noqa: E731
    pts = arch(span - leg / 2, -16.0, -13.0, span * 1.05, 5)
    ribbon(s, pts[1:-1], 0.7 if wide else 0.45, deep, fx, 0)
    box(s, f, -span, span, -0.5 - depth * 0.97, -0.5 - depth * 0.86, xm - deep / 2, xm + deep / 2, 0)
    # A diagonal brace low down, and a lit slit up its leg so it stands off the mist.
    if wide:
        for u in (-span, span):
            box(g, f, u - 0.14, u + 0.14, FLOOR_Z + 5.0, -14.0, xm + deep / 2 + 0.01, xm + deep / 2 + 0.05, G['window'])
    # The cross beams.
    for k in range(0, n + 1, (4 if lite else 2) if wide else (6 if lite else 3)):
        x = r1 + L * k / n
        box(s, f, -hw, hw, -1.0, -0.5, x - 0.18, x + 0.18, 1)


# --- The pit's floor ---------------------------------------------------------------------------------------------------------------------------------------
def tex_mist():
    """Soft cloud, tiling round (u), fading out at both edges of v: a sheet or card's edge never shows."""
    from kit import vnoise  # noqa: E402
    n = 512
    a = vnoise(n, 3, 91, 5)
    b = vnoise(n, 7, 92, 4)
    v = np.clip((a * 0.65 + b * 0.35 - 0.3) * 2.4, 0, 1) ** 1.4
    fade = np.sin(np.pi * (np.arange(n) + 0.5) / n)[:, None] ** 1.2
    return np.dstack([np.full((n, n), 0.5), np.full((n, n), 0.58), np.full((n, n), 0.72), v * fade * 0.42])


def build_floor(s, lite=False):
    """Wet black in rings, thin at the rim, each ring's verts lit by the bake, a planar UV (set here). r 234: under the wall's foot."""
    seg = 72 if not lite else 48
    radii = [0.0, 30.0, 44.0, 50.0, 60.0, 76.0, 100.0, 130.0, 170.0, 234.0]
    rings = [[s.verts.new((r * math.cos(2 * math.pi * i / seg), r * math.sin(2 * math.pi * i / seg), -0.2)) for i in range(seg)] for r in radii[1:]]
    c = s.verts.new((0, 0, -0.2))
    for i in range(seg):
        s.faces.new((c, rings[0][i], rings[0][(i + 1) % seg]))
    for p, q in zip(rings, rings[1:]):
        for i in range(seg):
            j = (i + 1) % seg
            s.faces.new((q[i], q[j], p[j], p[i]))


def build_mist(m, lite=False):
    """Mist cards: three broad sheets at different heights over the floor, and a ring of leaning cards round the foot, where the image's glow pools. Soft, drawn without depth (the site's `Mist`). u round, v across: the texture fades them out at v's edges."""
    uv = m.loops.layers.uv.new('UVMap')
    seg = 32 if not lite else 24

    def card(a0, a1, r0, r1, z0, z1, u0, u1):
        pts = ((r0 * math.cos(a0), r0 * math.sin(a0), z0), (r0 * math.cos(a1), r0 * math.sin(a1), z0), (r1 * math.cos(a1), r1 * math.sin(a1), z1), (r1 * math.cos(a0), r1 * math.sin(a0), z1))
        f_ = m.faces.new([m.verts.new(p) for p in pts])
        for lp, co in zip(f_.loops, ((u0, 0.0), (u1, 0.0), (u1, 1.0), (u0, 1.0))):
            lp[uv].uv = co
    for z, ri, ro, shift, wraps in ((5.0, 46.0, 122.0, 0.0, 3), (11.0, 48.0, 118.0, 7.0, 4), (17.5, 50.0, 112.0, 13.0, 2)):
        for i in range(seg):
            card(2 * math.pi * i / seg + shift, 2 * math.pi * (i + 1) / seg + shift, ri, ro, z, z, i * wraps / seg, (i + 1) * wraps / seg)
    n = 16 if not lite else 12
    for i in range(n):
        card(2 * math.pi * i / n, 2 * math.pi * (i + 1) / n, 52.0, 66.0, 0.0, 26.0, i * 2.0 / n + 0.37, (i + 1) * 2.0 / n + 0.37)


def gantry_mats(row):
    lm = _lightmap(f'altar_{row}{"_lite" if LITE else ""}_light')
    em = lm if lm else (0.015, 0.02, 0.04)
    cap = row.replace('gantry_', '').capitalize() + ('Lite' if LITE else '')
    return [B.material(f'City5BossGantry{cap}WetPlate', base=(0.035, 0.038, 0.045), orm=(1.0, 0.3, 0.7), emission=em, strength=1.0, vcol=False),
            B.material(f'City5BossGantry{cap}Iron', base=(0.03, 0.032, 0.036), orm=(1.0, 0.45, 0.7), emission=em, strength=1.0, vcol=False)]


def gantry_part(kit, name, lite=False):
    s, g = bmesh.new(), bmesh.new()
    build_gantry(s, g, name == 'gantry_wide', lite)
    gl = glow_mats(kit)
    me = kit.mesh_from(name + ('_lite' if lite else '') + '_iron', s, gantry_mats(name))
    o = A.obj(me)
    smart_uv(o, margin=0.006)
    me2 = kit.mesh_from(name + ('_lite' if lite else '') + '_lamps', g, [gl[k] for k in GLOW_SLOTS])
    if 'UVMap' not in me2.uv_layers:
        me2.uv_layers.new(name='UVMap')
    return [o, A.obj(me2)]


def floor_uv(me):
    uv = me.uv_layers.new(name='UVMap')
    for lp in me.loops:
        co = me.vertices[lp.vertex_index].co
        uv.data[lp.index].uv = (co.x / 480.0 + 0.5, co.y / 480.0 + 0.5)


def floor_part(kit, lite=False):
    s = bmesh.new()
    build_floor(s, lite)
    lm = _lightmap('altar_pit_floor_light')
    mat = B.material('City5BossPitWetFloor', base=(0.012, 0.013, 0.017), orm=(1.0, 0.16, 0.4), emission=lm if lm else (0.01, 0.015, 0.03), strength=1.0, vcol=False)
    me = kit.mesh_from('pit_floor', s, [mat], recalc=False)
    floor_uv(me)
    o = A.obj(me)
    kit.register_texture('altar_mist', tex_mist, jpeg=False)
    m = bmesh.new()
    build_mist(m, lite)
    mist = B.material('City5BossPitMist', base='altar_mist', orm=(1.0, 1.0, 0.0), emission=(0.26, 0.34, 0.5), strength=0.42, vcol=False, alpha_tex=True, spec=0.0)
    me2 = kit.mesh_from('pit_mist', m, [mist], recalc=False)
    return [o, A.obj(me2)]


# --- Meshing, UVs, lite ------------------------------------------------------------------------------------------------------------------------------------
BUILDERS = {'altar_base': build_base, 'altar_body': build_body, 'altar_helix': build_helix, 'altar_spire': build_spire}
ROWS = {'altar_base': 'base', 'altar_body': 'body', 'altar_helix': 'helix', 'altar_spire': 'spire'}


def make_bmeshes(name):
    s, g = bmesh.new(), bmesh.new()
    BUILDERS[name](s, g)
    return s, g


def smart_uv(o, margin=0.004, angle=62.0):
    me = o.data
    if 'UVMap' not in me.uv_layers:
        me.uv_layers.new(name='UVMap')
    me.uv_layers.active = me.uv_layers['UVMap']
    for x in bpy.context.selected_objects:
        x.select_set(False)
    bpy.context.view_layer.objects.active = o
    o.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=rad(angle), island_margin=margin, area_weight=0.0, correct_aspect=True, scale_to_bounds=False)
    bpy.ops.object.mode_set(mode='OBJECT')
    o.select_set(False)


def tower_part(kit, name, stone_slots, glow_slots):
    """One row's stone mesh (with lightmap UVs) and glow mesh, linked."""
    s, g = make_bmeshes(name)
    out = []
    tail = '_lite' if LITE else ''
    if len(s.verts):
        me = kit.mesh_from(name + tail + '_stone', s, stone_slots)
        o = A.obj(me)
        smart_uv(o, margin=0.006 if LITE else 0.004)
        out.append(o)
    else:
        s.free()
    if len(g.verts):
        # (Keep the glass's hand-laid UVs: they go in a layer named UVMap.)
        me = kit.mesh_from(name + tail + '_glow', g, glow_slots, recalc=name != 'altar_body')
        if 'UVMap' not in me.uv_layers:
            me.uv_layers.new(name='UVMap')
        for p in me.polygons:
            p.use_smooth = False
        out.append(A.obj(me))
    else:
        g.free()
    return out


def lite_row(kit, name, row, objs):
    """The phone's copy of a tower row, built again with LITE on: same outline, fewer sides, no small tracery, its own UVs and 512 bake (_altar_bake.py -- samples lite)."""
    full = sum(kit.tris(o.data) for o in objs)
    for o in objs:
        bpy.data.objects.remove(o)
    use_lite()
    g = glow_mats(kit)
    new = tower_part(kit, name, stone_mats(row), [g[k] for k in GLOW_SLOTS])
    tris = sum(kit.tris(o.data) for o in new)
    print(f'ASSET {name}.lite: {tris} tris ({100 * tris / full:.0f}%) -> {A.export(name + ".lite")}')
    return new


def lite_gantry(kit, name, objs):
    full = sum(kit.tris(o.data) for o in objs)
    for o in objs:
        bpy.data.objects.remove(o)
    use_lite()
    new = gantry_part(kit, name, True)
    tris = sum(kit.tris(o.data) for o in new)
    print(f'ASSET {name}.lite: {tris} tris ({100 * tris / full:.0f}%) -> {A.export(name + ".lite")}')
