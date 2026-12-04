# 0009 — Vendored `sim/harness` removed; the origin pin is kept

- **Status**: accepted
- **Date**: 2026-12-04
- **Issue**: #105
- **Ruling**: operator rjwalters, 2026-11-23, attended `/fleet:decide` session,
  round `20261121-r19`, `r19-q239` — option `a`, "Remove it, with a decision
  record (keep the origin pin)". Recorded as a bound resolution on 2026-12-04
  (`option=a`, `effect=proceed`).
- **Reverses**: the "adopted" disposition of the ten `sim/harness/` rows in
  [`porting-plan.md`](../porting-plan.md), set by issue #3 (commit `a1828d3`,
  2026-10-17). No other decision record is superseded.

## Context

Issue #3 vendored the origin's characterization harness, `sim/harness/`, as
the first entry of `reuse.lock.json`: 10 files, byte-identical at
`f450813c6a5eecf3cf67aaf899db90d11f4ee68c` — 9 Python modules (2,155 lines)
and a README (109 lines). It has had no consumer since. Checked on `main` at
`7a526d1` on 2026-12-04, before the removal:

- **Nothing drives it.** It discovers experiments by a `tb.json` manifest;
  `git ls-files | grep -c 'tb\.json$'` is 0, and `python3 -m sim.harness.cli
  list` printed `no experiments with a testbench/tb.json under sim/ yet`.
- **Nothing imports it.** Outside the package, `git grep "sim/harness\|
  sim\.harness"` matched no script, npm script, test or CI step. It matched
  `reuse.lock.json`, `spec/porting-plan.md`, three prose notes
  (`rtl/toolchain.json`, `sim/pdk.json`,
  `verification/functional/arc_controls.py`) and the #105 row itself, quoted
  in `ROADMAP.md` and `WORK_PLAN.md`. The two `harness` comments in
  `.github/workflows/ci.yml` (the header and the `TODO(harness)` note) do not
  name the path; the `TODO` is the stale follow-up named below.
- **Every recorded simulation result came from `klt` instead**: the smoke runs
  (`sim/smoke/`, `klt sim`), the Liberty characterization
  (`sim/characterize/`, `klt characterize`), the three-corner functional
  sweeps (`verification/functional/`, `klt sim`) and the item-9 inventory
  (`sim/attest/item9.inventory.json`), which lists the `sim/smoke/` `klt sim`
  requests. No record carries a harness result.
- **It never changed** — one commit, `a1828d3` — and its two follow-ups went
  stale: the porting plan's `selftest` item was "deferred to #4", and #4
  closed on 2026-11-12 with no experiment under the harness; the CI TODO
  waited for a self-test step that never followed.
