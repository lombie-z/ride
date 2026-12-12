'use client';

import { useFrame, useThree } from '@react-three/fiber';
import { useEffect, useRef } from 'react';
import { type Camera, Euler, type Group, Matrix4, Object3D, Quaternion, Vector3, type WebGLRenderer } from 'three';
import { drawHud } from '@/components/boss-hud';
import { disposeLiquid, drawHeatOver, drawShield, liquidAlive } from '@/components/boss-metal';
import { installHeatKeys } from '@/components/heat-looks';
import { PIXEL } from '@/components/trace-looks/shared';
import { boss } from '@/lib/boss';
import { type FightEvent, fight, fightKey, fightPointer, fightRelease } from '@/lib/boss-fight';
import { bossHands } from '@/lib/boss-hands';
import { metal } from '@/lib/boss-metal';
import { memory } from '@/lib/memory';
import { ring } from '@/lib/ring';
import { trace } from '@/lib/trace';
import { Glows, jag, Lines } from './boss-bolts';
import { Flip } from './boss-flip';
import { type Copy, loadCopy, loadReliquary, type Reliquary } from './boss-foes';
import { precompile } from './precompile';

// Stages one and two as they're drawn (lib/boss-fight.ts is what happens): the shrine or the copy where the graph says, the flame and the lightning, what comes off him as the armour goes, the HUD.
// This sits inside components/three/boss-scene.tsx's group, in the core's frame.

/** What's lit on the air, what falls off. */
type Fx = {
  lines: Lines;
  glows: Glows;
  flame: Flip;
  crackle: Flip;
  burst: Flip;
  strike: Flip;
  sparks: Flip;
  grind: Flip;
  dust: Flip;
};
type Flying = { node: Object3D; v: Vector3; spin: Vector3; age: number };
type Saint = { x0: number; y0: number; z0: number; x1: number; y1: number; z1: number; life: number };

const POINTS = new Float32Array(3 * 130);
const TRAIL = 26;

const here = new Vector3();
const there = new Vector3();
const way = new Vector3();
const eye = new Vector3();
const local = new Vector3();
const forward = new Vector3();
const side = new Vector3();
const euler = new Euler(0, 0, 0, 'YZX');
const turn = new Quaternion();
const m4 = new Matrix4();
const dummy = new Object3D();

const rnd = (a: number, b: number) => a + Math.random() * (b - a);

/** Where the hand's point is, if the hands aren't in yet: low to that side of the eye. */
function handPoint(camera: Pick<Camera, 'position' | 'quaternion'>, right: number, out: Vector3) {
  return out
    .set(right * 0.3, -0.25, -0.7)
    .applyQuaternion(camera.quaternion)
    .add(camera.position);
}

