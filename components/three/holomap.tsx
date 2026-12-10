'use client';

import { useGLTF } from '@react-three/drei';
import { useFrame, useThree } from '@react-three/fiber';
import { Suspense, useEffect, useMemo, useRef, useState } from 'react';
import {
  CanvasTexture,
  CatmullRomCurve3,
  type Group,
  type Mesh,
  type MeshStandardMaterial,
  type Object3D,
  type PerspectiveCamera,
  PlaneGeometry,
  SRGBColorSpace,
  TubeGeometry,
  Vector3,
} from 'three';
import { course, ZONES } from '@/lib/course';
import { smoothstep } from '@/lib/journey';
import { ride } from '@/lib/ride';
import { DRACO_PATH } from './biome';
import { bossRoadMaterial, holoShared, MARKER, markerMaterial, numberTexture, panelMaterial, roadMaterial, terrainMaterial } from './holomap-materials';

// Pulled up in a city, after the arrival shot, the camera's back on the bike and the rider's gloved hands come up into
// view (art/build-hands.py, hands.glb, carried by the camera) holding a slim projector, over which a black terminal
// powers on: the land in wireframe floating on it, turning slowly, in the zone's one phosphor. The whole course: the road
// through every place passed, a reticle where you are, the next place bracketed (it locks when pointed at), and past the core
// a sealed place in the alarm's red, which gets nearer with each map: a red line growing back from it, static, interference
// creeping in from its corner, the signal going; at the core it's all there is. The way on is the one action, a chip at the
// panel's foot, by the thumb, as well as the place itself. Paced by ride.transition.map (components/three/ride.tsx).

const PANEL = { w: 0.38, h: 0.27 };
/** The land's size on it, and how far it's tipped toward the eye (flat, at 0). */
const LAND = { w: 0.28, d: 0.19, tilt: 0.92 };
/** How much of the view the terminal may fill across, and up (the rest's margin); and the least a button is on screen (px). */
const FIT = { across: 0.9, up: 0.78, edge: 0.04, button: 44 };
const view = new Vector3();
const corner = new Vector3();
const CORNERS = [
  [-1, -1],
  [1, -1],
  [-1, 1],
  [1, 1],
] as const;

/**
 * The places on the map, in its drawing's units (360 by 260), along a road winding up from the bottom left: the green
 * city, the chrome city, the hive, the desert, the core. Each with its phosphor.
 */
const PLACES = [
  { x: 52, y: 212, accent: '#3dff6a' },
  { x: 128, y: 164, accent: '#6ff2ff' },
  { x: 196, y: 122, accent: '#ffb02e' },
  { x: 250, y: 88, accent: '#ff6a1f' },
  { x: 290, y: 58, accent: '#7dff6a' },
];

/** Past the core, on its map: the road's end, a block of static like the rest, to ride on (the boss: lib/boss.ts). */
const BEYOND = { x: 340, y: 20, accent: '#ff2238' };
/** How near the sealed place is, at each map (the green city's glance, then chrome, hive, desert, core): its static, red line and interference. */
const THREAT = [0, 0.2, 0.45, 0.72, 1];
/** The way-on chip, in the readout's drawing (360 by 260): where its hit area is. */
const CHIP = { x0: 140, x1: 250, y0: 206, y1: 238 };

/** The land's height at a point on the map. */
function landHeight(x: number, y: number) {
  const n = Math.sin(x * 0.031 + 1.3) * Math.cos(y * 0.043 + 0.7) + 0.55 * Math.sin(x * 0.071 + y * 0.053 + 2.1) + 0.3 * Math.sin(x * 0.13 - y * 0.11 + 0.4);
  return 0.014 * n;
}
/** A point on the map, on the land (and a little over it). */
const onLand = (x: number, y: number, lift = 0) => new Vector3((x / 360 - 0.5) * LAND.w, landHeight(x, y) + lift, (y / 260 - 0.5) * LAND.d);

