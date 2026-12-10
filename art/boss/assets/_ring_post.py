"""Puts the site's look on _ring_check.py's raw stills (fog to the arena's blue, bloom), and beside each the same at the scene's pixel and the user's image:
python3 art/boss/assets/_ring_post.py -> art/renders/assets/ring_road-<shot>.png, -px7.png, ring_road-<shot>-compare.png, as art/boss/sheet.py does."""
import json
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
OUT = os.path.join(ROOT, 'art', 'renders', 'assets')
RAW = os.path.join(OUT, 'ring_road_raw')
REF = os.path.join(ROOT, 'art', 'reference')
FOG = np.array([0.03, 0.05, 0.1])
F = ImageFont.truetype('/System/Library/Fonts/Menlo.ttc', 16)


def post(name):
    img = np.asarray(Image.open(os.path.join(RAW, name + '.png')).convert('RGB'), float) / 255.0
    f = np.asarray(Image.open(os.path.join(RAW, name + '-fog.png')).convert('L'), float)[..., None] / 255.0
    c = img * (1 - f * 0.85) + FOG * f * 0.85
    glow = np.clip(c - 0.55, 0, 1) * 2.0
    im = Image.fromarray((np.clip(glow, 0, 1) * 255).astype(np.uint8))
    g1 = np.asarray(im.filter(ImageFilter.GaussianBlur(5)), float) / 255.0
    g2 = np.asarray(im.filter(ImageFilter.GaussianBlur(24)), float) / 255.0
    return Image.fromarray((np.clip(c + g1 * 0.6 + g2 * 0.7, 0, 1) * 255).astype(np.uint8))


def pix(im, k=7):
    w, h = im.size
    return im.resize((w // k, h // k), Image.NEAREST).resize((w // k * k, h // k * k), Image.NEAREST)


meta = json.load(open(os.path.join(RAW, 'titles.json')))
want = sys.argv[1:] or list(meta)
for name in want:
    a = post(name)
    b = pix(a)
    a.save(os.path.join(OUT, f'ring_road-{name}.png'))
    b.save(os.path.join(OUT, f'ring_road-{name}-px7.png'))
    w, h = a.size
    ref = meta[name].get('ref')
    panels = [a, b]
    if ref:
        panels.append(Image.open(os.path.join(REF, ref + '.webp')).convert('RGB').resize((w, h)))
    sheet = Image.new('RGB', (w * len(panels), h + 26), (0, 0, 0))
    for i, p in enumerate(panels):
        sheet.paste(p, (i * w, 26))
    ImageDraw.Draw(sheet).text((8, 4), name + ': ' + meta[name]['title'] + ('  |  at pixel 7  |  ' + ref if ref else '  |  at pixel 7'), fill=(225, 232, 240), font=F)
    sheet.resize((sheet.size[0] * 2 // 3, sheet.size[1] * 2 // 3)).save(os.path.join(OUT, f'ring_road-{name}-compare.png'))
    print(name)
