// How far the loading screen's work has got, as real counts (never a timer): the downloads, then every shader linked
// (components/three/biome.tsx), then a tour of the scroll's views behind the screen (journey-canvas.tsx). The screen reads the
// sum; each stage's share is what it costs on a first visit, when the shaders are cold.
const SHARE = { download: 0.2, link: 0.55, tour: 0.25 };
type Stage = keyof typeof SHARE;
const done: Record<Stage, number> = { download: 0, link: 0, tour: 0 };
const listeners = new Set<(value: number) => void>();

/** The whole, 0 to 1. */
export const loadingValue = () => (Object.keys(SHARE) as Stage[]).reduce((sum, k) => sum + SHARE[k] * done[k], 0);

export function setStage(stage: Stage, value: number) {
  // (Never backwards: a late download shouldn't pull the bar back.)
  done[stage] = Math.max(done[stage], Math.min(1, value));
  const total = loadingValue();
  for (const listener of listeners) listener(total);
}

export function onLoading(listener: (value: number) => void) {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}