function landGeometry() {
  const g = new PlaneGeometry(LAND.w, LAND.d, 90, 62);
  g.rotateX(-Math.PI / 2);
  const position = g.attributes.position;
  for (let i = 0; i < position.count; i++) {
    const x = (position.getX(i) / LAND.w + 0.5) * 360;
    const y = (position.getZ(i) / LAND.d + 0.5) * 260;
    position.setY(i, landHeight(x, y));
  }
  return g;
}

/** The whole road, over the land, and how far along it (0 to 1) each place is. */
function roadGeometry() {
  const points: Vector3[] = [];
  for (let k = 0; k < PLACES.length - 1; k++) {
    const a = PLACES[k];
    const b = PLACES[k + 1];
    for (let i = 0; i < 16; i++) {
      // (A gentle S between them: the road's bezier, eased across and held to its ends.)
      const t = i / 16;
      const c = t * t * (3 - 2 * t);
      const bow = Math.sin(t * Math.PI * 2) * 7;
      points.push(onLand(a.x + (b.x - a.x) * t, a.y + (b.y - a.y) * c + bow, 0.004));
    }
  }
  const last = PLACES[PLACES.length - 1];
  points.push(onLand(last.x, last.y, 0.004));
  const curve = new CatmullRomCurve3(points);
  const lengths = curve.getLengths(400);
  const total = lengths[lengths.length - 1];
  const at = PLACES.map((_, k) => lengths[Math.round((k * 16 * 400) / (points.length - 1))] / total);
  return { geometry: new TubeGeometry(curve, 240, 0.0028, 5, false), at };
}

/** The road on past the core to the sealed place (u: 0 at the core, 1 at its end). */
function bossRoadGeometry() {
  const a = PLACES[PLACES.length - 1];
  const points: Vector3[] = [];
  for (let i = 0; i <= 10; i++) {
    const t = i / 10;
    points.push(onLand(a.x + (BEYOND.x - a.x) * t, a.y + (BEYOND.y - a.y) * t + Math.sin(t * Math.PI * 2) * 3, 0.004));
  }
  return new TubeGeometry(new CatmullRomCurve3(points), 40, 0.0032, 5, false);
}

/**
 * The terminal's readouts, as an SVG (its light on nothing: its shader adds the glass, the rest): big enough to read
 * through the pixel look, so few.
 */
