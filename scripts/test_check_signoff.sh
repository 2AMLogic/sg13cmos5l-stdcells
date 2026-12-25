#!/usr/bin/env bash
# Self-test for the checks scripts/check_signoff.sh can run without klt:
# check_attest_pins, which refuses an item-9 attestation inventory whose
# hand-copied pins have drifted from this repo's pins of record (issue #131),
# attest_envelopes, which derives the list of attestation envelopes to
# re-check from the manifest rather than hand-copying a block per item (issue
# #133), check_netlist_identities' pass/fail rule over the `klt sim --check`
# diagnosis of each functional record (issues #170, #327), recheck_attestation,
# which sorts a failed re-check into the remedy it calls for (issue #341), and
# attest_failure_remedy, the last word that follows from it. No network, no
# uvx and no klt: sources the script with CHECK_SIGNOFF_SOURCE_ONLY=1 and
# exercises each against doctored pin files, synthetic evidence and a stub klt,
# plus `--help`, which also runs klt-free.
set -uo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
tmp="$(mktemp -d)"; trap 'rm -rf "$tmp"' EXIT
fail=0
check() { if [[ "$2" == "$3" ]]; then echo "ok   $1"; else echo "FAIL $1 (got $2, want $3)"; fail=1; fi; }

INV="sim/attest/item9.inventory.json"

# shellcheck disable=SC1091
CHECK_SIGNOFF_SOURCE_ONLY=1 source "$ROOT/scripts/check_signoff.sh" ""
set +e  # sourcing leaves no `set -e` on, but be explicit: the checks read $?

mkdir -p "$tmp/clone"
cp -r "$ROOT/sim" "$ROOT/layout" "$tmp/clone/"

# edit <dotted key under "pins"> <value|DELETE>: doctor the clone's inventory,
# starting again from the committed one each time.
edit() {
    cp "$ROOT/$INV" "$tmp/clone/$INV"
    python3 -I - "$tmp/clone/$INV" "$1" "$2" <<'PY'
import json, sys

path, key, value = sys.argv[1], sys.argv[2], sys.argv[3]
with open(path, "rb") as handle:
    inventory = json.loads(handle.read().decode("utf-8"))
node = inventory
*head, last = ["pins", *key.split(".")] if key else ["pins"]
for step in head:
    node = node[step]
if value == "DELETE":
    del node[last]
else:
    node[last] = value
with open(path, "w", encoding="utf-8") as handle:
    json.dump(inventory, handle)
PY
}

( check_attest_pins "$tmp/clone" ) >"$tmp/log" 2>&1
check "the committed inventory matches the pins of record" "$?" "0"

edit "tools.klt" "dce956c3c39995643ff2a5c31b53c474b3c2aada"
( check_attest_pins "$tmp/clone" ) >"$tmp/log" 2>&1
check "a drifted klt pin exits non-zero" "$?" "1"
grep -q "pins.tools.klt" "$tmp/log"; check "the klt failure names the inventory key" "$?" "0"
grep -q "layout/toolchain.json" "$tmp/log"; check "the klt failure names the pin of record" "$?" "0"

# klt grades pins.tools.klt against its own running version (issue #187), so
# the copy is a version. The commit of the same release, what the inventory
# held before, must be refused here rather than by the slow item-9 re-attest.
klt_commit="$(python3 -I -c 'import json, sys; print(json.load(open(sys.argv[1]))["klt"]["commit"])' "$ROOT/layout/toolchain.json")"
edit "tools.klt" "$klt_commit"
( check_attest_pins "$tmp/clone" ) >"$tmp/log" 2>&1
check "the pinned release's commit in place of its version exits non-zero" "$?" "1"
grep -qF "klt.version_reported" "$tmp/log"; check "that failure names klt.version_reported" "$?" "0"

edit "tools.ngspice" "44"
( check_attest_pins "$tmp/clone" ) >"$tmp/log" 2>&1
check "a drifted ngspice pin exits non-zero" "$?" "1"
grep -q "sim/toolchain.json" "$tmp/log"; check "the ngspice failure names the pin of record" "$?" "0"

