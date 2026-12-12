// The boss's one-word cues: `bossCue('FIRE')` the first time a mechanic comes up, and it shows once a page visit, briefly, as a band across the view with the word decrypting
// (components/boss-cue-overlay.tsx, after the memory lock's cue in components/memory-overlay.tsx). Safe to call from anywhere, any number of times: a word already shown does nothing.
// Words queue, so two in a row don't overlap. No instructions beyond the word: that's the point.

export type BossCueWord = 'FOLLOW' | 'FIRE' | 'TASER' | 'TAKE' | 'RAM' | 'BREAK' | 'HEAT';

/** Seconds a cue's up, and how long its band takes to open and to shut. */
export const CUE_SECONDS = 1.5;
export const CUE_EDGE = 0.16;

export const bossCues = {
  /** Up now, and its age (s). The overlay runs the clock. */
  word: null as string | null,
  t: 0,
  queue: [] as string[],
  seen: new Set<string>(),
};

/** Tells the player a mechanic's word, the first time only. True if it's going to be shown. */
export function bossCue(word: BossCueWord) {
  if (bossCues.seen.has(word)) return false;
  bossCues.seen.add(word);
  if (bossCues.word) bossCues.queue.push(word);
  else {
    bossCues.word = word;
    bossCues.t = 0;
  }
  return true;
}

/** Steps the cue that's up on, or the next in. */
export function updateBossCue(dt: number) {
  if (!bossCues.word) return;
  bossCues.t += dt;
  if (bossCues.t >= CUE_SECONDS) {
    bossCues.word = bossCues.queue.shift() ?? null;
    bossCues.t = 0;
  }
}
