import { loopAt, musicTape, musicVoice, TRACKS } from './music';
import type { Layer } from './music-layers';

// Dev only (lib/music-layers.ts brings it in when there are layers): whether the layers really are in time with their loops, measured, not
// worked out. The tape that placed a layer would say it's dead on whatever came out of the speakers, so this listens instead: a tap on each
// running source, all caught in the same blocks of the audio clock, each matched against its own buffer to find where it's playing from, to a
// fraction of a frame. `window.__music.layers` lists what it found; `await window.__music.probe()` measures now.

/** Frames listened to, and how far either side of where it should be the match is looked for (more than a block: a block out is the likely slip). */
const HEARD = 512;
const REACH = 160;
/** Seconds between looks, kept up only where the address asks for layers (`?layers=test`, `?layers=probe`): a look costs a few ms. */
const EVERY = 5;

const TAP = `registerProcessor('ride-probe', class extends AudioWorkletProcessor {
  constructor(options) {
    super();
    Object.assign(this, options.processorOptions, { got: 0, data: null, frame: 0 });
  }
  process(inputs) {
    if (this.wait-- > 0) return true;
    if (this.got >= this.blocks) return false;
    if (!this.data) {
      this.data = inputs.map(() => new Float32Array(this.blocks * 128));
      this.frame = currentFrame;
    }
    for (let i = 0; i < inputs.length; i++) if (inputs[i][0]) this.data[i].set(inputs[i][0], this.got * 128);
    if (++this.got === this.blocks) this.port.postMessage({ frame: this.frame, data: this.data });
    return true;
  }
});`;

type Heard = { frame: number; data: Float32Array[] };
let module: Promise<void> | null = null;

/** The same few blocks of each source, each mixed to one channel, and the frame of the audio clock they began on. */
async function hear(ctx: AudioContext, sources: AudioBufferSourceNode[]) {
  module ??= ctx.audioWorklet.addModule(URL.createObjectURL(new Blob([TAP], { type: 'text/javascript' })));
  await module;
  const node = new AudioWorkletNode(ctx, 'ride-probe', {
    numberOfInputs: sources.length,
    channelCount: 1,
    channelCountMode: 'explicit',
    // (A few blocks' wait, for the taps to be in.)
    processorOptions: { blocks: HEARD / 128, wait: 4 },
  });
  // (Only what reaches the output is run at all: through a gain at nothing.)
  const sink = ctx.createGain();
  sink.gain.value = 0;
  node.connect(sink).connect(ctx.destination);
  sources.forEach((source, i) => {
    source.connect(node, 0, i);
  });
  try {
    return await new Promise<Heard>((resolve, reject) => {
      node.port.onmessage = (event) => resolve(event.data as Heard);
      setTimeout(() => reject(new Error('nothing heard: the context is stopped')), 3000);
    });
  } finally {
    node.disconnect();
    sink.disconnect();
  }
}

/**
 * Where in a buffer what was heard is playing from (frames, with the fraction), looked for `REACH` either side of `around`; `miss`, how much of
 * what was heard the best match leaves unexplained (0 all of it, 1 none). Null across the loop's seam: ask again in a moment.
 */
function locate(heard: Float32Array, buffer: AudioBuffer, loopFrames: number, around: number) {
  const left = buffer.getChannelData(0);
  const right = buffer.numberOfChannels > 1 ? buffer.getChannelData(1) : left;
  const first = Math.round(around) - REACH;
  if (first < 0 || first + 2 * REACH + HEARD + 2 >= Math.min(loopFrames, buffer.length)) return null;
  let energy = 0;
  for (let i = 0; i < HEARD; i++) energy += heard[i] * heard[i];
  let best = Number.POSITIVE_INFINITY;
  let at = 0;
  for (let n = first; n <= first + 2 * REACH; n++) {
    // Between two frames it's a straight line from one to the next: how far along it fits best, and what's left over.
    let ee = 0;
    let ed = 0;
    let dd = 0;
    let here = 0.5 * (left[n] + right[n]);
    for (let i = 0; i < HEARD; i++) {
      const next = 0.5 * (left[n + i + 1] + right[n + i + 1]);
      const e = heard[i] - here;
      const d = next - here;
      ee += e * e;
      ed += e * d;
      dd += d * d;
      here = next;
    }
    const f = dd > 0 ? Math.min(1, Math.max(0, ed / dd)) : 0;
    const miss = ee - 2 * f * ed + f * f * dd;
    if (miss < best) {
      best = miss;
      at = n + f;
    }
  }
  return { at, miss: energy > 0 ? best / energy : 1 };
}

