'use client';

import { useEffect, useRef } from 'react';
import { drawGhostPointer, drawGhostPress, fingerPoints, GHOST_CLICK, ghostTurn, showLesson } from '@/components/ghost-pointer';
import { PIXEL } from '@/components/trace-looks/shared';
import { podHint } from '@/lib/pod-hint';
import { ride } from '@/lib/ride';
import { SLING, sling, slingDrag } from '@/lib/sling';
import { spark } from '@/lib/spark';

// The green city's sparks (lib/spark.ts) have one thing to show: a tap catches the rider about to shed one. The first time a rider hangs alongside
// the ghost pointer comes in and taps it (and the catch is real, so the spark's seen coming at once); and every tap that catches gets a ripple.
// And the pod, lit and not pressed for a moment: the ghost comes and presses that too (and its press is the launch).
// And in the desert, the pod's slingshot (lib/sling.ts): the ghost presses it, draws it back down the screen and lets go.
// On a canvas of its own over the scene, as the trace's is: the motion blur would smear it.

const GHOST_INK = '#9dff7a';
const SAND_INK = '#ffb45e';
const HINT_INK = '#ffeed6';
/** How far off the rider the ghost starts from (CSS px at 720 tall: down and back along the road, toward the bike). */
const FROM = [-150, 140] as const;
/** And off the pod: up and to the side, out of the scene. */
const POD_FROM = [110, -130] as const;

/** The desert's: to the rocket, down on it, drawn back down the screen as far as a full draw goes, let go. */
function drawSling(g: CanvasRenderingContext2D) {
  const t = sling.teach;
  const u = Math.min(1.4, Math.max(0.6, Math.min(window.innerWidth, window.innerHeight) / 720));
  const b = ride.boostScreen;
  // (Where it was pressed: the rocket's own place, less how far the draw's taken it since.)
  const drag = slingDrag(b.y) * ride.drive.draw;
  const k = Math.min(1, t / SLING.there);
  const e = k * k * (3 - 2 * k);
  const x = b.x + POD_FROM[0] * u * (1 - e);
  const y = b.y + POD_FROM[1] * u * (1 - e) + (t >= SLING.down ? drag : 0);
  const alpha = t < 0.2 ? t / 0.2 : t > SLING.letGo ? Math.max(0, 1 - (t - SLING.letGo) / (SLING.gone - SLING.letGo)) : 1;
  const down = t >= SLING.down && t < SLING.letGo;
  showLesson(x, y, b.x, b.y);
  const finger = fingerPoints();
  // (How far it's been drawn, as a dotted line from where it was pressed.)
  if (down && drag > 4) {
    g.globalAlpha = 0.8 * alpha;
    g.fillStyle = SAND_INK;
    for (let d = 0; d < drag - 6; d += 8) g.fillRect(Math.round(x / PIXEL) - 1, Math.round((y - drag + d) / PIXEL), 2, 2);
    g.globalAlpha = 1;
  }
  drawGhostPress(g, x / PIXEL, y / PIXEL, t - SLING.down);
  drawGhostPress(g, x / PIXEL, y / PIXEL, t - SLING.letGo);
  drawGhostPointer(g, x / PIXEL, y / PIXEL, down ? 'down' : finger || k >= 1 ? 'over' : 'move', 0.92 * alpha, finger, SAND_INK);
}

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
      const ghost = spark.teach >= 0 || spark.press >= 0 || sling.teach >= 0 || podHint.teach >= 0;
      const since = (performance.now() - spark.pressed.at) / 1000;
      const rippling = since >= 0 && since < 0.22;
      if (!ghost && !rippling && !dirty) return;
      g.clearRect(0, 0, w, h);
      dirty = ghost || rippling;
      if (rippling) drawGhostPress(g, spark.pressed.x / PIXEL, spark.pressed.y / PIXEL, since);
      if (!ghost) return;
      if (sling.teach >= 0) {
        drawSling(g);
        return;
      }
      // (On the pod: the green city's own press of the lit one, or a later zone's never pressed.)
      const hint = spark.press < 0 && podHint.teach >= 0;
      const pod = spark.press >= 0 || hint;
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
      const turn = ghostTurn(
        hint ? podHint.teach : pod ? spark.press : spark.teach,
        x + (from[0] * u) / PIXEL,
        y + (from[1] * u) / PIXEL,
        x,
        y,
        12,
        GHOST_CLICK
      );
      if (!turn) return;
      showLesson(turn.x * PIXEL, turn.y * PIXEL, at.x, at.y);
      const finger = fingerPoints();
      drawGhostPointer(g, turn.x, turn.y, finger ? (turn.down ? 'down' : 'over') : turn.pose, 0.92 * turn.alpha, finger, hint ? HINT_INK : GHOST_INK);
      drawGhostPress(g, x, y, turn.since);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, []);

  return <canvas ref={canvas} aria-hidden className="pointer-events-none fixed inset-0 z-[14] h-full w-full [image-rendering:pixelated]" />;
}
