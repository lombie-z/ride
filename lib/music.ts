import { lesson } from '@/components/ghost-pointer';
import { course } from './course';
import { smoothstep } from './journey';
import { memory } from './memory';
import { portal } from './portal';
import { rhythm } from './rhythm';
import { ride } from './ride';
import { trace } from './trace';

// The music: each zone's piece (art/audio/hydrasynth, public/audio) looping on the Web Audio clock, handed from one to the next
// over the same stretch of road as the sky and light (components/three/ride.tsx ride.transition.t), so a boost makes the
// change quicker. It starts with the press that gets on the bike, since browsers won't start sound without one.

/** Each piece: its exact loop length (a file's own length isn't to be trusted for looping), and its level against the others. */
export const TRACKS = [
  { name: 'green', seconds: 24, level: 1.2 },
  { name: 'chrome', seconds: (32 * 60) / 95, level: 1 },
  { name: 'hive', seconds: (32 * 60) / 110, level: 0.82 },
  { name: 'desert', seconds: (28 * 60) / 125, level: 0.88 },
  { name: 'core', seconds: (32 * 60) / 140, level: 0.88 },
];
const MASTER = 0.8;
const MUTE_KEY = 'ride-muted';
/**
 * The tape's speed (slow-time drags every piece together): how long it takes to follow (s, about two thirds of the way), how far ahead of now a
 * change or a start is put on the audio clock so it's there on time (s), and how long each straight stretch of a change is, in the clock's blocks.
 */
const TAPE = { ease: 0.25, ahead: 0.05, step: 8, settled: 1e-4 };
/** The audio clock's block (frames): a source's speed is read once at the start of each. */
const BLOCK = 128;

/** `run` counts its starts; `from` is the tape at its last one, `loop` the length it goes round at (s): where it is, is the tape since, over that. */
export type Voice = {
  buffer: AudioBuffer | null;
  loading: boolean;
  source: AudioBufferSourceNode | null;
  gain: GainNode;
  quiet: number;
  run: number;
  from: number;
  loop: number;
};

let context: AudioContext | null = null;
let master: GainNode;
let tone: BiquadFilterNode;
let coreTone: BiquadFilterNode;
let voices: Voice[] = [];
let joins: { master: GainNode; tone: BiquadFilterNode; coreTone: BiquadFilterNode };

function readMuted() {
  try {
    return localStorage.getItem(MUTE_KEY) === '1';
  } catch {
    return false;
  }
}

/** Sound on or off: remembered for the visitor. */
export const music = {
  muted: typeof window === 'undefined' ? false : readMuted(),
  /** How far the zone's piece has been taken down, 0 to 1, leaving the sounds that join it: the boss's ending. */
  hush: 0,
};

export function toggleMuted() {
  music.muted = !music.muted;
  try {
    localStorage.setItem(MUTE_KEY, music.muted ? '1' : '0');
  } catch {
    // (Not remembered, then: private windows and the like.)
  }
}

async function decode(ctx: AudioContext, url: string) {
  const response = await fetch(url);
  if (!response.ok) throw new Error(`${url}: ${response.status}`);
  return ctx.decodeAudioData(await response.arrayBuffer());
}

/** Fetched and decoded when wanted, Opus first (it decodes to exact frames), AAC if the browser can't. */
function load(k: number) {
  const voice = voices[k];
  if (!context || !voice || voice.buffer || voice.loading) return;
  voice.loading = true;
  const ctx = context;
  const { name } = TRACKS[k];
  decode(ctx, `/audio/${name}.ogg`)
    .catch(() => decode(ctx, `/audio/${name}.m4a`))
    .then((buffer) => {
      voice.buffer = buffer;
    })
    .catch(() => {
      // (No music for this zone, then: the ride goes on without it.)
    });
}

/** The context, once the press has made one, and where other sounds join the music: ahead of its muffling and the mute (lib/section-audio.ts). */
export const musicContext = () => context;
export const musicInput = () => (context ? tone : null);

// The tape. Every piece plays at one speed, and how much tape has gone by is kept, so anything can ask where in its loop a piece is, or come in
// on it part way through (lib/music-layers.ts). The speed only changes along straight lines between points on the clock's blocks, a little ahead
// of now and the same for every source: no two can drift apart, and what's gone by is known to the frame, through slow-time and a hidden tab
// (the clock stops with the context).
const POINTS = 32;
const tape = {
  /** The last point: its frame on the audio clock, the speed from there on, the seconds of tape gone by at it. */
  frame: 0,
  speed: 1,
  gone: 0,
  /** The last few points (now is behind the last), newest at `head`. */
  frames: new Float64Array(POINTS),
  speeds: new Float64Array(POINTS).fill(1),
  gones: new Float64Array(POINTS),
  head: 0,
  count: 1,
  /** Every running source's speed. */
  rates: [] as AudioParam[],
};

