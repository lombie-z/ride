import { defaultObjectSizing, liquidMetalFragmentShader, ShaderFitOptions, ShaderMount } from '@paper-design/shaders';
import { dotRing, drawGhostPointer, drawGhostPress, fingerPoints, ghostTurn, keepLesson, showLesson } from '@/components/ghost-pointer';
import { drawHeatLabel, heatLook } from '@/components/heat-looks';
import { BACK, BLOW, BLOW_FLASH, DUD, HOT, WARM } from '@/components/heat-looks/shared';
import { bead, CHROME, layStamps, type Stamp } from '@/components/trace-looks/mercury';
import { GLYPH_H, GLYPH_W, PIXEL, pixelDisc, pixelText } from '@/components/trace-looks/shared';
import { fight } from '@/lib/boss-fight';
import { BEAT, BREAK, LIQUID_AT, LIQUID_FOR, metal, metalUnit } from '@/lib/boss-metal';

// Stage two's metal as it's drawn (lib/boss-metal.ts is what happens). The beads are chrome city's own, on the HUD's canvas, threads running to him as he draws them in; the taser's arc over them.
// The shield's on a canvas of its own at the screen's resolution: clean, as nothing else here is. It comes clean out of coarse blocks, and each shot sends it coarser.
// The first time, a ghost of the pointer goes to a bead and holds on it. The taser's heat is shown three ways at once, as it was missed on its own: a ring round the pointer's sight, where the eye is; the view's edges
// heating; and one big word and bar low in the middle (HEAT filling, COOLING emptying, READY), with OVERLOAD across the view when it goes. All words are the pixel font's, one at a time.

const KEY = 'rgba(4, 6, 12, 0.92)';
const PALE = '#fff2d0';
const STEER = '#5ff2ff';
const COLD = '#dfe9ff';
const AMBER = '#ffb300';
const RED = '#ff3a2a';

type G = CanvasRenderingContext2D;

