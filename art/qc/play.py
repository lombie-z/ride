"""One bot, one page load, the whole boss from ?at=core: real mouse and keys (or touch), only reading state. Needs the dev server up and python with playwright.
usage: play.py [--name run1] [--lose one,two,three] [--skill .85] [--start ?at=core] [--w 1280 --h 720] [--max 1500] [--leave PHASE]"""
import argparse, json, os, random, sys, time
from playwright.sync_api import sync_playwright
from browser import OUT_ROOT, close_context, open_context

HERE = os.path.dirname(os.path.abspath(__file__))
ap = argparse.ArgumentParser()
ap.add_argument('--name', default='run')
ap.add_argument('--lose', default='')
ap.add_argument('--skill', type=float, default=.85)
ap.add_argument('--memskill', type=float, default=.92)
ap.add_argument('--start', default='?at=core')
ap.add_argument('--w', type=int, default=1280)
ap.add_argument('--h', type=int, default=720)
ap.add_argument('--max', type=float, default=1500)
ap.add_argument('--leave', default='')
ap.add_argument('--sloppy', action='store_true')
ap.add_argument('--webkit', action='store_true', help="Safari's engine (mouse only: no CDP, so no touch or throttle)")
ap.add_argument('--video', action='store_true', help='record the whole run to OUT/video.webm')
ap.add_argument('--out', default='', help='where shots and logs go (default ../ride-qc-out/NAME, beside the project)')
ap.add_argument('--throttle', type=float, default=0, help='CPU slowdown factor, e.g. 4 for a mid phone')
ap.add_argument('--port', type=int, default=3004)
ap.add_argument('--dpr', type=float, default=0)
ap.add_argument('--nofollow', action='store_true')
ap.add_argument('--touch', action='store_true')
A = ap.parse_args()
W, H = A.w, A.h
OUT = A.out or os.path.join(OUT_ROOT, A.name)
os.makedirs(OUT, exist_ok=True)
LOSE = set(x for x in A.lose.split(',') if x)

INIT = """
(() => { const f = window.__fr = { by: {}, spikes: [], label: 'load', shot: false, last: performance.now(), total: 0 };
  const lab = () => { const r = window.__ride; if (!r) return 'load'; const b = r.boss; const F = window.__fight, T = window.__three, E = window.__ending, R = window.__bossRun;
    if (!b.phase) return r.ride.mounted ? 'plaza' : 'landing';
    if (b.phase === 'run' || b.phase === 'armoury') return b.phase + ':' + (R ? R.run.state : '');
    if (b.phase === 'one' || b.phase === 'two') return b.phase + ':' + (F ? F.fight.mode : '');
    if (b.phase === 'collapse' || b.phase === 'three') return b.phase + ':' + (T ? T.three.stage : '');
    return b.phase + ':' + (E ? E.ending.stage : ''); };
  const tick = () => { const n = performance.now(); const d = n - f.last; f.last = n; f.total++;
    const l = lab(); (f.by[l] = f.by[l] || []).push(+d.toFixed(1));
    if (d > 28) f.spikes.push([+(n/1000).toFixed(1), Math.round(d), l, f.shot ? 'shot' : '', window.__ride && window.__ride.gl ? window.__ride.gl.info.programs.length : 0]);
    requestAnimationFrame(tick); };
  requestAnimationFrame(tick);
  const au = window.__au = { by: {}, clip: 0, an: null };
  const oc = AudioNode.prototype.connect;
  AudioNode.prototype.connect = function (d, ...a) {
    if (d === this.context?.destination && !au.an) {
      const an = this.context.createAnalyser(); an.fftSize = 2048; oc.call(this, an); au.an = an; const buf = new Float32Array(2048);
      setInterval(() => { an.getFloatTimeDomainData(buf); let pk = 0, e = 0; for (const v of buf) { const m = Math.abs(v); if (m > pk) pk = m; e += v * v; } const l = lab(); const k = l.split(':')[0];
        const o = au.by[k] = au.by[k] || { pk: 0, e: 0, n: 0, clip: 0 }; o.pk = Math.max(o.pk, pk); o.e += e / 2048; o.n++; if (pk >= 0.999) o.clip++; }, 200);
    }
    return oc.call(this, d, ...a);
  };
})();
"""

