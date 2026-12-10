"""The boss's tiling sets: for each, <set>.jpg (sRGB colour), <set>_n.jpg (OpenGL normal), <set>_orm.jpg (R occlusion, G roughness, B metal).
512 x 512, 4 m to an image (art/boss/assets/_bossmats.py UV_PER_M). Every step wraps. Sources are in LICENSES.md, kept out of the repo, in a folder
of <asset id>/{col,nor,rough,ao,metal}.jpg (the 1k maps).

    python3 -I art/boss/tex/build-boss-tex.py <sources> [set ...]

Metalness stays low on anything meant to take painted light: the site has no lamps, and three's diffuse is base * (1 - metal), so a truly metal surface
shows the vertex colours' spill only through the environment. Names with Wet get almost no environment at all (zone-city.tsx), and would go black.
"""
import os
import sys

import numpy as np
from PIL import Image
from scipy import ndimage as ni

SRC = sys.argv[1]
ONLY = sys.argv[2:]
OUT = os.path.dirname(os.path.abspath(__file__))
N = 1024
REC = np.array([0.2126, 0.7152, 0.0722], np.float32)


def lum(a):
    return a @ REC if a.ndim == 3 else a


def blur(a, s):
    return ni.gaussian_filter(a, (s, s, 0) if a.ndim == 3 else (s, s), mode='wrap')


def hp(a, s):
    return a - blur(a, s)


def seam_ratio(a):
    """Edge step against the ordinary step between neighbouring rows and columns: about 1 means it tiles."""
    g = lum(a)
    edge = (np.abs(g[0] - g[-1]).mean() + np.abs(g[:, 0] - g[:, -1]).mean()) / 2
    inner = (np.abs(g[1:] - g[:-1]).mean() + np.abs(g[:, 1:] - g[:, :-1]).mean()) / 2
    return float(edge / max(inner, 1e-6))


def seam_free(a, w=70):
    n = a.shape[0]
    r = np.linspace(0, 1, n, endpoint=False)
    e = np.minimum(r, 1 - r) * n / w
    m = np.clip(np.minimum.outer(e, e), 0, 1)
    m = m * m * (3 - 2 * m)
    if a.ndim == 3:
        m = m[..., None]
    return a * m + np.roll(a, (n // 2, n // 2), (0, 1)) * (1 - m)


def load(aid, kind, rep=1, grey=False):
    im = Image.open(os.path.join(SRC, aid, kind + '.jpg')).convert('L' if grey else 'RGB')
    size = N // rep
    if im.size != (size, size):
        im = im.resize((size, size), Image.LANCZOS)
    a = np.asarray(im, np.float32) / 255
    if seam_ratio(a) > 1.6:
        a = seam_free(a)
    return np.tile(a, (rep, rep) + ((1,) if a.ndim == 3 else ()))


def nor(aid, rep=1, k=1.0):
    """A photo's normal map as x, y, z, with its slope scaled by k."""
    n = load(aid, 'nor', rep) * 2 - 1
    n[..., :2] *= k
    return n


def mix_n(*ns):
    """Normals added as slopes."""
    x = sum(n[..., 0] / np.maximum(n[..., 2], 0.2) for n in ns)
    y = sum(n[..., 1] / np.maximum(n[..., 2], 0.2) for n in ns)
    return np.stack((x, y, np.ones_like(x)), -1)


def flat(n, amount):
    """Water in the low spots: its slope goes."""
    o = n.copy()
    o[..., :2] *= (1 - amount)[..., None]
    return o


def from_height(h, k):
    """Tangent normal of a height field. Rows go down the image, v goes up it: green is up, as OpenGL's."""
    gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) / 2
    gy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) / 2
    return np.stack((-gx * k, gy * k, np.ones_like(h)), -1)


