import { Vector3 } from 'three';
import { GHOST_CLICK } from '@/components/ghost-pointer';
import { bossSound, preloadBossSound } from './boss-audio';
import { MORPH_AFTER, ride, startAt } from './ride';

// The green city's first minute: the riders that pass shed sparks, and the sparks fly to the boost button's pod and light a ring round
// its rocket, a segment each. Full, the pod lights, the bike's thrown on, and that's what brings the chrome city
// (components/three/ride.tsx), in place of the timer it had. A tap on the rider that's about to shed one catches it early, for double.
// What the rider side does (who's brightened, the sparks drawn) is components/three/street-riders.tsx; the ring and the pod's lighting
// components/three/boost-pod.tsx; the hit area components/ride-button.tsx; the ghost that teaches the tap components/spark-overlay.tsx.
// The numbers that set the pace live here, in riding seconds (`drive.time`: a paused or hidden ride doesn't spend them).

export const SPARK = {
  /** The ring's segments. A rider's spark lights one; a caught one two. */
  segments: 8,
  worth: 1,
  caught: 2,
  /**
   * Seconds before the next rider can shed after one has: the pace. A caught one's is longer (it's worth double, and its rider is spent): so a player who catches
   * every one gets there in about 30 s to the 48 or so of one who never does, not in 20. (Measured with the riders there are: the pace is theirs too.)
   */
  gap: 4.5,
  gapCaught: 6.3,
  /** Flight (s) to the pod, and for a caught one, at once. A flight's streak trails this much of itself behind. */
  flight: 0.95,
  caughtFlight: 0.5,
  trail: 0.5,
  /** An uncaught rider sheds its spark once it's been in view this long (s: a tap's window), or is this far ahead of the bike (m), or a hang as it leaves. */
  offer: 2.4,
  reach: 40,
  /** How far ahead of the bike (m) a rider can be caught: from just in view, to well on. */
  window: [3, 44] as const,
  /** The tap's radius round a rider's head (CSS px): a finger's, at least. */
  tapRadius: 44,
  /** Never launched before this many seconds of riding (the old timer's MORPH_AFTER), nor, once there, before the ring's full; it fills itself by the ceiling. */
  floor: MORPH_AFTER,
  // (The old timer's 48: a phone has half the riders, and with no taps its ring was still short at 55. Nobody waits longer than they did.)
  ceiling: 47,
  /** The launch: the bike's boost (m/s over cruising, drive.boost's cap) held this long (s), then left to ebb. */
  launchBoost: 16,
  launchHold: 1.4,
  /** Lit, and till the chrome city's feature takes it over a few seconds on, a press on it is a push (m/s onto the boost) and a pulse of its light: it's a button from the moment it looks one. */
  push: 8,
  pushFlare: 0.45,
  /** How fast the ring fills what's lit (segments a second), and how long a flare takes to die away (s). */
  fillRate: 7,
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

const SLOTS = 3;
type Flight = { live: boolean; t: number; dur: number; worth: number; landed: boolean; a: number; c: number; y: number; bow: number };

export const spark = {
  /** Charging now: in the green city, riding, before the launch. */
  on: false,
  /** Segments lit, and in the air; the ring's drawn fill (segments, eased up to `lit`). */
  lit: 0,
  pending: 0,
  fill: 0,
  /** 1 as a segment lights, 0 a moment later; the launch's, 1 and longer. */
  flare: 0,
  boom: 0,
  held: 0,
  /** Where each stood in the ride (riding seconds) when the last one left a rider. */
  lastShed: Number.NEGATIVE_INFINITY,
  /** How long after it the next can go (SPARK.gap or gapCaught). */
  wait: 0,
  /** Launched: the ring was full and the bike's been thrown on. It stays so till the next ride. */
  launched: false,
  /** Let the chrome city be placed (components/three/ride.tsx). */
  released: false,
  /** The pod's world place, written by components/three/boost-pod.tsx each frame. */
  pod: new Vector3(),
  /** The rider that's to shed next, on screen (CSS px; r the tap's radius): `live` while it can be caught. `hang` one that's alongside, `left` the seconds it will hold on for. */
  target: { live: false, x: 0, y: 0, r: SPARK.tapRadius, hang: false, left: 0 },
  /** A press on the target (components/ride-button.tsx, or the ghost's): street-riders.tsx takes it next frame. */
  catching: false,
  /** Where it was pressed, for the ripple (CSS px), and when (performance.now). */
  pressed: { x: 0, y: 0, at: -1e9 },
  /** The ghost's tap: seconds into its turn, or -1 not showing. Taught once: `taught`. */
  teach: -1,
  taught: false,
  flights: Array.from({ length: SLOTS }, (): Flight => ({ live: false, t: 0, dur: 1, worth: 1, landed: false, a: 0, c: 0, y: 0, bow: 1 })),
};

/** Whether a rider may shed now: the gap's up and there's room in the ring. */
export const sparkReady = () => spark.on && ride.drive.time - spark.lastShed >= spark.wait && spark.lit + spark.pending < SPARK.segments;

/**
 * A rider sheds a spark worth `worth` segments, from (a metres ahead of the bike, c across, y up); `quick` for one that's been caught. Returns whether it left.
 * (The spark stays where it started, in the bike's frame, and flies from it.)
 */
export function shedSpark(a: number, c: number, y: number, worth: number, quick: boolean) {
  const room = SPARK.segments - spark.lit - spark.pending;
  if (!spark.on || room <= 0) return false;
  for (const f of spark.flights) {
    if (f.live) continue;
    const got = Math.min(room, worth);
    Object.assign(f, { live: true, t: 0, dur: quick ? SPARK.caughtFlight : SPARK.flight, worth: got, landed: false, a, c, y, bow: c >= 0 ? 1 : -1 });
    spark.pending += got;
    spark.lastShed = ride.drive.time;
    spark.wait = quick ? SPARK.gapCaught : SPARK.gap;
    preloadBossSound(SPARK.tick.name);
    return true;
  }
  return false;
}

/** A press on the rider that's to shed: caught if there is one. */
export function catchSpark(x: number, y: number) {
  if (!spark.target.live) return false;
  spark.catching = true;
  spark.taught = true;
  Object.assign(spark.pressed, { x, y, at: performance.now() });
  return true;
}

/** The sparks and the ring each frame, then the launch. `riding`: in the green city on the bike, before the chrome city's placed; `ready`: the chrome city's loaded. */
export function updateSpark(dt: number, riding: boolean, ready: boolean) {
  spark.on = sparksOn && riding && !spark.launched;
  const drive = ride.drive;
  const now = drive.time;
  for (const f of spark.flights) {
    if (!f.live) continue;
    f.t += dt;
    if (!f.landed && f.t >= f.dur) {
      f.landed = true;
      spark.pending -= f.worth;
      spark.lit = Math.min(SPARK.segments, spark.lit + f.worth);
      spark.flare = 1;
      const tick = bossSound(SPARK.tick.name, { level: SPARK.tick.level });
      window.setTimeout(tick, SPARK.tick.cut * 1000);
    }
    // (Its streak runs on into the pod a moment after it's landed.)
    if (f.t >= f.dur * (1 + SPARK.trail)) f.live = false;
  }
  spark.fill = Math.min(spark.lit, spark.fill + SPARK.fillRate * dt);
  spark.flare = Math.max(0, spark.flare - dt / SPARK.flareFor);
  spark.boom = Math.max(0, spark.boom - dt / 1.6);
  if (spark.on) {
    // The ceiling: whatever's happened (a light device with few riders, a tab left hidden), it fills itself, from out ahead.
    if (now >= SPARK.ceiling && spark.lit + spark.pending < SPARK.segments && !spark.flights.some((f) => f.live))
      shedSpark(SPARK.reach, 3.4, 2.6, SPARK.segments - spark.lit, false);
    // Full, the floor passed and the chrome city loaded: the launch, and the city's placed (they're the one event).
    if (spark.lit >= SPARK.segments && spark.fill >= SPARK.segments && now >= SPARK.floor && ready && drive.cruise) {
      spark.launched = true;
      spark.released = true;
      spark.boom = 1;
      spark.held = SPARK.launchHold;
      spark.flare = 1;
      bossSound(SPARK.launch.name, { level: SPARK.launch.level });
    }
  }
  // The launch holds the bike's boost up for a moment (it ebbs away at once otherwise: components/three/ride.tsx), on the channel scrolling nudges, which the music's green layer follows.
  if (spark.held > 0) {
    spark.held -= dt;
    drive.boost = Math.max(drive.boost, SPARK.launchBoost);
  }
  // The ghost's tap, once, on the first rider that hangs alongside long enough: it presses at its own time, and catches.
  const t = spark.target;
  if (spark.on && !spark.taught && spark.teach < 0 && t.live && t.hang && t.left >= SPARK.teachNeeds && ride.mount > 0.95 && drive.cruise) spark.teach = 0;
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

/** A press on the pod once it's lit, in the green city still: a push. */
export function pushSpark() {
  if (!spark.launched) return false;
  ride.drive.boost = Math.min(SPARK.launchBoost, ride.drive.boost + SPARK.push);
  spark.boom = Math.max(spark.boom, SPARK.pushFlare);
  const tick = bossSound(SPARK.tick.name, { level: SPARK.tick.level });
  window.setTimeout(tick, SPARK.tick.cut * 1000);
  return true;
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
    lastShed: Number.NEGATIVE_INFINITY,
    wait: 0,
    launched: false,
    released: false,
    catching: false,
    teach: -1,
  });
  spark.target.live = false;
}
