'use client';

import { type CSSProperties, useEffect, useRef, useState } from 'react';
import { GLYPH_W, pixelText } from '@/components/trace-looks/shared';
import { heroStageSize } from '@/lib/journey';
import { cn } from '@/lib/utils';

// What shows while the heavy things load: the blog's plaster and the planter's still, which the live hero then replaces
// in the same place, and one of three ways of showing how far it's got (`?loading=a|b|c`). The progress is real: the
// downloads, every shader linked, a tour of the scroll (components/three/loading-progress.ts), never a timer; what's shown
// eases toward it and never ahead. No CSS animation here waits on the main thread, which is busy linking shaders: the
// bar, the number and the pool are drawn small and scaled up, and move on the compositor where they can.
//   a  Oil: a pool of the planter's black rises under it, its falls running into it, the number in the pool.
//   b  Ticket: the ticket in the corner (components/ticket.tsx) is printed as it loads, a green print head wiping across.
//   c  Sweep: the site's pixel sweep played as the bar: black pixels take the page from the bottom left, then clear off the hero.

export type LoadingLook = 'a' | 'b' | 'c';
export const DEFAULT_LOADING: LoadingLook = 'c';

/** `?loading=` (read once, in the browser), else the default. */
export function useLoadingLook() {
  const [look, setLook] = useState<LoadingLook>(DEFAULT_LOADING);
  useEffect(() => {
    const wanted = new URLSearchParams(window.location.search).get('loading');
    if (wanted === 'a' || wanted === 'b' || wanted === 'c') setLook(wanted);
  }, []);
  return look;
}

const PLASTER = [245, 242, 237] as const;
const OIL = '#0b0b0d';
const SHEEN = '#2b2b30';
const PHOSPHOR = [128, 255, 112] as const;

const useCalm = () => {
  const [calm, setCalm] = useState(false);
  useEffect(() => setCalm(window.matchMedia('(prefers-reduced-motion: reduce)').matches), []);
  return calm;
};

/** What's shown (0 to 1): eased toward the real progress and never past it; all of it at once when calm. */
function useShown(progress: number, calm: boolean) {
  const target = useRef(0);
  const shown = useRef(0);
  target.current = progress / 100;
  if (calm) shown.current = target.current;
  return { target, shown };
}

const hash = (x: number, y: number) => {
  const h = Math.sin(x * 127.1 + y * 311.7) * 43758.5453;
  return h - Math.floor(h);
};

