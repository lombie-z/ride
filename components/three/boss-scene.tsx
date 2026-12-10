'use client';

import { useFrame, useThree } from '@react-three/fiber';
import { useEffect, useRef } from 'react';
import {
  BackSide,
  BoxGeometry,
  type Camera,
  Color,
  Group,
  InstancedMesh,
  type Material,
  Matrix4,
  Mesh,
  MeshBasicMaterial,
  type MeshStandardMaterial,
  type Object3D,
  PerspectiveCamera,
  PMREMGenerator,
  Scene,
  type Texture,
  Vector3,
  type WebGLRenderer,
  WebGLRenderTarget,
} from 'three';
import { type BossFile, boss, bossScene, PHASE_TABLE } from '@/lib/boss';
import { course } from '@/lib/course';
import { isLightDevice } from '@/lib/journey';
import { look } from '@/lib/look';
import { ride, startAt } from '@/lib/ride';
import { loadRing, ring } from '@/lib/ring';
import { sections } from '@/lib/sections';
import { BossEnding } from './boss-ending';
import { BossFight } from './boss-fight';
import { BossRun } from './boss-run';
import { BossThree } from './boss-three';
import { dispose, gltf } from './core-sections';
import { precompile } from './precompile';

// The boss on the site: public/models/boss/run.glb (Run, RunMoving, Armoury) and arena.glb (everything else), in the core's frame, as the sections are. Held two at most: the run's
// loaded during the hall and shown from the alarm, the arena during the run and shown as the exit shutter blows, the run dropped 200 m on. Which groups show is lib/boss.ts's table.
//
// These can be big, so all of the load is spread out over frames: the file and its Draco in the background (fetch, the decoder's workers, ImageBitmap for textures), then a few
// milliseconds a frame for what has to happen on the main thread: gathering its instances into cells, compiling (compileAsync waits off the thread where the GPU allows), uploading its
// textures one at a time and its buffers a few at a time. Nothing's shown till that's done, and the road holds the ride back if it isn't (lib/boss.ts).

/** Each file: phones and tablets get its lighter version (art/boss/publish.py). */
const urlOf = (file: BossFile) => `/models/boss/${file}${isLightDevice() ? '.lite' : ''}.glb`;
/** Which file each group belongs to: the other's are dropped as it's read, so one file holding everything (the blockout's copies) is no matter. */
const RUN_FILE = new Set(['Run', 'RunMoving', 'Armoury']);
/** Its instanced pieces, in cells so those out of view aren't drawn: across (x and z), and up. The spiral's laps are stacked; the ring's in the open. */
const CELLS: Record<BossFile, [number, number]> = { run: [64, 26], arena: [120, 1000] };
/** How far past the exit shutter the run's dropped (m). */
const DROP_RUN = 200;
/** The main thread's share of each frame while one's being readied (ms). */
const SLICE = 4;
/** How long before trying a file again that failed (ms). */
const RETRY = 5000;

const frame = () => new Promise<number>((go) => requestAnimationFrame(go));

/** What the boss's metal reflects: the cathedral's cold dark, its arc light high up and blue either side. (The core's is green.) */
let environment: Texture | null = null;
export function bossEnvMap(gl: WebGLRenderer) {
  if (environment) return environment;
  const scene = new Scene();
  scene.add(new Mesh(new BoxGeometry(20, 20, 20), new MeshBasicMaterial({ color: new Color(0.012, 0.02, 0.05), side: BackSide })));
  const panel = (w: number, h: number, colour: Color, x: number, y: number, z: number, rx = 0) => {
    const m = new Mesh(new BoxGeometry(w, h, 0.1), new MeshBasicMaterial({ color: colour }));
    m.position.set(x, y, z);
    m.rotation.x = rx;
    scene.add(m);
  };
  panel(10, 10, new Color(0.6, 0.78, 1).multiplyScalar(3), 0, 9.6, 0, Math.PI / 2);
  panel(18, 3, new Color(0.2, 0.38, 0.9).multiplyScalar(1.2), 0, 2, 9.5);
  panel(18, 3, new Color(0.2, 0.38, 0.9).multiplyScalar(1.2), 0, 2, -9.5);
  const pmrem = new PMREMGenerator(gl);
  environment = pmrem.fromScene(scene, 0.02).texture;
  pmrem.dispose();
  return environment;
}

