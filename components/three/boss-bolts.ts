import {
  AdditiveBlending,
  BufferAttribute,
  BufferGeometry,
  DynamicDrawUsage,
  type Group,
  InstancedBufferAttribute,
  InstancedBufferGeometry,
  Mesh,
  MeshBasicMaterial,
  ShaderMaterial,
  type Vector3,
} from 'three';

// What the boss's fight lights the air with, past the flipbooks (components/three/boss-flip.ts): lines made of camera-facing quads, a jagged path worked out afresh each frame for the lightning, and soft
// glows standing in for lights (a light added mid-ride would recompile every material). One draw each. Lines and glows are added in the core's frame; a width's in metres but held to at least a
// pixel or two of the scene's 1/7, however far off it is.

export class Lines {
  readonly mesh: Mesh<BufferGeometry, MeshBasicMaterial>;
  private position: BufferAttribute;
  private colour: BufferAttribute;
  private n = 0;
  /** The camera, in the same frame as the lines. */
  readonly eye = { x: 0, y: 0, z: 0 };
  /** How wide, per metre off, a line has to be to keep to a scene pixel. */
  floor = 0.016;
  /** And as wide, per metre off, as it's let be: right up at the eye a line's only a hand's width. */
  ceil = 0.09;

  constructor(readonly capacity = 1400) {
    const g = new BufferGeometry();
    this.position = new BufferAttribute(new Float32Array(capacity * 12), 3);
    this.colour = new BufferAttribute(new Float32Array(capacity * 12), 3);
    this.position.setUsage(DynamicDrawUsage);
    this.colour.setUsage(DynamicDrawUsage);
    g.setAttribute('position', this.position);
    g.setAttribute('color', this.colour);
    const index = new Uint32Array(capacity * 6);
    for (let i = 0; i < capacity; i++) index.set([i * 4, i * 4 + 1, i * 4 + 2, i * 4 + 1, i * 4 + 3, i * 4 + 2], i * 6);
    g.setIndex(new BufferAttribute(index, 1));
    g.setDrawRange(0, 0);
    const material = new MeshBasicMaterial({
      vertexColors: true,
      transparent: true,
      depthWrite: false,
      blending: AdditiveBlending,
      toneMapped: false,
      fog: false,
      side: 2,
    });
    this.mesh = new Mesh(g, material);
    this.mesh.frustumCulled = false;
    this.mesh.renderOrder = 9;
    this.mesh.name = 'BossLines';
  }

  begin(eye: Vector3) {
    this.n = 0;
    this.eye.x = eye.x;
    this.eye.y = eye.y;
    this.eye.z = eye.z;
  }

  /**
   * A line through `count` points (xyz, flat), `width(t)` across at t along it, colour (r, g, b) brightened by `bright(t)` (past 1 for the bloom). Each point's side is worked out from the line's
   * way there and the eye, so it stands facing it and its quads meet.
   */
  line(pts: Float32Array, count: number, width: (t: number) => number, r: number, g: number, b: number, bright: (t: number) => number = () => 1) {
    const room = this.capacity - this.n;
    const segments = Math.min(count - 1, room);
    if (segments <= 0) return;
    const P = this.position.array as Float32Array;
    const C = this.colour.array as Float32Array;
    let sax = 0;
    let say = 0;
    let saz = 0;
    let ka = 0;
    for (let i = 0; i <= segments; i++) {
      const j = i * 3;
      const prev = Math.max(0, i - 1) * 3;
      const next = Math.min(count - 1, i + 1) * 3;
      const dx = pts[next] - pts[prev];
      const dy = pts[next + 1] - pts[prev + 1];
      const dz = pts[next + 2] - pts[prev + 2];
      const ex = this.eye.x - pts[j];
      const ey = this.eye.y - pts[j + 1];
      const ez = this.eye.z - pts[j + 2];
      let sx = dy * ez - dz * ey;
      let sy = dz * ex - dx * ez;
      let sz = dx * ey - dy * ex;
      const len = Math.hypot(sx, sy, sz) || 1;
      const off = Math.hypot(ex, ey, ez);
      const t = i / Math.max(1, count - 1);
      const w = 0.5 * Math.min(Math.max(width(t), off * this.floor), off * this.ceil);
      sx = (sx / len) * w;
      sy = (sy / len) * w;
      sz = (sz / len) * w;
      const k = bright(t);
      if (i > 0) {
        const v = this.n * 12;
        const o = j - 3;
        P[v] = pts[o] - sax;
        P[v + 1] = pts[o + 1] - say;
        P[v + 2] = pts[o + 2] - saz;
        P[v + 3] = pts[o] + sax;
        P[v + 4] = pts[o + 1] + say;
        P[v + 5] = pts[o + 2] + saz;
        P[v + 6] = pts[j] - sx;
        P[v + 7] = pts[j + 1] - sy;
        P[v + 8] = pts[j + 2] - sz;
        P[v + 9] = pts[j] + sx;
        P[v + 10] = pts[j + 1] + sy;
        P[v + 11] = pts[j + 2] + sz;
        for (let q = 0; q < 2; q++) {
          C[v + q * 3] = r * ka;
          C[v + q * 3 + 1] = g * ka;
          C[v + q * 3 + 2] = b * ka;
          C[v + 6 + q * 3] = r * k;
          C[v + 6 + q * 3 + 1] = g * k;
          C[v + 6 + q * 3 + 2] = b * k;
        }
        this.n++;
      }
      sax = sx;
      say = sy;
      saz = sz;
      ka = k;
    }
  }

