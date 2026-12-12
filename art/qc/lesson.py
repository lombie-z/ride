"""What a player who doesn't know the move does, played with real input, against the lessons and the easings made for them.
(m) a memory lock (`?door=3`): rounds won, then a wrong tile: back one round, not to none; wrong again: one more; never below none.
(c) the chrome city's trace (`?at=chrome&s=300`) with a mouse: one press on the rocket, no button held, followed badly (late, shaky, stopping dead
    for 0.4 s now and then, as a hand lifted off a trackpad does): it's taught, then builds to full without being lost.
(d) the desert's slingshot (`?at=desert&s=200`): the ghost shows it by itself (the view dimmed but for it, the ride slowed) and its draw flings the bike on;
    a tap on the rocket, and a drag up it, each bring the ghost back; a drag down and let go launches, and that's the last of the ghost. (e) on a phone.
(g) the green city's first spark: while the ghost's showing it the ride's slowed and the view dimmed, and both come back after.
(b) `?boss=one`: the boss's trace keeps its own numbers, and holds (not following).
(i) the chrome city, the hive and the core ridden with no input: the ghost shows a press on the rocket (and starts nothing); pressed, it's not shown again.
Stills of each lesson go to ../../../ride-qc-out/lesson/. Prints PASS or FAIL for each.
usage: python3.14 lesson.py [--port 3004] [--cases m,c,d,e,g,b]"""
import argparse, math, os, random, time
from playwright.sync_api import sync_playwright
from browser import close_context, open_context

ap = argparse.ArgumentParser()
ap.add_argument('--port', type=int, default=3004)
ap.add_argument('--cases', default='m,c,d,e,g,b,i')
A, _ = ap.parse_known_args()
OUT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..', 'ride-qc-out', 'lesson'))
os.makedirs(OUT, exist_ok=True)
fails = 0


def check(name, ok, detail=''):
    global fails
    print(('PASS ' if ok else 'FAIL ') + name, detail, flush=True)
    if not ok: fails += 1


ST = """() => { const w = window.__ride; if (!w || !w.lesson) return null; const R = w.ride, d = R.drive, L = w.lesson, G = w.sling, T = window.__trace, S = w.spark;
  const M = window.__memory, m = M && M.memory;
  return { mounted: R.mounted, cruise: d.cruise, time: d.time, speed: d.speed, s: d.s, pull: d.pull, draw: d.draw, launch: d.launch, air: d.air, zone: R.zone,
    pod: { x: R.boostScreen.x, y: R.boostScreen.y, shown: R.boostScreen.shown },
    lesson: { on: L.on, slow: L.slow, x: L.x, y: L.y, tx: L.tx, ty: L.ty },
    sling: { teach: G.teach, taught: G.taught, shown: G.shown, nudge: G.nudge },
    trace: T && { a: T.active, x: T.x, y: T.y, teach: T.teaching, taught: T.taught, lvl: T.level, held: T.held, lost: T.lost, hover: T.hover, down: T.down, slow: T.slow, on: T.on },
    tune: { reach: w.TRACE.reach, tight: w.TRACE.tight, grace: w.TRACE.grace, build: w.TRACE.build, pace: w.TRACE.pace, quicken: w.TRACE.quicken },
    spark: { teach: S.teach, press: S.press, lit: S.lit, taught: S.taught },
    hint: { teach: w.podHint.teach, shown: w.podHint.shown, used: Object.keys(w.podHint.used) }, rhythm: !!(w.rhythm && w.rhythm.active), ghost: R.ghost.state,
    mem: m && { open: m.open, phase: m.phase, step: !!m.step, pressed: m.pressed, seq: m.sequence, round: m.round, rounds: m.rounds, strikes: m.strikes, status: m.status,
      tiles: m.tiles.map(t => ({ sx: t.sx, sy: t.sy, truth: M.truthOf(t) })) } }; }"""


