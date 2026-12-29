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

## Not done

1. Characterize the three corners, from the repository root:

   ```sh
   PDK_ROOT=<pdk root> <klt python> sim/characterize/mux_tree_2x_out/launch_legs.py \
       characterize sim/characterize/mux_tree_2x_out/requests/<tt|ff|ss>.request.json \
       --backend batch --wait-for-capacity 1800 --split-grid <2 for tt/ff, 4 for ss> \
       --timeout-s 3000 --resume --format json -o <scratch> --lib <scratch lib>
   ```

2. Add `records/s5l_mux4_1.tree2x.<corner>.lib` and `.provenance.json`
   (`compare.py` `sources()` lists the fields it reads).
3. Run `compare.py`, then write the recommendation here.

`--wait-for-capacity` above klt's 900 s launch timeout is safe **only** through
`launch_legs.py`, which raises `batch.launch_timeout_s`. With plain
`klt characterize` it can leave a job in an unknown-launch state
(`2AMLogic/klayout-tools#11835`).

Some SS launch refusals in the 2026-12-29 attempt also printed
`stale image for profile=cmos5l` (AMI `ami-0a289c4144fb85435`). The cause has
not been investigated.

## CI

`npm run check:ci` checks the requests, the variant netlist and the committed
placement record. The comparison test in `test_study.py` is skipped while there
is no `records/` directory and no comparison file. Once any of them exists it
runs `compare.py --check`, which needs all three corners.
