import {
  Box3,
  Color,
  Euler,
  Group,
  type Material,
  Mesh,
  MeshBasicMaterial,
  type MeshStandardMaterial,
  type Object3D,
  Quaternion,
  SphereGeometry,
  Vector3,
} from 'three';
import { type LegPlan, legPlans, limpAt, survivor } from '@/lib/boss-three';
import { ring, thetaGap } from '@/lib/ring';

// The spider (art/boss/assets/_spider.py, spider_body.py have the rig's contract; art/reference/concept-boss-spider.webp the look): no shared skeleton, no walk cycle. Eight legs, each a chain of rigid nodes with
// its own IK and its own foot, planted on the ring: a foot lifts when it's stretched or left behind, so with gaps in him he goes unevenly by himself. The body's height and pace come from the legs left, its tilt
// from a plane through the planted feet, in which a missing leg counts as a foot well down: he sags to that side. All of it in the core's frame, in three's axes. Body's +X the way he walks, +Y up, +Z out from the ring's axis.

const hash = (n: number) => {
  const h = Math.sin(n * 127.1 + 3.7) * 43758.5453;
  return h - Math.floor(h);
};
const wander = (t: number, seed: number) => (Math.sin(t * 1.13 + seed) + 0.6 * Math.sin(t * 2.47 + seed * 1.7) + 0.35 * Math.sin(t * 5.31 + seed * 2.3)) / 1.95;
const clamp = (v: number, a: number, b: number) => Math.max(a, Math.min(b, v));
/** A leg's skin once it's broken: the same flesh, raw and wet. One each, shared by the legs. */
const rawOf = new Map<Material, Material>();
const flayed = (m: Material) => {
  let raw = rawOf.get(m);
  if (!raw) {
    const s = m.clone() as MeshStandardMaterial;
    s.color.setRGB(0.62, 0.08, 0.08);
    s.emissive.setRGB(0.28, 0.015, 0.02);
    s.roughness = 0.3;
    raw = s;
    rawOf.set(m, s);
  }
  return raw;
};
const backOut = (t: number) => {
  const k = t - 1;
  return 1 + 2.4 * k * k * k + 1.4 * k * k;
};

/** A life-size bike and rider: spider_body.py built them 2.4 times over, so at this the copy's his own size (`BS`). */
export const COPY_SCALE = 1 / 2.4;
/** How long the swing of a step takes at its fastest, slowest (s). */
const SWING = [0.22, 0.65] as const;
/** Each leg's stride (m): the long pairs, the short. */
const STRIDE = { long: 15, short: 9 };

export type Foot = {
  th: number;
  across: number;
  z: number;
  air: number;
  dur: number;
  lift: number;
  from: { th: number; across: number; z: number };
  to: { th: number; across: number; z: number };
};

export type SpiderLeg = {
  index: number;
  side: number;
  plan: LegPlan;
  hip: Object3D;
  knee: Object3D;
  target: Object3D;
  ankle: Object3D;
  tip: Object3D;
  /** The chain at rest, in its plane: hip to knee, its angle, and the lower three segments. */
  upper: number;
  upperAngle: number;
  a: [number, number];
  b: [number, number];
  c: [number, number];
  socket: number;
  foot: Foot;
  home: { along: number; across: number; z: number };
  stride: number;
  /** How stretched it is, 1 the most it can reach. */
  stretch: number;
  /** Broken at `target`: what's left twitches. */
  alive: boolean;
  /** 0 in the body to 1 full length: the burst. */
  grow: number;
  /** How open its eyes are, 0 to 1. */
  open: number;
  /** How hard it's lit: it's the one with the circle. */
  lit: number;
  /** The piece that fell: falling for this long, -1 not. */
  fall: number;
  fallV: Vector3;
  fallSpin: Vector3;
  stump: Object3D;
  cap: Object3D;
  /** A stab at the road: called as it lands. */
  stab: (() => void) | null;
  /** What stays on the body after a break: skinned raw by it. */
  kept: { mesh: Mesh; whole: Material; raw: Material }[];
  /** Yaw, kept for the stump. */
  yaw: number;
  seed: number;
};

