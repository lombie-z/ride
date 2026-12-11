"""A ride on video with the sparks' moments logged, then each moment cut into a run of frames (a flight, a segment lighting, the launch, the chrome city arriving), for checking motion for pops and late or abrupt moves.
usage: python3.14 spark-motion.py --name SPARK-motion [--tap] [--phone] [--port 3004] [--fps 12]
Output under ride-qc-out/NAME/: video.webm, events.txt, run-*.png (frames tiled, the view's lower right where the pod is)."""
import argparse, glob, os, subprocess, time
from PIL import Image
from playwright.sync_api import sync_playwright
from browser import OUT_ROOT, close_context, open_context
from spark import Bot

ap = argparse.ArgumentParser()
ap.add_argument('--name', default='SPARK-motion')
ap.add_argument('--tap', action='store_true')
ap.add_argument('--phone', action='store_true')
ap.add_argument('--port', type=int, default=3004)
ap.add_argument('--fps', type=int, default=12)
ap.add_argument('--max', type=float, default=70)
A = ap.parse_args()
OUT = os.path.join(OUT_ROOT, A.name)
os.makedirs(OUT, exist_ok=True)
for f in glob.glob(os.path.join(OUT, 'frame-*.png')) + glob.glob(os.path.join(OUT, 'run-*.png')): os.remove(f)
W, H = (390, 844) if A.phone else (1280, 720)
events = []
with sync_playwright() as p:
    ctx = open_context(p, W, H, touch=A.phone, dpr=1 if not A.phone else None, video_dir=OUT)
    t_ctx = time.time()
    page = ctx.pages[0]
    page.goto(f'http://localhost:{A.port}/', wait_until='domcontentloaded', timeout=180000)
    if not A.phone: page.mouse.move(640, 300)
    page.wait_for_function('() => window.__ride && window.__ride.spark', timeout=180000)
    b = Bot(ctx, page, A.phone)
    st = b.get_on()
    seen = dict(flight=0, lit=0, teach=False, launched=False, placed=False)
    last_tap = -9
    t0 = time.time()
    while time.time() - t0 < A.max + 60:
        st = b.st()
        if not st: continue
        vt = time.time() - t_ctx
        if st['flights'] > seen['flight']: events.append((vt, 'flight', st['time']))
        seen['flight'] = st['flights']
        if st['lit'] > seen['lit']: events.append((vt, 'lit', st['time']))
        seen['lit'] = st['lit']
        if st['teach'] >= 0 and not seen['teach']: events.append((vt, 'ghost', st['time']))
        seen['teach'] = st['teach'] >= 0
        if st['launched'] and not seen['launched']: events.append((vt, 'launch', st['time'])); seen['launched'] = True
        if st['placed'] and not seen['placed']: events.append((vt, 'placed', st['time'])); seen['placed'] = True
        if A.tap and st['target']['live'] and time.time() - last_tap > .4:
            b.tap(st['target']['x'], st['target']['y']); last_tap = time.time()
        if seen['placed'] and vt > events[-1][0] + 9: break
    video = page.video
    close_context(ctx)
    os.replace(video.path(), os.path.join(OUT, 'video.webm'))
open(os.path.join(OUT, 'events.txt'), 'w').write('\n'.join(f'{vt:.2f} {k} ride {t:.1f}' for vt, k, t in events))
print('\n'.join(f'{vt:.2f} {k} ride {t:.1f}' for vt, k, t in events))
vid = os.path.join(OUT, 'video.webm')
box = (0, 0, W, H - 88)
region = (int(W * .35), int((H - 88) * .25), int(W * .65), int((H - 88) * .75)) if not A.phone else (0, 120, W, H - 88 - 120)
runs = {}
for vt, k, t in events:
    runs.setdefault(k, []).append(vt)
def cut(label, vt, before, after, n):
    d = os.path.join(OUT, f'frame-{label}')
    os.makedirs(d, exist_ok=True)
    for f in glob.glob(d + '/*.png'): os.remove(f)
    x, y, w, h = region[0], region[1], region[2], region[3] if A.phone else region[3]
    subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{max(0, vt - before):.2f}', '-t', f'{before + after:.2f}', '-i', vid, '-vf', f'fps={A.fps},crop={w}:{h}:{x}:{y}', d + '/%03d.png'], check=False)
    fs = sorted(glob.glob(d + '/*.png'))[:n]
    if not fs: return
    ims = [Image.open(f).convert('RGB') for f in fs]
    iw, ih = ims[0].size
    sc = 480 / iw if iw > 480 else 1
    w2, h2 = int(iw * sc), int(ih * sc)
    cols = 6 if not A.phone else 8
    rows = (len(ims) + cols - 1) // cols
    sheet = Image.new('RGB', (w2 * cols, h2 * rows))
    for i, im in enumerate(ims): sheet.paste(im.resize((w2, h2), Image.LANCZOS), ((i % cols) * w2, (i // cols) * h2))
    path = os.path.join(OUT, f'run-{label}.png'); sheet.save(path); print(path)
# (The first of each kind: the first flight's the ghost's caught one, the second the first that's let go.)
if len(runs.get('flight', [])) > 0: cut('flight-first', runs['flight'][0], .3, 1.3, 24)
if len(runs.get('flight', [])) > 1: cut('flight-second', runs['flight'][1], .3, 1.9, 36)
if runs.get('launch'): cut('launch', runs['launch'][0], .3, 2.2, 36)
if runs.get('placed'): cut('placed', runs['placed'][0], .2, 4, 48)
