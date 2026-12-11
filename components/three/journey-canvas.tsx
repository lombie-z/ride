'use client';

import { PerformanceMonitor, SoftShadows, useProgress } from '@react-three/drei';
import { Canvas, useFrame, useThree } from '@react-three/fiber';
import { type RefObject, Suspense, useCallback, useEffect, useRef, useState } from 'react';
import type { Material, Mesh } from 'three';
import { BEATS, devFlag as flag, isLightDevice, journey, landingAt, pixelSize, warm } from '@/lib/journey';
import { ride } from '@/lib/ride';
import { Bike } from './bike';
import { Biome } from './biome';
import { BossScene } from './boss-scene';
import { City } from './city';
import { CoreDoors } from './core-doors';
import { DriveStreet } from './drive';
import { Effects, rehearsal } from './effects';
import { HoloMap } from './holomap';
import { JourneyCamera } from './journey-camera';
import { loadingValue, onLoading, setStage } from './loading-progress';
import { PortalLoader } from './portal';
import { precompile, REHEARSE_PRESS, warmDraw } from './precompile';
import { SectionFx } from './section-fx';
import { Sky } from './sky';
import { StartAt } from './start-at';
import { Weather } from './weather';
import { ZoneCityLoader } from './zone-city';

/** The loading screen's progress (0-100): the downloads, every shader linked, the tour (components/three/loading-progress.ts). */
function Progress({ onProgress }: { onProgress: (progress: number) => void }) {
  // (Subscribed outside React's render and passed on a tick later: the loader reports progress while the models'
  // components are rendering, and updating another component then is an error.)
  useEffect(() => {
    let live = true;
    const pass = () => queueMicrotask(() => live && onProgress(loadingValue() * 100));
    setStage('download', useProgress.getState().progress / 100);
    const stopDownloads = useProgress.subscribe((s) => setStage('download', s.progress / 100));
    const stopLoading = onLoading(pass);
    pass();
    return () => {
      live = false;
      stopDownloads();
      stopLoading();
    };
  }, [onProgress]);
  return null;
}

/**
 * Before the loading screen lifts, a tour of the scroll: the camera is stood at views along it, a few frames each, so every
 * shader the first scroll will want (the post effects switching in and out, the mirror, the pixel resolution) is made
 * and every frame's first draw is done while nobody's watching, rather than mid-scroll.
 */
const STOPS = [0, 0.03, 0.06, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.78, 0.85, 0.95, 1];
const HOLD = 3;
function Tour({ onDone }: { onDone: () => void }) {
  const { gl, scene, camera } = useThree();
  const at = useRef({ i: 0, held: 0, tail: 0, mount: 0, pieces: null as [Mesh, 0 | 1][] | null, kicked: false });
  // (Left mid-rehearsal, the post would stay as the rehearsal had it.)
  useEffect(
    () => () => {
      rehearsal.mount = false;
      rehearsal.speed = false;
    },
    []
  );
  useFrame(() => {
    const s = at.current;
    // Their programs are started together as the tour begins, to be linked by the time they're drawn.
    if (REHEARSE_PRESS && !s.kicked) {
      s.kicked = true;
      scene.traverse((o) => {
        const m = o as Mesh;
        if (m.isMesh && (/^Hands/.test((m.material as Material | undefined)?.name ?? '') || /^(Drive|StreetRiders|Pod)/.test(m.name)))
          precompile(gl, m, camera, scene).catch(() => {});
      });
    }
    if (s.i < STOPS.length) {
      warm.at = STOPS[s.i];
      if (++s.held >= HOLD) {
        s.held = 0;
        s.i++;
        setStage('tour', s.i / (STOPS.length + 1));
      }
      return;
    }
    // Then the landing as the press has it (components/three/precompile.ts, REHEARSE_PRESS): what the press and the first seconds of the
    // ride draw first, once each, a frame each (the street and its riders into the post's buffer and the mirror's 4x one, the hands
    // into the post's), then the lens blurring out, then the speed blur coming in, so none of it is first made at the press.
    if (REHEARSE_PRESS) {
      if (!s.pieces) {
        s.pieces = [];
        scene.traverse((o) => {
          const m = o as Mesh;
          if (!m.isMesh) return;
          if (/^Hands/.test((m.material as Material | undefined)?.name ?? '')) s.pieces?.push([m, 0]);
          else if (/^(Drive|StreetRiders|Pod)/.test(m.name)) s.pieces?.push([m, 0], [m, 1]);
        });
      }
      const piece = s.pieces.shift();
      if (piece) {
        warmDraw(gl, scene, camera, piece[0], piece[1]);
        return;
      }
      if (s.mount < 2 * HOLD) {
        warm.at = 1;
        rehearsal.mount = true;
        rehearsal.speed = s.mount >= HOLD;
        s.mount++;
        return;
      }
      rehearsal.mount = false;
      rehearsal.speed = false;
    }
    // Back on the hero a few frames, so it's what's on screen as the loading screen lifts.
    warm.at = null;
    if (++s.tail >= 6) {
      setStage('tour', 1);
      onDone();
    }
  }, -3);
  return null;
}