def fbm(seed, beta=1.6, lo=1.5, ax=(1, 1)):
    """Periodic clouds, 0..1 by rank."""
    rng = np.random.default_rng(seed)
    f0 = np.fft.fftfreq(N)[:, None] * N * ax[0]
    f1 = np.fft.rfftfreq(N)[None, :] * N * ax[1]
    r = np.hypot(f0, f1)
    amp = np.where(r >= lo, 1 / np.maximum(r, 1) ** beta, 0)
    x = np.fft.irfft2(amp * (rng.normal(size=amp.shape) + 1j * rng.normal(size=amp.shape)), s=(N, N))
    o = np.empty(N * N, np.float32)
    o[np.argsort(x.ravel())] = np.linspace(0, 1, N * N, dtype=np.float32)
    return o.reshape(N, N)


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def delit(a, s=120):
    l = np.maximum(blur(lum(a), s), 1e-3)
    return a * (l.mean() / l)[..., None]


def norm01(m, lo=2, hi=98):
    a, b = np.percentile(m, [lo, hi])
    return np.clip((m - a) / max(b - a, 1e-5), 0, 1)


def run_down(m, length):
    """Mask m runs down the tile (rows increase), wrapped."""
    k = np.exp(-np.arange(N, dtype=np.float32) / length)
    k /= k.sum()
    return np.fft.irfft(np.fft.rfft(m, axis=0) * np.fft.rfft(k)[:, None], n=N, axis=0).astype(np.float32)


def rustness(aid, rep=1):
    a = load(aid, 'col', rep)
    return norm01(blur(a[..., 0] - a[..., 2], 1.2), 4, 96)


def stains(seed, length=130, lo=0.5, hi=0.9):
    """Broad water marks running down: slow clouds, not a comb. 0..1."""
    return norm01(blur(run_down(smooth(lo, hi, fbm(seed, 2.5, 2, ax=(1, 0.55))), length), 3))


def tint(g, rgb):
    return g[..., None] * np.array(rgb, np.float32)


def tone(a, target):
    return a * (target / lum(a).mean())


def down(a):
    return (a[::2, ::2] + a[1::2, ::2] + a[::2, 1::2] + a[1::2, 1::2]) / 4


def write(name, a, q):
    im = Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8))
    p = os.path.join(OUT, name + '.jpg')
    tmp = p + '.tmp.jpg'
    im.save(tmp, quality=q, subsampling=0, optimize=True)
    os.replace(tmp, p)  # (Eleven other agents are reading this folder.)
    return os.path.getsize(p) // 1024


def save(name, col, n=None, ao=None, rough=None, metal=None):
    """Set down to 512: colour in linear light, normals renormalised. Occlusion's squeezed towards white, it's a hint here."""
    lin = down(np.clip(col, 0, 1) ** 2.2)
    sizes = [write(name, lin ** (1 / 2.2), 87)]
    if n is not None:
        v = down(n)
        v = v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-5)
        sizes.append(write(name + '_n', v * 0.5 + 0.5, 86))
    if rough is not None:
        o = np.ones((N, N), np.float32) if ao is None else ao
        m = np.zeros((N, N), np.float32) if metal is None else metal
        sizes.append(write(name + '_orm', down(np.stack((o, np.clip(rough, 0.04, 1), np.clip(m, 0, 1)), -1)), 86))
    print(name, 'KB', sizes, 'mean sRGB %.3f' % lum(lin ** (1 / 2.2)).mean(), 'rough %.2f' % (rough.mean() if rough is not None else -1), 'seam %.2f' % seam_ratio(lin ** (1 / 2.2)), flush=True)


def ao_of(aid, rep=1, lift=0.45):
    return 1 - (1 - load(aid, 'ao', rep, grey=True)) * (1 - lift)


