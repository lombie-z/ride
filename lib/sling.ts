import { ride } from './ride';

// The desert's slingshot has one move to show: press the rocket, draw it back down its rail, let go. The first time it's there the ghost pointer
// does it (and its drag is real: the rocket's drawn back and the bike's flung on, so what it's for is seen too), and a couple of times more till
// the rider's done it themself; a press that does nothing (a tap on it, a drag the wrong way) brings the ghost back to show it once more.
// components/spark-overlay.tsx draws the ghost; components/ride-button.tsx tells it of the rider's own presses; components/three/ride.tsx runs it.

export const SLING = {
  /** Seconds of riding the desert's road with the rocket up before the ghost first shows it; between showings, till the rider's done it; and how many it shows unasked. */
  after: 2,
  again: 14,
  shows: 3,
  /** A turn of the ghost (s): on the rocket by, pressed by, drawn back by, let go at, gone by. */
  there: 0.7,
  down: 0.9,
  drawn: 1.9,
  letGo: 2.25,
  gone: 2.8,
  /** How far back the ghost draws it (0 to 1). */
  draw: 0.9,
  /** How long a press that did nothing waits to be answered (s), if the ghost can't come at once. */
  nudge: 3,
};

export const sling = {
  /** The rider's own press (or Space) is down on the rocket. */
  held: false,
  /** The ghost's turn: seconds into it, or -1 not showing. */
  teach: -1,
  /** The rider's launched it themself: no more showing, unless asked. */
  taught: false,
  /** Seconds since the last showing (or since the rocket came up), and how many showings there have been unasked. */
  wait: 0,
  shown: 0,
  /** A press that did nothing: show it again (seconds left to, 0 none). */
  nudge: 0,
};

/** How far down the screen a full draw is (CSS px), from a press at height `y`: what the view has room for under it. */
export const slingDrag = (y: number) => Math.min(Math.max(80, window.innerHeight * 0.16), Math.max(48, window.innerHeight - y - 14));

/** The rider's own press on the rocket: the ghost gives way. */
export function cancelSling() {
  if (sling.teach < 0) return;
  sling.teach = -1;
  sling.wait = 0;
  ride.drive.pull = 0;
}

const smooth = (t: number) => t * t * (3 - 2 * t);

/** Runs it on (dt: the frame's real time). `allowed`: riding the desert's road with the rocket up, not pulling up. */
export function updateSling(dt: number, allowed: boolean) {
  const s = sling;
  const drive = ride.drive;
  s.nudge = Math.max(0, s.nudge - dt);
  if (!allowed) {
    if (s.teach >= 0) drive.pull = 0;
    s.teach = -1;
    return;
  }
  if (s.teach < 0) {
    // (Not while the rider's own press or key is down on it: two hands on one rocket, and the ghost's let-go would fling theirs.)
    if (s.held) return;
    s.wait += dt;
    // (Unasked, a few times and no more: it slows the ride and flings the bike on each time. Asked for by a press that did nothing, always.)
    const unasked = !s.taught && s.shown < SLING.shows && s.wait >= (s.shown ? SLING.again : SLING.after);
    if (s.nudge > 0 || unasked) {
      if (s.nudge <= 0) s.shown++;
      s.teach = 0;
      s.nudge = 0;
    }
    return;
  }
  const was = s.teach;
  s.teach += dt;
  const t = s.teach;
  if (t >= SLING.down && t < SLING.letGo) drive.pull = SLING.draw * smooth(Math.min(1, (t - SLING.down) / (SLING.drawn - SLING.down)));
  if (was < SLING.letGo && t >= SLING.letGo) {
    drive.release = Math.max(drive.pull, SLING.draw);
    drive.pull = 0;
  }
  if (t > SLING.gone) {
    s.teach = -1;
    s.wait = 0;
  }
}