// Without the effect composer something still has to render (the outline pass's positive-priority frame callback
// turns off R3F's own rendering).
function Render() {
  useFrame(({ gl, scene, camera }) => gl.render(scene, camera), 1);
  return null;
}

/**
 * Shadows are the most expensive thing drawn (the sun's map covers the whole canyon), so they're redrawn only when
 * something they depend on has moved: while the camera's travelling (the lights follow the journey), and otherwise
 * every few frames for the swaying reeds and drifting toy.
 */
function ShadowBudget() {
  const last = { frame: -1, tick: 0 };
  useFrame(({ gl }) => {
    gl.shadowMap.autoUpdate = false;
    const moving = Math.abs(journey.frame - last.frame) > 0.05;
    last.frame = journey.frame;
    last.tick = (last.tick + 1) % 60;
    // The hero's toy idles (its letters bob), so its small map redraws often; on the way down nothing near the camera
    // casts a visible shadow, so a few times a second; at the landing everything in the sun's map stands still (the
    // bike parked, the drips cast none), so once a second; riding, the bike leaves the map behind, so never.
    const riding = ride.drive.s > 1 || ride.mount > 0.5;
    const every = journey.frame < BEATS.open ? 4 : landingAt(journey.frame) < 0.99 ? (moving ? 6 : 30) : 60;
    if (!riding && (last.tick % every === 0 || (moving && journey.frame < BEATS.open))) gl.shadowMap.needsUpdate = true;
  }, -2);
  return null;
}

/**
 * A resolution change reallocates every render buffer (a visible hitch), so it waits until the scroll has been still
 * for half a second.
 */
function ApplyWhenStill({ wanted, dpr, setDpr }: { wanted: RefObject<number>; dpr: number; setDpr: (dpr: number) => void }) {
  const still = useRef({ frame: -1, since: 0 });
  useFrame(({ clock }) => {
    const s = still.current;
    if (Math.abs(journey.frame - s.frame) > 0.01) {
      s.frame = journey.frame;
      s.since = clock.elapsedTime;
    }
    if (wanted.current !== dpr && clock.elapsedTime - s.since > 0.5) setDpr(wanted.current);
  });
  return null;
}

/** Dev: the renderer on window.__renderer, for measuring draw calls and frame cost. */
function Expose() {
  useFrame(({ gl }) => {
    (window as unknown as { __renderer?: unknown; __journeyFrame?: number }).__renderer = gl;
    (window as unknown as { __journeyFrame?: number }).__journeyFrame = journey.frame;
  });
  return null;
}

/**
 * Pixel mode's resolution switch: the full-resolution render while the hero's crisp and the sweep runs over it, the
 * low one (1/pixel) once the sweep covers the screen and looks the same; back when scrolling up into the hero.
 */
