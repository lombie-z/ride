"""Stills of one moment, for looking at: loads a start link, waits for a condition, then takes a run of screenshots and tiles them.
usage: grab.py --name teach --start '?boss=two' --until "window.__fight && __fight.metal.teach === 1" [--every .3 --n 9] [--hold "bead"] [--w 1280 --h 720] [--touch] [--port 3004] [--cols 3]
--hold bead: moves to the first bead and holds the pointer down on it from the 4th still on (stage two)."""
import argparse, os, time
from PIL import Image
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
ap = argparse.ArgumentParser()
ap.add_argument('--name', default='grab')
ap.add_argument('--start', default='?boss=two')
ap.add_argument('--until', default='true')
ap.add_argument('--every', type=float, default=.3)
ap.add_argument('--n', type=int, default=9)
ap.add_argument('--hold', default='')
ap.add_argument('--w', type=int, default=1280)
ap.add_argument('--h', type=int, default=720)
ap.add_argument('--touch', action='store_true')
ap.add_argument('--port', type=int, default=3004)
ap.add_argument('--cols', type=int, default=3)
ap.add_argument('--scale', type=float, default=.5)
ap.add_argument('--timeout', type=float, default=90)
ap.add_argument('--press', default='', help='a key pressed once the condition holds, before the stills (e.g. " " for the boost)')
ap.add_argument('--wait', type=float, default=0, help='seconds between the press and the first still')
ap.add_argument('--setup', default='', help='JS run once the dev handles are up, e.g. to skip a tutorial')
A = ap.parse_args()
OUT = os.path.join(HERE, 'out', A.name)
os.makedirs(OUT, exist_ok=True)
BEAD = "() => { const m = window.__fight.metal, u = Math.sqrt(innerWidth * innerHeight) / 133, b = m.beads[0]; return b ? {x: b.x * u, y: b.y * u} : null; }"
with sync_playwright() as p:
    b = p.chromium.launch(channel='chrome', headless=True, args=['--use-angle=metal', '--enable-gpu', '--ignore-gpu-blocklist', '--mute-audio'])
    ctx = b.new_context(viewport={'width': A.w, 'height': A.h}, has_touch=A.touch, is_mobile=A.touch, device_scale_factor=2 if A.touch else 1)
    pg = ctx.new_page()
    errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)[:300]))
    pg.on('console', lambda m: errs.append(m.text[:300]) if m.type == 'error' else None)
    # (Next's own dev badge isn't the site's.)
    pg.add_init_script("document.addEventListener('DOMContentLoaded', () => { const s = document.createElement('style'); s.textContent = 'nextjs-portal { display: none !important; }'; document.head.append(s); })")
    pg.goto(f'http://localhost:{A.port}/' + A.start, wait_until='domcontentloaded', timeout=120000)
    if not A.touch: pg.mouse.move(A.w * .5, A.h * .8)
    if A.setup:
        pg.wait_for_function('() => window.__fight && window.__ride && window.__ride.rhythm', timeout=A.timeout * 1000)
        pg.evaluate('() => { ' + A.setup + ' }')
    # (The mouse stirs while it waits: a pointer that's never moved isn't there, to the game.)
    t0 = time.time(); n = 0
    while not pg.evaluate(f'() => {{ try {{ return !!({A.until}); }} catch (e) {{ return false; }} }}'):
        if time.time() - t0 > A.timeout: raise SystemExit('timed out waiting for: ' + A.until)
        n += 1
        if not A.touch: pg.mouse.move(A.w * .5 + (n % 2) * 3, A.h * .8)
        time.sleep(.1)
    cdp = ctx.new_cdp_session(pg) if A.touch else None
    if A.press: pg.keyboard.press(A.press)
    if A.wait: time.sleep(A.wait)
    shots = []
    down = False
    for i in range(A.n):
        if A.hold == 'bead' and i >= 3:
            at = pg.evaluate(BEAD)
            if at:
                if A.touch:
                    cdp.send('Input.dispatchTouchEvent', {'type': 'touchMove' if down else 'touchStart', 'touchPoints': [{'x': at['x'], 'y': at['y'], 'id': 1}]}); down = True
                else:
                    pg.mouse.move(at['x'], at['y'])
                    if not down: pg.mouse.down(); down = True
        f = os.path.join(OUT, f'{i:02d}.png')
        pg.screenshot(path=f)
        shots.append(f)
        time.sleep(A.every)
    print('errors', errs[:5])
    b.close()
ims = [Image.open(f).convert('RGB') for f in shots]
w, h = ims[0].size
w2, h2 = int(w * A.scale), int(h * A.scale)
rows = (len(ims) + A.cols - 1) // A.cols
sheet = Image.new('RGB', (w2 * A.cols, h2 * rows))
for i, im in enumerate(ims): sheet.paste(im.resize((w2, h2), Image.NEAREST), ((i % A.cols) * w2, (i // A.cols) * h2))
sheet.save(os.path.join(OUT, 'sheet.png'))
print(os.path.join(OUT, 'sheet.png'))
