"""alarm_stencil: the spiral's level codes, "S-1" to "S-3" over a run of chevrons, and the chevrons alone (art/boss/ASSETS.md, as the image's S-3; as art/core/assets/stencil_levels.py). One object each: stencil_S1, _S2, _S3, stencil_chevrons, a 3.6 m square of worn pale paint at the origin, back centre on the wall's plane (stood off 4 cm), width along X, height along Z, facing +Y. All share one alpha texture. Generic codes only."""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _alarm as S  # noqa: E402

NAME = 'alarm_stencil'
A = S.A
kit = A.begin()
S.paints(kit)
bpy = S.bpy
SIZE = 3.6
OFF = 0.04
CELLS = 2     # 2 x 2 plates
N = 512
SS = 2
GLYPHS = {
    # S, not 5: both ends turn back, and its corners are cut.
    'S': [[(1.0, 7), (4.0, 7), (4.9, 6.1), (4.9, 4.9), (3.45, 4.9), (3.45, 5.45), (3.25, 5.65), (1.7, 5.65), (1.5, 5.45), (1.5, 4.5), (1.7, 4.3), (0.75, 4.3), (0.1, 5.0), (0.1, 6.1)],
          [(1.0, 4.08), (4.05, 4.08), (5, 3.1), (5, 0.9), (4.1, 0), (0.95, 0), (0.1, 0.9), (0.1, 2.1), (1.55, 2.1), (1.55, 1.5), (1.75, 1.3), (3.35, 1.3), (3.55, 1.5), (3.55, 2.55), (3.35, 2.75), (1.0, 2.75)]],
    '-': [[(0.4, 2.9), (4.2, 2.9), (4.2, 4.2), (0.4, 4.2)]],
    '1': [[(2.0, 0), (3.5, 0), (3.5, 7), (2.0, 7)], [(0.5, 4.7), (1.78, 5.1), (1.78, 7), (1.2, 7), (0.5, 6.2)]],
    '2': [[(0.1, 4.8), (0.1, 6.1), (1, 7), (4, 7), (4.9, 6.1), (4.9, 4.2), (2.65, 1.6), (0.6, 1.6), (3.4, 4.7), (3.4, 5.45), (3.2, 5.65), (1.8, 5.65), (1.6, 5.45), (1.6, 4.8)],
          [(0.1, 0), (4.9, 0), (4.9, 1.35), (0.1, 1.35)]],
    '3': [[(0.2, 7), (4, 7), (4.9, 6.1), (4.9, 4.5), (4.1, 3.7), (3.1, 3.7), (3.4, 4.3), (3.4, 5.45), (3.2, 5.65), (0.2, 5.65)],
          [(1.3, 4.0), (1.3, 2.9), (3.3, 2.9), (3.5, 2.7), (3.5, 1.5), (3.3, 1.3), (0.1, 1.3), (0.1, 0), (4, 0), (5, 0.95), (5, 3.0), (4.1, 3.9), (3.6, 4.0)]],
}


def fill(mask, poly, x0, y0, sx, sy):
    pts = [(x0 + x * sx, y0 - y * sy) for x, y in poly]
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    c0, c1 = int(min(xs)), int(max(xs)) + 2
    r0, r1 = int(min(ys)), int(max(ys)) + 2
    cc, rr = np.meshgrid(np.arange(c0, c1) + 0.5, np.arange(r0, r1) + 0.5)
    inside = np.zeros(cc.shape, bool)
    for (ax, ay), (bx, by) in zip(pts, pts[1:] + pts[:1]):
        cond = (ay > rr) != (by > rr)
        xint = (bx - ax) * (rr - ay) / (by - ay + 1e-9) + ax
        inside ^= cond & (cc < xint)
    mask[r0:r1, c0:c1] = np.maximum(mask[r0:r1, c0:c1], inside.astype(np.float32))


def blur(a, passes):
    out = a
    for _ in range(passes):
        out = (out * 2 + np.roll(out, 1, 0) + np.roll(out, -1, 0) + np.roll(out, 1, 1) + np.roll(out, -1, 1)) / 6
    return out


PLATES = ['S-1', 'S-2', 'S-3', None]


