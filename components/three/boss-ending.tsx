'use client';

import { useFrame } from '@react-three/fiber';
import { useEffect, useMemo, useRef } from 'react';
import { AdditiveBlending, Color, type Group, Matrix4, type PerspectiveCamera, Quaternion, type Sprite, SpriteMaterial, Vector3 } from 'three';
import { boss, definePhase, showGroup } from '@/lib/boss';
import { bossSound, preloadBossSound } from '@/lib/boss-audio';
import { type EndingStage, ending, endingStage } from '@/lib/boss-ending';
import { course } from '@/lib/course';
import { music } from '@/lib/music';
import { ride } from '@/lib/ride';
import { arcToFrame, relayLine, ring, ringAt, shiftLane, thetaOf } from '@/lib/ring';

// The ending: the coast round to the stop at the wreck (boss.stop), a quiet moment, stepping off and a few steps towards the empty armour, cut to black; then the visor's view, the
// ruined arena from the post on the ring, and at the last the next rider's headlight. The credits over it are components/boss-credits.tsx, which takes it from `visor` on.
// This sits inside components/three/boss-scene.tsx's group, in the core's frame (lib/ring.ts arcToFrame). The camera's journey-camera.tsx's up to the stop: from there it's taken over
// here, each frame, after that one's run.

const SECONDS: Partial<Record<EndingStage, number>> = { still: 1.8, off: 2.4, walk: 4.2, black: 3.2 };

/**
 * Coasting to the wreck, which can be most of a lap off. The last of it (from where the view turns to the wreck) slows gently, at `rate` (m/s2), down to `min`. Before that it's a
 * quiet, quick run in, slowing harder (`hard`), no faster than `max`; or, the further there is to go, up to `far`, so the quiet before the wreck's in view is a few seconds, not thirty.
 */
const COAST = { rate: 2.6, min: 1.5, max: 42, far: 110, within: 6, hard: 12 };
let coastMax = COAST.max;
/** How far short it's looking at the wreck by, and that view. */
const LOOK_FROM = 95;
/** From the outer lane: how far it's eased across (m). */
const ACROSS = 60;
const LOOK = { look: -22, fov: 76, pitch: -8 };
/** Standing beside the bike: how far to the right of it, the eye's height, and how far it walks towards the wreck (m). */
const STAND = { right: 1.3, eye: 1.68, walk: 6.5, steps: 6, bob: 0.045 };
/** The eye in the armour: the niche's floor's about 6 up. Its post on L2's outer lane (degrees round the ring): the wreck's place has the altar square in the way of the portal's shelf, so it's along from there. Where he's framed: NDC, across and up. */
const VISOR = { theta: 38, eye: 7.2, hFov: 90, minFov: 40, maxFov: 84, atX: 0.08, atY: 0.3, tallX: -0.5, tallY: 0.62 };
/** Where the next rider stops: on L3's stub in front of the portal (ring-local: from the ring's centre on plan, up from L1's deck), how far he creeps to it and how high his lamp is. Shown only in the credits. */
const NEXT = { at: [-76, -213, 60], creep: 7, up: 1.3, blocks: 1.2 };

const coastAt = (left: number) => {
  const near = 2 * COAST.rate * Math.max(0, Math.min(left, LOOK_FROM));
  const before = 2 * COAST.hard * Math.max(0, left - LOOK_FROM);
  return Math.max(COAST.min, Math.min(coastMax, Math.sqrt(near + before)));
};
const smoother = (t: number) => t * t * t * (t * (t * 6 - 15) + 10);
const clamp01 = (t: number) => Math.min(1, Math.max(0, t));

let choir: (() => void) | null = null;
const SOUNDS = ['armour-break-2', 'hydraulic-hiss-1', 'gate-slam-3', 'arc-crack', 'choir-pad-loop'];
const startChoir = () => {
  choir ??= bossSound('choir-pad-loop', { loop: true, level: 0.2, fadeIn: 6 });
};
const stopChoir = () => {
  choir?.();
  choir = null;
};

/** The armour going on, in the black: plates, the seal, the visor shutting, the HUD waking. */
const ARMOUR: [number, string, number][] = [
  [0.4, 'armour-break-2', 0.5],
  [1.25, 'hydraulic-hiss-1', 0.32],
  [2.2, 'gate-slam-3', 0.55],
  [3.1, 'arc-crack', 0.22],
];
let armourAt = 0;

function setStage(stage: EndingStage) {
  endingStage(stage);
  if (stage === 'off') startChoir();
  if (stage === 'black') {
    armourAt = 0;
    // (You're in it now.)
    showGroup('Wreck', false);
  }
}