export function BossFight() {
  const group = useRef<Group>(null);
  const gl = useThree((s) => s.gl);
  const camera = useThree((s) => s.camera);
  const world = useThree((s) => s.scene);
  const state = useRef({
    fx: null as Fx | null,
    shrine: null as Reliquary | null,
    copy: null as Copy | null,
    loadingShrine: false,
    loadingCopy: false,
    fly: [] as Flying[],
    clock: 0,
    flicker: 0,
    trail: new Float32Array(TRAIL * 3),
    trailN: 0,
    trailAt: 0,
    mark: { x: 0, y: 0, on: false, top: 0, bottom: 0 },
    hud: null as CanvasRenderingContext2D | null,
    hudEl: null as HTMLCanvasElement | null,
    fine: null as CanvasRenderingContext2D | null,
    fineEl: null as HTMLCanvasElement | null,
    heat: null as CanvasRenderingContext2D | null,
    heatEl: null as HTMLCanvasElement | null,
    sparkIn: 0,
    arcIn: 0,
    bigIn: 2,
    sainIn: 1,
    saint: [] as Saint[],
  });

  // Keys and pointer.
  useEffect(() => {
    // One finger's the pointer: a second one down, or lifted, isn't it.
    let finger: number | null = null;
    const mine = (e: PointerEvent) => e.pointerType !== 'touch' || finger === null || e.pointerId === finger;
    const move = (e: PointerEvent) => {
      if (fight.stage && mine(e)) fightPointer(e.clientX, e.clientY, e.pointerType, null);
    };
    const down = (e: PointerEvent) => {
      // (Only the main button holds: a right click's release goes to its menu, and would never be heard.)
      // (A first finger down means none was: whatever was being tracked has gone without saying.)
      if (e.pointerType === 'touch' && e.isPrimary) finger = null;
      if (!fight.stage || !mine(e) || (e.pointerType === 'mouse' && e.button !== 0)) return;
      if (e.pointerType === 'touch') finger = e.pointerId;
      fightPointer(e.clientX, e.clientY, e.pointerType, true);
    };
    const up = (e: PointerEvent) => {
      if (!mine(e) || (e.pointerType === 'mouse' && e.button !== 0)) return;
      if (e.pointerType === 'touch') finger = null;
      if (fight.stage) fightPointer(e.clientX, e.clientY, e.pointerType, false);
    };
    const away = () => {
      finger = null;
      fightRelease();
    };
    const hidden = () => {
      if (document.hidden) away();
    };
    const KEYS = ['ArrowLeft', 'ArrowRight', 'ArrowUp', 'ArrowDown'];
    const key = (e: KeyboardEvent) => {
      const arrow = KEYS.includes(e.key);
      const space = e.key === ' ';
      if (!fight.stage || !(arrow || space)) return;
      // A release is always heard, whatever's come up since the press: or the key's stuck down.
      if (e.type === 'keyup') {
        fightKey(e.key, false);
        return;
      }
      // (The tiles have the keys, when they're up.)
      if (memory.open) return;
      // Stage two: Space is the taser's while the metal's coming, and nothing's while he's towed (not the zone's own boost). The shots have it as the circles do.
      const towed = fight.stage === 'two' && (fight.mode === 'tow' || fight.mode === 'metal' || fight.mode === 'intro');
      if (space && !towed) return;
      if (arrow || fight.mode === 'metal') fightKey(e.key, true);
      e.preventDefault();
      e.stopImmediatePropagation();
    };
    window.addEventListener('pointermove', move, { capture: true, passive: true });
    window.addEventListener('pointerdown', down, { capture: true, passive: true });
    window.addEventListener('pointerup', up, { capture: true, passive: true });
    window.addEventListener('pointercancel', up, { capture: true, passive: true });
    window.addEventListener('keydown', key, { capture: true });
    window.addEventListener('keyup', key, { capture: true });
    // (Dev: `u` cycles the heat's looks.)
    const offHeatKeys = installHeatKeys();
    window.addEventListener('blur', away);
    document.addEventListener('visibilitychange', hidden);
    return () => {
      window.removeEventListener('blur', away);
      document.removeEventListener('visibilitychange', hidden);
      window.removeEventListener('pointermove', move, { capture: true });
      window.removeEventListener('pointerdown', down, { capture: true });
      window.removeEventListener('pointerup', up, { capture: true });
      window.removeEventListener('pointercancel', up, { capture: true });
      window.removeEventListener('keydown', key, { capture: true });
      window.removeEventListener('keyup', key, { capture: true });
      offHeatKeys();
    };
  }, []);

  // The HUD's canvas, over everything but the games.
  useEffect(() => {
    const el = document.createElement('canvas');
    el.setAttribute('aria-hidden', 'true');
    el.className = 'pointer-events-none fixed inset-0 z-[13] h-full w-full [image-rendering:pixelated]';
    el.style.display = 'none';
    document.body.append(el);
    const s = state.current;
    s.hudEl = el;
    s.hud = el.getContext('2d');
    // The shield's, at the screen's own resolution: it's meant to clash, till the shots have made it as coarse as the rest.
    const fine = document.createElement('canvas');
    fine.setAttribute('aria-hidden', 'true');
    fine.className = 'pointer-events-none fixed inset-0 z-[13] h-full w-full';
    fine.style.display = 'none';
    document.body.append(fine);
    s.fineEl = fine;
    s.fine = fine.getContext('2d');
    // The taser's heat, over the shield: as coarse as the HUD.
    const heat = document.createElement('canvas');
    heat.setAttribute('aria-hidden', 'true');
    heat.className = 'pointer-events-none fixed inset-0 z-[13] h-full w-full [image-rendering:pixelated]';
    heat.style.display = 'none';
    document.body.append(heat);
    s.heatEl = heat;
    s.heat = heat.getContext('2d');
    return () => {
      el.remove();
      fine.remove();
      heat.remove();
      s.heat = null;
      s.heatEl = null;
      disposeLiquid();
      s.fine = null;
      s.fineEl = null;
      s.hud = null;
      s.hudEl = null;
    };
  }, []);

  useEffect(() => {
    const s = state.current;
    return () => {
      // (A hot reload of this file, or leaving.)
      disposeFx(s.fx);
      s.fx = null;
      s.shrine?.dispose();
      s.shrine = null;
      s.copy?.dispose();
      s.copy = null;
      fight.modelsReady = false;
    };
  }, []);

  useFrame((frame, delta) => {
    const g = group.current;
    if (!g) return;
    const s = state.current;
    const dt = Math.min(delta, 1 / 20);
    const live = !!fight.stage;
    const near = boss.phase === 'run' || boss.phase === 'armoury' || live;
    if (s.hudEl) s.hudEl.style.display = live ? 'block' : 'none';
    if (s.fineEl) s.fineEl.style.display = fight.stage === 'two' ? 'block' : 'none';
    if (s.heatEl) s.heatEl.style.display = fight.stage === 'two' ? 'block' : 'none';

    // Loaded along the run, one thing at a time; the shrine then the copy. Gone once stage two's over.
    if (near && !s.fx) {
      s.fx = makeFx(gl, g);
      // (Their programs ahead of the first flame, or that frame stalls.)
      precompile(gl, g, camera, world).catch(() => {});
    }
    if (near && !s.shrine && !s.loadingShrine && (boss.phase !== 'two' || !s.copy)) {
      s.loadingShrine = true;
      loadReliquary(gl, camera, world)
        .then((r) => {
          s.loadingShrine = false;
          s.shrine = r;
          g.add(r.root);
          fight.modelsReady = fight.stage === 'two' ? !!s.copy : true;
        })
        .catch((e) => {
          s.loadingShrine = false;
          console.warn("The reliquary didn't load", e);
        });
    }
    if (near && s.shrine && !s.copy && !s.loadingCopy) {
      s.loadingCopy = true;
      loadCopy(gl, camera, world)
        .then((c) => {
          s.loadingCopy = false;
          s.copy = c;
          g.add(c.root);
          if (fight.stage === 'two') fight.modelsReady = true;
        })
        .catch((e) => {
          s.loadingCopy = false;
          console.warn("The copy didn't load", e);
        });
    }
    if (fight.stage === 'two' && !s.copy) fight.modelsReady = false;
    if (!near && !live && (boss.phase === 'three' || boss.phase === 'ending' || !boss.phase)) {
      if (s.shrine || s.copy || s.fx) {
        s.shrine?.dispose();
        s.shrine = null;
        s.copy?.dispose();
        s.copy = null;
        disposeFx(s.fx);
        s.fx = null;
        s.fly.length = 0;
        fight.modelsReady = false;
      }
    }
    const fx = s.fx;
    if (!fx) return;
    s.clock += dt;
    for (const f of [fx.flame, fx.crackle, fx.burst, fx.strike, fx.sparks, fx.grind, fx.dust]) f.tick(s.clock);

    g.updateWorldMatrix(true, false);
    camera.updateWorldMatrix(true, false);
    // The eye, in the core's frame, for all that's worked out against it.
    local.copy(camera.position);
    g.worldToLocal(local);
    eye.copy(local);
    fx.lines.begin(eye);
    fx.glows.begin();

    // Whichever he is now, where the graph says. (The crash leaves the shrine down a moment, and then none.)
    const shrine = s.shrine;
    const copy = s.copy;
    const showCopy = fight.copy && live;
    const showShrine = !fight.copy && live && fight.foe !== 'gone';
    if (shrine) shrine.root.visible = showShrine && !!fight.modelsReady;
    if (copy) copy.root.visible = showCopy && !!fight.modelsReady;
    euler.set(fight.roll, fight.yaw, fight.pitch);
    turn.setFromEuler(euler);
    for (const r of [shrine?.root, copy?.root]) {
      if (!r?.visible) continue;
      r.position.copy(fight.pos);
      r.quaternion.copy(turn);
    }

    // What the fight's said.
    for (const e of fight.events) onEvent(e, s, g, fx);
    fight.events.length = 0;

    if (shrine?.root.visible) drawShrine(s, shrine, fx, dt, frame.clock.elapsedTime);
    if (copy?.root.visible) drawCopy(s, copy, fx, dt);
    if (live) {
      drawFlame(s, fx, camera, g);
      drawBolt(s, fx, camera, g);
      drawFoeBolt(s, fx, camera, g);
      drawAltar(s, fx, dt);
    }
    updateFlying(s, dt);
    fx.lines.end();
    fx.glows.end();

    // The HUD.
    if (live && s.hud && s.hudEl) {
      const w = Math.ceil(window.innerWidth / PIXEL);
      const h = Math.ceil(window.innerHeight / PIXEL);
      if (s.hudEl.width !== w || s.hudEl.height !== h) {
        s.hudEl.width = w;
        s.hudEl.height = h;
      }
      markHim(s, g, camera);
      drawHud(s.hud, w, h, s.mark, performance.now() / 1000);
      if (fight.stage === 'two' && s.fine && s.fineEl) drawShield(s.fine, s.fineEl, performance.now() / 1000);
      if (fight.stage === 'two' && s.heat && s.heatEl) {
        if (s.heatEl.width !== w || s.heatEl.height !== h) {
          s.heatEl.width = w;
          s.heatEl.height = h;
        }
        drawHeatOver(s.heat, w, h, performance.now() / 1000);
      }
    }
    if (fight.stage !== 'two' && liquidAlive()) disposeLiquid();
  });

  return <group ref={group} />;
}

