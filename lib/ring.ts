import type { Vector3 } from 'three';
import type { Leg, Path } from './course';
import { sections } from './sections';

// The boss's road (art/boss/SITE.md, ported from art/boss/road.py, its data public/models/boss/road.json). ride.drive.s stays the one odometer, and the core's
// road (course.legs[4].in) is what every reader of the road reads: this lays the run-in on after the plaza and then always the next LEAD metres of ring, as plain
// samples, so that pathAt, groundAt, rollAt, surfaceAt and the rest need no change and the road's end stays ahead. The fight's truth is a place on the graph,
// (arc, s): lanes L1.in to L3.out are closed circles, s = r * theta, so theta compares anyone with anyone; ramps are one-way arcs between lanes; walls and gantries
// are the boss's alone. Choosing a ramp rewrites the samples from the split on.

/** The fight's phases, in order (lib/boss.ts has what each is). Here so lib/ride.ts can read `?boss=` without a cycle. */
export const BOSS_PHASES = ['run', 'armoury', 'one', 'two', 'collapse', 'three', 'ending'] as const;
export type BossPhase = (typeof BOSS_PHASES)[number];

const STEP = 2;
const TAU = 2 * Math.PI;
/** How much ring is always laid ahead of the bike (m). */
const LEAD = 400;
/** Samples to start with: 60 km. It grows if a fight ever outlasts that. */
const CAPACITY = 30000;
/** A lane change for a ramp off the other lane: the shortest it's eased over, and how far short of the ramp it's done (m). */
const SHIFT_MIN = 40;
const SHIFT_SHORT = 8;

type RawArc = {
  kind: 'lane' | 'ramp' | 'wall' | 'gantry';
  length: number;
  closed: boolean;
  boss?: boolean;
  level?: number;
  lane?: 'in' | 'out';
  r?: number;
  z?: number;
  roll?: number | number[];
  theta?: number;
  r0?: number;
  r1?: number;
  frm?: string;
  frm_s?: number;
  to?: string;
  to_s?: number;
  points?: number[][];
  heights?: number[];
};
export type SplitOption = { lane: string; s: number; ramp: string; to: string; to_s: number };
export type Split = { id: string; place: number; kind: 'ends' | 'mid'; theta: number; level: number; options: SplitOption[]; show: number; decide: number };
export type RunEvent = { kind: 'gate' | 'trap'; asset: string; s: number; window: [number, number]; side: number; jam?: number };
export type RunData = {
  points: number[][];
  length: number;
  step: number;
  width: number;
  heights: number[];
  roll: number[];
  surface: number[];
  fog: number[];
  s0: number;
  air: number[][];
  events: RunEvent[];
  stop: { s: number; shutter_s: number; what: string };
  marks: { s_helix0: number; s_helix1: number; s_door: number; s_shutter: number; s_exit: number; s_wall: number };
  chamber_drops_at: number;
};
type RingData = {
  centre: [number, number];
  z_L1: number;
  join: { arc: string; s: number };
  arcs: Record<string, RawArc>;
  splits: Split[];
  speed: Record<'run' | 'ring' | 'ramp' | 'chase' | 'shrine' | 'copy' | 'spider', number>;
  wreck: { arc: string; theta: number; length: number; stop_arc: string; stop_s: number; step_off_room: number };
  phase3: { survivor: number; collapse_seconds: number; limp: number[][]; rammable_below: number; legs: unknown[] };
};

export type Arc = {
  id: string;
  /** Its place in `arcOf`: 1 and on, 0 being off the ring. */
  index: number;
  kind: RawArc['kind'];
  length: number;
  closed: boolean;
  boss: boolean;
  level: number;
  lane: 'in' | 'out' | null;
  r: number;
  z: number;
  roll: number;
  theta: number;
  r0: number;
  r1: number;
  frm: string;
  frmS: number;
  to: string;
  toS: number;
  x: Float32Array | null;
  y: Float32Array | null;
  h: Float32Array | null;
  rolls: Float32Array | null;
};

/** The road's data, once it's read: `run` as RoadPath, and the ring's graph, numbers as in road.py (ride.drive.s less the leg's `at`, for anything along the road). */
export const ring = {
  ready: false,
  run: null as unknown as RunData,
  data: null as unknown as RingData,
  arcs: new Map<string, Arc>(),
  splits: [] as Split[],
  cx: 0,
  cy: 0,
};
const byIndex: (Arc | null)[] = [null];

