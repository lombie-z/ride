'use client';

import { useCallback, useEffect, useRef, useState } from 'react';
import { ending, endingStage } from '@/lib/boss-ending';
import { music } from '@/lib/music';
import { ride, startAt, WASH } from '@/lib/ride';

// The visor (components/three/boss-ending.tsx has the world behind it): black, the red line, the slit opens, and the HUD lists the credits as personnel files, a page at a time, the
// letters settling as the memory lock's cue does (components/memory-overlay.tsx). Hard pixels on two canvases, as that overlay's. A press turns the page; past the last file it holds on
// the next rider's headlight, and then a press goes back to the start: the visor shuts, and the ride's own wash puts everything back under it (ride.request.back, components/ride-button.tsx).
//
// The names are the licence files', as they stand: art/audio/boss/LICENSES.md, art/audio/sections/LICENSES.md, art/core/tex/LICENSES.md, art/boss/tex/LICENSES.md, art/boss/LICENSES.md.
// All CC0, so none has to be here. art/audio/LICENSES.md's OpenGameArt sources aren't: those files aren't in public/audio. The personnel files are the frame; nobody's been made up.

const GREEN = '#5dff8f';
const DIM = '#3fc06f';
const WHITE = '#eafff0';
const ALERT = '#ff3a2a';
const INK = '#010402';

type CreditFile = { dept: string; note: string; rows?: [string, string][]; names?: string[] };

const FILES: CreditFile[] = [
  {
    dept: 'RIDE',
    note: 'ACTIVE',
    rows: [
      ['MADE BY', 'Isaac'],
      ['WITH', 'Claude'],
    ],
  },
  {
    dept: 'MUSIC',
    note: 'ACTIVE',
    rows: [
      ['PLAYED ON', "Isaac's Hydrasynth, Syntakt"],
      ['PARTS BY', 'Claude'],
    ],
  },
  {
    dept: 'SOUND',
    note: 'FREESOUND / CC0 / ON FILE ANYWAY',
    names: [
      'jameswrowles',
      'Latranz',
      'bassimat',
      'qubodup',
      'Sheyvan',
      'EntoClash',
      'Marregheriti',
      '_bliind',
      'weaveofkev',
      'uniuniversal',
      'Filmscore',
      'magnuswaker',
      'AslakHostaker',
      'Breviceps',
      'Guialgarve',
      'AnthonyChan0',
      'birdswkaren',
      'follytowers',
      'jensfelger',
      'The_Chemical_Workshop',
      'cognito perceptu',
      'greatmganga',
      'Suhuy',
      'themanitou',
      'SamsterBirdies',
      'DasWaff',
      'julujanus',
      'taman21',
      'darcyadam',
      'Federicoy',
      'miguelab1998',
      'wackoME',
      'squareal',
      'ani_music',
      'xkeril',
      'newlocknew',
      'leo153',
      'bruno.auzet',
      'pengo_au',
      'Nox_Sound',
      'JeffPearson',
      'zatar',
    ],
  },
  {
    dept: 'SURFACES',
    note: 'POLY HAVEN / AMBIENTCG / CC0',
    names: ['Rob Tuytel', 'Amal Kumar', 'Dimitrios Savva', 'Rico Cilliers', 'Dario Barresi', 'Charlotte Baglioni', 'ambientCG'],
  },
  {
    dept: 'THE SAINT',
    note: 'SCAN / CC0',
    rows: [
      ['SUBJECT', 'Pudicitia'],
      ['CAST', 'KAS199'],
      ['HELD BY', 'Statens Museum for Kunst'],
    ],
  },
  {
    dept: 'EQUIPMENT',
    note: 'ISSUED',
    names: [
      'Blender',
      'three.js',
      'React Three Fiber',
      'drei',
      'React',
      'Next.js',
      'Tailwind',
      'Lenis',
      'Biome',
      'Share Tech Mono',
      'Oswald',
      'Permanent Marker',
      'Instrument Sans',
      'Newsreader',
    ],
  },
  {
    dept: 'ENFORCER',
    note: 'THIS RING',
    rows: [
      ['ASSIGNED', 'You'],
      ['POST', 'Ring 2, outer lane'],
      ['RELIEF', 'Inbound'],
    ],
  },
];

type Page = CreditFile & { fileIndex: number; part: number; parts: number };