function makeFx(gl: WebGLRenderer, parent: Group): Fx {
  const lines = new Lines();
  const glows = new Glows();
  lines.addTo(parent);
  glows.addTo(parent);
  const fx: Fx = {
    lines,
    glows,
    flame: new Flip('flame-stream', 32, gl),
    crackle: new Flip('arc-crackle', 32, gl),
    burst: new Flip('arc-burst', 32, gl),
    strike: new Flip('arc-strike', 12, gl),
    sparks: new Flip('sparks-burst', 32, gl),
    grind: new Flip('sparks-grind', 16, gl),
    dust: new Flip('dust-burst', 16, gl),
  };
  for (const f of [fx.flame, fx.crackle, fx.burst, fx.strike, fx.sparks, fx.grind, fx.dust]) f.addTo(parent);
  return fx;
}

function disposeFx(fx: Fx | null) {
  if (!fx) return;
  fx.lines.dispose();
  fx.glows.dispose();
  for (const f of [fx.flame, fx.crackle, fx.burst, fx.strike, fx.sparks, fx.grind, fx.dust]) f.dispose();
}

type S = {
  fly: Flying[];
  clock: number;
  shrine: Reliquary | null;
  copy: Copy | null;
  trail: Float32Array;
  trailN: number;
  trailAt: number;
  mark: { x: number; y: number; on: boolean; top: number; bottom: number };
  sparkIn: number;
  arcIn: number;
  bigIn: number;
  sainIn: number;
  saint: Saint[];
};

