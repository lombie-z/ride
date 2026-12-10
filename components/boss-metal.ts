import { bead, layStamps, type Stamp, SUNSET } from '@/components/trace-looks/mercury';
import { GLYPH_H, GLYPH_W, PIXEL, pixelText } from '@/components/trace-looks/shared';
import { fight } from '@/lib/boss-fight';
import { metal, metalUnit } from '@/lib/boss-metal';

// Stage two's metal as it's drawn (lib/boss-metal.ts is what happens). The beads are chrome city's own, on the HUD's canvas, threads running to him as he draws them in; the taser's arc over them.
// The shield's on a canvas of its own at the screen's resolution: clean, as nothing else here is. It comes clean out of coarse blocks, and each shot sends it coarser.

const KEY = 'rgba(4, 6, 12, 0.92)';
const STEER = '#5ff2ff';
const COLD = '#dfe9ff';
const RED = '#ff3a2a';

type G = CanvasRenderingContext2D;

const plate = (g: G, words: string, cx: number, y: number, ink: string) => {
  const wide = words.length * GLYPH_W;
  const x = Math.round(cx - wide / 2);
  g.fillStyle = KEY;
  g.fillRect(x - 3, y - 2, wide + 5, GLYPH_H + 3);
  pixelText(g, words, x, y, ink);
};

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
  // The arc: jagged afresh every frame, a blue line with a white one in it.
  const arcs = metal.arcs;
  for (const [ink, thick] of [
    ['#3f78ff', 3],
    ['#f0f6ff', 1],
  ] as const) {
    g.fillStyle = ink;
    for (let i = 0; i < arcs.length; i += 4) {
      let x = arcs[i] * scale;
      let y = arcs[i + 1] * scale;
      const x1 = arcs[i + 2] * scale;
      const y1 = arcs[i + 3] * scale;
      const steps = Math.max(2, Math.ceil(Math.hypot(x1 - x, y1 - y) / 6));
      for (let s = 1; s <= steps; s++) {
        const k = s / steps;
        const off = s === steps ? 0 : 4 * Math.sin(k * Math.PI);
        const nx = arcs[i] * scale + (x1 - arcs[i] * scale) * k + (Math.random() - 0.5) * off;
        const ny = arcs[i + 1] * scale + (y1 - arcs[i + 1] * scale) * k + (Math.random() - 0.5) * off;
        const run = Math.ceil(Math.hypot(nx - x, ny - y));
        for (let q = 0; q < run; q++) g.fillRect(Math.round(x + ((nx - x) * q) / run), Math.round(y + ((ny - y) * q) / run), thick, thick);
        x = nx;
        y = ny;
      }
    }
  }
  if (fight.mode !== 'metal' && metal.heat <= 0) return;
  const p = fight.pointer;
  // The pointer's sight, while there's metal to hold on.
  if (metal.on && p.live) {
    const held = p.down || p.space;
    const px = Math.round(p.x / PIXEL);
    const py = Math.round(p.y / PIXEL);
    const reach = Math.round((p.touch ? 13 : 7) * scale * 0.5);
    g.fillStyle = metal.over ? RED : held ? '#ffffff' : STEER;
    for (let a = 0; a < 4; a++) {
      const dx = a < 2 ? (a ? 1 : -1) : 0;
      const dy = a < 2 ? 0 : a === 2 ? -1 : 1;
      for (let i = 0; i < 4; i++) g.fillRect(px + dx * (reach + i), py + dy * (reach + i), 1, 1);
    }
  }
  // Teaching: one word on what's wanted, and marks closing on it.
  if (metal.teach) {
    const b = metal.beads[0];
    if (b) {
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
      const pressing = p.touch || window.matchMedia('(pointer: coarse)').matches ? 'HOLD YOUR FINGER ON IT' : 'CLICK AND HOLD ON IT';
      const words = metal.teach === 1 ? pressing : 'THE ARC JUMPS TO WHAT IS NEAR';
      plate(g, words, Math.max(words.length * 3 + 6, Math.min(w - words.length * 3 - 6, x)), Math.round(Math.min(h - 40, y + r + pulse + 6)), STEER);
    }
    return;
  }
  // The taser's heat, up with the bars.
  const wide = 72;
  const x0 = Math.round((w - wide) / 2);
  const y0 = 54;
  pixelText(g, 'TASER', x0 - 36, y0 - 3, metal.over ? RED : COLD, KEY);
  g.fillStyle = KEY;
  g.fillRect(x0 - 1, y0 - 1, wide + 2, 5);
  g.fillStyle = metal.over ? (Math.floor(now * 12) % 2 ? RED : '#ffffff') : metal.heat > 0.7 ? '#ffb300' : '#c8d6ea';
  g.fillRect(x0, y0, Math.round(wide * Math.min(1, metal.heat)), 3);
}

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
