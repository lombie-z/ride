import { ring } from './ring';

// Stage three's state and numbers (art/boss/SITE.md "Phase three"): what's read by more than components/three/boss-three.tsx, and what's worth tuning, in one place.

export type LegPlan = { leg: number; hip: number[]; knee: number[]; target: number[]; ankle: number[]; tip: number[] };

export const THREE = {
  /** Where he's held ahead of the rider while circles are up (m along the ring), how hard the ride's speed keeps it there. */
  lead: 25,
  leadGain: 0.7,
  /** His pace on eight legs (m/s), as the brief. road.py's SPEED has 30; limp shares scale this. */
  pace: 24,
  /** The rider's slowest and fastest, holding that lead. */
  cruiseMin: 6,
  cruiseMax: 34,
  /** The collapse: how long the fall takes to go half way round (s; road.py's COLLAPSE_SECONDS), how far behind the rider it starts (degrees), the ride's speed under it, the reveal's moment. */
  collapseSeconds: 14,
  collapseBack: 14,
  collapseCruise: 24,
  revealAt: 3,
  revealSeconds: 1.3,
  /** Stabs to lose (fight.hull, shared with stages one and two, 1 to 0 in these steps) and what a broken leg gives back. */
  hullHits: 4,
  hullBack: 1,
  /** Circles: 2.4 m at their distance, never under this (CSS px); how long after a break till the next (long enough to see what it's done to him), and after a miss. */
  circleMetres: 2.4,
  circleMinPx: 22,
  afterBreak: 3.2,
  afterMiss: 1.8,
  /** The ram: how many, the launch it takes, the body's reach on theta (m), his crawl to your lane (m/s), how far he's flung (m), how fast it leaves you (m/s), the ride's cruise. */
  rams: 12,
  ramLaunch: 0.22,
  ramReach: 5.5,
  ramDrag: 3,
  ramFling: 44,
  ramSpeedAfter: 6,
  ramCruise: 16,
  /** What's between the last ram and the ending's own coast: how long, the ride's speed. */
  coastSeconds: 5,
  coastCruise: 15,
} as const;

/** The state, read per frame. `stage`: not begun, the copy riding ahead, his legs bursting out, walking with circles up, down to be rammed, coasting away. */
export const three = {
  stage: 'idle' as 'idle' | 'copy' | 'burst' | 'circles' | 'ram' | 'coast',
  /** Legs left, rams landed. */
  legs: 8,
  rams: 0,
  /** Over the whole view: black (0 to 1, the cut on a restart), a flash (0 to 1, its colour hit or burst), a red edge as damage shows. */
  cover: 0,
  flash: 0,
  hurt: 0,
};

/** Body height (m over the deck) and share of his pace by legs left, from the road's data: phase3.limp, in between for the sag as a leg goes. */
export function limpAt(legs: number) {
  const rows = ring.data.phase3.limp;
  const k = Math.max(0, Math.min(8, legs));
  for (let i = 0; i < rows.length - 1; i++) {
    const [la, ha, sa] = rows[i];
    const [lb, hb, sb] = rows[i + 1];
    if (k <= la && k >= lb) {
      const t = (la - k) / (la - lb || 1);
      return { height: ha + (hb - ha) * t, share: sa + (sb - sa) * t };
    }
  }
  return { height: rows[8][1], share: rows[8][2] };
}

export const legPlans = () => ring.data.phase3.legs as LegPlan[];

/** L2's centreline radius, its deck's height in the core's frame. */
export const survivor = () => {
  const a = ring.arcs.get('L2.in');
  const b = ring.arcs.get('L2.out');
  return { r: ((a?.r ?? 172.1) + (b?.r ?? 183.9)) / 2, z: a?.z ?? -312.4 };
};
