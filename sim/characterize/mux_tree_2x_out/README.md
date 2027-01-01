# s5l_mux4_1: mux tree with a doubled output stage (issue #377) -- harness only

Everything here is **SIMULATED** (never measured) and **pre-layout**.

**No characterization record exists yet, and there is no recommendation.** On
2026-12-29 the batch fleet was at capacity and the TT, FF and SS runs did not
finish.

## Done

- `netlists/s5l_mux4_1.spice`: the #360 tree with `XMN10`-`XMN13` at 1480 nm
  and `XMP10`-`XMP13` at 2240 nm, two fingers each; `requests/` per corner.
- `functional/results.json`: 64 of 64 input states match at TT, FF and SS.
- `placement/results.json` (scratch only, DRC and LVS not run): the 2x tree did
  not place in any of the four trials. With the upstream `stage_order` settings
  the diagnostic is `the maze-routed plan draws one finger width per strip`. The
  same settings place the 1x tree at 16.8 um with upstream's GDS sha256.

In all four 2x trials the generator also drew both devices of the S1 inverter
with two fingers, where the simulated netlist uses one (`netlist_differences`
in `placement/results.json`). The trials therefore did not place exactly the
simulated circuit, and they do not show whether a one-finger S1 inverter would
change the result.

## Replay the December 29 placement trials

Run `python3 -I sim/characterize/mux_tree_2x_out/placement/try_place.py --check`
from the repository root. The four `library` trials use the [archived rail-tap
settings](placement/library_rail_tap_config.json) from
`layout/sg13cmos5l-cells.config.json` at `9603e8c`, the original study commit.
The snapshot keeps the process and layout blocks, omitting comments, citations
and the NAND output-stage overrides. The four `upstream` trials use the
[upstream MUX4 settings](placement/upstream_mux4_config.json), which also
supply the cell and optional `stage_order` for both sets.

These trials predate the tap-column layout. With the tap column enabled,
the pinned generator rejects `stage_order` before it checks gate pitch or
finger width. Keep any tap-column trials in a separate record.

## Not done

1. From the repository root, load the environment from `scripts/setup-env.sh`
   and set a scratch directory. Run the launcher once for each of `tt`, `ff`
   and `ss`.

   ```sh
   source .cache/env.sh
   study=sim/characterize/mux_tree_2x_out
   scratch=$(mktemp -d)
   corner=tt
   .venv/bin/python "$study/launch_legs.py" "$study/requests/$corner.request.json" \
       --scratch "$scratch" > "$scratch/$corner.characterize.json"
   ```

   The launcher uses two parallel legs at TT and FF and four at SS, with a
   600 s capacity wait per leg. Each batch job ships the model library, its
   dependencies and the submitter's PSP103 OSDI binary. Use the Linux x86-64
   OSDI build compatible with the fleet's ngspice.

   Keep the same scratch directory when retrying. The launcher stores leg
   reports and `characterized.lib` under a fingerprint of the request, circuit
   and staged model files. Changed inputs select a new directory. The
   characterization report gives the Liberty path.

2. Add `records/s5l_mux4_1.tree2x.<corner>.lib` and `.provenance.json`
   (`compare.py` `sources()` lists the fields it reads). Use each grid leg's
   `sim-report.json` to record the worker tool versions, job ID and staged
   model hashes. The source hash of the model library is in
   `environment.staged_model_inputs`.
3. Run `compare.py`, then write the recommendation here.

The pinned klt 0.10.9 gives each launch command a fixed 900 s. A launch
that outlasts it can leave a job in an unknown-launch state
(`2AMLogic/klayout-tools#11835`).

Some SS launch refusals in the 2026-12-29 attempt also printed
`stale image for profile=cmos5l` (AMI `ami-0a289c4144fb85435`). The cause has
not been investigated.

## CI

`npm run check:ci` checks the requests, the variant netlist, the archived
placement settings and the committed trial record without rerouting. The
comparison test in `test_study.py` is skipped while there
is no `records/` directory and no comparison file. Once any of them exists it
runs `compare.py --check`, which needs all three corners.

With the pinned klt environment, run the offline launch regressions with
`.venv/bin/python -m unittest sim.characterize.mux_tree_2x_out.test_study.BatchLaunchTest`.
They use fixture files and build batch job specifications locally.
