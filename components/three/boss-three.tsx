'use client';

import { useFrame, useThree } from '@react-three/fiber';
import { useEffect, useRef } from 'react';
import {
  type Camera,
  Group,
  MeshBasicMaterial,
  type Object3D,
  PerspectiveCamera,
  Scene,
  type Texture,
  Vector3,
  type WebGLRenderer,
  WebGLRenderTarget,
} from 'three';
import { type BossView, boss, definePhase, restartPhase, setPhase, showGroup } from '@/lib/boss';
import { bossSound, preloadBossSound } from '@/lib/boss-audio';
import { bossCue } from '@/lib/boss-cue';
import { fight } from '@/lib/boss-fight';
import { limpAt, survivor, THREE, three } from '@/lib/boss-three';
import { isLightDevice } from '@/lib/journey';
import { look } from '@/lib/look';
import { beatAfter, type Circle, RHYTHM, rhythm } from '@/lib/rhythm';
import { ride, startAt } from '@/lib/ride';
import { chooseRamp, nextSplit, ring, thetaGap, thetaOf } from '@/lib/ring';
import { Chunks, Collapse, type FallEvent } from './boss-collapse';
import { type BookOptions, Flipbook, loadSheet } from './boss-fx';
import { bossEnvMap, dress } from './boss-scene';
import { dispose, gltf } from './core-sections';
import { precompile } from './precompile';
import { SpiderEyes } from './spider-eyes';
import { Spider, type SpiderLeg } from './spider-rig';

// Stage three (art/boss/SITE.md "Phase three"; lib/boss-three.ts has its numbers): the collapse, the copy's legs bursting out, the spider on L2 with rhythm circles pinned to his legs (lib/rhythm.ts's `owner`
// and `follow`; hit one and that leg breaks), what's left limping lower and slower till he's down, rammed with the desert's slingshot, then a quiet coast to the ending. A missed circle's leg stabs at you; four of
// those without a break between and it's back to the ruin, under a cut to black. Everything's in the core's frame, inside components/three/boss-scene.tsx's group.

/** The view: tilted up at him while he stands over you; down on him once he's low. */
const SPIDER_VIEW: BossView = { look: 4, fov: 82, pitch: -3 };
/** On a screen taller than it's wide, all of his legs only fit from further back and wider: road.py's range goes to 45 m. */
const SPIDER_VIEW_TALL: BossView = { look: 4, fov: 100, pitch: -3 };
const tall = () => typeof window !== 'undefined' && window.innerWidth < window.innerHeight;
const leadNow = () => (tall() ? 44 : THREE.lead);
const RAM_VIEW: BossView = { look: 2, fov: 78, pitch: 5 };
const COAST_VIEW: BossView = { look: 12, fov: 82, pitch: 3 };
const SOUNDS = [
  'collapse-burst',
  'collapse-distant',
  'leg-snap-1',
  'leg-snap-2',
  'leg-snap-3',
  'ram-impact-1',
  'ram-impact-2',
  'ram-impact-3',
  'spider-steps',
  'wet-scuttle-loop',
  'wet-squelch-steps-loop',
  'arc-strike',
  'arc-crack',
];

const BOOKS: Record<'dust' | 'mist' | 'sparks' | 'arc' | 'bolt' | 'grit' | 'blood', BookOptions> = {
  dust: { url: '/textures/boss/dust-burst.png', count: 90, tint: '#4a4c54', hot: '#9498a2', opacity: 0.85 },
  // (The same dust, lit by the cold light behind it: the mist the falling slabs show black against.)
  mist: { url: '/textures/boss/dust-burst.png', count: 80, tint: '#3a5288', hot: '#b8cdf4', opacity: 0.8 },
  sparks: { url: '/textures/boss/sparks-burst.png', count: 48, additive: true, tint: '#c8320a', hot: '#fff0c8', base: 0.26 },
  arc: { url: '/textures/boss/arc-burst.png', count: 24, additive: true, tint: '#1e3cc8', hot: '#ebf2ff', base: 0.5 },
  bolt: { url: '/textures/boss/arc-strike.png', count: 6, additive: true, tint: '#5a8cff', hot: '#ebf2ff', base: 0 },
  grit: { url: '/textures/boss/debris-fall.png', count: 24, tint: '#0a0b0e', opacity: 0.9, base: 0.5 },
  blood: { url: '/textures/boss/sinew-drips.png', count: 28, tint: '#46060a', hot: '#a01820', opacity: 0.85, base: 0.85 },
};

type Loaded = {
  spider: Spider;
  eyes: SpiderEyes | null;
  collapse: Collapse;
  chunks: Chunks;
  books: Record<keyof typeof BOOKS, Flipbook>;
  group: Group;
  drop: () => void;
};

let game: Loaded | null = null;
let begun: 'none' | 'collapse' | 'three' = 'none';

// --- The DOM over the view: the cut, a flash, the red edge of being hit, what hull's left. ---------------------------------------------------------------------------------------

let coverEl: HTMLDivElement | null = null;
let pipsEl: HTMLDivElement | null = null;
let shownCover = -1;
function ensureCover() {
  if (coverEl || typeof document === 'undefined') return;
  coverEl = document.createElement('div');
  coverEl.setAttribute('aria-hidden', 'true');
  coverEl.style.cssText = 'position:fixed;inset:0;z-index:13;pointer-events:none;display:none;';
  document.body.appendChild(coverEl);
  pipsEl = document.createElement('div');
  pipsEl.setAttribute('aria-hidden', 'true');
  pipsEl.style.cssText = 'position:fixed;left:50%;top:18px;transform:translateX(-50%);z-index:13;pointer-events:none;display:none;gap:7px;';
  for (let i = 0; i < THREE.hullHits; i++) {
    const pip = document.createElement('i');
    pip.style.cssText = 'display:block;width:14px;height:14px;image-rendering:pixelated;';
    pipsEl.appendChild(pip);
  }
  document.body.appendChild(pipsEl);
}

