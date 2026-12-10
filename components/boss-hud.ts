import { drawMetal } from '@/components/boss-metal';
import { drawGhostPointer, fingerPoints } from '@/components/ghost-pointer';
import { GLYPH_H, GLYPH_W, PIXEL, pixelText } from '@/components/trace-looks/shared';
import { boss } from '@/lib/boss';
import { fight, STAGES } from '@/lib/boss-fight';

// What's on the view through stages one and two, in the lock-on's hard pixels (components/trace-looks/lock-on.ts) on a canvas of its own: his armour across the top, your hull under it, a mark on
// him wherever he is, the forks, the warning from behind, and the restart's cover. Cold white's him, amber's yours, red's what's coming.

const AMBER = '#ffb300';
const DIM = '#7a5200';
const STEER = '#5ff2ff';
const COLD = '#dfe9ff';
const BLUE = '#5a8cff';
const RED = '#ff3a2a';
const KEY = 'rgba(4, 6, 12, 0.92)';

type G = CanvasRenderingContext2D;

const rect = (g: G, x: number, y: number, w: number, h: number, colour: string) => {
  g.fillStyle = colour;
  g.fillRect(Math.round(x), Math.round(y), Math.round(w), Math.round(h));
};

/** Text centred on x, on its plate. */
function plated(g: G, words: string, cx: number, y: number, ink: string, back = KEY) {
  const wide = words.length * GLYPH_W;
  const x = Math.round(cx - wide / 2);
  rect(g, x - 3, y - 2, wide + 5, GLYPH_H + 3, back);
  pixelText(g, words, x, y, ink);
}

function bar(g: G, x: number, y: number, w: number, h: number, value: number, ghost: number, ink: string, marks: readonly number[]) {
  rect(g, x - 2, y - 2, w + 4, h + 4, KEY);
  rect(g, x - 1, y - 1, w + 2, h + 2, '#20283c');
  rect(g, x, y, w, h, '#05070e');
  if (ghost > value) rect(g, x + w * value, y, w * (ghost - value), h, '#ffffff');
  rect(g, x, y, w * value, h, ink);
  for (const at of marks) rect(g, x + w * at, y - 2, 1, h + 4, at < value ? '#05070e' : COLD);
}

/** Four hard corners round a box. */
function corners(g: G, x: number, y: number, w: number, h: number, len: number, ink: string) {
  for (const sx of [0, 1]) {
    for (const sy of [0, 1]) {
      const px = x + sx * w;
      const py = y + sy * h;
      rect(g, sx ? px - len : px, sy ? py - 2 : py, len, 2, KEY);
      rect(g, sx ? px - 2 : px, sy ? py - len : py, 2, len, KEY);
      rect(g, sx ? px - len + 1 : px, sy ? py - 1 : py + 1, len - 1, 1, ink);
      rect(g, sx ? px - 1 : px + 1, sy ? py - len + 1 : py, 1, len - 1, ink);
    }
  }
}

/** An arrow, the way the road goes: off to the left, straight on, off to the right. Hard and solid. */
function chevron(g: G, cx: number, cy: number, size: number, dir: number, ink: string) {
  const half = Math.round(size / 2);
  const t = Math.max(3, Math.round(size / 4));
  for (let i = 0; i < size; i++) {
    const k = Math.abs(i - half);
    if (dir === 0) {
      // Up: two strokes meeting at its top, and a stem.
      rect(g, cx - half + i, cy - half + k, t, t, ink);
    } else {
      // Left or right: the same on its side.
      rect(g, cx + dir * (half - k) - t / 2, cy - half + i, t, t, ink);
    }
  }
  if (dir === 0) rect(g, cx + t / 2 - 2, cy - half + t, 3, size - t, ink);
  else rect(g, cx - dir * half, cy - 1, size, 3, ink);
}

/** A small solid arrow head, up or down. */
function chevronUp(g: G, cx: number, cy: number, up: number, ink: string) {
  for (let i = 0; i < 4; i++) {
    rect(g, cx - i - 1, cy + (up > 0 ? i : 3 - i) - 1, i * 2 + 3, 3, KEY);
  }
  for (let i = 0; i < 4; i++) rect(g, cx - i, cy + (up > 0 ? i : 3 - i), i * 2 + 1, 1, ink);
}

const scale = () => PIXEL;

