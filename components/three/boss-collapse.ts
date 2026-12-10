import { type BufferGeometry, Group, InstancedMesh, type Material, Matrix4, type Mesh, type Object3D, Quaternion, Vector3 } from 'three';
import { bossGroup } from '@/lib/boss';
import { THREE } from '@/lib/boss-three';
import { ring, thetaGap } from '@/lib/ring';

// The collapse (art/boss/SITE.md): every piece of L1, L3, their ramps, risers, gantries and L3's piers tips about its edge and falls, one after another, both ways round from behind the rider, meeting ahead; the
// ruin's pieces come in behind it. The glb's instances are re-split into cells by components/three/boss-scene.tsx, so each is found by where it stands: its geometry's centre through its matrix. Instances are moved
// with setMatrixAt, then put back as it ends, so nothing's lost.
//
// (road.py's collapse_order has its delay the wrong way round for what its docstring and SITE.md say: 0 across the ring, 14 s at the player. This goes by the words: 0 behind the rider.)

type Kind = 'deck' | 'pier' | 'wall' | 'ramp';
type Piece = {
  mesh: InstancedMesh;
  index: number;
  /** Where it stands: round the ring (radians), radius, height (frame's y). */
  th: number;
  r: number;
  y: number;
  level: number;
  kind: Kind;
  seed: number;
  /** Which side's its hinge: radius, height, and which way it falls (sign of the tip). */
  hinge: number;
  hingeY: number;
  sign: number;
  delay: number;
  state: 0 | 1 | 2;
  /** First frame it dropped, for the FX. */
  loud: boolean;
  /** A whole deck segment, not a run of rail. */
  big: boolean;
};

/** What falls: group, kind. The ruin's are shown as the fall goes by. */
const FALLS: [string, Kind][] = [
  ['RingL1', 'deck'],
  ['RingL3', 'deck'],
  ['Risers', 'wall'],
  ['Ramps', 'ramp'],
  ['Gantries', 'ramp'],
  ['Piers3', 'pier'],
];
const GRAVITY = 22;

const m0 = new Matrix4();
const turn = new Matrix4();
const out = new Matrix4();
const q = new Quaternion();
const p = new Vector3();
const axis = new Vector3();
const tmp = new Vector3();
const ZERO = new Matrix4().makeScale(0, 0, 0);

const hash = (n: number) => {
  const h = Math.sin(n * 127.1 + 3.7) * 43758.5453;
  return h - Math.floor(h);
};

export type FallEvent = { x: number; y: number; z: number; th: number; level: number; kind: Kind; big: boolean };

export class Collapse {
  private pieces: Piece[] = [];
  private ruin: Piece[] = [];
  private saved = new Map<InstancedMesh, Float32Array>();
  private dirty = new Set<InstancedMesh>();
  private scanned = 0;
  /** Seconds since it began, how much is still up, whether it's all down. */
  t = 0;
  left = 0;
  running = false;

  private scanGroup(name: string, kind: Kind | null, into: Piece[]) {
    const group = bossGroup(name);
    if (!group) return;
    group.updateWorldMatrix(true, true);
    const toFrame = new Matrix4().copy((group.parent as Object3D).matrixWorld).invert();
    const meshes: InstancedMesh[] = [];
    group.traverse((o) => {
      if ((o as InstancedMesh).isInstancedMesh) meshes.push(o as InstancedMesh);
    });
    const base = new Matrix4();
    for (const im of meshes) {
      this.saved.set(im, (im.instanceMatrix.array as Float32Array).slice());
      im.geometry.computeBoundingBox();
      const c = new Vector3();
      im.geometry.boundingBox?.getCenter(c);
      base.multiplyMatrices(toFrame, im.matrixWorld);
      for (let i = 0; i < im.count; i++) {
        im.getMatrixAt(i, m0);
        p.copy(c).applyMatrix4(m0).applyMatrix4(base);
        const th = Math.atan2(-p.z - ring.cy, p.x - ring.cx);
        const r = Math.hypot(p.x - ring.cx, -p.z - ring.cy);
        const zL1 = ring.data.z_L1;
        const level = p.y < zL1 + 15 ? 1 : p.y < zL1 + 45 ? 2 : 3;
        const seed = hash(into.length + i * 0.37 + r);
        // L3's left on its outer edge's brackets, so it tips in about them; L1 either way; a riser, a pier about its foot.
        const box = im.geometry.boundingBox?.getSize(tmp);
        const size = box?.y ?? 2;
        const big = (box?.x ?? 0) * (box?.z ?? 0) > 150;
        const hinge = kind === 'deck' ? (level === 3 ? r + 12 : seed < 0.5 ? r + 12 : r - 12) : r;
        into.push({
          mesh: im,
          index: i,
          th,
          r,
          y: p.y,
          level,
          kind: kind ?? 'deck',
          seed,
          hinge,
          hingeY: kind === 'pier' || kind === 'wall' ? p.y - size * 0.5 : p.y,
          sign: kind === 'pier' || kind === 'wall' ? (seed < 0.5 ? 1 : -1) : hinge > r ? -1 : 1,
          delay: 0,
          state: 0,
          loud: false,
          big,
        });
      }
    }
  }