/** A panel off him: what's left of it in the merged shrine blanked, its own mesh sent off in the core's frame. */
function throwPanel(s: S, shrine: Reliquary, p: Reliquary['panels'][number], parent: Group, fx: Fx, power = 1) {
  if (p.broken) return;
  shrine.breakPanel(p);
  shrine.root.updateMatrixWorld(true);
  dummy.position.setFromMatrixPosition(p.node.matrixWorld);
  parent.worldToLocal(dummy.position);
  p.node.getWorldQuaternion(dummy.quaternion);
  const pos = dummy.position.clone();
  const q = dummy.quaternion.clone().premultiply(parent.getWorldQuaternion(new Quaternion()).invert());
  parent.add(p.node);
  p.node.position.copy(pos);
  p.node.quaternion.copy(q);
  p.node.scale.set(1, 1, 1);
  const v = p.fly
    .clone()
    .multiplyScalar(11 * power)
    .applyQuaternion(shrine.root.quaternion);
  v.y += rnd(5, 12) * power;
  // (It keeps some of his way along.)
  way.set(Math.cos(fight.yaw), 0, -Math.sin(fight.yaw)).multiplyScalar(boss.foe.speed * 0.8);
  v.add(way);
  s.fly.push({ node: p.node, v, spin: new Vector3(rnd(-4, 4), rnd(-4, 4), rnd(-4, 4)), age: 0 });
  fx.sparks.spawn(s.clock, pos.x, pos.y - 1, pos.z, 0, 1, 0, 9, 9, 1);
}

function updateFlying(s: S, dt: number) {
  for (let i = s.fly.length - 1; i >= 0; i--) {
    const f = s.fly[i];
    f.age += dt;
    f.v.y -= 22 * dt;
    f.node.position.addScaledVector(f.v, dt);
    f.node.rotation.x += f.spin.x * dt;
    f.node.rotation.y += f.spin.y * dt;
    f.node.rotation.z += f.spin.z * dt;
    if (f.age > 2.6) {
      f.node.visible = false;
      s.fly.splice(i, 1);
    }
  }
}

function onEvent(e: FightEvent, s: S, parent: Group, fx: Fx) {
  const shrine = s.shrine;
  switch (e.type) {
    case 'reset': {
      s.fly.length = 0;
      shrine?.restore();
      s.trailN = 0;
      if (shrine) {
        shrine.halo.visible = true;
        if (shrine.haloAura) shrine.haloAura.visible = true;
      }
      break;
    }
    case 'panels':
      if (shrine) for (const p of shrine.panels) if (p.tier === e.tier) throwPanel(s, shrine, p, parent, fx);
      break;
    case 'halo':
      // (The ring holds on, the aura's gone out of it; it spits now.)
      if (shrine?.haloAura) shrine.haloAura.visible = false;
      burstAt(fx, s, fight.pos.x, fight.pos.y + 19.5, fight.pos.z, 16);
      break;
    case 'hit': {
      // (Thrown ahead of where he is, by how far he'll have gone: both are moving, and a burst left standing in the road's ridden through.)
      const k = (e.kind === 'perfect' ? 1 : 0.7) * (fight.copy ? 0.5 : 1);
      const h = fight.copy ? 1.2 : 8 + Math.random() * 7;
      const on = boss.foe.speed * 0.25;
      fx.sparks.spawn(
        s.clock,
        fight.pos.x + Math.cos(fight.yaw) * on + rnd(-3, 3) * k,
        fight.pos.y + h,
        fight.pos.z - Math.sin(fight.yaw) * on + rnd(-3, 3) * k,
        0,
        1,
        0,
        11 * k,
        11 * k,
        1,
        0.55
      );
      break;
    }
    case 'crash': {
      if (shrine) for (const p of shrine.panels) throwPanel(s, shrine, p, parent, fx, 1.6);
      const { x, y, z } = fight.pos;
      for (let i = 0; i < 5; i++) {
        fx.dust.spawn(s.clock, x + rnd(-14, 14), y, z + rnd(-14, 14), 0, 1, 0, rnd(22, 34), rnd(22, 34), 0.9, 0, i * 0.08);
        fx.sparks.spawn(s.clock, x + rnd(-8, 8), y + rnd(0, 6), z + rnd(-8, 8), 0, 1, 0, 24, 24, 1, 0, i * 0.1);
      }
      fx.strike.spawn(s.clock, x, y + 66, z, 0, -1, 0, 66, 34, 1);
      break;
    }
    case 'copy':
      s.trailN = 0;
      burstAt(fx, s, fight.pos.x, fight.pos.y + 2, fight.pos.z, 12);
      fx.sparks.spawn(s.clock, fight.pos.x, fight.pos.y, fight.pos.z, 0, 1, 0, 20, 20, 1);
      break;
    case 'shield':
      // The shield's formed: a small arc-burst on him. (Bare, the view's cue is all.)
      if (!e.bare) burstAt(fx, s, fight.pos.x, fight.pos.y + 1.5, fight.pos.z, 10);
      break;
    case 'broke':
      // Its end: bigger than its forming, and sparks off it.
      burstAt(fx, s, fight.pos.x, fight.pos.y + 1.5, fight.pos.z, 20);
      fx.sparks.spawn(s.clock, fight.pos.x, fight.pos.y + 1.5, fight.pos.z, 0, 1, 0, 16, 16, 1, 0.3);
      break;
    case 'bolt':
      burstAt(fx, s, fight.pos.x, fight.pos.y + 12, fight.pos.z, 26);
      break;
    case 'dash':
      burstAt(fx, s, fight.pos.x, fight.pos.y + 1, fight.pos.z, 7);
      break;
    default:
      break;
  }
}

