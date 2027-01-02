#!/usr/bin/env bash
# Self-test for the checks scripts/check_signoff.sh can run without klt:
# check_attest_pins, which refuses an item-9 attestation inventory whose
# hand-copied pins have drifted from this repo's pins of record (issue #131),
# attest_envelopes, which derives the list of attestation envelopes to
# re-check from the manifest rather than hand-copying a block per item (issue
# #133), check_record_archives and check_met_evidence_current, which hold
# every functional report to its archived netlist closure and refuse a `met`
# that rests on a report the live netlists have left behind (issues #170,
# #327, #349), recheck_attestation, which sorts a failed re-check into the
# remedy it calls for (issue #341), and attest_failure_remedy, the last word
# that follows from it. No network, no uvx and no klt: sources the script with
# CHECK_SIGNOFF_SOURCE_ONLY=1 and exercises each against doctored pin files,
# synthetic evidence and a stub klt, runs the whole gate over a copy of the
# real evidence with the stub in klt's place, plus `--help`, which also runs
# klt-free.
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

# --- check_record_archives and check_met_evidence_current -------------------
# Issue #349: the functional reports are checked against their archived netlist
# closures, not only the live checkout, so a design change can land before the
# sweep that re-times it -- while a report that was edited, an archive that was
# edited or a report that arrived without its inputs still fail the gate. The
# stub klt below answers `sim --check` from the closure a report records, by
# raw sha256, and derives klt's diagnoses from one normalization rule --
# comment lines and whitespace do not count -- against the archived copy the
# root's index names; `signoff` replays a record. No klt, network or uvx.

cat >"$tmp/klt" <<'PY'
#!/usr/bin/env python3
import hashlib
import json
import os
import sys

argv = sys.argv[1:]
if argv[0] == "signoff":
    if "--attest" in argv:
        print("report: envelope\nstatus: match\nfresh_status: pass\nbuild_drift: current")
    else:
        with open(os.environ.get("STUB_SIGNOFF_RECORD",
                                 "manifests/sg13cmos5l-stdcells.signoff.json"), "rb") as handle:
            sys.stdout.buffer.write(handle.read())
    sys.exit(0)
assert argv[:2] == ["sim", "--check"] and argv[-2:] == ["--format", "json"], argv
report, root = argv[2], argv[4]
at = {}
for flag, value in zip(argv[5:-2:2], argv[6:-2:2]):  # --netlist-at <index>=<path>, repeatable
    assert flag == "--netlist-at", argv
    index, path = value.split("=", 1)
    at[index] = path
with open(report, "rb") as handle:
    closure = json.load(handle)["environment"]["netlist_closure"]
snapshot = None
index = os.path.join(root, "verification/functional/records/archive/index.json")
if os.path.isfile(index):
    with open(index, "rb") as handle:
        for entry in json.load(handle)["reports"]:
            if entry["report"] == report:
                snapshot = os.path.join(root, "verification/functional/records/archive", entry["snapshot"])


def norm(data):
    lines = []
    for line in data.decode("utf-8").splitlines():
        line = line.split("$", 1)[0].strip()
        if line and not line.startswith("*"):
            lines.append(" ".join(line.lower().split()))
    return "\n".join(lines)


def read(path):
    with open(path, "rb") as handle:
        return handle.read()


rows, cosmetic = [], True
diagnosis = None
for number, entry in enumerate(closure):
    path = at.get(str(number), os.path.join(root, entry["path"]))
    try:
        data = read(path)
    except OSError:
        rows.append({"field": f"environment.netlist_closure[{number}].sha256",
                     "expected": entry["sha256"], "actual": None, "match": False,
                     "error": f"closure file not found: {path}"})
        diagnosis = "indeterminate"
        break
    actual = hashlib.sha256(data).hexdigest()
    rows.append({"field": f"environment.netlist_closure[{number}].sha256",
                 "expected": entry["sha256"], "actual": actual,
                 "match": actual == entry["sha256"]})
    if actual == entry["sha256"]:
        continue
    if str(number) in at:
        reference = os.path.join(root, entry["path"])
    else:
        reference = os.path.join(snapshot, entry["path"]) if snapshot else None
    try:
        cosmetic = cosmetic and norm(read(reference)) == norm(data)
    except (OSError, TypeError):
        cosmetic = False
