"""Records a tour of one stretch of the ride, real input only (mouse+wheel, or touch via CDP), reading state only through dev handles.
usage: tour.py SCENE [--phone] [--port 3010] [--max 200]
SCENE: landing | green | chrome | hive-a | hive-b | desert | core-a | core-b | core-c | probe
Output: out/tour-SCENE-(desktop|phone)/ video.webm, log.txt, stats.json, shots/*.png, sheets/ (via sheets.py)."""
import argparse, json, os, random, subprocess, sys, time
from playwright.sync_api import sync_playwright
from browser import open_context, close_context

HERE = os.path.dirname(os.path.abspath(__file__))
ap = argparse.ArgumentParser()
ap.add_argument('scene')
ap.add_argument('--phone', action='store_true')
ap.add_argument('--port', type=int, default=3010)
ap.add_argument('--max', type=float, default=0)
ap.add_argument('--s', type=float, default=-1)
ap.add_argument('--tag', default='', help='a prefix for the output folder, to keep an earlier pass (e.g. fin gives fin-tour-chrome-desktop)')
ap.add_argument('--webkit', action='store_true', help="Safari's engine (desktop only)")
A = ap.parse_args()
PHONE = A.phone
W, H = (390, 844) if PHONE else (1280, 720)
SCENES = {  # start query, s, max seconds, jump-after (press j if not arrived by then), pick on map, stop after arrival
    'landing': dict(q='', max=150),
    'green': dict(q='', max=330),
    'chrome': dict(q='?at=chrome', s=100, max=240, jump=75, pick=True, post=22),
    'hive-a': dict(q='?at=hive', s=200, max=60),
    'hive-b': dict(q='?at=hive', s=1250, max=240, jump=60, pick=True, post=22),
    'desert': dict(q='?at=desert', s=200, max=240, jump=75, pick=True, post=22),
    'core-a': dict(q='?at=core', s=40, max=110),
    'core-b': dict(q='?at=core', s=4120, max=180),
    'core-c': dict(q='?at=core', s=5900, max=200, jump=150, post=8),
    'probe': dict(q='?at=chrome', s=-1, max=1),
}
SC = SCENES[A.scene]
NAME = f"{A.tag + '-' if A.tag else ''}tour-{A.scene}-{'phone' if PHONE else 'desktop'}"
OUT = os.path.join(HERE, '..', '..', '..', 'ride-qc-out', NAME)
os.makedirs(os.path.join(OUT, 'shots'), exist_ok=True)
MAX = A.max or SC['max']
LOGF = open(os.path.join(OUT, 'log.txt'), 'w')
T0 = time.time()
def log(*a):
    m = f'{time.time()-T0:7.1f} ' + ' '.join(str(x) for x in a)
    print(m, flush=True); LOGF.write(m + '\n'); LOGF.flush()

# --- everything below runs in the page ------------------------------------------------------------------------
INIT = """(() => { const f = window.__fr = { d: [], spikes: [], shot: false, last: performance.now(), meta: {} };
  const tick = () => { const n = performance.now(), d = n - f.last; f.last = n;
    const r = window.__ride; let z = '', lab = '';
    if (r) { z = r.ride.zone; lab = 'z' + z + (r.ride.transition.arrived ? ':plaza' : '') + (r.ride.ghost.state !== 'ready' ? ':ghost' : ''); }
    f.d.push([+d.toFixed(1), lab]);
    if (d > 40 && f.d.length > 5) f.spikes.push({ t: +(n / 1000).toFixed(2), ms: Math.round(d), lab, shot: f.shot,
      s: r ? Math.round(r.ride.drive.s) : null, v: r ? Math.round(r.ride.drive.speed) : null, mem: !!(window.__memory && window.__memory.memory.open), ghost: r ? r.ride.ghost.state : '', zoneT: r ? +r.ride.transition.t.toFixed(2) : null,
      progs: r && r.gl ? r.gl.info.programs.length : 0, tris: r && r.gl ? r.gl.info.render.triangles : 0, calls: r && r.gl ? r.gl.info.render.calls : 0, tex: r && r.gl ? r.gl.info.memory.textures : 0 });
    requestAnimationFrame(tick); };
  requestAnimationFrame(tick); })();"""

