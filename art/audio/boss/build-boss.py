"""The boss fight's sounds, from CC0 Freesound previews (see LICENSES.md): cut, faded, gain set to about -18 LUFS, encoded as Ogg Vorbis
(through Blender's own encoder, this machine's ffmpeg only has the experimental one, as the rest of art/audio) and m4a. As art/audio/sections/build-sections.py.

    python3 -I art/audio/boss/build-boss.py <folder of <id>.wav, decoded at 44.1 kHz> <scratch folder>
"""
import json
import os
import re
import subprocess
import sys

import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfiltfilt

SRC, TMP = sys.argv[1], sys.argv[2]
OUT = os.path.dirname(os.path.abspath(__file__))
TARGET, CEILING = -18.0, -2.0
R = 44100

# name: source id, from s, to s, fade out s, loop crossfade s (loops only), high-pass Hz
CUTS = {
    # The plaza and the spiral.
    'alarm-klaxon-loop': (514983, 1.0, 11.0, 0, 1.0, 60),
    'alarm-evacuate-loop': (520200, 4.265, 9.805, 0, 0.05, 0),  # four of its 1.385 s pulses, cut in the gaps
    'gate-slam-1': (833566, 0.0, 3.0, 1.2, 0, 0),
    'gate-slam-2': (218888, 0.85, 3.2, 1.0, 0, 0),
    'gate-slam-3': (570004, 0.0, 3.2, 1.0, 0, 0),
    'floor-trap-1': (752067, 0.72, 2.02, 0.1, 0, 0),
    'floor-trap-2': (626811, 0.02, 0.81, 0.2, 0, 0),
    'boost-sparks-1': (266106, 0.0, 2.75, 0.15, 0, 150),
    'boost-sparks-2': (524588, 0.85, 2.7, 0.2, 0, 0),
    'boost-sparks-3': (396240, 1.55, 3.2, 0.3, 0, 0),
    # The armoury.
    'shutter-roll': (617980, 11.3, 19.2, 0.6, 0, 0),
    'hydraulic-hiss-1': (823069, 4.05, 5.8, 0.4, 0, 80),
    'hydraulic-hiss-2': (581083, 0.0, 1.2, 0.5, 0, 0),
    # The weapons.
    'flame-burst-1': (395038, 2.1, 4.6, 0.5, 0, 0),
    'flame-burst-2': (395038, 5.75, 8.7, 0.5, 0, 0),
    'flame-burst-3': (447941, 0.03, 1.92, 0.4, 0, 0),
    'flame-loop': (395039, 4.0, 12.0, 0, 1.0, 0),
    'flame-roar-loop': (572395, 15.0, 20.3, 0, 0.8, 0),
    'taser-crackle-1': (265247, 0.21, 1.02, 0.05, 0, 0),
    'taser-crackle-2': (540012, 0.05, 1.52, 0.1, 0, 0),
    'taser-zap': (264779, 0.10, 0.38, 0.05, 0, 0),
    'arc-crackle-loop': (415960, 8.0, 16.0, 0, 1.0, 0),
    'arc-tesla-loop': (362975, 5.0, 15.0, 0, 1.5, 0),
    'arc-ladder': (367455, 3.0, 9.0, 0.8, 0, 0),
    'arc-strike': (403253, 7.4, 9.5, 0.15, 0, 0),
    'arc-crack': (403253, 4.82, 5.1, 0.05, 0, 0),
    # The shrine.
    'shrine-tracks-loop': (121531, 0.5, 8.0, 0, 1.0, 0),
    'shrine-tracks-engine-loop': (329800, 4.0, 12.5, 0, 1.2, 0),
    'shrine-engine-loop': (715171, 1.0, 15.0, 0, 2.0, 25),
    'shrine-engine-loop-2': (146326, 3.0, 21.0, 0, 2.0, 25),
    'armour-break-1': (587443, 7.97, 9.95, 0.4, 0, 0),
    'armour-break-2': (587443, 2.41, 4.1, 0.3, 0, 0),
    'armour-break-3': (587443, 10.8, 14.1, 0.5, 0, 0),
    # The fall.
    'collapse-burst': (721600, 0.05, 5.7, 1.2, 0, 0),
    'collapse-distant': (768369, 2.0, 8.0, 1.5, 0, 0),
    # The spider.
    'wet-scuttle-loop': (508165, 2.0, 18.0, 0, 1.5, 0),
    'wet-scuttle-bug-loop': (651488, 7.0, 17.0, 0, 1.0, 0),
    'wet-squelch-steps-loop': (834075, 73.0, 83.0, 0, 0.4, 0),
    'spider-steps': (408572, 0.2, 2.62, 0.1, 0, 0),
    'leg-snap-1': (211606, 3.86, 4.3, 0.08, 0, 0),
    'leg-snap-2': (413430, 0.0, 0.48, 0.08, 0, 0),
    'leg-snap-3': (524136, 0.8, 1.4, 0.2, 0, 0),
    'ram-impact-1': (237375, 0.38, 3.2, 1.0, 0, 0),
    'ram-impact-2': (592388, 0.0, 2.3, 0.5, 0, 0),
    'ram-impact-3': (244983, 0.0, 1.0, 0.3, 0, 0),
    # Choir-like, each from the uploader's own voice.
    'choir-hum-loop': (685680, 1.5, 12.5, 0, 2.0, 0),
    'choir-pad-loop': (783935, 2.0, 17.0, 0, 3.0, 0),
}

