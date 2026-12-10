#!/usr/bin/env python3
"""The booth: play a melody over one of Ride's loops and record it as a layer for the game.

    <venv python> art/audio/booth/booth.py [--port 3020] [--input Scarlett --pick 7,8] [--output NAME]
    <venv python> art/audio/booth/booth.py --list             # the audio devices; opens nothing
    <venv python> art/audio/booth/booth.py --selfcheck        # no hardware: a virtual run through the same code
    <venv python> art/audio/booth/booth.py --rigcheck DIR     # 5 s from the input into DIR, one bar of quiet click out
    <venv python> art/audio/booth/booth.py --virtual          # the page with no hardware, a synthetic player on the input

Then open http://localhost:3020. The audio runs here, not in the browser: one duplex stream, so the loop going out and the
take coming in are counted by the same callback. Nothing is sent over MIDI, and the input is never played back out (the
interface does the monitoring). See README.md beside this file for where things go and how a take is lined up.
"""
import argparse
import json
import math
import os
import queue
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import numpy as np
import soundfile as sf

BOOTH = Path(__file__).resolve().parent
ROOT = BOOTH.parents[2]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / ".claude/skills/sound-design/scripts"))
import audio_tools as A  # noqa: E402

RATE = 48000
BARS = 8
TIMES = (1, 2, 4)
# lib/music.ts: MASTER, and each zone's level below. The loop is auditioned at the level the game plays it, so a gain
# set here by ear means the same there.
MASTER = 0.8
# The first second or two of a Core Audio stream can lose frames (the sound-design skill's gotchas): nothing counts before this.
PREROLL = 2 * RATE
FADE = 480
XFADE = 0.012
NUDGE_LIMIT_MS = 250.0
# What counts as the take still sounding, past its end or before its start: within 60 dB of its peak, and over about
# -90 dBFS, under which it's the input's own noise whatever the peak.
RING_BELOW_PEAK_DB = -60.0
RING_FLOOR = 3.2e-5
CLIP = 0.999

# beats and bpm as lib/music.ts TRACKS writes each loop's seconds (the selfcheck compares them); pulses is what the click
# and the beat display count in a bar, and accents the pulses after the first that get a middle click: the desert's 7/8 is 4 + 3.
ZONES = {
    "green": {"bpm": 80, "beats": 32, "pulses": 4, "accents": (), "metre": "4/4", "key": "E PHRYGIAN", "notes": "E F G A B C D", "level": 1.2},
    "chrome": {"bpm": 95, "beats": 32, "pulses": 4, "accents": (), "metre": "4/4", "key": "G LYDIAN", "notes": "G A B C# D E F#", "level": 1.0},
    "hive": {"bpm": 110, "beats": 32, "pulses": 4, "accents": (), "metre": "4/4", "key": "Db PHRYGIAN DOMINANT, JUST", "notes": "Db D F Gb Ab A B", "level": 0.82},
    "desert": {"bpm": 125, "beats": 28, "pulses": 7, "accents": (4,), "metre": "7/8", "key": "Bb WHOLE TONE", "notes": "Bb C D E F# G#", "level": 0.88},
    "core": {"bpm": 140, "beats": 32, "pulses": 4, "accents": (), "metre": "4/4", "key": "E LOCRIAN > PHRYGIAN", "notes": "E F G A Bb/B C D", "level": 0.88},
}
# The ids the game is built against. Each plays over its zone's loop.
CONTEXTS = [
    ("green", "green"), ("green:boost", "green"),
    ("chrome", "chrome"), ("chrome:boost", "chrome"),
    ("hive", "hive"), ("hive:boost", "hive"),
    ("desert", "desert"), ("desert:boost", "desert"),
    ("core", "core"), ("core:boost", "core"), ("core:lab", "core"), ("door", "core"),
    ("boss:run", "core"), ("boss:armoury", "core"), ("boss:one", "core"), ("boss:two", "core"),
    ("boss:collapse", "core"), ("boss:three", "core"), ("boss:ending", "core"),
]
ZONE_OF = dict(CONTEXTS)


def loop_seconds(zone):
    z = ZONES[zone]
    return z["beats"] * 60 / z["bpm"]


# Rounded once per zone and length, and the same count used everywhere after.
FRAMES = {zone: {times: round(times * loop_seconds(zone) * RATE) for times in TIMES} for zone in ZONES}


def pulse_frames(zone):
    """A pulse in frames, as a float: a bar isn't a whole number of frames at 95, 110 or 140."""
    return loop_seconds(zone) * RATE / (BARS * ZONES[zone]["pulses"])


def dir_name(context):
    return context.replace(":", "-")


def db(value):
    return None if value <= 0 else round(20 * math.log10(value), 2)


class Paths:
    """Everything from the repo this script lives in, never from where it's run. The selfcheck points `data` at a temp folder."""

    def __init__(self, data=ROOT, cache=BOOTH / ".cache", config=BOOTH / "config.json"):
        data = Path(data)
        self.loops = ROOT / "public/audio"
        self.melodies = data / "art/audio/melodies"
        self.layers = data / "public/audio/layers"
        self.cache = Path(cache)
        self.config = Path(config)


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(value, indent=2) + "\n")
    os.replace(tmp, path)


def decode_loop(paths, zone):
    """The zone's loop as float frames, exactly FRAMES[zone][1] of them. Decoded once into the cache; again if the file changes."""
    src = paths.loops / f"{zone}.ogg"
    if not src.exists():
        raise RuntimeError(f"no loop at {src}")
    out = paths.cache / "loops" / f"{zone}.wav"
    stamp = out.with_suffix(".json")
    want = {"size": src.stat().st_size, "mtime": src.stat().st_mtime}
    if not (out.exists() and stamp.exists() and json.loads(stamp.read_text()) == want):
        out.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-ar", str(RATE), "-ac", "2", "-c:a", "pcm_f32le", str(out)], check=True)
        stamp.write_text(json.dumps(want))
    x, rate = sf.read(out, dtype="float32", always_2d=True)
    if rate != RATE:
        raise RuntimeError(f"{out} is at {rate} Hz")
    n = FRAMES[zone][1]
    decoded = x.shape[0]
    # From the end either way: the starts line up in every codec the skill tested, only the ends differ.
    if decoded > n:
        x = x[:n]
    elif decoded < n:
        x = np.concatenate([x, np.zeros((n - decoded, 2), np.float32)])
    return np.ascontiguousarray(x), decoded