STATE = """() => { const r = window.__ride; if (!r) return null; const R = r.ride, d = R.drive, tr = R.transition, T = window.__trace, M = window.__memory, rh = r.rhythm;
  const m = M && M.memory; const leg = r.course.legs[Math.min(R.zone, 4)];
  const zl = r.course.legs[Math.min(R.zone, 4)]; const zh = (tr.placed && zl && zl.placed && d.s >= zl.at) ? R.zone : Math.max(0, R.zone - 1);
  return { ready: true, perf: performance.now(), zone: R.zone, zh, mounted: R.mounted, mount: R.mount, cruise: d.cruise, s: d.s, speed: d.speed, air: d.air, y: d.y, scr: R.screen, boostS: R.boostScreen, mapOn: R.mapOn, mapBack: R.mapBack,
    arrived: tr.arrived, map: tr.map, placed: tr.placed, tt: tr.t, at: tr.at, wash: R.wash, ghost: R.ghost.state, charge: R.ghost.charge, feat: window.__ride.ride.featureOverride,
    inLen: leg && leg.in ? leg.in.length : 0, legAt: leg ? leg.at : 0, appear: R.appear, since: R.since, pull: d.pull, pump: d.pump,
    trace: T && { a: T.active, x: T.x, y: T.y, teach: T.teaching, lvl: T.level, down: T.down },
    rh: { a: rh.active, teach: rh.teaching, clock: rh.clock, c: rh.circles.map(c => { const p = c.follow ? c.follow() : c; return { x: p.x, y: p.y, at: c.at }; }) },
    mem: m && { open: m.open, phase: m.phase, step: !!m.step, pressed: m.pressed, seq: m.sequence, round: m.round, status: m.status, strikes: m.strikes,
      tiles: m.tiles.map(t => ({ sx: t.sx, sy: t.sy, truth: M.truthOf(t), slot: t.slot })) },
    sections: { spliced: r.sections.spliced, stair: r.sections.stair, flood: r.sections.flood, hallFrom: r.sections.hallFrom, bulk: r.sections.bulkhead },
    doors: r.doorState.map(x => ({ o: x.opened, lit: x.lit })),
  }; }"""

# every few seconds: DOM text and overlays that run off the viewport, for the layout check
DOMCHK = """() => { const out = []; const vw = innerWidth, vh = innerHeight;
  for (const el of document.querySelectorAll('body *')) {
    const cs = getComputedStyle(el); if (cs.visibility === 'hidden' || cs.display === 'none' || +cs.opacity < .05) continue;
    const r = el.getBoundingClientRect(); if (r.width < 2 || r.height < 2) continue;
    const own = [...el.childNodes].some(n => n.nodeType === 3 && n.textContent.trim());
    const isBtn = el.tagName === 'BUTTON' && cs.visibility !== 'hidden';
    if (!own && !isBtn && el.tagName !== 'CANVAS') continue;
    if (el.tagName === 'CANVAS') continue;
    const off = r.left < -1 || r.top < -1 || r.right > vw + 1 || r.bottom > vh + 1;
    out.push({ tag: el.tagName, txt: (el.innerText || el.getAttribute('aria-label') || '').slice(0, 40), x: Math.round(r.left), y: Math.round(r.top), w: Math.round(r.width), h: Math.round(r.height), off });
  } return out; }"""

