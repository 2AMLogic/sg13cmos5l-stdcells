# Synthesis-stage benchmark

The first area and delay comparison of this library against the PDK's own
`sg13cmos5l_stdcell`, made before placement and routing (issue #352). One
command maps three purely combinational designs onto four library sets with
the same Yosys + ABC flow, proves every mapped netlist equivalent to its RTL,
times it with OpenSTA, and writes an append-only record. **Every number is
simulated, and every ratio is a preliminary synthesis result**: the ratified
benchmark rows (area, energy, clock period) are graded by the routed
comparison that issue #30 owns.

## Run it

```
scripts/setup-env.sh && source .cache/env.sh        # PDK at the pin in sim/pdk.json
python3 flow/benchmark/run_benchmark.py --record flow/benchmark/records/<date>-<sha>
```

It needs `yosys` and `openroad` on PATH (the versions used are recorded) and
takes about a minute. The record appears only after every leg succeeds, and an
existing record is never overwritten. The committed record is
[`records/20261228-347caae/`](records/20261228-347caae/RECORD.md)
(`benchmark.json` beside it is the machine-readable copy); its netlists,
scripts and logs carry no host path. `python3 -m unittest
flow/benchmark/test_run_benchmark.py` is the PDK-free unit test of the
runner's parsing, set and check logic; CI runs it in `npm run check:validate`.

## Flow, identical on every leg

1. **Mapping.** Yosys `synth -noabc`, then ABC against a gate library
   generated from the leg's Liberty (each cell's `function`) and LEF (each
   cell's area, WIDTH x HEIGHT): unit pin delays, no driving cell, no output
   load, no buffering, no sizing. The mapper therefore optimises the same
   area the record reports, on both libraries.
2. **Census.** Yosys reads the netlist back with the leg's cells declared as
   black boxes and counts instances per type. A cell outside the leg's set, a
   leftover Yosys gate, a constant-driven net, an unresolved module or an
   undriven net fails the run, as does `s5l_mux4_1` in a project netlist.
3. **Equivalence.** A Yosys miter of the mapped netlist (cells expanded to
   their Liberty functions) against the source RTL, proved by SAT with one
   constraint per output; any unproven output fails the run.
4. **Timing.** OpenSTA (OpenROAD) links the netlist against the leg's
   committed typical Liberty and LEF: a 10 ns virtual clock, input slew
   0.0966 ns, output load 0.0234 pF, zero I/O delay and **no wire
   parasitics** (a net's capacitance is its pin capacitance). The slew and
   load are points of the 7x7 characterization grid both Liberty views use,
   so the boundary arcs are read without interpolation. The worst
   input-to-output delay is the data arrival time of the worst `max` path.
5. **Area.** The sum over cell types of instance count x LEF WIDTH x HEIGHT;
   a netlist cell with no LEF macro fails the run.

## Legs

| Leg | Cells | Purpose |
|---|---|---|
| `project` | the 39 catalog cells with both a Liberty and a LEF macro (`s5l_mux4_1` has no layout) | this library |
| `pdk_general` | the 52 PDK cells whose outputs are Boolean functions of their inputs, with no `ff`/`latch` group, `three_state` or `dont_use` | the baseline as a user maps it |
| `pdk_restricted` | the 39 `pdk_counterpart` cells of the eligible project cells | the baseline on the same catalog functions |
| `pdk_control` | `pdk_general` run a second time | proves the flow repeats: equal counts, areas, delays, ratios 1.00 |

The record lists every excluded PDK cell with its reason (14 sequential, 10
physical or clock-gating, 6 tri-state, 2 tie-off).

## Designs and why

| Design | Shape | Why it is here |
|---|---|---|
| [`add16`](designs/add16.v) | 16-bit adder | arithmetic carry logic: a long, mostly linear carry chain, so per-stage delay dominates |
| [`mult8x8`](designs/mult8x8.v) | 8 x 8 multiplier | 64 partial-product AND terms feeding a triangular adder array: wide and shallow, so area dominates |
| [`ctrl`](designs/ctrl.v) | masked priority encoder with XOR-like flags | irregular Boolean logic with shared product terms and mixed-polarity inputs, exercising AOI/OAI/NAND/NOR mapping with no arithmetic inference |

All three are purely combinational, as the spec requires while this library
has no flip-flops; each has a different shape; and each is small enough that
the SAT proof finishes in seconds.

## What the first record says

Project over `pdk_general` at tt / 1.20 V / 25 C, from
[`records/20261228-347caae`](records/20261228-347caae/RECORD.md).
`pdk_restricted` gave the same counts, areas and delays as `pdk_general` on
every design (see Limits).

| Design | Instances (project / PDK) | Area um2 (project / PDK) | Area ratio | Worst delay ns (project / PDK) | Delay ratio |
|---|---|---|---|---|---|
| `add16` | 104 / 82 | 1747.07 / 847.32 | 2.06x | 1.537 / 2.153 | 0.71x |
| `mult8x8` | 360 / 320 | 7435.61 / 3287.69 | 2.26x | 1.668 / 2.648 | 0.63x |
| `ctrl` | 45 / 40 | 858.01 / 413.68 | 2.07x | 0.557 / 0.826 | 0.67x |

Read against the ratified rows, the **area target (<= 1.00x) is missed by
about 2x** on every design while the delay is well inside the clock-period
band; the record labels both as preliminary. The area gap is a per-cell
property, not a mapping one: the project uses 13-27 % more instances, and the
families with the largest count x area deltas are the same on every design.
`s5l_xnor2_1` is 40.92 um2 against 14.52 for the PDK's, `s5l_a21oi_1` 19.76
against 9.07, `s5l_nand2_1` and `s5l_nor2_1` 12.71 against 7.26, while
`s5l_inv_1` (4.23 um2) is smaller than the PDK's (5.44). What the record
measures is this library's committed views; why the 2- and 3-input cells are
wider is a question for the layout generator's census, not for this
benchmark.

## Why a gate library rather than `abc -liberty`

The committed project Liberty has **no `area` attribute** (`klt characterize`
does not write one: [klayout-tools#11723](https://github.com/2AMLogic/klayout-tools/issues/11723)), and a stock Liberty may disagree
with its LEF (`sg13cmos5l_a22oi_1` does). The record's `diagnostics` block
shows what `abc -liberty` does with the committed file: area-blind, it maps
`add16` to 78 cells, `mult8x8` to 301 and `ctrl` to 38, preferring the large
XOR/XNOR cells; with `area` added from the LEF it comes within 1 % of the
gate-library mapping (104, 362 against 360, 45), and on the PDK's own Liberty
the two are within 2 % (82, 315 against 320, 40). A gate library generated
from the Liberty and the LEF therefore gives both libraries the same area
basis without a post-processed Liberty, and it is the method the origin's
benchmark uses (`sg13g2-stdcells` `flow/benchmark/run_benchmark.py`); see
decision record [0012](../../spec/decision-records/0012-synthesis-benchmark-runner-local.md).

## Limits

- **Unit pin delays make the mapping delay-blind.** The mapper never pays
  area for drive, so no `_2`, `_4`, `_8` or `_16` variant is chosen on any
  leg, `pdk_general` and `pdk_restricted` coincide on these designs, and the
  measured delays are those of x1-drive netlists. The STA numbers are still
  like with like, since both sides are mapped the same way.
- **No wire parasitics and one corner.** Pin capacitance and the fixed load
  only, at tt / 1.20 V / 25 C; routed parasitics, the other corners and energy
  belong to #30.
- **Three small designs.** They sample three shapes, not a workload.
- **Three-input and larger cells are all x1** on the project side, so the
  comparison is between each library's smallest drive of each function.

## Reproduce from the record

Each leg directory holds the mapped netlist, `synthesize.ys` and
`yosys.log`, `census.ys` and `census.json`, `equiv.ys` and `equiv.log`, and
`sta.tcl`, `sta.json` and `sta.log`, all with paths relative to the
repository root; the record root holds each leg's `*.genlib` and `*_func.v`
and the input hashes in `benchmark.json`. Re-running the command into a new
record directory reproduces the same netlists and numbers, which is what the
`pdk_control` leg checks inside one run.