# --- The road. Near black, cold, a broken film of water. Tyre lines and lane lines are the deck's own.
def wet_asphalt():
    a = 'asphalt_track'
    base = lum(delit(load(a, 'col', 2)))
    base = norm01(base, 0.5, 99.5) * 0.9 + 0.1
    blotch = lum(hp(load('Asphalt025C', 'col'), 90))
    water = smooth(0.25, 0.9, fbm(11, 2.6, 1.5) * 0.8 + 0.2 * norm01(blur(lum(load('Asphalt025C', 'rough')), 6)))
    g = base * (1 + 1.4 * blotch) * (0.84 + 0.32 * fbm(12, 2.2, 2)) * (1 - 0.18 * water)
    col = tone(tint(g, (0.86, 0.9, 1.0)), 0.115)
    r = norm01(load(a, 'rough', 2, grey=True))
    rough = (0.2 + 0.2 * r) * (1 - water) + 0.13 * water  # Shallow: at a grazing look a stronger film repeats as a cowhide across the road.
    n = flat(mix_n(nor(a, 2, 1.1), nor('Asphalt025C', 1, 0.5)), water * 0.92)
    save('wet_asphalt', col, n, ao_of(a, 2, 0.5), rough, None)


# --- Big wet plates, scuffed, with rust running from the seams: the spiral's deck, the armoury's floor.
def wet_plate():
    a = 'metal_plate_02'
    src = delit(load(a, 'col'))
    g = norm01(lum(src), 0.5, 99.5) * 0.8 + 0.2
    runs = norm01(run_down(rustness('MetalPlates013') ** 2.2, 45))
    water = smooth(0.25, 0.9, fbm(21, 2.6, 1.5))
    col = tint(g * (0.86 + 0.28 * fbm(22, 2.2, 2)) * (1 - 0.12 * water), (0.84, 0.88, 0.96))
    col = col * (1 - 0.5 * runs[..., None]) + tint(g, (0.3, 0.17, 0.09)) * 0.5 * runs[..., None]
    col = tone(col, 0.17)
    r = norm01(load(a, 'rough', grey=True))
    rough = (0.24 + 0.24 * r + 0.14 * runs) * (1 - water) + 0.17 * water
    n = flat(mix_n(nor(a, 1, 1.3), nor('MetalPlates013', 1, 0.4)), water * 0.8)
    save('wet_plate', col, n, ao_of(a), rough, 0.28 * (1 - runs))


# --- Diamond tread, for seams and walkways.
def tread_plate():
    a = 'DiamondPlate008C'
    src = lum(load(a, 'col'))
    g = norm01(src - blur(src, 40), 0.5, 99.5)
    ao = load(a, 'ao', grey=True)
    runs = norm01(run_down(rustness('MetalPlates013') ** 2, 40))
    water = smooth(0.25, 0.9, fbm(31, 2.6, 1.5))
    col = tint((0.25 + 0.75 * g) * ao ** 1.5 * (0.86 + 0.28 * fbm(32, 2.2, 2)), (0.86, 0.88, 0.94))
    col = col * (1 - 0.4 * runs[..., None]) + tint(g + 0.15, (0.3, 0.17, 0.09)) * 0.4 * runs[..., None]
    col = tone(col, 0.15)
    rough = (0.26 + 0.24 * norm01(load(a, 'rough', grey=True))) * (1 - water) + 0.18 * water
    save('tread_plate', col, flat(nor(a, 1, 1.4), water * 0.5), ao_of(a, 1, 0.3), rough, 0.3 * (1 - runs))


# --- The ring's barrier faces and wet walls.
def barrier_concrete():
    a = 'concrete_wall_007'
    g = lum(delit(load(a, 'col')))
    g = g + 0.8 * lum(hp(load('concrete_floor_worn_001', 'col'), 12))
    dark = norm01(blur(lum(load('dirty_concrete', 'col')), 50) - blur(lum(load('dirty_concrete', 'col')), 1.5))
    runs = stains(41)
    g = g * (1 - 0.35 * dark) * (1 - 0.28 * runs)
    col = tone(tint(g, (0.95, 0.96, 0.98)), 0.25)
    rough = (0.5 + 0.28 * norm01(load(a, 'rough', grey=True))) * (1 - 0.45 * runs)
    save('barrier_concrete', col, mix_n(nor(a, 1, 1.0), nor('concrete_floor_worn_001', 1, 0.4)), ao_of(a), rough, None)


