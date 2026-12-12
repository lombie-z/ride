'use client';

import { useFrame, useThree } from '@react-three/fiber';
import { useEffect, useRef } from 'react';
import {
  BackSide,
  Box3,
  BoxGeometry,
  Color,
  type Group,
  type InstancedMesh,
  type Material,
  Matrix4,
  Mesh,
  MeshBasicMaterial,
  type MeshStandardMaterial,
  type Object3D,
  PMREMGenerator,
  Quaternion,
  Scene,
  type Texture,
  Vector3,
  type WebGLRenderer,
} from 'three';
import { drawGhostPointer, drawGhostPress, fingerPoints, GHOST_CLICK, ghostTurn, keepLesson, showLesson } from '@/components/ghost-pointer';
import { type BossView, boss, bossGroup, bossScene, definePhase, PHASE_TABLE, showGroup } from '@/lib/boss';
import { bossSound, preloadBossSound } from '@/lib/boss-audio';
import { bossCue } from '@/lib/boss-cue';
import { bossHands, TAKE } from '@/lib/boss-hands';
import { course } from '@/lib/course';
import { smoothstep } from '@/lib/journey';
import { ride } from '@/lib/ride';
import { type RunEvent, ring } from '@/lib/ring';
import { sections } from '@/lib/sections';
import { Flip } from './boss-flip';
import { BossHands } from './boss-hands';
import { precompile } from './precompile';
import { RunDress } from './run-dress';
import { makeGateRigs, type Rig } from './run-gates';

// The run-in (art/boss/SITE.md, concept-boss-alarm-run, concept-boss-armoury): the gates and traps in the RunMoving group scrubbed by boss.u from ring.run.events, their sparks, steam and sound;
// the boost that sparks and barely works (ride.boostPress: no ghost, a lurch of 10 m and a lockout); the armoury's halt, the weapons let down on hoists to be taken, the shutter, and the exit
// shutter blown off as the ride bursts through. Registered with definePhase and drawn from here, in the core's frame: boss-scene's group. The hands are components/three/boss-hands.tsx.

/** The boost that fails: its lurch. The lockout's longer than a gate's press window (so mashing doesn't help) and shorter than the tightest gap between two gates less that window. */
const MISFIRE = { metres: 10, seconds: 0.16, lockout: 0.8, kickFov: 7 };

/**
 * The gates (art/boss/road.py's GATE_PLAN says where they stand and which side the gap's on; this is what each does). A door comes down in the gap, on a clock, from the moment the bike is
 * `tClip + late` s from it at the speed it's doing: at cruise it's `late` s (about `late` x 38 m) too slow to be through by the time it's shut enough to hit, and the boost's lurch gives back
 * 10 m (0.26 s). So the press is good from the door's start to about 0.08 s before `tClip` (the lurch has to be half done by then), and a miss is a clip. By the gate's order down the spiral.
 * `drop`: seconds from the door's start to its landing. `late`: seconds short at cruise. (Longer drop, more time to press; more late, a closer thing.)
 */
const GATE_BEATS: { drop: number; late: number }[] = [
  { drop: 1.15, late: 0.2 }, // the first, slowed to teach it
  { drop: 0.92, late: 0.16 },
  { drop: 0.72, late: 0.17 }, // the snap, 58 m on from the one before
  { drop: 1.02, late: 0.12 }, // slow, and looks makeable
  { drop: 0.76, late: 0.19 }, // the last, quick
];
/** Depth of the door's foot (m below where it hangs; the deck's 8) at which it hits a rider: the bike and rider stand about 2 m, so 2.4 m clear. */
const CLEAR_DEPTH = 5.6;
/** A press this long (s) before a door starts still counts for it: a thumb's a little eager. */
const EARLY_GRACE = 0.35;
/** How far down the door hangs while it waits (m): low enough that its foot's in the frame as it comes, not out of the top of it. */
const HANG = 2.5;
/** The bike's nose, ahead of the eye (m): the door's checked there. */
const REACH = 2.5;
/** A clip: speed kept, how far the door kicks back up, how quick (s), the red flash. */
const CLIP = { keep: 0.35, floor: 10, rebound: 3.6, up: 0.12, lockout: 0.6, shake: 0.5, dark: 0.4 };
/** The squeeze: the view lifts to the door's edge and widens as it comes over (so the edge sweeps close through the top of the frame), a hard shadow crosses the rider as it passes, a clip kicks the view down; `lead`/`after` s round contact. */
const SQUEEZE = { lead: 0.5, full: 0.14, hold: -0.1, after: 0.55, pitch: 11, fov: 9, kick: 13, shade: 0.9, dark: 0.55 };
/** The air clearing for a gate: seconds before contact it starts, after it lingers, and how fast it comes and goes (per s). */
const CRISP = { lead: 2.4, after: 0.7, in: 3, out: 1.6 };
/** The first gate's teaching: the speed the ride slows to down to it (m/s), and how long before the door starts the ghost presses (s). */
const TEACH = { speed: 28, lead: 0.74, pixel: 2 };

/** The work table that stands in the armoury's lane: once the weapons are taken it's dragged off to the side (s after the grab; seconds it takes; how far, m), clear before the bike's off. */
const BENCH = { start: 0.12, seconds: 1.0, shift: 7.5 };
/** How hard it stops for the armoury (m/s²), rather than the doors' long last creep. */
const HALT = 13;
const SPIRAL_VIEW: BossView = { look: 15, fov: 84, pitch: 6.5 };
/** On a tall, narrow screen the bend's gate would sit off its left edge: it looks further into the bend. */
const SPIRAL_VIEW_NARROW: BossView = { look: 28, fov: 84, pitch: 6.5 };
const SPIRAL_BASE = { fov: 84, pitch: 6.5 };
const SPIRAL_BASE_NARROW = { fov: 84, pitch: 6.5 };
/** How long the weapons are held out before it takes them for you (s). */
const AUTO_TAKE = 4.5;
const SHUTTER = { rise: 8, seconds: 1, after: 0.4 };
/** How far short of the exit shutter it goes (m), and how far it's flung (m/s). */
const BLOW = { short: 15, speed: 68, burst: 42 };

const SOUNDS = [
  'gate-slam-1',
  'gate-slam-2',
  'gate-slam-3',
  'floor-trap-1',
  'floor-trap-2',
  'hydraulic-hiss-1',
  'hydraulic-hiss-2',
  'boost-sparks-1',
  'boost-sparks-2',
  'boost-sparks-3',
  'arc-crack',
  'shutter-roll',
  'collapse-burst',
  'ram-impact-2',
  'alarm-evacuate-loop',
  'flame-burst-1',
  'taser-crackle-1',
];

type State = 'ride' | 'brake' | 'offer' | 'taking' | 'raised' | 'go' | 'blown';

/**
 * One gate's door. `wait`: hanging, the bike not yet near. `closing`: coming down (`tt` s since it started), `contact` set once the bike's at it: 'clean' if it's under, 'clip' if not.
 * `clipped`: it hit, the door's kicked back up to let it grind through, then falls behind it. `done`: shut.
 */
type Gate = {
  i: number;
  s: number;
  drop: number;
  late: number;
  /** Seconds from the door's start that it's low enough to hit (cruise or not). */
  tClip: number;
  state: 'wait' | 'closing' | 'clipped' | 'done';
  tt: number;
  /** How far down the door's foot is now (m), as drawn. */
  depth: number;
  contact: '' | 'clean' | 'clip';
  /** The door's depth when the bike reached it, and `tt` then. */
  at: number;
  atT: number;
  /** `tt` when a press was made in its window, -1 if none; a press made before the door started. */
  press: number;
  /** Seconds the door still hangs before it starts down: an early press's grace. */
  hold: number;
  early: boolean;
  ct: number;
  rise: number;
  fallT: number;
  /** `tt` and `ct` the last frame, for the moments passed. */
  was: number;
  /** Seconds to the next scrape of sparks while it grinds. */
  scrape: number;
};