class Bot:
    def __init__(s, page, cdp, off):
        s.page, s.cdp, s.off = page, cdp, off
        s.down = False; s.mdown = False; s.st = None; s.shots = {}; s.layout = []; s.hist = []
        s.mx, s.my = W / 2, H * .4

    def vt(s):  # video time now, seconds
        return time.time() - s.t_ctx

    def shot(s, name):
        n = len(s.shots) + 1
        s.page.evaluate("() => { window.__fr.shot = true; }")
        p = os.path.join(OUT, 'shots', f'{n:02d}-{name}.png'); s.page.screenshot(path=p)
        s.page.evaluate("() => requestAnimationFrame(() => requestAnimationFrame(() => { window.__fr.shot = false; }))")
        s.shots[name] = round(s.vt(), 1); log('shot', name, 'video t', s.shots[name])

    # input -----------------------------------------------------------------
    def touch(s, typ, x=None, y=None, tid=1):
        pts = [] if typ == 'touchEnd' else [{'x': x, 'y': y, 'id': tid}]
        s.cdp.send('Input.dispatchTouchEvent', {'type': typ, 'touchPoints': pts})
    def tap(s, x, y):
        if PHONE:
            s.lift(); s.touch('touchStart', x, y); time.sleep(.06); s.touch('touchEnd')
        else:
            s.page.mouse.move(x, y); s.page.mouse.down(); s.page.mouse.up()
    def press(s, x, y):  # hold down at x,y
        if PHONE: s.touch('touchStart', x, y); s.down = True
        else: s.page.mouse.move(x, y); s.page.mouse.down(); s.mdown = True
    def drag_to(s, x, y):
        if PHONE and s.down: s.touch('touchMove', x, y)
        elif not PHONE: s.page.mouse.move(x, y)
    def lift(s):
        if PHONE and s.down: s.touch('touchEnd'); s.down = False
        if not PHONE and s.mdown: s.page.mouse.up(); s.mdown = False
    def holding(s): return s.down or s.mdown

    def scroll_steps(s, total_dy, secs, steps=None):
        """A human-paced scroll: small wheel notches (desktop) or touch drags (phone)."""
        if not PHONE:
            n = steps or max(1, int(secs / .05)); per = total_dy / n
            for _ in range(n):
                s.page.mouse.wheel(0, per); time.sleep(secs / n)
        else:
            # swipe-sized drags up (or down), each ~0.5 s, with a pause: ~ 500px of travel per drag
            drag = 480; sign = 1 if total_dy > 0 else -1
            per_swipe = drag * 2.2  # lenis/native momentum; measured by caller via scrollY
            k = max(1, int(abs(total_dy) / per_swipe)) if not steps else steps
            for _ in range(k):
                y0 = H * (.78 if sign > 0 else .25); y1 = y0 - sign * drag
                s.touch('touchStart', W / 2, y0); s.down = True
                for i in range(1, 11):
                    s.touch('touchMove', W / 2, y0 + (y1 - y0) * i / 10); time.sleep(.025)
                s.touch('touchEnd'); s.down = False
                time.sleep(max(.05, secs / k - .3))

    def getst(s):
        st = s.page.evaluate(STATE)
        s.st = st; return st

    def sample(s, st):
        if not st: return
        rec = dict(t=round(s.vt(), 1), z=st['zone'], s=round(st['s']), v=round(st['speed']), scr=st['scr'], boost=st['boostS'], mapOn=st['mapOn'], arrived=st['arrived'], map=round(st['map'], 2), mem=bool(st['mem'] and st['mem']['open']))
        s.hist.append(rec)
        dom = s.page.evaluate(DOMCHK)
        bad = [d for d in dom if d['off']]
        if bad: s.layout.append({'t': rec['t'], 'off': bad[:8]})

