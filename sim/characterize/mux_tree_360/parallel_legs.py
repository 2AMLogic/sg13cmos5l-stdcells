#!/usr/bin/env python3
"""`klt characterize --split-grid N` with the N fleet legs submitted at once.

klt runs a split cell's legs one after another (characterize_split.py). This
runs klt's own leg runner for all of them concurrently first, then lets the
unmodified code collect and merge: a leg whose testbench, request and collected
report are already on disk is reused under --resume. Decks, requests, fleet
jobs and the merge are klt's; only the submission order differs.

Run with the python that klt is installed in, with `characterize` arguments:

    <klt python> parallel_legs.py characterize <request> --backend batch \\
        --split-grid 7 --resume ... -o <dir> --lib <lib>

PARALLEL_LEGS_WIDTH (default 4) bounds the concurrent launches. A failed leg
(no fleet capacity) is retried until PARALLEL_LEGS_DEADLINE_S has elapsed.
Relies on klt internals, so it is tied to the klt version in the provenance.
"""
import concurrent.futures as futures
import os
import sys
import time

from klayout_tools import characterize, characterize_split as split
from klayout_tools.cli import main

_original = characterize.run_cell_legs


def run_cell_legs(**kw):
    width = int(os.environ.get("PARALLEL_LEGS_WIDTH", "4"))
    end = time.time() + float(os.environ.get("PARALLEL_LEGS_DEADLINE_S", "4500"))
    chunks = split.split_rows(kw["slew_count"], kw["split_grid"])

    def leg(k, rows):
        d = os.path.join(kw["work_dir"], f"grid-{k}")
        plan = kw["build_plan"](frozenset(rows))
        bench = os.path.join(d, "testbench.spice")
        while True:
            try:
                split.run_sim_leg(
                    testbench_path=bench, testbench_text=plan["netlist_text"],
                    sim_request=kw["build_request"](plan=plan, testbench_path=bench),
                    sim_request_path=os.path.join(d, "sim-request.json"),
                    sim_report_path=os.path.join(d, "sim-report.json"),
                    sim_dir=os.path.join(d, "sim"), backend=kw["backend"], resume=True,
                    **(kw["batch_shard"] or {}))
                print(f"leg {k} collected {time.strftime('%T')}", file=sys.stderr, flush=True)
                return
            except Exception as exc:  # reported, retried, re-raised at the deadline
                print(f"leg {k} failed: {str(exc)[:600]}", file=sys.stderr, flush=True)
                if time.time() > end:
                    raise
                time.sleep(30)

    with futures.ThreadPoolExecutor(width) as pool:
        for f in [pool.submit(leg, k, r) for k, r in enumerate(chunks, 1)]:
            f.result()
    return _original(**kw)


characterize.run_cell_legs = run_cell_legs

if __name__ == "__main__":
    sys.exit(main())
