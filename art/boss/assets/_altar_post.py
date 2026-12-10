"""Plain python3: puts the sheet's look on _altar_stills.py's raw stills, the same at the scene's pixel, beside the user's image; and lays out the turnaround.

    python3 art/boss/assets/_altar_post.py [tag] [raw dir]
"""
import glob
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
TAG = ('-' + sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1] else ''
RAW = os.path.join(sys.argv[2] if len(sys.argv) > 2 else '/tmp', 'altar_raw')
OUT = os.path.join(ROOT, 'art', 'renders', 'assets')
REF = os.path.join(ROOT, 'art', 'reference')
FOG = np.array([0.03, 0.05, 0.1])
REFS = {'arena': 'concept-boss-arena.webp', 'ride': 'concept-boss-ride.webp', 'taser': 'concept-boss-arena.webp'}


def post(name):
    img = np.asarray(Image.open(os.path.join(RAW, name + '.png')).convert('RGB'), float) / 255.0
    f = np.asarray(Image.open(os.path.join(RAW, name + '-fog.png')).convert('L'), float)[..., None] / 255.0
    c = img * (1 - f * 0.85) + FOG * f * 0.85
    glow = np.clip(c - 0.55, 0, 1) * 2.0
    im = Image.fromarray((np.clip(glow, 0, 1) * 255).astype(np.uint8))
    g1 = np.asarray(im.filter(ImageFilter.GaussianBlur(5)), float) / 255.0
    g2 = np.asarray(im.filter(ImageFilter.GaussianBlur(24)), float) / 255.0
    return Image.fromarray((np.clip(c + g1 * 0.6 + g2 * 0.7, 0, 1) * 255).astype(np.uint8))


def px7(im):
    a = np.asarray(im)
    H, W = a.shape[:2]
    # (Nearest, as the scene's 1/7 buffer is: a block's middle sample.)
    return Image.fromarray(a[np.ix_(np.minimum((np.arange(H) // 7) * 7 + 3, H - 1), np.minimum((np.arange(W) // 7) * 7 + 3, W - 1))])


for p in sorted(glob.glob(os.path.join(RAW, f'*{TAG}-fog.png'))):
    name = os.path.basename(p)[:-8]
    if TAG == '' and '-' in name:
        continue
    im = post(name)
    base = name[:-len(TAG)] if TAG else name
    im.save(os.path.join(OUT, f'altar_{name}.png'))
    small = px7(im)
    small.save(os.path.join(OUT, f'altar_{name}-px7.png'))
    if base in REFS and base != 'taser':
        ref = Image.open(os.path.join(REF, REFS[base])).convert('RGB').resize(im.size, Image.LANCZOS)
        sheet = Image.new('RGB', (im.width * 2, im.height * 2))
        sheet.paste(ref, (0, 0))
        sheet.paste(px7(ref), (0, im.height))
        sheet.paste(im, (im.width, 0))
        sheet.paste(small, (im.width, im.height))
        ImageDraw.Draw(sheet).text((8, 8), "user's image (top), at pixel 7 (below); the piece on the right", fill=(230, 235, 240))
        sheet.save(os.path.join(OUT, f'altar_{name}-vs.png'))
    print(name)

turn = sorted(glob.glob(os.path.join(RAW, f'turn[0-9]{TAG}.png')))
if turn:
    ims = [Image.open(p).convert('RGB') for p in turn]
    w, h = ims[0].size
    sheet = Image.new('RGB', (w * len(ims), h * 2))
    for i, im in enumerate(ims):
        sheet.paste(im, (i * w, 0))
        sheet.paste(px7(im), (i * w, h))
    sheet.save(os.path.join(OUT, f'altar_turnaround{TAG}.png'))
    print('turnaround')
