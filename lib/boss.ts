import type { Object3D } from 'three';
import { bossSound } from './boss-audio';
import { course, groundAt, rollAt } from './course';
import { smoothstep } from './journey';
import { ACCEL, MORPH_AFTER, ride } from './ride';
import { BOSS_PHASES, type BossPhase, loadRing, relayLine, ring, ringAt, ringFrom, shiftLane, spliceRun, unspliceRun, updateLine } from './ring';
import { SECTION_TABLE, sectionLook, sections } from './sections';

// The final boss's state (art/boss/SITE.md), read and written per frame as lib/ride.ts is. The phases are in one table; what each does is registered from its own file
// with definePhase, so nothing here needs editing to fill one in. ride.drive.s is never rewound: a restart re-lays the line under the bike (lib/ring.ts).

export { BOSS_PHASES, type BossPhase };

export type BossView = {
  /** Degrees into the bend, to the rider's left (the altar's always 90 on a circle). */
  look: number;
  /** Vertical degrees. */
  fov: number;
  /** Degrees down from the road's line (negative looks up): RIDER_PITCH. */
  pitch: number;
};

/** The taser's inward view (SITE.md): set boss.look to this and the camera eases to it, keeping on riding; null eases back. */
export const TASER_VIEW: BossView = { look: 90, fov: 76, pitch: -4 };

export type BossFile = 'run' | 'arena';

type PhaseRow = {
  /** Which glbs have to be in before a start link goes there (components/three/boss-scene.tsx). */
  files: BossFile[];
  /** Which of the glbs' groups (blockout.py's names) are shown. */
  groups: string[];
  view: BossView;
  /** How far the pointer can bias the look (degrees). */
  bias: number;
  /** Where a start link puts the rider, and a restart: on the ring, as (arc, s); null, on the run's line (`runAt`, u). */
  place: (() => { arc: string; s: number }) | null;
  runAt?: () => number;
  /** A restart goes here: a phase's own, or null where the spec has none. */
  restart: BossPhase | null;
  /** The boss's lead on the rider at a start or restart (m along his lane): boss.foe. */
  foeAhead: number;
  /** boss.armour at a start or restart. */
  armour: number;
};

const RUN_GROUPS = ['Run', 'RunMoving', 'Armoury'];
const SHELL = ['Altar', 'Dome', 'Wall', 'Piers1', 'Piers2', 'RingL2'];
const WHOLE = [...SHELL, 'Piers3', 'RingL1', 'RingL3', 'Risers', 'Ramps', 'Gantries'];
const on = (arc: string, degrees: number, back = 0) => ({ arc, s: (ring.arcs.get(arc)?.r ?? 0) * ((degrees * Math.PI) / 180) - back });

/** The phases: one row each. Stage one restarts on L3 at the join; stage two at the wreck; stage three at the ruin, the spider 40 m on, its legs back. */
export const PHASE_TABLE: Record<BossPhase, PhaseRow> = {
  run: {
    files: ['run'],
    groups: RUN_GROUPS,
    view: { look: 0, fov: 82, pitch: 8 },
    bias: 0,
    place: null,
    runAt: () => ring.run.s0,
    restart: null,
    foeAhead: 0,
    armour: 1,
  },
  armoury: {
    files: ['run'],
    groups: RUN_GROUPS,
    view: { look: 0, fov: 82, pitch: 6 },
    bias: 0,
    place: null,
    runAt: () => ring.run.marks.s_helix1 + 6,
    restart: null,
    foeAhead: 0,
    armour: 1,
  },
  one: {
    files: ['arena'],
    groups: [...WHOLE, ...RUN_GROUPS],
    view: { look: 42, fov: 90, pitch: 3 },
    bias: 5,
    place: () => ring.data.join,
    restart: 'one',
    foeAhead: 60,
    armour: 1,
  },
  two: {
    files: ['arena'],
    groups: [...WHOLE, 'Wreck'],
    view: { look: 42, fov: 90, pitch: 3 },
    bias: 5,
    place: () => on(ring.data.wreck.stop_arc, (ring.data.wreck.theta * 180) / Math.PI, 40),
    restart: 'two',
    foeAhead: 60,
    armour: 1,
  },
  collapse: {
    files: ['arena'],
    groups: [...WHOLE, 'Wreck'],
    view: { look: 42, fov: 90, pitch: 3 },
    bias: 5,
    place: () => on('L2.in', 200),
    restart: 'three',
    foeAhead: 40,
    armour: 0,
  },
  three: {
    files: ['arena'],
    groups: [...SHELL, 'Ruin', 'Wreck'],
    view: { look: 4, fov: 82, pitch: 6 },
    bias: 0,
    place: () => on('L2.in', 200),
    restart: 'three',
    foeAhead: 40,
    armour: 0,
  },
  ending: {
    files: ['arena'],
    groups: [...SHELL, 'Ruin', 'Wreck'],
    view: { look: 0, fov: 82, pitch: 3 },
    bias: 0,
    place: () => ({ arc: ring.data.wreck.stop_arc, s: ring.data.wreck.stop_s - 200 }),
    restart: null,
    foeAhead: 0,
    armour: 0,
  },
};

