# 0011 — klt pin moved to the 0.10.9 release; `ci.yml` attested by its parsed YAML

- **Status**: accepted
- **Date**: 2026-12-23
- **Issue**: #187
- **Ruling**: operator rjwalters, 2026-11-15, attended `/fleet:decide` round
  `20261111-r14`, question `q98`: wait for a klt canonical-YAML attest mode
  (klayout-tools#5862), then switch this repo's `ci.yml` entry to it and
  re-attest once. Park released 2026-12-22, round `20261222-r47`, question
  `r47-n18`: the mode shipped in klayout-tools 0.10.0.
- **Supersedes**: the `klayout-tools==0.9.2` pin in
  [0007](0007-klt-pin-bump.md) — by addition. 0007 is not edited; its
  reasoning for pinning a PyPI release rather than a git build still holds.

## Context

Item 10 pinned the sha256 of every hygiene file's bytes, `ci.yml` included.
`ci.yml` is edited often, and a comment-only edit turned the `signoff` job red
until someone re-attested, although all 16 checks still passed (PR #181,
issue #187).

Dropping `ci.yml` from the inventory would have removed that cost and the
protection with it. The audit commands only look for strings in the file, so
none of them would notice `continue-on-error: true` on the `signoff` job.

klt 0.10.0 added a third option: a hygiene entry with `"attest": "yaml"` is
pinned by a hash of its parsed content (`sha256-canonical-yaml-v1`). YAML
comments, formatting and key order do not move that hash. A change to a parsed
value does.

## Decision

1. **Pin.** `layout/toolchain.json` moves to `klayout-tools==0.10.9` (tag
   `v0.10.9`, commit `af4268097dde4c1abbd3bc862dd3fa95b6c5e952`), the newest
   PyPI release on this date. All four klayout-tools fetch scripts changed
   since 0.9.2, so all four sha256 values move.
2. **`ci.yml` entry.** `manifests/item-10-inventory.json` lists it as
   `{"path": ".github/workflows/ci.yml", "attest": "yaml"}`. The other
   hygiene files keep their byte pins.
3. **No `select`.** The mode can hash one subtree, such as `jobs.signoff`.
   The whole file is attested instead, because the selected job does not
   include the workflow's triggers. Results of `klt signoff --attest 10
   --check` at 0.10.9:

   | Edit to `ci.yml` | whole file (chosen) | `select: jobs.signoff` |
   |---|---|---|
   | add a comment | match, exit 0 | match, exit 0 |
   | `continue-on-error: true` on the `signoff` job | drifted, exit 3 | drifted, exit 3 |
   | delete the `pull_request:` trigger | drifted, exit 3 | match, exit 0 |
   | change a command in the `validate` job | drifted, exit 3 | match, exit 0 |

   Without the `pull_request:` trigger the gate no longer runs on pull
   requests, so an attestation that still matches would be wrong. The cost is
   the last row: a functional edit to another job still needs a re-attest, as
   it did before.
4. **The item-9 klt pin is a version.** From 0.10.0, klt compares
   `pins.tools.klt` in `sim/attest/item9.inventory.json` with its own running
   version. The commit stored there until now would fail item 9, so the value
   becomes `0.10.9`, and `check_attest_pins` in `scripts/check_signoff.sh`
   compares it with `klt.version_reported` instead of `klt.commit`.

## Consequences

- Items 9 and 10 are re-attested and the signoff record is regenerated at
  0.10.9. `t1_met_count` stays 3 and no item's status changes. The record is
  longer because klt 0.10.x reports more fields per item.
- Item 1 is not re-attested: its envelope still matches at 0.10.9.
- A comment in `ci.yml` can still fail item 10 if it contains a
  `klayout-tools==` literal, because the `no-hardcoded-klt-version` check
  searches the raw text. A `#` line inside a `run: |` block is part of the
  command string, not a YAML comment, so editing one is drift. Both are
  intended.
- Two limits of a parsed pin are accepted. YAML keeps the last of two
  duplicate keys, so an edit to the shadowed one is not seen, and values that
  parse the same are treated as the same.
- Recorded characterization, smoke and layout evidence is append-only and
  stays as it is, under the klt builds that produced it.
