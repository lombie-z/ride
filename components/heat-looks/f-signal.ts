import {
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
  jitter,
  KEY,
  notches,
  RED,
  rect,
  STEER,
  strip,
  WHITE,
  wordWide,
} from './shared';

// F: signal. The picture itself is the gauge: the hotter the taser, the worse the video. Scanlines close in over the whole view, a tracking bar rolls down it faster, and the on-screen
// display in the corner (TEMP, a number, a row of cells) tears into slices and splits into red and cyan. Overloaded, the picture goes: colour bars and a band of snow slam across the view,
// OVERLOAD torn into strips and split in red and cyan, the tears coming back twice, and then the band collapses to a line. Locked out, the picture comes back as it cools; a dead press
// rolls the hold; and when it's back, a bright line wipes down the view and ONLINE comes up in cyan.

const BARS = ['#ffffff', '#ffe400', '#00e8ff', '#18e83a', '#ff20e8', '#ff2030', '#2038ff'];
const RGB_RED = '#ff1840';
const RGB_CYAN = '#18e8ff';

function scanlines(g: G, f: HeatFrame, k: number) {
  if (k <= 0.01) return;
  g.fillStyle = `rgba(0, 0, 0, ${(0.32 * k).toFixed(3)})`;
  g.beginPath();
  for (let y = 0; y < f.h; y += 3) g.rect(0, y, f.w, 1);
  g.fill();
}

function tracking(g: G, f: HeatFrame, k: number) {
  if (k <= 0.05) return;
  const y = Math.round(((f.now * (24 + k * 150)) % (f.h + 40)) - 20);
  g.fillStyle = `rgba(255, 255, 255, ${(0.06 + 0.07 * k).toFixed(3)})`;
  g.fillRect(0, y, f.w, 12);
  // Its noise: a few short bright dashes along it.
  g.fillStyle = `rgba(255, 255, 255, ${(0.25 + 0.4 * k).toFixed(3)})`;
  g.beginPath();
  for (let i = 0; i < 6 + Math.round(k * 12); i++)
    g.rect(Math.round(hash(i + Math.floor(f.now * 20)) * f.w), y + Math.round(hash(i * 3) * 11), 6 + Math.round(hash(i + 9) * 20), 1);
  g.fill();
}

/** The on-screen display, cut in horizontal slices that slip sideways, each drawn three times: red and cyan standing off a white. */
function osd(g: G, f: HeatFrame, x: number, y: number, o: { word: string; ink: string; k: number; ready: boolean }) {
  const cells = 16;
  const lit = Math.round(f.heat * cells);
  const num = String(Math.round(f.heat * 300)).padStart(3, '0');
  const split = Math.round(o.k * 3);
  const slices = [0, 9, 26, 38];
  const blockH = 38;
  const glitch = hash(Math.floor(f.now * 12)) < o.k * 0.9;
  const pass = (dx: number, dy: number, ink: string) => {
    drawWord(g, o.word, x + dx, y + dy, 1, ink);
    drawWord(g, num, x + dx, y + 11 + dy, 2, ink);
    g.fillStyle = ink;
    g.beginPath();
    g.rect(x + dx, y + 29 + dy, 1, 9);
    g.rect(x + dx, y + 29 + dy, 3, 1);
    g.rect(x + dx, y + 37 + dy, 3, 1);
    g.rect(x + cells * 5 + 3 + dx, y + 29 + dy, 1, 9);
    g.rect(x + cells * 5 + 1 + dx, y + 29 + dy, 3, 1);
    g.rect(x + cells * 5 + 1 + dx, y + 37 + dy, 3, 1);
    for (let i = 0; i < cells; i++) if (i < lit) g.rect(x + 3 + i * 5 + dx, y + 31 + dy, 4, 6);
    g.fill();
  };
  // A dark plate behind, so it reads over anything.
  rect(g, x - 5, y - 4, cells * 5 + 14, blockH + 8, 'rgba(4, 6, 12, 0.6)');
  for (let s = 0; s < slices.length; s++) {
    const top = slices[s];
    const bottom = s + 1 < slices.length ? slices[s + 1] : blockH + 4;
    const slip = glitch && hash(Math.floor(f.now * 12) * 7 + s) < 0.6 ? Math.round((hash(Math.floor(f.now * 12) + s * 5) - 0.5) * 2 * (4 + o.k * 14)) : 0;
    g.save();
    g.beginPath();
    g.rect(x - 30, y + top - 2, cells * 5 + 70, bottom - top);
    g.clip();
    if (split > 0) {
      g.globalCompositeOperation = 'lighter';
      pass(slip - split, 0, RGB_RED);
      pass(slip + split, 0, RGB_CYAN);
      g.globalCompositeOperation = 'source-over';
    }
    pass(slip, 0, split > 0 ? 'rgba(255, 255, 255, 0.9)' : o.ink);
    g.restore();
  }
}

function snow(g: G, f: HeatFrame, y: number, high: number) {
  const cols = Math.ceil(f.w / 4);
  const rows = Math.max(1, Math.ceil(high / 3));
  const frame = Math.floor(f.now * 30);
  const tones = ['#ffffff', '#b8b8c0', '#6a6a78'];
  for (let tone = 0; tone < tones.length; tone++) {
    g.fillStyle = tones[tone];
    g.beginPath();
    for (let c = 0; c < cols; c++) for (let r = 0; r < rows; r++) if (hash(c * 131 + r * 17 + frame * 7 + tone * 3) < 0.1) g.rect(c * 4, y + r * 3, 4, 3);
    g.fill();
  }
}

