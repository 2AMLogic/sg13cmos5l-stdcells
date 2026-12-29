# 0013: the preliminary routed comparison has a local runner

Date: 2026-12-28. Issue: #362.

## Decision

`flow/routed/run_routed.py` is written in this repository.

## Why

The reuse rule takes benchmark scripts from `sg13g2-stdcells` by pinned
reference. Its `flow/` has a single-design place-and-route recipe for its own
library (`run.sh`, `request-par.json`) and no paired routed comparison, so
there is nothing to pin. The runner reuses that origin's synthesis results
through this repo's committed synthesis record and leaves selection and mapping
to the pinned runner.

## Consequences

It is preliminary. If #30's graded comparison needs a shared runner, it should
be made upstream and this one retired; the records stay as evidence.

No spec row changes.
