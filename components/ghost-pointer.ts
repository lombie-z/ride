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