def make_clicks(peak_db):
    """The three clicks: the bar, a middle accent, a pulse."""
    t = np.arange(int(0.02 * RATE)) / RATE
    shape = np.exp(-t / 0.004)
    peak = 10 ** (peak_db / 20)
    return [
        (peak * shape * np.sin(2 * np.pi * 1760 * t)).astype(np.float32),
        (peak * 0.7 * shape * np.sin(2 * np.pi * 1320 * t)).astype(np.float32),
        (peak * 0.5 * shape * np.sin(2 * np.pi * 880 * t)).astype(np.float32),
    ]


class RecordJob:
    """One take on the stream's frame count: a bar of click, the loop for the take's length and one pass more, the input kept throughout.

    start      the count-in's first frame
    p0         where the loop's frame 0 is written out
    play_end   where the loop stops
    end        where recording stops: a margin past play_end, so the latency and a nudge can still be taken from it
    """

    def __init__(self, at, zone, context, times, loop, clicks, click_through, margin, channels, take_frames=None, extra=None):
        z = ZONES[zone]
        self.zone, self.context, self.times = zone, context, times
        self.loop = loop
        self.level = z["level"] * MASTER
        self.clicks = clicks
        self.click_through = click_through
        self.pulse = pulse_frames(zone)
        self.pulses = z["pulses"]
        self.accents = z["accents"]
        self.take_frames = FRAMES[zone][times] if take_frames is None else take_frames
        self.extra = FRAMES[zone][1] if extra is None else extra
        self.count_in = round(self.pulse * self.pulses)
        self.start = at
        self.p0 = at + self.count_in
        self.play_end = self.p0 + self.take_frames + self.extra
        self.end = self.play_end + margin
        self.raw = np.zeros((self.end - self.start, channels), np.float32)
        self.adc_first = None
        self.adc_last = None
        self.status = 0
        self.stopped = False

    def stop(self, frame):
        """Fades the loop out from `frame` and ends the recording there."""
        self.stopped = True
        self.play_end = min(self.play_end, frame + FADE)
        self.end = min(self.end, frame + FADE)

    def phase(self, frame):
        if frame < self.p0:
            return "count"
        return "rec" if frame < self.p0 + self.take_frames else "tail"

    def render(self, f0, n, x, out, adc, flagged):
        a, b = f0, f0 + n
        ra, rb = max(a, self.start), min(b, self.end)
        if rb > ra:
            self.raw[ra - self.start : rb - self.start] = x[ra - a : rb - a]
            if self.adc_first is None:
                self.adc_first = (adc, a)
            self.adc_last = (adc, a)
            self.status += int(flagged)
        self._click(a, b, out)
        pa, pb = max(a, self.p0), min(b, self.play_end)
        if self.loop is not None and pb > pa:
            at = np.arange(pa, pb)
            piece = self.loop[(at - self.p0) % len(self.loop)] * self.level
            piece *= np.clip((self.play_end - at) / FADE, 0, 1)[:, None]
            out[pa - a : pb - a] += piece
        return b >= self.end

    def _click(self, a, b, out):
        longest = len(self.clicks[0])
        k = math.floor((a - longest - self.p0) / self.pulse)
        while True:
            at = self.p0 + round(k * self.pulse)
            if at >= b or at >= self.play_end:
                return
            if -self.pulses <= k < 0 or (k >= 0 and self.click_through):
                step = k % self.pulses
                sound = self.clicks[0 if step == 0 else 1 if step in self.accents else 2]
                lo, hi = max(at, a), min(at + len(sound), b)
                if hi > lo:
                    out[lo - a : hi - a] += sound[lo - at : hi - at, None]
            k += 1

    def checks(self):
        """Frames the callback was handed against the time the converter says went by: a dropped block shows as time without frames."""
        if not self.adc_first or self.adc_last[1] == self.adc_first[1]:
            return {"delivered": 0, "expected": 0, "short": True}
        delivered = self.adc_last[1] - self.adc_first[1]
        expected = (self.adc_last[0] - self.adc_first[0]) * RATE
        # Loose enough for two clocks a little apart over minutes, tight enough that one lost block can't hide in it.
        return {"delivered": delivered, "expected": round(expected, 1), "short": abs(expected - delivered) > 32 + delivered * 1e-4}


class PlayJob:
    """The loop with takes over it, each wrapping at its own length, until stopped."""

    def __init__(self, at, zone, context, loop, layers):
        self.zone, self.context = zone, context
        self.loop = loop
        self.level = ZONES[zone]["level"] * MASTER
        self.layers = layers
        self.start = at
        self.stop_at = None

    def stop(self, frame):
        self.stop_at = frame + FADE

    def phase(self, frame):
        return "play"

    def render(self, f0, n, x, out, adc, flagged):
        at = np.arange(f0, f0 + n)
        rel = at - self.start
        piece = self.loop[rel % len(self.loop)] * self.level
        for take, gain in self.layers:
            piece += take[rel % len(take)] * (gain * MASTER)
        piece *= np.clip(rel / FADE, 0, 1)[:, None]
        if self.stop_at is not None:
            piece *= np.clip((self.stop_at - at) / FADE, 0, 1)[:, None]
        out += piece
        return self.stop_at is not None and f0 + n >= self.stop_at


