import {
  AMBER,
  cellsOf,
  clamp,
  cross,
  DUD,
  easeIn,
  easeOut,
  fitSize,
  type G,
  gaugeScale,
  type HeatFrame,
  type HeatLook,
  HOT,
  jitter,
  KEY,
  label,
  lerp,
  notches,
  RED,
  rect,
  STEER,
  smooth,
  WHITE,
  wordCols,
} from './shared';

// G: loop. The gauge is the edge of the view itself: a rail of light round the whole frame that two heads run up from the bottom middle, left and right, and meet at the top when the taser's had
// all it can. Overloaded, it strobes and a red wipe sweeps the view left to right, OVERLOAD riding its front, slanted and smeared with speed, braking to the middle and held, then flung off to the right.
// Locked out, the rail drains back to the bottom in dashes; a dead press flashes it and kicks it in; back, a cyan pulse runs once round.

const INSET = 2;
let T = 3;
let BS = 1;

/** The rail's two halves from the bottom middle: along the bottom, up the side, along the top to the middle. Rects for the stretch from `d0` to `d1` along one. */
function run(g: G, f: HeatFrame, side: -1 | 1, d0: number, d1: number, thick: number, ink: string, inset = INSET) {
  const cx = f.w / 2;
  const la = cx - inset;
  const lb = f.h - inset * 2;
  const lc = cx - inset;
  g.fillStyle = ink;
  g.beginPath();
  const piece = (start: number, len: number, fn: (a0: number, a1: number) => void) => {
    const a0 = Math.max(d0, start) - start;
    const a1 = Math.min(d1, start + len) - start;
    if (a1 > a0) fn(a0, a1);
  };
  piece(0, la, (a0, a1) => {
    const x0 = cx - a1 * 1;
    g.rect(Math.round(side < 0 ? x0 : f.w - x0 - (a1 - a0)), f.h - inset - thick, Math.ceil(a1 - a0), thick);
  });
  piece(la, lb, (a0, a1) => {
    g.rect(side < 0 ? inset : f.w - inset - thick, Math.round(f.h - inset - a1), thick, Math.ceil(a1 - a0));
  });
  piece(la + lb, lc, (a0, a1) => {
    const x0 = inset + a0;
    g.rect(Math.round(side < 0 ? x0 : f.w - x0 - (a1 - a0)), inset, Math.ceil(a1 - a0), thick);
  });
  g.fill();
}

const length = (f: HeatFrame) => f.w / 2 - INSET + (f.h - INSET * 2) + (f.w / 2 - INSET);

const railInk = (heat: number) => (heat > HOT ? RED : heat > 0.4 ? '#ff9a1a' : AMBER);

/** The rail's lit stretch: glow, core, a bright line down its inner edge, a hot head. `dashed` leaves it in dashes (locked out). */
function lit(g: G, f: HeatFrame, from: number, to: number, ink: string, o: { head: boolean; dashed: boolean }) {
  if (to <= from) return;
  for (const side of [-1, 1] as const) {
    g.globalAlpha = 0.2;
    run(g, f, side, from, to, T + 4, ink, INSET);
    g.globalAlpha = 1;
    if (o.dashed) {
      for (let d = from; d < to; d += 9) run(g, f, side, d, Math.min(to, d + 5), T, ink);
    } else {
      run(g, f, side, from, to, T, ink);
      run(g, f, side, from, to, 1, 'rgba(255, 255, 255, 0.6)', INSET + T - 1);
    }
    if (o.head) run(g, f, side, Math.max(from, to - 12), to, T + 2, WHITE, INSET - 1);
  }
}

function frame(g: G, f: HeatFrame) {
  // The rail unlit: a hairline all the way round, and a notch every tenth.
  const P = length(f);
  for (const side of [-1, 1] as const) run(g, f, side, 0, P, 1, 'rgba(223, 233, 255, 0.3)');
  for (let i = 1; i < 10; i++)
    for (const side of [-1, 1] as const) run(g, f, side, (P * i) / 10, (P * i) / 10 + 1, T + 2, 'rgba(223, 233, 255, 0.35)', INSET - 1);
}

/** The slanted word's cells, each row leaning right the higher it is. */
function slanted(g: G, word: string, x: number, y: number, size: number, dx = 0, dy = 0) {
  const cells = cellsOf(word);
  for (let i = 0; i < cells.length; i += 2)
    g.rect(Math.round(x + dx + cells[i] * size + (6 - cells[i + 1]) * size * 0.35), Math.round(y + dy + cells[i + 1] * size), size, size);
}

function slantedWord(g: G, word: string, cx: number, y: number, size: number, trail: number, dir: number, alpha: number) {
  const wide = wordCols(word) * size + size * 2.1;
  const x = Math.round(cx - wide / 2);
  g.globalAlpha = alpha;
  // The smear: copies behind it, in red, fading.
  for (let k = 4; k >= 1; k--) {
    g.globalAlpha = alpha * (0.5 / k);
    g.fillStyle = RED;
    g.beginPath();
    slanted(g, word, x, y, size, -dir * k * trail, 0);
    g.fill();
  }
  g.globalAlpha = alpha;
  g.fillStyle = KEY;
  g.beginPath();
  for (const [ox, oy] of [
    [-2, 0],
    [2, 0],
    [0, -2],
    [0, 2],
    [-2, -2],
    [2, 2],
  ])
    slanted(g, word, x, y, size, ox, oy);
  g.fill();
  g.fillStyle = '#c8201c';
  g.beginPath();
  slanted(g, word, x, y, size, Math.max(2, Math.round(size / 2)), Math.max(2, Math.round(size / 2)));
  g.fill();
  g.fillStyle = WHITE;
  g.beginPath();
  slanted(g, word, x, y, size);
  g.fill();
  // A slit through it, a hard cut a third of the way down.
  g.fillStyle = KEY;
  g.fillRect(x - 2, y + Math.round(3.5 * size) - 1, wide + 4, Math.max(1, Math.round(size / 4)));
  g.globalAlpha = 1;
}

