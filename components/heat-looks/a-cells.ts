import {
  AMBER,
  BLOW,
  cellsOf,
  clamp,
  cross,
  DUD,
  easeOut,
  fitSize,
  type G,
  gaugeScale,
  type HeatFrame,
  type HeatLook,
  HOT,
  hash,
  jitter,
  KEY,
  label,
  lerp,
  notches,
  RED,
  rect,
  ring,
  STEER,
  smooth,
  WHITE,
  wordWide,
} from './shared';

// A: cells. The gauge is a ladder of twelve charge cells up the left edge, each filling as the heat reaches it. Overloaded, the cells don't just go out: every one of them is thrown off the
// ladder and flies across the view to its place in the word, which is built out of them block by block, held, and then let fall. Locked out, the ladder drains from the top with a marker on
// the last lit cell; a dead press rattles it; and when it's back a band of cyan runs up it and out.

const N = 12;
const RAMP = ['#ffd36a', '#ffc233', '#ffb300', '#ffa000', '#ff8a1e', '#ff7a1a', '#ff6a22', '#ff5a28', '#ff4a2a', '#ff3a2a', '#ff2a2a', '#ff1f2a'];
const COOL = '#bfe8ff';
let CELL_W = 9;

const cellInk = (i: number, f: HeatFrame) => {
  if (!f.over) return RAMP[i];
  // (Locked out: the hot end stays red till it's run down, then it goes pale.)
  return f.heat > 0.66 ? RAMP[Math.max(i, 9)] : f.heat > 0.33 ? RAMP[Math.max(i, 6)] : COOL;
};

function ladder(g: G, f: HeatFrame, x0: number, top: number, cellH: number, lit: number, ink: (i: number) => string, dark = '#10131c') {
  const pitch = cellH + 1;
  for (let i = 0; i < N; i++) {
    // (The bottom cell's the first.)
    const y = top + (N - 1 - i) * pitch;
    rect(g, x0 - 1, y - 1, CELL_W + 2, cellH + 2, KEY);
    rect(g, x0, y, CELL_W, cellH, dark);
    const share = clamp(lit - i);
    if (share <= 0) continue;
    const colour = ink(i);
    rect(g, x0, y, Math.max(1, CELL_W * share), cellH, colour);
    rect(g, x0, y, Math.max(1, CELL_W * share), 1, 'rgba(255, 255, 255, 0.55)');
    rect(g, x0, y + cellH - 1, Math.max(1, CELL_W * share), 1, 'rgba(0, 0, 0, 0.35)');
    // (A glow off the hot ones.)
    if (share >= 1 && i >= 8) rect(g, x0 + CELL_W + 1, y, 2, cellH, `rgba(255, 70, 40, ${0.25 + 0.15 * Math.sin(f.now * 14 + i)})`);
  }
}

