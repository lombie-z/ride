import { bead, layStamps, type Stamp, SUNSET } from '@/components/trace-looks/mercury';
import { PIXEL } from '@/components/trace-looks/shared';
import { fight } from '@/lib/boss-fight';
import { metal, metalUnit } from '@/lib/boss-metal';

// Stage two's metal as it's drawn (lib/boss-metal.ts is what happens). The beads are chrome city's own, on the HUD's canvas, threads running to him as he draws them in; the taser's arc over them.
// The shield's on a canvas of its own at the screen's resolution: clean, as nothing else here is. It comes clean out of coarse blocks, and each shot sends it coarser.
// No words: the first time, a ghost of the pointer goes to a bead and holds on it; the taser's heat is a ring round the pointer's sight, where the eye is.

const KEY = 'rgba(4, 6, 12, 0.92)';
const STEER = '#5ff2ff';
const COLD = '#dfe9ff';
const AMBER = '#ffb300';
const RED = '#ff3a2a';

type G = CanvasRenderingContext2D;

/** The ghost's arrow, its tip top left: X its keyline, O its body. */
const ARROW = [
  'X..........',
  'XX.........',
  'XOX........',
  'XOOX.......',
  'XOOOX......',
  'XOOOOX.....',
  'XOOOOOX....',
  'XOOOOOOX...',
  'XOOOOOOOX..',
  'XOOOOOOOOX.',
  'XOOOOOXXXXX',
  'XOOXOOX....',
  'XOX.XOOX...',
  'XX..XOOX...',
  'X....XOOX..',
  '.....XOOX..',
  '......XX...',
];
/** The ghost's turn (s): there by, pressed by, held till, gone by; then a pause, and again. */
const GHOST = { there: 0.8, down: 0.95, hold: 2.1, gone: 2.4, every: 2.9 };

/** A ring of hard dots round (cx, cy), the first `share` of it from the top, clockwise. */
function ring(g: G, cx: number, cy: number, r: number, share: number, ink: string, thick = 1) {
  const n = Math.max(8, Math.ceil(r * 6.3));
  g.fillStyle = ink;
  for (let i = 0; i < n * Math.min(1, share); i++) {
    const a = -Math.PI / 2 + (i / n) * Math.PI * 2;
    g.fillRect(Math.round(cx + Math.cos(a) * r), Math.round(cy + Math.sin(a) * r), thick, thick);
  }
}

/** A jagged line of hard dots, afresh every frame. */
function jagged(g: G, x0: number, y0: number, x1: number, y1: number, thick: number, wander: number) {
  let x = x0;
  let y = y0;
  const steps = Math.max(2, Math.ceil(Math.hypot(x1 - x0, y1 - y0) / 6));
  for (let s = 1; s <= steps; s++) {
    const k = s / steps;
    const off = s === steps ? 0 : wander * Math.sin(k * Math.PI);
    const nx = x0 + (x1 - x0) * k + (Math.random() - 0.5) * off;
    const ny = y0 + (y1 - y0) * k + (Math.random() - 0.5) * off;
    const run = Math.ceil(Math.hypot(nx - x, ny - y));
    for (let q = 0; q < run; q++) g.fillRect(Math.round(x + ((nx - x) * q) / run), Math.round(y + ((ny - y) * q) / run), thick, thick);
    x = nx;
    y = ny;
  }
}

let coarse: boolean | null = null;
/** A finger's what's pointing, not a mouse. */
const byFinger = () => {
  coarse ??= typeof window !== 'undefined' && window.matchMedia('(pointer: coarse)').matches;
  return fight.pointer.touch || coarse;
};

