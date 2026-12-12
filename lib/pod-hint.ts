import { GHOST_CLICK } from '@/components/ghost-pointer';

// The rocket's a button, and each zone puts something new on it: the chrome city's trace, the hive's circles, the core's ghost. Each of those teaches
// itself once it's pressed; this is for the rider who never presses it. Ridden a while in a zone with the rocket up and never used there, the ghost
// pointer comes and shows a press on it (shows: it doesn't press, the game's theirs to start), a few times and no more. The green city's own is
// lib/spark.ts, the desert's lib/sling.ts. components/spark-overlay.tsx draws it; components/ride-button.tsx says when the rocket's been pressed.

export const POD_HINT = {
  /** Seconds ridden in the zone with the rocket up before the ghost first shows it; between showings; and how many. */
  after: 6,
  again: 14,
  shows: 3,
};

export const podHint = {
  /** The ghost's turn: seconds into it, or -1 not showing. */
  teach: -1,
  /** Seconds since the last showing (or since the feature came up), and how many showings there have been for it. */
  wait: 0,
  shown: 0,
  /** The feature it's counting for, and those the rider's pressed the rocket for. */
  feature: '',
  used: {} as Record<string, boolean>,
  /** A press on the rocket now would start its game (last frame's `allowed`). */
  open: false,
};

/** The rider's pressed the rocket, with this feature on it: the ghost gives way, and if the press could start its game, there's no more showing for it. */
export function usedPod(feature: string) {
  if (podHint.open) podHint.used[feature] = true;
  podHint.teach = -1;
}

/** Runs it on (dt: the frame's real time). `allowed`: riding with the rocket up and its feature there to be started, nothing else going on. */
export function updatePodHint(dt: number, allowed: boolean, feature: string) {
  const h = podHint;
  if (feature !== h.feature) Object.assign(h, { feature, wait: 0, shown: 0, teach: -1 });
  h.open = allowed;
  if (!allowed || h.used[feature]) {
    h.teach = -1;
    return;
  }
  if (h.teach < 0) {
    h.wait += dt;
    if (h.shown < POD_HINT.shows && h.wait >= (h.shown ? POD_HINT.again : POD_HINT.after)) {
      h.teach = 0;
      h.shown++;
    }
    return;
  }
  h.teach += dt;
  if (h.teach > GHOST_CLICK.gone) {
    h.teach = -1;
    h.wait = 0;
  }
}
