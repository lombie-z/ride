'use client';

import { useFrame, useThree } from '@react-three/fiber';
import { useEffect, useRef } from 'react';
import {
  BoxGeometry,
  type Camera,
  Color,
  Group,
  type Material,
  Matrix4,
  Mesh,
  MeshBasicMaterial,
  type MeshStandardMaterial,
  type Object3D,
  type PerspectiveCamera,
  Quaternion,
  type Scene,
  type Texture,
  Vector3,
  type WebGLRenderer,
} from 'three';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import { boss } from '@/lib/boss';
import { handsGone } from '@/lib/boss-ending';
import { fight } from '@/lib/boss-fight';
import { bossHands, type HandPose, TAKE } from '@/lib/boss-hands';
import { metal } from '@/lib/boss-metal';
import { course } from '@/lib/course';
import { isLightDevice, smoothstep } from '@/lib/journey';
import { anchors, ride, startAt } from '@/lib/ride';
import { sections } from '@/lib/sections';
import { Flip } from './boss-flip';
import { bossEnvMap, uploadBuffers } from './boss-scene';
import { dispose, gltf } from './core-sections';
import { precompile } from './precompile';

// The rider's hands on the boss's road (art/boss/SITE.md "Held weapons", art/boss/assets/boss_hands.py): boss_hands.glb in camera space, as hands.glb is (components/three/holomap.tsx), the
// fire gun in the right, the taser in the left. One mesh a pose, swapped halfway. The bars move against the camera (it looks into the bend, the bike takes only part of that), so each frame
// they're worked out from the bike. Empty on the bars through the run, as concept-boss-alarm-run has them; lib/boss-hands.ts is the API.

/** Each arm's way up, and how quickly it goes (per second). */
const RATE = 5.5;
/** Where a weapon hangs on its hoist for the taking (camera space, off its raised place), and how far above that it comes down from. */
const OFFER = { x: 0.16, y: 0.02, z: -0.42, tilt: -0.3, from: 1.4 };
/** Up and aimed, the arm out of the way low at the side (it comes back along the weapon, so pointing it straight at the view's middle would put the sleeve in the eye): right `firing`, left `striking`. */
const AIM_R = { at: new Vector3(-0.06, 0.42, -1).normalize(), pos: new Vector3(0.3, -0.27, -0.56) };
const AIM_L = { at: new Vector3(0.1, 0.5, -1).normalize(), pos: new Vector3(-0.3, -0.24, -0.56) };
/** A weapon's way out, in its own frame: its muzzle's +Y, as exported. */
const OUT = new Vector3(0, 1, 0);
const SHOWN_UP: Record<'R' | 'L', Record<HandPose, number>> = {
  R: { bars: 0, raised: 1, firing: 1, striking: 0 },
  L: { bars: 0, raised: 1, firing: 0, striking: 1 },
};

type Arm = {
  /** Its raised, aimed and offered places across the view (camera space), as they stand on a wide screen: closed in on a narrow one (`narrowed`). */
  across: { up: number; aim: number; offer: number };
  node: Object3D;
  bars: Object3D;
  raised: Object3D;
  /** On the bars in the bike's own frame; its fallback in the camera's. */
  barsInBike: Matrix4;
  barsFixed: Matrix4;
  up: { p: Vector3; q: Quaternion };
  aim: { p: Vector3; q: Quaternion };
  offer: { p: Vector3; q: Quaternion };
  weapon: Object3D;
  w: number;
  a: number;
  barP: Vector3;
  barQ: Quaternion;
};

type Held = {
  root: Group;
  files: Object3D[];
  r: Arm;
  l: Arm;
  flamePoint: Object3D;
  arcPoint: Object3D;
  tipL: Object3D;
  tipR: Object3D;
  rootL: Object3D;
  rootR: Object3D;
  hoists: Group;
  pilot: Flip;
  crackle: Flip;
  sparks: Flip;
  arcs: Flip;
  flips: Flip[];
};

