"""The boss's flipbooks, in art/sprites' format (art/sprites/NOTES.md): 1024 x 1024, 8-bit grey, 8 x 8 frames of 128, density in linear. All generated: see NOTES.md.
Uses art/core/fx/build-fx.py's sheet (drawn at twice the size, the same 7 px gutter) and its small smoke solver.

    python3 -I art/boss/fx/build-boss-fx.py [out] [names...]
"""
import importlib.util
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ni

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = sys.argv[1] if len(sys.argv) > 1 else HERE
_spec = importlib.util.spec_from_file_location('core_fx', os.path.join(HERE, '..', '..', 'core', 'fx', 'build-fx.py'))
core = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(core)
Sheet, periodic, fluid_step = core.Sheet, core.periodic, core.fluid_step
TAU = math.tau


def jag(a, b, rng, rough, depth):
    """Midpoint displacement between two points, as a list of points."""
    pts = [np.array(a, float), np.array(b, float)]
    for d in range(depth):
        new = [pts[0]]
        for p, q in zip(pts[:-1], pts[1:]):
            n = np.array((q[1] - p[1], p[0] - q[0]))
            new += [(p + q) / 2 + n * rng.normal(0, rough), q]
        pts = new
    return pts


def draw(S, i, pts, w, a0, a1=None):
    n = len(pts) - 1
    a1 = a0 if a1 is None else a1
    for k in range(n):
        p, q = pts[k], pts[k + 1]
        S.streak(i, p[0], p[1], q[0], q[1], w, a0 + (a1 - a0) * k / n, a0 + (a1 - a0) * (k + 1) / n)


def bolt(S, i, a, b, rng, w=0.0075, power=2.6, branches=5, rough=0.2):
    """A jagged line, with shorter forks off it that fade to their tips."""
    pts = jag(a, b, rng, rough, 5)
    draw(S, i, pts, w, power)
    L = np.hypot(*(np.array(b) - np.array(a)))
    for _ in range(branches):
        k = rng.integers(2, len(pts) - 3)
        d = pts[k + 1] - pts[k]
        ang = math.atan2(d[1], d[0]) + rng.choice((-1, 1)) * rng.uniform(0.35, 1.0)
        ln = L * rng.uniform(0.1, 0.32)
        e = pts[k] + ln * np.array((math.cos(ang), math.sin(ang)))
        sub = jag(pts[k], e, rng, 0.22, 3)
        draw(S, i, sub, w * 0.62, power * 0.62, power * 0.12)


def glow(S, amount, sigma):
    """Light round the lines: drawn into the density, so it goes through the same tint."""
    S.frames += amount * ni.gaussian_filter(S.frames, (0, sigma * 2, sigma * 2))


def strikes(S, seed, fire, hold=(2, 5)):
    """Each strike holds for a few frames and dies; a new one replaces it. So it never reads as a slide."""
    rng = np.random.default_rng(seed)
    i = 0
    while i < 64:
        n = int(rng.integers(hold[0], hold[1] + 1))
        fire(i, rng)
        peak = S.frames[i].copy()
        for k in range(1, n):
            if i + k < 64:
                S.frames[i + k] += peak * 0.6 ** k
        i += n


def arc_crackle():
    """A loop. Between the card's left and right middles: taser tines, stalk to stalk, saint to altar. Stretch it as long as it needs to go."""
    S = Sheet()

    def fire(i, rng):
        for _ in range(rng.integers(1, 3)):
            y0, y1 = 0.5 + rng.normal(0, 0.02, 2)
            bolt(S, i, (0.09, y0), (0.91, y1), rng, power=rng.uniform(1.8, 3.0), branches=int(rng.integers(3, 8)))
    strikes(S, 301, fire)
    glow(S, 0.5, 5)
    return S.finish(curve=1.0, peak=0.75)