if diagnosis is None:
    diagnosis = ("intact" if all(row["match"] for row in rows)
                 else "cosmetic" if cosmetic else "electrical")
print(json.dumps({"schema_version": 1, "mode": "check", "report": report,
                  "status": "match" if diagnosis == "intact" else "drifted",
                  "checks": rows, "skipped": [], "diagnosis": diagnosis}))
sys.exit(0 if diagnosis == "intact" else 3)
PY
chmod +x "$tmp/klt"

# archive <root> <report stem> <snapshot>: from the live files of a tree built
# by `tree`, write the report (deck + two cells as its closure), copy those
# bytes into the snapshot at the recorded path and add the index entry with the
# report's own sha256 -- what committing a report with its inputs amounts to.
cat >"$tmp/archive.py" <<'PY'
import hashlib
import json
import os
import sys

root, name, snapshot = sys.argv[1:4]
records = os.path.join(root, "verification/functional/records")
archive = os.path.join(records, "archive")
closure = []
for path in ("verification/functional/deck.cir", "design/netlists/a.spice", "design/netlists/b.spice"):
    with open(os.path.join(root, path), "rb") as handle:
        data = handle.read()
    closure.append({"path": path, "scope": "repo", "sha256": hashlib.sha256(data).hexdigest()})
    os.makedirs(os.path.dirname(os.path.join(archive, snapshot, path)), exist_ok=True)
    with open(os.path.join(archive, snapshot, path), "wb") as handle:
        handle.write(data)
report = os.path.join(records, f"{name}.report.json")
with open(report, "w", encoding="utf-8") as handle:
    json.dump({"schema_version": 3, "status": "pass",
               "environment": {"netlist_closure": closure, "netlist_identity": "sha256:stub"}},
              handle, indent=1)
with open(report, "rb") as handle:
    digest = hashlib.sha256(handle.read()).hexdigest()
index = os.path.join(archive, "index.json")
data = json.load(open(index)) if os.path.exists(index) else {"schema_version": 1, "reports": []}
rel = f"verification/functional/records/{name}.report.json"
data["reports"] = [entry for entry in data["reports"] if entry["report"] != rel]
data["reports"].append({"report": rel, "sha256": digest, "snapshot": snapshot})
with open(index, "w", encoding="utf-8") as handle:
    json.dump(data, handle, indent=1)
PY

AR="$tmp/ar"
ARCH="$AR/verification/functional/records/archive"
R1="verification/functional/records/r1.report.json"
# tree <root>: a live tree -- one deck, two cells -- whose manifest cites one
# report for item 5.
tree() {
  mkdir -p "$1/verification/functional/records" "$1/design/netlists"
  printf '.include ../../design/netlists/a.spice\n.include ../../design/netlists/b.spice\n' >"$1/verification/functional/deck.cir"
  local cell
  for cell in a b; do
    printf '* %s\n.subckt %s Y A VDD VSS\nXM0 Y A VDD VDD p w=1120n l=130n ng=1 m=1\n.ends %s\n' "$cell" "$cell" "$cell" >"$1/design/netlists/$cell.spice"
  done
  printf '{"block": "b", "kind": "digital", "evidence": {"5": {"file": "%s"}}}' "$R1" >"$1/manifest.json"
}
fresh() { rm -rf "$AR"; tree "$AR"; python3 -I "$tmp/archive.py" "$AR" r1 snap; }
archives() { ( check_record_archives "$AR" "$AR/manifest.json" "$tmp/klt" ) >"$tmp/log" 2>&1; }

