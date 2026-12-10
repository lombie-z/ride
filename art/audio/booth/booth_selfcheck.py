"""booth.py --selfcheck: the recorder with no hardware.

A virtual interface hands the engine its blocks and plays a synthetic part on the inputs, late by a latency the engine is
told, as a player hearing the loop would be. Everything after that is the code a real take goes through: the cut, the fold,
the nudge, the files, the manifest, the page's server. It works in a temp folder; the repo is only read (the loops, lib/music.ts).

It proves the arithmetic. It can't say whether the latency a real stream reports is the real round trip.
"""
import json
import os
import re
import tempfile
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

import numpy as np
import soundfile as sf

import booth as B

failures = []


def check(name, ok, detail=""):
    print(f"{'ok  ' if ok else 'FAIL'} {name}{f'  ({detail})' if detail else ''}")
    if not ok:
        failures.append(name)


def newest(booth, context):
    takes = [t for t in booth.takes() if t["context"] == context]
    return max(takes, key=lambda t: t["take"]) if takes else None


def record(booth, device, context, times, kind="clicks", stop_at=None):
    """One virtual take, start to filed. `stop_at` presses stop that many frames after the loop starts."""
    device.player = B.Synthetic(kind)
    engine = booth.engine
    job = booth.record(context, times)
    if stop_at is not None:
        device.run(lambda: engine.frame >= job.p0 + stop_at)
        booth.stop()
    device.run(lambda: engine.job is None)
    while engine.filing:
        time.sleep(0.005)
    return job


def flags(meta):
    """The take's flags, less the seam's: the synthetic part's one-sample pulse on frame 0 is a jump at the wrap by design."""
    return [f for f in meta["flags"] if f != "seam"]


def read(booth, meta, which="file"):
    name = meta[which] if which == "file" else meta["raw"]["file"]
    return sf.read(booth.folder(meta["context"]) / name, dtype="float32", always_2d=True)[0]


def pulses(zone, times):
    pulse = B.pulse_frames(zone)
    return np.array([round(k * pulse) for k in range(B.BARS * times * B.ZONES[zone]["pulses"])])


def request(port, path, body=None, headers=None):
    headers = {"Content-Type": "application/json", **(headers or {})} if body is not None else headers or {}
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", data=None if body is None else json.dumps(body).encode(), headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def check_table():
    src = (B.ROOT / "lib/music.ts").read_text()
    tracks = re.search(r"const TRACKS = \[(.*?)\];", src, re.S).group(1)
    seen = {}
    for name, seconds, level in re.findall(r"name: '(\w+)', seconds: ([^,]+), level: ([\d.]+)", tracks):
        if not re.fullmatch(r"[\d\s*/().]+", seconds):
            raise RuntimeError(f"can't read {name}'s seconds from lib/music.ts: {seconds!r}")
        seen[name] = (eval(seconds, {"__builtins__": {}}), float(level))  # noqa: S307  digits and arithmetic only, checked above
    ours = {zone: (B.loop_seconds(zone), z["level"]) for zone, z in B.ZONES.items()}
    check("the zones' seconds and levels are lib/music.ts TRACKS", seen == ours, f"{seen}")
    check("MASTER is lib/music.ts MASTER", float(re.search(r"const MASTER = ([\d.]+);", src).group(1)) == B.MASTER)
    check("19 contexts, each over a known zone", len(B.CONTEXTS) == 19 and all(zone in B.ZONES for _, zone in B.CONTEXTS))


def check_frames():
    check("chrome 1x is 970,105 frames", B.FRAMES["chrome"][1] == 970105)
    check("green 1x is 1,152,000", B.FRAMES["green"][1] == 1152000)
    check("desert 1x is 645,120", B.FRAMES["desert"][1] == 645120)
    check("core 2x is 1,316,571, rounded once, not twice 658,286", B.FRAMES["core"][2] == 1316571 and B.FRAMES["core"][1] == 658286)
    exact = [times * B.loop_seconds(zone) * B.RATE for zone in B.ZONES for times in B.TIMES]
    check("no length sits on a half frame, where Python and JS would round apart", all(abs(v % 1 - 0.5) > 1e-6 for v in exact))