const newGate = (i: number, s: number): Gate => {
  const b = GATE_BEATS[Math.min(i, GATE_BEATS.length - 1)];
  return {
    i,
    s,
    drop: b.drop,
    late: b.late,
    tClip: b.drop * Math.sqrt((CLEAR_DEPTH - HANG) / (LONG_TRAVEL - HANG)),
    state: 'wait',
    tt: 0,
    depth: HANG,
    contact: '',
    at: 0,
    atT: 0,
    press: -1,
    hold: 0,
    early: false,
    ct: 0,
    rise: 0,
    fallT: 0,
    was: 0,
    scrape: 0,
  };
};

const run = {
  state: 'ride' as State,
  t: 0,
  jumpLeft: 0,
  lockout: 0,
  earlyAt: -1e9,
  idle: 0,
  /** Seconds since the exit shutter went, -1 before. */
  blown: -1,
  shake: 0,
  /** 1 as a door slams, down to 0: the world ahead dark for a beat (squeeze()). */
  dark: 0,
  shutter: -1,
  soundIndex: 0,
  evacuate: null as (() => void) | null,
  /** Things to do on the next frame in the component, where the flipbooks are. */
  fx: [] as ((clock: number) => void)[],
  skid: 0,
  /** The gates, in order down the spiral (made as the glb's pieces are found). */
  gates: [] as Gate[],
  /** A press has been made in a gate's window: the ghost's done teaching. */
  taught: false,
  /** The ghost pointer's showing: seconds into it, -1 when it's not. */
  hint: -1,
  /** The red flash of a clip, 1 to 0. */
  flash: 0,
  /** How far the bench is dragged aside, 0 to 1, -1 before it starts. */
  bench: -1,
};

const pick = (name: string, n: number) => `${name}-${(run.soundIndex++ % n) + 1}`;

function resetRun() {
  Object.assign(run, {
    state: 'ride',
    t: 0,
    jumpLeft: 0,
    lockout: 0,
    earlyAt: -1e9,
    idle: 2,
    blown: -1,
    shake: 0,
    dark: 0,
    shutter: -1,
    skid: 0,
    taught: false,
    hint: -1,
    flash: 0,
    bench: -1,
  });
  boss.crisp = 0;
  boss.shade = 0;
  run.fx.length = 0;
  restGates();
  Object.assign(bossHands, { held: false, pose: 'bars' });
  Object.assign(bossHands.take, { drop: 0, t: -1 });
}

function stopAlarmVoice() {
  run.evacuate?.();
  run.evacuate = null;
}

// --- The road ------------------------------------------------------------------------------------------------------------------------------------------------------------

/** A place on the run's line, in the core's frame in three's axes. */
function runPoint(u: number, out: Vector3) {
  const r = ring.run;
  const last = r.points.length - 1;
  const f = Math.min(last - 0.001, Math.max(0, ((u - r.s0) / r.length) * last));
  const a = Math.floor(f);
  const t = f - a;
  const p = r.points;
  return out.set(p[a][0] + (p[a + 1][0] - p[a][0]) * t, r.heights[a] + (r.heights[a + 1] - r.heights[a]) * t, -(p[a][1] + (p[a + 1][1] - p[a][1]) * t));
}

// --- The moving pieces -----------------------------------------------------------------------------------------------------------------------------------------------------

type Mover = { mesh: InstancedMesh; index: number; rest: Matrix4 };
type Piece = {
  event: RunEvent;
  last: number;
  long: Mover[];
  short: Mover[];
  floor: Mover[];
  plate: Mover[];
  at: Vector3;
  /** A gate's state, and the door that closes its gap (a third leaf, the short one's geometry shifted across; `doorRest` is where it hangs). */
  gate: Gate | null;
  door: Mesh | null;
  doorRest: Matrix4;
  /** What the gate shows: components/three/run-gates.ts. */
  rig: Rig | null;
};
type Pieces = {
  group: Object3D;
  rigs: ReturnType<typeof makeGateRigs>;
  list: Piece[];
  kerb: Object3D | null;
  kerbStood: Quaternion;
  /** The kerb plate's time on its fall (s), as last posed. */
  kerbT: number;
  shutter: Object3D | null;
  exit: Object3D | null;
  shutterY: number;
  exitAt: Vector3;
  /** The work table in the lane, and where it stood. */
  bench: Object3D | null;
  benchZ: number;
};

const LONG_TRAVEL = 8;
/** The gap's width: the short leaf's shape, moved over by this, closes it (art/boss/assets/alarm_gate_slam.py: its y 0.1 to 5.1). */
const DOOR_SHIFT = 4.9;
const LEAF = { longRake: (2 * Math.PI) / 180, shortRake: (-2.2 * Math.PI) / 180 };
const TRAP_LIFT = (24 * Math.PI) / 180;

/** art/boss/assets/alarm_gate_slam.py's fall: how far it's come down and how raked, falling hard, landing at tl, two short bounces. */
function fall(t: number, ts: number, tl: number, bounce: number): [number, number] {
  if (t <= ts) return [0, 0];
  if (t <= tl) {
    const u = (t - ts) / (tl - ts);
    return [LONG_TRAVEL * u * u, Math.sin(Math.PI * u)];
  }
  const v = t - tl;
  if (v < 0.055) return [LONG_TRAVEL - bounce * 4 * (v / 0.055) * (1 - v / 0.055), 0];
  if (v < 0.09) {
    const w = (v - 0.055) / 0.035;
    return [LONG_TRAVEL - 0.2 * bounce * 4 * w * (1 - w), 0];
  }
  return [LONG_TRAVEL, 0];
}

/** art/boss/assets/alarm_floor_trap.py's pose: flat, up with a kick, over, settled. */
function trapLift(t: number) {
  if (t < 0.08) return 0;
  if (t < 0.5) {
    const k = (t - 0.08) / 0.42;
    return 1.08 * (1 - (1 - k) ** 3);
  }
  if (t < 0.72) {
    const k = (t - 0.5) / 0.22;
    return 1.08 - 0.08 * (k * k * (3 - 2 * k));
  }
  return 1;
}

const box = new Box3();
const size = new Vector3();
const here = new Vector3();
const each = new Matrix4();

function kindOf(mesh: InstancedMesh) {
  const name = (mesh.material as Material).name ?? '';
  const g = mesh.geometry;
  if (!g.boundingBox) g.computeBoundingBox();
  box.copy(g.boundingBox as Box3).getSize(size);
  if (/GateGlowMist/.test(name)) return size.y > 5 ? 'curtain' : 'floor';
  if (/GateLit/.test(name)) {
    if (size.y > 20) return null;
    return size.z > 6 ? 'long' : 'short';
  }
  if (/TrapLitWet/.test(name)) return (g.boundingBox as Box3).min.y < -2 ? 'plate' : null;
  return null;
}

/** Finds the pieces by where they stand: the glb's instances are re-split into cells, so its order's no guide. */
function gatherPieces(): Pieces | null {
  const moving = bossGroup('RunMoving');
  const armoury = bossGroup('Armoury');
  if (!moving || !armoury || !ring.ready) return null;
  const list: Piece[] = ring.run.events.map((event) => ({
    event,
    last: -1,
    long: [],
    short: [],
    floor: [],
    plate: [],
    at: runPoint(event.s, new Vector3()),
    gate: null,
    door: null,
    doorRest: new Matrix4(),
    rig: null,
  }));
  moving.traverse((o) => {
    const mesh = o as InstancedMesh;
    if (!mesh.isInstancedMesh) return;
    const kind = kindOf(mesh);
    if (!kind) return;
    const isGate = kind !== 'plate';
    for (let i = 0; i < mesh.count; i++) {
      mesh.getMatrixAt(i, each);
      here.setFromMatrixPosition(each);
      let best: Piece | null = null;
      let far = 30;
      for (const p of list) {
        if ((p.event.kind === 'gate') !== isGate) continue;
        const d = here.distanceTo(p.at);
        if (d < far) {
          far = d;
          best = p;
        }
      }
      if (!best) continue;
      const mover = { mesh, index: i, rest: each.clone() };
      if (kind === 'long' || kind === 'curtain') best.long.push(mover);
      else if (kind === 'short') best.short.push(mover);
      else if (kind === 'floor') best.floor.push(mover);
      else best.plate.push(mover);
    }
    // (They move 8 m: the camera's not to leave out what's come down into view.)
    if (mesh.boundingSphere) mesh.boundingSphere.radius += 10;
  });
  // The doors: where the gap is, a leaf's width of the short one's shape, shifted across by the gap's 5 m (the glb's y is three's -z).
  run.gates = [];
  const rigs = makeGateRigs();
  for (const p of list) {
    const src = p.short[0];
    if (p.event.kind !== 'gate') continue;
    p.gate = newGate(run.gates.length, p.event.s);
    run.gates.push(p.gate);
    if (!src) continue;
    const door = new Mesh(src.mesh.geometry, src.mesh.material);
    door.name = 'RunGateDoor';
    door.matrixAutoUpdate = false;
    door.frustumCulled = false;
    p.doorRest.multiplyMatrices(src.mesh.matrix, src.rest).multiply(each.makeTranslation(0, 0, DOOR_SHIFT));
    door.matrix.copy(p.doorRest);
    src.mesh.parent?.add(door);
    p.door = door;
    p.rig = rigs.make(p.gate.i, door, p.doorRest, { at: runPoint }, p.event.s, HANG, CLEAR_DEPTH, LONG_TRAVEL, REACH);
  }
  const kerb = bossGroup('Run')?.getObjectByName('City5alarm_kerb_platei') ?? null;
  const bench = armoury.getObjectByName('City5armoury_benchi') ?? null;
  const shutter = armoury.getObjectByName('City5armoury_shutteri') ?? null;
  const exit = armoury.getObjectByName('City5armoury_exit_shutteri') ?? null;
  return {
    group: moving,
    rigs,
    list,
    kerb,
    kerbStood: kerb ? kerb.quaternion.clone() : new Quaternion(),
    kerbT: Number.NEGATIVE_INFINITY,
    shutter,
    exit,
    shutterY: shutter?.position.y ?? 0,
    exitAt: exit ? exit.position.clone() : new Vector3(),
    bench,
    benchZ: bench?.position.z ?? 0,
  };
}

