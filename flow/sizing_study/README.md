# Unit-width study (issue #359)

What smaller unit devices would save in area, and cost in delay. Only
`process.unit_n_nm` / `unit_p_nm` change, in memory; every view goes into a new
record under `records/`. No committed netlist, GDS, LEF, Liberty record, config
value or spec row is changed. **Delays are simulated and ratios are preliminary
synthesis results**, nothing here is measured, and the resized layouts have had
**no DRC, LVS or extraction**.

The record is [`records/20261229-2824b9f/RECORD.md`](records/20261229-2824b9f/RECORD.md);
the recommendation is the proposed decision record
[`0014`](../../spec/decision-records/0014-unit-device-width.md).

| in a record | what |
|---|---|
| `study.json`, `RECORD.md` | placement per cell and pair, the common cell sets, finger-count differences, results |
| `pairs/<N>x<P>/` | subset netlists, LEF, `klt characterize` request, TT Liberty (`tt.lib`) |
| `bench/<set>_<N>x<P>/` | one comparison of `flow/benchmark`'s pinned runner, with its evidence; the configuration is `<set>_<N>x<P>.config.json` beside it |

Provenance of the committed record: `klt` 0.10.9 client; PDK at the
`sim/pdk.json` pin (the host's installed copy); TT `mos_tt`, 1.20 V, 25 C.

The original placement experiment at `2824b9f` used rail taps and
predates the NAND output-stage resize. Replay restores those settings
for the original record. Newly prepared records identify the tap-column
layout in `study.json` and select the sizing overrides for each cell.
Their reports omit the comparison with the full library, because the
archived benchmark `20261228-0770e09` used the narrower rail-tap cells.

## Run it

The PDK must be at the `sim/pdk.json` pin and `klt` at the
`layout/toolchain.json` pin (`scripts/setup-env.sh` provides both). `prepare`
and `check` need the `klayout` Python module, which the pinned `klt` environment
carries (or `uvx --from "klayout-tools==<pin>" python`).

```
source .cache/env.sh
R=flow/sizing_study/records/<date>-<sha>
python3 flow/sizing_study/run_study.py prepare $R
for k in 740x1120 500x800 370x560 300x450; do
  klt characterize $R/pairs/$k/tt.request.json --backend batch \
      --wait-for-capacity 600 --timeout-s 3000 --resume --keep-going
done
python3 flow/sizing_study/run_study.py benchmark $R   # yosys + openroad
python3 flow/sizing_study/run_study.py report $R
python3 flow/sizing_study/run_study.py check $R       # replay; needs klayout and the PDK, not OpenROAD
```

Set C holds the cells common to all four widths and is the width comparison;
A and B are supplementary. `benchmark` publishes a comparison only when it is
complete, skips a saved one only if it verifies against the current
configuration, and otherwise stops. `rerun $R <set>_<N>x<P> <new dir>` repeats
one saved comparison. `check` regenerates placement, cell widths, finger-count
differences, LEFs, netlists and requests from the widths, and compares each
run's configuration with its pair and cell set. Both fresh and saved runs must
admit every study cell on the project leg and exactly its catalog counterparts
on the PDK leg for every design. Before using timing, the study checks each
cell's pin names, directions and output truth table as the mapper reads them
against the generated TT request. It also checks the Liberty name, default
corner, nominal values, operating conditions and every delay and transition
table on the requested 7 x 7 slew and load grid.
At 740/1120 it also accepts a byte-identical copy of the committed TT library.

If the fleet cannot finish every cell, run `restrict $R` before `benchmark`:
it shrinks each set to the cells characterized at all of its pairs. The
committed record needed this (5, 7 and 6 cells in C, A and B), and uses the committed TT
library for 740/1120; its `RECORD.md` says so.

To document capacity refusals, record the affected launches in `study.json`
under `capacity_refusals`, keyed by width pair, for example
`{"500x800": ["s5l_nand2_1", "s5l_nand2_2"]}`. The report lists all missing
timing and attributes a capacity refusal only to a listed cell still missing
at that pair.

`prepare` also asserts that the 740/1120 nm netlists reproduce
`design/netlists/` byte for byte.
