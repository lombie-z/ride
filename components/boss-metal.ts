import { dotRing, drawGhostPointer, drawGhostPress, fingerPoints, ghostTurn } from '@/components/ghost-pointer';
import { BEAD_PALETTE, bead, layStamps, type Stamp } from '@/components/trace-looks/mercury';
import { PIXEL, pixelDisc } from '@/components/trace-looks/shared';
import { fight } from '@/lib/boss-fight';
import { BEAT, BREAK, metal, metalUnit } from '@/lib/boss-metal';

// Stage two's metal as it's drawn (lib/boss-metal.ts is what happens). The beads are chrome city's own, on the HUD's canvas, threads running to him as he draws them in; the taser's arc over them.
// The shield's on a canvas of its own at the screen's resolution: clean, as nothing else here is. It comes clean out of coarse blocks, and each shot sends it coarser.
// No words: the first time, a ghost of the pointer goes to a bead and holds on it; the taser's heat is a ring round the pointer's sight, where the eye is.

const KEY = 'rgba(4, 6, 12, 0.92)';
const STEER = '#5ff2ff';
const COLD = '#dfe9ff';
const AMBER = '#ffb300';
const RED = '#ff3a2a';

type G = CanvasRenderingContext2D;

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

/** A finger's what's pointing, not a mouse. */
const byFinger = () => fight.pointer.touch || fingerPoints();

