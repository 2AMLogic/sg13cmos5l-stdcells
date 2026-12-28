#!/usr/bin/env bash
# Check every functional report against the netlists it actually simulated
# (archived beside it), regenerate the klt signoff output and fail if it
# differs from the committed record, then re-check every attestation envelope
# the manifest cites -- the list is derived from the manifest, never kept by
# hand here. Used by CI (.github/workflows/ci.yml) and `npm run check:signoff`
# — CI runs this script, so the two cover the same checks.
#
# klt is fetched at the repo's one pin of record, layout/toolchain.json
# (klt.install_spec): no host-wide tool is touched, and no klt version literal
# lives in this script or in the workflow. Needs `uvx` (uv) on PATH.
#
# Usage:
#   scripts/check_signoff.sh                check the record and the envelopes
#   scripts/check_signoff.sh --regenerate   rewrite the committed signoff record
set -uo pipefail

# The block manifest: what `klt signoff` grades below, and what the list of
# attestation envelopes to re-check is derived from. Named once, here.
MANIFEST="manifests/sg13cmos5l-stdcells.json"

# The header comment above, as help text: from line 2 to the first line that is
# not a comment. Derived, not a line range to keep in step by hand -- a `2,13p`
# silently dropped the last Usage line the moment the header grew (issue #133).
usage() {
  sed -n '2,/^[^#]/p' "$0" | sed '/^[^#]/d; s/^# \{0,1\}//'
}

# check_attest_pins <repo-root>: the item-9 attestation inventory hand-copies
# this repo's tool and PDK pins. `klt signoff --attest 9` compares one of them,
# `pins.tools.klt`, with its own running version (from klt 0.10.0); for the rest
# it only checks that the `pins` block is present and well formed -- never what
# it says. So a copy that drifts from the pin of record is cited evidence no
# other gate notices (issue #131, the drift issue #112 removed from this
# script's own klt version). Compare every copy with the file that owns it. The
# klt copy is `klt.version_reported`, the string klt compares, not `klt.commit`;
# checking it here too reports drift before the slow item-9 cold start. Never
# add a fourth copy: every value below is read, never written here.
check_attest_pins() {
  python3 -I - "${1:-.}" <<'PY'
import json
import sys

ROOT = sys.argv[1]
INVENTORY = "sim/attest/item9.inventory.json"


def dig(path, *keys):
    """The string at `keys` in the JSON file at `path`, or None if any step is
    missing or the file is unreadable -- reported as a failure below, never
    raised, so a broken pin file names itself instead of printing a traceback."""
    try:
        with open(f"{ROOT}/{path}", "rb") as handle:
            node = json.loads(handle.read().decode("utf-8"))
    except (OSError, UnicodeDecodeError, ValueError):
        return None
    for key in keys:
        if not isinstance(node, dict) or key not in node:
            return None
        node = node[key]
    return node if isinstance(node, str) else None


# (inventory key, its value, file owning the pin, key there, its value)
comparisons = [
    ("pins.tools.klt", dig(INVENTORY, "pins", "tools", "klt"),
     "layout/toolchain.json", "klt.version_reported",
     dig("layout/toolchain.json", "klt", "version_reported")),
    ("pins.tools.ngspice", dig(INVENTORY, "pins", "tools", "ngspice"),
     "sim/toolchain.json", "ngspice.pinned_version",
     dig("sim/toolchain.json", "ngspice", "pinned_version")),
    ("pins.tools.openvaf-r", dig(INVENTORY, "pins", "tools", "openvaf-r"),
     "sim/toolchain.json", "openvaf.tag",
     dig("sim/toolchain.json", "openvaf", "tag")),
    ("pins.pdk.name", dig(INVENTORY, "pins", "pdk", "name"),
     "sim/pdk.json", "variant", dig("sim/pdk.json", "variant")),
    ("pins.pdk.revision", dig(INVENTORY, "pins", "pdk", "revision"),
     "sim/pdk.json", "pinned_commit", dig("sim/pdk.json", "pinned_commit")),
]

drifted = 0
for inventory_key, copied, owner, owner_key, pinned in comparisons:
    if pinned is None:
        print(f"error: cannot read {owner_key} from {owner}", file=sys.stderr)
        drifted += 1
    elif copied != pinned:
        print(
            f"error: {INVENTORY} {inventory_key} is {copied!r}, "
            f"but the pin of record {owner} {owner_key} is {pinned!r}",
            file=sys.stderr,
        )
        drifted += 1

if drifted:
    print(
        f"The inventory copies this repo's pins; bring the {drifted} value(s) "
        "above back to the pin of record, re-attest item 9 and commit the new "
        "envelope (see manifests/README.md).",
        file=sys.stderr,
    )
    sys.exit(1)
print(f"ok: {INVENTORY} pins match layout/toolchain.json, sim/toolchain.json "
      "and sim/pdk.json")
PY
}

