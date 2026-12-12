// Stage two's game (lib/boss-fight.ts runs it, components/boss-metal.ts draws it): liquid metal, chrome city's, runs in from the view's edges, pools and magnetises on to him, and whatever
// reaches him becomes his shield. Holding on a bead fires the taser in the left hand: the arc jumps through whatever's touching, boiling it away, till the taser overheats. So it pays to let the
// metal pool a moment first. The first time, the ride all but stops for one bead and then a few close together: what's wanted, once each. Then three shots: each makes the shield coarser, and it falls off the last. All in units of the view: its own scale, so a phone plays as a laptop does.

/** Each round's metal (the last repeats): how long it comes for (s), a bead every (s), how hard he draws it. */
const ROUNDS = [
  { seconds: 7, every: 0.55, pull: 0.7 },
  { seconds: 8, every: 0.46, pull: 0.85 },
  { seconds: 8, every: 0.4, pull: 1 },
  { seconds: 9, every: 0.34, pull: 1.15 },
];

/** The arc: how near a bead the pointer must be, how far it jumps, to how many, how fast it boils them, and its heat: per second on metal, on nothing, cooling, cooling once overheated. */
const ARC = { reach: 10, reachTouch: 16, jump: 20, links: 4, boil: 3.6, heat: 0.6, idle: 0.14, cool: 0.34, coolOver: 0.7 };

/** A bead's radius as it starts, the largest a pool gets, how near him it's taken, how long the shield takes to come clean. */
const BEAD = { min: 2.2, max: 3.8, pool: 7.5, takenAt: 8 };
/** The view's bottom right corner, where the sound and way-off buttons are (components/ride-button.tsx), CSS px: no bead comes in there or drifts through, as a press on one there would press a button. */
const CORNER = { w: 132, h: 84, push: 90 };
/** The share of a round's metal that makes a whole shield. */
const WHOLE = 0.5;
const SETTLE = 0.9;
const SHARDS = 48;
/** How long the beat when the shield's formed (or found bare) and the shield's break last (s): components/boss-metal.ts draws them off these. */
export const BEAT = 0.62;
export const BREAK = 0.7;
/** A full shield goes liquid this long after it came clean (s), taking this long to. */
export const LIQUID_AT = 0.3;
export const LIQUID_FOR = 0.45;

export type Bead = { x: number; y: number; vx: number; vy: number; r: number; free: number; w: number };
type Bit = { x: number; y: number; vx: number; vy: number; life: number; size: number; hot: boolean; chrome?: boolean };

/** Units to CSS px: the same area of view in units whatever its shape. */
export const metalUnit = (w: number, h: number) => Math.sqrt(w * h) / 133;

export const metal = {
  /** Showing how: 1 the one bead, 2 the few, 0 not; that it's been shown (it stays shown, restarts included); how fast the ride's let run. */
  teach: 0,
  taught: false,
  /** How long this step's been up without being done (s): the ghost's clock. It starts again when the arc stops short. */
  shown: 0,
  slow: 1,
  /** A round's going, its time, its number, and that it's over, how far the shield's come clean (0 to 1). */
  on: false,
  t: 0,
  round: 0,
  beads: [] as Bead[],
  spawn: 0,
  expected: 1,
  landed: 0,
  done: false,
  /** The view in units. Where he is on it, in CSS px; the hand; set from where it's drawn. */
  W: 170,
  H: 104,
  at: { x: 0, y: 0, on: false, top: 0, bottom: 0 },
  hand: { x: 0, y: 0 },
  /** The taser: 0 to 1, whether it's locked out, whether it's on something, the lines it's drawing (x0, y0, x1, y1 in units). */
  heat: 0,
  over: false,
  arcing: false,
  /** Held with nothing in reach: a weak spit that falls short. A dead press on the locked-out taser: seconds since. Seconds since it came back. Last frame's hold, for the press. */
  sputter: false,
  /** The nearest bead to a miss (units), and how far off its edge: for the fizz to lean toward. */
  lean: { x: 0, y: 0, d: 1e9 },
  dud: 9,
  back: 9,
  /** Seconds since the taser overloaded: components/boss-metal.ts draws its beat off this. */
  blew: 9,
  was: false,
  arcs: [] as number[],
  /** The mercury on the glass, for components/three/effects.tsx. */
  edge: 0,
  bits: [] as Bit[],
  /** His shield: how much of him it covers, shots it'll take, shots it's taken, how clean. */
  shield: { amount: 0, hits: 0, taken: 0, fine: 1, top: 0 },
  /** The beat that says the metal's done: seconds since the shield came clean (or since it was found there'd be none), whether he's bare, and that it's this frame. */
  beat: { t: 9, bare: false, now: false, step: false },
  /** A shot's knocked the shield down a step: seconds since. */
  knock: { t: 9 },
  /** The shield's break: seconds since, and where, in units. */
  broke: { t: 9, x: 0, y: 0 },
  /** This frame's, for the sounds. */
  boiled: 0,
  arrived: 0,
  overheated: false,
  duds: 0,
  returned: false,
};