function parseArcs(data: RingData) {
  ring.arcs.clear();
  byIndex.length = 1;
  for (const [id, a] of Object.entries(data.arcs)) {
    const ramp = a.kind === 'ramp';
    const arc: Arc = {
      id,
      index: byIndex.length,
      kind: a.kind,
      length: a.length,
      closed: a.closed,
      boss: !!a.boss,
      level: a.level ?? 0,
      lane: a.lane ?? null,
      r: a.r ?? 0,
      z: a.z ?? 0,
      roll: typeof a.roll === 'number' ? a.roll : 0,
      theta: a.theta ?? 0,
      r0: a.r0 ?? 0,
      r1: a.r1 ?? 0,
      frm: a.frm ?? '',
      frmS: a.frm_s ?? 0,
      to: a.to ?? '',
      toS: a.to_s ?? 0,
      x: ramp ? Float32Array.from(a.points as number[][], (p) => p[0]) : null,
      y: ramp ? Float32Array.from(a.points as number[][], (p) => p[1]) : null,
      h: ramp ? Float32Array.from(a.heights as number[]) : null,
      rolls: ramp ? Float32Array.from(a.roll as number[]) : null,
    };
    ring.arcs.set(id, arc);
    byIndex.push(arc);
  }
}

/** Takes the road's data in (lib/ring.ts's own loader, or a test). */
export function setRingData(json: { run: RunData; ring: RingData }) {
  ring.run = json.run;
  ring.data = json.ring;
  ring.splits = json.ring.splits;
  [ring.cx, ring.cy] = json.ring.centre;
  parseArcs(json.ring);
  ring.ready = true;
}

let loading: Promise<void> | null = null;
/** Fetches the road's data, once. A small file: this is what the core's plaza and every `?boss=` read first. */
export function loadRing() {
  loading ??= fetch('/models/boss/road.json')
    .then((r) => {
      if (!r.ok) throw new Error(`road.json: ${r.status}`);
      return r.json();
    })
    .then(setRingData)
    .catch((e) => {
      loading = null;
      console.warn("The boss's road didn't load", e);
    });
  return loading;
}

const mod = (a: number, b: number) => ((a % b) + b) % b;
const arcOfId = (arc: Arc | string) => (typeof arc === 'string' ? (ring.arcs.get(arc) as Arc) : arc);

function sampled(values: Float32Array, length: number, s: number) {
  const last = values.length - 1;
  const f = Math.min(last, Math.max(0, (s / length) * last));
  const i = Math.min(last - 1, Math.floor(f));
  return values[i] + (values[i + 1] - values[i]) * (f - i);
}

/** Where (arc, s) is, in the core's frame (Blender's: x, y on plan, z up, as a road's points and heights), the heading of its travel on plan, its roll, its slope. Closed lanes wrap. */
export function arcAt(arc: Arc | string, s: number) {
  const a = arcOfId(arc);
  if (a.kind === 'lane' || a.kind === 'wall') {
    const th = mod(s / a.r, TAU);
    return { x: ring.cx + a.r * Math.cos(th), y: ring.cy + a.r * Math.sin(th), z: a.z, heading: th + Math.PI / 2, roll: a.roll, slope: 0 };
  }
  if (a.kind === 'gantry') {
    const r = a.r0 + ((a.r1 - a.r0) * s) / a.length;
    return { x: ring.cx + r * Math.cos(a.theta), y: ring.cy + r * Math.sin(a.theta), z: a.z, heading: a.theta + Math.PI, roll: 0, slope: 0 };
  }
  const x = a.x as Float32Array;
  const y = a.y as Float32Array;
  const h = a.h as Float32Array;
  const [xa, ya, za] = [sampled(x, a.length, s - 2), sampled(y, a.length, s - 2), sampled(h, a.length, s - 2)];
  const [xb, yb, zb] = [sampled(x, a.length, s + 2), sampled(y, a.length, s + 2), sampled(h, a.length, s + 2)];
  return {
    x: sampled(x, a.length, s),
    y: sampled(y, a.length, s),
    z: sampled(h, a.length, s),
    heading: Math.atan2(yb - ya, xb - xa),
    roll: sampled(a.rolls as Float32Array, a.length, s),
    slope: Math.atan2(zb - za, Math.max(Math.hypot(xb - xa, yb - ya), 1e-3)),
  };
}

