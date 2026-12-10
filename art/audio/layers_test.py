"""A test set of music layers for `?layers=test` (dev only; lib/music-layers.ts), cut from the zones' own stems: one of each kind of context, of 1, 2 and 4
loops, with each pass of a longer one at its own level so art/qc/layers.py can tell which is playing. Written to public/audio/layers/test/, which git ignores.
Lengths are the loop's, rounded to a frame, as the recorder's are: some come out a frame short of where they go round, which is the case the game has to take.

usage: <venv>/bin/python art/audio/layers_test.py [--stems art/audio/hydrasynth/stems]   (the venv with numpy: .claude/skills/sound-design)"""
import argparse, json, os, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..', '..'))
sys.path.insert(0, os.path.join(ROOT, '.claude', 'skills', 'sound-design', 'scripts'))
import numpy as np
import audio_tools

RATE = 48000
# Each zone's loop (s), as lib/music.ts TRACKS.
LOOP = {'green': 24, 'chrome': 32 * 60 / 95, 'hive': 32 * 60 / 110, 'desert': 28 * 60 / 125, 'core': 32 * 60 / 140}
# File: the stem, and each pass's level.
FILES = {
    'green-bell': ('green_bell_v1', [1]),
    'chrome-glass': ('chrome_glass_v1', [1]),
    'chrome-pad-2x': ('chrome_pad_v1', [1, .5]),
    'hive-voice': ('hive_voice_v1', [1]),
    'desert-data': ('desert_data_v1', [1]),
    'core-lead': ('core_lead_v1', [1]),
    'core-brass': ('core_brass_v1', [1]),
    'core-brass-4x': ('core_brass_v1', [1, .75, .5, .25]),
    'core-bass-2x': ('core_bass_v1', [1, .5]),
}
# Context: the file it plays.
LAYERS = [
    ('green:boost', 'green-bell'), ('chrome', 'chrome-glass'), ('chrome:boost', 'chrome-pad-2x'), ('hive:boost', 'hive-voice'), ('desert:boost', 'desert-data'),
    ('core:boost', 'core-lead'), ('core:lab', 'core-brass-4x'), ('door', 'core-bass-2x'),
    ('boss:run', 'core-lead'), ('boss:armoury', 'core-brass'), ('boss:one', 'core-bass-2x'), ('boss:two', 'core-lead'),
    ('boss:collapse', 'core-brass'), ('boss:three', 'core-brass-4x'), ('boss:ending', 'core-lead'),
]

ap = argparse.ArgumentParser()
ap.add_argument('--stems', default=os.path.join(HERE, 'hydrasynth', 'stems'))
A = ap.parse_args()
out = os.path.join(ROOT, 'public', 'audio', 'layers', 'test')
os.makedirs(out, exist_ok=True)
frames = {}
with tempfile.TemporaryDirectory() as tmp:
    for name, (stem, passes) in FILES.items():
        x, rate = audio_tools.read(os.path.join(A.stems, stem + '.wav'))
        assert rate == RATE, (stem, rate)
        zone = stem.split('_')[0]
        n = round(len(passes) * LOOP[zone] * RATE)
        y = np.concatenate([x * level for level in passes])
        # (To the frame: cut, or its own start again.)
        y = np.concatenate([y, y[:max(0, n - len(y))]])[:n]
        wav = os.path.join(tmp, name + '.wav')
        audio_tools.write(wav, y, RATE)
        report = audio_tools.encode(wav, os.path.join(out, name))
        os.remove(os.path.join(out, name + '.report.json'))
        got = report['files'][name + '.ogg']['decoded_frames_ffmpeg']
        assert got == n, f'{name}: Opus decodes to {got} frames, not {n}'
        frames[name] = (n, len(passes), zone)
        print(f'{name}: {n} frames, {len(passes)} of {zone}')
manifest = {'version': 1, 'sampleRate': RATE, 'layers': [
    {'id': 'test-' + context.replace(':', '-'), 'context': context, 'zone': frames[f][2], 'file': 'layers/test/' + f, 'frames': frames[f][0], 'times': frames[f][1], 'gain': 1.0, 'name': f}
    for context, f in LAYERS]}
with open(os.path.join(out, 'manifest.json'), 'w') as f:
    json.dump(manifest, f, indent=2)
print(f'{len(LAYERS)} layers in {out}')