const urlOf = (name: string) => `/models/boss/${name}${isLightDevice() ? '.lite' : ''}.glb`;

/** As boss-scene's: the cold reflections, its lights past white. */
function dress(root: Object3D, env: Texture) {
  root.traverse((o) => {
    const mesh = o as Mesh;
    if (!mesh.isMesh) return;
    mesh.frustumCulled = false;
    mesh.renderOrder = 20;
    const m = mesh.material as MeshStandardMaterial;
    if (m.userData.dressed) return;
    m.userData.dressed = true;
    m.envMap = env;
    m.envMapIntensity = 0.9;
    if (/Led$/.test(m.name)) {
      m.toneMapped = false;
      m.emissiveIntensity = Math.max(m.emissiveIntensity, 2.5);
    }
    m.needsUpdate = true;
  });
}

/** A hoist: a dark arm down from out of the view, its hazard collar, the clamp that has the weapon. */
function hoistGeometry() {
  // (Behind the weapon, clear of what it's holding, with a claw round the body.)
  const iron = [
    new BoxGeometry(0.032, 2.6, 0.032).translate(0, 1.62, -0.07),
    new BoxGeometry(0.1, 0.04, 0.09).translate(0, 0.2, -0.03),
    new BoxGeometry(0.03, 0.34, 0.03).translate(0, 0.2, -0.07),
  ];
  const collar = new BoxGeometry(0.05, 0.1, 0.05).translate(0, 0.62, -0.07);
  return { iron: mergeGeometries(iron), collar };
}

