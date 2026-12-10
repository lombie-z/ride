import {
  AdditiveBlending,
  BoxGeometry,
  BufferAttribute,
  BufferGeometry,
  CanvasTexture,
  Color,
  ConeGeometry,
  DoubleSide,
  Group,
  InstancedMesh,
  Matrix4,
  Mesh,
  MeshBasicMaterial,
  NearestFilter,
  type Object3D,
  PlaneGeometry,
  RepeatWrapping,
  ShaderMaterial,
  Sprite,
  SpriteMaterial,
  type Texture,
  Vector3,
} from 'three';

// What a gate shows (components/three/boss-run.tsx has what it does): everything that makes it a lit thing in the dark, and nothing that's solid. Each gate has its own rig, in the gate's frame:
// the cold slot of light through the gap (so the gap's the brightest shape in the corridor, and the door's edge is what narrows it), a pool of that light on the road and the yellow chevrons
// running into it, a beacon over the header that sweeps its beams and changes state as the door starts, a row of lamps that go out as it comes down, and the door's own edge, hazard-striped on
// its face, a white-hot strip on its underside. All unlit and fogless (fog's what hid the gates), additive where they're light, so they bloom and the murk can't take them.

/** Where the deck is, in the door's frame at rest (m below its foot's rest height): the leaves hang with their feet 8 over the road. */
export const DECK = 8;
/** The gap's width and how far the door's foot slab reaches either way along the road (m). */
const GAP = 4.8;
const FOOT_X = 0.88;

/** What each gate is like. `dread` 0 to 1 down the run: the light thins and breaks up, the strobes quicken, the beacon spins faster. `slot`: the light through the gap; `edge`: the door's hazard flash. */
type Mood = {
  slot: [number, number, number];
  gain: number;
  spin: number;
  strobe: number;
  flicker: number;
  blink: number;
  pool: number;
  edge: [number, number, number];
};
const MOODS: Mood[] = [
  // (The first is the teacher: steady, plain, clear.)
  { slot: [0.74, 0.92, 1], gain: 3.4, spin: 1.2, strobe: 4, flicker: 0, blink: 0, pool: 30, edge: [1, 0.78, 0.05] },
  { slot: [0.8, 0.94, 1], gain: 3.2, spin: 1.9, strobe: 6.5, flicker: 0, blink: 0, pool: 26, edge: [1, 0.7, 0.04] },
  { slot: [0.9, 0.93, 0.98], gain: 3.0, spin: 2.6, strobe: 9, flicker: 0.12, blink: 0, pool: 22, edge: [1, 0.4, 0.04] },
  { slot: [0.82, 0.9, 1], gain: 2.8, spin: 2.2, strobe: 7, flicker: 0.2, blink: 0.25, pool: 30, edge: [1, 0.62, 0.04] },
  // (The last: the light's failing, so the gap is only there in flashes, and it's red.)
  { slot: [1, 0.55, 0.42], gain: 3.2, spin: 3.4, strobe: 11, flicker: 0.4, blink: 0.75, pool: 20, edge: [1, 0.1, 0.03] },
];

/** The slot's light, flickering: 1 steady, in fits down to a third where `amount` is up (as the dying lamps do: components/three/run-dress.tsx). */
function stutter(t: number, seed: number, amount: number) {
  if (amount <= 0) return 1;
  const slow = Math.sin(t * 7.3 + seed * 3.1) + Math.sin(t * 17 + seed * 1.7);
  return slow > 1.35 ? 1 - 0.7 * amount * 2 : 1 - 0.18 * amount * (0.5 + 0.5 * Math.sin(t * 41 + seed));
}

/** A failing lamp: off for stretches (more of them the higher `amount`), on in flashes; never dark for the last few metres, or the gap couldn't be read at all. */
function blinks(t: number, seed: number, amount: number, m: number) {
  if (amount <= 0) return 1;
  const wave = Math.sin(t * 9.1 + seed) + Math.sin(t * 23 + seed * 2.3) * 0.7 + Math.sin(t * 3.7 + seed * 0.6) * 0.5;
  const off = wave < -2.2 + 3 * amount ? 0.06 : 1;
  return off + (1 - off) * (1 - ease(4, 16, m));
}