const d0 = new Matrix4();
const m0 = new Matrix4();
const m1 = new Matrix4();
const local = new Vector3();
const place = new Vector3();

function setMover(m: Mover, delta: Matrix4) {
  m.mesh.setMatrixAt(m.index, m0.multiplyMatrices(m.rest, delta));
  m.mesh.instanceMatrix.needsUpdate = true;
}

// The plate over the bridge's kerb (art/boss/assets/alarm_kerb_plate.py): the glb has it standing on its hinge, across the road; a moment into the alarm it falls toward the rider and bangs down as the ramp for the leap.
const KERB = { stow: (92 * Math.PI) / 180, after: 0.45, fell: 0.28, length: 9.1, across: 4.6, rise: 1.4 };
const KERB_AXIS = new Vector3(0, 0, 1);
const kerbTurn = new Quaternion();

/** The clip's angle off flat, `t` s into its fall. */
function kerbAngle(t: number) {
  if (t <= 0) return KERB.stow;
  if (t < KERB.fell) return KERB.stow * (1 - (t / KERB.fell) ** 2);
  const v = t - KERB.fell;
  if (v < 0.075) return ((5 * Math.PI) / 180) * 4 * (v / 0.075) * (1 - v / 0.075);
  if (v < 0.12) return ((1.2 * Math.PI) / 180) * 4 * ((v - 0.075) / 0.045) * (1 - (v - 0.075) / 0.045);
  return 0;
}

function poseKerb(pieces: Pieces, fx: Fx | null, clock: number) {
  const { kerb } = pieces;
  if (!kerb) return;
  // (Before the alarm, stood; a start link past it, long down.)
  const t = boss.alarm < 0 ? -1 : Math.min(1, boss.alarm - KERB.after);
  const was = pieces.kerbT;
  if (t === was) return;
  pieces.kerbT = t;
  kerb.quaternion.copy(pieces.kerbStood).multiply(kerbTurn.setFromAxisAngle(KERB_AXIS, KERB.stow - kerbAngle(t)));
  if (was >= 0 && was < KERB.fell && t >= KERB.fell) {
    bossSound('gate-slam-2', { level: 0.9 });
    bossSound('floor-trap-2', { level: 0.6 });
    run.shake = Math.max(run.shake, 0.3);
    if (!fx) return;
    // Off the corners of its far edge, on the deck, and dust from under it.
    for (const z of [-KERB.across, KERB.across]) {
      place.set(-KERB.length, -KERB.rise, z).applyQuaternion(kerb.quaternion).add(kerb.position);
      fx.sparks.spawn(clock, place.x, place.y, place.z, 0, 1, 0, 7, 7, 1);
      fx.dust.spawn(clock, place.x, place.y, place.z, 0, 1, 0, 7, 9, 0.5);
    }
  }
}

/** What the world's flipbooks are, for what happens along the road. */
type Fx = { sparks: Flip; steam: Flip; dust: Flip; arcs: Flip; all: Flip[] };

/** A leaf's foot corner (its own frame), in the core's frame, now. */
function onLeaf(m: Mover | undefined, x: number, y: number, z: number, out: Vector3) {
  if (!m) return out.setScalar(0);
  m.mesh.getMatrixAt(m.index, m1);
  return out.set(x, y, z).applyMatrix4(m1);
}

function gateSlam(p: Piece, fx: Fx, clock: number) {
  const SPARK = 8.5;
  const corners: [Mover | undefined, number][] = [
    [p.long[0], 2.1],
    [p.long[0], -3.85],
    [p.short[0], -2.3],
    [p.short[0], 2.25],
  ];
  for (const [i, [m, z]] of corners.entries()) {
    onLeaf(m, -0.95, 0.05, z, place);
    fx.sparks.spawn(clock, place.x, place.y, place.z, 0, 1, 0, SPARK, SPARK, 1, 0, i * 0.03);
  }
  // Steam from under the foot of each leaf, along the sill and at the rider, a little dust where they land.
  for (const [m, z] of [
    [p.long[0], 2.1],
    [p.short[0], -2.3],
  ] as [Mover | undefined, number][]) {
    onLeaf(m, -1.2, 0.3, z, place);
    if (!m) continue;
    local.set(-1, 0.18, z > 0 ? 0.35 : -0.35).transformDirection(m1);
    fx.steam.spawn(clock, place.x, place.y, place.z, local.x, local.y, local.z, 14, 7, 0.5);
    fx.dust.spawn(clock, place.x, place.y, place.z, 0, 1, 0, 6, 8, 0.5);
  }
}

function gateVent(p: Piece, fx: Fx, clock: number) {
  // The rams' venting, at the head of each leaf's rod.
  for (const m of [p.long[0], p.short[0]]) {
    onLeaf(m, -1.2, 12.5, 0, place);
    if (!m) continue;
    local.set(-1, -0.3, 0).transformDirection(m1);
    fx.steam.spawn(clock, place.x, place.y, place.z, local.x, local.y, local.z, 9, 4.5, 0.55);
  }
}

function trapKick(p: Piece, fx: Fx, clock: number) {
  const m = p.plate[0];
  if (!m) return;
  // Off the plate's far corners, and steam up out of the pit under it.
  for (const z of [2.4, -2.4]) {
    onLeaf(m, 8, -0.05, z, place);
    fx.sparks.spawn(clock, place.x, place.y, place.z, 0, 1, 0, 6, 6, 1, 0, 0.1);
  }
  onLeaf(m, 5, 0.1, 0, place);
  fx.steam.spawn(clock, place.x, place.y, place.z, 0, 1, 0, 9, 5, 0.35, 0, 0.05);
  onLeaf(m, 0.5, 0.1, 0, place);
  fx.steam.spawn(clock, place.x, place.y, place.z, 0, 1, 0.1, 7, 4, 0.28, 0, 0.15);
}