/** A new point: the speed gets there in a straight line from the last (or holds, if it's the same). */
function mark(ctx: AudioContext, frame: number, speed: number) {
  const blocks = (frame - tape.frame) / BLOCK;
  // (Read once a block, at its start: under the line it's a staircase.)
  tape.gone += (BLOCK / ctx.sampleRate) * (blocks * tape.speed + ((speed - tape.speed) * (blocks - 1)) / 2);
  tape.frame = frame;
  tape.speed = speed;
  tape.head = (tape.head + 1) % POINTS;
  tape.count = Math.min(POINTS, tape.count + 1);
  tape.frames[tape.head] = frame;
  tape.speeds[tape.head] = speed;
  tape.gones[tape.head] = tape.gone;
}

/** The soonest block anything new can be on time for. */
const soon = (ctx: AudioContext) => (Math.round((ctx.currentTime * ctx.sampleRate) / BLOCK) + Math.ceil((TAPE.ahead * ctx.sampleRate) / BLOCK)) * BLOCK;

/** Follows the speed asked for, one straight stretch further each frame while it's changing. Steady, nothing's sent at all. */
function dragTape(ctx: AudioContext, speed: number) {
  const to = Math.fround(speed);
  if (tape.speed === to || ctx.state !== 'running') return;
  const first = soon(ctx);
  const from = Math.max(tape.frame, first);
  if (from > tape.frame) mark(ctx, from, tape.speed);
  const end = Math.max(from + BLOCK, first + TAPE.step * BLOCK);
  const eased = to + (tape.speed - to) * Math.exp(-(end - from) / ctx.sampleRate / TAPE.ease);
  const next = Math.abs(eased - to) < TAPE.settled ? to : Math.fround(eased);
  // (Each stretch says where it starts as well as where it ends: one put in after a stall would else reach back across the gap.)
  // Seen once: a loop a fifth of a frame (4 µs) ahead of its layers after a slow-time, as if one source had sat out a block of the change. It
  // didn't come back in ten slow-times in a row (art/qc/layers.py --run slows), so it's left; one ConstantSourceNode into every rate would end it.
  for (let i = 0; i < tape.rates.length; i++) {
    tape.rates[i].setValueAtTime(tape.speed, from / ctx.sampleRate);
    tape.rates[i].linearRampToValueAtTime(next, end / ctx.sampleRate);
  }
  mark(ctx, end, next);
}

/** How much tape has gone by at a frame of the audio clock (s). */
function tapeAt(ctx: AudioContext, frame: number) {
  for (let n = 0; n < tape.count; n++) {
    const i = (tape.head - n + POINTS) % POINTS;
    const into = frame - tape.frames[i];
    // (After the last point, or before the first kept: its speed held.)
    if (into < 0 && n < tape.count - 1) continue;
    if (n === 0 || into < 0) return tape.gones[i] + (into / ctx.sampleRate) * tape.speeds[i];
    const j = (i + 1) % POINTS;
    const slope = ((tape.speeds[j] - tape.speeds[i]) * BLOCK) / (tape.frames[j] - tape.frames[i]);
    const whole = Math.floor(into / BLOCK);
    const blocks = whole * tape.speeds[i] + (slope * whole * (whole - 1)) / 2;
    return tape.gones[i] + (BLOCK * blocks + (into - whole * BLOCK) * (tape.speeds[i] + slope * whole)) / ctx.sampleRate;
  }
  return tape.gone;
}

/**
 * For what plays along with the pieces (lib/music-layers.ts). `start`: the frame a source can come in on, with the tape held up to it, and its
 * speed there. `join`, `leave`: a running source's speed, to be kept with the rest.
 */
export const musicTape = {
  start(ctx: AudioContext) {
    const frame = Math.max(tape.frame, soon(ctx));
    if (frame > tape.frame) mark(ctx, frame, tape.speed);
    return frame;
  },
  at: tapeAt,
  speed: () => tape.speed,
  join(rate: AudioParam) {
    if (tape.speed !== 1) rate.value = tape.speed;
    tape.rates.push(rate);
  },
  leave(rate: AudioParam) {
    const i = tape.rates.indexOf(rate);
    if (i < 0) return;
    tape.rates[i] = tape.rates[tape.rates.length - 1];
    tape.rates.pop();
  },
};

/** A zone's piece as it's playing, and where it and the pieces beside it go; how much of it is up now (its share of the handover, before its level). */
export const musicVoice = (k: number): Voice | undefined => voices[k];
export const musicJoins = () => (context ? joins : null);
export const musicShare = (k: number) => wanted[k];

/** Where zone `k`'s piece is in its loop (s) at a time on the audio clock, now unless told; -1 while it isn't playing. */
export function loopAt(k: number, time?: number) {
  const voice = voices[k];
  if (!context || !voice?.source) return -1;
  const gone = tapeAt(context, (time ?? context.currentTime) * context.sampleRate) - voice.from;
  return gone < 0 ? 0 : gone % voice.loop;
}

