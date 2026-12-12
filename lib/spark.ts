import { Vector3 } from 'three';
import { GHOST_CLICK, lesson } from '@/components/ghost-pointer';
import { bossSound, preloadBossSound } from './boss-audio';
import { ride, startAt } from './ride';

// The green city's first minute: the riders that pass shed sparks, and the sparks fly to the boost button's pod and light a ring round
// its rocket, a segment each. Full, the pod lights and waits: the press on it is the launch, the bike thrown on, and that's what brings the
// chrome city (components/three/ride.tsx), in place of the timer it had. A rider's red lamp is its spark: every one that's lit can be tapped
// for it, whenever it's on screen, and the lamp goes out as the spark leaves. (No press does nothing: with the ring full a spark flares the pod,
// and after the launch it's a push.)
// What the rider side does (the lamps, who sheds by itself, the sparks drawn) is components/three/street-riders.tsx; the ring and the pod's lighting
// components/three/boost-pod.tsx; the presses components/ride-button.tsx; the ghost that teaches the tap, and presses the pod if nobody does,
// components/spark-overlay.tsx.
// The numbers that set the pace live here, in riding seconds (`drive.time`: a paused or hidden ride doesn't spend them).

export const SPARK = {
  /** The ring's segments. A spark lights one. (Sixteen: tapping every rider there is fills it in about twenty seconds of riding, most people in thirty.) */
  segments: 16,
  worth: 1,
  /**
   * Seconds after any spark before a rider sheds one by itself: the pace of a ride nobody taps in. (A tapped one doesn't wait: what paces a
   * player who taps them all is how many riders there are. Measured: art/qc/spark.py.)
   */
  gap: 2.25,
  /** Flight (s) to the pod, and for a tapped one, at once. A flight's streak trails this much of itself behind. */
  flight: 0.95,
  caughtFlight: 0.5,
  trail: 0.5,
  /** The rider that's to shed by itself does once it's been in view this long (s), or is this far ahead of the bike (m), or a hang as it leaves. */
  offer: 2.4,
  reach: 40,
  /** One off the road (a side street, an overpass) that's to shed by itself is brightened this long (s) first. */
  offerFar: 0.7,
  /** How far ahead of the bike (m) that one's brightened for: from just in view, to well on. */
  window: [3, 44] as const,
  /** A tap's reach round a rider's lamp and head (CSS px): a finger's, at least. */
  tapRadius: 44,
  /** And along its way across the screen, this many seconds behind and ahead of where it's drawn: a press is late or leads. */
  tapLead: 0.12,
  /** Never armed before this many seconds of riding, nor, once there, before the ring's full; it fills itself by the ceiling. */
  floor: 20,
  // (The old timer's 48: a phone has half the riders. With the wait for the press and the ghost's, nobody waits longer than they did.)
  ceiling: 42,
  /** Full, the pod's lit and waits for the press this long (s), then the ghost pointer comes and presses it. */
  armedWait: 2.4,
  /** The launch: the bike's boost (m/s over cruising, drive.boost's cap) held this long (s), then left to ebb. */
  launchBoost: 16,
  launchHold: 1.4,
  /** Launched, and till the chrome city's feature takes it over a few seconds on, a press on it (or a spark landing) is a push (m/s onto the boost, over the launch's) and a kick of its light and the view. */
  push: 8,
  pushFlare: 0.6,
  /** How fast the ring fills what's lit (segments a second), and how long a flare takes to die away (s). */
  fillRate: 14,
  flareFor: 0.5,
  /** The ghost's tap, once: the first time a rider hangs alongside to be caught (s it has to hang on for). */
  teachNeeds: 1.8,
  /** Sounds, from public/audio/boss: a tick as a segment lights, something bigger at the launch (levels against the music; not heard). */
  tick: { name: 'boost-sparks-3', level: 0.2, cut: 0.2 },
  launch: { name: 'boost-sparks-1', level: 0.5 },
  /** Dev only: `?nospark` rides as before, the chrome city on a timer of this many seconds. */
  oldTimer: 48,
} as const;

