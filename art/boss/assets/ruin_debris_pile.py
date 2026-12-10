"""ruin_debris_pile: what fell, a heap about 44 across on the pit's floor: slabs on end, snapped girders, bent rail. Origin at the floor, its centre. +Z up; any turn."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _ruin as Z  # noqa: E402

Z.debris_pile('ruin_debris_pile', 660, budget=600)
