'use client';

import { useGLTF } from '@react-three/drei';
import { useFrame, useThree } from '@react-three/fiber';
import { Suspense, useEffect, useMemo, useRef, useState } from 'react';
import {
  type BufferGeometry,
  type Group,
  InstancedMesh,
  type Material,
  Matrix4,
  type Mesh,
  Mesh as MeshClass,
  type MeshStandardMaterial,
  type Object3D,
  type Texture,
  Vector2,
  Vector3,
} from 'three';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import { course, legToWorld, type Shot, ZONES } from '@/lib/course';
import { coreRoadLength, doorOpen, hallShown, placeBulkhead } from '@/lib/doors';
import { NO_MIRROR_LAYER } from '@/lib/journey';
import { coreSkipped, LAB_DOOR, leftBehind, MUCKY, ride, setZonePaths, skipped } from '@/lib/ride';
import { hallSink, loadSectionRoad, sections as roadSections, spliceCore } from '@/lib/sections';
import { sunsetEnvMap, zoneEnvMap } from './bike';
import { DRACO_PATH } from './biome';
import { CoreSections } from './core-sections';
import { Muck } from './muck';
import { precompile } from './precompile';
import { RoadJoin } from './road-join';
import { Traffic } from './traffic';
import { eyeScreenMaterial, useVoidGloop, voidGloop } from './void-gloop';
import { CityRoadMirror, mirrorFloors } from './wet-road';

// The cities after the green one (art/build-city2.py and on; lib/course.ts ZONES), each loaded during the ride before
// it: downloaded, its shaders compiled and textures uploaded off to the side, and only then marked ready (the chrome
// city's readiness is what places it down the street ahead and sets the change of sky and the bike's morph going,
// components/three/ride.tsx). Each is placed on the course where its road takes over (lib/course.ts), its own road the
// ride's from there.
// (Dev: ?city2=<url> (or city3, city4) loads another model in its place, to try the flow.)
const joinAt = new Vector3();
const SPECIMENS_SEEN = 300;
const LAB_SEEN = 1000;
const url = (k: number) => {
  const own = ZONES[k].city as string;
  if (process.env.NODE_ENV !== 'development') return own;
  return new URLSearchParams(window.location.search).get(`city${k + 1}`) || own;
};

/** A node of the city's glb by its Blender name (the loader drops the dot: City2.RoadPath is City2RoadPath). */
const node = (scene: Object3D, name: string) => scene.getObjectByName(name.replace('.', '')) ?? scene.getObjectByName(name);

/** Its arrival shot, from its ArrivalCam (Blender's frame, z up, into three's: x, z, -y). */
function shotOf(scene: Object3D, prefix: string, sink = 0): Shot | null {
  const d = node(scene, `${prefix}.ArrivalCam`)?.userData as { EYE?: number[]; LOOK?: number[]; FOV?: number } | undefined;
  if (!d?.EYE || !d.LOOK || !d.FOV) return null;
  const three = (v: number[]): [number, number, number] => [v[0], v[2] - sink, -v[1]];
  return { eye: three(d.EYE), look: three(d.LOOK), fov: d.FOV };
}

// Lit materials, by their name's ending: past white for the bloom.
const GLOWS: Record<string, number> = {
  Glass: 4,
  GlassWarm: 4,
  Lamp: 4,
  Screen: 3,
  Sun: 14,
  Amber: 3.2,
  Heart: 4.5,
  Led: 4,
  Lightning: 0,
  Fluid: 3,
  Red: 5,
  Panel: 3,
  Code: 2.6,
};

const GLOWS_CORE = ['Panel', 'Red', 'Led', 'Screen', 'Code', 'Heart', 'Fluid'];
const CORE_KINDS = ['Panel', 'Red', 'Led', 'Screen', 'Code', 'Heart', 'Fluid', 'TankGlass', 'Mist'];