const hash = (n: number) => {
  const h = Math.sin(n * 127.1 + 3.7) * 43758.5453;
  return h - Math.floor(h);
};
const ease = (t: number) => t * t * (3 - 2 * t);
const clamp01 = (t: number) => Math.min(1, Math.max(0, t));
const two = (n: number) => String(n).padStart(2, '0');

/** Seconds: the red line alone, the slit opening. */
const BOOT = { line: 0.55, open: 1.5 };
/** A page's up at least this long, and this much more for each name. */
const PAGE = { base: 4.4, each: 0.13 };
/** The last file: how long till the headlight's looked for, and the way back's offered once it's lit. */
const OFFER_AFTER = 6.5;
/** How long the visor takes to shut on the way out. */
const SHUT = 0.35;

function layoutFor() {
  const W = window.innerWidth;
  const H = window.innerHeight;
  const small = Math.min(W, H) < 500;
  const pixel = small ? 3 : 4;
  const textPx = small ? 1 : 2;
  const wide = W / H > 1.1;
  // The slit, in CSS px: a tall screen gets more of it, for the file under the world.
  const top = Math.round(H * (wide ? 0.13 : 0.09));
  const bottom = Math.round(H * (wide ? 0.88 : 0.93));
  const css = small ? Math.max(13, Math.min(15, W / 28)) : Math.max(15, Math.min(18, W / 80));
  const margin = wide ? Math.max(22, W * 0.05) : 18;
  const panel = wide
    ? { x: margin, y: top + 26, w: Math.min(W * 0.42, 540), h: bottom - top - 52 }
    : { x: margin, y: Math.round(top + (bottom - top) * 0.44), w: W - margin * 2, h: Math.round((bottom - top) * 0.56) - 14 };
  const line = Math.round(css * 1.42);
  // Under the file's own header: dept, note, rule.
  const head = Math.round(css * 6.5);
  const rows = Math.max(3, Math.floor((panel.h - head - line) / line));
  const cols = panel.w >= css * 22 ? 2 : 1;
  return { W, H, pixel, textPx, wide, top, bottom, css, panel, line, head, rows, cols };
}

function paginate(rows: number, cols: number) {
  const pages: Page[] = [];
  FILES.forEach((file, fileIndex) => {
    const names = file.names;
    const fit = rows * cols;
    if (!names || names.length <= fit) {
      pages.push({ ...file, fileIndex, part: 0, parts: 1 });
      return;
    }
    const parts = Math.ceil(names.length / fit);
    for (let part = 0; part < parts; part++) pages.push({ ...file, names: names.slice(part * fit, (part + 1) * fit), fileIndex, part, parts });
  });
  return pages;
}

