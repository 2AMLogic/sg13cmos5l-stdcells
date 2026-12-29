# s5l_mux4_1: mux tree with a doubled output stage (issue #377) -- INCOMPLETE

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

`compare.py --check` and the comparison test in `test_study.py` are already
listed in `scripts/check_design_rtl.sh`; they **fail until step 3 is done**.
