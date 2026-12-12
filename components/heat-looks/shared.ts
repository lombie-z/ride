import { GLYPH_H, GLYPH_W, GLYPHS, hash } from '@/components/trace-looks/shared';

export { GLYPH_H, GLYPH_W, hash };

// What the taser's heat looks have in common: what each frame hands them and the hard-pixel helpers they're drawn with. The HUD's canvas is at half resolution and shown pixelated
// (components/boss-hud.ts), so everything here is laid down in whole canvas pixels. A look draws the heat's whole show: the gauge as it rises, the overload's cut-in, the locked-out
// cooling, a dead press and the word that it's back. It's a pure function of the frame (the pulse's trace is the one thing that remembers), so switching looks live, or a still, is clean.

/** The heat past which the arc goes amber, and the one past which it goes red and shakes (lib/boss-metal.ts's heat, 0 to 1). */
export const WARM = 0.4;
export const HOT = 0.7;
/** How long the overload's beat shows, and the flash that opens it (s). */
export const BLOW = 1;
export const BLOW_FLASH = 0.14;
/** How long a dead press shows, and how long the taser's coming back shows (s). */
export const DUD = 0.3;
export const BACK = 0.7;

export const KEY = 'rgba(4, 6, 12, 0.92)';
export const INK = '#05070e';
export const WHITE = '#ffffff';
export const COLD = '#dfe9ff';
export const STEER = '#5ff2ff';
export const AMBER = '#ffb300';
export const RED = '#ff3a2a';

export type G = CanvasRenderingContext2D;

/** One frame, in canvas pixels. */
export type HeatFrame = {
  g: G;
  w: number;
  h: number;
  now: number;
  /** The taser's heat (0 to 1), whether it's overloaded (locked out, cooling), seconds since it overloaded, since it came back, and since a dead press on it. */
  heat: number;
  over: boolean;
  blew: number;
  back: number;
  dud: number;
  /** The sight: where it is, whether it's on the view, whether it's held, and whether it's a finger (which covers it). */
  px: number;
  py: number;
  live: boolean;
  held: boolean;
  finger: boolean;
  /** The taser's hand, kept on the view. */
  hx: number;
  hy: number;
  /** What's showing: the overload's beat, the taser's coming back, a dead press. */
  blown: boolean;
  ready: boolean;
  dudding: boolean;
};

export type HeatLook = {
  id: string;
  name: string;
  /** Draws a frame. Absent for the plain one, which is still drawn by components/boss-metal.ts. */
  draw?: (f: HeatFrame) => void;
};

export const clamp = (v: number, lo = 0, hi = 1) => Math.max(lo, Math.min(hi, v));
export const lerp = (a: number, b: number, k: number) => a + (b - a) * k;
export const easeOut = (k: number) => 1 - (1 - clamp(k)) ** 3;
export const easeIn = (k: number) => clamp(k) ** 3;
export const smooth = (k: number) => {
  const c = clamp(k);
  return c * c * (3 - 2 * c);
};
/** Overshoots its mark and settles: 0 to 1. */
export const easeBack = (k: number) => {
  const c = clamp(k) - 1;
  return 1 + 2.7 * c ** 3 + 1.7 * c ** 2;
};

export function rect(g: G, x: number, y: number, w: number, h: number, colour: string) {
  g.fillStyle = colour;
  g.fillRect(Math.round(x), Math.round(y), Math.round(w), Math.round(h));
}

/** A steady pseudo-random number for a whole number, 0 to 1, and the same for a time in `rate`ths of a second. */
export const jitter = (now: number, rate: number, salt = 0) => hash(Math.floor(now * rate) + salt * 31.7);

// --- Lettering ----------------------------------------------------------------------------------------------------------------------------------------------

const CELLS = new Map<string, number[]>();

/** A word's lit cells in the pixel font, as flat (column, row) pairs: the word's `wordCols` wide and 7 high. */
export function cellsOf(word: string) {
  let cells = CELLS.get(word);
  if (cells) return cells;
  cells = [];
  for (let i = 0; i < word.length; i++) {
    const glyph = GLYPHS[word[i]];
    if (!glyph) continue;
    for (let c = 0; c < 5; c++) for (let r = 0; r < 7; r++) if (glyph[c] & (1 << r)) cells.push(i * GLYPH_W + c, r);
  }
  CELLS.set(word, cells);
  return cells;
}

