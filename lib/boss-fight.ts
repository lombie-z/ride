import { Vector3 } from 'three';
import { lesson } from '@/components/ghost-pointer';
import { type BossPhase, type BossView, boss, definePhase, restartPhase, roundWreck as riderRoundWreck, setPhase, showGroup, TASER_VIEW } from './boss';
import { bossSound, preloadBossSound } from './boss-audio';
import { bossCue } from './boss-cue';
import { bossHands } from './boss-hands';
import { endMetalRound, metal, metalSettled, resetMetal, startMetal, strikeShield, updateMetal } from './boss-metal';
import type { DoorLook } from './doors';
import { closeMemory, memory, type Round, type Rule, startMemory } from './memory';
import { pressRhythm, rhythm, TRIAD } from './rhythm';
import { boostHere, ride } from './ride';
import { type Arc, arcAt, chooseRamp, nextSplit, rampChosen, ring, type Split, thetaGap, thetaOf, walkArc } from './ring';
import { endTrace, startTrace, TRACE, trace } from './trace';

// Stages one and two of the boss (art/boss/SITE.md "Fight"): him on the road's graph, and what the rider does about it. No three here but a vector: components/three/boss-fight.tsx draws what
// `fight` says and empties its events, components/boss-hud.ts its bar and marks. Everything worth tuning is in STAGES.
//
// The loop: he runs ahead by a band. Keeping the pointer on the lock-on point (lib/trace.ts) builds speed up to `chase`, and closes on him; the forks choose a level. Inside `fire`, the same level,
// the rhythm game (lib/rhythm.ts) starts by itself and each hit's a flame and takes armour; he then breaks away. At the armour's marks he goes down to L1 and out on a gantry to the altar, and
// wherever the rider is the view turns in for a memory lock (lib/memory.ts), whose win is the taser across the pit. Left alone too long, he drops back and hunts: arcs from behind, telegraphed,
// out of reach of a held lock, and his ram at the end. Those take the hull; none left, the phase restarts under a cover. Stage one's last armour falls only at the wreck.
//
// Stage two's another game: no chase and no forks. The rider's towed behind him, wherever he goes (`tow`). The liquid metal comes (lib/boss-metal.ts, `metal`), and what the taser doesn't stop
// becomes his shield; then three shots (111 to 333, `fire`), which break the shield and, once it's off, hit him hard. Once, part way, he goes to the altar.

type StageId = 'one' | 'two';
type Mode = 'intro' | 'chase' | 'tow' | 'metal' | 'fire' | 'taser' | 'strike' | 'crash';
type FoeState =
  | 'wait'
  | 'flee'
  | 'break'
  | 'hunt'
  | 'sweep'
  | 'altarRun'
  | 'pivotIn'
  | 'gantryIn'
  | 'altar'
  | 'pivotBack'
  | 'gantryOut'
  | 'pivotOut'
  | 'lastRun'
  | 'gone';

type Plain = Omit<Round, 'remember' | 'lit' | 'gap' | 'steps' | 'stepTime' | 'telegraph' | 'press'>;
const CALM: Plain = { pairs: 1, ring: false, scatter: false, moves: false, hues: false };
const round = (
  remember: number,
  lit: number,
  gap: number,
  steps: number,
  stepTime: number,
  telegraph: number,
  press: number,
  more: Partial<Plain> = {}
): Round => ({
  ...CALM,
  remember,
  lit,
  gap,
  steps,
  stepTime,
  telegraph,
  press,
  ...more,
});

/** How each stage plays, in one table. Speeds in m/s, gaps in m along the rider's line ahead of the rider, armour 0 to 1, times in s. */
export const STAGES = {
  one: {
    /** The rider's cruise; what a held lock takes it to (the road's `chase`). */
    cruise: 44,
    /** His pace, on the rider's line whatever lane he's on: he's as far ahead a second later on any level (road.json's `shrine`). */
    pace: 46,
    /** On a ramp. */
    ramp: 38,
    /** Past `band[1]` he eases off for the rider to come up; never let closer than `fire[0]`. */
    band: [60, 105],
    /** Fire's range along the line; where he holds himself while it's going. */
    fire: [20, 46],
    hold: 32,
    /** After a fire run: how much faster he breaks away, and how far. */
    breakBy: 22,
    breakTo: 85,
    /** Chance of staying on his level at a split. */
    stay: 0.72,
    /** Armour a hit takes: on the beat, near it. */
    perfect: 0.032,
    good: 0.022,
    /** Armour the taser takes; at which armour he goes to the altar. */
    taser: 0.2,
    altar: [0.74, 0.36],
    /** At or below this he makes his last run (stage one: to the wreck). */
    last: 0.1,
    /** Seconds without a fight before he comes for the rider. */
    huntAfter: 17,
    /** The memory lock, per trip to the altar. */
    rounds: [
      [round(3, 0.6, 0.2, 0, 0, 0, 10), round(3, 0.55, 0.18, 1, 0.9, 0.45, 9, { moves: true })],
      [round(3, 0.55, 0.18, 1, 0.9, 0.42, 9, { moves: true }), round(4, 0.5, 0.16, 1, 0.85, 0.36, 9, { moves: true })],
    ],
    rules: ['c'] as Rule[],
  },
  // (Stage two never reads `pace`, `ramp`, `band[1]`, `fire[0]`, `breakBy`, `breakTo`, `last` or `huntAfter`: they're there for the shared code's type.)
  two: {
    cruise: 44,
    pace: 58,
    ramp: 54,
    band: [48, 96],
    fire: [10, 42],
    hold: 8,
    /** The view while he's towed: narrower than the ride's, so he's a size worth looking at. */
    fov: 56,
    breakBy: 70,
    breakTo: 78,
    stay: 0.5,
    perfect: 0.1,
    good: 0.07,
    taser: 0.26,
    altar: [0.55],
    last: 0,
    huntAfter: 15,
    rounds: [
      [round(3, 0.5, 0.16, 1, 0.8, 0.34, 9, { hues: true, moves: true }), round(4, 0.48, 0.15, 1, 0.8, 0.3, 8, { hues: true, moves: true })],
      [round(4, 0.46, 0.14, 2, 0.72, 0.26, 8, { hues: true, moves: true }), round(4, 0.44, 0.14, 2, 0.7, 0.26, 9, { hues: true, moves: true, pairs: 2 })],
    ],
    rules: ['c', 'a'] as Rule[],
  },
};

/**
 * Stage two's shots: what one does through the shield, the shield's falling off him; a miss (he answers it), and a shield that came up over this much (so does he, for `answer`).
 * (A shot through the shield took 0.012, a miss 0.07 and his answer 0.14: a round of a whole shield and one shot missed, a phone's usual, took a fiftieth of his armour and a fifth
 * of the hull, and the stage ran seven minutes to a death at his last tenth.)
 */
const SHOTS = { shielded: 0.028, falls: 0.09, miss: 0.05, answer: 0.1, fullAt: 0.6, lead: 0.45, answerAfter: 0.5 };
/** Where a restart picks the stage up: his armour and trips as he left the altar, struck, if he's been (a death after it isn't the whole stage again). */
let kept: { stage: StageId; armour: number; trips: number } | null = null;

/** What takes the hull, and how it comes back. Strikes per hunt: he stops after this many. */
const HULL = { arc: 0.14, ram: 0.2, lock: 0.1, regen: 0.006, regenAfter: 8, strikes: 2, range: 72, charge: 1.05, between: 1.3 };

/** The memory lock's dress: the arc's cold white and blue, the rings closing. */
const TASER_LOOK: DoorLook = {
  ink: '#c8dcff',
  frame: '#a8c0f0',
  lit: '#eef4ff',
  dark: '#16264a',
  spark: '#ffffff',
  wash: 'rgba(4, 10, 30, 0.26)',
  lock: 'rings',
};
/** Which of components/trace-looks and components/rhythm-looks: the ones saved for him. */
// (Stage two keeps the mercury look: the metal's edge on the glass is drawn in it, through `trace.look`.)
const MERCURY = 0;
const LOCK_ON = 1;
const BRAND = 4;
const SILVER_BRAND = 5;
/** The view while firing: a little nearer him than the ride's. */
const FIRE_VIEW: BossView = { look: 34, fov: 84, pitch: 1 };

export type Branch = { ramp: string | null; level: number; word: string; toHim: boolean };
type Fork = {
  id: string;
  dist: number;
  show: number;
  decide: number;
  level: number;
  branches: Branch[];
  pick: number;
  taken: boolean;
  from: number;
  teach: boolean;
};

