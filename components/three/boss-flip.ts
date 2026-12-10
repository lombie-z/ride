import {
  AddEquation,
  BufferAttribute,
  Color,
  CustomBlending,
  DoubleSide,
  DynamicDrawUsage,
  type Group,
  InstancedBufferAttribute,
  InstancedBufferGeometry,
  LinearFilter,
  Mesh,
  NoColorSpace,
  OneFactor,
  OneMinusSrcAlphaFactor,
  ShaderMaterial,
  type Texture,
  TextureLoader,
  type WebGLRenderer,
  ZeroFactor,
} from 'three';

// The boss's flipbooks (public/textures/boss, art/boss/fx/NOTES.md for what each is): a pool of cards to one draw, each set going once by `spawn` and left to the vertex shader, or held on by
// `hold` while it's wanted (a loop's). Nothing changes on the CPU between spawns but the clock. In the core's frame or a camera's rig, whichever it's added to.

export type FlipSheet =
  | 'sparks-burst'
  | 'sparks-grind'
  | 'steam-jet'
  | 'dust-burst'
  | 'arc-burst'
  | 'arc-crackle'
  | 'candle-flame'
  | 'flame-stream'
  | 'arc-strike';

type SheetRow = {
  /** Additive, by a ramp on density (cold, hot); or premultiplied, a tint and its opacity. */
  ramp?: [string, string, string];
  tint?: string;
  opacity?: number;
  gain?: number;
  /** `v`: the card stands along its axis (its top's the book's top); `u`: it lies along it, the book's +u out. */
  along: 'u' | 'v';
  /** Where its source is on the card, 0 to 1 from its left, its bottom. */
  from: [number, number];
  fps: number;
  loop?: boolean;
};

const SHEETS: Record<FlipSheet, SheetRow> = {
  'sparks-burst': { ramp: ['#c8320a', '#ff8c28', '#fff0c8'], gain: 2.6, along: 'v', from: [0.5, 0.26], fps: 30 },
  'sparks-grind': { ramp: ['#c8320a', '#ff8c28', '#fff0c8'], gain: 2.6, along: 'u', from: [0.05, 0.15], fps: 30, loop: true },
  'steam-jet': { tint: '#c8d6f0', opacity: 0.55, along: 'u', from: [0, 0.5], fps: 28 },
  'dust-burst': { tint: '#82868e', opacity: 0.8, along: 'v', from: [0.5, 0.05], fps: 24 },
  'arc-burst': { ramp: ['#1e3cc8', '#5a8cff', '#ebf2ff'], gain: 3, along: 'v', from: [0.5, 0.5], fps: 24, loop: true },
  'arc-crackle': { ramp: ['#1e3cc8', '#5a8cff', '#ebf2ff'], gain: 3.4, along: 'u', from: [0, 0.5], fps: 24, loop: true },
  'flame-stream': { ramp: ['#961e06', '#ff7818', '#ffe8aa'], gain: 3, along: 'u', from: [0, 0.5], fps: 30, loop: true },
  'arc-strike': { ramp: ['#1e3cc8', '#5a8cff', '#ebf2ff'], gain: 4, along: 'v', from: [0.5, 1], fps: 30 },
  'candle-flame': { ramp: ['#1e3cc8', '#5a8cff', '#ebf2ff'], gain: 2.6, along: 'v', from: [0.5, 0.18], fps: 24, loop: true },
};