/**
 * The chrome city's needle spires (art/build-city2.py module_needle: 16 sides by 11 rings, so 176 vertices) stand tall and
 * thin, and the road's mirror, a low-res reflector, drew each one's reflection as a column of chequered pixels down the road
 * as it came near: so they're left out of the mirror (not out of the view). The skyline still stands.
 */
const NEEDLE_VERTS = 176;

/** The core's plaza, as the road's mirror takes it: the bridge's wide part to the stair's foot (art/core/chamber.py: WALL_U + 12, STAIR_U0, W_BRIDGE). */
const CORE_PLAZA = { from: -26.5, to: 50, half: 13.4 };

/** Which of each city's floors go before the next city's road comes in. */
const FADING: Record<number, string[]> = { 1: ['Floor', 'Water'], 2: ['Water', 'Mist', 'Haze', 'Sand'] };
/** Over how far they thin out, to nothing a little short of the join (m). */
const FADE = { over: 300, short: 40 };
const joinFade = ZONES.map(() => ({ uJoin: { value: new Vector2() }, uJoinDir: { value: new Vector2(1, 0) }, uFadeOn: { value: 0 } }));
function fadesOut(m: MeshStandardMaterial, u: (typeof joinFade)[number]) {
  m.transparent = true;
  m.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, u);
    shader.vertexShader = shader.vertexShader
      .replace('#include <common>', '#include <common>\nvarying vec2 vFadeWorld;')
      .replace('#include <project_vertex>', '#include <project_vertex>\nvFadeWorld = (modelMatrix * vec4(transformed, 1.0)).xz;');
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>', '#include <common>\nuniform vec2 uJoin;\nuniform vec2 uJoinDir;\nuniform float uFadeOn;\nvarying vec2 vFadeWorld;')
      .replace(
        '#include <color_fragment>',
        `#include <color_fragment>
float toJoin = dot(uJoin - vFadeWorld, uJoinDir);
diffuseColor.a *= 1.0 - uFadeOn * (1.0 - smoothstep(${FADE.short.toFixed(1)}, ${(FADE.short + FADE.over).toFixed(1)}, toJoin));`
      );
  };
  m.customProgramCacheKey = () => 'join-fade';
}

/**
 * The desert's sand and road, cut off where the core's building takes over: its dunes run on through where the core's
 * floors are, and its deck overlaps the next. Only for a strip the building's width, and only once the core's placed.
 */
function clipsPast(m: MeshStandardMaterial, u: (typeof joinFade)[number]) {
  m.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, u);
    shader.vertexShader = shader.vertexShader
      .replace('#include <common>', '#include <common>\nvarying vec2 vFadeWorld;')
      .replace('#include <project_vertex>', '#include <project_vertex>\nvFadeWorld = (modelMatrix * vec4(transformed, 1.0)).xz;');
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>', '#include <common>\nuniform vec2 uJoin;\nuniform vec2 uJoinDir;\nuniform float uFadeOn;\nvarying vec2 vFadeWorld;')
      .replace(
        '#include <color_fragment>',
        `#include <color_fragment>
vec2 pastJoin = vFadeWorld - uJoin;
if (uFadeOn > 0.0 && dot(pastJoin, uJoinDir) > 0.0 && abs(dot(pastJoin, vec2(-uJoinDir.y, uJoinDir.x))) < 60.0) discard;`
      );
  };
  m.customProgramCacheKey = () => 'join-clip';
}

/**
 * The floor of a plaza that the road's mirror spreads over: the glb's own top faces, flat on the road's plane, as x, y pairs
 * (the mirror's own plane: three's x and -z), three to a triangle. `keep` takes a triangle's middle in that plane.
 */