def arc_burst():
    """A loop. Short arcs out from the card's centre: an arc point on the halo, the altar, a stalk."""
    S = Sheet()

    def fire(i, rng):
        a0 = rng.uniform(0, TAU)
        for k in range(rng.integers(3, 7)):
            a = a0 + k * TAU / 6 + rng.normal(0, 0.45)
            ln = rng.uniform(0.2, 0.39)
            bolt(S, i, (0.5, 0.5), (0.5 + ln * math.cos(a), 0.5 + ln * math.sin(a)), rng, power=rng.uniform(1.6, 2.8), branches=int(rng.integers(1, 4)), rough=0.24)
        S.blob(i, 0.5, 0.5, 0.03, 3.0)
    strikes(S, 311, fire)
    glow(S, 0.55, 6)
    return S.finish(curve=1.0, peak=0.8)


def arc_strike():
    """One shot, top to bottom: the leader finds its way down over 4 frames, the flash, two restrikes, gone by frame 40. The rest is black: stop it there."""
    S = Sheet()
    rng = np.random.default_rng(321)
    pts = jag((0.5, 0.08), (0.5 + rng.normal(0, 0.07), 0.92), rng, 0.2, 6)
    forks = []
    for _ in range(9):
        k = rng.integers(4, len(pts) - 6)
        ang = math.pi / 2 + rng.choice((-1, 1)) * rng.uniform(0.35, 1.1)
        ln = rng.uniform(0.1, 0.34)
        forks.append((k, jag(pts[k], pts[k] + ln * np.array((math.cos(ang), math.sin(ang))), rng, 0.22, 4)))
    n = len(pts) - 1

    def body(i, a, w=0.0085, upto=1.0):
        m = max(1, int(n * upto))
        draw(S, i, pts[:m + 1], w, a)
        for k, f in forks:
            if k < m:
                draw(S, i, f, w * 0.6, a * 0.6, a * 0.1)

    for i in range(4):
        body(i, 1.3, upto=(i + 1) / 4)
    env = {4: 5.0, 5: 3.4, 6: 2.0, 7: 1.0, 8: 0.5, 9: 0.25, 13: 3.6, 14: 1.8, 15: 0.8, 16: 0.35, 22: 2.2, 23: 1.0, 24: 0.45, 25: 0.2}
    for i, a in env.items():
        body(i, a, 0.0105 if a > 3 else 0.0085)
    glow(S, 0.6, 7)
    # The afterimage in the air.
    after = ni.gaussian_filter(S.frames[4], 6 * 2)
    for i in range(10, 40):
        S.frames[i] += after * 0.14 * (1 - (i - 10) / 30) ** 2
    return S.finish(curve=1.0, peak=0.8)


def flame_stream():
    """A loop: the fire gun's jet, out of the card's left middle towards +u. Three noises scrolled along it by whole tiles, so it loops exactly."""
    s = 128 * 2
    S = Sheet()
    a = periodic(401, s, 1.6, 2, 34, ax=(0.45, 1.5))  # Long along the jet (u, the columns), quick across it.
    b = periodic(402, s, 1.5, 4, 60, ax=(0.5, 1.6))
    wy = periodic(403, s, 2.2, 1, 12, ax=(0.8, 1))
    yy, xx = np.mgrid[0:s, 0:s].astype(np.float32)
    x, y = xx / s, yy / s
    for i in range(64):
        t = i / 64
        d0 = int(round(3 * s * t))
        d1 = int(round(5 * s * t))
        d2 = int(round(2 * s * t))
        W = np.roll(wy, d2, 1)
        off = (W * 0.065 + 0.012 * np.sin(TAU * (2 * t - 2.5 * x))) * np.clip(x / 0.5, 0.05, 1)
        length = 0.86 + 0.03 * math.sin(TAU * 3 * t) + 0.02 * math.sin(TAU * 7 * t)
        u = np.clip(x - 0.08, 0, 1) / (length - 0.08)
        r = 0.024 + 0.16 * np.clip(u, 0, 1) ** 0.75
        core_ = np.exp(-(((y - 0.5 - off) / r) ** 2))
        env = np.clip(u / 0.02, 0, 1) * (1 - np.clip((u - 0.45) / 0.55, 0, 1) ** 1.6)
        n = 0.62 * np.roll(a, d0, 1) + 0.38 * np.roll(b, d1, 1)
        # Near the nozzle it's solid; further on, the noise eats it into tongues.
        eat = np.clip(u, 0, 1) ** 0.9
        f = core_ * env * np.clip(1.05 - eat * (0.45 - 0.5 * n), 0, 2)
        S.frames[i] = np.clip(f, 0, None) ** 1.25 * 2.8
    S.frames = ni.gaussian_filter(S.frames, (0, 0.9, 0.9))
    return S.finish(curve=1.0, peak=0.9)