def check_loops(paths):
    counts = {}
    for zone in B.ZONES:
        x, decoded = B.decode_loop(paths, zone)
        counts[zone] = decoded - B.FRAMES[zone][1]
        check(f"{zone} loop is {B.FRAMES[zone][1]} frames of stereo float", x.shape == (B.FRAMES[zone][1], 2) and x.dtype == np.float32, f"decoded {decoded}")
    print(f"     decoded frames over the loop's length, trimmed from the end: {counts}")


def check_take(booth, paths):
    """Core, one loop long, latencies unequal and off the block grid."""
    device = B.Virtual(booth.engine, B.Synthetic(), block=1000, lat_in=1234, lat_out=2345, keep_output=True)
    booth.device = device
    zone, n, loop_n = "core", B.FRAMES["core"][1], B.FRAMES["core"][1]
    job = record(booth, device, "core:boost", 1)
    meta = newest(booth, "core:boost")
    out = np.concatenate(device.output)
    loop = booth.loop(zone)

    check("the count-in waits out the preroll", job.start >= B.PREROLL)
    check("nothing goes out before the count-in", not out[: job.start].any())
    pulse = B.pulse_frames(zone)
    clicks = [job.p0 + round(k * pulse) for k in range(-4, 0)]
    check("the count-in is one bar ending on the loop's first frame", clicks[0] == job.start and job.p0 - job.start == round(4 * pulse))
    check("four clicks, each from silence", all(out[c + 1, 0] != 0 and not out[c - 200 : c].any() for c in clicks))
    at = np.arange(job.p0, job.play_end - B.FADE)
    want = loop[(at - job.p0) % loop_n] * np.float32(job.level)
    check("then the loop for the take and one pass more, and only the loop: no input in the output", np.array_equal(out[job.p0 : job.play_end - B.FADE], want))
    check("silence after the loop", not out[job.play_end :].any())

    y, raw = read(booth, meta), read(booth, meta, "raw")
    info = sf.info(booth.folder("core:boost") / meta["file"])
    check("the take is 24-bit, 48 kHz, 658,286 frames", (info.subtype, info.samplerate, info.frames) == ("PCM_24", 48000, n) and meta["frames"] == n)
    check("the raw recording is beside it: count-in, take, extra pass and margin", raw.shape[0] == job.end - job.start and raw.shape[0] > job.count_in + 2 * n)
    start = meta["cut_start"]
    check("the cut starts at count-in + both latencies", start == job.count_in + 1234 + 2345 and meta["raw"]["latency_frames"] == 3579)
    where = np.flatnonzero(y[:, 0] > 0.25)
    check("every played pulse lands on its frame", np.array_equal(where, pulses(zone, 1)), f"{len(where)} of 32")
    k = 4800
    check("the tail past the loop point is laid over the start", np.allclose(y[:k, 1], raw[start + n : start + n + k, 1], atol=3e-7) and np.abs(y[:k, 1]).max() > 0.01)
    check("the take's end is the recording untouched, with nothing sounding before the start to bring round", np.allclose(y[n - k :, 1], raw[start + n - k : start + n, 1], atol=3e-7) and meta["lead_s"] == 0)
    check("the tail found is the ring, not the whole pass", 0.5 < meta["tail_s"] < 1.6, f"{meta['tail_s']} s")
    check("a clean take carries no flags", flags(meta) == [], f"{meta['flags']}")
    check("the channel that rings over the loop point wraps clean", B.A.seam_report(y[:, 1:], B.RATE)["verdict"] == "clean")
    check("frames delivered match the converter's clock", not meta["raw"]["frames_short"], f"{meta['raw']['frames_delivered']} of {meta['raw']['frames_expected']}")

    shifted = booth.update("core:boost", meta["take"], {"nudge_ms": 7.5})
    check("a nudge of +7.5 ms plays everything 360 frames later", np.array_equal(np.flatnonzero(read(booth, shifted)[:, 0] > 0.25), pulses(zone, 1) + 360))
    check("and becomes the session's nudge", json.loads(paths.config.read_text())["nudge_ms"] == 7.5)
    shifted = booth.update("core:boost", meta["take"], {"nudge_ms": -7.5})
    early = read(booth, shifted)
    check("-7.5 ms plays it 360 frames earlier, the first note wrapping to the take's end", np.array_equal(np.flatnonzero(early[:, 0] > 0.25), np.append(pulses(zone, 1)[1:] - 360, n - 360)))
    check("and that note, struck ahead of the loop, is kept whole, not faded", abs(early[n - 360, 0] - 0.5) < 1e-6 and shifted["lead_s"] == 0.02, f"{early[n - 360, 0]} {shifted['lead_s']}")
    shifted = booth.update("core:boost", meta["take"], {"nudge_ms": 3.3})
    check("3.3 ms is 158 frames", np.array_equal(np.flatnonzero(read(booth, shifted)[:, 0] > 0.25), pulses(zone, 1) + 158))
    booth.update("core:boost", meta["take"], {"nudge_ms": 0})
    check("back at 0 the cut is the first one again, from the raw recording", np.array_equal(read(booth, meta), y))
    return meta