function floorTriangles(scene: Object3D, names: string[], keep: (x: number, y: number) => boolean = () => true) {
  const out: number[] = [];
  const [a, b, c, e, f] = [new Vector3(), new Vector3(), new Vector3(), new Vector3(), new Vector3()];
  // (In the city's own frame, whatever the scene's been placed at.)
  const toScene = new Matrix4().copy(scene.matrixWorld).invert();
  for (const name of names) {
    node(scene, name)?.traverse((o) => {
      const mesh = o as Mesh;
      if (!mesh.isMesh) return;
      const toCity = new Matrix4().multiplyMatrices(toScene, mesh.matrixWorld);
      const position = mesh.geometry.attributes.position;
      const index = mesh.geometry.index;
      for (let i = 0; i < (index ? index.count : position.count); i += 3) {
        const at = (j: number) => (index ? index.getX(i + j) : i + j);
        a.fromBufferAttribute(position, at(0)).applyMatrix4(toCity);
        b.fromBufferAttribute(position, at(1)).applyMatrix4(toCity);
        c.fromBufferAttribute(position, at(2)).applyMatrix4(toCity);
        // (Its top faces only, lying at the road's height.)
        if (Math.max(Math.abs(a.y), Math.abs(b.y), Math.abs(c.y)) > 0.05) continue;
        if (e.subVectors(b, a).cross(f.subVectors(c, a)).y <= 0) continue;
        if (!keep((a.x + b.x + c.x) / 3, -(a.z + b.z + c.z) / 3)) continue;
        out.push(a.x, -a.z, b.x, -b.z, c.x, -c.z);
      }
    });
  }
  return out;
}

