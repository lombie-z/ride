'use client';

import { useEffect, useRef } from 'react';
import { bossCue, bossCues, CUE_EDGE, CUE_SECONDS, updateBossCue } from '@/lib/boss-cue';

// The boss's first-time word (lib/boss-cue.ts): the memory lock's cue (components/memory-overlay.tsx), a band across the view and the word decrypting in it, with nothing under it.
// Up high, clear of the middle where the fight's own overlays are. Never takes a press.

const GREEN = '#5dff8f';
const WHITE = '#eafff0';
const SPARK = '#b6ffcb';

const hash = (n: number) => {
  const h = Math.sin(n * 127.1 + 3.7) * 43758.5453;
  return h - Math.floor(h);
};
const ease = (t: number) => t * t * (3 - 2 * t);

export function BossCueOverlay() {
  const blocks = useRef<HTMLCanvasElement>(null);
  const lettering = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    let raf = 0;
    let last = performance.now();
    let drawn = false;
    const still = window.matchMedia('(prefers-reduced-motion: reduce)');
    const print = getComputedStyle(document.documentElement).getPropertyValue('--font-print') || 'monospace';
    if (process.env.NODE_ENV === 'development') (window as unknown as { __bossCue?: unknown }).__bossCue = bossCue;

    const tick = () => {
      raf = requestAnimationFrame(tick);
      const stamp = performance.now();
      const dt = Math.min(0.05, (stamp - last) / 1000);
      last = stamp;
      updateBossCue(dt);
      const el = blocks.current;
      const textEl = lettering.current;
      const g = el?.getContext('2d');
      const text = textEl?.getContext('2d');
      if (!el || !textEl || !g || !text) return;
      const word = bossCues.word;
      if (!word) {
        if (drawn) {
          g.clearRect(0, 0, el.width, el.height);
          text.clearRect(0, 0, textEl.width, textEl.height);
          drawn = false;
        }
        return;
      }
      drawn = true;
      const W = window.innerWidth;
      const H = window.innerHeight;
      const pixel = Math.min(W, H) < 500 ? 3 : 4;
      const textPx = pixel === 3 ? 1 : 2;
      const w = Math.ceil(W / pixel);
      const h = Math.ceil(H / pixel);
      const tw = Math.ceil(W / textPx);
      const th = Math.ceil(H / textPx);
      if (el.width !== w || el.height !== h) {
        el.width = w;
        el.height = h;
      }
      if (textEl.width !== tw || textEl.height !== th) {
        textEl.width = tw;
        textEl.height = th;
      }
      g.clearRect(0, 0, w, h);
      text.clearRect(0, 0, tw, th);

      const u = bossCues.t;
      const calm = still.matches;
      const open = calm ? 1 : ease(Math.min(1, u / CUE_EDGE)) * ease(Math.min(1, (CUE_SECONDS - u) / CUE_EDGE));
      const wordCss = Math.min(Math.max(15, Math.min(22, W / 40)) * 3.4, W * 0.14);
      const body = wordCss / pixel + 12;
      const tall = Math.round(body * open);
      // (TAKE's up over the offered weapons, so it sits above them. FIRE and BREAK come up with their first circles, which stand round him
      // in the view's top half: those two sit below, over the road.)
      const cy = Math.round(h * (word === 'TAKE' ? 0.1 : word === 'FIRE' || word === 'BREAK' ? 0.64 : 0.27));
      // (Under three rows it's no band, just a green line across the view as it opens or shuts.)
      if (tall >= 3) {
        const y0 = Math.round(cy - tall / 2);
        g.fillStyle = 'rgba(1, 6, 3, 0.9)';
        g.fillRect(0, y0, w, tall);
        g.fillStyle = 'rgba(0, 0, 0, 0.3)';
        for (let y = y0; y < y0 + tall; y += 2) g.fillRect(0, y, w, 1);
        g.fillStyle = GREEN;
        g.fillRect(0, y0, w, 1);
        g.fillRect(0, y0 + tall - 1, w, 1);
        // Blocks of light running out along its edges.
        if (!calm) {
          g.fillStyle = SPARK;
          for (let i = 0; i < 6; i++) {
            const run = ((u * (0.5 + hash(i) * 0.7) + hash(i * 3.3)) % 1) * (w / 2);
            const edge = i % 2 ? y0 : y0 + tall - 2;
            g.fillRect(Math.round(w / 2 + run), edge, 3, 2);
            g.fillRect(Math.round(w / 2 - run - 3), edge, 3, 2);
          }
        }
      }
      if (open > 0.6 && tall >= 3) {
        // Its letters settling one by one, in the band's first half.
        const settled = calm ? word.length : Math.floor(Math.min(1, Math.max(0, (u - 0.04) / (CUE_SECONDS * 0.26))) * word.length);
        const shown = [...word].map((c, i) => (i < settled ? c : '#%/=+*'[Math.floor(hash(i + Math.floor(u * 22)) * 6)])).join('');
        const font = Math.round(wordCss / textPx);
        text.font = `${font}px ${print}`;
        text.textAlign = 'center';
        text.textBaseline = 'middle';
        text.lineJoin = 'round';
        text.lineWidth = Math.max(3, font * 0.34);
        text.strokeStyle = 'rgba(0, 8, 3, 0.95)';
        const X = tw / 2;
        const Y = (cy * pixel) / textPx;
        text.strokeText(shown, X, Y);
        text.fillStyle = settled >= word.length ? WHITE : GREEN;
        text.fillText(shown, X, Y);
      }
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, []);

  return (
    <>
      <canvas ref={blocks} aria-hidden className="pointer-events-none fixed inset-0 z-[14] h-full w-full [image-rendering:pixelated]" />
      <canvas ref={lettering} aria-hidden className="pointer-events-none fixed inset-0 z-[14] h-full w-full [image-rendering:pixelated]" />
    </>
  );
}