/** The state, read and written per frame. */
export const boss = {
  /** Null till the press that rides on from the plaza (or a start link). */
  phase: null as BossPhase | null,
  /** Seconds in this phase. */
  t: 0,
  /** The shared armour bar, 1 full to 0 gone. */
  armour: 1,
  /** The boss's place on the graph, and his speed (his AI's to run; a restart puts him row.foeAhead on the rider). */
  foe: { arc: 'L3.out', s: 0, speed: 0 },
  /** The rider's place on the graph, null on the run (each frame, from lib/ring.ts ringAt). */
  me: null as ReturnType<typeof ringAt>,
  /** How far along the core's road the ride is (ride.drive.s less the leg's `at`), each frame. The run's events and marks are in these. */
  u: 0,
  /** The ride brakes to a halt here (u), as at a door, until it's infinity again: the armoury's stop, the ending's. */
  stop: Number.POSITIVE_INFINITY,
  /** Overrides the section's cruising speed (m/s): the spider's 24 while the circles are up, the copy's. */
  cruise: null as number | null,
  /** Overrides the phase's view: set it and the camera eases to it, at `lookRate` (per second), e.g. TASER_VIEW. Null eases back. */
  look: null as BossView | null,
  lookRate: 2.2,
  /** The view now, eased (read by components/three/journey-camera.tsx, the bike by its `slide`). `w`: how far it's taken over the camera, 0 to 1. Degrees, but for `slide`, radians. */
  view: { w: 0, look: 0, fov: 82, pitch: 8, slide: 0 },
  /** Arena's shown before phase `one`: set it as the exit shutter blows, if that's before the phase changes (the phase changes by itself at the shutter). */
  arenaShown: false,
  /** Seconds since the alarm, -1 before it; whether it's set off. */
  alarm: -1,
  going: false,
  /** How far the light's gone to the run's red, then the ring's blue (lib/look.ts), 0 to 1. */
  red: 0,
  cold: 0,
  /** 0 to 1: the run's gates ask for the air to clear (less blur, the red thinned, a longer sight) for the second or two a gate's in play (components/three/boss-run.tsx). */
  crisp: 0,
  /** 0 to 1: the light goes for a beat (a door passing over the rider, the slam behind), dimming what's lit by the scene's lights (components/three/boss-run.tsx). */
  shade: 0,
  /** The press that rides on's been made: it goes once the road's in. */
  asked: false,
};

/** The glbs as they stand (components/three/boss-scene.tsx): each file's ready to be shown, each group by blockout.py's name (Run, RingL1, Ruin and so on). */
export const bossScene = {
  ready: { run: false, arena: false } as Record<BossFile, boolean>,
  groups: new Map<string, Object3D>(),
  /** A group shown or hidden over the phase's row, until the phase changes: the collapse's Ruin. */
  shown: new Map<string, boolean>(),
};
export const bossGroup = (name: string) => bossScene.groups.get(name);
export const showGroup = (name: string, shown: boolean) => bossScene.shown.set(name, shown);