/** Whether this ride has the sparks at all: not from a start link, which lands past the green city. */
export const sparksOn =
  !startAt && !(process.env.NODE_ENV === 'development' && typeof window !== 'undefined' && new URLSearchParams(window.location.search).has('nospark'));

const SLOTS = 6;
/** As many as there are riders (components/three/street-riders.tsx). */
const LAMPS = 24;
type Flight = { live: boolean; t: number; dur: number; worth: number; landed: boolean; a: number; c: number; y: number; bow: number };
/** A rider's lamp on screen (CSS px), and its head (the tap takes either, and the streak between); `can`: lit, so it can be tapped; `i` which rider. */
type Lamp = { i: number; x: number; y: number; hx: number; hy: number; vx: number; vy: number; can: boolean; bright: number };

export const spark = {
  /** Charging now: in the green city, riding, before the launch. */
  on: false,
  /** Segments lit, and in the air; the ring's drawn fill (segments, eased up to `lit`). */
  lit: 0,
  pending: 0,
  fill: 0,
  /** 1 as a segment lights, 0 a moment later; the launch's, 1 and longer; `kick` it eased, for the view. */
  flare: 0,
  boom: 0,
  kick: 0,
  held: 0,
  /** Where each stood in the ride (riding seconds) when the last one left a rider. */
  lastShed: Number.NEGATIVE_INFINITY,
  /** How many have, this ride. */
  shed: 0,
  /** Full, lit and waiting for the press; for how long (riding seconds); how awake the pod looks (0 dead, 1 lit). */
  armed: false,
  armedFor: 0,
  wake: 0,
  /** Launched: the ring was full and the press has thrown the bike on. It stays so till the next ride. */
  launched: false,
  /** Let the chrome city be placed (components/three/ride.tsx). */
  released: false,
  /** The pod's world place, written by components/three/boost-pod.tsx each frame. */
  pod: new Vector3(),
  /** Every lamp drawn on screen this frame (components/three/street-riders.tsx), the first `lampCount` of them. */
  lamps: Array.from({ length: LAMPS }, (): Lamp => ({ i: -1, x: 0, y: 0, hx: 0, hy: 0, vx: 0, vy: 0, can: false, bright: 0 })),
  lampCount: 0,
  /** The rider a tap's taken (its index), for street-riders.tsx next frame; -1 none. */
  grab: -1,
  /** The rider that's to shed by itself next, on screen (CSS px; r the tap's radius): `live` while it's in view. `hang` one that's alongside, `left` the seconds it will hold on for. */
  target: { live: false, x: 0, y: 0, r: SPARK.tapRadius, hang: false, left: 0 },
  /** The ghost's press on it: street-riders.tsx takes it next frame. */
  catching: false,
  /** Where a tap caught one, for the ripple (CSS px), and when (performance.now); `eat`: the click that follows isn't the pill's. */
  pressed: { x: 0, y: 0, at: -1e9, eat: false },
  /** The ghost's tap: seconds into its turn, or -1 not showing. Taught once: `taught`. */
  teach: -1,
  taught: false,
  /** The ghost's press on the pod, when it's waited: seconds into its turn, or -1. */
  press: -1,
  flights: Array.from({ length: SLOTS }, (): Flight => ({ live: false, t: 0, dur: 1, worth: 1, landed: false, a: 0, c: 0, y: 0, bow: 1 })),
};

/** Whether a rider may shed by itself now: the gap's up and there's room in the ring. */
export const sparkReady = () => spark.on && !spark.armed && ride.drive.time - spark.lastShed >= SPARK.gap && spark.lit + spark.pending < SPARK.segments;

function tick() {
  const stop = bossSound(SPARK.tick.name, { level: SPARK.tick.level });
  window.setTimeout(stop, SPARK.tick.cut * 1000);
}

/** A spark's reached the pod: a segment lit if there's one to light; or the pod flares; or, launched, it's a push. */
function land(f: Flight) {
  f.landed = true;
  spark.pending -= f.worth;
  if (f.worth > 0) spark.lit = Math.min(SPARK.segments, spark.lit + f.worth);
  else if (spark.launched) {
    pushSpark();
    return;
  }
  spark.flare = 1;
  tick();
}