const hitsFor = (a: number) => (a < 0.03 ? 0 : a < 0.34 ? 1 : a < 0.67 ? 2 : 3);
const area = (b: Bead) => b.r * b.r;

/** A bead held off him, while it's being shown. */
function teachBead(x: number, y: number, r: number) {
  metal.beads.push({ x, y, vx: 0, vy: 0, r, free: 1e6, w: Math.random() * 6.28 });
}

function teachStep(step: number) {
  metal.teach = step;
  metal.shown = 0;
  const x = metal.at.on ? metal.at.x / (window.innerWidth / metal.W) : metal.W / 2;
  const y = metal.at.on ? (metal.at.top + metal.at.bottom) / 2 / (window.innerWidth / metal.W) : metal.H * 0.4;
  // (Up and to a side of him, clear of the bars, and in from the view's edge.)
  const side = x > metal.W / 2 ? -1 : 1;
  const px = Math.max(16, Math.min(metal.W - 16, x + side * 34));
  const py = Math.max(16, y - 6);
  if (step === 1) teachBead(px, py, 4.2);
  else {
    teachBead(px, py - 11, 3.4);
    teachBead(px - side * 12, py + 4, 3);
    teachBead(px + side * 8, py + 12, 3.2);
  }
}

export function startMetal(round: number) {
  if (!metal.taught) {
    Object.assign(metal, { on: true, t: 0, round, spawn: 0, landed: 0, done: false, expected: 1 });
    metal.beads.length = 0;
    teachStep(1);
    return;
  }
  const row = ROUNDS[Math.min(round, ROUNDS.length - 1)];
  Object.assign(metal, { on: true, t: 0, round, spawn: 0, landed: 0, done: false });
  // (What all of it would come to: reaching him, it's a share of this.)
  metal.expected = WHOLE * (row.seconds / row.every) * ((BEAD.min + BEAD.max) / 2) ** 2;
  metal.beads.length = 0;
  metal.shield.fine = 0;
  metal.beat.t = 9;
}

export function resetMetal() {
  Object.assign(metal, {
    on: false,
    t: 0,
    round: 0,
    spawn: 0,
    landed: 0,
    done: false,
    heat: 0,
    over: false,
    arcing: false,
    sputter: false,
    dud: 9,
    back: 9,
    blew: 9,
    was: false,
    edge: 0,
    teach: 0,
    slow: 1,
  });
  metal.beads.length = 0;
  metal.arcs.length = 0;
  metal.bits.length = 0;
  Object.assign(metal.shield, { amount: 0, hits: 0, taken: 0, fine: 1, top: 0 });
  Object.assign(metal.beat, { t: 9, bare: false, now: false, step: false });
  metal.knock.t = metal.broke.t = 9;
}

