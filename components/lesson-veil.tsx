'use client';

import { useEffect, useRef } from 'react';
import { LESSON, lesson } from '@/components/ghost-pointer';

// While the ghost pointer's showing a move (components/ghost-pointer.ts `lesson`), the view's dimmed but for a patch round the ghost and what it's
// after: one thing to look at. On a coarse canvas of its own under the overlays that draw the ghosts and the games, so those stay bright; hard
// steps at the patch's edge, as the rest of the pixel look is.

/** CSS px to one of its cells. */
const CELL = 6;
/** The patch's edge: steps out from clear to the full dim, each this much further out (of the patch's radius). */
const STEPS = [0.3, 0.55, 0.8];

export function LessonVeil() {
  const canvas = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    let raf = 0;
    let drawn = false;
    const tick = () => {
      raf = requestAnimationFrame(tick);
      const el = canvas.current;
      const g = el?.getContext('2d');
      if (!el || !g) return;
      const l = lesson;
      if (l.on <= 0) {
        if (drawn) g.clearRect(0, 0, el.width, el.height);
        drawn = false;
        return;
      }
      const w = Math.ceil(window.innerWidth / CELL);
      const h = Math.ceil(window.innerHeight / CELL);
      if (el.width !== w || el.height !== h) {
        el.width = w;
        el.height = h;
      }
      drawn = true;
      g.globalCompositeOperation = 'source-over';
      g.clearRect(0, 0, w, h);
      g.fillStyle = `rgba(2, 4, 6, ${LESSON.dim * l.dim * l.on})`;
      g.fillRect(0, 0, w, h);
      // The patch: round what's after, and round the ghost on its way there, cut out in steps.
      const r = (Math.min(window.innerWidth, window.innerHeight) * LESSON.clear) / CELL;
      g.globalCompositeOperation = 'destination-out';
      for (let s = STEPS.length; s >= 0; s--) {
        const out = s === 0 ? 1 : 1 + STEPS[s - 1];
        g.fillStyle = `rgba(0, 0, 0, ${s === 0 ? 1 : 1 / (s + 1)})`;
        g.beginPath();
        g.arc(Math.round(l.tx / CELL), Math.round(l.ty / CELL), r * out, 0, Math.PI * 2);
        g.arc(Math.round(l.x / CELL), Math.round(l.y / CELL), r * LESSON.ghost * out, 0, Math.PI * 2);
        g.fill();
      }
      g.globalCompositeOperation = 'source-over';
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, []);

  return <canvas ref={canvas} aria-hidden className="pointer-events-none fixed inset-0 z-[13] h-full w-full [image-rendering:pixelated]" />;
}