def tex_stencil():
    H = N * SS
    px = H / CELLS / SIZE
    paint = np.zeros((H, H), np.float32)
    for idx, text in enumerate(PLATES):
        cx, cy = (idx % CELLS) * H / CELLS, (idx // CELLS) * H / CELLS
        # Chevrons, a run of five leaning the way the road goes, beneath the code (or alone, large).
        if text:
            th = 1.75
            sy = th / 7 * px
            sx = sy * 0.92
            ws = [max(x for p in GLYPHS[ch] for x, _ in p) for ch in text]
            total = sum(ws) + 0.7 * (len(text) - 1)
            pen = cx + (SIZE * px - total * sx) / 2
            base = cy + (0.25 + th) * px
            for ch, w in zip(text, ws):
                for poly in GLYPHS[ch]:
                    fill(paint, poly, pen, base, sx, sy)
                pen += (w + 0.7) * sx
            cz, ch_h, count = cy + 2.42 * px, 0.72, 5
        else:
            cz, ch_h, count = cy + 0.9 * px, 1.8, 4
        cw = (SIZE - 0.5) / count
        for k in range(count):
            x0 = cx + (0.25 + k * cw) * px
            b = 0.34 * cw * px
            d = 0.45 * cw * px
            h = ch_h * px
            poly_top = [(x0, cz), (x0 + b, cz), (x0 + b + d, cz + h / 2), (x0 + d, cz + h / 2)]
            poly_bot = [(x0 + d, cz + h / 2), (x0 + b + d, cz + h / 2), (x0 + b, cz + h), (x0, cz + h)]
            for pl in (poly_top, poly_bot):
                fill(paint, [(p[0], -p[1]) for p in pl], 0, 0, 1, 1)
    paint = paint.reshape(N, SS, N, SS).mean(axis=(1, 3))
    rng = np.random.default_rng(405)
    soft = blur(paint, 2)
    fog = blur(paint, 14)
    specks = blur((rng.random((N, N)) < np.clip(fog * 0.5, 0, 0.5)).astype(np.float32), 1)
    wear = np.clip(1.0 - 1.1 * kit.smoothstep(0.66, 0.77, kit.vnoise(N, 14, 171, 4)) - 0.9 * kit.smoothstep(0.7, 0.78, kit.vnoise(N, 48, 172, 2)), 0, 1)
    wear *= 0.8 + 0.2 * kit.vnoise(N, 28, 176, 3)
    runs = np.zeros((N, N), np.float32)
    for _ in range(110):
        c = int(rng.uniform(0, N))
        r0 = int(rng.uniform(0, N))
        runs[r0:r0 + int(rng.uniform(14, 62)), c] = rng.uniform(0.3, 0.9)
    wear *= 1 - 0.7 * runs
    alpha = np.clip(soft, 0, 1) * wear * 0.96
    alpha = np.maximum(alpha, fog * 0.16 * (0.45 + 0.55 * kit.vnoise(N, 24, 173, 2)))
    alpha = np.maximum(alpha, specks * 0.36 * (1 - soft))
    rgb = np.array([0.78, 0.76, 0.72], np.float32) * (0.82 + 0.3 * kit.vnoise(N, 16, 174, 3))[..., None]
    return np.clip(np.dstack([rgb, alpha]), 0, 1)


kit.register_texture('alarm_stencil', tex_stencil, jpeg=False)
mat = S.B.material('City5BossAlarmStencil', base='alarm_stencil', orm=(1.0, 0.85, 0.0), emission='alarm_stencil', strength=0.4, vcol=False, alpha_tex=True, spec=0.2)
objs = []
INSET = 1.5 / N
for idx, nm in enumerate(('stencil_S1', 'stencil_S2', 'stencil_S3', 'stencil_chevrons')):
    c, r = idx % CELLS, idx // CELLS
    u0, u1 = c / CELLS + INSET, (c + 1) / CELLS - INSET
    v0, v1 = 1 - (r + 1) / CELLS + INSET, 1 - r / CELLS - INSET
    bm = S.bmesh.new()
    uvl = bm.loops.layers.uv.new('UVMap')
    hs = SIZE / 2
    # Viewed from +Y, +X is on the viewer's left: u runs against x, or the code would read backwards.
    f = bm.faces.new([bm.verts.new(p) for p in ((hs, OFF, -hs), (-hs, OFF, -hs), (-hs, OFF, hs), (hs, OFF, hs))])
    f.normal_update()
    if f.normal.y < 0:
        f.normal_flip()
    for lp in f.loops:
        co = lp.vert.co
        lp[uvl].uv = (u0 + (hs - co.x) / SIZE * (u1 - u0), v0 + (co.z + hs) / SIZE * (v1 - v0))
    me = bpy.data.meshes.new(nm)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    objs.append(S.obj(me, nm))
tris = A._check(kit, NAME, 40 * 4)
# A wall behind them, for the still only.
g = S.Geo('ContextWall', ['wall'])
g.face([(-14, 0, -5), (14, 0, -5), (14, 0, 12), (-14, 0, 12)], 'wall', n=(0, 1, 0))
wm = g.done()
wo = S.obj(wm, 'ContextWall')
for k, o in enumerate(objs):
    o.location = (6.0 - k * 4.0, 0, 3.0)
S.lamp((1, 6, 5), (0.8, 0.42, 0.36), 900.0, 1.0)
S.world((0.06, 0.06, 0.07))
S.bake(kit, 'alarm_stencil_ctx', [wo], size=256, exposure=1.2, samples=16)
S.clear_lamps()
S.final(wm, S.lit('City5BossStencilContextWall', 'alarm_stencil_ctx'))
A.still(NAME, eye=(3.0, 9.5, 2.0), look_at=(0, 0, 3.0), fov=70.0, ambient=(0.02, 0.025, 0.04))
bpy.data.objects.remove(wo)
bpy.data.meshes.remove(wm)
for o in objs:
    o.location = (0, 0, 0)
path = A.export(NAME)
print(f'ASSET {NAME}: {tris} tris (budget 40 each), {os.path.getsize(path)} bytes -> {path}')