/** (arc, s) in the core's frame in three's axes, what's drawn inside components/three/boss-scene.tsx's group is placed in: (x, z, -y). */
export function arcToFrame(arc: Arc | string, s: number, out: Vector3, up = 0) {
  const p = arcAt(arc, s);
  return out.set(p.x, p.z + up, -p.y);
}

/** Round the ring from +X, anticlockwise (radians, 0 to 2 pi): the one number that says who's ahead of whom. */
export function thetaOf(arc: Arc | string, s: number) {
  const a = arcOfId(arc);
  if (a.kind === 'lane' || a.kind === 'wall') return mod(s / a.r, TAU);
  const p = arcAt(a, s);
  return mod(Math.atan2(p.y - ring.cy, p.x - ring.cx), TAU);
}
/** How far `b` is ahead of `a` round the ring (radians, -pi to pi). */
export const thetaGap = (a: number, b: number) => mod(b - a + Math.PI, TAU) - Math.PI;

const ahead = (a: Arc, s: number, target: number) => mod(target - s, a.length);
const crossed = (a: Arc, s0: number, s1: number, target: number) => ahead(a, s0, target) < s1 - s0;

/** One step on from (arc, s): the next ramp if a choice takes it, off a ramp's end on to its lane. */
function stepOn(cur: Arc, s: number, step: number, take: (split: Split) => string | undefined): [Arc, number] {
  const ns = s + step;
  if (cur.kind === 'lane') {
    for (const sp of ring.splits) {
      const chosen = take(sp);
      if (!chosen) continue;
      for (const o of sp.options) {
        if (o.lane !== cur.id || o.ramp !== chosen || !crossed(cur, s, ns, o.s)) continue;
        return [ring.arcs.get(o.ramp) as Arc, step - ahead(cur, s, o.s)];
      }
    }
  } else if (cur.kind === 'ramp' && ns >= cur.length) return [ring.arcs.get(cur.to) as Arc, cur.toS + (ns - cur.length)];
  return [cur, ns];
}

/**
 * road.py lay(): the next `length` m of graph from (arc, s) as one line of samples every 2 m, staying on its lane unless `choices` ({split id: ramp id}) takes a ramp.
 * For planning and the check below: what's under the bike is written by the line further down.
 */
export function lay(arc: string, s: number, length: number, choices: Record<string, string> = {}) {
  const out = { x: [] as number[], y: [] as number[], z: [] as number[], roll: [] as number[], arc: [] as string[], s: [] as number[] };
  let cur = arcOfId(arc);
  let at = s;
  for (let done = 0; done <= length; done += STEP) {
    const p = arcAt(cur, at);
    out.x.push(p.x);
    out.y.push(p.y);
    out.z.push(p.z);
    out.roll.push(p.roll);
    out.arc.push(cur.id);
    out.s.push(at);
    [cur, at] = stepOn(cur, at, STEP, (sp) => choices[sp.id]);
  }
  return out;
}

/** How something moves along the graph by `ds` m (the boss's AI): off a ramp's end on to its lane; on to `ramp` if it's crossed its start. Doesn't touch the rider's line. */
export function walkArc(pos: { arc: string; s: number }, ds: number, ramp?: string) {
  const [next, s] = stepOn(arcOfId(pos.arc), pos.s, ds, () => ramp);
  pos.arc = next.id;
  pos.s = next.closed ? mod(s, next.length) : s;
  return pos;
}

// --- The line under ride.drive.s ------------------------------------------------------------------------------------------------------------------------------

type LinePath = Path & { heights: Float32Array; roll: Float32Array; surface: Uint8Array; spray: Float32Array; fog: Float32Array };
type Shift = { to: Arc; th0: number; th1: number; r0: number; r1: number };

const line = {
  path: null as LinePath | null,
  /** The core's own road, to go back to (getting off). */
  core: null as Path | null,
  /** The next sample to write; every one before it's laid. */
  next: 0,
  cur: null as Arc | null,
  s: 0,
  arcOf: new Uint8Array(0),
  arcS: new Float32Array(0),
  choices: new Map<string, string>(),
  shift: null as Shift | null,
  /** Where the ring takes over from the run (u). */
  ringFrom: 0,
};

export const ringFrom = () => line.ringFrom;
export const lineLaid = () => !!line.path;
/** A ramp's been chosen and not yet ridden on to. */
export const rampChosen = () => line.choices.size > 0;

