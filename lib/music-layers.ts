import { BOSS_PHASES, type BossPhase, boss } from './boss';
import { ZONES } from './course';
import { DOORS, doorState, doors } from './doors';
import { memory } from './memory';
import { musicContext, musicJoins, musicShare, musicTape, musicVoice, TRACKS, type Voice } from './music';
import { ride } from './ride';
import { sections } from './sections';

// Melodies over the music: recorded layers (public/audio/layers, written with its manifest by the recorder) that play locked to a zone's loop and
// come and go with what's happening: a boost, the lab, a door's lock, each part of the boss. A layer is 1, 2 or 4 of its zone's loops long. It
// starts on the tape (lib/music.ts) at the place its loop has got to, takes every change of speed the loop does, and stops and starts with it, so
// it never has to be pulled back into time. With no manifest, or an empty one, nothing here makes a node.

/**
 * How each kind of layer comes and goes. `attack`, `release`: seconds to get about two thirds of the way, up and down. `join`: where it goes in.
 * `voice`, under its loop's own level, so it's handed over, muffled and hushed with it; `beside`, next to the core's loop, muffled with it but
 * not hushed (the ending takes the loop down, and its layer's all there is); `clear`, past the muffling, so a door's stays plain while the loop
 * sinks behind the lock. `held`: it runs, silent, whenever its loop does, to be there the instant it's wanted; the rest start when they're called.
 */
const KINDS = {
  zone: { attack: 0.02, release: 0.02, join: 'voice', held: true },
  boost: { attack: 0.12, release: 0.9, join: 'voice', held: true },
  lab: { attack: 0.9, release: 0.9, join: 'voice', held: false },
  door: { attack: 1.2, release: 0.5, join: 'clear', held: false },
  // (One part of the boss into the next over about a bar of the core's 140.)
  boss: { attack: 0.57, release: 0.57, join: 'beside', held: false },
} as const;
type Kind = keyof typeof KINDS;

/** The green city has no boost of its own: its layer follows the nudge a scroll gives (m/s over cruising, all there at this). */
const NUDGE_FULL = 12;
/** How far off its zone's loops a layer's length may be (frames at 48 kHz: a rounding, not a miscut), and how many frames short a decoded one may be made up. */
const SLACK = 3;
const PAD = 8;
const CORE = ZONES.length - 1;

type Layer = {
  id: string;
  context: string;
  name: string;
  kind: Kind;
  zone: number;
  /** A part of the boss's, as its place in BOSS_PHASES; else -1. */
  phase: number;
  file: string;
  /** As the manifest has it, and as it decoded (0 till it has): the same, at 48 kHz. */
  frames: number;
  decoded: number;
  times: number;
  gain: number;
  node: GainNode;
  buffer: AudioBuffer | null;
  /** Whether it's been made to reach its loop's end (the loop's length isn't known till its zone's piece has played). */
  fitted: boolean;
  loading: boolean;
  failed: boolean;
  source: AudioBufferSourceNode | null;
  /** Its start: which of its loop's runs it's on, the audio clock's time, where in itself it came in (s) and the tape then. */
  run: number;
  startTime: number;
  offset: number;
  from: number;
  /** How far its context is on, 0 to 1; the level last asked of its gain; seconds silent. */
  amount: number;
  level: number;
  quiet: number;
  /** As last measured (lib/music-probe.ts, dev): ms off its loop, which pass it was on, how badly the match fitted; null, not yet. */
  measured: { ms: number; pass: number; miss: number; at: number } | null;
};

const layers: Layer[] = [];
let asked = false;

const warnings: string[] = [];
const dev = process.env.NODE_ENV === 'development';

/** Which manifest: the recorder's, or in dev with `?layers=test` the test set (art/audio/layers_test.py). */
function manifestUrl() {
  const test = dev && new URLSearchParams(window.location.search).get('layers') === 'test';
  return test ? '/audio/layers/test/manifest.json' : '/audio/layers/manifest.json';
}

/** What a context is: `chrome`, `chrome:boost`, `core:lab`, `door`, `boss:two`. */
function readContext(context: string): { kind: Kind; zone: number; phase: number } | null {
  if (context === 'door') return { kind: 'door', zone: CORE, phase: -1 };
  const [head, tail] = context.split(':');
  if (head === 'boss') {
    const phase = BOSS_PHASES.indexOf(tail as BossPhase);
    return phase < 0 ? null : { kind: 'boss', zone: CORE, phase };
  }
  const zone = ZONES.findIndex((z) => z.id === head);
  if (zone < 0) return null;
  if (tail === undefined) return { kind: 'zone', zone, phase: -1 };
  if (tail === 'boost') return { kind: 'boost', zone, phase: -1 };
  return tail === 'lab' && zone === CORE ? { kind: 'lab', zone, phase: -1 } : null;
}

