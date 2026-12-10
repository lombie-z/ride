'use client';

import { useCallback, useEffect, useRef, useState } from 'react';
import { drawScrawl, drawTicket, H, PAD, ticketFonts, W } from '@/components/ticket';
import { GLYPH_W, pixelText } from '@/components/trace-looks/shared';
import { heroStageSize } from '@/lib/journey';
import { cn } from '@/lib/utils';

// What shows while the heavy things load: the ticket (components/ticket.tsx) is the event. It's printed out of a slot at the
// foot of the page, large, over the planter's still on the blog's plaster: the paper feeds up a step at a time as the real
// work gets done (the downloads, every shader linked, a tour of the scroll: components/three/loading-progress.ts), how much of
// the ticket exists is how much has loaded, and the green of the head is at its working edge. Nothing waits on the main
// thread to look busy: when it's tied up linking shaders the head keeps scanning, the slot glows and the paper judders, all
// on the compositor. At the end the last line burns in, the ticket's stamped, and it flies to where the page's own ticket
// sits, as the hero comes alive under it: that flight is the hand-over. The page's ticket (hidden till then) takes its place.

const PHOSPHOR = [128, 255, 112] as const;
const MX = 40; // room round the ticket for its shadow, and the slot's width beyond it (ticket units)
const MY = 28;
const STEPS = 26; // the paper's feed, in steps
const FRESH = 15; // how much of the paper just printed glows (ticket units)
const BURN = 0.32; // seconds the last line burns, and the stamp thumps
const FLIGHT = 0.95;
const STAMP = [{ transform: 'scale(1)' }, { transform: 'scale(1.045)', offset: 0.35 }, { transform: 'scale(1)' }];

const useCalm = () => {
  const [calm, setCalm] = useState(false);
  useEffect(() => setCalm(window.matchMedia('(prefers-reduced-motion: reduce)').matches), []);
  return calm;
};

/** The ticket's size on the page while it prints (CSS px per ticket unit), and where the slot is. */
function useLayout() {
  const [layout, setLayout] = useState({ s: 1.4, slot: 600, w: 1280, known: false });
  useEffect(() => {
    const fit = () => {
      const w = window.innerWidth;
      const h = window.innerHeight;
      setLayout({ s: Math.min((w * 0.88) / (W + 24), (h * 0.4) / H, 2), slot: h - Math.max(56, h * 0.09), w, known: true });
    };
    fit();
    window.addEventListener('resize', fit);
    return () => window.removeEventListener('resize', fit);
  }, []);
  return layout;
}