# attest_envelopes <repo-root> <manifest>: one
# `<item><TAB><inventory><TAB><envelope>` row for every attestation envelope the
# manifest cites, item-sorted. Derived from the manifest and from each
# envelope's own `t1_item` and `source`, so the gate re-checks exactly what the
# manifest cites. Items 9 and 10 each had a hand-copied `--attest N --check`
# block below and item 1, cited since issue #36, had none -- so the one cited
# envelope no gate re-checked was the one that had drifted (issue #133). A
# derived list cannot omit a citation, and a fourth envelope needs no edit here.
#
# Anything it cannot resolve is a failure, never a dropped row: a re-check that
# silently covers nothing is the bug this replaces. A cited file that is not an
# attestation envelope (item 5's `klt sim` report) is not a row and not an
# error -- `klt signoff --attest` is not how that one is checked. Item 6's
# `not_applicable` entry (issue #28) is the same case twice over: it names no
# `file` of its own but a `spec` and a `statement`, and the spec is the
# ratified target spec read as a markdown table, so it is not JSON at all.
attest_envelopes() {
  python3 -I - "${1:-.}" "$2" <<'ENV'
import json
import sys

ROOT, MANIFEST = sys.argv[1], sys.argv[2]
PRODUCER = "klt signoff --attest"


def load(path):
    """The parsed JSON at ROOT/path, or None if it is missing or is not JSON --
    reported as a failure by the caller, never raised, so a broken citation
    names itself instead of printing a traceback."""
    try:
        with open(f"{ROOT}/{path}", "rb") as handle:
            return json.loads(handle.read().decode("utf-8"))
    except (OSError, UnicodeDecodeError, ValueError):
        return None


def readable(path):
    """Whether ROOT/path exists and opens for reading, whatever its format."""
    try:
        with open(f"{ROOT}/{path}", "rb"):
            pass
    except OSError:
        return False
    return True


manifest = load(MANIFEST)
if not isinstance(manifest, dict) or not isinstance(manifest.get("evidence"), dict):
    print(f"error: cannot read an evidence map from {MANIFEST}", file=sys.stderr)
    sys.exit(1)

rows = []
broken = 0
for item, entry in manifest["evidence"].items():
    # What the entry cites, and whether a cited file must be a JSON object.
    # Every entry but item 6's `not_applicable` form names one `file`, an
    # evidence document `klt signoff` parses as JSON. The `not_applicable`
    # form names a `spec` and a `statement`, and the spec may be the ratified
    # target spec read as a markdown table -- so for those two, a document
    # that is not an attestation envelope need only exist; `klt signoff`
    # grades their content and hashes.
    if isinstance(entry, dict) and "not_applicable" in entry:
        json_object_required = False
        form = entry["not_applicable"]
        cited = []
        for label in ("spec", "statement"):
            ref = form.get(label) if isinstance(form, dict) else None
            named = ref.get("file") if isinstance(ref, dict) else None
            if isinstance(named, str) and named:
                cited.append(named)
            else:
                print(f"error: {MANIFEST} evidence item {item} cites no "
                      f"{label} file", file=sys.stderr)
                broken += 1
    else:
        json_object_required = True
        named = entry.get("file") if isinstance(entry, dict) else None
        cited = [named] if isinstance(named, str) and named else []
        if not cited:
            print(f"error: {MANIFEST} evidence item {item} names no file",
                  file=sys.stderr)
            broken += 1
    for path in dict.fromkeys(cited):
        evidence = load(path)
        if not isinstance(evidence, dict):
            if json_object_required or not readable(path):
                state = ("is not a readable JSON object" if json_object_required
                         else "cannot be read")
                print(f"error: {MANIFEST} cites {path} for item {item}, which "
                      f"is missing or {state}", file=sys.stderr)
                broken += 1
            continue
        attestation = evidence.get("attestation")
        if not isinstance(attestation, dict) or attestation.get("producer") != PRODUCER:
            continue
        t1_item = evidence.get("t1_item")
        inventory = evidence.get("source")
        if not isinstance(t1_item, int) or not isinstance(inventory, str):
            print(f"error: {path} is a `{PRODUCER}` envelope but does not name both "
                  "its t1_item and its source inventory, so it cannot be re-checked",
                  file=sys.stderr)
            broken += 1
            continue
        rows.append((t1_item, inventory, path))

if broken:
    sys.exit(1)
if not rows:
    print(f"error: {MANIFEST} cites no `{PRODUCER}` envelope, so the re-check "
          "would report success without checking one", file=sys.stderr)
    sys.exit(1)
for t1_item, inventory, envelope in sorted(rows):
    print(f"{t1_item}\t{inventory}\t{envelope}")
ENV
}

