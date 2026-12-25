#!/usr/bin/env bash
# Recreate the first census without installing klt on the host or fetching a PDK.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../.."
spec=$(python3 -I -c 'import json; print(json.load(open("layout/toolchain.json"))["klt"]["install_spec"])')
uv run --no-project --with "$spec" --with klayout==0.30.14 python -I layout/drc-lvs/census.py
python3 -I layout/drc-lvs/test_census.py