function canvasTexture(w: number, h: number, draw: (g: CanvasRenderingContext2D) => void, pixel = false) {
  const c = document.createElement('canvas');
  c.width = w;
  c.height = h;
  draw(c.getContext('2d') as CanvasRenderingContext2D);
  const t = new CanvasTexture(c);
  if (pixel) {
    t.magFilter = NearestFilter;
    t.minFilter = NearestFilter;
  }
  t.generateMipmaps = !pixel;
  return t;
}

/** One set of textures for all the gates. */
function makeTextures() {
  // The glare along the door's foot, and the pool on the road: soft, wide, long.
  const streak = canvasTexture(64, 16, (g) => {
    const grad = g.createLinearGradient(0, 0, 64, 0);
    grad.addColorStop(0, 'rgba(255,255,255,0)');
    grad.addColorStop(0.5, 'rgba(255,255,255,1)');
    grad.addColorStop(1, 'rgba(255,255,255,0)');
    g.fillStyle = grad;
    g.fillRect(0, 0, 64, 16);
    const fade = g.createLinearGradient(0, 0, 0, 16);
    fade.addColorStop(0, 'rgba(0,0,0,0.95)');
    fade.addColorStop(0.5, 'rgba(0,0,0,0)');
    fade.addColorStop(1, 'rgba(0,0,0,0.95)');
    g.globalCompositeOperation = 'destination-out';
    g.fillStyle = fade;
    g.fillRect(0, 0, 64, 16);
  });
  // Chevrons for the road (pointing the way it's ridden: up the texture), hard-edged.
  const chevrons = canvasTexture(
    32,
    32,
    (g) => {
      g.fillStyle = '#ffffff';
      g.beginPath();
      g.moveTo(0, 22);
      g.lineTo(16, 6);
      g.lineTo(32, 22);
      g.lineTo(32, 31);
      g.lineTo(16, 15);
      g.lineTo(0, 31);
      g.closePath();
      g.fill();
    },
    true
  );
  chevrons.wrapS = chevrons.wrapT = RepeatWrapping;
  // Hazard stripes for the door's face: yellow slants on black.
  const hazard = canvasTexture(
    64,
    16,
    (g) => {
      g.fillStyle = '#020100';
      g.fillRect(0, 0, 64, 16);
      g.fillStyle = '#ffffff';
      for (let k = -2; k < 9; k++) {
        g.beginPath();
        g.moveTo(k * 10, 16);
        g.lineTo(k * 10 + 5, 16);
        g.lineTo(k * 10 + 21, 0);
        g.lineTo(k * 10 + 16, 0);
        g.closePath();
        g.fill();
      }
    },
    true
  );
  const dot = canvasTexture(32, 32, (g) => {
    const grad = g.createRadialGradient(16, 16, 0, 16, 16, 16);
    grad.addColorStop(0, 'rgba(255,255,255,1)');
    grad.addColorStop(0.25, 'rgba(255,255,255,0.7)');
    grad.addColorStop(1, 'rgba(255,255,255,0)');
    g.fillStyle = grad;
    g.fillRect(0, 0, 32, 32);
  });
  // The beam: bright at the lamp, gone at its far end.
  const beam = canvasTexture(4, 32, (g) => {
    const grad = g.createLinearGradient(0, 0, 0, 32);
    grad.addColorStop(0, 'rgba(255,255,255,1)');
    grad.addColorStop(1, 'rgba(255,255,255,0)');
    g.fillStyle = grad;
    g.fillRect(0, 0, 4, 32);
  });
  return { streak, chevrons, hazard, dot, beam };
}