  /** Finds the next group's pieces, one a frame, ahead of it being needed. */
  scanSome() {
    if (this.scanned >= FALLS.length + 1 || !bossGroup('RingL1')) return;
    const row = FALLS[this.scanned];
    if (row) this.scanGroup(row[0], row[1], this.pieces);
    else this.scanGroup('Ruin', null, this.ruin);
    this.scanned++;
  }

  /** The rest of it, now. */
  scan() {
    for (let i = 0; i <= FALLS.length; i++) this.scanSome();
  }

  /** It begins: the rider at theta `th`. */
  start(th: number) {
    this.scan();
    this.restore();
    const back = th - (THREE.collapseBack * Math.PI) / 180;
    const span = THREE.collapseSeconds / Math.PI;
    const delayOf = (a: number) => Math.abs(thetaGap(back, a)) * span;
    for (const c of this.pieces) {
      // (L3 and L1 a little apart; the piers after their deck has gone; the walls with it.)
      const stagger = (c.level === 3 ? 0.45 : 0) + c.seed * 0.35 + (c.kind === 'pier' ? 1.6 : c.kind === 'wall' ? 0.8 : 0);
      c.delay = delayOf(c.th) + stagger;
      c.state = 0;
      c.loud = false;
    }
    for (const c of this.ruin) {
      c.delay = delayOf(c.th) + 1.2;
      c.state = 0;
      c.mesh.setMatrixAt(c.index, ZERO);
      this.dirty.add(c.mesh);
    }
    for (const im of this.saved.keys()) im.frustumCulled = false;
    this.t = 0;
    this.left = this.pieces.length;
    this.running = true;
  }

  /** Puts every instance back, the end of the collapse or a restart. */
  restore() {
    for (const [im, a] of this.saved) {
      (im.instanceMatrix.array as Float32Array).set(a);
      im.instanceMatrix.needsUpdate = true;
      im.frustumCulled = true;
      im.visible = true;
    }
    this.dirty.clear();
    this.running = false;
  }

  /** On a level still being ridden, nothing of that level goes near the rider; no ramp near them at all. */
  private held(c: Piece, me: { theta: number; level: number } | null) {
    if (!me || me.level === 2) return false;
    const gap = thetaGap(me.theta, c.th);
    if (c.kind === 'ramp') return Math.abs(gap) < 0.6;
    return c.level === me.level && gap > -0.12 && gap < 1.2;
  }

  update(dt: number, me: { theta: number; level: number } | null, onFall: (e: FallEvent) => void) {
    if (!this.running) return;
    this.t += dt;
    const t = this.t;
    let left = 0;
    for (const c of this.pieces) {
      if (c.state === 2) continue;
      left++;
      if (c.state === 0 && t < c.delay) continue;
      if (c.state === 0) {
        if (this.held(c, me)) {
          c.delay = t + 0.3;
          continue;
        }
        c.state = 1;
        c.delay = t;
      }
      const tau = t - c.delay;
      const dropped = this.pose(c, tau);
      if (dropped && !c.loud) {
        c.loud = true;
        if (c.kind !== 'wall') {
          p.set(ring.cx + c.r * Math.cos(c.th), c.y, -(ring.cy + c.r * Math.sin(c.th)));
          onFall({ x: p.x, y: p.y, z: p.z, th: c.th, level: c.level, kind: c.kind, big: c.big });
        }
      }
    }
    this.left = left;
    for (const c of this.ruin) {
      if (c.state === 2 || t < c.delay) continue;
      c.state = 2;
      const a = this.saved.get(c.mesh) as Float32Array;
      out.fromArray(a, c.index * 16);
      c.mesh.setMatrixAt(c.index, out);
      this.dirty.add(c.mesh);
    }
    for (const im of this.dirty) im.instanceMatrix.needsUpdate = true;
    this.dirty.clear();
  }