function draw(f: HeatFrame) {
  const { g, w, h } = f;
  const K = gaugeScale(f);
  const x = 0;
  const y = 0;
  if (!f.blown) {
    const k = clamp((f.heat - 0.12) / 0.88);
    const ink = f.ready ? STEER : f.over ? '#bfe8ff' : f.heat > HOT ? RED : f.heat > 0.4 ? '#ffb300' : '#dfe9ff';
    scanlines(g, f, f.over ? k : k * 0.8);
    tracking(g, f, k);
    const word = f.ready ? 'ONLINE' : f.dudding ? 'ERROR' : f.over ? 'WAIT' : f.heat > HOT && Math.floor(f.now * 8) % 2 ? 'HOT' : 'TEMP';
    g.save();
    g.translate(34, h - 14 - 44 * K);
    g.scale(K, K);
    osd(g, f, x, y, { word, ink: f.dudding ? RED : ink, k: f.dudding ? 1 : f.ready ? 0 : k, ready: f.ready });
    g.restore();
    if (f.dudding) {
      // The hold slips: a bar of the picture jumps down the view.
      const by = Math.round((f.dud / DUD) * (h + 40) - 20);
      g.fillStyle = 'rgba(255, 255, 255, 0.3)';
      g.fillRect(0, by, w, 9);
      g.fillStyle = 'rgba(0, 0, 0, 0.5)';
      g.fillRect(0, by + 9, w, 3);
    }
    if (f.ready) {
      // A line wipes down the view, bright, with a wake; and bars flash by the display.
      const wy = Math.round(easeOut(f.back / 0.35) * (h + 12));
      if (f.back < 0.35) {
        g.fillStyle = 'rgba(255, 255, 255, 0.18)';
        g.fillRect(0, wy - 24, w, 24);
        rect(g, 0, wy, w, 2, WHITE);
      }
      if (f.back < 0.5) for (let i = 0; i < BARS.length; i++) rect(g, 34 + i * 8 * K, h - 14 - 44 * K - 12, 8 * K, 4, BARS[i]);
    }
    if (f.dudding && f.live) cross(g, f.px, f.py, 7 + Math.round((f.dud / DUD) * 8), RED);
    else notches(g, f, ink, f.over ? 0.2 : f.heat);
    return;
  }
  // The picture goes.
  const t = f.blew;
  const word = 'OVERLOAD';
  const size = fitSize(word, w - 30, 7);
  const wide = wordWide(word, size);
  const high = 7 * size;
  const full = high + 28;
  const cy = Math.round(h * 0.42);
  const open = easeOut(clamp(t / 0.05));
  const u = clamp((t - 0.75) / 0.25);
  const bandH = Math.max(2, Math.round(full * open * (1 - easeIn(clamp(u / 0.6)))));
  const top = cy - Math.round(bandH / 2);
  scanlines(g, f, 1);
  if (t < 0.07) {
    g.globalAlpha = 0.6 * (1 - t / 0.07);
    rect(g, 0, 0, w, h, WHITE);
    g.globalAlpha = 1;
  }
  // The band: snow, bars along its top, and the word torn in strips.
  g.save();
  g.beginPath();
  g.rect(0, top, w, bandH);
  g.clip();
  rect(g, 0, top, w, bandH, 'rgba(6, 6, 14, 0.84)');
  snow(g, f, top, bandH);
  const bw = Math.ceil(w / BARS.length);
  if (bandH > 12) for (let i = 0; i < BARS.length; i++) rect(g, i * bw, top + 2, bw, 5, BARS[i]);
  if (bandH >= full - 2) {
    const wx = Math.round((w - wide) / 2);
    const wy = cy - Math.round(high / 2) + 4;
    const env = Math.exp(-t * 5) + 0.8 * Math.exp(-(((t - 0.34) * 16) ** 2)) + 0.6 * Math.exp(-(((t - 0.58) * 16) ** 2));
    const split = Math.max(1, Math.round(size * (0.2 + 0.9 * env)));
    const frame = Math.floor(f.now * 30);
    for (let r = 0; r < 7; r++) {
      const tear = Math.round((hash(frame * 3 + r * 11) - 0.5) * 2 * size * 2 * clamp(env));
      g.globalCompositeOperation = 'lighter';
      strip(g, word, RGB_RED, wx, wy, size, r, r + 1, tear - split);
      strip(g, word, RGB_CYAN, wx, wy, size, r, r + 1, tear + split);
      g.globalCompositeOperation = 'source-over';
      g.globalAlpha = 0.9 - 0.5 * clamp(env);
      strip(g, word, WHITE, wx, wy, size, r, r + 1, tear);
      g.globalAlpha = 1;
    }
  }
  g.restore();
  // The band's edges, hard.
  rect(g, 0, top - 1, w, 1, KEY);
  rect(g, 0, top + bandH, w, 1, KEY);
  if (u > 0.5) {
    // Shut: a line, and a white dot in the middle of it, going out.
    g.globalAlpha = 1 - (u - 0.5) / 0.5;
    rect(g, w / 2 - (w / 2) * (1 - u), cy - 1, w * (1 - u), 2, WHITE);
    rect(g, w / 2 - 3, cy - 3, 6, 6, WHITE);
    g.globalAlpha = 1;
  }
  void jitter;
  void drawWord;
  if (t < 0.5 && f.live) {
    g.globalAlpha = 1 - t / 0.5;
    notches(g, f, RED, 1);
    g.globalAlpha = 1;
  }
}

export const signal: HeatLook = { id: 'f', name: 'signal', draw };