const local = new Vector3();
const foot = new Vector3();
const hipAt = new Vector3();
const lookAt = new Vector3();
const yawQ = new Quaternion();
const tiltQ = new Quaternion();
const tumbleQ = new Quaternion();
const euler = new Euler();
const Y = new Vector3(0, 1, 0);

export type SpiderParts = {
  body: Object3D;
  legs: Record<string, Object3D>;
  stump: Object3D;
};

export class Spider {
  root = new Group();
  body = new Group();
  legs: SpiderLeg[] = [];
  /** Round the ring (radians), off L2's centre (m, + out), height over the deck, in spring: how it stands. */
  th = 0;
  across = 0;
  acrossGoal = 0;
  height = 10;
  heightV = 0;
  pitch = 0;
  pitchV = 0;
  roll = 0;
  rollV = 0;
  /** Scale of it all: the copy's size to his. */
  scale = 1;
  /** Up off the deck by itself: the ram's hop; `tumble` the turn that's thrown into him. */
  hop = 0;
  hopV = 0;
  tumble = new Vector3();
  tumbleV = new Vector3();
  /** 0 the copy, 1 him: the sinew's come. */
  mass = 1;
  /** Off the edge: he's just falling. */
  falling = false;
  /** The body's shake as he's hit. */
  shake = 0;
  time = 0;
  private R = 178;
  private deck = -312;
  private sinew: Object3D[] = [];
  private head: Object3D | null = null;
  private drips: Object3D | null = null;
  /** How far the wheels are under the origin at full size: where the copy rides. */
  private wheelsAt = 8;
  /** The copy's tail light: all there is to pick out a black bike on a dark road at this resolution. */
  tail = new Mesh(new SphereGeometry(0.85, 8, 6), new MeshBasicMaterial({ color: new Color(1, 0.06, 0.05).multiplyScalar(6), toneMapped: false }));
  /** Called as a foot lands: FX. */
  onStep: ((leg: SpiderLeg, x: number, y: number, z: number) => void) | null = null;