class Bot:
    def __init__(s, p, query, touch=False):
        s.touch = touch
        s.ctx = open_context(p, 390 if touch else 1280, 844 if touch else 720, touch=touch, dpr=1 if not touch else None)
        s.page = s.ctx.pages[0]
        s.errors = []
        s.page.on('pageerror', lambda e: s.errors.append(str(e)[:300]))
        s.page.on('console', lambda m: s.errors.append(m.text[:300]) if m.type == 'error' else None)
        s.cdp = s.ctx.new_cdp_session(s.page) if touch else None
        s.page.goto(f'http://localhost:{A.port}/{query}', wait_until='domcontentloaded', timeout=180000)
        if not touch: s.page.mouse.move(640, 300)
        s.page.wait_for_function('() => window.__ride && window.__ride.lesson', timeout=180000)

    def st(s): return s.page.evaluate(ST)

    def wait(s, test, most=60, every=.05):
        t0 = time.time()
        while time.time() - t0 < most:
            st = s.st()
            if st and test(st): return st
            time.sleep(every)
        return None

    def down(s, x, y):
        if s.touch: s.cdp.send('Input.dispatchTouchEvent', {'type': 'touchStart', 'touchPoints': [{'x': x, 'y': y, 'id': 1}]})
        else: s.page.mouse.move(x, y); s.page.mouse.down()

    def move(s, x, y):
        if s.touch: s.cdp.send('Input.dispatchTouchEvent', {'type': 'touchMove', 'touchPoints': [{'x': x, 'y': y, 'id': 1}]})
        else: s.page.mouse.move(x, y)

    def up(s):
        if s.touch: s.cdp.send('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []})
        else: s.page.mouse.up()

    def tap(s, x, y):
        s.down(x, y); time.sleep(.06); s.up()

    def drag(s, x, y, dy, steps=12, hold=.25):
        s.down(x, y)
        for i in range(1, steps + 1):
            s.move(x, y + dy * i / steps); time.sleep(.03)
        time.sleep(hold); s.up()

    def shot(s, name):
        s.page.screenshot(path=os.path.join(OUT, name + '.png'))

    def close(s): close_context(s.ctx)


def memory(p):
    b = Bot(p, '?door=3')
    st = b.wait(lambda st: st['mem'] and st['mem']['open'], 90)
    if not st: check('(m) the lock opened', False); b.close(); return
    seen = []

    def play(right):
        """One round: every tile right, or the first one wrong. Returns the state once the round's settled."""
        st = b.wait(lambda st: st['mem']['phase'] == 'repeat' and not st['mem']['step'], 60)
        if not st: return None
        before = st['mem']['round']
        if not right:
            m = st['mem']; t = next(t for t in m['tiles'] if t['truth'] != m['seq'][m['pressed']])
            b.tap(t['sx'], t['sy'])
        else:
            while True:
                st = b.wait(lambda st: st['mem']['phase'] != 'repeat' or not st['mem']['step'], 20)
                m = st['mem']
                if m['phase'] != 'repeat' or m['pressed'] >= len(m['seq']): break
                t = next(t for t in m['tiles'] if t['truth'] == m['seq'][m['pressed']])
                n = m['pressed']; b.tap(t['sx'], t['sy'])
                b.wait(lambda st: st['mem']['phase'] != 'repeat' or st['mem']['pressed'] > n, 5)
        st = b.wait(lambda st: st['mem']['phase'] in ('show', 'won', 'lost') and (right is False or st['mem']['round'] != before or st['mem']['phase'] != 'show'), 30)
        if not right: b.shot('m-after-wrong-%d' % before)
        st = b.st(); seen.append((right, before, st['mem']['round'])); return st

    play(True); play(True)
    st = play(False)
    check('(m) two rounds won, a wrong tile: back to one, not none', st and seen[-1] == (False, 2, 1), seen)
    st = play(False)
    check('(m) wrong again: back one more', st and seen[-1] == (False, 1, 0), seen[-1])
    st = play(False)
    check('(m) wrong with none won: still none, and it goes on', st and seen[-1] == (False, 0, 0) and st['mem']['open'], seen[-1])
    st = play(True)
    check('(m) and a round won after counts', st and seen[-1] == (True, 0, 1), seen[-1])
    check('(m) no errors', not b.errors, b.errors[:2])
    b.close()


def chrome(p):
    b = Bot(p, '?at=chrome&s=300')
    st = b.wait(lambda st: st['cruise'] and st['pod']['shown'] and st['speed'] > 5, 120)
    if not st: check('(c) riding the chrome city', False); b.close(); return
    time.sleep(1.5); st = b.st()
    tune = st['tune']
    b.tap(st['pod']['x'], st['pod']['y'])
    st = b.wait(lambda st: st['trace'] and st['trace']['a'], 5)
    check('(c) one press on the rocket starts it, to be followed with no button held', bool(st) and st['trace']['hover'] and st['trace']['teach'], st and st['trace'])
    if not st: b.close(); return
    # (The ghost only shows while the pointer's off the point, and pauses between its turns: the most it's dimmed over the first couple of seconds.)
    lesson_seen = {'on': 0}; t1 = time.time(); shot = False
    while time.time() - t1 < 2.4:
        l = b.st()['lesson']
        if l['on'] > lesson_seen['on']: lesson_seen = l
        if l['on'] > .8 and not shot: b.shot('c-teach'); shot = True
        time.sleep(.05)
    # A bad follower: where the point was 150 ms ago, shaken by 22 px, and every 3 s stopped dead for 0.4 s.
    hist = []; t0 = time.time(); stall_at = t0 + 3; lost = False; taught_at = full_at = None; lvl = 0; n = 0
    while time.time() - t0 < 45:
        st = b.st(); now = time.time(); tr = st['trace']
        if not tr['a']: lost = True; break
        hist.append((now, tr['x'], tr['y']))
        if taught_at is None and not tr['teach']: taught_at = now - t0
        lvl = max(lvl, tr['lvl'])
        if tr['lvl'] >= .99 and full_at is None: full_at = now - t0; b.shot('c-full')
        if full_at is not None and now - t0 > full_at + 4: break
        if now >= stall_at:
            time.sleep(.4); stall_at = time.time() + 3; continue
        late = next((h for h in hist if h[0] >= now - .15), hist[-1])
        b.move(late[1] + random.uniform(-22, 22), late[2] + random.uniform(-22, 22)); n += 1
        time.sleep(.016)
    check('(c) taught by following alone', taught_at is not None, f'taught at {taught_at and round(taught_at, 1)} s')
    check('(c) a late, shaky follower who stops dead now and then keeps it and builds it to full', not lost and full_at is not None, f'lost {lost}, level {lvl:.2f}, full at {full_at and round(full_at, 1)} s, {n} moves')
    check('(c) the view was dimmed for the lesson', lesson_seen['on'] > .5, lesson_seen)
    # Letting it go: a second press on the rocket; and off it altogether for longer than the grace loses it.
    st = b.st()
    if st['trace']['a']:
        b.move(40, 700); gone = b.wait(lambda st: not st['trace']['a'], 4)
        check('(c) left alone, it ends', bool(gone), f"grace {tune['grace']}")
    check('(c) no errors', not b.errors, b.errors[:2])
    print('  tune', tune, flush=True)
    b.close()


def desert(p, touch):
    c = 'e' if touch else 'd'
    b = Bot(p, '?at=desert&s=200', touch)
    st = b.wait(lambda st: st['cruise'] and st['pod']['shown'] and st['speed'] > 5, 120)
    if not st: check(f'({c}) riding the desert', False); b.close(); return
    t0 = time.time()
    st = b.wait(lambda st: st['sling']['teach'] >= 0, 15)
    check(f'({c}) the ghost shows the slingshot by itself', bool(st), f'{time.time() - t0:.1f} s after the rocket was up')
    if not st: b.close(); return
    st = b.wait(lambda st: st['sling']['teach'] >= 1.5 or st['sling']['teach'] < 0, 6); b.shot(f'{c}-ghost-drawn')
    check(f'({c}) while it does, the view is dimmed and the ride slowed, and the rocket is drawn back', st['lesson']['on'] > .6 and st['lesson']['slow'] < .5 and st['draw'] > .4, f"on {st['lesson']['on']:.2f}, slow {st['lesson']['slow']:.2f}, draw {st['draw']:.2f}")
    speed = st['speed']
    st = b.wait(lambda st: st['launch'] > .2, 5); b.shot(f'{c}-ghost-launch')
    check(f"({c}) the ghost's let-go flings the bike on", bool(st) and not st['sling']['taught'], st and f"launch {st['launch']:.2f}, speed {speed:.0f} -> {st['speed']:.0f}")
    st = b.wait(lambda st: st['sling']['teach'] < 0 and st['lesson']['on'] < .05 and st['lesson']['slow'] > .95 and not st['air'] and st['pod']['shown'], 20)
    check(f'({c}) and after, the view and the pace are back', bool(st), '')
    if not st: b.close(); return
    # What someone who's not got it does: a tap on it.
    time.sleep(1.5); st = b.st()
    b.tap(st['pod']['x'], st['pod']['y'])
    got = b.wait(lambda st: st['sling']['teach'] >= 0, 2)
    check(f'({c}) a tap on the rocket brings the ghost back', bool(got), '' if got else {k: st[k] for k in ('pod', 'air', 'sling', 'cruise', 'launch')})
    b.wait(lambda st: st['sling']['teach'] < 0 and not st['air'] and st['pod']['shown'] and st['launch'] < .3, 25); time.sleep(1.5)
    # And a drag up it.
    st = b.st(); b.drag(st['pod']['x'], st['pod']['y'], -110)
    got = b.wait(lambda st: st['sling']['teach'] >= 0, 2)
    check(f'({c}) a drag up it does too, and launches nothing', bool(got) and not got['sling']['taught'], '')
    b.wait(lambda st: st['sling']['teach'] < 0 and not st['air'] and st['pod']['shown'] and st['launch'] < .3, 25); time.sleep(1.5)
    # Their own: down, and let go; pressed mid-lesson too, which the ghost gives way to.
    st = b.st(); b.tap(st['pod']['x'], st['pod']['y'])
    b.wait(lambda st: st['sling']['teach'] >= .3, 3)
    st = b.st(); b.down(st['pod']['x'], st['pod']['y']); time.sleep(.1)
    mid = b.st()
    for i in range(1, 13): b.move(st['pod']['x'], st['pod']['y'] + 130 * i / 12); time.sleep(.03)
    time.sleep(.3); drawn = b.st(); b.shot(f'{c}-own-drawn'); b.up()
    st = b.wait(lambda st: st['launch'] > .3, 3)
    check(f'({c}) pressed mid-lesson, the ghost gives way', mid['sling']['teach'] < 0, mid['sling'])
    check(f'({c}) their own drag down and let go launches, and the ghost has done', bool(st) and st['sling']['taught'] and drawn['pull'] > .6, f"pull {drawn['pull']:.2f}, launch {st and round(st['launch'], 2)}")
    time.sleep(4); st = b.st()
    check(f'({c}) no ghost after', st['sling']['teach'] < 0, st['sling'])
    check(f'({c}) no errors', not b.errors, b.errors[:2])
    b.close()


def green(p):
    b = Bot(p, '')
    page = b.page
    maxy = page.evaluate("() => document.documentElement.scrollHeight - innerHeight")
    t0 = time.time()
    while page.evaluate("() => window.scrollY") < maxy - 3 and time.time() - t0 < 90:
        page.mouse.wheel(0, maxy / 200); time.sleep(.04)
    time.sleep(3)
    scr = lambda: page.evaluate("() => { const s = window.__ride.ride.screen; return { x: s.x, y: s.y, shown: s.shown, mounted: window.__ride.ride.mounted, mount: window.__ride.ride.mount }; }")
    t0 = time.time()
    while time.time() - t0 < 60:
        s = scr()
        if s['shown'] and not s['mounted']: b.tap(s['x'], s['y']); break
        time.sleep(.2)
    while time.time() - t0 < 90 and not (scr()['mounted'] and scr()['mount'] > .95): time.sleep(.1)
    s = scr(); b.tap(s['x'], s['y']); page.mouse.move(640, 200)
    st = b.wait(lambda st: st['spark']['teach'] >= 0, 40)
    check('(g) the ghost shows the first spark', bool(st), '')
    if st:
        st = b.wait(lambda st: st['lesson']['on'] > .8 or st['spark']['teach'] < 0, 4); b.shot('g-spark')
        # (How fast the ride's clock runs against the wall's, over half a second of it.)
        a = b.st(); time.sleep(.5); z = b.st()
        rate = (z['time'] - a['time']) / .5
        check('(g) while it does, the view is dimmed and the ride runs slow', st['lesson']['on'] > .8 and rate < .5, f"on {st['lesson']['on']:.2f}, slow {z['lesson']['slow']:.2f}, the ride's clock at {rate:.2f} of the wall's")
        st = b.wait(lambda st: st['spark']['teach'] < 0 and st['lesson']['on'] < .02, 12)
        a = b.st(); time.sleep(.5); z = b.st()
        rate = (z['time'] - a['time']) / .5
        check('(g) and after, both are back', bool(st) and rate > .85, f'{rate:.2f}')
    check('(g) no errors', not b.errors, b.errors[:2])
    b.close()


def idle(p, zone):
    b = Bot(p, f'?at={zone}&s=200')
    st = b.wait(lambda st: st['cruise'] and st['pod']['shown'] and st['speed'] > 5, 150, .2)
    if not st: check(f'(i) riding the {zone}', False); b.close(); return
    t0 = time.time()
    st = b.wait(lambda st: st['hint']['teach'] >= 0 and st['lesson']['on'] > .6, 14)
    check(f'(i) {zone}: ridden with no input, the ghost shows a press on the rocket', bool(st), f'{time.time() - t0:.1f} s')
    if st:
        b.shot(f'i-{zone}')
        st = b.wait(lambda st: st['hint']['teach'] < 0, 4)
        check(f'(i) {zone}: and starts nothing itself', bool(st) and not (st['trace'] and st['trace']['a']) and not st['rhythm'] and st['ghost'] == 'ready', '')
        time.sleep(1); st = b.st(); b.tap(st['pod']['x'], st['pod']['y']); time.sleep(.3); st = b.st()
        check(f'(i) {zone}: pressed, it is not shown again', len(st['hint']['used']) == 1 and st['hint']['teach'] < 0, st['hint'])
    check(f'(i) {zone}: no errors', not b.errors, b.errors[:2])
    b.close()


def boss(p):
    b = Bot(p, '?boss=one')
    st = b.wait(lambda st: st['tune']['build'] == 7, 150, .2)
    check("(b) the boss's fight began", bool(st), '')
    if st:
        t = st['tune']
        check("(b) its trace has its own numbers, as they were", (t['reach'], t['tight'], t['grace'], t['build'], t['pace'], t['quicken']) == (.135, .1, .5, 7, .5, .55), t)
        # (Its trace starts under the pointer once the fight's on: moved about, as a player's is.)
        t0 = time.time(); seen = None
        while time.time() - t0 < 60 and not seen:
            b.move(640 + 200 * math.sin(time.time()), 300 + 80 * math.cos(time.time() * 1.3)); time.sleep(.05)
            st = b.st()
            if st['trace'] and st['trace']['a']: seen = st['trace']
        check("(b) and is held, not followed", bool(seen) and not seen['hover'], seen)
    check('(b) no errors', not b.errors, b.errors[:2])
    b.close()


def main():
    with sync_playwright() as p:
        cases = A.cases.split(',')
        if 'm' in cases: memory(p)
        if 'c' in cases: chrome(p)
        if 'd' in cases: desert(p, False)
        if 'e' in cases: desert(p, True)
        if 'g' in cases: green(p)
        if 'b' in cases: boss(p)
        if 'i' in cases:
            for zone in ('chrome', 'hive', 'core'): idle(p, zone)
    print('FAILED' if fails else 'ALL PASS', fails, flush=True)


main()
