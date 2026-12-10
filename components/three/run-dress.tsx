'use client';

import { useFrame, useThree } from '@react-three/fiber';
import { useEffect, useRef } from 'react';
import { type AnimationAction, AnimationMixer, type Group, type Material, type Mesh, type MeshStandardMaterial, type Object3D } from 'three';
import { boss, bossGroup } from '@/lib/boss';
import { bossSound } from '@/lib/boss-audio';
import { playSectionSound } from '@/lib/section-audio';
import { setSpiralAir } from '@/lib/sections';
import { Flip } from './boss-flip';
import { gltf } from './core-sections';
import { precompile } from './precompile';

// What happens on the alarm spiral besides the gates and traps (art/boss/run_plan.py, public/models/boss/run_dress.json): pipes blowing and sparks at their places as the ride comes, the
// stairwell's beams and shutters and falling chunks scrubbed by the road, and the failing lamps. Nothing here touches the road or the hazards, boss-run.tsx's.

type Dress = {
  steam: { s: number; at: number[]; dir: number[] }[];
  sparks: { s: number; at: number[] }[];
  moves: { asset: string; at: number[]; yaw: number; from: number; to: number }[];
  air?: { s: number; haze: string; near: number; far: number; light: string; fill: number }[];
};
type Mover = { asset: string; root: Object3D; mixer: AnimationMixer; action: AnimationAction; from: number; to: number; last: number; hit: boolean };
type Held = { dress: Dress; holder: Group; sparks: Flip; steam: Flip; movers: Mover[]; flick: MeshStandardMaterial[]; from: number; to: number; u: number };

/** Metres ahead of the rider a jet or sparks goes off, to be at their height as it's there. */
const LEAD = { steam: 26, sparks: 22 };
const SOUND: Record<string, { name: string; at: number; level: number }> = {
  beam_swing: { name: 'gate-slam-1', at: 0.7, level: 0.55 },
  shutter_slam: { name: 'gate-slam-2', at: 0.6, level: 0.7 },
  debris_set: { name: 'floor-trap-1', at: 0.1, level: 0.3 },
};

/** A failing lamp's light, 0 to 1: long on, cut out in fits. */
function failing(t: number, seed: number) {
  const slow = Math.sin(t * 1.1 + seed * 2.1) + Math.sin(t * 2.3 + seed * 5.3);
  if (slow > 0.8) return 0.03;
  const fast = Math.sin(t * 29 + seed * 3.7) * Math.sin(t * 13 + seed);
  return slow > 0.3 && fast > 0 ? 0.12 : 0.8 + 0.2 * fast;
}

function dropHeld(ref: { current: Held | null }) {
  const h = ref.current;
  if (!h) return;
  ref.current = null;
  for (const m of h.movers) {
    m.mixer.stopAllAction();
    m.root.removeFromParent();
  }
  h.sparks.dispose();
  h.steam.dispose();
}

