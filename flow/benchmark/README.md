# Synthesis-stage benchmark

An area, delay and switching-energy comparison of this library against the
PDK's own `sg13cmos5l_stdcell`, made before placement and routing (issues
#352 and #376). One command maps three purely combinational designs onto four
library sets with the same Yosys + ABC flow, proves every mapped netlist
equivalent to its RTL, simulates seeded vectors on it, times it and reports
its power with OpenSTA, and writes an append-only record. **Every number is
simulated, and every ratio is a preliminary synthesis result**: the ratified
benchmark rows (area, energy, clock period) are graded by the routed
comparison that issue #30 owns.

> **Each new run stages its project TT Liberty from two records** (issue #416).
> `s5l_nand3_1`, `s5l_nand3b_1` and `s5l_nand4_1` come from
> [`s5l_resized_nand3_nand3b_nand4.tt_1p20v_25c.lib`](../../sim/characterize/records/s5l_resized_nand3_nand3b_nand4.tt_1p20v_25c.lib),
> characterized with their 1680 nm (`ng=2`) output PMOS (#220). The other 37
> cells come from [`s5l_tt_1p20v_25c.lib`](../../sim/characterize/records/s5l_tt_1p20v_25c.lib).
> Records up to `20270101-22e3d6c` used the second file for all 40 cells, so
> their delay and energy predate the resize of those three cells.

## Run it

```
scripts/setup-env.sh && source .cache/env.sh        # PDK at the pin in sim/pdk.json
python3 flow/benchmark/run_benchmark.py --record flow/benchmark/records/<date>-<sha>
python3 flow/benchmark/run_benchmark.py --record flow/benchmark/records/<date>-<sha> --check
python3 flow/benchmark/run_benchmark.py --record flow/benchmark/records/<date>-<sha> --check --record-local
```

It needs `yosys`, `openroad` and `iverilog` on PATH (the versions used are recorded). The
record appears only after every leg succeeds, an existing record is never
overwritten, and each run works in its own directory under `--scratch`,
removing only that directory. `--check` matches each leg to the saved
configuration, re-verifies its hashes, figures and per-output proof verdicts,
and checks the catalog, family area deltas and published report. It recomputes
energy from the saved activity and power report. It needs the pinned PDK and
runs without OpenROAD or Icarus (the schema 2 record also needs `yosys`, to
elaborate its output names).

`--record-local` needs neither the PDK nor any tool: it reads the record
directory (with the catalog copy `cells.json` in it), re-hashes its artifacts
and recomputes the figures from them. It does **not** open the Liberty, LEF or
RTL inputs, so it does not re-derive cell selection or cell areas, and it keeps
passing when a live view changes later. The saved `config.json` must still
meet the runner's own configuration rules. It does not apply to schema 2, or to
a schema 3 record without the `cells.json` copy (the `20261228-*` records):
check those with the full `--check`.

Run the PDK-free tests with `npm run check:benchmark`; they include a
record-local check of the committed energy record. Without `yosys` the proof
tests are skipped, except under CI, which installs it and runs them in
`npm run check:validate`.

The committed record to read is
[`records/20270102-bac954e/`](records/20270102-bac954e/RECORD.md)
(`benchmark.json` beside it is the machine-readable copy), mapped on the
tap-column LEF of #403 with the staged post-resize Liberty. The
[`records/20270101-22e3d6c/`](records/20270101-22e3d6c/RECORD.md) record has
the same LEF, settings and mapped netlists with the pre-resize Liberty. The
[`records/20261229-b320b4f/`](records/20261229-b320b4f/RECORD.md)
record precedes the tap columns and is checked against the December 31
routed snapshot. The earlier
[`records/20261228-0770e09/`](records/20261228-0770e09/RECORD.md) holds area
and delay only, from before the NAND redraw. The first
[`records/20261228-347caae/`](records/20261228-347caae/RECORD.md) is kept
unedited as evidence of the first runner. Its counts, areas and delays agree
with the later record, but **do not rely on its summary wording**: it calls
delays that are 29-37 % shorter "within 10 %", having applied only an upper
bound, and its equivalence proof constrained only the first output of a shared
declaration (later records prove every output).
[`records/20261228-6993baa/`](records/20261228-6993baa/RECORD.md) is also kept:
it agrees with `20261228-0770e09` and still passes `--check`, but holds one
proof verdict per leg instead of one per output.

For `20261228-0770e09` and `20261228-6993baa`, the same `--check`
command reads the project LEF and Liberty from the December 28
[routed input snapshot](../routed/records/20261228-9e674fe/inputs/).
It verifies those files at the paths and SHA-256 digests recorded by
synthesis. The LEF there carries the NAND pin geometry used for both
comparisons. The `20261229-b320b4f` check uses the [December 31
snapshot](../routed/records/20261231-8d1ba95/inputs/) with the redrawn
NANDs. Both snapshots predate the [tap columns](../../layout/census.md).
A moved record is recognized by its artifact digests. Independent runs
can also match a snapshot by their recorded LEF and Liberty digests.
New synthesis runs read the working tree's library views.

## The staged project Liberty

The project leg's `staged_from` in [`config.json`](config.json) names the full
Liberty, the resized one and the cells to replace.
[`staged_liberty.py`](staged_liberty.py) copies those whole cell groups (timing,
transition and power) into a copy of the full file and keeps the bytes of every
other group. The run stops without a record if a resized cell is missing from
the full file, or if the two files differ in units, timing or power templates,
operating conditions or any other library setting except the free-text comment.

The result is `staged/project_tt.lib` in the record. `benchmark.json`
(`staged_liberty`) and `RECORD.md` give both source paths and all three SHA-256
digests. The runner hashes the bytes it merges and stops before publication
if either source has changed. Both check modes require `staged_from` and
`staged_liberty` for this path and rehash the staged file. The full `--check`
also rebuilds it from the two characterization records and compares the bytes.

## What runs, and where it comes from

The runner is `sg13g2-stdcells`' `flow/benchmark/run_benchmark.py`, vendored
unedited under [`flow/vendor/`](../vendor/) and pinned in `reuse.lock.json`.
[`config.json`](config.json) configures it: cell selection, mapping (Yosys
`synth -noabc`, then ABC against a gate library of each cell's Liberty
function and LEF area), census, one SAT proof per output, clockless OpenSTA
timing, seeded-vector zero-delay Icarus activity and activity-annotated power,
design rationales, ratios, the repeated control and `--check`. Its own documentation is
in that repository's `flow/README.md`, "Configured comparisons".
[`run_benchmark.py`](run_benchmark.py) adds the catalog checks, the catalog
copy, the family area deltas and the report. It supplies the shared timing check with the
printed precision of both arrivals and slack from each OpenROAD transcript.
Generation and replay also allow for single-precision arithmetic at the scale
of the configured clock, I/O delays, required time, arrival and slack
(decision record
[0012](../../spec/decision-records/0012-synthesis-benchmark-runner-local.md)).

Settings on every leg: a 10 ns virtual clock, 2 ns input and output delays
(excluded from the reported delay), input slew 0.0966 ns, output load
0.0234 pF (both points of the 7x7 characterization grid) and **no wire
parasitics**. Area is instance count x LEF WIDTH x HEIGHT. A path longer than
the clock period is reported with its negative slack, not rejected.

## Legs

| Leg | Cells | Purpose |
|---|---|---|
| `project` | the 39 cells with both a Liberty and a LEF macro (`s5l_mux4_1` has no layout) | this library |
| `pdk_general` | the 52 PDK cells the shared selection rule accepts, less `synth_exclude.cells` | the baseline as a user maps it |
| `pdk_restricted` | the 39 `pdk_counterpart` cells of the eligible project cells with the shipped configuration | the baseline on the same catalog functions |
| `pdk_control` | `pdk_general` run a second time | proves the flow repeats |

Generation and replay check the eligible sets after all mapping restrictions.
The restricted PDK set must equal the catalog counterparts of the selected
project set. The required PDK control uses the same library views and eligible
cells as the general PDK leg and must reproduce its counts, areas and delays.
`benchmark.json` lists every excluded cell with its reason.

## How energy is calculated from simulated power

Each design gets 1000 vectors from `random.Random(1)` (the `stimulus` block of
`config.json`), applied in the same order to every leg in a zero-delay
gate-level simulation. The toggle rate and duty of every instance pin are
annotated into OpenSTA, and `report_power` gives internal, switching and
leakage power. Energy is their total x 1000 vectors x the 10 ns period, so it
includes leakage over that time. There is no glitching and no wire
capacitance, so this is not the routed energy that #30 grades.

## Designs and why

| Design | Shape | Why it is here |
|---|---|---|
| [`add16`](designs/add16.v) | 16-bit adder | arithmetic carry logic: a long, mostly linear carry chain, so per-stage delay dominates |
| [`mult8x8`](designs/mult8x8.v) | 8 x 8 multiplier | 64 partial-product AND terms feeding a triangular adder array: wide and shallow, so area dominates |
| [`ctrl`](designs/ctrl.v) | masked priority encoder with XOR-like flags | irregular Boolean logic with shared product terms and mixed-polarity inputs, exercising AOI/OAI/NAND/NOR mapping with no arithmetic inference |

All three are purely combinational, as the spec requires while this library
has no flip-flops; each has a different shape; and each is small enough that
the SAT proof finishes in seconds.

## What the records say

Project over `pdk_general` at tt / 1.20 V / 25 C, from
[`records/20270102-bac954e`](records/20270102-bac954e/RECORD.md).
`pdk_restricted` gave the same counts, areas and delays as `pdk_general` on
every design (see Limits).

| Design | Instances (project / PDK) | Area um2 (project / PDK) | Area ratio | Worst delay ns (project / PDK) | Delay ratio | Energy pJ (project / PDK) | Energy ratio |
|---|---|---|---|---|---|---|---|
| `add16` | 101 / 82 | 1951.69 / 847.32 | 2.30x | 1.500 / 2.153 | 0.70x | 614.99 / 457.64 | 1.34x |
| `mult8x8` | 345 / 320 | 7923.89 / 3287.69 | 2.41x | 1.689 / 2.648 | 0.64x | 1755.11 / 1298.43 | 1.35x |
| `ctrl` | 41 / 40 | 915.87 / 413.68 | 2.21x | 0.498 / 0.826 | 0.60x | 192.40 / 161.05 | 1.19x |

### Before and after the resized NAND tables

**Preliminary simulations**, one corner, no graded row. "Before" is the
January 1 pair ([synthesis](records/20270101-22e3d6c/RECORD.md),
[routed](../routed/records/20270101-22e3d6c/RECORD.md)), with pre-resize tables
for all 40 cells. "After" is the January 2 pair
([synthesis](records/20270102-bac954e/RECORD.md),
[routed](../routed/records/20270102-bac954e/RECORD.md)), with the staged
Liberty. The LEF, PDK baseline, constraints and seeds are the same.

| Design | Synthesis area / `pdk_general`, before → after | Pre-route delay / `pdk_general` | Seeded-vector energy / `pdk_general` | Routed instance area / `pdk_restricted` | Extracted-wire delay / `pdk_restricted` |
|---|---|---|---|---|---|
| `add16` | 2.3034x → 2.3034x | 0.7236x → 0.6967x | 1.3381x → 1.3438x | 2.3034x → 2.3034x | 0.6885x → 0.6688x |
| `mult8x8` | 2.4102x → 2.4102x | 0.6495x → 0.6378x | 1.3481x → 1.3517x | 2.4102x → 2.4102x | 0.6462x → 0.6524x |
| `ctrl` | 2.2139x → 2.2139x | 0.6416x → 0.6029x | 1.1785x → 1.1947x | 2.2139x → 2.2139x | 0.6496x → 0.6161x |

Area does not move: mapping reads cell areas and functions, not timing, and
the mapped netlists of every leg are byte-identical in both records. The
pre-route delay and energy changes therefore come from the three NAND tables
alone. The routed delays also include a new placement, because placement is
timing-driven. On `mult8x8` the project's extracted-wire delay rose from 1.859
to 1.877 ns although its delay without wires fell from 1.720 to 1.689 ns; its
routed wire grew from 9932 to 10133 um. One seed does not separate the
placement effect from noise.

On these synthesis results the project netlists are 2.2-2.4 times the area of
the PDK's, their pre-route delays are 30-40 % shorter and their total
switching energy is 19-35 % higher. The ratified rows
are graded by the routed comparison (#30), not here. The project uses up to 23 %
more instances, and `xnor2` and `nand2` are among the largest count x area
deltas on every design. `s5l_xnor2_1` is 42.34 um2 against 14.52 for the PDK's,
`s5l_a21oi_1` 21.17 against 9.07, `s5l_nand2_1` and `s5l_nor2_1` 14.11 against
7.26, and `s5l_inv_1` 5.64 against 5.44. Why the
2- and 3-input cells are wider is a question for the layout generator's
census, not for this benchmark.

## Why a gate library rather than `abc -liberty`

The committed project Liberty has **no `area` attribute** (`klt characterize`
does not write one:
[klayout-tools#11723](https://github.com/2AMLogic/klayout-tools/issues/11723)),
and a stock Liberty may disagree with its LEF (`sg13cmos5l_a22oi_1` does). The
first record's `diagnostics` block shows the effect: area-blind, `abc -liberty`
maps `add16` to 78 cells, `mult8x8` to 301 and `ctrl` to 38; with `area` added
from the LEF it comes within 1 % of the gate-library mapping. A gate library
with LEF area gives both libraries the same area basis.

## Limits

- **Unit pin delays make the mapping delay-blind.** The mapper never pays
  area for drive, so no `_2`, `_4`, `_8` or `_16` variant is chosen on any
  leg, `pdk_general` and `pdk_restricted` coincide on these designs, and the
  reported delays are those of x1-drive netlists. The STA numbers are still
  like with like, since both sides are mapped the same way.
- **No wire parasitics and one corner.** Pin capacitance and the fixed load
  only, at tt / 1.20 V / 25 C; routed parasitics, the other corners and routed
  energy belong to #30.
- **Pre-layout project timing and power.** Both characterization records use
  schematic netlists. Post-layout characterization is #29.
- **Three small designs.** They sample three shapes, not a workload.
- **Three-input and larger cells are all x1** on the project side, so the
  comparison is between each library's smallest drive of each function.

## Reproduce from the record

Each leg directory holds the mapped netlist, `selection.json`, `cells.genlib`,
`cells_func.v`, `synthesize.ys`, `equiv.ys`, `sta.tcl`, `sta.json`,
`activity.json`, `power.json`, the testbench and the tool logs; each design
directory holds its `vectors.txt`, and `benchmark.json` holds the input and
artifact hashes. (Records from before #376 have no activity or power files.)