function drawCover(dt: number) {
  three.flash = Math.max(0, three.flash - dt * 2.6);
  three.hurt = Math.max(0, three.hurt - dt * 1.3);
  const key = three.cover + three.flash * 1.3 + three.hurt * 1.7;
  if (coverEl && key !== shownCover) {
    shownCover = key;
    const on = three.cover > 0.002 || three.flash > 0.002 || three.hurt > 0.002;
    coverEl.style.display = on ? 'block' : 'none';
    if (on) {
      const layers = [
        `linear-gradient(rgba(0,0,0,${three.cover.toFixed(3)}),rgba(0,0,0,${three.cover.toFixed(3)}))`,
        `radial-gradient(ellipse at center,rgba(255,235,215,${(three.flash * 0.75).toFixed(3)}),rgba(200,30,30,${(three.flash * 0.5).toFixed(3)}))`,
        `radial-gradient(ellipse at center,rgba(0,0,0,0) 45%,rgba(190,10,20,${(three.hurt * 0.85).toFixed(3)}))`,
      ];
      coverEl.style.background = layers.join(',');
    }
  }
  if (pipsEl) {
    const show = three.stage === 'circles' && boss.phase === 'three';
    pipsEl.style.display = show ? 'flex' : 'none';
    if (show) {
      const left = Math.round(fight.hull * THREE.hullHits);
      for (let i = 0; i < pipsEl.children.length; i++) {
        const pip = pipsEl.children[i] as HTMLElement;
        const lit = i < left;
        // (The fight's hull is amber, red when it's low: components/boss-hud.ts.)
        const colour = lit ? (left <= 1 ? '#ff3a30' : '#ffb24a') : 'rgba(40,14,6,0.7)';
        if (pip.dataset.c !== colour) {
          pip.dataset.c = colour;
          pip.style.background = colour;
          pip.style.boxShadow = '0 0 0 2px #120604';
        }
      }
    }
  }
}

// --- The circles on his legs. ---------------------------------------------------------------------------------------------------------------------------------------------

const onScreen = new Vector3();
const camSpace = new Vector3();
type Pin = { leg: SpiderLeg; x: number; y: number; r: number; seen: boolean; lost: number; forced: boolean };
const pins = new Map<Circle, Pin>();
const pinned = (leg: SpiderLeg) => {
  for (const p of pins.values()) if (p.leg === leg) return true;
  return false;
};
let nextCircle = 0;
/** How many have been lit so far: their numbers, 111 on, 666 from then on. */
let lit = 0;
let lastLeg = -1;

/** A leg's target on the screen: shares of the view, radius in CSS px. */
function measure(leg: SpiderLeg, camera: Camera, into: { x: number; y: number; r: number; seen: boolean }) {
  onScreen.setFromMatrixPosition(leg.target.matrixWorld);
  camSpace.copy(onScreen).applyMatrix4(camera.matrixWorldInverse);
  onScreen.project(camera);
  const fov = (camera as PerspectiveCamera).fov;
  const h = window.innerHeight;
  const metres = (THREE.circleMetres * (h / 2)) / (Math.tan((fov * Math.PI) / 360) * Math.max(1, -camSpace.z));
  into.x = onScreen.x * 0.5 + 0.5;
  into.y = 0.5 - onScreen.y * 0.5;
  into.r = Math.max(metres, THREE.circleMinPx);
  // (Clear of the screen's edges and the bars: anything else couldn't be hit fairly.)
  into.seen = camSpace.z < -2 && Math.abs(onScreen.x) < 0.9 && onScreen.y < 0.92 && onScreen.y > -0.42;
}

const probe = { x: 0, y: 0, r: 0, seen: false };
const keepOn = (p: { x: number; y: number }) => {
  p.x = Math.max(0.08, Math.min(0.92, p.x));
  p.y = Math.max(0.08, Math.min(0.72, p.y));
};

/**
 * Lights a leg: the next that's on screen, not the one just lit, furthest from any other that's up. If none has been for a while (`forced`: a narrow screen, its last legs out of view), any leg, its circle
 * kept to the screen's edge: the fight mustn't wait on what can't be reached.
 */
function lightOne(camera: Camera, forced: boolean) {
  const { spider } = game as Loaded;
  let best: SpiderLeg | null = null;
  let score = -1;
  for (const leg of spider.legs) {
    if (!leg.alive || pinned(leg) || leg.stab) continue;
    measure(leg, camera, probe);
    if (!probe.seen && !forced) continue;
    let s = Math.random() + (leg.index === lastLeg ? -0.6 : 0);
    for (const p of pins.values()) s += Math.min(1, Math.hypot(p.x - probe.x, p.y - probe.y) * 2);
    if (s > score) {
      score = s;
      best = leg;
    }
  }
  if (!best) return false;
  lastLeg = best.index;
  const pin: Pin = { leg: best, x: 0, y: 0, r: 40, seen: true, lost: 0, forced };
  measure(best, camera, pin);
  if (forced) keepOn(pin);
  const at = beatAfter(rhythm.clock + RHYTHM.approach + 0.1);
  const n = Math.min(lit, 5);
  lit++;
  const circle: Circle = { point: n, x: pin.x, y: pin.y, at, number: (n + 1) * 111, follow: () => pin };
  pins.set(circle, pin);
  rhythm.circles.push(circle);
  // (The first ever: it waits there for the click, as in the hive.)
  if (!rhythm.taught) rhythm.teaching = true;
  return true;
}