# ---- riding logic -------------------------------------------------------------------------------------------
class Rider:
    def __init__(s, b):
        s.b = b; s.pressed = set(); s.arrivals = 0; s.was_arrived = False; s.arrive_t = 0; s.picked = False; s.featT = 0; s.holdUntil = 0
        s.pick_t = 0; s.jumped = False; s.lastMem = 0; s.t_start = time.time(); s.cruiseOffT = None; s.done = False; s.lastClickPill = 0

    def feature(s, st):
        b = s.b; z = st['zh']; now = time.time()
        if not st['cruise'] or st['arrived'] or st['wash'] >= 0: return
        bs = st['boostS']
        # (The button's the surge's from half way through the change, before the join: a tap there starts its lesson, which waits to be traced.)
        if z == 0 and (st['trace']['a'] or st['trace']['teach'] or (st['placed'] and st['tt'] > .45)): z = 1
        if z == 0 and not bs['shown'] and now - s.featT > 9 and now - s.t_start > 15:
            s.featT = now; b.page.keyboard.press('ArrowUp') if not PHONE else None; log('green: no rocket button on the street (boostS.shown false); nudged with up arrow')
            return
        if not bs['shown']:
            return
        if z == 0:  # green: the rocket just adds a push
            if now - s.featT > 9:
                s.featT = now; b.tap(bs['x'], bs['y']); log('feature: green push at', round(st['s']))
            return
        if z == 1:  # surge: hold, follow the point
            tr = st['trace']
            if b.holding():
                if tr['a'] or tr['teach']:
                    b.drag_to(min(W - 2, max(2, tr['x'])), min(H - 2, max(2, tr['y'])))
                elif now > s.holdUntil:
                    b.lift(); log('surge released lvl', round(tr['lvl'], 2))
            elif now - s.featT > 7 and not tr['a']:
                s.featT = now; s.holdUntil = now + 14
                b.press(bs['x'], bs['y']); log('feature: surge hold at', round(st['s']))
            return
        if z == 2:  # heartbeat circles
            rh = st['rh']
            if rh['a'] and rh['c']:
                c = rh['c'][0]; left = c['at'] - rh['clock']; cid = round(c['at'], 2)
                if rh['teach']:
                    if c['x'] > 0 and ('t', cid) not in s.pressed and now - s.featT > .5:
                        s.pressed.add(('t', cid)); s.featT = now; b.tap(c['x'] * W, c['y'] * H); log('teach click')
                elif -.2 < left < .06 and ('c', cid) not in s.pressed:
                    s.pressed.add(('c', cid)); b.tap(c['x'] * W, c['y'] * H)
                elif not PHONE:
                    b.page.mouse.move(c['x'] * W, c['y'] * H)
            elif now - s.featT > 10:
                s.featT = now; b.tap(bs['x'], bs['y']); log('feature: heartbeat start at', round(st['s']))
            return
        if z == 3:  # slingshot
            if now - s.featT > 11:
                s.featT = now
                x, y = bs['x'], bs['y']
                if x > W - 10 or x < 10: x, y = W * .5, H * .55
                b.press(x, y); log('feature: slingshot draw at', round(st['s']))
                for k in range(1, 9):
                    b.drag_to(x, y + k * (H * .16 / 7)); time.sleep(.04)
                time.sleep(.3); b.lift(); log('slingshot released; v', round(st['speed']))
            return
        if z == 4:  # ghost
            if now - s.featT > 14 and st['ghost'] == 'ready' and st['charge'] >= 1:
                s.featT = now; b.tap(bs['x'], bs['y']); log('feature: ghost at', round(st['s']))

    def memory(s, st):
        m = st['mem']
        if not (m and m['open']): return
        b = s.b; b.lift()
        if 'mem-open' not in s.pressed:
            s.pressed.add('mem-open'); b.shot('memory-open')
        if m['phase'] == 'repeat' and not m['step'] and m['pressed'] < len(m['seq']):
            want = m['seq'][m['pressed']]
            k = ('mem', m['round'], m['pressed'], tuple(m['seq']), int(time.time() / 1.5))
            if k in s.pressed: return
            s.pressed.add(k)
            tile = next((t for t in m['tiles'] if t['truth'] == want), m['tiles'][0])
            b.tap(tile['sx'], tile['sy'])
            if m['pressed'] == 0 and ('mem-repeat', m['round']) not in s.pressed:
                s.pressed.add(('mem-repeat', m['round']))
        s.lastMem = time.time()

    def step(s, st):
        b = s.b; now = time.time(); el = now - s.t_start
        # mount
        if not st['mounted']:
            if st['scr']['shown'] and 'mount' not in s.pressed:
                s.pressed.add('mount'); b.tap(st['scr']['x'], st['scr']['y']); log('pressed pill: mount')
            return
        if st['mount'] < .95: return
        # start riding
        if not st['cruise'] and not st['arrived'] and st['scr']['shown'] and now - s.lastClickPill > 2.5 and not (st['mem'] and st['mem']['open']):
            s.lastClickPill = now; b.tap(st['scr']['x'], st['scr']['y']); log('pressed pill: ride on')
        # arrival / map
        if st['arrived']:
            if not s.was_arrived:
                s.was_arrived = True; s.arrive_t = now; s.arrivals += 1; log('ARRIVED plaza, zone', st['zone'], 's', round(st['s']))
            if st['map'] > .05 and 'map-up-%d' % s.arrivals not in s.pressed:
                s.pressed.add('map-up-%d' % s.arrivals); b.shot('map-rising')
            if st['map'] > .9 and 'map-full-%d' % s.arrivals not in s.pressed:
                s.pressed.add('map-full-%d' % s.arrivals); b.shot('map-full')
            if st['mapOn']['shown'] and st['map'] > .9 and now - s.arrive_t > 4 and SC.get('pick') and 'pick-%d' % s.arrivals not in s.pressed:
                s.pressed.add('pick-%d' % s.arrivals)
                r = st['mapOn']; x, y = min(W - 8, r['x'] + r['w'] / 2), min(H - 8, r['y'] + r['h'] / 2)
                if not PHONE: b.page.mouse.move(x, y); time.sleep(.4); b.shot('map-hover-next')
                b.tap(x, y); s.pick_t = now; s.pick_zone = st['zone']; s.tries = 1; log('picked next zone on map at', round(x), round(y), 'rect', r)
            elif s.pick_t and st['zone'] == getattr(s, 'pick_zone', -1) and now - s.pick_t > 3.5 and s.tries < 4 and st['mapOn']['shown']:
                s.tries += 1; s.pick_t = now; r = st['mapOn']; x, y = r['x'] + r['w'] / 2, r['y'] + r['h'] / 2
                if s.tries == 4:
                    b.page.keyboard.press('n'); log('map click did NOT take after 3 tries; dev key n')
                else:
                    if not PHONE: b.page.mouse.move(x + 3, y + 3); time.sleep(.5)
                    b.tap(x, y); log('map click had no effect (zone still', st['zone'], '); try', s.tries)
            if not SC.get('pick') and st['map'] > .9 and now - s.arrive_t > 7: s.done = True
            return
        else:
            s.was_arrived = False
        if s.pick_t and SC.get('post') and st['tt'] >= .99 and 'post' not in s.pressed:
            s.pressed.add('post'); s.post_t = now; log('transition complete')
        if s.pick_t and getattr(s, 'post_t', 0) and now - s.post_t > SC['post']: s.done = True
        if s.pick_t and not SC.get('post') and now - s.pick_t > 30: s.done = True
        # dev jump near the plaza when the scene says so (the road in is long)
        if SC.get('jump') and el > SC['jump'] and not s.jumped and not st['arrived'] and not s.pick_t and not (st['mem'] and st['mem']['open']):
            s.jumped = True; b.page.keyboard.press('j'); log('dev key j: jump to near the plaza at', round(st['s']))
        if st['mem'] and st['mem']['open']: s.memory(st); return
        s.feature(st)