function burst(x: number, y: number, n: number, speed: number, hot: boolean) {
  for (let i = 0; i < n; i++) {
    const a = Math.random() * Math.PI * 2;
    const v = speed * (0.35 + Math.random() * 0.65);
    metal.bits.push({ x, y, vx: Math.cos(a) * v, vy: Math.sin(a) * v, life: 0.25 + Math.random() * 0.3, size: 1, hot });
  }
}

function dropBead(b: Bead) {
  metal.beads.splice(metal.beads.indexOf(b), 1);
}

function updateArc(dt: number, unit: number, px: number, py: number, held: boolean, touch: boolean) {
  metal.arcs.length = 0;
  metal.arcing = false;
  metal.sputter = false;
  metal.dud += dt;
  metal.back += dt;
  metal.blew += dt;
  const press = held && !metal.was;
  metal.was = held;
  if (metal.over) {
    // (A press on the locked-out taser says so: a dead click, not nothing.)
    if (press && metal.on) {
      metal.dud = 0;
      metal.duds++;
    }
    metal.heat -= dt * ARC.coolOver;
    if (metal.heat <= 0) {
      metal.heat = 0;
      metal.over = false;
      metal.back = 0;
      metal.returned = true;
    }
    return;
  }
  if (!held || !metal.on) {
    metal.heat = Math.max(0, metal.heat - dt * ARC.cool);
    return;
  }
  const reach = touch ? ARC.reachTouch : ARC.reach;
  let first: Bead | null = null;
  let best = reach;
  const inView = (b: Bead) => b.x > -1 && b.x < metal.W + 1 && b.y > -1 && b.y < metal.H + 1;
  for (const b of metal.beads) {
    const d = Math.hypot(b.x - px, b.y - py) - b.r;
    if (d < best && inView(b)) {
      best = d;
      first = b;
    }
  }
  // (Not while it's being shown: one thing at a time.)
  metal.heat = metal.teach ? 0 : metal.heat + dt * (first ? ARC.heat : ARC.idle);
  if (metal.heat >= 1) {
    metal.heat = 1;
    metal.over = true;
    metal.overheated = true;
    metal.blew = 0;
    return;
  }
  if (!first) {
    metal.sputter = true;
    metal.lean.d = 1e9;
    for (const b of metal.beads) {
      const d = Math.hypot(b.x - px, b.y - py) - b.r;
      if (d < metal.lean.d && inView(b)) Object.assign(metal.lean, { x: b.x, y: b.y, d });
    }
    return;
  }
  metal.arcing = true;
  metal.arcs.push(metal.hand.x / unit, metal.hand.y / unit, first.x, first.y);
  // Through what's touching: nearest out, as far as it goes.
  const lit = [first];
  for (let i = 0; i < lit.length && lit.length < ARC.links; i++) {
    const c = lit[i];
    for (const o of metal.beads) {
      if (lit.length >= ARC.links || lit.includes(o) || !inView(o) || Math.hypot(o.x - c.x, o.y - c.y) > ARC.jump) continue;
      lit.push(o);
      metal.arcs.push(c.x, c.y, o.x, o.y);
    }
  }
  for (const b of lit) {
    b.r -= dt * ARC.boil;
    // (It holds off him while it's boiling.)
    b.free = Math.max(b.free, 0.25);
    b.vx *= 1 - Math.min(1, dt * 5);
    b.vy *= 1 - Math.min(1, dt * 5);
    if (b.r < 1.1) {
      burst(b.x, b.y, 7, 40, false);
      dropBead(b);
      metal.boiled++;
    }
  }
}

