# Porting plan: sg13g2-stdcells -> sg13cmos5l-stdcells

Origin: `2AMLogic/sg13g2-stdcells`, default branch `main`. This plan decides no
spec parameter (those belong to #2) and chooses no PDK pin (that belongs to #4).

`/reuse.lock.json` carries **one `imports[]` element per pinned commit that
still has a vendored file**, plus a top-level `historical_pins[]` for a pin
whose last vendored file has been removed or updated.

| Commit | Read at | Covers |
|---|---|---|
| `f450813c6a5eecf3cf67aaf899db90d11f4ee68c` | 2026-10-17 | the characterization harness, `sim/harness/` (10 files) — **retired**: removed by [decision record 0009](decision-records/0009-remove-vendored-sim-harness.md) (issue #105); no file is vendored at this commit any more, and it is listed under `historical_pins[]` |
| `26935d337bdacf8f46ed59678e4d0c9725965408` | 2026-11-14 | original shared pin for the layout and netlist generators (#151, #165), now in `historical_pins[]` |
| `b1773cd40f95d546ceae380941e9e4b0b9ff1a46` | 2026-12-07 | layout generator pin of PR #297 (6 of 40 cells), superseded on 2026-12-22 by the row below and now in `historical_pins[]` |
| `233aaf6140a99d729eb77936060ae7ebb47801b8` | 2026-12-22 | layout generator and layout-only netlist module of #315, now in `historical_pins[]` |
| `73c8294be16a063d9c79de6ecd2c9d63b65bed63` | 2026-12-07 | netlist generator of `design/netlists/` until #219, now in `historical_pins[]` |
| `304a877b2ecd8fe54490af96d6909e5cd2846532` | 2026-12-27 | layout generator and layout-only netlist module from PR #346 (issue #24), superseded on 2026-12-29 by `855f7a27` and now in `historical_pins[]` |
| `5d7ce398e4df56cf9613af2f3bbecbc2084e711d` | 2026-12-28 | synthesis benchmark runner from #352. `e0c6a0c` superseded it for new benchmarks (#376). It remains in `imports[]` under `flow/vendor/sg13g2-stdcells-5d7ce39/` because `flow/sizing_study/run_study.py` uses it to render schema 3 reports. |
| `e0c6a0cf8837b3db3af4929fe392a7427d04c309` | 2026-12-29 | current synthesis benchmark runner, with switching energy (decision record 0012) |
| `855f7a27d6c939c493e2d318b54e0f9c34732909` | 2026-12-29 | current layout generator, its layout-only netlist module and its maze router (issue #222) |
| `b53b797f7040aea8c8e9bbf6e4e7fb92213058d3` | 2026-12-29 | current netlist generator behind `design/netlists/`, with per-cell output-stage sizing (decision record 0008) |

The [placement census](../layout/census.md) keeps one dated section per
layout pin; each records the results for the vendored pair and for both
generators at the upstream layout commit of that date.

## Per-file disposition

The ten `sim/harness/` rows were "adopted" from 2026-10-17 (issue #3). They are
**not applicable** since [decision record 0009](decision-records/0009-remove-vendored-sim-harness.md)
(issue #105): the package was vendored byte-identical at `f450813c` and never
given a consumer, so it was removed. The rows stay, so every file read at that
pin is still accounted for.

| Origin file | Disposition | Local path | Notes |
|---|---|---|---|
| `sim/harness/__init__.py` | not applicable — this block's simulation evidence is `klt sim` / `klt characterize` requests | none | was vendored byte-identical at `f450813c`; removed by record 0009 |
| `sim/harness/cli.py` | not applicable — this block's simulation evidence is `klt sim` / `klt characterize` requests | none | was vendored byte-identical at `f450813c`; removed by record 0009 |
| `sim/harness/corners.py` | not applicable — this block's simulation evidence is `klt sim` / `klt characterize` requests | none | was vendored byte-identical at `f450813c`; removed by record 0009 |
| `sim/harness/evidence.py` | not applicable — this block's simulation evidence is `klt sim` / `klt characterize` requests | none | was vendored byte-identical at `f450813c`; removed by record 0009 |
| `sim/harness/pdk.py` | not applicable — this block's simulation evidence is `klt sim` / `klt characterize` requests | none | was vendored byte-identical at `f450813c`; removed by record 0009. The block-authored `sim/pdk.json` (#4) is this repo's own and stays |
| `sim/harness/report.py` | not applicable — this block's simulation evidence is `klt sim` / `klt characterize` requests | none | was vendored byte-identical at `f450813c`; removed by record 0009 |
| `sim/harness/runner.py` | not applicable — this block's simulation evidence is `klt sim` / `klt characterize` requests | none | was vendored byte-identical at `f450813c`; removed by record 0009 |
| `sim/harness/testbench.py` | not applicable — this block's simulation evidence is `klt sim` / `klt characterize` requests | none | was vendored byte-identical at `f450813c`; removed by record 0009 |
| `sim/harness/toolchain.py` | not applicable — this block's simulation evidence is `klt sim` / `klt characterize` requests | none | was vendored byte-identical at `f450813c`; removed by record 0009 |
| `sim/harness/README.md` | not applicable — this block's simulation evidence is `klt sim` / `klt characterize` requests | none | was vendored byte-identical at `f450813c`; removed by record 0009 |
| `sim/README.md` | not applicable | `sim/README.md` | this repo keeps its own placeholder README |
| `layout/README.md` | not applicable | `layout/README.md` | this repo keeps its own README |
| `layout/toolchain.json` | diverged (template only) | `layout/toolchain.json` | taken as a template, not vendored, so it is not in the lock. This repo's copy carries its own `klt` pin (`klt.commit`, `klt.install_spec`, plus `klt.klt_required_commands`), set from the first `klt` commit verified on this PDK (issue #4). The origin's pin is not carried over. No decision record: a template is not a divergence from a shared file. |
| `layout/gen_layouts.py` | adopted | `layout/vendor/sg13g2-stdcells/layout/gen_layouts.py` | vendored, byte-identical at `855f7a27` (`304a877` before issue #222). The upstream file looks for its netlist module relative to its own grandparent and for its maze router in its own directory. The layout adapter binds both imports to the companions in the next two rows so all three modules come from the same layout commit. Driven by this repo's `layout/sg13cmos5l-cells.config.json`, which resolves the config's selected cell names against `design/cells.json` (issue #299) and hands over the process sizing with its output-stage override, as `design/gen_netlists.py` does for the netlists. |
| `design/gen_netlists.py` | adopted (second copy, layout use only) | `layout/vendor/sg13g2-stdcells/layout/gen_netlists.py` | vendored, byte-identical at `855f7a27`. The layout engine uses this revision's `contact_floor_nm`, shared finger folding and `keep_fingers` to draw the devices recorded in [the placement census](../layout/census.md). Upstream did not change the file between `b53b797f` and `855f7a27`, so this copy is the design engine below, byte for byte, at the layout pin. |
| `layout/maze.py` | adopted (layout use only) | `layout/vendor/sg13g2-stdcells/layout/maze.py` | vendored, byte-identical at `855f7a27`, first vendored with issue #222 when the engine began importing it. The engine's opt-in maze-routed plan (upstream #496, a cell's `stage_order` key); no cell of this library takes that plan, and the engine imports the module unconditionally. |
| `design/gen_netlists.py` | adopted | `layout/vendor/sg13g2-stdcells/design/gen_netlists.py` | vendored, byte-identical at `b53b797f` (issue #219; `73c8294b` before it). Adopted as the one netlist engine by issue #165 (decision record 0006): the pre-pin local copy of this file — the recorded divergence of 0003 — was deleted, and `design/gen_netlists.py` is now the SG13CMOS5L adapter that merges `design/cells.json` with the layout config's `process` sizing and delegates to the vendored engine. The engine is driven by the adapter and, through the adapter's re-exported `parse`/`evaluate`, by `rtl/gen_models.py`; the vendored `gen_layouts.py` imports the `855f7a27` companion above. The design engine also defines `contact_floor_nm`, and its adapter disables shared folding for the committed SPICE. |
| `layout/example_config.json` | not applicable (template only) | `layout/sg13cmos5l-cells.config.json` | read as a template, not vendored, so it is not in the lock. Every layer number and rule value in this repo's config was read from the SG13CMOS5L PDK at the `/sim/pdk.json` pin and carries its citation in `layout._citations`; `rail_width_nm` is this repo's ratified 440 nm, not the origin example's 160 nm. Same treatment as `layout/toolchain.json`. |

No vendored file differs from upstream, so no decision record is needed and
no lock entry carries `"diverged"`.

## Decisions

- **Vendored in place, not under `sim/harness/common/` — superseded by
  [decision record 0009](decision-records/0009-remove-vendored-sim-harness.md)
  (issue #105): the harness is no longer vendored, so the choice is moot.** The
  origin documents `python -m sim.harness`-style entry points, and a `common/`
  subdirectory would need them rewritten, which would create a divergence for
  no gain.
- **Lock format.** `reuse.lock.json` follows the `imports[]` shape
  `{from, commit, mode, files:[{upstream, local, sha256}]}` used by
  `2AMLogic/gf180-usb2-phy/reuse.lock.json` for `mode: "vendored"`. The
  issue's two named consumers (`gf180-bandgap`, `sg13g2-bandgap`) carry only
  `in_tree` entries, so they do not show this shape. No schema or validator
  for it was found in `klayout-tools`.
  - **`historical_pins[]` (this repo's one addition, record
    0009).** A top-level list of `{from, commit}` for a pin whose last
    vendored file has been removed. It is metadata for a later re-import, and
    nothing in it is hashed: `scripts/check_reuse_lock.py` reads `imports[]`
    alone. The retired pin is not kept as an `imports[]` element with an empty
    `files[]`, because that script fails such an element closed — a check that
    checks nothing must not report success.
- **Cell layout generator: pinned 2026-11-14 (issue #151).** It landed upstream
  after the first pin, so it got its own `imports[]` element rather than extra
  files on the harness element — one element per commit. The generator retargets
  to SG13CMOS5L by configuration alone and places `s5l_inv_1` on the 3.36 um
  row; evidence and the margin budget are in `layout/README.md`.
- **Netlist generator: pinned upstream, local copy retired (issue #165).** The
  engine rode the same `26935d33` element as the layout generator, and record
  0006 adopts it as the one engine: `design/gen_netlists.py` is now the sizing
  adapter, the shared Liberty-function parser is the pinned implementation, and
  the repo kept no second copy of either at that pin. The committed netlists
  were regenerated with byte-identical bodies, and header line 2 drops the
  "sg13_lv devices" phrase the engine does not emit. Since the 2026-12-22
  layout pin bump, the separate layout-only companion described above serves
  the layout generator.
- **Well ties.** The layout generator requires `nsd` for the well tie
  (`activ & nsd`). The SG13CMOS5L configuration maps it to `7/0`.

## Gaps found in the origin

- `sim/harness/` has no `__main__.py`, so the documented
  `python -m sim.harness <cmd>` fails. The working form is
  `python -m sim.harness.cli <cmd>`. Filed as
  2AMLogic/sg13g2-stdcells#4; the local copy stayed byte-identical to the pin
  until [decision record 0009](decision-records/0009-remove-vendored-sim-harness.md)
  (issue #105) removed it. **Superseded from this repo's side:** no copy of
  the harness is vendored here any more, so nothing here waits on the upstream
  fix. Kept because the gap is still the origin's.
- At `26935d33`, `layout/gen_layouts.py` listed `nsd` in `OPTIONAL_LAYERS`, so `validate_layout`
  accepted a config without it, but the tap code required it unconditionally. The
  config passed validation and then failed at exit 3 (`cannot place`) where exit 2
  (`invalid config`) is the honest code. Filed as
  2AMLogic/sg13g2-stdcells#80; the current layout pin validates `nsd` as a required layer.

## Verification status

- [x] `reuse.lock.json` pins full 40-hex commits reachable on the origin's
  default branch; every vendored file's `sha256` equals the upstream blob at
  its recorded commit and the local copy. Verified for both generator pins on
  2026-12-07 from an independent clone (`git merge-base --is-ancestor` against
  `origin/main`, then `git show <commit>:<path> | sha256sum` for both files).
  The local-copy half is now enforced on every run by
  `scripts/check_reuse_lock.py` (`check:reuse-lock`, wired into `check:ci`);
  the commit-reachability half needs network, so re-check it by hand whenever
  a pin moves. For the netlist-generator file the pin is also asserted by
  `design/tests/test_gen_netlists.py`, so editing the vendored copy fails a
  test instead of drifting silently (issue #165).
- [x] The design-side vendored netlist generator is the engine adopted in
  issue #165 and record 0006. Regenerating over the merged
  `design/cells.json` + `process` config reproduced the previously committed
  40 netlists with zero body differences and header line 1 byte-identical.
  Only header line 2 moved (the "sg13_lv devices" phrase), and the netlists
  were regenerated on top of it.
- [x] On 2026-12-29 the layout pin moved to `855f7a27` (issue #222), the
  first pin at which the engine imports `layout/maze.py`. Reachable on
  `origin/main` (`git merge-base --is-ancestor`) and the three blob hashes
  read with `git show <commit>:<path> | sha256sum`; a shallow fetch of the
  commit and the vendored trio both reproduce the 39 committed streams byte
  for byte, cell by cell ([census](../layout/census.md), 2026-12-29).
- [x] At the 2026-12-22 layout pin `233aaf6`, the vendored layout generator
  writes 35 streams in `layout/gds/` through the adapter. The `--check` command
  exits 0 and output is byte-identical across independent runs
  (`npm run check:design-rtl`, wired into `check:ci`).
- [x] `python -c "import sim.harness"` and `python -m sim.harness.cli list`
  ran on the vendored copy (no PDK or ngspice needed), until
  [decision record 0009](decision-records/0009-remove-vendored-sim-harness.md)
  (issue #105) removed the package.
- [x] Harness `selftest`: **not applicable** — this block's simulation
  evidence is `klt sim` / `klt characterize` requests. It was deferred to #4
  on 2026-10-17; #4 closed with no experiment under the harness, and
  [decision record 0009](decision-records/0009-remove-vendored-sim-harness.md)
  (issue #105) removed the harness, so no experiment will run under it.