  constructor(parts: SpiderParts) {
    this.root.name = 'Spider';
    this.root.add(this.body);
    this.body.add(parts.body);
    this.body.rotation.order = 'YZX';
    parts.body.traverse((o) => {
      if (o.name.startsWith('sinew')) this.sinew.push(o);
      if (o.name.startsWith('rider_head')) this.head = o;
      if (o.name.startsWith('drips')) {
        this.drips = o;
        this.sinew.push(o);
      }
    });
    const bike = parts.body.getObjectByName('bike');
    if (bike) {
      const box = new Box3().setFromObject(bike);
      this.wheelsAt = -box.min.y;
      // (Facing the rider: the side he's seen from, as high as the seat.)
      this.tail.position.set(box.min.x + (box.max.x - box.min.x) * 0.2, box.min.y + (box.max.y - box.min.y) * 0.5, (box.min.z + box.max.z) / 2);
      this.body.add(this.tail);
    }
    const plans = legPlans();
    const { r, z } = survivor();
    this.R = r;
    this.deck = z;
    for (const plan of plans) {
      const i = plan.leg;
      const holder = parts.body.getObjectByName(`hip_${i}`) as Object3D;
      const asset = holder.userData.asset as string;
      const source = parts.legs[asset];
      const copy = source.clone(true);
      const hip = copy.getObjectByName('hip') as Object3D;
      holder.add(hip);
      hip.rotation.order = 'YZX';
      const knee = hip.getObjectByName('knee') as Object3D;
      const target = knee.getObjectByName('target') as Object3D;
      const ankle = target.getObjectByName('ankle') as Object3D;
      const tip = ankle.getObjectByName('tip') as Object3D;
      // (What stays on after a break: everything down to the tear.)
      const kept: Mesh[] = [];
      hip.traverse((o) => {
        let below = false;
        for (let up: Object3D | null = o; up && up !== hip; up = up.parent) if (up === target) below = true;
        if (!below && (o as Mesh).isMesh) kept.push(o as Mesh);
      });
      const stump = parts.stump.getObjectByName('stump')?.clone(true) as Object3D;
      const cap = parts.stump.getObjectByName('break_cap')?.clone(true) as Object3D;
      const socket = (target.userData.socket_size as number) ?? 1.2;
      knee.add(stump);
      stump.position.copy(target.position);
      stump.rotation.z = Math.atan2(target.position.y, target.position.x);
      // (Wider than the knob it sits on, so what shows after a break is the tear and not the knob.)
      stump.scale.setScalar(socket * 1.3);
      stump.visible = false;
      target.add(cap);
      cap.rotation.z = Math.atan2(ankle.position.y, ankle.position.x);
      cap.scale.setScalar(socket * 0.8);
      cap.visible = false;
      const long = Math.abs(plan.tip[1]) > 16;
      this.legs.push({
        index: i,
        side: holder.userData.side as number,
        plan,
        hip,
        knee,
        target,
        ankle,
        tip,
        upper: Math.hypot(knee.position.x, knee.position.y),
        upperAngle: Math.atan2(knee.position.y, knee.position.x),
        a: [target.position.x, target.position.y],
        b: [ankle.position.x, ankle.position.y],
        c: [tip.position.x, tip.position.y],
        socket,
        foot: { th: 0, across: 0, z: 0, air: -1, dur: 0.3, lift: 3, from: { th: 0, across: 0, z: 0 }, to: { th: 0, across: 0, z: 0 } },
        home: { along: plan.tip[0], across: plan.tip[1], z: plan.tip[2] },
        stride: long ? STRIDE.long : STRIDE.short,
        stretch: 0,
        alive: true,
        grow: 1,
        open: 1,
        lit: 0,
        fall: -1,
        fallV: new Vector3(),
        fallSpin: new Vector3(),
        stump,
        cap,
        kept: kept.map((mesh) => ({ mesh, whole: mesh.material as Material, raw: flayed(mesh.material as Material) })),
        stab: null,
        yaw: 0,
        seed: hash(i + 3.1),
      });
    }
  }

  /** Whole again, at theta `th`: feet planted a little off where they want to be, each its own. */
  reset(th: number, across = 0) {
    this.th = th;
    this.across = across;
    this.acrossGoal = across;
    this.height = limpAt(8).height;
    this.heightV = 0;
    this.pitch = this.pitchV = this.roll = this.rollV = 0;
    this.hop = this.hopV = 0;
    this.tumble.set(0, 0, 0);
    this.tumbleV.set(0, 0, 0);
    this.scale = 1;
    this.mass = 1;
    this.shake = 0;
    this.falling = false;
    for (const leg of this.legs) {
      leg.knee.add(leg.target);
      // (Back on its knee, at its rest place, no turn: the rest of its chain's untouched.)
      leg.target.position.set(leg.a[0], leg.a[1], 0);
      leg.target.quaternion.identity();
      leg.target.rotation.set(0, 0, 0);
      leg.target.visible = true;
      leg.target.scale.setScalar(1);
      leg.stump.visible = false;
      leg.cap.visible = false;
      for (const k of leg.kept) k.mesh.material = k.whole;
      leg.alive = true;
      leg.fall = -1;
      leg.grow = 1;
      leg.open = 1;
      leg.lit = 0;
      leg.stab = null;
      const r = this.R + leg.home.across;
      const off = (hash(leg.index * 3.3) - 0.5) * leg.stride * 0.8;
      Object.assign(leg.foot, { th: th + (leg.home.along + off) / r, across: leg.home.across, z: leg.home.z, air: -1 });
    }
    this.pose(0);
  }

  get alive() {
    let n = 0;
    for (const l of this.legs) if (l.alive) n++;
    return n;
  }