function ZoneCity({ k, src }: { k: number; src: string }) {
  const { prefix } = ZONES[k];
  const { scene } = useGLTF(src, DRACO_PATH);
  const group = useRef<Group>(null);
  const gl = useThree((s) => s.gl);
  const camera = useThree((s) => s.camera);
  const world = useThree((s) => s.scene);
  const parts = useRef<{
    heart: Object3D | null;
    lightning: MeshStandardMaterial[];
    pulse: MeshStandardMaterial[];
    code: Texture[];
    doors: Object3D[];
    gateCard: Object3D | null;
    sections: Record<string, Object3D[]>;
  }>({ heart: null, lightning: [], pulse: [], code: [], doors: [], gateCard: null, sections: {} });
  useVoidGloop();
  // Its road's centreline in and on out, for the bike to follow (before anything that places itself along it renders),
  // where its way out ends (the next zone carries on from there), and its arrival shot.
  useMemo(() => {
    type Road = { points?: number[][]; step?: number; length?: number; END?: number[]; END_HEADING?: number };
    const road = (name: string) => {
      const d = node(scene, `${prefix}.${name}`)?.userData as Road | undefined;
      return d?.points && d.length ? (d as Required<Road>) : undefined;
    };
    const into = road('RoadPath');
    const out = road('RoadOut');
    // (The core's has its stairwell and tunnel spliced in after the lab's doors: lib/sections.ts.)
    setZonePaths(k, { in: k === 4 && into ? spliceCore(into, LAB_DOOR) : into, out });
    if (k === 4) placeBulkhead();
    scene.updateMatrixWorld(true);
    // (What the road's mirror spreads over, before the meshes are merged: the chrome city's plaza and the apron on out; the
    // core's bridge, from its wide part to the stair's foot, on the same wet floor. Its u is metres on from the bike's mark.)
    // (Only kept when found: once the meshes are merged, below, the originals are gone.)
    const floor =
      k === 1
        ? floorTriangles(scene, ['City2.PlazaFloor', 'City2.RoadOutApron'])
        : k === 4 && into?.points
          ? floorTriangles(
              scene,
              ['City5.CoreFloor'],
              (x, y) =>
                x - into.points[into.points.length - 1][0] > CORE_PLAZA.from &&
                x - into.points[into.points.length - 1][0] < CORE_PLAZA.to &&
                Math.abs(y - (into.points[into.points.length - 1][1] + 3)) < CORE_PLAZA.half
            )
          : [];
    if (floor.length) mirrorFloors.set(k, floor);
    const leg = course.legs[k];
    leg.end = out?.END ? { x: out.END[0], y: out.END[1], heading: out.END_HEADING ?? 0 } : null;
    leg.shot = shotOf(scene, prefix, k === 4 ? hallSink() : 0);
    // (Where its sun stands, for the sky's sun and the light to come from there.)
    scene.updateMatrixWorld(true);
    scene.traverse((o) => {
      const m = (o as Mesh).material as Material | undefined;
      if (!(o as Mesh).isMesh || m?.name !== `${prefix}Sun`) return;
      // (Its light's own direction where the city gives one, Blender's frame: a sun seen kilometres off over the
      // horizon can still be a noon sun overhead.)
      const own = (o.userData.SUN_LIGHT_DIR ?? o.parent?.userData.SUN_LIGHT_DIR) as number[] | undefined;
      if (own) {
        leg.sun = new Vector3(own[0], own[2], -own[1]).normalize();
        return;
      }
      const g = (o as Mesh).geometry;
      if (!g.boundingSphere) g.computeBoundingSphere();
      leg.sun = (g.boundingSphere as { center: Vector3 }).center.clone().applyMatrix4(o.matrixWorld).normalize();
    });
  }, [scene, k, prefix]);

  // Its materials: the sunset in their reflections; the lit glass, lamps, screens and sun past white for the bloom; the
  // sun itself clear of the haze, far out.
  useEffect(() => {
    const env = zoneEnvMap(gl, k);
    scene.traverse((o) => {
      const mesh = o as Mesh;
      if (!mesh.isMesh) return;
      const m = mesh.material as MeshStandardMaterial;
      m.envMap = env;
      m.envMapIntensity = 1.2;
      let kind = m.name.startsWith(prefix) ? m.name.slice(prefix.length) : m.name;
      // (The core's are named for their part and end in their kind: LabBrokenPanel, LabFloorMist.)
      if (k === 4) kind = CORE_KINDS.find((e) => kind.endsWith(e)) ?? kind;
      // (The core's come with their own strengths, set against its previews: only let past white.)
      if (k === 4 && GLOWS_CORE.includes(kind)) m.toneMapped = false;
      else if (k !== 4 && kind in GLOWS) {
        m.emissiveIntensity = GLOWS[kind];
        m.toneMapped = false;
      }
      // The core's tanks, drawn see-through, not sorted among themselves.
      if (kind === 'Fluid' && k === 4) m.depthWrite = false;
      if (kind === 'TankGlass') {
        m.depthWrite = false;
        m.envMapIntensity = 2;
      }
      if (kind === 'Sun') m.fog = false;
      // The ooze (the drips, its puddles) reflects nothing: it's a window onto somewhere else
      // (components/three/void-gloop.ts), like the slicks.
      if (kind === 'Ooze') {
        mesh.material = voidGloop();
        return;
      }
      // The chrome plaza's screen: the eyes in the ooze, bunched up on it, in another colour.
      if (kind === 'Screen' && k === 1) {
        const size = new Vector3();
        if (!mesh.geometry.boundingBox) mesh.geometry.computeBoundingBox();
        mesh.geometry.boundingBox?.getSize(size);
        const across = Math.max(size.x, size.y, size.z);
        const up = size.x + size.y + size.z - across - Math.min(size.x, size.y, size.z);
        mesh.material = eyeScreenMaterial(across / Math.max(up, 0.01));
        return;
      }
      // The rounded pearl forms (terraces, platforms, the bubble pods round the plaza) are matte: chalky, not glossy;
      // the hive's bone, the same.
      if (kind === 'Pearl' || kind === 'Bone') {
        m.roughness = 0.82;
        m.metalness = 0;
        m.envMapIntensity = kind === 'Bone' ? 0.25 : 0.12;
      }
      // (Glossy, not a mirror: the lamps' reflections sat on it as bright blobs.)
      if (kind === 'Floor') m.roughness = Math.max(m.roughness, 0.22);
      // The hive's polished stone: a sheen of the dawn sky.
      if (kind === 'Stone') {
        m.roughness = Math.min(Math.max(m.roughness, 0.12), 0.2);
        m.envMapIntensity = 1.5;
      }
      // Its floors thin out ahead of where the next city takes over, so they're gone by the change (road-join.tsx).
      if (FADING[k]?.includes(kind)) fadesOut(m, joinFade[k]);
      if (k === 3 && (kind === 'Sand' || kind === 'Asphalt')) clipsPast(m, joinFade[k]);
      // The sandstorm's billboards and the hive's mist sheets: soft, unlit by the sun's glints, never writing depth.
      if (kind === 'Storm' || kind === 'Mist' || kind === 'Haze') {
        m.depthWrite = false;
        m.envMapIntensity = 0;
      }
      // (The core's glossy floors, at a grazing look, mirrored the environment's green panels as a flat bright band: their
      // shine's the road's mirror's to give, and their spill's painted on.)
      if (k === 4 && /Floor|Wet|Asphalt/.test(kind)) m.envMapIntensity = 0.12;
      // (A floor's only seen from above, and it's see-through only for its fade: drawn once, not back then front, which makes
      // three look up its program each time.)
      if (kind === 'Floor') m.forceSinglePass = true;
      // (The chrome city's road mirror is blended over its floor, so these are drawn first: wet-road.tsx.)
      if (k === 1 && FADING[1].includes(kind)) mesh.renderOrder = -2;
      // (The hall's floor fog, under the fill from the hemisphere, read as a flat bright band.)
      if (m.name.endsWith('HallMist')) {
        m.color.multiplyScalar(0.3);
        m.opacity = 0.7;
      }
      m.needsUpdate = true;
    });
    // The hive's heart, beating (components/three/ride.tsx: the heartbeat), and the desert's lightning.
    // (Found by its material: its name's shared with the ooze it hangs under.)
    parts.current = { heart: null, lightning: [], pulse: [], code: [], doors: [], gateCard: node(scene, 'City4.GateShadow') ?? null, sections: {} };
    scene.traverse((o) => {
      const m = (o as Mesh).material as MeshStandardMaterial | undefined;
      if (m?.name === `${prefix}Heart`) parts.current.heart = o;
      if (m?.name === `${prefix}Lightning` && !parts.current.lightning.includes(m)) parts.current.lightning.push(m);
      // The core's: its lit bands beat (not a heart hung on its own, to scale), its towers' code runs up them.
      if (k === 4 && m?.name.endsWith('Heart') && !parts.current.pulse.includes(m)) parts.current.pulse.push(m);
      if (m?.name === `${prefix}Code`) for (const tex of [m.map, m.emissiveMap]) if (tex && !parts.current.code.includes(tex)) parts.current.code.push(tex);
      if (o.name === 'City5LabDoorL' || o.name === 'City5LabDoorR') parts.current.doors.push(o);
    });
  }, [scene, gl, prefix, k]);

  // Drawn in as few calls as it can be: its static meshes merged into one per material, and its instanced pieces (the
  // glb's GPU instancing, one per node) gathered into one instanced mesh per geometry and material. (After its
  // materials are set: the ooze has been swapped for its own.)
  useEffect(() => {
    // (The core's hall and chamber stand below its lab, at the stairwell's foot: lib/sections.ts.)
    if (k === 4) for (const name of ['City5Hall', 'City5Core', 'City5RoadHall']) scene.getObjectByName(name)?.position.setY(-hallSink());
    scene.updateMatrixWorld(true);
    const toScene = new Matrix4().copy(scene.matrixWorld).invert();
    // (In cells of the city, so each merged piece covers only its part of it and the ones out of view aren't drawn.)
    const CELL = 260;
    const cellOf = (x: number, z: number) => `${Math.floor(x / CELL)},${Math.floor(z / CELL)}`;
    // (Instanced pieces in cells twice as wide: they're cheap to draw out of view, and each cell's another call.)
    const wideCellOf = (x: number, z: number) => `${Math.floor(x / (2 * CELL))},${Math.floor(z / (2 * CELL))}`;
    const centre = new Vector3();
    const plain = new Map<string, Mesh[]>();
    const instanced = new Map<string, { source: InstancedMesh; matrices: Matrix4[] }>();
    const each = new Matrix4();
    // (The core's sections stand behind one another's walls: each is drawn only while it can be seen, below. The same
    // going for what's only dark, in the road's reflection: there it's the lights that show.)
    const sectionOf = (o: Object3D) => {
      for (let p: Object3D | null = o; p; p = p.parent) if (/^City5(Gate|Lab|Tanks|Hall|Core|RoadHall)$/.test(p.name)) return p.name.slice(5);
      return 'Road';
    };
    const sources: Mesh[] = [];
    scene.traverse((o) => {
      const mesh = o as Mesh;
      if (!mesh.isMesh || Array.isArray(mesh.material)) return;
      // (The lab's doors slide: not merged into anything.)
      if (o.name.includes('LabDoor') || o.parent?.name.includes('LabDoor')) return;
      sources.push(mesh);
    });
    // (Kept on what's merged: under StrictMode this runs twice, the second time over its own results, which hang off the scene. All at once,
    // before any's moved: a group's own dashes, instanced on its node, take it out from over its deck, below.)
    if (k === 4) for (const mesh of sources) mesh.userData.section ??= sectionOf(mesh);
    for (const mesh of sources) {
      const material = mesh.material as Material;
      if ((mesh as InstancedMesh).isInstancedMesh) {
        const im = mesh as InstancedMesh;
        const base = toScene.clone().multiply(im.matrixWorld);
        for (let k = 0; k < im.count; k++) {
          im.getMatrixAt(k, each);
          const m = base.clone().multiply(each);
          centre.setFromMatrixPosition(m);
          const key = `${im.geometry.uuid}|${material.uuid}|${wideCellOf(centre.x, centre.z)}`;
          if (!instanced.has(key)) instanced.set(key, { source: im, matrices: [] });
          (instanced.get(key) as { matrices: Matrix4[] }).matrices.push(m);
        }
        // (Anything hung under it, kept where it is: the hive's heart hangs under its ooze.)
        for (const child of [...im.children]) (im.parent ?? scene).attach(child);
        im.removeFromParent();
        continue;
      }
      const g = mesh.geometry;
      if (!g.boundingBox) g.computeBoundingBox();
      g.boundingBox?.getCenter(centre);
      centre.applyMatrix4(toScene.clone().multiply(mesh.matrixWorld));
      const key = `${material.uuid}|${Object.keys(g.attributes).sort().join()}|${!!g.index}|${cellOf(centre.x, centre.z)}`;
      plain.set(key, [...(plain.get(key) ?? []), mesh]);
    }
    const sections = parts.current.sections;
    const addTo = (name: string, o: Object3D) => {
      if (!sections[name]) sections[name] = [];
      sections[name].push(o);
    };
    const place = (o: Mesh, from: Mesh) => {
      if (k === 4) {
        o.userData.section = from.userData.section;
        addTo(from.userData.section as string, o);
        const kind = (o.material as Material).name;
        if (/Cable|Dark|Rust|Plate|Concrete|Steel|Specimen|Flesh|Sand/.test(kind)) o.layers.set(NO_MIRROR_LAYER);
      }
      if (k === 1 && (from as InstancedMesh).isInstancedMesh && from.geometry.attributes.position.count === NEEDLE_VERTS) o.layers.set(NO_MIRROR_LAYER);
      o.castShadow = from.castShadow;
      o.receiveShadow = from.receiveShadow;
      o.renderOrder = from.renderOrder;
      scene.add(o);
    };
    for (const meshes of plain.values()) {
      if (meshes.length < 2) {
        // (Left as it is, but still its section's to show or hide.)
        if (k === 4 && meshes[0]) addTo(meshes[0].userData.section as string, meshes[0]);
        continue;
      }
      const merged = mergeGeometries(meshes.map((m) => m.geometry.clone().applyMatrix4(toScene.clone().multiply(m.matrixWorld))));
      if (!merged) continue;
      const one = new MeshClass(merged, meshes[0].material);
      one.name = `${(meshes[0].material as Material).name}Merged`;
      place(one, meshes[0]);
      for (const m of meshes) m.removeFromParent();
    }
    for (const { source, matrices } of instanced.values()) {
      const one = new InstancedMesh(source.geometry, source.material, matrices.length);
      one.name = `${(source.material as Material).name}Instances`;
      for (const [i, m] of matrices.entries()) one.setMatrixAt(i, m);
      one.computeBoundingSphere();
      place(one, source);
    }
  }, [scene, k]);

  useEffect(() => {
    let live = true;
    const g = group.current;
    if (!g) return;
    // Compile its programs against the real scene's lights, in the background, then upload its textures; drawn
    // nowhere yet.
    g.visible = true;
    const textures = new Set<Texture>();
    scene.traverse((o) => {
      const m = (o as Mesh).material as (Material & Record<string, unknown>) | undefined;
      for (const v of Object.values(m ?? {})) if ((v as Texture)?.isTexture) textures.add(v as Texture);
    });
    const compiled = precompile(gl, g, camera, world, MIRROR[k] > 0 ? 'mirror' : 'view');
    // (Only needed visible for that call. Left visible while it compiles it'd be drawn, stalling on those same programs.)
    g.visible = false;
    compiled
      .catch(() => {})
      .then(() => {
        if (!live) return;
        for (const t of textures) gl.initTexture(t);
        course.legs[k].ready = true;
      });
    return () => {
      live = false;
      course.legs[k].ready = false;
    };
  }, [scene, gl, camera, world, k]);

  // Placed where its road takes over on the course, turned to run on from the road before (local +x along it); drawn
  // while it's the zone the ride's heading for or the one it's just left.
  const flash = useRef({ next: 3, at: -1 });
  useFrame((state, delta) => {
    const g = group.current;
    const leg = course.legs[k];
    if (!g || !leg.ready) return;
    // (The core's chamber's dropped in the mist, on the boss's run: art/boss/SITE.md.)
    g.visible = leg.placed && (k === ride.zone || k === ride.zone - 1) && !leftBehind(k) && !(k === 4 && ride.drive.s - leg.at >= roadSections.boss.drop);
    if (!g.visible) return;
    g.position.copy(leg.origin);
    g.rotation.set(0, leg.yaw, 0);
    // Its floors' fade: toward where its way out ends, once the next city's coming.
    const fade = joinFade[k];
    if (leg.end) {
      legToWorld(leg, leg.end.x, leg.end.y, joinAt);
      fade.uJoin.value.set(joinAt.x, joinAt.z);
      const yaw = leg.yaw + leg.end.heading;
      fade.uJoinDir.value.set(Math.cos(yaw), -Math.sin(yaw));
    }
    fade.uFadeOn.value = course.legs[k + 1]?.placed ? Math.min(1, fade.uFadeOn.value + 0.02) : 0;
    const { heart, lightning, pulse, code, doors, gateCard, sections } = parts.current;
    for (const m of pulse) {
      m.userData.lit ??= m.emissiveIntensity;
      m.emissiveIntensity = (m.userData.lit as number) * (0.75 + 0.6 * ride.drive.beat);
    }
    for (const tex of code) tex.offset.y = (tex.offset.y - delta * 0.28) % 1;
    // (The desert's gate is a black card until there's a tunnel behind it.)
    if (gateCard) gateCard.visible = !course.legs[k + 1]?.placed;
    // The lab's doors open when their game's been won (lib/doors.ts).
    if (doors.length) {
      const toDoor = leg.at + LAB_DOOR - ride.drive.s;
      // Each section only while it can be seen: one's walls hide the next until its door's opening.
      const u = ride.drive.s - leg.at;
      // (Where the chamber's mouth stands, short of the road's end: art/core/kit.py MOUTH.)
      const mouth = coreRoadLength() - 130;
      const shown: Record<string, boolean> = {
        Gate: u < 170,
        Lab: u < LAB_DOOR + 40,
        Tanks: u < LAB_DOOR + 40,
        Hall: (roadSections.spliced ? hallShown(u) : toDoor < Math.max(190, ride.drive.speed * 2.5)) && u < mouth + 54,
        Core: u > mouth - 1100,
        // (Up here it stops at the lab's doors, with the sections spliced in: the hall's is its own, sunk with it.)
        Road: !roadSections.spliced || u < LAB_DOOR + 40,
        RoadHall: !roadSections.spliced || hallShown(u),
      };
      for (const [name, list] of Object.entries(sections)) for (const o of list) o.visible = shown[name] ?? true;
      // (The specimens only near enough to make out, past that just lit tanks in the fog. The lab's straight, along +x. Its bays
      // only as far as the camera's reach in it, even while that's longer, in the gate: the far kilometres are behind its shut door.)
      if (shown.Tanks) {
        for (const list of [sections.Tanks, sections.Lab]) {
          for (const o of list ?? []) {
            const sphere = (o as InstancedMesh).boundingSphere;
            if (!sphere) continue;
            const off = Math.abs(sphere.center.x - u) - sphere.radius;
            o.visible = off < (/Specimen/.test((o as Mesh<BufferGeometry, Material>).material.name) ? SPECIMENS_SEEN : LAB_SEEN);
          }
        }
      }
      const open = doorOpen(1);
      for (const d of doors) {
        d.position.z = (d.name.endsWith('L') ? -1 : 1) * 7.5 * open;
        d.visible = !roadSections.spliced || u < LAB_DOOR + 40;
      }
    }
    // (Relative to its own scale: it's modelled as a unit sphere, scaled up.)
    if (heart && k !== 4) {
      if (!heart.userData.size) heart.userData.size = heart.scale.clone();
      heart.scale.copy(heart.userData.size).multiplyScalar(1 + 0.06 * ride.drive.beat);
    }
    // (Now and then a fork of lightning in the storm: a quick double flicker.)
    if (lightning.length) {
      const t = state.clock.elapsedTime;
      const f = flash.current;
      if (t > f.next) {
        f.at = t;
        f.next = t + 2.5 + Math.random() * 6;
      }
      const since = t - f.at;
      const on = since < 0.08 || (since > 0.16 && since < 0.24) ? 1 : 0;
      for (const m of lightning) {
        m.emissiveIntensity = 12 * on;
        m.toneMapped = false;
      }
    }
  });

  return (
    <group ref={group} visible={false}>
      <primitive object={scene} />
      {MUCKY[k] && <Muck k={k} />}
      {k >= 2 && <RoadJoin k={k} />}
      {k === 4 && <CoreSections />}
      {MIRROR[k] > 0 && <CityRoadMirror k={k} strength={MIRROR[k]} />}
      {k === 1 && <Traffic env={sunsetEnvMap(gl)} />}
    </group>
  );
}

