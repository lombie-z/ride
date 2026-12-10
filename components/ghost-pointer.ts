// The ghost of a pointer that shows what's wanted instead of saying it: an arrow as it travels, the pointing hand once it's over what's to be pressed, the hand pushed in while it's held.
// A finger's the same hand all the way. Hard pixels, on whichever overlay canvas is asking (one of its pixels a cell).

type G = CanvasRenderingContext2D;

/** X the keyline, O the body. The arrow's tip is its top left. */
const ARROW = [
  'X..........',
  'XX.........',
  'XOX........',
  'XOOX.......',
  'XOOOX......',
  'XOOOOX.....',
  'XOOOOOX....',
  'XOOOOOOX...',
  'XOOOOOOOX..',
  'XOOOOOOOOX.',
  'XOOOOOXXXXX',
  'XOOXOOX....',
  'XOX.XOOX...',
  'XX..XOOX...',
  'X....XOOX..',
  '.....XOOX..',
  '......XX...',
];
/** The hand: its fingertip's the top of the first finger, TIP cells in. */
const HAND = [
  '.....XX..........',
  '....XOOX.........',
  '....XOOX.........',
  '....XOOX.........',
  '....XOOX.........',
  '....XOOXXX.......',
  '....XOOXOOXXX....',
  '....XOOXOOXOOXX..',
  '....XOOXOOXOOXOX.',
  'XXX.XOOXOOXOOXOOX',
  'XOOXXOOOOOOOOXOOX',
  'XOOOXOOOOOOOOOOOX',
  '.XOOXOOOOOOOOOOOX',
  '..XOOOOOOOOOOOOOX',
  '..XOOOOOOOOOOOOOX',
  '...XOOOOOOOOOOOOX',
  '...XOOOOOOOOOOOX.',
  '....XOOOOOOOOOOX.',
  '....XOOOOOOOOOOX.',
  '.....XOOOOOOOOX..',
  '.....XOOOOOOOOX..',
  '.....XXXXXXXXXX..',
];
const TIP = 5;
/** Pressed: the finger's shorter by this much, the hand come up to it. */
const PRESS = 2;
const HAND_DOWN = [HAND[0], ...HAND.slice(1 + PRESS)];

const KEY = 'rgba(4, 6, 12, 0.92)';

function stamp(g: G, rows: string[], x: number, y: number, body: string) {
  for (let j = 0; j < rows.length; j++) {
    const row = rows[j];
    for (let i = 0; i < row.length; i++) {
      if (row[i] === '.') continue;
      g.fillStyle = row[i] === 'X' ? KEY : body;
      g.fillRect(x + i, y + j, 1, 1);
    }
  }
}

export type GhostPose = 'move' | 'over' | 'down';

/** A turn of it (s): there by, pressed by, held till, gone by; then a pause, and again. HOLD for what's held on, CLICK for what's pressed once. */
export type GhostTiming = { there: number; down: number; hold: number; gone: number; every: number };
export const GHOST_HOLD: GhostTiming = { there: 0.8, down: 0.95, hold: 2.1, gone: 2.4, every: 2.9 };
export const GHOST_CLICK: GhostTiming = { there: 0.7, down: 0.85, hold: 1.1, gone: 1.4, every: 1.9 };

/**
 * Where the ghost is `t` seconds into showing how: from (fromX, fromY) to (toX, toY), down on it, held, lifted, and round again. Null in the pause between turns.
 * `near`: how close to the target counts as over it. `since`: seconds since it pressed (negative before); `held`: how far through the hold, 0 to 1.
 */
export function ghostTurn(t: number, fromX: number, fromY: number, toX: number, toY: number, near: number, timing = GHOST_HOLD) {
  const at = t % timing.every;
  if (at > timing.gone) return null;
  const k = Math.min(1, at / timing.there);
  const e = k * k * (3 - 2 * k);
  const x = fromX + (toX - fromX) * e;
  const y = fromY + (toY - fromY) * e;
  const down = at >= timing.down && at < timing.hold;
  const alpha = at < 0.2 ? at / 0.2 : at > timing.hold ? Math.max(0, 1 - (at - timing.hold) / (timing.gone - timing.hold)) : 1;
  const pose: GhostPose = down ? 'down' : Math.hypot(x - toX, y - toY) < near ? 'over' : 'move';
  return { x, y, pose, alpha, down, since: at - timing.down, held: down ? (at - timing.down) / (timing.hold - timing.down) : 0 };
}

/** Draws it with its point at (x, y). `finger`: there's no mouse, so no arrow. `ink`: its body while it's held down. */
export function drawGhostPointer(g: G, x: number, y: number, pose: GhostPose, alpha: number, finger: boolean, ink = '#5ff2ff') {
  if (alpha <= 0) return;
  const cx = Math.round(x);
  const cy = Math.round(y);
  g.globalAlpha = alpha;
  if (pose === 'move' && !finger) stamp(g, ARROW, cx, cy, '#ffffff');
  else stamp(g, pose === 'down' ? HAND_DOWN : HAND, cx - TIP, cy, pose === 'down' ? ink : '#ffffff');
  g.globalAlpha = 1;
}

let coarse: boolean | null = null;
/** There's no mouse here: a finger's what points. */
export function fingerPoints() {
  coarse ??= typeof window !== 'undefined' && window.matchMedia('(pointer: coarse)').matches;
  return coarse;
}

/** A ring of hard dots round (cx, cy), the first `share` of it from the top, clockwise. */
export function dotRing(g: G, cx: number, cy: number, r: number, share: number, ink: string, thick = 1) {
  const n = Math.max(8, Math.ceil(r * 6.3));
  g.fillStyle = ink;
  for (let i = 0; i < n * Math.min(1, share); i++) {
    const a = -Math.PI / 2 + (i / n) * Math.PI * 2;
    g.fillRect(Math.round(cx + Math.cos(a) * r), Math.round(cy + Math.sin(a) * r), thick, thick);
  }
}

/** The press itself: a ripple off its point, `since` seconds after it. False once it's over. */
export function drawGhostPress(g: G, x: number, y: number, since: number) {
  if (since < 0 || since >= 0.22) return false;
  g.globalAlpha = 0.8 * (1 - since / 0.22);
  dotRing(g, Math.round(x), Math.round(y), 3 + since * 46, 1, '#ffffff');
  g.globalAlpha = 1;
  return true;
}