  end() {
    this.mesh.geometry.setDrawRange(0, this.n * 6);
    this.mesh.visible = this.n > 0;
    if (!this.n) return;
    const used = this.n * 12;
    this.position.clearUpdateRanges();
    this.colour.clearUpdateRanges();
    this.position.addUpdateRange(0, used);
    this.colour.addUpdateRange(0, used);
    this.position.needsUpdate = true;
    this.colour.needsUpdate = true;
  }

  addTo(parent: Group) {
    parent.add(this.mesh);
  }

  dispose() {
    this.mesh.removeFromParent();
    this.mesh.geometry.dispose();
    this.mesh.material.dispose();
  }
}

/** A jagged path from (ax, ay, az) to (bx, by, bz), by halving: into `out`, 2^levels + 1 points; how wild, as a share of its length. Returns how many. */
export function jag(out: Float32Array, ax: number, ay: number, az: number, bx: number, by: number, bz: number, wild: number, levels: number) {
  const n = 2 ** levels;
  const put = (i: number, x: number, y: number, z: number) => {
    out[i * 3] = x;
    out[i * 3 + 1] = y;
    out[i * 3 + 2] = z;
  };
  put(0, ax, ay, az);
  put(n, bx, by, bz);
  let step = n;
  let amp = Math.hypot(bx - ax, by - ay, bz - az) * wild;
  while (step > 1) {
    const half = step / 2;
    for (let i = half; i < n; i += step) {
      const a = (i - half) * 3;
      const b = (i + half) * 3;
      put(
        i,
        (out[a] + out[b]) / 2 + (Math.random() - 0.5) * amp,
        (out[a + 1] + out[b + 1]) / 2 + (Math.random() - 0.5) * amp,
        (out[a + 2] + out[b + 2]) / 2 + (Math.random() - 0.5) * amp
      );
    }
    amp *= 0.56;
    step = half;
  }
  return n + 1;
}

const GLOW_VERTEX = /* glsl */ `
attribute vec4 aSpot;
attribute vec4 aTint;
varying vec2 vQ;
varying vec3 vTint;
void main() {
  vQ = position.xy;
  vTint = aTint.rgb * aTint.a;
  vec4 mv = modelViewMatrix * vec4(aSpot.xyz, 1.0);
  mv.xy += position.xy * aSpot.w;
  gl_Position = projectionMatrix * mv;
  if (aTint.a <= 0.0) gl_Position = vec4(2.0, 2.0, 2.0, 1.0);
}`;
const GLOW_FRAGMENT = /* glsl */ `
varying vec2 vQ;
varying vec3 vTint;
void main() {
  float d = max(0.0, 1.0 - dot(vQ, vQ));
  gl_FragColor = vec4(vTint * d * d, 0.0);
}`;

/** Soft round glows, each frame's asked for by `put`: light on the air, not on anything. */
export class Glows {
  readonly mesh: Mesh<InstancedBufferGeometry, ShaderMaterial>;
  private spot: InstancedBufferAttribute;
  private tint: InstancedBufferAttribute;
  private n = 0;

  constructor(readonly capacity = 48) {
    const g = new InstancedBufferGeometry();
    g.setAttribute('position', new BufferAttribute(new Float32Array([-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, 1, 0]), 3));
    g.setIndex([0, 1, 2, 0, 2, 3]);
    this.spot = new InstancedBufferAttribute(new Float32Array(capacity * 4), 4);
    this.tint = new InstancedBufferAttribute(new Float32Array(capacity * 4), 4);
    this.spot.setUsage(DynamicDrawUsage);
    this.tint.setUsage(DynamicDrawUsage);
    g.setAttribute('aSpot', this.spot);
    g.setAttribute('aTint', this.tint);
    g.instanceCount = 0;
    const material = new ShaderMaterial({
      vertexShader: GLOW_VERTEX,
      fragmentShader: GLOW_FRAGMENT,
      transparent: true,
      depthWrite: false,
      blending: AdditiveBlending,
      toneMapped: false,
    });
    this.mesh = new Mesh(g, material);
    this.mesh.frustumCulled = false;
    this.mesh.renderOrder = 7;
    this.mesh.name = 'BossGlows';
  }

  begin() {
    this.n = 0;
  }

  put(x: number, y: number, z: number, size: number, r: number, g: number, b: number, strength = 1) {
    if (this.n >= this.capacity || strength <= 0) return;
    this.spot.setXYZW(this.n, x, y, z, size);
    this.tint.setXYZW(this.n, r, g, b, strength);
    this.n++;
  }

  end() {
    this.mesh.geometry.instanceCount = this.n;
    this.mesh.visible = this.n > 0;
    this.spot.needsUpdate = true;
    this.tint.needsUpdate = true;
  }

  addTo(parent: Group) {
    parent.add(this.mesh);
  }

  dispose() {
    this.mesh.removeFromParent();
    this.mesh.geometry.dispose();
    this.mesh.material.dispose();
  }
}
