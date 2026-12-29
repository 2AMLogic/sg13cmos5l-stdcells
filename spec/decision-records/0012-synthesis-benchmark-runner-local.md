# 0012 — Synthesis-stage benchmark: pinned shared runner, local additions only

- **Status**: proposed
- **Date**: 2026-12-28
- **Issue**: #352 (part of the T1 benchmark; the routed comparison is #30)

## Context

CLAUDE.md and [`target-spec.md`](../target-spec.md) make `sg13g2-stdcells`
the master of benchmark scripts, taken by pinned reference in
`reuse.lock.json`, never forked. This record first proposed a local runner,
because the origin's could not express #352. The origin then merged a
configurable runner (`2AMLogic/sg13g2-stdcells#519`, commit `93e48dc`) with
multiple designs, named legs, PDK variant, allowlists, LEF area, clockless
timing, a repeated control and record checking, which removes that reason.

## Decision

Vendor that runner unedited under `flow/vendor/sg13g2-stdcells/`, pinned in
`reuse.lock.json`, and configure it with `flow/benchmark/config.json`. The pin
is `5d7ce39` (2AMLogic/sg13g2-stdcells#527). It checks timing against the
combined rounding of two arrivals and slack. It also includes the per-output
proofs and configured design rationales introduced at `b1facd4`. The local
`flow/benchmark/run_benchmark.py` supplies the following additions.

- checks on the shared runner's resolved cell selections. The restricted PDK
  selection must equal the catalog counterparts of the eligible project
  selection. The required repeat of the general PDK leg uses the same
  library views and eligible cells. Both checks apply during generation
  and replay.
- the cell families behind each area difference, and a report worded for this
  port (the shared report names its own origin issue);
- verification of the catalog digest, family area deltas and rendered report;
- removal of host paths from tool logs;
- the precision of the three timing values. The pin assumes four significant
  digits. OpenROAD 26Q3-1510 prints four and 26Q4-4932 prints ten for the
  same script. Generation and replay read the original numeric literals from
  each leg's `openroad.log`, since `sta.json` drops trailing zeros. The shared
  comparison sums half of each last printed place and adds 0.000001 ns.
  For single-precision arithmetic before printing, the port also allows
  2^-24 times the sum of the magnitudes of the configured clock and I/O
  delays, required time (clock minus output delay), output arrival and slack.
  The two delay estimates share the same accumulated arrival, so this
  allowance covers the endpoint calculation once per path.

The local check also matches each leg's recorded inputs and restrictions to
its name in the saved configuration. It uses the shared resolver and
selection check from the pinned runner. This binding can move into the
shared checker when the origin provides it.

## Pin move for switching energy (2026-12-29, issue #376)

The pin is now `e0c6a0c`, which contains `2AMLogic/sg13g2-stdcells#537`:
seeded-vector zero-delay Icarus activity, activity-annotated OpenSTA power and
`--check --record-local`. New records are schema 4; schema 3 and 2 records
still verify. The runner is still vendored unedited.

Its renderer requires the energy fields, so it cannot reproduce the schema 3
reports of the sizing study. `5d7ce39` stays vendored, also unedited, under
`flow/vendor/sg13g2-stdcells-5d7ce39/`, and `flow/sizing_study/run_study.py`
renders schema 3 comparisons with it. It can go when the origin renders
schema 3 records itself.

Local additions that follow from it: the report states energy, and names the
project Liberty as older than the NAND redraw while it is that file; a run
keeps a copy of `design/cells.json` in the record, so that a record-local check
judges the leg selections against the catalog the run read.

## Consequences

- A fix to the shared mechanics arrives by moving the pin.
- The local precision reader can be retired when the shared runner accounts
  for both transcript precision and timing arithmetic.
- The shared constraints keep its 2 ns I/O delays; they are excluded from the
  delay. Input slew and output load are set to this PDK's grid points.
- Earlier records stay as evidence:
  [`20261228-347caae`](../../flow/benchmark/records/20261228-347caae/RECORD.md)
  (earlier local runner) and
  [`20261228-6993baa`](../../flow/benchmark/records/20261228-6993baa/RECORD.md)
  (pin `93e48dc`, one aggregate proof per leg; `--check` still verifies it).
  The current schema 3 record was generated at pin `b1facd4` and verifies
  with `5d7ce39`. See
  [`20261228-0770e09`](../../flow/benchmark/records/20261228-0770e09/RECORD.md).
