"""The three repeating pieces of the alarm spiral, and the shaft they're baked in: deck, inner rail, outer wall, 10 degrees each. Each asset script calls bake_piece() for its own;
all three stand round it, a lap above and below, so the light on it is the shaft's. One lamp set per 10 degrees: a lantern on the kerb, one on the wall, and the cold from the void."""
import math

import _alarm as S
from _alarm import DZ, LAP, RI, RO, SEG, WALL_R, BACK_R, DECK_D, polar


def deck():
    g = S.Geo('spiral_deck_10', ['plate_a', 'plate_b', 'plate_c', 'tread', 'line', 'dark', 'iron'])
    d = 0.04  # a seam's half width
    n = 3
    a = [SEG * i / n for i in range(n + 1)]
    # Under the plates, dark, showing in their seams.
    g.arcbox(RI, RO, 0, SEG, -DECK_D, -0.02, 'dark', n=n, skip=('a0', 'a1', 'in', 'out', 'bot'))
    # The tread along the void side, as the image's dark ribbed band.
    tread_r = RI + 1.7
    g.arcbox(RI, tread_r, 0, SEG, -0.03, 0.0, 'tread', n=n, skip=('a0', 'a1', 'in', 'out', 'bot'))
    # The worn white line beside it: three dashes.
    for k in range(3):
        a0 = SEG * (k + 0.16) / 3
        a1 = SEG * (k + 0.74) / 3
        r0, r1 = tread_r + 0.14, tread_r + 0.46
        g.face((polar(r0, a0, 0.012), polar(r1, a0, 0.012), polar(r1, a1, 0.012), polar(r0, a1, 0.012)), 'line', n=(0, 0, 1))
    # The plates: three runs along the road, their seams staggered. Each its own island: its own shade, and the seams are real.
    runs = [(tread_r + 0.62, RI + 5.2, 0.0, 'plate_a'), (RI + 5.2, RI + 8.7, 0.5, 'plate_b'), (RI + 8.7, RO, 0.25, 'plate_c')]
    for r0, r1, off, base in runs:
        cuts = sorted({0.0, 1.0, off, (off + 0.5) % 1.0})
        for c0, c1 in zip(cuts, cuts[1:]):
            shade = base
            if abs(c0 - off) < 1e-6 and base == 'plate_b':
                shade = 'plate_a'
            if abs(c0 - off) < 1e-6 and base == 'plate_c':
                shade = 'plate_b'
            m = max(1, round((c1 - c0) * n))
            for i in range(m):
                u0, u1 = c0 + (c1 - c0) * i / m, c0 + (c1 - c0) * (i + 1) / m
                a0, a1 = u0 * SEG + (d / 48 if i == 0 else 0), u1 * SEG - (d / 48 if i == m - 1 else 0)
                g.face((polar(r0 + d, a0, 0.0), polar(r1 - d, a0, 0.0), polar(r1 - d, a1, 0.0), polar(r0 + d, a1, 0.0)), shade, n=(0, 0, 1))
    # Under it: what's seen across the void. Edge plates, two girders, a rib with a bracket under the inner edge.
    g.arcbox(RI, RO, 0, SEG, -DECK_D, -0.02, 'iron', n=n, skip=('a0', 'a1', 'top'))
    for r in (RI + 2.0, RO - 2.0):
        g.arcbox(r - 0.3, r + 0.3, 0, SEG, -DECK_D - 0.8, -DECK_D, 'iron', n=n, skip=('a0', 'a1', 'top'), lod=1)
    mid = SEG * 0.5
    ca, sa = math.cos(mid), math.sin(mid)
    zm = mid / SEG * DZ

    def at(r, z):
        return (r * ca, r * sa, z + zm)
    # The arched bracket under the inner edge, the image's far laps' ribs.
    t = 0.2
    nx, ny = -sa * t, ca * t
    pts = [at(RI, -DECK_D), at(RI + 4.2, -DECK_D), at(RI, -DECK_D - 3.0)]
    for sgn in (-1, 1):
        g.face([(p[0] + sgn * nx, p[1] + sgn * ny, p[2]) for p in pts], 'iron', n=(sgn * nx, sgn * ny, 0))
    return g.done()