/** Called from the press that gets on the bike. */
export function startMusic() {
  if (context) {
    context.resume().catch(() => {});
    return;
  }
  const Context = window.AudioContext ?? (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
  if (!Context) return;
  context = new Context();
  master = context.createGain();
  master.gain.value = 0;
  tone = context.createBiquadFilter();
  tone.type = 'lowpass';
  tone.frequency.value = 20000;
  tone.connect(master);
  master.connect(context.destination);
  // The core's own, for its muffled gate, opening at its first door.
  coreTone = context.createBiquadFilter();
  coreTone.type = 'lowpass';
  coreTone.frequency.value = 20000;
  coreTone.connect(tone);
  joins = { master, tone, coreTone };
  const ctx = context;
  voices = TRACKS.map((_, k) => {
    const gain = ctx.createGain();
    gain.gain.value = 0;
    gain.connect(k === 4 ? coreTone : tone);
    return { buffer: null, loading: false, source: null, gain, quiet: 0, run: 0, from: 0, loop: TRACKS[k].seconds };
  });
  load(0);
  load(1);
  context.resume().catch(() => {});
  document.addEventListener('visibilitychange', () => {
    if (document.hidden) ctx.suspend().catch(() => {});
    else ctx.resume().catch(() => {});
  });
  // The output going away (headphones pulled, an interface taken by something else) can leave the context stopped with the tab in view: the next press starts it again.
  const wake = () => {
    if (ctx.state !== 'running' && !document.hidden) ctx.resume().catch(() => {});
  };
  window.addEventListener('pointerdown', wake, { capture: true, passive: true });
  window.addEventListener('keydown', wake, { capture: true });
  if (process.env.NODE_ENV === 'development') (window as unknown as { __music?: unknown }).__music = { context, master, voices, music, tape, loopAt };
}

function play(k: number, voice: Voice) {
  if (!context || !voice.buffer || voice.source) return;
  const source = context.createBufferSource();
  source.buffer = voice.buffer;
  source.loop = true;
  source.loopStart = 0;
  source.loopEnd = Math.min(TRACKS[k].seconds, voice.buffer.duration);
  source.connect(voice.gain);
  // On a block a moment ahead, not whenever it's got to: where it started is then known, and so where it is from then on.
  const frame = musicTape.start(context);
  musicTape.join(source.playbackRate);
  source.start(frame / context.sampleRate);
  voice.source = source;
  voice.run += 1;
  voice.from = tape.gone;
  voice.loop = source.loopEnd;
}

const wanted = TRACKS.map(() => 0);

/** Each frame: who's playing how loud, from where the ride is. */
export function updateMusic(dt: number) {
  if (!context || !voices.length) return;
  const now = context.currentTime;
  const tr = ride.transition;
  const k = ride.zone;
  wanted.fill(0);
  if (tr.placed) {
    // An equal-power handover, over the same road as the sky's.
    wanted[k - 1] = Math.cos((tr.t * Math.PI) / 2);
    wanted[k] = Math.sin((tr.t * Math.PI) / 2);
    load(k);
  } else wanted[k - 1] = 1;
  // Ahead of time, so the next is ready before it's needed.
  if (tr.arrived && k + 1 < TRACKS.length) load(k + 1);

  // The core keeps back through its gate, muffled, as if through the walls, and opens as the ride goes through its first door (lib/doors.ts).
  const leg = course.legs[4];
  const open = k === 4 && tr.placed ? smoothstep(128, 168, ride.drive.s - leg.at) : 1;
  coreTone.frequency.setTargetAtTime(420 * 48 ** open, now, 0.2);

  for (let i = 0; i < voices.length; i++) {
    const voice = voices[i];
    const level = wanted[i] * TRACKS[i].level * (i === 4 ? 0.6 + 0.4 * open : 1) * (1 - music.hush);
    voice.gain.gain.setTargetAtTime(level, now, 0.2);
    if (wanted[i] > 0.001) {
      voice.quiet = 0;
      if (!voice.buffer) load(i);
      play(i, voice);
    } else if (voice.source) {
      voice.quiet += dt;
      // Stopped once it's been silent a while: it comes in from the top when it's next wanted.
      if (voice.quiet > 3) {
        musicTape.leave(voice.source.playbackRate);
        voice.source.stop();
        voice.source.disconnect();
        voice.source = null;
      }
    }
  }

  // Time slowed to teach a boost, the music slows and sinks with it, like a tape dragging. As data, in the core's boost, it's far away.
  const slow = Math.min(rhythm.slow, trace.slow, lesson.slow);
  dragTape(context, 0.4 + 0.6 * slow);
  // (And falling through one of the hive's holes, lib/portal.ts; and a little, stopped at a door's memory lock, so its notes carry.)
  const ghost = Math.max(ride.ghost.amount, portal.muffle, memory.haze * 0.8);
  const cutoff = Math.min(800 * 25 ** slow, 1100 * 18 ** (1 - ghost));
  tone.frequency.setTargetAtTime(cutoff, now, 0.08);
  const up = ride.mounted && !music.muted ? MASTER * (1 - 0.3 * ghost) : 0;
  master.gain.setTargetAtTime(up, now, ride.mounted ? 0.5 : 0.35);
}
