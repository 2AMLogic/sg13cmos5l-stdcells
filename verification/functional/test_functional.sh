#!/usr/bin/env bash
# Checks for issue #82: generated files fresh, all 40 cells in the record,
# the real comparison passes, and a deliberately wrong truth table fails.
# Plus issue #120: the derived timing arcs agree with the RTL models and with
# the characterized Liberty, and the recorded corner report has every arc at
# every ratified corner (test_arcs.py).
# Plus issue #138: the committed comparison record is *verified*, never
# rewritten -- `compare.py --check` below is the freshness gate, and the
# stale-record negative control proves it goes red on a doctored temporary
# copy and leaves that copy, and the tracked record, alone (issue #261: the
# control used to doctor the tracked record itself).
# Plus issue #148: the all-state assertions of test_arcs.py carry their own
# negative controls, run last, so a future edit that weakens one of them fails
# here instead of going quietly green. Plus issue #244: so does the
# single-state record's `check_report`, through its own set of them.
set -euo pipefail
cd "$(dirname "$0")"
REPORT=records/tt.report.json
RECORD=records/functional.tt.json
python3 gen_functional.py --check
# Run the TT comparison in a checkout without the characterization inputs.
(
  standalone=$(mktemp -d)
  trap 'rm -r -- "$standalone"' EXIT
  functional="$standalone/verification/functional"
  mkdir -p "$functional"
  cp ./*.py tb_rtl.v "$functional/"
  ln -s "$PWD/../../design" "$PWD/../../rtl" "$standalone/"
  ln -s "$PWD/records" "$functional/records"
  cd "$functional"
  python3 compare.py --report "$REPORT" --out "$RECORD" --check
)
python3 - <<'PY'
import json
r = json.load(open("records/functional.tt.json"))
cells = {c["name"] for c in json.load(open("../../design/cells.json"))["cells"]}
assert set(r["cells"]) == cells and len(cells) == 40, "report must cover all 40 cells"
assert r["pass"]
PY
# The wrong-truth-table control. Its diagnosis must read as a netlist/RTL
# mismatch (exit 1) and never as a stale record -- the two verdicts a red CI log
# must keep apart (issue #138).
NEG_ERR="$(mktemp)"
trap 'rm -f "$NEG_ERR"' EXIT INT TERM HUP
rc=0
python3 compare.py --report "$REPORT" --negative-control >/dev/null 2>"$NEG_ERR" || rc=$?
if [ "$rc" -ne 1 ]; then
  echo "FAIL: negative control exited $rc, expected 1 (netlist/RTL mismatch)" >&2
  cat "$NEG_ERR" >&2; exit 1
fi
if ! grep -q 'disagree with the RTL models' "$NEG_ERR"; then
  echo "FAIL: the negative control was not diagnosed as a netlist/RTL mismatch" >&2
  cat "$NEG_ERR" >&2; exit 1
fi
if grep -q 'stale functional record' "$NEG_ERR"; then
  echo "FAIL: a netlist/RTL mismatch was reported as a stale record" >&2
  cat "$NEG_ERR" >&2; exit 1
fi
trap - EXIT INT TERM HUP
rm -f "$NEG_ERR"
echo "ok: 40 cells compared; negative control fails as a netlist/RTL mismatch"

# Negative control for the freshness gate itself (issue #138). Doctors a
# temporary copy of the record, asserts --check reports it stale (exit 3, not
# the exit-1 netlist/RTL verdict) and never writes the file it was checking.
# The tracked record is never written, not even briefly: a concurrent run
# cannot read a false verdict and an interrupted run cannot leave one in the
# working tree (issue #261), so the trap only removes the temporary files.
# The digest is compared with the doctored copy's own, taken immediately
# before the check, so a partial rewrite is caught too -- not only a full
# repair back to the good record.
STALE_FIXTURE="$(mktemp)"
STALE_ERR="$(mktemp)"
trap 'rm -f "$STALE_FIXTURE" "$STALE_ERR"' EXIT INT TERM HUP
python3 - "$RECORD" "$STALE_FIXTURE" <<'PY'
import json, sys
src, dst = sys.argv[1], sys.argv[2]
r = json.loads(open(src).read())
r["cells_passed"] = 0           # doctor the copy: claim every cell failed
r["pass"] = False
open(dst, "w").write(json.dumps(r, indent=1) + "\n")
PY
STALE_SHA="$(sha256sum "$STALE_FIXTURE" | cut -d' ' -f1)"
rc=0
python3 compare.py --report "$REPORT" --out "$STALE_FIXTURE" --check >/dev/null 2>"$STALE_ERR" || rc=$?
if [ "$rc" -ne 3 ]; then
  echo "FAIL: --check on a doctored record exited $rc, expected 3 (stale record)" >&2
  cat "$STALE_ERR" >&2; exit 1
fi
if ! grep -q 'stale functional record' "$STALE_ERR"; then
  echo "FAIL: --check did not name the record as stale" >&2
  cat "$STALE_ERR" >&2; exit 1
fi
if grep -q 'disagree with the RTL models' "$STALE_ERR"; then
  echo "FAIL: a stale record was reported as a netlist/RTL mismatch" >&2
  cat "$STALE_ERR" >&2; exit 1
fi
if [ "$(sha256sum "$STALE_FIXTURE" | cut -d' ' -f1)" != "$STALE_SHA" ]; then
  echo "FAIL: --check wrote to the record it was checking" >&2; exit 1
fi
trap - EXIT INT TERM HUP
rm -f "$STALE_FIXTURE" "$STALE_ERR"
echo "ok: stale-record control goes red on a doctored temporary copy, names it stale, and leaves it untouched"

python3 test_arcs.py
python3 test_catalog_oracle.py

# The negative controls for test_arcs.py's assertions (issues #148, #244,
# #221). Twenty-three mutations -- five of the arc_states() enumeration, nine
# of the parsed all-state report, nine of the parsed single-state report --
# each of which must be rejected by the assertion it names. A control caught by a
# *different* assertion is a failing control, not a passing one: four of the
# five enumeration mutations are caught by the same comparison, so "exited
# nonzero" alone would not prove the targeted assertion still bites. The two
# reports share one shape check but are each reached through their own caller,
# so each needs its own controls. Unlike the stale-record control above, which
# writes a doctored temporary copy to disk, every mutation here is applied to a
# deep copy in memory, so no file is written and nothing is restored.
rc=0
python3 test_arcs.py --negative-control || rc=$?
if [ "$rc" -ne 0 ]; then
  echo "FAIL: the negative controls exited $rc -- an assertion in" \
       "test_arcs.py no longer bites on the mutation it is credited with" \
       "catching (see the per-control verdicts above)" >&2
  exit 1
fi
