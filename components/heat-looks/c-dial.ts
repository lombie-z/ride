import { pixelDisc } from '@/components/trace-looks/shared';
import {
  AMBER,
  clamp,
  cross,
  DUD,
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
  ring,
  STEER,
  smooth,
  WHITE,
  wordWide,
} from './shared';

// C: dial. The gauge is an instrument at the bottom of the view: a round dial with a needle sweeping a red zone, ticks and a lamp, shaking as it nears the pin. Overloaded, the needle slams
// the end stop and rings, the dial jumps up and swells to fill the middle of the view, REDLINE across its open face, and a shock ring goes off it; then it falls back to its place. Locked out it's
// a dial with a red lamp, the needle sinking; a dead press jams the needle; back, the needle runs a self-test sweep, up and down, in cyan.

const START = (150 * Math.PI) / 180;
const SWEEP = (240 * Math.PI) / 180;
const CREAM = '#fff2d0';

const angle = (v: number) => START + SWEEP * v;

function disc(g: G, x: number, y: number, r: number, ink: string, alpha = 1) {
  g.globalAlpha = alpha;
  g.fillStyle = ink;
  g.beginPath();
  pixelDisc(g, x, y, r);
  g.fill();
  g.globalAlpha = 1;
}

/** Hard dots along an arc of a circle. */
function arc(g: G, cx: number, cy: number, r: number, a0: number, a1: number, thick: number, ink: string) {
  g.fillStyle = ink;
  g.beginPath();
  const steps = Math.max(6, Math.ceil(Math.abs(a1 - a0) * r * 1.1));
  for (let i = 0; i <= steps; i++) {
    const a = lerp(a0, a1, i / steps);
    g.rect(Math.round(cx + Math.cos(a) * r - thick / 2), Math.round(cy + Math.sin(a) * r - thick / 2), thick, thick);
  }
  g.fill();
}

type Dial = { v: number; face: number; tint: string | null; tintAlpha: number; lamp: string | null };

function dial(g: G, cx: number, cy: number, R: number, o: Dial) {
  const thick = Math.max(1, Math.round(R / 18));
  disc(g, cx, cy, R + 2, KEY);
  disc(g, cx, cy, R, '#c9d4e8');
  disc(g, cx, cy, R - Math.max(2, Math.round(R / 12)), '#0b0f1a', o.face);
  // The bezel's light, top left.
  arc(g, cx, cy, R - 1, Math.PI * 0.95, Math.PI * 1.45, 1, WHITE);
  if (o.tint) disc(g, cx, cy, R - 3, o.tint, o.tintAlpha);
  // The red zone, and the ticks inside it: every tenth, longer at the half and the ends.
  arc(g, cx, cy, R * 0.8, angle(HOT), angle(1), Math.max(2, thick * 2), 'rgba(255, 58, 42, 0.9)');
  g.fillStyle = CREAM;
  g.beginPath();
  for (let i = 0; i <= 20; i++) {
    const a = angle(i / 20);
    const long = i % 10 === 0 ? 0.28 : i % 2 === 0 ? 0.2 : 0.11;
    line(
      g,
      cx + Math.cos(a) * R * (0.7 - long + 0.2),
      cy + Math.sin(a) * R * (0.7 - long + 0.2),
      cx + Math.cos(a) * R * 0.7,
      cy + Math.sin(a) * R * 0.7,
      thick
    );
  }
  g.fill();
  // The needle, on a keyline, its tail past the hub.
  const a = angle(o.v);
  const ink = o.v > HOT ? RED : o.v > 0.4 ? AMBER : CREAM;
  for (const [colour, t] of [
    [KEY, thick * 2 + 2],
    [ink, thick * 2],
  ] as const) {
    g.fillStyle = colour;
    g.beginPath();
    line(g, cx - Math.cos(a) * R * 0.2, cy - Math.sin(a) * R * 0.2, cx + Math.cos(a) * R * 0.84, cy + Math.sin(a) * R * 0.84, t);
    g.fill();
  }
  disc(g, cx, cy, Math.max(3, Math.round(R * 0.13)), KEY);
  disc(g, cx, cy, Math.max(2, Math.round(R * 0.1)), '#c9d4e8');
  // The lamp, up in the face.
  if (o.lamp) {
    const lr = Math.max(2, Math.round(R * 0.08));
    disc(g, cx, Math.round(cy - R * 0.38), lr + 1, KEY);
    disc(g, cx, Math.round(cy - R * 0.38), lr, o.lamp);
  } else disc(g, cx, Math.round(cy - R * 0.38), Math.max(2, Math.round(R * 0.08)), '#2a1a1a');
}

