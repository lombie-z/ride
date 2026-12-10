"""The eye sheet (art/boss/ASSETS.md, spider_eye_atlas). No Blender in it: the eyes are the hive's own, drawn by flesh.ts's real stare() and over(), so the work's in
spider_eye_atlas.mjs. python3 art/boss/assets/spider_eye_atlas.py -> art/out/assets/spider_eye_atlas.png, .json, art/renders/assets/spider_eye_atlas.png"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
subprocess.run(['node', '--no-warnings', os.path.join(HERE, 'spider_eye_atlas.mjs'), *sys.argv[1:]], check=True)
