import {
  AddEquation,
  BufferAttribute,
  Color,
  CustomBlending,
  DoubleSide,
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
} from 'three';

// The boss's flipbooks (public/textures/boss, art/boss/fx/NOTES.md): a pool of camera-facing cards per book, one draw each, spawned by writing one slot; all the playing's in the vertex shader. Cards go as they
// come, fog and all, in the scene's own linear buffer.

const VERTEX = /* glsl */ `
attribute vec4 aAt;    // x, y, z, size
attribute vec4 aPlay;  // born, frames a second, frames in all, shade
attribute float aSpin;
uniform float uClock;
uniform float uBase;
uniform vec2 uFog;
varying vec2 vCell;
varying float vShade;
varying float vFog;
void main() {
  float t = uClock - aPlay.x;
  float f = t * aPlay.y;
  if (t < 0.0 || f >= aPlay.z || aAt.w <= 0.0) {
    gl_Position = vec4(2.0, 2.0, 2.0, 1.0);
    return;
  }
  vec2 q = position.xy;
  vec2 flat_ = (q - vec2(0.5, uBase)) * aAt.w;
  float c = cos(aSpin);
  float s = sin(aSpin);
  vec4 mv = modelViewMatrix * vec4(aAt.xyz, 1.0);
  mv.xy += vec2(flat_.x * c - flat_.y * s, flat_.x * s + flat_.y * c);
  gl_Position = projectionMatrix * mv;
  float frame = floor(f);
  float col = mod(frame, 8.0);
  float row = floor(frame / 8.0);
  vCell = vec2((col + q.x) / 8.0, 1.0 - (row + 1.0 - q.y) / 8.0);
  vShade = aPlay.w;
  vFog = smoothstep(uFog.x, uFog.y, -mv.z);
}`;

const FRAGMENT = /* glsl */ `
uniform sampler2D uMap;
uniform vec3 uTint;
uniform vec3 uHot;
uniform vec3 uHaze;
uniform float uOpacity;
uniform float uAdd;
varying vec2 vCell;
varying float vShade;
varying float vFog;
void main() {
  float d = texture2D(uMap, vCell).r;
  if (d < 0.01) discard;
  vec3 colour = mix(uTint, uHot, smoothstep(0.35, 1.0, d)) * vShade;
  colour = mix(colour, uHaze, vFog * (1.0 - uAdd));
  float a = d * uOpacity * (1.0 - uAdd * vFog);
  gl_FragColor = vec4(colour * a, a * (1.0 - uAdd));
  #include <colorspace_fragment>
}`;

export type BookOptions = {
  url: string;
  count: number;
  /** Additive (hot things) or over what's behind it. */
  additive?: boolean;
  /** Its colour at low density, and at full. */
  tint: string;
  hot?: string;
  opacity?: number;
  /** Where on the card its origin is (share up from the bottom): dust's base is on the ground, sparks' 26% up. */
  base?: number;
};

let loader: TextureLoader | null = null;

/** Loads the sheet: as the notes say, its grey's density, linear, no mips. */
export async function loadSheet(url: string) {
  loader ??= new TextureLoader();
  const t = await loader.loadAsync(url);
  t.colorSpace = NoColorSpace;
  t.generateMipmaps = false;
  t.minFilter = LinearFilter;
  t.magFilter = LinearFilter;
  return t;
}

export class Flipbook {
  mesh: Mesh;
  private at: InstancedBufferAttribute;
  private play: InstancedBufferAttribute;
  private spin: InstancedBufferAttribute;
  private next = 0;
  private count: number;
  private material: ShaderMaterial;
  clock = 0;

  constructor(texture: Texture, o: BookOptions) {
    this.count = o.count;
    const g = new InstancedBufferGeometry();
    g.setAttribute('position', new BufferAttribute(new Float32Array([0, 0, 0, 1, 0, 0, 1, 1, 0, 0, 1, 0]), 3));
    g.setIndex([0, 1, 2, 0, 2, 3]);
    this.at = new InstancedBufferAttribute(new Float32Array(o.count * 4), 4);
    this.play = new InstancedBufferAttribute(new Float32Array(o.count * 4), 4);
    this.spin = new InstancedBufferAttribute(new Float32Array(o.count), 1);
    g.setAttribute('aAt', this.at);
    g.setAttribute('aPlay', this.play);
    g.setAttribute('aSpin', this.spin);
    g.instanceCount = o.count;
    this.material = new ShaderMaterial({
      vertexShader: VERTEX,
      fragmentShader: FRAGMENT,
      uniforms: {
        uMap: { value: texture },
        uClock: { value: 0 },
        uBase: { value: o.base ?? 0 },
        uFog: { value: [60, 700] },
        uTint: { value: new Color(o.tint) },
        uHot: { value: new Color(o.hot ?? o.tint) },
        uHaze: { value: new Color('#0d1b3c') },
        uOpacity: { value: o.opacity ?? 1 },
        uAdd: { value: o.additive ? 1 : 0 },
      },
      transparent: true,
      depthWrite: false,
      side: DoubleSide,
      toneMapped: false,
      blending: CustomBlending,
      blendEquation: AddEquation,
      blendSrc: OneFactor,
      blendDst: OneMinusSrcAlphaFactor,
    });
    this.mesh = new Mesh(g, this.material);
    this.mesh.frustumCulled = false;
    this.mesh.renderOrder = 8;
  }

  /** A card at (x, y, z) in the parent's frame, `size` m wide. */
  spawn(x: number, y: number, z: number, size: number, { fps = 24, frames = 64, shade = 1, spin = 0 } = {}) {
    const i = this.next;
    this.next = (i + 1) % this.count;
    this.at.setXYZW(i, x, y, z, size);
    this.play.setXYZW(i, this.clock, fps, frames, shade);
    this.spin.setX(i, spin);
    this.at.needsUpdate = true;
    this.play.needsUpdate = true;
    this.spin.needsUpdate = true;
  }

  /** Clears every card. */
  clear() {
    this.at.array.fill(0);
    this.at.needsUpdate = true;
  }

  update(dt: number, haze: Color) {
    this.clock += dt;
    this.material.uniforms.uClock.value = this.clock;
    (this.material.uniforms.uHaze.value as Color).copy(haze);
  }

  dispose() {
    this.mesh.geometry.dispose();
    this.material.dispose();
  }
}