def rail():
    g = S.Geo('spiral_rail_in_10', ['iron', 'hazard', 'black', 'railpaint'])
    r0 = RI - 0.5
    r1 = RI
    n = 3
    KERB = 0.95
    g.arcbox(r0, r1, 0, SEG, -DECK_D, KERB, 'black', n=n, skip=('a0', 'a1', 'bot'))
    # The hazard: worn yellow blocks on black, both faces (the far laps show theirs across the void), slanted as the image's.
    count = 3
    stripes = 4
    for k in range(stripes):
        for r, lift in ((r1 + 0.012, 1), (r0 - 0.012, -1)):
            a0 = SEG * (k + 0.1) / stripes
            a1 = SEG * (k + 0.6) / stripes
            lean = SEG * 0.08 / stripes * 3
            am = (a0 + a1) / 2
            g.face((polar(r, a0, 0.1), polar(r, a1, 0.1), polar(r, a1 + lean, KERB - 0.08), polar(r, a0 + lean, KERB - 0.08)), 'hazard', lod=0 if lift > 0 else 1,
                   n=(lift * math.cos(am), lift * math.sin(am), 0))
    # Rails: chunky enough to hold at the pixel. Two, on posts every 2.8 m.
    rm = (r0 + r1) / 2
    top = [polar(rm, SEG * i / n, 1.72) for i in range(n + 1)]
    low = [polar(rm, SEG * i / n, 1.3) for i in range(n + 1)]
    g.tube(top, 0.085, 4, 'railpaint')
    g.tube(low, 0.05, 3, 'railpaint', lod=1)
    for k in range(count):
        a = SEG * (k + 0.5) / count
        c, s = polar(rm, a, KERB), polar(rm, a, 1.76)
        g.beam(c, s, 0.11, 0.11, 'iron')
    return g.done()


def wall():
    g = S.Geo('spiral_wall_10', ['wall', 'rust', 'iron', 'pipe', 'dark', 'black'])
    n = 3
    Z0, Z1 = -2.0, LAP - 2.0  # a lap high: the lap above's own wall starts where this stops
    # The face, one sheet: the bake puts everything on it. The back, as the road in sees it.
    g.arcbox(WALL_R, BACK_R, 0, SEG, Z0, Z1, 'wall', n=n, skip=('a0', 'a1', 'top', 'bot'))
    # The gutter's step, along the deck's outer edge.
    g.arcbox(RO, WALL_R, 0, SEG, -0.1, 0.55, 'black', n=n, skip=('a0', 'a1', 'bot', 'out'))
    # Ribs and belts, the shapes that pass at speed: a rib at each seam, belts at 8 and 16, heavier low.
    for a in (0.0,):
        c, s = math.cos(a), math.sin(a)
        for z0, z1, w, proud, p, lod in ((Z0, Z1, 0.9, 0.34, 'iron', 0),):
            g.box(((WALL_R - proud / 2) * c, (WALL_R - proud / 2) * s, (z0 + z1) / 2), (proud, w, z1 - z0), p, lod, rot=S.Matrix.Rotation(a, 3, 'Z'), skip=('+x', '-z', '+z'))
    for z, h, proud, lod in ((7.4, 0.55, 0.22, 0), (15.2, 0.55, 0.22, 1)):
        g.arcbox(WALL_R - proud, WALL_R, 0, SEG, z, z + h, 'iron', n=n, skip=('a0', 'a1', 'out', 'bot') if lod else ('a0', 'a1', 'out'), lod=lod)
    # The fat pipes along the wall, the image's right: half tubes, lit from the road side.
    for z, rp, sides, lod in ((1.35, 0.54, 4, 0), (2.42, 0.5, 4, 0), (3.36, 0.44, 4, 0), (4.1, 0.32, 3, 1), (4.66, 0.24, 3, 1)):
        rr = WALL_R - rp - 0.02
        path = [polar(rr, SEG * i / n, z) for i in range(n + 1)]
        g.tube(path, rp, sides, 'pipe', lod=lod, arc=(math.pi * 0.5, math.pi * 1.5))
    # A clamp over them, once a piece.
    a = SEG * 0.5
    g.box(((WALL_R - 0.5) * math.cos(a), (WALL_R - 0.5) * math.sin(a), 3.2 + a / SEG * DZ), (1.0, 0.32, 4.6), 'iron', 1, rot=S.Matrix.Rotation(a, 3, 'Z'), skip=('+x',))
    # Cables, sagging from bracket to bracket, high up.
    for z, sag, rc, lod in ((11.6, 0.65, 0.09, 0), (12.3, 0.9, 0.07, 1), (10.9, 0.45, 0.06, 1)):
        rr = WALL_R - 0.28
        path = []
        for i in range(4):
            t = i / 3
            path.append(polar(rr, SEG * t, z - sag * 4 * t * (1 - t)))
        g.tube(path, rc, 3, 'dark', lod=lod)
    return g.done()