// The slot and the pool are drawn as light, not as pictures of it: a gradient (hottest at the floor and at the door's lower edge, thinning up and out), quantised by an ordered dither
// at the post buffer's own pixel size, so their edges break up in hard pixels like everything else in the shot, and never come out as a flat white shape. Dust catches in the slot.
const BAYER = `
float bayer(vec2 p) {
  ivec2 q = ivec2(mod(p, 4.0));
  float m[16] = float[16](0.,8.,2.,10., 12.,4.,14.,6., 3.,11.,1.,9., 15.,7.,13.,5.);
  return (m[q.x + q.y * 4] + 0.5) / 16.0;
}
float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
`;
const VERT = `
varying vec2 vUv;
varying float vA;
attribute vec4 color;
void main() {
  vUv = uv;
  vA = color.a;
  gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
}`;
const SLOT_FRAG = `${BAYER}
uniform vec3 uColor;
uniform float uTime;
uniform float uTop;
uniform float uLevels;
varying vec2 vUv;
varying float vA;
void main() {
  float across = abs(vUv.x * 2.0 - 1.0);
  float side = 1.0 - smoothstep(0.3, 1.0, across);
  float y = vUv.y;
  float foot = pow(1.0 - smoothstep(0.0, 0.62, y), 1.7);
  float lip = smoothstep(uTop - 0.38, uTop, y);
  float hot = max(foot, lip * 0.85);
  float i = (0.2 + 0.8 * hot) * side;
  vec2 cell = floor(vec2(vUv.x * 8.0, y * 20.0 - uTime * 1.7));
  float d = hash(cell);
  i *= 1.0 + step(0.9, d) * 0.9 * (0.35 + 0.65 * hot);
  i *= 0.88 + 0.12 * hash(cell + 7.0);
  float q = floor(i * uLevels + bayer(gl_FragCoord.xy)) / uLevels;
  if (q <= 0.0) discard;
  vec3 col = mix(uColor * vec3(0.45, 0.7, 1.0), uColor, hot);
  gl_FragColor = vec4(col * q, 1.0);
}`;
const POOL_FRAG = `${BAYER}
uniform vec3 uColor;
uniform float uLevels;
varying vec2 vUv;
varying float vA;
void main() {
  float across = abs(vUv.x * 2.0 - 1.0);
  float i = vA * (1.0 - pow(across, 1.5));
  i *= 0.8 + 0.2 * hash(floor(vec2(vUv.x * 7.0, vUv.y * 40.0)));
  float q = floor(i * uLevels + bayer(gl_FragCoord.xy)) / uLevels;
  if (q <= 0.0) discard;
  gl_FragColor = vec4(uColor * q, 1.0);
}`;

// The door's underside: a hot strip along its leading edge (white core, amber falloff, quantised like the slot), the rest dark metal. Colour's capped, so bloom gives it a rim, not a cloud.
const UNDER_FRAG = `${BAYER}
uniform float uGain;
uniform float uLevels;
varying vec2 vUv;
varying float vA;
void main() {
  float d = vUv.x * 1.76;
  float core = 1.0 - smoothstep(0.0, 0.2, d);
  float amber = exp(-d * 4.5);
  float q = floor((core * 0.9 + amber * 0.6) * uLevels + bayer(gl_FragCoord.xy)) / uLevels;
  vec3 col = vec3(0.025, 0.02, 0.018) + core * q * vec3(1.9, 1.75, 1.35) + amber * q * vec3(1.0, 0.45, 0.06);
  gl_FragColor = vec4(col * uGain, 1.0);
}`;

function lightMaterial(frag: string, uniforms: Record<string, { value: unknown }>) {
  return new ShaderMaterial({
    uniforms: { uColor: { value: new Color(0) }, uLevels: { value: 4 }, ...uniforms },
    vertexShader: VERT,
    fragmentShader: frag,
    transparent: true,
    blending: AdditiveBlending,
    depthWrite: false,
    side: DoubleSide,
    fog: false,
  });
}

