#!/usr/bin/env bash
# Regenerate the klt signoff output and fail if it differs from the committed
# record, then re-check every attestation envelope the manifest cites -- the
# list is derived from the manifest, never kept by hand here. Used by CI
# (.github/workflows/ci.yml) and `npm run check:signoff` — CI runs this script,
# so the two cover the same checks.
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

# check_netlist_identities <repo-root>: item 5's `klt sim` report cites the
# three-corner characterization run, and the manifest's citation pins only the
# top deck (`content_hash` = `netlist_sha256` = closure entry [0]); the 40 cell
# netlists are pinned by `environment.netlist_closure` alone, and the one gate
# that grades the citation (`klt signoff`) never sees them -- so a netlist that
# moved electrically left every recorded arc delay citing stale inputs with no
# signal (issue #170, the #133 shape again). Re-check the evidence the recorded
# numbers actually depend on: `environment.netlist_identity`, klt's sha256 over
# the normalized text of every closure file in recorded order.
#
# The normalization here is klayout-tools' `sim_staging._normalized_netlist_text`
# (the pin of record, layout/toolchain.json), reimplemented because this gate
# must run with no klt and no network. It drops `*` comment lines and blank
# lines, strips trailing `;`/`$` comments, folds `+` continuations, collapses
# whitespace, case-folds, and reduces an `.include`/`.inc` target to the
# directive name -- so a comment-only netlist regeneration (PR #168's kind)
# stays green while any electrical change goes red. The raw `netlist_closure`
# byte pins are left alone on purpose: they are byte-level provenance and may
# legitimately stop resolving after a comment-only regeneration (auditable at
# the old sha through git history); a hand-maintained exception list for that
# would be a gate that accumulates exceptions.
#
# This check is self-validating: it recomputes identities recorded by klt on an
# untouched tree, so if this copy of the normalization ever drifts from klt's,
# the committed records stop reproducing and it goes red immediately -- the
# place a klt pin bump that changes the normalization surfaces first.
#
# Records are discovered by rule, never a hand-kept list: every
# verification/functional/records/*.report.json carrying `netlist_identity`.
# A re-check that silently covers nothing is the bug this replaces, so a glob
# that selects zero records is a failure, not a pass.
check_netlist_identities() {
  python3 -I - "${1:-.}" <<'PY'
import glob
import hashlib
import json
import os
import re
import sys

ROOT = sys.argv[1]
RECORDS_GLOB = "verification/functional/records/*.report.json"

_INLINE_COMMENT_RE = re.compile(r"(?:^|\s)[;$].*$")
_INCLUDE_RE = re.compile(
    r"^(?P<prefix>\s*\.(?:include|inc)\s+)(?P<target>\S.*?)\s*$", re.IGNORECASE
)


def load(path):
    """The parsed JSON at ROOT/path, or None if it is missing or is not JSON --
    reported as a failure by the caller, never raised, so a broken record
    names itself instead of printing a traceback."""
    try:
        with open(f"{ROOT}/{path}", "rb") as handle:
            return json.loads(handle.read().decode("utf-8"))
    except (OSError, UnicodeDecodeError, ValueError):
        return None


def read_text(raw):
    """klt's `_read_text`: UTF-8 when it decodes, else a lossy latin-1 read."""
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("latin-1")


def fold_spice_continuations(lines):
    """klt's `_paths.fold_spice_continuations`: a `+` line folds onto its
    predecessor; an orphan `+` line is kept verbatim."""
    folded = []
    for line in lines:
        stripped = line.lstrip()
        if stripped.startswith("+") and folded:
            folded[-1] = f"{folded[-1]} {stripped[1:].strip()}"
        else:
            folded.append(line)
    return folded


def normalized(text):
    """klt's `_normalized_netlist_text`, reduced to what the identity hashes."""
    lines = []
    for raw in text.splitlines():
        line = _INLINE_COMMENT_RE.sub("", raw).strip()
        if not line or line.startswith("*"):
            continue
        lines.append(line)
    out = []
    for line in fold_spice_continuations(lines):
        match = _INCLUDE_RE.match(line)
        if match:
            line = match.group("prefix")
        out.append(" ".join(line.lower().split()))
    return "\n".join(out)


def identity(closure_paths):
    """klt's `netlist_identity` over a recorded closure: sha256 of each file's
    normalized text in closure order, a NUL between files. Returns
    `(identity, None)`, or `(None, why)` when the tree cannot produce one."""
    digest = hashlib.sha256()
    for rel in closure_paths:
        try:
            with open(f"{ROOT}/{rel}", "rb") as handle:
                text = read_text(handle.read())
        except OSError:
            return None, rel
        digest.update(normalized(text).encode("utf-8"))
        digest.update(b"\0")
    return f"sha256:{digest.hexdigest()}", None


def fail(record, message):
    print(f"error: {record}: {message}", file=sys.stderr)
    return 1


broken = 0
checked = []
for path in sorted(glob.glob(f"{ROOT}/{RECORDS_GLOB}")):
    record = os.path.relpath(path, ROOT)
    report = load(record)
    if not isinstance(report, dict) or not isinstance(report.get("environment"), dict):
        broken += fail(record, "is missing or has no readable environment map")
        continue
    env = report["environment"]
    error = env.get("netlist_identity_error")
    if error is not None:
        broken += fail(
            record,
            f"klt could not compute its netlist_identity ({error}), so there "
            "is nothing to re-check -- the record must not cite an identity",
        )
        continue
    recorded = env.get("netlist_identity")
    if not isinstance(recorded, str):
        continue
    closure = env.get("netlist_closure")
    if not isinstance(closure, list) or not closure:
        broken += fail(record, "records a netlist_identity but no netlist_closure")
        continue
    paths = []
    skipped = False
    for entry in closure:
        rel = entry.get("path") if isinstance(entry, dict) else None
        if not isinstance(rel, str) or entry.get("sha256") is None:
            broken += fail(
                record,
                f"has an unhashed closure entry ({entry!r}), which its "
                "netlist_identity could not have included",
            )
            skipped = True
            break
        paths.append(rel)
    if skipped:
        continue
    computed, missing = identity(paths)
    if computed is None:
        broken += fail(
            record, f"closure names {missing}, which is missing from the tree"
        )
        continue
    if computed != recorded:
        broken += fail(
            record,
            f"netlist_identity is {recorded}, but the tree's closure "
            f"recomputes to {computed} -- a netlist's electrical content "
            "moved after this record was written",
        )
        continue
    checked.append(record)

if broken:
    print(
        "The functional records must describe the netlists they simulated. "
        "Re-run the affected characterization (a klt sim corners campaign, "
        "never a hand-edit of the records -- they are append-only evidence), "
        "or revert the netlist change.",
        file=sys.stderr,
    )
    sys.exit(1)
if not checked:
    print(
        f"error: {RECORDS_GLOB} selected no record carrying "
        "environment.netlist_identity, so the re-check would report success "
        "without checking one",
        file=sys.stderr,
    )
    sys.exit(1)
print(
    f"ok: {len(checked)} functional records' netlist identities recompute "
    f"from the tree ({', '.join(os.path.basename(r) for r in checked)})"
)
PY
}

