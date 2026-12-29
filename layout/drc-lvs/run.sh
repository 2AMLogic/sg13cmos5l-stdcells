#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../.."

if [[ $# == 0 ]]; then
    # klt records repo-relative paths, including which inputs are tracked.
    # Replay the published census in its own pre-resize checkout.
    rev=2bcf44d3210eab8cd4dab2e3cf3505882450a7eb
    git cat-file -e "$rev^{commit}" || {
        echo "The census needs its pre-resize revision. Run: git fetch origin $rev" >&2
        exit 1
    }
    checkout=$(mktemp -d)
    trap 'git worktree remove --force "$checkout"' EXIT
    git worktree add --quiet --detach "$checkout" "$rev"
    "$checkout/layout/drc-lvs/run.sh"
    for dir in drc lvs controls; do
        diff -qr "layout/drc-lvs/$dir" "$checkout/layout/drc-lvs/$dir"
    done
    python3 -I layout/drc-lvs/test_census.py
elif [[ $# == 1 && $1 == --current ]]; then
    spec=$(python3 -I -c 'import json; print(json.load(open("layout/toolchain.json"))["klt"]["install_spec"])')
    exec uv run --no-project --with "$spec" --with klayout==0.30.14 python -I layout/drc-lvs/census.py
elif [[ $# == 1 && $1 == --output-stage ]]; then
    # Replay the 2026-12-29 section (issue #222) on the working tree: the three
    # cells redrawn with the 1680 nm output PMOS, and both rows over the
    # committed streams. The row GDS is scratch; the reports replay by bytes.
    spec=$(python3 -I -c 'import json; print(json.load(open("layout/toolchain.json"))["klt"]["install_spec"])')
    out=layout/drc-lvs/.cache/output-stage
    rm -rf "$out"
    uv run --no-project --with "$spec" --with klayout==0.30.14 python -I layout/drc-lvs/census.py \
        --out "$out" --cells s5l_nand3_1,s5l_nand3b_1,s5l_nand4_1 --no-controls
    for dir in drc lvs controls; do
        diff -qr --exclude='*.gds' "layout/drc-lvs/output-stage/$dir" "$out/$dir"
    done
    python3 -I layout/drc-lvs/test_census.py
else
    echo "Usage: $0 [--current|--output-stage]" >&2
    exit 2
fi