# check_record_archives <repo-root> <manifest> <klt command...>: the klt sim
# reports are append-only evidence, and this gate used to check each one
# against the live checkout and exit before grading on any electrical netlist
# change -- so a design change could not land before the sweep that replaces
# its timing had run (issue #349: the three resized cells of #219 waited on
# #221). A report now carries its own inputs:
# verification/functional/records/archive/index.json pins the report's own
# bytes by sha256 and names a snapshot directory holding the report's complete
# environment.netlist_closure -- top deck and every cell netlist -- at the
# recorded path, each file bound to the report by the sha256 the report itself
# records for it. The identity and its normalization stay klt's; no copy of
# them lives here.
#
# Two observations per report, each on its own output line:
#
#  - Archive integrity, which fails the gate (exit 1, naming the file). The
#    report's bytes must hash to the index's `sha256` -- a report edited
#    without moving its recorded identity (a retuned delay, a flipped verdict)
#    is a report that was never simulated -- and `klt sim --check <report>
#    --root <snapshot>` at the pin must read `intact`: exactly the recorded
#    bytes, where the live tree need only read `intact` or `cosmetic`.
#
#  - Current applicability, which does not fail the gate by itself: the same
#    check against the live checkout. `intact` and `cosmetic` are electrically
#    current. Anything else is stale; for a report the manifest cites, the
#    stale inputs are then named one `--netlist-at` check each, because the
#    report's raw-byte closure rows show all 40 cells as soon as a
#    comment-only regeneration has passed. A stale citation is a warning
#    here -- an item it leaves `unmet` stays `unmet`, and the design change
#    may land -- and a failure after grading, where check_met_evidence_current
#    refuses a `met` that rests on it.
#
# Which reports: every verification/functional/records/*.report.json, by rule
# (never a hand-kept list), plus every *.report.json the manifest cites from
# elsewhere. A report with no index entry fails, so a newly appended report
# cannot bypass the gate by arriving without its inputs; an index entry whose
# report or snapshot is gone fails too; and a glob that selects zero records
# is a failure, not a pass.
#
# The klt command is an argument so the self-test can stand in for it.
check_record_archives() {
  local root="$1" manifest="$2"
  shift 2
  python3 -I - "$root" "$manifest" "$@" <<'PY'
import glob
import hashlib
import json
import os
import re
import subprocess
import sys

ROOT, MANIFEST, KLT = os.path.abspath(sys.argv[1]), sys.argv[2], sys.argv[3:]
RECORDS = "verification/functional/records"
ARCHIVE = f"{RECORDS}/archive"
INDEX = f"{ARCHIVE}/index.json"
CURRENT = ("intact", "cosmetic")
REPORT = re.compile(r".+\.report\.json")
CLOSURE_ROW = re.compile(r"environment\.netlist_closure\[(\d+)\]\.sha256")
errors = 0


def fail(message):
    global errors
    errors += 1
    print(f"error: {message}", file=sys.stderr)


def warn(message):
    print(f"warning: {message}", file=sys.stderr)


def load(path):
    """The parsed JSON at path, or None if it is missing or is not JSON --
    reported as a failure by the caller, never raised, so a broken file names
    itself instead of printing a traceback."""
    try:
        with open(path, "rb") as handle:
            return json.loads(handle.read().decode("utf-8"))
    except (OSError, UnicodeDecodeError, ValueError):
        return None


def klt_check(report, root, *extra):
    """(diagnosis, payload) from `klt sim --check` on one report: the
    diagnosis string, or None when klt gave none, and the payload, which
    carries klt's message and per-file rows for the error text."""
    run = subprocess.run(
        [*KLT, "sim", "--check", report, "--root", root, *extra, "--format", "json"],
        cwd=ROOT, capture_output=True, text=True)
    try:
        payload = json.loads(run.stdout)
    except ValueError:
        payload = None
    if not isinstance(payload, dict):
        return None, {}
    diagnosis = payload.get("diagnosis")
    return (diagnosis if isinstance(diagnosis, str) else None), payload


def complaint(payload):
    """klt's own message for an error text, or '' when it gave none."""
    message = payload.get("message")
    return f": {message}" if isinstance(message, str) and message else ""


def closure_of(report):
    """The report's recorded closure -- [{path, scope, sha256}] -- or [] when
    it cannot be read."""
    report = load(os.path.join(ROOT, report))
    environment = report.get("environment") if isinstance(report, dict) else None
    closure = environment.get("netlist_closure") if isinstance(environment, dict) else None
    return closure if isinstance(closure, list) else []


manifest = load(os.path.join(ROOT, MANIFEST))
evidence = manifest.get("evidence") if isinstance(manifest, dict) else None
if not isinstance(evidence, dict):
    fail(f"cannot read an evidence map from {MANIFEST}")
    evidence = {}

# What the manifest cites: report path -> the items citing it.
cited = {}
for item, entry in evidence.items():
    path = entry.get("file") if isinstance(entry, dict) else None
    if isinstance(path, str) and REPORT.fullmatch(path):
        cited.setdefault(path, []).append(item)

found = sorted(os.path.relpath(path, ROOT)
               for path in glob.glob(os.path.join(ROOT, RECORDS, "*.report.json")))
if not found:
    fail(f"{RECORDS}/*.report.json selected no record, so the gate would "
         "report success without checking one")
required = sorted(set(found) | set(cited))

index = load(os.path.join(ROOT, INDEX))
entries = index.get("reports") if isinstance(index, dict) else None
if not isinstance(entries, list):
    fail(f"cannot read a reports list from {INDEX}")
    entries = []
by_report = {}
for entry in entries:
    well_formed = (isinstance(entry, dict)
                   and isinstance(entry.get("report"), str)
                   and isinstance(entry.get("snapshot"), str) and entry["snapshot"]
                   and isinstance(entry.get("sha256"), str)
                   and re.fullmatch(r"[0-9a-f]{64}", entry["sha256"]))
    if not well_formed:
        fail(f"{INDEX} has a malformed report entry: {json.dumps(entry)[:160]}")
        continue
    by_report.setdefault(entry["report"], []).append(entry)
for path, listed in sorted(by_report.items()):
    if len(listed) > 1:
        fail(f"{INDEX} lists {path} {len(listed)} times")
    if not os.path.isfile(os.path.join(ROOT, path)):
        fail(f"{INDEX} lists {path}, which does not exist")

# Archive integrity: the report bytes against the index, the snapshot against
# the report. Only a report that passes both is compared with the live tree.
snapshots = {}
for path in required:
    listed = by_report.get(path, [])
    if not listed:
        fail(f"{path} has no entry in {INDEX}: a functional report is committed "
             "together with its archived netlist closure and an index entry "
             "(manifests/README.md, \"Introduce fresh timing evidence\")")
        continue
    entry = listed[0]
    if not os.path.isfile(os.path.join(ROOT, path)):
        fail(f"{path}, cited by {MANIFEST}, does not exist")
        continue
    with open(os.path.join(ROOT, path), "rb") as handle:
        digest = hashlib.sha256(handle.read()).hexdigest()
    if digest != entry["sha256"]:
        fail(f"{path} is not the report {INDEX} archived: sha256 {digest}, "
             f"recorded {entry['sha256']}. Records are append-only evidence -- "
             "append a new report with its own entry, never edit one")
        continue
    snapshot = f"{ARCHIVE}/{entry['snapshot']}"
    if not os.path.isdir(os.path.join(ROOT, snapshot)):
        fail(f"{path}: snapshot directory {snapshot} does not exist")
        continue
    diagnosis, payload = klt_check(path, snapshot)
    closure = closure_of(path)
    if diagnosis == "intact":
        snapshots[path] = snapshot
        print(f"ok: {path}: archived netlist closure intact "
              f"({len(closure)} inputs in {snapshot})")
        continue
    named = 0
    for row in payload.get("checks", []):
        if not isinstance(row, dict) or row.get("match") is not False:
            continue  # a matching row, or the identity row, which follows from the file rows
        match = CLOSURE_ROW.fullmatch(str(row.get("field", "")))
        if not match:
            continue
        number = int(match.group(1))
        recorded = closure[number].get("path") if number < len(closure) and isinstance(closure[number], dict) else None
        name = recorded if isinstance(recorded, str) else f"closure[{number}]"
        if row.get("actual") is None:
            fail(f"{path}: archived input {name} is missing from {snapshot}")
        else:
            fail(f"{path}: archived input {name} is edited: the report records "
                 f"sha256 {row.get('expected')}, the archived file hashes to "
                 f"{row.get('actual')}")
        named += 1
    if not named:
        fail(f"{path}: klt sim --check on {snapshot} reads '{diagnosis}' "
             f"(expected intact){complaint(payload)}")

if errors:
    print("The archive holds the inputs each report says it simulated. Restore an "
          "edited or missing file with git, or point the index entry at the right "
          "snapshot; never rewrite a report or a snapshot to follow a netlist "
          "change -- the live tree moves on, the archive stays (manifests/README.md).",
          file=sys.stderr)
    sys.exit(1)

# Current applicability: the same report against the live checkout.
for path in required:
    snapshot = snapshots[path]
    diagnosis, payload = klt_check(path, ROOT)
    if diagnosis is None:
        fail(f"{path}: klt sim --check against the live tree gave no "
             f"diagnosis{complaint(payload)}")
        continue
    if diagnosis in CURRENT:
        print(f"ok: {path} is electrically current with the live netlists "
              f"(klt sim --check: {diagnosis})")
        continue
    items = cited.get(path, [])
    if not items:
        warn(f"{path} is stale for the live netlists (klt sim --check: "
             f"{diagnosis}); the manifest does not cite it, so no verdict "
             "rests on it")
        continue
    closure = closure_of(path)
    stale = []
    for number, recorded in enumerate(closure):
        live = recorded.get("path") if isinstance(recorded, dict) else None
        if not isinstance(live, str):
            stale.append(f"closure[{number}]")
            continue
        one, _ = klt_check(path, snapshot, "--netlist-at",
                           f"{number}={os.path.join(ROOT, live)}")
        if one not in CURRENT:
            stale.append(live)
    cited_for = f"item {items[0]}" if len(items) == 1 else f"items {', '.join(items)}"
    if stale:
        warn(f"{path}, cited for {cited_for}, is stale: {len(stale)} of its "
             f"{len(closure)} netlist inputs changed electrically since the run "
             f"({', '.join(stale)}). Its recorded results cannot establish "
             "timing for the current design of those cells: a new sweep report, "
             f"committed with its archived closure, has to supersede it before "
             f"{cited_for} can be met (manifests/README.md)")
    else:
        warn(f"{path}, cited for {cited_for}, is stale (klt sim --check: "
             f"{diagnosis}) though no single input accounts for it")

sys.exit(1 if errors else 0)
PY
}