// --- What each phase does: registered from its own file. ---------------------------------------------------------------------------------------------------------

export type EnterWhy = 'start' | 'advance' | 'restart';
export type PhaseHooks = {
  /** As it begins: a start link, moving on, or a restart. `from` the phase before. By then the rider's where the row puts it (restart, start), the groups and armour set. */
  enter?: (why: EnterWhy, from: BossPhase | null) => void;
  /** Each frame in it. dt as ride.tsx's; u, boss.u. */
  update?: (dt: number, u: number) => void;
  /** As it ends. */
  exit?: (to: BossPhase | null) => void;
};
const hooks = new Map<BossPhase, Map<string, PhaseHooks>>(BOSS_PHASES.map((p) => [p, new Map()]));

/**
 * What a phase does, from its own file (`owner` a name for it: defining it again, a hot reload, replaces it). Any number of owners per phase. Those files are imported by
 * components/three/boss-scene.tsx, whose group is where what they draw goes.
 */
export function definePhase(phase: BossPhase, owner: string, what: PhaseHooks) {
  hooks.get(phase)?.set(owner, what);
}

/** Goes to a phase: exit hooks, the groups as its row has them, enter hooks. Doesn't move the rider. */
export function setPhase(next: BossPhase | null, why: EnterWhy = 'advance') {
  const from = boss.phase;
  if (from) for (const h of hooks.get(from)?.values() ?? []) h.exit?.(next);
  boss.phase = next;
  boss.t = 0;
  // (Overrides last their phase: enter sets its own.)
  bossScene.shown.clear();
  Object.assign(boss, { stop: Number.POSITIVE_INFINITY, cruise: null, look: null, lookRate: 2.2 });
  ride.featureOverride = null;
  ride.boostPress = null;
  if (!next) return;
  if (why !== 'advance') {
    const row = PHASE_TABLE[next];
    boss.armour = row.armour;
    if (boss.me && row.foeAhead) {
      boss.foe.arc = boss.me.arc;
      boss.foe.s = boss.me.s + row.foeAhead;
      boss.foe.speed = 0;
    }
  }
  for (const h of hooks.get(next)?.values() ?? []) h.enter?.(why, from);
}

/** Lost: back to the start of this phase, as its row says. Nothing's rewound: the line's re-laid under the bike. False if it has no restart. */
export function restartPhase() {
  const to = boss.phase && PHASE_TABLE[boss.phase].restart;
  if (!to) return false;
  placeRider(to);
  // (No easing back: it's a cut.)
  Object.assign(boss.view, PHASE_TABLE[to].view);
  setSlide();
  setPhase(to, 'restart');
  return true;
}

/** Puts the rider on a phase's place, at speed, on the road where it now is. */
function placeRider(phase: BossPhase) {
  const place = PHASE_TABLE[phase].place?.();
  const leg = course.legs[4];
  const d = ride.drive;
  if (place) relayLine(d.s - leg.at, place.arc, place.s);
  boss.me = ringAt(d.s - leg.at);
  const y = groundAt(d.s);
  Object.assign(d, { y, vy: 0, air: false, pitch: 0, roll: rollAt(d.s), rattle: 0, land: 0 });
}

// --- The plaza: the press that rides on, the alarm, the kick. ------------------------------------------------------------------------------------------------------

/** From the press that rides on to the bike setting off (s): the alarm's beat. */
const ALARM_BEAT = 1.4;
/** How quickly the light goes red (s). */
const ALARM_RED = 0.4;

/** The press that rides on, from the core's plaza (components/three/ride.tsx). */
export function askToRideOn() {
  boss.asked = true;
  loadRing();
}