export function drawHud(g: G, w: number, h: number, screen: { x: number; y: number; on: boolean; top: number; bottom: number }, now: number) {
  g.clearRect(0, 0, w, h);
  const stage = fight.stage;
  // (Not till the throat's behind the rider: the ring's where it starts.)
  if (stage && boss.me) {
    // His armour, across the top.
    const barW = Math.min(w - 40, Math.max(180, w * 0.5));
    const x0 = Math.round((w - barW) / 2);
    const name = stage === 'two' ? 'THE RIDER' : 'THE FIRST RIDER';
    plated(g, name, w / 2, 6, COLD);
    const marks = STAGES[stage].altar;
    bar(g, x0, 18, barW, 6, boss.armour, fight.shownArmour, fight.mode === 'crash' ? COLD : stage === 'two' ? COLD : BLUE, marks);
    // Yours, shorter, under it.
    const low = fight.hull < 0.34;
    const hullW = Math.round(barW * 0.36);
    const ink = fight.hurt > 0.2 && Math.floor(now * 18) % 2 ? '#ffffff' : low ? RED : AMBER;
    bar(g, Math.round((w - hullW) / 2), 29, hullW, 3, fight.hull, fight.hull, ink, []);
    pixelText(g, 'HULL', Math.round((w - hullW) / 2) - 30, 27, low ? RED : AMBER, KEY);

    // The metal, under the words.
    if (stage === 'two') drawMetal(g, w, h, now);
    // The mark on him.
    drawMark(g, w, h, screen, now);
    // The forks.
    if (fight.fork) drawFork(g, w, h, now);
    // From behind.
    drawRear(g, w, h, now);
    if (fight.sayT > 0 && !fight.fork) {
      const blink = fight.sayT > 2.1 && Math.floor(now * 16) % 2 === 0;
      plated(g, fight.say, w / 2, 40, blink ? '#05070e' : COLD, blink ? COLD : KEY);
    }
  }
  // A flash: arc-white or blood.
  if (fight.flash > 0) {
    const a = fight.flash * fight.flash * (fight.flashRed ? 0.42 : 0.5);
    g.fillStyle = fight.flashRed ? `rgba(255, 30, 16, ${a})` : `rgba(190, 215, 255, ${a})`;
    g.fillRect(0, 0, w, h);
  }
  // The cut: blinds closing, hard.
  if (fight.cover > 0) {
    const rows = 12;
    const each = Math.ceil(h / rows);
    g.fillStyle = '#02030a';
    for (let i = 0; i < rows; i++) g.fillRect(0, i * each, w, Math.ceil(each * Math.min(1, fight.cover * 1.15)));
    if (fight.cover > 0.8) {
      const again = stage === 'two' ? 'AGAIN' : 'AGAIN';
      rect(g, 0, Math.round(h / 2) - 1, w, 1, RED);
      plated(g, again, w / 2, Math.round(h / 2) - 14, RED, '#02030a');
    }
  }
}

function drawMark(g: G, w: number, h: number, s: { x: number; y: number; on: boolean; top: number; bottom: number }, now: number) {
  if (!fight.shown || fight.mode === 'crash') return;
  const unit = scale();
  const cx = s.x / unit;
  const top = s.top / unit;
  const bottom = s.bottom / unit;
  const hot = (fight.inRange && !fight.copy) || fight.mode === 'fire';
  const ink = fight.mode === 'taser' || fight.mode === 'strike' ? COLD : hot ? (Math.floor(now * 10) % 2 ? '#ffffff' : RED) : COLD;
  const dist = Math.round(fight.dist);
  if (s.on) {
    const high = Math.max(14, bottom - top + 6);
    const wide = Math.max(14, high * (fight.copy ? 1.1 : 0.6));
    corners(
      g,
      Math.round(cx - wide / 2),
      Math.round((top + bottom) / 2 - high / 2),
      Math.round(wide),
      Math.round(high),
      Math.max(4, Math.round(wide / 4)),
      ink
    );
    const words = `${String(dist).padStart(3, '0')}M L${fight.level}`;
    const tagY = Math.round((top + bottom) / 2 + high / 2) + 4;
    if (!fight.copy) plated(g, words, cx, tagY, ink);
    // A level up or down from the rider: which, beside his tag.
    if (!fight.copy && fight.above) chevronUp(g, Math.round(cx + (words.length * GLYPH_W) / 2 + 8), tagY + 3, fight.above, AMBER);
    if (hot && fight.mode === 'fire' && !fight.copy) plated(g, 'IN RANGE', cx, Math.round((top + bottom) / 2 - high / 2) - 12, ink);
  } else {
    // Off the view: an arrow at its edge, the way he is.
    const y = Math.max(52, Math.min(h - 60, (top + bottom) / 2 || h / 2));
    const left = s.x < 0 || (s.x <= (w * unit) / 2 && s.x !== 0);
    const x = left ? 10 : w - 44;
    chevron(g, left ? x : x + 28, y, 10, left ? -1 : 1, COLD);
    pixelText(g, `${String(dist).padStart(3, '0')}M`, left ? x + 8 : x - 2, y + 8, COLD, KEY);
  }
}

