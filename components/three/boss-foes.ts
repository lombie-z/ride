import {
  BufferAttribute,
  BufferGeometry,
  type Camera,
  Color,
  Group,
  type Material,
  Matrix4,
  Mesh,
  type MeshStandardMaterial,
  type Object3D,
  type Quaternion,
  type Scene,
  Vector3,
  type WebGLRenderer,
} from 'three';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import { isLightDevice } from '@/lib/journey';
import { bossEnvMap, dress, uploadBuffers, uploadTextures } from './boss-scene';
import { dispose, gltf } from './core-sections';
import { precompile } from './precompile';

// The boss's two bodies, as they're drawn by components/three/boss-fight.tsx. The reliquary's about 90 draw calls as modelled, so what doesn't move is merged by material, each panel's
// run of the index kept: a panel breaking only blanks its run and lets its own mesh, waiting hidden, fly off. Everything's readied a few ms a frame before it's shown.

const frame = () => new Promise<number>((go) => requestAnimationFrame(go));
const url = (name: string, lite = true) => `/models/boss/${name}${lite && isLightDevice() ? '.lite' : ''}.glb`;

type Run = { bucket: number; start: number; count: number };
export type Panel = { name: string; tier: number; fly: Vector3; node: Object3D; runs: Run[]; home: Object3D; at: Vector3; turn: Quaternion; broken: boolean };
type Merged = { meshes: Mesh[]; original: Uint32Array[]; runs: Map<Object3D, Run[]> };

const ATTRIBUTES = ['position', 'normal', 'uv'] as const;

/** What's under `root` and not kept apart, merged by material under `into`. Each source's run's found by the object asked for by `key`. */
async function mergeStatics(root: Object3D, into: Group, apart: (o: Object3D) => boolean, key: (o: Object3D) => Object3D | null): Promise<Merged> {
  root.updateMatrixWorld(true);
  const toRoot = new Matrix4().copy(root.matrixWorld).invert();
  const buckets = new Map<Material, { geometries: BufferGeometry[]; owners: (Object3D | null)[]; counts: number[] }>();
  const meshes: Mesh[] = [];
  const visit = (o: Object3D) => {
    if (apart(o)) return;
    const mesh = o as Mesh;
    if (mesh.isMesh && !(mesh as Mesh & { morphTargetInfluences?: number[] }).morphTargetInfluences) meshes.push(mesh);
    for (const c of o.children) visit(c);
  };
  for (const c of root.children) visit(c);
  let since = performance.now();
  for (const mesh of meshes) {
    const material = mesh.material as Material;
    let bucket = buckets.get(material);
    if (!bucket) {
      bucket = { geometries: [], owners: [], counts: [] };
      buckets.set(material, bucket);
    }
    const source = mesh.geometry;
    const g = new BufferGeometry();
    const vertices = source.getAttribute('position').count;
    for (const name of ATTRIBUTES) {
      const a = source.getAttribute(name);
      // (Some of what's glowing has no uv: none's read.)
      g.setAttribute(
        name,
        a ? (a as BufferAttribute).clone() : new BufferAttribute(new Float32Array(vertices * (name === 'uv' ? 2 : 3)), name === 'uv' ? 2 : 3)
      );
    }
    // (The bike's painted in its vertices, some of it: as plain floats, so they'll merge.)
    if ((material as Material & { vertexColors?: boolean }).vertexColors) {
      const a = source.getAttribute('color');
      const colours = new Float32Array(vertices * 3).fill(1);
      if (a) for (let i = 0; i < vertices; i++) colours.set([a.getX(i), a.getY(i), a.getZ(i)], i * 3);
      g.setAttribute('color', new BufferAttribute(colours, 3));
    }
    const index = source.index ? Uint32Array.from(source.index.array) : Uint32Array.from({ length: vertices }, (_, i) => i);
    const m = new Matrix4().multiplyMatrices(toRoot, mesh.matrixWorld);
    // (Mirrored, its triangles turn over.)
    if (m.determinant() < 0) for (let i = 0; i < index.length; i += 3) [index[i + 1], index[i + 2]] = [index[i + 2], index[i + 1]];
    g.setIndex(new BufferAttribute(index, 1));
    g.applyMatrix4(m);
    bucket.geometries.push(g);
    bucket.owners.push(key(mesh));
    bucket.counts.push(index.length);
    if (performance.now() - since > 4) {
      await frame();
      since = performance.now();
    }
  }
  const merged: Merged = { meshes: [], original: [], runs: new Map() };
  let bucketIndex = 0;
  for (const [material, b] of buckets) {
    const g = mergeGeometries(b.geometries, false);
    let start = 0;
    b.owners.forEach((owner, i) => {
      if (owner) {
        let list = merged.runs.get(owner);
        if (!list) {
          list = [];
          merged.runs.set(owner, list);
        }
        list.push({ bucket: bucketIndex, start, count: b.counts[i] });
      }
      start += b.counts[i];
    });
    for (const old of b.geometries) old.dispose();
    const mesh = new Mesh(g, material);
    mesh.name = `Merged${bucketIndex}`;
    into.add(mesh);
    merged.meshes.push(mesh);
    merged.original.push(Uint32Array.from(g.index?.array ?? []));
    bucketIndex++;
    await frame();
  }
  return merged;
}