  /** The foot's place in the frame. */
  private footAt(th: number, across: number, z: number, out: Vector3) {
    const r = this.R + across;
    return out.set(ring.cx + r * Math.cos(th), this.deck + z, -(ring.cy + r * Math.sin(th)));
  }

  /** A foot's plan: lifts when it's been left behind or is stretched, unless its partner's up as well and it's not that far gone. */
  private stepFoot(leg: SpiderLeg, dt: number, speed: number, gaps: number) {
    const f = leg.foot;
    if (f.air >= 0) {
      f.air += dt / f.dur;
      if (f.air >= 1) {
        f.air = -1;
        Object.assign(f, f.to);
        this.footAt(f.th, f.across, f.z, foot);
        leg.stab?.();
        leg.stab = null;
        this.onStep?.(leg, foot.x, foot.y, foot.z);
        return;
      }
      const k = f.air * f.air * (3 - 2 * f.air);
      f.th = f.from.th + thetaGap(f.from.th, f.to.th) * k;
      f.across = f.from.across + (f.to.across - f.from.across) * k;
      f.z = f.from.z + (f.to.z - f.from.z) * k + f.lift * Math.sin(Math.PI * f.air);
      return;
    }
    const r = this.R + f.across;
    const off = thetaGap(this.th, f.th) * r - leg.home.along;
    const stride = leg.stride * (1 + 0.1 * gaps);
    const behind = off < -stride * 0.5;
    const ahead = off > stride * 0.9;
    const partner = this.legs[leg.index ^ 1];
    const partnerUp = partner.alive && partner.foot.air >= 0;
    const wants = behind || ahead || (leg.stretch > 0.97 && off < 0);
    if (!wants || (partnerUp && off > -stride * 0.8)) return;
    // Up: where it wants to be half a stride on, by the time it lands.
    const dur = clamp((stride / (speed + 1)) * 0.42, SWING[0], SWING[1]);
    const landing = leg.home.along + (speed > 0.1 ? stride * 0.42 : 0) + speed * dur;
    const r1 = this.R + leg.home.across;
    const j = hash(this.time * 0.7 + leg.index);
    Object.assign(f.from, { th: f.th, across: f.across, z: f.z });
    Object.assign(f.to, { th: this.th + landing / r1, across: leg.home.across + (j - 0.5) * 1.4, z: leg.home.z });
    f.dur = dur;
    f.lift = 3 + 0.3 * stride + (leg.stride === STRIDE.long ? 3 : 0);
    f.air = 0;
  }

  /** Stabs at a place on the road from wherever it is: the leg whose circle's been missed. `then` as it lands. */
  stabAt(leg: SpiderLeg, th: number, across: number, then: () => void) {
    const f = leg.foot;
    Object.assign(f.from, { th: f.th, across: f.across, z: f.z });
    Object.assign(f.to, { th, across, z: 0.4 });
    f.dur = 0.34;
    f.lift = 9;
    f.air = 0;
    leg.stab = then;
  }