/** The word built from the cells: each flies from a ladder cell to its place, lands white, settles to rows of heat, holds, and falls. */
function built(g: G, f: HeatFrame, x0: number, top: number, cellH: number) {
  const t = f.blew;
  const word = 'OVERLOAD';
  const size = fitSize(word, f.w - 20, 9);
  const wide = wordWide(word, size);
  const wx = Math.round((f.w - wide) / 2);
  const wy = Math.round(f.h * 0.4 - 3.5 * size);
  const cells = cellsOf(word);
  const fall = Math.max(0, t - 0.72) / 0.28;
  const flicker = t > 0.4 && t < 0.72 && jitter(f.now, 16) > 0.55;
  const rows = ['#ffffff', '#fff0b0', '#ffd24a', '#ffb300', '#ff8a1e', '#ff5a28', '#ff3a2a'];
  const flying: number[] = [];
  const landed: number[][] = rows.map(() => []);
  const keys: number[] = [];
  for (let j = 0; j < cells.length; j += 2) {
    const n = j / 2;
    const tx = wx + cells[j] * size;
    const ty = wy + cells[j + 1] * size;
    const row = cells[j + 1];
    const k = n % N;
    const sx = x0 + CELL_W / 2;
    const sy = top + (N - 1 - k) * (cellH + 1);
    const delay = 0.05 + hash(n + 4) * 0.2;
    const u = clamp((t - delay) / 0.2);
    if (u <= 0) continue;
    let x = tx;
    let y = ty;
    if (u < 1) {
      const e = easeOut(u);
      x = lerp(sx, tx, e);
      y = lerp(sy, ty, e) - Math.sin(u * Math.PI) * (10 + hash(n) * 30);
      flying.push(Math.round(x), Math.round(y));
      continue;
    }
    // Falling: each in its own time, away from the middle.
    const away = clamp((fall - hash(n + 9) * 0.3) / 0.7);
    if (away > 0) {
      x += (hash(n + 2) - 0.5) * 160 * away * away;
      y += 520 * away * away;
    }
    const since = t - delay - 0.2;
    const group = flicker || since < 0.06 ? 0 : row;
    landed[group].push(Math.round(x), Math.round(y));
    keys.push(Math.round(x), Math.round(y));
  }
  g.globalAlpha = 1 - fall * 0.6;
  // Where they've landed, on a keyline, then in their rows.
  g.fillStyle = KEY;
  g.beginPath();
  for (let i = 0; i < keys.length; i += 2) g.rect(keys[i] - 1, keys[i + 1] - 1, size + 2, size + 2);
  g.fill();
  landed.forEach((list, r) => {
    g.fillStyle = rows[r];
    g.beginPath();
    for (let i = 0; i < list.length; i += 2) g.rect(list[i], list[i + 1], size, size);
    g.fill();
  });
  // In the air: ladder cells, amber, with a streak behind each.
  g.fillStyle = AMBER;
  g.beginPath();
  const fs = Math.max(size, 4);
  for (let i = 0; i < flying.length; i += 2) g.rect(flying[i] - Math.round(fs / 2), flying[i + 1] - Math.round(fs / 2), fs, fs);
  g.fill();
  g.globalAlpha = 0.4;
  g.fillStyle = RED;
  g.beginPath();
  for (let i = 0; i < flying.length; i += 2) g.rect(flying[i] - Math.round(fs / 2) - fs, flying[i + 1] - Math.round(fs / 2) + 1, fs, Math.max(2, fs - 2));
  g.fill();
  g.globalAlpha = 1;
}