function scrubPieces(pieces: Pieces, u: number) {
  for (const p of pieces.list) {
    const g = p.gate;
    if (g) {
      // (Posed from the gate's own clock, not the road: only when something's changed.)
      const key = g.state === 'done' ? 1e6 + g.depth : g.tt * 1000 + g.depth;
      if (key === p.last) continue;
      p.last = key;
      const x = (g.tt * 0.78) / g.drop;
      const [dl, rl] = fall(x, 0.12, 0.78, 0.38);
      const [ds, rs] = fall(x, 0.18, 0.84, 0.3);
      d0.makeRotationX(LEAF.longRake * rl).setPosition(0, -dl, 0);
      for (const m of p.long) setMover(m, d0);
      // (One that sticks part way: `jam`.)
      d0.makeRotationX(LEAF.shortRake * rs).setPosition(0, -ds * (p.event.jam ?? 1), 0);
      for (const m of p.short) setMover(m, d0);
      d0.makeTranslation(0, 0.5 * Math.min(1, Math.max(0, (x - 0.4) / 0.3)), 0);
      for (const m of p.floor) setMover(m, d0);
      if (p.door) {
        d0.makeTranslation(0, -g.depth, 0);
        p.door.matrix.multiplyMatrices(p.doorRest, d0);
      }
      continue;
    }
    const [w0, w1] = p.event.window;
    const t = Math.min(1, Math.max(0, (u - w0) / (w1 - w0)));
    if (t === p.last) continue;
    const was = p.last;
    p.last = t;
    d0.makeRotationZ(TRAP_LIFT * trapLift(t));
    for (const m of p.plate) setMover(m, d0);
    if (was >= 0 && was < 0.08 && t >= 0.08) {
      bossSound(pick('floor-trap', 2), { level: 0.9 });
      const fx = current.fx;
      if (fx) run.fx.push((clock) => trapKick(p, fx, clock));
    }
  }
}

function restPieces(pieces: Pieces) {
  for (const p of pieces.list) p.last = -1;
  restGates();
  if (pieces.bench) pieces.bench.position.z = pieces.benchZ;
  if (pieces.shutter) pieces.shutter.position.y = pieces.shutterY;
  if (pieces.exit) {
    pieces.exit.visible = true;
    pieces.exit.position.copy(pieces.exitAt);
    pieces.exit.rotation.set(0, 0, 0);
  }
}

// --- The gates ---------------------------------------------------------------------------------------------------------------------------------------------------------------

function restGates() {
  run.gates = run.gates.map((g) => newGate(g.i, g.s));
  const pieces = current.pieces;
  if (!pieces) return;
  let i = 0;
  for (const p of pieces.list) if (p.gate) p.gate = run.gates[i++];
}

/** The door's foot corner (its own frame), in the core's frame, now. */
function onDoor(p: Piece, x: number, y: number, z: number, out: Vector3) {
  return out.set(x, y, z).applyMatrix4(p.door?.matrix ?? p.doorRest);
}

/** Sparks off the door's foot, along its width: `n` bursts at about `size` m. */
function doorSparks(p: Piece, fx: Fx, clock: number, size: number, n = 3, lift = 0, dir = 1) {
  for (let k = 0; k < n; k++) {
    onDoor(p, -0.9, 0.05, -2.2 + (k * 4.4) / Math.max(1, n - 1), place);
    fx.sparks.spawn(clock, place.x, place.y + lift, place.z, 0, dir, 0, size, size, 1, 0, k * 0.025);
  }
}

/** The bike's under the door in time: a rush of sparks off the foot as it goes by, the slam to come right behind. */
function cleanPass(p: Piece) {
  run.shake = Math.max(run.shake, 0.3);
  bossHands.sputter = 1;
  bossSound('boost-sparks-2', { level: 0.8 });
  bossSound('arc-crack', { level: 0.5 });
  const fx = current.fx;
  if (!fx) return;
  run.fx.push((clock) => {
    doorSparks(p, fx, clock, 7, 3, 0.15);
    for (const ahead of [-2, 1.5]) {
      runPoint(boss.u + ahead, place);
      fx.sparks.spawn(clock, place.x, place.y + 0.2, place.z, 0, 1, 0, 5, 5, 1);
    }
  });
}

/** It hit: a hard jolt, sparks, most of the speed gone, the red flash. The door kicks back up to let it grind under (stepGates). */
function clip(p: Piece) {
  const d = ride.drive;
  d.speed = Math.max(CLIP.floor, d.speed * CLIP.keep);
  run.jumpLeft = 0;
  run.lockout = Math.max(run.lockout, CLIP.lockout);
  run.flash = 1;
  run.shake = Math.max(run.shake, CLIP.shake);
  bossHands.sputter = 1;
  bossSound('ram-impact-2', { level: 1 });
  bossSound('gate-slam-1', { level: 0.7 });
  bossSound('arc-crack', { level: 0.8 });
  const fx = current.fx;
  if (!fx) return;
  run.fx.push((clock) => {
    doorSparks(p, fx, clock, 11, 3, 0, -1);
    runPoint(boss.u + 1.5, place);
    fx.sparks.spawn(clock, place.x, place.y + 0.4, place.z, 0, 1, 0, 10, 10, 1);
    fx.arcs.spawn(clock, place.x, place.y + 1.2, place.z, 0, 1, 0, 6, 8, 0.6, 0.2);
    fx.dust.spawn(clock, place.x, place.y + 0.1, place.z, 0, 1, 0, 6, 8, 0.5);
  });
}

/** Where each door is, each frame: the clock from when it starts, and what the bike does to it. */
function stepGates(dt: number, u: number) {
  const pieces = current.pieces;
  const d = ride.drive;
  if (!pieces) return;
  for (const p of pieces.list) {
    const g = p.gate;
    if (!g) continue;
    const near = g.s - REACH;
    switch (g.state) {
      case 'wait': {
        // (A start link past it: shut, and quiet.)
        if (u > g.s + 1) {
          g.state = 'done';
          g.tt = 99;
          g.depth = LONG_TRAVEL;
          g.contact = 'clean';
          break;
        }
        const speed = Math.max(d.speed, 10);
        if ((near - u) / speed > g.tClip + g.late) break;
        g.state = 'closing';
        g.tt = 0;
        g.was = 0;
        g.depth = HANG;
        // (Pressed a moment too soon: it still counts. The door hangs that much longer before it comes, which is what the lurch would have bought.)
        if (performance.now() - run.earlyAt < EARLY_GRACE * 1000) {
          g.hold = g.late + 0.1;
          g.press = 0;
          run.taught = true;
        }
        bossSound(pick('hydraulic-hiss', 2), { level: 0.7 });
        const fx = current.fx;
        if (fx) run.fx.push((clock) => gateVent(p, fx, clock));
        break;
      }
      case 'closing':
      case 'clipped': {
        g.was = g.tt;
        if (g.hold > 0) g.hold -= dt;
        else g.tt += dt;
        if (g.state === 'closing') {
          g.depth = HANG + ((LONG_TRAVEL - HANG) * fall(g.tt, 0, g.drop, 0.25)[0]) / LONG_TRAVEL;
          if (!g.contact && u >= near) {
            g.contact = g.depth >= CLEAR_DEPTH ? 'clip' : 'clean';
            g.at = g.depth;
            g.atT = g.tt;
            if (g.contact === 'clip') {
              g.state = 'clipped';
              g.ct = 0;
              g.rise = 0;
              g.fallT = 0;
              clip(p);
            } else cleanPass(p);
          }
        } else {
          // Kicked back up, held while the bike grinds under it, then down behind it, hard.
          g.ct += dt;
          // The door's edge scrapes along the bike as it grinds under: a stream of sparks off its foot.
          g.scrape -= dt;
          if (g.fallT === 0 && g.scrape <= 0) {
            g.scrape = 0.07;
            const fx = current.fx;
            if (fx) run.fx.push((clock) => doorSparks(p, fx, clock, 7, 2, 0, -1));
          }
          if (g.fallT === 0) {
            g.rise = Math.min(1, g.ct / CLIP.up);
            g.depth = g.at - CLIP.rebound * (1 - (1 - g.rise) ** 2);
            if (u > g.s + 3 || g.ct > 2) g.fallT = 1e-6;
          } else {
            g.fallT += dt;
            const k = Math.min(1, g.fallT / 0.2);
            const low = g.at - CLIP.rebound;
            g.depth = low + (LONG_TRAVEL - low) * k * k;
            if (k >= 1) {
              g.state = 'done';
              g.depth = LONG_TRAVEL;
              slam(p, 1);
            }
          }
        }
        // The leaves land with a bang, and the door with them.
        if (g.was < g.drop && g.tt >= g.drop) slam(p, g.state === 'closing' ? 1 : 0.5);
        if (g.state === 'closing' && g.contact && g.tt >= g.drop + 0.4) {
          g.state = 'done';
          g.depth = LONG_TRAVEL;
        }
        break;
      }
      default:
        break;
    }
  }
}

