# sg13cmos5l-stdcells

An 8-track standard-cell library on
[IHP SG13CMOS5L](https://github.com/IHP-GmbH/IHP-Open-PDK/tree/dev/ihp-sg13cmos5l),
the CMOS-only member of IHP's open 130 nm family, with a reduced metal stack —
designed by AI agents driving
[klayout-tools](https://github.com/2AMLogic/klayout-tools) and the open-source
flow: xschem + ngspice for per-cell device-level characterization, Icarus
Verilog for the functional models, and Yosys/OpenROAD for the synthesis benchmark.

It is the set of small logic gates — inverters, NANDs, NORs, AOIs, adders —
that a synthesis tool builds a digital chip from, produced by cell generators
at a fixed row height and characterized into the abstract views (LEF,
Liberty) that every downstream tool reads.

**Status: specification ratified, tier 1 in progress.** The spec is ratified
(decision record 0001) and the block kind is declared digital (decision record
0004). The committed signoff record
([`manifests/sg13cmos5l-stdcells.signoff.json`](manifests/sg13cmos5l-stdcells.signoff.json))
grades 4 of 11 tier-1 items met: design sources (1), corner verification (5),
testbenches shipped (9) and repo hygiene (10), and one not applicable: Monte
Carlo (6), since the ratified spec has no statistical row. What is committed
for items 2–8, and which issue tracks each:

- **Layout, DRC and LVS (items 2–4, issues #24, #25, #26)** depend on the
  origin's cell generators pinned in [`reuse.lock.json`](reuse.lock.json). The SG13CMOS5L
  [layout census](layout/census.md) places 39 of 40 cells on the 3.36 µm
  row at pin `855f7a27`. MUX4 still requires 15 Metal1 tracks where one is
  available. Each placed cell uses one site for its body ties. The
  [curated census](layout/drc-lvs/README.md#occupied-flipped-rows) found
  no violations in 415,896 occupied placements across flipped rows
  sharing VDD or VSS. All 39 standalone LVS
  comparisons match with device combining and unverified bodies. All 39
  cells still fail [PDK maximal DRC](layout/drc-lvs/maximal.md#tap-columns).
  The signoff record still grades items 2–4 `unmet` (`no_evidence`).
- **Corner verification (item 5, issue #27):** Liberty for all 40 cells at
  TT, FF and SS is committed under
  [`sim/characterize/records/`](sim/characterize/records). The signoff record
  grades item 5 `met` on the three-corner timing-arc sweep in
  [`corners_resized.report.json`](verification/functional/records/corners_resized.report.json).
  All 636 **simulated** delays are inside the 2.5074 ns bound of
  [decision record 0005](spec/decision-records/0005-timing-margin-spec-row.md),
  the tightest by 0.0066 ns at SS. The sweep times one propagating state per
  arc, before layout. In the
  [earlier sweep](verification/functional/records/corners.report.json) five SS
  rise arcs exceeded the bound;
  [decision record 0008](spec/decision-records/0008-item-5-margin-gap.md)
  widened the output PMOS of those three cells.
- **Monte Carlo (item 6):** not applicable, not unmet. The ratified spec has
  no statistical row, so the item is discharged by the per-row statement
  ([`verification/item6-not-applicable.md`](verification/item6-not-applicable.md)),
  cited in the manifest together with the spec
  ([`spec/target-spec.md`](spec/target-spec.md)), each bound by content hash.
  The spec's `Status: ratified` line is metadata from decision record
  [0010](spec/decision-records/0010-spec-status-line.md); it changes no row.
- **Synthesis-stage benchmark (issues #352, #376):** an area, delay and
  switching-energy
  comparison against `sg13cmos5l_stdcell`, before placement and routing, is
  recorded under [`flow/benchmark/`](flow/benchmark/README.md): three
  combinational designs, the same Yosys + ABC mapping and OpenSTA timing on
  both libraries, every netlist proved equivalent to its RTL. On the
  tap-column cells the project uses 2.21–2.41× the PDK area, 0.60–0.70×
  its delay and 1.19–1.35× its energy. These are **preliminary synthesis
  results**. The routed comparison (#30) grades the benchmark rows.
  [January 2 record](flow/benchmark/records/20270102-bac954e/RECORD.md)
- **Preliminary, simulated routed comparison.** Both libraries use a 10 ns
  virtual clock and 2 ns I/O delays during placement, routing and extracted-wire
  timing. All six runs routed with zero router violations and zero unwired
  multi-terminal signal nets, and every empty site is filled after routing
  ([decision record 0015](spec/decision-records/0015-fill-cells.md)).
  [Block verification](flow/routed/verification/20270102-bac954e/RECORD.md)
  finds the three filled project blocks clean on the curated deck, with a
  gate-level LVS match, every signal terminal connected, no short to a rail,
  one net per drawn rail and no well without a tie; the same DEFs unfilled
  fail the N-well rules. The project used 2.21–2.41× the routed instance
  area (excluding fill) and 0.62–0.67× the extracted-wire delay of the
  restricted PDK. Timing excludes coupling to the filler rails. In
  both comparisons the three resized NAND cells use their post-resize TT
  tables (#416). [January 2 comparison](flow/routed/records/20270102-bac954e/RECORD.md) ·
  [January 1 comparison](flow/routed/records/20270101-22e3d6c/RECORD.md) with the pre-resize tables ·
  [December 31 comparison](flow/routed/records/20261231-8d1ba95/RECORD.md) on the pre-tap-column cells ·
  [Earlier placement diagnosis](flow/routed/diagnostics/20261231-fa40bce/RECORD.md)

Nothing has been taped out
and nothing has been measured; every number from the smoke benches is
simulated, not measured.

**Built agent-native.** Every specification, decision record, testbench, and
line of documentation here is produced by AI agents working from a ratified
spec and an append-only evidence trail — not human-authored work that agents
merely assisted with. Verification is the product: every claim traces to a
recorded result under PVT corners. Where the agents hit friction with the
open-source tooling — most often
[klayout-tools](https://github.com/2AMLogic/klayout-tools) — that friction is
filed as a public issue against the tool itself, so the fix benefits everyone
using SG13CMOS5L, not just this repo.

## Why this block, on this PDK

This is a **port, not a new design**. Its origin is
[sg13g2-stdcells](https://github.com/2AMLogic/sg13g2-stdcells), the program's
8-track library on IHP SG13G2, and this repo inherits that repo's spec
structure and its geometry decisions rather than re-deciding them. The
experimental design is the one every port in this program uses: **the PDK is
the variable, not the design.**

What makes it a worthwhile variable is the back end. SG13CMOS5L is a
CMOS-only process — no SiGe bipolar devices — with a shorter metal stack than
SG13G2. How much of the front end and the Metal1 rules the two share is the
first thing ratification establishes, from the PDK's own documentation rather
than from assumption. A standard-cell library is where the metal stack shows up
first: pin access, the routing grid, the power-rail strategy, and the routing
resources the synthesis benchmark has to place and route on. A cell generator
that was written well should retarget with rule and stack changes, not with
redrawn cells — and where it cannot, that is a finding about the generator,
recorded once and fixed upstream in sg13g2-stdcells.

The PDK ships its own reference library (`sg13cmos5l_stdcell`), which is the
benchmark baseline here exactly as `sg13g2_stdcell` is for the origin repo.

## Scope

- **In scope**: the combinational cell set, its generator configuration for
  SG13CMOS5L, DRC/LVS-clean layouts, LEF and Liberty views, and a synthesis
  benchmark against `sg13cmos5l_stdcell`.
- **Not in scope**: the cell generators themselves. They are designed once,
  in sg13g2-stdcells, and taken from there by a pinned reference. Fixes go
  upstream first.
- **Deferred with the origin repo**: sequential cells, which wait on the same
  setup/hold characterization machinery sg13g2-stdcells waits on.

## Target specification (ratified — see [spec/](spec/target-spec.md))

Ratified by [decision record 0001](spec/decision-records/0001-ratify-target-spec.md)
from the [PDK comparison](spec/pdk-comparison.md). The rows mirror the
sg13g2-stdcells draft; each is confirmed against SG13CMOS5L's own rules and
metal stack, and the spec records the risks that confirmation does not remove
(row-height feasibility, pin access onto the Metal2/4 tracks, `klt` deck
coverage). A row changes only through a new decision record.

| Parameter | Target | Fallback | Stretch |
|---|---|---|---|
| Row height | 3.36 µm (8 tracks of 0.42 µm) | 3.78 µm (9 tracks), the `sg13cmos5l_stdcell` site height | — |
| Routing grid | 0.42 µm × 0.42 µm | — | — |
| Intra-cell routing | Metal1 only | — | — |
| Pin access | every pin on a routing-grid point | — | — |
| Combinational cells | 40 | 20 | 120 |
| Sequential cells | 0 (deferred) | — | 8 |
| DRC | clean, `klt drc`, SG13CMOS5L deck | — | — |
| LVS | layout-vs-schematic match, `klt lvs` | — | — |
| Core supply | 1.20 V (`sg13_lv` devices) | — | — |
| Liberty corners | TT / 1.20 V / 25 °C | — | + FF / 1.32 V / −40 °C, SS / 1.08 V / 125 °C |
| Characterization grid | input slew 0.0186–2.5074 ns, output load 0.001–0.3 pF (7 × 7, the baseline's index set) | — | — |
| Benchmark cell area vs `sg13cmos5l_stdcell` | ≤ 1.00× | ≤ 1.20× | ≤ 0.80× |
| Benchmark energy vs `sg13cmos5l_stdcell` | ≤ 1.00× | — | ≤ 0.80× |
| Benchmark clock period vs `sg13cmos5l_stdcell` | within 10 % | within 20 % | within 5 % |

All benchmark rows compare like with like: same PDK, same open flow, same
benchmark designs. No cross-library or cross-PDK comparison is a result of
this repo.

Maturity ladder: spec ratified → generator retargeted → cells DRC/LVS-clean →
views characterized → synthesis benchmark recorded → shuttle seat → measured
silicon. **Current position: spec ratified.**

## Repo layout

```
spec/          ratified spec + decision records
design/        cell catalog (cells.json), the netlist generator, the 40 generated SPICE netlists
rtl/           functional Verilog models of each cell and generator unit tests
sim/           per-cell SPICE characterization + PVT corner results (ngspice)
verification/  committed verification records: netlist-vs-RTL functional and three-corner sweeps, tier evidence
flow/          synthesis-stage benchmark against sg13cmos5l_stdcell: runner, designs, append-only records
layout/        SG13CMOS5L generator config + vendored origin generators, generated GDS, DRC/LVS smoke and census
manifests/     block manifest, evidence citations and graded signoff record
scripts/       bring-up (setup-env.sh) + the check:ci gate scripts
measurements/  silicon characterization (empty until tape-out)
```

## Bring-up

A fresh clone reaches a runnable state with one script and no manual PDK step:

```
scripts/setup-env.sh        # fetch + build into pdks/, .cache/, .venv/ (all gitignored)
source .cache/env.sh        # PDK_ROOT, PDK=ihp-sg13cmos5l, PATH
```

It fetches the SG13G2 sibling and the pinned SG13CMOS5L subtree of
IHP-Open-PDK (the CMOS5L models are symlinks into the sibling), builds ngspice
47 (the host ngspice-42 cannot load the OSDI models), compiles the Verilog-A
models to OSDI, and installs the pinned `klt` in `.venv`. It
needs `curl`, `tar`, `make`, `gcc`, `bison`, `flex`, `python3` >= 3.10 and `uv`,
about 1 GB of disk and several minutes (`SETUP_JOBS`, default 2, sets the ngspice
`make -j`). It installs nothing host-wide, retries a transient download failure
(a timeout, an HTTP 408, 429 or 5xx) three times, and fails closed on any
checksum mismatch. Pins: [`sim/pdk.json`](sim/pdk.json), [`sim/toolchain.json`](sim/toolchain.json),
[`layout/toolchain.json`](layout/toolchain.json).
`scripts/test_setup_env.sh` checks the fail-closed behaviour and the retry,
the latter on a loopback HTTP server, without the large
downloads; CI runs it (`npm run check:setup-env`), so the claim is gated rather
than advertised.

The PDK-free `npm run check:design-rtl` runs with system Python, ngspice,
and Icarus Verilog (`iverilog` and `vvp`). Install Icarus from the distro.

Smoke evidence: [`sim/smoke`](sim/smoke/README.md) (inverter simulation;
single-corner probe plus the five-corner transient and DC records, simulated)
and [`layout/smoke`](layout/smoke/README.md) (`klt drc` clean; `klt lvs`
mismatch in the committed klt-`0.7.1.dev`-build envelope and `match` in the
later klt-`0.9.2`-build envelope, both on the PDK's own reference inverter).

The synthesis-stage benchmark needs `yosys` and `openroad` on PATH and the
pinned PDK ([`flow/benchmark/README.md`](flow/benchmark/README.md), "Run it");
its runner's PDK-free unit test is `npm run check:benchmark`, part of
`check:ci`.

## Reproduce

Every recorded result appends the exact commands that regenerate it here.

Repo checks (JSON/evidence formats, README links, `setup-env.sh` fail-closed
behaviour, graded signoff record, and the PDK-free design/RTL gate: catalog,
generator freshness including the layout GDS, unit tests and the
netlist-vs-RTL functional compare):

```
npm run check:ci
```

`npm test` is an alias for `npm run check:ci` — one entry-point list, so the
next gate added to `check:ci` needs no second edit.

To reproduce standalone DRC, LVS and the single rows for the current 39
cells, run `layout/drc-lvs/run.sh --tap-column` with Python 3 and `uv`.
Run `layout/erc/run.sh --tap-column` for supply and body-tie checks.
The [census guide](layout/drc-lvs/README.md#reproduce) includes the flipped
sweep and historical replays. These checks use the curated deck and
require no PDK checkout.

To re-check the clocked routed comparison with Python alone, run
`python3 -I flow/routed/run_routed.py --record flow/routed/records/20261231-8d1ba95 --check`.
To re-check its equivalence, pin connectivity, LVS and DRC evidence, run
`python3 -I flow/routed/verify_clocked.py --record flow/routed/verification/20270101-eb9ff9d --check`.
The routing guide gives the tool setup for a fresh run and the offline check
for the earlier record. [Routing guide](flow/routed/README.md)

## License

Apache License 2.0 — see [LICENSE](LICENSE).
