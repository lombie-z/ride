'use client';

import { useEffect, useRef } from 'react';
import { drawGhostPointer, drawGhostPress, fingerPoints, GHOST_CLICK, ghostTurn } from '@/components/ghost-pointer';
import { PIXEL } from '@/components/trace-looks/shared';
import { ride } from '@/lib/ride';
import { spark } from '@/lib/spark';

// The green city's sparks (lib/spark.ts) have one thing to show: a tap catches the rider about to shed one. The first time a rider hangs alongside
// the ghost pointer comes in and taps it (and the catch is real, so the spark's seen coming at once); and every tap that catches gets a ripple.
// And the pod, lit and not pressed for a moment: the ghost comes and presses that too (and its press is the launch).
// On a canvas of its own over the scene, as the trace's is: the motion blur would smear it.

const GHOST_INK = '#9dff7a';
/** How far off the rider the ghost starts from (CSS px at 720 tall: down and back along the road, toward the bike). */
const FROM = [-150, 140] as const;
/** And off the pod: up and to the side, out of the scene. */
const POD_FROM = [110, -130] as const;

export function SparkOverlay() {
  const canvas = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    let raf = 0;
    let dirty = false;
    // (Where the ghost's rider was last seen, for after the catch has taken it from the target.)
    const at = { x: 0, y: 0 };
    const tick = () => {
      raf = requestAnimationFrame(tick);
      const el = canvas.current;
      const g = el?.getContext('2d');
      if (!el || !g) return;
      const w = Math.ceil(window.innerWidth / PIXEL);
      const h = Math.ceil(window.innerHeight / PIXEL);
      if (el.width !== w || el.height !== h) {
        el.width = w;
        el.height = h;
      }
      const ghost = spark.teach >= 0 || spark.press >= 0;
      const since = (performance.now() - spark.pressed.at) / 1000;
      const rippling = since >= 0 && since < 0.22;
      if (!ghost && !rippling && !dirty) return;
      g.clearRect(0, 0, w, h);
      dirty = ghost || rippling;
      if (rippling) drawGhostPress(g, spark.pressed.x / PIXEL, spark.pressed.y / PIXEL, since);
      if (!ghost) return;
      const pod = spark.press >= 0;
      if (pod) {
        at.x = ride.boostScreen.x;
        at.y = ride.boostScreen.y;
      } else if (spark.target.live) {
        at.x = spark.target.x;
        at.y = spark.target.y;
      }
      const u = Math.min(1.4, Math.max(0.6, Math.min(window.innerWidth, window.innerHeight) / 720));
      const x = at.x / PIXEL;
      const y = at.y / PIXEL;
      const from = pod ? POD_FROM : FROM;
      const turn = ghostTurn(pod ? spark.press : spark.teach, x + (from[0] * u) / PIXEL, y + (from[1] * u) / PIXEL, x, y, 12, GHOST_CLICK);
      if (!turn) return;
      const finger = fingerPoints();
      drawGhostPointer(g, turn.x, turn.y, finger ? (turn.down ? 'down' : 'over') : turn.pose, 0.92 * turn.alpha, finger, GHOST_INK);
      drawGhostPress(g, x, y, turn.since);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, []);

  return <canvas ref={canvas} aria-hidden className="pointer-events-none fixed inset-0 z-[14] h-full w-full [image-rendering:pixelated]" />;
}
