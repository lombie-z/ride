// The ending's state, between the scene (components/three/boss-ending.tsx, which runs the stages up to the visor and places the camera) and the visor's overlay
// (components/boss-credits.tsx, which runs the files, the hold and the press).

export type EndingStage = 'coast' | 'still' | 'off' | 'walk' | 'black' | 'visor' | 'hold' | 'leaving';

export const ending = {
  /** Null outside the ending. */
  stage: null as EndingStage | null,
  /** Seconds in this stage. */
  t: 0,
  /** The next rider's been called for: the last file's up. */
  next: false,
  /** His headlight on screen (CSS px), and how far it's come on, 0 to 1. */
  light: { x: 0, y: 0, lit: 0 },
};

export function endingStage(stage: EndingStage | null) {
  ending.stage = stage;
  ending.t = 0;
}

/** Off the bike: its controls aren't there to press. */
export const offTheBike = () => ending.stage !== null && ending.stage !== 'coast';
/** The hands and weapons are gone: not till the camera's leaving the bike. */
export const handsGone = () => offTheBike() && ending.stage !== 'still';