def candle_flame():
    """A loop: one flame, base near the frame's bottom, flickering by whole-cycle sines and two quick dips. Darker at the wick. Also the fire gun's pilot, tinted blue."""
    s = 128 * 2
    S = Sheet()
    rng = np.random.default_rng(411)
    yy, xx = np.mgrid[0:s, 0:s].astype(np.float32)
    x, y = xx / s, yy / s
    base = 0.82
    ph = rng.uniform(0, TAU, 12)

    def wave(t, cycles, amps, off):
        return sum(am * math.sin(TAU * c * t + ph[(off + j) % 12]) for j, (c, am) in enumerate(zip(cycles, amps)))

    for i in range(64):
        t = i / 64
        dip = 0.75 * math.exp(-((((t - 0.31 + 0.5) % 1 - 0.5) / 0.018) ** 2)) + 0.6 * math.exp(-((((t - 0.74 + 0.5) % 1 - 0.5) / 0.012) ** 2))
        H = 0.6 * (1 + wave(t, (3, 7, 13), (0.07, 0.05, 0.03), 0)) * (1 - 0.32 * dip)
        W = 0.098 * (1 + wave(t, (5, 11), (0.05, 0.04), 3)) * (1 + 0.15 * dip)
        lean = wave(t, (2, 5, 9), (0.05, 0.035, 0.02), 6)
        q = np.clip((base - y) / H, 0, 1)  # 0 at the wick, 1 at the tip.
        cx = 0.5 + lean * q * q + 0.016 * q * np.sin(TAU * (2.4 * q - 6 * t))
        w = W * np.sqrt(np.maximum(q, 1e-4)) * (1 - q) ** 0.72 * 1.75 + 1e-4
        inside = (y < base) * (q < 1)
        d = np.exp(-(((x - cx) / w) ** 2)) * inside
        wick = np.exp(-(((x - 0.5) / 0.04) ** 2 + ((y - base + 0.05) / 0.055) ** 2))
        f = d * (0.28 + 1.5 * np.clip(q / 0.3, 0, 1) ** 0.8) * (1 - 0.72 * wick)
        S.frames[i] = f * 1.35
        S.blob(i, 0.5, base - 0.03, 0.022, 0.32)  # The blue foot, where the site's ramp gives it.
    S.frames = ni.gaussian_filter(S.frames, (0, 1.1, 1.1))
    # Its own small glow.
    S.frames += 0.12 * ni.gaussian_filter(S.frames, (0, 18, 18))
    return S.finish(curve=1.0, peak=0.75)


def particles(S, n, seed, life, fn):
    """Each particle lives a share of the loop, at its own phase, with time wrapped: so it loops exactly."""
    rng = np.random.default_rng(seed)
    p = fn(rng, n)
    t0 = rng.random(n)
    life_ = rng.uniform(life[0], life[1], n)
    for i in range(64):
        t = i / 64
        age = ((t - t0) % 1) / life_
        for k in np.nonzero(age < 1)[0]:
            p.draw(S, i, k, age[k], life_[k])


