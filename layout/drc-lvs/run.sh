#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../.."

if [[ $# == 0 ]]; then
    layout/replay-pre-resize.sh drc-lvs
    python3 -I layout/drc-lvs/test_census.py
elif [[ $# == 1 && $1 == --current ]]; then
    spec=$(python3 -I -c 'import json; print(json.load(open("layout/toolchain.json"))["klt"]["install_spec"])')
    exec uv run --no-project --with "$spec" --with klayout==0.30.14 python -I layout/drc-lvs/census.py
elif [[ $# == 1 && $1 == --output-stage ]]; then
    layout/replay-pre-resize.sh drc-lvs --output-stage
    python3 -I layout/drc-lvs/test_census.py
elif [[ $# == 1 && $1 == --tap-column ]]; then
    spec=$(python3 -I -c 'import json; print(json.load(open("layout/toolchain.json"))["klt"]["install_spec"])')
    mkdir -p layout/drc-lvs/.cache
    out=$(mktemp -d layout/drc-lvs/.cache/tap-column-XXXXXXXX)
    trap 'rm -rf "$out"' EXIT
    uv run --no-project --with "$spec" --with klayout==0.30.14 python -I layout/drc-lvs/census.py \
        --out "$out" --no-controls
    for dir in drc lvs controls; do
        diff -qr --exclude='*.gds' "layout/drc-lvs/tap-column/$dir" "$out/$dir"
    done
    python3 -I layout/drc-lvs/test_census.py
else
    echo "Usage: $0 [--current|--output-stage|--tap-column]" >&2
    exit 2
fi