# --- Amber and black, four stripes to the tile (half a metre each): bold enough to hold at pixel 7. The stripes are generated, the wear's found.
def hazard_worn():
    y, x = np.mgrid[0:N, 0:N] / N
    p = ((x + y) * 4) % 1.0
    stripe = smooth(0.0, 0.012, p) * (1 - smooth(0.5, 0.512, p))
    stripe = stripe.astype(np.float32)
    chips = norm01(1 - lum(load('PaintedMetal012', 'col')), 40, 99)
    chips = np.maximum(smooth(0.25, 0.6, chips), smooth(0.8, 0.9, rustness('rusty_metal_04')) * smooth(0.45, 0.7, fbm(51, 1.8, 3)))
    grime = lum(delit(load('dirty_concrete', 'col')))
    grime = norm01(grime)
    amber = np.array((0.74, 0.54, 0.09), np.float32)
    black = np.array((0.075, 0.07, 0.065), np.float32)
    paint = stripe[..., None] * amber + (1 - stripe[..., None]) * black
    paint = paint * (0.55 + 0.7 * grime[..., None])
    runs = norm01(run_down(rustness('MetalPlates013') ** 2, 55))
    paint = paint * (1 - 0.6 * runs[..., None])
    under = lum(load('rust_coarse_01', 'col'))
    under = tint(norm01(under) * 0.8 + 0.2, (0.27, 0.19, 0.13))
    col = paint * (1 - chips[..., None]) + under * chips[..., None]
    rough = (0.42 + 0.2 * grime) * (1 - chips) + 0.72 * chips
    n = mix_n(nor('PaintedMetal012', 1, 1.0), flat(nor('rust_coarse_01', 1, 0.8), 1 - chips))
    save('hazard_worn', col, n, None, rough, 0.25 * chips)


# --- The cathedral's dressed stone: large cold grey blocks, water down them.
def gothic_stone():
    a = 'stone_block_wall'
    g = norm01(lum(delit(load(a, 'col'), 160)), 0.5, 88) * 0.85 + 0.15
    ao = load(a, 'ao', grey=True)
    g = g * norm01(ao, 1, 80) ** 1.6 * 0.8 + 0.08 * g  # The joints go dark: the photo's are pale, and white lines shimmer.
    runs = stains(61, 150)
    col = tint(g * (0.88 + 0.24 * fbm(62, 2.3, 2)) * (1 - 0.3 * runs), (0.88, 0.91, 1.0))
    col = tone(col, 0.27)
    rough = (0.56 + 0.3 * norm01(load(a, 'rough', grey=True))) * (1 - 0.4 * runs)
    save('gothic_stone', col, nor(a, 1, 1.3), ao_of(a, 1, 0.35), rough, None)


# --- The same stone in shadow and wet: below the road, the piers' feet, the inside of the niches. Rougher coursing, near black.
def dark_stone():
    a = 'castle_wall_slates'
    g = norm01(lum(delit(load(a, 'col'), 160)), 0.5, 99.5) * 0.9 + 0.1
    runs = stains(71, 110)
    col = tone(tint(g * (1 - 0.3 * runs), (0.86, 0.9, 1.0)), 0.11)
    rough = (0.42 + 0.34 * norm01(load(a, 'rough', grey=True))) * (1 - 0.5 * runs)
    save('dark_stone', col, nor(a, 1, 1.2), ao_of(a, 1, 0.3), rough, None)