fresh
archives
check "an intact archive and a current live tree pass" "$?" "0"
grep -qF "$R1: archived netlist closure intact (3 inputs in verification/functional/records/archive/snap)" "$tmp/log"
check "integrity is reported on its own line" "$?" "0"
grep -qF "$R1 is electrically current with the live netlists (klt sim --check: intact)" "$tmp/log"
check "and applicability on another" "$?" "0"
grep -q "^warning" "$tmp/log"; check "with nothing to warn about" "$?" "1"

printf '* a comment only\n' >>"$AR/design/netlists/a.spice"
archives
check "a cosmetic live difference still passes" "$?" "0"
grep -qF "$R1 is electrically current with the live netlists (klt sim --check: cosmetic)" "$tmp/log"
check "and counts as electrically current" "$?" "0"
grep -q "^warning" "$tmp/log"; check "with no warning" "$?" "1"

sed -i 's/w=1120n/w=1680n/' "$AR/design/netlists/b.spice"
archives
check "a stale report does not fail the gate" "$?" "0"
grep -qF "$R1, cited for item 5, is stale: 1 of its 3 netlist inputs changed electrically since the run (design/netlists/b.spice)" "$tmp/log"
check "the cited report's stale input is named, the cosmetic one is not" "$?" "0"
grep -qF "cannot establish timing for the current design of those cells" "$tmp/log"
check "and the warning says what the report can no longer show" "$?" "0"
grep -qF "archived netlist closure intact" "$tmp/log"
check "while its archive still reads intact" "$?" "0"

printf '{"block": "b", "kind": "digital", "evidence": {}}' >"$AR/manifest.json"
archives
check "a stale report nothing cites does not fail the gate" "$?" "0"
grep -qF "$R1 is stale for the live netlists (klt sim --check: electrical); the manifest does not cite it, so no verdict rests on it" "$tmp/log"
check "and is reported without searching for the input" "$?" "0"

fresh
printf '* edited\n' >>"$ARCH/snap/design/netlists/a.spice"
archives
check "an edited archived netlist fails" "$?" "1"
grep -qF "$R1: archived input design/netlists/a.spice is edited: the report records sha256" "$tmp/log"
check "and the archived file is named" "$?" "0"
grep -q "is electrically current\|is stale" "$tmp/log"; check "and nothing is compared with the live tree" "$?" "1"

fresh
rm "$ARCH/snap/design/netlists/b.spice"
archives
check "a missing archived netlist fails" "$?" "1"
grep -qF "$R1: archived input design/netlists/b.spice is missing from verification/functional/records/archive/snap" "$tmp/log"
check "and the missing file is named" "$?" "0"

fresh
rm -rf "$ARCH/snap"
archives
check "a missing snapshot directory fails" "$?" "1"
grep -qF "$R1: snapshot directory verification/functional/records/archive/snap does not exist" "$tmp/log"
check "and names the directory" "$?" "0"

fresh
printf ' ' >>"$AR/$R1"
archives
check "an edited report fails, its recorded identity unchanged" "$?" "1"
grep -qF "$R1 is not the report verification/functional/records/archive/index.json archived: sha256" "$tmp/log"
check "and the report is named" "$?" "0"
grep -qF "Records are append-only evidence" "$tmp/log"; check "with the remedy" "$?" "0"

fresh
cp "$AR/$R1" "$AR/verification/functional/records/r2.report.json"
archives
check "a newly appended report with no index entry fails" "$?" "1"
grep -qF "verification/functional/records/r2.report.json has no entry in verification/functional/records/archive/index.json" "$tmp/log"
check "and names the report" "$?" "0"

fresh
cp "$AR/$R1" "$AR/verification/functional/records/r2.report.json"
python3 -I "$tmp/archive.py" "$AR" r2 snap2
archives
check "a second report archived beside the first passes" "$?" "0"
grep -c "archived netlist closure intact" "$tmp/log" | grep -qx 2; check "and both archives are reported" "$?" "0"