function slam(p: Piece, level: number) {
  bossSound(pick('gate-slam', 3), { level });
  run.shake = Math.max(run.shake, 0.18 + 0.12 * level);
  // (The air it shoves: a lurch of the lens, and dust blown on past the rider.)
  boss.view.fov -= 3 * level;
  run.dark = 1;
  const fx = current.fx;
  if (!fx) return;
  run.fx.push((clock) => {
    for (const ahead of [-3, 4]) {
      runPoint(boss.u + ahead, place);
      fx.dust.spawn(clock, place.x, place.y + 0.2, place.z, 0, 1, 0, 7, 9, 0.5);
    }
    gateSlam(p, fx, clock);
    if (level >= 1) doorSparks(p, fx, clock, 8.5, 3);
  });
}

// --- The boost ---------------------------------------------------------------------------------------------------------------------------------------------------------

/** The rocket button, Space or a tap on the run: a spit of sparks and a lurch of 10 m, then nothing for a moment: enough to get under a gate that's closing. At the armoury's halt, it takes the weapons. */
function pressBoost() {
  if (run.state === 'offer') {
    takeWeapons();
    return;
  }
  ride.ghost.denied = 1;
  if (run.state !== 'ride') return;
  if (run.lockout > 0) {
    bossHands.sputter = Math.max(bossHands.sputter, 0.2);
    return;
  }
  // (Which door's it for: the next one, if it's started closing; one pressed before it starts is wasted, its lockout and all.)
  const gate = run.gates.find((g) => g.state === 'wait' || (g.state === 'closing' && !g.contact));
  if (gate?.state === 'closing') {
    gate.press = gate.tt;
    run.taught = true;
  } else if (gate) {
    gate.early = true;
    run.earlyAt = performance.now();
  }
  const u = boss.u;
  const { s_helix0, s_helix1 } = ring.run.marks;
  const onSpiral = u > s_helix0 && u < s_helix1 - 15;
  bossHands.sputter = 1;
  bossSound(pick('boost-sparks', 3), { level: 0.9 });
  bossSound('arc-crack', { level: 0.4 });
  run.lockout = onSpiral ? MISFIRE.lockout : 0.5;
  if (onSpiral) {
    run.jumpLeft = MISFIRE.metres;
    boss.view.fov += MISFIRE.kickFov;
    run.shake = Math.max(run.shake, 0.22);
    // Out in the road ahead too, past before they've gone.
    run.fx.push((clock) => {
      const fx = current.fx;
      if (!fx) return;
      for (const ahead of [7, 13]) {
        runPoint(boss.u + ahead, place);
        fx.sparks.spawn(clock, place.x, place.y + 0.1, place.z, 0, 1, 0, 6, 6, 1);
      }
    });
  }
}

// --- The armoury ---------------------------------------------------------------------------------------------------------------------------------------------------------

function takeWeapons() {
  if (run.state !== 'offer') return;
  run.state = 'taking';
  run.t = 0;
  bossHands.take.t = 0;
  bossHands.pose = 'raised';
  bossSound('ram-impact-2', { level: 0.35 });
}

function stepHalt(dt: number, u: number) {
  const d = ride.drive;
  const stop = ring.run.stop.s;
  run.t += dt;
  switch (run.state) {
    case 'ride': {
      const left = stop - u;
      if (boss.going && left < (d.speed * d.speed) / (2 * HALT) + 1) {
        run.state = 'brake';
        bossSound('hydraulic-hiss-1', { level: 0.8 });
      }
      break;
    }
    case 'brake': {
      const left = Math.max(0, stop - u);
      // (Hard all the way: the doors' stop creeps over its last 40 m, which is why boss.stop only takes over at the very end.)
      boss.cruise = Math.sqrt(2 * HALT * left);
      run.skid -= dt;
      if (run.skid <= 0 && d.speed > 12) {
        run.skid = 0.22;
        run.fx.push((clock) => {
          const fx = current.fx;
          if (!fx) return;
          runPoint(boss.u + 6 + d.speed * 0.2, place);
          fx.sparks.spawn(clock, place.x + (Math.random() - 0.5), place.y + 0.05, place.z + (Math.random() - 0.5), 0, 1, 0, 2.6, 2.6, 0.8, 0.6);
        });
      }
      if (left < 0.5 || (d.speed < 1 && left < 3)) {
        d.s += left;
        d.speed = 0;
        boss.stop = stop;
        run.state = 'offer';
        run.t = 0;
        bossSound('hydraulic-hiss-2', { level: 0.8 });
      }
      break;
    }
    case 'offer': {
      boss.stop = stop;
      bossHands.take.drop = Math.min(1, run.t / 0.55);
      bossCue('TAKE');
      if (run.t > AUTO_TAKE) takeWeapons();
      break;
    }
    case 'taking': {
      boss.stop = stop;
      if (bossHands.take.t >= TAKE.reach) bossHands.take.drop = Math.max(0, bossHands.take.drop - dt / 0.35);
      if (bossHands.take.t >= TAKE.reach && bossHands.take.t - dt < TAKE.reach) {
        bossSound('gate-slam-1', { level: 0.3 });
        bossSound('taser-crackle-1', { level: 0.5 });
        bossSound('flame-burst-1', { level: 0.3 });
      }
      if (bossHands.take.t >= TAKE.back) {
        run.state = 'raised';
        run.t = 0;
      }
      break;
    }
    case 'raised': {
      boss.stop = stop;
      bossHands.take.drop = Math.max(0, bossHands.take.drop - dt / 0.35);
      if (run.t >= BENCH.start && run.bench < 0) {
        run.bench = 0;
        bossSound('ram-impact-2', { level: 0.4 });
      }
      if (run.t >= SHUTTER.after && run.shutter < 0) {
        run.shutter = 0;
        bossSound('shutter-roll', { level: 0.9 });
      }
      if (run.t >= SHUTTER.after + SHUTTER.seconds) {
        run.state = 'go';
        run.t = 0;
        boss.stop = Number.POSITIVE_INFINITY;
        boss.cruise = null;
        bossHands.pose = 'bars';
        d.cruise = true;
        d.speed = Math.max(d.speed, 10);
      }
      break;
    }
    case 'go': {
      if (bossScene.ready.arena && u >= ring.run.marks.s_exit - BLOW.short) blowExit();
      break;
    }
    default:
      break;
  }
}

function blowExit() {
  run.state = 'blown';
  run.blown = 0;
  run.shake = 0.5;
  boss.arenaShown = true;
  for (const name of PHASE_TABLE.one.groups) showGroup(name, true);
  const d = ride.drive;
  d.speed = Math.max(d.speed, BLOW.burst);
  d.land = 1;
  bossSound('collapse-burst', { level: 1 });
  bossSound('ram-impact-2', { level: 1 });
  bossSound('gate-slam-2', { level: 0.9 });
  stopAlarmVoice();
  run.fx.push((clock) => {
    const fx = current.fx;
    const pieces = current.pieces;
    if (!fx || !pieces?.exit) return;
    const a = pieces.exitAt;
    // All round the frame, and the cold through it.
    for (const [x, y, z, s] of [
      [0, 0.4, 10, 11],
      [0, 0.4, -10, 11],
      [0, 0.4, 3, 9],
      [0, 0.4, -3, 9],
      [0, 8, 9, 8],
      [0, 8, -9, 8],
    ]) {
      fx.sparks.spawn(clock, a.x + x, a.y + y, a.z + z, 0, 1, 0, s, s, 0.8, 1.1, Math.random() * 0.06);
    }
    for (const z of [-7, 0, 7]) fx.dust.spawn(clock, a.x - 2, a.y, a.z + z, 0, 1, 0, 10, 14, 0.6, 1.4);
    fx.arcs.spawn(clock, a.x + 3, a.y + 4, a.z, 0, 1, 0, 22, 30, 0.7, 0.28);
    for (const z of [-9, 9]) {
      fx.steam.spawn(clock, a.x - 1, a.y + 4, a.z + z, -1, 0.1, z > 0 ? -0.5 : 0.5, 18, 9, 0.8);
    }
  });
}

// --- Registered ---------------------------------------------------------------------------------------------------------------------------------------------------------

function enterShared() {
  ride.boostPress = pressBoost;
}