def check_pad(booth):
    """A note held through everything: the worst case for the wrap."""
    device = B.Virtual(booth.engine, B.Synthetic(), block=1024, lat_in=960, lat_out=1892)
    booth.device = device
    record(booth, device, "door", 1, kind="pad")
    meta = newest(booth, "door")
    y = read(booth, meta)
    steps = np.abs(np.diff(y, axis=0)).max()
    check("a held note folds without a jump at the wrap", "seam" not in meta["flags"] and np.abs(y[0] - y[-1]).max() <= steps, f"{meta['seam_db']} dB")
    check("what was sounding before the start comes round from a beat back at most", meta["lead_s"] == round((int(B.pulse_frames("core")) // 960) * 0.02, 3), f"{meta['lead_s']} s")
    check("and is flagged: playing went on through the extra pass", "tail" in meta["flags"])
    second = booth.update("door", meta["take"], {"wrap": "pass2"})
    y2 = read(booth, second)
    check("pass 2 of the same recording: right length, clean seam, no flag", y2.shape[0] == meta["frames"] and second["flags"] == [], f"{second['flags']} {second['seam_db']} dB")
    return meta


def check_desert(booth):
    """7/8, two loops long, on the latencies the Scarlett reported at its longest buffer."""
    device = B.Virtual(booth.engine, B.Synthetic(), block=4096, lat_in=4124, lat_out=8220, keep_output=True)
    booth.device = device
    job = record(booth, device, "desert", 2)
    meta = newest(booth, "desert")
    out = np.concatenate(device.output)
    pulse = B.pulse_frames("desert")
    peaks = [float(np.abs(out[job.p0 + round(k * pulse) :][:960, 0]).max()) for k in range(-7, 0)]
    shape = [round(p / peaks[0], 1) for p in peaks]
    check("the desert's count-in is seven eighths, accented 4 + 3", shape == [1.0, 0.5, 0.5, 0.5, 0.7, 0.5, 0.5], f"{shape}")
    y = read(booth, meta)
    check("a 2x desert take is 1,290,240 frames with all 112 pulses in place", y.shape[0] == 1290240 and np.array_equal(np.flatnonzero(y[:, 0] > 0.25), pulses("desert", 2)))
    try:
        booth.update("desert", meta["take"], {"wrap": "pass2"})
        check("pass 2 is refused on a take longer than the loop", False)
    except RuntimeError:
        check("pass 2 is refused on a take longer than the loop", newest(booth, "desert")["wrap"] == "fold")
    return meta


def check_trouble(booth):
    device = B.Virtual(booth.engine, B.Synthetic(), block=1000)
    booth.device = device
    device.drop_at = 900
    record(booth, device, "boss:one", 1)
    check("a block the driver dropped flags the take", "frames" in newest(booth, "boss:one")["flags"], f"{newest(booth, 'boss:one')['raw']}")
    device.flag_at = device.steps + 900
    record(booth, device, "boss:one", 1)
    check("a stream status flag does too", flags(newest(booth, "boss:one")) == ["xrun"])

    before = len(booth.takes())
    record(booth, device, "boss:two", 1, stop_at=-20000)
    check("stopped in the count-in, nothing's filed", len(booth.takes()) == before)
    record(booth, device, "boss:two", 1, stop_at=200000)
    part = newest(booth, "boss:two")
    check("stopped mid-take, what was played is kept as a raw recording", part.get("partial") and (booth.folder("boss:two") / part["raw"]["file"]).exists() and part["file"] is None)
    try:
        booth.update("boss:two", part["take"], {"kept": True})
        check("a partial take can't be kept", False)
    except RuntimeError:
        check("a partial take can't be kept", True)
    n = B.FRAMES["core"][1]
    record(booth, device, "boss:two", 1, stop_at=n + 100000)
    late = newest(booth, "boss:two")
    check("stopped in the extra pass, the take's still whole", late["frames"] == n and read(booth, late).shape[0] == n and late["raw"]["stopped_early"] and flags(late) == [])


def check_audition(booth, meta):
    device = B.Virtual(booth.engine, B.Synthetic(), block=1000, keep_output=True)
    booth.device = device
    engine = booth.engine
    booth.update(meta["context"], meta["take"], {"gain": 0.5, "kept": True})
    booth.audition(meta["context"], None)
    job = engine.job
    n = meta["frames"]
    device.run(lambda: engine.frame > job.start + n + 30000)
    booth.update(meta["context"], meta["take"], {"gain": 0.25})
    check("a trim reaches what's playing without restarting it", engine.job is job and job.layers[0][1] == 0.25)
    booth.stop()
    device.run(lambda: engine.job is None)
    out = np.concatenate(device.output)
    loop, take = booth.loop(meta["zone"]), read(booth, meta)
    at = np.arange(job.start + B.FADE, job.start + n + 20000)
    rel = at - job.start
    want = loop[rel % len(loop)] * np.float32(job.level) + take[rel % n] * np.float32(0.5 * B.MASTER)
    check("audition is loop + take at its gain, straight through the wrap", np.allclose(out[job.start + B.FADE : job.start + n + 20000], want, atol=1e-6))
    check("and stops to silence", not out[-400:].any())
    booth.audition(meta["context"], None)
    device.run(lambda: engine.frame > engine.job.start + 5000)
    booth.set_output("virtual")
    check("a stream reopening for another output drops what was playing on the old one's count", engine.job is None and booth.auditioning is None and engine.frame == 0)


def check_send(booth, paths, first, second):
    booth.update(first["context"], first["take"], {"name": "glass run", "gain": 0.7071, "kept": True})
    booth.update(second["context"], second["take"], {"kept": True})
    result = booth.send()
    manifest = json.loads((paths.layers / "manifest.json").read_text())
    ids = [f"{B.dir_name(t['context'])}-{t['take']}" for t in (second, first)]
    want = {"version": 1, "sampleRate": 48000, "layers": [
        {"id": ids[0], "context": "desert", "zone": "desert", "file": f"layers/{ids[0]}", "frames": 1290240, "times": 2, "gain": 1.0, "name": ""},
        {"id": ids[1], "context": "core:boost", "zone": "core", "file": f"layers/{ids[1]}", "frames": 658286, "times": 1, "gain": 0.7071, "name": "glass run"},
    ]}
    check("the manifest is the contract's shape, in the contexts' order", manifest == want and result["sent"] == 2, json.dumps(manifest))
    check("ids are the context with dashes and the take's number", ids[1] == f"core-boost-{first['take']}")
    files = sorted(p.name for p in paths.layers.iterdir())
    check("each layer has its .ogg and .m4a, and nothing else is in the folder", files == sorted([f"{i}{e}" for i in ids for e in (".ogg", ".m4a")] + ["manifest.json"]), f"{files}")
    decoded = B.A.read(str(paths.layers / f"{ids[1]}.ogg"))[0].shape[0]
    check("the Opus file decodes to the take's exact frames", decoded == 658286, f"{decoded}")

    booth.update(first["context"], first["take"], {"kept": False})
    result = booth.send()
    manifest = json.loads((paths.layers / "manifest.json").read_text())
    moved = list((paths.cache / "unsent").rglob(f"{ids[1]}.*"))
    check("a take no longer kept leaves the manifest, and its files are moved out, not deleted", [e["id"] for e in manifest["layers"]] == [ids[0]] and len(moved) == 2 and result["unsent"] == 2)
    booth.update(second["context"], second["take"], {"kept": False})
    booth.send()
    check("with nothing kept the manifest is the empty one", json.loads((paths.layers / "manifest.json").read_text()) == {"version": 1, "sampleRate": 48000, "layers": []})


def check_discard(booth, paths, meta):
    folder = booth.folder(meta["context"])
    before = sorted(p.name for p in folder.glob(f"take-{meta['take']:03d}.*"))
    booth.discard(meta["context"], meta["take"])
    away = sorted(p.name for p in (paths.melodies / "discarded" / B.dir_name(meta["context"])).iterdir())
    check("discard moves the take, its raw recording and its notes to discarded/", len(before) == 3 and away == before and not list(folder.glob(f"take-{meta['take']:03d}.*")))
    check("its number is never used again", booth.next_take(meta["context"]) == meta["take"] + 1)


def check_server(booth):
    server = B.serve(booth, 0)
    port = server.server_address[1]
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        code, page = request(port, "/")
        check("the page is served", code == 200 and b"<title>" in page and b"/api/state" in page)
        booth.device.run(lambda: booth.engine.zero_frames > B.RATE)
        code, body = request(port, "/api/state")
        state = json.loads(body)
        check("state says what the page needs", code == 200 and {"mode", "position", "meters", "clip", "silent", "version", "outputs", "latency_ms"} <= set(state), f"{sorted(state)}")
        check("an input of exact zeros reads as silent", state["silent"] is True)
        code, body = request(port, "/api/contexts")
        groups = json.loads(body)["groups"]
        check("six groups holding the 19 contexts, each with its key, tempo and metre", len(groups) == 6 and sum(len(g["contexts"]) for g in groups) == 19 and all(g["key"] and g["bpm"] and g["metre"] for g in groups))
        code, body = request(port, "/api/takes")
        take = json.loads(body)["takes"][0]
        code, body = request(port, "/api/wave?" + f"context={take['context'].replace(':', '%3A')}&take={take['take']}")
        peaks = json.loads(body)["peaks"]
        check("a take's outline comes back", code == 200 and len(peaks) == 600 and max(peaks) > 0.1)
        code, body = request(port, "/api/take", {"context": take["context"], "take": take["take"], "name": "from the page"})
        check("the page can name a take", code == 200 and json.loads(body)["name"] == "from the page")
        code, _ = request(port, "/api/play", {"context": "nowhere"})
        check("an unknown context is refused", code == 400)
        code, _ = request(port, "/api/stop", {}, {"Content-Type": "text/plain"})
        check("a post that isn't the page's JSON is refused", code == 403)
        code, _ = request(port, "/api/state", headers={"Host": "elsewhere.example"})
        check("a request under another host's name is refused", code == 403)
    finally:
        server.shutdown()
        server.server_close()


def run():
    with tempfile.TemporaryDirectory() as tmp:
        # From somewhere else entirely: no path may lean on where it's run.
        os.chdir(tmp)
        tmp = Path(tmp).resolve()
        paths = B.Paths(data=tmp, cache=tmp / "cache", config=tmp / "config.json")
        real = B.Paths()
        check("paths hang off the repo the script is in", real.melodies == B.ROOT / "art/audio/melodies" and real.layers == B.ROOT / "public/audio/layers" and (B.ROOT / "lib/music.ts").exists())
        check_table()
        check_frames()
        check_loops(paths)
        engine = B.Engine([7, 8])
        booth = B.Booth(paths, engine, B.Virtual(engine, B.Synthetic()))
        first = check_take(booth, paths)
        check_pad(booth)
        second = check_desert(booth)
        check_trouble(booth)
        check_audition(booth, first)
        check_send(booth, paths, first, second)
        check_server(booth)
        check_discard(booth, paths, first)
        check("no error was raised on the way", booth.message is None and engine.error is None, f"{booth.message} {engine.error}")
    if failures:
        raise SystemExit(f"\nselfcheck: {len(failures)} failed: {failures}")
    print("\nselfcheck: all passed")
