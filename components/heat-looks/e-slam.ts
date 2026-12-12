import {
  clamp,
  cross,
  DUD,
  drawWord,
  easeBack,
  easeIn,
  easeOut,
  fitSize,
  type G,
  gaugeScale,
  type HeatFrame,
  type HeatLook,
  HOT,
  hash,
  hazard,
  inked,
  jitter,
  KEY,
  label,
  lerp,
  notches,
  RED,
  rect,
  STEER,
  WARM,
  WHITE,
  wordPath,
  wordWide,
} from './shared';

// E: slam. Caution tape. The gauge is a heavy bar low in the middle filled with hazard stripes that march faster the hotter it is, yellow to orange to red, a tab on its end saying what it is.
// Overloaded, two strips of tape slam in across the view from opposite sides and the word comes in as two halves, OVER from the left and LOAD from the right, meeting with a seam of white and
// a shake, their letters filled with the same stripes marching; then the halves and the tape are thrown back out the way they came. Locked out, the bar drains in cold stripes behind a padlock;
// a dead press shakes it red; back, it floods cyan with a glint.

const YELLOW = '#ffd400';
const BLACK = '#141008';

const tapeInk = (heat: number): [string, string] => (heat > HOT ? [RED, '#2a0606'] : heat > WARM ? ['#ff9a1a', '#241200'] : [YELLOW, '#1a1500']);

function padlock(g: G, x: number, y: number, ink: string) {
  rect(g, x - 1, y + 3, 9, 7, KEY);
  rect(g, x, y + 4, 7, 5, ink);
  rect(g, x + 3, y + 6, 1, 2, KEY);
  rect(g, x + 1, y - 1, 5, 1, ink);
  rect(g, x + 1, y, 1, 4, ink);
  rect(g, x + 5, y, 1, 4, ink);
}

/** A word's letters filled with stripes, on a keyline and a hard drop. */
function striped(g: G, word: string, x: number, y: number, size: number, a: string, b: string, march: number, drop: number) {
  inked(g, word, x, y, size, KEY, KEY, 2, '#6a0a08', drop);
  g.save();
  g.beginPath();
  wordPath(g, word, x, y, size);
  g.clip();
  hazard(g, x - 4, y - 2, wordWide(word, size) + 8, 7 * size + 4, march, a, b, Math.max(3, size));
  g.restore();
}

function bar(
  g: G,
  x: number,
  y: number,
  bw: number,
  fill: number,
  o: { a: string; b: string; flow: number; tab: string; tabInk: string; word: string; shake: number; lock: boolean; sweep: number }
) {
  const bh = 11;
  const dx = o.shake;
  const tabW = wordWide(o.word, 1) + 7;
  // The tab on its left end, in the colour of what it's saying.
  rect(g, x - tabW + dx - 2, y - 2, tabW + 2, bh + 4, KEY);
  rect(g, x - tabW + dx - 1, y - 1, tabW, bh + 2, o.tab);
  drawWord(g, o.word, x - tabW + dx + 2, y + 2, 1, o.tabInk);
  // The bar.
  rect(g, x - 2 + dx, y - 2, bw + 4, bh + 4, KEY);
  rect(g, x - 1 + dx, y - 1, bw + 2, bh + 2, '#2a3148');
  hazard(g, x + dx, y, bw, bh, 0, '#0d111c', '#0a0d16', 5);
  const lit = Math.round(bw * clamp(fill));
  if (lit > 0) {
    hazard(g, x + dx, y, lit, bh, o.flow, o.a, o.b, 5);
    // (A cap on the end of it, and a bright line along its top.)
    rect(g, x + dx + lit - 2, y, 2, bh, WHITE);
    rect(g, x + dx, y, lit, 1, 'rgba(255, 255, 255, 0.5)');
    if (o.sweep > 0) {
      g.globalAlpha = 0.7;
      rect(g, x + dx + (lit + 10) * o.sweep - 10, y, 6, bh, WHITE);
      g.globalAlpha = 1;
    }
  }
  // Ticks a quarter along.
  for (const q of [0.25, 0.5, 0.75]) rect(g, x + dx + Math.round(bw * q), y - 4, 1, 3, q < fill ? WHITE : '#5a6480');
  if (o.lock) padlock(g, x + dx + bw + 5, y + 1, '#bfe8ff');
}

