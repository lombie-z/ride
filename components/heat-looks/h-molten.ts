import {
  cellsOf,
  clamp,
  cross,
  DUD,
  easeOut,
  fitSize,
  type G,
  type HeatFrame,
  type HeatLook,
  HOT,
  hash,
  jitter,
  KEY,
  notches,
  RED,
  rect,
  smooth,
  wordWide,
} from './shared';

// H: molten. The gauge is the word itself: HEAT in big letters, dark glass at first, filling from the bottom with liquid that's white at its surface, then orange, then red, its top wobbling and
// bubbling as it rises. At the top the letters are full and the word is OVERLOAD, white-hot and dripping: every letter's lower edge runs in streaks that stretch and drop, and then the letters
// themselves fall away column by column. Locked out, the word's COOL and the liquid drains from it going red to orange to blue; a dead press shakes it red; back, READY fills cyan to the brim and pops.

type Palette = [string, string, string];
const PAL_WARM: Palette = ['#ffe08a', '#ffb300', '#c8780a'];
const PAL_HOT: Palette = ['#fff2c0', '#ff9a1e', '#c8501a'];
const PAL_RED: Palette = ['#ffffff', '#ff5a28', '#c81e1a'];
const PAL_COOL: Palette = ['#e8fbff', '#7fd8ff', '#2a78c8'];
const PAL_BACK: Palette = ['#ffffff', '#7ff4ff', '#1aa0c0'];
const ROWS = ['#fff6dc', '#ffe08a', '#ffc233', '#ff9a1e', '#ff6a22', '#e8341c', '#a81810'];

const palFor = (heat: number): Palette => (heat > HOT ? PAL_RED : heat > 0.4 ? PAL_HOT : PAL_WARM);

/** Where a band of the liquid, from `a` to `b` down the view, meets a cell at `cy` that's `size` tall: its rect's top and height, or none. */
function band(cy: number, size: number, a: number, b: number) {
  const top = Math.max(cy, a);
  const bottom = Math.min(cy + size, b);
  return bottom > top ? [top, bottom - top] : null;
}

/** A word as a tank: dark glass, filled to `level` of its height with a surface that moves. */
function tank(g: G, f: HeatFrame, word: string, x: number, y: number, size: number, level: number, pal: Palette, dark = '#131a2a') {
  const cells = cellsOf(word);
  const has = new Set<number>();
  for (let i = 0; i < cells.length; i += 2) has.add(cells[i] * 8 + cells[i + 1]);
  const high = 7 * size;
  // The keyline, the dark glass, and a pale rim on every top edge.
  g.fillStyle = KEY;
  g.beginPath();
  for (let i = 0; i < cells.length; i += 2) g.rect(x + cells[i] * size - 1, y + cells[i + 1] * size - 1, size + 2, size + 2);
  g.fill();
  g.fillStyle = dark;
  g.beginPath();
  for (let i = 0; i < cells.length; i += 2) g.rect(x + cells[i] * size, y + cells[i + 1] * size, size, size);
  g.fill();
  g.fillStyle = 'rgba(140, 160, 200, 0.55)';
  g.beginPath();
  for (let i = 0; i < cells.length; i += 2) if (!has.has(cells[i] * 8 + cells[i + 1] - 1)) g.rect(x + cells[i] * size, y + cells[i + 1] * size, size, 1);
  g.fill();
  if (level <= 0.01) return;
  const waves = level < 0.995;
  const rects: number[][] = [[], [], []];
  for (let i = 0; i < cells.length; i += 2) {
    const cx = x + cells[i] * size;
    const cy = y + cells[i + 1] * size;
    const surface = y + high - level * high + (waves ? Math.round(Math.sin(cells[i] * 0.85 + f.now * 7) * Math.min(1.6, size / 3)) : -2);
    for (const [k, a, b] of [
      [0, surface, surface + Math.max(1, size * 0.5)],
      [1, surface + size * 0.5, surface + size * 1.7],
      [2, surface + size * 1.7, y + high + 4],
    ] as const) {
      const r = band(cy, size, a, b);
      if (r) rects[k].push(cx, Math.round(r[0]), Math.round(r[1]));
    }
  }
  rects.forEach((list, k) => {
    g.fillStyle = pal[k];
    g.beginPath();
    for (let i = 0; i < list.length; i += 3) g.rect(list[i], list[i + 1], size, Math.max(1, list[i + 2]));
    g.fill();
  });
  // Bubbles.
  g.fillStyle = pal[0];
  g.beginPath();
  for (let n = 0; n < 5; n++) {
    const i = Math.floor(hash(n + Math.floor(f.now * 5) * 3) * (cells.length / 2)) * 2;
    const cy = y + cells[i + 1] * size;
    if (cy > y + high - level * high + size)
      g.rect(x + cells[i] * size + Math.floor(size / 3), cy + Math.floor(size / 3), Math.max(1, Math.floor(size / 2)), Math.max(1, Math.floor(size / 2)));
  }
  g.fill();
}