  /** Each leg's IK: yaws its plane at the foot, then two bones from there, its lower three curled a little for the load. */
  private solve(leg: SpiderLeg) {
    const hip = leg.hip;
    const body = this.body;
    const f = leg.foot;
    this.footAt(f.th, f.across, f.z, foot);
    body.updateMatrix();
    local.copy(foot).sub(body.position).applyQuaternion(tiltQ.copy(body.quaternion).invert()).divideScalar(this.scale);
    // (Where the hip is, on the body's own holder.)
    hipAt.copy((hip.parent as Object3D).position);
    const scale = Math.max(0.04, leg.grow);
    hip.scale.setScalar(scale);
    const vx = (local.x - hipAt.x) / scale;
    const vy = (local.y - hipAt.y) / scale;
    const vz = (local.z - hipAt.z) / scale;
    const yaw = Math.atan2(-vz, vx);
    const d = Math.hypot(vx, vz);
    const h = vy;
    // The lower chain, curled: more as the body comes down on it.
    const curl = 0.03 + 0.06 * (1 - clamp(this.height / 10, 0, 1)) + 0.02 * wander(this.time * 1.4, leg.seed * 9);
    const c1 = Math.cos(curl);
    const s1 = Math.sin(curl);
    const c2 = Math.cos(2 * curl);
    const s2 = Math.sin(2 * curl);
    const lx = leg.a[0] + (c1 * leg.b[0] - s1 * leg.b[1]) + (c2 * leg.c[0] - s2 * leg.c[1]);
    const ly = leg.a[1] + (s1 * leg.b[0] + c1 * leg.b[1]) + (s2 * leg.c[0] + c2 * leg.c[1]);
    const L = Math.hypot(lx, ly);
    const chord = Math.atan2(ly, lx);
    const U = leg.upper;
    const raw = Math.hypot(d, h);
    leg.stretch = raw / (U + L);
    const D = clamp(raw, Math.abs(U - L) + 0.05, U + L - 0.02);
    const base = Math.atan2(h, d);
    const open = Math.acos(clamp((U * U + D * D - L * L) / (2 * U * D), -1, 1));
    const up = base + open;
    const hipTurn = up - leg.upperAngle;
    const kx = U * Math.cos(up);
    const ky = U * Math.sin(up);
    const low = Math.atan2(D * Math.sin(base) - ky, D * Math.cos(base) - kx);
    leg.yaw = yaw;
    hip.rotation.set(0, yaw, hipTurn);
    leg.knee.rotation.z = low - chord - hipTurn;
    leg.target.rotation.z = curl;
    leg.ankle.rotation.z = curl;
  }

  /** What's left of a broken leg: lifted, twitching on noise. */
  private twitch(leg: SpiderLeg, dt: number) {
    const t = this.time;
    const hard = 0.5 + 0.5 * Math.sin(t * 0.9 + leg.seed * 20);
    const n = wander(t * 7 + leg.seed * 30, leg.seed * 11) * hard;
    const spasm = Math.max(0, wander(t * 2.3, leg.seed * 5) - 0.55) * 2.2;
    const goal = 0.1 + 0.32 * n + spasm * Math.sin(t * 34);
    const hip = leg.hip;
    hip.scale.setScalar(1);
    hip.rotation.y += (leg.side * -1.45 + 0.1 * n - hip.rotation.y) * Math.min(1, dt * 5);
    hip.rotation.z += (goal - hip.rotation.z) * Math.min(1, dt * 14);
    leg.knee.rotation.z += (-1.25 + 0.3 * n - leg.knee.rotation.z) * Math.min(1, dt * 12);
    leg.stump.rotation.x = 0.5 * n;
  }

  /** A hit: the leg breaks at its `target` node; what's below it drops; a stump takes its place. */
  breakLeg(leg: SpiderLeg) {
    if (!leg.alive) return;
    leg.alive = false;
    this.root.updateWorldMatrix(true, true);
    this.root.attach(leg.target);
    leg.target.visible = true;
    leg.stump.visible = true;
    leg.cap.visible = true;
    for (const k of leg.kept) k.mesh.material = k.raw;
    leg.fall = 0;
    // (Knocked out, away from him, tumbling.)
    leg.fallV.set(Math.cos(this.th) * leg.side * 9 - Math.sin(this.th) * 6, 7, -Math.sin(this.th) * leg.side * 9 - Math.cos(this.th) * 6);
    leg.fallSpin.set(hash(leg.index) - 0.5, hash(leg.index + 1) - 0.5, leg.side * 1.2);
    this.heightV -= 7;
    this.rollV += leg.side * 3.5;
    this.pitchV += (leg.home.along > 0 ? -1 : 1) * 2.5;
    this.shake = 1;
  }