function PixelSwitch({ pixel, dpr, full, setDpr }: { pixel: number; dpr: number; full: number; setDpr: (dpr: number) => void }) {
  useFrame(() => {
    // (The map's panel is drawn in half the world's cell: twice the resolution while the hands are up, the world held at its
    // own by the sweep's effect, so it doesn't change.)
    const low = (ride.mapKeep.up ? 2 : 1) / pixel;
    if (dpr !== low && journey.sweep >= 0.999) setDpr(low);
    else if (dpr !== full && journey.sweep < 0.98) setDpr(full);
  });
  return null;
}

export default function JourneyCanvas({ onReady, onProgress }: { onReady: () => void; onProgress: (progress: number) => void }) {
  // No frames drawn while the shaders link behind the loading screen (a drawn frame waits on each link in turn).
  const [live, setLive] = useState(false);
  const [touring, setTouring] = useState(false);
  const done = useRef(false);
  const finish = useCallback(() => {
    if (done.current) return;
    done.current = true;
    warm.at = null;
    setTouring(false);
    onReady();
  }, [onReady]);
  const linked = useCallback(() => {
    setLive(true);
    // (No frames run in a hidden tab: report ready anyway, so it's ready when the tab comes back.)
    if (document.hidden) finish();
    else setTouring(true);
    setTimeout(finish, 60000);
  }, [finish]);
  const [sun, setSun] = useState<Mesh | null>(null);
  const [light] = useState(isLightDevice);
  const [pixel] = useState(pixelSize);
  // Resolution adapts to the machine: down toward 1 while frames are slow, back up (to the cap) when there's room. (In
  // pixel mode the hero's drawn at this and everything after at 1/pixel; see PixelSwitch.)
  const maxDpr = light ? 1.5 : 1.75;
  const [dpr, setDpr] = useState(maxDpr);
  const wanted = useRef(maxDpr);
  return (
    <Canvas
      frameloop={live ? 'always' : 'never'}
      shadows={!flag('noshadow')}
      flat
      dpr={dpr}
      gl={{ antialias: false }}
      style={{ position: 'fixed', inset: 0, pointerEvents: 'none', zIndex: 1, imageRendering: dpr < 1 ? 'pixelated' : undefined }}
    >
      <PerformanceMonitor
        bounds={(refresh) => (refresh > 90 ? [50, 90] : [40, 58])}
        onChange={({ factor }) => {
          if (pixel) return;
          wanted.current = Math.round((1 + (maxDpr - 1) * factor) * 4) / 4;
        }}
      />
      {pixel ? <PixelSwitch pixel={pixel} dpr={dpr} full={maxDpr} setDpr={setDpr} /> : <ApplyWhenStill wanted={wanted} dpr={dpr} setDpr={setDpr} />}
      <ShadowBudget />
      {!flag('nosoft') && <SoftShadows size={42} samples={light ? 6 : 10} focus={0.35} />}
      <Progress onProgress={onProgress} />
      {touring && <Tour onDone={finish} />}
      {process.env.NODE_ENV === 'development' && <Expose />}
      <JourneyCamera />
      <Sky sun={sun} />
      <Suspense fallback={null}>
        <Biome onReady={linked} onSun={setSun} />
        {!flag('nocity') && <City />}
        {!flag('noweather') && <Weather />}
        {!flag('nobike') && <Bike />}
        {!flag('nodrive') && <DriveStreet />}
        <ZoneCityLoader k={1} />
        <ZoneCityLoader k={2} />
        <ZoneCityLoader k={3} />
        <ZoneCityLoader k={4} />
        <CoreDoors />
        <PortalLoader />
        <SectionFx />
        <BossScene />
        <HoloMap />
        <StartAt />
      </Suspense>
      {flag('nofx') ? <Render /> : <Effects sun={null} pixel={pixel} />}
    </Canvas>
  );
}