edit "tools.openvaf-r" "osdi_0.3-1-gdeadbeef"
( check_attest_pins "$tmp/clone" ) >"$tmp/log" 2>&1
check "a drifted openvaf-r pin exits non-zero" "$?" "1"

edit "pdk.revision" "0000000000000000000000000000000000000000"
( check_attest_pins "$tmp/clone" ) >"$tmp/log" 2>&1
check "a drifted PDK revision exits non-zero" "$?" "1"
grep -q "sim/pdk.json" "$tmp/log"; check "the PDK failure names the pin of record" "$?" "0"

edit "" "DELETE"
( check_attest_pins "$tmp/clone" ) >"$tmp/log" 2>&1
check "an inventory with no pins block exits non-zero" "$?" "1"
grep -q "Traceback" "$tmp/log"; check "a missing pins block is reported, not crashed on" "$?" "1"

cp "$ROOT/$INV" "$tmp/clone/$INV"
python3 -I - "$tmp/clone/layout/toolchain.json" <<'PY'
import json, sys

with open(sys.argv[1], "rb") as handle:
    pins = json.loads(handle.read().decode("utf-8"))
del pins["klt"]["version_reported"]
with open(sys.argv[1], "w", encoding="utf-8") as handle:
    json.dump(pins, handle)
PY
( check_attest_pins "$tmp/clone" ) >"$tmp/log" 2>&1
check "an unreadable pin of record exits non-zero" "$?" "1"
grep -qF "cannot read klt.version_reported" "$tmp/log"; check "that failure names the unreadable pin" "$?" "0"

# --- attest_envelopes: the re-checked list is derived from the manifest -------
# Issue #133: items 9 and 10 each had a hand-copied `--attest N --check` block
# in check_signoff.sh and item 1, cited by the manifest since issue #36, had
# none -- so the one cited envelope no gate re-checked was the one that had
# drifted. These check that the list the gate re-checks is derived from the
# manifest (so it cannot omit a citation) and that anything the derivation
# cannot resolve fails loudly instead of dropping a row.

# The committed manifest, read in place: every attestation envelope it cites,
# item-sorted, one `<item><TAB><inventory><TAB><envelope>` row each.
want="$(printf '1\tdesign/item1-inventory.json\tverification/item1-attest.json\n9\tsim/attest/item9.inventory.json\tsim/attest/item9.envelope.json\n10\tmanifests/item-10-inventory.json\tmanifests/evidence/item-10-repo-hygiene.json')"
got="$(attest_envelopes "$ROOT" "$MANIFEST" 2>"$tmp/log")"
check "the committed manifest's attestation envelopes are derived" "$?" "0"
check "every cited envelope is a row, item 1 included" "$got" "$want"

# A synthetic manifest + evidence tree, so the failure modes below need no
# doctored copy of the repo's own evidence.
AE="$tmp/ae"
mkdir -p "$AE"
# write <path-under-$AE> <json>
write() { printf '%s\n' "$2" >"$AE/$1"; }
ENVELOPE='{"t1_item": 1, "source": "inv1.json", "attestation": {"producer": "klt signoff --attest"}}'
SYNTH_MANIFEST='{"block": "b", "kind": "digital", "evidence": {"1": {"file": "e1.json"}, "5": {"file": "r5.json"}}}'

write m.json "$SYNTH_MANIFEST"
write e1.json "$ENVELOPE"
write r5.json '{"status": "pass", "checks": []}'
got="$(attest_envelopes "$AE" m.json 2>"$tmp/log")"
check "a synthetic manifest yields its one envelope" "$?" "0"
check "a cited non-attestation report is not a row" "$got" "$(printf '1\tinv1.json\te1.json')"

write e1.json '{"source": "inv1.json", "attestation": {"producer": "klt signoff --attest"}}'
( attest_envelopes "$AE" m.json ) >/dev/null 2>"$tmp/log"
check "an envelope naming no t1_item exits non-zero" "$?" "1"
grep -q "e1.json" "$tmp/log"; check "that failure names the envelope" "$?" "0"

write e1.json '{"t1_item": 1, "attestation": {"producer": "klt signoff --attest"}}'
( attest_envelopes "$AE" m.json ) >/dev/null 2>"$tmp/log"
check "an envelope naming no source inventory exits non-zero" "$?" "1"