/** Each frame of stage two. Pointer in CSS px. */
export function updateMetal(dt: number, w: number, h: number, pointer: { x: number; y: number; held: boolean; touch: boolean }) {
  // (A window of no size, minimised or mid-turn: nothing can be placed in it.)
  if (!(w > 0 && h > 0)) return;
  const unit = metalUnit(w, h);
  metal.W = w / unit;
  metal.H = h / unit;
  metal.boiled = 0;
  metal.beat.now = false;
  metal.beat.step = false;
  metal.arrived = 0;
  metal.overheated = false;
  metal.duds = 0;
  metal.returned = false;
  const { W, H, shield } = metal;
  metal.edge += ((metal.on && !metal.done ? 0.62 : 0) - metal.edge) * Math.min(1, dt * 1.6);
  const cx = metal.at.on ? metal.at.x / unit : W / 2;
  const cy = metal.at.on ? (metal.at.top + metal.at.bottom) / 2 / unit : H * 0.4;
  // Showing how: the ride all but stops, and each step waits for the last of its beads.
  metal.slow += ((metal.teach ? 0.07 : 1) - metal.slow) * Math.min(1, dt * (metal.teach ? 3 : 1.1));
  if (metal.teach) {
    for (const b of metal.beads) {
      b.x += Math.sin(metal.t * 1.4 + b.w) * dt;
      b.y += Math.cos(metal.t * 1.1 + b.w) * dt;
    }
    metal.t += dt;
    updateArc(dt, unit, pointer.x / unit, pointer.y / unit, pointer.held, pointer.touch);
    metal.shown = metal.arcing ? 0 : metal.shown + dt;
    if (!metal.beads.length) {
      if (metal.teach === 1) teachStep(2);
      else {
        metal.teach = 0;
        metal.taught = true;
        startMetal(metal.round);
      }
    }
    updateBits(dt);
    return;
  }
  if (metal.on) {
    metal.t += dt;
    const row = ROUNDS[Math.min(metal.round, ROUNDS.length - 1)];
    metal.spawn -= dt;
    if (metal.t < row.seconds && metal.spawn <= 0) {
      metal.spawn = row.every;
      const side = Math.floor(Math.random() * 4);
      metal.beads.push({
        r: BEAD.min + Math.random() * (BEAD.max - BEAD.min),
        vx: 0,
        vy: 0,
        // (From an edge, but not from the buttons' corner.)
        x: side === 0 ? -3 : side === 1 ? W + 3 : Math.random() * (W - (side === 3 ? CORNER.w / unit : 0)),
        y: side === 2 ? -3 : side === 3 ? H + 3 : Math.random() * (H - (side === 1 ? CORNER.h / unit : 0)),
        // (A while on the glass, pooling, before he has it.)
        free: 0.9 + Math.random() * 1.6,
        w: Math.random() * 6.28,
      });
    }
    // (Taken as it touches him, however big he is on the view.)
    const reach = Math.max(BEAD.takenAt, metal.at.on ? ((metal.at.bottom - metal.at.top) / unit) * 0.45 : 0);
    // (Out of sight, he isn't drawing it: it waits on the glass till he's back.)
    const seen = metal.at.on;
    for (const b of [...metal.beads]) {
      if (seen) b.free -= dt;
      const tx = cx - b.x;
      const ty = cy - b.y;
      const d = Math.hypot(tx, ty) || 1;
      const pull = b.free > 0 || !seen ? 5 : (22 + 70 * Math.max(0, 1 - d / 60) + 4 * metal.t) * row.pull;
      b.vx += (tx / d) * pull * dt + Math.sin(metal.t * 2 + b.w) * 14 * dt;
      b.vy += (ty / d) * pull * dt + Math.cos(metal.t * 1.7 + b.w) * 14 * dt;
      // (Out of the buttons' corner, should the wander take one there.)
      if (b.x + b.r > W - CORNER.w / unit && b.y + b.r > H - CORNER.h / unit) {
        b.vx -= CORNER.push * dt;
        b.vy -= CORNER.push * dt;
      }
      const drag = Math.exp(-dt * 1.5);
      b.vx *= drag;
      b.vy *= drag;
      b.x += b.vx * dt;
      b.y += b.vy * dt;
      if (seen && d < reach && b.free <= 0) {
        metal.landed += area(b);
        metal.arrived++;
        burst(b.x, b.y, 3, 18, false);
        dropBead(b);
      }
    }
    // Pooling: what touches runs together.
    const list = metal.beads;
    for (let i = 0; i < list.length; i++) {
      for (let j = list.length - 1; j > i; j--) {
        const a = list[i];
        const b = list[j];
        if (a.r >= BEAD.pool || Math.hypot(a.x - b.x, a.y - b.y) > (a.r + b.r) * 0.8) continue;
        const k = area(b) / (area(a) + area(b));
        a.x += (b.x - a.x) * k;
        a.y += (b.y - a.y) * k;
        a.vx += (b.vx - a.vx) * k;
        a.vy += (b.vy - a.vy) * k;
        a.r = Math.min(BEAD.pool, Math.hypot(a.r, b.r));
        list.splice(j, 1);
      }
    }
  }
  updateArc(dt, unit, pointer.x / unit, pointer.y / unit, pointer.held, pointer.touch);
  if (metal.on && !metal.done) {
    // (A shield's growing as it lands; what's left of the last one stays under it.)
    shield.amount = Math.min(1, Math.max(shield.amount, carried + metal.landed / metal.expected));
    const row = ROUNDS[Math.min(metal.round, ROUNDS.length - 1)];
    if (metal.t > row.seconds && !metal.beads.length) {
      metal.done = true;
      shield.hits = shield.top = hitsFor(shield.amount);
      shield.taken = 0;
      if (!shield.hits) shield.amount = 0;
    }
  } else carried = shield.amount;
  const was = shield.fine;
  if (metal.done) shield.fine = Math.min(1, shield.fine + dt / SETTLE);
  // The shield's come clean, or there's none to: the beat the shots have to refer to.
  const beatWas = metal.beat.t;
  metal.beat.t += dt;
  metal.broke.t += dt;
  metal.knock.t += dt;
  // A full shield goes on to liquid, a moment after it's come clean: its own beat.
  if (beatWas < LIQUID_AT && metal.beat.t >= LIQUID_AT && shield.top >= 3 && shield.hits >= 3) metal.beat.step = true;
  if (metal.done && was < 1 && shield.fine >= 1) Object.assign(metal.beat, { t: 0, bare: !shield.hits, now: true });
  updateBits(dt);
}
let carried = 0;

