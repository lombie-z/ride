import { musicContext, musicInput } from './music';

// The boss's sounds (art/audio/boss, public/audio/boss): fetched when first played, on the music's context and in at its filter, so the mute and its fades take them too.
// Before the first press there's no context: silent, then.

const buffers = new Map<string, Promise<AudioBuffer | null>>();

function buffer(ctx: AudioContext, name: string) {
  let known = buffers.get(name);
  if (!known) {
    const decode = (ext: string) =>
      fetch(`/audio/boss/${name}.${ext}`)
        .then((r) => {
          if (!r.ok) throw new Error(`${name}: ${r.status}`);
          return r.arrayBuffer();
        })
        .then((a) => ctx.decodeAudioData(a));
    known = decode('ogg')
      .catch(() => decode('m4a'))
      .catch(() => null);
    buffers.set(name, known);
  }
  return known;
}

/** Fetched ahead of when it's wanted, so it plays on time. */
export function preloadBossSound(name: string) {
  const ctx = musicContext();
  if (ctx) void buffer(ctx, name);
}

/** Plays a file by its name (`alarm-klaxon-loop`), `level` 0 to 1, `fadeIn` over that many seconds; returns what stops it, with a short fade. */
export function bossSound(name: string, { loop = false, level = 1, fadeIn = 0 }: { loop?: boolean; level?: number; fadeIn?: number } = {}) {
  const ctx = musicContext();
  const input = musicInput();
  if (!ctx || !input) return Object.assign(() => {}, { level: (_to: number) => {} });
  let source: AudioBufferSourceNode | null = null;
  let stopped = false;
  const gain = ctx.createGain();
  gain.gain.value = level;
  gain.connect(input);
  void buffer(ctx, name).then((b) => {
    if (!b || stopped) return;
    source = ctx.createBufferSource();
    source.buffer = b;
    source.loop = loop;
    source.connect(gain);
    if (fadeIn > 0) {
      gain.gain.value = 0;
      gain.gain.setTargetAtTime(level, ctx.currentTime, fadeIn / 3);
    }
    source.start();
    source.onended = () => gain.disconnect();
  });
  const stop = () => {
    stopped = true;
    if (!source) {
      gain.disconnect();
      return;
    }
    gain.gain.setTargetAtTime(0, ctx.currentTime, 0.12);
    source.stop(ctx.currentTime + 0.6);
  };
  return Object.assign(stop, { level: (to: number) => gain.gain.setTargetAtTime(to, ctx.currentTime, 0.15) });
}