/** The ghost of the pointer showing what's wanted: to the bead, down on it, held there while the arc runs; and again till it's done. */
function drawGhost(g: G, w: number, h: number, scale: number, t: number) {
  const b = metal.beads[0];
  if (!b) return;
  const x = b.x * scale;
  const y = b.y * scale;
  const r = b.r * scale;
  // From toward the middle of the view, a little below: where a hand would come from.
  const turn = ghostTurn(t, x + (x > w / 2 ? -1 : 1) * 44, Math.min(h - 30, y + 36), x, y, r + 2);
  if (!turn) return;
  if (turn.down) {
    // What holding does: the arc from the taser, faint, and how long it's been held, round the bead.
    g.globalAlpha = 0.5;
    g.fillStyle = '#7fa8ff';
    jagged(g, metal.hand.x / PIXEL, metal.hand.y / PIXEL, x, y, 1, 4);
    for (const o of metal.beads.slice(1, 4)) jagged(g, x, y, o.x * scale, o.y * scale, 1, 3);
    g.globalAlpha = 0.9;
    dotRing(g, x, y, r + 4, turn.held, '#ffffff');
    g.globalAlpha = 1;
  }
  drawGhostPress(g, turn.x, turn.y, turn.since);
  drawGhostPointer(g, turn.x, turn.y, turn.pose, 0.9 * turn.alpha, byFinger(), STEER);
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
  if (stamps.length) layStamps(g, BEAD_PALETTE, 0.85, stamps);
  for (const b of metal.beads) bead(g, b.x * scale, b.y * scale, Math.max(1.5, b.r * scale), BEAD_PALETTE, 0.05 * Math.sin(now * 9 + b.w));
  // What's coming off it.
  for (const b of metal.bits) {
    const size = Math.max(1, Math.round(b.size * scale * 0.5));
    // (Its shards are chrome, cold: what came off him, not what he's burnt.)
    g.fillStyle = b.chrome ? (b.life > 0.3 ? '#f2f7ff' : '#7a8aa8') : b.hot ? (b.life > 0.3 ? '#fff6e8' : '#57465a') : '#cfe9ff';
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
  drawBeat(g, scale);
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
      dotRing(g, px, py, gauge + 1, 1, KEY, 2);
      dotRing(g, px, py, gauge - 1, 1, KEY, 2);
      dotRing(g, px, py, gauge, 1, 'rgba(120, 140, 170, 0.5)', 2);
      dotRing(g, px, py, gauge, metal.heat, metal.over ? (blink ? RED : '#ffffff') : hot ? AMBER : COLD, 2);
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

/** A ring of hard dots, as wide and tall as the shield. */
function dotEllipse(g: G, cx: number, cy: number, rx: number, ry: number, ink: string, thick: number) {
  const n = Math.max(12, Math.ceil(Math.max(rx, ry) * 6.3));
  g.fillStyle = ink;
  for (let i = 0; i < n; i++) {
    const a = (i / n) * Math.PI * 2;
    g.fillRect(Math.round(cx + Math.cos(a) * rx), Math.round(cy + Math.sin(a) * ry), thick, thick);
  }
}

/** Four hard corners round a box, in cold white on a keyline. */
function bracket(g: G, cx: number, cy: number, hw: number, hh: number, len: number, ink: string) {
  for (const sx of [-1, 1]) {
    for (const sy of [-1, 1]) {
      const x = Math.round(cx + sx * hw);
      const y = Math.round(cy + sy * hh);
      g.fillStyle = KEY;
      g.fillRect(sx < 0 ? x - 1 : x - len, sy < 0 ? y - 1 : y - 2, len + 2, 3);
      g.fillRect(sx < 0 ? x - 1 : x - 2, sy < 0 ? y - 1 : y - len, 3, len + 2);
      g.fillStyle = ink;
      g.fillRect(sx < 0 ? x : x - len + 1, y - (sy < 0 ? 0 : 1), len, 1);
      g.fillRect(x - (sx < 0 ? 0 : 1), sy < 0 ? y : y - len + 1, 1, len);
    }
  }
}

const easeOut = (k: number) => 1 - (1 - k) ** 3;

/**
 * What the metal's end looks like, in the language of the rest: a hard ring thrown off the shield as it comes clean (the shield's own rim flash is drawn with it, at full resolution); if there's none, cold brackets snapping
 * shut on him; and when the last shot takes the shield, a bigger ring and a white flash where it was.
 */
function drawBeat(g: G, scale: number) {
  const tx = metal.at.x / PIXEL;
  const ty = (metal.at.top + metal.at.bottom) / 2 / PIXEL;
  const high = Math.max(44, metal.at.bottom - metal.at.top) / PIXEL;
  const k = metal.beat.t / BEAT;
  if (metal.at.on && k < 1) {
    if (metal.beat.bare) {
      // He's bare: the brackets come in on him from wide, and hold a moment.
      const e = easeOut(Math.min(1, k / 0.4));
      const w = high * (0.62 + 0.9 * (1 - e));
      const blink = k > 0.75 && Math.floor(k * 40) % 2 === 0;
      if (!blink) {
        // (A ring closing on him, the shield's own ring thrown off turned round: and the brackets.)
        g.globalAlpha = 1 - 0.6 * k;
        dotEllipse(g, tx, ty, high * (0.66 + 1.3 * (1 - e)), high * (0.66 + 1.3 * (1 - e)), '#ffffff', 3);
        g.globalAlpha = 1;
        bracket(g, tx, ty, w, w * 0.9, Math.max(5, Math.round(high * 0.26)), COLD);
      }
    } else {
      const rx = high * 0.95;
      const ry = high * 0.85;
      g.globalAlpha = 1 - k;
      dotEllipse(g, tx, ty, rx * (1.05 + 0.45 * easeOut(k)), ry * (1.05 + 0.45 * easeOut(k)), '#ffffff', 3);
      const k2 = (k - 0.18) / 0.82;
      if (k2 > 0) {
        g.globalAlpha = 0.7 * (1 - k2);
        dotEllipse(g, tx, ty, rx * (1.05 + 0.9 * easeOut(k2)), ry * (1.05 + 0.9 * easeOut(k2)), '#9fc4ff', 1);
      }
      g.globalAlpha = 1;
    }
  }
  const b = metal.broke.t / BREAK;
  if (b < 1) {
    const x = metal.broke.x * scale;
    const y = metal.broke.y * scale;
    const r = high * 0.95;
    // (A white flash where it was, for a few frames.)
    if (b < 0.2) {
      g.globalAlpha = 0.85 * (1 - b / 0.2);
      g.fillStyle = '#ffffff';
      g.beginPath();
      pixelDisc(g, x, y, r * (0.7 + 0.5 * b * 5));
      g.fill();
    }
    g.globalAlpha = 1 - b;
    dotEllipse(g, x, y, r * (1 + 1.1 * easeOut(b)), r * 0.9 * (1 + 1.1 * easeOut(b)), '#ffffff', 3);
    const b2 = (b - 0.12) / 0.88;
    if (b2 > 0) {
      g.globalAlpha = 0.8 * (1 - b2);
      dotEllipse(g, x, y, r * (1 + 1.8 * easeOut(b2)), r * 0.9 * (1 + 1.8 * easeOut(b2)), '#9fc4ff', 2);
    }
    g.globalAlpha = 1;
  }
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

const pad = { canvas: null as HTMLCanvasElement | null, g: null as G | null, data: null as ImageData | null, cap: 0 };
let wasOn = false;

/** How coarse it is, in screen px: pooling it's coarse; it comes clean; each shot sends it further back. */
function coarseness(dpr: number) {
  const s = metal.shield;
  const clean = s.taken > 0 ? [1, 4, 9, 15][Math.min(3, s.taken)] : 1 + 11 * (1 - s.fine) ** 2;
  return Math.max(1, Math.round(clean * dpr));
}

/** The scratch pad's room: it only ever grows, in steps, so his size changing by a pixel doesn't reallocate it. */
const PAD_STEP = 64;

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
  // (A canvas and its pixels, big enough for this and a step more: drawn into the corner of it, and only that corner put on the canvas and drawn from.)
  const room = Math.ceil(Math.max(sw, sh) / PAD_STEP) * PAD_STEP;
  pad.canvas ??= document.createElement('canvas');
  if (room > pad.cap || !pad.g || !pad.data) {
    pad.cap = Math.max(room, pad.cap);
    pad.canvas.width = pad.canvas.height = pad.cap;
    pad.g = pad.canvas.getContext('2d');
    pad.data = pad.g?.createImageData(pad.cap, pad.cap) ?? null;
  }
  if (!pad.g || !pad.data) return;
  const px = pad.data.data;
  const row = pad.cap;
  // (Even a thin one's got to read as something on him.)
  const cover = 0.5 + 0.9 * s.amount;
  for (let y = 0; y < sh; y++) {
    const ny = ((y + 0.5) / sh) * 2 - 1;
    for (let x = 0; x < sw; x++) {
      const i = (y * row + x) * 4;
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
  pad.g.putImageData(pad.data, 0, 0, 0, 0, sw, sh);
  g.imageSmoothingEnabled = false;
  const cx = Math.round(metal.at.x * dpr);
  const cy = Math.round(((metal.at.top + metal.at.bottom) / 2) * dpr);
  g.drawImage(pad.canvas, 0, 0, sw, sh, Math.round(cx - rx), Math.round(cy - ry), Math.round(rx * 2), Math.round(ry * 2));
  rimFlash(g, cx, cy, rx, ry, dpr);
}

/** The shield's forming, at full resolution: its whole rim flashes, and a bright run of it goes once round. */
function rimFlash(g: G, cx: number, cy: number, rx: number, ry: number, dpr: number) {
  const k = metal.beat.t / BEAT;
  if (k >= 1 || metal.beat.bare) return;
  const fade = (1 - k) ** 1.5;
  g.save();
  g.lineCap = 'butt';
  g.strokeStyle = '#ffffff';
  g.globalAlpha = fade;
  g.lineWidth = (4 + 12 * (1 - k)) * dpr;
  g.beginPath();
  g.ellipse(cx, cy, rx, ry, 0, 0, Math.PI * 2);
  g.stroke();
  // (And the whole of it blinks white, for the first few frames: the snap.)
  if (k < 0.22) {
    g.globalAlpha = 0.55 * (1 - k / 0.22);
    g.fillStyle = '#ffffff';
    g.beginPath();
    g.ellipse(cx, cy, rx, ry, 0, 0, Math.PI * 2);
    g.fill();
  }
  // The run: its head goes clockwise from the top in the beat's first part, a long tail after it.
  const head = -Math.PI / 2 + easeOut(Math.min(1, k / 0.7)) * Math.PI * 2;
  for (const [width, ink, alpha, tail] of [
    [16, '#9fc4ff', 0.55, 1.5],
    [6, '#ffffff', 1, 1.1],
  ] as const) {
    g.globalAlpha = alpha * (1 - k * k);
    g.strokeStyle = ink;
    g.lineWidth = width * dpr;
    g.beginPath();
    g.ellipse(cx, cy, rx, ry, 0, head - tail, head);
    g.stroke();
  }
  g.restore();
}
