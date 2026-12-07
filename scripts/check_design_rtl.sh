#!/usr/bin/env bash
# The PDK-free design/RTL gate as one list, run by both entry points: the
# `design-rtl` job in .github/workflows/ci.yml (with `bash -x`, so the failing
# command is visible) and `npm run check:design-rtl`. Adding or changing a
# check is one edit here, never two (issue #283). Fail-fast: the first failing
# command stops the run, as the seven separate CI steps used to.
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

python3 -m unittest design/test_check_catalog.py design/tests/test_gen_netlists.py design/tests/test_gen_item1_inventory.py rtl/tests/test_gen_models.py sim/characterize/test_margin.py sim/characterize/test_check_lib_coverage.py

# The netlist side is the committed records/tt.report.json: no PDK, no SPICE
# run.
bash verification/functional/test_functional.sh