def landing_run(b, page, full=True):
    """Scroll the whole journey down at a human pace, then a third back up and down again; checkpoints compare the retrace."""
    st = b.getst()
    maxy = page.evaluate("() => document.documentElement.scrollHeight - innerHeight")
    log('scroll height', maxy)
    t0 = time.time()
    # pace: the whole thing in ~25 s
    def y(): return page.evaluate("() => window.scrollY")
    sy0 = y(); log('start scrollY', sy0)
    marks = {}
    shotAt = [.12, .3, .5, .7, .9]
    nextShot = 0
    steps = 0
    while y() < maxy - 3 and time.time() - t0 < 70:
        per = maxy / 500 if not PHONE else None
        if not PHONE:
            page.mouse.wheel(0, per); time.sleep(.05)
        else:
            b.scroll_steps(2000, 1.4, steps=1)
        cy = y()
        if nextShot < len(shotAt) and cy > maxy * shotAt[nextShot]:
            b.shot(f'scroll-down-{int(shotAt[nextShot]*100)}'); marks[('dn', nextShot)] = cy; nextShot += 1
        steps += 1
    log('reached bottom', round(y()), 'in', round(time.time() - t0, 1), 's')
    time.sleep(3.5); b.shot('arrival-at-bike')
    st = b.getst(); log('bike button shown', st['scr'], 'appear', st['appear'])
    time.sleep(2)
    # a third back up
    target = y() - maxy / 3
    stops = []
    t1 = time.time()
    while y() > target and time.time() - t1 < 40:
        if not PHONE: page.mouse.wheel(0, -maxy / 500 * 1.0); time.sleep(.05)
        else: b.scroll_steps(-2000, 1.4, steps=1)
        cy = y()
        if len(stops) < 2 and cy < maxy - maxy * (.1 + .12 * len(stops)):
            time.sleep(1.5); stops.append(round(y())); b.shot(f'scroll-up-{len(stops)}')
    time.sleep(1.5); log('up to', round(y()), 'stops', stops)
    t2 = time.time()
    pos_dn = []
    while y() < maxy - 3 and time.time() - t2 < 60:
        if not PHONE: page.mouse.wheel(0, maxy / 500); time.sleep(.05)
        else: b.scroll_steps(2000, 1.4, steps=1)
        cy = y()
        for i, sy in enumerate(stops):
            if cy >= sy and ('back', i) not in marks:
                marks[('back', i)] = 1; time.sleep(1.5); pos_dn.append(round(y())); b.shot(f'scroll-back-{i+1}')
    time.sleep(3); b.shot('landing-back-at-bike')
    log('back down', round(y()), 'stops redone at', pos_dn)
    return dict(maxy=maxy, up_stops=stops, back_stops=pos_dn)