# check_met_evidence_current <repo-root> <record> <klt command...>: the one
# way a stale report fails the gate. check_record_archives lets a stale
# citation through as a warning so a design change can land before the sweep
# that re-times it (issue #349); what must not land is a `met` resting on it.
# Once `klt signoff` has graded, every klt sim report a `met` item cites --
# under `citation`, `citations_graded` or `detail` -- is checked against the
# live checkout, and anything but `intact` or `cosmetic` exits 1 naming the
# item and the report. An item left `unmet` by a stale report is not this
# check's business: `unmet` claims nothing. `--regenerate` runs it too, so a
# record claiming `met` on stale evidence is never written.
#
# The klt command is an argument so the self-test can stand in for it.
check_met_evidence_current() {
  local root="$1" record="$2"
  shift 2
  python3 -I - "$root" "$record" "$@" <<'PY'
import json
import os
import re
import subprocess
import sys

ROOT, RECORD, KLT = os.path.abspath(sys.argv[1]), sys.argv[2], sys.argv[3:]
CURRENT = ("intact", "cosmetic")
REPORT = re.compile(r".+\.report\.json")


def cited(node):
    """Every report path under a `file` or `citation` key in node -- the keys
    klt signoff names an item's evidence by."""
    if isinstance(node, dict):
        for key, value in node.items():
            if key in ("file", "citation") and isinstance(value, str) and REPORT.fullmatch(value):
                yield value
            else:
                yield from cited(value)
    elif isinstance(node, list):
        for value in node:
            yield from cited(value)


try:
    with open(os.path.join(ROOT, RECORD), "rb") as handle:
        record = json.loads(handle.read().decode("utf-8"))
except (OSError, UnicodeDecodeError, ValueError):
    record = None
items = record.get("items") if isinstance(record, dict) else None
if not isinstance(items, list):
    print(f"error: cannot read an items list from {RECORD}", file=sys.stderr)
    sys.exit(1)

stale = 0
checked = ""
for item in items:
    if not isinstance(item, dict) or item.get("status") != "met":
        continue
    for path in sorted(set(cited(item))):
        run = subprocess.run(
            [*KLT, "sim", "--check", path, "--root", ROOT, "--format", "json"],
            cwd=ROOT, capture_output=True, text=True)
        try:
            payload = json.loads(run.stdout)
        except ValueError:
            payload = None
        diagnosis = payload.get("diagnosis") if isinstance(payload, dict) else None
        if diagnosis in CURRENT:
            checked += f", item {item['id']}: {path}" if checked else f" (item {item['id']}: {path})"
            continue
        print(f"error: item {item['id']} grades met on {path}, which is not "
              f"electrically current with the live netlists (klt sim --check: "
              f"{diagnosis or 'no diagnosis'})", file=sys.stderr)
        stale += 1

if stale:
    print("A met verdict may rest only on a report that is electrically current "
          "with the live netlists: append a new report from the current design, "
          "commit it with its archived closure, cite it and regenerate "
          "(manifests/README.md).", file=sys.stderr)
    sys.exit(1)
if checked:
    print(f"ok: every met verdict citing a klt sim report is electrically current{checked}")
else:
    print("ok: no met verdict cites a klt sim report")
PY
}

