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
`reuse.lock.json`, and configure it with `flow/benchmark/config.json`. The
local `flow/benchmark/run_benchmark.py` calls it and adds only:

- an output inventory per design, read from the elaborated RTL. The shared
  proof asserts the whole miter but records one verdict
  (`2AMLogic/sg13g2-stdcells#521`);
- the reason each design was chosen (also #521);
- the check that the restricted allowlist equals the catalog counterparts;
- the cell families behind each area difference, and a report worded for this
  port (the shared report names its own origin issue);
- verification of the catalog digest, elaborated output names, family area
  deltas and rendered report;
- removal of host paths from tool logs.

The local check also matches each leg's recorded inputs and restrictions to
its name in the saved configuration. It uses the shared resolver and
selection check from the pinned runner. This binding can move into the
shared checker when the origin provides it.

## Consequences

- A fix to the shared mechanics arrives by moving the pin.
- When #521 lands, drop the output inventory and rationale in favour of it.
- A proof failure fails the run but the record does not name verdicts per
  output until #521.
- The shared constraints keep its 2 ns I/O delays; they are excluded from the
  delay. Input slew and output load are set to this PDK's grid points.
- The first record
  ([`20261228-347caae`](../../flow/benchmark/records/20261228-347caae/RECORD.md))
  stays as evidence of the earlier local runner; the current one is
  [`20261228-6993baa`](../../flow/benchmark/records/20261228-6993baa/RECORD.md).