function landed(c: Circle, kind: 'perfect' | 'good' | 'miss') {
  const pin = pins.get(c);
  pins.delete(c);
  if (!pin || !game) return;
  if (kind === 'miss') missed(pin.leg);
  else hitLeg(pin.leg, kind === 'perfect');
}

// --- What a hit and a miss do. ----------------------------------------------------------------------------------------------------------------------------------------------

const here = new Vector3();

function hitLeg(leg: SpiderLeg, clean: boolean) {
  const { spider, books } = game as Loaded;
  spider.breakLeg(leg);
  three.legs = spider.alive;
  fight.hull = Math.min(1, fight.hull + THREE.hullBack / THREE.hullHits);
  here.setFromMatrixPosition(leg.target.matrixWorld);
  (game as Loaded).group.worldToLocal(here);
  books.blood.spawn(here.x, here.y, here.z, 7, { fps: 18, frames: 48 });
  books.sparks.spawn(here.x, here.y, here.z, clean ? 12 : 8, { fps: 30, frames: 40, shade: 0.9 });
  books.dust.spawn(here.x, here.y, here.z, 6, { fps: 30, frames: 48, shade: 0.6 });
  bossSound(`leg-snap-${1 + (leg.index % 3)}`, { level: 0.9 });
  three.flash = Math.max(three.flash, clean ? 0.32 : 0.2);
  ride.drive.land = Math.max(ride.drive.land, 0.5);
  nextCircle = rhythm.clock + THREE.afterBreak;
  if (!three.legs) toRam();
}

function missed(leg: SpiderLeg) {
  const { spider, books } = game as Loaded;
  nextCircle = rhythm.clock + THREE.afterMiss;
  const me = boss.me;
  if (!me) return;
  const rr = riderRadius();
  // Ahead of the bike, on its lane: the stab comes down where it'll be in a moment, in plain sight.
  const speed = ride.drive.speed;
  const th = me.theta + (8 + speed * 0.34) / rr;
  spider.stabAt(leg, th, rr - survivor().r, () => {
    fight.hull = Math.max(0, fight.hull - 1 / THREE.hullHits);
    three.hurt = 1;
    ride.drive.land = 1;
    ride.drive.speed *= 0.55;
    spider.footPlace(leg, here);
    books.sparks.spawn(here.x, here.y, here.z, 12, { fps: 30, frames: 40 });
    books.dust.spawn(here.x, here.y, here.z, 12, { fps: 30, frames: 40, shade: 0.7 });
    bossSound('ram-impact-1', { level: 0.7 });
    if (fight.hull <= 0.001) lose();
  });
}

/** Lost: to black, back to the ruin, him whole again, and out of the black. */
let losing = false;
function lose() {
  if (losing) return;
  losing = true;
  clearCircles();
}

function clearCircles() {
  pins.clear();
  rhythm.circles.length = 0;
  rhythm.teaching = false;
}

// --- Into the ram. ------------------------------------------------------------------------------------------------------------------------------------------------------

let flingLeft = 0;
let flingV = 0;
let ramCool = 0;
let coasting = 0;

function toRam() {
  three.stage = 'ram';
  three.rams = 0;
  stopRhythm();
  ride.featureOverride = 'slingshot';
  boss.look = RAM_VIEW;
  boss.lookRate = 1.2;
  stopScuttle();
  bossCue('RAM');
}

function stopRhythm() {
  clearCircles();
  rhythm.owner = null;
  rhythm.active = false;
  ride.boostPress = null;
}

let stopLoop: (() => void) | null = null;
function stopScuttle() {
  stopLoop?.();
  stopLoop = null;
}

function ramHit() {
  const { spider, books } = game as Loaded;
  const d = ride.drive;
  three.rams++;
  const last = three.rams >= THREE.rams;
  const hard = Math.min(1, d.launch + 0.3);
  d.speed = Math.min(d.speed, THREE.ramSpeedAfter);
  d.launch = 0;
  d.release = 0;
  d.pull = 0;
  d.land = 1;
  // (Everything stops for a moment: it's heavy.)
  rhythm.slow = 0.06;
  // On, by friction: v0 squared over 2a is the distance.
  flingLeft = THREE.ramFling;
  flingV = Math.sqrt(2 * 9.6 * THREE.ramFling);
  spider.hopV = 7 + 3.5 * hard;
  spider.hop = 0.01;
  spider.tumbleV.set((Math.random() - 0.5) * 3.4, 0, -2.2 - 1.6 * hard);
  spider.shake = 1;
  spider.heightV += 6;
  three.flash = Math.max(three.flash, 0.45);
  here.copy(spider.body.position);
  books.sparks.spawn(here.x, here.y, here.z, 14, { fps: 30, frames: 40 });
  books.dust.spawn(here.x, here.y - 1, here.z, 14, { fps: 30, frames: 48, shade: 0.8 });
  books.blood.spawn(here.x, here.y + 1, here.z, 6, { fps: 18, frames: 48 });
  bossSound(`ram-impact-${1 + (three.rams % 3)}`, { level: 1 });
  ramCool = 0.5;
  if (last) {
    // The last: he goes over the inside rail, and on down.
    three.stage = 'coast';
    coasting = 0;
    spider.hopV = 13;
    spider.tumbleV.set(-3.5, 0, -3);
    ride.featureOverride = 'start';
    boss.look = COAST_VIEW;
    boss.lookRate = 0.8;
    bossSound('collapse-distant', { level: 0.5 });
  }
}

