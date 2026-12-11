"""The green city's sparks (lib/spark.ts), played with real input: get on, ride, and see when the ring fills and the chrome city is placed.
(a) never tapping: placed between 30 and 50 s of riding. (b) tapping each rider as it comes near: placed sooner than (a), not before 30 s.
(c) a tap that catches doesn't pause the ride (the pill's under some of them) nor leave a click for it. (d) the same on a phone-sized touch screen.
(e) `?at=chrome`: no ring, the pod as before. Prints PASS or FAIL for each, and the timeline of the ring.
usage: python3.14 spark.py [--port 3004] [--cases a,b,d,e] [--max 120]"""
import argparse, json, time
from playwright.sync_api import sync_playwright
from browser import close_context, open_context

ap = argparse.ArgumentParser()
ap.add_argument('--port', type=int, default=3004)
ap.add_argument('--cases', default='a,b,d,e')
ap.add_argument('--webkit', action='store_true', help="Safari's engine (desktop cases only: its touches are Chrome's)")
ap.add_argument('--max', type=float, default=120, help='most seconds of riding to wait for the chrome city')
A, _ = ap.parse_known_args()
fails = 0


def check(name, ok, detail=''):
    global fails
    print(('PASS ' if ok else 'FAIL ') + name, detail, flush=True)
    if not ok: fails += 1


ST = """() => { const w = window.__ride; if (!w || !w.spark) return null; const R = w.ride, d = R.drive, S = w.spark, T = S.target;
  return { mounted: R.mounted, mount: R.mount, cruise: d.cruise, time: d.time, speed: d.speed, boost: d.boost, s: d.s, placed: R.transition.placed, zone: R.zone,
    scr: { x: R.screen.x, y: R.screen.y, r: R.screen.r, shown: R.screen.shown }, pod: { x: R.boostScreen.x, y: R.boostScreen.y, r: R.boostScreen.r, shown: R.boostScreen.shown },
    lit: S.lit, pending: S.pending, fill: S.fill, launched: S.launched, released: S.released, on: S.on, taught: S.taught, teach: S.teach,
    target: { live: T.live, x: T.x, y: T.y, r: T.r, hang: T.hang, left: T.left }, flights: S.flights.filter(f => f.live).length, segments: w.SPARK.segments,
    ready: w.course.legs[1].ready, boosted: R.drive.boost }; }"""