function drawFork(g: G, w: number, h: number, now: number) {
  const fork = fight.fork;
  if (!fork) return;
  const n = fork.branches.length;
  const y = Math.round(h * 0.74);
  const span = Math.min(w * 0.94, 560);
  const each = span / n;
  const left = (w - span) / 2;
  // Backed, and big enough to see at a glance: the one he took's red, the one it's taking is lit, and it goes after him unless steered.
  rect(g, left - 4, y - 42, span + 8, 76, 'rgba(2, 3, 10, 0.5)');
  // How long till it's locked: closing in from the sides.
  const left01 = Math.max(0, Math.min(1, (fork.dist - fork.decide) / (fork.show - fork.decide)));
  const time = span * left01;
  rect(g, (w - time) / 2, y - 42, time, 3, fork.taken ? DIM : STEER);
  fork.branches.forEach((b, i) => {
    const cx = left + each * (i + 0.5);
    const picked = i === fork.pick;
    const dir = b.ramp ? (b.level < fork.level ? -1 : 1) : 0;
    const pulse = !fork.taken && Math.floor(now * 8) % 2 === 0;
    const ink = picked ? (fork.taken || pulse ? '#ffffff' : STEER) : b.toHim ? RED : '#7d8aa8';
    if (picked) rect(g, cx - each / 2 + 3, y - 34, each - 6, 62, 'rgba(95, 242, 255, 0.2)');
    if (picked || b.toHim) corners(g, cx - each / 2 + 3, y - 34, each - 6, 62, 8, b.toHim ? RED : ink);
    chevron(g, cx, y - 8, 20, dir, ink);
    plated(g, b.word, cx, y + 10, ink);
  });
  if (fork.taken || !fork.teach || n < 2) return;
  // The first few: the ghost of the pointer goes across from the one it's taking to the one beside it and back, which is all there is to choosing.
  const from = left + each * (fork.pick + 0.5);
  const to = left + each * ((fork.pick > 0 ? fork.pick - 1 : fork.pick + 1) + 0.5);
  const at = (now % 2.4) / 2.4;
  const k = at < 0.4 ? at / 0.4 : at < 0.55 ? 1 : at < 0.95 ? 1 - (at - 0.55) / 0.4 : 0;
  const e = k * k * (3 - 2 * k);
  drawGhostPointer(g, from + (to - from) * e, y - 60, fingerPoints() ? 'down' : 'move', 0.9, fingerPoints(), STEER);
}

function drawRear(g: G, w: number, h: number, now: number) {
  const behind = fight.gap < -2 && fight.gap > -140;
  if (!fight.shown || !(behind || fight.charge > 0.02) || fight.mode === 'taser' || fight.mode === 'strike' || fight.mode === 'crash' || fight.mode === 'intro')
    return;
  const blink = Math.floor(now * (6 + 14 * fight.charge)) % 2 === 0;
  const y = h - 54;
  const wide = 92;
  const words = fight.charge > 0.05 ? 'ARC LOCK' : `BEHIND ${String(Math.round(-fight.gap)).padStart(3, '0')}M`;
  plated(g, words, w / 2, y, blink ? '#05070e' : RED, blink ? RED : KEY);
  const x = Math.round((w - wide) / 2);
  rect(g, x - 1, y + 11, wide + 2, 5, KEY);
  rect(g, x, y + 12, wide * fight.charge, 3, RED);
  // The rim going red as it charges.
  if (fight.charge > 0.02) {
    const a = fight.charge * fight.charge * 0.55;
    g.fillStyle = `rgba(255, 30, 16, ${a})`;
    const t = Math.round(4 + 10 * fight.charge);
    g.fillRect(0, 0, w, t);
    g.fillRect(0, h - t, w, t);
    g.fillRect(0, 0, t, h);
    g.fillRect(w - t, 0, t, h);
  }
}
