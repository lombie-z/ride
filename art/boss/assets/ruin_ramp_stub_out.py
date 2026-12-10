"""ruin_ramp_stub_out: where a ramp tore off L2's outer edge: a tongue of ramp, its yellow kerbs and truss, the barrier's torn ends either side, filling the 18.75 degree gap the ramp left in L2's barrier.
Origin on the ring's axis at L2's top, centred on angle 0 (+X), so it's turned to that gap's centre."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _ruin as Z  # noqa: E402

Z.ramp_stub('ruin_ramp_stub_out', 516, inner=False, budget=800)