function burstAt(fx: Fx, s: S, x: number, y: number, z: number, size: number) {
  fx.burst.spawn(s.clock, x, y, z, 0, 1, 0, size, size, 1, 0.5);
}

/** The shrine's own: tracks and wheel turning, sparks trailing, candlelight on the air, lamps and halo. */
function drawShrine(s: S, shrine: Reliquary, fx: Fx, dt: number, t: number) {
  const rolled = fight.rolled;
  if (shrine.wheel) shrine.wheel.rotation.z = -rolled / 2.95;
  for (const b of shrine.belts) {
    const m = b.mesh.morphTargetInfluences;
    if (m) m[0] = (rolled / b.pitch) % 1;
  }
  // (He sits facing his back, out of the niche: looking about, round at you when you're near.)
  if (shrine.head) {
    shrine.head.userData.y ??= shrine.head.rotation.y;
    shrine.head.rotation.y = (shrine.head.userData.y as number) + 0.9 * Math.sin(t * 0.6) * (1 - fight.look);
  }
  // Lamps turning; the halo's arc.
  const strobe = Math.floor(t * 5) % 2 ? 1 : 0.35;
  for (const m of shrine.beacons) m.emissiveIntensity = (m.userData.base as number) * 1.2 * strobe;
  const armour = boss.armour;
  const charge = fight.charge;
  for (const m of shrine.haloMaterials)
    m.emissiveIntensity = (m.userData.base as number) * (armour < 0.3 ? (Math.random() < 0.5 ? 0.3 : 1.4) : 1 + 2 * charge + 0.4 * Math.sin(t * 13));
  shrine.halo.rotation.y += dt * (0.5 + 3 * charge);
  // In the core's frame, from his.
  const { x, y, z } = fight.pos;
  const fwdX = Math.cos(fight.yaw);
  const fwdZ = -Math.sin(fight.yaw);
  // Candlelight: it's warm round him, whatever the arc's doing, and warmest at his back, on the road behind him.
  fx.glows.put(x, y + 11, z, 19, 1, 0.52, 0.16, 0.34);
  fx.glows.put(x - fwdX * 5, y + 11, z - fwdZ * 5, 8, 1, 0.6, 0.22, 0.5);
  fx.glows.put(x - fwdX * 7, y + 1, z - fwdZ * 7, 11, 1, 0.42, 0.1, 0.32);
  // The floods at his shoulders, the visor's red bar through the niche.
  const left = -fwdZ;
  const rightZ = fwdX;
  fx.glows.put(x - fwdX * 3.5 + left * 4.9, y + 16.4, z - fwdZ * 3.5 + rightZ * 4.9, 5, 0.9, 0.95, 1, 1);
  fx.glows.put(x - fwdX * 3.5 - left * 4.9, y + 16.4, z - fwdZ * 3.5 - rightZ * 4.9, 5, 0.9, 0.95, 1, 1);
  fx.glows.put(x - fwdX * 3, y + 12, z - fwdZ * 3, 2.4, 1, 0.08, 0.05, 2.6);
  // Sparks where his cables drag, when he's moving.
  s.sparkIn -= dt;
  if (s.sparkIn <= 0 && boss.foe.speed > 8) {
    s.sparkIn = 0.18;
    const px = x - fwdX * 8.5 + rnd(-2, 2);
    const pz = z - fwdZ * 8.5 + rnd(-2, 2);
    fx.grind.spawn(s.clock, px, y + 0.2, pz, -fwdX, 0.08, -fwdZ, 13, 6.5, 1, 0.5);
  }
  // The halo's arcs, jumping.
  s.arcIn -= dt;
  if (s.arcIn <= 0 && shrine.arcPoints.length) {
    s.arcIn = armour < 0.3 ? 0.05 : 0.12 - 0.08 * charge;
    const a = shrine.arcPoints[Math.floor(Math.random() * shrine.arcPoints.length)];
    const b = shrine.arcPoints[Math.floor(Math.random() * shrine.arcPoints.length)];
    a.getWorldPosition(here);
    b.getWorldPosition(there);
    (shrine.root.parent as Object3D).worldToLocal(here);
    (shrine.root.parent as Object3D).worldToLocal(there);
    const n = jag(POINTS, here.x, here.y, here.z, there.x, there.y, there.z, 0.3, 4);
    fx.lines.line(POINTS, n, () => 0.3, 1.2, 2.2, 6);
    fx.burst.spawn(s.clock, here.x, here.y, here.z, 0, 1, 0, 7 + 8 * charge, 7 + 8 * charge, 0.9, 0.16);
    // (Out to the air, the more when he's charging.)
    if (Math.random() < 0.35 + charge) {
      const o = 8 + 10 * charge;
      const m = jag(POINTS, here.x, here.y, here.z, here.x + rnd(-o, o), here.y + rnd(-2, 6), here.z + rnd(-o, o), 0.4, 3);
      fx.lines.line(POINTS, m, () => 0.25, 1.2, 2.2, 6);
    }
  }
}