fresh
rm "$AR/$R1"
archives
check "an index entry whose report is gone fails" "$?" "1"
grep -qF "verification/functional/records/archive/index.json lists $R1, which does not exist" "$tmp/log"
check "and names the report" "$?" "0"

fresh
rm "$AR/$R1"
printf '{"schema_version": 1, "reports": []}' >"$ARCH/index.json"
archives
check "a glob selecting zero records fails" "$?" "1"
grep -qF "verification/functional/records/*.report.json selected no record" "$tmp/log"
check "and that failure is loud, not silent" "$?" "0"

fresh
printf 'not json' >"$ARCH/index.json"
archives
check "an index that cannot be read fails" "$?" "1"
grep -qF "cannot read a reports list from verification/functional/records/archive/index.json" "$tmp/log"
check "and names the index" "$?" "0"
grep -q "Traceback" "$tmp/log"; check "reported, not crashed on" "$?" "1"

fresh
python3 -I - "$ARCH/index.json" <<'PY'
import json, sys
path = sys.argv[1]
data = json.load(open(path))
del data["reports"][0]["sha256"]
json.dump(data, open(path, "w"))
PY
archives
check "a malformed index entry fails" "$?" "1"
grep -qF "has a malformed report entry" "$tmp/log"; check "and names the entry" "$?" "0"

fresh
printf '{"block": "b", "kind": "digital", "evidence": {"5": {"file": "verification/functional/records/r1.report.json"}, "8": {"file": "sim/elsewhere.report.json"}}}' >"$AR/manifest.json"
archives
check "a cited report from outside the records directory is held to the same rule" "$?" "1"
grep -qF "sim/elsewhere.report.json has no entry in" "$tmp/log"; check "and is named" "$?" "0"

printf 'not json' >"$AR/manifest.json"
archives
check "a manifest that cannot be read fails" "$?" "1"
grep -qF "cannot read an evidence map from" "$tmp/log"; check "and is named" "$?" "0"

# --- check_met_evidence_current: a met may not rest on a stale report -------
# record <json>: the graded record the check reads.
record() { printf '%s' "$1" >"$tmp/record.json"; }
mets() { ( check_met_evidence_current "$AR" "$tmp/record.json" "$tmp/klt" ) >"$tmp/log" 2>&1; }
MET5="{\"id\": 5, \"status\": \"met\", \"citation\": {\"file\": \"$R1\"}}"
UNMET5="{\"id\": 5, \"status\": \"unmet\", \"reason\": \"check_failed\", \"detail\": {\"cited_evidence\": {\"file\": \"$R1\"}}}"

fresh
record "{\"items\": [$MET5, {\"id\": 1, \"status\": \"met\", \"citation\": {\"file\": \"verification/item1-attest.json\"}}]}"
mets
check "a met on a current report passes" "$?" "0"
grep -qF "ok: every met verdict citing a klt sim report is electrically current (item 5: $R1)" "$tmp/log"
check "and names the item and the report it checked" "$?" "0"

sed -i 's/w=1120n/w=1680n/' "$AR/design/netlists/a.spice"
mets
check "a met on a stale report fails" "$?" "1"
grep -qF "error: item 5 grades met on $R1, which is not electrically current with the live netlists (klt sim --check: electrical)" "$tmp/log"
check "and names the item and the report" "$?" "0"
grep -qF "A met verdict may rest only on a report that is electrically current" "$tmp/log"
check "with the remedy" "$?" "0"

record "{\"items\": [$UNMET5]}"
mets
check "an unmet on the same stale report claims nothing and passes" "$?" "0"
grep -qF "ok: no met verdict cites a klt sim report" "$tmp/log"; check "and says so" "$?" "0"

record "{\"items\": [{\"id\": 5, \"status\": \"met\", \"citations_graded\": [{\"citation\": \"$R1\"}]}]}"
mets
check "a report cited under citations_graded is checked the same" "$?" "1"
grep -qF "error: item 5 grades met on $R1" "$tmp/log"; check "and names the report" "$?" "0"