function badge(g: G, f: HeatFrame, word: string, ink: string) {
  const w = word.length * 6 * BS + 7;
  const x = Math.round(f.w / 2 - w / 2);
  const y = f.h - INSET - T - 7 * BS - 8;
  rect(g, x - 1, y - 1, w + 2, 7 * BS + 6, KEY);
  rect(g, x, y, w, 7 * BS + 4, 'rgba(4, 6, 12, 0.85)');
  label(g, word, f.w / 2, y + 1 * BS, ink, BS, null);
}

function draw(f: HeatFrame) {
  const { g, w, h } = f;
  BS = gaugeScale(f);
  T = BS > 1 ? 5 : 3;
  const P = length(f);
  const pct = String(Math.round(f.heat * 100));
  if (!f.blown) {
    frame(g, f);
    const ink = f.over ? (f.heat > 0.33 ? '#ff6a4a' : '#bfe8ff') : railInk(f.heat);
    if (f.ready) {
      // A cyan pulse runs once round, both ways.
      const k = f.back / 0.55;
      const head = easeOut(clamp(k)) * P;
      lit(g, f, Math.max(0, head - P * 0.3), head, STEER, { head: true, dashed: false });
      g.globalAlpha = (1 - f.back / 0.7) * 0.5;
      for (const side of [-1, 1] as const) run(g, f, side, 0, P, T, STEER);
      g.globalAlpha = 1;
      badge(g, f, 'READY', Math.floor(f.now * 14) % 2 ? WHITE : STEER);
    } else if (f.over) {
      // Locked: the rail drains toward the bottom, dashed, its head a cold white.
      const jam = f.dudding;
      lit(g, f, 0, P * f.heat, jam ? (Math.floor(f.now * 30) % 2 ? RED : WHITE) : ink, { head: false, dashed: true });
      if (jam) {
        g.globalAlpha = 0.35;
        for (const side of [-1, 1] as const) run(g, f, side, 0, P, T + 6, RED, INSET - 1);
        g.globalAlpha = 1;
      }
      badge(g, f, jam ? 'NO' : 'COOL', jam ? RED : ink);
    } else {
      const hot = f.heat > HOT && Math.floor(f.now * 14) % 2 === 0;
      lit(g, f, 0, P * f.heat, hot ? WHITE : ink, { head: true, dashed: false });
      badge(g, f, f.heat > HOT && Math.floor(f.now * 8) % 2 ? 'HOT' : `HEAT ${pct}`, ink);
    }
    if (f.dudding && f.live) cross(g, f.px, f.py, 7 + Math.round((f.dud / DUD) * 8), RED);
    else notches(g, f, ink, f.over ? 0.2 : f.heat);
    return;
  }
  // The overload: the rail full and strobing, a wipe, the word on it.
  const t = f.blew;
  frame(g, f);
  const share = lerp(1, f.heat, smooth((t - 0.7) / 0.3));
  const strobe = jitter(f.now, 20) > 0.5;
  lit(g, f, 0, P * share, t < 0.7 ? (strobe ? RED : WHITE) : '#ff6a4a', { head: false, dashed: false });
  // Where the heads met, at the top.
  if (t < 0.16) {
    g.globalAlpha = 1 - t / 0.16;
    rect(g, w / 2 - 30 * (1 - t / 0.16) - 6, 0, 12 + 60 * (1 - t / 0.16), 9, WHITE);
    g.globalAlpha = 1;
  }
  const bandW = w * 0.42;
  const skew = h * 0.3;
  const p = clamp(t / 0.45);
  const xf = lerp(-skew, w + bandW, p * 0.8 + 0.2 * easeOut(p));
  g.fillStyle = `rgba(255, 40, 24, ${(0.12 * (1 - clamp((t - 0.7) / 0.3))).toFixed(3)})`;
  g.fillRect(0, 0, w, h);
  if (p < 1) {
    for (const [back, alpha, ink] of [
      [bandW, 0.5, '255, 40, 24'],
      [bandW * 0.22, 0.9, '255, 236, 224'],
    ] as const) {
      g.fillStyle = `rgba(${ink}, ${alpha})`;
      g.beginPath();
      g.moveTo(xf - back + skew, 0);
      g.lineTo(xf + skew, 0);
      g.lineTo(xf, h);
      g.lineTo(xf - back, h);
      g.closePath();
      g.fill();
    }
  }
  const size = fitSize('OVERLOAD', w - 36, 8);
  const wy = Math.round(h * 0.44 - 3.5 * size);
  const u = clamp((t - 0.72) / 0.28);
  const into = easeOut(clamp(t / 0.45));
  const cx = t < 0.72 ? lerp(-wordCols('OVERLOAD') * size * 0.5, w / 2, into) : w / 2 + easeIn(u) * (w * 0.9 + wordCols('OVERLOAD') * size);
  const trail = t < 0.72 ? (1 - into) * 22 : easeIn(u) * 30;
  slantedWord(g, 'OVERLOAD', cx, wy, size, trail, t < 0.72 ? 1 : -1, 1);
  if (t < 0.5 && f.live) {
    g.globalAlpha = 1 - t / 0.5;
    notches(g, f, RED, 1);
    g.globalAlpha = 1;
  }
}

export const loop: HeatLook = { id: 'g', name: 'loop', draw };