class Engine:
    """The only clock. `process` is the stream's callback, for the real interface and the virtual one alike."""

    def __init__(self, picks):
        self.picks = list(picks)
        self.chans = [c - 1 for c in picks]
        self.finished = queue.SimpleQueue()
        self.filing = False
        self.error = None
        self.reset(0.0, 0.0, True, "", "")

    def reset(self, lat_in, lat_out, same_clock, input_name, output_name):
        """A stream has just opened: frames count from here, so anything placed on the old count is dropped."""
        self.job = self.outgoing = None
        self.frame = 0
        self.lat_in, self.lat_out = lat_in, lat_out
        self.same_clock = same_clock
        self.input_name, self.output_name = input_name, output_name
        self.block = 0
        self.flags = 0
        self.dac_minus_adc = 0.0
        self.meter = np.zeros(len(self.chans), np.float32)
        self.clip = np.zeros(len(self.chans), bool)
        self.zero_frames = 0
        self.last = (0, time.monotonic())

    @property
    def latency_frames(self):
        return round((self.lat_in + self.lat_out) * RATE)

    def process(self, indata, outdata, n, adc, dac, flagged):
        outdata.fill(0)
        try:
            x = indata[:, self.chans]
            peak = np.abs(x).max(axis=0)
            np.maximum(self.meter, peak, out=self.meter)
            self.clip |= peak >= CLIP
            self.zero_frames = self.zero_frames + n if not peak.any() else 0
            self.flags += int(flagged)
            self.block = n
            self.dac_minus_adc = dac - adc
            old = self.outgoing
            if old is not None and old.render(self.frame, n, x, outdata, adc, flagged):
                self.outgoing = None
            job = self.job
            if job is not None and job.render(self.frame, n, x, outdata, adc, flagged):
                self.job = None
                if isinstance(job, RecordJob):
                    self.filing = True
                    self.finished.put(job)
        except Exception as e:  # noqa: BLE001  an audio callback can't raise: say it in the page and go quiet
            self.error = f"audio callback: {e!r}"
            self.job = self.outgoing = None
            outdata.fill(0)
        np.clip(outdata, -1, 1, out=outdata)
        self.frame += n
        self.last = (self.frame, time.monotonic())

    def heard(self):
        """The frame reaching the ear now: what's been written, less the way out, plus the time since the last block."""
        frame, when = self.last
        return frame - self.lat_out * RATE + (time.monotonic() - when) * RATE

    def busy(self):
        return isinstance(self.job, RecordJob) or self.filing

    def _fade_out_audition(self):
        """What's being auditioned fades under whatever starts next, instead of being cut."""
        job = self.job
        if isinstance(job, PlayJob):
            if job.stop_at is None:
                job.stop(self.frame)
            self.outgoing = job
            self.job = None

    def record(self, zone, context, times, loop, clicks, click_through):
        if self.busy():
            raise RuntimeError("busy")
        self._fade_out_audition()
        margin = self.latency_frames + round((NUDGE_LIMIT_MS / 1000 + XFADE) * RATE) + RATE // 4
        at = max(self.frame + RATE // 10, PREROLL)
        job = RecordJob(at, zone, context, times, loop, clicks, click_through, margin, len(self.chans))
        self.clip[:] = False
        self.job = job
        return job

    def play(self, zone, context, loop, layers):
        """Starts, or swaps the takes under a loop that's already going without moving its place."""
        job = self.job
        if self.busy():
            raise RuntimeError("busy")
        if isinstance(job, PlayJob) and job.context == context and job.stop_at is None:
            job.layers = layers
            return job
        self._fade_out_audition()
        self.job = PlayJob(self.frame + RATE // 20, zone, context, loop, layers)
        return self.job

    def stop(self):
        job = self.job
        if job is not None:
            job.stop(self.frame)


def hop_levels(x):
    """RMS in 20 ms hops, and the hop's length."""
    hop = RATE // 50
    hops = x.shape[0] // hop
    return np.sqrt(np.mean(x[: hops * hop].reshape(hops, hop, -1).astype(np.float64) ** 2, axis=(1, 2))), hop


def find_tail(after, quiet):
    """How many frames after the loop point are still the take ringing: up to where it stays under `quiet` for a quarter of a second."""
    level, hop = hop_levels(after)
    hold = 12
    for i in range(len(level) - hold + 1):
        if (level[i : i + hold] < quiet).all():
            return min(after.shape[0], (i + 2) * hop)
    return after.shape[0] if len(level) else 0


def find_lead(before, quiet):
    """How many frames before the loop's start belong to what's sounding at it, an early attack or a pickup: back to where it was quiet."""
    hop = RATE // 50
    level, _ = hop_levels(before[before.shape[0] % hop :])
    loud = 0
    while loud < len(level) and level[len(level) - 1 - loud] >= quiet:
        loud += 1
    return loud * hop


def cut_take(raw, start, zone, times, wrap):
    """The take's frames out of a raw recording, wrapped so it loops. `start` is the raw frame that sat on the loop's frame 0.

    fold   The pass that was played, as one piece of sound laid round the loop. What rang on past the loop point goes back
           over the take's beginning. What was already sounding at its start (a first note struck a little early, a pickup)
           goes under its end, from where it began or a beat back at most, behind a 12 ms fade. So nothing on the downbeat is faded, an early
           attack is kept whole, and the wrap is the recording itself.
    pass2  The pass after it, when the part was played twice: tails are in it already, and audio_tools.make_loop
           crossfades its end into what came before it.
    Returns the frames and what was done.
    """
    z = ZONES[zone]
    n = FRAMES[zone][times]
    f = round(XFADE * RATE)
    if start < f:
        raise RuntimeError("the recording starts too late for this nudge")
    if wrap == "pass2":
        if times != 1:
            raise RuntimeError("pass 2 needs a take one loop long")
        y = A.make_loop(raw, RATE, z["bpm"], z["beats"] * times, (start + n) / RATE, xfade=XFADE)
        if y.shape[0] != n:
            raise RuntimeError(f"make_loop cut {y.shape[0]} frames, wanted {n}")
        return y.astype(np.float32), {"tail_frames": 0, "tail_full": False, "lead_frames": 0}
    if wrap != "fold":
        raise RuntimeError(f"unknown wrap {wrap!r}")
    if start + n > raw.shape[0]:
        raise RuntimeError("the recording stops before the take's end")
    y = raw[start : start + n].astype(np.float32)
    quiet = max(float(np.abs(y).max()) * 10 ** (RING_BELOW_PEAK_DB / 20), RING_FLOOR)

    # No further back than a beat: enough for an early attack or a grace note, without bringing round a whole bar of
    # something left ringing from before the count-in.
    lead = min(find_lead(raw[max(0, start - round(pulse_frames(zone))) : start], quiet), start - f)
    before = raw[start - lead - f : start].astype(np.float32)
    before[:f] *= np.linspace(0, 1, f, endpoint=False, dtype=np.float32)[:, None]
    y[n - lead - f :] += before

    room = min(raw.shape[0] - (start + n), n, FRAMES[zone][1])
    tail = max(find_tail(raw[start + n : start + n + room], quiet), min(f, room))
    if tail:
        ring = raw[start + n : start + n + tail].astype(np.float32)
        out = min(tail, RATE // 4)
        ring[tail - out :] *= np.linspace(1, 0, out, endpoint=False, dtype=np.float32)[:, None]
        y[:tail] += ring
    return y, {"tail_frames": int(tail), "tail_full": bool(room > RATE and tail >= room), "lead_frames": int(lead)}


class Synthetic:
    """A player with perfect time, for the selfcheck and --virtual: what it plays is placed by the loop as it would be heard.

    clicks  left: one sample of 0.5 on every pulse of the take; right: a note struck 0.3 s before the loop point that rings past it
    pad     a tone held through everything, the count-in too
    """

    def __init__(self, kind="clicks"):
        self.kind = kind

    def play(self, rel, job):
        out = np.zeros((len(rel), 2), np.float32)
        if self.kind == "pad":
            out[:] = (0.2 * np.sin(2 * np.pi * 196.3 * rel / RATE))[:, None]
            return out
        k = np.rint(rel / job.pulse)
        on = (np.rint(k * job.pulse) == rel) & (k >= 0) & (k < round(job.take_frames / job.pulse))
        out[on, 0] = 0.5
        t = (rel - (job.take_frames - 0.3 * RATE)) / RATE
        ringing = t >= 0
        out[ringing, 1] = 0.4 * np.exp(-t[ringing] / 0.15) * np.sin(2 * np.pi * 220 * t[ringing])
        return out


class Virtual:
    """Stands in for the interface: hands the engine blocks, and puts the synthetic player on the picked inputs, late by both latencies."""

    def __init__(self, engine, player, block=1024, lat_in=1234, lat_out=2345, speed=None, keep_output=False):
        self.engine, self.player, self.block, self.speed = engine, player, block, speed
        self.lat_in, self.lat_out = lat_in, lat_out
        self.channels = max(engine.chans) + 1
        self.clock = 0.0
        self.drop_at = None
        self.flag_at = None
        self.steps = 0
        self.output = [] if keep_output else None
        self.running = False
        self.name = "virtual"
        self.open()

    def outputs(self):
        return [self.name]

    def open(self, output=None):
        self.engine.reset(self.lat_in / RATE, self.lat_out / RATE, True, self.name, self.name)

    def close(self):
        self.running = False

    def step(self):
        engine, n = self.engine, self.block
        if self.steps == self.drop_at:
            # A block the driver never handed over: time passes, frames don't.
            self.clock += n / RATE
        indata = np.zeros((n, self.channels), np.float32)
        job = engine.job
        if isinstance(job, RecordJob):
            rel = np.arange(engine.frame, engine.frame + n) - (self.lat_in + self.lat_out) - job.p0
            indata[:, engine.chans[:2]] = self.player.play(rel, job)
        outdata = np.empty((n, 2), np.float32)
        adc = self.clock - self.lat_in / RATE
        engine.process(indata, outdata, n, adc, self.clock + self.lat_out / RATE, self.steps == self.flag_at)
        if self.output is not None:
            self.output.append(outdata)
        self.clock += n / RATE
        self.steps += 1

    def run(self, until, limit=20000):
        for _ in range(limit):
            if until():
                return
            self.step()
        raise RuntimeError("the virtual run didn't finish")

    def start(self):
        self.running = True

        def loop():
            began = time.monotonic()
            first = self.steps
            while self.running:
                self.step()
                ahead = (self.steps - first) * self.block / RATE / self.speed - (time.monotonic() - began)
                if ahead > 0:
                    time.sleep(ahead)

        threading.Thread(target=loop, daemon=True).start()


class Interface:
    """The real stream, through PortAudio. One duplex stream, input and output counted by one callback."""

    def __init__(self, engine, needle, latency):
        import sounddevice as sd

        self.sd = sd
        self.engine = engine
        self.latency = latency
        self.stream = None
        devices = sd.query_devices()
        hits = [i for i, d in enumerate(devices) if needle.lower() in d["name"].lower() and d["max_input_channels"] > 0]
        if not hits:
            raise RuntimeError(f"no audio input matching {needle!r}. Inputs: {[d['name'] for d in devices if d['max_input_channels'] > 0]}")
        self.index = hits[0]
        self.device = devices[self.index]
        self.name = self.device["name"]
        # PortAudio lists devices once, when it starts: plugging one in later needs a restart to be seen.
        self.stereo_outputs = [d["name"] for d in devices if d["max_output_channels"] >= 2]
        if self.device["max_input_channels"] <= max(engine.chans):
            raise RuntimeError(f"{self.name} has {self.device['max_input_channels']} inputs; --pick asks for {engine.picks}")

    def outputs(self):
        return self.stereo_outputs

    def default_output(self):
        if self.device["max_output_channels"] >= 2:
            return self.name
        return self.sd.query_devices(self.sd.default.device[1])["name"]

    def open(self, output=None):
        sd = self.sd
        self.close()
        output = output or self.default_output()
        devices = sd.query_devices()
        hits = [i for i, d in enumerate(devices) if output.lower() in d["name"].lower() and d["max_output_channels"] >= 2]
        if not hits:
            raise RuntimeError(f"no stereo output matching {output!r}. Outputs: {self.outputs()}")
        # The interface's own outputs first when the name matches it: its 1-2 share the input's clock.
        out = self.index if self.index in hits else hits[0]
        engine = self.engine

        def callback(indata, outdata, frames, when, status):
            engine.process(indata, outdata, frames, when.inputBufferAdcTime, when.outputBufferDacTime, bool(status))

        stream = sd.Stream(device=(self.index, out), samplerate=RATE, channels=(max(engine.chans) + 1, 2), dtype="float32", latency=self.latency, callback=callback)
        if stream.samplerate != RATE:
            stream.close()
            raise RuntimeError(f"the stream opened at {stream.samplerate} Hz: set the device to 48 kHz in Audio MIDI Setup")
        engine.reset(stream.latency[0], stream.latency[1], out == self.index, self.name, devices[out]["name"])
        stream.start()
        self.stream = stream

    def close(self):
        if self.stream is not None:
            self.stream.stop()
            self.stream.close()
            self.stream = None


class Booth:
    """The takes on disk, and what the page can ask for."""

    def __init__(self, paths, engine, device, click_db=-12.0):
        self.paths, self.engine, self.device = paths, engine, device
        self.config = {"nudge_ms": 0.0, "output": None, "click_through": False}
        if paths.config.exists():
            self.config.update(json.loads(paths.config.read_text()))
        self.clicks = make_clicks(click_db)
        self.loops = {}
        self.buffers = {}
        self.waves = {}
        self.version = 1
        self.message = None
        self.auditioning = None
        self.lock = threading.RLock()
        threading.Thread(target=self._file_takes, daemon=True).start()

    def save_config(self):
        write_json(self.paths.config, self.config)

    def loop(self, zone):
        if zone not in self.loops:
            self.loops[zone] = decode_loop(self.paths, zone)[0]
        return self.loops[zone]

    def folder(self, context):
        return self.paths.melodies / dir_name(context)

    def sidecar(self, context, take):
        return self.folder(context) / f"take-{take:03d}.json"

    def read_take(self, context, take):
        if context not in ZONE_OF:
            raise RuntimeError(f"unknown context {context!r}")
        path = self.sidecar(context, int(take))
        if not path.exists():
            raise RuntimeError(f"no take {take} for {context}")
        return json.loads(path.read_text())

    def takes(self):
        found = []
        for context, _ in CONTEXTS:
            for path in sorted(self.folder(context).glob("take-[0-9][0-9][0-9].json")):
                found.append(json.loads(path.read_text()))
        return found

    def next_take(self, context):
        """One past the highest number ever used, the discarded ones counted too, so a number never comes back."""
        used = [0]
        for folder in (self.folder(context), self.paths.melodies / "discarded" / dir_name(context)):
            for path in folder.glob("take-*"):
                m = re.match(r"take-(\d+)", path.name)
                if m:
                    used.append(int(m.group(1)))
        return max(used) + 1

    def record(self, context, times):
        if context not in ZONE_OF or times not in TIMES:
            raise RuntimeError("unknown context or length")
        zone = ZONE_OF[context]
        self.auditioning = None
        self.message = None
        return self.engine.record(zone, context, times, self.loop(zone), self.clicks, bool(self.config["click_through"]))

    def _file_takes(self):
        while True:
            job = self.engine.finished.get()
            try:
                self.file_take(job)
            except (Exception, SystemExit) as e:  # noqa: BLE001  the raw recording is on disk by now if it could be; say what went wrong
                self.message = f"take not filed: {e}"
                print(self.message, file=sys.stderr)
            finally:
                self.engine.filing = False
                self.version += 1

    def file_take(self, job):
        engine = self.engine
        recorded = job.end - job.start
        # Stopped in the count-in: nothing was played over the loop, so there's nothing to keep.
        if recorded <= job.count_in + engine.latency_frames:
            return None
        with self.lock:
            take = self.next_take(job.context)
            folder = self.folder(job.context)
            folder.mkdir(parents=True, exist_ok=True)
            raw_file = f"take-{take:03d}.raw.wav"
            sf.write(folder / raw_file, job.raw[:recorded], RATE, subtype="PCM_24")
            check = job.checks()
            meta = {
                "take": take, "context": job.context, "zone": job.zone, "times": job.times, "frames": job.take_frames,
                "when": time.strftime("%Y-%m-%dT%H:%M:%S"), "name": "", "gain": 1.0, "kept": False,
                "nudge_ms": float(self.config["nudge_ms"]), "wrap": "fold", "file": f"take-{take:03d}.wav",
                "raw": {
                    "file": raw_file, "frames": int(recorded), "loop_start": job.count_in,
                    "latency_in_s": engine.lat_in, "latency_out_s": engine.lat_out, "latency_frames": engine.latency_frames,
                    "dac_minus_adc_frames": round(engine.dac_minus_adc * RATE, 1),
                    "frames_delivered": check["delivered"], "frames_expected": check["expected"], "frames_short": check["short"],
                    "status_flags": job.status, "block": engine.block, "input": engine.input_name, "picks": engine.picks,
                    "output": engine.output_name, "same_clock": engine.same_clock, "stopped_early": job.stopped,
                },
            }
            try:
                self.cut(meta)
            except (RuntimeError, SystemExit) as e:
                # Stopped before the take's end, most likely: what was played stays as the raw recording, with no take cut from it.
                meta.update({"partial": True, "file": None, "flags": ["partial"], "problem": str(e)})
                write_json(self.sidecar(job.context, take), meta)
            return meta

    def cut(self, meta):
        """Cuts the take from its raw recording with its own latency and nudge, measures it and writes both files."""
        folder = self.folder(meta["context"])
        raw, rate = sf.read(folder / meta["raw"]["file"], dtype="float32", always_2d=True)
        if rate != RATE:
            raise RuntimeError(f"{meta['raw']['file']} is at {rate} Hz")
        # A positive nudge plays the take later against the loop, so it's cut from earlier in the recording.
        start = meta["raw"]["loop_start"] + meta["raw"]["latency_frames"] - round(meta["nudge_ms"] / 1000 * RATE)
        y, how = cut_take(raw, start, meta["zone"], meta["times"], meta["wrap"])
        path = folder / meta["file"]
        tmp = path.with_name(path.name + ".tmp")
        sf.write(tmp, y, RATE, subtype="PCM_24", format="WAV")
        os.replace(tmp, path)
        m = A.measure(str(path))
        seam = A.seam_report(y, RATE)
        used = raw[start : start + (2 if meta["wrap"] == "pass2" else 1) * meta["frames"]]
        flags = []
        if not np.abs(used).max():
            flags.append("silent")
        if np.abs(used).max() >= CLIP or np.abs(y).max() >= CLIP:
            flags.append("clip")
        if meta["raw"]["frames_short"]:
            flags.append("frames")
        if meta["raw"]["status_flags"]:
            flags.append("xrun")
        if how["tail_full"]:
            flags.append("tail")
        if seam["verdict"] != "clean":
            flags.append("seam")
        if not meta["raw"]["same_clock"]:
            flags.append("clock")
        meta.update({
            "cut_start": int(start), "tail_s": round(how["tail_frames"] / RATE, 3), "lead_s": round(how["lead_frames"] / RATE, 3), "peak_db": m["sample_peak_db"],
            "true_peak_db": m["true_peak_db"], "lufs": m["lufs"], "seam_db": seam["jump_vs_p99_9_db"], "flags": flags,
            "cut_when": time.strftime("%Y-%m-%dT%H:%M:%S"),
        })
        write_json(self.sidecar(meta["context"], meta["take"]), meta)
        key = (meta["context"], meta["take"])
        self.buffers.pop(key, None)
        self.waves.pop(key, None)

    def update(self, context, take, changes):
        with self.lock:
            meta = self.read_take(context, take)
            recut = False
            if "name" in changes:
                meta["name"] = str(changes["name"])[:80]
            if "kept" in changes:
                if meta.get("partial"):
                    raise RuntimeError("a partial take can't be kept")
                meta["kept"] = bool(changes["kept"])
            if "gain" in changes:
                meta["gain"] = round(min(4.0, max(0.0, float(changes["gain"]))), 4)
            if "nudge_ms" in changes:
                nudge = round(min(NUDGE_LIMIT_MS, max(-NUDGE_LIMIT_MS, float(changes["nudge_ms"]))), 2)
                recut = recut or nudge != meta["nudge_ms"]
                meta["nudge_ms"] = nudge
            if "wrap" in changes:
                if changes["wrap"] not in ("fold", "pass2"):
                    raise RuntimeError(f"unknown wrap {changes['wrap']!r}")
                recut = recut or changes["wrap"] != meta["wrap"]
                meta["wrap"] = changes["wrap"]
            if recut and not meta.get("partial"):
                self.cut(meta)
            else:
                write_json(self.sidecar(context, meta["take"]), meta)
            if "nudge_ms" in changes:
                # Set by ear on one take, it's the session's from then on.
                self.config["nudge_ms"] = meta["nudge_ms"]
                self.save_config()
            self.version += 1
        self.refresh_audition()
        return meta

    def discard(self, context, take):
        """Moves the take's files to discarded/. Nothing's deleted."""
        with self.lock:
            meta = self.read_take(context, take)
            to = self.paths.melodies / "discarded" / dir_name(context)
            to.mkdir(parents=True, exist_ok=True)
            for path in sorted(self.folder(context).glob(f"take-{meta['take']:03d}.*")):
                dest = to / path.name
                if dest.exists():
                    dest = to / f"{int(time.time())}-{path.name}"
                shutil.move(str(path), str(dest))
            self.buffers.pop((context, meta["take"]), None)
            self.version += 1
        self.refresh_audition()

    def buffer(self, meta):
        key = (meta["context"], meta["take"])
        if key not in self.buffers:
            self.buffers[key] = sf.read(self.folder(meta["context"]) / meta["file"], dtype="float32", always_2d=True)[0]
        return self.buffers[key]

    def wave(self, context, take, bins=600):
        """The take's outline for the page: the peak in each of `bins` slices."""
        meta = self.read_take(context, take)
        if meta.get("partial"):
            return []
        key = (context, meta["take"])
        if key not in self.waves:
            x = np.abs(self.buffer(meta)).max(axis=1)
            edges = np.linspace(0, len(x), bins + 1).astype(int)
            self.waves[key] = [round(float(x[a:b].max()), 4) if b > a else 0.0 for a, b in zip(edges[:-1], edges[1:])]
        return self.waves[key]

    def audition(self, context, takes):
        """The loop with these takes over it; `takes` None is every kept one."""
        if context not in ZONE_OF:
            raise RuntimeError(f"unknown context {context!r}")
        self.auditioning = {"context": context, "takes": takes}
        self.refresh_audition(start=True)

    def refresh_audition(self, start=False):
        """What's playing follows the takes as they're trimmed, kept or cut again."""
        now = self.auditioning
        if not now or not (start or isinstance(self.engine.job, PlayJob)):
            return
        zone = ZONE_OF[now["context"]]
        chosen = [t for t in self.takes() if t["context"] == now["context"] and not t.get("partial")
                  and (t["kept"] if now["takes"] is None else t["take"] in now["takes"])]
        self.engine.play(zone, now["context"], self.loop(zone), [(self.buffer(t), t["gain"]) for t in chosen])

    def stop(self):
        self.auditioning = None
        self.engine.stop()

    def set_output(self, name):
        if self.engine.busy():
            raise RuntimeError("busy")
        if name not in self.device.outputs():
            raise RuntimeError(f"no output {name!r}")
        previous = self.engine.output_name
        self.auditioning = None
        try:
            self.device.open(name)
        except Exception:
            # The old stream was closed to try this one: without it there'd be no meters and no clock.
            self.device.open(previous)
            raise
        self.config["output"] = name
        self.save_config()

    def send(self):
        """Encodes every kept take into public/audio/layers and rewrites the manifest the game reads."""
        with self.lock:
            layers = self.paths.layers
            layers.mkdir(parents=True, exist_ok=True)
            work = self.paths.cache / "encode"
            work.mkdir(parents=True, exist_ok=True)
            entries = []
            for meta in self.takes():
                if not meta["kept"] or meta.get("partial"):
                    continue
                name = f"{dir_name(meta['context'])}-{meta['take']}"
                # In the cache first: encode leaves a report beside its files, which has no place in public/.
                report = A.encode(str(self.folder(meta["context"]) / meta["file"]), str(work / name))
                decoded = report["files"][f"{name}.ogg"]["decoded_frames_ffmpeg"]
                if decoded != meta["frames"]:
                    raise RuntimeError(f"{name}.ogg decodes to {decoded} frames, the take is {meta['frames']}")
                for ext in (".ogg", ".m4a"):
                    os.replace(work / (name + ext), layers / (name + ext))
                entries.append({
                    "id": name, "context": meta["context"], "zone": meta["zone"], "file": f"layers/{name}",
                    "frames": meta["frames"], "times": meta["times"], "gain": meta["gain"], "name": meta["name"],
                })
            # Layers from takes no longer kept go out of public/, to the cache: moved, not deleted.
            current = {e["id"] for e in entries}
            stale = [p for p in layers.iterdir() if p.suffix in (".ogg", ".m4a") and p.stem not in current]
            if stale:
                away = self.paths.cache / "unsent" / time.strftime("%Y%m%d-%H%M%S")
                away.mkdir(parents=True, exist_ok=True)
                for path in stale:
                    dest = away / path.name
                    while dest.exists():
                        dest = dest.with_name("again-" + dest.name)
                    shutil.move(str(path), str(dest))
            write_json(layers / "manifest.json", {"version": 1, "sampleRate": RATE, "layers": entries})
            return {"sent": len(entries), "unsent": len(stale)}

    def state(self):
        engine = self.engine
        job = engine.job
        heard = engine.heard()
        meter = engine.meter
        engine.meter = np.zeros(len(engine.chans), np.float32)
        stalled = isinstance(self.device, Interface) and time.monotonic() - engine.last[1] > 1.0
        s = {
            "mode": "idle", "context": None, "times": None, "position": 0, "frames": 0, "extra": 0,
            "meters": [db(float(v)) for v in meter], "clip": [bool(c) for c in engine.clip],
            "silent": engine.zero_frames > RATE, "stalled": stalled, "ready": engine.frame >= PREROLL,
            "picks": engine.picks, "input": engine.input_name, "output": engine.output_name, "outputs": self.device.outputs(),
            "same_clock": engine.same_clock, "latency_ms": round((engine.lat_in + engine.lat_out) * 1000, 2),
            "xruns": engine.flags, "nudge_ms": self.config["nudge_ms"], "click_through": bool(self.config["click_through"]),
            "version": self.version, "message": engine.error or self.message, "auditioning": self.auditioning,
        }
        if job is not None:
            s["context"] = job.context
            if isinstance(job, RecordJob):
                s.update({"mode": job.phase(heard), "times": job.times, "position": round(heard - job.p0), "frames": job.take_frames, "extra": job.extra})
            else:
                s.update({"mode": "play", "position": round(max(0.0, heard - job.start))})
        elif engine.filing:
            s["mode"] = "filing"
        return s

    def contexts(self):
        groups = []
        for title, zone, ids in (
            ("green", "green", ["green", "green:boost"]), ("chrome", "chrome", ["chrome", "chrome:boost"]),
            ("hive", "hive", ["hive", "hive:boost"]), ("desert", "desert", ["desert", "desert:boost"]),
            ("core", "core", ["core", "core:boost", "core:lab", "door"]),
            ("boss", "core", ["boss:run", "boss:armoury", "boss:one", "boss:two", "boss:collapse", "boss:three", "boss:ending"]),
        ):
            z = ZONES[zone]
            groups.append({
                "title": title, "zone": zone, "key": z["key"], "notes": z["notes"], "bpm": z["bpm"], "metre": z["metre"], "bars": BARS,
                "pulses": z["pulses"], "accents": list(z["accents"]), "pulse_frames": pulse_frames(zone), "loop_frames": FRAMES[zone][1],
                "contexts": ids,
            })
        return {"groups": groups, "times": list(TIMES), "rate": RATE, "nudge_limit_ms": NUDGE_LIMIT_MS}


def serve(booth, port):
    page = BOOTH / "booth.html"

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def reply(self, code, body, kind="application/json"):
            data = body if isinstance(body, bytes) else json.dumps(body).encode()
            self.send_response(code)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def local(self):
            """Only this machine's own page: another site's script can't reach the recorder through the browser."""
            host = (self.headers.get("Host") or "").rsplit(":", 1)[0]
            return host in ("localhost", "127.0.0.1")

        def do_GET(self):
            if not self.local():
                return self.reply(403, {"error": "local only"})
            url = urlparse(self.path)
            q = parse_qs(url.query)
            try:
                if url.path == "/":
                    return self.reply(200, page.read_bytes(), "text/html; charset=utf-8")
                if url.path == "/api/state":
                    return self.reply(200, booth.state())
                if url.path == "/api/contexts":
                    return self.reply(200, booth.contexts())
                if url.path == "/api/takes":
                    return self.reply(200, {"version": booth.version, "takes": booth.takes()})
                if url.path == "/api/wave":
                    return self.reply(200, {"peaks": booth.wave(q["context"][0], int(q["take"][0]))})
                return self.reply(404, {"error": "not found"})
            except (Exception, SystemExit) as e:  # noqa: BLE001  audio_tools exits on its errors; the page shows them instead
                return self.reply(400, {"error": str(e)})

        def do_POST(self):
            if not self.local() or "application/json" not in (self.headers.get("Content-Type") or ""):
                return self.reply(403, {"error": "local only"})
            try:
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
                path = urlparse(self.path).path
                if path == "/api/record":
                    booth.record(body["context"], int(body["times"]))
                elif path == "/api/stop":
                    booth.stop()
                elif path == "/api/play":
                    takes = body.get("takes")
                    booth.audition(body["context"], None if takes is None else [int(t) for t in takes])
                elif path == "/api/take":
                    changes = {k: body[k] for k in ("name", "kept", "gain", "nudge_ms", "wrap") if k in body}
                    return self.reply(200, booth.update(body["context"], int(body["take"]), changes))
                elif path == "/api/discard":
                    booth.discard(body["context"], int(body["take"]))
                elif path == "/api/send":
                    return self.reply(200, booth.send())
                elif path == "/api/output":
                    booth.set_output(body["output"])
                elif path == "/api/click":
                    booth.config["click_through"] = bool(body["through"])
                    booth.save_config()
                elif path == "/api/clear":
                    booth.engine.clip[:] = False
                    booth.engine.error = None
                    booth.message = None
                else:
                    return self.reply(404, {"error": "not found"})
                return self.reply(200, {"ok": True})
            except (Exception, SystemExit) as e:  # noqa: BLE001  as above
                return self.reply(400, {"error": str(e)})

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


def list_devices():
    import sounddevice as sd

    for i, d in enumerate(sd.query_devices()):
        print(f"[{i}] {d['name']}: {d['max_input_channels']} in, {d['max_output_channels']} out, {d['default_samplerate']:.0f} Hz")


def rigcheck(folder, needle, picks, latency, click_db):
    """Five seconds from the picked inputs through the engine the takes use, with one bar of quiet click going out.

    If the interface loops its own playback back in (the Scarlett's inputs 9-10), the click's arrival there measures the
    round trip through the driver, to set against what the stream reports.
    """
    import sounddevice as sd

    os.makedirs(folder, exist_ok=True)
    device = next((d for d in sd.query_devices() if needle.lower() in d["name"].lower() and d["max_input_channels"] > 0), None)
    loopback = [9, 10] if device and "scarlett" in device["name"].lower() and device["max_input_channels"] >= 10 else []
    engine = Engine(picks + loopback)
    interface = Interface(engine, needle, latency)
    interface.open()
    try:
        while engine.frame < PREROLL:
            time.sleep(0.05)
        bar = round(pulse_frames("core") * ZONES["core"]["pulses"])
        job = RecordJob(engine.frame + RATE // 10, "core", "rigcheck", 1, None, make_clicks(click_db), False, 0, len(engine.chans), take_frames=5 * RATE - bar, extra=0)
        engine.job = job
        engine.finished.get(timeout=15)
    finally:
        interface.close()
    path = os.path.join(folder, "rigcheck.wav")
    sf.write(path, job.raw, RATE, subtype="PCM_24")
    report = {
        "file": path, "input": engine.input_name, "output": engine.output_name, "rate": RATE, "block": engine.block,
        "latency_in_frames": round(engine.lat_in * RATE, 1), "latency_out_frames": round(engine.lat_out * RATE, 1),
        "latency_frames_used": engine.latency_frames, "dac_minus_adc_frames": round(engine.dac_minus_adc * RATE, 1),
        "status_flags": job.status, **{f"frames_{k}": v for k, v in job.checks().items()}, "channels": {},
    }
    for i, channel in enumerate(engine.picks):
        x = job.raw[:, i]
        report["channels"][channel] = {"peak_db": db(float(np.abs(x).max())), "rms_db": db(float(np.sqrt(np.mean(x.astype(np.float64) ** 2)))), "digital_zero": not x.any()}
    if loopback:
        click = make_clicks(click_db)[0]
        x = job.raw[: RATE // 2, len(picks)]
        if x.any():
            arrived = int(np.argmax(np.correlate(x, click, mode="valid")))
            report["loopback_round_trip_frames"] = arrived
            report["loopback_minus_reported_frames"] = arrived - engine.latency_frames
        else:
            report["loopback_round_trip_frames"] = None
    print(json.dumps(report, indent=2))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", type=int, default=3020)
    ap.add_argument("--input", default="Scarlett", help="part of the input device's name")
    ap.add_argument("--pick", default="7,8", help="the two input channels of the take, from 1")
    ap.add_argument("--output", help="part of the output device's name; default the input device's outputs 1-2")
    ap.add_argument("--latency", type=float, default=0.03, help="seconds of buffer asked of each side of the stream; what it reports is what's used")
    ap.add_argument("--click-db", type=float, default=-12.0, help="the click's peak, dBFS")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--selfcheck", action="store_true")
    ap.add_argument("--rigcheck", metavar="DIR")
    ap.add_argument("--virtual", action="store_true", help="no hardware: a synthetic player on a virtual interface")
    ap.add_argument("--virtual-speed", type=float, default=1.0)
    a = ap.parse_args()

    if a.list:
        return list_devices()
    if a.selfcheck:
        import booth_selfcheck

        return booth_selfcheck.run()
    picks = [int(c) for c in a.pick.split(",")]
    if len(picks) != 2 or min(picks) < 1:
        ap.error("--pick takes two channels, e.g. 7,8")
    if a.rigcheck:
        return rigcheck(a.rigcheck, a.input, picks, a.latency, a.click_db)

    # (A virtual run's takes are synthetic: they go to a temp folder, never among the real ones or into the game.)
    scratch = Path(tempfile.mkdtemp(prefix="booth-virtual-")) if a.virtual else None
    paths = Paths(scratch, config=scratch / "config.json") if scratch else Paths()
    engine = Engine(picks)
    try:
        if a.virtual:
            device = Virtual(engine, Synthetic(), speed=a.virtual_speed)
            booth = Booth(paths, engine, device, a.click_db)
            device.start()
        else:
            device = Interface(engine, a.input, a.latency)
            booth = Booth(paths, engine, device, a.click_db)
            try:
                device.open(a.output or booth.config["output"])
            except RuntimeError as e:
                if a.output:
                    raise
                print(f"{e}\nThe output saved last time isn't there: using the default.", file=sys.stderr)
                device.open()
    except Exception as e:  # noqa: BLE001  PortAudio's errors aren't RuntimeErrors; either way it's one line, not a traceback
        sys.exit(str(e))
    server = serve(booth, a.port)
    print(f"booth: http://localhost:{a.port}   in {engine.input_name} {picks}   out {engine.output_name}   "
          f"latency {engine.lat_in * 1000:.1f} + {engine.lat_out * 1000:.1f} ms", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        device.close()


if __name__ == "__main__":
    main()