/** Fetched once, with the first frame after the press. Missing, empty or not what's expected: no layers. */
async function readManifest(ctx: AudioContext) {
  const joins = musicJoins();
  if (!joins) return;
  try {
    const response = await fetch(manifestUrl());
    if (!response.ok) throw new Error(`${response.status}`);
    const manifest: unknown = await response.json();
    const { layers: list, sampleRate } = manifest as { layers?: unknown; sampleRate?: unknown };
    if (!Array.isArray(list)) throw new Error('no list of layers');
    const rate = typeof sampleRate === 'number' && sampleRate > 0 ? sampleRate : 48000;
    for (const entry of list as Record<string, unknown>[]) {
      const { id, context, file, frames, times = 1, gain = 1, name = '' } = entry ?? {};
      if (typeof id !== 'string' || typeof context !== 'string' || typeof file !== 'string' || typeof frames !== 'number' || typeof times !== 'number') {
        warnings.push(`${String(id)}: not an entry`);
        continue;
      }
      const what = readContext(context);
      if (!what) {
        warnings.push(`${id}: no such context as ${context}`);
        continue;
      }
      const loops = TRACKS[what.zone].seconds * times;
      if (![1, 2, 4].includes(times) || Math.abs(frames / rate - loops) > SLACK / 48000) {
        warnings.push(`${id}: ${frames} frames isn't ${times} of ${ZONES[what.zone].id}'s loop (${(loops * rate).toFixed(2)})`);
        continue;
      }
      const node = ctx.createGain();
      node.gain.value = 0;
      const { join } = KINDS[what.kind];
      node.connect(join === 'clear' ? joins.master : join === 'beside' ? joins.coreTone : (musicVoice(what.zone) as Voice).gain);
      layers.push({
        id,
        context,
        name: typeof name === 'string' ? name : '',
        ...what,
        file,
        frames,
        decoded: 0,
        times,
        gain: typeof gain === 'number' ? gain : 1,
        node,
        buffer: null,
        fitted: false,
        loading: false,
        failed: false,
        source: null,
        run: 0,
        startTime: 0,
        offset: 0,
        from: 0,
        amount: 0,
        level: 0,
        quiet: 0,
        measured: null,
      });
    }
  } catch (error) {
    warnings.push(`manifest: ${error instanceof Error ? error.message : error}`);
  }
  if (dev && warnings.length) console.warn(`Music layers left out (${manifestUrl()}):\n${warnings.join('\n')}`);
  // (Dev: the list on the music's handle, and with layers to list, the probe that measures them.)
  if (dev && layers.length) void import('./music-probe').then((probe) => probe.watchLayers(ctx, layers));
  else if (dev) Object.assign((window as unknown as { __music?: object }).__music ?? {}, { layers: [] });
}

async function decode(ctx: AudioContext, url: string) {
  const response = await fetch(url);
  if (!response.ok) throw new Error(`${url}: ${response.status}`);
  return ctx.decodeAudioData(await response.arrayBuffer());
}

/** Fetched and decoded when its zone's piece is (a part of the boss's, as it nears), Opus first as the pieces are. */
function load(ctx: AudioContext, layer: Layer) {
  layer.loading = true;
  decode(ctx, `/audio/${layer.file}.ogg`)
    .catch(() => decode(ctx, `/audio/${layer.file}.m4a`))
    .then((buffer) => {
      layer.buffer = buffer;
      layer.decoded = buffer.length;
      layer.fitted = false;
      // (Made to fit here, between frames, if its loop's length is known yet; else as it first starts.)
      const loop = musicVoice(layer.zone)?.buffer;
      if (loop) fit(ctx, layer, layer.times * Math.min(TRACKS[layer.zone].seconds, loop.duration));
    })
    .catch(() => {
      // (Without it, then. Not asked for again.)
      layer.failed = true;
      if (dev) console.warn(`Music layer ${layer.id}: ${layer.file} wouldn't load`);
    })
    .finally(() => {
      layer.loading = false;
    });
}

/**
 * A layer goes round at exactly so many of its loop's lengths, which is rarely a whole number of frames, and a source can't go round past its
 * buffer's end (it would go round early, and creep ahead). One that stops a frame or so short is given its own first frames again on the end.
 */
function fit(ctx: AudioContext, layer: Layer, span: number) {
  const buffer = layer.buffer as AudioBuffer;
  layer.fitted = true;
  const needed = Math.ceil(span * buffer.sampleRate) + 1;
  const short = needed - buffer.length;
  if (short <= 0) return true;
  if (short > PAD) {
    layer.buffer = null;
    layer.failed = true;
    if (dev) console.warn(`Music layer ${layer.id}: ${short} frames short of ${layer.times} of its loop`);
    return false;
  }
  const longer = ctx.createBuffer(buffer.numberOfChannels, needed, buffer.sampleRate);
  for (let c = 0; c < buffer.numberOfChannels; c++) {
    const data = buffer.getChannelData(c);
    longer.copyToChannel(data, c);
    longer.copyToChannel(data.subarray(0, short), c, buffer.length);
  }
  layer.buffer = longer;
  return true;
}