type Found = {
  zone: string;
  skipped?: string;
  clockMs?: number;
  miss?: number;
  layers?: { id: string; ms: number; pass: number; wantedPass: number; miss: number }[];
};
const clockMs: (number | null)[] = TRACKS.map(() => null);

/** Each playing zone with layers running: its loop's place against the tape's reckoning (`clockMs`), and each layer's against its loop (`ms`). */
async function probe(ctx: AudioContext, layers: Layer[]) {
  const found: Found[] = [];
  for (let k = 0; k < TRACKS.length; k++) {
    const voice = musicVoice(k);
    const running = layers.filter((l) => l.zone === k && l.source && l.buffer);
    if (!voice?.source || !voice.buffer || !running.length) continue;
    const zone = TRACKS[k].name;
    const { run } = voice;
    const sources = [voice.source, ...running.map((l) => l.source as AudioBufferSourceNode)];
    let heard: Heard;
    try {
      heard = await hear(ctx, sources);
    } catch (error) {
      found.push({ zone, skipped: String(error) });
      continue;
    }
    const rate = ctx.sampleRate;
    const gone = musicTape.at(ctx, heard.frame) - voice.from;
    // (At full speed through all of it, or what's heard is stretched and won't match; and the same sources still.)
    const steady = musicTape.speed() === 1 && Math.abs((musicTape.at(ctx, heard.frame + HEARD) - voice.from - gone) * rate - HEARD) < 1e-6;
    if (!steady || voice.run !== run || running.some((l, i) => l.source !== sources[i + 1])) {
      found.push({ zone, skipped: 'slowed or restarted' });
      continue;
    }
    const loopFrames = voice.loop * rate;
    const expected = (gone % voice.loop) * rate;
    const loop = locate(heard.data[0], voice.buffer, loopFrames, expected);
    if (!loop) {
      found.push({ zone, skipped: 'at the seam' });
      continue;
    }
    clockMs[k] = ((loop.at - expected) / rate) * 1000;
    const wantedPass = Math.floor(gone / voice.loop);
    const each = running.map((layer, i) => {
      // A layer of several loops: whichever pass it fits best is the one it's on.
      let best: { at: number; miss: number; pass: number } | null = null;
      for (let pass = 0; pass < layer.times; pass++) {
        const fit = locate(heard.data[i + 1], layer.buffer as AudioBuffer, layer.times * loopFrames, loop.at + pass * loopFrames);
        if (fit && (!best || fit.miss < best.miss)) best = { ...fit, pass };
      }
      layer.measured = best && { ms: ((best.at - loop.at - best.pass * loopFrames) / rate) * 1000, pass: best.pass, miss: best.miss, at: heard.frame / rate };
      return { id: layer.id, ms: layer.measured?.ms ?? Number.NaN, pass: best?.pass ?? -1, wantedPass: wantedPass % layer.times, miss: best?.miss ?? 1 };
    });
    found.push({ zone, clockMs: clockMs[k] as number, miss: loop.miss, layers: each });
  }
  return found;
}

/** Puts the list and the probe on the music's dev handle, and keeps measuring. */
export function watchLayers(ctx: AudioContext, layers: Layer[]) {
  const handle = (window as unknown as { __music?: Record<string, unknown> }).__music;
  if (!handle) return;
  let last: Promise<Found[]> = Promise.resolve([]);
  handle.probe = () => {
    last = last.then(
      () => probe(ctx, layers),
      () => probe(ctx, layers)
    );
    return last;
  };
  Object.defineProperty(handle, 'layers', {
    configurable: true,
    get: () =>
      layers.map((l) => ({
        id: l.id,
        context: l.context,
        zone: TRACKS[l.zone].name,
        times: l.times,
        frames: l.frames,
        decoded: l.decoded,
        manifestGain: l.gain,
        loaded: !!l.buffer,
        running: !!l.source,
        amount: l.amount,
        gain: l.node.gain.value,
        level: l.level,
        phaseErrorMs: l.measured?.ms ?? null,
        pass: l.measured?.pass ?? null,
        miss: l.measured?.miss ?? null,
        measuredAt: l.measured?.at ?? null,
        clockErrorMs: clockMs[l.zone],
        loopAt: loopAt(l.zone),
      })),
  });
  if (!new URLSearchParams(window.location.search).has('layers')) return;
  setInterval(() => {
    if (ctx.state === 'running' && layers.some((l) => l.source)) void (handle.probe as () => Promise<Found[]>)();
  }, EVERY * 1000);
}