/** The planter's still, in the live hero's own box so the one replaces the other without a move; its square edge feathered into the plaster. */
function Still() {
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
        loaded ? 'opacity-100' : 'opacity-0'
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

type Run = { target: number; ready: boolean };

/** The paper, and the slot it comes out of; flies off when it's done. */
function Printer({
  progress,
  ready,
  calm,
  layout,
  onFly,
  onReveal,
  onLanded,
}: {
  progress: number;
  ready: boolean;
  calm: boolean;
  layout: { s: number; slot: number };
  onFly: () => void;
  onReveal: () => void;
  onLanded: () => void;
}) {
  const box = useRef<HTMLDivElement>(null);
  const paper = useRef<HTMLCanvasElement>(null);
  const slotRef = useRef<HTMLDivElement>(null);
  const count = useRef<HTMLCanvasElement>(null);
  const run = useRef<Run>({ target: 0, ready: false });
  run.current = { target: progress / 100, ready };
  const callbacks = useRef({ onFly, onReveal, onLanded });
  callbacks.current = { onFly, onReveal, onLanded };
  const { s: S, slot } = layout;

  useEffect(() => {
    const el = paper.current;
    const slotEl = slotRef.current;
    const outer = box.current;
    const digits = count.current;
    if (!el || !slotEl || !outer || !digits) return;
    const dpr = Math.min(2, window.devicePixelRatio || 1);
    const k = S * dpr;
    el.width = Math.round((W + MX * 2) * k);
    el.height = Math.round((H + MY * 2) * k);
    const g = el.getContext('2d') as CanvasRenderingContext2D;
    const { fonts, loaded } = ticketFonts();
    // The whole ticket on one layer, and its print on another (for the glow at the head).
    const make = (what: 'both' | 'print' | 'scrawl') => {
      const c = document.createElement('canvas');
      c.width = el.width;
      c.height = el.height;
      const x = c.getContext('2d') as CanvasRenderingContext2D;
      x.scale(k, k);
      x.translate(MX, MY);
      // (The marker's the last line, on a layer of its own: it burns in at the end.)
      if (what === 'scrawl') drawScrawl(x, fonts);
      else {
        drawTicket(x, 'body', fonts, k, what, false);
        drawTicket(x, 'stub', fonts, k, what, false);
      }
      return c;
    };
    let whole = make('both');
    let ink = make('print');
    let scrawl = make('scrawl');
    loaded.then(() => {
      whole = make('both');
      ink = make('print');
      scrawl = make('scrawl');
    });
    const dg = digits.getContext('2d') as CanvasRenderingContext2D;
    let shown = 0;
    let fed = 0;
    let phase: 'feed' | 'burn' | 'fly' | 'done' = 'feed';
    let phaseAt = 0;
    let lastDigits = '';
    let flicker = 0;
    let last = performance.now();
    let raf = 0;
    let live = true;

    const fly = () => {
      callbacks.current.onFly();
      if (calm) {
        // (No flight for those who'd rather not: the ticket fades out as the page's own fades in, where it sits.)
        phase = 'done';
        callbacks.current.onReveal();
        slotEl.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 300, fill: 'forwards' });
        outer.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 300, fill: 'forwards' }).onfinish = () => callbacks.current.onLanded();
        return;
      }
      // To where the page's own ticket is (hidden till we land): its centre, its size, its slight askew.
      const real = document.querySelector('[data-ticket]')?.getBoundingClientRect();
      const ui = window.innerWidth < 640 ? 0.72 : 1;
      const rect = outer.getBoundingClientRect();
      const left = real ? real.left : window.innerWidth - (W + PAD * 2) * ui + (PAD - 32) * ui;
      const top = real ? real.top : (44 - PAD) * ui;
      const width = real ? real.width : (W + PAD * 2) * ui;
      const f = width / (W + PAD * 2);
      const tx = left + (PAD + W / 2) * f - (rect.left + rect.width / 2);
      const ty = top + (PAD + H / 2) * f - (rect.top + rect.height / 2);
      callbacks.current.onFly();
      slotEl.animate(
        [
          { transform: 'translateY(0)', opacity: 1 },
          { transform: 'translateY(46px)', opacity: 0 },
        ],
        { duration: 420, easing: 'ease-in', fill: 'forwards' }
      );
      const flight = outer.animate(
        [{ transform: 'translate(0, 0) rotate(0) scale(1)' }, { transform: `translate(${tx}px, ${ty}px) rotate(-0.1rad) scale(${(W * f) / (W * S)})` }],
        { duration: FLIGHT * 1000, easing: 'cubic-bezier(0.65, 0, 0.2, 1)', fill: 'forwards' }
      );
      flight.onfinish = () => {
        phase = 'done';
        callbacks.current.onReveal();
        callbacks.current.onLanded();
      };
    };

    const tick = (now: number) => {
      raf = requestAnimationFrame(tick);
      if (!live) return;
      const dt = Math.min(0.1, (now - last) / 1000);
      last = now;
      const { target, ready: isReady } = run.current;
      if (phase === 'feed') {
        shown = calm ? target : shown + (target - shown) * Math.min(1, dt * 4);
        const want = isReady && shown > 0.995 ? 1 : calm ? shown : Math.floor(Math.min(1, shown) * STEPS) / STEPS;
        fed = calm ? want : fed + (want - fed) * Math.min(1, dt * 18);
        if (want === 1 && fed > 0.998) {
          fed = 1;
          phase = calm ? 'fly' : 'burn';
          phaseAt = now;
          if (phase === 'burn') outer.animate(STAMP, { duration: BURN * 1000, easing: 'ease-out' });
          else fly();
        }
      } else if (phase === 'burn' && now - phaseAt > BURN * 1000) {
        phase = 'fly';
        fly();
      }
      const v = fed * H;
      g.clearRect(0, 0, el.width, el.height);
      // The paper, from its leading edge, up out of the slot.
      g.drawImage(whole, 0, 0, el.width, (MY + v) * k, 0, (H - v) * k, el.width, (MY + v) * k);
      // The head's own green, at the working edge; all of it for a beat at the end.
      const burn = phase === 'burn' ? 1 - (now - phaseAt) / (BURN * 1000) : 0;
      const strip = phase === 'feed' ? Math.min(v, FRESH) : H;
      if (v > 0 && !calm) {
        g.save();
        g.globalCompositeOperation = 'lighter';
        g.shadowColor = `rgb(${PHOSPHOR.join(',')})`;
        g.shadowBlur = 7 * dpr;
        g.globalAlpha = phase === 'feed' ? 0.55 + 0.35 * Math.random() : Math.max(0, burn);
        for (let i = 0; i < 2; i++) g.drawImage(ink, 0, (MY + v - strip) * k, el.width, strip * k, 0, (MY + H - strip) * k, el.width, strip * k);
        g.restore();
      }
      // The marker, burning in left to right once the paper's all out.
      if (phase !== 'feed') {
        const t = phase === 'burn' ? Math.min(1, (now - phaseAt) / (BURN * 1000)) : 1;
        g.save();
        g.beginPath();
        g.rect(0, 0, (MX + W * t) * k, el.height);
        g.clip();
        g.drawImage(scrawl, 0, 0);
        if (phase === 'burn' && !calm) {
          g.globalCompositeOperation = 'lighter';
          g.shadowColor = `rgb(${PHOSPHOR.join(',')})`;
          g.shadowBlur = 10 * dpr;
          g.drawImage(scrawl, 0, 0);
        }
        g.restore();
      }
      // The number: what's done, in tenths of a thousandth; its last digit never quite settles while it waits.
      const n = phase === 'feed' ? Math.min(9999, Math.floor(shown * 9999)) : 9999;
      flicker = (now / 90) | 0;
      const text = `${String(n).padStart(4, '0').slice(0, 3)}${phase === 'feed' && !calm && shown < 0.995 ? flicker % 10 : String(n % 10)}`;
      if (text !== lastDigits) {
        lastDigits = text;
        dg.clearRect(0, 0, digits.width, digits.height);
        pixelText(dg, text, 0, 0, `rgb(${PHOSPHOR.join(',')})`);
      }
    };
    raf = requestAnimationFrame(tick);
    return () => {
      live = false;
      cancelAnimationFrame(raf);
    };
  }, [S, calm]);

  const w = (W + MX * 2) * S;
  const h = (H + MY * 2) * S;
  const bar = (W + 56) * S;
  return (
    <>
      <div ref={box} className="pointer-events-none fixed z-30" style={{ width: w, height: h, left: '50%', marginLeft: -w / 2, top: slot - (MY + H) * S }}>
        <canvas ref={paper} className={cn('block h-full w-full', !calm && 'feed-judder')} />
      </div>
      <div
        ref={slotRef}
        className="loading-slot pointer-events-none fixed z-30 flex items-center justify-between bg-[#0c0f0d] px-3"
        style={{ width: bar, left: '50%', marginLeft: -bar / 2, top: slot - 3, height: 22 }}
      >
        <span className={cn('relative block h-[4px] flex-1', !calm && 'feed-scan')} aria-hidden>
          <span className="absolute top-0 left-0 h-full w-7 bg-[#80ff70] shadow-[0_0_10px_#80ff70]" />
        </span>
        <canvas ref={count} width={GLYPH_W * 4} height={8} className="ml-3 h-4 [image-rendering:pixelated]" style={{ width: GLYPH_W * 4 * 2 }} />
      </div>
    </>
  );
}