let klaxon: (() => void) | null = null;
function beginAlarm() {
  const leg = course.legs[4];
  const tr = ride.transition;
  spliceRun(leg);
  // (All at once, as riding on from any plaza is: under the alarm's first flash.)
  Object.assign(tr, { arrived: false, arrive: 0, held: 0, map: 0 });
  ride.drive.cruise = false;
  boss.alarm = 0;
  boss.going = false;
  boss.asked = false;
  boss.me = null;
  setPhase('run', 'advance');
  klaxon = bossSound('alarm-klaxon-loop', { loop: true, level: 0.55 });
}

/** What the alarm's kick has it doing `d` m on from the plaza, so that it's the table's `kerb` at the leap whatever it was doing. */
function kicked(d: number) {
  const lip = ring.run.air[0][0] - ring.run.s0;
  const kerb = SECTION_TABLE.run.kerb;
  const kick = Math.max(0, kerb * kerb - 2 * ACCEL * lip);
  return Math.sqrt(kick + 2 * ACCEL * Math.max(0, d));
}

function updateRun(dt: number, u: number) {
  const d = ride.drive;
  if (boss.alarm >= 0) boss.alarm += dt;
  if (!boss.going && boss.alarm >= ALARM_BEAT && bossScene.ready.run) {
    boss.going = true;
    d.cruise = true;
  }
  // Held up to the leap's speed: ACCEL alone only gives 21 m/s by the kerb.
  if (boss.going && d.cruise && u < ring.run.air[0][0]) d.speed = Math.max(d.speed, kicked(u - ring.run.s0));
  // (The arena's the big one: the exit shutter stays shut for it.)
  sections.boss.hold = !bossScene.ready.arena && u < ring.run.marks.s_exit ? ring.run.marks.s_exit - 14 : Number.POSITIVE_INFINITY;
}

// --- Each frame ------------------------------------------------------------------------------------------------------------------------------------------------------

const mixed = (a: number, b: number, t: number) => a + (b - a) * t;

/** The view the phase wants now, or the override: on phase one it only comes in over the end of the throat and the ring's first metres. */
function updateView(dt: number, u: number, phase: BossPhase) {
  const row = PHASE_TABLE[phase];
  const v = boss.view;
  let { look, fov, pitch } = boss.look ?? row.view;
  if (!boss.look && phase === 'one') {
    const before = PHASE_TABLE.armoury.view;
    const into = smoothstep(ring.run.marks.s_wall - 30, ring.run.marks.s_wall + 60, u);
    look = mixed(before.look, look, into);
    fov = mixed(before.fov, fov, into);
    pitch = mixed(before.pitch, pitch, into);
  }
  // (Pointer's side of the screen, a little.)
  if (!boss.look && row.bias && ride.pointer && typeof window !== 'undefined') look += ((ride.pointer.x / window.innerWidth) * 2 - 1) * -row.bias;
  // (Over the ring's first seconds, and an override's own rate.)
  const k = 1 - Math.exp(-dt * (boss.look ? boss.lookRate : 1.4));
  v.look += (look - v.look) * k;
  v.fov += (fov - v.fov) * k;
  v.pitch += (pitch - v.pitch) * k;
  setSlide();
  v.w = sectionLook(u);
}

/** The bike's body takes 62% of the look as a slide, so the dash stays in the shot; not the taser's look across the pit, when it's riding straight. */
function setSlide() {
  const v = boss.view;
  const share = Math.min(v.look, 42) * 0.62 * (1 - smoothstep(42, 60, v.look));
  v.slide = (Math.max(0, share) * Math.PI) / 180;
}

/** The wreck stands on L2's outer lane from stage one's end on: a rider on that lane goes across before it, whichever phase it's in. */
export function roundWreck(u: number) {
  const w = ring.data.wreck;
  const me = boss.me;
  if (me?.arc !== w.arc) return;
  const r = ring.arcs.get(w.arc)?.r ?? 0;
  const ahead = (((w.theta - me.theta) % (2 * Math.PI)) + 2 * Math.PI) % (2 * Math.PI);
  const m = ahead * r;
  if (m > 18 && m < 190) shiftLane(w.stop_arc, u, Math.max(12, Math.min(80, m - 30)));
}