definePhase('ending', 'ending', {
  enter() {
    ending.next = false;
    ending.light.lit = 0;
    endingStage('coast');
    for (const name of SOUNDS) preloadBossSound(name);
    // Round to the stop on the inner lane. (From the outer, eased across first. Off the level, only if something's left the rider elsewhere: a jump across, as a restart is.)
    const { arc: wreckArc, stop_arc: arcId, stop_s: stopS } = ring.data.wreck;
    const arc = ring.arcs.get(arcId);
    if (!arc) return;
    const u = ride.drive.s - course.legs[4].at;
    let me = ringAt(u);
    let across = 0;
    if (me?.arc === wreckArc && shiftLane(arcId, u, ACROSS)) {
      across = ACROSS + 4;
      me = ringAt(u + across);
    } else if (me?.arc !== arcId) {
      relayLine(u, arcId, arc.r * (me ? thetaOf(me.arc, me.s) : stopS / arc.r));
      me = ringAt(u);
    }
    let left = across + ((((stopS - (me?.s ?? 0)) % arc.length) + arc.length) % arc.length);
    // (Too close to pull up: once more round.)
    if (left < (ride.drive.speed * ride.drive.speed) / 20) left += arc.length;
    boss.stop = u + left;
    coastMax = Math.max(COAST.max, ride.drive.speed, Math.min(COAST.far, left / COAST.within));
    boss.cruise = coastAt(left);
    ride.drive.cruise = true;
  },
  update(dt, u) {
    // (Leaving, the overlay has the clock: it goes on past the phase.)
    if (ending.stage !== 'leaving') ending.t += dt;
    const d = ride.drive;
    const s = ending.stage;
    const after = s ? SECONDS[s] : undefined;
    // The score goes out over the first of the coast. The choir's all there is by the time you're off.
    music.hush = Math.min(1, music.hush + dt / 5);
    if (s === 'coast') {
      const left = boss.stop - u;
      boss.cruise = coastAt(left);
      d.cruise = true;
      if (left < LOOK_FROM && !boss.look) {
        boss.look = LOOK;
        boss.lookRate = 0.6;
      }
      if (left < 0.6 && d.speed < 0.5) {
        d.cruise = false;
        setStage('still');
      }
    } else if (after !== undefined && ending.t >= after) setStage(s === 'still' ? 'off' : s === 'off' ? 'walk' : s === 'walk' ? 'black' : 'visor');
    if (ending.stage === 'black') {
      for (let i = armourAt; i < ARMOUR.length; i++) {
        if (ending.t < ARMOUR[i][0]) break;
        bossSound(ARMOUR[i][1], { level: ARMOUR[i][2] });
        armourAt = i + 1;
      }
    }
    // (A start link's had no press to start the sound till now.)
    if (ending.stage && !['coast', 'still'].includes(ending.stage)) startChoir();
  },
  exit() {
    stopChoir();
    // (The overlay holds the black till the wash has the screen: it clears `leaving` itself. Nothing else outlives the phase.)
    if (ending.stage !== 'leaving') {
      endingStage(null);
      music.hush = 0;
    }
  },
});

const here = new Vector3();
const from = new Vector3();
const to = new Vector3();
const aim = new Vector3();
const out = new Vector3();
const lightAt = new Vector3();
const lookAtMatrix = new Matrix4();
const Y = new Vector3(0, 1, 0);
const X = new Vector3(1, 0, 0);
const turn = new Quaternion();
const heldAt = new Quaternion();

/** A world-frame look from `eye` at `target`. */
function lookQuaternion(eye: Vector3, target: Vector3, q: Quaternion) {
  return q.setFromRotationMatrix(lookAtMatrix.lookAt(eye, target, Y));
}