# recheck_attestation <item> <inventory> <envelope> <klt command...>: re-check
# one attestation envelope and sort a failure by its remedy. Exit 0 when the
# envelope reproduces and still passes; 2 when it does not because its cold
# start could not download a pinned input; 1 for any other failure, evidence
# drift included.
#
# klt reports both alike as `status: drifted` (issue #341): a cold start that
# exits non-zero moves its own check's `exit_status` and `passed`, and the
# counts. The cause is in what else klt prints -- the failing check's output,
# which ends in scripts/setup-env.sh's own `download failed:` line. That is a
# network event no envelope can absorb: klt writes nothing from a failing
# attest, so re-attesting cannot fix it. The report still goes to the log as
# before; only a copy is read, for that one line, so an output klt rewords can
# fall back to 1 (re-attest, what this said before issue #341), never to a pass.
#
# The klt command is an argument so the self-test can stand in for it.
recheck_attestation() {
  local item="$1" inventory="$2" envelope="$3" capture verdict
  shift 3
  capture="$(mktemp)"
  "$@" signoff --attest "$item" --inventory "$inventory" --check "$envelope" \
    | tee "$capture"
  verdict=$?
  if [ "$verdict" -ne 0 ]; then
    verdict=1
    if grep -qF "setup-env: error: download failed: " "$capture"; then verdict=2; fi
  fi
  rm -f "$capture"
  return "$verdict"
}