definePhase('run', 'run', {
  enter() {
    resetRun();
    enterShared();
    for (const s of SOUNDS) preloadBossSound(s);
    stopAlarmVoice();
    run.evacuate = bossSound('alarm-evacuate-loop', { loop: true, level: 0.32 });
    current.dirty = true;
  },
  update(dt, u) {
    stepRun(dt, u);
  },
  exit(to) {
    boss.crisp = 0;
    // (A slam's dark mid-fade as the run ends isn't left on the ring's light.)
    boss.shade = 0;
    if (!to) stopAlarmVoice();
  },
});

definePhase('armoury', 'run', {
  enter(why) {
    if (why === 'start') {
      resetRun();
      for (const s of SOUNDS) preloadBossSound(s);
      current.dirty = true;
    }
    enterShared();
  },
  update(dt, u) {
    stepRun(dt, u);
  },
  exit(to) {
    if (!to) stopAlarmVoice();
  },
});

definePhase('one', 'run', {
  enter(why) {
    if (why === 'advance') {
      // (The burst's own fire and sound: it's gone by now, unless it somehow wasn't.)
      if (run.blown < 0) blowExit();
    } else {
      run.blown = 99;
      stopAlarmVoice();
    }
  },
  exit() {
    stopAlarmVoice();
  },
});

/** The run and the armoury, each frame, in the ride's own update. */
function stepRun(dt: number, u: number) {
  const d = ride.drive;
  // The lurch: quick, not a cut.
  if (run.jumpLeft > 0) {
    const ds = Math.min(run.jumpLeft, (MISFIRE.metres / MISFIRE.seconds) * dt);
    d.s += ds;
    run.jumpLeft -= ds;
  }
  run.lockout = Math.max(0, run.lockout - dt);
  // It sputters by itself, too, down the spiral.
  const { s_helix0, s_helix1 } = ring.run.marks;
  if (run.state === 'ride' && u > s_helix0 && u < s_helix1) {
    run.idle -= dt;
    if (run.idle <= 0) {
      run.idle = 2.2 + Math.random() * 3;
      bossHands.sputter = Math.max(bossHands.sputter, 0.35);
      bossSound(pick('boost-sparks', 3), { level: 0.28 });
    }
  }
  // Down the spiral it looks a little into the bend, as the concept and the blockout's stills do, or the gates come in off the frame's edge.
  const spiral = u > s_helix0 - 10 && u < s_helix1 - 25;
  const view = typeof window !== 'undefined' && window.innerWidth < window.innerHeight * 0.8 ? SPIRAL_VIEW_NARROW : SPIRAL_VIEW;
  if (spiral && (!boss.look || boss.look === SPIRAL_VIEW || boss.look === SPIRAL_VIEW_NARROW)) boss.look = view;
  else if (!spiral && (boss.look === SPIRAL_VIEW || boss.look === SPIRAL_VIEW_NARROW)) boss.look = null;
  stepGates(dt, u);
  clearAir(dt, u);
  squeeze(dt, u);
  teachGate(dt, u);
  stepHalt(dt, u);
}

/** The view's lift to the door as it comes over, the shadow across the rider, the kick of a clip, and the dark that follows a slam. */
function squeeze(dt: number, u: number) {
  const view = boss.look === SPIRAL_VIEW || boss.look === SPIRAL_VIEW_NARROW ? boss.look : null;
  const base = view === SPIRAL_VIEW_NARROW ? SPIRAL_BASE_NARROW : SPIRAL_BASE;
  const speed = Math.max(ride.drive.speed, 10);
  let w = 0;
  let kick = 0;
  let shade = 0;
  if (run.state === 'ride') {
    for (const g of run.gates) {
      const t = (g.s - REACH - u) / speed;
      if (t > SQUEEZE.lead || t < -SQUEEZE.after) continue;
      const up = smoothstep(SQUEEZE.lead, SQUEEZE.full, t) * (1 - smoothstep(SQUEEZE.hold, -SQUEEZE.after, t));
      const clipped = g.state === 'clipped' || (g.state === 'done' && g.contact === 'clip');
      const hit = clipped ? Math.exp(-g.ct * 5) : 0;
      w = Math.max(w, up * (1 - hit));
      kick = Math.max(kick, hit);
      // (Overhead: the door's two metres or so over the rider, a tenth of a second at speed.)
      shade = Math.max(shade, SQUEEZE.shade * Math.exp(-(((t + 0.07) / 0.05) ** 2)));
    }
  }
  run.dark = Math.max(0, run.dark - dt * 1.7);
  boss.shade = Math.max(shade, SQUEEZE.dark * run.dark);
  if (view) {
    view.pitch = base.pitch - SQUEEZE.pitch * w + SQUEEZE.kick * kick;
    view.fov = base.fov + SQUEEZE.fov * w - 8 * kick;
    boss.lookRate = w > 0.002 || kick > 0.002 ? 10 : 2.2;
  }
}

/** The air clears for a gate (boss.crisp): up from CRISP.lead s short of the door, back down a moment after it's passed, so what the rider has to read is sharp then and it's all murk and smear again after. */
function clearAir(dt: number, u: number) {
  const speed = Math.max(ride.drive.speed, 10);
  let want = 0;
  if (run.state === 'ride') {
    for (const g of run.gates) {
      const t = (g.s - REACH - u) / speed;
      if (t < CRISP.lead && t > -CRISP.after) want = 1;
    }
  }
  boss.crisp += (want - boss.crisp) * (1 - Math.exp(-dt * (want > boss.crisp ? CRISP.in : CRISP.out)));
}

/** The first gate teaches it: slowed a little down to it, and the ghost of a pointer pressing the boost for it, till one press is made (and again at the next gates, if not). */
function teachGate(dt: number, u: number) {
  const first = run.gates[0];
  const { s_helix0 } = ring.run.marks;
  if (run.state === 'ride' && first && u > s_helix0 - 4 && u < first.s + 8) boss.cruise = TEACH.speed;
  else if (boss.cruise === TEACH.speed) boss.cruise = null;
  // The ghost: from just short of the door's start, till the bike's at it (or it's pressed).
  const next = run.gates.find((g) => g.state === 'wait' || (g.state === 'closing' && !g.contact));
  let want = false;
  if (next && !run.taught && run.state === 'ride') {
    const speed = Math.max(ride.drive.speed, 10);
    const toStart = (next.s - REACH - u) / speed - (next.tClip + next.late);
    want = toStart <= TEACH.lead && (next.state === 'closing' || toStart > -1);
  }
  run.hint = want ? (run.hint < 0 ? 0 : run.hint + dt) : -1;
}

// --- Drawn ---------------------------------------------------------------------------------------------------------------------------------------------------------------

/** What's up now: the component's, read by the steps above. */
const current = {
  pieces: null as Pieces | null,
  fx: null as Fx | null,
  dirty: false,
  lamps: [] as MeshStandardMaterial[],
};

const BRACKET_STYLE = (() => {
  const c = '#ff3a3a';
  const t = 4;
  const l = '22%';
  const parts = [
    `linear-gradient(${c},${c}) 0 0/${l} ${t}px`,
    `linear-gradient(${c},${c}) 0 0/${t}px ${l}`,
    `linear-gradient(${c},${c}) 100% 0/${l} ${t}px`,
    `linear-gradient(${c},${c}) 100% 0/${t}px ${l}`,
    `linear-gradient(${c},${c}) 0 100%/${l} ${t}px`,
    `linear-gradient(${c},${c}) 0 100%/${t}px ${l}`,
    `linear-gradient(${c},${c}) 100% 100%/${l} ${t}px`,
    `linear-gradient(${c},${c}) 100% 100%/${t}px ${l}`,
  ];
  return parts.map((p) => `${p} no-repeat`).join(',');
})();