record "{\"items\": [{\"id\": 5, \"status\": \"met\", \"citation\": {\"file\": \"$R1\", \"kind\": \"sim\"}}]}"
rm "$AR/$R1"
mets
check "a met on a report that is gone fails" "$?" "1"
grep -qF "klt sim --check: no diagnosis" "$tmp/log"; check "and says klt gave no diagnosis" "$?" "0"

printf 'not json' >"$tmp/record.json"
mets
check "a record that cannot be read fails" "$?" "1"
grep -qF "cannot read an items list from" "$tmp/log"; check "and names the record" "$?" "0"
grep -q "Traceback" "$tmp/log"; check "reported, not crashed on" "$?" "1"

# --- the whole gate with the stub klt ----------------------------------------
# Both modes, over a copy of the repo's real evidence: the archive check runs
# before anything is graded, so neither the check nor --regenerate can accept a
# broken archive, and --regenerate leaves the committed record untouched over
# one. CHECK_SIGNOFF_KLT is the only way in.
E2E="$tmp/e2e"
SNAPDIR="$E2E/verification/functional/records/archive/e06d761153bba9906bb72b363d50ad4319c2b97f"
# The fourth report (issue #221): the single-state sweep re-run on the resized
# netlists, with its own snapshot, named after the commit it was run from.
RESIZED="verification/functional/records/corners_resized.report.json"
RESIZED_SNAP="verification/functional/records/archive/6d9b851599dd36570b5e8e317e4c4c70f98652cb"
mkdir -p "$E2E"
cp -r "$ROOT/scripts" "$ROOT/sim" "$ROOT/layout" "$ROOT/manifests" "$ROOT/verification" "$ROOT/design" "$ROOT/spec" "$ROOT/package.json" "$E2E/"
# gate [--regenerate]: the gate on the copy, klt replaced. STUB_SIGNOFF_RECORD,
# exported inside a (subshell) so it reaches the stub for that run only, makes
# the stub grade from that record instead of the committed one.
gate() { CHECK_SIGNOFF_KLT="$tmp/klt" "$E2E/scripts/check_signoff.sh" "$@" >"$tmp/log" 2>&1; }
resize() {
  python3 -I - "$E2E" <<'PY'
import sys
edits = {"s5l_nand3_1": ("XMP0", "XMP1", "XMP2"), "s5l_nand3b_1": ("XMP1", "XMP2", "XMP3"), "s5l_nand4_1": ("XMP0", "XMP1", "XMP2", "XMP3")}
for cell, devices in edits.items():
    path = f"{sys.argv[1]}/design/netlists/{cell}.spice"
    with open(path, encoding="utf-8") as handle:
        lines = handle.read().split("\n")
    with open(path, "w", encoding="utf-8") as handle:
        handle.write("\n".join(
            line.replace("w=1120n", "w=1680n").replace("ng=1", "ng=2")
            if line.split(" ")[0] in devices and "sg13_lv_pmos w=1120n l=130n ng=1 m=1" in line else line
            for line in lines))
PY
}

# cite <report> <met|unmet>: make the copy's manifest cite <report> for item 5
# and its committed record grade it so. The controls below need a known citation;
# what the repo itself cites for item 5 moves on (issue #27).
cite() {
  python3 -I - "$E2E/manifests/sg13cmos5l-stdcells.json" "$E2E/manifests/sg13cmos5l-stdcells.signoff.json" "$1" "$2" <<'PY'
import json, sys
manifest_path, record_path, report, status = sys.argv[1:]
with open(manifest_path, "rb") as handle:
    manifest = json.loads(handle.read().decode("utf-8"))
manifest["evidence"]["5"]["file"] = report
with open(record_path, "rb") as handle:
    record = json.loads(handle.read().decode("utf-8"))
[item] = [item for item in record["items"] if item["id"] == 5]
for key in [key for key in item if key.startswith("citation")]:
    del item[key]
item["status"], item["reason"] = status, None if status == "met" else "check_failed"
item["citation"] = {"file": report, "kind": "sim"}
for path, data in ((manifest_path, manifest), (record_path, record)):
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=2)
PY
}