class Spark:
    def __init__(self, rng, n, x0, y0, ang, spread, spd, g, floor=None):
        self.x0, self.y0 = x0 + rng.normal(0, 0.008, n), y0 + rng.normal(0, 0.008, n)
        a = np.radians(rng.normal(ang, spread, n))
        s = rng.lognormal(0, 0.42, n) * spd
        self.vx, self.vy = np.cos(a) * s, -np.sin(a) * s
        self.g, self.floor = g, floor
        self.a = rng.lognormal(0, 0.5, n) * 1.5
        self.w = rng.lognormal(-5.15, 0.3, n)

    def at(self, k, T):
        x = self.x0[k] + self.vx[k] * T
        y = self.y0[k] + self.vy[k] * T + 0.5 * self.g * T * T
        if self.floor and y > self.floor:
            # One bounce: the time it reached the floor, then a lower arc.
            vy, g, h = self.vy[k], self.g, self.floor - self.y0[k]
            Th = (-vy + math.sqrt(max(vy * vy + 2 * g * h, 0))) / g
            dt = T - Th
            x = self.x0[k] + self.vx[k] * (Th + dt * 0.6)
            y = self.floor + (-(vy + g * Th) * 0.38) * dt + 0.5 * g * dt * dt
            y = min(y, self.floor)
        return x, y


def sparks_burst():
    """One shot: a flash, then sparks thrown up and out of the card's lower middle, falling with one bounce. Gate slams, the wreck's fall, the boost's misfire."""
    S = Sheet()
    rng = np.random.default_rng(421)
    n = 240
    p = Spark(rng, n, 0.5, 0.74, 90, 42, 1.25, 2.2, floor=0.84)
    life = rng.uniform(0.32, 1.0, n)
    for i in range(64):
        T = i / 63
        Tp = max(T - 1.4 / 63, 0)
        for k in range(n):
            q = T / life[k]
            if q >= 1:
                continue
            x, y = p.at(k, T)
            xp, yp = p.at(k, Tp)
            S.streak(i, xp, yp, x, y, p.w[k], p.a[k] * 0.25 * (1 - q) ** 0.6, p.a[k] * (1 - q) ** 0.6)
    for i, a in ((0, 7.0), (1, 4.0), (2, 2.0), (3, 0.9), (4, 0.4)):
        S.blob(i, 0.5, 0.74, 0.045, a)
        S.blob(i, 0.5, 0.74, 0.02, a * 2)
    return S.finish(curve=1.0, peak=0.8)


def sparks_grind():
    """A loop: a steady spray of sparks thrown towards +u from the card's lower left, as metal drags on the road: behind the tracks, the misfiring boost, a leg's foot."""
    S = Sheet()
    rng = np.random.default_rng(431)
    n = 520
    p = Spark(rng, n, 0.13, 0.76, 28, 15, 1.5, 2.6, floor=0.86)
    t0 = rng.random(n)
    # Bunched a little in time, so it spits rather than pours: whole cycles of the loop.
    t0 = (t0 + 0.04 * np.sin(TAU * 5 * t0)) % 1
    life = rng.uniform(0.14, 0.42, n)
    for i in range(64):
        t = i / 64
        for k in range(n):
            age = (t - t0[k]) % 1
            if age >= life[k]:
                continue
            T = age * 1.1
            Tp = max(T - 1.5 / 64, 0)
            x, y = p.at(k, T)
            xp, yp = p.at(k, Tp)
            f = (1 - age / life[k]) ** 0.7
            S.streak(i, xp, yp, x, y, p.w[k] * 0.9, p.a[k] * 0.2 * f, p.a[k] * 0.95 * f)
        S.blob(i, 0.13, 0.76, 0.03, 1.0 + 0.5 * math.sin(TAU * 9 * t))
    return S.finish(curve=1.0, peak=0.8)


