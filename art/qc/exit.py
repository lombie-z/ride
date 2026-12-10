"""The way off, in the fight on a phone: a held finger or two presses on the one spot must not leave, a tap then a tap on what it asks must, and no bead may come to rest under the corner's buttons. Prints PASS or FAIL for each.
usage: python3.14 exit.py [--port 3004]"""
import argparse, sys, time
from playwright.sync_api import sync_playwright
from browser import close_context, open_context
ap = argparse.ArgumentParser(); ap.add_argument('--port', type=int, default=3004); A = ap.parse_args()
W, H = 390, 844
fails = 0
def check(name, ok, detail=''):
    global fails
    print(('PASS ' if ok else 'FAIL ') + name, detail, flush=True)
    if not ok: fails += 1
PHASE = "() => window.__ride.boss ? window.__ride.boss.phase : (window.__boss ? window.__boss.phase : null)"
with sync_playwright() as p:
    ctx = open_context(p, W, H, touch=True, dpr=1)
    pg = ctx.pages[0]
    pg.goto(f'http://localhost:{A.port}/?boss=two', wait_until='domcontentloaded')
    pg.wait_for_function('() => window.__fight && window.__ride && window.__ride.rhythm', timeout=90000)
    pg.evaluate("() => { window.__fight.metal.taught = true; window.__ride.rhythm.taught = true; }")
    pg.wait_for_function("() => window.__fight.fight.mode === 'metal' && window.__fight.metal.on", timeout=60000)
    mounted = lambda: pg.evaluate("() => window.__ride.ride.mounted")
    asks = lambda: pg.get_by_text('GET OFF?').count() > 0
    icon = pg.get_by_role('button', name='Get off the bike')
    box = icon.bounding_box()
    check('the way off is there in the fight', box is not None, str(box))
    x, y = box['x'] + box['width'] / 2, box['y'] + box['height'] / 2
    # 1. A finger held on it (playing): nothing.
    pg.mouse.move(x, y); pg.mouse.down(); time.sleep(.7); pg.mouse.up(); time.sleep(.2)
    check('a held press does not ask', not asks())
    pg.mouse.down(); time.sleep(.7); pg.mouse.up(); time.sleep(.3)
    check('two held presses do not leave', mounted() and not asks())
    # 2. Two taps on the one spot: asks, then takes it back.
    pg.touchscreen.tap(x, y); time.sleep(.25)
    check('a tap asks', asks())
    pg.touchscreen.tap(x, y); time.sleep(.4)
    check('a second tap on the same spot takes it back, still riding', mounted() and not asks())
    # 3. No bead rests in the corner: one put there is pushed out, and none wanders in over a round.
    pg.evaluate("() => { const m = window.__fight.metal; m.beads.push({ x: m.W - 4, y: m.H - 4, vx: 0, vy: 0, r: 3, free: 9, w: 0 }); }")
    worst = 0; t = time.time(); inside = 0; n = 0
    IN = "() => { const m = window.__fight.metal, u = Math.sqrt(innerWidth * innerHeight) / 133; return m.beads.filter((b) => b.x * u > innerWidth - 116 && b.y * u > innerHeight - 68).length; }"
    time.sleep(1.2)
    while time.time() - t < 25:
        n += 1; inside += 1 if pg.evaluate(IN) else 0; time.sleep(.1)
    check('no bead under the buttons after the first second', inside == 0, f'{inside} of {n} looks')
    # 4. A tap, then a tap on what it asks: off the bike.
    pg.touchscreen.tap(x, y); time.sleep(.3)
    ask = pg.get_by_text('GET OFF?'); b2 = ask.bounding_box() if ask.count() else None
    check('what it asks stands beside it, not on it', b2 is not None and b2['x'] + b2['width'] <= box['x'] + 1, str(b2))
    if b2:
        pg.touchscreen.tap(b2['x'] + b2['width'] / 2, b2['y'] + b2['height'] / 2); time.sleep(2.5)
        check('a tap on it leaves', not mounted())
    close_context(ctx)
print('FAILS', fails)
sys.exit(1 if fails else 0)
