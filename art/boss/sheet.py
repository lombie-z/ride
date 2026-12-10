"""Puts the look on art/boss/blockout.py's raw stills (fog to the arena's dark blue, bloom), a copy at the scene's pixel (1/7), and makes the drawings and the contact sheet with the
user's images beside the stills: python3 art/boss/sheet.py -> art/renders/boss/{shot}.png, {shot}-px7.png, plan.png, elevation.png, profile.png, sheet.png."""
import json
import math
import os
import sys

sys.dont_write_bytecode = True
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import road as R  # noqa: E402

ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
OUT = os.path.join(ROOT, 'art', 'renders', 'boss')
RAW = os.path.join(OUT, 'raw')
REF = os.path.join(ROOT, 'art', 'reference')
FOG_RING = np.array([0.03, 0.05, 0.1])
FOG_RUN = np.array([0.05, 0.015, 0.02])
ORDER = ['a0', 'a1', 'a2', 'a3', 'b', 'c', 'c2', 'd', 'd2', 'e1', 'e2', 'e3', 'f', 'g', 'h', 'i', 'j', 'j3', 'j2', 'k', 'o', 'o2']
EXTRA_REFS = {'d2': 'concept-boss-reliquary-ride'}
try:
    F = ImageFont.truetype('/System/Library/Fonts/Menlo.ttc', 15)
    FB = ImageFont.truetype('/System/Library/Fonts/Menlo.ttc', 22)
except OSError:
    F = FB = ImageFont.load_default()
BG, INK, DIM = (12, 15, 22), (225, 232, 240), (90, 102, 120)
COL = {1: (120, 200, 255), 2: (150, 255, 170), 3: (255, 210, 110)}


def rc(d, ps, **kw):
    (a, b), (c, e) = ps
    d.rectangle((min(a, c), min(b, e), max(a, c), max(b, e)), **kw)


def post(shot):
    img = np.asarray(Image.open(os.path.join(RAW, shot + '.png')).convert('RGB'), float) / 255.0
    f = np.asarray(Image.open(os.path.join(RAW, shot + '-fog.png')).convert('L'), float)[..., None] / 255.0
    col = FOG_RUN if shot in ('a2', 'a3', 'b') else FOG_RING
    c = img * (1 - f * 0.85) + col * f * 0.85
    glow = np.clip(c - 0.55, 0, 1) * 2.0
    im = Image.fromarray((np.clip(glow, 0, 1) * 255).astype(np.uint8))
    g1 = np.asarray(im.filter(ImageFilter.GaussianBlur(5)), float) / 255.0
    g2 = np.asarray(im.filter(ImageFilter.GaussianBlur(24)), float) / 255.0
    c = c + g1 * 0.6 + g2 * 0.7
    return Image.fromarray((np.clip(c, 0, 1) * 255).astype(np.uint8))


def pix(im, k=7):
    w, h = im.size
    return im.resize((w // k, h // k), Image.NEAREST).resize((w // k * k, h // k * k), Image.NEAREST)


def label(im, text, ref=False):
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, im.size[0], 24), fill=(40, 30, 10) if ref else (0, 0, 0))
    d.text((8, 3), text, fill=(255, 225, 150) if ref else (215, 228, 245), font=F)
    return im


def ref_tile(name, W, H):
    return label(Image.open(os.path.join(REF, name + '.webp')).convert('RGB').resize((W, H), Image.LANCZOS), 'YOURS: ' + name.replace('concept-boss-', ''), True)