async function ready(gl: WebGLRenderer, camera: Camera, world: Scene, root: Object3D) {
  await precompile(gl, root, camera, world).catch(() => {});
  await frame();
  await uploadTextures(gl, root);
  await uploadBuffers(gl, root);
}

export type Reliquary = {
  root: Group;
  panels: Panel[];
  debrisHome: Group;
  halo: Object3D;
  haloAura: Object3D | null;
  arcPoints: Object3D[];
  seat: Object3D;
  sparks: Object3D[];
  head: Object3D | null;
  wheel: Object3D | null;
  belts: { mesh: Mesh; pitch: number }[];
  /** Its alarm lamps, to strobe. */
  beacons: MeshStandardMaterial[];
  haloMaterials: MeshStandardMaterial[];
  breakPanel: (p: Panel) => void;
  restore: () => void;
  dispose: () => void;
};

/** The shrine, its rider in the niche at his back, his halo. Origin on the road under his middle, +X forward. */
export async function loadReliquary(gl: WebGLRenderer, camera: Camera, world: Scene): Promise<Reliquary> {
  const [shrine, rider, haloFile] = await Promise.all([
    gltf().loadAsync(url('reliquary')),
    gltf().loadAsync(url('rider_thin')),
    gltf().loadAsync(url('reliquary_halo', false)),
  ]);
  await frame();
  const root = new Group();
  root.name = 'BossReliquary';
  root.visible = false;
  const top = (shrine.scene.getObjectByName('Reliquary') ?? shrine.scene) as Object3D;
  root.add(top);
  top.updateMatrix();
  const seat = top.getObjectByName('RiderSeat') as Object3D;
  const riderRoot = rider.scene.getObjectByName('Rider') as Object3D;
  seat.add(riderRoot);
  // (He faces his back, out of the niche.)
  riderRoot.rotation.y = Math.PI;
  const haloMount = top.getObjectByName('HaloMount') as Object3D;
  const halo = haloFile.scene.getObjectByName('Halo') as Object3D;
  haloMount.add(halo);
  dress(root, bossEnvMap(gl));
  await frame();

  const beacons: MeshStandardMaterial[] = [];
  const haloMaterials: MeshStandardMaterial[] = [];
  root.traverse((o) => {
    const m = (o as Mesh).material as MeshStandardMaterial | undefined;
    if (!m) return;
    if (m.name.includes('AlarmGlowRed') || m.name.includes('AlarmHotRed')) {
      if (!beacons.includes(m)) {
        m.userData.base = m.emissiveIntensity;
        beacons.push(m);
      }
    }
    if (m.name.includes('Halo') || m.name.includes('ArcHot')) {
      if (!haloMaterials.includes(m)) {
        m.userData.base = m.emissiveIntensity;
        haloMaterials.push(m);
      }
    }
    // (His candles, warmer and past white: they're what's lit on him.)
    if (m.name.includes('CandleFlame')) {
      m.emissive = new Color('#ffb060');
      m.emissiveIntensity = Math.max(m.emissiveIntensity, 5);
      m.toneMapped = false;
    }
    if (m.name.includes('Visor')) {
      m.emissiveIntensity = Math.max(m.emissiveIntensity, 9);
      m.toneMapped = false;
    }
  });

  const wheel = top.getObjectByName('Wheel') ?? null;
  const beltNodes = ['TrackL_Belt', 'TrackR_Belt'].map((n) => top.getObjectByName(n) as Object3D).filter(Boolean);
  const belts: Reliquary['belts'] = [];
  for (const b of beltNodes) {
    const pitch = (b.userData.pitch as number) ?? 0.37;
    b.traverse((o) => {
      if ((o as Mesh).isMesh && (o as Mesh).morphTargetInfluences) belts.push({ mesh: o as Mesh, pitch });
    });
  }
  const head = top.getObjectByName('Rider_Head') ?? null;
  const panelNodes = top.children.filter((c) => c.name.startsWith('Panel_'));
  const apart = (o: Object3D) => o === wheel || beltNodes.includes(o) || o === head || o === halo;
  const owner = (o: Object3D) => {
    let n: Object3D | null = o;
    while (n && n.parent !== top) n = n.parent;
    return n && panelNodes.includes(n) ? n : null;
  };
  const merged = await mergeStatics(top, top as Group, apart, owner);
  // What it's merged from goes, but for what moves, his head, and the panels, which wait hidden to fly.
  if (head) seat.attach(head);
  seat.remove(riderRoot);
  dispose(riderRoot);
  for (const c of [...top.children]) {
    if (c.name.startsWith('Merged') || apart(c) || !((c as Mesh).isMesh || c.children.some((k) => (k as Mesh).isMesh))) continue;
    if (panelNodes.includes(c)) c.visible = false;
    else {
      top.remove(c);
      c.traverse((o) => (o as Mesh).geometry?.dispose());
    }
  }
  const panels: Panel[] = panelNodes.map((node) => {
    const fly = (node.userData.fly as number[] | undefined) ?? [0, 1, 0.3];
    return {
      name: node.name,
      tier: (node.userData.break as number | undefined) ?? 1,
      // (Blender's: forward, left, up: into his own frame's.)
      fly: new Vector3(fly[0], fly[2], -fly[1]),
      node,
      runs: merged.runs.get(node) ?? [],
      home: node.parent as Object3D,
      at: node.position.clone(),
      turn: node.quaternion.clone(),
      broken: false,
    };
  });

  await ready(gl, camera, world, root);

  const breakPanel = (p: Panel) => {
    if (p.broken) return;
    p.broken = true;
    for (const run of p.runs) {
      const index = merged.meshes[run.bucket].geometry.index as BufferAttribute;
      (index.array as Uint32Array).fill(0, run.start, run.start + run.count);
      index.addUpdateRange(run.start, run.count);
      index.needsUpdate = true;
    }
    p.node.visible = true;
  };
  const restore = () => {
    merged.meshes.forEach((m, i) => {
      const index = m.geometry.index as BufferAttribute;
      (index.array as Uint32Array).set(merged.original[i]);
      index.clearUpdateRanges();
      index.needsUpdate = true;
    });
    for (const p of panels) {
      p.broken = false;
      p.home.add(p.node);
      p.node.position.copy(p.at);
      p.node.quaternion.copy(p.turn);
      p.node.visible = false;
    }
  };
  const debrisHome = new Group();
  return {
    root,
    panels,
    debrisHome,
    halo,
    haloAura: halo.getObjectByName('HaloAura') ?? null,
    arcPoints: halo.children.filter((c) => c.name.startsWith('ArcPoint')),
    seat,
    sparks: top.children.filter((c) => c.name.startsWith('Spark_')),
    head,
    wheel,
    belts,
    beacons,
    haloMaterials,
    breakPanel,
    restore,
    dispose: () => {
      root.removeFromParent();
      dispose(root);
    },
  };
}

