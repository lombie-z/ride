"""Stage two's inputs that a mouse-only bot never tries: Space held across a round's end, a right click, the window losing focus, a second finger. Prints PASS or FAIL for each.
usage: python3.14 input.py [--port 3004]"""
import argparse, sys, time
from playwright.sync_api import sync_playwright
ap = argparse.ArgumentParser(); ap.add_argument('--port', type=int, default=3004); A = ap.parse_args()
ST = "() => { const F = window.__fight, f = F.fight, m = F.metal, u = Math.sqrt(innerWidth * innerHeight) / 133; return { mode: f.mode, down: f.pointer.down, space: f.pointer.space, heat: m.heat, arcing: m.arcing, teach: m.teach, done: m.done, round: m.round, n: m.beads.length, b: m.beads.filter(q => q.x > 4 && q.y > 4 && q.x * u < innerWidth - 16 && q.y * u < innerHeight - 16).map(q => ({ x: q.x * u, y: q.y * u }))[0] || null, speed: window.__ride.ride.drive.speed, ghost: window.__ride.ride.ghost && window.__ride.ride.ghost.amount }; }"
fails = 0
def check(name, ok, detail=''):
    global fails
    print(('PASS ' if ok else 'FAIL ') + name, detail, flush=True)
    if not ok: fails += 1
def start(p, touch=False):
    b = p.chromium.launch(channel='chrome', headless=True, args=['--use-angle=metal', '--enable-gpu', '--ignore-gpu-blocklist', '--mute-audio'])
    ctx = b.new_context(viewport={'width': 390, 'height': 844} if touch else {'width': 1280, 'height': 720}, has_touch=touch, is_mobile=touch)
    pg = ctx.new_page()
    pg.goto(f'http://localhost:{A.port}/?boss=two', wait_until='domcontentloaded')
    pg.wait_for_function('() => window.__fight && window.__ride && window.__ride.rhythm', timeout=90000)
    pg.evaluate("() => { window.__fight.metal.taught = true; window.__ride.rhythm.taught = true; }")
    return b, ctx, pg
def until(pg, cond, secs=60):
    t = time.time()
    while time.time() - t < secs:
        s = pg.evaluate(ST)
        if cond(s): return s
        time.sleep(.05)
    return pg.evaluate(ST)
with sync_playwright() as p:
    # 1. Space held from the metal into the shots, let go during the shots: not stuck next round.
    b, ctx, pg = start(p)
    pg.mouse.move(640, 300)
    s = until(pg, lambda s: s['mode'] == 'metal' and s['n'] > 2)
    pg.keyboard.down(' ')
    s = until(pg, lambda s: s['space'], 3); check('space is the taser while the metal comes', s['space'])
    s = until(pg, lambda s: s['mode'] == 'fire', 40); check('reached the shots holding space', s['mode'] == 'fire', s['mode'])
    pg.keyboard.up(' ')
    s = until(pg, lambda s: not s['space'], 2); check('space released during the shots is heard', not s['space'])
    s = until(pg, lambda s: s['mode'] == 'metal' and s['n'] > 1, 40)
    time.sleep(1.5); s2 = pg.evaluate(ST)
    check('the taser is not firing by itself next round', not s2['space'] and not s2['down'] and s2['heat'] <= s['heat'] + .01, f"heat {s['heat']:.2f} -> {s2['heat']:.2f}")
    # 2. Arrows move the sight, space on a bead boils it.
    if s2['b']:
        pg.keyboard.down('ArrowLeft'); time.sleep(.3); pg.keyboard.up('ArrowLeft')
        k = pg.evaluate("() => window.__fight.fight.pointer.keys"); check('arrows take over the sight', k is True)
    # 3. A right click doesn't hold the taser.
    pg.mouse.move(640, 300); pg.mouse.down(button='right'); time.sleep(.2)
    s = pg.evaluate(ST); check('a right click does not hold', not s['down']); pg.mouse.up(button='right')
    # 4. Losing the window lets go.
    pg.mouse.down(); time.sleep(.1); s = pg.evaluate(ST); check('the main button holds', s['down'])
    pg.evaluate("() => window.dispatchEvent(new Event('blur'))"); s = pg.evaluate(ST); check('a blur lets go', not s['down'] and not s['space'])
    pg.mouse.up()
    # 5. Space while towed doesn't set off the core's own boost.
    s = until(pg, lambda s: s['mode'] == 'tow', 60)
    if s['mode'] == 'tow':
        v = s['speed']; pg.keyboard.press(' '); time.sleep(.5); s2 = pg.evaluate(ST)
        check('space while towed does nothing', (s2['ghost'] or 0) < .05 and s2['speed'] < v + 15, f"speed {v:.0f} -> {s2['speed']:.0f} ghost {s2['ghost']}")
    else: print('SKIP space while towed: never saw tow', s['mode'])
    b.close()
    # 6. Two fingers: lifting the second keeps the first one's hold.
    b, ctx, pg = start(p, touch=True)
    cdp = ctx.new_cdp_session(pg)
    s = until(pg, lambda s: s['mode'] == 'metal' and s['b'])
    at = s['b'] or {'x': 195, 'y': 300}
    cdp.send('Input.dispatchTouchEvent', {'type': 'touchStart', 'touchPoints': [{'x': at['x'], 'y': at['y'], 'id': 1}]}); time.sleep(.15)
    s = pg.evaluate(ST); check('a finger holds', s['down'])
    cdp.send('Input.dispatchTouchEvent', {'type': 'touchStart', 'touchPoints': [{'x': at['x'], 'y': at['y'], 'id': 1}, {'x': 60, 'y': 700, 'id': 2}]}); time.sleep(.1)
    x = pg.evaluate("() => window.__fight.fight.pointer.x"); check('a second finger does not move the sight', abs(x - at['x']) < 4, f"{x:.0f} vs {at['x']:.0f}")
    # (A touchEnd names the points that end.)
    cdp.send('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': [{'x': 60, 'y': 700, 'id': 2}]}); time.sleep(.1)
    s = pg.evaluate(ST); check('lifting the second finger keeps the hold', s['down'])
    cdp.send('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': [{'x': at['x'], 'y': at['y'], 'id': 1}]}); time.sleep(.1)
    s = pg.evaluate(ST); check('lifting the first lets go', not s['down'])
    b.close()
print('FAILS', fails); sys.exit(1 if fails else 0)
