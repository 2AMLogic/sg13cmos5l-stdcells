# Work Plan

Roadmap generated from GitHub label state by the Guide triage role.
Only the region between the markers is machine-generated.

<!-- guide:plan-body:start -->
_Generated: 2026-12-28T23:10:15Z (snapshot; compare against live labels)_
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
- **#219**: Generator: widen the output PMOS of s5l_nand3_1/s5l_nand3b_1/s5l_nand4_1 to 1680n ng=2 and regenerate the netlists *(held)*
- **#220**: Characterize the three resized cells at all three ratified corners (append-only) *(held)*
- **#221**: Re-run the three-corner timing-arc sweep and record the new corners report after the sizing change *(held)*
- **#359**: Measure how much area smaller unit devices save, and what they cost in delay
- **#361**: Run the PDK's maximal DRC deck on the 39 cells and the test row
- **#362**: Compare the three benchmark designs after routing, not only after synthesis

## Ready

Human-approved issues (`loom:issue`) ready for implementation — excluding held (`loom:blocked`/`loom:operator`/`loom:frozen`), `loom:building`, and issues with an open linked PR (native admission `OPEN_PR`; listed under Issues with Open PRs).

- **#359**: Measure how much area smaller unit devices save, and what they cost in delay
- **#360**: Simulate the smaller mux-tree s5l_mux4_1 before the library adopts it

## Issues with Open PRs (Not Dispatchable)

`loom:issue` issues an open linked PR already holds — native admission would refuse them (`OPEN_PR`); listed with the PR and its stage, not counted above.

_None._

## In Progress

Issues currently being built (`loom:building`).

_None._

## PRs Awaiting Review

PRs waiting on Judge (`loom:review-requested`).

- **#363**: chore(loom): resync installed Loom to v0.20.199

## Approved (Awaiting Merge)

PRs that passed review (`loom:pr`); unmarked PRs are queued for Champion auto-merge, PRs marked `*(held …)*` are not (the hold decides), and PRs marked `*(draft: not queued)*` are drafts the Champion queue skips.

_None._

## Proposed

Issues carrying `loom:curated`.

- **#6**: Track the gap to T1 (klayout-tools design-evidence-tiers.md) *(curated)*
- **#24**: T1 item 2 (layout): retargeted generator output, committed GDS for the 40 cells on the 8-track SG13CMOS5L row *(curated)* *(held)*
- **#26**: T1 item 4 (LVS clean): klt lvs match of every generated cell against its item-1 netlist *(curated)* *(held)*
- **#359**: Measure how much area smaller unit devices save, and what they cost in delay *(curated)*
- **#360**: Simulate the smaller mux-tree s5l_mux4_1 before the library adopts it *(curated)*
- **#361**: Run the PDK's maximal DRC deck on the 39 cells and the test row *(curated)*
- **#362**: Compare the three benchmark designs after routing, not only after synthesis *(curated)*

## Proposed (Architect / Hermit)

- **#357**: Share the klt capability check between setup and layout runners *(hermit)*

## Epics

_None._

## Backlog Balance

| Bucket | Count |
|------|-------|
| Operator merge-risk holds | 0 |
| Very important | 1 |
| Important | 9 |
| Ready (`loom:issue`, net of holds/building/open-linked-PRs) | 2 |
| In Progress (`loom:building`) | 0 |
| Held, no other bucket | 5 |
| PRs awaiting review | 1 |
| Approved PRs awaiting merge | 0 |
| Curated | 7 |
| Architect / Hermit proposals | 1 |
| Active epics | 0 |
<!-- guide:plan-body:end -->