export type FightEvent =
  | { type: 'panels'; tier: number }
  | { type: 'halo' }
  | { type: 'hit'; kind: 'perfect' | 'good' }
  | { type: 'bolt' }
  | { type: 'crash' }
  | { type: 'copy' }
  | { type: 'dash' }
  | { type: 'shield'; bare: boolean }
  | { type: 'broke' }
  | { type: 'reset' };

/** The state, read by what draws it. */
export const fight = {
  stage: null as StageId | null,
  mode: 'intro' as Mode,
  modeT: 0,
  /** Your hull, 1 to 0; a flash of how recently it was hit. */
  hull: 1,
  hurt: 0,
  /** Armour shown behind the bar as it falls. */
  shownArmour: 1,
  foe: 'wait' as FoeState,
  foeT: 0,
  /** Where he's drawn, in the core's frame, three's axes; his turn, nose, roll; how far he's rolled (m, the wheels). */
  pos: new Vector3(),
  yaw: 0,
  pitch: 0,
  roll: 0,
  rolled: 0,
  /** Where the rider's visor's turned, 0 ahead of him, 1 round at you. */
  look: 0,
  /** He's shown, and which: the shrine, the copy. */
  shown: false,
  copy: false,
  /** How far ahead he is on the rider's line (m; negative, behind); straight-line (m); he's in fire's range. */
  gap: 0,
  dist: 0,
  inRange: false,
  level: 3,
  fork: null as Fork | null,
  /** The flame's on (1, dying away), the taser's bolt (s left), his own (s left) and how charged it is (0 to 1). */
  flame: 0,
  bolt: 0,
  foeBolt: 0,
  charge: 0,
  /** How covered the view is (restart's cut), and whether it's on the way out. */
  cover: 0,
  covering: false,
  /** A flash over the view: 1 dying away, cold or red. */
  flash: 0,
  flashRed: false,
  /** How many fire hits this run, for the eye. */
  landed: 0,
  /** The pointer: CSS px; whether there is one to follow now (a mouse that's moved, a finger down, the keys). */
  pointer: { x: 0, y: 0, live: false, touch: false, keys: false, down: false, space: false },
  /** A word on the view for a moment (the HUD's). */
  say: '',
  /** He's a level up from the rider (1) or down (-1). */
  above: 0,
  sayT: 0,
  events: [] as FightEvent[],
  /** The foes' files are in: he isn't let off till then. */
  modelsReady: false,
};

const TAU = 2 * Math.PI;
const mod = (a: number, b: number) => ((a % b) + b) % b;
const clamp = (v: number, a: number, b: number) => Math.min(b, Math.max(a, v));
const ease = (t: number) => {
  const k = clamp(t, 0, 1);
  return k * k * (3 - 2 * k);
};
const arcOf = (id: string) => ring.arcs.get(id) as Arc;
const tune = () => STAGES[fight.stage ?? 'one'];

// --- Sound ------------------------------------------------------------------------------------------------------------------------------------------------------

const SOUNDS = [
  'shrine-tracks-engine-loop',
  'choir-pad-loop',
  'choir-hum-loop',
  'arc-tesla-loop',
  'flame-roar-loop',
  'flame-burst-1',
  'flame-burst-2',
  'flame-burst-3',
  'hydraulic-hiss-1',
  'hydraulic-hiss-2',
  'arc-strike',
  'arc-ladder',
  'arc-crack',
  'taser-zap',
  'taser-crackle-1',
  'taser-crackle-2',
  'armour-break-1',
  'armour-break-2',
  'armour-break-3',
  'ram-impact-1',
  'ram-impact-2',
  'collapse-burst',
  'floor-trap-2',
];
const some = (...names: string[]) => names[Math.floor(Math.random() * names.length)];
type Loop = ReturnType<typeof bossSound>;
const loops = { engine: null as Loop | null, choir: null as Loop | null, arcs: null as Loop | null, flame: null as Loop | null };

function startLoops() {
  loops.engine ??= bossSound(fight.copy ? 'arc-tesla-loop' : 'shrine-tracks-engine-loop', { loop: true, level: 0.3 });
  loops.choir ??= bossSound(fight.copy ? 'choir-hum-loop' : 'choir-pad-loop', { loop: true, level: 0.34 });
  loops.arcs ??= bossSound('arc-tesla-loop', { loop: true, level: 0 });
}
function stopLoops() {
  for (const k of ['engine', 'choir', 'arcs', 'flame'] as const) {
    loops[k]?.();
    loops[k] = null;
  }
}

// --- Him on the graph -------------------------------------------------------------------------------------------------------------------------------------------

/** His way across a change that isn't on the graph (lanes, off a deck): polar, theta going on as it does, from what he was to what he's bound for. */
const blend = { t: 1, dur: 1, r: 0, z: 0, roll: 0 };
const here = { r: 0, z: 0, theta: 0, roll: 0, slope: 0, heading: 0 };
const foePlan = {
  /** The ramp he'll take when he crosses its start. */
  ramp: undefined as string | undefined,
  /** Splits he's made up his mind about, till they're well behind him. */
  decided: new Set<string>(),
  /** Turned this far off the arc's heading (radians): the pivots. */
  turn: 0,
  turnFrom: 0,
  turnTo: 0,
  /** The altar trips made, the strikes this hunt, how long he's been apart from the rider's level, how long since a fight. */
  trips: 0,
  strikes: 0,
  apart: 0,
  quiet: 0,
  /** Till the next arc may charge, and whether his ram's been spent. */
  strikeIn: 0,
  behind: false,
  /** When the taser's done with him, he goes (s). */
  altarHold: 0,
  waited: 0,
  /** Stage two's rounds of metal so far. */
  rounds: 0,
};

function setLane(id: string, dur = 1.4) {
  const f = boss.foe;
  const theta = thetaOf(f.arc, f.s);
  const to = arcOf(id);
  Object.assign(blend, { t: 0, dur, r: here.r, z: here.z, roll: here.roll });
  f.arc = id;
  f.s = theta * to.r;
}

const otherLane = (id: string) => (id.endsWith('.in') ? id.replace('.in', '.out') : id.replace('.out', '.in'));

/** The next split on his level, when it's time to think about it: stays, or takes a ramp, going across to its lane first. */
function planRamp(goal: number | null) {
  const f = boss.foe;
  const arc = arcOf(f.arc);
  if (arc.kind !== 'lane') return;
  const th = thetaOf(arc, f.s);
  for (const sp of ring.splits) {
    if (sp.level !== arc.level) continue;
    const ahead = mod(sp.theta - th, TAU) * arc.r;
    if (ahead > 320) foePlan.decided.delete(sp.id);
    if (foePlan.ramp || ahead < 70 || ahead > 250 || foePlan.decided.has(sp.id)) continue;
    // (While the rider's firing he stays for it, unless he's on his way somewhere.)
    if (fight.mode === 'fire' && goal === null) continue;
    if (fight.stage === 'two' && fight.mode === 'fire') continue;
    foePlan.decided.add(sp.id);
    const options = sp.options.map((o) => ({ o, level: arcOf(o.to).level }));
    let take: (typeof options)[number] | undefined;
    if (goal !== null) take = options.find((x) => (goal > arc.level ? x.level > arc.level : x.level < arc.level) && goal !== arc.level);
    else if (Math.random() > tune().stay) take = options[Math.floor(Math.random() * options.length)];
    if (!take) continue;
    // (Towed: the rider goes where he goes, or he doesn't go. Off on his own only to the altar, or back to the rider.)
    if (fight.stage === 'two' && boss.me?.level === arc.level && !towOn(take.o.ramp)) continue;
    foePlan.ramp = take.o.ramp;
    if (take.o.lane !== f.arc) setLane(take.o.lane);
  }
}

/** The rider on to the ramp he's taken, unless the wreck's in the way first. */
function towOn(rampId: string) {
  const me = boss.me;
  if (!me) return false;
  const w = ring.data.wreck;
  // (A ramp off the wreck's lane, past the wreck, would take the rider through it.)
  const option = ring.splits.flatMap((sp) => sp.options).find((o) => o.ramp === rampId);
  if (me.arc === w.arc || (option?.lane === w.arc && mod(w.theta - me.theta, TAU) < mod(option.s / arcOf(option.lane).r - me.theta, TAU))) return false;
  return chooseRamp(rampId, lastU);
}
let lastU = 0;

/** Where stage two's shots stand: on the rim of his shield, or where it would be. */
function roundHim() {
  const at = metal.at;
  // (Out of sight, off to the altar say: what's left of the run stays where it was burnt, not up where a sigil would be.)
  if (!at.on) return shotsAt;
  const high = Math.max(44, at.bottom - at.top);
  shotsAt = { x: at.x, y: (at.top + at.bottom) / 2, r: high * 0.95 + Math.min(window.innerWidth, window.innerHeight) * 0.05 };
  return shotsAt;
}
let shotsAt: { x: number; y: number; r: number } | null = null;