def main():
    with sync_playwright() as p:
        ctx = open_context(p, W, H, touch=PHONE, video_dir=OUT, engine='webkit' if A.webkit else 'chrome')
        t_ctx = time.time()
        page = ctx.pages[0]
        errors, http = [], []
        page.on('pageerror', lambda e: (errors.append('PAGEERROR ' + str(e)[:400]), log('PAGEERROR', str(e)[:300])))
        page.on('console', lambda m: (errors.append(m.text[:300] + ' @ ' + m.location.get('url','')[:150]), log('CONSOLE-ERROR', m.text[:300], m.location.get('url','')[:150])) if m.type == 'error' else None)
        page.on('response', lambda r: (http.append([r.status, r.url[:200]]), log('HTTP', r.status, r.url[:160])) if r.status >= 400 else None)
        page.on('requestfailed', lambda r: (http.append(['FAILED', r.url[:200]]), log('REQFAILED', r.url[:160])) if 'favicon' not in r.url else None)
        page.on('crash', lambda *_: log('PAGE CRASHED'))
        page.add_init_script(INIT)
        cdp = None if A.webkit else ctx.new_cdp_session(page)  # (touch only; Safari's engine has none)
        b = Bot(page, cdp, 0); b.t_ctx = t_ctx
        url = f'http://localhost:{A.port}/' + SC['q']
        s0 = A.s if A.s >= 0 else SC.get('s', -1)
        if s0 >= 0 and A.scene != 'probe': url += f'&s={int(s0)}'
        log('goto', url, 'viewport', W, H, 'phone' if PHONE else 'desktop')
        page.goto(url, wait_until='domcontentloaded', timeout=180000)
        # video time offset for the in-page clock
        pn = page.evaluate('() => performance.now()'); b.perf_off = (time.time() - t_ctx) - pn / 1000
        if not PHONE: page.mouse.move(W / 2, H * .4)
        info = {}
        status = 'ok'
        try:
            if A.scene == 'probe':
                time.sleep(25); st = b.getst(); log('probe', json.dumps({k: st[k] for k in ('zone', 'inLen', 'legAt', 's', 'arrived', 'mounted')}))
                for k in range(1, 5):
                    log('leg', k, page.evaluate(f"() => {{ const l = window.__ride.course.legs[{k}]; return {{ready:l.ready, placed:l.placed, inLen:l.in&&l.in.length, outLen:l.out&&l.out.length, at:l.at}}; }}"))
            elif A.scene == 'landing':
                # loading still clears
                t = time.time()
                while time.time() - t < 90:
                    ok = page.evaluate("() => !!window.__ride")
                    if ok: break
                    time.sleep(.3)
                log('canvas handle up after', round(time.time() - t, 1), 's')
                while time.time() - t < 120:
                    still = page.evaluate("() => { const e = [...document.querySelectorAll('body *')].find(x => /FILLING THE FALLS/i.test(x.textContent) && x.children.length === 0); if (!e) return 0; const c = getComputedStyle(e); let o = 1, n = e; while (n) { o *= +getComputedStyle(n).opacity; n = n.parentElement; } return o; }")
                    if still < .02: break
                    time.sleep(.3)
                log('loading still cleared after', round(time.time() - t, 1), 's'); b.shot('loading-cleared')
                time.sleep(2)
                info = landing_run(b, page)
            else:
                run_scene(b, page, info)
        except Exception as e:
            import traceback; status = 'exception ' + traceback.format_exc()[-600:]; log(status)
        log('STATUS', status)
        try:
            fr = page.evaluate("() => ({ d: window.__fr.d, spikes: window.__fr.spikes })")
        except Exception as e:
            fr = {'d': [], 'spikes': []}
        d = sorted(x[0] for x in fr['d'][5:])
        stats = {}
        try: stats['warm'] = page.evaluate("() => window.__warm || null"); log('WARM', stats['warm'])  # precompile.ts's warm draws: queued, drawn, failed
        except Exception: pass
        if d: stats['all'] = dict(n=len(d), median=d[len(d) // 2], p95=d[int(len(d) * .95)], max=d[-1])
        by = {}
        for ms, lab in fr['d'][5:]: by.setdefault(lab, []).append(ms)
        stats['by'] = {k: dict(n=len(v), median=sorted(v)[len(v) // 2], p95=sorted(v)[int(len(v) * .95)], max=max(v)) for k, v in by.items()}
        for sp in fr['spikes']: sp['video_t'] = round(sp['t'] + b.perf_off, 1)
        stats['spikes_over_40ms'] = [x for x in fr['spikes'] if not x['shot']]
        stats['spikes_during_screenshots'] = len([x for x in fr['spikes'] if x['shot']])
        stats.update(errors=errors[:40], http=http[:40], status=status, shots=b.shots, layout_offscreen=b.layout[:40], info=info, url=url)
        json.dump(stats, open(os.path.join(OUT, 'stats.json'), 'w'), indent=1)
        json.dump(b.hist, open(os.path.join(OUT, 'ui-samples.json'), 'w'))
        log('FRAMES', json.dumps(stats.get('all')), 'spikes', len(stats['spikes_over_40ms']), 'errors', len(errors), 'http', len(http))
        video = page.video
        close_context(ctx)
        try:
            os.replace(video.path(), os.path.join(OUT, 'video.webm')); log('VIDEO', os.path.join(OUT, 'video.webm'))
        except Exception as e: log('video move failed', e)


def run_scene(b, page, info):
    # wait for the ride to be there
    t = time.time(); st = None
    while time.time() - t < 150:
        st = b.getst()
        if st and (A.scene == 'green' or (st['placed'] and st['mounted'] and st['mount'] > .95)): break
        time.sleep(.3)
    log('ready after', round(time.time() - t, 1), 's; zone', st and st['zone'], 'inLen', st and st['inLen'], 's', st and round(st['s']))
    if A.scene == 'green':
        # scroll down to the bike at a faster pace (the landing run is its own recording), then mount
        maxy = page.evaluate("() => document.documentElement.scrollHeight - innerHeight")
        time.sleep(2)
        t0 = time.time()
        while page.evaluate("() => window.scrollY") < maxy - 3 and time.time() - t0 < 80:
            if PHONE: b.scroll_steps(2000, 1.0, steps=1)
            else: page.mouse.wheel(0, maxy / 200); time.sleep(.04)
        time.sleep(4); b.shot('at-bike')
    r = Rider(b); lastSample = 0; lastShot = time.time(); n = 0
    tstart = time.time()
    b.shot('start')
    while time.time() - tstart < MAX and not r.done:
        st = b.getst()
        if not st: time.sleep(.1); continue
        r.step(st)
        now = time.time()
        if now - lastSample > 3:
            lastSample = now; b.sample(st)
            log(f". z{st['zone']} s={st['s']:.0f} v={st['speed']:.0f} cruise={st['cruise']} arr={st['arrived']} map={st['map']:.2f} tt={st['tt']:.2f} mem={bool(st['mem'] and st['mem']['open'])} ghost={st['ghost']} air={st['air']} y={st['y']:.1f} tr={st['trace'] and st['trace']['a']} boost={st['boostS']['shown']}@{st['boostS']['x']:.0f},{st['boostS']['y']:.0f}")
        if now - lastShot > 8 and not st['arrived']:
            lastShot = now; n += 1; b.shot(f'ride-{n:02d}-s{int(st["s"])}')
        time.sleep(.03)
    b.lift()
    info['arrivals'] = r.arrivals; info['final'] = {k: st[k] for k in ('zone', 's', 'arrived', 'map')}
    time.sleep(1); b.shot('end')


main()
subprocess.run([sys.executable, os.path.join(HERE, 'sheets.py'), os.path.join(OUT, 'video.webm'), '--fps', '1', '--cols', '3', '--rows', '3', '--width', '640', '--tag', 'x'], check=False)
