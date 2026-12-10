// node art/boss/check-ring.mjs: lib/ring.ts against art/boss/road.py. Its lay() is the same line as road.py's across every ramp, a lay across a ramp is one line at 2 m steps (road.py check()),
// and the line it lays under ride.drive.s, past the plaza, has no jumps, whatever's chosen or restarted.
import { execFileSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { register } from 'node:module';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

// (Node strips the types itself; ./x means ./x.ts.)
register(
  `data:text/javascript,${encodeURIComponent(`export async function resolve(s, c, n) { if (s.startsWith('./') && !/[.][a-z]+$/.test(s)) return n(s + '.ts', c); return n(s, c); }`)}`,
  import.meta.url
);

const root = join(dirname(fileURLToPath(import.meta.url)), '..', '..');
const R = await import(join(root, 'lib', 'ring.ts'));
const { course } = await import(join(root, 'lib', 'course.ts'));
const { sections } = await import(join(root, 'lib', 'sections.ts'));
R.setRingData(JSON.parse(readFileSync(join(root, 'public', 'models', 'boss', 'road.json'), 'utf8')));

console.log('checkLay', R.checkLay());

const py = `
import json, sys
sys.path.insert(0, ${JSON.stringify(join(root, 'art', 'boss'))})
import road as R
out = {}
for sp in R.SPLITS:
    for o in sp['options']:
        ln = R.lay(o['lane'], o['s'] - 60.0, 400.0, {sp['id']: o['ramp']})
        out[o['ramp']] = {'lane': o['lane'], 's': o['s'], 'split': sp['id'], 'x': ln['x'].tolist(), 'y': ln['y'].tolist(), 'arc': ln['arc']}
json.dump(out, sys.stdout)
`;
const want = JSON.parse(execFileSync('python3', ['-c', py], { maxBuffer: 1 << 28, cwd: root }).toString());
const { cx, cy } = R.ring;
let worst = 0;
for (const [ramp, w] of Object.entries(want)) {
  const ln = R.lay(w.lane, w.s - 60, 400, { [w.split]: ramp });
  if (ln.x.length !== w.x.length) throw new Error(`${ramp}: ${ln.x.length} samples, road.py ${w.x.length}`);
  for (let i = 0; i < ln.x.length; i++) {
    // (road.py's is ring-local, ours the core's frame. Data's rounded to a millimetre.)
    worst = Math.max(worst, Math.hypot(ln.x[i] - cx - w.x[i], ln.y[i] - cy - w.y[i]));
    if (ln.arc[i] !== w.arc[i]) throw new Error(`${ramp} sample ${i}: ${ln.arc[i]}, road.py ${w.arc[i]}`);
  }
}
console.log('lay against road.py: worst', worst.toFixed(4), 'm over', Object.keys(want).length, 'ramps');
if (worst > 0.02) throw new Error('lay() differs from road.py');

const leg = course.legs[4];
R.spliceRun(leg);
const { run } = R.ring;
const end = R.ringFrom();
const steps = (from, to, what) => {
  const s = R.lineSteps(from, to);
  console.log(what, s);
  if (s.max > 2.4 || s.min < 1.6) throw new Error(what);
};
// (The leap's in the air: heights there are the ground's, falling faster than the road's 2 m. From its landing on.)
steps(run.air[0][1] + 4, end + 380, 'run, then L3');
let u = end + 100;
const on = (where) => R.ringAt(where);
if (on(u).arc !== 'L3.out') throw new Error('not on L3');

// Round L3 to a split: down by the inner lane's ramp, from the outer lane, so it eases across first.
const sp = R.ring.splits.find((q) => q.id === 'split.2.L3');
const opt = sp.options[0];
const here = on(u).theta;
u += ((((sp.theta - here) % (2 * Math.PI)) + 2 * Math.PI) % (2 * Math.PI)) * R.ring.arcs.get('L3.out').r - 150;
R.updateLine(u);
if (!R.chooseRamp(opt.ramp, u)) throw new Error('chooseRamp refused');
steps(u, u + 395, `down ${opt.ramp} from the other lane`);
let seen = '';
for (let v = u; v < u + 395; v += 2) seen = on(v).arc === opt.ramp ? opt.ramp : seen;
if (seen !== opt.ramp) throw new Error('the ramp is not in the line');

// Well on past it, on L2: a restart.
u += 2000;
R.updateLine(u);
R.relayLine(u, 'L2.in', 200);
if (Math.abs(on(u).s - 200) > 0.01 || on(u).arc !== 'L2.in') throw new Error(`restart put it at ${JSON.stringify(on(u))}`);
const a = R.arcAt('L2.in', 200);
const ix = Math.floor(u / 2);
const t = u / 2 - ix;
const px = leg.in.x[ix] + (leg.in.x[ix + 1] - leg.in.x[ix]) * t;
if (Math.abs(px - a.x) > 0.05) throw new Error('the road is not where (arc, s) says');
steps(u - 30, u + 390, 'after a restart');
console.log('walkArc', R.walkArc({ arc: 'ramp.1.up23', s: R.ring.arcs.get('ramp.1.up23').length - 1 }, 3));
console.log('nextSplit', { ...R.nextSplit(u), split: R.nextSplit(u)?.split.id });

R.unspliceRun(leg);
if (sections.boss.from !== Number.POSITIVE_INFINITY) throw new Error('unsplice');
console.log('ok');
