import { bead, CHROME } from '@/components/trace-looks/mercury';
import { pixelDisc } from '@/components/trace-looks/shared';
import {
  COLD,
  clamp,
  cross,
  DUD,
  drawWord,
  easeIn,
  easeOut,
  fitSize,
  type G,
  gaugeScale,
  type HeatFrame,
  type HeatLook,
  HOT,
  hash,
  inked,
  jitter,
  KEY,
  label,
  lerp,
  line,
  notches,
  RED,
  rect,
  STEER,
  WHITE,
  wordWide,
} from './shared';

// B: glass. The gauge is a thermometer on the right edge: a glass tube with a chrome mercury column (the game's own liquid metal) climbing it, ticks up its side, a red band at the top. Overloaded,
// the tube bursts: shards and beads of mercury thrown across the view, and the view cracks like a lens from the tube, a crack for every direction, growing out edge to edge, the word stamped in
// the middle of them and then split along a diagonal and let slide. Locked out, the tube's frosted and the mercury falls past a crack; a dead press flashes the crack red; back, a cyan seam
// seals it from the bulb up.

const SHADES = ['#5d6f8f', '#9fb4d4', '#e4eeff', '#ffffff', '#e4eeff', '#aebfdc', '#6d7f9f', '#46556f', '#2f3b52'];
const GLASS = 'rgba(190, 215, 255, 0.2)';

type Tube = { tx: number; y1: number; y2: number };

function tube(
  g: G,
  f: HeatFrame,
  t: Tube,
  level: number,
  ink: { tint: string; strength: number },
  opts: { snapped: boolean; frost: boolean; crack: number; seal: number }
) {
  const { tx, y1, y2 } = t;
  const top = opts.snapped ? y1 + 16 : y1;
  // Glass: a keyline, its body, a bright edge down the left.
  rect(g, tx - 6, top - 2, 13, y2 - top + 4, KEY);
  g.fillStyle = KEY;
  g.beginPath();
  pixelDisc(g, tx, y2 + 7, 11);
  g.fill();
  rect(g, tx - 4, top, 9, y2 - top + 2, GLASS);
  g.fillStyle = GLASS;
  g.beginPath();
  pixelDisc(g, tx, y2 + 7, 9);
  g.fill();
  if (opts.snapped) {
    // (The top's gone: a ragged edge.)
    for (let i = -4; i <= 4; i++) rect(g, tx + i, top - 1 - Math.round(hash(i + 20) * 4), 1, 3, KEY);
  }
  // Mercury: nine columns of shade up the tube from the bulb.
  const lift = Math.round(clamp(level) * (y2 - y1));
  const my = y2 - lift;
  if (level > 0.005) {
    for (let i = 0; i < 9; i++) rect(g, tx - 4 + i, my, 1, y2 - my + 2, SHADES[i]);
    // (The meniscus.)
    rect(g, tx - 3, my - 1, 7, 1, '#ffffff');
    rect(g, tx - 2, my - 2, 5, 1, '#e4eeff');
    rect(g, tx - 1, my - 3, 3, 1, '#9fb4d4');
    // (What it's heated to: the column tints.)
    if (ink.strength > 0) {
      g.globalAlpha = ink.strength;
      rect(g, tx - 4, my, 9, y2 - my + 2, ink.tint);
      g.globalAlpha = 1;
    }
  }
  g.fillStyle = SHADES[2];
  g.beginPath();
  pixelDisc(g, tx, y2 + 7, 7);
  g.fill();
  g.fillStyle = ink.strength > 0 ? ink.tint : '#9fb4d4';
  g.globalAlpha = Math.max(0.2, ink.strength);
  g.beginPath();
  pixelDisc(g, tx + 2, y2 + 9, 5);
  g.fill();
  g.globalAlpha = 1;
  rect(g, tx - 3, y2 + 3, 2, 2, '#ffffff');
  // Ticks down its left: every tenth, longer at the half, red from seventy.
  for (let i = 0; i <= 10; i++) {
    const y = y2 - Math.round((i / 10) * (y2 - y1));
    const len = i % 5 === 0 ? 6 : 3;
    rect(g, tx - 8 - len, y, len, 1, KEY);
    rect(g, tx - 8 - len + 1, y, len - 1, 1, i >= 7 ? RED : COLD);
  }
  // The red band beside the top three tenths.
  const bandTop = y2 - Math.round(0.7 * (y2 - y1));
  rect(g, tx + 6, y1, 3, bandTop - y1, KEY);
  rect(g, tx + 7, y1, 1, bandTop - y1, 'rgba(255, 58, 42, 0.8)');
  // The glass's bright edge.
  if (!opts.snapped) rect(g, tx - 4, y1 + 1, 1, y2 - y1, 'rgba(255, 255, 255, 0.5)');
  if (opts.frost) {
    g.globalAlpha = 0.35;
    rect(g, tx - 4, top, 9, y2 - top, '#bfe8ff');
    g.globalAlpha = 1;
    for (let i = 0; i < 6; i++)
      rect(g, tx - 4 + Math.floor(hash(i + Math.floor(f.now * 3)) * 9), top + Math.floor(hash(i * 3 + Math.floor(f.now * 3)) * (y2 - top)), 1, 1, WHITE);
  }
  if (opts.crack > 0) {
    // A crack across it, a zigzag; red when it's flashed.
    const cy = Math.round(lerp(y2, y1, 0.55));
    const ink2 = opts.crack > 1 ? RED : WHITE;
    g.fillStyle = KEY;
    g.beginPath();
    line(g, tx - 6, cy, tx - 2, cy + 3, 3);
    line(g, tx - 2, cy + 3, tx + 1, cy - 2, 3);
    line(g, tx + 1, cy - 2, tx + 6, cy + 2, 3);
    g.fill();
    g.fillStyle = ink2;
    g.beginPath();
    line(g, tx - 6, cy + 1, tx - 2, cy + 4);
    line(g, tx - 2, cy + 4, tx + 1, cy - 1);
    line(g, tx + 1, cy - 1, tx + 6, cy + 3);
    g.fill();
  }
  if (opts.seal > 0) {
    // A cyan seam, travelling up, and what it's mended behind it.
    const sy = Math.round(y2 - opts.seal * (y2 - y1 + 12));
    rect(g, tx - 6, sy, 13, 2, STEER);
    g.globalAlpha = 0.4;
    rect(g, tx - 6, sy + 2, 13, 6, STEER);
    g.globalAlpha = 1;
  }
}