export function BossEnding() {
  const frame = useRef<Group>(null);
  const light = useRef<Sprite>(null);
  const still = useRef(false);
  const lightMaterial = useMemo(
    () =>
      new SpriteMaterial({
        color: new Color(4.2, 3.9, 3.1),
        sizeAttenuation: false,
        toneMapped: false,
        fog: false,
        depthTest: false,
        depthWrite: false,
        transparent: true,
        blending: AdditiveBlending,
      }),
    []
  );
  useEffect(() => {
    still.current = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (process.env.NODE_ENV === 'development') (window as unknown as { __ending?: unknown }).__ending = { ending, setStage, VISOR, NEXT };
    return () => lightMaterial.dispose();
  }, [lightMaterial]);

  // Default priority: after journey-camera.tsx's (-1), before the effects render.
  useFrame((state, delta) => {
    const f = frame.current;
    const s = ending.stage;
    if (light.current) light.current.visible = false;
    if (!f || !s || s === 'coast' || s === 'still' || boss.phase !== 'ending') return;
    const cam = state.camera as PerspectiveCamera;
    const calm = still.current;
    f.updateWorldMatrix(true, false);
    const { wreck } = ring.data;
    const stopArc = wreck.stop_arc;
    if (s === 'off' || s === 'walk') {
      // Where it's standing: beside the bike, to its right (outward, the ride being anticlockwise), and walking from there towards the wreck.
      const theta = wreck.stop_s / (ring.arcs.get(stopArc)?.r ?? 1);
      arcToFrame(stopArc, wreck.stop_s, from, STAND.eye);
      from.x += Math.cos(theta) * STAND.right;
      from.z -= Math.sin(theta) * STAND.right;
      arcToFrame(wreck.arc, wreck.theta * (ring.arcs.get(wreck.arc)?.r ?? 1), aim, 6.5);
      to.copy(aim).setY(from.y).sub(from).normalize().multiplyScalar(STAND.walk).add(from);
      f.localToWorld(aim);
      if (s === 'off') {
        // As getting on, the other way: an eased glide off the rider's eye.
        const e = smoother(clamp01(ending.t / (SECONDS.off as number)));
        f.localToWorld(here.copy(from));
        lookQuaternion(here, aim, heldAt);
        cam.position.lerp(here, e);
        cam.quaternion.slerp(heldAt, e);
        cam.fov += (LOOK.fov - cam.fov) * e;
      } else {
        const w = clamp01(ending.t / (SECONDS.walk as number));
        here.lerpVectors(from, to, w);
        // A few steps: the head dips on each foot, a little to that side. It cuts on the last footfall.
        if (!calm) {
          const steps = w * STAND.steps * Math.PI;
          here.y -= STAND.bob * (1 - Math.abs(Math.sin(steps)) * 2);
          out.set(to.z - from.z, 0, from.x - to.x).normalize();
          here.addScaledVector(out, 0.03 * Math.cos(steps));
        }
        f.localToWorld(here);
        lookQuaternion(here, aim, cam.quaternion);
        cam.position.copy(here);
        cam.fov = LOOK.fov - 14 * smoother(w);
      }
      cam.filmOffset = 0;
      cam.updateProjectionMatrix();
      return;
    }
    // The visor: in the black it's already here.
    const postArc = ring.arcs.get(wreck.arc);
    if (!postArc) return;
    const aspect = state.size.width / state.size.height;
    const fov = Math.max(VISOR.minFov, Math.min(VISOR.maxFov, (2 * Math.atan(Math.tan((VISOR.hFov * Math.PI) / 360) / aspect) * 180) / Math.PI));
    ending.light.lit += ((ending.next ? 1 : 0) - ending.light.lit) * Math.min(1, delta * (calm ? 99 : 0.9));
    const on = ending.light.lit;
    // He comes out, creeps on a little, and stops. No further: it ends there.
    const creep = calm ? 1 : Math.min(1, on * on);
    const [nx, ny, nz] = NEXT.at;
    const behind = NEXT.creep * (1 - creep);
    const round = Math.hypot(nx, ny);
    // (The ride's anticlockwise: he's come from clockwise of there. Blender's x, y, z to three's x, z, -y.)
    lightAt.set(ring.cx + nx - (ny / round) * behind, ring.data.z_L1 + nz + NEXT.up, -(ring.cy + ny + (nx / round) * behind));
    arcToFrame(postArc, ((VISOR.theta * Math.PI) / 180) * postArc.r, here, VISOR.eye);
    f.localToWorld(here);
    f.localToWorld(lightAt);
    lookQuaternion(here, lightAt, cam.quaternion);
    // Framed with where he'll be clear of the file: up, and across from it (above it on a tall screen, the altar beside him).
    const tan = Math.tan((fov * Math.PI) / 360);
    const wide = aspect > 1.1;
    const atX = wide ? VISOR.atX : VISOR.tallX;
    const atY = wide ? VISOR.atY : VISOR.tallY;
    const drift = calm ? 0 : performance.now() / 1000;
    const yaw = Math.atan(atX * tan * aspect) + 0.0045 * Math.sin(drift * 0.11);
    const pitch = Math.atan(atY * tan) + 0.0028 * Math.sin(drift * 0.083 + 1.3);
    cam.quaternion.multiply(turn.setFromAxisAngle(Y, yaw)).multiply(turn.setFromAxisAngle(X, -pitch));
    cam.position.copy(here);
    cam.fov = fov;
    cam.near = 0.5;
    cam.filmOffset = 0;
    cam.updateProjectionMatrix();
    cam.updateMatrixWorld();
    const sprite = light.current;
    if (sprite && on > 0.02) {
      sprite.visible = true;
      f.worldToLocal(sprite.position.copy(lightAt));
      // A couple of the view's own pixels, however far off: a sprite can be kept that size.
      const size = (NEXT.blocks * 2 * tan) / (state.size.height * state.gl.getPixelRatio());
      sprite.scale.setScalar(size);
      lightMaterial.opacity = on;
      out.copy(lightAt).project(cam);
      ending.light.x = (out.x * 0.5 + 0.5) * state.size.width;
      ending.light.y = (-out.y * 0.5 + 0.5) * state.size.height;
    }
  });

  return (
    <group ref={frame}>
      <sprite ref={light} material={lightMaterial} visible={false} renderOrder={20} frustumCulled={false} />
    </group>
  );
}