/** The copy: wheels turning, a line of its own green behind it, its head going round at you. */
function drawCopy(s: S, copy: Copy, fx: Fx, dt: number) {
  const r = fight.rolled / 0.33;
  if (copy.front) copy.front.rotation.z = -r;
  if (copy.rear) copy.rear.rotation.z = -r;
  if (copy.head) copy.head.rotation.y = 1.5 * fight.look;
  const { x, y, z } = fight.pos;
  // What says where he is, at 1/7: his tail, and the red bar of the visor.
  const backX = -Math.cos(fight.yaw);
  const backZ = Math.sin(fight.yaw);
  fx.glows.put(x + backX * 1.1, y + 0.9, z + backZ * 1.1, 2.4, 0.3, 1, 0.42, 1.5);
  fx.glows.put(x, y + 1.7, z, 1.4, 1, 0.08, 0.05, 2);
  // The trail: the last while of where he's been.
  s.trailAt += dt;
  if (s.trailAt > 0.03 && boss.foe.speed > 4) {
    s.trailAt = 0;
    const count = Math.min(TRAIL, s.trailN + 1);
    s.trail.copyWithin(3, 0, (count - 1) * 3);
    s.trail[0] = x + backX * 1.1;
    s.trail[1] = y + 0.7;
    s.trail[2] = z + backZ * 1.1;
    s.trailN = count;
  }
  // (Held just behind him, a long trail would run under the eye and fill the road.)
  const near = fight.gap < 40;
  const trail = Math.min(s.trailN, near ? 5 : TRAIL);
  if (trail > 1)
    fx.lines.line(
      s.trail,
      trail,
      (t) => (near ? 0.14 : 0.3) * (1 - t),
      0.25,
      1,
      0.42,
      (t) => 1.1 * (1 - t) ** 2
    );
}

function aimAtHim(out: Vector3) {
  out.copy(fight.pos);
  out.y += fight.copy ? 1.1 : fight.foe === 'altar' ? 12 : 9;
  return out;
}

/** The flame: from the gun in the right hand to him, a hot line and flipbook cards on it. */
function drawFlame(s: S, fx: Fx, camera: { position: Vector3; quaternion: Quaternion }, g: Group) {
  const k = fight.flame;
  if (k <= 0) return;
  // From the hand, in the core's frame.
  here.copy(bossHands.ready && bossHands.held ? bossHands.flame : handPoint(camera, 1, here));
  g.worldToLocal(here);
  aimAtHim(there);
  way.subVectors(there, here);
  const length = way.length();
  forward.copy(way).divideScalar(length);
  // A sag and a wander, along the way.
  const n = 21;
  for (let i = 0; i < n; i++) {
    const t = i / (n - 1);
    const reach = t * Math.min(1, 0.3 + k * 1.1);
    POINTS[i * 3] = here.x + way.x * reach + (Math.random() - 0.5) * 2.2 * t;
    POINTS[i * 3 + 1] = here.y + way.y * reach - 1.6 * Math.sin(Math.PI * t) + (Math.random() - 0.5) * 2 * t;
    POINTS[i * 3 + 2] = here.z + way.z * reach + (Math.random() - 0.5) * 2.2 * t;
  }
  const size = fight.copy ? 0.45 : 1;
  const grow = (t: number) => (0.2 + 3.4 * size * t ** 1.2) * (0.4 + 0.6 * k);
  // (Stage two's fire's the silver brand's: gunmetal, its core white.)
  const dark = fight.copy;
  fx.lines.line(
    POINTS,
    n,
    (t) => grow(t) * 1.6,
    dark ? 0.2 : 1,
    dark ? 0.22 : 0.3,
    dark ? 0.26 : 0.04,
    (t) => 0.3 * (1 - t * 0.4)
  );
  fx.lines.line(POINTS, n, grow, dark ? 0.45 : 1, dark ? 0.48 : 0.5, dark ? 0.54 : 0.14, (t) => 0.7 * (1 - t * 0.6));
  fx.lines.line(
    POINTS,
    n,
    (t) => grow(t) * 0.4,
    dark ? 0.92 : 1,
    dark ? 0.94 : 0.82,
    dark ? 1 : 0.5,
    (t) => 1.5 * (1 - t * 0.75)
  );
  // Its body, on the sheet: each card's way ends at him. (Stage two's is all line: the sheet's only orange.)
  for (let i = 0; i < (dark ? 0 : 4); i++) {
    const t = i / 4;
    const across = (1.8 + t * length * 0.16) * size;
    fx.flame.hold(
      i,
      s.clock,
      here.x + way.x * t,
      here.y + way.y * t,
      here.z + way.z * t,
      forward.x,
      forward.y,
      forward.z,
      length * (1 - t) * 0.72 + 2,
      across,
      k * 0.38,
      -i * 3.7
    );
  }
  // Where it lands on him.
  fx.glows.put(there.x, there.y, there.z, (7 + 5 * k) * size, dark ? 0.6 : 1, dark ? 0.64 : 0.45, dark ? 0.72 : 0.1, 0.5 * k * size);
  fx.glows.put(
    here.x + forward.x * 0.6,
    here.y + forward.y * 0.6,
    here.z + forward.z * 0.6,
    0.7,
    dark ? 0.8 : 1,
    dark ? 0.84 : 0.6,
    dark ? 0.92 : 0.2,
    0.8 * k
  );
  if (Math.random() < k * 0.3)
    fx.sparks.spawn(
      s.clock,
      there.x + Math.cos(fight.yaw) * 8 + rnd(-2, 2),
      there.y + rnd(-2, 2),
      there.z - Math.sin(fight.yaw) * 8 + rnd(-2, 2),
      0,
      1,
      0,
      8 * size,
      8 * size,
      1,
      0.4
    );
}