/** The gantry he's making for on L1's inner lane, and how far off it is. */
function nextGantry(th: number) {
  let best = '';
  let dist = Number.POSITIVE_INFINITY;
  const inner = arcOf('L1.in');
  for (const id of ['gantry.E', 'gantry.N', 'gantry.W', 'gantry.S']) {
    const d = mod(arcOf(id).theta - th, TAU) * inner.r;
    if (d >= 34 && d < dist) {
      dist = d;
      best = id;
    }
  }
  return { id: best, dist };
}
let gantry = { id: '', dist: 0 };

function setFoe(state: FoeState) {
  fight.foe = state;
  fight.foeT = 0;
}

/** Stage two's way: he's there in a burst of arc, and back on the rider's road the same way: no waiting about in between. */
function dashToAltar() {
  const me = boss.me as NonNullable<typeof boss.me>;
  let best = 'gantry.E';
  let near = Number.POSITIVE_INFINITY;
  for (const id of ['gantry.E', 'gantry.N', 'gantry.W', 'gantry.S']) {
    const d = Math.abs(thetaGap(me.theta, arcOf(id).theta));
    if (d < near) {
      near = d;
      best = id;
    }
  }
  fight.events.push({ type: 'dash' });
  const f = boss.foe;
  Object.assign(f, { arc: best, s: arcOf(best).length - 0.5, speed: 0 });
  foePlan.ramp = undefined;
  foePlan.decided.clear();
  blend.t = 1;
  setFoe('altar');
}

function dashBack() {
  const me = boss.me;
  const mine = me && arcOf(me.arc);
  // (Not on to a ramp: once the rider's off it.)
  if (mine?.kind !== 'lane' && fight.foe === 'flee') return;
  apartFor = 0;
  // Straight ahead of the rider, on its lane; unless the wreck's on that one, coming up.
  let lane = mine?.kind === 'lane' ? mine.id : `L${me?.level || 2}.in`;
  const w = ring.data.wreck;
  if (lane === w.arc && mod(w.theta - (me?.theta ?? 0), TAU) * arcOf(lane).r < 190) lane = w.stop_arc;
  const to = arcOf(lane);
  const f = boss.foe;
  Object.assign(f, { arc: lane, s: ((me?.theta ?? 0) + 34 / to.r) * to.r, speed: ride.drive.speed });
  foePlan.turn = 0;
  blend.t = 1;
  setFoe('flee');
  pose();
  fight.events.push({ type: 'dash' });
}

function goToAltar() {
  foePlan.ramp = undefined;
  foePlan.decided.clear();
  gantry = { id: '', dist: 0 };
  setFoe('altarRun');
  say('HE GOES TO THE ALTAR');
}

/** A word on the HUD for a moment. */
function say(words: string) {
  fight.say = words;
  fight.sayT = 2.4;
}

/** How fast he wants to go now, and how quickly he gets there. */
function speedWanted(rFoe: number, rMe: number): [number, number] {
  const T = tune();
  const f = boss.foe;
  const k = clamp(rFoe / Math.max(rMe, 1), 0.55, 1.8);
  const pace = T.pace * k;
  const match = ride.drive.speed * k;
  const gap = fight.gap;
  const onRamp = arcOf(f.arc).kind === 'ramp';
  const wait = () => {
    // (Too far round to wait for: he comes round behind the rider instead.)
    if (gap > 430) return pace + 40;
    if (gap > T.band[1]) return pace * (0.95 - 0.55 * ease((gap - T.band[1]) / 160));
    if (gap < T.fire[0] - 2) return match + (T.fire[0] - gap) * 1.6;
    return onRamp ? T.ramp * k : pace;
  };
  // Stage two: he keeps just ahead of the rider, whatever it does, as long as he isn't busy.
  if (fight.stage === 'two' && (fight.foe === 'flee' || (fight.foe === 'altarRun' && arcOf(f.arc).level !== 1)))
    return [clamp(match + (T.hold - gap) * 0.9, 12, 110), 3];
  switch (fight.foe) {
    case 'gone':
      return [fight.copy ? 4 : 0, 6];
    case 'wait':
      // (Till he's in, or the throat's done with: he's there, ahead, as far as he was put.)
      return [boss.me ? clamp(match + (T.band[0] - gap) * 0.5, 0, 90) : 0, 4];
    case 'pivotIn':
    case 'altar':
    case 'pivotBack':
    case 'pivotOut':
      return [0, 6];
    case 'gantryIn':
    case 'gantryOut':
      return [T.pace * 0.62, 2];
    case 'break':
      return [pace + T.breakBy, 2.2];
    case 'sweep':
      return [Math.max(match + 30, 88), 2.6];
    case 'hunt': {
      // (Comes up from behind and rams: no faster than this, so a held lock gets away from him.)
      const target = -40 + 30 * ease(fight.foeT / 7);
      return [clamp(match + (target - gap) * 1.1, 14, (T.pace + 10) * k), 3];
    }
    case 'altarRun':
    case 'lastRun': {
      if (fight.mode === 'fire') return [clamp(match + (T.hold - gap) * 0.9, 12, 110), 3];
      // (To the altar he's in a hurry, and doesn't wait; his last run's the rider's to chase, so he stays in reach.)
      const urgent = fight.foe === 'lastRun' ? 8 : 26;
      // (Pulling away over the last of it, so there's room to see it happen.)
      if (fight.foe === 'lastRun' && f.arc === 'L2.out' && boss.me?.level === 2 && mod(ring.data.wreck.theta - thetaOf(f.arc, f.s), TAU) * arcOf(f.arc).r < 220)
        return [match + 26, 2.5];
      if (gap < 24) return [match + 12, 3];
      if (fight.foe === 'lastRun' && gap > 130 && gap < 430) return [pace * 0.7, 2];
      // (Slowing for the gantry he'll pivot on.)
      if (fight.foe === 'altarRun' && f.arc === 'L1.in' && gantry.id) return [Math.min(pace + urgent, Math.sqrt(2 * 22 * Math.max(0, gantry.dist)) + 3), 6];
      return [(onRamp ? T.ramp * k : pace) + urgent, 2];
    }
    default:
      if (fight.mode === 'fire') return [clamp(match + (T.hold - gap) * 0.9, 12, 110), 3];
      return [wait(), 2.2];
  }
}

