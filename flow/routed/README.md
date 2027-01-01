# Routed comparison (preliminary, simulated)

The project library and the restricted PDK library implement the same three
combinational designs. Both start from the mapped netlists of the
[December 29 synthesis record](../benchmark/records/20261229-b320b4f/RECORD.md).
Issue #30 owns the graded benchmark.

**The routed blocks are not DRC clean.** The December 31 runs below
predate the [tap-column change](../../layout/census.md). The router's
violation count excludes cell-level shared-rail interactions. Even with
[occupied rows passing curated DRC](../../layout/drc-lvs/README.md#occupied-flipped-rows),
empty sites can cause N-well spacing failures. [Issue #401](https://github.com/2AMLogic/sg13cmos5l-stdcells/issues/401)
covers the filler decision, rerouting and layout verification of all three blocks.

All six December 31 runs routed with the 10 ns virtual clock and 2 ns input
and output delays. Each had zero router violations, zero unwired
multi-terminal signal nets in the DEF and only allowed cells. Pin connectivity
is `unchecked` on both legs. The redrawn NAND geometry supplies the placement
areas, while the TT timing and power tables for `s5l_nand3_1`, `s5l_nand3b_1`
and `s5l_nand4_1` predate their output PMOS resize.
[Clocked routed record](records/20261231-8d1ba95/RECORD.md)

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

The [default configuration](config.json) selects the [December 31
snapshot](records/20261231-8d1ba95/inputs/) with `input_record`. Its 39
GDS files, LEF, Liberty and mapped netlists stay together. The runner
checks the entire snapshot against `routed.json` and verifies the LEF,
original Liberty and netlist digests against synthesis. For a future
run on the wider cells, first synthesize with their LEF. In a copy of the
configuration, remove `input_record` and select that new `synthesis_record`.
Pass the copy with `--config`.
For clocked comparisons it writes the project routing and timing Liberty to
`staged/project.lib`. Each cell with a LEF macro gets its `SIZE` width ×
height in µm². MUX4 is excluded because it has no LEF macro. The restricted
PDK leg uses its original Liberty.

Each run saves the place-and-route request, klt response, routed DEF and
netlist, router violation report, extraction and timing scripts and tool logs.
The DEF census counts multi-terminal signal nets without a wire. klt reports
pin connectivity separately. Successful OpenRCX extraction produces a SPEF
for STA on the routed netlist. A failed extraction or STA leaves the delay
and its ratio missing and retains the diagnostic.

The pinned klt enables timing-driven placement when the clock is present.
Its built-in `post_route_spef` option lacks an extraction deck for these
libraries, so the runner calls OpenRCX with the PDK's rules.
[Placement option](https://github.com/2AMLogic/klayout-tools/issues/11833) ·
[Extraction deck selection](https://github.com/2AMLogic/klayout-tools/issues/11834)

## Check the records offline

```bash
python3 -I flow/routed/run_routed.py --record flow/routed/records/20261231-8d1ba95 --check
python3 -I flow/routed/run_routed.py --record flow/routed/records/20261228-9e674fe --check
```

Each check uses the record's saved configuration. It verifies file digests,
reconstructs the clocked project's staged Liberty from the archived original
and LEF, checks the tool deck and netlist digests for each successful request,
and derives the comparison from the saved outputs. Python's standard library
is sufficient.

For a rerun against an archived input set, set `input_record` to the previous
record path in a copy of its saved configuration and pass it with `--config`.
The runner verifies the complete snapshot before applying those settings.
New records publish by directory rename and a second writer to the same
destination exits with an error.