def lamps(period=SEG, laps=(-1, 0, 1), spread=7):
    """The lanterns the bake's lit by: at each piece's middle, on the kerb and on the wall, low; the cold from the void as the world's."""
    for lap in laps:
        for k in range(-spread, spread + 1):
            a = SEG * (k + 0.5)
            z = lap * LAP + k * DZ + 0.5 * DZ
            S.lamp(((RI + 0.2) * math.cos(a), (RI + 0.2) * math.sin(a), z + 2.3), (1.0, 0.05, 0.03), 55.0)
            S.lamp(((WALL_R - 1.7) * math.cos(a), (WALL_R - 1.7) * math.sin(a), z + 6.5), (1.0, 0.05, 0.035), 300.0, size=0.5)
            # A dull, neutral fill, so steel still reads as steel under the red: the image's walls are brown-grey with red on them.
            S.lamp((48.0 * math.cos(a), 48.0 * math.sin(a), z + 9.0), (0.75, 0.62, 0.58), 150.0, size=2.0, shadow=False)
            # The void's cold, on the inner face and from far below: a soft wash from the shaft's middle.
            S.lamp((16.0 * math.cos(a), 16.0 * math.sin(a), z + 6.0), (0.5, 0.65, 0.95), 240.0, size=3.0, shadow=False)


def context(meshes, target):
    """Copies of the three round the target, for its light and shadow: not exported."""
    out = []
    for lap in (-1, 0, 1):
        for k in range(-7, 8):
            for me in meshes:
                if lap == 0 and k == 0 and me == target:
                    continue
                out.append(S.obj(me, name='ctx', loc=(0, 0, lap * LAP + k * DZ), rot_z=k * SEG))
    return out


def bake_piece(kit, which, size, exposure, tex, matname, rough, metal, samples=48, after=None):
    """Builds the three, lights them, bakes `which`, and leaves only it in the scene on its final material."""
    S.paints(kit)
    for p, red in (('plate_a', 0.09), ('plate_b', 0.09), ('plate_c', 0.09), ('tread', 0.035)):
        S.smears(S.PAINTS[p], red=red)
    built = {'deck': deck(), 'rail': rail(), 'wall': wall()}
    me = built[which]
    o = S.obj(me)
    ctx = context(list(built.values()), me)
    lamps()
    S.world((0.03, 0.04, 0.06))
    S.bake(kit, tex, [o], size=size, exposure=exposure, samples=samples, after=after)
    bpy = S.bpy
    for c in ctx:
        bpy.data.objects.remove(c)
    S.clear_lamps()
    m = S.lit(matname, tex, rough=rough, metal=metal)
    S.final(me, m)
    return o