export function BossCredits() {
  const blocks = useRef<HTMLCanvasElement>(null);
  const lettering = useRef<HTMLCanvasElement>(null);
  const button = useRef<HTMLButtonElement>(null);
  // Turning the page, or the way back: from the button or a key.
  const pressed = useRef(false);
  const [up, setUp] = useState(false);
  const [offered, setOffered] = useState(false);

  const press = useCallback(() => {
    pressed.current = true;
  }, []);

  useEffect(() => {
    const key = (e: KeyboardEvent) => {
      if (!ending.stage || !(ending.stage === 'visor' || ending.stage === 'hold') || e.metaKey || e.ctrlKey || e.altKey) return;
      if (e.key !== 'Enter' && e.key !== ' ') return;
      if (!e.repeat) press();
      e.preventDefault();
      e.stopImmediatePropagation();
    };
    window.addEventListener('keydown', key, { capture: true });
    return () => window.removeEventListener('keydown', key, { capture: true });
  }, [press]);

  useEffect(() => {
    let raf = 0;
    let last = performance.now();
    let drawn = false;
    let shownUp = false;
    let shownOffer = false;
    // The run of pages.
    let index = 0;
    let pageT = 0;
    let waited = 0;
    let offerAt = -1;
    const still = window.matchMedia('(prefers-reduced-motion: reduce)');
    const print = getComputedStyle(document.documentElement).getPropertyValue('--font-print') || 'monospace';
    let wasStage: typeof ending.stage = null;

    const tick = () => {
      raf = requestAnimationFrame(tick);
      const stamp = performance.now();
      const dt = Math.min(0.05, (stamp - last) / 1000);
      last = stamp;
      const el = blocks.current;
      const textEl = lettering.current;
      const g = el?.getContext('2d');
      const text = textEl?.getContext('2d');
      if (!el || !textEl || !g || !text) return;
      const stage = ending.stage;
      const showing = stage === 'black' || stage === 'visor' || stage === 'hold' || stage === 'leaving';
      if (shownUp !== (stage === 'visor' || stage === 'hold')) {
        shownUp = !shownUp;
        setUp(shownUp);
      }
      if (!showing) {
        if (drawn) {
          g.clearRect(0, 0, el.width, el.height);
          text.clearRect(0, 0, textEl.width, textEl.height);
          drawn = false;
        }
        wasStage = stage;
        return;
      }
      if (wasStage !== stage && stage === 'visor') {
        index = 0;
        pageT = 0;
        waited = 0;
        offerAt = -1;
        pressed.current = false;
      }
      wasStage = stage;
      drawn = true;
      const calm = still.matches;
      const L = layoutFor();
      const { W, H, pixel, textPx, wide, top, bottom, css, panel, line, head, rows, cols } = L;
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
      g.imageSmoothingEnabled = false;
      g.clearRect(0, 0, w, h);
      text.clearRect(0, 0, tw, th);

      // (Past the scene's clock, which stops with the phase.)
      if (stage === 'leaving') {
        ending.t += dt;
        if (ending.t >= SHUT && ride.mounted && !ride.request.back) {
          // (A start link past the plaza never loaded the core's road, or the cities the landing wants: a fresh page is the only way back from one.)
          if (startAt?.boss && startAt.boss !== 'run') {
            window.location.assign(window.location.pathname);
            return;
          }
          ride.request.back = true;
        }
        // (The wash has the screen by then: the world's back, and the black lifts as its oil drains.)
        const done = ride.wash >= WASH.in + WASH.hold || (!ride.mounted && ride.wash < 0 && ending.t > SHUT + 0.2);
        if (done) {
          music.hush = 0;
          endingStage(null);
          return;
        }
      }

      if (stage === 'black') {
        g.fillStyle = INK;
        g.fillRect(0, 0, w, h);
        return;
      }

      if (stage !== 'leaving') waited += dt;
      const clock = stage === 'leaving' ? BOOT.line + BOOT.open : waited;
      const lineOn = calm ? 1 : Math.floor(clock * 24) % 3 === 0 && clock < BOOT.line ? 0.25 : 1;
      const shut = stage === 'leaving' ? ease(clamp01(ending.t / SHUT)) : 0;
      const open = calm ? clamp01(clock / 0.5) : ease(clamp01((clock - BOOT.line) / BOOT.open));
      const slitOpen = open * (1 - shut);

      // The plate round the slit: black, stepped at its corners, and it opens downward from the red line.
      const yTop = Math.round(top / pixel);
      const yBottom = Math.round(bottom / pixel);
      const yOpen = Math.round(yTop + (yBottom - yTop) * slitOpen);
      const chamfer = Math.round(Math.min(w * 0.07, (yBottom - yTop) * 0.24));
      const stepSize = 3;
      const inset = (y: number) => {
        const fromTop = y - yTop;
        const fromBottom = yBottom - 1 - y;
        const near = Math.min(fromTop, fromBottom * 0.8);
        const over = Math.max(0, chamfer - near);
        return Math.floor(over / stepSize) * stepSize * 2;
      };
      g.fillStyle = INK;
      for (let y = 0; y < h; y++) {
        if (y < yTop || y >= yOpen) {
          g.fillRect(0, y, w, 1);
          continue;
        }
        const x = inset(y);
        if (x > 0) {
          g.fillRect(0, y, x, 1);
          g.fillRect(w - x, y, x, 1);
        }
      }
      if (slitOpen > 0.01) {
        // Looking through it: a hairline of green at its edge, the scan lines, a little dark.
        g.fillStyle = 'rgba(0, 6, 3, 0.1)';
        for (let y = yTop; y < yOpen; y++) {
          const x = inset(y);
          g.fillRect(x, y, w - x * 2, 1);
        }
        g.fillStyle = 'rgba(0, 0, 0, 0.12)';
        for (let y = yTop; y < yOpen; y += 2) {
          const x = inset(y);
          g.fillRect(x, y, w - x * 2, 1);
        }
        g.fillStyle = 'rgba(47, 156, 88, 0.55)';
        for (let y = yTop; y < yOpen; y += stepSize) {
          const x = inset(y);
          if (x > 0) g.fillRect(x, y, 1, stepSize);
          if (x > 0) g.fillRect(w - x - 1, y, 1, stepSize);
        }
      }
      // The red line, across the top of it, the whole way.
      g.globalAlpha = lineOn * (1 - shut * 0.6);
      g.fillStyle = 'rgba(255, 58, 42, 0.28)';
      g.fillRect(0, yTop - 2, w, 1);
      g.fillRect(0, yTop + 2, w, 1);
      g.fillStyle = ALERT;
      g.fillRect(0, yTop - 1, w, 3);
      g.globalAlpha = 1;
      if (stage === 'leaving' || clock < BOOT.line + BOOT.open * 0.72) return;

      // --- The HUD ------------------------------------------------------------------------------------------------------------------------------------------------------
      const pages = paginate(rows, cols);
      if (index >= pages.length) index = pages.length - 1;
      const page = pages[index];
      const isLast = index === pages.length - 1;
      pageT += dt;
      const span = PAGE.base + (page.names?.length ?? 0) * PAGE.each;
      if (isLast) ending.next = true;
      if (isLast && offerAt < 0 && pageT > OFFER_AFTER) offerAt = stamp;
      if (!isLast && pageT >= span) {
        index++;
        pageT = 0;
      }
      if (pressed.current) {
        pressed.current = false;
        if (!isLast) {
          index++;
          pageT = 0;
        } else if (offerAt >= 0 && stamp - offerAt > 500) {
          endingStage('leaving');
          return;
        } else if (offerAt < 0 && pageT > 3) offerAt = stamp - 500;
      }
      const offer = offerAt >= 0;
      if (offer !== shownOffer) {
        shownOffer = offer;
        setOffered(offer);
        if (offer && ending.stage === 'visor') endingStage('hold');
        if (offer) button.current?.focus({ preventScroll: true });
      }

      // A dark back to the file, as long as it is, its corners bracketed.
      const used = page.rows ? page.rows.length * line * 1.15 : Math.ceil((page.names?.length ?? 0) / cols) * line;
      const px = Math.round(panel.x / pixel);
      const py = Math.round(panel.y / pixel);
      const pw = Math.round(panel.w / pixel);
      const ph = Math.round(Math.min(panel.h, head + used + css * 0.9) / pixel);
      g.fillStyle = 'rgba(1, 8, 4, 0.74)';
      g.fillRect(px, py, pw, ph);
      g.fillStyle = 'rgba(0, 0, 0, 0.24)';
      for (let y = py; y < py + ph; y += 2) g.fillRect(px, y, pw, 1);
      g.fillStyle = GREEN;
      const arm = 6;
      for (const [X, Y, sx, sy] of [
        [px, py, 1, 1],
        [px + pw - 1, py, -1, 1],
        [px, py + ph - 1, 1, -1],
        [px + pw - 1, py + ph - 1, -1, -1],
      ]) {
        g.fillRect(sx > 0 ? X : X - arm + 1, Y, arm, 1);
        g.fillRect(X, sy > 0 ? Y : Y - arm + 1, 1, arm);
      }

      // Lettering, its letters settling from the left, line by line.
      let order = 0;
      text.textBaseline = 'top';
      text.textAlign = 'left';
      const write = (words: string, x: number, y: number, size: number, ink: string, row = order++) => {
        const font = Math.round(size / textPx);
        text.font = `${font}px ${print}`;
        const begin = 0.05 + row * 0.07;
        const X = Math.round(x / textPx);
        const Y = Math.round(y / textPx);
        if (calm) {
          text.fillStyle = ink;
          text.fillText(words, X, Y);
          return;
        }
        if (pageT < begin) return;
        const settled = Math.floor((pageT - begin) / 0.018);
        const shown = [...words].map((c, i) => (i < settled || c === ' ' ? c : '#%/=+*'[Math.floor(hash(i + row * 13 + Math.floor(pageT * 22)) * 6)])).join('');
        text.fillStyle = settled >= words.length ? ink : GREEN;
        text.fillText(shown, X, Y);
      };
      const inX = panel.x + css * 0.9;
      const inW = panel.w - css * 1.8;
      let y = panel.y + css * 0.8;
      const part = page.parts > 1 ? `  ${page.part + 1}/${page.parts}` : '';
      write(`PERSONNEL FILE ${two(page.fileIndex + 1)}/${two(FILES.length)}${part}`, inX, y, css, DIM);
      y += line;
      write(page.dept, inX, y, css * 2, WHITE);
      y += css * 2.3;
      write(page.note, inX, y, css, GREEN);
      y = panel.y + head;
      g.fillStyle = DIM;
      g.fillRect(Math.round(inX / pixel), Math.round((y - line * 0.3) / pixel), Math.round(inW / pixel), 1);
      if (page.rows) {
        const labelW = css * 6.6;
        for (const [label, value] of page.rows) {
          write(label, inX, y, css, DIM, order);
          write(value, inX + labelW, y, css, WHITE);
          y += line * 1.15;
        }
      }
      if (page.names) {
        const colW = inW / cols;
        const per = Math.ceil(page.names.length / cols);
        page.names.forEach((name, i) => {
          const c = Math.floor(i / per);
          write(name, inX + c * colW, y + (i % per) * line, css, WHITE);
        });
      }

      // How long it's been waiting, and where. True to the second.
      const secs = Math.floor(waited);
      const status = `WAITING ${two(Math.floor(secs / 60))}:${two(secs % 60)}`;
      const statusSize = css;
      const statusFont = Math.round(statusSize / textPx);
      text.font = `${statusFont}px ${print}`;
      text.textAlign = 'right';
      text.fillStyle = GREEN;
      const statusY = wide ? bottom - css * 2.6 : panel.y - css * 1.7;
      text.fillText(status, Math.round((W - (wide ? panel.x : 18)) / textPx), Math.round(statusY / textPx));
      text.textAlign = 'left';

      // Him: brackets on the light, as a target's are, and the words.
      const { x: lx, y: ly, lit } = ending.light;
      if (lit > 0.2) {
        const blink = calm || Math.floor(stamp / 280) % 2 === 0;
        const X = Math.round(lx / pixel);
        const Y = Math.round(ly / pixel);
        const r = 7;
        g.fillStyle = blink ? ALERT : '#b3261a';
        for (const [sx, sy] of [
          [-1, -1],
          [1, -1],
          [-1, 1],
          [1, 1],
        ]) {
          g.fillRect(sx < 0 ? X - r : X + r - 2, Y + sy * r, 3, 1);
          g.fillRect(X + sx * r, sy < 0 ? Y - r : Y + r - 2, 1, 3);
        }
        const labelFont = Math.round(css / textPx);
        text.font = `${labelFont}px ${print}`;
        const right = lx + css * 10 < W;
        text.textAlign = right ? 'left' : 'center';
        const labelX = Math.round((right ? lx + (r + 3) * pixel : lx) / textPx);
        const labelY = Math.round((right ? ly - css * 0.55 : ly + (r + 3) * pixel) / textPx);
        text.lineWidth = Math.max(2, labelFont * 0.34);
        text.strokeStyle = 'rgba(0, 8, 3, 0.95)';
        text.strokeText('NEXT RIDER', labelX, labelY);
        text.fillStyle = ALERT;
        text.fillText('NEXT RIDER', labelX, labelY);
        text.textAlign = 'left';
      }
      // The way back: one line, under the file, when it's holding.
      if (offer && (calm || Math.floor(stamp / 700) % 4 !== 3)) {
        text.font = `${Math.round(css / textPx)}px ${print}`;
        text.fillStyle = WHITE;
        text.textAlign = 'center';
        const ask = 'PRESS TO RIDE AGAIN';
        const askY = wide ? bottom + css * 1.2 : bottom + css * 0.5;
        text.fillText(ask, Math.round(W / 2 / textPx), Math.round(askY / textPx));
        text.textAlign = 'left';
      }
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, []);

  return (
    <>
      <canvas ref={blocks} aria-hidden className="pointer-events-none fixed inset-0 z-[14] h-full w-full [image-rendering:pixelated]" />
      <canvas ref={lettering} aria-hidden className="pointer-events-none fixed inset-0 z-[14] h-full w-full [image-rendering:pixelated]" />
      {up && (
        <button
          ref={button}
          type="button"
          aria-label={offered ? 'Ride again' : 'Next file'}
          onClick={press}
          className="fixed inset-0 z-[14] cursor-pointer touch-manipulation bg-transparent outline-none"
        />
      )}
      {up && (
        <ul className="sr-only">
          {FILES.map((f) => (
            <li key={f.dept}>
              {f.dept}: {f.note}. {f.rows?.map(([a, b]) => `${a}: ${b}.`).join(' ')} {f.names?.join(', ')}
            </li>
          ))}
        </ul>
      )}
    </>
  );
}