/**
 * How much of a mirror each city's road is: the chrome city's pure mirror. (Not the hive's: reflecting that dense city
 * a second time doubled the frame's cost, 6 to 23 ms; its polished stone catches the dawn from its environment instead.)
 */
const MIRROR = [0, 1, 0, 0, 0.62];

/**
 * Starts loading a city when the ride's on its way toward the one before (the chrome city once the visitor's on the
 * bike), if it's been built: the file's checked for first.
 */
export function ZoneCityLoader({ k }: { k: number }) {
  const [src, setSrc] = useState<string | null>(null);
  const asked = useRef(false);
  useFrame(() => {
    if (asked.current || ride.mount < 0.5 || skipped(k) || (k === 4 && coreSkipped())) return;
    if (k > 1 && !(ride.zone > k - 1 || (ride.zone === k - 1 && ride.transition.placed))) return;
    asked.current = true;
    const target = url(k);
    // (The core's needs its stairwell and tunnel's road first: it's spliced into its own as it's read.)
    (k === 4 ? loadSectionRoad() : Promise.resolve())
      .then(() => fetch(target, { method: 'HEAD' }))
      .then((r) => r.ok && setSrc(target))
      .catch(() => {});
  });
  return src ? (
    <Suspense fallback={null}>
      <ZoneCity k={k} src={src} />
    </Suspense>
  ) : null;
}
