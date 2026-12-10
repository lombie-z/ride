# The booth

A local recorder for playing melodies over Ride's loops. It plays a zone's loop out of the interface, records the synth coming in, and files the take as a layer the game can play. It sends no MIDI.

## Run it

From the repo root (`ride/`), with the venv that has the sound-design skill's requirements:

```
../ride-sound-venv/bin/python art/audio/booth/booth.py
```

Then open http://localhost:3020. Defaults: `--input Scarlett --pick 7,8`, output on the same interface's outputs 1-2, port 3020.

| Flag | Does |
|---|---|
| `--input NAME` | the input device, by part of its name |
| `--pick 7,8` | the two input channels that make the stereo take |
| `--output NAME` | another output device. It can also be picked in the page |
| `--latency 0.03` | seconds of buffer asked of each side. Bigger is safer on a busy machine; alignment doesn't depend on it |
| `--click-db -12` | the click's peak level |
| `--list` | lists audio devices and opens nothing |
| `--selfcheck` | tests the whole path with no hardware |
| `--rigcheck DIR` | records 5 s from the input into `DIR` while one bar of click goes out, and prints levels, frames and latencies |
| `--virtual` | the page with no hardware: a synthetic player on a virtual interface |

The first run from a new terminal may raise the macOS microphone prompt: an interface counts as a microphone. If the meters show SILENT with the synth playing, that permission is the first thing to check.

Monitoring is the interface's job. The input is never played back out by the booth.

## The page

- Left: the contexts, by zone, with each zone's key, tempo and metre.
- Top: record, stop, play; the bar and beat as heard; the meters for the two inputs. CLIP stays lit until clicked.
- Middle: the takes for the chosen context. Name, outline, peak and LUFS, gain, nudge, fold or pass 2, keep, audition, discard.
- Bottom: output, latency, the session's nudge, Send to game.

Keys: `R` records, space plays or stops. Play with no take chosen is the loop with every kept take of the context.

## Contexts

A take is recorded for one of these ids. The game is built against the same list.

| Ids | Plays |
|---|---|
| `green` `chrome` `hive` `desert` `core` | with that zone's loop |
| `green:boost` `chrome:boost` `hive:boost` `desert:boost` `core:boost` | fades in while that zone's boost is on |
| `core:lab` | the core's lab stretch |
| `door` | while a door's memory lock is open |
| `boss:run` `boss:armoury` `boss:one` `boss:two` `boss:collapse` `boss:three` `boss:ending` | the boss's phases |

Lab, door and boss takes are played over the core's loop: there's no other music for them.

A take is 1, 2 or 4 times its loop. Its length in frames is `round(times * seconds * 48000)`, with `seconds` as `lib/music.ts` writes it, so core at 2x is 1,316,571 frames, not twice 658,286.

## A take

1. One bar of click at the zone's tempo. The desert's is seven eighths, accented 4 + 3.
2. The loop plays for the take's length, then one pass more. Everything coming in is recorded, from the first click to a little after the loop stops.
3. The take is cut from that recording and wrapped so it loops:
   - **Fold** (the default): the pass that was played, laid round the loop as one piece of sound. What rang on past the loop point goes back over the take's start, up to where it has died away 60 dB. What was already sounding at the start (a first note struck a little early, a pickup played in the count-in) goes under the take's end, from where it began or a beat back at most, behind a 12 ms fade. Nothing on the downbeat is faded.
   - **Pass 2** (takes one loop long): the pass after it, for a part played twice through. Its end is crossfaded over 12 ms into what came before it, as `audio_tools.py loop` does.

The whole recording is kept as `take-NNN.raw.wav`, so a take can be cut again with another nudge or the other wrap.

Stop during the extra pass and the take is still cut. Stop earlier and the recording is kept as a partial, with no take.

Flags on a take: `clip`, `silent`, `frames` (the frames handed over don't match the time that passed: a dropped block), `xrun` (the stream reported one), `tail` (playing went on through the whole extra pass, so fold has doubled it: use pass 2), `seam` (the wrap jumps more than the take's own steps: listen), `clock` (the output isn't on the input's device, so the two drift), `partial`.

## Lining a take up, and the nudge

One stream carries the loop out and the synth in, so both are counted in the same frames. A sound heard on the loop's frame 0 arrives in the recording later by the stream's output latency plus its input latency. So:

```
take start in the recording = count-in frames + round((input latency + output latency) * 48000) - nudge
```

The latencies are what the stream reports when it opens. They're stored with each take, so cutting again later uses that recording's own numbers.

The nudge is in milliseconds, set per take in the page: positive plays the take later against the loop, negative earlier. It's limited to 250 ms either way. Changing it cuts the take again from its raw recording, and the value becomes the default for the takes that follow (`art/audio/booth/config.json`, not in git).

To set it: record something with a hard attack on the beat, audition it, and move the nudge until it sits. The reported latency leaves out the converters and anything between the synth and the input, so a few milliseconds is likely.

Measured on the Scarlett 18i16 with `--rigcheck` (December 2026, 30 ms buffers): the stream reported 1440 + 2852 = 4292 frames, and the click came back on the loopback inputs after 4296. That's the driver's round trip only; the converters aren't in it.

## Where things go

| Path | What |
|---|---|
| `art/audio/melodies/<context>/take-NNN.wav` | the take: 24-bit, 48 kHz, exactly its frames. `:` in a context is `-` in the folder name |
| `art/audio/melodies/<context>/take-NNN.raw.wav` | the whole recording. Not in git (`.gitignore`): they're large |
| `art/audio/melodies/<context>/take-NNN.json` | context, length, when, name, gain, kept, nudge, wrap, peak, LUFS, flags, the tail and lead that were wrapped, and the recording's latencies and frame counts |
| `art/audio/melodies/discarded/<context>/` | discarded takes. Discard moves all three files here; nothing is deleted, and a number is never used twice |
| `public/audio/layers/<id>.ogg` `.m4a` | kept takes, encoded |
| `public/audio/layers/manifest.json` | what the game reads |
| `art/audio/booth/.cache/` | decoded loops, encode reports, and encoded layers of takes no longer kept. Not in git |

## Send to game

Encodes every kept take with `audio_tools.py encode` (Ogg Opus 112 kbps, and AAC) and rewrites the manifest:

```json
{
  "version": 1,
  "sampleRate": 48000,
  "layers": [
    {
      "id": "chrome-boost-1",
      "context": "chrome:boost",
      "zone": "chrome",
      "file": "layers/chrome-boost-1",
      "frames": 970105,
      "times": 1,
      "gain": 1.0,
      "name": "glass run"
    }
  ]
}
```

`id` is the context with `-` for `:`, then the take's number. `file` has no extension. `gain` is the trim set in the page, linear, and it isn't baked into the audio. Files of takes that are no longer kept are moved out of `public/` into the cache.

The loop is auditioned at the level the game plays it (`TRACKS[].level * MASTER` in `lib/music.ts`), and a take at `gain * MASTER`. A gain set by ear here carries over only if the game plays a layer the same way.

## Checks

`--selfcheck` runs a virtual interface with latencies that are unequal and off the block grid, and a synthetic part with a one-sample pulse on every beat. It asserts the frame counts, that every pulse lands on its frame after the cut and after nudges both ways, that the fold and pass 2 wrap without a jump, that a dropped block is flagged, that discard moves files, and the manifest's shape. It proves the arithmetic. It can't say whether a real stream's reported latency is its real round trip: that's what the nudge and `--rigcheck` are for.