- **No T1 item plans to use it.** The item-5, item-7 and item-8 issues
  (#27, #85, #86, #29, #30) never name the package except where #27
  cross-references #105, and their testbenches are `klt` requests: #85 and
  #86 name `klt characterize`, #27 and #29 name `klt sim`. #29's "#27's
  harness" is item 5's `klt sim` testbench requests, not this package.

So a reader of `sim/` found two entry points and only one that works on this
block, plus 2,264 lines whose only check was a sha256 in the lock file.

This is a reversal of a recorded disposition, so it is not an agent's call.
The premise record on #105 reads `deliberate=yes reversal=yes`; its evidence
is the "adopted" rows of `spec/porting-plan.md` and the reuse paragraph of
[`target-spec.md`](../target-spec.md), which names "characterization-harness
mechanics" among the material taken from the origin by pin. The Champion
escalated it to the operator, who ruled for removal.

## Decision

**Remove the vendored harness and keep the pin.**

1. `sim/harness/` is deleted — all ten files. This block has one simulation
   path, the `klt sim` / `klt characterize` request flow that produced every
   recorded result, at the klt pin of record (`layout/toolchain.json`).
2. The harness import is retired from `reuse.lock.json`, and the pin is kept:
   a top-level `historical_pins[]` carries the origin and the full commit.
   It is metadata for a later re-import, not an `imports[]` element — the
   validator (`scripts/check_reuse_lock.py`) fails an element with an empty
   `files[]` closed, and hashes nothing outside `imports[]`.
3. The ten `sim/harness/` rows of `spec/porting-plan.md` read "not applicable
   — this block's simulation evidence is `klt sim` / `klt characterize`
   requests". The `selftest` item is closed as not applicable.
4. The `TODO(harness)` comment leaves `.github/workflows/ci.yml`. Item 10 is
   re-attested over the edited workflow at the klt pin of record
   (`klayout-tools==0.9.2`, 16/16 checks), per `manifests/README.md`. The
   regenerated signoff record is byte-identical to the committed one: the
   manifest cites the envelope by its inventory's hash, and the inventory
   did not change.
5. The `.gitignore` exception for the harness's per-corner logs is removed
   with it (see Consequences).

The alternative on the issue — keep the package and give it a first consumer
— was not chosen: no open issue names a result that needs the harness rather
than a `klt` request.

### What this record does not change

- **The reuse rule.** Whatever this block takes from the origin it still
  takes by pinned reference, never by a fork. The two cell generators stay
  vendored byte-identical at `26935d33`, each hashed in `imports[]` on every
  `npm run check:reuse-lock`.
- **`target-spec.md`.** It is ratified and is not edited here. Its reuse
  paragraph lists "characterization-harness mechanics" among the material
  taken from the origin; after this record the block takes nothing from the
  origin for that category, because its characterization mechanics are
  `klt`'s (klayout-tools, pinned in `layout/toolchain.json`). That is the
  departure the ruling names — "gives up literal fidelity to the origin's
  reuse disposition" — and it is recorded here rather than written into the
  spec. Rewording that paragraph is a spec change with its own record; this
  record does not make it.
- **Neither pin.** `26935d33` stays the generators' pin and `f450813c` stays
  recorded; neither moves.
- **No simulation request or recorded result.** Nothing under `sim/smoke/`,
  `sim/characterize/` or `verification/functional/` changes.

## Consequences

- `git ls-files -- sim/harness` is empty, and the two stale follow-ups (the
  `selftest` deferral and the CI TODO) are closed rather than left open.
- The `.gitignore` exception that let the harness's per-corner logs be
  committed goes with it. `!sim/*/corners/**/*.log` served only the
  `sim/<slug>/corners/<record-id>/<corner-id>.log` files its `runner.py`
  wrote, and nothing else writes there: no such file is tracked, and no
  request generator names such a directory. `sim/build/` stays; it is where
  `rtl/tests/run_tests.py` builds.
- `npm run check:reuse-lock` still checks the two generators: it prints an
  `ok:` line for `layout/vendor/sg13g2-stdcells/layout/gen_layouts.py` and
  `layout/vendor/sg13g2-stdcells/design/gen_netlists.py`, and a one-byte
  change to either fails it by name.
- **Re-import stays cheap.** To take the harness again, add an `imports[]`
  element at `f450813c` or a later commit with `{upstream, local, sha256}`
  per file, drop the entry from `historical_pins[]`, restore the
  porting-plan rows, and restore the `.gitignore` exception if its per-corner
  logs are to be committed again. The commit still resolves on the origin as
  of 2026-12-04.
- If a future result needs harness mechanics that `klt` cannot express, the
  route is the same as for the generators: fix or request it upstream first,
  then import by pin. A local copy written here would be a fork and needs its
  own decision record.
- The origin's missing `__main__.py` (2AMLogic/sg13g2-stdcells#4) no longer
  affects this repo; the upstream issue stays the origin's.
- Items 1 and 9 are unaffected: neither inventory lists a harness file, so
  neither envelope moves. Item 10 moves only in the one `content_hash` that
  pins `.github/workflows/ci.yml`.