/** The cracks: one for every direction, from where the tube went, a zigzag growing out to the edge of the view, with a branch off each. */
function cracks(g: G, f: HeatFrame, ox: number, oy: number, grow: number, fade: number) {
  const n = 11;
  g.globalAlpha = fade;
  const lines: number[][] = [];
  for (let k = 0; k < n; k++) {
    // (Mostly left, as the tube's on the right edge; a few up and down it.)
    const a = Math.PI * (0.62 + (1.76 * (k + 0.5 + (hash(k) - 0.5) * 0.6)) / n);
    const full = f.w * (0.5 + hash(k + 7) * 0.5) * (Math.abs(Math.cos(a)) > 0.5 ? 1 : 0.55);
    const reach = full * easeOut(clamp((grow - hash(k + 3) * 0.08) / 0.4));
    const pts: number[] = [ox, oy];
    let x = ox;
    let y = oy;
    let dir = a;
    const branchAt = 0.4 + hash(k + 11) * 0.25;
    let branch: number[] | null = null;
    for (let d = 0; d < reach; d += 11) {
      dir += (hash(k * 31 + d) - 0.5) * 0.7;
      const step = Math.min(11, reach - d);
      x += Math.cos(dir) * step;
      y += Math.sin(dir) * step;
      pts.push(x, y);
      if (!branch && d > full * branchAt) branch = [x, y, dir + (hash(k + 5) < 0.5 ? 0.7 : -0.7)];
    }
    lines.push(pts);
    if (branch) {
      const b: number[] = [branch[0], branch[1]];
      let bx = branch[0];
      let by = branch[1];
      let bd = branch[2];
      const blen = Math.min(reach - full * branchAt, full * 0.28);
      for (let d = 0; d < blen; d += 9) {
        bd += (hash(k * 17 + d) - 0.5) * 0.8;
        bx += Math.cos(bd) * 9;
        by += Math.sin(bd) * 9;
        b.push(bx, by);
      }
      if (b.length > 2) lines.push(b);
    }
  }
  for (const [ink, thick, off] of [
    [KEY, 4, -1],
    [WHITE, 2, 0],
  ] as const) {
    g.fillStyle = ink;
    g.beginPath();
    for (const pts of lines) for (let i = 2; i < pts.length; i += 2) line(g, pts[i - 2] + off, pts[i - 1] + off, pts[i] + off, pts[i + 1] + off, thick);
    g.fill();
  }
  g.globalAlpha = 1;
}

