import { Color, Vector3 } from 'three';
import { boss } from './boss';
import { course, fogAt } from './course';
import { portal } from './portal';
import { ride } from './ride';
import { SECTION_TABLE, sections, spiralAir, stairAir } from './sections';

// Each city's light: its sky, sun, haze, the grade's tones and the fill from its sky and ground (lib/course.ts ZONES).
// Riding from the green city's night into the chrome city, the night gives way to its sunset; from each city on to the
// next, its light gives way to the next's, over the way out (components/three/ride.tsx ride.transition.t). The sky
// (components/three/sky.tsx), the grade (components/three/effects.tsx) and the fill light (components/three/biome.tsx)
// all read the blend from here.

type Look = {
  top: Color;
  horizon: Color;
  glow: Color;
  cloudLit: Color;
  cloudShade: Color;
  haze: Color;
  light: Color;
  lightIntensity: number;
  /** Where its sun is, in its city's frame (three's axes: x along the road in, y up, z to its right). */
  sun: Vector3;
  fogNear: number;
  fogFar: number;
  /** How much of the sky's cloud shows (1 all of it). */
  clouds: number;
  tone: { shadow: Vector3; mid: Vector3; highlight: Vector3 };
  saturation: number;
  /** Added to the grade's exposure. */
  exposure: number;
  hemiSky: Color;
  hemiGround: Color;
  /** Added to the fill's intensity. */
  hemi: number;
};

const v3 = (x: number, y: number, z: number) => new Vector3(x, y, z);

/** Each city's (index as lib/course.ts ZONES; the green city's night is the sky's own, in components/three/sky.tsx). */
export const LOOKS: (Look | null)[] = [
  null,
  // The chrome city's sunset (concept-chrome-city): violet overhead to hot pink at the horizon, a low orange sun, rose
  // and mauve clouds, a pink haze, and its warm light.
  {
    top: new Color('#4b3586'),
    horizon: new Color('#ff9eb0'),
    glow: new Color('#ff7a3c').multiplyScalar(1.6),
    cloudLit: new Color('#ffb7c8'),
    cloudShade: new Color('#7a5191'),
    haze: new Color('#d8a2c4'),
    light: new Color('#ffb48c'),
    lightIntensity: 3.2,
    sun: v3(2759, 691, 1400).normalize(),
    fogNear: 250,
    fogFar: 3800,
    clouds: 1,
    tone: { shadow: v3(0.98, 0.9, 1.08), mid: v3(1.04, 0.97, 1.0), highlight: v3(1.06, 0.98, 0.9) },
    saturation: 1.2,
    exposure: 0.1,
    hemiSky: new Color('#c9b2ff'),
    hemiGround: new Color('#ffb59a'),
    hemi: 0.9,
  },
  // The hive's dawn (concept-hive-city, -plaza): a rose-violet sky warming to peach at the horizon, the sun low and
  // gold through pink haze, the bone lit warm and its shadows rosy.
  {
    top: new Color('#6a3a5c'),
    horizon: new Color('#ffb08a'),
    glow: new Color('#ffc36b').multiplyScalar(1.9),
    cloudLit: new Color('#ffd0b0'),
    cloudShade: new Color('#8a4a66'),
    haze: new Color('#e8a49a'),
    light: new Color('#ffc89a'),
    lightIntensity: 3.4,
    sun: v3(1, 0.13, -0.62).normalize(),
    fogNear: 180,
    fogFar: 3200,
    clouds: 0.8,
    tone: { shadow: v3(1.0, 0.9, 0.98), mid: v3(1.05, 0.97, 0.95), highlight: v3(1.08, 1.0, 0.88) },
    saturation: 1.15,
    exposure: 0.12,
    hemiSky: new Color('#ffc2c8'),
    hemiGround: new Color('#e0a07a'),
    hemi: 0.9,
  },
  // The desert's noon (concept-desert): a dusty amber sky bleached pale at the horizon, a hot white sun high up, the
  // haze thick and warm, shadows brown.
  {
    top: new Color('#b8753e'),
    horizon: new Color('#f2c27a'),
    glow: new Color('#fff2c8').multiplyScalar(2.2),
    // (Dust, not cloud: its clouds hardly show against the haze.)
    cloudLit: new Color('#efc488'),
    cloudShade: new Color('#d29a5e'),
    haze: new Color('#d9a061'),
    light: new Color('#fff0d0'),
    lightIntensity: 3.8,
    sun: v3(0.55, 0.78, -0.3).normalize(),
    fogNear: 120,
    fogFar: 2600,
    clouds: 0.12,
    tone: { shadow: v3(1.02, 0.95, 0.86), mid: v3(1.06, 0.99, 0.9), highlight: v3(1.08, 1.02, 0.9) },
    saturation: 1.05,
    exposure: 0.16,
    hemiSky: new Color('#ffe0b0'),
    hemiGround: new Color('#c98a4a'),
    hemi: 1.0,
  },
  // Inside the core (concept-core-lab, -servers, -plaza): no sun, a dark green air thick enough to lose the hall's far end
  // in; everything's own light does the rest.
  {
    top: new Color('#050d08'),
    horizon: new Color('#0a1d10'),
    glow: new Color('#3cff6a').multiplyScalar(0.2),
    cloudLit: new Color('#0a1d10'),
    cloudShade: new Color('#050d08'),
    haze: new Color('#0a2312'),
    light: new Color('#cfeed2'),
    lightIntensity: 0.28,
    sun: v3(0.2, 1, 0.1).normalize(),
    fogNear: 40,
    fogFar: 900,
    clouds: 0,
    tone: { shadow: v3(0.94, 1.02, 0.96), mid: v3(0.98, 1.01, 0.97), highlight: v3(1.0, 1.0, 0.97) },
    saturation: 1.12,
    exposure: 0.04,
    hemiSky: new Color('#cfead2'),
    hemiGround: new Color('#27452d'),
    hemi: 0.45,
  },
];