/** Across the pit from the taser in the left hand: the whole way jagged afresh every frame, arcs jumping off it to the gantries and the altar. */
function drawBolt(s: S, fx: Fx, camera: { position: Vector3; quaternion: Quaternion }, g: Group) {
  if (fight.bolt <= 0) return;
  const k = Math.min(1, fight.bolt / 0.5);
  here.copy(bossHands.ready && bossHands.held ? bossHands.arc : handPoint(camera, -1, here));
  g.worldToLocal(here);
  aimAtHim(there);
  const n = jag(POINTS, here.x, here.y, here.z, there.x, there.y, there.z, 0.13, 6);
  fx.lines.line(
    POINTS,
    n,
    () => 2.2,
    0.14,
    0.3,
    1,
    () => 1.4 * k
  );
  fx.lines.line(
    POINTS,
    n,
    () => 0.5,
    0.75,
    0.88,
    1,
    () => 6 * k
  );
  // Off it, to the gantries nearest and up the altar.
  const levels = 4;
  const centre = { x: ring.cx, y: ring.data.z_L1, z: -ring.cy };
  const count = n;
  for (let i = 0; i < 4; i++) {
    const from = Math.floor(count * (0.3 + 0.6 * Math.random()));
    const fx0 = POINTS[from * 3];
    const fy0 = POINTS[from * 3 + 1];
    const fz0 = POINTS[from * 3 + 2];
    // (The eight gantries stand every 45 degrees: the nearest of them at about this radius.)
    const a = Math.round(Math.atan2(fz0 - centre.z, fx0 - centre.x) / (Math.PI / 4)) * (Math.PI / 4);
    const r = rnd(58, 118);
    const tx = i < 3 ? centre.x + Math.cos(a) * r : centre.x + rnd(-14, 14);
    const ty = i < 3 ? centre.y + 1.5 : centre.y + rnd(24, 90);
    const tz = i < 3 ? centre.z + Math.sin(a) * r : centre.z + rnd(-14, 14);
    const branch = new Float32Array(3 * (2 ** levels + 1));
    const m = jag(branch, fx0, fy0, fz0, tx, ty, tz, 0.16, levels);
    fx.lines.line(
      branch,
      m,
      () => 0.9,
      0.3,
      0.55,
      1,
      (t) => 3 * k * (1 - t * 0.5)
    );
    fx.burst.spawn(s.clock, tx, ty, tz, 0, 1, 0, 11, 11, 1, 0.14);
  }
  // At each end; a card of the sheet's own at him.
  fx.glows.put(there.x, there.y, there.z, 30, 0.3, 0.5, 1, 1.3 * k);
  fx.glows.put(here.x, here.y, here.z, 0.8, 0.6, 0.8, 1, 2 * k);
  if (Math.random() < 0.6) fx.burst.spawn(s.clock, there.x, there.y, there.z, 0, 1, 0, 24, 24, 1, 0.1);
  if (Math.random() < 0.2) fx.strike.spawn(s.clock, there.x, there.y + 44, there.z, 0, -1, 0, 44, 22, 1, 0.45);
}

/** His arc at you. */
function drawFoeBolt(s: S, fx: Fx, camera: { position: Vector3; quaternion: Quaternion }, g: Group) {
  if (fight.foeBolt <= 0 && fight.charge <= 0.02) return;
  aimAtHim(there);
  if (!fight.copy) there.y = fight.pos.y + 19.5;
  if (fight.charge > 0.02) {
    fx.glows.put(there.x, there.y, there.z, 8 + 14 * fight.charge, 0.35, 0.55, 1, 0.5 + 0.8 * fight.charge);
    if (Math.random() < 0.5) burstAt(fx, s, there.x, there.y, there.z, 8 + 10 * fight.charge);
  }
  if (fight.foeBolt <= 0) return;
  here.set(0, -0.35, -1.3).applyQuaternion(camera.quaternion).add(camera.position);
  g.worldToLocal(here);
  const n = jag(POINTS, there.x, there.y, there.z, here.x, here.y, here.z, 0.14, 5);
  const k = Math.min(1, fight.foeBolt / 0.2);
  fx.lines.line(
    POINTS,
    n,
    () => 0.8,
    0.18,
    0.35,
    1,
    () => 1.2 * k
  );
  fx.lines.line(
    POINTS,
    n,
    () => 0.18,
    0.8,
    0.9,
    1,
    () => 5 * k
  );
}