/** Its materials: the cold reflections, its lights past white for the bloom, its see-through not sorted among itself. */
export function dress(root: Object3D, env: Texture) {
  root.traverse((o) => {
    const mesh = o as Mesh;
    if (!mesh.isMesh) return;
    const m = mesh.material as MeshStandardMaterial;
    if (m.userData.dressed) return;
    m.userData.dressed = true;
    m.envMap = env;
    m.envMapIntensity = 0.7;
    if (m.emissive && m.emissiveIntensity > 0 && (m.emissive.r > 0 || m.emissive.g > 0 || m.emissive.b > 0 || m.emissiveMap)) m.toneMapped = false;
    if (m.transparent) m.depthWrite = false;
    m.needsUpdate = true;
  });
}

/** Its groups, by blockout.py's names, sorted out: only this file's kept; a group that's a single mesh gets a group round it; the wreck's its own (it stands from stage two on, in the ruin or not). */
function sortGroups(top: Object3D, file: BossFile) {
  const groups = new Map<string, Group>();
  const wreck = top.getObjectByName('City5Wreck') ? null : top.getObjectByProperty('name', 'City5reliquary_wrecki');
  const spider = top.getObjectByProperty('name', 'City5spider_rigi');
  spider?.removeFromParent();
  const inFile = (name: string) => RUN_FILE.has(name) === (file === 'run');
  if (wreck && file === 'arena') {
    const own = new Group();
    own.name = 'City5Wreck';
    top.add(own);
    own.attach(wreck);
  }
  for (const o of [...top.children]) {
    const name = o.name.replace(/^City5/, '');
    if (!inFile(name)) {
      o.removeFromParent();
      continue;
    }
    if ((o as Mesh).isMesh) {
      const own = new Group();
      own.name = o.name;
      top.add(own);
      own.attach(o);
      groups.set(name, own);
    } else groups.set(name, o as Group);
    (groups.get(name) as Group).visible = false;
  }
  return groups;
}

/** Its instanced pieces (the glb's GPU instancing, each along all of it) gathered into cells, for the camera to leave out those it can't see. Stays in its group; spread over frames. */
async function intoCells(top: Object3D, [wide, high]: [number, number]) {
  top.updateMatrixWorld(true);
  const toTop = new Matrix4().copy(top.matrixWorld).invert();
  const sources: InstancedMesh[] = [];
  top.traverse((o) => {
    if ((o as InstancedMesh).isInstancedMesh) sources.push(o as InstancedMesh);
  });
  const each = new Matrix4();
  const here = new Matrix4();
  const centre = new Vector3();
  let since = performance.now();
  for (const im of sources) {
    const base = toTop.clone().multiply(im.matrixWorld);
    const cells = new Map<string, Matrix4[]>();
    for (let i = 0; i < im.count; i++) {
      im.getMatrixAt(i, each);
      centre.setFromMatrixPosition(here.multiplyMatrices(base, each));
      const key = `${Math.floor(centre.x / wide)},${Math.floor(centre.y / high)},${Math.floor(centre.z / wide)}`;
      if (!cells.has(key)) cells.set(key, []);
      (cells.get(key) as Matrix4[]).push(new Matrix4().multiplyMatrices(im.matrix, each));
    }
    const parent = im.parent as Object3D;
    for (const matrices of cells.values()) {
      const one = new InstancedMesh(im.geometry, im.material, matrices.length);
      one.name = im.name;
      one.castShadow = im.castShadow;
      one.receiveShadow = im.receiveShadow;
      for (const [i, m] of matrices.entries()) one.setMatrixAt(i, m);
      one.computeBoundingSphere();
      parent.add(one);
    }
    im.removeFromParent();
    if (performance.now() - since > SLICE) {
      await frame();
      since = performance.now();
    }
  }
}