function updateFoe(dt: number) {
  const T = tune();
  const f = boss.foe;
  const me = boss.me;
  if (!me) return;
  fight.foeT += dt;
  blend.t = Math.min(1, blend.t + dt / blend.dur);
  const arc = arcOf(f.arc);
  // How he stands to the rider.
  const pa = arcAt(arc, f.s);
  const pm = arcAt(me.arc, me.s);
  const rFoe = Math.hypot(pa.x - ring.cx, pa.y - ring.cy);
  const rMe = Math.hypot(pm.x - ring.cx, pm.y - ring.cy);
  const thFoe = mod(Math.atan2(pa.y - ring.cy, pa.x - ring.cx), TAU);
  const gapTheta = thetaGap(me.theta, thFoe);
  fight.gap = gapTheta * rMe;
  fight.dist = Math.hypot(pa.x - pm.x, pa.y - pm.y, pa.z - pm.z);
  fight.level = arc.level || 1;
  const dz = Math.abs(here.z - pm.z);
  fight.inRange =
    fight.gap >= T.fire[0] - 3 &&
    fight.gap <= T.fire[1] &&
    dz < 15 &&
    (fight.foe === 'flee' || fight.foe === 'lastRun') &&
    blend.t >= 1 &&
    (arc.kind !== 'ramp' || me.arc === f.arc);
  // His speed.
  const [want, rate] = speedWanted(rFoe, rMe);
  f.speed += (want - f.speed) * (1 - Math.exp(-dt * rate));
  const ds = f.speed * dt;
  fight.rolled += ds;
  // Where he's going.
  foePlan.apart = arc.level !== me.level && arc.level > 0 ? foePlan.apart + dt : 0;
  let goal: number | null = null;
  if (fight.foe === 'altarRun') goal = 1;
  else if (fight.foe === 'lastRun') goal = 2;
  else if (foePlan.apart > 7 && me.level > 0) goal = me.level;
  if (fight.foe === 'flee' || fight.foe === 'altarRun' || fight.foe === 'lastRun' || fight.foe === 'break') planRamp(goal);
  // Along it.
  if (arc.kind === 'gantry') {
    f.s = clamp(f.s + (fight.foe === 'gantryOut' ? -ds : ds), 0, arc.length);
  } else {
    const was = f.arc;
    walkArc(f, ds, foePlan.ramp);
    if (f.arc !== was && arcOf(f.arc).kind !== 'ramp') foePlan.ramp = undefined;
    else if (f.arc !== was) Object.assign(blend, { t: 1 });
  }
  // What he does.
  const th = thetaOf(f.arc, f.s);
  switch (fight.foe) {
    case 'wait':
      if (fight.modelsReady && fight.mode !== 'intro') setFoe('flee');
      break;
    case 'flee':
      if (fight.stage === 'two') {
        // (Coming back up from behind, after the altar: by, on the other lane.)
        if (fight.gap < -4 && arc.kind === 'lane' && f.arc === me.arc && blend.t >= 1) setLane(otherLane(f.arc));
        break;
      }
      if (fight.gap < -12 || fight.gap > 430) setFoe('sweep');
      // (Not while the rider's coming for him: a lock that's really held, not the first moments of one that a still pointer gets for nothing.)
      foePlan.quiet = trace.active && trace.level > 0.5 && fight.gap < T.band[1] ? Math.max(0, foePlan.quiet - dt * 0.5) : foePlan.quiet + dt;
      if (fight.mode === 'chase' && foePlan.quiet > T.huntAfter && arcOf(f.arc).kind !== 'ramp' && fight.gap > 0) {
        foePlan.quiet = 0;
        foePlan.strikes = 0;
        foePlan.behind = false;
        // (He drops back past the rider on the other lane.)
        if (arcOf(f.arc).kind === 'lane' && f.arc === me.arc) setLane(otherLane(f.arc));
        setFoe('hunt');
        say('HE IS BEHIND YOU');
      }
      break;
    case 'break':
      if (fight.gap > T.breakTo || fight.foeT > 4.5) setFoe('flee');
      break;
    case 'hunt':
      updateHunt(dt);
      break;
    case 'sweep':
      if (fight.gap > T.band[0] && fight.gap < 300) setFoe('flee');
      break;
    case 'altarRun': {
      const a = arcOf(f.arc);
      if (a.level === 1 && a.kind === 'lane') {
        if (f.arc === 'L1.out' && blend.t >= 1) setLane('L1.in');
        if (f.arc === 'L1.in' && blend.t > 0.8) {
          if (!gantry.id) gantry = nextGantry(th);
          else gantry.dist = mod(arcOf(gantry.id).theta - th, TAU) * a.r;
          if (gantry.id && gantry.dist < 1.5 + ds) {
            f.s = arcOf(gantry.id).frmS;
            foePlan.turnFrom = 0;
            foePlan.turnTo = Math.PI / 2;
            f.speed = 0;
            setFoe('pivotIn');
          }
        }
      }
      break;
    }
    case 'pivotIn':
      foePlan.turn = foePlan.turnFrom + (foePlan.turnTo - foePlan.turnFrom) * ease(fight.foeT / 1.1);
      if (fight.foeT >= 1.1) {
        f.arc = gantry.id;
        f.s = 0;
        foePlan.turn = 0;
        setFoe('gantryIn');
      }
      break;
    case 'gantryIn':
      if (f.s >= arcOf(f.arc).length - 0.5) {
        f.speed = 0;
        setFoe('altar');
      }
      break;
    case 'altar':
      if (fight.mode !== 'taser' && fight.mode !== 'strike' && fight.foeT > 0.2) {
        if (fight.mode === 'fire') stopFire();
        startTaser();
      }
      break;
    case 'pivotBack':
      foePlan.turn = Math.PI * ease(fight.foeT / 1.1);
      if (fight.foeT >= 1.1) setFoe('gantryOut');
      break;
    case 'gantryOut':
      foePlan.turn = Math.PI;
      if (f.s <= 0.5) {
        f.speed = 0;
        foePlan.waited = 0;
        setFoe('pivotOut');
      }
      break;
    case 'pivotOut': {
      // (Waits at the gantry's head till the rider's coming up behind, for a while.)
      foePlan.waited += dt;
      const ready = (fight.gap > T.band[0] * 0.6 && fight.gap < T.band[1] * 1.7) || foePlan.waited > (fight.stage === 'two' ? 12 : 7);
      if (ready) {
        const lane = arcOf(f.arc);
        if (lane.kind === 'gantry') {
          f.arc = 'L1.in';
          f.s = lane.frmS;
          foePlan.turn = Math.PI / 2 - Math.PI;
          fight.foeT = 0;
        } else {
          foePlan.turn = (-Math.PI / 2) * (1 - ease(fight.foeT / 1));
          if (fight.foeT >= 1) {
            foePlan.turn = 0;
            foePlan.quiet = 0;
            setFoe('flee');
          }
        }
      }
      break;
    }
    case 'lastRun': {
      const a = arcOf(f.arc);
      if (a.level === 2 && a.kind === 'lane' && f.arc !== 'L2.out' && blend.t >= 1 && !foePlan.ramp) setLane('L2.out');
      if (f.arc === 'L2.out') {
        const left = mod(ring.data.wreck.theta - th, TAU) * a.r;
        // (Round again unless the rider's on L2 and behind him, to see it: from any other level the decks and server walls hide that lane.)
        if (left < 3 && me.level === 2 && fight.gap > 12 && fight.gap < 240) crash();
      }
      break;
    }
    default:
      break;
  }
  // (Going round at you when you're near, or he's stopped to look.)
  const lookAt = fight.foe === 'altar' || fight.foe === 'hunt' || fight.gap < 26 ? 1 : 0;
  fight.look += (lookAt - fight.look) * Math.min(1, dt * 2.4);
}

function updateHunt(dt: number) {
  const gap = fight.gap;
  // (A held lock's the way out: it shortens his reach and holds off the charge, as it gets the rider away from him.)
  const held = trace.active ? trace.level : 0;
  const range = HULL.range * (1 - 0.6 * held);
  const reach = gap < 8 && gap > -range && fight.dist < range + 20;
  foePlan.strikeIn = Math.max(0, foePlan.strikeIn - dt);
  if (reach && foePlan.strikeIn <= 0 && !fight.covering) fight.charge = Math.min(1, fight.charge + (dt * (1 - 0.7 * held)) / HULL.charge);
  else fight.charge = Math.max(0, fight.charge - dt * 2);
  if (fight.charge >= 1) {
    fight.charge = 0;
    foePlan.strikeIn = HULL.between;
    foePlan.strikes++;
    fight.foeBolt = 0.42;
    damage(HULL.arc, 'arc');
  }
  // (His ram: he's caught you.)
  if (gap < -15) foePlan.behind = true;
  if (foePlan.behind && gap > -9 && gap < 6 && arcOf(boss.foe.arc).level === boss.me?.level) {
    damage(HULL.ram, 'ram');
    ride.drive.speed += 16;
    ride.drive.land = 1;
    endHunt();
    return;
  }
  if (foePlan.strikes >= HULL.strikes || fight.foeT > 11) endHunt();
}

function endHunt() {
  const f = boss.foe;
  fight.charge = 0;
  // (Soon again, if they aren't fighting back.)
  foePlan.quiet = trace.active && trace.level > 0.3 ? 0 : tune().huntAfter * 0.55;
  // (Past on the other lane, if there's another way by.)
  const a = arcOf(f.arc);
  if (a.kind === 'lane' && boss.me?.arc === f.arc) setLane(otherLane(f.arc));
  setFoe('sweep');
}

// --- The rider's fire, taser, hull --------------------------------------------------------------------------------------------------------------------------------

function setMode(m: Mode) {
  fight.mode = m;
  fight.modeT = 0;
  modeFrames = 0;
  ride.featureOverride = m === 'chase' ? 'surge' : m === 'fire' ? 'heartbeat' : null;
  if (m === 'tow' || m === 'metal') endTrace();
  ride.boostPress = () => {};
  boss.look = m === 'fire' ? FIRE_VIEW : m === 'taser' || m === 'strike' ? TASER_VIEW : null;
  bossHands.pose = m === 'fire' ? 'firing' : m === 'taser' ? 'raised' : m === 'strike' ? 'striking' : 'bars';
}
let modeFrames = 0;

/** Armour off him: at the stage's floor till his end. What's broken with it, from the bar's marks. */
function hurtFoe(by: number) {
  const before = boss.armour;
  const floor = fight.stage === 'one' ? 0.03 : 0;
  boss.armour = Math.max(floor, boss.armour - by);
  if (fight.copy) return;
  for (const [tier, at] of [
    [1, 0.82],
    [2, 0.62],
    [3, 0.42],
    [4, 0.2],
  ] as const) {
    if (before > at && boss.armour <= at) {
      fight.events.push({ type: 'panels', tier });
      bossSound(some('armour-break-1', 'armour-break-2', 'armour-break-3'), { level: 0.8 });
    }
  }
  if (before > 0.3 && boss.armour <= 0.3) fight.events.push({ type: 'halo' });
}

