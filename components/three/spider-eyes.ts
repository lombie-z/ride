import {
  BufferAttribute,
  BufferGeometry,
  type Camera,
  DoubleSide,
  InstancedBufferAttribute,
  InstancedBufferGeometry,
  LinearMipmapLinearFilter,
  Mesh,
  MeshBasicMaterial,
  NearestFilter,
  type Object3D,
  PerspectiveCamera,
  Scene,
  ShaderMaterial,
  SRGBColorSpace,
  TextureLoader,
  WebGLRenderer,
} from 'three';
import { survivor } from '@/lib/boss-three';
import { isLightDevice } from '@/lib/journey';
import { ring } from '@/lib/ring';
import type { Spider, SpiderLeg } from './spider-rig';

// The eyes on his legs, at the screen's own resolution: the deliberate clash with the pixelated scene the owner asked for (art/boss/SITE.md). The main canvas's whole buffer is the 1/7 scene, so nothing drawn into
// it can be finer: this is a second WebGL canvas right over it, under the overlays, drawn with the same camera after the composer. It can't read the scene's depth, so what should hide an eye is drawn into its
// own depth first: the legs' and body's real meshes (their geometry shared), L2's deck and rails, and a wedge for the bars. The eyes are instanced quads of public/models/boss/spider_eye_atlas.png, each worked
// out on the near side of its leg from the rig's `eyes` extras (art/boss/assets/_spider.py), cut out with an alpha test, so there's nothing to sort.

const CELLS = 4;
/** The atlas's eye fills this much of a cell's half width (spider_eye_atlas.json): a quad's half width is the eye's over this. */
const FILL = 0.5 / 0.34375;
const POSE = { stare: 0, look: 1, half: 9, slit: 10, shut: 11 };
/** Each eye's numbers on the rig's extras. */
const STRIDE = 9;

const VERTEX = /* glsl */ `
attribute vec4 aAt;    // world x, y, z, half width
attribute vec3 aPose;  // cell, turn, how much of its height shows
varying vec2 vUv;
void main() {
  if (aAt.w <= 0.0) {
    gl_Position = vec4(2.0, 2.0, 2.0, 1.0);
    return;
  }
  vec4 mv = viewMatrix * vec4(aAt.xyz, 1.0);
  // (Off its leg's surface, a little, toward the eye: the quad's flat, the leg isn't.)
  mv.xyz += normalize(-mv.xyz) * aAt.w * 0.55;
  vec2 q = position.xy * aAt.w * ${FILL.toFixed(4)};
  q.y *= aPose.z;
  float c = cos(aPose.y);
  float s = sin(aPose.y);
  mv.xy += vec2(q.x * c - q.y * s, q.x * s + q.y * c);
  gl_Position = projectionMatrix * mv;
  float col = mod(aPose.x, ${CELLS}.0);
  float row = floor(aPose.x / ${CELLS}.0);
  vec2 k = position.xy * 0.5 + 0.5;
  vUv = vec2((col + k.x) / ${CELLS}.0, 1.0 - (row + 1.0 - k.y) / ${CELLS}.0);
}`;

const FRAGMENT = /* glsl */ `
uniform sampler2D uMap;
uniform float uLight;
varying vec2 vUv;
void main() {
  vec4 t = texture2D(uMap, vUv);
  if (t.a < 0.5) discard;
  gl_FragColor = vec4(t.rgb * uLight, 1.0);
  #include <colorspace_fragment>
}`;

/** Draws a shape straight in the view's own coordinates, nearest of all: the bike's bars, a wedge up from the bottom of the screen. */
const WEDGE_VERTEX = /* glsl */ `
void main() {
  gl_Position = vec4(position.xy, -1.0, 1.0);
}`;

type EyeGroup = { node: Object3D; leg: SpiderLeg; start: number; count: number; data: Float32Array; socket: boolean };
type Proxy = { mesh: Mesh; source: Object3D; leg: SpiderLeg | null };

export class SpiderEyes {
  private spider: Spider;
  private canvas: HTMLCanvasElement;
  private renderer: WebGLRenderer;
  private scene = new Scene();
  private groups: EyeGroup[] = [];
  private proxies: Proxy[] = [];
  private deck: Mesh | null = null;
  private at: InstancedBufferAttribute;
  private pose: InstancedBufferAttribute;
  private material: ShaderMaterial;
  private geometry: InstancedBufferGeometry;
  private depth = new MeshBasicMaterial({ colorWrite: false, side: DoubleSide });
  private warmCamera = new PerspectiveCamera();
  private shown = false;
  private width = 0;
  private height = 0;
  private time = 0;
  private last = 0;

