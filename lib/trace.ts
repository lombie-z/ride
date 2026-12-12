import { ride } from './ride';

// The chrome city's boost: a press of the rocket sends a point out from it, trailing behind it, wandering over the view; keep
// the pointer on the point, and the surge builds toward its full speed the longer it's kept up. Fall off it, and it's over
// (components/trace-overlay.tsx draws it, in one of components/trace-looks; components/ride-button.tsx feeds the pointer).
// A mouse or a trackpad only has to follow (`hover`: holding a button down while moving is hard on a trackpad, and the point
// asks nothing of the button); a finger holds on, and letting go ends it. The first ever, time slows nearly to a stop and the
// point only moves while it's being traced, waiting if it isn't.
// (The numbers here are the chrome city's, the first game there is: looser than the boss's, lib/boss-fight.ts LOCK_TUNE.)

export const TRACE = {
  /** How long it takes to build to full speed (s). */
  build: 11,
  /** How far off the point the pointer can be, as a share of the view's shorter side (and tighter once it's built). */
  reach: 0.14,
  tight: 0.105,
  /** How long off it before it's lost (s: a hand lifted to move it along a trackpad is off it that long); and how long at the start to catch it. */
  grace: 0.8,
  start: 0.5,
  /** How fast the point goes along its way, and how much faster once it's built. */
  pace: 0.4,
  quicken: 0.3,
  /** The trail's length (s). */
  trail: 2,
};

/** A point of the trail: where it is, how long ago, and `s`, how far along the whole way it was laid (CSS px). */
export type TracePoint = { x: number; y: number; age: number; s: number };

export const trace = {
  active: false,
  /** Which of components/trace-looks it's drawn in (the overlay sets it); the shader's and the bloom's edge follow it. */
  look: 0,
  /** They've held on a while: no more showing what's wanted. */
  taught: false,
  /** Showing what's wanted: time slowed, the point waiting on the pointer. */
  teaching: false,
  /** How fast the ride's running (1 full speed): components/three/ride.tsx. */
  slow: 1,
  /** The press is held. */
  down: false,
  /** Following's enough, no button held: a mouse or a trackpad in the chrome city. */
  hover: false,
  /** How fast the point's going along its way now: eased, so it gathers pace. */
  pace: 0,
  t: 0,
  /** Seconds on the point this go, and how long off it just now. */
  held: 0,
  off: 0,
  /** How far it's built (0 to 1): the surge's strength. */
  level: 0,
  /** The point and the pointer on the screen (CSS px). */
  x: 0,
  y: 0,
  px: 0,
  py: 0,
  on: true,
  /** Where it set out from, how far along its way it's wandered, and the way's own shape. */
  fromX: 0,
  fromY: 0,
  along: 0,
  shape: [0, 0, 0, 0],
  trail: [] as TracePoint[],
  /** Pinned (the boss's forks): where the point goes instead of its way (CSS px), and how far it's gone there, 0 to 1. */
  pin: null as { x: number; y: number } | null,
  pinned: 0,
  /** Steering (the boss's forks): the pointer has it, nothing to follow; drawn so it's plain. */
  steer: false,
  /** Just back from steering: follow it again. */
  back: false,
  /** Something to keep it round (the boss, CSS px, where he is on the view): it wanders close about this, eased. Null: over the whole view. */
  centre: null as { x: number; y: number } | null,
  near: 0,
  anchorX: 0,
  anchorY: 0,
  /** How far the point's gone in all this go (CSS px). */
  way: 0,
  /** The trail dying away once it's over (1 down to 0), and whether it was lost rather than let go. */
  dying: 0,
  lost: false,
};

/** How far off the point the pointer can be right now (CSS px), `built` 0 to 1. */
export function traceReach(built: number, teaching: boolean) {
  return Math.min(window.innerWidth, window.innerHeight) * (teaching ? 0.14 : TRACE.reach + (TRACE.tight - TRACE.reach) * built);
}

export function startTrace(x: number, y: number, px = x, py = y, hover = false) {
  const r = trace;
  if (r.active) return;
  Object.assign(r, {
    active: true,
    hover,
    teaching: !r.taught,
    down: true,
    pace: 0,
    t: 0,
    held: 0,
    off: 0,
    level: 0,
    x,
    y,
    px,
    py,
    on: true,
    fromX: x,
    fromY: y,
    along: 0,
    dying: 0,
    lost: false,
  });
  r.anchorX = r.centre?.x ?? x;
  r.anchorY = r.centre?.y ?? y;
  r.shape = [0, 1, 2, 3].map(() => Math.random() * Math.PI * 2);
  r.trail.length = 0;
  r.way = 0;
  ride.drive.cruise = true;
}

/** The press let go: over, unless it's still being taught: then it waits to be taken up again. (Nothing, where following's enough.) */
export function releaseTrace() {
  if (trace.hover) return;
  if (trace.teaching) trace.down = false;
  else endTrace();
}