const VERTEX = /* glsl */ `
attribute vec4 aSpot;   // x, y, z, its length along the axis
attribute vec4 aAxis;   // the axis, then its other side's size
attribute vec4 aPlay;   // when it began (s; huge: off), frames a second (negative: flipped), how long it lasts (s; 0: held), opacity
uniform float uClock;
uniform vec3 uFrom;     // source on the card, standing along its axis (1) or lying along it (0)
uniform float uStart;
uniform float uNear;
varying vec2 vCell;
varying float vFade;
vec2 cell(float f, vec2 q, float flip) {
  float col = mod(f, 8.0);
  float row = floor(f / 8.0);
  float x = flip > 0.0 ? q.x : 1.0 - q.x;
  return vec2((col + x) / 8.0, 1.0 - (row + 1.0 - q.y) / 8.0);
}
void main() {
  float age = uClock - aPlay.x;
  if (age < 0.0 || (aPlay.z > 0.0 && age > aPlay.z)) {
    gl_Position = vec4(2.0, 2.0, 2.0, 1.0);
    return;
  }
  // (A one-shot from its first frame; a loop from anywhere, by when it began.)
  float f = mod(floor(age * abs(aPlay.y)) + uStart * floor(aPlay.x * 13.0), 64.0);
  vec4 centre = modelMatrix * vec4(aSpot.xyz, 1.0);
  vec3 axis = normalize(mat3(modelMatrix) * aAxis.xyz);
  vec3 toEye = cameraPosition - centre.xyz;
  vec3 side = cross(axis, toEye);
  // (Looking straight along it: across the screen, then.)
  float k = length(side);
  side = k > 1e-3 * length(toEye) ? side / k : vec3(viewMatrix[0][0], viewMatrix[1][0], viewMatrix[2][0]);
  vec3 world;
  if (uFrom.z > 0.5) world = centre.xyz + side * (position.x - uFrom.x) * aAxis.w + axis * (position.y - uFrom.y) * aSpot.w;
  else world = centre.xyz + axis * (position.x - uFrom.x) * aSpot.w + side * (position.y - uFrom.y) * aAxis.w;
  gl_Position = projectionMatrix * viewMatrix * vec4(world, 1.0);
  vCell = cell(f, position.xy, aPlay.y);
  // (Not in the eye: a card the camera's in is all blur.)
  vFade = aPlay.w * (uNear > 0.0 ? smoothstep(uNear * 0.3, uNear, length(toEye)) : 1.0);
}`;

const FRAGMENT = /* glsl */ `
uniform sampler2D uMap;
uniform vec3 uLow;
uniform vec3 uMid;
uniform vec3 uHigh;
uniform float uGain;
uniform float uPremult;
varying vec2 vCell;
varying float vFade;
void main() {
  float d = texture2D(uMap, vCell).r;
  if (uPremult > 0.5) {
    float a = d * vFade;
    gl_FragColor = vec4(uMid * a, a);
  } else {
    vec3 ramp = d < 0.5 ? mix(uLow, uMid, d * 2.0) : mix(uMid, uHigh, (d - 0.5) * 2.0);
    gl_FragColor = vec4(ramp * d * uGain * vFade, 0.0);
  }
  #include <colorspace_fragment>
}`;

const OFF = 1e7;
const textures = new Map<FlipSheet, { texture: Texture; ready: Promise<void>; users: number }>();

function sheetTexture(sheet: FlipSheet, gl: WebGLRenderer) {
  let held = textures.get(sheet);
  if (!held) {
    let done: () => void = () => {};
    const ready = new Promise<void>((go) => {
      done = go;
    });
    const texture = new TextureLoader().load(
      `/textures/boss/${sheet}.png`,
      (t) => {
        t.colorSpace = NoColorSpace;
        t.minFilter = t.magFilter = LinearFilter;
        t.generateMipmaps = false;
        gl.initTexture(t);
        done();
      },
      undefined,
      () => done()
    );
    held = { texture, ready, users: 0 };
    textures.set(sheet, held);
  }
  held.users += 1;
  return held;
}

export class Flip {
  readonly mesh: Mesh<InstancedBufferGeometry, ShaderMaterial>;
  readonly ready: Promise<void>;
  private spot: InstancedBufferAttribute;
  private axis: InstancedBufferAttribute;
  private play: InstancedBufferAttribute;
  private next = 0;
  private lastEnd = -1;
  private readonly row: SheetRow;

