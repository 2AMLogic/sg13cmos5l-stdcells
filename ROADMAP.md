# Roadmap

The target is tier 1 (T1, sim-validated) for the 40 combinational cells in
the SG13CMOS5L port of the 8-track `sg13g2-stdcells` library. All 11 T1 items
are graded by `klt signoff`. The generators come from the origin by pinned
reference. Item 8 includes the synthesis benchmark against the PDK's
`sg13cmos5l_stdcell` through the same open flow. [Ratified spec](spec/target-spec.md) ·
[T1 tracker #6](https://github.com/2AMLogic/sg13cmos5l-stdcells/issues/6)

## Where it stands

As of **2027-01-02**, downstream [`origin/main` at `9978735`](https://github.com/2AMLogic/sg13cmos5l-stdcells/commit/9978735ab94927f680124005bff2ff741f4540dc)
has layouts for **39 of 40** cells. The klt 0.10.9 verdict records **4 of 11
T1 items met**, one `not_applicable` and six unmet, all for `no_evidence`. The
table gives the committed grade alongside the available runs. Performance
figures are simulated.
[Signoff verdict](manifests/sg13cmos5l-stdcells.signoff.json) ·
[Block manifest and evidence citations](manifests/sg13cmos5l-stdcells.json)

| # | Item | Verdict of record | Evidence at `9978735` | Tracker |
|---|---|---|---|---|
| 1 | Design sources | met | The [catalog](design/cells.json) defines 40 cells with [SPICE netlists](design/netlists/) and [RTL models](rtl/). [Item 1 attestation](verification/item1-attest.json) | — |
| 2 | Layout | unmet (`no_evidence`) | 39 [committed streams](layout/gds/) reproduce at layout pin `855f7a27`, redrawn on Jan 1 with one tap column per cell. The compound-gate `s5l_mux4_1` needs 15 Metal1 channel tracks on a row with one available. [Jan 1 census](layout/census.md) · [Generator pins](reuse.lock.json) | [#24] |
| 3 | DRC clean | unmet (`no_evidence`) | In the Jan 1 tap-column run the curated deck reports clean on all 39 cells, both abutted rows and every occupied flipped-row placement, within its modelled rules. The PDK maximal deck still fails all 39 cells. It reports 2,440 markers across the standalone cells and 2,836 on the 47-instance row. [Curated DRC run](layout/drc-lvs/README.md#2027-01-01--tap-columns) · [Maximal-deck run](layout/drc-lvs/maximal.md#tap-columns) | [#25] |
| 4 | LVS clean | unmet (`no_evidence`) | In the Jan 1 tap-column run all 39 cells match the committed netlists with device combining enabled. LVS warns that device bodies are unverified and reports the separate power-connectivity check as `unchecked`. [LVS run](layout/drc-lvs/README.md#2027-01-01--tap-columns) · [LVS limits](layout/drc-lvs/README.md#lvs-requests-and-limits) | [#26] |
| 5 | Corner verification | met | The manifest cites the simulated [post-resize single-state sweep](verification/functional/records/corners_resized.report.json). All 636 delays (106 arcs, both edges, at TT, FF and SS) are within the 2.5074 ns bound. The tightest margin is +0.0066 ns, on the `s5l_o21ai_1` B1-to-Y rise at SS. The run is pre-layout. [Result and limits](verification/functional/README.md#post-resize-re-run-issue-221--pass-all-636-arc-delays-inside-the-bound) | [PR #414] |
| 6 | Monte Carlo | `not_applicable` | [Item 6 statement](verification/item6-not-applicable.json) and [ratified spec](spec/target-spec.md) | — |
| 7 | Post-layout verification | unmet (`no_evidence`) | Post-layout re-characterization is pending. | [#29] |
| 8 | Characterization report | unmet (`no_evidence`) | Preliminary synthesis and routed comparisons are available. The graded datasheet and benchmark rows are pending. [Benchmark results below](#later) | [#30] |
| 9 | Testbenches shipped | met | [Item 9 attestation](sim/attest/item9.envelope.json) | — |
| 10 | Repo hygiene | met | [Item 10 attestation](manifests/evidence/item-10-repo-hygiene.json) | — |
| 11 | Power delivery | unmet (`no_evidence`) | In the Jan 1 tap-column run each of the 39 standalone cells and the 39-cell row has one `erc.missing_tie` finding under the committed substrate model. The enclosing-substrate controls are clean on the same 40 streams. [ERC run and controls](layout/erc/README.md#tap-columns) | [#32] |

**Item 5 is met on the resized cells.** Decision record 0008 gave the output
PMOS devices in `s5l_nand3_1`, `s5l_nand3b_1` and `s5l_nand4_1` 1680 nm total
width in two fingers. [#219] landed the netlists, [#222] the layouts and
[#223] the cell-list amendment. [#220] recorded the three cells' Liberty
tables at TT, FF and SS, and [#221] ran the library-wide sweep. [PR #414]
cited that sweep and regenerated the verdict, closing [#27].
[Decision 0008](spec/decision-records/0008-item-5-margin-gap.md) ·
[Liberty records](sim/characterize/README.md)

The pre-resize [single-state](verification/functional/records/corners.report.json)
and [all-state](verification/functional/records/corner_states.report.json)
sweeps are historical. Both had the same five SS rise delays over the bound,
all on the three cells since resized. The all-state sweep has not been
repeated on the resized cells.

The signoff gate checks every functional report against its archived netlist
inputs and fails if a met item rests on a report that no longer matches the
live netlists. A change to any cell's devices therefore needs a new sweep and
citation, or item 5 returns to unmet.
[Archive index](verification/functional/records/archive/index.json) ·
[Signoff gate](scripts/check_signoff.sh) ·
[After a netlist change](manifests/README.md#the-next-netlist-change)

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

- **Layout.** Resolve the MUX4 choice below. [#24] needs all 40 cells to
  reproduce from the pinned upstream generator on the target row, a clean
  layout `--check`, and all 40 streams cited by digest in the manifest
  before item 2 can grade met. If the choice changes the MUX4 netlist, item 5
  also needs a new sweep.
- **Physical verification.** After [#24], run DRC on all 40 with coverage
  quoted ([#25]) and match each layout to its item-1 netlist ([#26]).
  Supply ERC and LVS carrying the supplies depend on [#24] and [#26] ([#32]).
- **Post-layout characterization and benchmark.** [#29] follows [#24] and
  [#26]. The census records drawn finger counts that differ from SPICE
  in 19 of the 39 cells despite matching total widths. Their effect on
  extracted timing is open. [#30] follows [#29] and needs a
  datasheet with evidence for the ratified area, energy and clock-period
  comparisons. [Finger-count census](layout/census.md#finger-counts-at-855f7a27)

## Later

- **Benchmark inside T1.** In the January 2 runs of three combinational
  designs the mapped project library uses 2.21–2.41× the PDK cell area, takes
  0.60–0.70× the pre-route delay and uses 1.19–1.35× the seeded-vector energy.
  Routed, it takes 0.62–0.67× the extracted-wire delay at the same
  instance-area ratios. These are preliminary simulations at TT. Area uses the
  tap-column cells. Timing and power of `s5l_nand3_1`, `s5l_nand3b_1` and
  `s5l_nand4_1` come from their post-resize TT record. Those of the other 37
  cells come from the full TT record.
  [Synthesis and energy record](flow/benchmark/records/20270102-bac954e/RECORD.md) ·
  [Routed record](flow/routed/records/20270102-bac954e/RECORD.md) ·
  [Before and after the resized tables](flow/benchmark/README.md#before-and-after-the-resized-nand-tables)
  The January 1 and December 29 runs used TT Liberty from before the NAND
  resize. January 1 gave 0.64–0.72× the delay and 1.18–1.35× the energy at the
  same area. December 29, with the narrower cells from before the tap columns,
  gave 2.06–2.26× the area, 0.63–0.71× the delay and 1.24–1.37× the energy.
  [January 1 record](flow/benchmark/records/20270101-22e3d6c/RECORD.md) ·
  [December 29 record](flow/benchmark/records/20261229-b320b4f/RECORD.md)
- **Routability and pin access.** In the January 1 routed comparison all six
  project and PDK runs routed with the clock applied in placement. Once their
  empty sites were filled, the three project blocks passed the curated deck
  and gate-level LVS. Project timing in those runs also uses the pre-resize TT
  Liberty. All 139 signal pins on the 39 placed cells cover a grid point.
  MUX4 pin access remains open.
  [Routed comparison](flow/routed/records/20270101-22e3d6c/RECORD.md) ·
  [Filled-block verification](flow/routed/verification/20270101-22e3d6c/RECORD.md) ·
  [Pin check](layout/census.md)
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

## Not planned

- Local cell-generator forks, hand-drawn cells or reducing the ratified
  40-cell scope. [Layout tracker][#24]
- Changing the grid, setting a new delay budget or accepting SS delays over
  the item-5 bound. [Decision 0008](spec/decision-records/0008-item-5-margin-gap.md)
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
2. Should the graded benchmark expand beyond the three current combinational designs? [#30]

[#24]: https://github.com/2AMLogic/sg13cmos5l-stdcells/issues/24
[#25]: https://github.com/2AMLogic/sg13cmos5l-stdcells/issues/25
[#26]: https://github.com/2AMLogic/sg13cmos5l-stdcells/issues/26
[#27]: https://github.com/2AMLogic/sg13cmos5l-stdcells/issues/27
[#29]: https://github.com/2AMLogic/sg13cmos5l-stdcells/issues/29
[#30]: https://github.com/2AMLogic/sg13cmos5l-stdcells/issues/30
[#32]: https://github.com/2AMLogic/sg13cmos5l-stdcells/issues/32
[#219]: https://github.com/2AMLogic/sg13cmos5l-stdcells/issues/219
[#220]: https://github.com/2AMLogic/sg13cmos5l-stdcells/issues/220
[#221]: https://github.com/2AMLogic/sg13cmos5l-stdcells/issues/221
[#222]: https://github.com/2AMLogic/sg13cmos5l-stdcells/issues/222
[#223]: https://github.com/2AMLogic/sg13cmos5l-stdcells/issues/223
[#377]: https://github.com/2AMLogic/sg13cmos5l-stdcells/issues/377
[PR #414]: https://github.com/2AMLogic/sg13cmos5l-stdcells/pull/414