# Lets scripts/test_check_signoff.sh exercise check_attest_pins and
# attest_envelopes without uvx, the network or a klt install.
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

# Same tier: the item-5 records' netlist identities, recomputed from the tree.
# A netlist that moved electrically invalidates the cited evidence before any
# klt run could grade it, so there is no point re-grading until this agrees.
check_netlist_identities . || exit 1

RECORD="manifests/sg13cmos5l-stdcells.signoff.json"

# The pin of record. Never copy the version here: a second copy is what drifted
# (issue #112) when layout/toolchain.json moved from 0.8.0 to 0.9.1.
KLT_SPEC="$(python3 -I -c 'import json, sys; print(json.load(open(sys.argv[1]))["klt"]["install_spec"])' layout/toolchain.json)"
if [ -z "${KLT_SPEC:-}" ]; then
  echo "error: cannot read klt.install_spec from layout/toolchain.json" >&2
  exit 1
fi

fresh="$(mktemp)"
trap 'rm -f "$fresh"' EXIT

rc=0
uvx --from "$KLT_SPEC" klt signoff \
  --manifest "$MANIFEST" \
  --format json > "$fresh" || rc=$?
# 0 = every T1 item met; 3 = grader ran clean, some item unmet. Both are valid.
if [ "$rc" -ne 0 ] && [ "$rc" -ne 3 ]; then
  echo "error: klt signoff exited $rc (expected 0 or 3): manifest is broken or klt failed" >&2
  exit 1
fi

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
rechecked=""
while IFS=$'\t' read -r item inventory envelope; do
  echo "--- re-checking the item-$item attestation: $envelope"
  uvx --from "$KLT_SPEC" klt signoff --attest "$item" \
    --inventory "$inventory" \
    --check "$envelope" || attest_rc=1
  rechecked="${rechecked:+$rechecked, }item-$item"
done <<< "$envelopes"

if [ "$attest_rc" -ne 0 ]; then
  echo "error: an attestation re-check failed: re-attest and commit the envelope" >&2
  echo "(see manifests/README.md), then regenerate the signoff record." >&2
  exit 1
fi
echo "ok: every attestation envelope $MANIFEST cites ($rechecked) re-checks clean under $KLT_SPEC"