export function RunDress() {
  const gl = useThree((s) => s.gl);
  const camera = useThree((s) => s.camera);
  const world = useThree((s) => s.scene);
  const parent = useRef<Group>(null);
  const held = useRef<Held | null>(null);
  const loading = useRef(false);

  const drop = () => dropHeld(held);

  useEffect(() => () => dropHeld(held), []);

  useFrame((state) => {
    const moving = bossGroup('RunMoving');
    if (!moving || !parent.current) {
      drop();
      return;
    }
    if (!held.current && !loading.current) {
      loading.current = true;
      const holder = parent.current;
      load(gl, holder, camera, world)
        .then((h) => {
          loading.current = false;
          if (!bossGroup('RunMoving')) {
            h.sparks.dispose();
            h.steam.dispose();
            for (const m of h.movers) m.root.removeFromParent();
            return;
          }
          held.current = h;
        })
        .catch((e) => {
          loading.current = false;
          console.warn("The spiral's dressing didn't load", e);
        });
    }
    const h = held.current;
    if (!h) return;
    const clock = state.clock.elapsedTime;
    const u = boss.u;
    const was = h.u;
    h.u = u;
    h.sparks.tick(clock);
    h.steam.tick(clock);
    const here = u >= h.from - 200 && u <= h.to + 100;
    for (const m of h.movers) m.root.visible = here;
    if (!here) return;
    for (const [i, m] of h.flick.entries()) m.emissiveIntensity = (m.userData.lit as number) * failing(clock, i);
    for (const e of h.dress.steam) {
      if (was < e.s - LEAD.steam && u >= e.s - LEAD.steam) {
        h.steam.spawn(clock, e.at[0], e.at[1], e.at[2], e.dir[0], e.dir[1], e.dir[2], 11, 5.5, 0.38);
        h.steam.spawn(clock, e.at[0], e.at[1], e.at[2], e.dir[0], e.dir[1] + 0.5, e.dir[2], 8, 4.5, 0.26, 0, 0.25);
        playSectionSound('steam-burst-short', 0.7);
      }
    }
    for (const e of h.dress.sparks) {
      if (was < e.s - LEAD.sparks && u >= e.s - LEAD.sparks) {
        h.sparks.spawn(clock, e.at[0], e.at[1], e.at[2], 0, 1, 0, 8, 8, 1);
        h.sparks.spawn(clock, e.at[0], e.at[1], e.at[2], 0, 1, 0, 6, 6, 0.8, 0, 0.22);
      }
    }
    for (const m of h.movers) {
      const t = Math.min(1, Math.max(0, (u - m.from) / (m.to - m.from)));
      if (m.asset === 'debris_set') m.root.visible = t > 0 && t < 1;
      const sound = SOUND[m.asset];
      if (sound && !m.hit && t >= sound.at) {
        m.hit = true;
        if (m.last >= 0) bossSound(sound.name, { level: sound.level });
      }
      if (t !== m.last) {
        m.last = t;
        m.action.time = t * m.action.getClip().duration;
        m.mixer.update(0);
      }
    }
  });

  return <group ref={parent} />;
}

async function load(
  gl: Parameters<typeof precompile>[0],
  holder: Group,
  camera: Parameters<typeof precompile>[2],
  world: Parameters<typeof precompile>[3]
): Promise<Held> {
  const dress: Dress = await fetch('/models/boss/run_dress.json').then((r) => (r.ok ? r.json() : { steam: [], sparks: [], moves: [] }));
  setSpiralAir(dress.air ?? []);
  const names = [...new Set(dress.moves.map((m) => m.asset))];
  const assets = new Map(await Promise.all(names.map(async (n) => [n, await gltf().loadAsync(`/models/sections/${n}.glb`)] as const)));
  const movers: Mover[] = [];
  for (const e of dress.moves) {
    const a = assets.get(e.asset);
    if (!a) continue;
    const root = a.scene.clone(true);
    root.position.set(e.at[0], e.at[1], e.at[2]);
    root.rotation.y = e.yaw;
    holder.add(root);
    const mixer = new AnimationMixer(root);
    const action = mixer.clipAction(a.animations[0]);
    action.play();
    action.paused = true;
    movers.push({ asset: e.asset, root, mixer, action, from: e.from, to: e.to, last: -1, hit: false });
  }
  const sparks = new Flip('sparks-burst', 24, gl, 8, 9);
  const steam = new Flip('steam-jet', 12, gl, 7, 7);
  holder.add(sparks.mesh, steam.mesh);
  await Promise.all([sparks.ready, steam.ready]);
  await precompile(gl, holder, camera, world).catch(() => {});
  const flick = new Set<MeshStandardMaterial>();
  bossGroup('Run')?.traverse((o) => {
    const m = (o as Mesh).material as (Material & MeshStandardMaterial) | undefined;
    if (m?.name?.includes('Flick')) {
      m.userData.lit ??= m.emissiveIntensity;
      flick.add(m);
    }
  });
  const all = [...dress.steam, ...dress.sparks].map((e) => e.s);
  return {
    dress,
    holder,
    sparks,
    steam,
    movers,
    flick: [...flick],
    from: Math.min(...all, Number.POSITIVE_INFINITY),
    to: Math.max(...all, 0),
    u: Number.NEGATIVE_INFINITY,
  };
}