// A renderer has initTexture and compile but no way to upload a geometry: its buffers go up the first time something's drawn with them (three's WebGLObjects.update), and all of a big
// file's at once would be a stall as it's first shown. So each gets drawn once, ahead, a few a frame, as a single triangle into a 1 px target with a plain material: the buffers are shared,
// so the real meshes find them up. (https://discourse.threejs.org/t/noticeable-hiccup-freeze-when-not-visible-object-gets-visible-for-the-first-time/64940)
const warmTarget = () => new WebGLRenderTarget(1, 1, { depthBuffer: false });
const warmCamera = new PerspectiveCamera();
const warmMaterial = new MeshBasicMaterial();

export async function uploadBuffers(gl: WebGLRenderer, top: Object3D) {
  const target = warmTarget();
  const scene = new Scene();
  scene.overrideMaterial = warmMaterial;
  const meshes: Mesh[] = [];
  top.traverse((o) => {
    if ((o as Mesh).isMesh) meshes.push(o as Mesh);
  });
  let i = 0;
  while (i < meshes.length) {
    const started = performance.now();
    const before = gl.getRenderTarget();
    const autoClear = gl.autoClear;
    gl.autoClear = false;
    gl.setRenderTarget(target);
    while (i < meshes.length && performance.now() - started < SLICE) {
      const source = meshes[i++];
      const range = { start: source.geometry.drawRange.start, count: source.geometry.drawRange.count };
      const instanced = (source as InstancedMesh).isInstancedMesh;
      const proxy = instanced ? new InstancedMesh(source.geometry, warmMaterial, 1) : new Mesh(source.geometry, warmMaterial);
      if (instanced) {
        (proxy as InstancedMesh).instanceMatrix = (source as InstancedMesh).instanceMatrix;
        (proxy as InstancedMesh).count = 1;
      }
      proxy.frustumCulled = false;
      scene.add(proxy);
      source.geometry.setDrawRange(0, 3);
      gl.render(scene, warmCamera);
      source.geometry.setDrawRange(range.start, range.count);
      scene.remove(proxy);
    }
    gl.setRenderTarget(before);
    gl.autoClear = autoClear;
    await frame();
  }
  target.dispose();
}

export async function uploadTextures(gl: WebGLRenderer, top: Object3D) {
  const textures = new Set<Texture>();
  top.traverse((o) => {
    const m = (o as Mesh).material as (Material & Record<string, unknown>) | undefined;
    for (const v of Object.values(m ?? {})) if ((v as Texture)?.isTexture && v !== environment) textures.add(v as Texture);
  });
  for (const t of textures) {
    gl.initTexture(t);
    await frame();
  }
}

type Held = { root: Group; groups: Map<string, Group> };

async function loadFile(file: BossFile, gl: WebGLRenderer, camera: Camera, world: Scene): Promise<Held> {
  const { scene } = await gltf().loadAsync(urlOf(file), (e) => {
    bossScene.progress[file] = e.total ? (0.8 * e.loaded) / e.total : 0;
  });
  await frame();
  const top = scene.getObjectByName('City5') ?? scene;
  const groups = sortGroups(top, file);
  dress(top, bossEnvMap(gl));
  await frame();
  await intoCells(top, CELLS[file]);
  const root = new Group();
  root.name = `Boss${file}`;
  root.visible = false;
  root.add(scene);
  await precompile(gl, root, camera, world).catch(() => {});
  await frame();
  bossScene.progress[file] = 0.9;
  await uploadTextures(gl, top);
  await uploadBuffers(gl, top);
  bossScene.progress[file] = 1;
  return { root, groups };
}

/** Drops one, GPU and all. */
function dropFile(held: Record<BossFile, Held | null>, file: BossFile) {
  const h = held[file];
  if (!h) return;
  h.root.removeFromParent();
  for (const name of h.groups.keys()) bossScene.groups.delete(name);
  dispose(h.root);
  held[file] = null;
  bossScene.ready[file] = false;
  bossScene.progress[file] = 0;
}