  constructor(
    readonly sheet: FlipSheet,
    readonly capacity: number,
    gl: WebGLRenderer,
    renderOrder = 8,
    near = 0
  ) {
    const row = SHEETS[sheet];
    this.row = row;
    const held = sheetTexture(sheet, gl);
    this.ready = held.ready;
    const geometry = new InstancedBufferGeometry();
    geometry.setAttribute('position', new BufferAttribute(new Float32Array([0, 0, 0, 1, 0, 0, 1, 1, 0, 0, 1, 0]), 3));
    geometry.setIndex([0, 1, 2, 0, 2, 3]);
    const make = (name: string, fill?: number) => {
      const a = new InstancedBufferAttribute(new Float32Array(capacity * 4), 4);
      a.setUsage(DynamicDrawUsage);
      if (fill !== undefined) for (let i = 0; i < capacity; i++) a.setX(i, fill);
      geometry.setAttribute(name, a);
      return a;
    };
    this.spot = make('aSpot');
    this.axis = make('aAxis');
    this.play = make('aPlay', OFF);
    geometry.instanceCount = capacity;
    const premult = !row.ramp;
    const material = new ShaderMaterial({
      vertexShader: VERTEX,
      fragmentShader: FRAGMENT,
      uniforms: {
        uMap: { value: held.texture },
        uClock: { value: 0 },
        uStart: { value: row.loop ? 1 : 0 },
        uNear: { value: near },
        uFrom: { value: [row.from[0], row.from[1], row.along === 'v' ? 1 : 0] },
        uLow: { value: new Color(row.ramp?.[0] ?? '#000000') },
        uMid: { value: new Color(row.ramp?.[1] ?? row.tint ?? '#ffffff') },
        uHigh: { value: new Color(row.ramp?.[2] ?? '#ffffff') },
        uGain: { value: row.gain ?? 1 },
        uPremult: { value: premult ? 1 : 0 },
      },
      side: DoubleSide,
      transparent: true,
      depthWrite: false,
      toneMapped: false,
      blending: CustomBlending,
      blendEquation: AddEquation,
      blendSrc: OneFactor,
      blendDst: premult ? OneMinusSrcAlphaFactor : OneFactor,
      blendSrcAlpha: ZeroFactor,
      blendDstAlpha: OneFactor,
    });
    this.mesh = new Mesh(geometry, material);
    this.mesh.frustumCulled = false;
    this.mesh.visible = false;
    this.mesh.renderOrder = renderOrder;
    this.mesh.name = `BossFlip-${sheet}`;
  }

  /** The clock (s), each frame, whether or not anything's going: hides it when nothing is. */
  tick(clock: number) {
    this.mesh.material.uniforms.uClock.value = clock;
    this.mesh.visible = clock < this.lastEnd;
  }

  /** One card, from `clock`, its source at (x, y, z), along (dx, dy, dz). Its length that way and its other way, how bright, and for how long (s; a one-shot's whole book by default, a loop's half a second). */
  spawn(clock: number, x: number, y: number, z: number, dx: number, dy: number, dz: number, length: number, across: number, fade = 1, life = 0, delay = 0) {
    const i = this.next;
    this.next = (i + 1) % this.capacity;
    const fps = this.row.fps;
    const lasts = life || (this.row.loop ? 0.5 : 64 / fps);
    const flip = Math.random() < 0.5 ? -1 : 1;
    this.spot.setXYZW(i, x, y, z, length);
    this.axis.setXYZW(i, dx, dy, dz, across);
    this.play.setXYZW(i, clock + delay, fps * flip, lasts, fade);
    this.spot.needsUpdate = this.axis.needsUpdate = this.play.needsUpdate = true;
    this.lastEnd = Math.max(this.lastEnd, clock + delay + lasts);
    this.mesh.visible = true;
  }

  /** A looping sheet's card `i`, held there this frame: call it each frame it's wanted, then `show`. Fade 0 hides it. */
  hold(i: number, clock: number, x: number, y: number, z: number, dx: number, dy: number, dz: number, length: number, across: number, fade = 1, seed = 0) {
    this.spot.setXYZW(i, x, y, z, length);
    this.axis.setXYZW(i, dx, dy, dz, across);
    this.play.setXYZW(i, fade > 0 ? seed : OFF, this.row.fps, 0, fade);
    this.spot.needsUpdate = this.axis.needsUpdate = this.play.needsUpdate = true;
    if (fade > 0) this.lastEnd = Math.max(this.lastEnd, clock + 0.1);
    this.mesh.visible ||= fade > 0;
  }

  addTo(parent: Group) {
    parent.add(this.mesh);
  }

  dispose() {
    this.mesh.removeFromParent();
    this.mesh.geometry.dispose();
    this.mesh.material.dispose();
    const held = textures.get(this.sheet);
    if (held && --held.users <= 0) {
      held.texture.dispose();
      textures.delete(this.sheet);
    }
  }
}