/** The boss's road (art/boss/SITE.md): the run's alarm red, thick and close; the ring's cold arc-light blue, the far side of the pit just lost in it. */
const RUN_LOOK: Look = {
  top: new Color('#120303'),
  horizon: new Color('#1e0504'),
  glow: new Color('#ff3a20').multiplyScalar(0.3),
  cloudLit: new Color('#1e0504'),
  cloudShade: new Color('#120303'),
  haze: new Color(SECTION_TABLE.run.haze),
  light: new Color('#ff5a40'),
  lightIntensity: 0.55,
  sun: v3(0.2, 1, 0.1).normalize(),
  fogNear: SECTION_TABLE.run.fogNear,
  fogFar: SECTION_TABLE.run.fogFar,
  clouds: 0,
  tone: { shadow: v3(1.04, 0.95, 0.94), mid: v3(1.03, 0.98, 0.96), highlight: v3(1.02, 1.0, 0.97) },
  saturation: 1.15,
  exposure: 0.08,
  hemiSky: new Color('#ff7a5c'),
  hemiGround: new Color('#3a0a06'),
  hemi: 0.75,
};
const RING_LOOK: Look = {
  top: new Color('#0a1330'),
  horizon: new Color('#14264f'),
  glow: new Color('#9cc4ff').multiplyScalar(0.4),
  cloudLit: new Color('#14264f'),
  cloudShade: new Color('#0a1330'),
  haze: new Color(SECTION_TABLE.ring.haze),
  light: new Color('#c4d8ff'),
  lightIntensity: 1.1,
  sun: v3(-0.2, 1, 0.15).normalize(),
  fogNear: SECTION_TABLE.ring.fogNear,
  fogFar: SECTION_TABLE.ring.fogFar,
  clouds: 0,
  tone: { shadow: v3(0.92, 0.97, 1.08), mid: v3(0.97, 1.0, 1.05), highlight: v3(1.0, 1.02, 1.06) },
  saturation: 1.05,
  exposure: 0.08,
  hemiSky: new Color('#a8c4ff'),
  hemiGround: new Color('#1c2c50'),
  hemi: 0.95,
};