/** BURST, stamped in the middle of the cracks on a ragged plate in chrome's bands (light, horizon, dark), then split on a diagonal and slid apart. */
function stamp(g: G, f: HeatFrame) {
  const t = f.blew;
  if (t < 0.1) return;
  const word = 'BURST';
  const size = fitSize(word, f.w * 0.7, 9);
  const wide = wordWide(word, size);
  const high = 7 * size;
  const shake = t < 0.3 ? Math.round((jitter(f.now, 40) - 0.5) * 7 * (1 - t / 0.3)) : 0;
  const x = Math.round((f.w - wide) / 2) + shake;
  const y = Math.round(f.h * 0.42 - high / 2);
  const u = clamp((t - 0.72) / 0.28);
  g.globalAlpha = 1 - u * u;
  // The plate: ragged top and bottom.
  g.fillStyle = 'rgba(4, 6, 12, 0.72)';
  g.beginPath();
  for (let px = x - 16; px <= x + wide + 16; px += 12) g.lineTo(px, y - 8 - Math.round(hash(px) * 5));
  for (let px = x + wide + 16; px >= x - 16; px -= 12) g.lineTo(px, y + high + 8 + Math.round(hash(px + 9) * 5));
  g.closePath();
  g.fill();
  const cx = x + wide / 2;
  for (const side of [-1, 1]) {
    g.save();
    g.beginPath();
    const lean = high * 0.55;
    g.moveTo(cx + lean, y - 40);
    g.lineTo(cx - lean, y + high + 40);
    g.lineTo(side < 0 ? x - 60 : x + wide + 60, y + high + 40);
    g.lineTo(side < 0 ? x - 60 : x + wide + 60, y - 40);
    g.closePath();
    g.clip();
    const away = easeIn(u);
    g.translate(Math.round(side * away * wide * 0.4), Math.round(-side * away * 26));
    inked(g, word, x, y, size, '#ffffff', KEY, 1, '#c8201c', Math.max(2, Math.round(size / 2)));
    for (const [from, ink] of [
      [3, '#b8d0f5'],
      [5, '#6f8fc4'],
    ] as const) {
      g.save();
      g.beginPath();
      g.rect(x - 4, y + from * size, wide + 8, high);
      g.clip();
      drawWord(g, word, x, y, size, ink);
      g.restore();
    }
    g.restore();
  }
  g.globalAlpha = 1;
}