# attest_failure_remedy <items to re-attest> <items to re-run>: the last word
# of a failed run, one message per remedy, then exit 1. Re-attesting and
# committing the envelope is the remedy for evidence drift, and this script
# used to say so for every failure -- a cold start that could not download
# included, where following it does nothing (issue #341). Each argument is
# empty or a comma-joined list of `item-N` names, as recheck_attestation sorts
# them.
attest_failure_remedy() {
  local reattest="$1" rerun="$2"
  if [ -n "$reattest" ]; then
    echo "error: an attestation re-check failed ($reattest): re-attest and commit the envelope" >&2
    echo "(see manifests/README.md), then regenerate the signoff record." >&2
  fi
  if [ -n "$rerun" ]; then
    echo "error: an attestation re-check failed ($rerun): its cold start could not download a pinned" >&2
    echo "input (its 'download failed:' line is above). That is a network failure, not evidence" >&2
    echo "drift: re-attesting and committing the envelope is not the remedy. Re-run the job." >&2
  fi
  return 1
}

# Lets scripts/test_check_signoff.sh exercise check_attest_pins,
# attest_envelopes, check_record_archives, check_met_evidence_current and
# recheck_attestation (each with a stub klt) and attest_failure_remedy without
# uvx, the network or a klt install.
if [ "${CHECK_SIGNOFF_SOURCE_ONLY:-0}" = "1" ]; then return 0 2>/dev/null || exit 0; fi