# --- The saints: pale weathered stone, no coursing, dark in the runs.
def saint_stone():
    a = 'plaster_grey_04'
    g = lum(delit(load(a, 'col'), 200))
    g = g + 0.4 * lum(hp(load('sandstone_cracks', 'col'), 10))
    g = norm01(g, 0.3, 99.7) * 0.4 + 0.6
    runs = stains(81, 160, 0.6, 0.92)
    col = tone(tint(g * (1 - 0.2 * runs), (1.0, 0.97, 0.9)), 0.5)
    rough = (0.56 + 0.2 * norm01(load(a, 'rough', grey=True))) * (1 - 0.25 * runs)
    save('saint_stone', col, mix_n(nor(a, 1, 0.8), nor('sandstone_cracks', 1, 0.6)), ao_of('sandstone_cracks', 1, 0.5), rough, None)


# --- Worn cast iron: nearly black, pitted, rust in its pits, a dull bare shine where it's rubbed.
def cast_iron():
    pits = norm01(lum(hp(load('rust_coarse_01', 'col'), 14)), 1, 99)
    flake = norm01(lum(load('rusty_metal_04', 'col')), 1, 99)
    rust = blur(smooth(0.5, 0.95, rustness('rusty_metal_04')), 2) * smooth(0.35, 0.75, fbm(91, 2.0, 3))
    rubbed = smooth(0.72, 0.92, fbm(92, 1.8, 4)) * (1 - rust)
    g = (0.5 + 0.5 * pits) * (0.82 + 0.3 * flake)
    col = tint(g, (0.82, 0.84, 0.88)) * (1 + 0.9 * rubbed[..., None])
    col = col * (1 - 0.8 * rust[..., None]) + tint(0.55 + 0.6 * pits, (0.62, 0.34, 0.17)) * 0.8 * rust[..., None]
    col = tone(col, 0.1)
    rough = np.clip(0.38 + 0.25 * (1 - pits) + 0.3 * rust - 0.14 * rubbed, 0, 1)
    metal = 0.55 * (1 - rust) + 0.1 * rubbed
    save('cast_iron', col, mix_n(nor('rust_coarse_01', 1, 1.2), nor('rusty_metal_04', 1, 0.8)), ao_of('rust_coarse_01', 1, 0.4), rough, metal)


# --- The shrine's plates: as -reliquary-sheet: dull brown-gold paint, rust through it, grime in long runs.
def worn_plate():
    a = 'rusty_metal_03'
    src = delit(load(a, 'col'), 100)
    l = lum(src)
    l = l / l.mean()
    keep = 0.22
    col = src / lum(src).mean() * keep + tint(0.7 + 0.3 * l, (0.92, 0.82, 0.66)) * (1 - keep)
    runs = norm01(run_down(rustness('MetalPlates013') ** 2, 80))
    col = col * (1 - 0.28 * blur(runs, 4)[..., None]) * (0.82 + 0.36 * fbm(101, 2.2, 2))[..., None]
    col = tone(col, 0.3)
    r = norm01(load(a, 'rough', grey=True))
    rough = 0.42 + 0.34 * r
    bare = smooth(0.8, 0.95, fbm(102, 1.8, 5))
    col = col * (1 - 0.6 * bare[..., None]) + tint(0.4 + 0.3 * l, (0.62, 0.52, 0.36)) * 0.6 * bare[..., None]
    save('worn_plate', col, mix_n(nor(a, 1, 1.0), nor('MetalPlates013', 1, 0.4)), ao_of(a), rough - 0.15 * bare, 0.2 + 0.4 * bare)