/** In on the tape where its loop is: bar one on bar one, and of a layer of several loops, the pass the loop's count comes to. Up from silence. */
function start(ctx: AudioContext, layer: Layer, voice: Voice) {
  const span = layer.times * voice.loop;
  if (!layer.fitted && !fit(ctx, layer, span)) return;
  const source = ctx.createBufferSource();
  source.buffer = layer.buffer;
  source.loop = true;
  source.loopStart = 0;
  source.loopEnd = span;
  source.connect(layer.node);
  const frame = musicTape.start(ctx);
  const tape = musicTape.at(ctx, frame);
  musicTape.join(source.playbackRate);
  layer.startTime = frame / ctx.sampleRate;
  layer.offset = (tape - voice.from) % span;
  layer.from = tape;
  layer.run = voice.run;
  // (Chrome starts a source at full speed on a whole frame of its buffer: joining a loop that isn't a whole number of frames long, the core's,
  // it can land up to half a frame, 10 µs, out. Once, and it stays there.)
  source.start(layer.startTime, layer.offset);
  layer.node.gain.cancelScheduledValues(0);
  layer.node.gain.setValueAtTime(0, layer.startTime);
  layer.level = 0;
  layer.quiet = 0;
  layer.source = source;
}

function stop(layer: Layer) {
  if (!layer.source) return;
  musicTape.leave(layer.source.playbackRate);
  layer.source.stop();
  layer.source.disconnect();
  layer.source = null;
  layer.measured = null;
}

/** The part of the boss that's on, as its place in BOSS_PHASES: -1 with it about to begin (pulled up in the core's plaza, or through the chamber's mouth), -9 far off. */
function bossAt() {
  if (boss.phase) return BOSS_PHASES.indexOf(boss.phase);
  return boss.asked || (ride.zone === CORE && (ride.transition.arrived || doorState[DOORS.length - 1].opened)) ? -1 : -9;
}

/** Each frame, after the music's own (lib/music.ts updateMusic): what's loaded, what's running, how loud. */
export function updateLayers(dt: number) {
  const ctx = musicContext();
  if (!ctx) return;
  if (!asked) {
    asked = true;
    void readManifest(ctx);
  }
  if (!layers.length) return;
  const now = ctx.currentTime;
  const drive = ride.drive;
  const fight = bossAt();
  // The lab: from the gate's door to the lab's own, where the stairwell begins.
  const u = ride.zone === CORE && ride.transition.placed ? drive.s - ride.transition.at : -1;
  const labEnd = Math.min(DOORS[1].at ?? Number.POSITIVE_INFINITY, sections.spliced ? sections.stair.from : Number.POSITIVE_INFINITY);
  const inLab = !boss.phase && u >= (DOORS[0].at ?? 0) && u < labEnd;
  // A door's lock, on the road or opened to look at (`?door=`); not the boss's use of the same game.
  const atDoor = memory.open && (doors.current !== null || memory.options.review === 'doors');

  for (let i = 0; i < layers.length; i++) {
    const layer = layers[i];
    const voice = musicVoice(layer.zone);
    if (!voice) continue;
    const kind = KINDS[layer.kind];
    let amount = 1;
    if (layer.kind === 'boost')
      amount =
        layer.zone === 0
          ? Math.min(1, drive.boost / NUDGE_FULL)
          : layer.zone === 1
            ? drive.surge
            : layer.zone === 2
              ? drive.pump
              : layer.zone === 3
                ? drive.fire
                : ride.ghost.amount;
    else if (layer.kind === 'lab') amount = inLab ? 1 : 0;
    else if (layer.kind === 'door') amount = atDoor ? 1 : 0;
    else if (layer.kind === 'boss') amount = layer.phase === fight ? 1 : 0;
    layer.amount = amount;

    // Loaded with its zone's piece, a part of the boss's from the part before; let go once that's behind (a zone left, a part done, the lab and the doors by the boss).
    const near = layer.kind === 'boss' ? layer.phase >= fight && layer.phase <= fight + 1 : layer.zone >= ride.zone - 1 && (kind.held || fight < 0);
    if (near && !layer.buffer && !layer.loading && !layer.failed && (voice.buffer || voice.loading)) load(ctx, layer);
    if (!near && layer.buffer && !layer.source) layer.buffer = null;

    // Its loop stopped, or begun again from the top: so is it.
    if (layer.source && (!voice.source || voice.run !== layer.run)) stop(layer);
    // Its gain is against the master alone, as the recorder played it back (art/audio/booth): under its loop's gain, the loop's own level is taken back out.
    const level = amount * layer.gain * (kind.join === 'voice' ? 1 / TRACKS[layer.zone].level : musicShare(layer.zone));
    if (!layer.source && voice.source && layer.buffer && (kind.held || level > 0.001)) start(ctx, layer, voice);
    if (!layer.source) continue;
    if (Math.abs(level - layer.level) > 0.001 || (level === 0 && layer.level !== 0)) {
      layer.node.gain.setTargetAtTime(level, Math.max(now, layer.startTime), level > layer.level ? kind.attack : kind.release);
      layer.level = level;
    }
    if (level > 0.001) layer.quiet = 0;
    else if (!kind.held) {
      layer.quiet += dt;
      if (layer.quiet > 1 + kind.release * 6) stop(layer);
    }
  }
}

export type { Layer };