/** Where a start link's going, before it's gone there. */
const startRow = () => (startAt?.boss ? PHASE_TABLE[startAt.boss] : null);

export function BossScene() {
  const gl = useThree((s) => s.gl);
  const camera = useThree((s) => s.camera);
  const world = useThree((s) => s.scene);
  const frameGroup = useRef<Group>(null);
  const held = useRef<Record<BossFile, Held | null>>({ run: null, arena: null });
  const loading = useRef<Record<BossFile, boolean>>({ run: false, arena: false });
  const wanted = useRef<Record<BossFile, boolean>>({ run: false, arena: false });
  const air = useRef(new Color());
  const asked = useRef(false);
  const retry = useRef<Record<BossFile, number>>({ run: 0, arena: 0 });

  // (Dropped on a hot reload of this file.)
  useEffect(
    () => () => {
      dropFile(held.current, 'run');
      dropFile(held.current, 'arena');
    },
    []
  );

  const load = (file: BossFile) => {
    if (loading.current[file] || held.current[file] || performance.now() < retry.current[file]) return;
    loading.current[file] = true;
    loadFile(file, gl, camera, world)
      .then((h) => {
        loading.current[file] = false;
        // (No longer wanted by the time it's come.)
        if (!wanted.current[file] || !frameGroup.current) {
          dispose(h.root);
          return;
        }
        frameGroup.current.add(h.root);
        held.current[file] = h;
        for (const [name, g] of h.groups) bossScene.groups.set(name, g);
        bossScene.ready[file] = true;
      })
      .catch((e) => {
        loading.current[file] = false;
        // (Not every frame: the road's held till it's come, so a while and again.)
        retry.current[file] = performance.now() + RETRY;
        console.warn(`The boss's ${file} didn't load`, e);
      });
  };

  useFrame(() => {
    const leg = course.legs[4];
    const placed = ride.zone === 4 && leg.placed;
    const u = placed ? ride.drive.s - leg.at : Number.NEGATIVE_INFINITY;
    const row = !boss.phase ? startRow() : null;
    // The road's data, read ahead of the press that needs it: from the hall, or at once for a start link.
    const near = placed && !boss.phase && sections.spliced && u > sections.hallFrom && ride.mounted;
    if (!asked.current && (near || boss.phase || row)) {
      asked.current = true;
      loadRing();
    }
    if (row) {
      wanted.current.run = row.files.includes('run');
      wanted.current.arena = row.files.includes('arena');
    } else {
      const shutter = ring.ready ? ring.run.marks.s_exit : Number.POSITIVE_INFINITY;
      wanted.current.run = near || boss.phase === 'run' || boss.phase === 'armoury' || (boss.phase === 'one' && u < shutter + DROP_RUN);
      wanted.current.arena = !!boss.phase;
    }
    for (const file of ['run', 'arena'] as const) {
      if (wanted.current[file]) load(file);
      else dropFile(held.current, file);
    }
    const g = frameGroup.current;
    if (!g) return;
    g.visible = placed && !!boss.phase;
    if (!g.visible) return;
    g.position.copy(leg.origin);
    g.rotation.set(0, leg.yaw, 0);
    const phase = boss.phase ?? 'run';
    const groups = PHASE_TABLE[phase].groups;
    const { run, arena } = held.current;
    if (run) run.root.visible = true;
    if (arena) arena.root.visible = !(phase === 'run' || phase === 'armoury') || boss.arenaShown;
    for (const [name, o] of bossScene.groups) o.visible = bossScene.shown.get(name) ?? groups.includes(name);
    // (Past the camera's reach it's the air's colour, not the canvas's: core-sections.tsx has the same, and isn't there on a start link.)
    world.background = air.current.copy(look.haze);
  });

  return (
    <group ref={frameGroup} visible={false}>
      <BossRun />
      <BossFight />
      <BossThree />
      <BossEnding />
    </group>
  );
}