function damage(by: number, kind: 'arc' | 'ram') {
  fight.hull = Math.max(0, fight.hull - by);
  fight.hurt = 1;
  fight.flash = kind === 'ram' ? 1 : 0.7;
  fight.flashRed = true;
  hullQuiet = 0;
  bossSound(kind === 'ram' ? some('ram-impact-1', 'ram-impact-2') : 'arc-crack', { level: 0.9 });
  if (fight.hull <= 0 && !fight.covering) lose();
}
let hullQuiet = 0;

function startFire() {
  endTrace();
  // (He stays on his level for it, unless he's on his way somewhere.)
  // (Towed, the rider's already been sent down whatever ramp he's taken: he has to take it too.)
  if (fight.foe === 'flee' && fight.stage !== 'two') foePlan.ramp = undefined;
  fight.landed = 0;
  setMode('fire');
  const two = fight.stage === 'two';
  // (A run won't start over a boost still going: there's none wanted here.)
  ride.drive.pump = Math.min(ride.drive.pump, 0.2);
  rhythm.look = two ? SILVER_BRAND : BRAND;
  rhythm.run = two ? { ...TRIAD, at: roundHim } : null;
  // (After the shield's beat, and time to lift off the bead and go to the first.)
  rhythm.lead = two ? SHOTS.lead : 0;
  rhythm.fire = {
    land(kind) {
      if (kind === 'miss') {
        bossSound(some('hydraulic-hiss-1', 'hydraulic-hiss-2'), { level: 0.5 });
        if (two) {
          fight.foeBolt = 0.42;
          damage(SHOTS.miss, 'arc');
        }
        return;
      }
      fight.landed++;
      fight.flame = 1;
      const T = tune();
      if (two) {
        const hit = strikeShield();
        if (hit === 'bare') hurtFoe(kind === 'perfect' ? T.perfect : T.good);
        else {
          hurtFoe(SHOTS.shielded + (hit === 'fell' ? SHOTS.falls : 0));
          bossSound(hit === 'fell' ? 'armour-break-3' : some('armour-break-1', 'armour-break-2'), { level: hit === 'fell' ? 0.9 : 0.5 });
          if (hit === 'fell') {
            // (The shield's end: the biggest thing on the view in this stage, and its sound has weight under it.)
            bossSound('gate-slam-2', { level: 0.5 });
            fight.flash = Math.max(fight.flash, 0.55);
            fight.flashRed = false;
            fight.events.push({ type: 'broke' });
          }
        }
      } else hurtFoe(kind === 'perfect' ? T.perfect : T.good);
      fight.events.push({ type: 'hit', kind });
      bossSound(some('flame-burst-1', 'flame-burst-2', 'flame-burst-3'), { level: 0.85 });
    },
    done() {
      stopFire();
      afterFight();
    },
  };
  pressRhythm();
  if (!two) bossCue('FIRE');
}

function stopFire() {
  rhythm.fire = null;
  rhythm.run = null;
  rhythm.lead = 0;
  rhythm.active = false;
  rhythm.teaching = false;
  rhythm.circles.length = 0;
  loops.flame?.();
  loops.flame = null;
  setMode(fight.stage === 'two' ? 'tow' : 'chase');
  fireIn = fight.stage === 'two' ? 1.1 : 0.9;
}
let fireIn = 0;
/** The shield was a good one: he answers in this long (s). */
let answerIn = 0;

/** A run's over: he breaks away, unless he's busy. */
function afterFight() {
  const T = tune();
  if (fight.stage === 'two') return;
  // (A run that hardly touched him doesn't buy any peace: he comes for the rider soon.)
  foePlan.quiet = fight.landed >= 2 ? 0 : T.huntAfter * 0.7;
  if (fight.foe !== 'flee') return;
  setFoe('break');
}

/** The altar's game opens this long after the view's cut to it (s): the cue's band lands first, so the band, the lock and the bars aren't all on at once. */
const TASER_WAIT = 0.9;
let taserIn = 0;

function startTaser() {
  endTrace();
  setMode('taser');
  bossCue('TASER');
  taserIn = TASER_WAIT;
}

function openTaser() {
  const T = tune();
  const table = T.rounds[Math.min(foePlan.trips - 1, T.rounds.length - 1)];
  strikesSeen = 0;
  startMemory({
    table,
    ruleFor: () => T.rules[Math.floor(Math.random() * T.rules.length)],
    strikes: 3,
    hintAfter: 2,
    look: TASER_LOOK,
    closeAfter: 0.3,
    haze: 0.05,
    onWin: () => {
      setMode('strike');
      fight.bolt = 1.5;
      fight.flash = 0.6;
      fight.flashRed = false;
      fight.events.push({ type: 'bolt' });
      bossSound('arc-strike', { level: 1 });
      bossSound('arc-ladder', { level: 0.7 });
      bossSound('taser-zap', { level: 0.9 });
      foePlan.altarHold = 1.7;
      hurtFoe(T.taser);
      fight.hull = Math.min(1, fight.hull + 0.15);
      if (fight.stage) kept = { stage: fight.stage, armour: boss.armour, trips: foePlan.trips };
    },
    onLose: () => {
      afterTaser();
    },
  });
}
let strikesSeen = 0;

function afterTaser() {
  setMode(fight.stage === 'two' ? 'tow' : 'chase');
  fireIn = 1.2;
  foePlan.quiet = 0;
  if (fight.stage === 'two') {
    dashBack();
    return;
  }
  if (fight.foe === 'altar') setFoe('pivotBack');
}

function lose() {
  fight.covering = true;
  coverFor = 0.34;
  bossSound('arc-strike', { level: 1 });
}
let coverFor = 0;

function crash() {
  stopEverything();
  setMode('crash');
  setFoe('gone');
  const f = boss.foe;
  f.speed = 0;
  boss.armour = 0;
  fight.shownArmour = Math.max(fight.shownArmour, 0.1);
  fight.flash = 1;
  fight.flashRed = false;
  fight.events.push({ type: 'crash' });
  showGroup('Wreck', true);
  // The ride pulls up alongside its tail, on the lane it leaves clear, to see what comes out.
  boss.stop = boss.u + clamp(fight.gap - 20, 16, 140);
  bossSound('collapse-burst', { level: 1 });
  bossSound('armour-break-3', { level: 1 });
  loops.engine?.();
  loops.engine = null;
  loops.choir?.();
  loops.choir = null;
}

/** The wreck stands on L2's outer lane from stage one's end on: anyone on that lane goes across before it. */
function roundWreck(u: number) {
  if (fight.stage === 'one' && fight.mode !== 'crash' && fight.foe !== 'lastRun') return;
  const w = ring.data.wreck;
  // (Only a ramp taken has laid the line already: staying on still goes round it.)
  const fork = fight.fork;
  if (fight.stage === 'two' ? !rampChosen() : !fork?.taken || !fork.branches[fork.pick]?.ramp) riderRoundWreck(u);
  // (Him too, on stage two: however he came on to that lane. Stage one's last run is what puts the wreck there.)
  const f = boss.foe;
  if (fight.stage !== 'two' || f.arc !== w.arc) return;
  const r = arcOf(w.arc).r;
  const ahead = mod(w.theta - thetaOf(f.arc, f.s), TAU) * r;
  if (ahead < 150 || ahead > TAU * r - w.length / 2) setLane(w.stop_arc, Math.min(1.4, Math.max(0.5, ahead / 40)));
}

/** Puts away whatever's up: the lock, the circles, the tiles. */
function stopEverything() {
  if (trace.active) endTrace();
  trace.pin = null;
  trace.centre = null;
  trace.steer = trace.back = false;
  resetMetal();
  answerIn = 0;
  taserIn = 0;
  rhythm.run = null;
  rhythm.lead = 0;
  if (rhythm.fire) {
    rhythm.fire = null;
    rhythm.active = false;
    rhythm.teaching = false;
    rhythm.circles.length = 0;
  }
  if (memory.open) closeMemory();
  loops.flame?.();
  loops.flame = null;
  fight.fork = null;
  fight.charge = 0;
  fight.flame = 0;
}

// --- The ride's speed ------------------------------------------------------------------------------------------------------------------------------------------

function updateSpeed(dt: number) {
  const T = tune();
  const d = ride.drive;
  const chase = ring.data.speed.chase;
  let wanted = T.cruise;
  if (trace.active && !trace.teaching) wanted = T.cruise + (chase - T.cruise) * trace.level;
  else if (fight.mode === 'fire') wanted = Math.max(T.cruise, d.speed - 10 * dt);
  // (The surge would add its own share, far past what's wanted here: taken off, so what's asked for's what it does.)
  const kick = ride.featureOverride === 'surge' ? d.surge : 0;
  boss.cruise = wanted / (1 + boostHere() * kick);
  d.cruise = true;
  d.shedding = false;
}