function updateRam(step: number) {
  const { spider } = game as Loaded;
  const d = ride.drive;
  const me = boss.me;
  if (!me) return;
  const rr = riderRadius();
  const { r: R } = survivor();
  // He crawls on what he's got, and drags to your lane.
  spider.acrossGoal = rr - R;
  let speed = THREE.pace * limpAt(0).share;
  if (flingLeft > 0) {
    speed = flingV;
    flingV = Math.max(0, flingV - 9.6 * step);
    if (flingV <= 0) flingLeft = 0;
  }
  ramCool = Math.max(0, ramCool - step);
  const gap = thetaGap(me.theta, spider.th) * rr;
  boss.cruise = gap > 60 ? 30 : THREE.ramCruise;
  // Contact: at this speed, a ram; otherwise he's just in the way.
  if (gap < THREE.ramReach && gap > -2 && ramCool <= 0) {
    if (d.launch >= THREE.ramLaunch || d.speed > 34) ramHit();
    else {
      d.speed = Math.min(d.speed, speed + 1.5);
      if (gap < THREE.ramReach - 1) spider.th += (THREE.ramReach - 1 - gap) / R;
    }
  }
  spider.walk(step, speed, null);
  landedDust(spider);
  placeFoe(spider.th, speed);
}

function landedDust(spider: Spider) {
  if (!spider.landed) return;
  spider.landed = 0;
  const { books } = game as Loaded;
  const p = spider.body.position;
  books.dust.spawn(p.x, p.y - 2, p.z, 16, { fps: 30, frames: 48, shade: 0.8 });
  bossSound('ram-impact-2', { level: 0.5 });
  ride.drive.land = Math.max(ride.drive.land, 0.5);
}

/** The last ram's away: he goes over the side, on down, and it goes quiet. The ending's own coast takes it round to the wreck (components/three/boss-ending.tsx). */
function updateCoast(dt: number, step: number) {
  const { spider } = game as Loaded;
  coasting += dt;
  let speed = 0;
  if (flingLeft > 0) {
    speed = flingV;
    flingV = Math.max(0, flingV - 9.6 * step);
    if (flingV <= 0) flingLeft = 0;
  }
  // Over the inside rail, the deck's edge 11.8 off centre, and down: nothing under him there but the pit.
  spider.acrossGoal = -60;
  spider.across -= 7 * step;
  if (spider.across < -12) spider.falling = true;
  spider.walk(step, speed, null);
  boss.cruise = Math.max(THREE.coastCruise, ride.drive.speed - 4 * dt);
  if (coasting >= THREE.coastSeconds) setPhase('ending');
}

// --- The collapse's noise. ---------------------------------------------------------------------------------------------------------------------------------------------------

let soundAt = 0;
let boltAt = 0;
function onFall(e: FallEvent) {
  if (!game) return;
  const { books, chunks } = game;
  const cos = Math.cos(e.th);
  const sin = Math.sin(e.th);
  if (e.kind === 'deck') {
    if (!e.big) {
      if (Math.random() < 0.3) chunks.spawn(e.x, e.y, e.z, e.th, 0.5 + Math.random() * 0.4);
      return;
    }
    for (let i = 0; i < (isLightDevice() ? 2 : 4); i++) chunks.spawn(e.x, e.y - 1, e.z, e.th, 0.7 + Math.random() * 0.7);
    // The mist it leaves, a curtain just out from it and bigger than it; dust from the break; hot where the steel's torn; arcs where the power's gone.
    const out = (e.level === 3 ? 10 : -10) + (Math.random() - 0.5) * 8;
    books.mist.spawn(e.x + cos * out, e.y - 34, e.z - sin * out, 62 + Math.random() * 22, { fps: 18, spin: Math.random() * 6 });
    books.dust.spawn(e.x + (Math.random() - 0.5) * 12 * cos, e.y - 4 - Math.random() * 4, e.z - (Math.random() - 0.5) * 12 * sin, 24 + Math.random() * 14, {
      spin: Math.random() * 6,
    });
    books.sparks.spawn(e.x, e.y, e.z, 26 + Math.random() * 14, { fps: 30, frames: 40, spin: Math.random() * 1.2 - 0.6 });
    if (Math.random() < 0.5)
      books.arc.spawn(e.x + cos * out * 0.5, e.y - 1, e.z - sin * out * 0.5, 22 + Math.random() * 14, { fps: 24, frames: 24, spin: Math.random() * 6 });
    if (Math.random() < 0.35) books.grit.spawn(e.x, e.y - 8, e.z, 30, { fps: 24, frames: 48 });
    // How loud by how near the rider it's come down.
    const me = boss.me;
    const gap = me ? Math.abs(thetaGap(me.theta, e.th)) : 3;
    const now = performance.now();
    if (now - soundAt > 900) {
      soundAt = now;
      const near = gap < 0.5;
      bossSound(near ? 'collapse-burst' : 'collapse-distant', { level: near ? 0.8 : 0.55 + 0.3 * (1 - gap / Math.PI) });
    }
    if (gap < 0.45) ride.drive.land = Math.max(ride.drive.land, 0.45 * (1 - gap / 0.45));
    rumble = Math.max(rumble, 0.8 - 0.8 * Math.min(1, gap / 1.2));
    // Now and then a bolt comes down with it, as the concept has: the dome's own power going to ground.
    if (now > boltAt && gap < 1.4) {
      boltAt = now + 1400 + Math.random() * 1800;
      strike(e.th);
    }
  } else if (e.kind === 'ramp') {
    chunks.spawn(e.x, e.y, e.z, e.th, 0.9 + Math.random() * 0.3);
    books.dust.spawn(e.x, e.y - 3, e.z, 28, {});
  } else books.dust.spawn(e.x, ring.data.z_L1 - 38, e.z, 36, { fps: 20 });
}