class Bot:
    def __init__(s, ctx, page, touch):
        s.ctx, s.page, s.touch = ctx, page, touch
        s.cdp = ctx.new_cdp_session(page) if touch else None

    def st(s):
        return s.page.evaluate(ST)

    def tap(s, x, y):
        if s.touch:
            s.cdp.send('Input.dispatchTouchEvent', {'type': 'touchStart', 'touchPoints': [{'x': x, 'y': y, 'id': 1}]}); time.sleep(.05)
            s.cdp.send('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []})
        else:
            s.page.mouse.move(x, y); s.page.mouse.down(); s.page.mouse.up()

    def scroll_to_bike(s):
        maxy = s.page.evaluate("() => document.documentElement.scrollHeight - innerHeight")
        t0 = time.time()
        while s.page.evaluate("() => window.scrollY") < maxy - 3 and time.time() - t0 < 90:
            if s.touch:
                y0 = 844 * .78
                s.cdp.send('Input.dispatchTouchEvent', {'type': 'touchStart', 'touchPoints': [{'x': 195, 'y': y0, 'id': 1}]})
                for i in range(1, 11):
                    s.cdp.send('Input.dispatchTouchEvent', {'type': 'touchMove', 'touchPoints': [{'x': 195, 'y': y0 - 48 * i, 'id': 1}]}); time.sleep(.025)
                s.cdp.send('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []}); time.sleep(.1)
            else:
                s.page.mouse.wheel(0, maxy / 200); time.sleep(.04)
        time.sleep(3)

    def get_on(s):
        """Scroll down to the bike, press the pill to get on, and again to ride on."""
        s.scroll_to_bike()
        t0 = time.time()
        while time.time() - t0 < 60:
            st = s.st()
            if st and st['scr']['shown'] and not st['mounted']:
                s.tap(st['scr']['x'], st['scr']['y']); break
            time.sleep(.2)
        while time.time() - t0 < 90:
            st = s.st()
            if st and st['mounted'] and st['mount'] > .95: break
            time.sleep(.1)
        st = s.st()
        s.tap(st['scr']['x'], st['scr']['y'])
        time.sleep(.5)
        return s.st()


def ride(p, tapping, touch, label, query=''):
    """Rides till the chrome city's placed (or `--max` seconds of riding). Returns what happened."""
    ctx = open_context(p, 390 if touch else 1280, 844 if touch else 720, touch=touch, dpr=1 if not touch else None, engine='webkit' if A.webkit else 'chrome')
    page = ctx.pages[0]
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)[:300]))
    page.on('console', lambda m: errors.append(m.text[:300]) if m.type == 'error' else None)
    page.goto(f'http://localhost:{A.port}/{query}', wait_until='domcontentloaded', timeout=180000)
    if not touch: page.mouse.move(640, 300)
    page.wait_for_function('() => window.__ride && window.__ride.spark', timeout=180000)
    b = Bot(ctx, page, touch)
    st = b.get_on()
    out = dict(label=label, lit_at=[], taps=[], teach_at=None, taught_at=None, placed_at=None, full_at=None, launched_at=None, boost_max=0, paused=0, caught=0, overlap=0, errors=errors)
    last_lit = 0
    last_tap = -9
    t_wall = time.time()
    while st and time.time() - t_wall < A.max + 90:
        st = b.st()
        if not st: time.sleep(.05); continue
        T = st['time']
        if not st['cruise'] and st['mounted'] and not st['placed']: out['paused'] += 1
        if st['lit'] != last_lit:
            out['lit_at'].append((round(T, 1), st['lit'])); last_lit = st['lit']
            if st['lit'] >= st['segments'] and out['full_at'] is None: out['full_at'] = round(T, 1)
        if st['teach'] >= 0 and out['teach_at'] is None: out['teach_at'] = round(T, 1)
        if st['taught'] and out['taught_at'] is None: out['taught_at'] = round(T, 1)
        if st['launched'] and out['launched_at'] is None: out['launched_at'] = round(T, 1)
        out['boost_max'] = max(out['boost_max'], st['boost'])
        if st['placed'] and out['placed_at'] is None:
            out['placed_at'] = round(T, 1)
            time.sleep(1.0)
            break
        if tapping and st['target']['live'] and time.time() - last_tap > .35:
            t = st['target']
            # (Does the catch's hit area sit over the pill, the pod or the sound button? Then a tap there has more than one thing to do.)
            near_pill = ((t['x'] - st['scr']['x']) ** 2 + (t['y'] - st['scr']['y']) ** 2) ** .5 < t['r'] + max(22, st['scr']['r'] * 1.2)
            before = (st['lit'], st['pending'])
            b.tap(t['x'], t['y']); last_tap = time.time()
            time.sleep(.12)
            after = b.st()
            gain = (after['lit'] + after['pending']) - (before[0] + before[1])
            out['taps'].append(dict(t=round(T, 1), gain=gain, cruise=after['cruise'], near_pill=near_pill))
            if near_pill: out['overlap'] += 1
            if gain > 0: out['caught'] += 1
        time.sleep(.04)
    out['final'] = st
    out['placed'] = bool(st and st['placed'])
    close_context(ctx)
    return out


