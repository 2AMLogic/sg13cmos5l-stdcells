#!/usr/bin/env bash
# The PDK-free design/RTL gate, plus the layout GDS freshness check, as one
# list, run by both entry points: the `design-rtl` job in
# .github/workflows/ci.yml (with `bash -x`, so the failing command is visible)
# and `npm run check:design-rtl`. Adding or changing a check is one edit here,
# never two (issue #283). Fail-fast: the first failing command stops the run,
# as the seven separate CI steps used to.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

python3 design/check_catalog.py

python3 design/gen_netlists.py --check

python3 rtl/gen_models.py --check

# The item-1 attestation inventory is two derived entries per catalog cell, so
# it is generated too. No other check compares design/item1-inventory.json
# against design/cells.json -- the signoff gate only re-hashes it -- so without
# this step a catalog edit that keeps the count at 40 and regenerates both views
# above leaves the catalog and both views agreeing while the inventory still
# names the old cell -- a rename, say -- and re-attesting item 1 then attests
# the wrong set (issue #144). This step fails before anyone re-attests; the
# signoff gate only notices after the envelope has gone stale.
python3 design/gen_item1_inventory.py --check

python3 sim/characterize/gen_requests.py --check

# The committed layout GDS is generated too (from the layout config, by the
# SG13CMOS5L adapter over the vendored generator), so it gets the same
# freshness gate. It was `check:layout`, an npm-only entry that `check:ci` ran and no CI job did: a PR that edited the
# row geometry or a rule value landed with CI green and a stale GDS (issue #291).
# `--check` writes nothing.
python3 -I layout/gen_layouts.py --out layout/gds --check

python3 -m unittest design/test_check_catalog.py layout/tests/test_gen_layouts.py layout/tests/test_replay.py layout/tests/test_fill.py design/tests/test_gen_netlists.py design/tests/test_gen_item1_inventory.py rtl/tests/test_gen_models.py sim/characterize/test_margin.py sim/characterize/test_check_lib_coverage.py sim/characterize/mux_tree_360/control/test_run_control.py sim/characterize/mux_tree_2x_out/test_study.py

# The issue #377 study (harness only so far): its requests are generated from
# committed files, and test_study.py checks the three-way comparison once
# characterization records exist. placement/try_place.py --check is not run here: it routes with
# the vendored generator, and a later pin bump must not be blocked by this record.
python3 sim/characterize/mux_tree_2x_out/gen_requests.py --check

# Historical sizing decks and published DRC/LVS hashes can be checked offline.
python3 -m unittest sim/characterize/probe_item5_sizing/test_gen_probe.py
python3 -I layout/drc-lvs/test_census.py
python3 -I layout/drc-lvs/test_flipped.py
python3 -I layout/erc/test_erc.py

# The netlist side is the committed records/tt.report.json: no PDK, no SPICE
# run.
bash verification/functional/test_functional.sh
