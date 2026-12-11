"""The green city's sparks (lib/spark.ts), played with real input: get on, ride, and see when the ring fills, the pod's lit and the chrome city is placed.
(a) never tapping: the ring fills itself, the ghost presses the lit pod, placed between 30 and 50 s of riding. (p) the same on a phone.
(t) tapping every red lamp on screen, whenever (ring full and launched too), and pressing the pod once it's lit: no tap does nothing, none pauses the ride,
the press is the launch. (u) the same on a phone-sized touch screen. (f) `?noriders`: the ceiling. (g, h) off the bike and on again.
(k) the pod: dead it's no button, lit a press launches, launched a press is a push. (e) `?at=chrome`: no ring, the pod as before.
Prints PASS or FAIL for each, and the timeline of the ring.
usage: python3.14 spark.py [--port 3004] [--cases a,t,u,e] [--max 120]"""
import argparse, json, time
from playwright.sync_api import sync_playwright
from browser import close_context, open_context

ap = argparse.ArgumentParser()
ap.add_argument('--port', type=int, default=3004)
ap.add_argument('--cases', default='a,t,u,e')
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
    armed: S.armed, shed: S.shed, press: S.press, kick: S.kick, tt: R.transition.t,
    lamps: S.lamps.slice(0, S.lampCount).map(l => ({ i: l.i, x: l.x, y: l.y, hx: l.hx, hy: l.hy, can: l.can, bright: l.bright, under: (document.elementFromPoint(l.x, l.y)?.closest?.('button') || { getAttribute: () => null }).getAttribute('aria-label') })),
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


UNDER = """([x, y]) => { const b = document.elementFromPoint(x, y)?.closest?.('button'); return b ? b.getAttribute('aria-label') : null; }"""


def ride(p, tapping, touch, label, query='', press=False, late=1.0):
    """Rides till the chrome city's placed (or `--max` seconds of riding), and `late` seconds more. `tapping`: taps every red lamp on screen, whatever
    the code thinks of it, whenever (ring full, launched: any time), and counts the taps that did nothing. `press`: presses the pod once it's lit (else
    the ghost's left to). Returns what happened."""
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
    out = dict(label=label, lit_at=[], taps=[], dead=[], shed_at=[], teach_at=None, taught_at=None, placed_at=None, full_at=None, armed_at=None, launched_at=None, ghost_press_at=None, pressed_at=None,
               shown_dead=None, boost_max=0, kick_max=0, paused=0, caught=0, overlap=0, errors=errors)
    last_lit = 0
    tapped = {}
    t_wall = time.time()
    done_at = None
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
        if st['armed'] and out['armed_at'] is None: out['armed_at'] = round(T, 1)
        if st['press'] >= 0 and out['ghost_press_at'] is None: out['ghost_press_at'] = round(T, 1)
        if st['launched'] and out['launched_at'] is None: out['launched_at'] = round(T, 1)
        if not st['armed'] and not st['launched'] and T > 10 and out['shown_dead'] is None: out['shown_dead'] = st['pod']['shown']
        out['boost_max'] = max(out['boost_max'], st['boost']); out['kick_max'] = max(out['kick_max'], st['kick'])
        if st['placed'] and out['placed_at'] is None:
            out['placed_at'] = round(T, 1); done_at = time.time() + late
        if done_at and time.time() > done_at: break
        if press and st['armed'] and not st['launched'] and st['pod']['shown'] and out['pressed_at'] is None:
            time.sleep(.4)
            b.tap(st['pod']['x'], st['pod']['y']); time.sleep(.12)
            after = b.st(); out['pressed_at'] = round(T, 1); out['press_launched'] = after['launched']; out['press_cruise'] = after['cruise']
            continue
        if tapping:
            now = time.time()
            for l in st['lamps']:
                if l['bright'] < .5 or now - tapped.get(l['i'], 0) < 1.2: continue
                # (Under the boost, sound or map button, the press is that button's.)
                under = l['under']
                if under and under not in ('Ride on', 'Pause', 'Catch the spark'): continue
                near_pill = ((l['x'] - st['scr']['x']) ** 2 + (l['y'] - st['scr']['y']) ** 2) ** .5 < 44 + max(22, st['scr']['r'] * 1.2)
                before = st['shed']
                b.tap(l['x'], l['y']); tapped[l['i']] = time.time()
                time.sleep(.15)
                after = b.st()
                gain = after['shed'] - before
                # (How far the nearest lamp is from where it was tapped, a moment on: a miss is the bot's lag behind a rider going by.)
                miss = min([((m['x'] - l['x']) ** 2 + (m['y'] - l['y']) ** 2) ** .5 for m in after['lamps'] if m['i'] == l['i']] or [-1])
                rec = dict(t=round(T, 1), gain=gain, cruise=after['cruise'], near_pill=near_pill, can=l['can'], bright=round(l['bright'], 2), full=st['lit'] >= st['segments'], launched=st['launched'], tt=round(st['tt'], 2), under=under, moved=round(miss), streak=round(((l['hx'] - l['x']) ** 2 + (l['hy'] - l['y']) ** 2) ** .5))
                out['taps'].append(rec)
                if near_pill: out['overlap'] += 1
                if gain > 0: out['caught'] += 1; out['shed_at'].append(round(T, 1))
                else: out['dead'].append(rec)
                break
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
    """Rides till the pod's lit (never tapping), presses it: the launch. Waits for the launch's own boost to ebb, and presses again: a push."""
    ctx = open_context(p, 1280, 720, dpr=1); page = ctx.pages[0]; errors = []
    page.on('pageerror', lambda e: errors.append(str(e)[:300]))
    page.goto(f'http://localhost:{A.port}/', wait_until='domcontentloaded', timeout=180000); page.mouse.move(640, 300)
    page.wait_for_function('() => window.__ride && window.__ride.spark', timeout=180000)
    b = Bot(ctx, page, False); b.get_on(); time.sleep(12)
    dead = b.st(); t0 = time.time()
    while time.time() - t0 < 120 and not b.st()['armed']: time.sleep(.05)
    time.sleep(.3)
    lit = b.st(); b.tap(lit['pod']['x'], lit['pod']['y']); time.sleep(.15)
    launched = b.st()
    time.sleep(3.0)
    st = b.st(); b.tap(st['pod']['x'], st['pod']['y']); time.sleep(.15)
    after = b.st(); tr = page.evaluate("() => window.__trace ? (window.__trace.active || window.__trace.teaching) : null")
    close_context(ctx)
    return dict(shown_dead=dead['pod']['shown'], shown_lit=lit['pod']['shown'], armed_at=lit['time'], launched=launched['launched'] and not lit['launched'], placed=launched['placed'] or after['placed'],
                before=st['boost'], after=after['boost'], kick=(st['kick'], after['kick']), cruise=after['cruise'], trace=bool(tr), errors=errors)