// --- Keys and pointer ------------------------------------------------------------------------------------------------------------------------------------------

const keys = { x: 0, y: 0, vx: 0, vy: 0 };
export function fightKey(key: string, down: boolean) {
  const v = down ? 1 : 0;
  if (key === ' ') fight.pointer.space = down;
  if (key === 'ArrowLeft') keys.x = -v || (keys.x > 0 ? keys.x : 0);
  if (key === 'ArrowRight') keys.x = v || (keys.x < 0 ? keys.x : 0);
  if (key === 'ArrowUp') keys.y = -v || (keys.y > 0 ? keys.y : 0);
  if (key === 'ArrowDown') keys.y = v || (keys.y < 0 ? keys.y : 0);
  const p = fight.pointer;
  if (down && !p.keys) {
    p.keys = true;
    p.live = true;
    if (!p.x && !p.y) {
      p.x = window.innerWidth / 2;
      p.y = window.innerHeight * 0.4;
    }
  }
}
/** Lets go of everything held: the window's lost the keys or the pointer, or a stage is starting. */
export function fightRelease() {
  fight.pointer.down = fight.pointer.space = false;
  keys.x = keys.y = keys.vx = keys.vy = 0;
}
const coarse = () => typeof window !== 'undefined' && window.matchMedia('(pointer: coarse)').matches;

export function fightPointer(x: number, y: number, kind: string, down: boolean | null) {
  const p = fight.pointer;
  p.x = x;
  p.y = y;
  p.keys = false;
  p.touch = kind === 'touch';
  if (down !== null) p.down = down;
  if (p.touch) {
    if (down !== null) p.live = down;
  } else p.live = true;
}

/** The keys move the pointer, at about the point's pace, drawn toward the point a little: they're a blunter tool. */
function updateKeys(dt: number) {
  const p = fight.pointer;
  if (!p.keys) return;
  const w = window.innerWidth;
  const h = window.innerHeight;
  const rate = Math.min(w, h) * 1.15;
  keys.vx += (keys.x * rate - keys.vx) * Math.min(1, dt * 12);
  keys.vy += (keys.y * rate - keys.vy) * Math.min(1, dt * 12);
  p.x = clamp(p.x + keys.vx * dt, 0, w);
  p.y = clamp(p.y + keys.vy * dt, 0, h);
  if (trace.active && !fight.fork) {
    const pull = Math.min(1, dt * 1.6);
    p.x += (trace.x - p.x) * pull;
    p.y += (trace.y - p.y) * pull;
  }
  trace.px = p.x;
  trace.py = p.y;
}

// --- Forks -----------------------------------------------------------------------------------------------------------------------------------------------------

function branchesOf(sp: Split, level: number, foeLevel: number): Branch[] {
  const opt = sp.options.map((o) => ({ ramp: o.ramp, level: arcOf(o.to).level }));
  const down = opt.find((o) => o.level < level);
  const up = opt.find((o) => o.level > level);
  const toHim = (l: number) => (foeLevel === level ? l === level : foeLevel > level ? l > level : l < level);
  const row: Branch[] = [];
  // (Down's off the inner lane, to the left; up's off the outer, to the right; as they are on the road.)
  if (down) row.push({ ramp: down.ramp, level: down.level, word: `DOWN L${down.level}`, toHim: toHim(down.level) });
  row.push({ ramp: null, level, word: `STAY L${level}`, toHim: toHim(level) });
  if (up) row.push({ ramp: up.ramp, level: up.level, word: `UP L${up.level}`, toHim: toHim(up.level) });
  return row;
}

/** Whether he's a level up from the rider (1), down (-1), or on its own (0): the HUD marks it on him. */
function aboveNow() {
  if (fight.stage !== 'one' || !boss.me || fight.foe === 'gone') return 0;
  const dz = here.z - arcAt(boss.me.arc, boss.me.s).z;
  return Math.abs(dz) >= 15 ? Math.sign(dz) : 0;
}

let forkSeen = '';
let releaseFor = 0;
/** How many forks say what to do; how far across the view (its share) the pointer goes to steer one choice, then two. */
const FORK_TEACH = 4;
const FORK_STEER = [0.09, 0.28];
/** How long after a fork the point can't be lost, while the pointer comes back to it. */
const FORK_RELEASE = 1.4;
let forksShown = 0;
function updateFork(u: number, dt: number) {
  releaseFor = Math.max(0, releaseFor - dt);
  if (releaseFor > 0) trace.off = 0;
  trace.steer = !!fight.fork && !fight.fork.taken;
  trace.back = releaseFor > 0 && !trace.steer;
  const n = fight.mode === 'chase' && !trace.teaching ? nextSplit(u) : null;
  const wasOn = !!fight.fork;
  if (!n?.show) {
    fight.fork = null;
    trace.pin = null;
    if (wasOn) releaseFor = FORK_RELEASE;
    return;
  }
  if (forkSeen !== n.split.id || !fight.fork) {
    if (forkSeen === n.split.id && n.locked) {
      // (Already gone by.)
      return;
    }
    forkSeen = n.split.id;
    fight.fork = {
      id: n.split.id,
      dist: n.dist,
      show: n.split.show,
      decide: n.split.decide,
      level: n.split.level,
      branches: [],
      pick: 0,
      taken: false,
      from: fight.pointer.x,
      teach: forksShown < FORK_TEACH,
    };
    forksShown++;
    fight.fork.branches = branchesOf(n.split, n.split.level, fight.level);
  }
  const fork = fight.fork;
  fork.dist = n.dist;
  const count = fork.branches.length;
  if (!fork.taken) {
    // Left alone it goes after him; the pointer moved left or right of where it was steers off that, one choice at a time.
    const stay = fork.branches.findIndex((b) => !b.ramp);
    const him = fork.branches.findIndex((b) => b.toHim);
    // (No pointer yet when it came up: from wherever it first is.)
    if (!fork.from) fork.from = fight.pointer.x;
    const moved = (fight.pointer.x - fork.from) / window.innerWidth;
    const steps = Math.abs(moved) < FORK_STEER[0] ? 0 : Math.abs(moved) < FORK_STEER[1] ? 1 : 2;
    fork.pick = clamp((him >= 0 ? him : stay) + Math.sign(moved) * steps, 0, count - 1);
    // (His last run's to be seen: it takes the rider to L2, and keeps it there.)
    if (fight.foe === 'lastRun')
      fork.pick = Math.max(
        0,
        fork.branches.findIndex((b) => b.level === 2)
      );
    fork.branches = branchesOf(n.split, n.split.level, fight.level);
    trace.pin = fight.pointer.live ? fight.pointer : null;
    if (n.locked) {
      fork.taken = true;
      const b = fork.branches[fork.pick];
      if (b.ramp) {
        const ok = chooseRamp(b.ramp, u);
        if (!ok) fork.pick = stay;
        else bossSound('floor-trap-2', { level: 0.6 });
      }
      trace.pin = null;
      releaseFor = FORK_RELEASE;
    }
  }
}

// --- Each frame ------------------------------------------------------------------------------------------------------------------------------------------------

/** Where he is now, into `fight`: the arc's place, with a change of lane blended on. */
function pose() {
  const f = boss.foe;
  const p = arcAt(f.arc, f.s);
  let r = Math.hypot(p.x - ring.cx, p.y - ring.cy);
  const th = Math.atan2(p.y - ring.cy, p.x - ring.cx);
  let z = p.z;
  let roll = p.roll;
  if (blend.t < 1) {
    const e = ease(blend.t);
    r = blend.r + (r - blend.r) * e;
    z = blend.z + (z - blend.z) * e;
    roll = blend.roll + (roll - blend.roll) * e;
  }
  const x = ring.cx + r * Math.cos(th);
  const y = ring.cy + r * Math.sin(th);
  Object.assign(here, { r, z, theta: th, roll, slope: p.slope, heading: p.heading });
  fight.pos.set(x, z, -y);
  fight.yaw = p.heading + foePlan.turn;
  fight.pitch = p.slope;
  fight.roll = roll;
}

const LOCK_TUNE = { reach: 0.135, tight: 0.1, grace: 0.5, build: 7, pace: 0.5, quicken: 0.55 };
let traceWas: typeof LOCK_TUNE | null = null;
let traceRetry = 0;
let traceHeld = false;
let traceLookWas = 0;