# resized_current: the last gate run read the post-resize report as current
# with the live netlists. `cosmetic` is as current as `intact`
# (manifests/README.md), and the copy's live netlists are the repo's own, so
# requiring `intact` would turn a comment-only regeneration into a failure.
resized_current() {
  grep -qF -e "ok: $RESIZED is electrically current with the live netlists (klt sim --check: intact)" \
    -e "ok: $RESIZED is electrically current with the live netlists (klt sim --check: cosmetic)" "$tmp/log"
}

gate
check "the committed evidence passes the whole gate under the stub" "$?" "0"
grep -qF "ok: committed signoff record matches" "$tmp/log"; check "with the record compared" "$?" "0"
grep -qF "ok: every attestation envelope" "$tmp/log"; check "and the envelopes re-checked" "$?" "0"

# Every report under records/ is checked, by rule: the expected count is the
# number of report files, never a literal to bump when one is appended -- a
# literal 3 is what the fourth report (issue #221) first failed here. The
# fourth is then held by name: its own snapshot, and current with the live
# netlists, since it is the one report that simulated the resized cells.
reports="$(find "$E2E/verification/functional/records" -maxdepth 1 -name '*.report.json' | wc -l)"
[ "$reports" -ge 4 ]; check "the copy holds the four reports or more" "$?" "0"
check "every report's archive is verified" "$(grep -c "archived netlist closure intact" "$tmp/log")" "$reports"
check "and every report is compared with the live netlists" \
  "$(grep -c "is electrically current with the live netlists\|is stale" "$tmp/log")" "$reports"
grep -qF "ok: $RESIZED: archived netlist closure intact (41 inputs in $RESIZED_SNAP)" "$tmp/log"
check "the post-resize report is verified against its own snapshot" "$?" "0"
resized_current; check "and is electrically current with the live netlists" "$?" "0"

# The fourth report's evidence, missing or edited, fails the gate by name like
# the first three's. Each control is undone from the committed tree before the
# next, and the last gate run shows the copy passing again.
resized_cell="design/netlists/s5l_nand4_1.spice"
restore_resized() {
  cp "$ROOT/$RESIZED" "$E2E/$RESIZED"
  cp "$ROOT/$RESIZED_SNAP/$resized_cell" "$E2E/$RESIZED_SNAP/$resized_cell"
  cp "$ROOT/verification/functional/records/archive/index.json" "$E2E/verification/functional/records/archive/index.json"
}

printf '* edited\n' >>"$E2E/$RESIZED_SNAP/$resized_cell"
gate
check "an edited archived netlist of the post-resize report fails the gate" "$?" "1"
grep -qF "$RESIZED: archived input $resized_cell is edited" "$tmp/log"; check "and names the report and the file" "$?" "0"
restore_resized

rm "$E2E/$RESIZED_SNAP/$resized_cell"
gate
check "a missing archived netlist of the post-resize report fails the gate" "$?" "1"
grep -qF "$RESIZED: archived input $resized_cell is missing from $RESIZED_SNAP" "$tmp/log"
check "and names the report, the file and the snapshot" "$?" "0"
restore_resized

printf ' ' >>"$E2E/$RESIZED"
gate
check "an edited post-resize report fails the gate" "$?" "1"
grep -qF "$RESIZED is not the report verification/functional/records/archive/index.json archived" "$tmp/log"
check "and names the report" "$?" "0"
restore_resized

rm "$E2E/$RESIZED"
gate
check "a missing post-resize report fails the gate" "$?" "1"
grep -qF "verification/functional/records/archive/index.json lists $RESIZED, which does not exist" "$tmp/log"
check "and names the report" "$?" "0"
restore_resized

python3 -I - "$E2E/verification/functional/records/archive/index.json" "$RESIZED" <<'PY'
import json, sys
path, report = sys.argv[1], sys.argv[2]
with open(path, "rb") as handle:
    index = json.loads(handle.read().decode("utf-8"))