/** A bolt down from the dome, out past the ring, at theta `th`. */
function strike(th: number) {
  if (!game) return;
  const r = 205 + Math.random() * 30;
  const size = 130 + Math.random() * 50;
  const x = ring.cx + r * Math.cos(th);
  const z = -(ring.cy + r * Math.sin(th));
  game.books.bolt.spawn(x, ring.data.z_L1 + 8, z, size, { fps: 30, frames: 40, spin: (Math.random() - 0.5) * 0.3 });
  bossSound('arc-crack', { level: 0.45 });
  three.flash = Math.max(three.flash, 0.1);
}
let rumble = 0;

// --- Each frame, by stage. --------------------------------------------------------------------------------------------------------------------------------------------------

/** On L1 or L3 as it starts: forced on to the next ramp to L2, the fall behind them. */
let forced = '';
function forceToSurvivor(u: number) {
  const me = boss.me;
  if (!me || me.level === 2 || forced) return;
  const arc = ring.arcs.get(me.arc);
  if (!arc || arc.kind !== 'lane') return;
  const next = nextSplit(u);
  if (!next?.show) return;
  for (const o of next.split.options) {
    if (ring.arcs.get(o.to)?.level === 2 && chooseRamp(o.ramp, u)) {
      forced = o.ramp;
      return;
    }
  }
}

/** Where he is, for whoever else reads boss.foe: L2's inner lane's s at his theta. */
function placeFoe(th: number, speed: number) {
  const lane = ring.arcs.get('L2.in');
  boss.foe.arc = 'L2.in';
  boss.foe.s = lane ? (((th % (2 * Math.PI)) + 2 * Math.PI) % (2 * Math.PI)) * lane.r : 0;
  boss.foe.speed = speed;
}

const riderAt = new Vector3();
/** The radius the rider's going round at: the lane's; on a ramp, which has none, near enough L2's. */
const riderRadius = () => {
  const arc = boss.me && ring.arcs.get(boss.me.arc);
  return arc?.r || survivor().r;
};

function beginCollapse() {
  const g = game as Loaded;
  const me = boss.me;
  if (!me) return false;
  begun = 'collapse';
  three.stage = 'copy';
  three.legs = 8;
  fight.hull = 1;
  three.cover = 0;
  three.flash = 0;
  forced = '';
  showGroup('Ruin', true);
  g.collapse.start(me.theta);
  g.spider.root.visible = true;
  g.spider.body.visible = true;
  // Where the copy's got to, if that's on this level and ahead; otherwise a way on down the rider's lane.
  const { r } = survivor();
  const foeArc = ring.arcs.get(boss.foe.arc);
  const foeTh = foeArc ? thetaOf(foeArc, boss.foe.s) : me.theta;
  const near = foeArc?.level === 2 && thetaGap(me.theta, foeTh) * r > 12 && thetaGap(me.theta, foeTh) * r < 90;
  const lane = near && foeArc ? foeArc.r - r : me.level === 2 ? riderRadius() - r : -5.9;
  g.spider.reset(near ? foeTh : me.theta + 30 / r, lane);
  for (const leg of g.spider.legs) leg.grow = 0;
  g.spider.burst(0, limpAt(8).height);
  g.spider.pose(0);
  boss.look = COLLAPSE_SHOTS[0][1];
  return true;
}

/** Where the camera's put as it falls: down the road at the copy; up at him as his legs come; right, overhead, as the fall passes over the rider; on ahead as it runs away from them; out across the pit as it meets. */
const COLLAPSE_SHOTS: [number, BossView, number][] = [
  [0, { look: 7, fov: 80, pitch: -1 }, 2.4],
  [3, { look: 5, fov: 84, pitch: -9 }, 3],
  [7.4, { look: -42, fov: 90, pitch: -20 }, 1.4],
  [11, { look: -6, fov: 88, pitch: -10 }, 1.1],
  [14.5, { look: 26, fov: 84, pitch: -3 }, 0.8],
];

function shotAt(t: number) {
  let at = COLLAPSE_SHOTS[0];
  for (const row of COLLAPSE_SHOTS) if (t >= row[0]) at = row;
  boss.look = at[1];
  boss.lookRate = at[2];
}