def smoke_layer(seed, source, n=256, buoy=0.03, sub=4):
    rng = np.random.default_rng(seed)
    u = np.zeros((n, n), np.float32)
    v = np.zeros((n, n), np.float32)
    d = np.zeros((n, n), np.float32)
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    r = yy / n
    sponge = np.clip(r / 0.14, 0, 1) * np.clip((0.97 - r) / 0.04, 0, 1)
    sponge = (sponge * sponge * (3 - 2 * sponge)) ** 0.08
    rr = xx / n
    sponge2 = np.clip(rr / 0.08, 0, 1) * np.clip((0.92 - rr) / 0.08, 0, 1)
    sponge2 = (sponge2 * sponge2 * (3 - 2 * sponge2)) ** 0.08
    frames = []
    state = source(rng, xx, yy, n)
    for i in range(64):
        for j in range(sub):
            tt = (i + j / sub) / 63
            d, u, v = state(tt, d, u, v)
            v -= buoy * d
            u, v, d = fluid_step(u, v, d, 0.6, 0.55, n)
            u *= 0.995 * sponge * sponge2
            v *= 0.995 * sponge * sponge2
            d *= 0.998 * sponge * sponge2
        frames.append(d.copy())
    return frames


def steam_jet():
    """One shot: a hard jet to +u out of the card's left middle, gone by the last frame: a hydraulic ram venting. Six planes of the solver, turned on their sides."""
    def source(rng, xx, yy, n):
        ph = rng.uniform(0, 6.28, 3)
        off = rng.normal(0, 13)
        stop = rng.uniform(0.28, 0.48)
        power = rng.uniform(11, 24)

        def state(tt, d, u, v):
            on = np.clip(tt / 0.01, 0, 1) * np.clip((stop - tt) / 0.07, 0, 1)
            if on > 0:
                cx = n * 0.5 + off + 5 * math.sin(tt * 70 + ph[0])
                src = np.exp(-(((xx - cx) / 6.0) ** 2 + ((yy - n * 0.9) / 5.0) ** 2))
                d = np.maximum(d, src * on)
                v = v * (1 - src) - src * on * power
                u = u + src * on * 7 * math.sin(tt * 170 + ph[1])
            return d, u, v
        return state

    layers = [smoke_layer(501 + k, source, buoy=0.012) for k in range(6)]
    S = Sheet()
    for i in range(64):
        t = i / 63
        f = sum(l[i] for l in layers) / 6 * 1.9 * np.clip((1.0 - t) / 0.5, 0, 1) ** 1.2
        f = np.rot90(f, -1)  # Bottom of the frame to its left: up becomes +u.
        S.frames[i] = ni.zoom(f, S.s / f.shape[0], order=1, mode='grid-wrap', grid_mode=True)
    S.frames = ni.gaussian_filter(S.frames, (0, 1.0, 1.0))
    return S.finish(curve=0.85, peak=0.55)