function draw(f: HeatFrame) {
  const { g, w, h } = f;
  const u = gaugeScale(f);
  const ls = u > 1 ? 2 : 1;
  CELL_W = Math.round(8 * (u > 1 ? 2 : 1.2));
  const cellH = Math.round(4.6 * (u > 1 ? 2 : 1.3));
  const top = Math.round(h * 0.5 - (N * (cellH + 1)) / 2);
  const bottom = top + N * (cellH + 1);
  const ent = f.over || f.blown || f.ready ? 1 : smooth(f.heat / 0.12);
  const shake = f.dudding ? Math.round((jitter(f.now, 40) - 0.5) * 6) : f.blown && f.blew < 0.12 ? Math.round((jitter(f.now, 40) - 0.5) * 5) : 0;
  const x0 = Math.round(8 - (1 - ent) * 30 + shake);
  const lit = f.heat * N;
  const ink = (i: number) => (f.dudding && jitter(f.now, 30) > 0.5 ? WHITE : cellInk(i, f));
  // The hot end of the ladder's marked, as a bracket, from the cell the arc goes red at.
  const zone = (cellH + 1) * 4;
  rect(g, x0 - 5, top - 1, 2, zone, 'rgba(255, 58, 42, 0.55)');
  if (f.blown) {
    // Spent: every cell's been thrown off it. Its frame flashes white, then blinks red.
    ladder(g, f, x0, top, cellH, 0, ink);
    const flash = f.blew < 0.1 ? WHITE : Math.floor(f.now * 10) % 2 ? RED : KEY;
    rect(g, x0 - 3, top - 3, CELL_W + 6, 2, flash);
    rect(g, x0 - 3, bottom + 1, CELL_W + 6, 2, flash);
    rect(g, x0 - 3, top - 1, 2, bottom - top + 2, flash);
    rect(g, x0 + CELL_W + 1, top - 1, 2, bottom - top + 2, flash);
    // The flash, a column of white off the ladder and across.
    if (f.blew < 0.1) {
      g.globalAlpha = 1 - f.blew / 0.1;
      rect(g, 0, top - 4, w * easeOut(f.blew / 0.1), bottom - top + 8, 'rgba(255, 240, 210, 0.5)');
      g.globalAlpha = 1;
    }
    built(g, f, x0, top, cellH);
    // (The sight's thrown a ring, red.)
    if (f.live && f.blew < BLOW * 0.5) {
      g.globalAlpha = 1 - f.blew / (BLOW * 0.5);
      notches(g, f, RED, 1);
      g.globalAlpha = 1;
    }
  } else if (f.heat > 0.02) {
    if (f.ready) {
      // Back: a band of cyan runs up the ladder and out.
      const k = (f.back / 0.55) * (N + 4);
      ladder(g, f, x0, top, cellH, 0, () => STEER);
      for (let i = 0; i < N; i++) {
        if (i < k - 4 || i > k) continue;
        rect(g, x0, top + (N - 1 - i) * (cellH + 1), CELL_W, cellH, i > k - 1 ? WHITE : STEER);
      }
    } else ladder(g, f, x0, top, cellH, lit, ink);
  }
  if (!f.blown && f.heat <= 0.02 && f.ready) {
    const k = clamp(f.back / 0.55) * (N + 4);
    ladder(g, f, x0, top, cellH, 0, () => STEER);
    for (let i = 0; i < N; i++) {
      if (i < k - 4 || i > k) continue;
      rect(g, x0, top + (N - 1 - i) * (cellH + 1), CELL_W, cellH, i > k - 1 ? WHITE : STEER);
    }
  }
  // Locked out: a marker on the top lit cell, pointing down, blinking.
  if (f.over && !f.blown && f.heat > 0.02 && Math.floor(f.now * 5) % 2) {
    const i = Math.min(N - 1, Math.floor(lit));
    const y = top + (N - 1 - i) * (cellH + 1) + Math.round(cellH / 2) - 2;
    g.fillStyle = KEY;
    g.fillRect(x0 + CELL_W + 3, y - 1, 7, 7);
    g.fillStyle = WHITE;
    for (let r = 0; r < 4; r++) g.fillRect(x0 + CELL_W + 4 + r, y + r, 4 - r, 1);
  }
  // The word under it.
  const word = f.ready && !f.blown ? 'GO' : f.over ? (f.dudding ? 'LOCK' : 'COOL') : f.heat > HOT ? (Math.floor(f.now * 10) % 2 ? 'HOT' : 'HEAT') : 'HEAT';
  const wink =
    f.ready && !f.blown
      ? Math.floor(f.now * 14) % 2
        ? WHITE
        : STEER
      : f.over
        ? f.dudding
          ? RED
          : cellInk(Math.max(0, Math.min(N - 1, Math.floor(lit))), f)
        : cellInk(Math.min(N - 1, Math.floor(lit)), f);
  if (!f.blown) label(g, word, x0 + CELL_W / 2 + Math.round(wordWide(word, ls) / 2) - 4, bottom + 4, wink, ls);
  if (f.dudding && f.live) cross(g, f.px, f.py, 7 + Math.round((f.dud / DUD) * 8), RED);
  else if (!f.blown) notches(g, f, f.over ? (f.heat > 0.33 ? RED : COOL) : cellInk(Math.min(N - 1, Math.floor(lit)), f), f.over ? 0.2 : f.heat);
  if (f.ready && f.live) {
    g.globalAlpha = 1 - f.back / 0.7;
    ring(g, f.px, f.py, 10 + (f.back / 0.7) * 22, 1, WHITE, 2);
    g.globalAlpha = 1;
  }
}

export const cells: HeatLook = { id: 'a', name: 'cells', draw };
