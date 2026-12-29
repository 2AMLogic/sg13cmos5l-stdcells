#!/usr/bin/env bash
# Replay a published census with its original tracked input paths and tools.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
if [[ $# != 1 ]]; then
    echo "Usage: $0 {drc-lvs|erc|maximal}" >&2
    exit 2
fi
case "$1" in
    drc-lvs|erc|maximal) ;;
    *) echo "Unknown census: $1" >&2; exit 2 ;;
esac

rev=2bcf44d3210eab8cd4dab2e3cf3505882450a7eb
git cat-file -e "$rev^{commit}" || {
    echo "The census needs its pre-resize revision. Run: git fetch origin $rev" >&2
    exit 1
}
checkout=$(mktemp -d)
git worktree add --quiet --detach "$checkout" "$rev"
trap 'git worktree remove --force "$checkout"' EXIT

case "$1" in
    drc-lvs)
        "$checkout/layout/drc-lvs/run.sh"
        sums="$PWD/layout/drc-lvs/pre-resize.sha256"
        (cd "$checkout" && sha256sum --check --quiet "$sums")
        for dir in drc lvs controls; do
            diff -qr "layout/drc-lvs/$dir" "$checkout/layout/drc-lvs/$dir"
        done
        ;;
    erc)
        "$checkout/layout/erc/run.sh"
        for entry in cells controls row.json; do
            diff -qr "layout/erc/$entry" "$checkout/layout/erc/$entry"
        done
        ;;
    maximal)
        deck=pdks/ihp-open-pdk/ihp-sg13cmos5l/libs.tech/klayout/tech/drc/rule_decks/sg13cmos5l_maximal.drc
        mkdir -p "$checkout/$(dirname "$deck")"
        cp "$deck" "$checkout/$deck"
        (cd "$checkout" && uv run --no-project --with "$(jq -r .klt.install_spec layout/toolchain.json)" \
            --with klayout==0.30.14 python layout/drc-lvs/maximal.py)
        diff -u layout/drc-lvs/maximal-counts.md "$checkout/layout/drc-lvs/maximal-counts.md"
        ;;
esac
