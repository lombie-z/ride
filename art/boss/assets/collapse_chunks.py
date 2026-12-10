"""collapse_chunks: 6 deck and rail chunks, separate nodes (collapse_chunk_1 to 6), each with its origin at its own centre, to fall with the deck segments: a big piece with its barrier and lit lamp,
deck with its lane line, a run of barrier, a wedge with its girder, a small slab, a bit of truss. Clip `collapse_chunks`, 3 s, under the ride's gravity from the nodes' rest: at 3 s they've dropped about 100 m,
L3 to the floor (L1's fall is over by 1.9 s). Each works alone. art/core's debris_set is the small stuff."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _ruin as Z  # noqa: E402

Z.collapse_chunks('collapse_chunks', budget=1200)