export function endTrace(lost = false) {
  const r = trace;
  if (!r.active) return;
  r.active = false;
  r.teaching = false;
  r.level = 0;
  r.dying = 1;
  r.lost = lost;
  ride.drive.shedding = true;
}

/** Runs it on: the point along its way, checked against the pointer. `allowed`: riding, in the chrome city, not pulled up. */
export function updateTrace(dt: number, allowed: boolean) {
  const r = trace;
  r.dying = Math.max(0, r.dying - dt / 0.55);
  // Time slows as it's taught, and comes back quickly enough after.
  r.slow += ((r.teaching ? 0.05 : 1) - r.slow) * Math.min(1, dt * (r.teaching ? 3 : 1.6));
  if (r.slow > 0.998) r.slow = 1;
  for (const p of r.trail) p.age += dt;
  while (r.trail.length && r.trail[0].age > TRACE.trail) r.trail.shift();
  if (!r.active) return;
  if (!allowed) {
    endTrace();
    return;
  }
  const built = Math.min(1, r.held / TRACE.build);
  const w = window.innerWidth;
  const h = window.innerHeight;
  r.on = Math.hypot(r.px - r.x, r.py - r.y) <= traceReach(built, r.teaching);
  // Being taught it only moves while it's being traced, and slowly.
  const traced = r.on && r.down;
  r.t += r.teaching ? (traced ? dt * 0.3 : 0) : dt;
  // (Quickening as it builds; a smooth wander over the upper part of the view, clear of the bike.)
  const pace = r.teaching ? (traced ? 0.11 : 0) : TRACE.pace + TRACE.quicken * built;
  r.pace += (pace - r.pace) * Math.min(1, dt * (pace > r.pace ? 1.2 : 8));
  r.along += dt * r.pace;
  const a = r.along;
  const [p, q, s, u] = r.shape;
  let gx = (0.5 + 0.34 * Math.sin(a + p) + 0.08 * Math.sin(a * 2.3 + q)) * w;
  let gy = (0.4 + 0.24 * Math.sin(a * 1.37 + s) + 0.05 * Math.sin(a * 3.1 + u)) * h;
  r.near += ((r.centre ? 1 : 0) - r.near) * Math.min(1, dt * 2);
  if (r.near > 0.002) {
    // Close about what it's kept round, or the middle of the view while that's out of sight, and clear of the bike and the edges either way.
    const short = Math.min(w, h);
    r.anchorX += ((r.centre?.x ?? w * 0.5) - r.anchorX) * Math.min(1, dt * 3);
    r.anchorY += ((r.centre?.y ?? h * 0.4) - r.anchorY) * Math.min(1, dt * 3);
    const nx = Math.max(w * 0.14, Math.min(w * 0.86, r.anchorX + short * (0.11 * Math.sin(a + p) + 0.03 * Math.sin(a * 2.3 + q))));
    const ny = Math.max(h * 0.16, Math.min(h * 0.6, r.anchorY + short * (0.08 * Math.sin(a * 1.37 + s) + 0.02 * Math.sin(a * 3.1 + u))));
    gx += (nx - gx) * r.near;
    gy += (ny - gy) * r.near;
  }
  // (It sets out from the button, easing onto its way.)
  const e = Math.min(1, r.t / 1.1);
  const out = e * e * (3 - 2 * e);
  const lastX = r.x;
  const lastY = r.y;
  // (Over to the pointer quickly; back on its way slowly enough to be followed.)
  r.pinned += ((r.pin ? 1 : 0) - r.pinned) * Math.min(1, dt * (r.pin ? 7 : 2.2));
  if (r.pinned < 0.002) r.pinned = 0;
  r.x = r.fromX + (gx - r.fromX) * out;
  r.y = r.fromY + (gy - r.fromY) * out;
  if (r.pinned > 0 && r.pin) {
    r.x += (r.pin.x - r.x) * r.pinned;
    r.y += (r.pin.y - r.y) * r.pinned;
  } else if (r.pinned > 0) {
    r.x += (lastX - r.x) * r.pinned;
    r.y += (lastY - r.y) * r.pinned;
  }
  r.way += Math.hypot(r.x - lastX, r.y - lastY);
  r.trail.push({ x: r.x, y: r.y, age: 0, s: r.way });
  if (r.teaching) {
    // (Held on for a few seconds, it's got it: time comes back.)
    if (traced) r.held += dt;
    if (r.held > 3.5) {
      r.teaching = false;
      r.taught = true;
    }
  } else if (r.on) {
    r.held += dt;
    r.off = 0;
  } else if (r.t > TRACE.start) {
    r.off += dt;
    if (r.off > TRACE.grace) {
      endTrace(true);
      return;
    }
  }
  r.level = Math.min(1, 0.1 + 0.9 * Math.min(1, r.held / TRACE.build) ** 1.2);
}