index["reports"] = [entry for entry in index["reports"] if entry["report"] != report]
with open(path, "w", encoding="utf-8") as handle:
    json.dump(index, handle, indent=2)
PY
gate
check "a post-resize report with no index entry fails the gate" "$?" "1"
grep -qF "$RESIZED has no entry in verification/functional/records/archive/index.json" "$tmp/log"
check "and names the report" "$?" "0"
restore_resized

mv "$E2E/$RESIZED_SNAP" "$tmp/resized-snapshot.aside"
gate
check "a missing snapshot of the post-resize report fails the gate" "$?" "1"
grep -qF "$RESIZED: snapshot directory $RESIZED_SNAP does not exist" "$tmp/log"; check "and names the directory" "$?" "0"
mv "$tmp/resized-snapshot.aside" "$E2E/$RESIZED_SNAP"

gate
check "the copy passes the gate again once the post-resize evidence is restored" "$?" "0"

printf '* edited\n' >>"$SNAPDIR/design/netlists/s5l_nand2_1.spice"
gate
check "an edited archived netlist fails the gate" "$?" "1"
grep -qF "archived input design/netlists/s5l_nand2_1.spice is edited" "$tmp/log"; check "and names the file" "$?" "0"
grep -q "re-checking the item-\|committed signoff record matches\|regenerated" "$tmp/log"
check "and no grade or regenerate step ran over it" "$?" "1"
cp "$ROOT/verification/functional/records/archive/e06d761153bba9906bb72b363d50ad4319c2b97f/design/netlists/s5l_nand2_1.spice" "$SNAPDIR/design/netlists/s5l_nand2_1.spice"

printf ' ' >>"$E2E/verification/functional/records/tt.report.json"
cp "$E2E/manifests/sg13cmos5l-stdcells.signoff.json" "$tmp/record.before"
gate --regenerate
check "--regenerate refuses an edited report too" "$?" "1"
grep -qF "tt.report.json is not the report verification/functional/records/archive/index.json archived" "$tmp/log"
check "and names the report" "$?" "0"
cmp -s "$tmp/record.before" "$E2E/manifests/sg13cmos5l-stdcells.signoff.json"
check "and leaves the committed record untouched" "$?" "0"
cp "$ROOT/verification/functional/records/tt.report.json" "$E2E/verification/functional/records/tt.report.json"

gate --regenerate
check "--regenerate passes once the archive is restored" "$?" "0"
cmp -s "$tmp/record.before" "$E2E/manifests/sg13cmos5l-stdcells.signoff.json"
check "and writes back the identical record" "$?" "0"

# #219's ten device-line edits on a tree whose item 1 and record are already
# refreshed and whose item 5 cites the historical sweep: the historical reports
# stay verified, item 5 stays unmet, the gate passes and the log names the
# three cells the citation can no longer time.
HISTORICAL="verification/functional/records/corners.report.json"
cite "$HISTORICAL" unmet
resize
gate
check "the resized netlists pass the gate on the historical evidence" "$?" "0"
grep -qF "cited for item 5, is stale: 3 of its 41 netlist inputs changed electrically since the run (design/netlists/s5l_nand3_1.spice, design/netlists/s5l_nand3b_1.spice, design/netlists/s5l_nand4_1.spice)" "$tmp/log"
check "and name the three resized cells for item 5" "$?" "0"
check "with every archive intact" "$(grep -c "archived netlist closure intact" "$tmp/log")" "$reports"
resized_current; check "and the post-resize report current for the cells the citation cannot time" "$?" "0"
grep -qF "ok: no met verdict cites a klt sim report" "$tmp/log"
check "and item 5 still claiming nothing" "$?" "0"