STATE = """() => { const r = window.__ride; if (!r) return null; const b = r.boss, d = r.ride.drive, F = window.__fight, T = window.__trace, M = window.__memory, Rn = window.__bossRun, Th = window.__three, En = window.__ending;
  const leg = r.course.legs[4]; const m = M && M.memory; const rh = r.rhythm; const ff = F && F.fight;
  const wreck = r.roadRing && r.roadRing.ready ? r.roadRing.data.wreck : null;
  let throughWreck = 0, foeWreck = 0;
  const wg = r.bossScene.groups.get('Wreck');
  if (wreck && wg && wg.visible && b.me && b.me.arc === wreck.arc) { let dth = ((b.me.theta - wreck.theta + 9.42477796) % 6.283185307) - 3.14159265; if (Math.abs(dth) * 183.9 < wreck.length / 2 + 3) throughWreck = 1; }
  if (wreck && wg && wg.visible && b.foe.arc === wreck.arc && (b.phase === 'one' || b.phase === 'two') && ff && ff.foe !== 'gone') { const th = b.foe.s / 183.9; let dth = ((th - wreck.theta + 9.42477796) % 6.283185307) - 3.14159265; if (Math.abs(dth) * 183.9 < wreck.length / 2) foeWreck = 1; }
  return { now: performance.now(), phase: b.phase, t: b.t, armour: b.armour, speed: d.speed, y: d.y, air: d.air, cruise: d.cruise, s: d.s, u: d.s - (leg ? leg.at : 0), asked: b.asked, alarm: b.alarm, going: b.going,
    mounted: r.ride.mounted, mount: r.ride.mount, wash: r.ride.wash, zone: r.ride.zone, arrived: r.ride.transition.arrived, map: r.ride.transition.map,
    feat: r.ride.featureOverride, boostFn: !!r.ride.boostPress, boostS: r.ride.boostScreen, mapOn: r.ride.mapOn, ghost: r.ride.ghost.state,
    me: b.me && {arc:b.me.arc, level:b.me.level, th:b.me.theta, s:b.me.s}, foeArc: b.foe.arc, foeS: b.foe.s, foeV: b.foe.speed, stop: b.stop, cruiseO: b.cruise,
    throughWreck, foeWreck, ready: r.bossScene.ready,
    run: Rn && {state: Rn.run.state, hands: {held: Rn.bossHands.held, ready: Rn.bossHands.ready, pose: Rn.bossHands.pose, rR: Rn.bossHands.raisedR, rL: Rn.bossHands.raisedL}, off: Rn.bossHands.offered.shown,
      gates: Rn.run.gates.map(g => ({i: g.i, s: g.s, state: g.state, tt: g.tt, depth: g.depth, contact: g.contact, at: g.at, drop: g.drop, tClip: g.tClip, late: g.late, press: g.press, early: g.early})), taught: Rn.run.taught, hint: Rn.run.hint, flash: Rn.run.flash,
      bench: (() => { const b = Rn.current.pieces && Rn.current.pieces.bench; return b ? {x: b.position.x, off: Rn.current.pieces.benchZ - b.position.z, prog: Rn.run.bench} : null; })()},
    f: F && F.summary(), inner: ff && { stage: ff.stage, flame: ff.flame, bolt: ff.bolt, foeBolt: ff.foeBolt, charge: ff.charge, cover: ff.cover, covering: ff.covering, say: ff.say, sayT: ff.sayT, copy: ff.copy, mr: ff.modelsReady },
    metal: F && F.metal && (() => { const m = F.metal, un = Math.sqrt(innerWidth * innerHeight) / 133; return { teach:m.teach, on:m.on, done:m.done, round:m.round, heat:m.heat, over:m.over, arcing:m.arcing, slow:m.slow, amount:m.shield.amount, hits:m.shield.hits, taken:m.shield.taken, fine:m.shield.fine, at:m.at, sy:(m.at.top+m.at.bottom)/2/innerHeight, sx:m.at.x/innerWidth, view:{look:b.view.look,pitch:b.view.pitch,fov:b.view.fov}, slope:(b.me&&window.__fight.arcAt(b.me.arc,b.me.s).slope)||0, beads:m.beads.map(q=>({x:q.x*un,y:q.y*un})) }; })(),
    fork: ff && ff.fork && { pick:ff.fork.pick, taken:ff.fork.taken, dist:ff.fork.dist, branches:ff.fork.branches.map(x=>({ramp:x.ramp,toHim:x.toHim,word:x.word})) },
    trace: T && {a:T.active, x:T.x, y:T.y, teach:T.teaching, lvl:T.level, lost:T.lost},
    rh: {a:rh.active, teach:rh.teaching, clock:rh.clock, slow:rh.slow, landed:rh.landed, hits:rh.hits, c: rh.circles.map(c=>{ const p = c.follow ? c.follow() : c; return {x:p.x,y:p.y,at:c.at}; })},
    mem: m && {open:m.open, phase:m.phase, step:!!m.step, pressed:m.pressed, seq:m.sequence, rule:m.rule, strikes:m.strikes, round:m.round, status:m.status,
          tiles:m.tiles.map(t=>({sx:t.sx, sy:t.sy, truth:M.truthOf(t), slot:t.slot}))},
    th: Th && {stage: Th.three.stage, legs: Th.three.legs, rams: Th.three.rams, cover: Th.three.cover, ct: Th.collapse.t, left: Th.collapse.left},
    end: En && {stage: En.ending.stage, t: En.ending.t, next: En.ending.next},
  }; }"""

