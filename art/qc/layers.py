"""The music's layers (lib/music-layers.ts), measured: each layer's place against its loop from what's really playing (window.__music.probe, lib/music-probe.ts),
and its gain as its context comes and goes. Needs the test set (art/audio/layers_test.py) for all but `empty`. Prints PASS or FAIL for each; the readings go to
ride-qc-out/LAYERS-<run>/log.json.
usage: python3.14 layers.py --run chrome|core|boss|slows|real|empty [--port 3004] [--soak 180]
  chrome  a zone's layer and its boost's: the boost on and off, slow-time, the loop stopped and started again, the tab hidden and shown
  core    the lab's, then a door's joining in slow-time; then minutes at the door with another slow-time and a hide in them
  boss    a part's layer, the next part's taking over from it, and the ending's hush
  slows   ten slow-times in a row: whether anything creeps with each
  real    the manifest that's in public/audio/layers, whatever's been recorded: each zone's layers decoded to their frames, up with their context at their gain, in time
  empty   the manifest as committed: no layers, the music as it was, a stopped context back with a press"""
import argparse, json, os, sys, time
from playwright.sync_api import sync_playwright
from browser import close_context, open_context, OUT_ROOT
ap = argparse.ArgumentParser()
ap.add_argument('--run', required=True, choices=['chrome', 'core', 'boss', 'slows', 'real', 'empty']); ap.add_argument('--port', type=int, default=3004); ap.add_argument('--soak', type=float, default=180)
ap.add_argument('--rate', type=int, default=0, help='the audio context at this rate, not the device\'s: 44100 has every buffer resampled')
A = ap.parse_args()
out = os.path.join(OUT_ROOT, f'LAYERS-{A.run}' + (f'-{A.rate}' if A.rate else '')); os.makedirs(out, exist_ok=True)
log = {'run': A.run, 'probes': [], 'traces': {}, 'checks': []}
fails = 0
def check(name, ok, detail=''):
    global fails
    print(('PASS ' if ok else 'FAIL ') + name, detail, flush=True)
    log['checks'].append({'name': name, 'ok': bool(ok), 'detail': str(detail)})
    if not ok: fails += 1

# Holds a field at a value whatever the game writes to it, until let go: the game's own state, driven from outside.
INIT = """window.__pins = {}; window.__pin = (name, obj, key, value) => { window.__unpin(name); const had = obj[key];
  Object.defineProperty(obj, key, { configurable: true, enumerable: true, get: () => value, set() {} });
  window.__pins[name] = (back) => { delete obj[key]; obj[key] = back === undefined ? had : back; }; };
window.__unpin = (name, back) => { if (window.__pins[name]) { window.__pins[name](back); delete window.__pins[name]; } };"""
LAYERS = "() => (window.__music.layers || []).map((l) => ({ ...l }))"
STATE = "() => { const m = window.__music, r = window.__ride.ride; return { t: m.context.currentTime, state: m.context.state, speed: m.tape.speed, sources: m.tape.rates.length, voices: m.voices.map((v) => ({ on: !!v.source, run: v.run, gain: v.gain.gain.value })), u: r.drive.s - r.transition.at, v: r.drive.speed, memory: window.__memory ? window.__memory.memory.open : null, phase: window.__ride.boss.phase }; }"