function readoutSvg(here: number) {
  const ink = PLACES[here].accent;
  const alert = BEYOND.accent;
  const name = ZONES[here].id.toUpperCase();
  const last = here === PLACES.length - 1;
  const ticks = (n: number, at: (i: number) => string) => Array.from({ length: n }, (_, i) => at(i)).join('');
  // (Its code, rolling on with the place: made up.)
  const code = (0x3a7f + here * 0x1d3).toString(16).toUpperCase();
  // The signal goes as the places do: five bars at the green city, one at the core, its last red once it's failing.
  const lit = 5 - here;
  // The alarm's hatching fills, a mark more each place.
  const hatched = [1, 2, 4, 6, 7][here];
  // The course along the top: the places, passed ones filled, where you are bracketed, the ones ahead hollow, and past the
  // core a red box struck through: sealed.
  const at = (i: number) => 24 + i * 44;
  const node = (i: number) => {
    const x = at(i);
    if (i === 5)
      return `<g stroke="${alert}" stroke-width="2.2" fill="none"><rect x="${x - 6}" y="56" width="12" height="12"/><path d="M${x - 6} 68L${x + 6} 56"/></g>`;
    const d = `M${x} 55l7 7l-7 7l-7 -7z`;
    if (i < here) return `<path d="${d}" fill="${ink}"/>`;
    if (i === here) return `<path d="${d}" fill="${ink}"/><path d="M${x - 11} 52h-3v20h3M${x + 11} 52h3v20h-3" stroke="${ink}" stroke-width="2" fill="none"/>`;
    return `<path d="${d}" fill="none" stroke="${ink}" stroke-width="1.8" stroke-opacity="0.55"/>`;
  };
  const link = (i: number) => {
    const x0 = at(i) + 9;
    const x1 = at(i + 1) - 9;
    if (i === 4) return `<path d="M${x0} 62H${x1}" stroke="${alert}" stroke-width="2" stroke-dasharray="4 3" stroke-opacity="${0.35 + 0.65 * THREAT[here]}"/>`;
    if (i < here) return `<path d="M${x0} 62H${x1}" stroke="${ink}" stroke-width="2.4"/>`;
    return `<path d="M${x0} 62H${x1}" stroke="${ink}" stroke-width="1.8" stroke-opacity="0.45" stroke-dasharray="4 3"/>`;
  };
  // The way-on chip: chevrons and the next place's number (the sealed place's, in red, from the core).
  const chipInk = last ? alert : ink;
  const next = String(here + 2).padStart(2, '0');
  const w = CHIP.x1 - CHIP.x0;
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 360 260" width="1024" height="740">
  <g font-family="ui-monospace, Menlo, monospace" font-weight="700" fill="${ink}">
    <text x="20" y="35" font-size="22">0${here + 1}<tspan fill-opacity="0.55">//</tspan>${name}</text>
    <text x="330" y="247" font-size="15" text-anchor="end" fill-opacity="0.9">${code}</text>
  </g>
  <g stroke="${ink}" fill="none">
    <path d="M12 44H150" stroke-width="2.4"/>
    <path d="${ticks(15, (i) => `M12 ${84 + i * 10}h${i % 5 === 0 ? 9 : 4}`)}" stroke-width="1.8" stroke-opacity="0.8"/>
  </g>
  ${ticks(5, link)}
  ${ticks(6, node)}
  <g>
    ${ticks(5, (i) => `<rect x="${268 + i * 9}" y="${32 - (i + 1) * 4}" width="6" height="${(i + 1) * 4}" fill="${i === lit - 1 && here >= 2 ? alert : ink}" fill-opacity="${i < lit ? 1 : 0.2}"/>`)}
  </g>
  <g fill="${alert}">
    ${ticks(7, (i) => `<path d="M${54 + i * 11} 250l6 -11h5l-6 11z" fill-opacity="${i < hatched ? 1 : 0.2}"/>`)}
  </g>
  <g stroke="${chipInk}" fill="none" stroke-width="3.2">
    <rect x="${CHIP.x0}" y="${CHIP.y0}" width="${w}" height="${CHIP.y1 - CHIP.y0}"/>
    <path d="M${CHIP.x0 + 14} ${CHIP.y0 + 8}l8 8l-8 8M${CHIP.x0 + 28} ${CHIP.y0 + 8}l8 8l-8 8" stroke-width="4"/>
  </g>
  <text x="${CHIP.x1 - 12}" y="${CHIP.y1 - 8}" font-size="25" font-weight="700" font-family="ui-monospace, Menlo, monospace" text-anchor="end" fill="${chipInk}">${next}</text>
</svg>`;
}

function useReadoutTexture(here: number) {
  const texture = useMemo(() => {
    const canvas = document.createElement('canvas');
    canvas.width = 1024;
    canvas.height = 740;
    const t = new CanvasTexture(canvas);
    t.colorSpace = SRGBColorSpace;
    const image = new Image();
    image.onload = () => {
      (canvas.getContext('2d') as CanvasRenderingContext2D).drawImage(image, 0, 0, canvas.width, canvas.height);
      t.needsUpdate = true;
    };
    image.src = `data:image/svg+xml;charset=utf-8,${encodeURIComponent(readoutSvg(here))}`;
    return t;
  }, [here]);
  useEffect(() => () => texture.dispose(), [texture]);
  return texture;
}

/** The hands (if the model's been built: the file's checked for first). */
function Hands({ onAnchor }: { onAnchor: (anchor: Object3D | null) => void }) {
  const { scene } = useGLTF('/models/hands.glb', DRACO_PATH);
  useEffect(() => {
    scene.traverse((o) => {
      const m = (o as Mesh).material as MeshStandardMaterial | undefined;
      if (!m) return;
      (o as Mesh).renderOrder = 20;
      if (m.name === 'HandsEmitter') {
        m.emissiveIntensity = 4;
        m.toneMapped = false;
      }
    });
    onAnchor(scene.getObjectByName('HologramAnchor') ?? null);
  }, [scene, onAnchor]);
  return <primitive object={scene} />;
}

export function HoloMap() {
  const camera = useThree((s) => s.camera);
  const rig = useRef<Group>(null);
  const holder = useRef<Group>(null);
  const panel = useRef<Mesh>(null);
  const land = useRef<Group>(null);
  const [hands, setHands] = useState(false);
  const anchor = useRef<Object3D | null>(null);
  // (One set of readouts for each place: where you are, there.)
  const readouts = [useReadoutTexture(0), useReadoutTexture(1), useReadoutTexture(2), useReadoutTexture(3), useReadoutTexture(4)];
  const parts = useMemo(() => {
    const road = roadGeometry();
    return {
      panelGeometry: new PlaneGeometry(PANEL.w, PANEL.h),
      landGeometry: landGeometry(),
      markerGeometry: new PlaneGeometry(2, 2),
      road,
      panel: panelMaterial(PANEL.w / PANEL.h),
      terrain: terrainMaterial(),
      roadLine: roadMaterial(),
      bossRoad: bossRoadMaterial(),
      bossRoadGeometry: bossRoadGeometry(),
      // (Places passed; here; the next; and the sealed place past the core.)
      passed: PLACES.slice(0, 4).map(() => markerMaterial(MARKER.passed, [0.0085, 0.0085])),
      here: markerMaterial(MARKER.here, [0.017, 0.017]),
      ahead: markerMaterial(MARKER.ahead, [0.024, 0.0115]),
      sealed: markerMaterial(MARKER.sealed, [0.024, 0.0115]),
      numbers: [2, 3, 4, 5].map(numberTexture),
    };
  }, []);
  const passed = useRef<(Mesh | null)[]>([]);
  const hereMark = useRef<Mesh>(null);
  const aheadMark = useRef<Mesh>(null);
  const sealedMark = useRef<Mesh>(null);

  // The rig rides with the camera.
  useEffect(() => {
    const r = rig.current;
    if (!r) return;
    camera.add(r);
    return () => {
      camera.remove(r);
    };
  }, [camera]);
  useEffect(() => {
    fetch('/models/hands.glb', { method: 'HEAD' })
      .then((r) => r.ok && setHands(true))
      .catch(() => {});
  }, []);

  useFrame((state) => {
    // Arrived in a city, its map; otherwise the glance at the start, in the green city.
    const arrived = ride.transition.arrived;
    const m = arrived ? ride.transition.map : ride.preview;
    const here = arrived ? ride.zone : 0;
    const last = here === PLACES.length - 1;
    const next = PLACES[here + 1] ?? (last && arrived ? BEYOND : undefined);
    const r = rig.current;
    if (!r) return;
    r.visible = m > 0.3;
    const keep = ride.mapKeep;
    keep.up = r.visible;
    if (!r.visible) {
      ride.mapGo.shown = ride.mapOn.shown = false;
      Object.assign(keep, { x0: 1, y0: 1, x1: 0, y1: 0 });
      return;
    }
    // The hands come up from below (rotating up about a point at the chest), then the map opens out.
    const raise = smoothstep(0.35, 0.72, m);
    const open = smoothstep(0.68, 1, m);
    const t = state.clock.elapsedTime;
    // (Lowered, they turn down about a point below the chest, out of view: art/build-hands.py's pivot.)
    if (holder.current) {
      holder.current.rotation.x = -0.78 * (1 - raise);
      holder.current.position.set(0, -0.6 + 0.004 * Math.sin(t * 1.3), 0);
    }
    holoShared.uTime.value = t;
    holoShared.uOpen.value = open;
    // How near the sealed place is: it eases to each map's, so the interference is already creeping as the map opens.
    holoShared.uThreat.value += (THREAT[here] - holoShared.uThreat.value) * 0.08;

    // Its phosphor, here; the place's it's pointed at, for the way on.
    const accent = PLACES[here].accent;
    parts.panel.uniforms.uMap.value = readouts[here];
    parts.panel.uniforms.uAccent.value.set(accent);
    parts.terrain.uniforms.uAccent.value.set(accent);
    parts.roadLine.uniforms.uAccent.value.set(accent);
    parts.roadLine.uniforms.uHere.value = parts.road.at[here];
    parts.roadLine.uniforms.uNext.value = parts.road.at[here + 1] ?? parts.road.at[here];
    parts.here.uniforms.uAccent.value.set(accent);
    parts.ahead.uniforms.uAccent.value.set(next?.accent ?? accent);
    parts.ahead.uniforms.uNoSignal.value = parts.numbers[Math.min(here, 3)];
    parts.sealed.uniforms.uAccent.value.set(BEYOND.accent);
    parts.panel.uniforms.uChipInk.value.set(last ? BEYOND.accent : accent);
    // (The way on can be taken once this city's way out is known.)
    // (From the core, where its alarm goes off: components/three/ride.tsx.)
    const onward = arrived && !!next && (last || (ZONES[here + 1] !== undefined && !!course.legs[here].end));
    // (Pointing at the chip or the place itself locks both.)
    const onHover = ride.mapOn.hover || ride.mapGo.hover ? 1 : 0;
    for (const mat of last ? [parts.sealed] : [parts.ahead]) mat.uniforms.uHover.value += (onHover - mat.uniforms.uHover.value) * 0.2;
    const u = parts.panel.uniforms;
    u.uHover.value += (onHover - u.uHover.value) * 0.2;
    u.uChipHover.value += (onHover - u.uChipHover.value) * 0.25;
    for (const [i, material] of parts.passed.entries()) material.uniforms.uAccent.value.set(PLACES[i].accent);

    const p = panel.current;
    const g = land.current;
    if (!p || !g) return;
    p.visible = open > 0.001;
    // Over the projector's emitter, tilted back toward the eye: a white line that opens out, like a tube coming on.
    const a = anchor.current;
    if (a) {
      a.updateWorldMatrix(true, false);
      a.getWorldPosition(p.position);
      r.worldToLocal(p.position);
      p.position.y += PANEL.h / 2 + 0.012;
    } else p.position.set(0, -0.05, -0.62);
    // Fitted to the view (a tall, narrow one most of all): the panel's full size on screen, off the eye's distance to it, and
    // shrunk to fit, the land and markers with it; never bigger than designed. (It was only the land that shrank, by
    // aspect, so the panel itself ran past a phone's edges.)
    const cam = state.camera as PerspectiveCamera;
    view.copy(p.position);
    r.localToWorld(view).applyMatrix4(cam.matrixWorldInverse);
    const reach = Math.max(0.05, -view.z) * Math.tan((cam.fov * Math.PI) / 360);
    const rigScale = r.scale.x;
    const fit = Math.min(1, (2 * FIT.across * reach * cam.aspect) / (PANEL.w * rigScale), (2 * FIT.up * reach) / (PANEL.h * rigScale));
    p.position.y += (PANEL.h * (fit - 1)) / 2;
    // (And in from the edges: the camera's frustum is slid sideways (filmOffset, components/three/journey-camera.tsx), which on a tall view leaves the middle off to the left; so the panel is moved over to the screen's.)
    const half = (PANEL.w * rigScale * fit) / 2 / (reach * cam.aspect);
    const centre = view.x / (reach * cam.aspect) - cam.projectionMatrix.elements[8];
    const room = Math.max(0, 1 - FIT.edge - half);
    p.position.x += ((Math.min(room, Math.max(-room, centre)) - centre) * reach * cam.aspect) / rigScale;
    p.rotation.set(-0.08, 0, 0);
    p.scale.set(Math.max(0.02, smoothstep(0, 0.3, open)) * fit, Math.max(0.012, smoothstep(0.22, 0.75, open)) * fit, 1);
    // Where it is on the screen, a little over, for the land standing proud of it: kept in finer pixels than the world.
    Object.assign(keep, { x0: 1, y0: 1, x1: 0, y1: 0 });
    if (p.visible) {
      p.updateWorldMatrix(true, false);
      for (const [sx, sy] of CORNERS) {
        corner.set((sx * PANEL.w) / 2, (sy * PANEL.h) / 2, 0.05);
        p.localToWorld(corner).project(state.camera);
        keep.x0 = Math.min(keep.x0, corner.x * 0.5 + 0.5);
        keep.x1 = Math.max(keep.x1, corner.x * 0.5 + 0.5);
        keep.y0 = Math.min(keep.y0, corner.y * 0.5 + 0.5);
        keep.y1 = Math.max(keep.y1, corner.y * 0.5 + 0.5);
      }
    }

    // The land on it, a little toward the eye, turning slowly and following the pointer; it twitches with the tears.
    const land01 = smoothstep(0.55, 1, open);
    g.visible = land01 > 0.001;
    g.position.copy(p.position);
    g.position.y -= 0.012 * fit;
    g.position.z += 0.05;
    g.position.x -= 0.02 * fit;
    const slot = Math.floor(t * 7);
    const glitch = Math.sin(slot * 91.7) * 43758.5453;
    if (glitch - Math.floor(glitch) > 0.9) g.position.x += ((glitch * 7.3) % 1) * 0.006;
    g.rotation.set(LAND.tilt, Math.sin(t * 0.3) * 0.2 + state.pointer.x * 0.16, 0);
    g.scale.setScalar((0.6 + 0.4 * land01) * fit);
    // (Its markers keep to the land's scale: their sizes are the eye's.)
    parts.here.uniforms.uSize.value.set(0.017 * fit, 0.017 * fit);
    parts.ahead.uniforms.uSize.value.set(0.024 * fit, 0.0115 * fit);
    // (The sealed place grows with the threat: a speck at the first map, all there at the core.)
    const grow = 0.3 + 0.7 * holoShared.uThreat.value;
    parts.sealed.uniforms.uSize.value.set(0.024 * fit * grow, 0.0115 * fit * grow);
    for (const m of parts.passed) m.uniforms.uSize.value.set(0.0085 * fit, 0.0085 * fit);

    // Its markers, on the land.
    for (const [i, mesh] of passed.current.entries()) if (mesh) mesh.visible = i < here;
    if (hereMark.current) hereMark.current.position.copy(onLand(PLACES[here].x, PLACES[here].y, 0.012));
    const am = aheadMark.current;
    if (am) {
      am.visible = !!next && !last;
      if (next) am.position.copy(onLand(next.x, next.y, 0.03));
    }
    // (Past the core: shown on every map, though only the last can be ridden to.)
    const sm = sealedMark.current;
    if (sm) {
      sm.visible = arrived || here > 0;
      sm.position.copy(onLand(BEYOND.x, BEYOND.y, 0.03));
    }

    // Where the way on is on screen, for the buttons over it: the place itself, and its chip at the panel's foot.
    const onScreen = (target: typeof ride.mapOn, shown: boolean, mark: Object3D | null | undefined, hw: number, hh: number) => {
      target.shown = shown && !!mark;
      if (!target.shown || !mark) return;
      mark.updateWorldMatrix(true, false);
      mark.getWorldPosition(view).applyMatrix4(state.camera.matrixWorldInverse);
      let x0 = Number.POSITIVE_INFINITY;
      let y0 = Number.POSITIVE_INFINITY;
      let x1 = Number.NEGATIVE_INFINITY;
      let y1 = Number.NEGATIVE_INFINITY;
      for (const [sx, sy] of [
        [-1, -1],
        [1, -1],
        [-1, 1],
        [1, 1],
      ]) {
        corner.set(view.x + sx * hw, view.y + sy * hh, view.z).applyMatrix4(state.camera.projectionMatrix);
        const x = (corner.x * 0.5 + 0.5) * state.size.width;
        const y = (-corner.y * 0.5 + 0.5) * state.size.height;
        x0 = Math.min(x0, x);
        x1 = Math.max(x1, x);
        y0 = Math.min(y0, y);
        y1 = Math.max(y1, y);
      }
      // (A finger's width at least, and kept on the screen.)
      const w = Math.max(FIT.button, x1 - x0);
      const h = Math.max(FIT.button, y1 - y0);
      const cx = (x0 + x1) / 2;
      const cy = (y0 + y1) / 2;
      Object.assign(target, {
        x: Math.min(Math.max(0, cx - w / 2), Math.max(0, state.size.width - w)),
        y: Math.min(Math.max(0, cy - h / 2), Math.max(0, state.size.height - h)),
        w,
        h,
      });
    };
    const grown = arrived && open > 0.95;
    onScreen(ride.mapOn, onward && grown, last ? sm : am, last ? 0.028 * fit * grow : 0.028, last ? 0.0155 * fit * grow : 0.0155);
    // The chip: the panel's corners over its share of the drawing.
    const chip = ride.mapGo;
    chip.shown = onward && grown && p.visible;
    if (chip.shown) {
      p.updateWorldMatrix(true, false);
      let x0 = Number.POSITIVE_INFINITY;
      let y0 = Number.POSITIVE_INFINITY;
      let x1 = Number.NEGATIVE_INFINITY;
      let y1 = Number.NEGATIVE_INFINITY;
      for (const [cx, cy] of [
        [CHIP.x0, CHIP.y0],
        [CHIP.x1, CHIP.y0],
        [CHIP.x0, CHIP.y1],
        [CHIP.x1, CHIP.y1],
      ]) {
        corner.set((cx / 360 - 0.5) * PANEL.w, (0.5 - cy / 260) * PANEL.h, 0);
        p.localToWorld(corner).project(state.camera);
        const x = (corner.x * 0.5 + 0.5) * state.size.width;
        const y = (-corner.y * 0.5 + 0.5) * state.size.height;
        x0 = Math.min(x0, x);
        x1 = Math.max(x1, x);
        y0 = Math.min(y0, y);
        y1 = Math.max(y1, y);
      }
      const w = Math.max(FIT.button, x1 - x0);
      const h = Math.max(FIT.button, y1 - y0);
      const cxm = (x0 + x1) / 2;
      const cym = (y0 + y1) / 2;
      Object.assign(chip, {
        x: Math.min(Math.max(0, cxm - w / 2), Math.max(0, state.size.width - w)),
        y: Math.min(Math.max(0, cym - h / 2), Math.max(0, state.size.height - h)),
        w,
        h,
      });
    }
  });

  return (
    // (Shrunk toward the eye, a viewmodel's trick: the same on screen, but in front of the bike's dash, not through it.)
    <group ref={rig} visible={false} scale={0.55}>
      <group ref={holder}>
        {/* (Up a little from where art/build-hands.py holds them, clear of the throttle and higher in the view.) */}
        <group position={[0, 0.66, 0.02]}>
          {hands && (
            <Suspense fallback={null}>
              <Hands
                onAnchor={(a) => {
                  anchor.current = a;
                }}
              />
            </Suspense>
          )}
        </group>
      </group>
      <mesh ref={panel} geometry={parts.panelGeometry} material={parts.panel} renderOrder={21} frustumCulled={false} />
      <group ref={land} visible={false}>
        <mesh geometry={parts.landGeometry} material={parts.terrain} renderOrder={22} frustumCulled={false} />
        <mesh geometry={parts.road.geometry} material={parts.roadLine} renderOrder={23} frustumCulled={false} />
        {parts.passed.map((material, i) => (
          <mesh
            key={PLACES[i].accent}
            ref={(m) => {
              passed.current[i] = m;
            }}
            geometry={parts.markerGeometry}
            material={material}
            position={onLand(PLACES[i].x, PLACES[i].y, 0.01)}
            renderOrder={24}
            frustumCulled={false}
          />
        ))}
        <mesh ref={hereMark} geometry={parts.markerGeometry} material={parts.here} renderOrder={25} frustumCulled={false} />
        <mesh geometry={parts.bossRoadGeometry} material={parts.bossRoad} renderOrder={23} frustumCulled={false} />
        <mesh ref={aheadMark} geometry={parts.markerGeometry} material={parts.ahead} renderOrder={24} frustumCulled={false} />
        <mesh ref={sealedMark} geometry={parts.markerGeometry} material={parts.sealed} renderOrder={24} frustumCulled={false} />
      </group>
    </group>
  );
}