  /** The body's tilt: a plane through the planted feet, a missing leg counting as a foot well down. */
  private fit() {
    let n = 0;
    let sx = 0;
    let sy = 0;
    let sz = 0;
    const xs: number[] = [];
    const ys: number[] = [];
    const zs: number[] = [];
    for (const leg of this.legs) {
      let x: number;
      let y: number;
      let z: number;
      if (!leg.alive) {
        x = leg.home.along;
        y = leg.home.across;
        z = leg.home.z - 7;
      } else if (leg.foot.air >= 0) continue;
      else {
        x = thetaGap(this.th, leg.foot.th) * (this.R + leg.foot.across);
        y = leg.foot.across - this.across;
        z = leg.foot.z;
      }
      xs.push(x);
      ys.push(y);
      zs.push(z);
      n++;
      sx += x;
      sy += y;
      sz += z;
    }
    if (n < 3) return { a: 0, b: 0 };
    sx /= n;
    sy /= n;
    sz /= n;
    let xx = 25;
    let xy = 0;
    let yy = 25;
    let xz = 0;
    let yz = 0;
    for (let i = 0; i < n; i++) {
      const x = xs[i] - sx;
      const y = ys[i] - sy;
      const z = zs[i] - sz;
      xx += x * x;
      xy += x * y;
      yy += y * y;
      xz += x * z;
      yz += y * z;
    }
    const det = xx * yy - xy * xy;
    return { a: (xz * yy - yz * xy) / det, b: (yz * xx - xz * xy) / det };
  }

  /** A body on springs, then all the legs. `speed` how fast he's going, m/s. `lookFrom` the rider's place, for the head. */
  walk(dt: number, speed: number, lookFrom: Vector3 | null) {
    this.time += dt;
    const left = this.alive;
    const gaps = 8 - left;
    const limp = limpAt(left);
    this.th += (speed * dt) / this.R;
    this.across += clamp(this.acrossGoal - this.across, -3 * dt, 3 * dt);
    // Height: the table's, sinking as feet come up.
    let up = 0;
    for (const l of this.legs) if (l.alive && l.foot.air >= 0) up++;
    const goal = limp.height - (left ? (1.4 * up) / left : 0);
    // (Over the edge there's nothing to hold him up.)
    this.heightV += this.falling ? -24 * dt : (40 * (goal - this.height) - 7 * this.heightV) * dt;
    this.height += this.heightV * dt;
    // Tilt.
    const { a, b } = this.fit();
    const pitchGoal = clamp(Math.atan(a) * 2.2, -0.34, 0.34);
    const rollGoal = clamp(Math.atan(b) * 2.6, -0.46, 0.46);
    this.pitchV += (22 * (pitchGoal - this.pitch) - 5 * this.pitchV) * dt;
    this.pitch += this.pitchV * dt;
    this.rollV += (22 * (rollGoal - this.roll) - 5 * this.rollV) * dt;
    this.roll += this.rollV * dt;
    // The hop and tumble a ram gives him.
    if (this.hop > 0 || this.hopV > 0) {
      this.hopV -= 24 * dt;
      this.hop += this.hopV * dt;
      if (this.hop <= 0) {
        this.hop = 0;
        if (this.hopV < -5) {
          this.hopV = -this.hopV * 0.32;
          this.landed = 1;
        } else this.hopV = 0;
      }
    }
    this.tumble.addScaledVector(this.tumbleV, dt);
    this.tumbleV.multiplyScalar(Math.exp(-dt * 2.2));
    this.tumble.multiplyScalar(Math.exp(-dt * (this.hop > 0 ? 0.4 : 3.5)));
    this.shake = Math.max(0, this.shake - dt * 2.4);
    for (const leg of this.legs) if (leg.alive) this.stepFoot(leg, dt, speed, gaps);
    this.pose(dt, lookFrom);
    this.fallen(dt);
  }

  /** Set as he hits the deck, read and cleared by the phase. */
  landed = 0;