async function loadHands(gl: WebGLRenderer, camera: Camera, world: Scene, rig: Group): Promise<Held> {
  const env = bossEnvMap(gl);
  const [hands, fire, taser] = await Promise.all(['boss_hands', 'weapon_fire', 'weapon_taser'].map((n) => gltf().loadAsync(urlOf(n))));
  const top = (hands.scene.getObjectByName('Hands') ?? hands.scene) as Object3D;
  const named = (root: Object3D, name: string) => {
    const o = root.getObjectByName(name);
    if (!o) throw new Error(`boss_hands: no ${name}`);
    return o;
  };
  const fireRoot = named(fire.scene, 'weapon_fire');
  const taserRoot = named(taser.scene, 'weapon_taser');
  const root = new Group();
  root.name = 'BossHands';
  root.visible = false;
  root.add(top);
  // The weapons are their own: held at the arm's place, but offered at their own.
  root.add(fireRoot);
  root.add(taserRoot);
  fireRoot.visible = taserRoot.visible = false;
  dress(root, env);
  const arm = (side: 'R' | 'L', weapon: Object3D, aim: { at: Vector3; pos: Vector3 }): Arm => {
    const node = named(top, `Arm${side}`);
    const poseUp = named(top, `Pose${side}_Raised`);
    const poseBars = named(top, `Pose${side}_Bars`);
    const q = poseUp.quaternion.clone();
    const muzzle = OUT.clone().applyQuaternion(q);
    const s = side === 'R' ? 1 : -1;
    return {
      across: { up: poseUp.position.x, aim: aim.pos.x, offer: poseUp.position.x + s * OFFER.x },
      node,
      bars: named(node, `Arm${side}_Bars`),
      raised: named(node, `Arm${side}_Raised`),
      barsInBike: new Matrix4().fromArray(poseBars.userData.bike_matrix as number[]),
      barsFixed: new Matrix4().compose(poseBars.position, poseBars.quaternion, new Vector3(1, 1, 1)),
      up: { p: poseUp.position.clone(), q },
      aim: { p: aim.pos.clone(), q: new Quaternion().setFromUnitVectors(muzzle, aim.at).multiply(q) },
      offer: {
        p: poseUp.position.clone().add(new Vector3(s * OFFER.x, OFFER.y, OFFER.z)),
        // (Hung straighter, its muzzle up.)
        q: new Quaternion().setFromUnitVectors(muzzle, new Vector3(s * 0.05, 1, -0.12).normalize()).multiply(q),
      },
      weapon,
      w: 0,
      a: 0,
      barP: poseBars.position.clone(),
      barQ: poseBars.quaternion.clone(),
    };
  };
  const r = arm('R', fireRoot, AIM_R);
  const l = arm('L', taserRoot, AIM_L);
  r.bars.visible = l.bars.visible = true;
  r.raised.visible = l.raised.visible = false;
  // The hoists.
  const hoists = new Group();
  hoists.visible = false;
  const { iron, collar } = hoistGeometry();
  const ironMaterial = new MeshBasicMaterial({ color: new Color(0.008, 0.005, 0.005), name: 'BossHoist' });
  const collarMaterial = new MeshBasicMaterial({ color: new Color(0.16, 0.1, 0.012), name: 'BossHoistCollar' });
  for (const name of ['R', 'L']) {
    const g = new Group();
    g.name = name;
    for (const [geometry, material] of [
      [iron, ironMaterial],
      [collar, collarMaterial],
    ] as const) {
      const m = new Mesh(geometry, material);
      m.frustumCulled = false;
      m.renderOrder = 19;
      g.add(m);
    }
    hoists.add(g);
  }
  root.add(hoists);
  // Their flipbooks: the pilot's small blue flame, the taser's rungs; the misfire's sparks at the bars.
  const pilot = new Flip('candle-flame', 1, gl, 22);
  const crackle = new Flip('arc-crackle', 3, gl, 22);
  const sparks = new Flip('sparks-grind', 8, gl, 22);
  const arcs = new Flip('arc-burst', 6, gl, 22);
  const flips = [pilot, crackle, sparks, arcs];
  for (const f of flips) root.add(f.mesh);
  rig.add(root);
  await Promise.all(flips.map((f) => f.ready));
  // Compiled and uploaded ahead, as the boss's glbs are: first drawn, they'd stall that frame. (A flip's shown for this: its cards are all off.)
  for (const f of flips) f.mesh.visible = true;
  root.visible = true;
  fireRoot.visible = taserRoot.visible = hoists.visible = true;
  r.raised.visible = l.raised.visible = true;
  await precompile(gl, root, camera, world).catch(() => {});
  const textures = new Set<Texture>();
  root.traverse((o) => {
    const m = (o as Mesh).material as (Material & Record<string, unknown>) | undefined;
    for (const v of Object.values(m ?? {})) if ((v as Texture)?.isTexture && v !== env) textures.add(v as Texture);
  });
  for (const t of textures) {
    gl.initTexture(t);
    await new Promise((go) => requestAnimationFrame(go));
  }
  await uploadBuffers(gl, root);
  for (const f of flips) f.mesh.visible = false;
  root.visible = false;
  fireRoot.visible = taserRoot.visible = hoists.visible = false;
  r.raised.visible = l.raised.visible = false;
  return {
    root,
    files: [hands.scene, fire.scene, taser.scene],
    r,
    l,
    flamePoint: named(fireRoot, 'FlamePoint'),
    arcPoint: named(taserRoot, 'ArcPoint'),
    tipL: named(taserRoot, 'ArcTipL'),
    tipR: named(taserRoot, 'ArcTipR'),
    rootL: named(taserRoot, 'ArcRootL'),
    rootR: named(taserRoot, 'ArcRootR'),
    hoists,
    pilot,
    crackle,
    sparks,
    arcs,
    flips,
  };
}

function dropHands(h: Held) {
  for (const f of h.flips) f.dispose();
  h.root.removeFromParent();
  dispose(h.root);
}

const ease = (x: number) => smoothstep(0, 1, x);
const toCam = new Matrix4();
const bikeHere = new Matrix4();
const scratch = new Vector3();
const scale = new Vector3();
const tmpP = new Vector3();
const tmpQ = new Quaternion();
const a0 = new Vector3();
const a1 = new Vector3();
const b1 = new Vector3();
const dir = new Vector3();
const screen = new Vector3();