# Leave these cosmetic changes in place for the next control. Only the header
# ends in m=1, so editing the first such line would just change a comment.
inverter="design/netlists/s5l_inv_1.spice"
{
  printf '* default multiplicity m=1\n'
  sed '/^X/s/$/ $ generated device/' "$ROOT/$inverter"
} >"$E2E/$inverter" || exit 1
gate
check "a comment-only netlist change passes the gate" "$?" "0"
grep -qF "ok: $RESIZED is electrically current with the live netlists (klt sim --check: cosmetic)" "$tmp/log"
check "and the post-resize report reads cosmetic" "$?" "0"
resized_current; check "which counts as electrically current" "$?" "0"
check "with every archive still intact" "$(grep -c "archived netlist closure intact" "$tmp/log")" "$reports"

# Change XMN0's multiplicity from the verified snapshot so live comments
# cannot hide the device edit. Only the test copy of the live inverter changes.
sed '/^XMN0 /s/ m=1$/ m=2/' "$E2E/$RESIZED_SNAP/$inverter" >"$E2E/$inverter" || exit 1
gate
check "a later electrical netlist change does not fail the gate" "$?" "0"
grep -qF "warning: $RESIZED is stale for the live netlists (klt sim --check: electrical); the manifest does not cite it, so no verdict rests on it" "$tmp/log"
check "and reports the post-resize report stale" "$?" "0"
resized_current; check "which does not count as electrically current" "$?" "1"
grep -qF "ok: $RESIZED: archived netlist closure intact (41 inputs in $RESIZED_SNAP)" "$tmp/log"
check "while its archive still reads intact" "$?" "0"

# The same edit once item 5 is met on the post-resize report, as the repo's own
# record grades it since issue #27: the met no longer describes the live cells,
# so the gate fails, in --regenerate too, and names the cell to re-time.
cite "$RESIZED" met
gate
check "a netlist change under an item 5 met on the post-resize report fails the gate" "$?" "1"
grep -qF "error: item 5 grades met on $RESIZED, which is not electrically current with the live netlists (klt sim --check: electrical)" "$tmp/log"
check "and names the item and the report" "$?" "0"
grep -qF "$RESIZED, cited for item 5, is stale: 1 of its 41 netlist inputs changed electrically since the run ($inverter)" "$tmp/log"
check "and the changed cell" "$?" "0"
gate --regenerate
check "and fails --regenerate" "$?" "1"
cp "$ROOT/$inverter" "$E2E/$inverter"
gate
check "the same citation passes once the netlist is restored" "$?" "0"
grep -qF "ok: every met verdict citing a klt sim report is electrically current (item 5: $RESIZED)" "$tmp/log"
check "with item 5 met on the post-resize report" "$?" "0"
cite "$HISTORICAL" unmet

# The same tree with a record that grades item 5 met from the stale report:
# the normal check and --regenerate both refuse it.
python3 -I - "$E2E/manifests/sg13cmos5l-stdcells.signoff.json" "$tmp/record.met5" <<'PY'
import json, sys
with open(sys.argv[1], "rb") as handle:
    record = json.loads(handle.read().decode("utf-8"))
for item in record["items"]:
    if item["id"] == 5:
        item["status"], item["reason"] = "met", None
        item["citation"] = {"file": "verification/functional/records/corners.report.json", "kind": "sim"}
with open(sys.argv[2], "w", encoding="utf-8") as handle:
    json.dump(record, handle, indent=2)
PY
cp "$E2E/manifests/sg13cmos5l-stdcells.signoff.json" "$tmp/record.before"
( export STUB_SIGNOFF_RECORD="$tmp/record.met5"; gate )
check "a record grading item 5 met on the stale report fails the check" "$?" "1"
grep -qF "error: item 5 grades met on verification/functional/records/corners.report.json" "$tmp/log"
check "and names the item and the report" "$?" "0"
( export STUB_SIGNOFF_RECORD="$tmp/record.met5"; gate --regenerate )
check "and fails --regenerate" "$?" "1"
cmp -s "$tmp/record.before" "$E2E/manifests/sg13cmos5l-stdcells.signoff.json"
check "without writing the record" "$?" "0"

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