# --- Candle wax. No CC0 source: the drips are generated, only the grain's found. Curtains hang from the image's top, so v runs up them; thick drips run with a bead at their end.
def candle_wax():
    rng = np.random.default_rng(111)
    h = fbm(112, 2.2, 3, ax=(1, 0.12)) * 0.5  # Curtains: slow, across and along.
    y, x = np.mgrid[0:N, 0:N].astype(np.float32)
    for _ in range(70):
        x0, y0 = rng.uniform(0, N, 2)
        length = rng.uniform(90, 480)
        w = rng.uniform(10, 26)
        wob = rng.uniform(0, 6.28)
        dy = (y - y0) % N
        cx = x0 + 9 * np.sin(dy / length * 5 + wob)
        dx = (x - cx + N / 2) % N - N / 2
        t = np.clip(dy / length, 0, 1)
        width = w * (0.6 + 0.4 * smooth(0.82, 1.0, t))
        body = np.exp(-(dx / width) ** 2) * (dy <= length) * (0.55 + 0.45 * t)
        tip = np.exp(-(dx / (width * 1.15)) ** 2 - ((dy - length) / (width * 1.25)) ** 2) * (dy > length)
        h = h + 0.4 * (body + tip)
    h = blur(h, 1.5).astype(np.float32)
    h = norm01(h, 1, 99.5)
    grain = lum(hp(load('plaster_grey_04', 'col'), 10))
    crease = smooth(0.3, 0.05, h)  # Only the deepest creases go dark: it's pale wax all over, ivory, warmer where thin.
    warm = np.array((0.94, 0.87, 0.7), np.float32)
    low = np.array((0.8, 0.66, 0.44), np.float32)
    t = smooth(0.15, 0.7, h)[..., None]
    col = low * (1 - t) + warm * t
    col = col * (1 + 0.35 * grain[..., None]) * (1 - 0.22 * blur(crease, 3)[..., None])
    rough = 0.42 - 0.14 * smooth(0.3, 0.8, h) + 0.2 * crease
    n = mix_n(from_height(h, 30.0), nor('plaster_grey_04', 1, 0.25))
    save('candle_wax', col, n, None, rough, None)


# --- Stained glass, generated: leaded cells, for the dome's tiers and any window without saints. Cold blue, ice, violet, a little white. It's an emission image.
def stained_glass():
    rng = np.random.default_rng(121)
    g = 12
    pts = (np.stack(np.meshgrid(np.arange(g), np.arange(g), indexing='ij'), -1).reshape(-1, 2) + 0.5 + rng.uniform(-0.38, 0.38, (g * g, 2))) * (N / g)
    wrap = np.concatenate([pts + np.array((i, j)) * N for i in (-1, 0, 1) for j in (-1, 0, 1)])
    from scipy.spatial import cKDTree
    yy, xx = np.mgrid[0:N, 0:N]
    q = np.stack((yy.ravel(), xx.ravel()), -1).astype(np.float32)
    d, idx = cKDTree(wrap).query(q, k=2)
    edge = (d[:, 1] - d[:, 0]).reshape(N, N).astype(np.float32)
    cell = (idx[:, 0] % (g * g)).reshape(N, N)
    pal = np.array(((0.03, 0.09, 0.55), (0.04, 0.16, 0.72), (0.1, 0.3, 0.9), (0.3, 0.55, 0.95), (0.62, 0.82, 1.0), (0.2, 0.1, 0.62), (0.34, 0.16, 0.72), (0.92, 0.95, 1.0)), np.float32)
    weights = np.array((0.18, 0.22, 0.16, 0.14, 0.11, 0.07, 0.06, 0.06))
    col = pal[rng.choice(len(pal), g * g, p=weights)][cell]
    # Each pane's own unevenness, then the lead.
    col = col * (0.78 + 0.44 * fbm(122, 1.3, 8))[..., None]
    col = col * (0.82 + 0.3 * norm01(lum(hp(load('plaster_grey_04', 'col'), 30))))[..., None]
    lead = smooth(5.0, 9.0, edge)[..., None]
    save('stained_glass', col * lead + 0.008 * (1 - lead))


SETS = {f.__name__: f for f in (wet_asphalt, wet_plate, tread_plate, barrier_concrete, hazard_worn, gothic_stone, dark_stone, saint_stone, cast_iron, worn_plate, candle_wax, stained_glass)}
for name, fn in SETS.items():
    if not ONLY or name in ONLY:
        fn()