function begin(stage: StageId, why: 'start' | 'advance' | 'restart') {
  fight.stage = stage;
  fight.copy = stage === 'two';
  fight.shown = true;
  fight.hull = 1;
  fight.hurt = 0;
  fight.charge = 0;
  fight.fork = null;
  fight.flame = 0;
  fight.bolt = 0;
  fight.foeBolt = 0;
  fight.look = 0;
  forkSeen = '';
  Object.assign(foePlan, { rounds: 0, ramp: undefined, turn: 0, trips: 0, strikes: 0, apart: 0, quiet: 0, strikeIn: 0 });
  foePlan.decided.clear();
  if (why === 'restart' && kept?.stage === stage) {
    boss.armour = kept.armour;
    foePlan.trips = kept.trips;
  } else kept = null;
  gantry = { id: '', dist: 0 };
  blend.t = 1;
  fireIn = 1.5;
  traceRetry = 0;
  // (The pointer's already somewhere, from the ride so far.)
  // (Keys can't be trusted across a stage: a release may have gone to something else. A pointer that's down is still down, a finger kept on the glass from the chase above all.)
  fight.pointer.space = false;
  keys.x = keys.y = keys.vx = keys.vy = 0;
  apartFor = 0;
  towTrim.look = towTrim.pitch = 0;
  if (ride.pointer && !fight.pointer.keys) {
    // (A finger's only there while it's down.)
    Object.assign(fight.pointer, ride.pointer, { live: !coarse(), touch: coarse() });
    trace.px = ride.pointer.x;
    trace.py = ride.pointer.y;
  }
  if (!traceWas) {
    traceWas = { reach: TRACE.reach, tight: TRACE.tight, grace: TRACE.grace, build: TRACE.build, pace: TRACE.pace, quicken: TRACE.quicken };
    traceLookWas = trace.look;
    Object.assign(TRACE, LOCK_TUNE);
  }
  trace.look = stage === 'two' ? MERCURY : LOCK_ON;
  resetMetal();
  // (A finger on the view's following the point: the browser's not to take it for a pan and cancel it.)
  document.documentElement.style.touchAction = 'none';
  for (const s of SOUNDS) preloadBossSound(s);
  setMode('intro');
  fight.events.push({ type: 'reset' });
  setFoe('wait');
  const f = boss.foe;
  if (why === 'advance' && stage === 'one') {
    // Bursting out of the throat: he's waiting ahead, on the lane the run comes out on.
    const join = ring.data.join;
    f.arc = join.arc;
    f.s = join.s + 118;
    f.speed = 0;
    boss.armour = 1;
  }
  if (why === 'advance' && stage === 'two') {
    // Out of the wreck: the same stretch of road, past its nose.
    const wreck = ring.data.wreck;
    f.arc = wreck.arc;
    f.s = wreck.theta * arcOf(wreck.arc).r + wreck.length / 2 + 2;
    f.speed = 0;
    boss.armour = 1;
    fight.shownArmour = 0;
    fight.look = 1;
  }
  if (why !== 'advance') fight.shownArmour = boss.armour;
  pose();
  if (stage === 'two') {
    showGroup('Wreck', true);
  }
}

function end(to: BossPhase | null) {
  stopEverything();
  stopLoops();
  fight.stage = null;
  fight.shown = false;
  fight.covering = false;
  fight.cover = 0;
  // (Into the collapse the last hit's burst is still going, in the fire's look: stage three puts its own back.)
  if (to !== 'collapse') rhythm.look = null;
  bossHands.pose = 'bars';
  document.documentElement.style.touchAction = '';
  ride.boostPress = null;
  if (traceWas) {
    Object.assign(TRACE, traceWas);
    trace.look = traceLookWas;
    traceWas = null;
  }
}

const APART_MAX = 2.5;
let apartFor = 0;

/** Stage two: he's where the rider can be getting on with it. */
function isNear() {
  const me = boss.me;
  return !!me && fight.foe === 'flee' && fight.gap > 6 && fight.gap < 70 && Math.abs(here.z - arcAt(me.arc, me.s).z) < 15 && blend.t >= 1;
}

const towTrim = { look: 0, pitch: 0 };
/** Stage two's view: him, ahead of the bars. It aims where he is, then trims by where he's come out on the view, so it holds whatever else is turning the camera (a slope, a tall view's shift). */
function aimAtTow(dt: number) {
  const f = boss.foe;
  const me = boss.me;
  if (!me || fight.gap < 0 || fight.gap > 150 || isAtAltar()) {
    boss.look = fight.mode === 'fire' ? FIRE_VIEW : null;
    towTrim.look = towTrim.pitch = 0;
    return;
  }
  const FOV = STAGES.two.fov;
  const w = window.innerWidth;
  const h = window.innerHeight;
  const across = FOV * Math.min(1.6, w / h);
  const at = metal.at;
  towTrim.look = clamp(towTrim.look + (0.5 - clamp(at.x / w, -0.2, 1.2)) * across * dt * TOW_TRIM, -45, 45);
  if (at.on) towTrim.pitch = clamp(towTrim.pitch + ((at.top + at.bottom) / 2 / h - TOW_Y) * FOV * dt * TOW_TRIM, -30, 30);
  const p = arcAt(f.arc, f.s);
  const a = arcAt(me.arc, me.s);
  const off = Math.atan2(Math.sin(Math.atan2(p.y - a.y, p.x - a.x) - a.heading), Math.cos(Math.atan2(p.y - a.y, p.x - a.x) - a.heading));
  const flat = Math.hypot(p.x - a.x, p.y - a.y);
  boss.look = {
    look: clamp((off * 180) / Math.PI + towTrim.look, -75, 110),
    fov: FOV,
    pitch: clamp((-Math.atan2(p.z + 0.8 - a.z, flat) * 180) / Math.PI + towTrim.pitch, -40, 40),
  };
  boss.lookRate = h > w ? 8 : 5;
}
/** How fast it trims (per second); how far down the view he's kept. */
const TOW_TRIM = 1.4;
const TOW_Y = 0.5;

