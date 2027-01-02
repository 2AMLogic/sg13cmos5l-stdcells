# Routed comparison (preliminary, simulated)

The project library and the restricted PDK library implement the same three
combinational designs. Both start from the mapped netlists of the
[January 2 synthesis record](../benchmark/records/20270102-bac954e/RECORD.md),
made with the [tap-column cells](../../layout/census.md) and a project TT
Liberty [staged](../benchmark/README.md#the-staged-project-liberty) with the
post-resize tables of `s5l_nand3_1`, `s5l_nand3b_1` and `s5l_nand4_1`. Issue #30 owns the
graded benchmark.

**The three filled project blocks pass the curated deck.** The
[January 2 record](records/20270102-bac954e/RECORD.md) routes `add16`,
`mult8x8` and `ctrl` from that synthesis on both legs with the same clock,
utilization, density and seed as before, and fills every empty site after
routing with cells outside the logic mapping
([decision record 0015](../../spec/decision-records/0015-fill-cells.md)).
Its [verification](verification/20270102-bac954e/RECORD.md) finds zero
curated DRC findings on each filled project block, a gate-level LVS match,
every signal terminal connected with no short to a rail, one net per drawn
rail and no well without a tie. The same DEFs without fillers fail the
N-well rules and leave the rails cut.

| Design | Routed instance area, project / PDK | Core area | Project delay (ns) | PDK delay (ns) | Extracted-wire delay, project / PDK |
|---|---:|---:|---:|---:|---:|
| add16 | 2.3034× | 2.4667× | 1.698 | 2.539 | 0.6688× |
| mult8x8 | 2.4102× | 2.5609× | 1.877 | 2.877 | 0.6524× |
| ctrl | 2.2139× | 2.2825× | 0.552 | 0.896 | 0.6161× |

Fill is reported apart from logic on both legs. The project leg places
`s5l_fill_1`, 1,281 / 5,448 / 563 one-site fillers on the three designs
(1,807.7 / 7,688.2 / 794.5 um2); the PDK leg its own `sg13cmos5l_fill_*`
cells (676.8 / 2,808.7 / 335.7 um2). No empty site remains on either leg.

## Earlier records

The [January 1 record](records/20270101-22e3d6c/RECORD.md) routed the same
mapped netlists, cells, settings and seed. Its TT timing and power tables for
`s5l_nand3_1`, `s5l_nand3b_1` and `s5l_nand4_1` predate their output PMOS
resize (#220). Its extracted-wire delay ratios are 0.6885×, 0.6462× and
0.6496× on `add16`, `mult8x8` and `ctrl`.
[Side-by-side results](../benchmark/README.md#before-and-after-the-resized-nand-tables) ·
[January 1 verification](verification/20270101-22e3d6c/RECORD.md)

The [December 31 record](records/20261231-8d1ba95/RECORD.md) routed the
[December 29 synthesis](../benchmark/records/20261229-b320b4f/RECORD.md) on
the pre-tap-column cells with no filler. All six runs had zero router
violations, zero unwired multi-terminal signal nets and only allowed cells,
yet its [block verification](verification/20270101-eb9ff9d/RECORD.md) found
2,925 curated violations across the three project blocks: 2,817 from the
flipped-row cell geometry that [#403](https://github.com/2AMLogic/sg13cmos5l-stdcells/pull/403)
fixed and 108 from N-well spacing at empty sites.

| Design | Routed instance area, project / PDK | Project delay (ns) | PDK delay (ns) | Extracted-wire delay, project / PDK |
|---|---:|---:|---:|---:|
| add16 | 2.0619× | 1.754 | 2.539 | 0.6908× |
| mult8x8 | 2.2617× | 1.838 | 2.877 | 0.6389× |
| ctrl | 2.0741× | 0.609 | 0.896 | 0.6797× |

The December 28 comparison applied the virtual clock only during extracted-wire
timing. When placement received the clock, the three project runs failed
legalization. OpenROAD's rebuffering pass assigned zero area cost to buffers
whose Liberty cells omitted `area`. A replay with the three buffer footprints
supplied routed all three designs on the earlier geometry.
[December 28 comparison](records/20261228-9e674fe/RECORD.md) ·
[Placement diagnosis](diagnostics/20261231-fa40bce/RECORD.md)

## Reproduce

A fresh run uses local OpenROAD (the recorded build is
`26Q3-1510-g6cb3f2b704`), the pinned klt and the pinned PDK. Add OpenROAD
to `PATH`, then run from the repository root with a new record directory.

```bash
scripts/setup-env.sh && source .cache/env.sh
.venv/bin/python -I flow/routed/run_routed.py --record flow/routed/records/<date>-<sha>
```

The [default configuration](config.json) selects the [January 2 synthesis
record](../benchmark/records/20270102-bac954e/) with `synthesis_record` and
the fill cells of each leg with `fill`. The runner snapshots the mapped
netlists, LEF, Liberty, GDS, the filler views and the PDK cell LEF under
`inputs/` and verifies the LEF, input Liberty and netlist digests against
synthesis. The input Liberty is the `staged/project_tt.lib` of that synthesis
record. For a rerun against an archived input set, set `input_record` to
a previous record path in a copy of its saved configuration and pass it with
`--config`. The two December records have no `fill` and carry no filled DEF.
For clocked comparisons it writes the project routing and timing Liberty to
`staged/project.lib`. Each cell with a LEF macro gets its `SIZE` width ×
height in µm². MUX4 is excluded because it has no LEF macro. The restricted
PDK leg uses its original Liberty.

Each run saves the place-and-route request, klt response, routed DEF and
netlist, router violation report, extraction and timing scripts and tool logs.
On both legs, a filler must be a `CORE SPACER` with only VDD and VSS supply
pins and must be outside the synthesis mapping set. LEF dimensions must be
positive whole database units. After routing, [`fill.py`](fill.py) reads
the DEF and the LEF widths and writes `<design>_filled.def`. It fills every
gap in a row that holds logic, widest first, with the row's orientation. A row
without a logic cell stays empty and is counted. `--check` re-derives the
filled DEF byte for byte. The DEF census counts multi-terminal signal nets
without a wire. klt reports pin connectivity separately. OpenRCX reads the
[unfilled routing database](records/20270101-22e3d6c/ctrl/project/extract.tcl)
and produces a SPEF for STA on the routed netlist. On both legs the timing
model omits any coupling between signal wires and the Metal1 rails added
by the fillers. A failed extraction or STA leaves the delay and its ratio
missing and retains the diagnostic.

The pinned klt enables timing-driven placement when the clock is present.
Its built-in `post_route_spef` option lacks an extraction deck for these
libraries, so the runner calls OpenRCX with the PDK's rules.
[Placement option](https://github.com/2AMLogic/klayout-tools/issues/11833) ·
[Extraction deck selection](https://github.com/2AMLogic/klayout-tools/issues/11834)

## Check the records offline

```bash
python3 -I flow/routed/run_routed.py --record flow/routed/records/20270102-bac954e --check
python3 -I flow/routed/run_routed.py --record flow/routed/records/20270101-22e3d6c --check
python3 -I flow/routed/run_routed.py --record flow/routed/records/20261231-8d1ba95 --check
python3 -I flow/routed/run_routed.py --record flow/routed/records/20261228-9e674fe --check
```

Each check uses the record's saved configuration. It verifies file digests,
reconstructs the clocked project's staged Liberty from the archived original
and LEF, re-derives each filled DEF from the routed DEF and the archived LEF
widths, checks the tool deck and netlist digests for each successful request,
and derives the comparison from the saved outputs. When synthesis staged its
Liberty, the checker matches its path and digest against every project leg and
the archived input. The `synthesis_staged_liberty` field in `routed.json` must
match the synthesis summary and must be absent for older runs that used the
original file. Python's standard library is sufficient.

For a rerun against an archived input set, set `input_record` to the previous
record path in a copy of its saved configuration and pass it with `--config`.
The runner verifies the complete snapshot before applying those settings.
New records publish by directory rename and a second writer to the same
destination exits with an error.

## Verify the filled routes

[`verify_filled.py`](verify_filled.py) takes a filled routed record and
writes a verification record such as [`verification/20270102-bac954e`](verification/20270102-bac954e/RECORD.md).
Both a fresh run and `--check` compare the technology LEF and functional
cell models with the digests in the routing and synthesis records. Yosys
proves each output bit of both libraries' final Verilog against the benchmark
RTL. Each project block is assembled from its **filled** DEF, the LEF
macros, the logic cell streams and the filler stream.

- `klt drc --deck sg13cmos5l` reports rule coverage and counts by rule.
- `klt lvs` abstracts cell interfaces and prunes the power-only filler.
  The verifier checks that LVS used the assembled GDS and the same
  as-routed Verilog used for the SAT proof.
- The conductor probe checks every signal terminal and every VDD and VSS
  pin on logic cells and fillers, including shorts from signals to rails.
- The verifier compares supply net counts with the rails drawn by occupied
  DEF rows. It counts shared edges once and ignores empty rows.
- Each N-well island is counted and checked for a tie to Metal1.

The same DEF **without** fillers is the control: its rails are cut and its
wells break the deck. The negative controls are chosen from the record's own
data: the first inverter driving an output bit, flipped to a buffer, must
fail its SAT proof; the first via that ends a routed output net, removed,
must open that net and nothing else. A third control adds a via from a
Metal2 signal to Metal1 at a gap shared by two rows. The probe must find
the signal connected before fill and shorted only to the selected filler
rail after fill. Three stacked `s5l_inv_1` rows at the two offsets are clean.

```bash
routed=flow/routed/records/20270102-bac954e
python3 -I flow/routed/verify_filled.py --routed "$routed" --record flow/routed/verification/20270102-bac954e --check
python3 -I flow/routed/run_routed.py --record "$routed" --check
```

For a fresh run put Yosys on PATH and use the versions in the record:

```bash
uv venv .venv --allow-existing --python 3.12
uv pip install --python .venv/bin/python 'klayout-tools==0.10.9' 'klayout==0.30.14'
PATH="$PWD/.venv/bin:$PATH" PDK_ROOT=<ihp-open-pdk> .venv/bin/python -I flow/routed/verify_filled.py \
  --routed "$routed" --record flow/routed/verification/replay
```

To inspect a report, run `gzip -dc verification/20270102-bac954e/ctrl/project/drc.json.gz | jq .rule_counts`.

## Verify the December 31 routes

[`verify_clocked.py`](verify_clocked.py) is the frozen runner of the
[January 1 verification](verification/20270101-eb9ff9d/RECORD.md) of the
unfilled December 31 routes. It checks both libraries’ final Verilog against the benchmark
RTL and grades the project streams assembled from the archived December 31 DEF,
cell LEF and placed cell GDS. The technology LEF supplies the wire widths and
via masters. The pinned PDK map assigns the routed shapes, I/O rectangles and
labels to stream layers. The assembler replaces the LEF abstracts with the
actual cell streams and writes the placed hierarchy with fixed GDS timestamps.
Cell labels come from those streams, including the Metal1 text on 8/25.

The expected signal terminals come from the final Verilog. The pinned klt
geometry probe connects overlapping conductors through each cut layer and
locates the labeled master pins under their placement transforms. A missing
or ambiguous signal probe remains in the denominator. VDD and VSS probes also
expose shorts between a signal and a local rail. The LVS power check reports
supply fragmentation separately. Block LVS independently reads
the same Verilog, abstracts the standard cells at their labeled interfaces
and checks the top-level port count and names. The historical project SPICE
archive supplies only the subcircuit port orders for this gate-level comparison.
[Results, coverage and controls](verification/20270101-eb9ff9d/RECORD.md)

Run the offline checks from the repository root with Python 3.10 or newer.

```bash
record=flow/routed/verification/20270101-eb9ff9d
python3 -I flow/routed/verify_clocked.py --record "$record" --check
python3 -I flow/routed/run_routed.py --record flow/routed/records/20261231-8d1ba95 --check
```

For a fresh run, put Yosys on PATH. Use the versions in the record to reproduce
the tool results. The two archived PDK files suffice for assembly. The same
`--pdk` option also accepts the pinned `ihp-sg13cmos5l` variant directory.

```bash
uv venv .venv --allow-existing --python 3.12
uv pip install --python .venv/bin/python 'klayout-tools==0.10.9' 'klayout==0.30.14'
PATH="$PWD/.venv/bin:$PATH" .venv/bin/python -I flow/routed/verify_clocked.py \
  --pdk "$record/inputs" --record flow/routed/verification/replay
```

Each leg saves its Yosys script and SAT transcript. For each project block
the runner stages its final Verilog as `as_routed.v` and the master port orders
in `pin_order.spice`. It runs `klt drc --deck sg13cmos5l --top <design> block.gds`
and `klt lvs lvs-request.json` against the same stream. To inspect a report, run
`gzip -dc "$record/ctrl/project/drc.json.gz" | jq .rule_counts`.
The runner retains a physical verdict for klt exit 3 and aborts publication on
tool or input errors. It also runs DRC on three stacked rows of `s5l_inv_1`, flipped
about the shared rails, to separate cell-geometry findings from routing and
assembly. The offline checker rehashes the archived inputs and
artifacts, derives the proof and physical results, and verifies the controls.