function draw(f: HeatFrame) {
  const { g, w, h } = f;
  const K = gaugeScale(f);
  const ent = f.over || f.blown || f.ready ? 1 : smoothIn(f.heat / 0.12);
  const rattle = f.dudding ? Math.round((jitter(f.now, 40) - 0.5) * 5) : 0;
  const t: Tube = { tx: Math.round(w - 17 * K + (1 - ent) * 30 + rattle), y1: Math.round(h * 0.26), y2: Math.round(h * 0.68) };
  const warmth = clamp((f.heat - 0.35) / 0.5);
  const tint = f.heat > HOT ? '#ff3a2a' : '#ff9a1e';
  const lbl = (word: string, ink: string) => label(g, word, t.tx - 2, t.y2 + 22 * K, ink, K);
  const tubeK = (level: number, ink: { tint: string; strength: number }, opts: { snapped: boolean; frost: boolean; crack: number; seal: number }) => {
    g.save();
    g.scale(K, K);
    tube(g, f, { tx: t.tx / K, y1: t.y1 / K, y2: t.y2 / K }, level, ink, opts);
    g.restore();
  };
  if (f.blown) {
    const b = f.blew;
    const ox = t.tx - 2;
    const oy = t.y1 + 12;
    // The burst: white along the tube, its mercury and glass thrown out, and the cracks.
    tubeK(0, { tint, strength: 0 }, { snapped: true, frost: false, crack: 0, seal: 0 });
    if (b < 0.1) {
      g.globalAlpha = 1 - b / 0.1;
      rect(g, t.tx - 12, t.y1 - 4, 25, t.y2 - t.y1 + 30, WHITE);
      rect(g, 0, t.y1 + 6, w, 4, 'rgba(255, 255, 255, 0.7)');
      g.globalAlpha = 1;
    }
    if (b > 0.02) cracks(g, f, ox, oy, b - 0.02, 1 - clamp((b - 0.72) / 0.28));
    // Glass, thrown left.
    g.fillStyle = '#dfeaff';
    g.beginPath();
    for (let i = 0; i < 16; i++) {
      const v = 70 + hash(i) * 260;
      const ang = Math.PI * (0.55 + hash(i + 40) * 0.9);
      const x = ox + Math.cos(ang) * v * b;
      const y = oy + Math.sin(ang) * v * b + 420 * b * b;
      g.rect(Math.round(x), Math.round(y), 3, 2);
    }
    g.fill();
    // Mercury, in beads.
    for (let i = 0; i < 7; i++) {
      const v = 90 + hash(i + 70) * 200;
      const ang = Math.PI * (0.62 + hash(i + 80) * 0.7);
      const x = ox + Math.cos(ang) * v * b;
      const y = oy + 20 + Math.sin(ang) * v * b + 520 * b * b;
      if (x > -6 && y < h + 6) bead(g, x, y, 2 + Math.round(hash(i + 90) * 2), CHROME, 0);
    }
    stamp(g, f);
  } else {
    if (f.heat > 0.02 || f.over) {
      const level = f.heat;
      const sealing = f.ready ? clamp(f.back / 0.45) : 0;
      tube(g, f, t, level, f.over ? { tint: '#ff3a2a', strength: f.heat > 0.66 ? 0.45 : 0 } : { tint, strength: warmth * 0.7 }, {
        snapped: false,
        frost: f.over,
        crack: f.over ? (f.dudding && Math.floor(f.now * 24) % 2 ? 2 : 1) : f.ready && sealing < 1 ? 1 : 0,
        seal: sealing < 1 ? sealing : 0,
      });
    } else if (f.ready) {
      tubeK(0, { tint, strength: 0 }, { snapped: false, frost: false, crack: 0, seal: clamp(f.back / 0.45) });
    }
    const word = f.ready ? 'SEALED' : f.over ? (f.dudding ? 'JAM' : 'COOL') : f.heat > HOT ? (Math.floor(f.now * 10) % 2 ? 'HOT' : 'HEAT') : 'HEAT';
    lbl(word, f.ready ? STEER : f.over ? (f.dudding ? RED : '#bfe8ff') : f.heat > HOT ? RED : f.heat > 0.4 ? '#ffb300' : COLD);
  }
  if (f.dudding && f.live) cross(g, f.px, f.py, 7 + Math.round((f.dud / DUD) * 8), RED);
  else if (!f.blown) notches(g, f, f.over ? '#bfe8ff' : f.heat > HOT ? RED : COLD, f.over ? 0.2 : f.heat);
}

const smoothIn = (k: number) => {
  const c = clamp(k);
  return c * c * (3 - 2 * c);
};

export const glass: HeatLook = { id: 'b', name: 'glass', draw };