const rect = (g: G, x: number, y: number, w: number, h: number, colour: string) => {
  g.fillStyle = colour;
  g.fillRect(Math.round(x), Math.round(y), Math.round(w), Math.round(h));
};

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
  if (!turn) return keepLesson();
  // (The metal slows the ride itself while it's taught: lib/boss-metal.ts.)
  showLesson(turn.x * PIXEL, turn.y * PIXEL, x * PIXEL, y * PIXEL, 1);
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
  if (stamps.length) layStamps(g, CHROME, 0.85, stamps);
  for (const b of metal.beads) bead(g, b.x * scale, b.y * scale, Math.max(1.5, b.r * scale), CHROME, 0.05 * Math.sin(now * 9 + b.w));
  // What's coming off it.
  for (const b of metal.bits) {
    const size = Math.max(1, Math.round(b.size * scale * 0.5));
    // (Its shards are chrome, cold: what came off him, not what he's burnt.)
    g.fillStyle = b.chrome ? (b.life > 0.3 ? '#f2f7ff' : '#7a8aa8') : b.hot ? (b.life > 0.3 ? '#fff6e8' : '#57465a') : '#cfe9ff';
    g.fillRect(Math.round(b.x * scale), Math.round(b.y * scale), size, size);
  }
  // The arc: jagged afresh every frame, a blue line with a white one in it; amber, then red-hot and fatter and wilder, as the taser's nearly had enough.
  const arcs = metal.arcs;
  const hot = metal.heat > HOT;
  const warm = metal.heat > WARM;
  for (const [ink, thick] of [
    [hot ? RED : warm ? '#ff8a1e' : '#3f78ff', hot ? 5 : 3],
    [hot ? '#ffd9c0' : warm ? '#fff2d0' : '#f0f6ff', hot ? 2 : 1],
  ] as const) {
    g.fillStyle = ink;
    for (let a = 0; a < arcs.length; a += 4) jagged(g, arcs[a] * scale, arcs[a + 1] * scale, arcs[a + 2] * scale, arcs[a + 3] * scale, thick, hot ? 7 : 4);
  }
  drawTaser(g, scale, now);
  drawBeat(g, scale);
  if (fight.mode !== 'metal' && metal.heat <= 0) return;
  const p = fight.pointer;
  const finger = byFinger();
  // The pointer's sight, while there's metal to hold on; the taser's heat round it, as a ring that fills, goes amber, and locked out blinks red till it's run down.
  if (metal.on && p.live) {
    const held = p.down || p.space;
    // (Shaking past the warning: it's about to go.)
    const shake = metal.heat > HOT && !metal.over ? 2 : 0;
    const px = Math.round(p.x / PIXEL) + (shake ? Math.round((Math.random() - 0.5) * shake * 2) : 0);
    const py = Math.round(p.y / PIXEL) + (shake ? Math.round((Math.random() - 0.5) * shake * 2) : 0);
    const reach = Math.round((finger ? 13 : 7) * scale * 0.5);
    const blink = Math.floor(now * 12) % 2 === 0;
    g.fillStyle = metal.over ? RED : held ? '#ffffff' : STEER;
    for (let a = 0; a < 4; a++) {
      const dx = a < 2 ? (a ? 1 : -1) : 0;
      const dy = a < 2 ? 0 : a === 2 ? -1 : 1;
      for (let i = 0; i < 4; i++) g.fillRect(px + dx * (reach + i), py + dy * (reach + i), 1, 1);
    }
    if (metal.heat > 0.02 && !metal.teach && !heatLook().draw) {
      // (It swells as it heats: where the eye is, it's the biggest thing on the view.)
      const gauge = reach + (finger ? 12 : 7) + Math.round(8 * metal.heat);
      const fat = metal.heat > WARM ? 4 : 3;
      dotRing(g, px, py, gauge + 2, 1, KEY, fat);
      dotRing(g, px, py, gauge - 1, 1, KEY, fat);
      dotRing(g, px, py, gauge, 1, 'rgba(120, 140, 170, 0.5)', fat);
      dotRing(g, px, py, gauge, metal.heat, metal.over ? (blink ? RED : '#ffffff') : heatInk(metal.heat), fat);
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
  // The step up to liquid: a cold ring off it, a little after the first, and brighter in the middle.
  const ks = (metal.beat.t - LIQUID_AT) / 0.55;
  if (metal.at.on && ks >= 0 && ks < 1 && !metal.beat.bare && metal.shield.top >= 3 && metal.shield.hits >= 3) {
    const rx = high * 0.95;
    const ry = high * 0.85;
    g.globalAlpha = 1 - ks;
    dotEllipse(g, tx, ty, rx * (1.02 + 0.6 * easeOut(ks)), ry * (1.02 + 0.6 * easeOut(ks)), '#bfe0ff', 3);
    g.globalAlpha = 0.7 * (1 - ks);
    dotEllipse(g, tx, ty, rx * (1.02 + 0.3 * easeOut(ks)), ry * (1.02 + 0.3 * easeOut(ks)), '#ffffff', 2);
    g.globalAlpha = 1;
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

/** Heat's colour: cold white-blue, amber past `WARM`, red past `HOT`. */
const heatInk = (k: number) => (k > HOT ? RED : k > WARM ? AMBER : COLD);

/** Text from its middle, `size` times as big, on a keyline. */
function bigText(g: G, words: string, cx: number, y: number, size: number, ink: string) {
  g.save();
  g.translate(Math.round(cx), Math.round(y));
  g.scale(size, size);
  pixelText(g, words, -(words.length * GLYPH_W) / 2, 0, ink, KEY);
  g.restore();
}

/** The biggest the lettering goes that still fits `words` in `room` canvas px, up to `most`. */
const sizeFor = (words: string, room: number, most: number) => Math.max(1, Math.min(most, Math.floor(room / (words.length * GLYPH_W))));

/** A frame round the view's edges in rgb, `k` of its full thickness, in four steps that fade inward: hard-edged, a handful of rects. */
function drawRim(g: G, w: number, h: number, rgb: string, k: number, alpha: number) {
  if (k <= 0.01 || alpha <= 0.01) return;
  const step = Math.max(2, Math.round(Math.min(w, h) * 0.014 * k * 3));
  for (let i = 0; i < 4; i++) {
    g.fillStyle = `rgba(${rgb}, ${(alpha * (1 - i * 0.24)).toFixed(3)})`;
    const o = i * step;
    g.fillRect(o, o, w - o * 2, step);
    g.fillRect(o, h - o - step, w - o * 2, step);
    g.fillRect(o, o + step, step, h - o * 2 - step * 2);
    g.fillRect(w - o - step, o + step, step, h - o * 2 - step * 2);
  }
}

/** The taser's heat, on a canvas of its own over the shield's: its words aren't to be hidden behind the dome. */
export function drawHeatOver(g: G, w: number, h: number, now: number) {
  g.clearRect(0, 0, w, h);
  drawHeatLabel(g, now);
  heatUi(g, w, h, now);
}

/** The taser's heat as the look that's showing draws it: the plain one's `drawHeat` below, or one of components/heat-looks/. */
function heatUi(g: G, w: number, h: number, now: number) {
  const look = heatLook();
  if (!look.draw) {
    drawHeat(g, w, h, now);
    return;
  }
  if (metal.teach) return;
  const blown = metal.blew < BLOW;
  const ready = metal.back < BACK;
  if (metal.heat < 0.02 && !blown && !ready) return;
  const p = fight.pointer;
  look.draw({
    g,
    w,
    h,
    now,
    heat: metal.heat,
    over: metal.over,
    blew: metal.blew,
    back: metal.back,
    dud: metal.dud,
    px: Math.round(p.x / PIXEL),
    py: Math.round(p.y / PIXEL),
    live: metal.on && p.live,
    held: p.down || p.space,
    finger: byFinger(),
    // (The hand's low in the view's corner when it's off it: kept whole.)
    hx: Math.round(Math.min(Math.max(metal.hand.x / PIXEL, 20), w - 20)),
    hy: Math.round(Math.min(Math.max(metal.hand.y / PIXEL, 20), h - 20)),
    blown,
    ready,
    dudding: metal.dud < DUD && metal.over,
  });
}

/**
 * The taser's heat, big. The view's edges heat from amber to red as it fills, and flicker past the warning; a word and a bar low in the middle say the same (HEAT filling, then the word for
 * what's coming); when it overloads, a flash, the edges slammed red and OVERLOAD across the view; locked out it's COOLING with its bar emptying (a dead press shakes it and flares it red); and
 * when it's back, READY. Over the beads only briefly, and the rest of it round the edge or below where they're taken.
 */
function drawHeat(g: G, w: number, h: number, now: number) {
  if (metal.teach) return;
  const heat = metal.heat;
  const blown = metal.blew < BLOW;
  const ready = metal.back < BACK;
  if (heat < 0.02 && !blown && !ready) return;
  const flicker = heat > HOT && !metal.over && Math.floor(now * 18) % 2 === 0;
  // The edges.
  if (metal.over || blown) {
    const slam = blown ? 1 - Math.max(0, metal.blew - 0.5) / (BLOW - 0.5) : 1;
    drawRim(g, w, h, '255, 40, 24', Math.max(heat, 0.35) * 0.9 + 0.1 * slam, 0.6 * Math.min(1, slam) * (blown && Math.floor(metal.blew * 24) % 2 ? 0.7 : 1));
  } else if (heat > 0.25) {
    const k = Math.min(1, (heat - 0.25) / 0.75);
    drawRim(g, w, h, heat > HOT ? '255, 50, 30' : '255, 160, 20', k, (0.18 + 0.4 * k) * (flicker ? 0.55 : 1));
  }
  if (ready) {
    const k = metal.back / BACK;
    drawRim(g, w, h, '120, 245, 255', 0.8 * (1 - k), 0.5 * (1 - k));
  }
  // The flash that opens the overload.
  if (metal.blew < BLOW_FLASH) {
    g.fillStyle = `rgba(255, 244, 220, ${(0.55 * (1 - metal.blew / BLOW_FLASH)).toFixed(3)})`;
    g.fillRect(0, 0, w, h);
  }
  // The word and bar, low in the middle, clear of the corner where the buttons are.
  const dud = metal.dud < DUD && metal.over;
  let words = '';
  let ink = '';
  let value = heat;
  if (ready) {
    words = 'READY';
    ink = metal.back / BACK < 0.5 || Math.floor(now * 20) % 2 ? '#ffffff' : STEER;
    value = 1;
  } else if (metal.over) {
    words = 'COOLING';
    const cool = 1 - heat;
    ink = dud ? (Math.floor(now * 30) % 2 ? RED : '#ffffff') : cool < 0.4 ? RED : cool < 0.75 ? AMBER : PALE;
  } else if (heat > 0.2) {
    words = heat > HOT ? (Math.floor(now * 10) % 2 ? 'HEAT' : 'HOT') : 'HEAT';
    ink = heatInk(heat);
    if (flicker) ink = '#ffffff';
  }
  if (words) {
    const size = sizeFor('COOLING', w * 0.6, 3);
    const wide = Math.max(words.length * GLYPH_W * size, 7 * GLYPH_W * size);
    const jolt = dud ? Math.round((Math.random() - 0.5) * 8) : 0;
    const cx = w / 2 + jolt;
    const y = Math.round(h * 0.84);
    const barH = size * 3;
    const by = y + GLYPH_H * size + 5;
    // (A dead press flares the plate red.)
    rect(g, cx - wide / 2 - 8, y - 6, wide + 16, GLYPH_H * size + barH + 20, dud ? 'rgba(120, 8, 4, 0.9)' : 'rgba(4, 6, 12, 0.82)');
    bigText(g, words, cx, y, size, ink);
    rect(g, cx - wide / 2 - 1, by - 1, wide + 2, barH + 2, '#20283c');
    rect(g, cx - wide / 2, by, wide, barH, '#05070e');
    rect(g, cx - wide / 2, by, wide * Math.min(1, value), barH, metal.over ? ink : ready ? STEER : heatInk(heat));
    // (Ticks a quarter along.)
    for (const at of [0.25, 0.5, 0.75]) rect(g, cx - wide / 2 + wide * at, by, 1, barH, '#05070e');
  }
  // The overload itself: a band across the view, its word at the size that fits.
  if (blown) {
    const t = metal.blew;
    const open = Math.min(1, t / 0.07);
    const fade = Math.min(1, (BLOW - t) / 0.25);
    const size = sizeFor('OVERLOAD', w - 24, 5);
    const tall = Math.round((GLYPH_H * size + 18) * open);
    const cy = Math.round(h * 0.46);
    const shake = t < 0.35 ? Math.round((Math.random() - 0.5) * 8) : 0;
    g.globalAlpha = fade;
    rect(g, 0, cy - tall / 2, w, tall, 'rgba(24, 0, 0, 0.9)');
    rect(g, 0, cy - tall / 2, w, 2, RED);
    rect(g, 0, cy + tall / 2 - 2, w, 2, RED);
    if (open >= 1) bigText(g, 'OVERLOAD', w / 2 + shake, cy - (GLYPH_H * size) / 2, size, Math.floor(t * 16) % 2 ? RED : '#ffffff');
    g.globalAlpha = 1;
    // A ring thrown off the sight and the taser, red.
    const k = t / 0.5;
    const p = fight.pointer;
    if (k < 1) {
      g.globalAlpha = 1 - k;
      if (p.live) dotRing(g, Math.round(p.x / PIXEL), Math.round(p.y / PIXEL), 14 + k * 70, 1, RED, 3);
      g.globalAlpha = 1;
    }
  }
}

/**
 * What a press does when it isn't an arc, so it's never nothing. Held with nothing in reach: a thin dim spit from the taser that dies a short way out, sparks at its end (the miss is about
 * distance). Locked out: the hand's ring fills as it cools, with smoke off it; a press is a red cross on the sight and a spit at the hand; and when it's back, a white ring leaves each.
 */
function drawTaser(g: G, scale: number, now: number) {
  if (!metal.on && metal.heat <= 0) return;
  const p = fight.pointer;
  // (The hand's low in the view's corner when it's off it: its gauge is kept whole.)
  const hx = Math.round(Math.min(Math.max(metal.hand.x / PIXEL, 20), g.canvas.width - 20));
  const hy = Math.round(Math.min(Math.max(metal.hand.y / PIXEL, 20), g.canvas.height - 20));
  const px = Math.round(p.x / PIXEL);
  const py = Math.round(p.y / PIXEL);
  const rand = Math.random;
  if (metal.sputter && p.live) {
    const d = Math.hypot(px - hx, py - hy) || 1;
    // (Only so far, whatever the miss: about the arc's own jump, a fraction of the way.)
    const len = Math.min(d * 0.45, SPUTTER * scale);
    const ex = hx + ((px - hx) / d) * len;
    const ey = hy + ((py - hy) / d) * len;
    if (rand() < 0.8) {
      g.globalAlpha = 0.7;
      g.fillStyle = '#3f78ff';
      jagged(g, hx, hy, ex, ey, 2, 3);
    }
    // Where it gives out.
    g.globalAlpha = 0.85;
    g.fillStyle = '#cfe9ff';
    for (let i = 0; i < 4; i++) g.fillRect(Math.round(ex + (rand() - 0.5) * 9), Math.round(ey + (rand() - 0.5) * 9), 1, 1);
    // At the sight, where the eye is: a few dry blue sparks that won't catch, leaning to the nearest bead if it's only just out of reach.
    let lx = 0;
    let ly = 0;
    if (metal.lean.d < 3 * ARC_REACH * (p.touch ? 1.6 : 1)) {
      const bx = metal.lean.x * scale - px;
      const by = metal.lean.y * scale - py;
      const bd = Math.hypot(bx, by) || 1;
      lx = (bx / bd) * 7;
      ly = (by / bd) * 7;
    }
    const spread = Math.round((byFinger() ? 13 : 7) * scale * 0.5) + 2;
    for (let i = 0; i < 9; i++) {
      if (rand() < 0.3) continue;
      const a = rand() * Math.PI * 2;
      const r = rand() * spread;
      const sx = Math.round(px + Math.cos(a) * r + (i < 4 ? lx : 0));
      const sy = Math.round(py + Math.sin(a) * r + (i < 4 ? ly : 0));
      g.globalAlpha = 1;
      g.fillStyle = i % 3 ? '#cfe9ff' : '#5a8cff';
      g.fillRect(sx, sy, 3, 2);
      g.fillRect(sx + (rand() < 0.5 ? 3 : -2), sy + 2, 2, 3);
    }
    g.globalAlpha = 1;
  }
  if (metal.over && !heatLook().draw) {
    // The hand's gauge: what the taser's got left to cool, white-hot to red as it fills; smoke rising off the prongs.
    const cool = 1 - metal.heat;
    const ink = cool < 0.4 ? RED : cool < 0.75 ? AMBER : '#fff2d0';
    dotRing(g, hx, hy, 15, 1, KEY, 2);
    dotRing(g, hx, hy, 17, 1, KEY, 2);
    dotRing(g, hx, hy, 16, 1, 'rgba(120, 140, 170, 0.5)', 2);
    dotRing(g, hx, hy, 16, cool, ink, 2);
    g.fillStyle = '#7a8aa8';
    for (let i = 0; i < 5; i++) {
      const k = (now * 0.9 + i * 0.2) % 1;
      g.globalAlpha = 0.7 * (1 - k);
      g.fillRect(hx + Math.round(Math.sin(i * 2.7 + k * 5) * 4), hy - 6 - Math.round(k * 30), 3, 3);
    }
    g.globalAlpha = 1;
  }
  if (metal.dud < DUD && p.live && !heatLook().draw) {
    const k = metal.dud / DUD;
    g.globalAlpha = 1 - k;
    g.fillStyle = RED;
    const r = 11 + Math.round(k * 12);
    // (On a dark keyline, so it's not lost against the sight's own red.)
    for (const [ink, grow] of [
      [KEY, 1],
      [RED, 0],
    ] as const) {
      g.fillStyle = ink;
      for (let i = 0; i < r; i++) {
        for (const [sx, sy] of [
          [-1, -1],
          [1, -1],
          [-1, 1],
          [1, 1],
        ])
          g.fillRect(px + sx * (3 + i) - 1 - grow, py + sy * (3 + i) - 1 - grow, 2 + grow * 2, 2 + grow * 2);
      }
    }
    // (And a dead spit at the taser: two sparks, no line.)
    g.fillStyle = '#ffb300';
    for (let i = 0; i < 3; i++) g.fillRect(Math.round(hx + (rand() - 0.5) * 12), Math.round(hy + (rand() - 0.5) * 12), 1, 1);
    g.globalAlpha = 1;
  }
  if (metal.back < BACK && !heatLook().draw) {
    const k = metal.back / BACK;
    g.globalAlpha = 1 - k;
    dotRing(g, hx, hy, 6 + k * 26 * scale, 1, '#ffffff', 2);
    if (p.live) dotRing(g, px, py, 12 + k * 30 * scale, 1, '#ffffff', 2);
    g.globalAlpha = 1;
  }
}

/** The sputter's length at most (units). */
const SPUTTER = 30;
/** The arc's reach (units, as lib/boss-metal.ts has it): a miss this near a bead leans to it. */
const ARC_REACH = 10;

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

/** Where the shield stands on its ladder: coarse blocks, pixel chrome, liquid metal. Pooling it's coarse and comes clean; a full one goes on to liquid; each shot takes it down a step. */
type Tier = 'coarse' | 'chrome' | 'liquid';
function tier(): Tier {
  const s = metal.shield;
  if (metal.on && !metal.done) return 'chrome';
  if (s.hits >= 3) return 'liquid';
  // (A one-hit shield only ever gets to pixel chrome; a bigger one, down to its last, is back to blocks.)
  return s.hits === 2 || s.top === 1 ? 'chrome' : 'coarse';
}

/** How coarse it is, in screen px: pooling it's coarse; it comes clean; a shield on its last is blocks again. */
function coarseness(dpr: number, level: Tier) {
  const clean = 1 + 11 * (1 - metal.shield.fine) ** 2;
  return Math.max(1, Math.round((level === 'coarse' ? Math.max(clean, 9) : clean) * dpr));
}

// --- Liquid metal ----------------------------------------------------------------------------------------------------------------------------------------------
// The top of the ladder: Paper Shaders' LiquidMetal (https://paper.design, Apache-2.0, @paper-design/shaders), run on a canvas of its own (its own WebGL context) at the shield's size and a capped pixel ratio,
// cold-tinted and masked to the shield's sphere, with a dark keyline round it. Made once the metal's piled up enough to want it, hidden and stopped (so costing nothing) the rest of the time; if it can't start,
// or its context goes, the pixel chrome stands in for it. It's drawn at a fixed size and moved and scaled with CSS, so his size changing never reallocates it.

const liquid = { host: null as HTMLDivElement | null, mount: null as ShaderMount | null, failed: false, side: 0, shown: false };
const LIQUID_STEP = 64;
const LIQUID_SPEED = 0.55;

function liquidUniforms() {
  const d = defaultObjectSizing;
  return {
    u_fit: ShaderFitOptions.contain,
    u_scale: 1,
    u_rotation: d.rotation,
    u_originX: d.originX,
    u_originY: d.originY,
    u_offsetX: d.offsetX,
    u_offsetY: d.offsetY,
    u_worldWidth: d.worldWidth,
    u_worldHeight: d.worldHeight,
    u_colorBack: [0, 0, 0, 0],
    // (Cold: the beads' and the arena's blue-white, burnt into the stripes.)
    u_colorTint: [0.62, 0.76, 1, 0.55],
    u_repetition: 3.2,
    u_softness: 0.85,
    u_shiftRed: 0.1,
    u_shiftBlue: -0.12,
    u_distortion: 0.14,
    u_contour: 0.45,
    u_angle: 65,
    u_isImage: false,
    u_shape: 1,
  };
}

function loseLiquid() {
  liquid.failed = true;
  liquid.mount?.dispose();
  liquid.mount = null;
  liquid.host?.remove();
  liquid.host = null;
}

/** The pixel ratio it's drawn at: the screen's, to 2. */
const liquidPixels = (side: number) => Math.round((side * Math.min(2, window.devicePixelRatio || 1)) ** 2 * 1.02);

function ensureLiquid() {
  if (liquid.mount || liquid.failed || typeof document === 'undefined') return;
  const high = Math.max(44, metal.at.bottom - metal.at.top);
  liquid.side = Math.ceil((high * 1.9 * 1.25) / LIQUID_STEP) * LIQUID_STEP;
  const host = document.createElement('div');
  host.setAttribute('aria-hidden', 'true');
  Object.assign(host.style, {
    position: 'fixed',
    left: '0',
    top: '0',
    width: `${liquid.side}px`,
    height: `${liquid.side}px`,
    zIndex: '13',
    pointerEvents: 'none',
    display: 'none',
    borderRadius: '50%',
    overflow: 'hidden',
    transformOrigin: '50% 50%',
    // The keyline and the dark of its rim, as the pixel one has; him faintly through its middle.
    boxShadow: 'inset 0 0 0 5px #0a0e18, inset 0 0 26px 8px rgba(8, 12, 24, 0.72)',
    maskImage: 'radial-gradient(circle at 50% 50%, rgba(0,0,0,0.5) 0%, rgba(0,0,0,0.58) 42%, #000 80%)',
    webkitMaskImage: 'radial-gradient(circle at 50% 50%, rgba(0,0,0,0.5) 0%, rgba(0,0,0,0.58) 42%, #000 80%)',
  });
  document.body.append(host);
  try {
    liquid.mount = new ShaderMount(host, liquidMetalFragmentShader, liquidUniforms(), undefined, 0, 0, 1, liquidPixels(liquid.side));
    host.querySelector('canvas')?.addEventListener('webglcontextlost', loseLiquid);
    liquid.host = host;
  } catch {
    host.remove();
    liquid.failed = true;
  }
}

/** Puts it over the shield (CSS px: centre and radii) and shows it as `k`; stopped and hidden at none. */
function placeLiquid(x: number, y: number, rx: number, ry: number, k: number) {
  const { host, mount } = liquid;
  if (!host || !mount) return;
  if (k <= 0) {
    hideLiquid();
    return;
  }
  const side = liquid.side;
  host.style.transform = `translate(${(x - side / 2).toFixed(1)}px, ${(y - side / 2).toFixed(1)}px) scale(${((rx * 2) / side).toFixed(4)}, ${((ry * 2) / side).toFixed(4)})`;
  host.style.opacity = String(0.94 * k);
  // The scene's light on it: the arc's flashes and his answer, and the flame of a shot, brighten it.
  host.style.filter = `brightness(${(1 + 0.5 * fight.flash + 0.35 * fight.flame + 0.5 * fight.bolt).toFixed(2)})`;
  if (!liquid.shown) {
    liquid.shown = true;
    host.style.display = 'block';
    mount.setSpeed(LIQUID_SPEED);
  }
}

function hideLiquid() {
  if (!liquid.shown || !liquid.host) return;
  liquid.shown = false;
  liquid.host.style.display = 'none';
  liquid.mount?.setSpeed(0);
}

/** Whether there's anything of it to put away. */
export const liquidAlive = () => !!liquid.mount;

/** Stage two's over (or its file's reloaded): its context's let go. */
export function disposeLiquid() {
  liquid.mount?.dispose();
  liquid.mount = null;
  liquid.host?.remove();
  liquid.host = null;
  liquid.shown = false;
  liquid.failed = false;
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
  if (!wasOn) {
    hideLiquid();
    return;
  }
  const high = Math.max(44, metal.at.bottom - metal.at.top);
  const rx = high * 0.95 * dpr;
  const ry = high * 0.85 * dpr;
  const level = tier();
  // (A full shield's on its way to the top: its shader's ready before it's wanted.)
  if (s.amount > 0.5) ensureLiquid();
  const k = level === 'liquid' && liquid.mount ? Math.min(1, Math.max(0, (metal.beat.t - LIQUID_AT) / LIQUID_FOR)) : 0;
  placeLiquid(metal.at.x, (metal.at.top + metal.at.bottom) / 2, high * 0.95, high * 0.85, k);
  const cx = Math.round(metal.at.x * dpr);
  const cy = Math.round(((metal.at.top + metal.at.bottom) / 2) * dpr);
  // (Fully liquid, the pixel one's under it for nothing: only its flashes are drawn.)
  if (k >= 1) {
    rimFlash(g, cx, cy, rx, ry, dpr);
    return;
  }
  const b = coarseness(dpr, level);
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
  g.drawImage(pad.canvas, 0, 0, sw, sh, Math.round(cx - rx), Math.round(cy - ry), Math.round(rx * 2), Math.round(ry * 2));
  rimFlash(g, cx, cy, rx, ry, dpr);
}

/** The shield's forming, at full resolution: its whole rim flashes, and a bright run of it goes once round. */
function rimFlash(g: G, cx: number, cy: number, rx: number, ry: number, dpr: number) {
  // A shot's knocked it down a step: a quick white rim.
  const kn = metal.knock.t / 0.3;
  if (kn < 1) {
    g.save();
    g.strokeStyle = '#ffffff';
    g.globalAlpha = (1 - kn) ** 1.5;
    g.lineWidth = (3 + 10 * (1 - kn)) * dpr;
    g.beginPath();
    g.ellipse(cx, cy, rx, ry, 0, 0, Math.PI * 2);
    g.stroke();
    g.restore();
  }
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
