"""Bloom, the pixel and the comparison sheets on _reliquary_stills.py's frames: python3 art/boss/assets/_reliquary_post.py <indir> <outdir>"""
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

IN = sys.argv[1]
OUT = sys.argv[2] if len(sys.argv) > 2 else IN
os.makedirs(OUT, exist_ok=True)
REF = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'reference'))
F = ImageFont.truetype('/System/Library/Fonts/Menlo.ttc', 18)


def load(n):
    return Image.open(os.path.join(IN, n + '.png')).convert('RGB')


def post(im, r1, r2, k1=0.55, k2=0.55):
    a = np.asarray(im, float) / 255.0
    g = np.clip(a - 0.55, 0, 1) * 2.0
    gi = Image.fromarray((g * 255).astype(np.uint8))
    g1 = np.asarray(gi.filter(ImageFilter.GaussianBlur(r1)), float) / 255.0
    g2 = np.asarray(gi.filter(ImageFilter.GaussianBlur(r2)), float) / 255.0
    return Image.fromarray((np.clip(a + g1 * k1 + g2 * k2, 0, 1) * 255).astype(np.uint8))


def label(im, t):
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, 9 + 11 * len(t), 26), fill=(0, 0, 0))
    d.text((6, 3), t, fill=(240, 235, 210), font=F)
    return im


def ex(n):
    return os.path.exists(os.path.join(IN, n + '.png'))


def full(n, s=5, b=22):
    return post(load(n), s, b)


# Each full still with its bloom.
for n in ('turn_back', 'turn_backq', 'turn_side', 'turn_frontq', 'turn_front', 'close_niche', 'ride', 'b32', 'b32_lane'):
    if ex(n):
        full(n).save(os.path.join(OUT, n + '.png'))