function grow(p: LinePath, n: number) {
  const more = <A extends Float32Array | Uint8Array>(a: A, make: (n: number) => A) => {
    const b = make(n);
    b.set(a);
    return b;
  };
  const f = (k: number) => new Float32Array(k);
  p.x = more(p.x, f);
  p.y = more(p.y, f);
  p.heights = more(p.heights, f);
  p.roll = more(p.roll, f);
  p.spray = more(p.spray, f);
  p.fog = more(p.fog, f);
  p.surface = more(p.surface, (k) => new Uint8Array(k));
  line.arcOf = more(line.arcOf, (k) => new Uint8Array(k));
  line.arcS = more(line.arcS, f);
}

function write(i: number, x: number, y: number, z: number, roll: number, surface: number, arc: number, s: number) {
  const p = line.path as LinePath;
  if (i >= p.x.length) grow(p, Math.ceil(p.x.length * 1.5));
  p.x[i] = x;
  p.y[i] = y;
  p.heights[i] = z;
  p.roll[i] = roll;
  p.surface[i] = surface;
  p.spray[i] = 0;
  p.fog[i] = 0;
  line.arcOf[i] = arc;
  line.arcS[i] = s;
}

const easeSeven = (x: number) => {
  const t = Math.min(1, Math.max(0, x));
  return t * t * t * (t * (6 * t - 15) + 10);
};

function layNext() {
  const cur = line.cur as Arc;
  const i = line.next;
  const shift = line.shift;
  if (shift) {
    // Across to the other lane, for a ramp that leaves from it, eased over the approach: theta goes on, the radius eases.
    const th = line.s / shift.r1;
    const t = thetaGap(shift.th0, th) / thetaGap(shift.th0, shift.th1);
    const r = shift.r0 + (shift.r1 - shift.r0) * easeSeven(t);
    write(i, ring.cx + r * Math.cos(th), ring.cy + r * Math.sin(th), shift.to.z, shift.to.roll, 0, shift.to.index, mod(line.s, shift.to.length));
    line.s += (STEP * shift.r1) / r;
    if (t >= 1) {
      line.shift = null;
      line.cur = shift.to;
    }
  } else {
    const p = arcAt(cur, line.s);
    write(i, p.x, p.y, p.z, p.roll, 0, cur.index, cur.closed ? mod(line.s, cur.length) : line.s);
    const [next, s] = stepOn(cur, line.s, STEP, (sp) => line.choices.get(sp.id));
    line.cur = next;
    line.s = s;
  }
  line.next = i + 1;
}

function fill(u: number) {
  const p = line.path as LinePath;
  while (STEP * (line.next - 1) < u + LEAD) layNext();
  p.length = STEP * (line.next - 1);
}

/**
 * Lays the run on from the plaza (`leg.in`, the core's road, may be null for a start link past it: then nothing before the run's ever read), then the ring's first
 * stretch. The road's a fresh Path with the old one's samples: what holds the old one only ever looks at the core. Its `length` grows from now on.
 */
export function spliceRun(leg: Leg) {
  if (line.path) return;
  const { run } = ring;
  const core = leg.in;
  if (core && Math.abs(core.length - run.s0) > 0.5)
    console.warn(`The boss's run starts at ${run.s0}, the core's road ends at ${core.length}: run art/boss/road.py again.`);
  const n = Math.max(CAPACITY, Math.ceil((run.s0 + run.length) / STEP) + CAPACITY);
  const path: LinePath = {
    x: new Float32Array(n),
    y: new Float32Array(n),
    step: STEP,
    length: run.s0,
    heights: new Float32Array(n),
    roll: new Float32Array(n),
    surface: new Uint8Array(n),
    spray: new Float32Array(n),
    fog: new Float32Array(n),
  };
  // (Samples are at multiples of 2 m, the run's s0 isn't: the core's last point, the bike's spot, gives way to the run's at the first multiple past it.)
  const i0 = Math.ceil(run.s0 / STEP - 1e-6);
  if (core) {
    const keep = (from: ArrayLike<number> | undefined, to: Float32Array | Uint8Array) => {
      if (from) to.set(Array.prototype.slice.call(from, 0, i0));
    };
    keep(core.x, path.x);
    keep(core.y, path.y);
    keep(core.heights, path.heights);
    keep(core.roll, path.roll);
    keep(core.surface, path.surface);
    keep(core.spray, path.spray);
    keep(core.fog, path.fog);
  }
  line.path = path;
  line.core = core;
  line.arcOf = new Uint8Array(n);
  line.arcS = new Float32Array(n);
  line.choices.clear();
  line.shift = null;
  // The run, at its own spacing (road.py's linspace: a shade under 2 m).
  const last = run.points.length - 1;
  const spacing = run.length / last;
  const end = run.s0 + run.length;
  let i = i0;
  for (; STEP * i <= end; i++) {
    const f = Math.min(last, Math.max(0, (STEP * i - run.s0) / spacing));
    const a = Math.min(last - 1, Math.floor(f));
    const t = f - a;
    const mix = (v: number[]) => v[a] + (v[a + 1] - v[a]) * t;
    write(
      i,
      run.points[a][0] + (run.points[a + 1][0] - run.points[a][0]) * t,
      run.points[a][1] + (run.points[a + 1][1] - run.points[a][1]) * t,
      mix(run.heights),
      mix(run.roll),
      // (If either side's in the air: heights between them already are.)
      Math.max(run.surface[a], run.surface[a + 1]),
      0,
      0
    );
  }
  // On to L3's outer lane, where the run's line is tangent to it.
  line.next = i;
  line.ringFrom = end;
  line.cur = ring.arcs.get(ring.data.join.arc) as Arc;
  line.s = ring.data.join.s + (STEP * i - end);
  leg.in = path;
  Object.assign(sections.boss, { from: run.s0, ring: run.marks.s_exit, drop: run.chamber_drops_at, coreEnd: core?.length ?? run.s0 });
  fill(end);
}