  /** Sets the body from its state, then the legs. */
  pose(dt: number, lookFrom: Vector3 | null = null) {
    const body = this.body;
    const shake = this.shake * this.shake * 0.5;
    const r = this.R + this.across;
    const y = this.deck + 1 * this.scale + this.height + this.hop + (shake ? Math.sin(this.time * 61) * shake : 0);
    body.position.set(ring.cx + r * Math.cos(this.th), y, -(ring.cy + r * Math.sin(this.th)));
    body.scale.setScalar(this.scale);
    yawQ.setFromAxisAngle(Y, this.th + Math.PI / 2);
    euler.set(this.roll + this.tumble.x + (shake ? Math.sin(this.time * 47) * shake * 0.2 : 0), 0, this.pitch + this.tumble.z, 'XYZ');
    tumbleQ.setFromEuler(euler);
    body.quaternion.copy(yawQ).multiply(tumbleQ);
    for (const s of this.sinew) s.scale.setScalar(Math.max(0.001, this.mass));
    this.tail.visible = this.mass <= 0;
    if (this.drips) this.drips.scale.y = clamp((this.height - 0.6) / 9, 0.06, 1) * Math.max(0.001, this.mass);
    if (this.head && lookFrom) {
      local.copy(lookFrom).sub(body.position).applyQuaternion(tiltQ.copy(body.quaternion).invert());
      lookAt.copy(local).normalize();
      const yaw = clamp(Math.atan2(lookAt.z, -lookAt.x), -0.9, 0.9);
      this.head.rotation.y += (yaw - this.head.rotation.y) * Math.min(1, dt * 5);
    }
    for (const leg of this.legs) {
      if (leg.alive) this.solve(leg);
      else this.twitch(leg, dt);
      leg.lit = Math.max(0, leg.lit - dt * 2);
    }
    this.root.updateWorldMatrix(true, true);
  }

  /** What's dropped off: under gravity, off the deck's top or on down, then gone. */
  private fallen(dt: number) {
    for (const leg of this.legs) {
      if (leg.fall < 0) continue;
      leg.fall += dt;
      const t = leg.target;
      leg.fallV.y -= 24 * dt;
      t.position.addScaledVector(leg.fallV, dt);
      t.rotation.x += leg.fallSpin.x * dt * 2.4;
      t.rotation.y += leg.fallSpin.y * dt * 2.4;
      t.rotation.z += leg.fallSpin.z * dt * 2.4;
      const across = Math.hypot(t.position.x - ring.cx, -t.position.z - ring.cy) - this.R;
      const top = this.deck + 1.2;
      if (Math.abs(across) < 11.8 && t.position.y < top && leg.fallV.y < 0) {
        t.position.y = top;
        leg.fallV.y *= -0.28;
        leg.fallV.x *= 0.5;
        leg.fallV.z *= 0.5;
        leg.fallSpin.multiplyScalar(0.5);
      }
      if (leg.fall > 5) {
        leg.fall = -1;
        t.visible = false;
      }
    }
  }

  /** The feet in the frame, for what's by them. */
  footPlace(leg: SpiderLeg, out: Vector3) {
    return this.footAt(leg.foot.th, leg.foot.across, leg.foot.z, out);
  }

  /** Where the wheels would have to be, for the copy: how far up the body's origin is at his size. */
  get copyHeight() {
    return this.wheelsAt * COPY_SCALE - 1 * COPY_SCALE;
  }

  /** The copy to him: 0 just the torn bike and rider at life size, on the road, legs in; 1 all of him up. Each leg goes in its own moment. */
  burst(t: number, legHeight: number) {
    const b = clamp(t, 0, 1);
    const up = backOut(clamp(b / 0.8, 0, 1));
    this.scale = COPY_SCALE + (1 - COPY_SCALE) * up;
    this.mass = clamp(b * 2.6, 0, 1);
    this.height = this.copyHeight + (legHeight - this.copyHeight) * up;
    this.heightV = 0;
    for (const leg of this.legs) {
      const start = 0.05 + 0.3 * hash(leg.index * 2.7);
      const k = clamp((b - start) / 0.55, 0, 1);
      leg.grow = k <= 0 ? 0 : backOut(k);
      leg.open = clamp((b - start - 0.25) / 0.4, 0, 1);
    }
  }
}
