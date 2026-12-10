"""ring_barrier_L1_out: see art/boss/ASSETS.md's Ring road group; built by _ringroad.py."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _ringroad  # noqa: E402

_ringroad.build('ring_barrier_L1_out')
