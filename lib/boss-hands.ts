import { Vector3 } from 'three';

// The rider's hands and weapons on the boss's road (components/three/boss-hands.tsx draws them, in camera space, as components/three/holomap.tsx does hands.glb): weapon_fire in the right,
// weapon_taser in the left. Taken in the armoury's stop (components/three/boss-run.tsx), held for the rest of the fight, on the bars unless used, gone as you step off. A start link past
// the armoury starts with them held.

/** `bars`: on the handlebars (the default). `raised`: up and ready, either. `firing`: the fire gun up and out, the taser kept low. `striking`: the taser up across the pit, the gun kept low. */
export type HandPose = 'bars' | 'raised' | 'firing' | 'striking';

export const bossHands = {
  /** Set it and they ease there. Stays until set again; lib/boss.ts's setPhase doesn't touch it, so put it back to 'bars' when done. */
  pose: 'bars' as HandPose,
  /** They're in the rider's hands now (the grab's done) and drawn. Read-only outside boss-run.tsx. */
  held: false,
  /** The file's in and being drawn, and the points below are good. */
  ready: false,
  /** World space, updated every frame while held. */
  flame: new Vector3(),
  /** The way the flame goes out of the nozzle, a unit vector in world space. */
  flameDir: new Vector3(0, 0, -1),
  /** The arc's point, just past the taser's tines, world space. */
  arc: new Vector3(),
  /** The way the taser's pointing, a unit vector in world space. */
  arcDir: new Vector3(0, 0, -1),
  /** Each tine's tip, world space, for a crackle between them. */
  arcTipL: new Vector3(),
  arcTipR: new Vector3(),
  /** How far up each hand is now, 0 on the bars to 1 raised. */
  raisedR: 0,
  raisedL: 0,
  /** Where the weapons are on screen while offered (CSS px, centres and half sizes), for the press over them: components/three/boss-run.tsx's. */
  offered: { shown: false, rx: 0, ry: 0, lx: 0, ly: 0, hw: 0, hh: 0 },
  /** The armoury's stop (boss-run.tsx drives these, boss-hands.tsx draws them): how far the hoists are down, 0 to 1; seconds into the taking, -1 before it. */
  take: { drop: 0, t: -1 },
  /** The boost's misfire at the bars: set above 0 for one frame and they spark, as hard as that (0 to 1). */
  sputter: 0,
};

/** The taking: the hands reach the hoists by the first (s), and are back up with the weapons by the second. */
export const TAKE = { reach: 0.24, back: 0.72 };
