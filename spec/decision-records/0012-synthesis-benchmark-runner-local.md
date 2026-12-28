# 0012 — Synthesis-stage benchmark runner lives locally until upstreamed

- **Status**: proposed
- **Date**: 2026-12-28
- **Issue**: #352 (part of the T1 benchmark; the routed comparison is #30)

## Context

CLAUDE.md and [`target-spec.md`](../target-spec.md) make `sg13g2-stdcells`
the master of benchmark scripts, taken by pinned reference in
`reuse.lock.json`, never forked; a local divergence needs a decision record.
At `629d72c` (its `main` on 2026-12-28) the origin has one benchmark script,
`flow/benchmark/run_benchmark.py`, written for issue #286: one design
(`rtl/add8.v`) on SG13G2, two legs (`own`, `baseline`), area summed from the
Liberty `area` attribute, energy from a seeded gate-level simulation, and a
`klt sta` request that needs a clock port. Its functions read the design name,
the Liberty paths and the constraints from module-level constants, so it
cannot express what #352 asks for:

- several designs and a third PDK variant (`ihp-sg13cmos5l`);
- three comparisons per design plus a repeated control;
- an eligible set (cells with both a Liberty and a LEF view) and a Liberty
  restricted to a listed subset;
- area from the LEF (this library's Liberty carries no `area`; the PDK's own
  disagrees with its LEF for `sg13cmos5l_a22oi_1`);
- clockless designs, timed without a clock port;
- one proof per output.

## Decision

Land `flow/benchmark/run_benchmark.py` here as a **recorded local
divergence**, following [0003](0003-netlist-generator-local.md): stdlib only,
deterministic, every path relative to the checkout root, an append-only
record directory, and a PDK-free unit test. The mapping method is the
origin's (a gate library generated from each Liberty; here with LEF area on
both sides), so the two benchmarks read the same way.

The PDK-independent part is filed upstream as
`2AMLogic/sg13g2-stdcells#521`: parametrize the designs, the legs, the PDK
variant, the area basis and the per-output proof. When it lands, pin it in
`reuse.lock.json` and reduce this directory to its configuration, the
designs, the record and the SG13CMOS5L notes.

## Consequences

- The benchmark mechanics are temporarily not under the pinned-reference
  rule. The origin's script is not copied: this runner shares its method and
  its record shape, not its code.
- Until the pin, a change to the origin's benchmark does not reach this repo
  automatically.
- The committed record ([`flow/benchmark/records/20261228-347caae`](../../flow/benchmark/records/20261228-347caae/RECORD.md))
  is evidence for the runner that produced it, whoever owns that runner later.