  constructor(spider: Spider) {
    this.spider = spider;
    this.canvas = document.createElement('canvas');
    this.canvas.setAttribute('aria-hidden', 'true');
    this.canvas.style.cssText = 'position:fixed;inset:0;width:100%;height:100%;z-index:2;pointer-events:none;visibility:hidden;';
    // (The renderer first: if there's no context to be had it throws, and no canvas is left in the page.)
    this.renderer = new WebGLRenderer({ canvas: this.canvas, alpha: true, antialias: false, stencil: false, powerPreference: 'high-performance' });
    document.body.appendChild(this.canvas);
    this.renderer.setClearColor(0x000000, 0);
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, isLightDevice() ? 1.5 : 2));
    this.scene.matrixWorldAutoUpdate = false;

    // Every eye, as its node has it; a big one at each target.
    let total = 0;
    for (const leg of spider.legs) {
      for (const node of [leg.hip, leg.knee, leg.target, leg.ankle]) {
        const list = node.userData.eyes as number[] | undefined;
        if (list?.length) {
          const data = Float32Array.from(list);
          const count = data.length / STRIDE;
          this.groups.push({ node, leg, start: total, count, data, socket: false });
          total += count;
        }
      }
      // (The socket's: on the leg's axis at the node, facing the camera. x, y, dx, dy, r, phi, size, tilt, seed.)
      const dir = Math.atan2(leg.ankle.position.y, leg.ankle.position.x);
      const data = Float32Array.from([0, 0, Math.cos(dir), Math.sin(dir), leg.socket * 0.5, 0, leg.socket, 0, 0.5]);
      this.groups.push({ node: leg.target, leg, start: total, count: 1, data, socket: true });
      total += 1;
    }

    this.geometry = new InstancedBufferGeometry();
    this.geometry.setAttribute('position', new BufferAttribute(new Float32Array([-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, 1, 0]), 3));
    this.geometry.setIndex([0, 1, 2, 0, 2, 3]);
    this.at = new InstancedBufferAttribute(new Float32Array(total * 4), 4);
    this.pose = new InstancedBufferAttribute(new Float32Array(total * 3), 3);
    this.geometry.setAttribute('aAt', this.at);
    this.geometry.setAttribute('aPose', this.pose);
    this.geometry.instanceCount = total;
    this.material = new ShaderMaterial({
      vertexShader: VERTEX,
      fragmentShader: FRAGMENT,
      uniforms: { uMap: { value: null }, uLight: { value: 0.92 } },
      side: DoubleSide,
    });
    const quads = new Mesh(this.geometry, this.material);
    quads.frustumCulled = false;
    quads.matrixAutoUpdate = false;
    quads.renderOrder = 2;

    // What hides them: his own meshes, sharing their geometry.
    const proxy = (source: Object3D, leg: SpiderLeg | null) => {
      source.traverse((o) => {
        // (Only what's on this node: its child nodes are proxied on their own.)
        if (!(o as Mesh).isMesh) return;
        let owner: Object3D | null = o;
        while (owner && owner !== source && !isChainNode(owner)) owner = owner.parent;
        if (owner !== source) return;
        const mesh = new Mesh((o as Mesh).geometry, this.depth);
        mesh.matrixAutoUpdate = false;
        mesh.frustumCulled = false;
        mesh.renderOrder = 0;
        this.scene.add(mesh);
        this.proxies.push({ mesh, source: o, leg });
      });
    };
    for (const leg of spider.legs) {
      for (const node of [leg.hip, leg.knee, leg.target, leg.ankle]) proxy(node, leg);
    }
    for (const name of ['sinew', 'bike', 'rider', 'rider_head']) {
      const o = spider.body.getObjectByName(name);
      if (o) proxy(o, null);
    }
    this.deck = new Mesh(deckGeometry(), this.depth);
    this.deck.matrixAutoUpdate = false;
    this.deck.frustumCulled = false;
    this.scene.add(this.deck);
    const bars = new Mesh(
      new BufferGeometry()
        .setAttribute('position', new BufferAttribute(new Float32Array([-1, -1, 0, 1, -1, 0, 0.42, -0.5, 0, -0.42, -0.5, 0]), 3))
        .setIndex([0, 1, 2, 0, 2, 3]),
      new ShaderMaterial({ vertexShader: WEDGE_VERTEX, fragmentShader: 'void main() { gl_FragColor = vec4(0.0); }', colorWrite: false, side: DoubleSide })
    );
    bars.frustumCulled = false;
    bars.matrixAutoUpdate = false;
    this.scene.add(bars);
    this.scene.add(quads);
  }

  /** The atlas, and everything uploaded and compiled, drawn once with the canvas hidden: nothing to wait for as it's first shown. */
  async load() {
    const atlas = await new TextureLoader().loadAsync('/models/boss/spider_eye_atlas.png');
    atlas.colorSpace = SRGBColorSpace;
    atlas.magFilter = NearestFilter;
    atlas.minFilter = LinearMipmapLinearFilter;
    atlas.anisotropy = 4;
    this.material.uniforms.uMap.value = atlas;
    this.fit();
    // (Not all in one go: the shaders off the main thread where it can, then a frame later the first draw, with every eye off: buffers and atlas up.)
    await this.renderer.compileAsync(this.scene, this.warmCamera);
    await new Promise((go) => requestAnimationFrame(go));
    for (const p of this.proxies) p.mesh.visible = true;
    this.renderer.render(this.scene, this.warmCamera);
  }

  private fit() {
    const w = window.innerWidth;
    const h = window.innerHeight;
    if (w !== this.width || h !== this.height) {
      this.width = w;
      this.height = h;
      this.renderer.setSize(w, h, false);
    }
  }

  /** After the composer's frame: same camera, same matrices. */
  render(camera: Camera, shown: boolean) {
    if (shown !== this.shown) {
      this.shown = shown;
      this.canvas.style.visibility = shown ? 'visible' : 'hidden';
      if (!shown) this.renderer.clear();
    }
    if (!shown) return;
    const now = performance.now();
    this.time += Math.min(0.1, (now - this.last) / 1000);
    this.last = now;
    this.fit();
    this.writeEyes(camera);
    for (const p of this.proxies) {
      const visible = p.leg ? p.source.visible && chainVisible(p.source) : p.source.visible;
      p.mesh.visible = visible;
      if (visible) p.mesh.matrixWorld.copy(p.source.matrixWorld);
    }
    if (this.deck) {
      const frame = this.spider.root.parent;
      if (frame) this.deck.matrixWorld.copy(frame.matrixWorld);
    }
    this.renderer.render(this.scene, camera);
  }

  /** Each eye on the near side of its leg: round the leg by `phi` from what faces the camera. */
  private writeEyes(camera: Camera) {
    const cam = camera.matrixWorld.elements;
    const cx = cam[12];
    const cy = cam[13];
    const cz = cam[14];
    const view = camera.matrixWorldInverse.elements;
    const at = this.at.array as Float32Array;
    const pose = this.pose.array as Float32Array;
    const t = this.time;
    const hiding = this.spider.body.visible;
    for (const g of this.groups) {
      const { leg, node, data, start, count } = g;
      // Below the break: shutting as it falls. Hidden chain: gone.
      const below = node === leg.target || node === leg.ankle;
      const off = !hiding || leg.grow <= 0 || (below && (!leg.alive ? !leg.target.visible : false));
      if (off) {
        for (let i = 0; i < count; i++) at[(start + i) * 4 + 3] = 0;
        continue;
      }
      const shut = below && !leg.alive ? Math.max(0, 1 - leg.fall * 2.2) : 1;
      const m = node.matrixWorld.elements;
      const s2 = m[0] * m[0] + m[1] * m[1] + m[2] * m[2];
      const scale = Math.sqrt(s2);
      const dx = cx - m[12];
      const dy = cy - m[13];
      const dz = cz - m[14];
      const lx = (m[0] * dx + m[1] * dy + m[2] * dz) / s2;
      const ly = (m[4] * dx + m[5] * dy + m[6] * dz) / s2;
      const lz = (m[8] * dx + m[9] * dy + m[10] * dz) / s2;
      for (let i = 0; i < count; i++) {
        const k = i * STRIDE;
        const x = data[k];
        const y = data[k + 1];
        const ax = data[k + 2];
        const ay = data[k + 3];
        const r = data[k + 4];
        const phi = data[k + 5];
        const size = data[k + 6];
        const tilt = data[k + 7];
        const seed = data[k + 8];
        // From the axis to the camera, square to the axis; then round by phi.
        const vx = lx - x;
        const vy = ly - y;
        const along = vx * ax + vy * ay;
        let nx = vx - ax * along;
        let ny = vy - ay * along;
        let nz = lz;
        const len = Math.hypot(nx, ny, nz) || 1;
        nx /= len;
        ny /= len;
        nz /= len;
        const co = Math.cos(phi);
        const si = Math.sin(phi);
        // (a x n: the axis has no z.)
        const qx = nx * co + ay * nz * si;
        const qy = ny * co - ax * nz * si;
        const qz = nz * co + (ax * ny - ay * nx) * si;
        const px = x + r * qx;
        const py = y + r * qy;
        const pz = r * qz;
        const j = (start + i) * 4;
        at[j] = m[0] * px + m[4] * py + m[8] * pz + m[12];
        at[j + 1] = m[1] * px + m[5] * py + m[9] * pz + m[13];
        at[j + 2] = m[2] * px + m[6] * py + m[10] * pz + m[14];
        // Which way its long axis lies on the screen: along its leg, then its own tilt; never upside down.
        const wx = m[0] * ax + m[4] * ay;
        const wy = m[1] * ax + m[5] * ay;
        const wz = m[2] * ax + m[6] * ay;
        let angle = Math.atan2(view[1] * wx + view[5] * wy + view[9] * wz, view[0] * wx + view[4] * wy + view[8] * wz) + tilt;
        if (Math.cos(angle) < 0) angle += Math.PI;
        // How open: its leg's, a blink of its own now and then.
        const f = (t * (0.11 + 0.17 * seed) + seed * 7) % 1;
        const blink = f < 0.03 ? Math.abs(f / 0.015 - 1) : 1;
        const open = leg.open * shut * blink;
        let cell: number;
        if (open <= 0.04) cell = POSE.shut;
        else if (open < 0.4) cell = POSE.slit;
        else if (open < 0.8) cell = POSE.half;
        else if (g.socket || leg.lit > 0.5) cell = POSE.stare;
        else {
          // Mostly on you; each glances off now and then, then back.
          const glance = Math.sin(t * (0.21 + 0.3 * seed) + seed * 40);
          cell = glance > 0.72 ? POSE.look + Math.floor(seed * 8) : POSE.stare;
        }
        // (Grown in with its leg.)
        at[j + 3] = size * scale * Math.min(1, Math.max(0, leg.open * 1.3));
        const p = (start + i) * 3;
        pose[p] = cell;
        pose[p + 1] = angle;
        pose[p + 2] = 0.8 + 0.2 * co;
      }
    }
    this.at.needsUpdate = true;
    this.pose.needsUpdate = true;
  }

  dispose() {
    this.canvas.remove();
    this.geometry.dispose();
    this.material.dispose();
    this.depth.dispose();
    this.deck?.geometry.dispose();
    this.renderer.dispose();
    this.renderer.forceContextLoss();
  }
}