  /** How it stands `tau` s after going: tipping about its hinge, then falling, then gone. True once it's dropping. */
  private pose(c: Piece, tau: number) {
    const a = this.saved.get(c.mesh) as Float32Array;
    m0.fromArray(a, c.index * 16);
    const hold = c.kind === 'pier' ? 0 : 0.2 + c.seed * 0.5;
    const tip = Math.max(0, tau - hold);
    const rate = c.kind === 'pier' ? 0.22 : c.kind === 'ramp' ? 0.32 : 0.75;
    const angle = c.sign * (rate * tip * tip + (c.kind === 'pier' ? 0 : 0.012 * Math.sin(tau * 31) * (tau < hold ? 1 : 0)));
    const let_go = c.kind === 'pier' ? 2.2 : 0.55;
    const fall = Math.max(0, tip - let_go);
    const drop = 0.5 * GRAVITY * fall * fall;
    // (Down past the pit's floor, 40 m under L1's deck, or a pier gone over.)
    if (c.y - drop < ring.data.z_L1 - 46 || (c.kind === 'pier' && tip > 4.6)) {
      c.state = 2;
      c.mesh.setMatrixAt(c.index, ZERO);
      this.dirty.add(c.mesh);
      return true;
    }
    const cos = Math.cos(c.th);
    const sin = Math.sin(c.th);
    axis.set(-sin, 0, -cos);
    q.setFromAxisAngle(axis, angle);
    p.set(ring.cx + c.hinge * cos, c.hingeY, -(ring.cy + c.hinge * sin));
    turn.makeRotationFromQuaternion(q);
    tmp.copy(p).applyMatrix4(turn);
    // (Each drifts a little off the line as it goes, so a run of them doesn't fall as one.)
    const drift = (c.seed - 0.5) * 3 * fall;
    turn.setPosition(p.x - tmp.x + cos * drift, p.y - tmp.y - drop, p.z - tmp.z - sin * drift);
    out.multiplyMatrices(turn, m0);
    c.mesh.setMatrixAt(c.index, out);
    this.dirty.add(c.mesh);
    return tip > let_go * 0.5;
  }
}

// --- The chunks that come off it: collapse_chunks.glb, a pool per chunk, under gravity. ----------------------------------------------------------------------

type Chunk = { x: number; y: number; z: number; vx: number; vy: number; vz: number; spin: Vector3; angle: number; size: number; life: number };

const pos = new Vector3();
const scl = new Vector3();

export class Chunks {
  group = new Group();
  private pools: { mesh: InstancedMesh; items: Chunk[]; next: number; touched: boolean }[] = [];

  constructor(scene: Object3D, count: number) {
    const meshes: Mesh[] = [];
    scene.traverse((o) => {
      if ((o as Mesh).isMesh) meshes.push(o as Mesh);
    });
    for (const m of meshes) {
      const mesh = new InstancedMesh(m.geometry as BufferGeometry, m.material as Material, count);
      mesh.frustumCulled = false;
      for (let i = 0; i < count; i++) mesh.setMatrixAt(i, ZERO);
      this.group.add(mesh);
      this.pools.push({
        mesh,
        items: Array.from({ length: count }, () => ({ x: 0, y: 0, z: 0, vx: 0, vy: 0, vz: 0, spin: new Vector3(1, 0, 0), angle: 0, size: 1, life: -1 })),
        next: 0,
        touched: false,
      });
    }
  }

  /** One thrown off from (x, y, z), `th` round the ring for which way's out. */
  spawn(x: number, y: number, z: number, th: number, size: number) {
    if (!this.pools.length) return;
    const pool = this.pools[Math.floor(Math.random() * this.pools.length)];
    const c = pool.items[pool.next];
    pool.next = (pool.next + 1) % pool.items.length;
    const out_ = (Math.random() - 0.5) * 16;
    const along = (Math.random() - 0.5) * 10;
    Object.assign(c, {
      x: x + Math.cos(th) * out_ * 0.8,
      y,
      z: z - Math.sin(th) * out_ * 0.8,
      vx: Math.cos(th) * out_ - Math.sin(th) * along,
      vy: 2 + Math.random() * 7,
      vz: -Math.sin(th) * out_ - Math.cos(th) * along,
      angle: Math.random() * 6,
      size,
      life: 0,
    });
    c.spin.set(Math.random() - 0.5, Math.random() - 0.5, Math.random() - 0.5).normalize();
    pool.touched = true;
  }

  update(dt: number) {
    for (const pool of this.pools) {
      if (!pool.touched) continue;
      let live = false;
      for (let i = 0; i < pool.items.length; i++) {
        const c = pool.items[i];
        if (c.life < 0) continue;
        c.life += dt;
        if (c.life > 4) {
          c.life = -1;
          pool.mesh.setMatrixAt(i, ZERO);
          continue;
        }
        live = true;
        c.vy -= GRAVITY * dt;
        c.x += c.vx * dt;
        c.y += c.vy * dt;
        c.z += c.vz * dt;
        c.angle += dt * (1.5 + c.size);
        q.setFromAxisAngle(c.spin, c.angle);
        pos.set(c.x, c.y, c.z);
        scl.setScalar(c.size);
        out.compose(pos, q, scl);
        pool.mesh.setMatrixAt(i, out);
      }
      pool.mesh.instanceMatrix.needsUpdate = true;
      if (!live) pool.touched = false;
    }
  }

  clear() {
    for (const pool of this.pools) {
      for (let i = 0; i < pool.items.length; i++) {
        pool.items[i].life = -1;
        pool.mesh.setMatrixAt(i, ZERO);
      }
      pool.mesh.instanceMatrix.needsUpdate = true;
      pool.touched = false;
    }
  }
}