export const wordCols = (word: string) => word.length * GLYPH_W - 1;
export const wordWide = (word: string, size: number) => wordCols(word) * size;

/** The biggest the lettering goes that still fits `word` in `room` canvas px, up to `most`. */
export const fitSize = (word: string, room: number, most: number) => Math.max(1, Math.min(most, Math.floor(room / wordCols(word))));

/** A word's cells as blocks `size` wide from its top left, added to the current path (fill it after). `skip` leaves some out. */
export function wordPath(g: G, word: string, x: number, y: number, size: number, dx = 0, dy = 0) {
  const cells = cellsOf(word);
  const x0 = Math.round(x) + dx;
  const y0 = Math.round(y) + dy;
  for (let i = 0; i < cells.length; i += 2) g.rect(x0 + cells[i] * size, y0 + cells[i + 1] * size, size, size);
}

/** A word in one colour, from its top left. */
export function drawWord(g: G, word: string, x: number, y: number, size: number, ink: string, dx = 0, dy = 0) {
  g.fillStyle = ink;
  g.beginPath();
  wordPath(g, word, x, y, size, dx, dy);
  g.fill();
}

/** A word on a hard keyline `reach` canvas px thick, and an optional hard drop shadow. */
export function inked(g: G, word: string, x: number, y: number, size: number, ink: string, key = KEY, reach = 1, shadow?: string, drop = 0) {
  if (shadow && drop) drawWord(g, word, x, y, size, shadow, drop, drop);
  g.fillStyle = key;
  g.beginPath();
  for (const [ox, oy] of [
    [-reach, 0],
    [reach, 0],
    [0, -reach],
    [0, reach],
    [-reach, -reach],
    [reach, reach],
    [reach, -reach],
    [-reach, reach],
  ])
    wordPath(g, word, x, y, size, ox, oy);
  g.fill();
  drawWord(g, word, x, y, size, ink);
}

/** The pixel font's text a size up, centred on x, on its keyline: the small labels. */
export function label(g: G, word: string, cx: number, y: number, ink: string, size = 1, key: string | null = KEY) {
  const x = cx - wordWide(word, size) / 2;
  if (key) inked(g, word, x, y, size, ink, key, 1);
  else drawWord(g, word, x, y, size, ink);
}

const SPRITES = new Map<string, HTMLCanvasElement>();

/** A word at one pixel a cell in one colour on a canvas of its own, to be cut into strips and drawn big (with smoothing off) by `strip`. */
export function sprite(word: string, ink: string) {
  const id = `${word}|${ink}`;
  let c = SPRITES.get(id);
  if (c) return c;
  c = document.createElement('canvas');
  c.width = wordCols(word);
  c.height = 7;
  const g = c.getContext('2d');
  if (g) {
    g.fillStyle = ink;
    const cells = cellsOf(word);
    for (let i = 0; i < cells.length; i += 2) g.fillRect(cells[i], cells[i + 1], 1, 1);
  }
  SPRITES.set(id, c);
  return c;
}

/** Rows `row0` to `row1` (of its 7) of a word's sprite, drawn at `size` from (x, y) with the strip's own offset, so a word can be torn. */
export function strip(g: G, word: string, ink: string, x: number, y: number, size: number, row0: number, row1: number, dx = 0) {
  const s = sprite(word, ink);
  g.imageSmoothingEnabled = false;
  g.drawImage(s, 0, row0, s.width, row1 - row0, Math.round(x + dx), Math.round(y + row0 * size), s.width * size, (row1 - row0) * size);
}

// --- Marks ----------------------------------------------------------------------------------------------------------------------------------------------------

