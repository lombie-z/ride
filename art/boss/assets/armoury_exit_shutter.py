"""armoury_exit_shutter: see art/boss/ASSETS.md's row; the geometry, its place in the room and its bake are in _armoury.py and _armoury_bake.py."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True
import _armoury as R  # noqa: E402

R.asset('armoury_exit_shutter')