def dust_burst():
    """One shot: a deck coming down. A wide low blast, out and up, that hangs and thins. Grit thrown out of it. Heavy, with a lumpier top than steam."""
    def source(rng, xx, yy, n):
        ph = rng.uniform(0, 6.28, 4)
        m = int(rng.integers(5, 9))
        xs = rng.uniform(0.2, 0.8, m)
        ws = rng.uniform(8, 20, m)
        pw = rng.uniform(6, 20, m)

        def state(tt, d, u, v):
            on = np.clip(tt / 0.008, 0, 1) * np.clip((0.1 - tt) / 0.04, 0, 1)
            if on > 0:
                for k in range(m):
                    cx = n * xs[k]
                    src = np.exp(-(((xx - cx) / ws[k]) ** 2 + ((yy - n * 0.86) / 8.0) ** 2))
                    d = np.maximum(d, src * on)
                    v = v * (1 - src) - src * on * pw[k]
                    u = u + src * on * (cx - n * 0.5) * 0.28
            return d, u, v
        return state

    layers = [smoke_layer(601 + k, source, buoy=0.008) for k in range(5)]
    S = Sheet()
    for i in range(64):
        t = i / 63
        f = sum(l[i] for l in layers) / 5 * 3.0 * np.clip((1.0 - t) / 0.6, 0, 1) ** 1.1
        S.frames[i] = ni.zoom(f, S.s / f.shape[0], order=1, mode='grid-wrap', grid_mode=True)
    S.frames = ni.gaussian_filter(S.frames, (0, 1.0, 1.0))
    rng = np.random.default_rng(611)
    n = 70
    a = np.radians(rng.normal(90, 42, n))
    s = rng.lognormal(0.1, 0.35, n) * 1.3
    x0 = 0.5 + rng.normal(0, 0.12, n)
    w = rng.lognormal(-5.5, 0.35, n)
    for i in range(1, 48):
        T = i / 63
        Tp = T - 1 / 63
        for k in range(n):
            xa, ya = x0[k] + math.cos(a[k]) * s[k] * Tp, 0.84 - math.sin(a[k]) * s[k] * Tp + 1.6 * Tp * Tp
            xb, yb = x0[k] + math.cos(a[k]) * s[k] * T, 0.84 - math.sin(a[k]) * s[k] * T + 1.6 * T * T
            if yb < 0.9:
                S.streak(i, xa, ya, xb, yb, w[k], 0.45 * (1 - i / 48))
    return S.finish(curve=0.8, peak=0.7)


def debris_fall():
    """A loop: dark chunks tumbling down the card, big ones slow to pass and few, grit between. Each falls a whole number of times a loop and turns a whole number of turns, so it loops exactly.
    Tint it near black, premultiplied, so it reads as a silhouette against the haze, as -spider's does."""
    s = 128 * 2
    frames = np.zeros((64, s, s), np.float32)
    rng = np.random.default_rng(701)
    n = 54
    size = np.concatenate((rng.uniform(0.05, 0.095, 8), rng.uniform(0.02, 0.045, 20), rng.uniform(0.006, 0.015, n - 28)))
    x0 = rng.uniform(0.12, 0.88, n)
    drift = rng.normal(0, 0.02, n)
    falls = rng.choice((1, 2), n, p=(0.6, 0.4))
    phase = rng.random(n)
    turns = rng.choice((-2, -1, 1, 2), n)
    a0 = rng.uniform(0, TAU, n)
    polys = []
    for k in range(n):
        m = int(rng.integers(5, 8))
        ang = np.sort(rng.uniform(0, TAU, m))
        polys.append((ang, rng.uniform(0.55, 1.0, m), rng.uniform(0.45, 1.0)))
    span = 1.3
    for i in range(64):
        im = np.zeros((s, s), np.float32)
        for sub in range(3):  # Three stops inside a frame: a little motion blur.
            t = (i + sub / 3) / 64
            layer = Image.new('L', (s, s), 0)
            dr = ImageDraw.Draw(layer)
            for k in range(n):
                y = ((phase[k] + t * falls[k]) % 1) * span - 0.15
                x = x0[k] + drift[k] * math.sin(TAU * t * falls[k] + a0[k])
                ang, rad, sq = polys[k]
                rot = a0[k] + TAU * turns[k] * t
                c, sn = math.cos(rot), math.sin(rot)
                pts = []
                for a, r in zip(ang, rad):
                    px, py = math.cos(a) * r * size[k], math.sin(a) * r * size[k] * sq
                    pts.append(((x + px * c - py * sn) * s, (y + px * sn + py * c) * s))
                dr.polygon(pts, fill=255)
            im += np.asarray(layer, np.float32) / 255 / 3
        frames[i] = im
    S = Sheet()
    S.frames = frames * 2.6
    return S.finish(curve=1.0, peak=0.5)


