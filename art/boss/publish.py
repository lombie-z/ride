"""Puts the boss on the site: python3 art/boss/publish.py [lite] (after BOSS_ASSETS=1 blender ... art/boss/blockout.py -- publish, which writes run.glb and arena.glb).
Copies what moves on its own (art/out/assets) and the road to public/models/boss, and the FX sheets to public/textures/boss, the sounds to public/audio/boss."""
import glob
import os
import shutil

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
ASSETS = os.path.join(ROOT, 'art', 'out', 'assets')
SITE = os.path.join(ROOT, 'public', 'models', 'boss')
MOVING = [
    'reliquary', 'reliquary_halo', 'rider_copy', 'rider_thin', 'boss_hands', 'weapon_fire', 'weapon_taser', 'collapse_chunks',
    'spider_body', 'spider_leg_front', 'spider_leg_mid_a', 'spider_leg_mid_b', 'spider_leg_back', 'spider_stump',
]
os.makedirs(SITE, exist_ok=True)
for name in MOVING:
    for suffix in ('.glb', '.lite.glb'):
        src = os.path.join(ASSETS, name + suffix)
        if os.path.exists(src):
            shutil.copyfile(src, os.path.join(SITE, name + suffix))
        elif suffix == '.glb':
            print('MISSING', name)
shutil.copyfile(os.path.join(ROOT, 'art', 'out', 'boss-road.json'), os.path.join(SITE, 'road.json'))
for name in ('spider_eye_atlas.png', 'spider_eye_atlas.json'):
    shutil.copyfile(os.path.join(ASSETS, name), os.path.join(SITE, name))
for folder, pattern, into in (('art/boss/fx', '*.png', 'public/textures/boss'), ('art/audio/boss', '*.ogg', 'public/audio/boss'), ('art/audio/boss', '*.m4a', 'public/audio/boss')):
    os.makedirs(os.path.join(ROOT, into), exist_ok=True)
    for src in glob.glob(os.path.join(ROOT, folder, pattern)):
        if os.path.basename(src) != 'contact.png':
            shutil.copyfile(src, os.path.join(ROOT, into, os.path.basename(src)))
total = sum(os.path.getsize(p) for p in glob.glob(os.path.join(SITE, '*')))
print('public/models/boss', round(total / 1e6, 1), 'MB')