def show(o):
    print(f"  ring: {o['lit_at']}")
    print(f"  armed {o['armed_at']} s, pod pressed {o['pressed_at']} s, ghost's press shown {o['ghost_press_at']} s; view kick {o['kick_max']:.2f}")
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
          check('(a) the ring filled by itself, and the ghost pressed the lit pod', a['full_at'] is not None and a['ghost_press_at'] is not None and a['shown_dead'] is False, f"full {a['full_at']}, ghost {a['ghost_press_at']}")
          check('(a) no errors', not a['errors'], a['errors'][:2])
      if 'f' in cases:
          f = ride(p, False, False, 'no riders at all (?noriders): the ceiling', '?noriders'); show(f)
          check('(f) with no riders the ring fills itself at the ceiling, the ghost presses, and the chrome city is placed', f['placed'] and f['placed_at'] is not None and 44 <= f['placed_at'] <= 50 and f['ghost_press_at'] is not None, f['placed_at'])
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
          check('(k) lit, it is one, and the press on it is the launch', k['shown_lit'] and k['launched'] and k['placed'], f"armed at {k['armed_at']:.1f} s")
          check('(k) launched, a press on it is a push, and kicks the view', k['after'] >= k['before'] + 4 and k['kick'][1] > k['kick'][0] + .2, f"boost {k['before']:.1f} -> {k['after']:.1f}, kick {k['kick'][0]:.2f} -> {k['kick'][1]:.2f}")
          check('(k) the press does not pause the ride or start the surge early', k['cruise'] and not k['trace'], '')
          check('(k) no errors', not k['errors'], k['errors'][:3])
      for case, touch in (('t', False), ('u', True)):
          if case not in cases: continue
          t = ride(p, True, touch, f"{case}: {'phone' if touch else 'desktop'}, tapping every red lamp, pressing the lit pod", press=True, late=7)
          print(t['label']); show(t)
          print('  sparks at', t['shed_at'], flush=True)
          for d in t['dead'][:12]: print('  DEAD', d, flush=True)
          check(f'({case}) every tap on a red lamp sheds a spark, full and launched too', t['caught'] > 0 and not t['dead'], f"{len(t['dead'])} dead of {len(t['taps'])}")
          check(f'({case}) dead, the pod is not a button; armed, the press launches', t['shown_dead'] is False and t.get('press_launched') is True, f"dead shown {t['shown_dead']}, pressed at {t['pressed_at']}")
          check(f'({case}) the launch kicks the view', t['kick_max'] > .8 and t['boost_max'] >= 15, f"kick {t['kick_max']:.2f}, boost {t['boost_max']:.1f}")
          check(f'({case}) no tap pauses the ride', all(x['cruise'] for x in t['taps']) and t['paused'] == 0, f"{t['paused']} paused frames")
          check(f'({case}) taps after the ring is full, and after the launch', any(x['full'] and not x['launched'] for x in t['taps']) or any(x['launched'] for x in t['taps']), f"{sum(1 for x in t['taps'] if x['full'] and not x['launched'])} full, {sum(1 for x in t['taps'] if x['launched'])} launched")
          check(f'({case}) placed', t['placed_at'] is not None, t['placed_at'])
          check(f'({case}) no errors', not t['errors'], t['errors'][:3])
      if 'p' in cases:
          q = ride(p, False, True, 'phone, never tapping'); show(q)
          check('(p) on a phone with no taps the chrome city is placed in the window, by the ghost\'s press', q['placed'] and 30 <= q['placed_at'] <= 50 and q['ghost_press_at'] is not None, q['placed_at'])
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