/**
 * A rider sheds a spark from (a metres ahead of the bike, c across, y up): `tapped`, at once and whatever the ring's state (with no room it's worth
 * nothing, and still flies); by itself, only into room. Returns whether it left. (The spark stays where it started, in the bike's frame, and flies from it.)
 */
export function shedSpark(a: number, c: number, y: number, worth: number, tapped: boolean) {
  const room = spark.launched ? 0 : Math.max(0, SPARK.segments - spark.lit - spark.pending);
  if (!tapped && (!spark.on || room <= 0)) return false;
  // (All in the air: the one nearest the pod lands now, and its slot's taken.)
  let f = spark.flights.find((g) => !g.live);
  if (!f) {
    f = spark.flights.reduce((m, g) => (g.t / g.dur > m.t / m.dur ? g : m));
    if (!f.landed) land(f);
  }
  const got = Math.min(room, worth);
  Object.assign(f, { live: true, t: 0, dur: tapped ? SPARK.caughtFlight : SPARK.flight, worth: got, landed: false, a, c, y, bow: c >= 0 ? 1 : -1 });
  spark.pending += got;
  spark.lastShed = ride.drive.time;
  spark.shed++;
  preloadBossSound(SPARK.tick.name);
  return true;
}

/** The lit lamp under (x, y), if there is one: the nearest within a tap's reach of its lamp, its head or the streak between. Its index in `spark.lamps`, or -1. */
export function lampAt(x: number, y: number) {
  let best = -1;
  let near: number = SPARK.tapRadius;
  for (let n = 0; n < spark.lampCount; n++) {
    const l = spark.lamps[n];
    if (!l.can) continue;
    // (From where the lamp was a moment ago to where the head will be in one.)
    const ax = l.x - l.vx * SPARK.tapLead;
    const ay = l.y - l.vy * SPARK.tapLead;
    const dx = l.hx + l.vx * SPARK.tapLead - ax;
    const dy = l.hy + l.vy * SPARK.tapLead - ay;
    const along = Math.min(1, Math.max(0, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy || 1)));
    const d = Math.hypot(x - ax - dx * along, y - ay - dy * along);
    if (d <= near) {
      near = d;
      best = n;
    }
  }
  return best;
}

/** A press at (x, y): on a lit lamp, its spark's caught. */
export function catchSpark(x: number, y: number) {
  const n = lampAt(x, y);
  if (n < 0) return false;
  spark.lamps[n].can = false;
  spark.grab = spark.lamps[n].i;
  spark.taught = true;
  Object.assign(spark.pressed, { x, y, at: performance.now(), eat: true });
  return true;
}

/** The press on the lit pod: the launch, and what lets the chrome city be placed. */
export function launchSpark() {
  if (!spark.armed || spark.launched) return false;
  spark.launched = true;
  spark.released = true;
  spark.boom = 1;
  spark.held = SPARK.launchHold;
  spark.flare = 1;
  ride.drive.cruise = true;
  bossSound(SPARK.launch.name, { level: SPARK.launch.level });
  return true;
}

/** Launched, in the green city still: a push. */
export function pushSpark() {
  if (!spark.launched) return false;
  ride.drive.boost = Math.min(SPARK.launchBoost + SPARK.push, ride.drive.boost + SPARK.push);
  spark.boom = Math.max(spark.boom, SPARK.pushFlare);
  tick();
  return true;
}

/** A press on the pod in the green city: the launch if it's waiting for one, a push after. Not, while it's dead. */
export const pressPod = () => (spark.launched ? pushSpark() : launchSpark());