/** The ghost of the pointer showing what's wanted: to the bead, down on it, held there while the arc runs; and again till it's done. */
function drawGhost(g: G, w: number, h: number, scale: number, t: number) {
  const b = metal.beads[0];
  if (!b) return;
  const x = b.x * scale;
  const y = b.y * scale;
  const r = b.r * scale;
  const at = t % GHOST.every;
  if (at > GHOST.gone) return;
  // From toward the middle of the view, a little below: where a hand would come from.
  const fromX = x + (x > w / 2 ? -1 : 1) * 44;
  const fromY = Math.min(h - 30, y + 36);
  const k = Math.min(1, at / GHOST.there);
  const e = k * k * (3 - 2 * k);
  const down = at >= GHOST.down && at < GHOST.hold;
  const cx = Math.round(fromX + (x - fromX) * e) + (down ? 1 : 0);
  const cy = Math.round(fromY + (y - fromY) * e) + (down ? 1 : 0);
  const fade = at < 0.2 ? at / 0.2 : at > GHOST.hold ? Math.max(0, 1 - (at - GHOST.hold) / (GHOST.gone - GHOST.hold)) : 1;
  if (down) {
    // What holding does: the arc from the taser, faint, and how long it's been held, round the bead.
    g.globalAlpha = 0.5;
    g.fillStyle = '#7fa8ff';
    jagged(g, metal.hand.x / PIXEL, metal.hand.y / PIXEL, x, y, 1, 4);
    for (const o of metal.beads.slice(1, 4)) jagged(g, x, y, o.x * scale, o.y * scale, 1, 3);
    g.globalAlpha = 0.9;
    ring(g, x, y, r + 4, (at - GHOST.down) / (GHOST.hold - GHOST.down), '#ffffff');
  }
  // The press itself: a ripple off its tip.
  const since = at - GHOST.down;
  if (since >= 0 && since < 0.22) {
    g.globalAlpha = 0.8 * (1 - since / 0.22);
    ring(g, cx, cy, 3 + since * 46, 1, '#ffffff');
  }
  g.globalAlpha = 0.85 * fade;
  if (byFinger()) {
    // A fingertip: a round of it wider than the bead, closer and fuller pressed.
    const tip = Math.round(r + (down ? 3 : 6));
    ring(g, cx, cy, tip + 1, 1, KEY);
    ring(g, cx, cy, tip, 1, '#ffffff');
    g.globalAlpha = (down ? 0.5 : 0.2) * fade;
    g.fillStyle = '#ffffff';
    g.beginPath();
    for (let dy = -tip + 1; dy < tip; dy++) {
      const span = Math.floor(Math.sqrt(tip * tip - dy * dy)) - 1;
      if (span > 0) g.rect(cx - span, cy + dy, span * 2 + 1, 1);
    }
    g.fill();
  } else {
    for (let j = 0; j < ARROW.length; j++) {
      const row = ARROW[j];
      for (let i = 0; i < row.length; i++) {
        if (row[i] === '.') continue;
        g.fillStyle = row[i] === 'X' ? KEY : down ? STEER : '#ffffff';
        g.fillRect(cx + i, cy + j, 1, 1);
      }
    }
  }
  g.globalAlpha = 1;
}

const stamps: Stamp[] = [];

