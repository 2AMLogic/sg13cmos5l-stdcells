# Roadmap

sg13cmos5l-stdcells is a port of the 8-track `sg13g2-stdcells` library to IHP
SG13CMOS5L: 40 generated combinational cells, their views, and the evidence
that they meet the ratified spec. The deliverable it is driving toward is
tier 1 (T1, sim-validated) graded on all 11 items by `klt signoff`, with every
cell produced by the origin's generators taken by pinned reference. The
synthesis benchmark against the PDK's own `sg13cmos5l_stdcell`, through the
same open flow, is inside that milestone, not a step after it: item 8 grades
`met` only when its report carries the ratified benchmark rows with their
evidence (#30).

Status as of 2026-12-21, `main` @ `808b166`; the tracker was re-read the same
day. The item-2 statements alone were re-read on 2026-12-22 against `main` @
`31a94d5` and the census section of that date; nothing else was re-verified
then. The klt pin and the #187 and #190 statements were updated on 2026-12-23
with the pin move itself. The DRC and LVS entries reflect the 2026-12-25
census on `c900585`. Tracker for the gap to T1: #6. Verdict of record:
[`manifests/sg13cmos5l-stdcells.signoff.json`](manifests/sg13cmos5l-stdcells.signoff.json).
[`WORK_PLAN.md`](WORK_PLAN.md) is the generated label view; this file is the
sequence and its reasons. Every number below is simulated; nothing is measured.

## Where it stands

On the README's maturity ladder the position still reads **spec ratified**,
even though the retarget has begun: in the 2026-12-22 census 35 of the 40
cells are generated on `main`. The [first DRC and LVS census](layout/drc-lvs/README.md)
covers those 35 cells.

The signoff record grades **3 of 11 T1 items met** and one `not_applicable`
(item 6) (klt 0.10.9):

| # | Item | Verdict of record | Evidence on `main` | Open issue |
|---|---|---|---|---|
| 1 | Design sources | met | `design/cells.json`, `design/gen_netlists.py`, 40 netlists, 40 `rtl/` models, `verification/item1-attest.json` | — |
| 2 | Layout | unmet (`no_evidence`) | 35 of 40 cells generated under `layout/gds/` at layout pin `233aaf6` (2026-12-22 section of [`layout/census.md`](layout/census.md)). The generator refuses the other five on the channel track count. No item-2 evidence in the manifest | #24 |
| 3 | DRC clean | unmet (`no_evidence`) | 35 cells and one abutted row report `clean` within the [curated deck's coverage](layout/drc-lvs/README.md#drc-coverage) | #25 |
| 4 | LVS clean | unmet (`no_evidence`) | 35 cells report `match` with `combine_devices` enabled. Bodies remain unverified and the separate power check is unchecked | #26 |
| 5 | Corner verification | unmet (`check_failed`) | Liberty at TT, FF and SS for all 40 cells (`sim/characterize/records/`), three-corner limit-checked sweeps — one propagating state per arc (`verification/functional/records/corners.report.json`) and every propagating state (`corner_states.report.json`) — both recorded **fail**: 2 of 3 corners pass | #27, #219, #220, #221 |
| 6 | Monte Carlo | not_applicable | `verification/item6-not-applicable.{md,json}`, cited in the manifest with `spec/target-spec.md` (its `Status: ratified` line is metadata from decision record 0010) | — |
| 7 | Post-layout verification | unmet (`no_evidence`) | none | #29 |
| 8 | Characterization report | unmet (`no_evidence`) | none | #30 |
| 9 | Testbenches shipped | met | `sim/attest/item9.envelope.json` | — |
| 10 | Repo hygiene | met | `manifests/evidence/item-10-repo-hygiene.json` | — |
| 11 | Power delivery | unmet (`no_evidence`) | none | #32 |

Two facts shape everything below. Both are now ruled; neither is delivered.

- **Item 5 has a ruled fix that is not yet ratified.** Decision record
  [0005](spec/decision-records/0005-timing-margin-spec-row.md) ratified the
  grid-validity bound (stage delay ≤ 2.5074 ns) as the timing-margin row. TT
  and FF pass; at SS / 1.08 V / 125 °C five stacked-NMOS rise arcs exceed it
  by at most 0.0548 ns (`s5l_nand4_1` `Y<-D`), and the all-state sweep (208
  (arc, state) pairs, 416 delays per corner) fails on the same five. #129 is
  closed: the ruling was to fix the design, not the row. Decision record
  [0008](spec/decision-records/0008-item-5-margin-gap.md) realizes it as
  widening the output PMOS of `s5l_nand3_1`, `s5l_nand3b_1` and `s5l_nand4_1`
  to 1680n ng=2; its probe clears the bound at all three corners (worst SS
  margin +0.4113 ns). 0008 still reads `proposed`, so nothing downstream of
  it has started. #87 is closed: the verdict of record reads `unmet`
  (`check_failed`), which is what the cited report shows.
- **Item 2 is parked on a named upstream gap.** The ruling on #24 keeps the
  designed-once rule and the ratified 40-cell scope. PR #316 moved the layout
  generator pin in [`reuse.lock.json`](reuse.lock.json) to `233aaf6` and
  added the 2026-12-22 section of [`layout/census.md`](layout/census.md): 35
  of 40 cells place on the 3360 nm row and their GDS is committed, with the
  upstream run and this checkout's vendored pair giving the same 40 outcomes.
  The generator refuses the other five (`s5l_mux2_1`, `s5l_mux2_2`,
  `s5l_mux4_1`, `s5l_xnor2_1`, `s5l_xor2_1`), each because it needs more than
  the one Metal1 channel track the row allows. That is the one upstream gap
  of the four still open (see Blocked and waiting). The
  netlist generator is pinned separately (now `b53b797f`, with shared finger
  folding turned off by the adapter), so 15 of the 35
  placed cells draw finger counts that differ from the committed SPICE.
  Changing only `ng` preserved the [controlled LVS verdicts](layout/drc-lvs/README.md#finger-count-controls).
  The effect on post-layout characterization (#29) remains open. The
  2026-12-07 section, at pin `b1773cd` (PR #297), placed 6 of 40 and is kept
  there as history. Items 3, 4, 7 and 11 hang off #24.

## Now

What can start today is tracked in [`WORK_PLAN.md`](WORK_PLAN.md), regenerated
from live GitHub label state by the Guide triage role — see its `Very
Important`, `Important` and `Ready` sections there. This section carries no
hand-written work rows (issue #186): a Now row is built and closed within the
hour, so a row written here is stale by the time it merges — the same
reasoning that removed the `(#N)` references (#180), applied to the row
itself. The gate `scripts/check_roadmap_now.py` rejects any hand-written work
row under this heading, numbered or bulleted.

## Next

Unblocked by a named item below, in dependency order.

- **Land the item-5 sizing change**, in the order #219 → #220 → #221, with
  #222 and #223 beside it. #219 lands the three resized netlists from the
  pinned generator. #220 appends their characterization at the three ratified
  corners beside the existing records. #221 then records a new three-corner
  sweep report from the revision that holds both, so the sweep does not start
  when #219 lands. #222 re-fits the three layouts once #219 lands, and #223
  amends decision record 0002 once 0008 is accepted. Done when the signoff
  record reads item 5 met from the new report (#27).
- **Generate all 40 cells** (#24). Done when 40 GDS reproduce from the pinned
  generator with `--check` clean, the manifest gains item-2 evidence and the
  signoff record reads item 2 met. The five the generator refuses in the
  2026-12-22 census wait on upstream capability — never hand-drawn here.
- **DRC and LVS on every generated cell** (#25, #26, after #24): `klt drc`
  clean with coverage quoted; `klt lvs` match against the item-1 netlists.
  [`layout/README.md`](layout/README.md) records four cited rules the default
  deck does not implement, so expect deck findings first.
- **Power delivery** (#32, after #24 and #26): `klt erc` supply spec, LVS
  carrying the supplies.
- **Post-layout re-characterization** (#29, after #24, #26 and #27), then the
  **characterization report and synthesis benchmark** (#30, after #27, #29).

## Later

Direction, each with the question that comes first.

- **Synthesis benchmark against `sg13cmos5l_stdcell`** (inside T1: item 8,
  #30). The synthesis-stage comparison came first (#352, recorded
  2026-12-28 in [`flow/benchmark/records/`](flow/benchmark/records/)):
  three purely combinational designs, and on the committed views this
  library is about 2x the PDK's area at 0.63-0.71x its delay, labeled a
  preliminary result. Seeded-vector switching energy was added on 2026-12-29
  (#376): 1.24-1.37x the PDK's, also preliminary. A first routed comparison (#362, recorded 2026-12-28 in
  [`flow/routed/records/`](flow/routed/records/)) routes all six runs when
  place-and-route is given no clock; with one, this library's three runs fail
  in placement. The open questions are that failure, the graded comparison and
  whether the design set should grow before it; the spec leaves the designs
  to the benchmark issue and requires purely combinational designs while
  sequential cells are deferred.
- **8-track row on this metal stack.** Does a 3.36 µm row with Metal1-only
  routing give every pin a routing-grid point, or does the 3.78 µm fallback
  apply? Answered by the generated cells and the benchmark's routability.
- **Sequential cells** (stretch: 8) and the 120-cell stretch set. When does
  the origin's setup/hold characterization exist, and has the 40-cell set
  graded T1?

## Blocked and waiting

Agents do not edit the ratified spec to make a result pass, and do not accept
a decision record on the operator's behalf.

- **#24: item 2 (layout)** waits on one upstream gap: sg13g2-stdcells#384
  (multi-track channel routing on 3360 nm rows), still open. In the
  2026-12-22 census, at layout pin `233aaf6`, the five cells the generator
  refuses (`s5l_mux2_1`, `s5l_mux2_2`, `s5l_mux4_1`, `s5l_xnor2_1`,
  `s5l_xor2_1`) each need more than the one Metal1 channel track the row
  allows. The channel is the first gap the generator reaches for them;
  whether another lies behind it is unmeasured. #384 was filed on 2026-12-10
  for the 25 cells the 2026-12-07 section's upstream run refused on channel
  tracks: all 25 now place, and the five are cells that section refused for
  other gaps. The other three gaps filed that day are closed
  (sg13g2-stdcells#386 and #387 on 2026-12-10, #385 on 2026-12-11). The pin
  measured on 2026-12-22 postdates all three, and the census section
  "Outcomes changed from 2026-12-07" records what moved. The pin bump and
  re-measured census are done (PR #316). #24's 2026-12-22 note withdrew its
  park on #385 and keeps the one on #384: the next run here follows an
  upstream change that addresses the five. Five layouts are still missing,
  and item 2 remains `unmet` (`no_evidence`) because the manifest has no
  item-2 evidence entry.
- **#219: the item-5 sizing change** waits on three things its body names:
  decision record 0008 reaching `accepted`; an upstream `sg13g2-stdcells`
  revision that can size the output pull-up of these three cells alone (the
  pinned engine shares one PMOS width between output stages and inverters, so
  the change as configured today would alter all 40 netlists); and a signoff
  path that still verifies the three historical reports against their
  original inputs once the netlists change. #220 and #222 wait on #219; #221
  waits on #219 and #220; #223 waits on 0008's acceptance.
- **#27: item 5 tracker** stays open until that chain reaches the verdict
  of record. Items 7 and 8 inherit the outcome through it.
- **#187: `ci.yml` byte pin in the item-10 attestation** is no longer
  blocked. The operator released its park on 2026-12-22, and decision record
  [0011](spec/decision-records/0011-klt-pin-bump-yaml-attest.md) moves the
  pin in `layout/toolchain.json` to 0.10.9 and pins `ci.yml` by its parsed
  YAML (`"attest": "yaml"`), so a comment edit there no longer needs a
  re-attest. #190, a wording fix that waited on #187, can start once this is
  on `main`.

## Not planned

- Cell generators designed here (they come from `sg13g2-stdcells` by pinned
  reference), and hand-drawn cells.
- Closing the item-5 gap by changing the characterization grid row, ratifying
  a delay budget, or recording item 5 as accepted-unmet (decision record 0008,
  rejected options).
- Narrowing item 2 to the cells the generator can place today, or a local
  layout-generator divergence (ruling on #24).
- Comparisons against SG13G2, the origin's numbers or any published library;
  the only baseline is `sg13cmos5l_stdcell` through the same open flow.
- Any tier above T1 before T1 is graded.

## Open direction questions

1. Decision record 0008 has read `proposed` since 2026-11-19 and no open
   issue tracks its acceptance. Does the operator accept it as written, and
   by what step does a record move from `proposed` to `accepted` in this repo?
2. #219 needs signoff to keep verifying the three historical functional
   reports against their original inputs after the three netlists change, and
   no issue owns that design. Which is intended: pin the historical netlists
   beside the reports, or supersede the reports with the post-resize sweep?
3. With #87 closed, re-pointing manifest evidence `5` at the post-resize
   report (#221's output) and regenerating the verdict has no owner (builder
   note on #27, 2026-11-29). Should that be a new child of #27?
4. All five cells the generator still refuses in the 2026-12-22 census need
   more than one Metal1 channel track on the 3.36 µm row. If
   sg13g2-stdcells#384 cannot be met on that row, is the 3.78 µm fallback (a
   new decision record citing the generator evidence, per
   `spec/target-spec.md`) the intended response, and who calls it?
