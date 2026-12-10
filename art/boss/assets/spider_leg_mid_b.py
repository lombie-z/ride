"""One of the spider's legs (art/boss/ASSETS.md; how it's built and what's on its nodes: _spider.py). blender --background --factory-startup --python art/boss/assets/spider_leg_mid_b.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _spider  # noqa: E402

_spider.leg('spider_leg_mid_b')