export function drawMetal(g: G, w: number, h: number, now: number) {
  const unit = metalUnit(window.innerWidth, window.innerHeight);
  const scale = unit / PIXEL;
  const tx = metal.at.x / PIXEL;
  const ty = (metal.at.top + metal.at.bottom) / 2 / PIXEL;
  // Threads to him, once he has them: what says where it's going, and how near.
  stamps.length = 0;
  if (metal.at.on && !metal.teach) {
    for (const b of metal.beads) {
      if (b.free > 0) continue;
      const x = b.x * scale;
      const y = b.y * scale;
      const d = Math.hypot(tx - x, ty - y) || 1;
      const steps = Math.min(16, Math.ceil(d / 5));
      for (let i = 1; i < steps; i++) {
        const k = i / steps;
        stamps.push({ x: x + (tx - x) * k, y: y + (ty - y) * k + Math.sin(k * 9 + now * 6 + b.w) * 1.2, r: Math.max(0.6, b.r * scale * 0.2 * (1 - k * 0.7)) });
      }
    }
  }
  if (stamps.length) layStamps(g, SUNSET, 0.85, stamps);
  for (const b of metal.beads) bead(g, b.x * scale, b.y * scale, Math.max(1.5, b.r * scale), SUNSET, 0.05 * Math.sin(now * 9 + b.w));
  // What's coming off it.
  for (const b of metal.bits) {
    const size = Math.max(1, Math.round(b.size * scale * 0.5));
    g.fillStyle = b.hot ? (b.life > 0.3 ? '#fff6e8' : '#57465a') : '#cfe9ff';
    g.fillRect(Math.round(b.x * scale), Math.round(b.y * scale), size, size);
  }
  // The arc: jagged afresh every frame, a blue line with a white one in it; going amber as the taser's nearly had enough.
  const arcs = metal.arcs;
  const hot = metal.heat > HOT;
  for (const [ink, thick] of [
    [hot ? '#ff8a1e' : '#3f78ff', 3],
    [hot ? '#fff2d0' : '#f0f6ff', 1],
  ] as const) {
    g.fillStyle = ink;
    for (let a = 0; a < arcs.length; a += 4) jagged(g, arcs[a] * scale, arcs[a + 1] * scale, arcs[a + 2] * scale, arcs[a + 3] * scale, thick, 4);
  }
  if (fight.mode !== 'metal' && metal.heat <= 0) return;
  const p = fight.pointer;
  const finger = byFinger();
  // The pointer's sight, while there's metal to hold on; the taser's heat round it, as a ring that fills, goes amber, and locked out blinks red till it's run down.
  if (metal.on && p.live) {
    const held = p.down || p.space;
    const px = Math.round(p.x / PIXEL);
    const py = Math.round(p.y / PIXEL);
    const reach = Math.round((finger ? 13 : 7) * scale * 0.5);
    const blink = Math.floor(now * 12) % 2 === 0;
    g.fillStyle = metal.over ? RED : held ? '#ffffff' : STEER;
    for (let a = 0; a < 4; a++) {
      const dx = a < 2 ? (a ? 1 : -1) : 0;
      const dy = a < 2 ? 0 : a === 2 ? -1 : 1;
      for (let i = 0; i < 4; i++) g.fillRect(px + dx * (reach + i), py + dy * (reach + i), 1, 1);
    }
    if (metal.heat > 0.02 && !metal.teach) {
      const gauge = reach + (finger ? 12 : 7);
      ring(g, px, py, gauge + 1, 1, KEY, 2);
      ring(g, px, py, gauge - 1, 1, KEY, 2);
      ring(g, px, py, gauge, 1, 'rgba(120, 140, 170, 0.5)', 2);
      ring(g, px, py, gauge, metal.heat, metal.over ? (blink ? RED : '#ffffff') : hot ? AMBER : COLD, 2);
    }
  }
  if (!metal.teach) return;
  // Teaching: marks closing on the bead, and the ghost, unless it's being done.
  const b = metal.beads[0];
  if (!b) return;
  const x = b.x * scale;
  const y = b.y * scale;
  const r = b.r * scale;
  const pulse = 3 + 3 * (0.5 + 0.5 * Math.sin(now * 7));
  g.fillStyle = STEER;
  for (const sx of [-1, 1]) {
    for (const sy of [-1, 1]) {
      const cx = Math.round(x + sx * (r + pulse));
      const cy = Math.round(y + sy * (r + pulse));
      g.fillRect(sx < 0 ? cx : cx - 4, cy, 5, 1);
      g.fillRect(cx, sy < 0 ? cy : cy - 4, 1, 5);
    }
  }
  if (!metal.arcing) drawGhost(g, w, h, scale, metal.shown);
}
/** The heat past which the arc and its ring warn. */
const HOT = 0.7;

// --- The shield ------------------------------------------------------------------------------------------------------------------------------------------------

const NOISE_N = 64;
const NOISE = Float32Array.from({ length: NOISE_N * NOISE_N }, () => Math.random());
function noise(x: number, y: number) {
  const ix = Math.floor(x);
  const iy = Math.floor(y);
  const fx = x - ix;
  const fy = y - iy;
  const at = (a: number, b: number) => NOISE[((a & 63) << 6) | (b & 63)];
  const u = fx * fx * (3 - 2 * fx);
  const v = fy * fy * (3 - 2 * fy);
  return at(ix, iy) * (1 - u) * (1 - v) + at(ix + 1, iy) * u * (1 - v) + at(ix, iy + 1) * (1 - u) * v + at(ix + 1, iy + 1) * u * v;
}