function updateBits(dt: number) {
  for (const b of metal.bits) {
    b.life -= dt;
    b.vy += (b.hot ? 90 : 0) * dt;
    b.x += b.vx * dt;
    b.y += b.vy * dt;
  }
  metal.bits = metal.bits.filter((b) => b.life > 0);
}

/** The round's over and the shield's clean. */
export const metalSettled = () => metal.done && metal.shield.fine >= 1;

/** A shot lands. It takes one of the shield's, coarser for it; the last takes the shield. What it hit: bare him, the shield, or the shield's end. */
export function strikeShield(): 'bare' | 'held' | 'fell' {
  const s = metal.shield;
  if (s.hits <= 0) return 'bare';
  s.hits--;
  s.taken++;
  if (s.hits > 0) {
    metal.knock.t = 0;
    return 'held';
  }
  // It goes, in pieces, off him.
  const unit = window.innerWidth / metal.W;
  const x = metal.at.x / unit;
  const y = (metal.at.top + metal.at.bottom) / 2 / unit;
  for (let i = 0; i < SHARDS; i++) {
    const a = Math.random() * Math.PI * 2;
    const r = 3 + Math.random() * 7;
    metal.bits.push({
      x: x + Math.cos(a) * r,
      y: y + Math.sin(a) * r,
      vx: Math.cos(a) * (12 + Math.random() * 30),
      vy: Math.sin(a) * (10 + Math.random() * 18) - 14,
      life: 0.5 + Math.random() * 0.7,
      size: 1 + Math.random() * 2.2,
      hot: true,
      chrome: true,
    });
  }
  Object.assign(metal.broke, { t: 0, x, y });
  s.amount = 0;
  s.taken = 0;
  carried = 0;
  return 'fell';
}

export function endMetalRound() {
  metal.on = false;
  metal.done = false;
  metal.beads.length = 0;
}