function updateCollapse(dt: number, u: number) {
  const g = game as Loaded;
  const me = boss.me;
  // (No pulling up under it.)
  ride.drive.cruise = true;
  // (Still on the level that's falling, at the ring's own speed: at most 16 s to its ramp.)
  boss.cruise = !me || me.level === 2 ? THREE.collapseCruise : 44;
  shotAt(g.collapse.t);
  forceToSurvivor(u);
  g.collapse.update(dt, me, onFall);
  rumble = Math.max(0, rumble - dt * 0.5);
  ride.drive.rattle = Math.max(ride.drive.rattle, rumble);
  const t = g.collapse.t;
  const { spider } = g;
  const limp = limpAt(8);
  // (Going round at the rider's pace, whatever the lane's radius, drawing out to his lead.)
  const { r: R } = survivor();
  const rr = riderRadius();
  const gap = me ? thetaGap(me.theta, spider.th) * rr : THREE.lead;
  const lead = three.stage === 'copy' ? 19 : THREE.lead + 2;
  const speed = (ride.drive.speed * R) / rr + (lead - gap) * 0.5;
  if (three.stage === 'copy') {
    spider.time += dt;
    spider.th += (speed * dt) / R;
    spider.burst(0, limp.height);
    spider.pose(dt);
    if (t >= THREE.revealAt) {
      three.stage = 'burst';
      burstT = 0;
      three.flash = 1;
      ride.drive.land = 1;
      rumble = 1;
      bossSound('arc-strike', { level: 0.8 });
      bossSound('leg-snap-1', { level: 1 });
      bossSound('collapse-burst', { level: 0.7 });
      stopLoop = bossSound('wet-scuttle-loop', { loop: true, level: 0.5 });
      const p = spider.body.position;
      g.books.blood.spawn(p.x, p.y + 2, p.z, 14, { fps: 18, frames: 48 });
      g.books.dust.spawn(p.x, p.y - 1, p.z, 22, { fps: 30, frames: 48, shade: 0.6 });
      g.books.sparks.spawn(p.x, p.y, p.z, 20, { fps: 30, frames: 40 });
    }
  } else if (three.stage === 'burst') {
    burstT += dt / THREE.revealSeconds;
    spider.burst(burstT, limp.height);
    spider.acrossGoal = 0;
    spider.walk(dt, speed, riderPos());
    if (burstT >= 1) {
      three.stage = 'circles';
      for (const l of spider.legs) {
        l.grow = 1;
        l.open = 1;
      }
    }
  } else {
    swayAndWalk(dt, speed);
  }
  placeFoe(spider.th, speed);
  // Done: the fall's met ahead, the rider's on L2, the last of it down.
  if (me?.level === 2 && t > THREE.collapseSeconds && (g.collapse.left === 0 || t > THREE.collapseSeconds + 5)) setPhase('three');
}
let burstT = 0;

function riderPos() {
  return riderAt.setFromMatrixPosition(cameraWorld);
}
let cameraWorld = new Group().matrixWorld;

function swayAndWalk(dt: number, speed: number) {
  const { spider } = game as Loaded;
  spider.acrossGoal = 2.5 * Math.sin(spider.time * 0.31) + 1.2 * Math.sin(spider.time * 0.83);
  spider.walk(dt, speed, riderPos());
}

/** The air of stage three: bits still coming down round the ring ahead, now and then a bolt. */
let airAt = 0;
function updateAir(dt: number) {
  const me = boss.me;
  if (!me || !game) return;
  airAt -= dt;
  if (airAt > 0) return;
  airAt = 0.5 + Math.random() * 0.8;
  const ahead = me.theta + 0.1 + Math.random() * 0.9;
  const r = survivor().r + (Math.random() < 0.5 ? -1 : 1) * (18 + Math.random() * 40);
  const y = survivor().z + 6 + Math.random() * 50;
  game.books.grit.spawn(ring.cx + r * Math.cos(ahead), y, -(ring.cy + r * Math.sin(ahead)), 22 + Math.random() * 26, { fps: 24, frames: 62 });
  if (Math.random() < 0.09) strike(me.theta + 0.1 + Math.random() * 1.1);
}

function beginThree(why: string) {
  const g = game as Loaded;
  const me = boss.me;
  if (!me) return false;
  begun = 'three';
  rhythm.look = null;
  g.collapse.running = false;
  g.collapse.restore();
  g.chunks.group.visible = true;
  if (why !== 'advance') {
    g.spider.reset(me.theta + 40 / survivor().r);
    three.cover = why === 'restart' ? 1 : 0;
    fight.hull = 1;
    three.legs = 8;
    if (!stopLoop) stopLoop = bossSound('wet-scuttle-loop', { loop: true, level: 0.5 });
  }
  three.stage = 'circles';
  three.rams = 0;
  g.spider.root.visible = true;
  g.spider.body.visible = true;
  lit = 0;
  lastLeg = -1;
  losing = false;
  pins.clear();
  rhythm.owner = landed;
  rhythm.circles.length = 0;
  rhythm.active = true;
  rhythm.teaching = false;
  rhythm.landed = 0;
  nextCircle = rhythm.clock + (why === 'advance' ? 0.6 : 1.4);
  ride.featureOverride = 'heartbeat';
  boss.look = SPIDER_VIEW;
  boss.lookRate = 1.4;
  bossCue('BREAK');
  return true;
}

function updateCircles(dt: number, step: number) {
  const g = game as Loaded;
  const me = boss.me;
  const { spider } = g;
  if (!me) return;
  // (Riding on: there's no pulling up in this. A press that tried has stopped the rhythm, too: back it comes.)
  ride.drive.cruise = true;
  if (!rhythm.active) {
    rhythm.active = true;
    pins.clear();
  }
  const legs = spider.alive;
  const limp = limpAt(legs);
  const speed = THREE.pace * limp.share;
  const rr = riderRadius();
  const gap = thetaGap(me.theta, spider.th) * rr;
  boss.look = tall() ? SPIDER_VIEW_TALL : SPIDER_VIEW;
  boss.cruise = Math.max(THREE.cruiseMin, Math.min(THREE.cruiseMax, speed + (gap - leadNow()) * THREE.leadGain));
  swayAndWalk(step, speed);
  placeFoe(spider.th, speed);
  if (losing) {
    three.cover = Math.min(1, three.cover + dt / 0.35);
    if (three.cover >= 1) {
      losing = false;
      restartPhase();
    }
    return;
  }
  if (three.cover > 0) three.cover = Math.max(0, three.cover - dt / 0.7);
}