/**
 * The light now: how far from the green city's night it is (`day`, 0 to 1), and the blend of the cities' looks (its
 * sun in the world, turned with each city). Updated each frame by components/three/ride.tsx.
 */
export const look = {
  day: 0,
  top: new Color(),
  horizon: new Color(),
  glow: new Color(),
  cloudLit: new Color(),
  cloudShade: new Color(),
  haze: new Color(),
  light: new Color(),
  lightIntensity: 0,
  sun: new Vector3(1, 0.2, 0),
  fogNear: 0,
  fogFar: 0,
  clouds: 1,
  tone: { shadow: new Vector3(), mid: new Vector3(), highlight: new Vector3() },
  saturation: 0.82,
  exposure: 0,
  hemiSky: new Color(),
  hemiGround: new Color(),
  hemi: 0,
};

const UP = new Vector3(0, 1, 0);
const DARK_LIGHT = new Color('#a01410');
const DARK_GROUND = new Color('#1a0404');
const sunA = new Vector3();
const sunB = new Vector3();
// The air down the core's stairwell and tunnel (lib/sections.ts).
const stairHaze = new Color(SECTION_TABLE.stair.haze);
const floodHaze = new Color(SECTION_TABLE.flood.haze);
const sectionHaze = new Color();
const easeTo = (x: number) => {
  const t = Math.min(1, Math.max(0, x));
  return t * t * (3 - 2 * t);
};
/** A city's sun in the world: from where the city stands found (its sun's own position) or its look's. */
function sunOf(k: number, out: Vector3) {
  const leg = course.legs[k];
  return out.copy(leg.sun ?? (LOOKS[k] as Look).sun).applyAxisAngle(UP, leg.yaw);
}

const pushed = new Vector3();
/** Takes the light now toward a look on the boss's road. */
function towards(to: Look, t: number) {
  for (const key of ['top', 'horizon', 'glow', 'cloudLit', 'cloudShade', 'haze', 'light', 'hemiSky', 'hemiGround'] as const) look[key].lerp(to[key], t);
  for (const key of ['lightIntensity', 'fogNear', 'fogFar', 'clouds', 'saturation', 'exposure', 'hemi'] as const) look[key] += (to[key] - look[key]) * t;
  for (const key of ['shadow', 'mid', 'highlight'] as const) look.tone[key].lerp(to.tone[key], t);
  look.sun.lerp(to.sun, t).normalize();
}