/** The bike that's ridden on the boss's road: bike5's own root, the frame the bars' poses are in. */
function bikeRoot() {
  return anchors.bike?.parent?.getObjectByName('Bike5') ?? null;
}

/** How far in they come on a screen narrower than this: what the view's width at that distance has room for. */
const narrowed = (aspect: number) => Math.max(0.3, Math.min(1, aspect / 1.6));

function placeArm(a: Arm, dt: number, side: 'R' | 'L', bike: Object3D | null, across: number) {
  a.up.p.x = a.across.up * across;
  a.aim.p.x = a.across.aim * across;
  a.offer.p.x = a.across.offer * across;
  // On the bars, from the bike.
  if (bike) {
    bike.updateWorldMatrix(true, false);
    bikeHere.multiplyMatrices(toCam, bike.matrixWorld).multiply(a.barsInBike);
  } else bikeHere.copy(a.barsFixed);
  bikeHere.decompose(a.barP, a.barQ, scale);
  const take = bossHands.take;
  const taking = take.t >= 0 && take.t < TAKE.back;
  const pose = bossHands.pose;
  a.w += (SHOWN_UP[side][pose] - a.w) * Math.min(1, dt * RATE);
  const wantAim = (side === 'R' && pose === 'firing') || (side === 'L' && pose === 'striking') ? 1 : 0;
  a.a += (wantAim - a.a) * Math.min(1, dt * RATE);
  const n = a.node;
  if (taking) {
    // To the hoist, then back with what's on it.
    if (take.t < TAKE.reach) {
      const t = ease(take.t / TAKE.reach);
      n.position.lerpVectors(a.barP, a.offer.p, t);
      n.quaternion.slerpQuaternions(a.barQ, a.offer.q, t);
      a.bars.visible = t < 0.5;
    } else {
      const t = ease((take.t - TAKE.reach) / (TAKE.back - TAKE.reach));
      n.position.lerpVectors(a.offer.p, a.up.p, t);
      n.quaternion.slerpQuaternions(a.offer.q, a.up.q, t);
      a.bars.visible = false;
    }
    a.w = 1;
  } else {
    const e = ease(a.w);
    const aimed = ease(a.a);
    tmpP.lerpVectors(a.up.p, a.aim.p, aimed);
    tmpQ.slerpQuaternions(a.up.q, a.aim.q, aimed);
    n.position.lerpVectors(a.barP, tmpP, e);
    n.quaternion.slerpQuaternions(a.barQ, tmpQ, e);
    a.bars.visible = e < 0.5;
  }
  a.raised.visible = !a.bars.visible;
  n.updateMatrix();
}