class Run:
    def __init__(s, page, errors):
        s.page, s.errors = page, errors
        s.t0 = time.time(); s.last = {}; s.shots = set(); s.clicked = set(); s.lastPeriodic = 0
        s.lost = set(); s.boosts = 0; s.nextRam = 0; s.dragNext = False; s.pressedRun = set(); s.anom = {}; s.gplan = {}; s.gseen = {}; s.gpress = {}; s.shots_g = set(); s.pending = []
        s.beats = []; s.pressAt = 0; s.st = None; s.phaseAt = {}; s.mx, s.my = W/2, H*.4; s.down = False

    def log(s, m):
        print(f'{time.time()-s.t0:7.1f} {m}', flush=True)

    def beat(s, name, once=True):
        if once and name in s.shots: return
        s.shots.add(name)
        s.page.evaluate("() => { window.__fr.shot = true; }")
        s.page.screenshot(path=os.path.join(OUT, f'{len(s.shots):02d}-{name}.png'))
        s.page.evaluate("() => requestAnimationFrame(() => requestAnimationFrame(() => { window.__fr.shot = false; }))")
        s.log(f'shot {name}')

    def anomaly(s, key, detail=''):
        if key not in s.anom:
            s.log(f'!! {key} {detail}')
        s.anom[key] = s.anom.get(key, 0) + 1

    def move(s, x, y, hover=False):
        s.mx, s.my = x, y
        if A.touch:
            if hover: return
            s.cdp.send('Input.dispatchTouchEvent', {'type': 'touchMove' if s.down else 'touchStart', 'touchPoints': [{'x': x, 'y': y, 'id': 1}]})
            s.down = True
        else:
            s.page.mouse.move(x, y)

    mdown = False
    def mhold(s, v):
        if A.touch or v == s.mdown: return
        s.mdown = v
        (s.page.mouse.down if v else s.page.mouse.up)()

    def lift(s):
        if A.touch and s.down:
            s.cdp.send('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []})
            s.down = False

    def click(s, x, y):
        if A.touch:
            s.lift(); s.page.touchscreen.tap(x, y)
        else:
            s.page.mouse.move(x, y); s.page.mouse.down(); s.page.mouse.up()

    def space_or_tap(s, st, x, y):
        if A.touch: s.click(x, y)
        else: s.page.keyboard.press(' ')

    def boost_drag(s, st):
        b = dict(st['boostS'])
        if b['x'] > W - 10 or b['x'] < 10: b['x'] = W * .5; b['y'] = H * .55
        if A.touch:
            s.lift()
            s.cdp.send('Input.dispatchTouchEvent', {'type': 'touchStart', 'touchPoints': [{'x': b['x'], 'y': b['y'], 'id': 2}]})
            for k in range(1, 8):
                s.cdp.send('Input.dispatchTouchEvent', {'type': 'touchMove', 'touchPoints': [{'x': b['x'], 'y': b['y'] + k * 22, 'id': 2}]}); time.sleep(.03)
            s.cdp.send('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []})
        else:
            s.page.mouse.move(b['x'], b['y']); s.page.mouse.down()
            for k in range(1, 8):
                s.page.mouse.move(b['x'], b['y'] + k * 22); time.sleep(.03)
            s.page.mouse.up()

    def track(s, st):
        ph = st['phase']; sub = ''
        if ph in ('run', 'armoury') and st['run']: sub = st['run']['state']
        elif ph in ('one', 'two') and st['f']: sub = f"{st['f']['mode']}|{st['f']['foe']}"
        elif ph in ('collapse', 'three') and st['th']: sub = st['th']['stage']
        elif ph == 'ending' and st['end']: sub = str(st['end']['stage'])
        key = f'{ph}|{sub}'
        if key != s.last.get('key'):
            s.last['key'] = key
            f = st['f'] or {}
            s.log(f"{key} armour {st['armour']:.2f} hull {f.get('hull')} gap {f.get('gap')} me {st['me'] and st['me']['arc']} foe {st['foeArc']} v {st['speed']:.0f}/{st['foeV']:.0f} u {st['u']:.0f} feat {st['feat']} boostFn {st['boostFn']} pod {st['boostS']['shown']} hands {st['run'] and st['run']['hands']['pose']}/{st['run'] and st['run']['hands']['held']} legs {st['th'] and st['th']['legs']} rams {st['th'] and st['th']['rams']}")
        if ph != s.last.get('phase'):
            s.last['phase'] = ph
            s.phaseAt[ph] = time.time() - s.t0
            s.log(f'=== PHASE {ph} at {s.phaseAt[ph]:.1f}s; feat {st["feat"]} boostFn {st["boostFn"]} cruise {st["cruiseO"]}')
        if st['me'] and st['me']['arc'].startswith(('wall','gantry')): s.anomaly('rider-on-boss-arc', st['me']['arc'])
        if st['throughWreck']: s.anomaly('through-wreck', f"{ph} me {st['me']} ")
        if st['foeWreck']: s.anomaly('foe-through-wreck', f"{ph} foe {st['foeArc']} {st['foeS']:.0f}")
        # the gates all had their say by the armoury, and the bench is out of the lane before the bike's at it
        r = st['run']
        if ph in ('armoury', 'one') and r and 'gates-checked' not in s.shots:
            s.shots.add('gates-checked')
            bad = [g['i'] for g in r['gates'] if g['state'] != 'done' or not g['contact']]
            if len(r['gates']) != 5 or bad: s.anomaly('gates-unresolved', f"{len(r['gates'])} gates, not done: {bad}")
            s.log('gates: ' + ' '.join(f"{g['i']}:{g['contact']}" for g in r['gates']) + f" taught {r['taught']}")
        if ph in ('armoury', 'one') and r and r.get('bench') and st['speed'] > 3 and r['state'] in ('raised', 'go', 'blown'):
            bx = 8639.545 + (st['u'] - 12076.02)
            if abs(bx - r['bench']['x']) < 4.7 and abs(r['bench']['off']) < 2.8: s.anomaly('rode-through-bench', f"x {bx:.1f} bench {r['bench']['x']:.1f} off {r['bench']['off']:.1f} state {r['state']}")
        # weapons
        if ph in ('one', 'two', 'collapse', 'three') and st['run'] and not st['run']['hands']['held']: s.anomaly('weapons-not-held-' + ph)
        # (The stage turns to 'off' a frame before the hands hear of it: not that frame.)
        if ph == 'ending' and st['end'] and st['end']['stage'] not in ('coast', 'still') and st['end']['t'] > .2 and st['run'] and st['run']['hands']['held']:
            s.anomaly('weapons-held-off-bike-state', st['end']['stage'])
        # periodic
        if time.time() - s.lastPeriodic > 8:
            s.lastPeriodic = time.time()
            f = st['f'] or {}
            s.log(f"  . {ph} {sub} armour {st['armour']:.2f} hull {f.get('hull')} gap {f.get('gap')} me {st['me'] and st['me']['arc']} foe {st['foeArc']} v {st['speed']:.0f} lvl {st['trace'] and round(st['trace']['lvl'],2)} trips {f.get('trips')}")

    def play_memory(s, m):
        if m['phase'] == 'repeat' and not m['step'] and m['pressed'] < len(m['seq']):
            want = m['seq'][m['pressed']]
            k = ('mem', m['round'], m['pressed'], m['strikes'], tuple(m['seq']), int(time.time() / 2.5))
            if k in s.clicked: return
            s.clicked.add(k)
            tile = next(t for t in m['tiles'] if t['truth'] == want)
            if random.random() > A.memskill:
                tile = next(t for t in m['tiles'] if t['truth'] != want)
            s.log(f"mem press r{m['round']} {m['pressed']}/{len(m['seq'])} strikes {m['strikes']} rule {m['rule']} right {tile['truth']==want}")
            if not A.touch and random.random() < .3:
                s.page.keyboard.press({0:'ArrowUp',1:'ArrowLeft',2:' ',3:'ArrowRight',4:'ArrowDown'}[tile['slot']])
            else:
                s.click(tile['sx'], tile['sy'])

    def play_circles(s, rh, lose=False):
        c = rh['c'][0]; left = c['at'] - rh['clock']; cid = round(c['at'], 2)
        now = time.time()
        # (How long between ticks while circles are up: a bot that looks too seldom misses a ring's whole window, which is the bot's fault and not the game's.)
        gap = now - getattr(s, 'lastCircleTick', now); s.lastCircleTick = now
        s.circleGap = max(getattr(s, 'circleGap', 0), gap if gap < 2 else 0)
        s.seenCircles = getattr(s, 'seenCircles', {})
        if rh['teach']:
            if c['x'] > 0:
                s.click(c['x'] * W, c['y'] * H); s.log('teaching click'); time.sleep(.2)
            return
        if lose: return
        # (A tap takes a few ms to land, more on a slow page: it's started a little ahead of the beat on touch.)
        ahead = .10 if A.touch else .05
        if -.2 < left < ahead:
            if cid not in s.clicked:
                s.clicked.add(cid)
                s.seenCircles[cid] = 'tapped' if random.random() <= A.skill else 'skipped (the bot'"'"'s own skill roll)'
                if s.seenCircles[cid] == 'tapped':
                    t0 = time.time()
                    s.click(c['x'] * W, c['y'] * H)
                    s.log(f"  tap circle {c['x']*W:.0f},{c['y']*H:.0f} left {left:+.3f} took {1000*(time.time()-t0):.0f}ms tick gap max {1000*s.circleGap:.0f}ms hits {rh['hits']}/{rh['landed']} circles {[(round(q['x']*W),round(q['y']*H)) for q in rh['c']]}")
                else: s.log(f'  circle {cid} skipped by the bot'"'"'s skill roll')
        else:
            if cid not in s.seenCircles and left < -.2: s.seenCircles[cid] = 'window missed'; s.log(f'  !! circle {cid} slipped past between ticks (gap max {1000*s.circleGap:.0f}ms)'); s.anomaly('bot-missed-window')
            s.move(c['x'] * W, c['y'] * H, hover=True)

    def fight(s, st):
        ph = st['phase']; lose = ph in LOSE and ph not in s.lost
        if st['mem']['open']:
            s.lift()
            s.beat(f'{ph}-taser-tiles' )
            if lose and st['mem']['phase'] == 'repeat' and not st['mem']['step']:
                pass
            s.play_memory(st['mem'])
            return
        rr = st['rh']
        if (rr['hits'], rr['landed']) != s.last.get('rh'):
            s.last['rh'] = (rr['hits'], rr['landed'])
            if ph == 'two': s.log(f"  shots hits {rr['hits']} landed {rr['landed']} armour {st['armour']:.2f} hull {(st['f'] or {}).get('hull')}")
        if st['rh']['a'] and st['rh']['c']:
            s.mhold(False)
            s.lift()
            s.play_circles(st['rh'], lose)
            return
        if ph == 'two' and st['f']['mode'] in ('metal', 'fire', 'tow'):
            q = st['metal']
            if not q['at']['on'] or q['sy'] > .72 or q['sy'] < .15:
                now = time.time()
                if now - getattr(s, 'lastFrame', 0) > 1:
                    s.lastFrame = now
                    s.log(f"  FRAME {st['f']['mode']} on {q['at']['on']} x {q['sx']:.2f} y {q['sy']:.2f} look {q['view']['look']:.0f} pitch {q['view']['pitch']:.0f} fov {q['view']['fov']:.0f} slope {q['slope']:.2f} me {st['me'] and st['me']['arc']} foe {st['foeArc']} gap {st['f'].get('gap')}")
        if ph == 'two' and st['f']['mode'] == 'metal':
            m = st['metal']
            if m['teach']: s.beat(f"two-teach{m['teach']}")
            elif m['on'] and not m['done']:
                if len(m['beads']) > 6: s.beat(f"two-metal-r{m['round']}")
                if m['arcing']: s.beat(f"two-arc-r{m['round']}")
                if m['amount'] > .3: s.beat(f"two-shield-part-r{m['round']}")
            elif m['done'] and m['amount'] > 0 and m['fine'] >= 1: s.beat(f"two-shield-clean-r{m['round']}")
            if not m['beads']:
                s.mhold(False); s.lift(); return
            if lose and not m['teach']:
                s.mhold(False); s.lift(); return
            at = m['at']; tx, ty = at['x'], (at['top'] + at['bottom']) / 2
            b = min(m['beads'], key=lambda q: (q['x'] - tx) ** 2 + (q['y'] - ty) ** 2)
            if m['over'] or m['heat'] > .92:
                s.mhold(False); s.lift()
            else:
                s.move(min(W - 1, max(1, b['x'])), min(H - 1, max(1, b['y'])))
                s.mhold(True)
            return
        s.mhold(False)
        if ph == 'two':
            if st['f']['mode'] == 'fire': s.beat(f"two-shots-{st['metal']['taken']}")
            return
        if lose and not st['trace']['teach'] and st['t'] > 8:
            # Not following: he hunts, it takes the hull.
            s.move(5, 5)
            return
        if st['fork'] and not st['fork']['taken']:
            br = st['fork']['branches']
            i = next((k for k, b in enumerate(br) if b['toHim']), 0)
            s.beat(f'{ph}-fork')
            return
        if st['trace']['a']:
            s.move(st['trace']['x'], st['trace']['y'])
        else:
            s.move(W / 2, H * .4)

    def gate_free(s, st, r, secs):
        """No gate within `secs` of the bike, so a screenshot (it takes a third of a second) won't cost a press."""
        for g in r['gates']:
            if g['state'] in ('done', 'clipped'): continue
            ttc = (g['s'] - 2.5 - st['u']) / max(st['speed'], 10)
            if g['state'] == 'wait' and ttc < secs + g['tClip'] + g['late']: return False
            if g['state'] == 'closing' and not g['contact']: return False
        return True

    def play_gates(s, st, r):
        """Presses the boost in each gate's window at --skill's rate (a tap anywhere, the pod or Space, by turns); checks what the gates did against what the bike saw."""
        for g in r['gates']:
            i = g['i']
            # (Decided once the door's started: a reaction, then the press.)
            if g['state'] == 'closing' and not g['contact'] and i not in s.gplan:
                s.gplan[i] = {'press': random.random() <= A.skill, 'rt': random.uniform(.12, .3), 'how': ['key', 'anywhere', 'pod'][i % 3]}
                s.log(f"gate {i} closing: plan {s.gplan[i]} tClip {g['tClip']:.2f} v {st['speed']:.0f} hint {st['run'] and st['run']['hint']:.2f}")
            pl = s.gplan.get(i)
            if pl and pl['press'] and i not in s.gpress and g['state'] == 'closing' and not g['contact'] and g['tt'] >= pl['rt']:
                s.gpress[i] = g['tt']
                b = st['boostS']
                how = pl['how']
                if A.touch:
                    if how == 'anywhere' or not b['shown']: s.click(W * .5, H * .3)
                    else: s.click(b['x'], b['y'])
                elif how == 'key' or (how == 'pod' and not b['shown']): s.page.keyboard.press(' ')
                elif how == 'anywhere': s.click(W * .4, H * .3)
                else: s.click(b['x'], b['y'])
                s.log(f"gate {i} press ({how}) at tt {g['tt']:.2f} u-rel {st['u'] - g['s']:.1f} v {st['speed']:.0f}")
            # What happened: the bike's own view of it (the last tick's drawn depth, the road crossing the door), not the game's verdict.
            last = s.gseen.get(i)
            rel = st['u'] - g['s']
            if last and last['rel'] < 0 <= rel and g['state'] != 'wait':
                if last['depth'] >= 6.2 and g['contact'] != 'clip': s.anomaly('rode-through-shut-gate-unclipped', f"gate {i} depth {last['depth']:.1f} contact {g['contact']}")
            if g['contact'] == 'clip' and g['at'] < 5.5: s.anomaly('clipped-while-clear', f"gate {i} at {g['at']:.2f}")
            if g['contact'] and i not in s.shots_g:
                s.shots_g.add(i)
                pressed = i in s.gpress
                good = pressed and s.gpress[i] <= g['tClip'] - .12
                if good and g['contact'] == 'clip': s.anomaly('pressed-in-window-yet-clipped', f"gate {i} press tt {s.gpress[i]:.2f} tClip {g['tClip']:.2f}")
                if not pressed and g['contact'] == 'clean': s.anomaly('cruise-made-it-through', f"gate {i} depth at contact {g['at']:.2f}")
                s.log(f"gate {i} {g['contact']} (pressed {s.gpress.get(i)}, tt at contact {g['tt']:.2f}, depth {g['at']:.2f}, speed now {st['speed']:.0f})")
                s.pending.append((f"gate{i}-{g['contact']}", 0))
            s.gseen[i] = {'rel': rel, 'depth': g['depth']}
        if s.pending and s.gate_free(st, r, 2.5):
            name, _ = s.pending.pop(0)
            s.beat(name)

    def run_in(s, st):
        u = st['u']; m = None
        r = st['run']
        if not r: return
        marks = s.marks
        if r['state'] == 'ride':
            if st['alarm'] > 1.1: s.beat('alarm')
            if st['air']: s.beat('kerb-leap')
            du = u - marks['s_helix0']
            s.play_gates(st, r)
            if du > 30 and s.gate_free(st, r, 3.0): s.beat('spiral')
        elif r['state'] == 'offer':
            if st['t'] and 'offer' not in s.shots: time.sleep(.65); s.beat('armoury-offer')
            if 'take' not in s.pressedRun and r['off']:
                s.pressedRun.add('take'); time.sleep(.5)
                bt = s.page.evaluate("""() => [...document.querySelectorAll('button[aria-label="Take the weapons"]')].map(b => { const r = b.getBoundingClientRect(); return [r.x+r.width/2, r.y+r.height/2, getComputedStyle(b).visibility]; })""")
                s.log(f'take buttons {bt}')
                if bt and bt[0][2] == 'visible': s.click(bt[0][0], bt[0][1])
                else: s.space_or_tap(st, W/2, H/2)
        elif r['state'] == 'raised':
            s.beat('armoury-taken')
        elif r['state'] == 'blown':
            s.beat('burst')

    def three(s, st):
        th = st['th']
        if not th: return
        ph = st['phase']; lose = 'three' in LOSE and 'three' not in s.lost
        if ph == 'collapse':
            s.lift()
            if th['ct'] > .5: s.beat('collapse-start')
            if th['ct'] > 3.4: s.beat('collapse-burst')
            if th['ct'] > 8: s.beat('collapse-overhead')
            if th['ct'] > 13: s.beat('collapse-late')
            s.move(W/2, H*.4, hover=True)
        if th['stage'] == 'circles' and ph == 'three':
            s.beat('circles-first')
            if th['legs'] <= 4: s.beat('circles-limp')
            if st['rh']['c']:
                s.play_circles(st['rh'], lose)
        elif th['stage'] == 'ram':
            s.beat('ram-first')
            now = time.time()
            if now > s.nextRam:
                if s.dragNext or A.touch:
                    s.boost_drag(st); s.log(f'ram drag launch, rams {th["rams"]} pod {st["boostS"]["x"]:.0f},{st["boostS"]["y"]:.0f} v {st["speed"]:.0f} gap {st["foeS"]-st["me"]["s"]:.0f}')
                else:
                    s.page.keyboard.down(' '); time.sleep(.45); s.page.keyboard.up(' ')
                    if not st['boostS']['shown']: s.anomaly('no-pod-in-ram')
                s.dragNext = not s.dragNext
                s.nextRam = time.time() + 1.0
                if th['rams'] >= 2: s.beat('ram-hit')
        elif th['stage'] == 'coast':
            s.beat('coast')

    def ending(s, st):
        e = st['end']
        if not e: return
        stg = e['stage']
        if stg == 'coast': s.beat('ending-coast')
        if stg == 'still': s.beat('ending-still')
        if stg == 'off' and e['t'] > 1.6: s.beat('ending-off')
        if stg == 'walk' and e['t'] > 2: s.beat('ending-walk')
        if stg == 'visor':
            if e['t'] > 2.5: s.beat('visor')
        now = time.time()
        if stg == 'visor' and e['t'] > 3 and now > s.pressAt:
            s.pressAt = now + 2.2
            mode = 'click' if A.touch else random.choice(['space', 'click'])
            if mode == 'space': s.page.keyboard.press(' ')
            else: s.click(W/2, H/2)
            s.log(f'press {mode} (file)')
        if stg == 'hold':
            s.beat('visor-hold')
            if e['t'] > 6 and now > s.pressAt:
                s.pressAt = now + 3
                s.beat('visor-headlight')
                s.click(W/2, H/2); s.log('press to leave')

    def tick(s):
        st = s.page.evaluate(STATE)
        if not st: time.sleep(.05); return None
        s.st = st
        s.track(st)
        ph = st['phase']
        if not ph:
            if not st['mounted'] and st['wash'] < 0 and s.last.get('phase_seen'):
                return 'done'
            if st['arrived'] and st['mapOn']['shown'] and 'on' not in s.pressedRun:
                time.sleep(1.2); s.beat('plaza')
                r = st['mapOn']; x, y = min(W - 8, r['x'] + r['w']/2), min(H - 8, r['y'] + r['h']/2)
                s.move(x, y, hover=True); time.sleep(.25); s.click(x, y)
                s.pressedRun.add('on'); s.log(f'pressed ride on at the map {x:.0f},{y:.0f}')
            if st['wash'] >= 0: s.beat('wash')
            return st
        s.last['phase_seen'] = True
        if not hasattr(s, 'marks'):
            s.marks = s.page.evaluate("() => { const r = window.__ride.roadRing.run; return {...r.marks, s0: r.s0}; }")
        if ph in ('run', 'armoury'): s.run_in(st)
        elif ph in ('one', 'two'):
            s.fight(st)
            f = st['f']; ii = st['inner']
            if ii['cover'] > .9 and ph in LOSE and ph not in s.lost:
                s.lost.add(ph); s.log(f'LOST in {ph}: restarting, armour {st["armour"]}'); s.beat(f'{ph}-lost')
            if ph in s.lost and f'{ph}-after' not in s.shots and ii['cover'] < .2 and st['t'] > 2: s.beat(f'{ph}-after')
            if f['mode'] == 'chase' and st['trace']['lvl'] > .6: s.beat(f'{ph}-chase-lock')
            if f['mode'] == 'fire': s.beat(f'{ph}-fire-up')
            if ii['flame'] > .7: s.beat(f'{ph}-flame')
            if 0 < ii['bolt'] < .75: s.beat(f'{ph}-bolt')
            if f['foe'] == 'lastRun': s.beat('one-lastrun')
            if f['mode'] == 'crash':
                s.beat('crash')
                if ii['copy']: s.beat('copy-out')
            if st['armour'] < .5 and ph == 'one': s.beat('one-armour-half')
            if st['armour'] < .25 and ph == 'one': s.beat('one-armour-low')
            if ph == 'two' and st['foeArc'].startswith('wall'): s.beat('two-wall')
            if ii['foeBolt'] > 0: s.beat(f'{ph}-struck')
        elif ph in ('collapse', 'three'):
            s.three(st)
            if st['th'] and st['th']['cover'] > .9 and 'three' in LOSE and 'three' not in s.lost:
                s.lost.add('three'); s.log('LOST in three'); s.beat('three-lost')
        elif ph == 'ending': s.ending(st)
        return st

with sync_playwright() as p:
    ctx = open_context(p, W, H, touch=A.touch, video_dir=OUT if A.video else None, dpr=A.dpr or None, engine='webkit' if A.webkit else 'chrome')
    page = ctx.pages[0]
    errors = []; warns = {}
    page.on('pageerror', lambda e: (errors.append('PAGEERROR ' + str(e)[:600]), print('PAGEERROR', str(e)[:600], flush=True)))
    def con(m):
        if m.type == 'error':
            errors.append(m.text[:400]); print('CONSOLE-ERROR', m.text[:400], flush=True)
        elif m.type == 'warning' and 'GPU stall' not in m.text:
            k = m.text[:120]; warns[k] = warns.get(k, 0) + 1
        elif 'Fast Refresh' in m.text:
            print('FAST REFRESH', m.text[:100], flush=True)
    page.on('console', con)
    audioGot = {}
    def aud(r):
        if '/audio/' in r.url: audioGot[r.url.split('/')[-1]] = r.status
        if r.status >= 400: print('HTTP', r.status, r.url[:200], flush=True)
    page.on('crash', lambda *_: print('PAGE CRASHED', round(time.time() - R.t0, 1), flush=True))
    page.on('close', lambda *_: print('PAGE CLOSED', flush=True))
    ctx.on('close', lambda *_: print('BROWSER CLOSED', flush=True))
    page.on('response', aud)
    page.add_init_script(INIT)
    page.goto(f'http://localhost:{A.port}/' + A.start, wait_until='domcontentloaded', timeout=180000)
    R = Run(page, errors)
    if A.touch or A.throttle: R.cdp = ctx.new_cdp_session(page)
    if A.throttle: R.cdp.send('Emulation.setCPUThrottlingRate', {'rate': A.throttle})
    if A.touch: pass
    else: page.mouse.move(W/2, H*.4)
    status = 'timeout'
    try:
        while time.time() - R.t0 < A.max:
            res = R.tick()
            if res == 'done':
                status = 'completed'; break
            time.sleep(.012)
    except Exception as e:
        status = 'exception ' + str(e)[:500]
    print('STATUS', status, 'time', round(time.time() - R.t0, 1))
    try:
        R.beat('final', once=False)
        if status == 'completed':
            # Ride again: on the bike from the landing, a little way down the street.
            time.sleep(3)
            sc = page.evaluate("() => window.__ride.ride.screen")
            R.click(sc['x'], sc['y']); time.sleep(2.5)
            sc = page.evaluate("() => window.__ride.ride.screen")
            R.beat('again-mounted'); R.click(sc['x'], sc['y']); time.sleep(9); R.beat('again-street')
            print('again', page.evaluate("() => { const r = window.__ride; return {mounted: r.ride.mounted, speed: r.ride.drive.speed, s: r.ride.drive.s, phase: r.boss.phase, zone: r.ride.zone}; }"))
        print('final state', json.dumps({k: R.st[k] for k in ('phase','mounted','wash','s','u','zone','feat','boostFn')}))
        fr = page.evaluate("""() => { const f = window.__fr; const o = {}; for (const [k, v] of Object.entries(f.by)) { const d = [...v].sort((a,b)=>a-b); o[k] = {n: d.length, med: d[d.length>>1], p95: d[Math.floor(d.length*.95)], max: d[d.length-1]}; } return {by: o, spikes: f.spikes}; }""")
        print('FRAMES'); [print('  ', k, v) for k, v in fr['by'].items()]
        print('SPIKES (s, ms, where, during shot, programs)'); [print('  ', x) for x in fr['spikes'] if x[3] != 'shot']
        print('spikes during shots', len([x for x in fr['spikes'] if x[3] == 'shot']))
    except Exception as e:
        print('after-run failed', e)
    try:
        print('AUDIO LEVELS', page.evaluate("()=>Object.fromEntries(Object.entries(window.__au.by).map(([k,o])=>[k,{peak:+o.pk.toFixed(3),rmsDb:+(10*Math.log10(o.e/Math.max(1,o.n)+1e-9)).toFixed(1),clipped:o.clip,samples:o.n}]))"))
    except Exception as e: print('AUDIO LEVELS failed', e)
    print('AUDIO FILES', sorted(audioGot.items()))
    print('PHASE TIMES', R.phaseAt)
    print('ANOMALIES', R.anom)
    print('ERRORS', errors[:20])
    print('WARNINGS', warns)
    video = page.video
    page.close(); close_context(ctx)
    if video:
        os.replace(video.path(), os.path.join(OUT, 'video.webm')); print('VIDEO', os.path.join(OUT, 'video.webm'))
