"""Contact sheets from a run's video, to look over a stretch of it at a glance, the time on each frame.
usage: sheets.py out/NAME/video.webm [--from 200 --to 260] [--fps 2] [--cols 6 --rows 4] [--width 320] [--tag two]  ->  out/NAME/sheets/TAG-01.png ..."""
import argparse, glob, os, subprocess, tempfile
from PIL import Image, ImageDraw

ap = argparse.ArgumentParser()
ap.add_argument('video')
ap.add_argument('--from', dest='a', type=float, default=0)
ap.add_argument('--to', dest='b', type=float, default=0)
ap.add_argument('--fps', type=float, default=2)
ap.add_argument('--cols', type=int, default=6)
ap.add_argument('--rows', type=int, default=4)
ap.add_argument('--width', type=int, default=320)
ap.add_argument('--tag', default='all')
A = ap.parse_args()
out = os.path.join(os.path.dirname(os.path.abspath(A.video)), 'sheets')
os.makedirs(out, exist_ok=True)
with tempfile.TemporaryDirectory() as tmp:
    cmd = ['ffmpeg', '-v', 'error', '-y']
    if A.a: cmd += ['-ss', str(A.a)]
    if A.b: cmd += ['-to', str(A.b)]
    cmd += ['-i', A.video, '-vf', f'fps={A.fps},scale={A.width}:-1:flags=neighbor', os.path.join(tmp, '%05d.png')]
    subprocess.run(cmd, check=True)
    frames = sorted(glob.glob(os.path.join(tmp, '*.png')))
    per = A.cols * A.rows
    made = []
    for n in range(0, len(frames), per):
        ims = [Image.open(f).convert('RGB') for f in frames[n:n + per]]
        w, h = ims[0].size
        sheet = Image.new('RGB', (w * A.cols, h * ((len(ims) + A.cols - 1) // A.cols)))
        d = ImageDraw.Draw(sheet)
        for i, im in enumerate(ims):
            x, y = (i % A.cols) * w, (i // A.cols) * h
            sheet.paste(im, (x, y))
            t = A.a + (n + i) / A.fps
            label = f'{int(t // 60)}:{t % 60:04.1f}'
            d.rectangle((x, y, x + 6 * len(label) + 4, y + 12), fill=(0, 0, 0))
            d.text((x + 2, y), label, fill=(255, 255, 255))
        name = os.path.join(out, f'{A.tag}-{n // per + 1:02d}.png')
        sheet.save(name)
        made.append(name)
print('\n'.join(made))