/** A canvas of whole cells, `cell` CSS px each, kept to its box and shown pixelated. `draw` runs every frame. */
function useCells(
  box: React.RefObject<HTMLCanvasElement | null>,
  cell: () => number,
  draw: (g: CanvasRenderingContext2D, cols: number, rows: number, t: number, dt: number) => boolean | undefined
) {
  const drawRef = useRef(draw);
  drawRef.current = draw;
  const cellRef = useRef(cell);
  cellRef.current = cell;
  useEffect(() => {
    const el = box.current;
    if (!el) return;
    const g = el.getContext('2d') as CanvasRenderingContext2D;
    let raf = 0;
    let last = performance.now();
    let size = '';
    const tick = (now: number) => {
      raf = requestAnimationFrame(tick);
      const c = cellRef.current();
      const cols = Math.ceil(el.clientWidth / c);
      const rows = Math.ceil(el.clientHeight / c);
      if (!cols || !rows) return;
      if (size !== `${cols}x${rows}`) {
        size = `${cols}x${rows}`;
        el.width = cols;
        el.height = rows;
      }
      const dt = Math.min(0.1, (now - last) / 1000);
      last = now;
      drawRef.current(g, cols, rows, now / 1000, dt);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [box]);
}

/** The planter's still, in the live hero's own box so the one replaces the other without a move; its square edge feathered into the plaster. */
function Still({ show = true }: { show?: boolean }) {
  const img = useRef<HTMLImageElement>(null);
  const [loaded, setLoaded] = useState(false);
  // (It may have arrived before this hydrated.)
  useEffect(() => {
    if (img.current?.complete) setLoaded(true);
  }, []);
  const [size, setSize] = useState<number | null>(null);
  useEffect(() => {
    const fit = () => setSize(heroStageSize(window.innerWidth, window.innerHeight));
    fit();
    window.addEventListener('resize', fit);
    return () => window.removeEventListener('resize', fit);
  }, []);
  return (
    // biome-ignore lint/performance/noImgElement: a fixed-size still; next/image adds nothing here.
    <img
      ref={img}
      src="/images/3d/micro-biome.webp"
      alt=""
      fetchPriority="high"
      onLoad={() => setLoaded(true)}
      className={cn(
        'absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 object-contain transition-opacity duration-500 ease-out',
        loaded && show ? 'opacity-100' : 'opacity-0'
      )}
      style={{
        width: size ?? 'min(calc(min(640px, 100vw) - 48px), 72svh)',
        aspectRatio: '1',
        maskImage: 'radial-gradient(closest-side, #000 86%, transparent 100%)',
        WebkitMaskImage: 'radial-gradient(closest-side, #000 86%, transparent 100%)',
      }}
    />
  );
}

/** The pool's height, in CSS px: from the bottom of the still's box (its falls end there) to the bottom of the page. */
const poolHeight = () => {
  const w = window.innerWidth;
  const h = window.innerHeight;
  return Math.round(h - (h / 2 + heroStageSize(w, h) / 2) + 26);
};

function Oil({ progress, ready, calm }: { progress: number; ready: boolean; calm: boolean }) {
  const box = useRef<HTMLCanvasElement>(null);
  const { target, shown } = useShown(progress, calm);
  const [height, setHeight] = useState(180);
  useEffect(() => {
    const fit = () => setHeight(poolHeight());
    fit();
    window.addEventListener('resize', fit);
    return () => window.removeEventListener('resize', fit);
  }, []);
  const readyRef = useRef(ready);
  readyRef.current = ready;
  useCells(
    box,
    () => (window.innerWidth < 640 ? 5 : 6),
    (g, cols, rows, t, dt) => {
      if (!calm) shown.current += (target.current - shown.current) * Math.min(1, dt * 4);
      const level = readyRef.current ? Math.max(shown.current, 0.999) : shown.current;
      const base = 13;
      const rise = base + level * (rows - base - 3);
      g.clearRect(0, 0, cols, rows);
      for (let x = 0; x < cols; x++) {
        // (Two slow swells, and a ripple that runs out from the planter's falls at the middle.)
        const swell = calm
          ? 0
          : Math.sin(x * 0.31 + t * 1.5) * 0.8 +
            Math.sin(x * 0.11 - t * 0.8) * 1.2 +
            Math.sin(Math.abs(x - cols / 2) * 0.5 - t * 3) * 0.6 * Math.min(1, level * 4);
        const top = Math.max(0, Math.round(rows - rise + swell));
        g.fillStyle = SHEEN;
        g.fillRect(x, top, 1, 1);
        g.fillStyle = OIL;
        g.fillRect(x, top + 1, 1, rows - top);
      }
      const text = String(Math.round(Math.min(1, level) * 100));
      pixelText(g, text, (cols - text.length * GLYPH_W + 1) / 2, rows - 10, `rgb(${PLASTER.join(',')})`);
      return true;
    }
  );
  return (
    <canvas
      ref={box}
      className={cn(
        'absolute right-0 bottom-0 left-0 w-full [image-rendering:pixelated]',
        !calm && 'transition-transform duration-700 ease-in',
        ready && !calm && 'translate-y-full'
      )}
      style={{ height }}
    />
  );
}

/** Every cell's turn in the sweep: from the bottom left first, ragged (components/ticket.tsx's, and the scene's). */
const order = (x: number, y: number, cols: number, rows: number) => 0.55 * hash(x, y) + 0.45 * ((x / cols + (1 - y / rows)) / 2);

function Sweep({ progress, ready, calm, onGone }: { progress: number; ready: boolean; calm: boolean; onGone: () => void }) {
  const box = useRef<HTMLCanvasElement>(null);
  const { target, shown } = useShown(progress, calm);
  const clearing = useRef(0);
  const readyRef = useRef(ready);
  readyRef.current = ready;
  const gone = useRef(false);
  const image = useRef<{ w: number; h: number; data: ImageData; order: Float32Array } | null>(null);
  useCells(
    box,
    () => (window.innerWidth < 640 ? 6 : 7),
    (g, cols, rows, _t, dt) => {
      if (!calm) shown.current += (target.current - shown.current) * Math.min(1, dt * 4);
      // The pixels have taken the whole page before they clear off the hero: the loader's not done till then.
      const covered = shown.current > 0.995;
      if (readyRef.current && covered) clearing.current = Math.min(1.05, clearing.current + dt / (calm ? 0.01 : 0.7));
      let im = image.current;
      if (!im || im.w !== cols || im.h !== rows) {
        const o = new Float32Array(cols * rows);
        for (let y = 0; y < rows; y++) for (let x = 0; x < cols; x++) o[y * cols + x] = order(x, y, cols, rows);
        im = image.current = { w: cols, h: rows, data: g.createImageData(cols, rows), order: o };
      }
      const px = im.data.data;
      const reach = Math.min(1, shown.current) * 1.04;
      const clear = clearing.current;
      for (let i = 0; i < im.order.length; i++) {
        const o = im.order[i];
        const k = i * 4;
        if (o >= reach || o < clear) {
          px[k + 3] = 0;
          continue;
        }
        // The edge of each wave takes a little phosphor on its way.
        const edge = (o > reach - 0.03 && reach < 1) || (o < clear + 0.03 && clear > 0);
        const lit = edge && hash(i, 3) > 0.55;
        px[k] = lit ? PHOSPHOR[0] : 11;
        px[k + 1] = lit ? PHOSPHOR[1] : 11;
        px[k + 2] = lit ? PHOSPHOR[2] : 13;
        px[k + 3] = 255;
      }
      g.putImageData(im.data, 0, 0);
      if (clear >= 1.04 && !gone.current) {
        gone.current = true;
        onGone();
      }
      return true;
    }
  );
  return <canvas ref={box} className="absolute inset-0 h-full w-full [image-rendering:pixelated]" />;
}

/** What shows until the journey's in. `progress` 0 to 100, real; `ready` once it is. */
export function LoadingScreen({ look, progress, ready }: { look: LoadingLook; progress: number; ready: boolean }) {
  const calm = useCalm();
  const [done, setDone] = useState(false);
  // The sweep's the one that hands over itself, by clearing; the others fade.
  const fades = look !== 'c';
  return (
    <div
      data-loading={look}
      data-ready={ready}
      role="progressbar"
      aria-label="Loading"
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={Math.round(progress)}
      aria-hidden={ready && (fades || done)}
      className={cn(
        'pointer-events-none fixed inset-0 z-20 overflow-hidden transition-opacity ease-out',
        calm ? 'duration-200' : 'duration-700',
        look === 'c' ? (ready && done ? 'opacity-0' : '') : ready && 'opacity-0',
        // (The sweep's black covers the page by then, so the plaster underneath can go at once; the hero shows through as it clears.)
        look === 'c' && ready && !calm && 'bg-transparent',
        !(look === 'c' && ready) && 'bg-plaster'
      )}
      style={{ pointerEvents: ready && (fades || done) ? 'none' : 'auto' } as CSSProperties}
    >
      <Still show={!(look === 'c' && ready)} />
      {look === 'a' && <Oil progress={progress} ready={ready} calm={calm} />}
      {look === 'c' && <Sweep progress={progress} ready={ready} calm={calm} onGone={() => setDone(true)} />}
    </div>
  );
}
