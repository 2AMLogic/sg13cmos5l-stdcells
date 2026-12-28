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
is `b1facd4` (`2AMLogic/sg13g2-stdcells#525`), which records a proof verdict
per output and takes each design's rationale from the configuration. The local
`flow/benchmark/run_benchmark.py` calls it and adds only:

- the check that the restricted allowlist equals the catalog counterparts;
- the cell families behind each area difference, and a report worded for this
  port (the shared report names its own origin issue);
- verification of the catalog digest, family area deltas and rendered report;
- removal of host paths from tool logs;
- a timing tolerance. The shared `worst_path` compares two arrival and slack
  figures at 0.0002 ns, finer than the four significant digits OpenROAD
  prints, and rejects valid runs. The local file wraps it: a disagreement
  within the rounding of the three reported numbers is absorbed, a larger one
  still fails (`2AMLogic/sg13g2-stdcells#526`).

The local check also matches each leg's recorded inputs and restrictions to
its name in the saved configuration. It uses the shared resolver and
selection check from the pinned runner. This binding can move into the
shared checker when the origin provides it.

## Consequences

- A fix to the shared mechanics arrives by moving the pin.
- Drop the timing wrapper when the pin includes a fix for #526.
- The shared constraints keep its 2 ns I/O delays; they are excluded from the
  delay. Input slew and output load are set to this PDK's grid points.
- Earlier records stay as evidence:
  [`20261228-347caae`](../../flow/benchmark/records/20261228-347caae/RECORD.md)
  (earlier local runner) and
  [`20261228-6993baa`](../../flow/benchmark/records/20261228-6993baa/RECORD.md)
  (pin `93e48dc`, one aggregate proof per leg; `--check` still verifies it).
  The current one is
  [`20261228-0770e09`](../../flow/benchmark/records/20261228-0770e09/RECORD.md).