function updateCirclesLate(camera: Camera, dt: number) {
  if (three.stage !== 'circles' || boss.phase !== 'three' || losing || three.cover > 0.2) return;
  // The ones up follow their legs; one that's left the screen goes out, fairly: no harm done.
  for (const [c, pin] of pins) {
    measure(pin.leg, camera, pin);
    if (pin.forced) keepOn(pin);
    pin.leg.lit = 1;
    if (pin.seen || pin.forced) pin.lost = 0;
    else pin.lost += dt;
    if (pin.lost > 0.25 || !pin.leg.alive) {
      pins.delete(c);
      rhythm.circles.splice(rhythm.circles.indexOf(c), 1);
      rhythm.teaching = false;
    }
  }
  // One at a time, two once there's few left.
  const legs = (game as Loaded).spider.alive;
  const most = legs <= 3 ? 2 : 1;
  if (pins.size < most && rhythm.clock >= nextCircle && !rhythm.teaching) {
    if (lightOne(camera, rhythm.clock > nextCircle + 2.5)) nextCircle = rhythm.clock + 0.9 + Math.random() * 0.8;
  }
}

// --- The phases. -------------------------------------------------------------------------------------------------------------------------------------------------------------

let pendingWhy: string | null = null;

definePhase('collapse', 'three', {
  enter(why) {
    // (A finger on the view's for the circles and the ram's draw: the browser's not to take it for a pan and cancel it.)
    document.documentElement.style.touchAction = 'none';
    begun = 'none';
    pendingWhy = why;
    boss.cruise = THREE.collapseCruise;
  },
  update(dt, u) {
    if (!game) return;
    if (begun !== 'collapse' && !beginCollapse()) return;
    updateCollapse(dt, u);
  },
  exit(to) {
    game?.collapse.restore();
    rumble = 0;
    if (to !== 'three') {
      three.stage = 'idle';
      rhythm.look = null;
      document.documentElement.style.touchAction = '';
      stopScuttle();
    }
  },
});

definePhase('three', 'three', {
  enter(why) {
    document.documentElement.style.touchAction = 'none';
    begun = 'none';
    pendingWhy = why;
    boss.cruise = THREE.pace;
    boss.look = SPIDER_VIEW;
    boss.lookRate = 1.4;
  },
  update(dt) {
    if (!game) return;
    if (begun !== 'three' && !beginThree(pendingWhy ?? 'start')) return;
    const step = dt * rhythm.slow;
    updateAir(dt);
    if (three.stage === 'circles') updateCircles(dt, step);
    else if (three.stage === 'ram') updateRam(step);
    else if (three.stage === 'coast') updateCoast(dt, step);
    ride.drive.cruise = true;
  },
  exit(to) {
    stopRhythm();
    stopScuttle();
    if (to !== 'three') {
      three.stage = 'idle';
      document.documentElement.style.touchAction = '';
    }
    flingLeft = 0;
  },
});

// --- Loading. -----------------------------------------------------------------------------------------------------------------------------------------------------------------

const urlOf = (name: string) => `/models/boss/${name}${isLightDevice() && name !== 'spider_stump' ? '.lite' : ''}.glb`;

async function loadAll(gl: WebGLRenderer, camera: Camera, world: Scene, parent: Group): Promise<Loaded> {
  const names = ['spider_body', 'spider_leg_front', 'spider_leg_mid_a', 'spider_leg_mid_b', 'spider_leg_back', 'spider_stump', 'collapse_chunks'];
  const [body, front, midA, midB, back, stump, chunksScene] = await Promise.all(names.map((n) => gltf().loadAsync(urlOf(n))));
  const env = bossEnvMap(gl);
  for (const s of [body, front, midA, midB, back, stump, chunksScene]) dress(s.scene, env);
  // (Each sheet once: two books can share one.)
  const urls = [...new Set(Object.values(BOOKS).map((b) => b.url))];
  const loadedSheets = new Map(await Promise.all(urls.map(async (u) => [u, await loadSheet(u)] as const)));
  const sheets = Object.values(BOOKS).map((b) => loadedSheets.get(b.url) as Texture);
  const keys = Object.keys(BOOKS) as (keyof typeof BOOKS)[];
  const books = Object.fromEntries(keys.map((k, i) => [k, new Flipbook(sheets[i], BOOKS[k])])) as Loaded['books'];
  const spider = new Spider({
    body: body.scene,
    legs: { spider_leg_front: front.scene, spider_leg_mid_a: midA.scene, spider_leg_mid_b: midB.scene, spider_leg_back: back.scene },
    stump: stump.scene,
  });
  // A foot coming down: a puff, if it's not lost in the dark.
  spider.onStep = (_leg, x, y, z) => {
    books.dust.spawn(x, y - 0.5, z, 5 + Math.random() * 3, { fps: 36, frames: 44, shade: 0.55 });
  };
  const chunks = new Chunks(chunksScene.scene, isLightDevice() ? 18 : 44);
  const collapse = new Collapse();
  const group = new Group();
  group.add(spider.root, chunks.group);
  for (const k of keys) group.add(books[k].mesh);
  spider.root.visible = false;
  // Ready to be seen: compiled and every buffer up, one draw into a target that's thrown away.
  await precompile(gl, group, camera, world).catch(() => {});
  await new Promise((go) => requestAnimationFrame(go));
  const target = new WebGLRenderTarget(1, 1);
  const before = gl.getRenderTarget();
  const was = spider.root.visible;
  const warm = new Scene();
  // (A plain material: its programs are compiled above, for the world's lights; this is only for the buffers.)
  const plain = new MeshBasicMaterial();
  warm.overrideMaterial = plain;
  const flatCamera = new PerspectiveCamera();
  for (const t of loadedSheets.values()) gl.initTexture(t);
  warm.add(group);
  spider.root.visible = true;
  const culled: Object3D[] = [];
  group.traverse((o) => {
    if (o.frustumCulled) culled.push(o);
    o.frustumCulled = false;
  });
  gl.setRenderTarget(target);
  gl.render(warm, flatCamera);
  gl.setRenderTarget(before);
  for (const o of culled) o.frustumCulled = true;
  spider.root.visible = was;
  plain.dispose();
  target.dispose();
  warm.remove(group);
  parent.add(group);
  for (const s of SOUNDS) preloadBossSound(s);
  let eyes: SpiderEyes | null = null;
  try {
    eyes = new SpiderEyes(spider);
    await eyes.load();
  } catch (e) {
    console.warn('The eyes could not get a canvas of their own', e);
    eyes?.dispose();
    eyes = null;
  }
  return {
    spider,
    eyes,
    collapse,
    chunks,
    books,
    group,
    drop() {
      group.removeFromParent();
      eyes?.dispose();
      for (const k of keys) books[k].dispose();
      for (const t of loadedSheets.values()) t.dispose();
      dispose(group);
    },
  };
}

