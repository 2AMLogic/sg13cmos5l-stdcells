# Roadmap

The target is tier 1 (T1, sim-validated) for the 40 combinational cells in
the SG13CMOS5L port of the 8-track `sg13g2-stdcells` library. All 11 T1 items
are graded by `klt signoff`. The generators come from the origin by pinned
reference. Item 8 includes the synthesis benchmark against the PDK's
`sg13cmos5l_stdcell` through the same open flow. [Ratified spec](spec/target-spec.md) ·
[T1 tracker #6](https://github.com/2AMLogic/sg13cmos5l-stdcells/issues/6)

## Where it stands

As of **2026-12-31**, downstream [`origin/main` at `18358a9`](https://github.com/2AMLogic/sg13cmos5l-stdcells/commit/18358a9303f16da708d1c32b60c13abe56060c5c)
has layouts for **39 of 40** cells. The klt 0.10.9 verdict records **3 of 11
T1 items met**, one `not_applicable` and seven unmet. The table gives the
committed grade alongside the available runs. Performance figures are simulated.
[Signoff verdict](manifests/sg13cmos5l-stdcells.signoff.json) ·
[Block manifest and evidence citations](manifests/sg13cmos5l-stdcells.json)

| # | Item | Verdict of record | Evidence at `18358a9` | Tracker |
|---|---|---|---|---|
| 1 | Design sources | met | The [catalog](design/cells.json) defines 40 cells with [SPICE netlists](design/netlists/) and [RTL models](rtl/). [Item 1 attestation](verification/item1-attest.json) | — |
| 2 | Layout | unmet (`no_evidence`) | 39 [committed streams](layout/gds/) reproduce at layout pin `855f7a27`. The compound-gate `s5l_mux4_1` needs 15 Metal1 channel tracks on a row with one available. [Dec 29 census](layout/census.md) · [Generator pins](reuse.lock.json) | [#24] |
| 3 | DRC clean | unmet (`no_evidence`) | The curated deck reports clean on all 39 cells and both tested abutted rows, within its modelled rules. After the NAND redraw the PDK maximal deck reports 2,940 markers across the standalone cells and 3,588 on the 47-instance row. [Curated DRC coverage and runs](layout/drc-lvs/README.md) · [Maximal-deck redraw](layout/drc-lvs/maximal.md#output-stage-redraw) | [#25] |
| 4 | LVS clean | unmet (`no_evidence`) | All 39 cells match with device combining enabled, including the three redrawn NANDs against the resized netlists. LVS warns that device bodies are unverified and reports the separate power-connectivity check as `unchecked`. [LVS census and limits](layout/drc-lvs/README.md) | [#26] |
| 5 | Corner verification | unmet (`check_failed`) | The manifest cites the [pre-resize single-state sweep](verification/functional/records/corners.report.json). TT and FF passed. Five SS rise arcs exceeded the 2.5074 ns bound in both that run and the [all-state sweep](verification/functional/records/corner_states.report.json). The committed [three-corner Liberty records](sim/characterize/README.md) also predate the resize. | [#27], [#220], [#221] |
| 6 | Monte Carlo | `not_applicable` | [Item 6 statement](verification/item6-not-applicable.json) and [ratified spec](spec/target-spec.md) | — |
| 7 | Post-layout verification | unmet (`no_evidence`) | Post-layout re-characterization is pending. | [#29] |
| 8 | Characterization report | unmet (`no_evidence`) | Preliminary synthesis and routed comparisons are available. The graded datasheet and benchmark rows are pending. [Benchmark results below](#later) | [#30] |
| 9 | Testbenches shipped | met | [Item 9 attestation](sim/attest/item9.envelope.json) | — |
| 10 | Repo hygiene | met | [Item 10 attestation](manifests/evidence/item-10-repo-hygiene.json) | — |
| 11 | Power delivery | unmet (`no_evidence`) | ERC is clean on 39 standalone cells. The 39-cell row has four `erc.missing_tie` findings under the committed substrate model. The enclosing-substrate control is clean on the same row. [ERC census and redraw](layout/erc/README.md#output-stage-redraw) | [#32] |

**The item-5 sizing change has landed.** Decision record 0008 was accepted
on 2026-12-25. The output PMOS devices in `s5l_nand3_1`, `s5l_nand3b_1`
and `s5l_nand4_1` now have 1680 nm total width in two fingers. [#219] landed
the generated netlists, [#222] the redrawn layouts and [#223] the sizing
amendment to the cell list. The sizing probe found +0.4113 ns worst SS margin
on those cells. A fresh library-wide sweep is still due. [Decision 0008 and
probe](spec/decision-records/0008-item-5-margin-gap.md) · [Amended cell list](spec/decision-records/0002-cell-list.md)

The signoff gate checks all three historical functional reports against their
archived netlist inputs. It also checks whether the cited evidence applies
to the live design. The failing report still documents the old cells. A
post-resize report needs its own archived inputs and manifest citation.
[Archive index](verification/functional/records/archive/index.json) ·
[Signoff gate](scripts/check_signoff.sh) · [Fresh evidence procedure](manifests/README.md#introduce-fresh-timing-evidence)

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

- **Corner verification.** [#220] appends TT, FF and SS Liberty records and
  provenance for the three resized cells. Once those records land, [#221]
  runs the 106-arc single-state sweep on the resized SPICE netlists from a
  revision containing both inputs. It records the outcome for both
  edges at each corner against the ratified 2.5074 ns bound. [#27] needs a
  passing report cited in the manifest and a regenerated verdict for item 5 to grade met.
- **Layout.** Resolve the MUX4 choice below. [#24] needs all 40 cells to
  reproduce from the pinned upstream generator on the target row, a clean
  layout `--check`, and all 40 streams cited by digest in the manifest
  before item 2 can grade met.
- **Physical verification.** After [#24], run DRC on all 40 with coverage
  quoted ([#25]) and match each layout to its item-1 netlist ([#26]).
  Supply ERC and LVS carrying the supplies depend on [#24] and [#26] ([#32]).
- **Post-layout characterization and benchmark.** [#29] follows [#24], [#26]
  and [#27]. The census records drawn finger counts that differ from SPICE
  in 19 of the 39 cells despite matching total widths. Their effect on
  extracted timing is open. [#30] follows [#27] and [#29] and needs a
  datasheet with evidence for the ratified area, energy and clock-period
  comparisons. [Finger-count census](layout/census.md#finger-counts-at-855f7a27)

## Later

- **Benchmark inside T1.** Across three combinational designs the mapped
  project library uses 2.21–2.41× the PDK cell area, takes 0.60–0.70× the
  pre-route delay and uses 1.19–1.35× the seeded-vector energy. Routed, it
  takes 0.62–0.67× the extracted-wire delay at the same instance-area ratios.
  These are preliminary simulations at TT. Area uses the tap-column LEF.
  Timing and power of `s5l_nand3_1`, `s5l_nand3b_1` and `s5l_nand4_1` come
  from their post-resize TT record, and of the other 37 cells from the full TT
  record. [Synthesis and energy record](flow/benchmark/records/20270102-bac954e/RECORD.md) ·
  [Routed record](flow/routed/records/20270102-bac954e/RECORD.md) ·
  [Before and after the resized tables](flow/benchmark/README.md#before-and-after-the-resized-nand-tables)
- **Routability and pin access.** All six project and PDK runs routed when
  place-and-route received no clock. Those runs used a virtual clock for
  extracted-wire timing. In clocked placement, OpenROAD assigned zero area
  cost to buffers because the project Liberty omitted cell `area`. All three
  clocked project requests routed with just the three buffer areas supplied
  from LEF. Access to every pin on the target grid remains open.
  [Routed comparison](flow/routed/records/20261228-9e674fe/RECORD.md) ·
  [Clocked placement diagnosis](flow/routed/diagnostics/20261231-fa40bce/RECORD.md)
- **Stretch scope.** The 120-cell combinational set and eight sequential
  cells remain stretch goals. Sequential work waits for T1 on the 40-cell
  set and setup/hold characterization from the origin. [Ratified scope](spec/target-spec.md)

## Blocked and waiting

- **MUX4 adoption ([#24]).** Upstream's channel-track [issue #384](https://github.com/2AMLogic/sg13g2-stdcells/issues/384)
  closed on Dec 23. Its MUX4 [issue #496](https://github.com/2AMLogic/sg13g2-stdcells/issues/496)
  closed with [PR #528](https://github.com/2AMLogic/sg13g2-stdcells/pull/528)
  on Dec 28. The downstream layout pin already descends from that merge.
  Upstream placed an opt-in `mux_tree` with a specific `stage_order`. The
  committed downstream netlist uses the compound gate. [Pin ancestry](https://github.com/2AMLogic/sg13g2-stdcells/compare/7e6c9fe4...855f7a27) ·
  [Upstream placement record](https://github.com/2AMLogic/sg13g2-stdcells/blob/7e6c9fe4a7dab818e7073f44d1281017e831a48b/layout/mux4/RECORD.md) ·
  [Downstream netlist](design/netlists/s5l_mux4_1.spice)
- **Drive strength ([#377]).** The downstream 1× tree meets the SS delay
  bound through 0.108 pF on the grid. The compound gate passes through
  0.3 pF, so the study recommends keeping it. The doubled-output study
  has a harness and four unsuccessful scratch placement trials. The trials
  also changed the S1 inverter's finger count relative to the variant
  netlist. Three-corner characterization, comparison and a recommendation
  remain open. Both [#24] and [#377] carry `loom:operator`. The [#377
  handoff](https://github.com/2AMLogic/sg13cmos5l-stdcells/issues/377#issuecomment-8206408579)
  reports that the merged harness PR blocks another Builder claim.
  [1× comparison](sim/characterize/mux_tree_360/README.md) ·
  [2× study](sim/characterize/mux_tree_2x_out/README.md)
- **Post-resize Liberty ([#220]).** The Dec 29 handoff records that the
  dispatched seat lacked the AWS CLI and the `batch-runner-submit` profile.
  That attempt submitted no fleet jobs. The next run needs batch submission
  capability. [#221] waits for its append-only Liberty records.
  [Batch submission handoff][#220]

## Not planned

- Local cell-generator forks, hand-drawn cells or reducing the ratified
  40-cell scope. [Layout tracker][#24]
- Changing the grid, setting a new delay budget or accepting the SS failure
  as the item-5 target. [Decision 0008](spec/decision-records/0008-item-5-margin-gap.md)
- Cross-PDK or published-library comparisons. The baseline is
  `sg13cmos5l_stdcell` through the same open flow. Tiers above T1 are
  deferred. [Ratified spec](spec/target-spec.md)

## Open direction questions

1. Would a characterized tree justify changing the downstream MUX4, or can
   the upstream generator place the compound gate on the 3.36 µm row with
   Metal1-only routing and grid-accessible pins?
   If the target row proves infeasible, who will propose the decision record
   with generator evidence required for the 3.78 µm fallback? [#24] · [#377] ·
   [Row-height rule](spec/target-spec.md)
2. Who will cite the fresh item-5 report and regenerate the verdict?
   [#87] closed after citing the historical sweep, and [#221] delivers the
   new report only. The [item-5 tracker][#27] has no open child assigned the
   manifest change. [Tracker ownership note](https://github.com/2AMLogic/sg13cmos5l-stdcells/issues/27#issuecomment-7256184092)
3. Should the graded benchmark expand beyond the three current combinational designs? [#30]

[#24]: https://github.com/2AMLogic/sg13cmos5l-stdcells/issues/24
[#25]: https://github.com/2AMLogic/sg13cmos5l-stdcells/issues/25
[#26]: https://github.com/2AMLogic/sg13cmos5l-stdcells/issues/26
[#27]: https://github.com/2AMLogic/sg13cmos5l-stdcells/issues/27
[#29]: https://github.com/2AMLogic/sg13cmos5l-stdcells/issues/29
[#30]: https://github.com/2AMLogic/sg13cmos5l-stdcells/issues/30
[#32]: https://github.com/2AMLogic/sg13cmos5l-stdcells/issues/32
[#87]: https://github.com/2AMLogic/sg13cmos5l-stdcells/issues/87
[#219]: https://github.com/2AMLogic/sg13cmos5l-stdcells/issues/219
[#220]: https://github.com/2AMLogic/sg13cmos5l-stdcells/issues/220
[#221]: https://github.com/2AMLogic/sg13cmos5l-stdcells/issues/221
[#222]: https://github.com/2AMLogic/sg13cmos5l-stdcells/issues/222
[#223]: https://github.com/2AMLogic/sg13cmos5l-stdcells/issues/223
[#377]: https://github.com/2AMLogic/sg13cmos5l-stdcells/issues/377