/** Every frame, from components/three/ride.tsx. */
export function updateBoss(dt: number) {
  const leg = course.legs[4];
  if (boss.asked && !boss.phase && ring.ready && ride.zone === 4 && leg.placed) beginAlarm();
  const phase = boss.phase;
  if (!phase) return;
  const u = ride.drive.s - leg.at;
  boss.u = u;
  boss.t += dt;
  updateLine(u);
  boss.me = ringAt(u);
  // The red comes with the alarm; the blue over the throat and the ring's first metres.
  boss.red = Math.min(1, boss.alarm >= 0 ? boss.alarm / ALARM_RED : 1);
  boss.cold = smoothstep(ring.run.marks.s_exit, ring.run.marks.s_wall + 60, u);
  if (phase === 'run' || phase === 'armoury') updateRun(dt, u);
  else sections.boss.hold = Number.POSITIVE_INFINITY;
  // (Out of the alarm's reach by the armoury's door.)
  if (klaxon && u > ring.run.marks.s_exit) {
    klaxon();
    klaxon = null;
  }
  // By itself, in order, where the road says.
  if (phase === 'run' && u >= ring.run.marks.s_door) setPhase('armoury');
  if (phase === 'armoury' && u >= ring.run.marks.s_exit - 8) setPhase('one');
  const now = boss.phase as BossPhase;
  updateView(dt, u, now);
  for (const h of hooks.get(now)?.values() ?? []) h.update?.(dt, u);
  if (boss.phase === 'collapse' || boss.phase === 'three') roundWreck(u);
}

/** A start link: the rider straight on to the phase's place, riding. The road's data's in, its files are (components/three/boss-scene.tsx); `run` starts at the plaza, as the press does. */
export function startBossAt(phase: BossPhase) {
  const leg = course.legs[4];
  const d = ride.drive;
  spliceRun(leg);
  const row = PHASE_TABLE[phase];
  // (On the ring, a little past the run's end: the line's re-laid from behind the rider.)
  const u = row.place ? ringFrom() + 40 : (row.runAt as () => number)();
  Object.assign(ride.transition, { placed: true, at: leg.at, t: 1, clear: 1, arrived: false, arrive: 0, held: 0, map: 0 });
  Object.assign(ride.morph, { from: 4, to: 4, at: 1 });
  const riding = phase !== 'run';
  Object.assign(d, { s: leg.at + u, speed: riding ? SECTION_TABLE[row.place ? 'ring' : 'run'].cruise : 0, cruise: riding, time: MORPH_AFTER });
  boss.alarm = phase === 'run' ? 0 : 99;
  boss.going = riding;
  if (phase === 'run') klaxon = bossSound('alarm-klaxon-loop', { loop: true, level: 0.55 });
  placeRider(phase);
  boss.red = 1;
  boss.cold = smoothstep(ring.run.marks.s_exit, ring.run.marks.s_wall + 60, u);
  d.section = sectionLook(u);
  // (No easing in: it starts there.)
  Object.assign(boss.view, row.view, { w: sectionLook(u) });
  setSlide();
  setPhase(phase, 'start');
}

/** Getting off: all of it, the core's road its own again. */
export function resetBoss() {
  if (!boss.phase && !boss.asked) return;
  setPhase(null);
  klaxon?.();
  klaxon = null;
  unspliceRun(course.legs[4]);
  Object.assign(boss, {
    armour: 1,
    me: null,
    u: 0,
    stop: Number.POSITIVE_INFINITY,
    cruise: null,
    look: null,
    arenaShown: false,
    alarm: -1,
    going: false,
    red: 0,
    cold: 0,
    asked: false,
  });
  Object.assign(boss.view, { w: 0, look: 0, slide: 0 });
}
