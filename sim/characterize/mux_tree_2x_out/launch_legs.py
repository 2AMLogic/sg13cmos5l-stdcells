#!/usr/bin/env python3
"""../mux_tree_360/parallel_legs.py with a longer per-launch timeout (issue #377).

On a busy fleet a paid launch can outlast klt's default 900 s, after which klt
will not relaunch the job. This sets `request.batch.launch_timeout_s` on each
leg's sim request (LAUNCH_TIMEOUT_S, default 3000). It changes no deck, grid or
model. Relies on the same klt internals as parallel_legs.py.

    <klt python> launch_legs.py characterize <request> --backend batch ...
"""
import os
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "mux_tree_360"))
from klayout_tools import characterize_split as split  # noqa: E402

_run_sim_leg = split.run_sim_leg


def run_sim_leg(*args, **kw):
    request = kw["sim_request"]
    batch = dict(request.get("batch") or {},
                 launch_timeout_s=float(os.environ.get("LAUNCH_TIMEOUT_S", "3000")))
    return _run_sim_leg(*args, **dict(kw, sim_request=dict(request, batch=batch)))


split.run_sim_leg = run_sim_leg

import parallel_legs  # noqa: E402  (patches characterize.run_cell_legs)

if __name__ == "__main__":
    sys.exit(parallel_legs.main())