/** Each frame: keeps the next LEAD metres laid, and uses up the choice of a ramp once the bike's on it. */
export function updateLine(u: number) {
  if (!line.path) return;
  const here = byIndex[line.arcOf[Math.floor(u / STEP)]];
  if (here?.kind === 'ramp') for (const sp of ring.splits) if (sp.options.some((o) => o.ramp === here.id)) line.choices.delete(sp.id);
  fill(u);
}

/** Starts the rider on (arc, s) wherever `u` is: a restart. ride.drive.s stays where it is, so nothing else resets; the line's re-laid under it, from a little behind. */
export function relayLine(u: number, arc: string, s: number) {
  if (!line.path) return;
  line.choices.clear();
  line.shift = null;
  const i = Math.max(Math.ceil(line.ringFrom / STEP), Math.floor(u / STEP) - 20);
  line.next = i;
  line.cur = arcOfId(arc);
  line.s = s - (u - STEP * i);
  fill(u);
}

/** The rider's place on the graph at `u`, null off it (on the run). `arc` is the lane it's bound for while easing across. */
export function ringAt(u: number) {
  if (!line.path) return null;
  const i = Math.floor(u / STEP);
  const arc = byIndex[line.arcOf[i]];
  if (!arc) return null;
  const s = line.arcS[i] + (u - STEP * i);
  return { arc: arc.id, s: arc.closed ? mod(s, arc.length) : s, level: arc.level, theta: thetaOf(arc, s) };
}

/** The next split on the rider's level ahead at `u`: its ramps, how far off its ramps start (m), whether its fork should be up (`show`) and whether it's locked (`decide`). */
export function nextSplit(u: number) {
  const at = ringAt(u);
  if (!at) return null;
  const arc = ring.arcs.get(at.arc) as Arc;
  if (arc.kind !== 'lane') return null;
  let best: Split | null = null;
  let dist = Number.POSITIVE_INFINITY;
  for (const sp of ring.splits) {
    if (sp.level !== arc.level) continue;
    const d = mod(sp.theta - at.theta, TAU) * arc.r;
    if (d < dist) {
      dist = d;
      best = sp;
    }
  }
  return best && { split: best, dist, show: dist <= best.show, locked: dist <= best.decide };
}

/**
 * Takes a ramp at the next split that has it: rewrites the line from just ahead of the bike on. Off the other lane of the level it eases across first, so that needs SHIFT_MIN
 * of road. Staying on is doing nothing. False if it can't be taken from here (another level, already past it, too late).
 */