export function updateLook() {
  const tr = ride.transition;
  const k = ride.zone;
  const to = LOOKS[k] as Look;
  // (Into the chrome city, from the night; after it, from the city before.)
  const from = k > 1 ? (LOOKS[k - 1] as Look) : to;
  const t = k > 1 ? tr.t : 1;
  look.day = k > 1 ? 1 : tr.t;
  for (const key of ['top', 'horizon', 'glow', 'cloudLit', 'cloudShade', 'haze', 'light', 'hemiSky', 'hemiGround'] as const) {
    look[key].lerpColors(from[key], to[key], t);
  }
  for (const key of ['lightIntensity', 'fogNear', 'fogFar', 'clouds', 'saturation', 'exposure', 'hemi'] as const) {
    look[key] = from[key] + (to[key] - from[key]) * t;
  }
  for (const key of ['shadow', 'mid', 'highlight'] as const) look.tone[key].lerpVectors(from.tone[key], to.tone[key], t);
  sunOf(k, sunB);
  if (k > 1) sunOf(k - 1, sunA);
  else sunA.copy(sunB);
  look.sun.lerpVectors(sunA, sunB, t).normalize();
  // Down the core's stairwell, thickening at its foot, and its tunnel's own, closer than the rest of the core.
  const w = ride.drive.section;
  if (k === 4 && tr.placed && w > 0 && !boss.phase) {
    const { stair, flood } = SECTION_TABLE;
    // (Clearing over the first of the water, where the two glbs change places.)
    const tunnel = easeTo((ride.drive.s - tr.at - sections.flood.from) / 60);
    const thick = ride.drive.s - tr.at >= sections.flood.from ? 1 : fogAt(ride.drive.s);
    // (Each level of the stairwell has its own air: art/core/stair_plan.py.)
    const air = stairAir(ride.drive.s - tr.at);
    const near = (air?.near ?? stair.fogNear) + (stair.thickNear - (air?.near ?? stair.fogNear)) * thick;
    const far = (air?.far ?? stair.fogFar) + (stair.thickFar - (air?.far ?? stair.fogFar)) * thick;
    look.fogNear += (near + (flood.fogNear - near) * tunnel - look.fogNear) * w;
    look.fogFar += (far + (flood.fogFar - far) * tunnel - look.fogFar) * w;
    look.haze.lerp(sectionHaze.lerpColors(air?.haze ?? stairHaze, floodHaze, tunnel), w);
    if (air) {
      const here = (1 - tunnel) * w;
      look.hemi *= 1 + (air.fill - 1) * here;
      look.lightIntensity *= 1 + (air.fill - 1) * here;
      look.hemiSky.lerp(air.light, here);
      look.light.lerp(air.light, here);
    }
  }
  // The boss's road: red from the alarm, its lamps turning; the ring's blue from the exit shutter.
  if (boss.red > 0) {
    towards(RUN_LOOK, boss.red);
    // (Each lap of the spiral has its own air: art/boss/run_plan.py.)
    const air = spiralAir(boss.u);
    if (air) {
      const here = boss.red * (1 - boss.cold);
      look.fogNear += (air.near - look.fogNear) * here;
      look.fogFar += (air.far - look.fogFar) * here;
      look.haze.lerp(air.haze, here);
      look.hemi *= 1 + (air.fill - 1) * here;
      look.lightIntensity *= 1 + (air.fill - 1) * here;
      look.hemiSky.lerp(air.light, here);
      look.light.lerp(air.light, here);
    }
    // (A gate in play: the haze thins and the light comes up a little, so the door can be seen: boss.crisp.)
    look.fogNear *= 1 + 0.6 * boss.crisp;
    look.fogFar *= 1 + 0.9 * boss.crisp;
    look.hemi *= 1 + 0.35 * boss.crisp;
    look.lightIntensity *= (1 + 0.25 * boss.crisp) * (1 - 0.8 * boss.shade);
    look.hemi *= 1 - 0.7 * boss.shade;
    const turning = 1 + (0.45 - 0.45 * boss.cold) * Math.sin(boss.t * 6.5);
    look.lightIntensity *= turning;
    look.hemi *= turning;
    // (The core's chamber is lit by its own bake, green, which no light of ours takes to red: while the bike's in it, a push in the grade, turning with the lamps.)
    const chamber = boss.red * (1 - easeTo((boss.u - sections.boss.from) / 70)) * (0.72 + 0.28 * Math.sin(boss.t * 6.5));
    if (chamber > 0)
      for (const key of ['shadow', 'mid', 'highlight'] as const) look.tone[key].multiply(pushed.set(1 + 0.6 * chamber, 1 - 0.5 * chamber, 1 - 0.5 * chamber));
  }
  if (boss.cold > 0) towards(RING_LOOK, boss.cold);
  // In the dark, through one of the hive's holes (lib/portal.ts): no sun, only a dim red to show the bike by.
  if (portal.state === 'fall') {
    look.light.copy(DARK_LIGHT);
    look.lightIntensity = 1.1;
    look.hemiSky.copy(DARK_LIGHT);
    look.hemiGround.copy(DARK_GROUND);
    look.hemi = 0.5;
  }
}
