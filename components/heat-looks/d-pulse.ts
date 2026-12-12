import {
  BLOW,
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

// D: pulse. The gauge is a heart monitor along the bottom: a trace sweeping across it, a beat every so often, and as the taser heats the beats come faster, taller and from green to amber to
// red, with the rate in numbers beside it. Overloaded, the beat spikes off the top of the view and the line dies: a flat red line slides up to the middle of the view edge to edge, FLATLINE over it,
// and then it shuts like a tube, in to a dot. Locked out, the trace comes back slow and small, in cold colours, a beat at a time; a dead press is a jolt of noise; back, one big beat.
// (This is the one look that remembers: the trace is a buffer, written as it sweeps.)

const SPEED = 70;
const GREEN = '#5dff8f';
const trace = { buf: new Float32Array(0), head: 0, phase: 0, last: 0, carry: 0 };

/** One beat, 0 to 1: P, Q, R, S, T. */
function beat(p: number) {
  const bump = (at: number, wide: number, amp: number) => amp * Math.exp(-(((p - at) / wide) ** 2));
  return bump(0.12, 0.035, 0.14) + bump(0.265, 0.014, -0.14) + bump(0.3, 0.013, 1) + bump(0.335, 0.014, -0.3) + bump(0.56, 0.05, 0.2);
}

const rampInk = (heat: number, cold: boolean) => (cold ? '#8fd8ff' : heat > HOT ? RED : heat > 0.4 ? '#ffb300' : GREEN);

function advance(f: HeatFrame, len: number) {
  if (trace.buf.length !== len) {
    trace.buf = new Float32Array(len);
    trace.head = 0;
  }
  const dt = clamp(f.now - trace.last, 0, 0.05);
  trace.last = f.now;
  trace.carry += dt * SPEED;
  const rate = 1 + 2.3 * f.heat;
  while (trace.carry >= 1) {
    trace.carry -= 1;
    trace.phase = (trace.phase + rate / SPEED) % 1;
    let v = beat(trace.phase) * (0.45 + 0.55 * f.heat);
    if (f.over) v *= 0.55;
    if (f.blown) v = 0;
    else if (f.dudding) v = (Math.random() - 0.5) * 2.2;
    else if (f.ready) v = beat(trace.phase) * 1.5;
    v += (Math.random() - 0.5) * 0.03;
    trace.buf[trace.head] = v;
    trace.head = (trace.head + 1) % len;
  }
}

function strip(g: G, f: HeatFrame, x0: number, x1: number, ym: number, amp: number, ink: string) {
  const len = x1 - x0;
  advance(f, len);
  // The monitor's glass, and its graticule.
  rect(g, x0 - 4, ym - amp - 8, len + 8, amp * 2 + 16, 'rgba(0, 10, 4, 0.66)');
  rect(g, x0 - 5, ym - amp - 9, len + 10, 1, KEY);
  rect(g, x0 - 5, ym + amp + 8, len + 10, 1, KEY);
  g.fillStyle = 'rgba(93, 255, 143, 0.25)';
  g.beginPath();
  for (let x = x0; x < x1; x += 10) g.rect(x, ym, 1, 1);
  g.rect(x0 - 4, ym - amp, 3, 1);
  g.rect(x0 - 4, ym + amp, 3, 1);
  g.fill();
  // A column at each x, brightest just behind the head.
  const heads = trace.head;
  g.fillStyle = ink;
  for (const [alpha, from, to] of [
    [0.3, 0, 0.45],
    [0.65, 0.45, 0.8],
    [1, 0.8, 1],
  ] as const) {
    g.globalAlpha = alpha;
    g.beginPath();
    let last = ym;
    for (let i = Math.floor(from * len); i < Math.min(len, Math.ceil(to * len)); i++) {
      // (`i` counts from the oldest, which is at the head: a little of it's left out, where the sweep's just wiped.)
      if (i < 5) continue;
      const idx = (heads + i) % len;
      const y = Math.round(ym - clamp(trace.buf[idx], -1.2, 1.2) * amp);
      const lo = i === Math.floor(from * len) ? y : last;
      g.rect(x0 + ((heads + i) % len), Math.min(y, lo), 2, Math.abs(y - lo) + 2);
      last = y;
    }
    g.fill();
  }
  g.globalAlpha = 1;
  // The head: a bright block where it's writing.
  rect(g, x0 + heads, ym - amp, 2, amp * 2, 'rgba(255, 255, 255, 0.35)');
}

function draw(f: HeatFrame) {
  const { g, w, h } = f;
  const x0 = 14;
  const x1 = Math.max(x0 + 60, w - 48);
  const k = gaugeScale(f);
  const amp = Math.round(9 * (k > 1 ? 2 : 1.2));
  const ym = h - amp - 14;
  const ent = f.over || f.blown || f.ready ? 1 : clamp(f.heat / 0.1);
  const ink = f.ready ? STEER : rampInk(f.heat, f.over);
  const bpm = Math.round(60 + 138 * f.heat);
  const shake = f.dudding ? Math.round((jitter(f.now, 40) - 0.5) * 6) : 0;
  const yOff = Math.round((1 - ent) * 30);
  if (!f.blown) {
    g.save();
    g.translate(shake, yOff);
    strip(g, f, x0, x1, ym, amp, ink);
    // The rate, in numbers, and its word.
    const word = f.ready ? 'ALIVE' : f.dudding ? 'ERR' : f.over ? 'RECOVER' : f.heat > HOT ? 'RACING' : 'PULSE';
    const num = f.dudding ? '---' : String(bpm).padStart(3, '0');
    const blink = (f.heat > HOT && !f.over && Math.floor(f.now * 8) % 2 === 0) || (f.dudding && Math.floor(f.now * 20) % 2 === 0);
    const ns = k + 1;
    inked(g, num, x0, ym - amp - 14 - 7 * ns, ns, blink ? WHITE : ink, KEY, 1);
    label(g, 'BPM', x0 + wordWide(num, ns) + 6 + 9 * k, ym - amp - 12 - 7 * k, ink, k);
    inked(g, word, x0 + wordWide(num, ns) + 6 + 9 * k + 24 * k, ym - amp - 12 - 7 * k, k, ink, KEY, 1);
    if (f.ready) {
      g.globalAlpha = 1 - f.back / 0.7;
      rect(g, x0 - 4, ym - amp - 8, x1 - x0 + 8, amp * 2 + 16, 'rgba(120, 245, 255, 0.5)');
      g.globalAlpha = 1;
    }
    g.restore();
    if (f.dudding && f.live) cross(g, f.px, f.py, 7 + Math.round((f.dud / DUD) * 8), RED);
    else notches(g, f, ink, f.over ? 0.2 : f.heat);
    return;
  }
  // The overload.
  const t = f.blew;
  const flatY = Math.round(h * 0.47);
  const slide = easeOut(clamp((t - 0.07) / 0.23));
  const u = clamp((t - 0.72) / 0.28);
  // The monitor stays on, flat.
  g.save();
  g.translate(0, 0);
  strip(g, f, x0, x1, ym, amp, RED);
  g.restore();
  if (t < 0.09) {
    // The beat that goes off the top of the view: one long spike up from the strip, and a red wash behind it.
    const sx = Math.round(x0 + (trace.head % (x1 - x0)) + 4);
    g.globalAlpha = 1 - t / 0.09;
    rect(g, 0, ym - amp, w, h - ym + amp, 'rgba(255, 40, 24, 0.35)');
    g.globalAlpha = 1;
    for (const [colour, thick] of [
      [KEY, 6],
      [WHITE, 2],
    ] as const) {
      g.fillStyle = colour;
      g.beginPath();
      line(g, sx, ym, sx + 2, lerp(ym, h * 0.08, easeOut(t / 0.05)), thick);
      g.fill();
    }
  }
  if (t >= 0.07) {
    // The flat line, slid up from the strip to the middle of the view, edge to edge; shut in to a dot at the end.
    const y = Math.round(lerp(ym, flatY, slide));
    const half = (w / 2) * (1 - easeIn(u));
    const thick = Math.round(lerp(3, 7, u));
    rect(g, w / 2 - half, y - thick / 2 - 1, half * 2, thick + 2, KEY);
    rect(g, w / 2 - half, y - Math.floor(thick / 2), half * 2, thick, u > 0.85 ? WHITE : RED);
    if (t > 0.3 && u < 0.5) {
      // FLATLINE over it, and the rate beneath: 000.
      const size = fitSize('FLATLINE', w - 24, 7);
      const wx = Math.round((w - wordWide('FLATLINE', size)) / 2);
      const wy = flatY - 7 * size - 8;
      g.globalAlpha = 1 - u * 2;
      const lit = Math.floor(f.now * 14) % 3 === 0;
      inked(g, 'FLATLINE', wx, wy, size, lit ? WHITE : RED, KEY, 2, '#6a0a08', Math.max(2, Math.round(size / 3)));
      if (Math.floor(f.now * 4) % 2 === 0) {
        drawWord(g, '000', Math.round(w / 2 - wordWide('000', 2) / 2), flatY + 9, 2, RED);
        drawWord(g, 'BPM', Math.round(w / 2 - wordWide('BPM', 1) / 2), flatY + 26, 1, RED);
      }
      g.globalAlpha = 1;
    }
    if (u > 0.85) {
      g.globalAlpha = 1 - (u - 0.85) / 0.15;
      rect(g, w / 2 - 4, y - 4, 8, 8, WHITE);
      g.globalAlpha = 1;
    }
  }
  if (t < BLOW * 0.5 && f.live) {
    g.globalAlpha = 1 - t / (BLOW * 0.5);
    notches(g, f, RED, 1);
    g.globalAlpha = 1;
  }
}

export const pulse: HeatLook = { id: 'd', name: 'pulse', draw };