const light = (map: Texture, extra: Partial<ConstructorParameters<typeof MeshBasicMaterial>[0]> = {}) =>
  new MeshBasicMaterial({ map, transparent: true, blending: AdditiveBlending, depthWrite: false, fog: false, toneMapped: false, side: DoubleSide, ...extra });

/** The road's line, by `u`. */
export type Line = { at: (u: number, out: Vector3) => Vector3 };

/** A strip lying along the road's line from `from` to `to` m (the run's own u), `width` wide, its alpha from the vertex colours (0 at the far end to `ramp` at the near), its v in metres / `period`. */
function roadStrip(line: Line, from: number, to: number, width: (d: number) => number, period: number, lift: number) {
  const n = Math.max(2, Math.ceil((to - from) / 2));
  const pos = new Float32Array(n * 2 * 3);
  const uv = new Float32Array(n * 2 * 2);
  const col = new Float32Array(n * 2 * 4);
  const idx: number[] = [];
  const a = new Vector3();
  const b = new Vector3();
  for (let i = 0; i < n; i++) {
    const f = i / (n - 1);
    const u = from + (to - from) * f;
    line.at(u, a);
    line.at(u + 1.5, b);
    // (Across the line: the road's left, in three's axes.)
    const tx = b.x - a.x;
    const tz = b.z - a.z;
    const len = Math.hypot(tx, tz) || 1;
    const nx = tz / len;
    const nz = -tx / len;
    const w = width(to - u) / 2;
    for (const [k, s] of [-1, 1].entries()) {
      const j = i * 2 + k;
      pos.set([a.x + nx * w * s, a.y + lift, a.z + nz * w * s], j * 3);
      uv.set([k, (u - from) / period], j * 2);
      col.set([1, 1, 1, f ** 1.5], j * 4);
    }
    if (i < n - 1) idx.push(i * 2, i * 2 + 1, i * 2 + 2, i * 2 + 1, i * 2 + 3, i * 2 + 2);
  }
  const g = new BufferGeometry();
  g.setAttribute('position', new BufferAttribute(pos, 3));
  g.setAttribute('uv', new BufferAttribute(uv, 2));
  g.setAttribute('color', new BufferAttribute(col, 4));
  g.setIndex(idx);
  return g;
}

/** Draws a strip (made by roadStrip over `from` to `to`) only from `start` on: what's behind the bike isn't to be drawn over it. */
function trim(g: BufferGeometry, from: number, to: number, start: number) {
  const n = Math.max(2, Math.ceil((to - from) / 2));
  const first = Math.max(0, Math.min(n - 2, Math.ceil(((start - from) / (to - from)) * (n - 1))));
  g.setDrawRange(first * 6, (n - 1 - first) * 6);
}

const ease = (a: number, b: number, x: number) => {
  const t = Math.min(1, Math.max(0, (x - a) / (b - a)));
  return t * t * (3 - 2 * t);
};

export type GateNow = {
  state: 'wait' | 'closing' | 'clipped' | 'done';
  depth: number;
  contact: '' | 'clean' | 'clip';
};

export type Rig = {
  /** Every frame. `m`: metres from the bike's nose to the door (negative, past it); `closeness` 0 hanging, 1 shut. */
  update: (clock: number, g: GateNow, m: number, closeness: number) => void;
  dispose: () => void;
};

const WARM = new Color();
const AT = new Matrix4();