def strand_sheet(seed, n, w_range, cycles, speed_fall, thick_tip, keep, top=0.09, wax=False):
    """Viscous drips from the card's top. Each column has a whole number of cycles a loop: the strand lengthens, its bead swells, tears off and falls, the strand draws back."""
    S = Sheet()
    rng = np.random.default_rng(seed)
    xs = (np.arange(n) + 0.5 + rng.uniform(-0.3, 0.3, n)) / n * 0.8 + 0.1
    w = rng.uniform(*w_range, n)
    cyc = rng.choice(cycles, n)
    ph = rng.random(n)
    reach = rng.uniform(0.34, 0.74, n) * rng.choice((0.4, 0.7, 1.0), n)
    sway = rng.uniform(0, TAU, n)
    lip = [(x, rng.uniform(0.012, 0.03) if wax else rng.uniform(0.006, 0.016)) for x in np.arange(0.05, 0.96, 0.02)]
    for i in range(64):
        t = i / 64
        for k in range(n):
            p = (ph[k] + t * cyc[k]) % 1
            x0 = xs[k]
            sw = 0.006 * math.sin(TAU * t + sway[k])
            if p < 0.72:
                q = p / 0.72
                L = reach[k] * q ** 1.8
                tear = None
            else:
                q = (p - 0.72) / 0.28
                L = reach[k] * (keep + (1 - keep) * (1 - q) ** 3)
                tear = q
            # The strand, narrowing away from the top.
            y1 = top + L
            steps = max(int(L / 0.008), 1)
            for j in range(steps):
                a, b = j / steps, (j + 1) / steps
                wid = w[k] * (1 - 0.72 * a)
                S.streak(i, x0 + sw * a, top + L * a, x0 + sw * b, top + L * b, wid, 0.9)
            if tear is None:
                S.blob(i, x0 + sw, y1, w[k] * (0.9 + thick_tip * q), 2.4)
            else:
                y = top + reach[k] + speed_fall * tear * tear
                if y < 0.97:
                    yb = y - 0.03 - 0.1 * tear
                    S.streak(i, x0 + sw, max(yb, top + reach[k]), x0 + sw, y, w[k] * 0.72, 0.5, 2.0)
                    S.blob(i, x0 + sw, y, w[k] * 1.05, 2.0)
        # Where it all hangs from: an uneven lip, not a ruled line.
        for x, r in lip:
            S.blob(i, x, top - 0.01, r, 1.3)
    return S


def wax_drips():
    """A loop: fat, slow, pale runs off a candle shelf, some letting go. The card's top goes against the shelf's edge. Premultiplied, tint ivory."""
    S = strand_sheet(801, 12, (0.011, 0.021), (1, 1, 2), 0.7, 0.3, 0.62, wax=True)
    return S.finish(soft=0.45, curve=1.0, peak=0.55)


def sinew_drips():
    """A loop: long thin strings of blood and sinew hanging from the spider's body, stretching, tearing off, as -spider. The card's top goes against the flesh. Premultiplied, tint dark red."""
    S = strand_sheet(811, 13, (0.0055, 0.012), (1, 2, 2, 3), 1.1, 0.75, 0.45)
    return S.finish(soft=0.2, curve=1.0, peak=0.5)


SHEETS = {'arc-crackle': arc_crackle, 'arc-burst': arc_burst, 'arc-strike': arc_strike, 'flame-stream': flame_stream, 'candle-flame': candle_flame, 'sparks-burst': sparks_burst,
          'sparks-grind': sparks_grind, 'steam-jet': steam_jet, 'dust-burst': dust_burst, 'debris-fall': debris_fall, 'wax-drips': wax_drips, 'sinew-drips': sinew_drips}

if __name__ == '__main__':
    only = sys.argv[2:] or list(SHEETS)
    os.makedirs(OUT, exist_ok=True)
    for name in only:
        a = SHEETS[name]()
        p = os.path.join(OUT, name + '.png')
        tmp = p + '.tmp.png'
        Image.fromarray(a).save(tmp, optimize=True)
        os.replace(tmp, p)
        print(name, a.shape, os.path.getsize(p) // 1024, 'KB', flush=True)
