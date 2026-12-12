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

// A lesson: while the ghost's showing a move, the ride runs slow and the view's dimmed but for where the ghost and what it's after are, so there's
// one thing to look at and time to see it. Whoever draws a ghost says so each frame (`showLesson`); components/three/ride.tsx runs it on and slows
// by `lesson.slow` (the music and the boss's fight too); components/lesson-veil.tsx dims.

export const LESSON = {
  /** How slow the ride runs for one (of its speed), unless whoever's showing it has its own slowing. */
  slow: 0.22,
  /** How dark the rest of the view goes (0 to 1). */
  dim: 0.62,
  /** The clear patch round what's being shown, as a share of the view's shorter side; the ghost's own is this much of it. */
  clear: 0.17,
  ghost: 0.6,
};

export const lesson = {
  /** When it was last said to be showing (performance.now), how slow it asked for, and how much of the dimming (0 to 1). */
  at: -1e9,
  want: 1,
  dim: 1,
  /** How much it's showing (0 to 1, eased), and how fast the ride's let run. */
  on: 0,
  slow: 1,
  /** The ghost, and what it's after, on screen (CSS px). */
  x: 0,
  y: 0,
  tx: 0,
  ty: 0,
};

/**
 * A ghost's being drawn this frame, at (x, y), after what's at (tx, ty), CSS px. `slow`: how slow the ride should run for it (1: it has its own
 * slowing, or wants none). `dim`: how much of the dimming (less, where what the move's for is elsewhere in the view and has to be seen).
 */
export function showLesson(x: number, y: number, tx: number, ty: number, slow: number = LESSON.slow, dim = 1) {
  const l = lesson;
  // (Coming up, it's there at once; showing already, it follows.)
  const k = l.on < 0.05 ? 1 : 0.35;
  l.x += (x - l.x) * k;
  l.y += (y - l.y) * k;
  l.tx += (tx - l.tx) * k;
  l.ty += (ty - l.ty) * k;
  l.at = performance.now();
  l.want = slow;
  l.dim = dim;
}

/** In the pause between a looping ghost's turns: the lesson's still on, so the view stays dimmed where it would have come up and gone down with every turn. */
export function keepLesson() {
  if (lesson.on > 0.05) lesson.at = performance.now();
}

/** Runs it on (dt: the frame's real time). */
export function updateLesson(dt: number) {
  const l = lesson;
  // (A ghost drawn within the last few frames: the overlays draw on their own clocks.)
  const showing = performance.now() - l.at < 140;
  l.on += ((showing ? 1 : 0) - l.on) * Math.min(1, dt * (showing ? 8 : 4.5));
  if (l.on < 0.004) l.on = 0;
  l.slow += ((showing ? l.want : 1) - l.slow) * Math.min(1, dt * (showing ? 6 : 2.4));
  if (l.slow > 0.997) l.slow = 1;
}
