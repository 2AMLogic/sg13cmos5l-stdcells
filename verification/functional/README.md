# verification/functional — netlist vs RTL truth tables (issue #82, part of #27)

T1 item 5 functional evidence. Everything here is **simulated**, never measured.

- `gen_functional.py` — generates `tb_all.cir`, `tt.request.json` (one TT
  single-corner `klt sim` request, runs local; all 40 cells, every input vector,
  from `design/cells.json`), `tb_rtl.v` (exhaustive RTL truth tables),
  `tb_corners.cir` + `corners.request.json` (the three-corner timing-arc sweep
  below), and `tb_corner_states.cir` + `corner_states.request.json` (the same
  sweep widened to every propagating side-input state, below that). `--check`
  fails if stale; `--arcs` lists every derived arc and the side-input state
  that propagates it, `--arc-states` lists every (arc, state) pair.
- `compare.py` — RTL tables (iverilog) vs the sim report, bit-exact on
  thresholded levels (<0.1·VDD → 0, >0.9·VDD → 1, otherwise fail).
  `--negative-control` flips one RTL bit and must fail. Two forms, and the
  distinction matters (issue #138):
  - `--report R --out P` **regenerates** `P` — the deliberate step after a new
    `klt sim` run, and the only thing here that writes the record.
  - `--report R --out P --check` is the **gate**: it compares the committed
    record at `P` against the freshly computed result in memory and never
    writes it, so a stale or hand-edited record is reported instead of
    silently repaired. Exit 1 = the netlist and RTL disagree (a broken
    library), exit 3 = the record is stale (out-of-date bookkeeping); the two
    verdicts are separate on purpose so a red log needs no guessing. Refused
    with `--negative-control`, which computes a deliberately wrong table.
- `test_functional.sh` — freshness (`gen_functional.py --check` **and**
  `compare.py --check`), all-40-cells coverage, real pass, the wrong-truth-table
  negative control, a stale-record negative control for the gate itself, then
  `test_arcs.py`, `test_catalog_oracle.py` and `test_arcs.py --negative-control`.
  The catalog-oracle test makes the shared parser read NAND as AND and checks
  that the independent oracle rejects the resulting temporary RTL models.
- `test_arcs.py` compares the Icarus truth tables against both the shared arc
  evaluator and a Python evaluation of the raw catalog expressions on all 356
  vector/output pairs. The arc count must equal the number of `timing ()`
  groups in the recorded TT Liberty
  (106). Then, for each recorded single-state report — the historical
  `corners.report.json` and the post-resize re-run
  `corners_resized.report.json` (issue #221) — that every arc is measured
  once, with a finite delay, limited and spec-row tagged, at the three
  ratified corners, which must be the ratified (process, Vdd, temperature)
  tuples once each and not merely three entries. Pass/fail of the arcs
  themselves is printed, not asserted — a recorded overshoot is evidence, not
  a broken test — and so is what the re-run moved against the historical
  record, so the post-resize numbers below are re-derived on every run.
  It applies the same two checks to the all-state sweep: that `arc_states()`
  reproduces, for every arc, the state list **and each state's output
  direction** that the iverilog RTL truth tables give — an independent oracle,
  not the enumeration's own `out_on_rise` field, because checking that field
  against itself silently accepts a non-unate arc flattened to unate (an
  earlier draft did, and a negative control caught it) — that it agrees with
  `arcs()` about which arcs exist and about each arc's first state, that its
  416 delay names are unique, that every arc the oracle calls non-unate
  measures each output edge from **both** input-edge directions, and that the
  all-state report covers every (arc, state, output edge) at all three
  corners.
  It also prints the per-corner comparison below — the state spread, and the
  run-to-run spread on the single-state arcs that bounds it — so those numbers
  are re-derived on every run rather than transcribed here.
- `test_arcs.py --negative-control` — the committed negative controls for the
  assertion blocks over the all-state sweep (issue #148) and over the
  single-state record (issue #244), the third control family here
  alongside `compare.py`'s wrong-truth-table control and `test_functional.sh`'s
  stale-record control. Those assertions were justified by controls reported
  in a PR description and committed nowhere, so nothing re-checked that they
  still bit after a later edit; these are them, re-derived and committed.
  Twenty-three mutations, each applied to a **deep copy in memory** — of the
  enumeration, or of one parsed report — so, even more than the stale-record
  control's temporary copy, no file is doctored: neither control writes a
  tracked record, so nothing needs restoring and a run leaves `git status`
  clean. Five reproduce a silent failure of the enumeration
  (`check_arc_states`):
  - `dropped_state` — `arc_states()` stops emitting one of a multi-state arc's
    states, so the sweep measures fewer states than propagate the arc.
  - `unate_flattening` — a non-unate arc's states all claim the same output
    direction. This is the mutation an earlier draft of the test *accepted*,
    because it derived non-unateness from the same `out_on_rise` field it was
    checking; the RTL oracle is what fixed it.
  - `inverted_directions` — every state's `out_on_rise` is inverted, so the
    deck measures each delay from the wrong input edge.
  - `swapped_states` — two states of one arc come out of
    `propagating_states()` order, so `state_index` no longer names the state
    the measurement name says it holds.
  - `name_collision` — two states of one arc produce the same `.meas` name, so
    one silently overwrites the other and a state goes unmeasured while the
    count still looks right.

  and five a silent failure of the recorded report (`check_state_report`,
  which takes the parsed report as a parameter precisely so a control can
  inject a mutated copy):
  - `missing_triple_at_ss` — one (arc, state, output edge) is absent at the
    slow corner, so SS bounds one delay fewer than the rollup claims.
  - `missing_spec_row` — a measurement is not tagged with the spec row it
    bounds, so it is evidence for nothing the spec asked for.
  - `missing_limits_max` — a measurement carries no upper bound, so `klt sim`
    grades it `no_limits_checked` and its pass verdict means nothing.
  - `missing_corner` — a ratified corner is absent, so the all-state claim
    covers fewer corners than the spec ratified.
  - `missing_rollup_name` — one (arc, state, output edge) is absent from the
    rollup while every corner still measures it, so the worst-case bounds
    cover one delay fewer than the sweep measured.

  and five the same silent failures of the **single-state** record
  (`check_report`, issue #244). It shares `check_arc_report` with the
  all-state check above but is a separate caller, so a control that only
  reaches the all-state one proves nothing about `check_report` dropping or
  mislabelling its call — and until these existed, gutting that call left the
  suite green:
  - `single_missing_arc_at_ss` — one (arc, output edge) is absent at the slow
    corner, so SS bounds one delay fewer than the rollup claims.
  - `single_missing_spec_row` — a measurement is not tagged with the spec row
    it bounds, so it is evidence for nothing the spec asked for.
  - `single_missing_limits_max` — a measurement carries no upper bound, so
    `klt sim` grades it `no_limits_checked` and its pass verdict means nothing.
  - `single_missing_corner` — a ratified corner is absent, so the
    corner-matrix claim covers fewer corners than the spec ratified.
  - `single_missing_rollup_name` — one (arc, output edge) is absent from the
    rollup while every corner still measures it, so the worst-case bounds
    cover one delay fewer than the sweep measured.

  and four more of **each** record (issue #221), for what the shared
  `check_arc_report` did not assert until a second single-state report was
  recorded: a report whose slow corner was a second copy of the typical one
  still had three corner entries and every delay name, and passed. Named here
  as the all-state record's; the single-state ones carry the `single_` prefix
  and say `arc` for `triple`:
  - `wrong_corner` — the SS corner is replaced by a copy of TT, so the report
    still has three corners and every name at each while the corner that
    binds was never simulated.
  - `repeated_rollup_name` — one delay is listed twice in the rollup, so the
    entry count is one more than the delays the sweep bounds.
  - `repeated_triple_at_ss` — one delay is listed twice at the slow corner, so
    that corner's pass count is one more than the delays it measured.
  - `missing_value_at_ss` — one delay has no value at the slow corner (a
    `.meas` that never completed), so a delay the report names was never
    bounded there.

  **A control that merely exits nonzero is not accepted.** Each one declares
  the diagnosis it expects and is failed if a *different* assertion catches
  it, because four of the five enumeration mutations are caught by the same
  oracle state-list comparison and a mutation rejected for the wrong reason
  proves nothing about the assertion it targets. A single-state control's
  expected diagnosis names its own record — `arcs: missing`, and the label
  `report measures` where the all-state controls expect `(arc, state, edge)
  triples: missing` and `all-state report measures` — so one caught by the
  other record's wording is reported *shadowed*. The label is pinned to the
  start of the diagnosis (an expectation written with a leading `^`), because
  `report` is a tail of `all-state report` and a bare substring would let a
  `check_report` passing the all-state label read as its own. The run ends
  with two self-checks of that machinery, and one of the seam it guards: the
  table is run twice in one process and must give the same twenty-three verdicts
  (no control leaks into another's inputs);
  a **shadow probe** — the `name_collision` control built the obvious way,
  by mutating `side` rather than `side_order` — must be reported *shadowed*
  rather than rejected, since the oracle comparison reads `side` and catches
  it before the name-uniqueness check it nominally targets; and an **I/O
  probe** (issue #288) refuses every file open and hands each checker the
  unmutated parsed record, which it must validate. Taking a parsed record is
  only a complete seam if the checker then opens nothing else: until #288
  `check_state_report` silently re-read the committed single-state record to
  print the cross-record comparison, so an in-memory caller still needed that
  file on disk, and the normal path could compare a second read rather than
  the one it had validated. `run_checks` now prints the comparison from the
  two copies it validated, once both pass. Refused with
  `--checks`: a control run asserts the checks *fail*, so its exit code means
  the opposite of a normal pass's.
- `arc_controls.py` — the harness behind `test_arcs.py --negative-control`,
  which delegates to it and is its only entry point: the mutation table (the
  five enumeration controls, plus one nine-entry report specification expanded
  over both records' callers), the runner that classifies each verdict as
  rejected / shadowed / quiet, the two-pass leak check and the shadow probe.
- `records/tt.report.json` — `klt sim` report (klt 0.9.1, ngspice 46 per `environment.engine_version`, TT 1.20 V 25 C). The repo pin (`sim/toolchain.json`) was ngspice 47 at the time of that run, so this record was not produced at the pin.
- `records/functional.tt.json` — per-cell, per-vector pass/fail (356 checks, 40/40 pass).
- `records/archive/` — the netlists the four `records/*.report.json` sweeps simulated, each report's complete `environment.netlist_closure` at its recorded path under `archive/<snapshot>/`, listed in `archive/index.json` with the report's own sha256. Two snapshots: `e06d761…` for the three pre-resize reports, `6d9b851…` for `corners_resized.report.json`. `scripts/check_signoff.sh` verifies every report against it before grading, then against the live netlists; a new report is committed with `python3 -I scripts/archive_sim_report.py <report>`. The procedure, and what a netlist change does to the old reports, is in [`manifests/README.md`](../../manifests/README.md#functional-reports-and-their-archived-netlists).

### Which revision to run

Three of the four committed `klt sim` reports — `tt.report.json`,
`corners.report.json` and `corner_states.report.json` — predate the
output-PMOS resize of `s5l_nand3_1`, `s5l_nand3b_1` and `s5l_nand4_1`
([decision record 0008](../../spec/decision-records/0008-item-5-margin-gap.md)),
and the decks include the live netlists. **Run the "Reproduce" commands in this
file only in a pre-resize checkout**; in this tree they would put results for a
different circuit in the historical reports' files. The fourth,
`corners_resized.report.json`, is the single-state sweep re-run after the
resize ([below](#post-resize-re-run-issue-221--pass-all-636-arc-delays-inside-the-bound));
it is reproduced with the current-design commands further down, not with
these. From the repo root:

```
source .cache/env.sh    # absolute paths, so it stays valid after the cd
git worktree add --detach .cache/pre-resize 2bcf44d3210eab8cd4dab2e3cf3505882450a7eb
cd .cache/pre-resize
```

For the **current design**, stay in this tree and write to fresh paths (the
other two multi-corner requests are run like `corners`). The first command is
the one that produced `records/corners_resized.report.json`, at commit
`6d9b851599dd36570b5e8e317e4c4c70f98652cb` with `--report-out` naming that
file; a committed record is never written over, so a reproduction goes to
`.cache/current/` and is compared from there:

```
source .cache/env.sh
mkdir -p .cache/current
klt sim verification/functional/corners.request.json --backend batch \
    --wait-for-capacity 600 -o "$PWD/.cache/current/corners" \
    --report-out .cache/current/corners.report.json
klt sim verification/functional/tt.request.json --backend local \
    -o "$PWD/.cache/current/tt" --report-out .cache/current/tt.report.json
python3 verification/functional/compare.py --report .cache/current/tt.report.json \
    --out .cache/current/functional.tt.json
```

Reproduce (pre-resize checkout): `klt sim verification/functional/tt.request.json --backend local -o <out> --report-out verification/functional/records/tt.report.json; python3 verification/functional/compare.py --report verification/functional/records/tt.report.json --out verification/functional/records/functional.tt.json; verification/functional/test_functional.sh`
— the `compare.py` call is the regeneration step for the new report, and
`test_functional.sh` then verifies what it wrote. To check the committed
records without a new sim, run `test_functional.sh` alone.

## Corner-matrix timing-arc sweep (issue #120)

The limit-checked half of T1 item 5. `tt.report.json` above applies no
`limits` at all, so the grader reads it as `no_limits_checked`; this sweep is
the one that bounds something.

- **What is measured.** Every timing arc of all 40 cells — one arc per
  `timing ()` group of the characterized Liberty, 106 of them, 0 declared
  gaps — as two delays each (rising and falling output edge, 212 total),
  50 %-of-rail to 50 %-of-rail, at each of the three ratified Liberty
  corners. **Each arc in one side-input state**: the first assignment of its
  non-switching inputs that propagates it. 30 of the 106 arcs have more than
  one propagating state, so for those this sweep bounds the one state it
  measured and not the arc (issue #124). The all-state sweep in the next
  section measures all 208 (arc, state) pairs and is what carries the
  worst-over-states claim; everything in *this* section is scoped to the
  single state named in `--arcs`.
- **Where.** One grid point: the ratified characterization grid's worst
  point, input slew 2.5074 ns and output load 0.3 pF. Stage delay is
  monotonic in both, so a pass there carries the bound over the whole 7 × 7
  grid — which is what `margin.py`'s all-points definition asserts.
- **Against what.** `limits.max` = 2.5074 ns, `sim/characterize/margin.py`'s
  `LIMIT_NS`, ratified as spec row `t_stage_delay_grid_bound` by
  [decision record 0005](../../spec/decision-records/0005-timing-margin-spec-row.md).
  A grid-validity bound, **not** a timing-closure budget.
- **How the deck handles three rails.** `.meas` thresholds are literals in
  the netlist, but 50 % of the rail differs per corner. So the stimulus is a
  unitless PWL shape (peak 1.0) scaled by the rail
  (`Bin vin 0 V = v(vdd)*v(vshape)`), giving an exactly rail-to-rail ramp of
  the grid's slew at every corner, and each output is mirrored through
  `V = v(out)/v(vdd)` — so the single literal `VAL=0.5` is 50 % of the
  actual rail in all three. Only `Vdd` is swept, as a plain DC source.
  Each arc gets its own cell instance, with its non-switching inputs tied
  straight to the rail or ground in a propagating state, so arcs cannot
  interact.
- `records/corners.report.json` — the recorded three-corner `klt sim` report
  (klt 0.9.1 client, fleet runner 0.9.0 — `major.minor` match — ngspice 47,
  batch job `klt-sim-6030b9203673`, 28 s). 212 arc delays per corner, all 212
  carrying `limits`, so the `no_limits_checked` refusal that `tt.report.json`
  draws no longer applies.

### Recorded result (one state per arc) — `fail`, 5 of 636 arc delays over the bound

**SIMULATED, never measured.** TT and FF pass with every arc inside the bound,
in the state measured.
SS / 1.08 V / 125 C fails on five rise arcs, all at the grid's extreme point:

| arc | delay | margin |
|---|---|---|
| `s5l_nand4_1` `Y<-D` rise | 2.5622 ns | **−0.0548 ns** |
| `s5l_nand4_1` `Y<-C` rise | 2.5393 ns | −0.0319 ns |
| `s5l_nand3_1` `Y<-C` rise | 2.5190 ns | −0.0116 ns |
| `s5l_nand3b_1` `Y<-C` rise | 2.5190 ns | −0.0116 ns |
| `s5l_nand4_1` `Y<-B` rise | 2.5151 ns | −0.0077 ns |

These are **the same five arcs, in the same order, with the same least margin
(−0.0548 ns)** that `margin.py` already records over the characterized Liberty
(`sim/characterize/README.md`, "Timing-margin metric"). That is an independent
reproduction: a hand-generated arc deck through `klt sim` on the batch fleet,
against NLDM tables produced by `klt characterize`, agreeing to four decimals
on the binding point. It corroborates both the deck here and the
characterization there.

Every one is a stacked-NMOS rise arc at the grid's largest slew *and* largest
load, at the slow **stretch** corner, missing by 0.3–2.2 % of the bound. As
`sim/characterize/README.md` already states, the bound is a grid-validity
bound and not a ratified delay budget, so this is a recorded property of the
slow corner at the grid's extreme, not a spec violation — and it is left as
it is. Nothing here is retuned to make it pass.

Graded with the pinned klt against a scratch manifest citing this report, T1
item 5 is **`unmet` / `check_failed`**, blocker `sim__corner__failed_count: 1`,
with `failed_rows: ["t_stage_delay_grid_bound"]`, `uncovered_rows: []`,
`declared_gaps: []` and `unratified_rows: []` — i.e. the timing-margin rule
itself is satisfied and only the measurement verdict blocks the item. That
scratch manifest is the committed one plus the delta below. Quoting the
`spec_rows` half on its own does **not** reproduce those numbers: it is the
`evidence` entry's `rows` key that puts the failing row in `failed_rows`,
and without it the same grading returns
`failed_rows: []` / `uncovered_rows: ["t_stage_delay_grid_bound"]` instead.

```
"spec_rows": { "5": [ { "id": "t_stage_delay_grid_bound",
                        "timing_margin": true } ] },
"evidence":  { "5": { "file": "verification/functional/records/corners.report.json",
                      "content_hash": <this report's provenance.input.content_hash>,
                      "rows": [ "t_stage_delay_grid_bound" ] } }
```

Re-pointing the committed manifest is [#87](https://github.com/2AMLogic/sg13cmos5l-stdcells/issues/87), not this record.

Two things #87 will need, found while grading:

- a `sim` citation's `content_hash` is checked against the report's
  **`provenance.input.content_hash`** (the netlist's hash), not the sha256 of
  the report file; citing the file hash grades `stale_evidence`;
- with the five arcs still over the bound, item 5 cannot reach `met` from this
  report. Narrowing the gap needs either a ratified delay budget or a grid
  change — both decision records, and neither is this issue's to make.

Reproduce in the [pre-resize checkout](#which-revision-to-run) (multi-corner ⇒
batch fleet, never a hand-launched local grid):

```
klt sim verification/functional/corners.request.json --backend batch \
    --wait-for-capacity 600 \
    --report-out verification/functional/records/corners.report.json
python3 verification/functional/test_arcs.py
```

### Post-resize re-run (issue #221) — `pass`, all 636 arc delays inside the bound

**SIMULATED, never measured.** The result above is the historical baseline and
stays as recorded. This is the same sweep run again after decision record 0008
resized the output PMOS of `s5l_nand3_1`, `s5l_nand3b_1` and `s5l_nand4_1` to
`w=1680n ng=2` (#219), appended as a second record. Nothing about the sweep
changed: `corners.request.json` and `tb_corners.cir` are byte-identical to the
ones the historical run used, because the deck includes the live netlists by
relative path. Only three of the 40 netlists it includes differ electrically.

- `records/corners_resized.report.json` — run from a clean checkout of commit
  `6d9b851599dd36570b5e8e317e4c4c70f98652cb`, which holds the resized netlists
  (#219) and their Liberty records (#220). klt 0.10.9 client (the pin), fleet
  runner 0.10.0 (`runner_compatibility: match`), ngspice 47 on the worker,
  batch job `klt-sim-3d852f42775a`, 62 s (15.0–15.4 s per corner).
- Its 41 inputs — the deck and the 40 cell netlists — are archived under
  `records/archive/6d9b851599dd36570b5e8e317e4c4c70f98652cb/`, each the git
  blob of that commit and each hashing to the report's own
  `environment.netlist_closure` entry. `scripts/check_signoff.sh` reads the
  archive `intact` and the report electrically current with the live netlists.
- Same coverage as the historical sweep: the 106 arcs of all 40 cells, one
  propagating state per arc, both output edges (212 delays per corner), input
  slew 2.5074 ns, output load 0.3 pF, each of the three ratified corners once.
  All 636 delays are finite and limit-checked against `limits.max` = 2.5074 ns
  under spec row `t_stage_delay_grid_bound`; `errored` and `inconclusive` are 0.

| corner | delays | inside the bound | over it | tightest margin |
|---|--:|--:|--:|---|
| TT / 1.20 V / 25 °C | 212 | 212 | 0 | +0.5511 ns (`s5l_o21ai_1` `Y<-B1` rise) |
| FF / 1.32 V / −40 °C | 212 | 212 | 0 | +1.0101 ns (`s5l_nor4_1` `Y<-D` fall) |
| SS / 1.08 V / 125 °C | 212 | 212 | 0 | **+0.0066 ns** (`s5l_o21ai_1` `Y<-B1` rise) |

**No new failure.** No delay that was inside the bound in the historical
record is over it here. The five SS rises that were over it, with the signed
margin (2.5074 ns minus delay) in both records:

| arc | delay before | delay now | margin before | margin now |
|---|--:|--:|--:|--:|
| `s5l_nand4_1` `Y<-D` rise | 2.5622 ns | 2.0960 ns | −0.0548 ns | **+0.4114 ns** |
| `s5l_nand4_1` `Y<-C` rise | 2.5393 ns | 2.0813 ns | −0.0319 ns | +0.4261 ns |
| `s5l_nand3_1` `Y<-C` rise | 2.5190 ns | 2.0671 ns | −0.0116 ns | +0.4403 ns |
| `s5l_nand3b_1` `Y<-C` rise | 2.5190 ns | 2.0671 ns | −0.0116 ns | +0.4403 ns |
| `s5l_nand4_1` `Y<-B` rise | 2.5151 ns | 2.0654 ns | −0.0077 ns | +0.4420 ns |

That is the least margin (+0.4114 ns, on the same arc) and the span (+0.4114 to
+0.4420 ns) that `margin.py` reads for these five points from the post-resize
Liberty records of #220 (`sim/characterize/README.md`): the arc deck through
`klt sim` and the NLDM tables from `klt characterize` agree again, on the
resized cells this time.

What moved, and what did not, read off the two records:

- **576 of the 636 delays are identical** to the historical record, value for
  value — 192 per corner, every arc of the 37 cells the resize did not touch.
  The two runs are seven weeks apart, on different klt releases and on two
  builds of ngspice 47 (`environment.engine_build.binary_sha256` differs), so
  the historical numbers for those cells reproduce exactly.
- **The other 60 are the three resized cells**, 20 delays per corner, and all
  60 moved. The ten rise delays per corner, the edge the resized PMOS drive,
  are faster by 0.2680–0.3517 ns at TT, 0.1706–0.3002 ns at FF and
  0.4250–0.4662 ns at SS. The ten fall delays are slower by 0.0043–0.0203 ns
  at TT, 0.0126–0.0186 ns at FF and 0.0029–0.0274 ns at SS, the direction a
  wider PMOS on the output node predicts; the sweep records the delays, not
  the cause.

What this record does not establish:

- **The worst state.** It measures one propagating state per arc, like the
  record it re-runs. The all-state record below predates the resize and is not
  re-run here, so no post-resize delay exists for any state but the first. The
  five arcs above have one propagating state each, so for them this is the
  arc; for the 30 multi-state arcs it is not. The all-state record's tightest
  SS margin, +0.0009 ns on `s5l_mux4_1` `X<-A3` rise, is on a cell the resize
  did not touch, and is tighter than anything in this record.
- **Item 5.** The manifest still cites the historical `corners.report.json`,
  and the verdict of record still reads `unmet` / `check_failed`. Citing this
  report and regenerating the verdict is a separate change under
  [#27](https://github.com/2AMLogic/sg13cmos5l-stdcells/issues/27).
- **Headroom at SS.** With the five arcs clear, the tightest single-state SS
  margin is the +0.0066 ns of `s5l_o21ai_1` `Y<-B1` rise (2.5009 ns), an arc
  the resize did not touch; it was already the tightest *passing* arc before.

One informational diagnostic is recorded. The TT corner carries
`dc_homotopy_recovery` (`recovered_via: dynamic_gmin_stepping`, severity
`info`): ngspice reached the DC operating point through dynamic gmin stepping.
klt appends it after grading and it does not change a status. FF and SS carry
no diagnostic, and every engine exit code is 0. The historical
`corners.report.json` came from a 0.9.0 runner and carries no diagnostic of
any kind; whether its TT run took the same path is not recorded in it.

Reproduce with the [current-design commands](#which-revision-to-run).
`test_arcs.py` validates the committed record's shape and prints the numbers
in the two tables and the two bullets on what moved — the per-corner counts
and tightest margins, the identical-delay counts, the rise and fall spans, and
the five arcs' delays and margins in both records:

```
python3 verification/functional/test_arcs.py
scripts/check_signoff.sh    # archive intact, report current with the live netlists
```

## All-state arc sweep (issue #124)

The sweep above measures each arc in **one** propagating side-input state.
This one measures it in **every** one. Same 106 arcs, same grid point, same
three corners, same `limits.max` = 2.5074 ns, same spec row
`t_stage_delay_grid_bound` — only the measured population widens, from 106
arcs to the **208 propagating (arc, state) pairs**, i.e. 416 delays per
corner against 212. Recorded separately, because recorded results are
append-only: `corners.*` is byte-for-byte unchanged by this work.

- **Why.** Decision record 0005 section 3 bounds "every timing arc"; the
  single-state deck evidences that in one admissible state per arc. For the
  30 multi-state arcs (8 of them non-unate) a different state could be
  slower, and no state other than the first had been simulated. See the
  [0005 addendum of 2026-11-14](../../spec/decision-records/0005-timing-margin-spec-row.md),
  which reads the row as the worst delay over every propagating state.
- **What is measured.** For every (arc, state) pair, the rising and the
  falling output-edge delay, 50 %-of-rail to 50 %-of-rail, at TT / FF / SS.
  Covering every state is also what gives each **non-unate** arc both
  input-edge directions per output edge, which the single-state deck cannot
  have: `test_arcs.py` asserts that it does rather than assuming it.
- **How it is named.** Each measurement name carries its state —
  `d_s5l_a21o_1_x_a1_s_a2_1_b1_0_r` is A1→X rise with A2 held high and B1
  low. `_s_` separates arc from state, and the level is its own `_` field
  because every pin name already ends in a digit (`a2_1`, not `a21`). All
  416 names are unique, asserted.
- **The assertions carry their own controls.** Both all-state assertion
  blocks — the enumeration against the RTL oracle, and the report's coverage
  and shape — are backed by fourteen committed negative controls
  (`test_arcs.py --negative-control`, issues #148 and #221), and the
  single-state record's `check_report`, which shares that shape check but is
  reached through its own caller, by nine more (issues #244 and #221). Each must be
  rejected by the assertion it names rather than merely making the check exit
  nonzero. They are listed above; `test_functional.sh` runs them on every
  pass, so weakening one of these assertions fails the suite instead of going
  quietly green.
- **Same deck, longer list.** `tb_corner_states.cir` is `tb_corners.cir`'s
  generator over `arc_states()` instead of `arcs()`, and both enumerations
  read one shared `propagating_states()` helper, so they cannot disagree
  about what propagates. One self-contained job keeps every per-arc
  state comparison inside a single deck, environment and solver run.
- `records/corner_states.report.json` — the recorded three-corner `klt sim`
  report (klt 0.9.1 client — the `layout/toolchain.json` pin at the time of
  that run, run via `uvx --from klayout-tools==0.9.1` — fleet runner 0.9.0,
  `major.minor` match, ngspice 47, batch job `klt-sim-5a89364ff41a`, 73 s,
  64.4–64.6 s per corner). 416 delays per corner, all 416 carrying `limits`
  and the spec row.

### Recorded result — `fail`, the same 5 of 1248 delays over the bound

**SIMULATED, never measured.** The verdict does not move, but the margins do.

| corner | delays | over the bound | tightest passing margin |
|---|--:|---|--:|
| TT / 1.20 V / 25 °C | 416 | 0 | +0.5038 ns (`s5l_nand4_1` `Y<-D` rise) |
| FF / 1.32 V / −40 °C | 416 | 0 | +0.9596 ns (`s5l_nand4_1` `Y<-D` rise) |
| SS / 1.08 V / 125 °C | 416 | 5 | **+0.0009 ns** (`s5l_mux4_1` `X<-A3` rise) |

**No arc that passed in its first state fails in another.** SS is over the
bound on exactly the five stacked-NMOS rise arcs the single-state record
already names (`s5l_nand3_1` `Y<-C`, `s5l_nand3b_1` `Y<-C`, `s5l_nand4_1`
`Y<-{B,C,D}`), at the same values; all five are single-state arcs, so
widening the state coverage could not have changed them. TT and FF pass all
416.

**The headline finding is a margin, not a failure.** At SS the worst state is
slower than the first on **41 of the 60 multi-state arc edges**, by up to
**+0.3610 ns** — 14.4 % of the bound (39 of 60 at TT, 38 of 60 at FF). The
library's tightest *passing* margin at SS therefore drops from the +6.55 ps
that prompted this issue to **+0.86 ps**, 0.03 % under the bound, on
`s5l_mux4_1` `X<-A3` rise holding `A0=1 A1=1 A2=1 S0=1 S1=1`. That arc has
eight propagating states spanning 2.43480–2.50654 ns, and `arcs()` happened
to pick the **fastest** of them (+72.60 ps). 16 of the 416 passing delays sit
within 50 ps of the bound at SS, where the single-state record had 9 of 212.

The arc the issue was filed about is **exonerated**: `s5l_o21ai_1` `Y<-B1`
rise is slowest in the state already measured — 2.50085 ns, against
2.49603 ns and 2.50083 ns for its other two states.

**What bounds those numbers.** The 152 *single*-state arc edges have one
state each, so any difference between this record and `corners.report.json`
is numerical — a 208-instance deck gives a different matrix and a different
adaptive timestep. That spread is **≤ 0.2 ps** across all three corners
(worst: `s5l_and4_1` `X<-B` fall at FF). The state spreads above are up to
1800× that, so they are an effect and not solver noise. `test_arcs.py` prints
both spreads side by side on every run for exactly this reason.

### Every multi-state arc edge, per corner

Complete: all 30 multi-state arcs × 2 output edges, sorted by SS state
spread. "single" is the state `corners.report.json` measured; "worst" is the
worst over all of the arc's states in this run (**bold** where they differ).
All values in ns, SIMULATED.

| arc | edge | states | TT single → worst | FF single → worst | SS single → worst | SS worst state | SS margin |
|---|---|--:|---|---|---|---|--:|
| `s5l_mux4_1` `X<-S0` | fall | 16 | 1.1884 → **1.5038** | 0.7542 → **1.0346** | 1.9338 → **2.2948** | `A0=1 A1=1 A2=1 A3=0 S1=1` | +0.2126 |
| `s5l_a221oi_1` `Y<-C1` | rise | 9 | 1.3429 → **1.5247** | 0.8991 → **0.9968** | 1.8563 → **2.1874** | `A1=1 A2=0 B1=1 B2=0` | +0.3200 |
| `s5l_a22oi_1` `Y<-A2` | rise | 3 | 1.6085 → **1.8294** | 1.1736 → **1.3412** | 2.0886 → **2.4010** | `A1=1 B1=1 B2=0` | +0.1064 |
| `s5l_mux4_1` `X<-S1` | fall | 16 | 1.2049 → **1.4828** | 0.7760 → **1.0227** | 1.9503 → **2.2601** | `A0=1 A1=1 A2=1 A3=0 S0=1` | +0.2473 |
| `s5l_a22oi_1` `Y<-A1` | rise | 3 | 1.5993 → **1.8186** | 1.1641 → **1.3308** | 2.0783 → **2.3870** | `A2=1 B1=1 B2=0` | +0.1204 |
| `s5l_mux4_1` `X<-A0` | fall | 8 | 0.9755 → **1.2010** | 0.6359 → **0.8242** | 1.5662 → **1.8568** | `A1=1 A2=1 A3=1 S0=0 S1=0` | +0.6506 |
| `s5l_mux4_1` `X<-A1` | fall | 8 | 1.0825 → **1.2585** | 0.7069 → **0.8487** | 1.7255 → **1.9615** | `A0=1 A2=1 A3=1 S0=1 S1=0` | +0.5459 |
| `s5l_a22oi_1` `Y<-B2` | rise | 3 | 1.5754 → **1.6942** | 1.1260 → **1.1925** | 2.0959 → **2.3152** | `A1=1 A2=0 B1=1` | +0.1922 |
| `s5l_a221oi_1` `Y<-A2` | rise | 3 | 1.5956 → **1.7496** | 1.1386 → **1.2550** | 2.1132 → **2.3310** | `A1=1 B1=1 B2=0 C1=0` | +0.1764 |
| `s5l_a22oi_1` `Y<-B1` | rise | 3 | 1.5663 → **1.6837** | 1.1172 → **1.1830** | 2.0850 → **2.3011** | `A1=1 A2=0 B2=1` | +0.2063 |
| `s5l_a221oi_1` `Y<-A1` | rise | 3 | 1.5856 → **1.7385** | 1.1281 → **1.2439** | 2.1016 → **2.3168** | `A2=1 B1=1 B2=0 C1=0` | +0.1906 |
| `s5l_a21oi_1` `Y<-B1` | rise | 3 | 1.5565 → **1.6722** | 1.0970 → **1.1611** | 2.0764 → **2.2900** | `A1=1 A2=0` | +0.2174 |
| `s5l_xor2_1` `X<-A` | fall | 2 | 0.9525 → **1.0900** | 0.6547 → **0.7457** | 1.5059 → **1.7149** | `B=1` | +0.7925 |
| `s5l_mux4_1` `X<-A2` | fall | 8 | 1.1596 → **1.3099** | 0.7528 → **0.8694** | 1.8527 → **2.0578** | `A0=1 A1=1 A3=1 S0=0 S1=1` | +0.4496 |
| `s5l_mux4_1` `X<-A0` | rise | 8 | 1.2861 → **1.4288** | 0.9194 → **1.0104** | 1.9142 → **2.1154** | `A1=1 A2=1 A3=1 S0=0 S1=0` | +0.3920 |
| `s5l_mux4_1` `X<-A3` | fall | 8 | 1.1965 → **1.2955** | 0.7617 → **0.8314** | 1.9233 → **2.0725** | `A0=1 A1=1 A2=1 S0=1 S1=1` | +0.4349 |
| `s5l_mux2_1` `X<-S` | fall | 2 | 0.9649 → **1.0707** | 0.6493 → **0.7347** | 1.5388 → **1.6864** | `A0=1 A1=0` | +0.8210 |
| `s5l_a221oi_1` `Y<-B2` | rise | 3 | 1.6024 → **1.6772** | 1.1287 → **1.1700** | 2.1582 → **2.3041** | `A1=1 A2=0 B1=1 C1=0` | +0.2033 |
| `s5l_xor2_1` `X<-A` | rise | 2 | 1.1315 → **1.2155** | 0.7737 → **0.7865** | 1.7171 → **1.8616** | `B=1` | +0.6458 |
| `s5l_a221oi_1` `Y<-B1` | rise | 3 | 1.5926 → **1.6664** | 1.1190 → **1.1599** | 2.1460 → **2.2898** | `A1=1 A2=0 B2=1 C1=0` | +0.2176 |
| `s5l_mux4_1` `X<-A1` | rise | 8 | 1.4392 → **1.5390** | 1.0299 → **1.0950** | 2.1276 → **2.2656** | `A0=1 A2=1 A3=1 S0=1 S1=0` | +0.2418 |
| `s5l_mux2_2` `X<-S` | fall | 2 | 0.6741 → **0.7576** | 0.4492 → **0.5268** | 1.0420 → **1.1565** | `A0=1 A1=0` | +1.3509 |
| `s5l_mux4_1` `X<-A2` | rise | 8 | 1.5737 → **1.6434** | 1.1331 → **1.1767** | 2.3036 → **2.4017** | `A0=1 A1=1 A3=1 S0=0 S1=1` | +0.1057 |
| `s5l_mux4_1` `X<-S1` | rise | 16 | 1.5266 → **1.5886** | 1.0499 → **1.0562** | 2.2848 → **2.3821** | `A0=1 A1=1 A2=1 A3=0 S0=1` | +0.1253 |
| `s5l_a21oi_2` `Y<-B1` | rise | 3 | 1.0708 → **1.1269** | 0.7146 → **0.7507** | 1.4649 → **1.5604** | `A1=1 A2=0` | +0.9471 |
| `s5l_mux4_1` `X<-S0` | rise | 16 | 1.5860 → **1.6218** | 1.1192 → **1.1294** | 2.3425 → **2.4364** | `A0=1 A1=1 A2=1 A3=0 S1=1` | +0.0710 |
| `s5l_xor2_1` `X<-B` | fall | 2 | 1.0152 → **1.0775** | 0.6923 → **0.7388** | 1.6109 → **1.6947** | `A=1` | +0.8127 |
| `s5l_mux4_1` `X<-A3` | rise | 8 | 1.6753 → **1.7261** | 1.2144 → **1.2475** | 2.4348 → **2.5065** | `A0=1 A1=1 A2=1 S0=1 S1=1` | +0.0009 |
| `s5l_mux2_2` `X<-A0` | fall | 2 | 0.6990 → **0.7435** | 0.4857 → **0.5311** | 1.0647 → **1.1145** | `A1=1 S=0` | +1.3929 |
| `s5l_a21o_1` `X<-B1` | fall | 3 | 0.9428 → **0.9765** | 0.5891 → **0.6146** | 1.5491 → **1.5983** | `A1=1 A2=0` | +0.9091 |
| `s5l_a21o_2` `X<-B1` | fall | 3 | 0.6539 → **0.6872** | 0.3941 → **0.4191** | 1.0516 → **1.0999** | `A1=1 A2=0` | +1.4075 |
| `s5l_mux2_1` `X<-S` | rise | 2 | 1.1821 → **1.1982** | 0.8172 → **0.8172** | 1.7878 → **1.8356** | `A0=1 A1=0` | +0.6718 |
| `s5l_mux2_1` `X<-A0` | fall | 2 | 0.9882 → **1.0295** | 0.6811 → **0.7239** | 1.5625 → **1.6082** | `A1=1 S=0` | +0.8992 |
| `s5l_a21o_1` `X<-B1` | rise | 3 | 1.3820 → **1.4070** | 0.9828 → **0.9988** | 2.0293 → **2.0649** | `A1=1 A2=0` | +0.4425 |
| `s5l_a21o_2` `X<-B1` | rise | 3 | 1.0087 → **1.0311** | 0.7485 → **0.7630** | 1.4326 → **1.4648** | `A1=1 A2=0` | +1.0426 |
| `s5l_mux2_2` `X<-S` | rise | 2 | 0.8066 → **0.8066** | 0.5797 → **0.5797** | 1.1895 → **1.2040** | `A0=1 A1=0` | +1.3034 |
| `s5l_xor2_1` `X<-B` | rise | 2 | 1.2094 → 1.2094 | 0.8110 → **0.8110** | 1.8420 → **1.8477** | `A=1` | +0.6597 |
| `s5l_a22oi_1` `Y<-A2` | fall | 3 | 1.5021 → **1.5048** | 1.1194 → **1.1207** | 2.0352 → **2.0382** | `A1=1 B1=1 B2=0` | +0.4692 |
| `s5l_a221oi_1` `Y<-A2` | fall | 3 | 1.5134 → **1.5161** | 1.1350 → **1.1366** | 2.0482 → **2.0513** | `A1=1 B1=1 B2=0 C1=0` | +0.4561 |
| `s5l_a22oi_1` `Y<-A1` | fall | 3 | 1.5875 → **1.5902** | 1.2295 → **1.2309** | 2.0845 → **2.0873** | `A2=1 B1=1 B2=0` | +0.4201 |
| `s5l_a221oi_1` `Y<-A1` | fall | 3 | 1.5999 → **1.6027** | 1.2467 → **1.2483** | 2.0978 → **2.1006** | `A2=1 B1=1 B2=0 C1=0` | +0.4068 |
| `s5l_xnor2_1` `Y<-B` | rise | 2 | 1.6731 → 1.6731 | 1.1767 → **1.1767** | 2.2865 → 2.2865 | `A=0` | +0.2209 |
| `s5l_xnor2_1` `Y<-B` | fall | 2 | 1.5122 → 1.5122 | 1.1269 → 1.1269 | 2.0504 → 2.0504 | `A=0` | +0.4570 |
| `s5l_xnor2_1` `Y<-A` | rise | 2 | 1.7896 → 1.7896 | 1.3030 → 1.3030 | 2.3512 → 2.3512 | `B=0` | +0.1562 |
| `s5l_xnor2_1` `Y<-A` | fall | 2 | 1.5834 → 1.5834 | 1.2241 → 1.2241 | 2.0805 → 2.0805 | `B=0` | +0.4269 |
| `s5l_o21ai_1` `Y<-B1` | rise | 3 | 1.9563 → 1.9563 | 1.4948 → 1.4948 | 2.5009 → 2.5009 | `A1=0 A2=1` | +0.0066 |
| `s5l_o21ai_1` `Y<-B1` | fall | 3 | 1.5087 → 1.5087 | 1.1118 → 1.1118 | 2.0491 → 2.0491 | `A1=0 A2=1` | +0.4583 |
| `s5l_mux2_2` `X<-A1` | rise | 2 | 0.8757 → 0.8757 | 0.6050 → **0.6050** | 1.2978 → 1.2978 | `A0=0 S=1` | +1.2096 |
| `s5l_mux2_2` `X<-A1` | fall | 2 | 0.7542 → 0.7542 | 0.5125 → 0.5125 | 1.1512 → 1.1512 | `A0=0 S=1` | +1.3562 |
| `s5l_mux2_2` `X<-A0` | rise | 2 | 0.7896 → 0.7896 | 0.5412 → **0.5412** | 1.1767 → 1.1767 | `A1=0 S=0` | +1.3307 |
| `s5l_mux2_1` `X<-A1` | rise | 2 | 1.2598 → 1.2598 | 0.8486 → **0.8486** | 1.9075 → 1.9075 | `A0=0 S=1` | +0.6000 |
| `s5l_mux2_1` `X<-A1` | fall | 2 | 1.0498 → 1.0498 | 0.7121 → 0.7121 | 1.6574 → 1.6574 | `A0=0 S=1` | +0.8500 |
| `s5l_mux2_1` `X<-A0` | rise | 2 | 1.1678 → 1.1678 | 0.7840 → **0.7840** | 1.7765 → 1.7765 | `A1=0 S=0` | +0.7309 |
| `s5l_a22oi_1` `Y<-B2` | fall | 3 | 1.5246 → 1.5246 | 1.1388 → 1.1388 | 2.0651 → 2.0651 | `A1=0 A2=0 B1=1` | +0.4423 |
| `s5l_a22oi_1` `Y<-B1` | fall | 3 | 1.6110 → 1.6110 | 1.2508 → 1.2508 | 2.1135 → 2.1135 | `A1=0 A2=0 B2=1` | +0.3939 |
| `s5l_a221oi_1` `Y<-C1` | fall | 9 | 1.8759 → 1.8759 | 1.4950 → 1.4950 | 2.4080 → 2.4080 | `A1=0 A2=0 B1=0 B2=0` | +0.0994 |
| `s5l_a221oi_1` `Y<-B2` | fall | 3 | 1.5458 → 1.5458 | 1.1620 → 1.1620 | 2.0915 → 2.0915 | `A1=0 A2=0 B1=1 C1=0` | +0.4160 |
| `s5l_a221oi_1` `Y<-B1` | fall | 3 | 1.6338 → 1.6338 | 1.2765 → 1.2765 | 2.1398 → 2.1398 | `A1=0 A2=0 B2=1 C1=0` | +0.3676 |
| `s5l_a21oi_2` `Y<-B1` | fall | 3 | 1.3553 → 1.3553 | 1.0498 → 1.0498 | 1.7513 → 1.7513 | `A1=0 A2=0` | +0.7561 |
| `s5l_a21oi_1` `Y<-B1` | fall | 3 | 1.8247 → 1.8247 | 1.4429 → 1.4429 | 2.3392 → 2.3392 | `A1=0 A2=0` | +0.1682 |

The 76 single-state arcs are unchanged by construction and are not listed;
their values are `corners.report.json`'s, inside the ≤ 0.2 ps numerical
spread above.

Reproduce in the [pre-resize checkout](#which-revision-to-run) (multi-corner ⇒
batch fleet, never a hand-launched local grid):

```
klt sim verification/functional/corner_states.request.json --backend batch \
    --wait-for-capacity 600 \
    --report-out verification/functional/records/corner_states.report.json
python3 verification/functional/test_arcs.py
```