/** What shows until the journey's in. `progress` 0 to 100, real; `ready` once it is; `onLanded` when the ticket's reached its place. */
export function LoadingScreen({ progress, ready, onLanded }: { progress: number; ready: boolean; onLanded: () => void }) {
  const calm = useCalm();
  const layout = useLayout();
  const [flying, setFlying] = useState(false);
  const [landed, setLanded] = useState(false);
  const reveal = useRef(onLanded);
  reveal.current = onLanded;
  const land = useCallback(() => {
    setLanded(true);
    reveal.current();
  }, []);
  // If the flight never finishes (a hidden tab), land anyway.
  useEffect(() => {
    if (!ready) return;
    const id = window.setTimeout(land, 8000);
    return () => clearTimeout(id);
  }, [ready, land]);
  return (
    <>
      <div
        role="progressbar"
        aria-label="Loading"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={Math.round(progress)}
        aria-hidden={flying}
        data-loading
        data-ready={ready}
        className={cn(
          'pointer-events-none fixed inset-0 z-20 overflow-hidden bg-plaster transition-opacity ease-out',
          calm ? 'duration-300' : 'duration-[800ms]',
          flying && 'opacity-0'
        )}
      >
        <Still />
      </div>
      {!landed && layout.known && (
        <Printer
          progress={progress}
          ready={ready}
          calm={calm}
          layout={layout}
          onFly={() => setFlying(true)}
          onReveal={() => reveal.current()}
          onLanded={() => setLanded(true)}
        />
      )}
    </>
  );
}
