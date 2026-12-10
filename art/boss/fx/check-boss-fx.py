"""Contact strips over the dark they'll sit on, each at 1/7 beside it, and the numbers: seam, steps, edges. Prints them and writes qa.json beside the sheets.

    python3 -I art/boss/fx/check-boss-fx.py <contact sheet out> [names...]
"""
import json
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
F = 128
# (ramp of density to colour: dark, mid, hot), the dark behind, additive?, stretched card (w, h), a loop?
USE = {
    'arc-crackle': (((30, 60, 200), (90, 140, 255), (235, 242, 255)), (10, 13, 22), True, (3, 1), True),
    'arc-burst': (((30, 60, 200), (90, 140, 255), (235, 242, 255)), (10, 13, 22), True, (1, 1), True),
    'arc-strike': (((30, 60, 200), (90, 140, 255), (235, 242, 255)), (10, 13, 22), True, (1, 2), False),
    'flame-stream': (((150, 30, 6), (255, 120, 24), (255, 232, 170)), (22, 8, 8), True, (2, 1), True),
    'candle-flame': (((170, 60, 10), (255, 150, 40), (255, 240, 200)), (18, 14, 10), True, (1, 1), True),
    'sparks-burst': (((200, 50, 10), (255, 140, 40), (255, 240, 200)), (16, 10, 10), True, (1, 1), False),
    'sparks-grind': (((200, 50, 10), (255, 140, 40), (255, 240, 200)), (16, 10, 10), True, (2, 1), True),
    'steam-jet': (((200, 214, 240), (200, 214, 240), (200, 214, 240)), (14, 14, 18), False, (2, 1), False),
    'dust-burst': (((130, 134, 142), (130, 134, 142), (130, 134, 142)), (22, 26, 34), False, (1, 1), False),
    'debris-fall': (((10, 11, 14), (10, 11, 14), (10, 11, 14)), (70, 86, 110), False, (1, 2), True),
    'wax-drips': (((232, 220, 184), (232, 220, 184), (232, 220, 184)), (30, 24, 18), False, (1, 1), True),
    'sinew-drips': (((70, 6, 8), (70, 6, 8), (70, 6, 8)), (70, 86, 110), False, (1, 1), True),
}


def frames(name):
    a = np.asarray(Image.open(os.path.join(HERE, name + '.png')).convert('L'), np.uint8)
    assert a.shape == (1024, 1024), name
    return np.stack([a[(i // 8) * F:(i // 8 + 1) * F, (i % 8) * F:(i % 8 + 1) * F] for i in range(64)])


def paint(f, use, w=None):
    ramp, bg, add, card, _ = use
    d = f.astype(np.float32)[..., None] / 255
    r = np.array(ramp, np.float32)
    t = d * 2
    col = np.where(t < 1, r[0] + (r[1] - r[0]) * t, r[1] + (r[2] - r[1]) * (t - 1))
    bgc = np.array(bg, np.float32)
    out = bgc + col * d if add else bgc * (1 - d) + col * d
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))


def main():
    out = sys.argv[1]
    names = sys.argv[2:] or list(USE)
    W = 8 * 130 + 40 + 130
    rows = []
    qa = {}
    for name in names:
        fr = frames(name)
        step = np.abs(np.diff(fr.astype(np.int16), axis=0)).mean((1, 2))
        seam = float(np.abs(fr[0].astype(np.int16) - fr[63]).mean())
        r = np.arange(F)
        e = np.minimum(r, F - 1 - r)
        dist = np.minimum.outer(e, e)
        qa[name] = {'kb': os.path.getsize(os.path.join(HERE, name + '.png')) // 1024, 'seam': round(seam, 2), 'mean_step': round(float(step.mean()), 2),
                    'range': [round(float(step.min()), 2), round(float(step.max()), 2)], 'outer4_max': int(fr[:, dist < 4].max()), 'first_lit': int(dist[(fr > 0).any(0)].min()) if (fr > 0).any() else None,
                    'mean_density': round(float(fr.mean()) / 255, 3), 'last_frame_max': int(fr[63].max())}
        print(name, qa[name])
        use = USE[name]
        row = Image.new('RGB', (W, 150), (0, 0, 0))
        ImageDraw.Draw(row).text((2, 1), name, fill=(255, 255, 255))
        pick = np.linspace(0, 63, 8).astype(int)
        for j, i in enumerate(pick):
            row.paste(paint(fr[i], use), (j * 130, 18))
        # One busy frame at 1/7 of its size on a card a little over a metre to the pixel, blown back up: what pixel 7 leaves of it.
        i = int(np.argmax(fr.mean((1, 2))))
        small = paint(fr[i], use).resize((18, 18), Image.BOX).resize((126, 126), Image.NEAREST)
        row.paste(small, (8 * 130 + 40, 18))
        rows.append(row)
    S = Image.new('RGB', (W, 150 * len(rows)))
    for j, r in enumerate(rows):
        S.paste(r, (0, j * 150))
    S.save(out)
    if len(names) == len(USE):
        json.dump(qa, open(os.path.join(HERE, 'qa.json'), 'w'), indent=1)


main()