write e1.json "$ENVELOPE"
rm -f "$AE/r5.json"
( attest_envelopes "$AE" m.json ) >/dev/null 2>"$tmp/log"
check "a cited evidence file that is missing exits non-zero" "$?" "1"
grep -q "r5.json" "$tmp/log"; check "that failure names the missing citation" "$?" "0"

write r5.json 'not json'
( attest_envelopes "$AE" m.json ) >/dev/null 2>"$tmp/log"
check "a cited evidence file that is not JSON exits non-zero" "$?" "1"

write m.json '{"block": "b", "kind": "digital", "evidence": {"5": {"file": "r5.json"}}}'
write r5.json '{"status": "pass", "checks": []}'
( attest_envelopes "$AE" m.json ) >/dev/null 2>"$tmp/log"
check "a manifest citing no attestation envelope exits non-zero" "$?" "1"

write m.json '{"block": "b", "kind": "digital", "evidence": {"1": {"hash": "x"}}}'
( attest_envelopes "$AE" m.json ) >/dev/null 2>"$tmp/log"
check "an evidence entry naming no file exits non-zero" "$?" "1"

# Item 6's `not_applicable` entry (issue #28) names no `file` of its own: it
# cites a spec and a statement, and the spec is markdown. Neither is an
# attestation envelope, so the entry yields no row -- but it must not fail
# the derivation either, or the committed manifest's own re-check list would
# stop deriving the moment item 6 was cited.
write m.json '{"block": "b", "kind": "digital", "evidence": {"1": {"file": "e1.json"}, "6": {"not_applicable": {"spec": {"file": "spec.md", "format": "markdown-table"}, "statement": {"file": "na.json"}}}}}'
write spec.md '# Spec

Status: ratified

| Parameter | Target |
|---|---|
| Row height | 3.36 µm |
'
write na.json '{"rows": [{"id": "Row height", "class": "geometry", "reason": "drawn"}]}'
got="$(attest_envelopes "$AE" m.json 2>"$tmp/log")"
check "a not_applicable entry citing plain documents is not an error" "$?" "0"
check "its markdown spec and JSON statement add no envelope row" "$got" "$(printf '1\tinv1.json\te1.json')"

rm "$AE/spec.md"
( attest_envelopes "$AE" m.json ) >/dev/null 2>"$tmp/log"
check "a not_applicable spec that is missing exits non-zero" "$?" "1"
grep -q "spec.md" "$tmp/log"; check "that failure names the missing spec" "$?" "0"

write spec.md '# Spec'
write m.json '{"block": "b", "kind": "digital", "evidence": {"6": {"not_applicable": {"spec": {"file": "spec.md"}}}}}'
( attest_envelopes "$AE" m.json ) >/dev/null 2>"$tmp/log"
check "a not_applicable entry naming no statement exits non-zero" "$?" "1"
grep -q "statement" "$tmp/log"; check "that failure names the missing statement" "$?" "0"

( attest_envelopes "$AE" absent.json ) >/dev/null 2>"$tmp/log"
check "a manifest that cannot be read exits non-zero" "$?" "1"
grep -q "Traceback" "$tmp/log"; check "a derivation failure is reported, not crashed on" "$?" "1"

# --- check_netlist_identities: which klt diagnosis passes --------------------
# Issue #170 added the gate, issue #327 handed the hashing to `klt sim
# --check`. What is left here is the pass/fail rule and the record discovery,
# exercised with a stub klt: it answers with the canned payload stored in each
# synthetic record itself, and exits 3 as klt does on raw-byte drift.