def again(p, after_launch):
    """Rides a while (or till the launch), gets off, gets on again: the ring's empty, and the chrome city still comes (or is there)."""
    ctx = open_context(p, 1280, 720, dpr=1)
    page = ctx.pages[0]
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)[:300]))
    page.goto(f'http://localhost:{A.port}/', wait_until='domcontentloaded', timeout=180000)
    page.mouse.move(640, 300)
    page.wait_for_function('() => window.__ride && window.__ride.spark', timeout=180000)
    b = Bot(ctx, page, False)
    st = b.get_on(); t0 = time.time()
    while time.time() - t0 < 120:
        st = b.st()
        if (st['placed'] if after_launch else st['lit'] >= 3): break
        time.sleep(.1)
    if after_launch: time.sleep(4)
    first = b.st()
    icon = page.get_by_role('button', name='Get off the bike'); box = icon.bounding_box()
    x, y = box['x'] + box['width'] / 2, box['y'] + box['height'] / 2
    page.mouse.click(x, y); time.sleep(.4)
    ask = page.get_by_text('GET OFF?'); b2 = ask.bounding_box() if ask.count() else None
    if b2: page.mouse.click(b2['x'] + b2['width'] / 2, b2['y'] + b2['height'] / 2)
    t0 = time.time()
    while time.time() - t0 < 20 and b.st()['mounted']: time.sleep(.2)
    time.sleep(4)
    off = b.st()
    # (On again: the pill, once it's shown, then once more to ride.)
    t0 = time.time()
    while time.time() - t0 < 60:
        st = b.st()
        if st['mounted'] and st['mount'] > .95: break
        if st['scr']['shown'] and not st['mounted']: b.tap(st['scr']['x'], st['scr']['y']); time.sleep(1.5)
        time.sleep(.2)
    st = b.st()
    if not st['cruise']: b.tap(st['scr']['x'], st['scr']['y'])
    time.sleep(1)
    on = b.st(); placed_at = None; t0 = time.time()
    while time.time() - t0 < A.max:
        st = b.st()
        if st['placed']: placed_at = round(st['time'], 1); break
        time.sleep(.1)
    close_context(ctx)
    return dict(first=first, off=off, on=on, placed_at=placed_at, last=st, errors=errors)


def lit_press(p):
    """Rides till the launch, waits for its own boost to ebb, and presses the lit rocket."""
    ctx = open_context(p, 1280, 720, dpr=1); page = ctx.pages[0]; errors = []
    page.on('pageerror', lambda e: errors.append(str(e)[:300]))
    page.goto(f'http://localhost:{A.port}/', wait_until='domcontentloaded', timeout=180000); page.mouse.move(640, 300)
    page.wait_for_function('() => window.__ride && window.__ride.spark', timeout=180000)
    b = Bot(ctx, page, False); b.get_on(); time.sleep(12)
    dead = b.st(); t0 = time.time()
    while time.time() - t0 < 120 and not b.st()['launched']: time.sleep(.1)
    time.sleep(3.2)
    st = b.st(); b.tap(st['pod']['x'], st['pod']['y']); time.sleep(.15)
    after = b.st(); tr = page.evaluate("() => window.__trace ? (window.__trace.active || window.__trace.teaching) : null")
    close_context(ctx)
    return dict(shown_dead=dead['pod']['shown'], shown_lit=st['pod']['shown'], before=st['boost'], after=after['boost'], cruise=after['cruise'], trace=bool(tr), errors=errors)


def show(o):
    print(f"  ring: {o['lit_at']}")
    print(f"  full at {o['full_at']} s, launched {o['launched_at']} s, chrome city placed {o['placed_at']} s of riding; ghost's tap shown at {o['teach_at']} s, taught {o['taught_at']} s; boost peak {o['boost_max']:.1f}; paused frames {o['paused']}; errors {o['errors'][:3]}")
    if o['taps']: print(f"  taps {len(o['taps'])}, caught {o['caught']}, over the pill {o['overlap']}, cruise lost after a tap: {sum(1 for t in o['taps'] if not t['cruise'])}")