# A loop can start anywhere. Vorbis smears the very end of what it's given, so a held tone can click at the seam: this one starts where it doesn't, found by trying (samples).
ROTATE = {'choir-hum-loop': 59553}
# AAC at 128k overshoots this hit to +1.4 dBFS.
M4A_RATE = {'leg-snap-1': '192k'}


def cut(sid, a, b, fade, xf, hp):
    r, x = wavfile.read(os.path.join(SRC, f'{sid}.wav'))
    assert r == R
    x = (x.astype(np.float64) / 32768).reshape(len(x), -1)
    if hp:
        x = sosfiltfilt(butter(4, hp / (R / 2), 'high', output='sos'), x, axis=0)
    i, j = int(a * R), min(int(b * R), len(x))
    if xf:
        # A loop: what runs on past the end fades in under the start, equal power, so the last sample goes on into the first.
        n = int(xf * R)
        assert j + n <= len(x), sid
        out = x[i:j].copy()
        t = np.linspace(0, np.pi / 2, n, endpoint=False)[:, None]
        out[:n] = out[:n] * np.sin(t) + x[j:j + n] * np.cos(t)
        return out
    out = x[i:j].copy()
    n = int(0.003 * R)
    out[:n] *= np.linspace(0, 1, n)[:, None]
    n = int(fade * R)
    out[-n:] *= (np.cos(np.linspace(0, np.pi / 2, n)) ** 2)[:, None]
    return out


def loudness(path):
    e = subprocess.run(['ffmpeg', '-nostdin', '-hide_banner', '-i', path, '-af', 'ebur128=peak=true', '-f', 'null', '-'], capture_output=True, text=True).stderr
    tail = e[e.rindex('Summary:'):]
    return float(re.search(r'I:\s+(-?[\d.]+) LUFS', tail).group(1)), float(re.search(r'Peak:\s+(-?[\d.]+) dBFS', tail).group(1))


def write(path, x):
    wavfile.write(path, R, (np.clip(x, -1, 1) * 32767).astype(np.int16).squeeze())


ENCODE = """
import aud, sys
a = sys.argv[sys.argv.index('--') + 1:]
for src, dst, ch in zip(a[::3], a[1::3], a[2::3]):
    aud.Sound(src).write(dst, rate=44100, channels=aud.CHANNELS_STEREO if ch == '2' else aud.CHANNELS_MONO, format=aud.FORMAT_S16, container=aud.CONTAINER_OGG, codec=aud.CODEC_VORBIS, bitrate=128000 if ch == '2' else 80000, buffersize=4096)
"""


def main():
    os.makedirs(TMP, exist_ok=True)
    report = {}
    jobs = []
    for name, (sid, a, b, fade, xf, hp) in CUTS.items():
        x = cut(sid, a, b, fade, xf, hp)
        raw = os.path.join(TMP, name + '.raw.wav')
        write(raw, x)
        i, p = loudness(raw)
        gain = TARGET - i
        # Not past the ceiling, even if that leaves a sharp hit short of the target. On true peak, with room for what the encoders add to sharp sounds.
        gain = min(gain, CEILING - p)
        y = np.roll(x * 10 ** (gain / 20), -ROTATE.get(name, 0), axis=0)
        wav = os.path.join(TMP, name + '.wav')
        write(wav, y)
        jobs += [wav, os.path.join(OUT, name + '.ogg'), str(y.shape[1])]
        m = os.path.join(OUT, name + '.m4a')
        subprocess.run(['ffmpeg', '-nostdin', '-loglevel', 'error', '-y', '-i', wav, '-c:a', 'aac_at', '-b:a', M4A_RATE.get(name, '128k' if y.shape[1] == 2 else '96k'), '-movflags', '+faststart', m], check=True)
        report[name] = dict(source=sid, seconds=round(len(y) / R, 2), channels=int(y.shape[1]))
    enc = os.path.join(TMP, 'encode.py')
    with open(enc, 'w') as f:
        f.write(ENCODE)
    subprocess.run(['blender', '--background', '--factory-startup', '--python', enc, '--', *jobs], check=True, capture_output=True)
    for name, d in report.items():
        for ext in ('ogg', 'm4a'):
            path = os.path.join(OUT, f'{name}.{ext}')
            i, p = loudness(path)
            d[ext] = dict(lufs=i, peak=p, kb=os.path.getsize(path) // 1024)
        print(name, json.dumps(d))


if __name__ == '__main__':
    main()