/** The press: real buttons over the two weapons while they're held out (a press on either), a corner bracket on each, as the ride's own hit areas are kept over the bike's controls. */
function makeTakeButtons() {
  const buttons = [0, 1].map(() => {
    const b = document.createElement('button');
    b.type = 'button';
    b.setAttribute('aria-label', 'Take the weapons');
    Object.assign(b.style, {
      position: 'fixed',
      left: '0',
      top: '0',
      zIndex: '16',
      visibility: 'hidden',
      cursor: 'pointer',
      touchAction: 'none',
      outline: 'none',
      border: 'none',
      padding: '0',
      background: BRACKET_STYLE,
      filter: 'drop-shadow(0 0 6px #ff2238)',
    });
    b.addEventListener('pointerdown', (e) => {
      e.preventDefault();
      takeWeapons();
    });
    b.addEventListener('click', () => takeWeapons());
    document.body.appendChild(b);
    b.animate([{ opacity: 1 }, { opacity: 0.35 }], { duration: 420, iterations: Number.POSITIVE_INFINITY, direction: 'alternate', easing: 'steps(3)' });
    return b;
  });
  return {
    update() {
      const o = bossHands.offered;
      for (const [i, b] of buttons.entries()) {
        const shown = o.shown && run.state === 'offer';
        const was = b.style.visibility !== 'hidden';
        if (shown !== was) {
          b.style.visibility = shown ? 'visible' : 'hidden';
          if (shown && i === 0) b.focus({ preventScroll: true });
        }
        if (!shown) continue;
        const x = i === 0 ? o.rx : o.lx;
        const y = i === 0 ? o.ry : o.ly;
        b.style.transform = `translate(${Math.round(x - o.hw)}px, ${Math.round(y - o.hh)}px)`;
        b.style.width = `${Math.round(o.hw * 2)}px`;
        b.style.height = `${Math.round(o.hh * 2)}px`;
      }
    },
    remove() {
      for (const b of buttons) b.remove();
    },
  };
}

/** The ghost of a pointer pressing the boost, which shows what a gate wants; and the red flash of a clip. Over the scene on a canvas of their own (chunky pixels; the scene's blur would smear them). */
function makeHint() {
  const canvas = document.createElement('canvas');
  canvas.setAttribute('aria-hidden', 'true');
  Object.assign(canvas.style, {
    position: 'fixed',
    inset: '0',
    width: '100%',
    height: '100%',
    pointerEvents: 'none',
    zIndex: '15',
    imageRendering: 'pixelated',
  });
  const flash = document.createElement('div');
  flash.setAttribute('aria-hidden', 'true');
  Object.assign(flash.style, {
    position: 'fixed',
    inset: '0',
    pointerEvents: 'none',
    zIndex: '15',
    opacity: '0',
    background: 'radial-gradient(ellipse at 50% 58%, rgba(255,24,32,0) 22%, rgba(255,24,32,0.5) 68%, rgba(255,12,24,0.88) 100%)',
  });
  // (A clip's beat of dark: the hit's read by the kick and the red at the edges, then the light going, not by a white-out.)
  const dark = document.createElement('div');
  dark.setAttribute('aria-hidden', 'true');
  Object.assign(dark.style, { position: 'fixed', inset: '0', pointerEvents: 'none', zIndex: '15', opacity: '0', background: '#050101' });
  document.body.append(canvas, flash, dark);
  const g = canvas.getContext('2d') as CanvasRenderingContext2D;
  let drawn = false;
  return {
    update() {
      flash.style.opacity = run.flash > 0.01 ? String(run.flash * run.flash) : '0';
      dark.style.opacity = run.flash > 0.01 ? String(CLIP.dark * run.flash ** 1.5) : '0';
      const k = TEACH.pixel;
      const w = Math.ceil(window.innerWidth / k);
      const h = Math.ceil(window.innerHeight / k);
      if (canvas.width !== w || canvas.height !== h) {
        canvas.width = w;
        canvas.height = h;
        drawn = true;
      }
      if (run.hint < 0) {
        if (drawn) g.clearRect(0, 0, w, h);
        drawn = false;
        return;
      }
      g.clearRect(0, 0, w, h);
      drawn = true;
      // On the boost's button, where it is on the screen (or where the thumb would be, if it's not up).
      const b = ride.boostScreen;
      const x = (b.shown ? b.x : window.innerWidth * 0.62) / k;
      const y = (b.shown ? b.y : window.innerHeight * 0.84) / k;
      const turn = ghostTurn(run.hint, x - 60 / k, y - 70 / k, x, y, 14, GHOST_CLICK);
      if (!turn) return keepLesson();
      // (The run's slowed for the first door by its own speed: TEACH. Dimmed less: the door it's for is ahead, and has to be seen closing.)
      showLesson(turn.x * k, turn.y * k, x * k, y * k, 1, 0.45);
      drawGhostPress(g, turn.x, turn.y, turn.since);
      drawGhostPointer(g, turn.x, turn.y, turn.pose, 0.92 * turn.alpha, fingerPoints(), '#ffeed6');
    },
    remove() {
      canvas.remove();
      flash.remove();
      dark.remove();
    },
  };
}

async function loadFx(gl: WebGLRenderer, parent: Group, camera: Parameters<typeof precompile>[2], world: Parameters<typeof precompile>[3]): Promise<Fx> {
  // (None of them over the eye: they fade out as they come close.)
  const sparks = new Flip('sparks-burst', 32, gl, 8, 9);
  const steam = new Flip('steam-jet', 16, gl, 7, 7);
  const dust = new Flip('dust-burst', 8, gl, 7, 9);
  const arcs = new Flip('arc-burst', 2, gl, 9, 12);
  const all = [sparks, steam, dust, arcs];
  for (const f of all) parent.add(f.mesh);
  await Promise.all(all.map((f) => f.ready));
  await precompile(gl, parent, camera, world).catch(() => {});
  return { sparks, steam, dust, arcs, all };
}

const near = (u: number) => sections.spliced && u > sections.hallFrom;

// What its wet steel reflects, down here: red lamps and the dark. (The boss's own environment is the cathedral's cold, which the deck showed as blue pools.)
let runEnvironment: Texture | null = null;
function runEnvMap(gl: WebGLRenderer) {
  if (runEnvironment) return runEnvironment;
  const scene = new Scene();
  scene.add(new Mesh(new BoxGeometry(20, 20, 20), new MeshBasicMaterial({ color: new Color(0.012, 0.003, 0.003), side: BackSide })));
  const panel = (w: number, h: number, colour: Color, x: number, y: number, z: number, rx = 0) => {
    const m = new Mesh(new BoxGeometry(w, h, 0.1), new MeshBasicMaterial({ color: colour }));
    m.position.set(x, y, z);
    m.rotation.x = rx;
    scene.add(m);
  };
  // (Its lamps, one and one along each side, up over the road: a wet floor shows them as streaks, not a wash.)
  for (const x of [-7, 0, 7]) {
    panel(1.6, 1.4, new Color(1, 0.08, 0.05).multiplyScalar(3.2), x, 2.2, 9.5);
    panel(1.6, 1.4, new Color(1, 0.08, 0.05).multiplyScalar(3.2), x + 3, 2.2, -9.5);
  }
  panel(4, 4, new Color(1, 0.09, 0.05).multiplyScalar(1.2), 0, 9.6, 0, Math.PI / 2);
  panel(0.6, 1.4, new Color(0.7, 0.85, 1).multiplyScalar(2.5), 9.5, 1.6, 0);
  const pmrem = new PMREMGenerator(gl);
  runEnvironment = pmrem.fromScene(scene, 0.02).texture;
  pmrem.dispose();
  return runEnvironment;
}

/** Where the gates' mist fades out by distance from the eye (m): clear of it by `near`, all of it by `far`. */
const MIST_FADE = { near: 6, far: 26 };

/** How much of each of its lit materials' own light, against the site's grade (which is darker than its bakes' stills); the wet ones reflect more. */
const LIFT: [RegExp, number, number][] = [
  [/SpiralDeckWet/, 1.7, 1.1],
  [/ServiceRoadWet/, 1.5, 1],
  [/BossGateLit/, 1.5, 0.6],
  [/TrapLitWet/, 2.3, 1],
  [/TrapGrate/, 2, 0.6],
  [/SpiralWall/, 1.35, 0.5],
  [/SpiralRail/, 1.4, 0.5],
  [/RunTunnelWet/, 1.3, 0.7],
  [/FloorWet/, 1.15, 1],
  [/GateGlowMist/, 1.9, 0],
];