/** OVERLOAD, white-hot: lit in rows from white to red, shimmering at the top, its bottom edges running; then letting go column by column. */
function melting(g: G, f: HeatFrame) {
  const word = 'OVERLOAD';
  const size = fitSize(word, f.w - 26, 8);
  const wide = wordWide(word, size);
  const x = Math.round((f.w - wide) / 2);
  const y = Math.round(f.h * 0.42 - 3.5 * size);
  const t = f.blew;
  const cells = cellsOf(word);
  const has = new Set<number>();
  for (let i = 0; i < cells.length; i += 2) has.add(cells[i] * 8 + cells[i + 1]);
  const u = clamp((t - 0.72) / 0.28);
  const flash = t < 0.09;
  const groups: number[][] = ROWS.map(() => []);
  const keys: number[] = [];
  const drips: number[] = [];
  for (let i = 0; i < cells.length; i += 2) {
    const c = cells[i];
    const r = cells[i + 1];
    let cx = x + c * size;
    let cy = y + r * size;
    const shimmer = r < 3 && jitter(f.now, 18, c * 3 + r) > 0.78 ? (jitter(f.now, 9, c) > 0.5 ? 1 : -1) : 0;
    cx += shimmer;
    const away = clamp((u - hash(c + 50) * 0.3) / 0.7);
    cy += Math.round(700 * away * away);
    keys.push(cx, cy);
    groups[flash ? 0 : r].push(cx, cy);
    // Its lower edge runs, if it's a bottom edge and its turn.
    if (!has.has(c * 8 + r + 1) && hash(c * 7 + r) < 0.7) {
      const grow = easeOut(clamp((t - 0.06 - hash(c * 5 + r) * 0.2) / 0.55));
      const len = Math.round((size * 0.6 + hash(c * 3 + r + 4) * size * 5) * grow * (1 + u * 2));
      if (len > 1) drips.push(cx + Math.floor(size / 2), cy + size, len);
    }
  }
  g.globalAlpha = 1 - u * 0.5;
  g.fillStyle = KEY;
  g.beginPath();
  for (let i = 0; i < keys.length; i += 2) g.rect(keys[i] - 1, keys[i + 1] - 1, size + 2, size + 2);
  g.fill();
  const wd = Math.max(2, Math.round(size / 3));
  g.fillStyle = KEY;
  g.beginPath();
  for (let i = 0; i < drips.length; i += 3) g.rect(drips[i] - Math.floor(wd / 2) - 1, drips[i + 1], wd + 2, drips[i + 2] + 1);
  g.fill();
  groups.forEach((list, r) => {
    g.fillStyle = ROWS[r];
    g.beginPath();
    for (let i = 0; i < list.length; i += 2) g.rect(list[i], list[i + 1], size, size);
    g.fill();
  });
  g.fillStyle = '#ff7a1c';
  g.beginPath();
  for (let i = 0; i < drips.length; i += 3) g.rect(drips[i] - Math.floor(wd / 2), drips[i + 1], wd, drips[i + 2]);
  g.fill();
  // A bead on the end of each, bright.
  g.fillStyle = '#ffd36a';
  g.beginPath();
  for (let i = 0; i < drips.length; i += 3) g.rect(drips[i] - Math.floor(wd / 2) - 1, drips[i + 1] + drips[i + 2] - 1, wd + 2, wd + 1);
  g.fill();
  g.globalAlpha = 1;
}

function draw(f: HeatFrame) {
  const { g, w, h } = f;
  const size = clamp(Math.round(Math.sqrt(w * h) / 80), 3, 7);
  if (f.blown) {
    melting(g, f);
    if (f.blew < 0.5 && f.live) {
      g.globalAlpha = 1 - f.blew / 0.5;
      notches(g, f, RED, 1);
      g.globalAlpha = 1;
    }
    return;
  }
  const ent = f.over || f.ready ? 1 : smooth(f.heat / 0.1);
  const y = Math.round(h * 0.82 - 3.5 * size + (1 - ent) * 24);
  let word = 'HEAT';
  let level = f.heat;
  let pal: Palette = palFor(f.heat);
  let dx = 0;
  let alpha = 1;
  if (f.ready) {
    word = 'READY';
    level = easeOut(f.back / 0.3);
    pal = PAL_BACK;
    alpha = f.back > 0.5 ? 1 - (f.back - 0.5) / 0.2 : 1;
  } else if (f.over) {
    word = 'COOL';
    pal = f.heat > 0.66 ? PAL_RED : f.heat > 0.33 ? PAL_WARM : PAL_COOL;
    if (f.dudding) {
      dx = Math.round((jitter(f.now, 40) - 0.5) * 8);
      pal = Math.floor(f.now * 30) % 2 ? PAL_RED : ['#ffffff', '#ffffff', '#ff3a2a'];
    }
  } else if (f.heat > HOT && Math.floor(f.now * 12) % 2 === 0) pal = ['#ffffff', '#ffffff', '#ff7a5a'];
  const wide = wordWide(word, size);
  const x = Math.round((w - wide) / 2) + dx;
  g.globalAlpha = alpha;
  tank(g, f, word, x, y, size, level, pal);
  g.globalAlpha = 1;
  if (f.ready && f.back > 0.28 && f.back < 0.45) {
    // Full: a white pop, and sparks off the top of the letters.
    g.globalAlpha = 1 - (f.back - 0.28) / 0.17;
    g.fillStyle = '#ffffff';
    g.beginPath();
    const cells = cellsOf(word);
    for (let i = 0; i < cells.length; i += 2) g.rect(x + cells[i] * size, y + cells[i + 1] * size, size, size);
    g.fill();
    g.globalAlpha = 1;
  }
  if (f.ready) {
    g.fillStyle = '#ffffff';
    g.beginPath();
    for (let i = 0; i < 9; i++) {
      const k = (f.back * 2 + hash(i)) % 1;
      g.rect(x + Math.round(hash(i + 5) * wide), Math.round(y - 4 - k * 16), 2, 2);
    }
    g.fill();
  }
  if (f.dudding && f.live) cross(g, f.px, f.py, 7 + Math.round((f.dud / DUD) * 8), RED);
  else notches(g, f, f.over ? '#7fd8ff' : pal[1], f.over ? 0.2 : f.heat);
  void rect;
}

export const molten: HeatLook = { id: 'h', name: 'molten', draw };
