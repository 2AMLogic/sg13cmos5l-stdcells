#!/usr/bin/env bash
# Recreate the supply and body-tie ERC without installing klt on the host or fetching a PDK.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../.."
spec=$(python3 -I -c 'import json; print(json.load(open("layout/toolchain.json"))["klt"]["install_spec"])')
uv run --no-project --with "$spec" --with klayout==0.30.14 python -I layout/erc/erc.py
python3 -I layout/erc/test_erc.py
