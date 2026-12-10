"""After _alarm_shot.py, in plain python3: the site's bloom, roughly; the scene's pixel, as the site draws it (the post at 1/7, bloom after); the image beside it.

  python3 art/boss/assets/_alarm_post.py gate,trap,void
"""
import os
import sys

import numpy as np
from PIL import Image, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
ST = os.path.join(ROOT, 'art', 'renders', 'assets')
REF = {'gate': 'concept-boss-alarm-run', 'trap': 'concept-boss-alarm-run', 'void': 'concept-boss-alarm-run'}


def bloom(im, amount=0.9):
    a = np.asarray(im.convert('RGB'), np.float32) / 255
    hi = np.clip(a - 0.45, 0, 1) * 1.6
    src = Image.fromarray((hi * 255).astype(np.uint8))
    g = sum(np.asarray(src.filter(ImageFilter.GaussianBlur(r)), np.float32) / 255 * k for r, k in ((6, 0.5), (18, 0.6), (48, 0.5)))
    return Image.fromarray((np.clip(a + g * amount, 0, 1) * 255).astype(np.uint8))


for name in (sys.argv[1] if len(sys.argv) > 1 else 'gate').split(','):
    p = os.path.join(ST, f'alarm_shot-{name}.raw.png')
    if not os.path.exists(p):
        continue
    im = Image.open(p).convert('RGB')
    W, H = im.size
    bloom(im).save(os.path.join(ST, f'alarm_shot-{name}.png'))
    small = im.resize((W // 7, H // 7), Image.NEAREST)
    bloom(small.resize((W, H), Image.NEAREST)).save(os.path.join(ST, f'alarm_shot-{name}-px7.png'))
    rf = REF.get(name)
    if rf:
        ref = Image.open(os.path.join(ROOT, 'art', 'reference', rf + '.webp')).convert('RGB').resize((W, int(W * 941 / 1672)))
        sheet = Image.new('RGB', (W * 2, H * 2))
        sheet.paste(ref, (0, 0))
        sheet.paste(ref.resize((W // 7, ref.size[1] // 7), Image.NEAREST).resize(ref.size, Image.NEAREST), (0, H))
        sheet.paste(Image.open(os.path.join(ST, f'alarm_shot-{name}.png')), (W, 0))
        sheet.paste(Image.open(os.path.join(ST, f'alarm_shot-{name}-px7.png')), (W, H))
        sheet.save(os.path.join(ST, f'alarm_shot-{name}-ref.png'))
    os.remove(p)
