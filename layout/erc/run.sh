#!/usr/bin/env bash
# Recreate the supply and body-tie ERC without installing klt on the host or fetching a PDK.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../.."
if [[ $# == 0 ]]; then
    layout/replay-pre-resize.sh erc
elif [[ $# == 1 && $1 == --output-stage ]]; then
    layout/replay-pre-resize.sh erc --output-stage
elif [[ $# == 1 && $1 == --tap-column ]]; then
    spec=$(python3 -I -c 'import json; print(json.load(open("layout/toolchain.json"))["klt"]["install_spec"])')
    uv run --no-project --with "$spec" --with klayout==0.30.14 python -I layout/erc/erc.py
else
    echo "Usage: $0 [--output-stage|--tap-column]" >&2
    exit 2
fi
python3 -I layout/erc/test_erc.py