export type Copy = { root: Group; head: Object3D | null; front: Object3D | null; rear: Object3D | null; dispose: () => void };

const COPY_PALE = new Color('#c4cfe2');
const BIKE_GLOW: Record<string, number> = { Vein: 2.2, Led: 7, Tail: 5, Fluid: 2.2, Tube: 1.3 };

/** The perfect copy: bike5.glb, its dash and button off, rider_copy on its seat, as clean as they come. */
export async function loadCopy(gl: WebGLRenderer, camera: Camera, world: Scene): Promise<Copy> {
  const [bike, rider] = await Promise.all([gltf().loadAsync('/models/bike5.glb'), gltf().loadAsync(url('rider_copy'))]);
  await frame();
  const root = new Group();
  root.name = 'BossCopy';
  root.visible = false;
  const top = bike.scene.getObjectByName('Bike5') as Object3D;
  // (Upright: the lean's for standing on its stand.)
  top.position.set(0, 0, 0);
  top.rotation.set(0, 0, 0);
  root.add(top);
  const riderRoot = rider.scene.getObjectByName('Rider') as Object3D;
  const seat = (riderRoot.userData.bike_seat as number[] | undefined) ?? [-0.3, 0, 0.76];
  riderRoot.position.set(seat[0], seat[2], -seat[1]);
  top.add(riderRoot);
  dress(root, bossEnvMap(gl));
  root.traverse((o) => {
    const mesh = o as Mesh;
    if (!mesh.isMesh) return;
    const m = mesh.material as MeshStandardMaterial;
    const kind = m.name.startsWith('Bike5') ? m.name.slice(5) : m.name;
    if (kind in BIKE_GLOW) {
      m.emissiveIntensity = BIKE_GLOW[kind];
      m.toneMapped = false;
    }
    if (kind === 'Glass' || kind === 'Smoke') {
      m.transparent = true;
      m.depthWrite = false;
      m.opacity = kind === 'Glass' ? 0.3 : 0.55;
      (m as unknown as { transmission: number }).transmission = 0;
    }
    if (m.name.includes('Visor')) {
      m.emissiveIntensity = Math.max(m.emissiveIntensity, 10);
      m.toneMapped = false;
    }
    m.roughness = Math.min(m.roughness, 0.5);
    // Your bike, but pale and too clean (art/reference/concept-boss-stage2.webp): its paint toward silver, the hall in it, and never quite dark, so he reads from behind at speed.
    const lit = kind in BIKE_GLOW || kind === 'Glass' || kind === 'Smoke' || m.name.includes('Visor');
    m.envMapIntensity = lit ? 1.3 : 2.4;
    if (lit) return;
    m.color.lerp(COPY_PALE, 0.55);
    m.metalness = Math.max(m.metalness, 0.8);
    m.emissive.copy(COPY_PALE);
    m.emissiveIntensity = 0.1;
  });
  for (const n of ['Bike5Button', 'Bike5ButtonGlyph', 'Bike5Dash']) {
    const o = top.getObjectByName(n);
    if (o) o.visible = false;
  }
  await frame();
  const head = top.getObjectByName('Rider_Head') ?? null;
  const front = top.getObjectByName('Wheel5Front') ?? null;
  const rear = top.getObjectByName('Wheel5Rear') ?? null;
  // (It's 55 draws as modelled: all that's still, by material.)
  const skip = new Set(['Bike5Button', 'Bike5ButtonGlyph', 'Bike5Dash']);
  const apart = (o: Object3D) => o === head || o === front || o === rear || skip.has(o.name);
  root.updateMatrixWorld(true);
  const merged = new Group();
  merged.name = 'CopyStill';
  root.add(merged);
  await mergeStatics(
    root,
    merged,
    (o) => apart(o) || o === merged,
    () => null
  );
  for (const moving of [head, front, rear]) if (moving) root.attach(moving);
  root.remove(top);
  top.traverse((o) => (o as Mesh).geometry?.dispose());
  await ready(gl, camera, world, root);
  return {
    root,
    head,
    front,
    rear,
    dispose: () => {
      root.removeFromParent();
      dispose(root);
    },
  };
}