def main():
  with sync_playwright() as p:
      cases = A.cases.split(',')
      a = None
      if 'a' in cases:
          a = ride(p, False, False, 'a: desktop, never tapping')
          print(a['label']); show(a)
          check('(a) placed in the window with no taps', a['placed_at'] is not None and 30 <= a["placed_at"] <= 50, a['placed_at'])
          check('(a) the ring filled by itself', a['full_at'] is not None, a['full_at'])
          check('(a) no errors', not a['errors'], a['errors'][:2])
      if 'b' in cases:
          b = ride(p, True, False, 'b: desktop, tapping each rider')
          print(b['label']); show(b)
          check('(b) placed not before 30 s', b['placed_at'] is not None and b['placed_at'] >= 30, b['placed_at'])
          if a and a['placed_at'] and b['placed_at']: check('(b) sooner than never tapping', b['placed_at'] < a['placed_at'] - 3, f"{b['placed_at']} vs {a['placed_at']}")
          check('(b) ring filled sooner than the floor needs: a catch is worth double', b['caught'] > 0 and b['full_at'] is not None, f"{b['caught']} caught, full {b['full_at']}")
          check('(c) a tap that catches does not pause the ride', b['caught'] > 0 and all(t['cruise'] for t in b['taps']) and b['paused'] == 0, f"{b['paused']} paused frames")
      if 'd' in cases:
          d = ride(p, True, True, 'd: phone, touch, tapping each rider')
          print(d['label']); show(d)
          check('(d) placed not before 30 s', d['placed_at'] is not None and d['placed_at'] >= 30, d['placed_at'])
          if a and a['placed_at'] and d['placed_at']: check('(d) sooner than never tapping', d['placed_at'] < a['placed_at'] - 3, f"{d['placed_at']} vs {a['placed_at']}")
          check('(d) taps catch and do not pause', d['caught'] > 0 and all(t['cruise'] for t in d['taps']) and d['paused'] == 0, f"{d['caught']} caught, {d['paused']} paused frames")
      if 'f' in cases:
          f = ride(p, False, False, 'no riders at all (?noriders): the ceiling', '?noriders'); show(f)
          check('(f) with no riders the ring fills itself at the ceiling and the chrome city is placed', f['placed'] and f['placed_at'] is not None and 47 <= f['placed_at'] <= 51, f['placed_at'])
          check('(f) no errors', not f['errors'], f['errors'][:3])
      for case, late in (('g', False), ('h', True)):
          if case not in cases: continue
          g = again(p, late)
          brief = lambda o: {k: o[k] for k in ('mounted', 'time', 'lit', 'pending', 'launched', 'released', 'placed', 'zone', 'on')}
          print('  rode:', brief(g['first'])); print('  off: ', brief(g['off'])); print('  on:  ', brief(g['on'])); print('  placed at', g['placed_at'], 'last', brief(g['last']), flush=True)
          check(f'({case}) off the bike the ring is empty', not g['off']['mounted'] and g['off']['lit'] == 0 and not g['off']['launched'] and not g['off']['released'], '')
          check(f'({case}) the second ride gets its chrome city', g['placed_at'] is not None, g['placed_at'])
          check(f'({case}) no errors', not g['errors'], g['errors'][:3])
      if 'k' in cases:
          k = lit_press(p); print('  ', k, flush=True)
          check('(k) dead, the rocket is not a button', not k['shown_dead'], '')
          check('(k) lit, it is one, and a press on it is a push', k['shown_lit'] and k['after'] >= k['before'] + 4, f"{k['before']:.1f} -> {k['after']:.1f}")
          check('(k) the press does not pause the ride or start the surge early', k['cruise'] and not k['trace'], '')
          check('(k) no errors', not k['errors'], k['errors'][:3])
      if 'p' in cases:
          q = ride(p, False, True, 'phone, never tapping'); show(q)
          check('(p) on a phone with no taps the chrome city is placed in the window', q['placed'] and 30 <= q['placed_at'] <= 50, q['placed_at'])
          check('(p) no errors', not q['errors'], q['errors'][:3])
      if 'e' in cases:
          ctx = open_context(p, 1280, 720, dpr=1); page = ctx.pages[0]
          page.goto(f'http://localhost:{A.port}/?at=chrome&s=100', wait_until='domcontentloaded', timeout=180000)
          page.wait_for_function('() => window.__ride && window.__ride.spark && window.__ride.ride.mounted && window.__ride.ride.transition.placed', timeout=180000)
          time.sleep(6)
          r = page.evaluate("""() => { const w = window.__ride, S = w.spark; let arc = null; w.scene.traverse(o => { if (o.name === 'PodArc') arc = o; });
            const shown = []; for (let o = arc; o; o = o.parent) shown.push(o.visible);
            return { on: S.on, lit: S.lit, launched: S.launched, flights: S.flights.filter(f => f.live).length, pod: w.ride.boostScreen.shown, zone: w.ride.zone, ringShown: arc ? shown.every(Boolean) : null }; }""")
          print('e: ?at=chrome', r)
          check('(e) no ring and no sparks from a start link', not r['on'] and r['lit'] == 0 and not r['launched'] and r['flights'] == 0 and r['ringShown'] is False, r)
          check('(e) the pod is the button as before', r['pod'] and r['zone'] == 1, r)
          close_context(ctx)


  print('FAILS', fails)
  raise SystemExit(1 if fails else 0)


if __name__ == '__main__':
  main()