function draw(f: HeatFrame) {
  const { g, w, h } = f;
  const K = gaugeScale(f);
  const bw = Math.round(clamp(w * 0.46, 110, 270) / K);
  const bx = Math.round((w / K - bw) / 2 + 6);
  const by = Math.round((h * 0.85) / K);
  const [a, b] = tapeInk(f.heat);
  const pct = String(Math.round(f.heat * 100)).padStart(3, '0');
  const ent = f.over || f.blown || f.ready ? 1 : easeOut(f.heat / 0.1);
  const yy = by + Math.round((1 - ent) * 24);
  if (!f.blown) {
    g.save();
    g.scale(K, K);
    const hot = f.heat > HOT && !f.over;
    if (f.ready) {
      const k = f.back / 0.7;
      bar(g, bx, yy, bw, 1, { a: STEER, b: '#06242c', flow: f.now * 90, tab: STEER, tabInk: KEY, word: 'GO', shake: 0, lock: false, sweep: clamp(k * 1.6) });
    } else if (f.over) {
      const jam = f.dudding;
      const shake = jam ? Math.round((jitter(f.now, 40) - 0.5) * 8) : 0;
      const cold = f.heat > 0.33;
      bar(g, bx, yy, bw, f.heat, {
        a: jam ? (Math.floor(f.now * 30) % 2 ? RED : WHITE) : cold ? '#ff6a4a' : '#bfe8ff',
        b: jam ? '#2a0606' : cold ? '#2a0e0a' : '#10202c',
        flow: -f.now * 24,
        tab: jam ? RED : '#bfe8ff',
        tabInk: KEY,
        word: jam ? 'JAM' : 'LOCK',
        shake,
        lock: true,
        sweep: 0,
      });
    } else {
      bar(g, bx, yy, bw, f.heat, {
        a,
        b,
        flow: f.now * (20 + f.heat * 110),
        tab: hot && Math.floor(f.now * 10) % 2 ? WHITE : a,
        tabInk: KEY,
        word: hot ? 'HOT' : 'HEAT',
        shake: 0,
        lock: false,
        sweep: 0,
      });
      // The rate, at the bar's other end.
      label(g, pct, bx + bw + 14, yy + 2, a, 1);
    }
    g.restore();
    if (f.dudding && f.live) cross(g, f.px, f.py, 7 + Math.round((f.dud / DUD) * 8), RED);
    else notches(g, f, f.over ? '#bfe8ff' : a, f.over ? 0.2 : f.heat);
    return;
  }
  // The slam.
  const t = f.blew;
  const word1 = 'OVER';
  const word2 = 'LOAD';
  const size = fitSize(word1, w * 0.45, 10);
  const half = wordWide(word1, size);
  const high = 7 * size;
  const cy = Math.round(h * 0.46);
  const tapeH = 10;
  const gap = Math.round(high / 2 + 8);
  const arrive = easeOut(clamp(t / 0.1));
  const out = easeIn(clamp((t - 0.72) / 0.28));
  const march = f.now * 140;
  // Tape: the top from the left, the bottom from the right, and back out the other ways.
  g.globalAlpha = 1;
  const topX = -w * (1 - arrive) + w * out;
  const botX = w * (1 - arrive) - w * out;
  g.fillStyle = 'rgba(0, 0, 0, 0.32)';
  g.fillRect(0, cy - gap, w, gap * 2);
  hazard(g, topX, cy - gap - tapeH, w, tapeH, march, YELLOW, BLACK, 7);
  hazard(g, botX, cy + gap, w, tapeH, -march, YELLOW, BLACK, 7);
  rect(g, topX, cy - gap - tapeH - 1, w, 1, KEY);
  rect(g, topX, cy - gap - 1, w, 1, KEY);
  rect(g, botX, cy + gap - 1, w, 1, KEY);
  rect(g, botX, cy + gap + tapeH, w, 1, KEY);
  // The halves: in from their sides with an overshoot, shaking where they meet, out again.
  const land = clamp((t - 0.05) / 0.14);
  const e = easeBack(land);
  const shake = t > 0.17 && t < 0.34 ? Math.round((jitter(f.now, 40) - 0.5) * 8 * (1 - (t - 0.17) / 0.17)) : 0;
  const seam = Math.round(w / 2);
  const xl = Math.round(lerp(-half - 20, seam - half - 2, e) - out * w * 0.7 + shake);
  const xr = Math.round(lerp(w + 20, seam + 2, e) + out * w * 0.7 + shake);
  const wy = cy - Math.round(high / 2);
  const drop = Math.max(2, Math.round(size / 3));
  const ink = t < 0.34 ? [WHITE, '#ffb300'] : ['#fff2a8', '#ff4a1a'];
  striped(g, word1, xl, wy, size, ink[0], ink[1], -march * 0.5, drop);
  striped(g, word2, xr, wy, size, ink[0], ink[1], march * 0.5, drop);
  // The seam: white for a few frames where they meet, with sparks thrown off it.
  if (t > 0.15 && t < 0.28) {
    const k = (t - 0.15) / 0.13;
    g.globalAlpha = 1 - k;
    rect(g, seam - 1, cy - gap, 3, gap * 2, WHITE);
    g.fillStyle = YELLOW;
    g.beginPath();
    for (let i = 0; i < 14; i++) {
      const dir = hash(i) < 0.5 ? -1 : 1;
      g.rect(seam + Math.round(dir * (4 + hash(i + 3) * 70 * easeOut(k))), cy - gap + Math.round(hash(i + 7) * gap * 2), 3, 2);
    }
    g.fill();
    g.globalAlpha = 1;
  }
  // The rim of the view, hit.
  if (t < 0.12) {
    g.globalAlpha = (1 - t / 0.12) * 0.5;
    rect(g, 0, 0, w, h, '#fff4dc');
    g.globalAlpha = 1;
  }
  if (t < 0.5 && f.live) {
    g.globalAlpha = 1 - t / 0.5;
    notches(g, f, RED, 1);
    g.globalAlpha = 1;
  }
}

export const slam: HeatLook = { id: 'e', name: 'slam', draw };