/** What the altar's doing, all fight, and more while he's at it: lightning off it to the saints in the wall, across the whole pit; bolts out of the rose window to its tip. */
function drawAltar(s: S, fx: Fx, dt: number) {
  const at = fight.foe === 'altar' || fight.foe === 'gantryIn' || fight.foe === 'pivotBack';
  const c0 = { x: ring.cx, y: ring.data.z_L1, z: -ring.cy };
  s.sainIn -= dt;
  if (s.sainIn <= 0) {
    s.sainIn = at ? rnd(0.5, 1.4) : rnd(1.4, 3.6);
    // (The statues stand every 22.5 degrees or so, up the wall.)
    const a = Math.floor(rnd(0, 16)) * ((2 * Math.PI) / 16);
    const fromA = a + rnd(-0.5, 0.5);
    s.saint.push({
      x0: c0.x + Math.cos(fromA) * 24,
      y0: c0.y + rnd(40, 110),
      z0: c0.z + Math.sin(fromA) * 24,
      x1: c0.x + Math.cos(a) * 232,
      y1: c0.y + rnd(62, 100),
      z1: c0.z + Math.sin(a) * 232,
      life: rnd(0.16, 0.34),
    });
  }
  for (let i = s.saint.length - 1; i >= 0; i--) {
    const b = s.saint[i];
    b.life -= dt;
    if (b.life <= 0) {
      s.saint.splice(i, 1);
      continue;
    }
    const n = jag(POINTS, b.x0, b.y0, b.z0, b.x1, b.y1, b.z1, 0.16, 6);
    fx.lines.line(
      POINTS,
      n,
      () => 1.6,
      0.14,
      0.3,
      1,
      () => 1.1
    );
    fx.lines.line(
      POINTS,
      n,
      () => 0.4,
      0.7,
      0.85,
      1,
      () => 3.4
    );
    fx.glows.put(b.x1, b.y1, b.z1, 22, 0.3, 0.5, 1, 0.8);
  }
  // He's charging off it: a column of it from the altar's tip down to him, what says where he is over the rails between.
  if (fight.foe === 'altar' || fight.foe === 'pivotBack') {
    aimAtHim(there);
    const n = jag(POINTS, c0.x, c0.y + 158, c0.z, there.x, there.y + 6, there.z, 0.12, 5);
    fx.lines.line(
      POINTS,
      n,
      () => 1.1,
      0.14,
      0.3,
      1,
      () => 1
    );
    fx.lines.line(
      POINTS,
      n,
      () => 0.3,
      0.7,
      0.85,
      1,
      () => 3
    );
    fx.glows.put(there.x, there.y + 8, there.z, 34, 0.3, 0.5, 1, 0.55);
    fx.glows.put(there.x, there.y + 22, there.z, 12, 0.7, 0.85, 1, 1.1);
  }
  s.bigIn -= dt;
  if (s.bigIn > 0) return;
  // Every so often anyway: a bolt out of the rose window to the altar's tip. Heavenly, and terrifying.
  s.bigIn = at ? rnd(0.5, 1.1) : rnd(2.4, 5.5);
  const c = { x: ring.cx, y: ring.data.z_L1, z: -ring.cy };
  const a = rnd(0, Math.PI * 2);
  fx.strike.spawn(s.clock, c.x + Math.cos(a) * 18, c.y + 188, c.z + Math.sin(a) * 18, -Math.cos(a) * 0.1, -1, -Math.sin(a) * 0.1, 66, 32, 1, 0.8);
  burstAt(fx, s, c.x, c.y + 150, c.z, 26);
  if (at) {
    aimAtHim(there);
    fx.strike.spawn(s.clock, there.x, there.y + 40, there.z, 0, -1, 0, 44, 22, 1, 0.6);
    burstAt(fx, s, there.x, there.y, there.z, 22);
  }
}

const lockRound = { x: 0, y: 0 };
/** Where he is on the view, for the mark. */
function markHim(s: S, g: Group, camera: Camera) {
  const tall = fight.copy ? 2.2 : 22;
  const mark = s.mark;
  m4.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse);
  here.copy(fight.pos);
  g.localToWorld(here).applyMatrix4(m4);
  there.copy(fight.pos);
  there.y += tall;
  g.localToWorld(there).applyMatrix4(m4);
  // (applyMatrix4's divided by w: behind the eye, z's past 1.)
  const on = here.z < 1 && there.z < 1 && Math.abs(here.x) < 1 && here.y < 1.05 && there.y > -1.05;
  const W = window.innerWidth;
  const H = window.innerHeight;
  mark.on = on;
  mark.x = (here.x * 0.5 + 0.5) * W;
  mark.bottom = (-here.y * 0.5 + 0.5) * H;
  mark.top = (-there.y * 0.5 + 0.5) * H;
  // Off the view, which way round's nearer.
  if (!on) {
    side.copy(fight.pos);
    g.localToWorld(side);
    const toHim = side.sub(camera.position);
    forward.set(1, 0, 0).applyQuaternion(camera.quaternion);
    mark.x = toHim.dot(forward) < 0 ? -1 : W + 1;
    mark.top = mark.bottom = H / 2;
  }
  // (The lock's point keeps round him, in sight.)
  lockRound.x = mark.x;
  lockRound.y = (mark.top + mark.bottom) / 2;
  trace.centre = on ? lockRound : null;
  metal.at.x = mark.x;
  metal.at.top = mark.top;
  metal.at.bottom = mark.bottom;
  metal.at.on = on;
  // The taser's point on the view: where the arc starts.
  here.copy(bossHands.ready && bossHands.held ? bossHands.arc : handPoint(camera, -1, here)).applyMatrix4(m4);
  const inView = here.z < 1 && Math.abs(here.x) < 1 && Math.abs(here.y) < 1;
  // (Off the view, from its low left: the taser's hand's that side.)
  metal.hand.x = inView ? (here.x * 0.5 + 0.5) * W : W * 0.14;
  metal.hand.y = inView ? (-here.y * 0.5 + 0.5) * H : H * 0.96;
}
