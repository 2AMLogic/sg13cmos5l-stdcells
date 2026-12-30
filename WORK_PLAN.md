# Work Plan

Roadmap generated from GitHub label state by the Guide triage role.
Only the region between the markers is machine-generated.

<!-- guide:plan-body:start -->
_Generated: 2026-12-29T23:59:32Z (snapshot; compare against live labels)_
## Operator Attention: Merge-Risk-Hold Pileup

Judge-approved PRs under a hold (`loom:blocked` or `loom:operator`) — a human merge decision, or the prerequisite shown, is missing.

_None._

## Very Important

`loom:very-important` (one counts per workspace); every stage takes these first.

- **#24**: T1 item 2 (layout): retargeted generator output, committed GDS for the 40 cells on the 8-track SG13CMOS5L row *(held)*

## Important

`loom:important`; taken before unlabelled work.

- **#25**: T1 item 3 (DRC clean): klt drc clean on every generated cell with the sg13cmos5l deck, coverage quoted *(held)*
- **#26**: T1 item 4 (LVS clean): klt lvs match of every generated cell against its item-1 netlist *(held)*
- **#27**: T1 item 5 (corner verification): Liberty characterization of the 40 cells at the ratified corners with a per-corner timing-margin metric *(held)*
- **#220**: Characterize the three resized cells at all three ratified corners (append-only) *(held)*
- **#221**: Re-run the three-corner timing-arc sweep and record the new corners report after the sizing change *(held)*
- **#377**: sim/characterize: evaluate doubled-output-stage mux-tree s5l_mux4_1 across TT, FF, and SS

## Ready

Human-approved issues (`loom:issue`) ready for implementation — excluding held (`loom:blocked`/`loom:operator`/`loom:frozen`), `loom:building`, and issues with an open linked PR (native admission `OPEN_PR`; listed under Issues with Open PRs).

_None._

## Issues with Open PRs (Not Dispatchable)

`loom:issue` issues an open linked PR already holds — native admission would refuse them (`OPEN_PR`); listed with the PR and its stage, not counted above.

- **#377**: sim/characterize: evaluate doubled-output-stage mux-tree s5l_mux4_1 across TT, FF, and SS — open PR #380 (fix in progress)

## In Progress

Issues currently being built (`loom:building`).

- **#376**: flow/benchmark: re-pin run_benchmark.py for seeded-vector switching energy and record redrawn-LEF comparison

## PRs Awaiting Review

PRs waiting on Judge (`loom:review-requested`).

- **#378**: flow/benchmark: add seeded-vector switching energy and record the redrawn-LEF comparison
- **#380**: sim/characterize: 2x-output mux-tree study harness (#377, characterization pending)

## Approved (Awaiting Merge)

PRs that passed review (`loom:pr`); unmarked PRs are queued for Champion auto-merge, PRs marked `*(held …)*` are not (the hold decides), and PRs marked `*(draft: not queued)*` are drafts the Champion queue skips.

_None._

## Proposed

Issues carrying `loom:curated`.

- **#6**: Track the gap to T1 (klayout-tools design-evidence-tiers.md) *(curated)*
- **#24**: T1 item 2 (layout): retargeted generator output, committed GDS for the 40 cells on the 8-track SG13CMOS5L row *(curated)* *(held)*
- **#26**: T1 item 4 (LVS clean): klt lvs match of every generated cell against its item-1 netlist *(curated)* *(held)*
- **#220**: Characterize the three resized cells at all three ratified corners (append-only) *(curated)* *(held)*
- **#376**: flow/benchmark: re-pin run_benchmark.py for seeded-vector switching energy and record redrawn-LEF comparison *(curated)*
- **#377**: sim/characterize: evaluate doubled-output-stage mux-tree s5l_mux4_1 across TT, FF, and SS *(curated)*

## Proposed (Architect / Hermit)

- **#357**: Share the klt capability check between setup and layout runners *(hermit)*
- **#371**: Share one vendored netlist module between the layout and netlist generators *(hermit)*
- **#375**: Share the rail-based row writer across layout censuses *(hermit)*
- **#379**: Use the shared Liberty parser in the mux-tree functional check *(hermit)*

## Epics

_None._

## Backlog Balance

| Bucket | Count |
|------|-------|
| Operator merge-risk holds | 0 |
| Very important | 1 |
| Important | 6 |
| Ready (`loom:issue`, net of holds/building/open-linked-PRs) | 0 |
| In Progress (`loom:building`) | 1 |
| Held, no other bucket | 4 |
| PRs awaiting review | 2 |
| Approved PRs awaiting merge | 0 |
| Curated | 6 |
| Architect / Hermit proposals | 4 |
| Active epics | 0 |
<!-- guide:plan-body:end -->