NI="$tmp/ni"
RECORDS="$NI/verification/functional/records"
mkdir -p "$RECORDS"
# stub_klt sim --check <report> --root <root> --format json
stub_klt() { cat "$3"; return 3; }
# verdict <payload>...: the gate's exit status over one record per payload.
verdict() {
    rm -f "$RECORDS"/*
    local n=0 payload
    for payload in "$@"; do
        n=$((n + 1))
        printf '%s\n' "$payload" >"$RECORDS/r$n.report.json"
    done
    ( check_netlist_identities "$NI" stub_klt ) >"$tmp/log" 2>&1
}

verdict '{"diagnosis": "intact"}'
check "an intact diagnosis passes" "$?" "0"
verdict '{"diagnosis": "cosmetic"}'
check "a cosmetic diagnosis passes, whatever klt's exit code" "$?" "0"

for diagnosis in electrical indeterminate normalization_changed something_new; do
    verdict "{\"diagnosis\": \"$diagnosis\"}"
    check "diagnosis $diagnosis fails" "$?" "1"
done
for payload in '{"status": "match"}' 'not json' ''; do
    verdict "$payload"
    check "a payload with no diagnosis fails (${payload:-empty})" "$?" "1"
    grep -q "Traceback" "$tmp/log"; check "and is reported, not crashed on" "$?" "1"
done

# Every record must pass: one bad record among good ones is a failure.
verdict '{"diagnosis": "cosmetic"}' '{"diagnosis": "electrical"}' '{"diagnosis": "intact"}'
check "one failing record among passing ones fails" "$?" "1"
grep -q "r2.report.json" "$tmp/log"; check "that failure names the record" "$?" "0"

verdict
check "a glob selecting zero records fails" "$?" "1"
grep -q "selected no record" "$tmp/log"; check "that failure is loud, not silent" "$?" "0"

# --- recheck_attestation: which failure gets which remedy --------------------
# Issue #341: klt reports a cold start that could not download a pinned input
# exactly as it reports evidence drift -- `status: drifted`, exit 3 -- and the
# script's last word told both to re-attest. recheck_attestation sorts a
# failure by the failing check's output, read from the copy of the report that
# still reaches the log. The stub klt replays the text klt 0.10.9 prints (the
# cold-start failure is job 160167567412 of this repo's CI); its last lines
# are the real fetch_verified message, taken from scripts/setup-env.sh itself,
# so the classifier cannot drift from the wording it reads.

# shellcheck disable=SC1091
SETUP_ENV_SOURCE_ONLY=1 source "$ROOT/scripts/setup-env.sh"
set +e  # that sourcing leaves `set -e` on as well
zeros="0000000000000000000000000000000000000000000000000000000000000000"
( fetch_verified "file://$tmp/nowhere" "$zeros" "$tmp/never" ) 2>"$tmp/tail.txt"

klt_stub() { cat "$REPORT"; return "$RC"; }

cat >"$tmp/klt-match.txt" <<'TXT'
report: sim/attest/item9.envelope.json
status: match
fresh_status: pass
build_drift: current
TXT
cat >"$tmp/klt-drift.txt" <<'TXT'
report: sim/attest/item9.envelope.json
status: drifted

drift:
  attestation.checks.0.content_hash  [testbench present sim/smoke/inverter_dc.cir]:
      committed: 'sha256:679273088aec583ab9c5c264924696963f82ed983d51b68250c239eeb8809295'
      fresh:     'sha256:7f8b1dfc466b6249f06cbe55c9174df2578e7754da793fded244ef5cba2a38f1'
fresh_status: pass
build_drift: current
TXT
{
    cat <<'TXT'
report: sim/attest/item9.envelope.json
status: drifted

drift:
  attestation.checks.6.exit_status  [cold_start command]:
      committed: 0
      fresh:     1
  attestation.checks.6.passed  [cold_start command]:
      committed: True
      fresh:     False
  attestation.passed_count:
      committed: 16
      fresh:     15
  status:
      committed: 'pass'
      fresh:     'fail'
  summary:
      committed: 'T1 item 9 (Testbenches shipped): 16/16 attestation checks passed (klt signoff --attest)'
      fresh:     'T1 item 9 (Testbenches shipped): 15/16 attestation checks passed (klt signoff --attest)'
fresh_status: fail
build_drift: current
[FAIL] cold_start cold_start: bash sim/attest/cold-start.sh (exit 1) in 0.3s
    | setup-env: fetching klayout-tools scripts @ af4268097dde
TXT
    sed 's/^/    | /' "$tmp/tail.txt"
} >"$tmp/klt-unfetched.txt"
sed 's/^    | .*$/    | setup-env: error: ngspice build failed; see .cache\/ngspice-build\/make.log/' \
    "$tmp/klt-unfetched.txt" >"$tmp/klt-cold-start-broken.txt"
: >"$tmp/klt-no-report.txt"

# recheck_verdict <report> <klt exit status>: recheck_attestation's exit status
# over one canned re-check, with what it printed left in $tmp/out.
recheck_verdict() {
    REPORT="$1" RC="$2"
    recheck_attestation 9 sim/attest/item9.inventory.json sim/attest/item9.envelope.json klt_stub >"$tmp/out"
}

recheck_verdict "$tmp/klt-match.txt" 0
check "a matching envelope exits 0" "$?" "0"

recheck_verdict "$tmp/klt-drift.txt" 3
check "evidence drift exits 1, the re-attest remedy" "$?" "1"

recheck_verdict "$tmp/klt-unfetched.txt" 3
check "a cold start that could not download exits 2, the re-run remedy" "$?" "2"
grep -qF "setup-env: error: download failed: " "$tmp/out"
check "the failing cold start's output still reaches the log" "$?" "0"
grep -q "attestation.checks.6.exit_status" "$tmp/out"
check "and so does the drift it reports" "$?" "0"

recheck_verdict "$tmp/klt-cold-start-broken.txt" 3
check "a cold start that failed for another reason exits 1" "$?" "1"

recheck_verdict "$tmp/klt-no-report.txt" 1
check "a re-check klt could not run exits 1" "$?" "1"
recheck_verdict "$tmp/klt-no-report.txt" 2
check "and klt's own usage error is not read as a download failure" "$?" "1"

# Only a failed re-check is sorted: a report klt passes is a pass, whatever
# its text says.
sed 's/^    | .*$/    | setup-env: error: download failed: https:\/\/example.invalid\/x/' \
    "$tmp/klt-cold-start-broken.txt" >"$tmp/klt-passing-marker.txt"
recheck_verdict "$tmp/klt-passing-marker.txt" 0
check "a passing re-check stays a pass whatever its output says" "$?" "0"

# --- attest_failure_remedy: the last word, per remedy ------------------------
# Each argument is a list of items, as recheck_attestation sorts them.
remedy() { attest_failure_remedy "$1" "$2" >"$tmp/out" 2>&1; }

remedy "" "item-9"
check "a download failure alone fails the job" "$?" "1"
grep -q "Re-run the job" "$tmp/out"; check "and its remedy is to re-run the job" "$?" "0"
grep -q "(item-9)" "$tmp/out"; check "and it names the item" "$?" "0"
grep -qF ": re-attest and commit the envelope" "$tmp/out"; check "and does not present re-attesting as the remedy" "$?" "1"
grep -q "Traceback" "$tmp/out"; check "and is reported, not crashed on" "$?" "1"

remedy "item-10" ""
check "evidence drift alone fails the job" "$?" "1"
grep -qF "re-attest and commit the envelope" "$tmp/out"; check "and still says to re-attest" "$?" "0"
grep -q "regenerate the signoff record" "$tmp/out"; check "and to regenerate the signoff record" "$?" "0"
grep -q "Re-run the job" "$tmp/out"; check "and offers no re-run" "$?" "1"

remedy "item-10" "item-9"
check "both failures together fail the job" "$?" "1"
grep -qF "(item-10): re-attest and commit the envelope" "$tmp/out"; check "the drift still says to re-attest" "$?" "0"
grep -qF "(item-9): its cold start could not download" "$tmp/out"; check "the download failure still says to re-run" "$?" "0"

# --- usage(): --help is the whole header comment -----------------------------
# The help text was a hardcoded `sed -n '2,13p'` line range, so it silently
# dropped the last Usage line the moment the header grew by one (issue #133).
# --help exits before any klt or network use, so this needs neither.
help="$("$ROOT/scripts/check_signoff.sh" --help 2>"$tmp/log")"
check "--help exits 0" "$?" "0"
grep -q -- "--regenerate   rewrite the committed signoff record" <<<"$help"
check "--help reaches the last Usage line" "$?" "0"
grep -q "^set -uo pipefail" <<<"$help"
check "--help stops at the first non-comment line" "$?" "1"

exit $fail