def sheet():
    meta = json.load(open(os.path.join(RAW, 'titles.json')))
    titles, refs = meta['titles'], meta['refs']
    W, H = 640, 360
    tiles = []
    used = set()
    for shot in ORDER:
        if not os.path.exists(os.path.join(RAW, shot + '.png')):
            continue
        im = post(shot)
        im.save(os.path.join(OUT, shot + '.png'))
        pix(im).save(os.path.join(OUT, shot + '-px7.png'))
        if shot == 'j':
            # Each leg's circle pinned on its joint, its size from its distance: what the rhythm game draws over phase three.
            tp = os.path.join(RAW, 'j-targets.json')
            if os.path.exists(tp):
                drawn = im.convert('RGB').copy()
                d = ImageDraw.Draw(drawn)
                f = 360 / math.tan(math.radians(R.VIEW_FOV) / 2)
                for t in json.load(open(tp)):
                    x, y, rr = t['x'] * drawn.size[0], t['y'] * drawn.size[1], 2.4 * f / max(t['dist'], 1)
                    d.ellipse((x - rr, y - rr, x + rr, y + rr), outline=(255, 170, 60), width=4)
                    d.ellipse((x - rr * 1.6, y - rr * 1.6, x + rr * 1.6, y + rr * 1.6), outline=(255, 120, 40), width=1)
                drawn.save(os.path.join(OUT, 'j-circles.png'))
        ref = refs.get(shot)
        if ref:
            tiles.append(ref_tile(ref, W, H))
            used.add(ref)
        tiles.append(label(im.resize((W, H), Image.LANCZOS), titles.get(shot, shot)))
        if shot == 'j' and os.path.exists(os.path.join(OUT, 'j-circles.png')):
            tiles.append(label(Image.open(os.path.join(OUT, 'j-circles.png')).convert('RGB').resize((W, H), Image.LANCZOS), 'a circle pinned on each leg, by its world position'))
        if shot == 'd2':
            tiles.append(label(pix(post('d2')).resize((W, H), Image.NEAREST), 'the same at the pixel (1/7): the niche, the visor'))
    # The plan, and the drawings, at the end, the plan image beside them.
    tiles.append(ref_tile('concept-boss-plan', W, H))
    for n, t in (('plan', 'plan: true size'), ('elevation', 'section through the ring: true size')):
        p = os.path.join(OUT, n + '.png')
        if os.path.exists(p):
            im = Image.open(p).convert('RGB')
            s = min(W / im.size[0], (H - 24) / im.size[1])
            th = Image.new('RGB', (W, H), BG)
            r = im.resize((int(im.size[0] * s), int(im.size[1] * s)), Image.LANCZOS)
            th.paste(r, ((W - r.size[0]) // 2, 24))
            tiles.append(label(th, t))
    cols = 4
    rows = (len(tiles) + cols - 1) // cols
    s = Image.new('RGB', (cols * W, rows * H), (8, 10, 14))
    for i, t in enumerate(tiles):
        s.paste(t, ((i % cols) * W, (i // cols) * H))
    s.save(os.path.join(OUT, 'sheet.png'))
    print('sheet', len(tiles), 'tiles', s.size)


def plan():
    g = R.get_run()
    S = 2.1
    # (Ring-local; the run comes in from below left.)
    x0, x1, y0, y1 = -600.0, 320.0, -340.0, 320.0
    W, H = int((x1 - x0) * S), int((y1 - y0) * S)
    px = lambda x, y: ((x - x0) * S, H - (y - y0) * S)  # noqa: E731
    im = Image.new('RGB', (W, H), BG)
    d = ImageDraw.Draw(im)

    def ring(r, col, w=1):
        p = [px(r * math.cos(a), r * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 361)]
        d.line(p, fill=col, width=w)

    for r in (R.SHELL_R, R.NICHE_R):
        ring(r, (70, 76, 90))
    ring(R.WALL_R, (150, 160, 180), 2)
    ring(R.PIT_R, (120, 130, 160), 2)
    for lv, dd in R.LEVELS.items():
        for off in (-R.ROAD_W, R.ROAD_W):
            ring(dd['R'] + off, COL[lv], 2)
        ring(dd['R'] - R.LANE, tuple(c // 3 for c in COL[lv]))
        ring(dd['R'] + R.LANE, tuple(c // 3 for c in COL[lv]))
    ring(R.ALTAR_BASE_R + 6, (140, 170, 240), 2)
    ring(R.ALTAR_BODY_R, (140, 170, 240))
    for deg in (0, 90, 180, 270):
        a = math.radians(deg)
        c, s = math.cos(a), math.sin(a)
        n = (-s * R.LANE, c * R.LANE)
        for o in (1, -1):
            d.line([px(R.PIT_R * c + o * n[0], R.PIT_R * s + o * n[1]), px(48 * c + o * n[0], 48 * s + o * n[1])], fill=(200, 200, 210), width=1)
    for deg in (45, 135, 225, 315):
        a = math.radians(deg)
        d.line([px(R.PIT_R * math.cos(a), R.PIT_R * math.sin(a)), px(48 * math.cos(a), 48 * math.sin(a))], fill=(110, 110, 120), width=2)
    for a in R.ARCS.values():
        if a.kind != 'ramp':
            continue
        s = a.sam
        up = a.to_level > a.level
        col = (255, 200, 40) if up else (255, 120, 60)
        d.line([px(x, y) for x, y in zip(s['x'], s['y'])], fill=col, width=5)
        x, y, z, h, _r, _s = R.arc_at(a, a.length * 0.5)
        q = px(x, y)
        d.text((q[0] + 6, q[1] - 8), ('up' if up else 'down'), fill=col, font=F)
    # Wreck, gates.
    x, y, _z, _h, _r, _s = R.arc_at('L2.out', R.lane_r(2, 'out') * R.WRECK_THETA)
    q = px(x, y)
    d.rectangle((q[0] - 14, q[1] - 14, q[0] + 14, q[1] + 14), outline=(255, 160, 80), width=2)
    d.text((q[0] + 18, q[1] - 26), 'wreck / end stop', fill=(255, 160, 80), font=F)
    # The run, in this frame.
    ring_u, ring_v = g['ring']['u'], g['ring']['v']
    pts = [px(u - ring_u, v - ring_v) for u, v in zip(g['u'], g['v'])]
    d.line(pts, fill=(255, 90, 80), width=2)
    # The chamber.
    cu, cv = 92.0 - ring_u, 0.0 - ring_v
    p = [px(cu + 130 * math.cos(a), cv + 130 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 121)]
    d.line(p, fill=(70, 120, 90), width=1)
    q = px(cu, cv)
    d.text((q[0] - 40, q[1] - 8), 'core chamber', fill=(90, 150, 110), font=F)
    for key, t in (('door', 'armoury'), ('wall', 'portal')):
        pu = float(np.interp(g['p'][key], g['plan'], g['axis_u']))
        pv = float(np.interp(g['p'][key], g['plan'], g['axis_v']))
        q = px(pu - ring_u, pv - ring_v)
        d.ellipse((q[0] - 5, q[1] - 5, q[0] + 5, q[1] + 5), outline=INK, width=2)
        d.text((q[0] - 10, q[1] + 8), t, fill=INK, font=F)
    # Direction.
    q = px(0, R.LEVELS[3]['R'] + 42)
    d.text((q[0] - 90, q[1]), '<- travel, anticlockwise', fill=INK, font=F)
    d.text((16, 12), 'PLAN. L1 blue, L2 green, L3 gold; ramps yellow up, orange down; red the alarm run.', fill=INK, font=FB)
    bx = px(-580, -320)
    d.line([bx, (bx[0] + 100 * S, bx[1])], fill=INK, width=3)
    d.text((bx[0], bx[1] - 22), '100 m', fill=INK, font=F)
    im.save(os.path.join(OUT, 'plan.png'))


def elevation():
    S = 4.0
    x0, x1, z0, z1 = -20.0, 300.0, -50.0, 200.0
    W, H = int((x1 - x0) * S) + 60, int((z1 - z0) * S) + 120
    px = lambda r, z: (40 + (r - x0) * S, 80 + (z1 - z) * S)  # noqa: E731
    im = Image.new('RGB', (W, H), BG)
    d = ImageDraw.Draw(im)
    for z in range(-40, 200, 20):
        q = px(x0, z)
        d.line([q, (W - 10, q[1])], fill=(26, 32, 42))
        d.text((6, q[1] - 8), str(z), fill=DIM, font=F)
    # Floor, altar.
    d.line([px(0, R.FLOOR_Z), px(R.WALL_R, R.FLOOR_Z)], fill=(120, 130, 150), width=3)
    alt = [(R.ALTAR_BASE_R + 6, -40), (R.ALTAR_BASE_R + 6, 0), (R.ALTAR_BASE_R - 12, 16), (R.ALTAR_BODY_R + 4, 16), (R.ALTAR_BODY_R, 24), (R.ALTAR_BODY_R - 1.5, 62), (R.ALTAR_BODY_R - 4, 92), (R.ALTAR_BODY_R - 8, 100), (9, 104), (6, 128), (3, 146), (0.3, R.ALTAR_TOP)]
    d.line([px(r, z) for r, z in alt], fill=(140, 170, 240), width=3)
    d.text(px(30, 112), f'altar {R.ALTAR_TOP:.0f} over L1', fill=(140, 170, 240), font=F)
    # Gantry, rim.
    d.line([px(R.ALTAR_BASE_R + 4, 0), px(R.PIT_R, 0)], fill=(200, 200, 210), width=3)
    d.text(px(66, 8), 'gantry', fill=(200, 200, 210), font=F)
    d.line([px(R.PIT_R, -40), px(R.PIT_R, 1)], fill=(90, 100, 120), width=2)
    for lv, dd in R.LEVELS.items():
        rc(d, [px(dd['R'] - R.ROAD_W, dd['z']), px(dd['R'] + R.ROAD_W, dd['z'] - 2.5)], fill=COL[lv])
        d.text(px(dd['R'] - 18, dd['z'] + 12), f'L{lv} R{dd["R"]:.0f}', fill=COL[lv], font=F)
        for off in (-8, 8):
            d.line([px(dd['R'] + off, dd['z'] - 2.5), px(dd['R'] + off, R.FLOOR_Z)], fill=(70, 78, 92), width=2)
    for lv, r in R.RISER.items():
        d.line([px(r, R.LEVELS[lv]['z']), px(r, R.LEVELS[lv + 1]['z'])], fill=(120, 130, 150), width=2)
    # Wall, dome.
    d.line([px(R.WALL_R, R.FLOOR_Z), px(R.WALL_R, R.SPRING_Z)], fill=(170, 180, 200), width=3)
    rc(d, [px(R.WALL_R, 60), px(R.NICHE_R, R.SPRING_Z)], outline=(120, 130, 150), width=2)
    rc(d, [px(R.NICHE_R, 25), px(R.SHELL_R, 115)], outline=(70, 78, 92), width=1)
    dome = [(r, R.SPRING_Z + (R.DOME_Z - R.SPRING_Z) * math.sqrt(max(0, 1 - (r / R.WALL_R) ** 2))) for r in np.linspace(R.WALL_R, R.OCULUS_R, 40)]
    d.line([px(r, z) for r, z in dome], fill=(170, 180, 200), width=3)
    d.text(px(100, 192), f'dome {R.DOME_Z:.0f} over L1, springs at {R.SPRING_Z:.0f}', fill=(170, 180, 200), font=F)
    # The shrine on L2.out, and a statue, and the spider and rider to scale.
    S_ = R.SHRINE
    rs = R.lane_r(2, 'out')
    zs = R.LEVELS[2]['z']
    rc(d, [px(rs - S_['w'] / 2, zs), px(rs + S_['w'] / 2, zs + S_['h'])], outline=(255, 170, 90), width=2)
    d.text(px(rs - 6, zs + S_['h'] + 6), 'shrine', fill=(255, 170, 90), font=F)
    d.line([px(rs - 4, zs + S_['niche_floor']), px(rs + 1, zs + S_['niche_floor'])], fill=(255, 80, 60), width=2)
    rt = R.WALL_R + 10
    rc(d, [px(rt - 3.5, 62.5), px(rt + 3.5, 100)], outline=(200, 200, 205), width=2)
    d.text(px(rt - 14, 112), 'saint', fill=(200, 200, 205), font=F)
    ri = R.lane_r(1, 'in')
    rc(d, [px(ri - 0.6, 0), px(ri + 0.6, 2.4)], fill=(255, 255, 255))
    d.text(px(ri - 22, -4), 'rider', fill=INK, font=F)
    # Phase three: the spider over L2, and what's gone.
    r2, z2 = R.LEVELS[2]['R'], R.LEVELS[2]['z']
    q = (255, 120, 130)
    for side in (-1, 1):
        d.line([px(r2 + side * 3, z2 + 10), px(r2 + side * 11, z2 + 20), px(r2 + side * 20, z2 - 8)], fill=q, width=2)
    d.text(px(r2 - 12, z2 + 24), 'spider (phase 3)', fill=q, font=F)
    d.line([px(r2 - R.ROAD_W - R.OUTRIGGER, z2 - 8), px(r2 + R.ROAD_W + R.OUTRIGGER, z2 - 8)], fill=(90, 110, 90), width=2)
    d.text((16, 12), 'SECTION, true size. Radius across, height up, z 0 on L1. No deck is over another.', fill=INK, font=FB)
    im.save(os.path.join(OUT, 'elevation.png'))


def profile():
    g = R.get_run()
    L = g['length']
    W, H = 1700, 520
    zmin = float(g['z'].min()) - 12
    pe = lambda s, z: (60 + s / L * (W - 90), 70 + (6 - z) / (6 - zmin) * (H - 110))  # noqa: E731
    im = Image.new('RGB', (W, H), BG)
    d = ImageDraw.Draw(im)
    for z in range(0, int(zmin) - 1, -20):
        q = pe(0, z)
        d.line([(60, q[1]), (W - 30, q[1])], fill=(26, 32, 42))
        d.text((10, q[1] - 9), str(z), fill=DIM, font=F)
    pts = [pe(s, z) for s, z in zip(g['fx'], g['fly'])]
    d.line(pts, fill=(255, 90, 80), width=3)
    for name, s in (('leap', g['air'][0][0]), ('spiral', g['s_helix0']), ('foot', g['s_helix1']), ('door', g['s_door']), ('HALT', g['stop_s']), ('shutter', g['s_shutter']), ('exit', g['s_exit']), ('wall', g['s_wall']), ('L3', L)):
        z = float(np.interp(s, g['fx'], g['z']))
        q = pe(s, z)
        d.ellipse((q[0] - 5, q[1] - 5, q[0] + 5, q[1] + 5), outline=INK, width=2)
        d.text((q[0] - 12, q[1] + 8), name, fill=INK, font=F)
    for s in g['gates']:
        q = pe(s, float(np.interp(s, g['fx'], g['z'])))
        d.line([(q[0], q[1] - 14), (q[0], q[1])], fill=(255, 210, 90), width=3)
    for s in g['traps']:
        q = pe(s, float(np.interp(s, g['fx'], g['z'])))
        d.line([(q[0], q[1]), (q[0], q[1] + 14)], fill=(120, 200, 255), width=3)
    d.text((16, 12), f'THE ALARM RUN. {L:.0f} m; {g["stop_s"]:.0f} m to the halt, {g["stop_s"] / R.SPEED["run"]:.0f} s at {R.SPEED["run"]:.0f} m/s. Height over the plaza. Gates up, traps down.', fill=INK, font=FB)
    im.save(os.path.join(OUT, 'profile.png'))


if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    plan()
    elevation()
    profile()
    sheet()