/** Dressed for the run; and the alarm's lamps, which pulse. */
function dressRun(gl: WebGLRenderer) {
  const env = runEnvMap(gl);
  const lamps = new Set<MeshStandardMaterial>();
  for (const name of ['Run', 'RunMoving', 'Armoury']) {
    bossGroup(name)?.traverse((o) => {
      const m = (o as Mesh).material as MeshStandardMaterial | undefined;
      if (!(o as Mesh).isMesh || !m || m.userData.runDressed) return;
      m.userData.runDressed = true;
      m.envMap = env;
      const lift = LIFT.find(([re]) => re.test(m.name));
      if (lift) {
        m.emissiveIntensity *= lift[1];
        m.envMapIntensity = lift[2] || m.envMapIntensity;
      }
      // The gates' cold mist is a bright (2x white) curtain: it filled the whole view, a milky blue-white wash, when a clip threw the camera into it. It thins out by the metre, so it's a glow over there and nothing at the eye.
      if (/GateGlowMist/.test(m.name)) {
        m.onBeforeCompile = (shader) => {
          shader.fragmentShader = shader.fragmentShader.replace(
            '#include <dithering_fragment>',
            `#include <dithering_fragment>\n  gl_FragColor.a *= smoothstep(${MIST_FADE.near.toFixed(1)}, ${MIST_FADE.far.toFixed(1)}, length(vViewPosition));`
          );
        };
        m.customProgramCacheKey = () => 'gate-mist-fade';
        m.needsUpdate = true;
      }
      if (/AlarmGlowRed|AlarmHotRed|LampGlowRed|LampHotRed/.test(m.name)) {
        m.userData.lampOn = m.emissiveIntensity;
        lamps.add(m);
      }
    });
  }
  return [...lamps];
}

export function BossRun() {
  const gl = useThree((s) => s.gl);
  const camera = useThree((s) => s.camera);
  const world = useThree((s) => s.scene);
  const parent = useRef<Group>(null);
  const loading = useRef(false);
  const buttons = useRef<ReturnType<typeof makeTakeButtons> | null>(null);
  const hint = useRef<ReturnType<typeof makeHint> | null>(null);

  useEffect(() => {
    buttons.current = makeTakeButtons();
    hint.current = makeHint();
    // A tap anywhere on the run is the boost too (one thumb: the rocket's small), unless it's on a button of its own.
    const tap = (e: PointerEvent) => {
      if ((boss.phase !== 'run' && boss.phase !== 'armoury') || run.state !== 'ride' || !ride.mounted) return;
      if (e.pointerType === 'mouse' && e.button !== 0) return;
      if ((e.target as Element | null)?.closest?.('button, a, input, select, textarea, [role="button"]')) return;
      pressBoost();
    };
    window.addEventListener('pointerdown', tap, true);
    return () => {
      window.removeEventListener('pointerdown', tap, true);
      hint.current?.remove();
      hint.current = null;
      buttons.current?.remove();
      buttons.current = null;
      if (current.fx) for (const f of current.fx.all) f.dispose();
      current.fx = null;
      current.pieces?.rigs.dispose();
      current.pieces = null;
    };
  }, []);

  useFrame((state, delta) => {
    const clock = state.clock.elapsedTime;
    const dt = Math.min(delta, 1 / 20);
    const leg = course.legs[4];
    const placed = ride.zone === 4 && leg.placed;
    const u = placed ? ride.drive.s - leg.at : Number.NEGATIVE_INFINITY;
    const phase = boss.phase;
    buttons.current?.update();
    hint.current?.update();
    run.flash = Math.max(0, run.flash - dt * 2.2);
    if (process.env.NODE_ENV === 'development')
      (window as unknown as { __bossRun?: unknown }).__bossRun = { run, current, bossHands, takeWeapons, pressBoost, scene: state.scene, GATE_BEATS };

    // Its flipbooks, while the run's about.
    const pastIt = !ring.ready || u > ring.run.marks.s_exit + 200;
    const wanted = !pastIt && (phase === 'run' || phase === 'armoury' || phase === 'one' || (!phase && placed && near(u) && ride.mounted));
    if (wanted && !current.fx && !loading.current && parent.current) {
      loading.current = true;
      loadFx(gl, parent.current, camera, world)
        .then((fx) => {
          loading.current = false;
          current.fx = fx;
        })
        .catch((e) => {
          loading.current = false;
          console.warn("The run's effects didn't load", e);
        });
    } else if (!wanted && current.fx && !loading.current) {
      for (const f of current.fx.all) f.dispose();
      current.fx = null;
    }

    // The pieces, as the run's glb comes and goes.
    const moving = bossGroup('RunMoving');
    if (current.pieces && current.pieces.group !== moving) {
      current.pieces.rigs.dispose();
      current.pieces = null;
      current.lamps = [];
    }
    if (!current.pieces && moving && ring.ready) {
      current.pieces = gatherPieces();
      if (current.pieces) {
        current.lamps = dressRun(gl);
        // (The rigs' materials, while they're all still shown: their first draw's not to stall the approach to a gate.)
        precompile(gl, current.pieces.group, camera, world).catch(() => {});
      }
    }
    const pieces = current.pieces;
    if (current.dirty && pieces) {
      restPieces(pieces);
      current.dirty = false;
    }

    // The alarm's lamps turning.
    if (phase && current.lamps.length) {
      const k = 0.62 + 0.58 * Math.sin(clock * 6.5) ** 2;
      for (const m of current.lamps) m.emissiveIntensity = (m.userData.lampOn as number) * k;
    }
    const fx = current.fx;
    if (phase && pieces && u >= 0) {
      poseKerb(pieces, fx, clock);
      scrubPieces(pieces, u);
      for (const p of pieces.list) {
        const g = p.gate;
        if (g && p.rig) p.rig.update(clock, g, g.s - REACH - u, (g.depth - HANG) / (LONG_TRAVEL - HANG));
      }
      // The shutter's rise.
      if (run.shutter >= 0 && run.shutter < 1 && pieces.shutter) {
        run.shutter = Math.min(1, run.shutter + dt / SHUTTER.seconds);
        pieces.shutter.position.y = pieces.shutterY + SHUTTER.rise * smoothstep(0, 1, run.shutter);
      }
      // The work table in the lane, dragged aside: slow to start, with some weight to it, and it fetches up against the rack with a thump.
      if (run.bench >= 0 && run.bench < 1 && pieces.bench) {
        const was = run.bench;
        run.bench = Math.min(1, run.bench + dt / BENCH.seconds);
        const k = run.bench * run.bench * (3 - 2 * run.bench);
        pieces.bench.position.z = pieces.benchZ - BENCH.shift * k;
        // (A little dust off its feet as it fetches up, not a bank of it left in the lane.)
        if (fx && was < 1 && run.bench >= 1) {
          here.copy(pieces.bench.position);
          fx.dust.spawn(clock, here.x, here.y + 0.1, here.z + 1.6, 0, 1, 0, 3, 4, 0.35);
        }
        if (was < 1 && run.bench >= 1) {
          bossSound('ram-impact-2', { level: 0.55 });
          run.shake = Math.max(run.shake, 0.2);
        }
      }
      // The exit shutter, going ahead of the bike down the throat, turning over.
      if (run.blown >= 0 && pieces.exit?.visible) {
        const was = run.blown;
        run.blown += dt;
        const t = run.blown;
        const e = pieces.exit;
        e.position.set(pieces.exitAt.x + BLOW.speed * t, pieces.exitAt.y + Math.max(0, 5 * t - 7 * t * t), pieces.exitAt.z + 3 * t);
        e.rotation.set(1.2 * t, 0.5 * t, -2.6 * t);
        if (t > 1.5) e.visible = false;
        // Off the deck as it lands.
        if (was < 0.7 && t >= 0.7 && fx) fx.sparks.spawn(clock, e.position.x, pieces.exitAt.y, e.position.z, 0, 1, 0, 12, 12, 0.9, 1);
      }
    }
    // The hits, through the bars and the eye.
    if (run.shake > 0) {
      ride.drive.rattle = Math.max(ride.drive.rattle, Math.min(1, run.shake * 6));
      run.shake = Math.max(0, run.shake - dt);
    }
    for (const go of run.fx) go(clock);
    run.fx.length = 0;
    if (fx) for (const f of fx.all) f.tick(clock);
  });

  return (
    <group ref={parent}>
      <BossHands />
      <RunDress />
    </group>
  );
}