/** The sparks and the ring each frame, then the pod armed. `riding`: in the green city on the bike, before the chrome city's placed; `ready`: the chrome city's loaded. */
export function updateSpark(dt: number, riding: boolean, ready: boolean) {
  spark.on = sparksOn && riding && !spark.launched;
  const drive = ride.drive;
  const now = drive.time;
  // (The sparks fly at the ride's pace, slowed while the ghost's showing a move; the ghost's own clocks below run in real time.)
  const play = dt * lesson.slow;
  for (const f of spark.flights) {
    if (!f.live) continue;
    f.t += play;
    if (!f.landed && f.t >= f.dur) land(f);
    // (Its streak runs on into the pod a moment after it's landed.)
    if (f.t >= f.dur * (1 + SPARK.trail)) f.live = false;
  }
  spark.fill = Math.min(spark.lit, spark.fill + SPARK.fillRate * dt);
  spark.flare = Math.max(0, spark.flare - dt / SPARK.flareFor);
  spark.boom = Math.max(0, spark.boom - dt / 1.6);
  spark.kick += (spark.boom - spark.kick) * Math.min(1, dt * (spark.boom > spark.kick ? 16 : 6));
  spark.wake += ((spark.armed || spark.launched ? 1 : 0) - spark.wake) * Math.min(1, dt * 9);
  if (spark.on && !spark.armed) {
    // The ceiling: whatever's happened (a light device with few riders, a tab left hidden), it fills itself, from out ahead.
    if (now >= SPARK.ceiling && spark.lit + spark.pending < SPARK.segments && !spark.flights.some((f) => f.live))
      shedSpark(SPARK.reach, 3.4, 2.6, SPARK.segments - spark.lit, false);
    // Full, the floor passed and the chrome city loaded: the pod lights, and waits for the press.
    if (spark.lit >= SPARK.segments && spark.fill >= SPARK.segments && now >= SPARK.floor && ready) {
      spark.armed = true;
      spark.armedFor = 0;
      spark.flare = 1;
      preloadBossSound(SPARK.launch.name);
    }
  }
  // Waited on long enough, the ghost pointer comes and presses it (and its press is the launch): nobody's left with a lit button and no idea.
  if (spark.armed && !spark.launched) {
    if (drive.cruise && ride.mount > 0.95) spark.armedFor += dt;
    if (spark.press < 0 && spark.armedFor >= SPARK.armedWait) spark.press = 0;
  }
  if (spark.press >= 0) {
    const was = spark.press;
    spark.press += dt;
    // (Not if it's been pressed already.)
    if (!spark.armed || (spark.launched && was < GHOST_CLICK.down)) spark.press = -1;
    else if (was < GHOST_CLICK.down && spark.press >= GHOST_CLICK.down) launchSpark();
    else if (spark.press > GHOST_CLICK.gone) spark.press = -1;
  }
  // The launch holds the bike's boost up for a moment (it ebbs away at once otherwise: components/three/ride.tsx), on the channel scrolling nudges, which the music's green layer follows.
  if (spark.held > 0) {
    spark.held -= dt;
    drive.boost = Math.max(drive.boost, SPARK.launchBoost);
  }
  // The ghost's tap, once, on the first rider that hangs alongside long enough: it presses at its own time, and catches.
  const t = spark.target;
  if (spark.on && !spark.armed && !spark.taught && spark.teach < 0 && t.live && t.hang && t.left >= SPARK.teachNeeds && ride.mount > 0.95 && drive.cruise)
    spark.teach = 0;
  if (spark.teach >= 0) {
    const was = spark.teach;
    spark.teach += dt;
    // (Not if it's been caught already, or the rider's gone: it's shown again for the next.)
    if (!spark.on || (!t.live && was < GHOST_CLICK.down)) spark.teach = -1;
    else if (was < GHOST_CLICK.down && spark.teach >= GHOST_CLICK.down) {
      spark.taught = true;
      spark.catching = true;
    } else if (spark.teach > GHOST_CLICK.gone) spark.teach = -1;
  }
}

/** A new ride, or off the bike: all of it put back. (What's been taught stays.) */
export function resetSpark() {
  for (const f of spark.flights) f.live = false;
  Object.assign(spark, {
    on: false,
    lit: 0,
    pending: 0,
    fill: 0,
    flare: 0,
    boom: 0,
    held: 0,
    kick: 0,
    lastShed: Number.NEGATIVE_INFINITY,
    shed: 0,
    armed: false,
    armedFor: 0,
    wake: 0,
    launched: false,
    released: false,
    lampCount: 0,
    grab: -1,
    catching: false,
    teach: -1,
    press: -1,
  });
  spark.target.live = false;
}