# The turnaround.
ns = [n for n in ('turn_back', 'turn_backq', 'turn_side', 'turn_frontq', 'turn_front') if ex(n)]
if ns:
    ims = [Image.open(os.path.join(OUT, n + '.png')) for n in ns]
    W, H = ims[0].size
    s = Image.new('RGB', (W * len(ims), H))
    for i, im in enumerate(ims):
        s.paste(im, (i * W, 0))
    s = s.resize((s.width * 3 // 4 // 1, s.height * 3 // 4), Image.LANCZOS)
    s.save(os.path.join(OUT, 'turnaround.png'))
# The sheet: the user's above, the export under, the same scale.
if ex('sheet_back'):
    ref = Image.open(os.path.join(REF, 'concept-boss-reliquary-sheet.webp')).convert('RGB')
    s = Image.new('RGB', (1536, 2048 + 8), (0, 0, 0))
    s.paste(ref, (0, 0))
    bg = (43, 42, 47)
    row = Image.new('RGB', (1536, 1024), bg)
    for i, n in enumerate(('sheet_back', 'sheet_side', 'sheet_front')):
        im = load(n)
        a = np.asarray(im, float)
        # (Rendered without its world's road: the dark ground keyed to the sheet's grey.)
        row.paste(post(im, 4, 14), (i * 512, 0))
    s.paste(row, (0, 1032))
    label(s, 'YOURS')
    d = ImageDraw.Draw(s)
    d.rectangle((0, 1032, 90, 1058), fill=(0, 0, 0))
    d.text((6, 1035), 'EXPORT', fill=(240, 235, 210), font=F)
    s.save(os.path.join(OUT, 'sheet_compare.png'))
# The image's framing, the user's above.
if ex('ride'):
    ref = Image.open(os.path.join(REF, 'concept-boss-reliquary-ride.webp')).convert('RGB')
    a = ref.resize((1254, 706), Image.LANCZOS)
    b = Image.open(os.path.join(OUT, 'ride.png')).resize((1254, 706), Image.LANCZOS)
    k = 7
    # (At the pixel: scene's block on the shot's own size.)
    px = Image.open(os.path.join(OUT, 'ride.png'))
    px = px.resize((px.width // 7, px.height // 7), Image.NEAREST).resize((1254, 706), Image.NEAREST)
    s = Image.new('RGB', (1254 * 2 + 8, 706 * 2 + 8))
    s.paste(label(a, 'YOURS'), (0, 0))
    s.paste(label(b, 'EXPORT'), (1262, 0))
    r2 = ref.resize((ref.width // 7, ref.height // 7), Image.NEAREST).resize((1254, 706), Image.NEAREST)
    s.paste(label(r2, 'YOURS, 1/7'), (0, 714))
    s.paste(label(px, 'EXPORT, 1/7'), (1262, 714))
    s.save(os.path.join(OUT, 'ride_compare.png'))
# In motion, at the pixel: the frames drawn at 1/7 with no smoothing, then bloomed at that size.
for nm in ('b32', 'b32_lane', 'b45', 'b20'):
    fs = [f'{nm}_f{i}' for i in range(8)]
    if not all(ex(f) for f in fs):
        continue
    ims = []
    for f in fs:
        im = post(load(f), 0.8, 3.0, 0.6, 0.6)
        ims.append(im.resize((im.width * 7, im.height * 7), Image.NEAREST))
    ims[0].save(os.path.join(OUT, nm + '-px7.png'))
    W, H = ims[0].size
    s = Image.new('RGB', (W * 2 + 8, H * 2 + 8))
    for i, im in enumerate(ims[:4]):
        s.paste(label(im.copy(), f'{nm} frame {i}, drawn at 1/7'), ((i % 2) * (W + 8), (i // 2) * (H + 8)))
    s.save(os.path.join(OUT, nm + '-px7-motion.png'))


# The wreck and the copy, if they've been drawn.
W_IN = sys.argv[3] if len(sys.argv) > 3 else None
if W_IN:
    def wl(n):
        return Image.open(os.path.join(W_IN, n + '.png')).convert('RGB')
    ws = {n: post(wl(n), 5, 22) for n in ('w_ride', 'w_stop', 'w_far', 'w_side', 'w_q', 'w_q2', 'w_top', 'copy_close', 'copy_side', 'copy_back') if os.path.exists(os.path.join(W_IN, n + '.png'))}
    for n, im in ws.items():
        im.save(os.path.join(OUT, n + '.png'))
    if 'w_ride' in ws:
        ref = Image.open(os.path.join(REF, 'concept-boss-stage2.webp')).convert('RGB').resize((1254, 706), Image.LANCZOS)
        b = ws['w_ride'].resize((1254, 706), Image.LANCZOS)
        px = ws['w_ride']
        px = px.resize((px.width // 7, px.height // 7), Image.NEAREST).resize((1254, 706), Image.NEAREST)
        s = Image.new('RGB', (1254 * 2 + 8, 706 * 2 + 8))
        s.paste(label(ref, 'YOURS'), (0, 0))
        s.paste(label(b, 'EXPORT'), (1262, 0))
        s.paste(label(ws['w_q'].resize((1254, 706), Image.LANCZOS), 'three-quarter'), (0, 714))
        s.paste(label(px, 'EXPORT, 1/7'), (1262, 714))
        s.save(os.path.join(OUT, 'wreck_compare.png'))
    fs = [f'w_far_f{i}' for i in range(4)]
    if all(os.path.exists(os.path.join(W_IN, f + '.png')) for f in fs):
        ims = [post(wl(f), 0.8, 3.0, 0.6, 0.6) for f in fs]
        ims = [im.resize((im.width * 7, im.height * 7), Image.NEAREST) for im in ims]
        ims[0].save(os.path.join(OUT, 'w_far-px7.png'))
    if 'copy_close' in ws:
        s = Image.new('RGB', (1280 * 3, 720))
        for i, n in enumerate(('copy_close', 'copy_side', 'copy_back')):
            s.paste(ws[n], (i * 1280, 0))
        s.save(os.path.join(OUT, 'copy_all.png'))
# Panels off.
if ex('broken2'):
    s = Image.new('RGB', (3000, 1000))
    for i, n in enumerate(('broken2', 'broken3', 'broken4')):
        s.paste(post(load(n), 4, 18), (i * 1000, 0))
    s.save(os.path.join(OUT, 'broken.png'))