export function BossThree() {
  const gl = useThree((s) => s.gl);
  const camera = useThree((s) => s.camera);
  const world = useThree((s) => s.scene);
  const holder = useRef<Group>(null);
  const loading = useRef(false);

  // The ram's slingshot, drawn back from anywhere on the view as well as from the rocket (components/ride-button.tsx has that): it's spammed, on a screen that may have the rocket half off its edge.
  useEffect(() => {
    let from: number | null = null;
    const down = (e: PointerEvent) => {
      if (three.stage === 'ram' && boss.phase === 'three' && !(e.target as HTMLElement).closest?.('button[aria-label="Boost"]')) from = e.clientY;
    };
    const move = (e: PointerEvent) => {
      if (from !== null) ride.drive.pull = Math.min(1, Math.max(0, (e.clientY - from) / Math.max(80, window.innerHeight * 0.16)));
    };
    const up = () => {
      if (from === null) return;
      from = null;
      if (ride.drive.pull > 0.12) ride.drive.release = ride.drive.pull;
      ride.drive.pull = 0;
    };
    window.addEventListener('pointerdown', down, { capture: true, passive: true });
    window.addEventListener('pointermove', move, { capture: true, passive: true });
    window.addEventListener('pointerup', up, { capture: true, passive: true });
    window.addEventListener('pointercancel', up, { capture: true, passive: true });
    return () => {
      window.removeEventListener('pointerdown', down, { capture: true });
      window.removeEventListener('pointermove', move, { capture: true });
      window.removeEventListener('pointerup', up, { capture: true });
      window.removeEventListener('pointercancel', up, { capture: true });
    };
  }, []);

  useEffect(() => {
    ensureCover();
    return () => {
      game?.drop();
      game = null;
      begun = 'none';
      coverEl?.remove();
      pipsEl?.remove();
      coverEl = null;
      pipsEl = null;
      shownCover = -1;
    };
  }, []);

  useFrame((_, delta) => {
    const phase = boss.phase;
    const wanted = phase === 'two' || phase === 'collapse' || phase === 'three' || (!phase && (startAt?.boss === 'collapse' || startAt?.boss === 'three'));
    if (wanted && !game && !loading.current && holder.current && ring.ready) {
      loading.current = true;
      const into = holder.current;
      loadAll(gl, camera, world, into)
        .then((g) => {
          game = g;
          loading.current = false;
        })
        .catch((e) => {
          loading.current = false;
          console.warn("The spider didn't load", e);
        });
    }
    if (!wanted && game) {
      game.drop();
      game = null;
    }
    const g = game;
    const dt = Math.min(delta, 1 / 20);
    drawCover(dt);
    if (!g) return;
    // (Spread out, ahead of when it's needed.)
    if (phase === 'two') g.collapse.scanSome();
    // (Him only in his phases; through the ending, only while what's falling's in sight.)
    const shown = phase === 'collapse' || phase === 'three';
    g.spider.root.visible = shown && begun !== 'none';
    for (const b of Object.values(g.books)) b.update(dt, look.haze);
    g.chunks.update(dt);
    if (process.env.NODE_ENV === 'development')
      (window as unknown as { __three?: unknown }).__three = { three, spider: g.spider, pins, rhythm, collapse: g.collapse, eyes: g.eyes, THREE };
  });

  // After the composer's drawn: the circles from where the legs really are, then the eyes, on their own canvas.
  useFrame((_, delta) => {
    const g = game;
    if (!g) return;
    camera.updateMatrixWorld();
    cameraWorld = camera.matrixWorld;
    updateCirclesLate(camera, delta);
    g.eyes?.render(camera, g.spider.root.visible && (boss.phase === 'three' || boss.phase === 'collapse'));
  }, 2);

  return <group ref={holder} />;
}