export function chooseRamp(rampId: string, u: number) {
  const ramp = ring.arcs.get(rampId);
  const split = ring.splits.find((sp) => sp.options.some((o) => o.ramp === rampId));
  if (!line.path || !ramp || !split) return false;
  const option = split.options.find((o) => o.ramp === rampId) as SplitOption;
  const from = ring.arcs.get(option.lane) as Arc;
  const i = Math.floor(u / STEP) + 2;
  const cur = byIndex[line.arcOf[i]];
  if (!cur || cur.kind !== 'lane' || cur.level !== from.level || line.shift) return false;
  const s = line.arcS[i];
  const th = s / cur.r;
  const th1 = option.s / from.r;
  const room = mod(th1 - th, TAU) * cur.r;
  // (So close it's as good as passed: a lap's worth of road isn't a choice.)
  if (room < 4 || room > split.show * 1.5) return false;
  if (cur !== from && room < SHIFT_MIN + SHIFT_SHORT) return false;
  line.choices.set(split.id, rampId);
  line.next = i;
  if (cur === from) {
    line.cur = cur;
    line.s = s;
  } else {
    // (Measured along the lane it ends on.)
    line.cur = from;
    line.s = th * from.r;
    line.shift = { to: from, th0: th, th1: th + (room - SHIFT_SHORT) / cur.r, r0: cur.r, r1: from.r };
  }
  fill(u);
  return true;
}

/**
 * Across to the other lane of the level, eased over `room` m from just ahead of the bike, with no ramp at the end of it: round the wreck, which stands on L2's outer lane. False if it isn't on
 * that level's other lane now, or it's already going across.
 */
export function shiftLane(laneId: string, u: number, room = 70) {
  const to = ring.arcs.get(laneId);
  const i = Math.floor(u / STEP) + 2;
  const cur = byIndex[line.arcOf[i]];
  if (!line.path || !to || !cur || cur.kind !== 'lane' || cur === to || cur.level !== to.level || line.shift) return false;
  const th = line.arcS[i] / cur.r;
  line.next = i;
  line.cur = to;
  line.s = th * to.r;
  line.shift = { to, th0: th, th1: th + room / cur.r, r0: cur.r, r1: to.r };
  fill(u);
  return true;
}

/** Back to the core's own road (getting off). */
export function unspliceRun(leg: Leg) {
  if (!line.path) return;
  // (A `?boss=` link past the plaza never loaded the core's road, so there's nothing to go back to on the course: the page starts afresh.)
  if (!line.core && typeof window !== 'undefined') {
    window.location.assign(window.location.pathname);
    return;
  }
  leg.in = line.core;
  line.path = null;
  line.core = null;
  line.choices.clear();
  line.shift = null;
  Object.assign(sections.boss, {
    from: Number.POSITIVE_INFINITY,
    ring: Number.POSITIVE_INFINITY,
    drop: Number.POSITIVE_INFINITY,
    hold: Number.POSITIVE_INFINITY,
    coreEnd: 0,
  });
}

// --- Checks -----------------------------------------------------------------------------------------------------------------------------------------------------

/** road.py check(): a lay across a ramp and back is one continuous line at 2 m steps, and the ramp's in it. Throws if it isn't. */
export function checkLay() {
  const out: Record<string, { min: number; max: number }> = {};
  for (const [splitId, rampId] of [
    ['split.3.L2', 'ramp.3.up23'],
    ['split.1.L2', 'ramp.1.down21'],
  ]) {
    const sp = ring.splits.find((q) => q.id === splitId) as Split;
    const o = sp.options.find((q) => q.ramp === rampId) as SplitOption;
    const ln = lay(o.lane, o.s - 40, 320, { [splitId]: rampId });
    let min = Number.POSITIVE_INFINITY;
    let max = 0;
    for (let i = 1; i < ln.x.length; i++) {
      const d = Math.hypot(ln.x[i] - ln.x[i - 1], ln.y[i] - ln.y[i - 1], ln.z[i] - ln.z[i - 1]);
      min = Math.min(min, d);
      max = Math.max(max, d);
    }
    if (max >= STEP * 1.2 || min <= STEP * 0.8) throw new Error(`${splitId}: steps ${min} to ${max}`);
    if (!ln.arc.includes(rampId)) throw new Error(`${splitId}: ${rampId} isn't in the lay`);
    out[splitId] = { min, max };
  }
  return out;
}

/** The largest and smallest step of the line as laid, from `from` to `to` (u, on plan and up), for a test: no jumps past the plaza, the leap's air aside. */
export function lineSteps(from: number, to: number) {
  const p = line.path;
  if (!p) return null;
  let min = Number.POSITIVE_INFINITY;
  let max = 0;
  for (let i = Math.ceil(from / STEP) + 1; i * STEP <= Math.min(to, p.length); i++) {
    const d = Math.hypot(p.x[i] - p.x[i - 1], p.y[i] - p.y[i - 1], p.heights[i] - p.heights[i - 1]);
    min = Math.min(min, d);
    max = Math.max(max, d);
  }
  return { min, max };
}