/** Diagonal stripes of `a` and `b` in a box, marching `offset` px along; each stripe `period` wide. */
export function hazard(g: G, x: number, y: number, w: number, h: number, offset: number, a: string, b: string, period = 8) {
  const bx = Math.round(x);
  const by = Math.round(y);
  const bw = Math.round(w);
  const bh = Math.round(h);
  if (bw <= 0 || bh <= 0) return;
  g.save();
  g.beginPath();
  g.rect(bx, by, bw, bh);
  g.clip();
  g.fillStyle = a;
  g.fillRect(bx, by, bw, bh);
  g.fillStyle = b;
  g.beginPath();
  const slope = bh;
  const first = Math.floor((-slope - offset) / (period * 2)) - 1;
  const last = Math.ceil((bw - offset) / (period * 2)) + 1;
  for (let i = first; i <= last; i++) {
    const sx = bx + offset + i * period * 2;
    g.moveTo(sx, by + bh);
    g.lineTo(sx + period, by + bh);
    g.lineTo(sx + period + slope, by);
    g.lineTo(sx + slope, by);
    g.closePath();
  }
  g.fill();
  g.restore();
}

/** A ring of hard dots, `share` of the way round from the top. */
export function ring(g: G, cx: number, cy: number, r: number, share: number, ink: string, thick = 1) {
  const n = Math.max(8, Math.ceil(r * 6.3));
  g.fillStyle = ink;
  g.beginPath();
  for (let i = 0; i < n * Math.min(1, share); i++) {
    const a = -Math.PI / 2 + (i / n) * Math.PI * 2;
    g.rect(Math.round(cx + Math.cos(a) * r), Math.round(cy + Math.sin(a) * r), thick, thick);
  }
  g.fill();
}

/** A hard one-pixel line (thick px wide), added to the current path: fill it after. */
export function line(g: G, x0: number, y0: number, x1: number, y1: number, thick = 1) {
  const n = Math.max(1, Math.ceil(Math.max(Math.abs(x1 - x0), Math.abs(y1 - y0))));
  for (let i = 0; i <= n; i++) g.rect(Math.round(x0 + ((x1 - x0) * i) / n), Math.round(y0 + ((y1 - y0) * i) / n), thick, thick);
}

/** A hard X, centred, `r` out from the middle, in `ink` on a keyline. */
export function cross(g: G, cx: number, cy: number, r: number, ink: string) {
  for (const [colour, thick, grow] of [
    [KEY, 4, 1],
    [ink, 2, 0],
  ] as const) {
    g.fillStyle = colour;
    g.beginPath();
    for (const dir of [1, -1]) line(g, cx - r - grow, cy - dir * (r + grow), cx + r - grow, cy + dir * (r - grow), thick);
    g.fill();
  }
}

/** Four notches round the sight that stand off it further as it heats: where the eye is, on any look that leaves the ring out. */
export function notches(g: G, f: HeatFrame, ink: string, heat: number) {
  if (!f.live) return;
  const off = (f.finger ? 14 : 9) + Math.round(heat * 9);
  const len = 3 + Math.round(heat * 3);
  const shake = heat > HOT ? Math.round((jitter(f.now, 40) - 0.5) * 3) : 0;
  for (const [colour, grow] of [
    [KEY, 1],
    [ink, 0],
  ] as const) {
    g.fillStyle = colour;
    for (let a = 0; a < 4; a++) {
      const dx = a < 2 ? (a ? 1 : -1) : 0;
      const dy = a < 2 ? 0 : a === 2 ? -1 : 1;
      const x = f.px + dx * off + shake;
      const y = f.py + dy * off;
      g.fillRect(
        dx ? Math.min(x, x + dx * len) - grow : x - 1 - grow,
        dy ? Math.min(y, y + dy * len) - grow : y - 1 - grow,
        dx ? len + grow * 2 : 2 + grow * 2,
        dy ? len + grow * 2 : 2 + grow * 2
      );
    }
  }
}

/** The room the words of a look can have: the view's width less a margin. */
export const room = (f: HeatFrame, margin = 10) => f.w - margin * 2;

/** How big the gauges go: 1 on a phone, about 2 on a desk (a whole number, so a gauge's pixels stay square). */
export const gaugeScale = (f: HeatFrame) => Math.max(1, Math.round(Math.sqrt(f.w * f.h) / 230));