/** The rigs of one run's gates, with the textures they share; `dispose` takes all of them down. */
export function makeGateRigs() {
  const tex = makeTextures();
  const made: Rig[] = [];

  /**
   * One gate's: `rest` is the door's matrix at rest (the gate's frame, its origin on the door's centre), `door` the door's mesh, `line` the road's line, `at` the gate's place on it (u).
   * Its pieces are added to the door's parent and the door itself.
   */
  function makeRig(i: number, door: Mesh, rest: Matrix4, line: Line, at: number, hang: number, clear: number, shut: number, reach: number): Rig {
    const mood = MOODS[Math.min(i, MOODS.length - 1)];
    const parent = door.parent as Object3D;
    const root = new Group();
    root.name = 'RunGateRig';
    root.matrixAutoUpdate = false;
    root.matrix.copy(rest);
    root.matrixWorldNeedsUpdate = true;
    parent.add(root);
    const owned: { dispose: () => void }[] = [];
    const own = <T extends { dispose: () => void }>(x: T) => {
      owned.push(x);
      return x;
    };
    const place = <T extends Object3D>(o: T) => {
      o.frustumCulled = false;
      return o;
    };

    // The slot: through the gap, just behind the leaves, from the deck up to where the door hangs.
    const slotMat = own(lightMaterial(SLOT_FRAG, { uTime: { value: 0 }, uTop: { value: 0.6 } }));
    const slotGeo = own(new PlaneGeometry(GAP - 0.1, DECK + 1));
    const slot = place(new Mesh(slotGeo, slotMat));
    slot.position.set(0.95, -DECK / 2 + 0.5 - 0.05, 0);
    // (The plane's face is its +z: turned to look back along the road, at the rider.)
    slot.rotation.y = -Math.PI / 2;
    root.add(slot);

    // Its glare down the road behind the slot, high up in the dark: a second, wider and fainter card. (Stands where the foot is when it's hanging.)
    const glareMat = own(light(tex.streak, { color: new Color(0) }));
    const glareGeo = own(new PlaneGeometry(12, 2.6));
    const glare = place(new Mesh(glareGeo, glareMat));
    glare.position.set(0.6, -DECK + 1.1, 0);
    glare.rotation.y = -Math.PI / 2;
    root.add(glare);

    // The road: the pool of it, and chevrons running into the gap.
    const length = mood.pool + 10;
    const poolMat = own(lightMaterial(POOL_FRAG, {}));
    poolMat.polygonOffset = true;
    poolMat.polygonOffsetFactor = -4;
    poolMat.polygonOffsetUnits = -4;
    const poolGeo = own(roadStrip(line, at - length, at - 1.4, (d) => GAP + 5 * Math.min(1, d / length), length, 0.3));
    const poolMesh = place(new Mesh(poolGeo, poolMat));
    poolMesh.renderOrder = 2;
    parent.add(poolMesh);
    const chevTex = tex.chevrons.clone();
    chevTex.needsUpdate = true;
    own(chevTex);
    const chevMat = own(light(chevTex, { color: new Color(0), vertexColors: true, polygonOffset: true, polygonOffsetFactor: -4, polygonOffsetUnits: -4 }));
    const chevGeo = own(roadStrip(line, at - 70, at - 3, () => GAP, 3.4, 0.35));
    const chevrons = place(new Mesh(chevGeo, chevMat));
    chevrons.renderOrder = 3;
    parent.add(chevrons);

    // The beacon over the header: a hot lamp and two beams, turning about the vertical.
    const beacon = place(new Group());
    beacon.position.set(-1.75, 8.8, 0);
    root.add(beacon);
    const lampMat = own(
      new SpriteMaterial({ map: tex.dot, blending: AdditiveBlending, depthWrite: false, fog: false, toneMapped: false, color: new Color(0), transparent: true })
    );
    const lamp = place(new Sprite(lampMat));
    lamp.scale.setScalar(5);
    beacon.add(lamp);
    const spin = place(new Group());
    beacon.add(spin);
    const beamMat = own(light(tex.beam, { color: new Color(0) }));
    const beamGeo = own(new ConeGeometry(2.6, 17, 10, 1, true).translate(0, -8.5, 0).rotateZ(Math.PI / 2));
    for (const turn of [0, Math.PI]) {
      const b = place(new Mesh(beamGeo, beamMat));
      b.rotation.y = turn;
      spin.add(b);
    }

    // The lamps: a panel of seven over the gap, going out one by one as the door comes down.
    const panelGeo = own(new BoxGeometry(0.3, 0.9, GAP + 0.6));
    const panelMat = own(new MeshBasicMaterial({ color: new Color(0.01, 0.006, 0.006), fog: false }));
    const panel = place(new Mesh(panelGeo, panelMat));
    panel.position.set(-1.45, 3.5, 0);
    root.add(panel);
    const bulbGeo = own(new BoxGeometry(0.2, 0.6, 0.46));
    const bulbMat = own(new MeshBasicMaterial({ fog: false, toneMapped: false }));
    const bulbs = place(new InstancedMesh(bulbGeo, bulbMat, 7));
    for (let k = 0; k < 7; k++) {
      bulbs.setMatrixAt(k, AT.makeTranslation(-1.66, 3.5, (k - 3) * 0.66));
      bulbs.setColorAt(k, WARM.setRGB(1, 0.7, 0.05));
    }
    root.add(bulbs);

    // The door's own edge: a hazard face on the front near the foot, a white-hot strip on its underside, the glare along its foot.
    const edge = place(new Group());
    door.add(edge);
    const faceMat = own(new MeshBasicMaterial({ map: tex.hazard, fog: false, toneMapped: false, color: new Color(1, 0.8, 0.05) }));
    const faceGeo = own(new PlaneGeometry(GAP - 0.2, 1.5));
    const face = place(new Mesh(faceGeo, faceMat));
    face.position.set(-0.96, 1.15, 0);
    face.rotation.y = -Math.PI / 2;
    edge.add(face);
    const underMat = own(
      new ShaderMaterial({
        uniforms: { uGain: { value: 1 }, uLevels: { value: 4 } },
        vertexShader: VERT,
        fragmentShader: UNDER_FRAG,
        side: DoubleSide,
        fog: false,
      })
    );
    const underGeo = own(new PlaneGeometry(FOOT_X * 2, GAP - 0.3));
    const under = place(new Mesh(underGeo, underMat));
    under.position.set(0, -0.04, 0);
    under.rotation.x = Math.PI / 2;
    edge.add(under);
    const rimMat = own(light(tex.streak, { color: new Color(0) }));
    const rimGeo = own(new PlaneGeometry(GAP + 3, 1.6));
    const rim = place(new Mesh(rimGeo, rimMat));
    rim.position.set(-1.05, 0.1, 0);
    rim.rotation.y = -Math.PI / 2;
    edge.add(rim);

    const seed = i * 1.37;
    const out = new Color();
    const edgeNow = new Color();
    const rig: Rig = {
      update(clock, g, m, closeness) {
        const near = m > -9 && m < mood.pool + 120;
        root.visible = near;
        poolMesh.visible = near;
        chevrons.visible = near;
        edge.visible = near;
        if (!near) return;
        const shutNow = g.state === 'done';
        const closing = g.state === 'closing' || g.state === 'clipped';
        const open = Math.max(0, Math.min(1, (shut - g.depth) / (shut - hang)));
        // How near to the clear depth it is: 0 hanging, 1 at the depth that hits a rider, over it past that.
        const danger = Math.max(0, Math.min(1.4, (g.depth - hang) / (clear - hang)));
        const flick = stutter(clock, seed, mood.flicker) * blinks(clock, seed, mood.blink, m);
        const strobe = Math.sin(clock * mood.strobe * (1 + danger)) > 0 ? 1 : 0.18;

        // The slot: steady while it waits, brightening as it narrows, gone with the slam.
        // (Held in as it fills the view: it's the shape to see, not a flash to be blinded by.)
        const k = shutNow
          ? 0
          : mood.gain *
            (0.75 + 0.9 * danger) *
            flick *
            (0.45 + 0.55 * Math.min(1, open * 1.4)) *
            (0.12 + 0.88 * ease(3, 28, m)) *
            ease(-0.5, 2.5, m) *
            (g.state === 'clipped' ? 0.35 : 1);
        out.setRGB(mood.slot[0] * k, mood.slot[1] * k, mood.slot[2] * k);
        (slotMat.uniforms.uColor.value as Color).copy(out).multiplyScalar(0.7);
        slotMat.uniforms.uTime.value = clock;
        slotMat.uniforms.uTop.value = (8.05 - g.depth) / 9;
        glareMat.color.copy(out).multiplyScalar(0.28);
        (poolMat.uniforms.uColor.value as Color).copy(out).multiplyScalar(0.3 * (0.5 + 0.5 * open) * ease(4, 30, m));
        trim(poolGeo, at - length, at - 1.4, at - reach - m + 8);
        trim(chevGeo, at - 70, at - 3, at - reach - m + 8);
        // The chevrons: yellow, a run of them toward the gap, dimmer once it starts (the light's the thing then).
        const run = (clock * 3.2) % 1;
        chevTex.offset.y = -run;
        const chev = (closing || shutNow ? 0.35 : 1.2) * ease(3, 20, m);
        chevMat.color.setRGB(2.4 * chev, 1.6 * chev, 0.08 * chev);

        // The beacon: slow and amber while it waits, a hard strobe once the door starts, red and still when it's shut.
        const bk = shutNow ? 0.5 : closing ? 3.4 * strobe + 0.5 : 1.6 * (0.6 + 0.4 * Math.sin(clock * 3.1 + seed));
        const bc = shutNow ? ([1, 0.05, 0.03] as const) : closing && g.contact === 'clip' ? ([1, 0.1, 0.05] as const) : ([1, 0.58, 0.04] as const);
        lampMat.color.setRGB(bc[0] * bk, bc[1] * bk, bc[2] * bk);
        beamMat.color.setRGB(bc[0] * bk * 0.7, bc[1] * bk * 0.7, bc[2] * bk * 0.7);
        spin.rotation.y = clock * mood.spin * (closing ? 2.2 : 1);

        // The lamps: one out for each seventh of the way to the depth that hits.
        const lit = shutNow ? 0 : Math.max(0, 7 - Math.floor(danger * 7.0001));
        for (let b = 0; b < 7; b++) {
          // (Out from the ends in; the last to go is the middle.)
          const rank = Math.abs(b - 3);
          const on = lit >= 2 * rank + 1 ? 1 : 0;
          const hot = lit <= 2 ? [1, 0.06, 0.04] : lit <= 4 ? [1, 0.4, 0.04] : [1, 0.8, 0.12];
          const s = on ? (lit <= 3 ? 2.2 * strobe + 0.8 : 2.2) : 0.04;
          WARM.setRGB(hot[0] * s, hot[1] * s, hot[2] * s);
          bulbs.setColorAt(b, WARM);
        }
        if (bulbs.instanceColor) bulbs.instanceColor.needsUpdate = true;

        // The door's edge: it flashes, quicker as it nears the depth that hits; in the gate's own hazard (red, the later ones).
        edgeNow.setRGB(mood.edge[0], mood.edge[1], mood.edge[2]);
        const ek = closing ? 0.9 + 1.3 * strobe : 0.8;
        // (Up to 3.4 for the far read; down to 1 by the time the face fills the view: nothing in the run's dark is to be a bright field.)
        const dim = 0.3 + 0.7 * ease(2, 18, m);
        faceMat.color.copy(edgeNow).multiplyScalar(ek * dim);
        underMat.uniforms.uGain.value = (shutNow ? 0.5 : 0.7 + 0.35 * strobe + 0.3 * Math.min(1, danger)) * (0.35 + 0.65 * ease(1, 7, m));
        rimMat.color.copy(edgeNow).multiplyScalar((closing ? 2.4 * strobe + 0.6 : 0.9) * (0.3 + 0.7 * closeness) * dim);
      },
      dispose() {
        root.removeFromParent();
        poolMesh.removeFromParent();
        chevrons.removeFromParent();
        edge.removeFromParent();
        for (const o of owned) o.dispose();
      },
    };
    made.push(rig);
    return rig;
  }
  return {
    make: makeRig,
    dispose() {
      for (const r of made) r.dispose();
      made.length = 0;
      for (const t of Object.values(tex)) t.dispose();
    },
  };
}