const CHAIN = new Set(['hip', 'knee', 'target', 'ankle', 'tip']);
const isChainNode = (o: Object3D) => CHAIN.has(o.name);
function chainVisible(o: Object3D) {
  let n: Object3D | null = o;
  while (n && !CHAIN.has(n.name)) n = n.parent;
  return n ? n.visible : true;
}

/** L2's deck and rails, as a closed ring: the top, the edges, a rail's height up each side. In the core's frame. */
function deckGeometry() {
  const { r, z } = survivor();
  const SEGS = 180;
  const W = 11.8;
  const RAIL = 1.3;
  const THICK = 2.5;
  // Radius and height of each edge, across the section.
  const section: [number, number][] = [
    [r - W, z - THICK],
    [r - W, z + RAIL],
    [r - W, z],
    [r + W, z],
    [r + W, z + RAIL],
    [r + W, z - THICK],
  ];
  const n = section.length;
  const p = new Float32Array((SEGS + 1) * n * 3);
  const index: number[] = [];
  for (let i = 0; i <= SEGS; i++) {
    const a = (i / SEGS) * Math.PI * 2;
    for (let k = 0; k < n; k++) {
      const [rad, y] = section[k];
      const o = (i * n + k) * 3;
      p[o] = ring.cx + rad * Math.cos(a);
      p[o + 1] = y;
      p[o + 2] = -(ring.cy + rad * Math.sin(a));
      if (i < SEGS && k < n - 1) {
        const v = i * n + k;
        index.push(v, v + n, v + 1, v + 1, v + n, v + n + 1);
      }
    }
  }
  return new BufferGeometry().setAttribute('position', new BufferAttribute(p, 3)).setIndex(index);
}
