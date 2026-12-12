import { cells } from './a-cells';
import { glass } from './b-glass';
import { dialLook } from './c-dial';
import { pulse } from './d-pulse';
import { slam } from './e-slam';
import { signal } from './f-signal';
import { loop } from './g-loop';
import { molten } from './h-molten';
import { type G, type HeatLook, label, wordWide } from './shared';

// The taser's heat, as it's shown. Molten (h) is the one chosen, and the default; the rest are kept to compare: `?heat=a..h`, and in dev `u` cycles them (and names the one that's
// showing for a second). `0`, the plain one, is what's drawn in components/boss-metal.ts (`drawHeat`). To drop one: delete its file and its entry here.

const plain: HeatLook = { id: '0', name: 'plain' };

export const HEAT_LOOKS: HeatLook[] = [plain, cells, glass, dialLook, pulse, slam, signal, loop, molten];

export const heatShow = { look: -1, labelUntil: 0 };

/** Which one a `?heat=` asks for: molten if none. */
export function heatFromParam(param: string | null) {
  const i = HEAT_LOOKS.findIndex((l) => l.id === param);
  return i < 0 ? HEAT_LOOKS.indexOf(molten) : i;
}

/** The look that's showing. */
export function heatLook() {
  if (heatShow.look < 0) heatShow.look = heatFromParam(typeof window === 'undefined' ? null : new URLSearchParams(window.location.search).get('heat'));
  return HEAT_LOOKS[heatShow.look];
}

const LABEL_FOR = 1;

/** Dev: `u` shows the next look and says which. Returns what takes it off again. */
export function installHeatKeys() {
  if (process.env.NODE_ENV !== 'development') return () => {};
  const key = (e: KeyboardEvent) => {
    if (e.key !== 'u' || e.metaKey || e.ctrlKey || e.altKey) return;
    heatLook();
    heatShow.look = (heatShow.look + 1) % HEAT_LOOKS.length;
    heatShow.labelUntil = performance.now() / 1000 + LABEL_FOR;
  };
  window.addEventListener('keydown', key);
  (window as unknown as { __heatLook?: (i: number) => void }).__heatLook = (i) => {
    heatShow.look = i;
    heatShow.labelUntil = performance.now() / 1000 + LABEL_FOR;
  };
  return () => window.removeEventListener('keydown', key);
}

/** The look's letter and name, up in the corner, for a second after it's switched to. */
export function drawHeatLabel(g: G, now: number) {
  if (now >= heatShow.labelUntil) return;
  const look = heatLook();
  const text = `${look.id.toUpperCase()} ${look.name.toUpperCase()}`;
  label(g, text, 6 + wordWide(text, 1) / 2, 46, '#ffffff', 1);
}