/** Mercury's own bands, cold: the sky in it, its hard horizon, the ground. */
const BANDS: [number, number, number][] = [
  [244, 250, 255],
  [150, 178, 214],
  [14, 18, 30],
  [66, 78, 104],
  [128, 142, 166],
];
const bandOf = (v: number) => (v < -0.5 ? 0 : v < -0.1 ? 1 : v < 0.1 ? 2 : v < 0.5 ? 3 : 4);

const pad = { canvas: null as HTMLCanvasElement | null, g: null as G | null, data: null as ImageData | null };
let wasOn = false;

/** How coarse it is, in screen px: pooling it's coarse; it comes clean; each shot sends it further back. */
function coarseness(dpr: number) {
  const s = metal.shield;
  const clean = s.taken > 0 ? [1, 4, 9, 15][Math.min(3, s.taken)] : 1 + 11 * (1 - s.fine) ** 2;
  return Math.max(1, Math.round(clean * dpr));
}

export function drawShield(g: G, el: HTMLCanvasElement, now: number) {
  const s = metal.shield;
  const dpr = Math.min(2, window.devicePixelRatio || 1);
  const W = Math.ceil(window.innerWidth * dpr);
  const H = Math.ceil(window.innerHeight * dpr);
  if (el.width !== W || el.height !== H) {
    el.width = W;
    el.height = H;
  } else if (wasOn) g.clearRect(0, 0, W, H);
  wasOn = s.amount > 0.01 && metal.at.on;
  if (!wasOn) return;
  const high = Math.max(44, metal.at.bottom - metal.at.top);
  const rx = high * 0.95 * dpr;
  const ry = high * 0.85 * dpr;
  const b = coarseness(dpr);
  const sw = Math.max(4, Math.ceil((rx * 2) / b));
  const sh = Math.max(4, Math.ceil((ry * 2) / b));
  pad.canvas ??= document.createElement('canvas');
  if (pad.canvas.width !== sw || pad.canvas.height !== sh || !pad.g || !pad.data) {
    pad.canvas.width = sw;
    pad.canvas.height = sh;
    pad.g = pad.canvas.getContext('2d');
    pad.data = pad.g?.createImageData(sw, sh) ?? null;
  }
  if (!pad.g || !pad.data) return;
  const px = pad.data.data;
  // (Even a thin one's got to read as something on him.)
  const cover = 0.5 + 0.9 * s.amount;
  for (let y = 0; y < sh; y++) {
    const ny = ((y + 0.5) / sh) * 2 - 1;
    for (let x = 0; x < sw; x++) {
      const i = (y * sw + x) * 4;
      const nx = ((x + 0.5) / sw) * 2 - 1;
      const d = nx * nx + ny * ny;
      // Part of a shield's patches of it, running together as more comes.
      if (d > 1 || (cover < 1.25 && noise(nx * 2.6 + 9 + now * 0.25, ny * 2.6 + 3 - now * 0.2) * 0.72 + 0.28 * (1 - d) > cover)) {
        px[i + 3] = 0;
        continue;
      }
      const ripple = noise(nx * 4 + now * 0.7, ny * 4 - now * 0.5) - 0.5;
      const v = ny * (1 + 0.45 * d) - 0.3 * nx * nx + ripple * 0.32;
      const c = BANDS[bandOf(v)];
      const rim = d > 0.82;
      const spec = (nx + 0.42) ** 2 + (ny + 0.56) ** 2 < 0.018;
      px[i] = spec ? 255 : rim && v > -0.3 ? 10 : c[0];
      px[i + 1] = spec ? 255 : rim && v > -0.3 ? 14 : c[1];
      px[i + 2] = spec ? 255 : rim && v > -0.3 ? 24 : c[2];
      // (Thin over him, thick round its edge: he's still in there.)
      px[i + 3] = spec || rim ? 255 : 110 + 130 * d;
    }
  }
  pad.g.putImageData(pad.data, 0, 0);
  g.imageSmoothingEnabled = false;
  g.drawImage(
    pad.canvas,
    Math.round(metal.at.x * dpr - rx),
    Math.round(((metal.at.top + metal.at.bottom) / 2) * dpr - ry),
    Math.round(rx * 2),
    Math.round(ry * 2)
  );
}