export function BossHands() {
  const gl = useThree((s) => s.gl);
  const camera = useThree((s) => s.camera);
  const world = useThree((s) => s.scene);
  const rig = useRef(new Group());
  const held = useRef<Held | null>(null);
  const loading = useRef(false);

  useEffect(() => {
    const r = rig.current;
    r.name = 'BossHandsRig';
    camera.add(r);
    return () => {
      camera.remove(r);
      if (held.current) dropHands(held.current);
      held.current = null;
      bossHands.ready = false;
    };
  }, [camera]);

  // (After the camera, -1, and before everything that reads the points this sets.)
  useFrame((state, delta) => {
    const leg = course.legs[4];
    const placed = ride.zone === 4 && leg.placed;
    const u = placed ? ride.drive.s - leg.at : Number.NEGATIVE_INFINITY;
    const near = placed && !boss.phase && sections.spliced && u > sections.hallFrom && ride.mounted;
    const phase = boss.phase;
    if ((near || phase || startAt?.boss) && !held.current && !loading.current) {
      loading.current = true;
      loadHands(gl, camera, world, rig.current)
        .then((h) => {
          loading.current = false;
          held.current = h;
          bossHands.ready = true;
        })
        .catch((e) => {
          loading.current = false;
          console.warn("The boss's hands didn't load", e);
        });
    }
    const h = held.current;
    const going = !!phase && !handsGone() && ride.mounted;
    if (!going) {
      Object.assign(bossHands, { held: false, pose: 'bars', sputter: 0 });
      Object.assign(bossHands.take, { drop: 0, t: -1 });
      bossHands.offered.shown = false;
      if (h) {
        h.root.visible = false;
        h.r.w = h.l.w = h.r.a = h.l.a = 0;
      }
      return;
    }
    // Past the armoury, always in hand.
    if (phase !== 'run' && phase !== 'armoury') bossHands.held = true;
    if (!h) return;
    const dt = Math.min(delta, 1 / 20);
    const clock = state.clock.elapsedTime;
    const take = bossHands.take;
    if (take.t >= 0) {
      take.t += dt;
      // (They're held from the moment the hands have them.)
      if (take.t >= TAKE.reach) bossHands.held = true;
    }
    h.root.visible = true;
    camera.updateMatrixWorld();
    toCam.copy(camera.matrixWorld).invert();
    const bike = bikeRoot();
    const across = narrowed((camera as PerspectiveCamera).aspect);
    placeArm(h.r, dt, 'R', bike, across);
    placeArm(h.l, dt, 'L', bike, across);
    bossHands.raisedR = h.r.w;
    bossHands.raisedL = h.l.w;
    // The weapons: at the arm once held, on the hoists while they're offered.
    const offered = !bossHands.held && take.drop > 0.001;
    const drop = (1 - ease(take.drop)) * OFFER.from;
    for (const [i, a] of [h.r, h.l].entries()) {
      a.weapon.visible = bossHands.held || offered;
      if (bossHands.held) {
        a.weapon.position.copy(a.node.position);
        a.weapon.quaternion.copy(a.node.quaternion);
      } else if (offered) {
        a.weapon.position.copy(a.offer.p);
        a.weapon.position.y += drop;
        a.weapon.quaternion.copy(a.offer.q);
      }
      const hoist = h.hoists.children[i];
      hoist.position.copy(a.offer.p);
      hoist.position.y += drop;
    }
    h.hoists.visible = take.drop > 0.001;
    // Its points.
    if (bossHands.held || offered) {
      rig.current.updateWorldMatrix(true, true);
      h.flamePoint.getWorldPosition(bossHands.flame);
      bossHands.flameDir.copy(OUT).transformDirection(h.flamePoint.matrixWorld);
      h.arcPoint.getWorldPosition(bossHands.arc);
    }
    // The pilot flame and the rungs, up or offered; on the bars they're kept down.
    const fireLit = offered ? 1 : bossHands.held ? smoothstep(0.5, 0.95, h.r.w) : 0;
    // (Stage two: the taser's rungs die while it's locked out, with a spit now and then, and flare as it comes back.)
    const lockedOut = fight.stage === 'two' && metal.over;
    const tase = lockedOut ? (Math.random() < 0.12 ? 0.45 : 0.06) : 1;
    const arcLit = (offered ? 1 : bossHands.held ? smoothstep(0.5, 0.95, h.l.w) : 0) * tase;
    const r = rig.current;
    if (fireLit > 0) {
      r.worldToLocal(a0.copy(bossHands.flame));
      dir.copy(bossHands.flameDir).transformDirection(toCam);
      const size = 0.13 + 0.015 * Math.sin(clock * 21);
      h.pilot.hold(0, clock, a0.x, a0.y, a0.z, dir.x, dir.y, dir.z, size, size, fireLit, 0);
    } else h.pilot.hold(0, clock, 0, 0, 0, 0, 1, 0, 0, 0, 0);
    if (arcLit > 0) {
      for (const [i, [from, to]] of [
        [h.tipL, h.tipR],
        [h.rootL, h.rootR],
      ].entries()) {
        r.worldToLocal(from.getWorldPosition(a1));
        r.worldToLocal(to.getWorldPosition(b1));
        dir.subVectors(b1, a1);
        const length = dir.length();
        dir.divideScalar(Math.max(length, 1e-3));
        h.crackle.hold(i, clock, a1.x, a1.y, a1.z, dir.x, dir.y, dir.z, length, length * 0.5, arcLit, i * 0.37);
      }
      // (Up the fork's middle, tip to root.)
      r.worldToLocal(h.tipL.getWorldPosition(a1))
        .add(r.worldToLocal(h.tipR.getWorldPosition(scratch)))
        .multiplyScalar(0.5);
      r.worldToLocal(h.rootL.getWorldPosition(b1))
        .add(r.worldToLocal(h.rootR.getWorldPosition(scratch)))
        .multiplyScalar(0.5);
      dir.subVectors(a1, b1);
      const length = dir.length();
      dir.divideScalar(Math.max(length, 1e-3));
      h.crackle.hold(2, clock, b1.x, b1.y, b1.z, dir.x, dir.y, dir.z, length, length * 0.8, arcLit * 0.8, 0.71);
    } else {
      for (let i = 0; i < 3; i++) h.crackle.hold(i, clock, 0, 0, 0, 0, 1, 0, 0, 0, 0);
    }
    // Where they're offered, for the press over them.
    const o = bossHands.offered;
    o.shown = offered && take.drop > 0.9 && take.t < 0;
    if (o.shown) {
      const { width, height } = state.size;
      const onScreen = (a: Arm) => {
        screen.copy(a.weapon.position).addScaledVector(dir.copy(OUT).applyQuaternion(a.weapon.quaternion), 0.16);
        r.localToWorld(screen).project(camera);
        return [(screen.x * 0.5 + 0.5) * width, (-screen.y * 0.5 + 0.5) * height];
      };
      [o.rx, o.ry] = onScreen(h.r);
      [o.lx, o.ly] = onScreen(h.l);
      // (About the weapon's size at that distance, and at least a finger's; a narrow screen has to fit two.)
      o.hw = Math.min(Math.max(44, height * 0.17), width * 0.24);
      o.hh = Math.max(44, height * 0.27);
    }
    // The misfire at the bars: from the hands, back past the eye; blue where it shorts at the switch blocks, as the concept has them.
    if (bossHands.sputter > 0) {
      const k = bossHands.sputter;
      bossHands.sputter = 0;
      for (const [i, a] of [h.r, h.l].entries()) {
        const out = i === 0 ? 1 : -1;
        const inner = scratch.copy(a.barP).add(tmpP.set(-out * 0.14, 0.02, 0.03));
        h.arcs.spawn(clock, inner.x, inner.y, inner.z, 0, 1, 0, 0.14 + 0.16 * k, 0.14 + 0.16 * k, 0.25 + 0.55 * k, 0.14 + 0.14 * k);
        const n = 1 + Math.round(2 * k);
        for (let j = 0; j < n; j++) {
          dir.set(out * (0.25 + 0.5 * Math.random()), -0.05 + 0.3 * Math.random(), 0.75).normalize();
          h.sparks.spawn(
            clock,
            inner.x,
            inner.y - 0.02,
            inner.z,
            dir.x,
            dir.y,
            dir.z,
            0.55 + 0.75 * k,
            0.28 + 0.34 * k,
            0.75 + 0.5 * k,
            0.28 + 0.3 * k,
            j * 0.05
          );
        }
      }
    }
    for (const f of h.flips) f.tick(clock);
    // (Holds keep themselves shown for the frame.)
    h.pilot.mesh.visible = fireLit > 0;
    h.crackle.mesh.visible = arcLit > 0;
  }, -0.5);

  return null;
}
