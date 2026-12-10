'use client';

import dynamic from 'next/dynamic';
import { useCallback, useEffect, useState } from 'react';
import { BossCredits } from '@/components/boss-credits';
import { BossCueOverlay } from '@/components/boss-cue-overlay';
import { LoadingScreen, useLoadingLook } from '@/components/loading-screen';
import { MemoryOverlay } from '@/components/memory-overlay';
import { RhythmOverlay } from '@/components/rhythm-overlay';
import { RideButton } from '@/components/ride-button';
import { SmoothScroll } from '@/components/smooth-scroll';
import { Ticket } from '@/components/ticket';
import { TraceOverlay } from '@/components/trace-overlay';

// three.js and the model load in the browser after the page is up; the overlay holds the hero still until then.
const JourneyCanvas = dynamic(() => import('@/components/three/journey-canvas'), { ssr: false });

export function Journey() {
  const look = useLoadingLook();
  const [ready, setReady] = useState(false);
  const [progress, setProgress] = useState(0);
  const onReady = useCallback(() => setReady(true), []);
  const onProgress = useCallback((p: number) => setProgress(p), []);

  // No scrolling until the journey is in (the camera would jump).
  useEffect(() => {
    document.documentElement.style.overflow = ready ? '' : 'hidden';
  }, [ready]);

  return (
    <>
      <JourneyCanvas onReady={onReady} onProgress={onProgress} />
      {ready && <SmoothScroll />}
      {look === 'b' ? <Ticket printing={ready ? 1 : progress / 100} /> : ready && <Ticket />}
      {ready && <RhythmOverlay />}
      {ready && <TraceOverlay />}
      {ready && <MemoryOverlay />}
      {ready && <BossCueOverlay />}
      {ready && <BossCredits />}
      {ready && <RideButton />}
      {/* Loading: the hero's still and how far it's got (components/loading-screen.tsx); it lifts once the model is in and its shaders are ready. */}
      <LoadingScreen look={look} progress={progress} ready={ready} />
    </>
  );
}