function draw(f: HeatFrame) {
  const { g, w, h } = f;
  const R0 = clamp(Math.min(w * 0.26, h * 0.17), 26, 62);
  const ls = gaugeScale(f);
  const ent = f.over || f.blown || f.ready ? 1 : smooth(f.heat / 0.12);
  const cx0 = w / 2;
  const cy0 = h - R0 - 12 + (1 - ent) * (R0 * 2.4);
  const hot = f.heat > HOT;
  const blink = Math.floor(f.now * 10) % 2 === 0;
  let v = f.heat;
  let R = R0;
  let cx = cx0;
  let cy = cy0;
  let face = 0.88;
  let tint: string | null = null;
  let tintAlpha = 0;
  let lamp: string | null = null;
  let word = 'HEAT';
  let inkWord = hot ? RED : f.heat > 0.4 ? AMBER : CREAM;
  if (hot && !f.over) {
    // Near the pin: the needle shakes, the lamp's lit.
    v = clamp(v + (jitter(f.now, 40) - 0.5) * 0.035);
    lamp = blink ? RED : '#7a1a14';
    word = blink ? 'HOT' : 'HEAT';
  }
  const t = f.blew;
  if (f.blown) {
    const Rz = Math.min(w * 0.44, h * 0.33);
    // The zoom: up in a few frames, held, back to its place.
    const z = t < 0.14 ? easeOut(t / 0.14) : t < 0.62 ? 1 : t < 0.82 ? 1 - easeIn((t - 0.62) / 0.2) : 0;
    R = lerp(R0, Rz, z);
    cx = lerp(cx0, w / 2, z);
    cy = lerp(cy0, h * 0.46, z);
    face = lerp(0.88, 0.6, z);
    // The needle slams the stop and rings on it, then comes down with the heat.
    const s = Math.max(0, t - 0.04);
    const ring0 = Math.min(1.1, 1.06 + 0.2 * Math.exp(-8 * s) * Math.cos(34 * s));
    v = lerp(ring0, f.heat, smooth((t - 0.55) / 0.3));
    lamp = blink ? RED : '#ffffff';
    tint = RED;
    tintAlpha = t < 0.08 ? 0.9 : 0.22 + 0.1 * Math.sin(f.now * 30);
    word = 'LOCK';
    inkWord = RED;
    if (t < 0.3) {
      // The shock, off the dial.
      g.globalAlpha = 1 - t / 0.3;
      ring(g, cx, cy, Rz * (1 + 1.1 * easeOut(t / 0.3)), 1, WHITE, 3);
      g.globalAlpha = 1;
    }
    cx += t < 0.3 ? Math.round((jitter(f.now, 40) - 0.5) * 6) : 0;
    dial(g, Math.round(cx), Math.round(cy), Math.round(R), { v, face, tint, tintAlpha, lamp });
    if (z > 0.7) {
      // REDLINE across the open face.
      const size = fitSize('REDLINE', R * 1.3, 6);
      const x = Math.round(cx - wordWide('REDLINE', size) / 2);
      const y = Math.round(cy + R * 0.5);
      inked(g, 'REDLINE', x, y, size, jitter(f.now, 14) > 0.7 ? WHITE : RED, KEY, 2);
    } else label(g, word, Math.round(cx), Math.round(cy + R * 0.42), inkWord, ls);
    return finish(f);
  }
  if (f.over) {
    lamp = RED;
    tint = RED;
    tintAlpha = f.heat > 0.5 ? 0.28 : f.heat > 0.25 ? 0.14 : 0;
    word = f.dudding ? 'JAM' : 'COOL';
    inkWord = f.heat > 0.33 ? RED : '#bfe8ff';
    if (f.dudding) {
      // A dead press: the needle's jammed, kicking against its stop.
      v = clamp(v + 0.13 * Math.sin(f.dud * 70) * (1 - f.dud / DUD));
      cx += Math.round((jitter(f.now, 40) - 0.5) * 5);
      tint = Math.floor(f.now * 30) % 2 ? RED : WHITE;
      tintAlpha = 0.45;
    }
  }
  if (f.ready) {
    // The self-test sweep: up and down, cyan.
    const k = clamp(f.back / 0.6);
    v = f.heat > 0.02 ? v : Math.sin(Math.PI * k);
    lamp = STEER;
    tint = STEER;
    tintAlpha = 0.35 * (1 - k);
    word = 'READY';
    inkWord = blink ? WHITE : STEER;
    g.globalAlpha = 1 - f.back / 0.7;
    ring(g, cx, cy, R + 3 + (f.back / 0.7) * 24, 1, STEER, 2);
    g.globalAlpha = 1;
  }
  dial(g, Math.round(cx), Math.round(cy), Math.round(R), { v, face, tint, tintAlpha, lamp });
  label(g, word, Math.round(cx), Math.round(cy + R * 0.42), inkWord, ls);
  finish(f);
}

function finish(f: HeatFrame) {
  const { g } = f;
  if (f.dudding && f.live) cross(g, f.px, f.py, 7 + Math.round((f.dud / DUD) * 8), RED);
  else if (!f.blown) notches(g, f, f.over ? '#bfe8ff' : f.heat > HOT ? RED : CREAM, f.over ? 0.2 : f.heat);
}

export const dialLook: HeatLook = { id: 'c', name: 'dial', draw };