regenerate=0
case "${1:-}" in
  "") ;;
  --regenerate) regenerate=1 ;;
  -h | --help)
    usage
    exit 0
    ;;
  *)
    echo "error: unknown argument: $1 (try --help)" >&2
    exit 2
    ;;
esac

cd "$(dirname "$0")/.." || exit 1

# Cheapest gate first: no network, no klt. A drifted pin copy invalidates the
# committed envelope, so there is no point re-checking it until this agrees.
check_attest_pins . || exit 1

RECORD="manifests/sg13cmos5l-stdcells.signoff.json"

# The pin of record. Never copy the version here: a second copy is what drifted
# (issue #112) when layout/toolchain.json moved from 0.8.0 to 0.9.1.
KLT_SPEC="$(python3 -I -c 'import json, sys; print(json.load(open(sys.argv[1]))["klt"]["install_spec"])' layout/toolchain.json)"
if [ -z "${KLT_SPEC:-}" ]; then
  echo "error: cannot read klt.install_spec from layout/toolchain.json" >&2
  exit 1
fi

# The klt invocation at the pin, as one array so the functions below take it
# whole. CHECK_SIGNOFF_KLT replaces the entire command for the self-test only
# (scripts/test_check_signoff.sh stands a stub in for klt); neither CI nor
# `npm run check:signoff` sets it.
if [ -n "${CHECK_SIGNOFF_KLT:-}" ]; then
  read -r -a KLT <<<"$CHECK_SIGNOFF_KLT"
