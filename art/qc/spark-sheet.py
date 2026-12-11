"""Stills of the green city's sparks, from one ride with real input: the dead pod, a spark in flight, segments lit, the ghost's tap, a caught spark, the flare and launch,
the chrome city arriving. Tiled into sheets under ride-qc-out/NAME/.
usage: python3.14 spark-sheet.py --name SPARK-desk [--tap] [--phone] [--nospark] [--port 3004] [--max 90]
--nospark: dev's `?nospark`, the ride as it was (the chrome city on its 48 s timer): stills at the same times, for before-and-after."""
import argparse, os, time
from PIL import Image
from playwright.sync_api import sync_playwright
from browser import OUT_ROOT, close_context, open_context
from spark import Bot

ap = argparse.ArgumentParser()
ap.add_argument('--name', default='SPARK-sheet')
ap.add_argument('--tap', action='store_true')
ap.add_argument('--phone', action='store_true')
ap.add_argument('--nospark', action='store_true')
ap.add_argument('--port', type=int, default=3004)
ap.add_argument('--max', type=float, default=90)
A = ap.parse_args()
OUT = os.path.join(OUT_ROOT, A.name)
os.makedirs(OUT, exist_ok=True)
EXTRA = "() => { const w = window.__ride; const S = w.spark; return { quick: S.flights.some(f => f.live && f.dur < .6), boom: S.boom, tt: w.ride.transition.t, ghost: S.teach }; }"
# label: (condition on state, seconds between stills, how many)
PLAN = {
    'dead': (lambda s, x: 4 < s['time'] < 8 and s['lit'] == 0, 1.5, 2),
    'flight': (lambda s, x: s['flights'] > 0 and not x['quick'], .09, 8),
    'ghost': (lambda s, x: x['ghost'] >= 0, .2, 7),
    'caught': (lambda s, x: x['quick'], .07, 6),
    'lit': (lambda s, x: s['lit'] >= 4 and s['flights'] == 0, 3, 2),
    'full': (lambda s, x: s['lit'] >= s['segments'] and not s['launched'], 1.5, 2),
    'launch': (lambda s, x: s['launched'] and x['boom'] > 0, .18, 9),
    'arrive': (lambda s, x: s['placed'] and s['launched'] and x['boom'] <= 0, 1.8, 6),
}
if A.nospark: PLAN = {'dead': (lambda s, x: 4 < s['time'] < 8, 1.5, 2), 'pass': (lambda s, x: s['time'] > 12, 2.5, 4), 'arrive': (lambda s, x: s['placed'], 1.8, 6)}
shots = {k: [] for k in PLAN}
with sync_playwright() as p:
    w, h = (390, 844) if A.phone else (1280, 720)
    ctx = open_context(p, w, h, touch=A.phone, dpr=1 if not A.phone else None)
    page = ctx.pages[0]
    errs = []
    page.on('pageerror', lambda e: errs.append(str(e)[:300]))
    page.on('console', lambda m: errs.append(m.text[:300]) if m.type == 'error' else None)
    page.goto(f'http://localhost:{A.port}/' + ('?nospark' if A.nospark else ''), wait_until='domcontentloaded', timeout=180000)
    if not A.phone: page.mouse.move(640, 300)
    page.wait_for_function('() => window.__ride && window.__ride.spark', timeout=180000)
    b = Bot(ctx, page, A.phone)
    st = b.get_on()
    last = {k: -9 for k in PLAN}
    last_tap = -9
    t0 = time.time()
    while time.time() - t0 < A.max + 60:
        st = b.st()
        if not st: continue
        x = page.evaluate(EXTRA)
        for k, (cond, every, n) in PLAN.items():
            if len(shots[k]) < n and time.time() - last[k] > every and cond(st, x):
                f = os.path.join(OUT, f'{k}-{len(shots[k]):02d}.png')
                page.screenshot(path=f); shots[k].append(f); last[k] = time.time()
                break
        if A.tap and not A.nospark and st['target']['live'] and time.time() - last_tap > .4:
            b.tap(st['target']['x'], st['target']['y']); last_tap = time.time()
        if st['placed'] and len(shots['arrive']) >= PLAN['arrive'][2]: break
    print('errors', errs[:5])
    close_context(ctx)
sheets = []
for k, files in shots.items():
    if not files: print('no stills for', k); continue
    ims = [Image.open(f).convert('RGB') for f in files]
    iw, ih = ims[0].size
    sc = .5 if iw > 800 else .5
    w2, h2 = int(iw * sc), int(ih * sc)
    cols = min(len(ims), 4 if iw > 800 else 6)
    rows = (len(ims) + cols - 1) // cols
    sheet = Image.new('RGB', (w2 * cols, h2 * rows))
    for i, im in enumerate(ims): sheet.paste(im.resize((w2, h2), Image.LANCZOS), ((i % cols) * w2, (i // cols) * h2))
    path = os.path.join(OUT, f'sheet-{k}.png'); sheet.save(path); sheets.append(path); print(path)