with sync_playwright() as p:
    ctx = open_context(p, 1280, 720, dpr=1)
    pg = ctx.pages[0]
    errors = []
    pg.on('pageerror', lambda e: errors.append(str(e)[:300]))
    pg.on('console', lambda m: errors.append(m.text[:300]) if m.type in ('error', 'warning') and ('layer' in m.text.lower() or 'AudioContext' in m.text) else None)
    pg.add_init_script(INIT)
    if A.rate: pg.add_init_script(f"const Real = window.AudioContext; window.AudioContext = function () {{ return new Real({{ sampleRate: {A.rate} }}); }};")
    t0 = time.time()
    def layers(): return {l['id']: l for l in pg.evaluate(LAYERS)}
    def state(): return pg.evaluate(STATE)
    def probe(label, want=None, tries=8):
        """Measures; again if it fell on a loop's seam or the speed wasn't back. Returns the zones' readings."""
        for _ in range(tries):
            found = pg.evaluate("() => window.__music.probe()")
            if found and not any(z.get('skipped') for z in found): break
            time.sleep(.7)
        entry = {'label': label, 'at': round(time.time() - t0, 1), 'audio': state()['t'], 'found': found}
        log['probes'].append(entry)
        worst = 0; lines = []
        for z in found:
            if z.get('skipped'): lines.append(f"{z['zone']}: skipped ({z['skipped']})"); worst = 99; continue
            lines.append(f"{z['zone']} clock {z['clockMs']:+.4f} ms (miss {z['miss']:.1e})")
            for l in z['layers']:
                bad = l['miss'] > .02 or l['pass'] != l['wantedPass']
                worst = max(worst, abs(l['ms']), 99 if bad else 0, abs(z['clockMs']))
                lines.append(f"  {l['id']} {l['ms']:+.4f} ms pass {l['pass']}/{l['wantedPass']} (miss {l['miss']:.1e})")
        ok = bool(found) and worst < 1 and (want is None or all(any(l['id'] == w for z in found for l in z.get('layers', [])) for w in want))
        check(f'in time: {label}', ok, '\n     ' + '\n     '.join(lines))
        return found
    def trace(name, ids, seconds, every=.05):
        """A layer's gain (and the level asked of it) over a while."""
        rows = []; t = time.time()
        while time.time() - t < seconds:
            ls = layers(); rows.append([round(time.time() - t, 3)] + [round(ls[i]['gain'], 4) for i in ids] + [round(ls[i]['amount'], 3) for i in ids]); time.sleep(every)
        log['traces'][name] = {'ids': ids, 'rows': rows}
        return rows
    def at(rows, t, col=1): return min(rows, key=lambda r: abs(r[0] - t))[col]
    def show(rows, col=1, step=.25): return ' '.join(f"{r[0]:.2f}:{r[col]:.2f}" for i, r in enumerate(rows) if i == 0 or int(r[0] / step) != int(rows[i - 1][0] / step))
    def slow(seconds, to=.05):
        pg.evaluate(f"() => window.__pin('slow', window.__trace, 'slow', {to})"); time.sleep(seconds)
    def unslow(wait=True):
        pg.evaluate("() => window.__unpin('slow', 1)")
        if wait: pg.wait_for_function("() => window.__music.tape.speed === 1 && window.__music.tape.frame < window.__music.context.currentTime * window.__music.context.sampleRate", timeout=20000)
    def hide(seconds):
        """The game's own handler, told the tab's hidden (a headless tab never is): it suspends the context, and resumes it when shown."""
        pg.evaluate("() => { Object.defineProperty(document, 'hidden', { configurable: true, get: () => true }); document.dispatchEvent(new Event('visibilitychange')); }")
        time.sleep(1); s = state(); t1 = s['t']; time.sleep(seconds - 1); s2 = state()
        check('hidden: the audio clock stops', s['state'] == 'suspended' and s2['t'] == t1, f"{s['state']}, {t1:.3f} -> {s2['t']:.3f}")
        pg.evaluate("() => { delete document.hidden; document.dispatchEvent(new Event('visibilitychange')); }")
        pg.wait_for_function("() => window.__music.context.state === 'running'", timeout=10000); time.sleep(.6)
    def begin(query, ready):
        pg.goto(f'http://localhost:{A.port}/{query}', wait_until='domcontentloaded', timeout=180000)
        pg.wait_for_function('() => window.__ride && window.__ride.ride.mounted && ' + ready, timeout=180000)
        pg.mouse.move(640, 220); pg.mouse.down(); pg.mouse.up()
        pg.wait_for_function('() => window.__music && window.__music.layers', timeout=30000)

    if A.run == 'empty':
        begin('?at=chrome&s=200', 'window.__ride.ride.drive.cruise')
        pg.wait_for_function('() => window.__music.voices[1].source', timeout=30000); time.sleep(2)
        s = state()
        check('no layers, and nothing running but the zones\' pieces', pg.evaluate(LAYERS) == [] and s['sources'] == sum(v['on'] for v in s['voices']), f"sources {s['sources']}, voices on {[v['on'] for v in s['voices']]}")
        check('nothing sent to a steady tape', pg.evaluate("() => window.__music.tape.count") <= 3 and s['speed'] == 1, f"points {pg.evaluate('() => window.__music.tape.count')}")
        a = pg.evaluate("() => window.__music.loopAt(1)"); t1 = state()['t']; time.sleep(3); b = pg.evaluate("() => window.__music.loopAt(1)"); t2 = state()['t']
        check('the bar clock runs with the audio clock', abs((b - a) - (t2 - t1)) < .02, f"{a:.3f} -> {b:.3f} over {t2 - t1:.3f} s, context {state()['state']}")
        slow(2); mid = state()['speed']; unslow()
        check('slow-time still drags the piece, and it comes back', mid < .6 and state()['speed'] == 1, f'speed {mid:.3f} then 1')
        # As a device error leaves it: stopped, with the tab in view.
        pg.evaluate("() => window.__music.context.suspend()"); time.sleep(.5); a = state()['state']
        pg.mouse.move(640, 220); pg.mouse.down(); pg.mouse.up(); time.sleep(.8); b = state(); t1 = b['t']; time.sleep(.5)
        check('a context stopped under it comes back with the next press', a == 'suspended' and b['state'] == 'running' and state()['t'] > t1, f"{a} -> {b['state']}")

    if A.run == 'slows':
        begin('?at=chrome&s=200&layers=test', 'window.__ride.ride.drive.cruise')
        pg.wait_for_function("() => window.__music.layers.filter((l) => l.zone === 'chrome').every((l) => l.running)", timeout=30000); time.sleep(1.5)
        probe('before any')
        slips = []
        for i in range(10):
            slow(2.5); unslow(); found = probe(f'after slow-time {i + 1}')
            z = [z for z in found if z['zone'] == 'chrome' and not z.get('skipped')]
            slips.append([round(z[0]['clockMs'] * 1000, 3), round(max(abs(l['ms']) for l in z[0]['layers']) * 1000, 3)] if z else None)
        log['slips'] = slips
        print('SLIPS after each slow-time [loop against the tape, worst layer against its loop], microseconds:', slips, flush=True)
        check('ten slow-times on, every layer within a frame of its loop', all(x and x[1] < 20.8 for x in slips), str([x and x[1] for x in slips]))

    if A.run == 'real':
        man = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'public', 'audio', 'layers', 'manifest.json')))['layers']
        ids = lambda context: [l['id'] for l in man if l['context'] == context]
        gain = {l['id']: l['gain'] for l in man}
        if not man: sys.exit('nothing recorded: the manifest has no layers')
        LEVEL = {'green': 1.2, 'chrome': 1, 'hive': .82, 'desert': .88, 'core': .88}
        seen = {}
        def note():
            for l in layers().values():
                if l['loaded']: seen[l['id']] = [l['decoded'], l['frames']]
        def running(want): pg.wait_for_function("(want) => want.every((i) => window.__music.layers.find((l) => l.id === i).running)", arg=want, timeout=60000)
        def boost(zone, pin, context):
            """Its boost on for two seconds and off: each of its layers up to its gain (the loop's level taken back out, under the loop's gain) and down again."""
            want = ids(context)
            if not want: return
            running(want); time.sleep(1); note()
            pg.evaluate(f"() => window.__pin('boost', {pin}, 1)")
            up = trace(f'{context} on', want, 2)
            pg.evaluate("() => window.__unpin('boost', 0)")
            down = trace(f'{context} off', want, 5)
            tops = [gain[i] / LEVEL[zone] for i in want]
            ok = all(abs(at(up, 1.9, 1 + n) - top) < .04 * top and at(up, .3, 1 + n) > .6 * top and at(down, 1, 1 + n) > .2 * top and at(down, 4.8, 1 + n) < .04 * top for n, top in enumerate(tops))
            check(f'{context}: {len(want)} up with the boost to gain / the loop\'s level, and out slowly', ok, ' | '.join(f"{i} wants {top:.3f}: " + show(up, 1 + n, .5) + ' then ' + show(down, 1 + n, 1) for n, (i, top) in enumerate(zip(want, tops))))
            probe(f'{context}, after its boost', want)
        ZONE = "window.__ride.ride.drive.cruise"
        # The chrome city: its boost's layers, then minutes of them, for a layer of four loops to go round twice.
        begin('?at=chrome&s=200', ZONE)
        boost('chrome', "window.__ride.ride.drive, 'surge'", 'chrome:boost')
        # (At a crawl, so the city doesn't run out under it.)
        pg.evaluate("() => window.__pin('crawl', window.__ride.ride.drive, 'speed', 3)")
        run0 = state()['voices'][1]['run']
        did = set()
        while state()['t'] < 2 * 4 * 20.22 + 8:
            time.sleep(9); t = state()['t']
            if t > 60 and 'slow' not in did: did.add('slow'); slow(3); unslow(); probe(f'chrome, {t:.0f} s in, after a slow-time', ids('chrome:boost'))
            elif t > 115 and 'hide' not in did: did.add('hide'); hide(5); probe(f'chrome, {t:.0f} s in, after the tab\'s hidden and shown', ids('chrome:boost'))
            else: probe(f'chrome, {t:.0f} s in', ids('chrome:boost'))
        passes = [l['pass'] for pr in log['probes'] for z in pr['found'] for l in z.get('layers', []) if l['id'] == ids('chrome:boost')[0]]
        s = state()
        check('a layer of four loops went round twice, on the right pass each time, its loop never restarted', s['t'] > 2 * 4 * 20.22 and len(set(passes)) == 4 and s['voices'][1]['on'] and s['voices'][1]['run'] == run0, str(passes))
        begin('?at=hive&s=200', ZONE)
        boost('hive', "window.__ride.ride.drive, 'pump'", 'hive:boost')
        begin('?at=desert&s=200', ZONE)
        boost('desert', "window.__ride.ride.drive, 'fire'", 'desert:boost')
        # The core: the lab's, the ghost's, then a door's.
        begin('?at=core&s=3300', ZONE)
        lab, door = ids('core:lab'), ids('door')
        if lab:
            running(lab); up = trace('lab in', lab, 4)
            check('the lab\'s comes in', all(abs(at(up, 3.8, 1 + n) - gain[i] / LEVEL['core']) < .06 for n, i in enumerate(lab)), show(up, step=.5))
        boost('core', "window.__ride.ride.ghost, 'amount'", 'core:boost')
        if door:
            pg.wait_for_function("() => window.__memory && window.__memory.memory.open", timeout=90000)
            running(door); note(); up = trace('door in', door + lab, 5)
            check('a door\'s comes in at its lock, clear of the loop\'s level, the lab\'s still up', all(abs(at(up, 4.8, 1 + n) - gain[i]) < .06 for n, i in enumerate(door)) and all(at(up, 4.8, 1 + len(door) + n) > .9 * gain[i] / LEVEL['core'] for n, i in enumerate(lab)), show(up, step=.5))
            probe('at the door', door + lab)
        ls = layers()
        check('nothing of the boss\'s loaded on the road', not any(l['loaded'] for l in ls.values() if l['context'].startswith('boss')), '')
        # The boss: the run's, then stage one's two, and both out as stage two takes over.
        FULL = "() => { window.__pin('slow', window.__trace, 'slow', 1); window.__pin('slow2', window.__ride.rhythm, 'slow', 1); }"
        for phase in ('run', 'one'):
            want = ids(f'boss:{phase}')
            if not want: continue
            begin(f'?boss={phase}', f"window.__ride.boss.phase === '{phase}'")
            running(want); pg.evaluate(FULL); pg.wait_for_function("() => window.__music.tape.speed === 1", timeout=20000); time.sleep(3.5); note()
            ls = layers()
            check(f'boss:{phase}: {len(want)} up at their gain, nothing else of the boss\'s', all(abs(ls[i]['gain'] - gain[i]) < .05 for i in want) and all(l['gain'] < .01 for i, l in ls.items() if l['context'].startswith('boss') and i not in want), str({i: round(ls[i]['gain'], 3) for i in want}))
            probe(f'boss:{phase}', want)
        if ids('boss:one'):
            pg.evaluate("() => window.__ride.setPhase('two')")
            x = trace('one out', ids('boss:one'), 3, every=.1)
            check('stage one\'s go out in about a bar as the next part begins', all(at(x, 1.8, 1 + n) < .1 for n in range(len(ids('boss:one')))), ' '.join(f"{r[0]:.1f}:{r[1]:.2f}" for r in x[::4]))
        log['decoded'] = seen
        rate = pg.evaluate("() => window.__music.context.sampleRate")
        check(f'all {len(man)} loaded, each decoded to its manifest\'s frames (context at {rate})', all(i in seen and seen[i][0] == seen[i][1] for i in gain), str({i: seen.get(i) for i in gain if i not in seen or seen[i][0] != seen[i][1]}))

    if A.run == 'chrome':
        Z, B = 'test-chrome', 'test-chrome-boost'
        begin('?at=chrome&s=200&layers=test', 'window.__ride.ride.drive.cruise')
        pg.wait_for_function(f"() => window.__music.layers.filter((l) => l.zone === 'chrome').every((l) => l.running)", timeout=30000); time.sleep(1.5)
        ls = layers()
        check('the zone\'s layer is up with its loop, its boost\'s silent', abs(ls[Z]['gain'] - 1) < .02 and ls[B]['gain'] < .01, f"{ls[Z]['gain']:.3f}, {ls[B]['gain']:.3f}")
        check('only this zone\'s and the next\'s are loaded', all(l['loaded'] == (l['zone'] in ('green', 'chrome')) for l in ls.values()), str({i: l['loaded'] for i, l in ls.items()}))
        probe('at the start', [Z, B])
        # The boost, on for two seconds and off.
        pg.evaluate("() => window.__pin('surge', window.__ride.ride.drive, 'surge', 1)")
        up = trace('boost on', [B], 2)
        pg.evaluate("() => window.__unpin('surge', 1)")
        down = trace('boost off', [B], 6)
        check('the boost\'s layer comes in quickly', at(up, .3) > .7 and at(up, 1.5) > .97, show(up))
        check('and goes out slowly', at(down, 1) > .25 and at(down, 5.5) < .05, show(down, step=.5))
        probe('after the boost')
        # Slow-time, as a boost's taught.
        slow(3); s = state(); unslow()
        check('slow-time drags the tape', s['speed'] < .5, f"speed {s['speed']:.3f}")
        probe('after slow-time')
        # The loop silent long enough to stop, then wanted again: from the top, its layers with it.
        runs = state()['voices'][1]['run']
        pg.evaluate("() => { window.__pin('t', window.__ride.ride.transition, 't', 0); window.__pin('nudge', window.__ride.ride.drive, 'boost', 12); }")
        pg.wait_for_function("() => !window.__music.voices[1].source", timeout=15000); time.sleep(.3)
        ls = layers(); s = state()
        check('its loop stopped, so are its layers', not ls[Z]['running'] and not ls[B]['running'] and s['sources'] == sum(v['on'] for v in s['voices']) + sum(l['running'] for l in ls.values()), f"sources {s['sources']}")
        pg.wait_for_function("() => window.__music.layers.find((l) => l.id === 'test-green-boost').running", timeout=20000); time.sleep(1)
        # (1 / 1.2: under its loop's gain, the loop's level taken back out.)
        g = layers()['test-green-boost']; v = state()['voices'][0]['gain']
        check('the green city\'s follows the scroll\'s nudge', abs(g['gain'] - 1 / 1.2) < .03, f"{g['gain']:.3f}")
        check('and with its loop\'s gain over it, comes out at the manifest\'s gain (the master\'s after both)', abs(g['gain'] * v - g['manifestGain']) < .03 and abs(v - 1.2) < .03, f"{g['gain']:.3f} x {v:.3f} = {g['gain'] * v:.3f}, manifest {g['manifestGain']}")
        probe('the green city\'s', ['test-green-boost'])
        pg.evaluate("() => { window.__unpin('t', 1); window.__unpin('nudge', 0); }")
        pg.wait_for_function(f"() => window.__music.layers.filter((l) => l.zone === 'chrome').every((l) => l.running)", timeout=15000); time.sleep(1)
        s = state(); loop = pg.evaluate("() => window.__music.loopAt(1)")
        check('started again from the top', s['voices'][1]['run'] == runs + 1 and loop < 3, f"run {s['voices'][1]['run']}, {loop:.2f} s in")
        probe('after starting again', [Z, B])
        hide(4)
        probe('after the tab\'s hidden and shown', [Z, B])
        # And that the probe would know: a source run 1% fast for a fifth of a second should read 2 ms out. A layer, and it's that one against its loop; the loop, and it's every layer and the clock.
        pg.evaluate("() => { const m = window.__music, r = m.tape.rates[m.tape.rates.length - 1], t = m.context.currentTime + .1; r.setValueAtTime(1.01, t); r.setValueAtTime(1, t + .2); }")
        time.sleep(.8); found = pg.evaluate("() => window.__music.probe()")
        off = sorted(abs(l['ms']) for z in found for l in z.get('layers', []))
        clock = max(abs(z['clockMs']) for z in found if not z.get('skipped'))
        check('the probe sees a source pushed 2 ms out', off and abs(off[-1] - 2) < .05 and (all(o < .01 for o in off[:-1]) if clock < .01 else abs(clock - 2) < .05 and all(abs(o - 2) < .05 for o in off)), f'clock {clock:+.4f} ' + str([f"{l['id']} {l['ms']:+.4f}" for z in found for l in z.get('layers', [])]))

    if A.run == 'core':
        LAB, DOOR, BOOST = 'test-core-lab', 'test-door', 'test-core-boost'
        begin('?at=core&s=3300&layers=test', 'window.__ride.ride.drive.cruise')
        pg.wait_for_function(f"() => window.__music.layers.find((l) => l.id === '{LAB}').running", timeout=30000)
        up = trace('lab in', [LAB], 3)
        check('the lab\'s layer comes in', at(up, 2.8) > .9, show(up, step=.5))
        ls = layers()
        check('the boss\'s aren\'t loaded yet', not any(l['loaded'] for l in ls.values() if l['context'].startswith('boss')) and ls[DOOR]['loaded'], '')
        probe('in the lab', [LAB, BOOST])
        # (For the record: what making a layer of four loops a frame longer costs.)
        print('a 4-loop layer copied in', pg.evaluate("() => { const c = window.__music.context, n = Math.round(55 * c.sampleRate), a = c.createBuffer(2, n, c.sampleRate), t = performance.now(), b = c.createBuffer(2, n + 2, c.sampleRate); for (let i = 0; i < 2; i++) b.copyToChannel(a.getChannelData(i), i); return performance.now() - t; }"), 'ms', flush=True)
        # The ghost.
        pg.evaluate("() => window.__pin('ghost', window.__ride.ride.ghost, 'amount', 1)")
        up = trace('ghost on', [BOOST], 1.2)
        pg.evaluate("() => window.__unpin('ghost', 0)")
        down = trace('ghost off', [BOOST], 4)
        check('the ghost\'s layer comes in quickly and goes out slowly', at(up, .3) > .7 and at(down, 1) > .2 and at(down, 3.8) < .05, show(up) + ' | ' + show(down, step=.5))
        # Pulling up at the lab's doors: slowed before the lock opens, so its layer joins a tape that isn't at full speed.
        pg.wait_for_function("() => window.__ride.ride.drive.speed < 12 && window.__ride.ride.drive.s - window.__ride.ride.transition.at > 4100", timeout=60000)
        slow(0, to=.3)
        pg.wait_for_function(f"() => window.__music.layers.find((l) => l.id === '{DOOR}').running", timeout=30000)
        s = state()
        check('the door\'s layer joined in slow-time', s['speed'] < .9 and s['memory'], f"speed {s['speed']:.3f}, lock open {s['memory']}")
        up = trace('door in', [DOOR, LAB], 4)
        haze = pg.evaluate("() => [window.__memory.memory.haze, window.__music.context.currentTime]")
        check('the door\'s layer comes in slowly, the lab\'s still under it', .3 < at(up, 1) < .7 and at(up, 3.8) > .85 and at(up, 3.8, 2) > .9, show(up, step=.5) + f' haze {haze[0]:.2f}')
        unslow()
        probe('at the door, joined in slow-time', [LAB, DOOR, BOOST])
        # Minutes of it.
        start = state()['t']; did = set(); n = 0
        while state()['t'] - start < A.soak:
            time.sleep(8); n += 1; gone = state()['t'] - start
            if gone > A.soak * .3 and 'slow' not in did: did.add('slow'); slow(3); unslow(); probe(f'{gone:.0f} s on, after another slow-time')
            elif gone > A.soak * .6 and 'hide' not in did: did.add('hide'); hide(5); probe(f'{gone:.0f} s on, after the tab\'s hidden and shown')
            else: probe(f'{gone:.0f} s on')
        probe(f"{state()['t'] - start:.0f} s on, the last", [LAB, BOOST])

    if A.run == 'boss':
        ONE, TWO, END = 'test-boss-one', 'test-boss-two', 'test-boss-ending'
        begin('?boss=one&layers=test', "window.__ride.boss.phase === 'one'")
        # (Time held at full speed: the fight slows it to teach its moves, and what's playing slowed can't be matched.)
        TAUGHT = "() => { window.__pin('slow', window.__trace, 'slow', 1); window.__pin('slow2', window.__ride.rhythm, 'slow', 1); }"
        full = lambda: (pg.evaluate(TAUGHT), pg.wait_for_function("() => window.__music.tape.speed === 1", timeout=20000))
        pg.wait_for_function(f"() => window.__music.layers.find((l) => l.id === '{ONE}').running", timeout=40000); full(); time.sleep(3)
        ls = layers()
        check('this part\'s layer is up, and only it', ls[ONE]['gain'] > .8 and all(l['gain'] < .01 for i, l in ls.items() if i != ONE), f"{ls[ONE]['gain']:.3f}")
        check('this part\'s and the next\'s are loaded, no other of the boss\'s', all(l['loaded'] == (l['context'] in ('boss:one', 'boss:two')) for l in ls.values() if l['context'].startswith('boss')), str([i for i, l in ls.items() if l['loaded']]))
        full(); probe('stage one', [ONE])
        pg.evaluate("() => window.__ride.setPhase('two')")
        x = trace('one to two', [ONE, TWO], 4, every=.1)
        check('the next part\'s takes over in about a bar', at(x, .6, 1) < .5 and at(x, .6, 2) > .4 and at(x, 1.8, 1) < .1 and at(x, 1.8, 2) > .75, ' '.join(f"{r[0]:.1f}:{r[1]:.2f}/{r[2]:.2f}" for r in x[::4]))
        full(); probe('stage two', [TWO])
        # The ending's hush takes the loop down and leaves its layer.
        pg.evaluate("() => { window.__ride.setPhase('ending'); }")
        pg.wait_for_function(f"() => window.__music.layers.find((l) => l.id === '{END}').running && window.__music.music.hush >= 1", timeout=40000); time.sleep(1.5)
        s = state(); ls = layers()
        check('hushed, the ending\'s layer is all there is', s['voices'][4]['gain'] < .02 and ls[END]['gain'] > .8 and s['voices'][4]['on'], f"loop {s['voices'][4]['gain']:.3f}, layer {ls[END]['gain']:.3f}")
        probe('the ending', [END])

    check('no errors', not errors, '; '.join(errors[:6]))
    log['layers'] = pg.evaluate(LAYERS)
    close_context(ctx)
json.dump(log, open(os.path.join(out, 'log.json'), 'w'), indent=1)
print('FAILS', fails, '->', os.path.join(out, 'log.json'))
sys.exit(1 if fails else 0)