function update(dt: number, u: number) {
  const T = tune();
  lastU = u;
  // (His time's the ride's: what stops it to teach a boost stops him too.)
  const slowed = dt * Math.min(rhythm.slow, trace.slow, lesson.slow);
  fight.modeT += dt;
  modeFrames++;
  fight.flash = Math.max(0, fight.flash - dt * 2.6);
  fight.hurt = Math.max(0, fight.hurt - dt * 1.4);
  fight.sayT = Math.max(0, fight.sayT - dt);
  fight.flame = Math.max(0, fight.flame - dt / (fight.flame > 0.5 ? 0.5 : 0.3));
  fight.bolt = Math.max(0, fight.bolt - dt);
  fight.foeBolt = Math.max(0, fight.foeBolt - dt);
  fight.shownArmour += (boss.armour - fight.shownArmour) * Math.min(1, dt * (boss.armour > fight.shownArmour ? 1.6 : 2.2));
  rhythm.glare = 0;
  updateKeys(dt);
  // The restart's cut.
  if (fight.covering) {
    coverFor -= dt;
    fight.cover = Math.min(1, fight.cover + dt / 0.3);
    if (coverFor <= 0) {
      fight.covering = false;
      stopEverything();
      restartPhase();
      fight.cover = 1;
      return;
    }
  } else fight.cover = Math.max(0, fight.cover - dt / 0.55);
  const me = boss.me;
  // Still in the throat, the shutter not long blown: he's just there, waiting.
  if (!me) {
    pose();
    updateSpeed(dt);
    return;
  }
  startLoops();
  updateFoe(slowed);
  pose();
  updateSpeed(dt);
  // Sounds that go by how near he is, how charged.
  loops.engine?.level(clamp(26 / (fight.dist + 24), 0.06, 0.9));
  loops.arcs?.level(fight.foe === 'altar' || fight.charge > 0 ? 0.5 + 0.4 * fight.charge : 0.05);
  if (fight.flame > 0 && fight.mode === 'fire') loops.flame ??= bossSound('flame-roar-loop', { loop: true, level: 0.55 });
  else if (fight.flame <= 0 && loops.flame) {
    loops.flame();
    loops.flame = null;
  }
  // Regains, slowly, left alone.
  hullQuiet += dt;
  if (hullQuiet > HULL.regenAfter && fight.hull < 1) fight.hull = Math.min(1, fight.hull + HULL.regen * dt);
  // Last armour, or his end.
  if (fight.stage === 'one' && boss.armour <= T.last && fight.foe !== 'lastRun' && fight.foe !== 'gone' && !isAtAltar()) {
    if (fight.foe === 'altarRun') foePlan.ramp = undefined;
    foePlan.decided.clear();
    setFoe('lastRun');
    say('HE RUNS');
  }
  if (fight.stage === 'two' && boss.armour <= 0) {
    stopEverything();
    setPhase('collapse');
    return;
  }
  // To the altar at the bar's marks.
  if (
    foePlan.trips < T.altar.length &&
    boss.armour <= T.altar[foePlan.trips] &&
    (fight.foe === 'flee' || fight.foe === 'break') &&
    (fight.stage !== 'two' || fight.mode === 'tow')
  ) {
    foePlan.trips++;
    if (fight.stage === 'two') dashToAltar();
    else goToAltar();
  }
  // What the rider's doing.
  switch (fight.mode) {
    case 'intro':
      if (fight.modeT > (fight.copy ? 1.4 : 0.8) && fight.modelsReady) {
        setMode(fight.stage === 'two' ? 'tow' : 'chase');
        if (fight.stage === 'two') {
          setFoe('flee');
          fireIn = 0.8;
        }
      }
      break;
    case 'chase': {
      fireIn = Math.max(0, fireIn - dt);
      // (Lost, a moment for it to say so; then it's up again under the pointer.)
      if (traceHeld && !trace.active) traceRetry = performance.now() + (trace.lost ? 650 : 120);
      traceHeld = trace.active;
      if (!trace.active && modeFrames >= 2 && performance.now() >= traceRetry && fight.pointer.live) {
        const p = fight.pointer;
        startTrace(p.x, p.y, p.x, p.y);
        bossCue('FOLLOW');
      }
      if (trace.active && fight.pointer.touch && !fight.pointer.live && !trace.teaching) endTrace();
      if (fight.inRange && fireIn <= 0 && fight.foe !== 'gone' && !trace.teaching) startFire();
      break;
    }
    case 'tow':
      fireIn = Math.max(0, fireIn - dt);
      apartFor = isNear() ? 0 : apartFor + dt;
      // (Parted somehow, a ramp between them: he's back on the rider's road, in a burst. Nothing's ever waited on.)
      if (apartFor > APART_MAX && fight.foe === 'flee') dashBack();
      if (fireIn <= 0 && isNear()) {
        setMode('metal');
        startMetal(foePlan.rounds++);
      }
      break;
    case 'metal':
      // (The round's state lost under it, a hot reload of its file: it starts again.)
      if (!metal.on && !metal.teach) startMetal(Math.max(0, foePlan.rounds - 1));
      apartFor = isNear() ? 0 : apartFor + dt;
      if (apartFor > APART_MAX) dashBack();
      if (metalSettled()) {
        if (isNear()) {
          // A shield that came up well: he answers.
          // (After the shield's own beat, not on top of it.)
          if (metal.shield.amount >= SHOTS.fullAt) answerIn = SHOTS.answerAfter;
          endMetalRound();
          startFire();
        }
      }
      break;
    case 'fire':
      // (Gone out of reach, up a ramp or round a gantry: it stops.)
      if (fight.gap > T.fire[1] + 30 || fight.gap < 0 || Math.abs(here.z - arcAt(me.arc, me.s).z) > 22) {
        stopFire();
        afterFight();
        say('OUT OF RANGE');
      }
      break;
    case 'taser':
      if (taserIn > 0) {
        taserIn -= dt;
        if (taserIn <= 0) openTaser();
        break;
      }
      if (memory.strikes > strikesSeen) {
        strikesSeen = memory.strikes;
        fight.foeBolt = 0.42;
        damage(HULL.lock, 'arc');
      }
      if (!memory.open && fight.mode === 'taser') afterTaser();
      break;
    case 'strike':
      foePlan.altarHold -= dt;
      if (foePlan.altarHold <= 0) afterTaser();
      break;
    case 'crash':
      if (fight.modeT > 1.5 && !copyCalled) {
        // Out of it, where its nose lies.
        copyCalled = true;
        const w = ring.data.wreck;
        Object.assign(boss.foe, { arc: w.arc, s: w.theta * arcOf(w.arc).r + 10, speed: 3 });
        fight.copy = true;
        blend.t = 1;
        pose();
        setLane(w.stop_arc, 2.4);
        fight.look = 1;
        fight.events.push({ type: 'copy' });
        say('THE RIDER');
      }
      aimAt(arcAt(boss.foe.arc, boss.foe.s), 1.8);
      if (fight.modeT > 5.2) {
        copyCalled = false;
        setPhase('two');
      }
      break;
  }
  if (fight.stage === 'two') {
    const p = fight.pointer;
    updateMetal(dt, window.innerWidth, window.innerHeight, { x: p.x, y: p.y, held: p.down || p.space, touch: p.touch });
    // (The first time the taser's past half: one word, which the screen's own heat then says again each time.)
    if (metal.heat > 0.5) bossCue('HEAT');
    if (metal.slow < 0.995) rhythm.slow = Math.min(rhythm.slow, metal.slow);
    loops.arcs?.level(metal.arcing ? 0.7 : metal.sputter ? 0.16 : fight.foe === 'altar' ? 0.5 : 0.05);
    if (metal.boiled) bossSound(some('taser-crackle-1', 'taser-crackle-2'), { level: 0.55 });
    if (metal.arrived) bossSound(some('hydraulic-hiss-1', 'hydraulic-hiss-2'), { level: 0.3 });
    if (metal.overheated) {
      bossSound('arc-crack', { level: 0.6 });
      bossSound('hydraulic-hiss-2', { level: 0.22 });
    }
    // (A weak taser's hum while it spits; a dead click when it's locked out; a chirp when it's back.)
    if (metal.duds) bossSound('arc-crack', { level: 0.16 });
    if (metal.returned) bossSound('taser-zap', { level: 0.3 });
    // The metal's done: the shield's snapped shut on him (a hard clank), or there's none and his plates have vented (a hiss), for the shots to refer to.
    if (metal.beat.step) bossSound('taser-zap', { level: 0.45 });
    if (answerIn > 0) {
      answerIn -= dt;
      if (answerIn <= 0) {
        fight.foeBolt = 0.42;
        damage(SHOTS.answer, 'arc');
      }
    }
    if (metal.beat.now) {
      bossSound(metal.beat.bare ? 'hydraulic-hiss-2' : 'floor-trap-2', { level: metal.beat.bare ? 0.55 : 0.7 });
      fight.events.push({ type: 'shield', bare: metal.beat.bare });
    }
    if (fight.mode === 'tow' || fight.mode === 'metal' || fight.mode === 'fire') aimAtTow(dt);
  }
  roundWreck(u);
  updateFork(u, dt);
  fight.above = aboveNow();
}
let copyCalled = false;

const isAtAltar = () => ['pivotIn', 'gantryIn', 'altar', 'pivotBack', 'gantryOut', 'pivotOut'].includes(fight.foe);

/** Turns the view to a point on plan, as far as it can. */
function aimAt(p: { x: number; y: number; z: number }, rate: number, fov = 66, right = 30) {
  const me = boss.me;
  if (!me) return;
  const a = arcAt(me.arc, me.s);
  const bearing = Math.atan2(p.y - a.y, p.x - a.x);
  let off = bearing - a.heading;
  off = Math.atan2(Math.sin(off), Math.cos(off));
  const flat = Math.hypot(p.x - a.x, p.y - a.y);
  boss.look = { look: clamp((off * 180) / Math.PI, -right, 110), fov, pitch: clamp((-Math.atan2(p.z + 6 - a.z, flat) * 180) / Math.PI, -30, 20) };
  boss.lookRate = rate;
}

for (const stage of ['one', 'two'] as const) {
  definePhase(stage, 'fight', {
    enter: (why) => begin(stage, why),
    update: (dt, u) => {
      // (A hot reload of this file, mid-phase: it picks up where it is.)
      if (fight.stage !== stage) begin(stage, 'start');
      update(dt, u);
    },
    exit: (to) => {
      // (On to stage two from one: what's up stays down, the sounds change.)
      stopEverything();
      stopLoops();
      if (to === 'one' || to === 'two') return;
      end(to);
    },
  });
}

if (typeof window !== 'undefined' && process.env.NODE_ENV === 'development') {
  (window as unknown as { __fight?: unknown }).__fight = {
    fight,
    metal,
    setPhase,
    STAGES,
    HULL,
    hands: bossHands,
    aimAt,
    arcAt,
    plan: foePlan,
    summary: () => ({
      mode: fight.mode,
      foe: fight.foe,
      gap: Math.round(fight.gap),
      dist: Math.round(fight.dist),
      hull: +fight.hull.toFixed(2),
      inRange: fight.inRange,
      level: fight.level,
      fork: fight.fork && { id: fight.fork.id, dist: Math.round(fight.fork.dist), pick: fight.fork.pick, taken: fight.fork.taken },
      ramp: foePlan.ramp,
      trips: foePlan.trips,
    }),
  };
}