else
  KLT=(uvx --from "$KLT_SPEC" klt)
fi

# The functional reports against their archived netlists, before `klt signoff`:
# a report must still be the report that was simulated, on the inputs it names,
# and --regenerate must not rewrite the record over one that is not.
check_record_archives . "$MANIFEST" "${KLT[@]}" || exit 1

fresh="$(mktemp)"
trap 'rm -f "$fresh"' EXIT

rc=0
"${KLT[@]}" signoff \
  --manifest "$MANIFEST" \
  --format json > "$fresh" || rc=$?
# 0 = every T1 item met; 3 = grader ran clean, some item unmet. Both are valid.
if [ "$rc" -ne 0 ] && [ "$rc" -ne 3 ]; then
  echo "error: klt signoff exited $rc (expected 0 or 3): manifest is broken or klt failed" >&2
  exit 1
fi

# A `met` may not rest on a report the live netlists have left behind. Before
# the regenerate branch, so such a record is never written either.
check_met_evidence_current . "$fresh" "${KLT[@]}" || exit 1

if [ "$regenerate" -eq 1 ]; then
  cp "$fresh" "$RECORD"
  echo "ok: regenerated $RECORD with $KLT_SPEC (commit it in the same PR)"
  exit 0
fi

if ! cmp -s "$fresh" "$RECORD"; then
  echo "error: fresh klt signoff output differs from $RECORD" >&2
  echo "Regenerate and commit it in the same PR: scripts/check_signoff.sh --regenerate" >&2
  diff <(python3 -m json.tool "$fresh") \
       <(python3 -m json.tool "$RECORD") >&2 || true
  exit 1
fi
echo "ok: committed signoff record matches a fresh $KLT_SPEC run"

# The attestation envelopes are the evidence the manifest cites for the items
# klt attests rather than simulates. CI used to re-check them with its own
# version literal; they run here instead, at the same pin. The list is derived
# from the manifest, so citing a new envelope adds its re-check.
envelopes="$(attest_envelopes . "$MANIFEST")" || exit 1

attest_rc=0
rechecked="" reattest="" rerun=""
while IFS=$'\t' read -r item inventory envelope; do
  echo "--- re-checking the item-$item attestation: $envelope"
  recheck_attestation "$item" "$inventory" "$envelope" "${KLT[@]}"
  case $? in
    0) ;;
    2) rerun="${rerun:+$rerun, }item-$item"; attest_rc=1 ;;
    *) reattest="${reattest:+$reattest, }item-$item"; attest_rc=1 ;;
  esac
  rechecked="${rechecked:+$rechecked, }item-$item"
done <<< "$envelopes"

if [ "$attest_rc" -ne 0 ]; then
  attest_failure_remedy "$reattest" "$rerun"
  exit 1
fi
echo "ok: every attestation envelope $MANIFEST cites ($rechecked) re-checks clean under $KLT_SPEC"
