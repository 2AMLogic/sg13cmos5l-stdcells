#!/usr/bin/env python3
"""Archive a klt sim report's netlist closure beside it (issue #349).

Usage: python3 -I scripts/archive_sim_report.py REPORT [--snapshot NAME]

Copies every `environment.netlist_closure` entry of REPORT from the working
tree into verification/functional/records/archive/<snapshot>/<recorded path>
and adds REPORT to archive/index.json with the report's own sha256 -- the two
things scripts/check_signoff.sh then verifies before grading. Run it in the
same change that appends the report; a report committed without it fails the
gate by name.

The snapshot is named after HEAD, the commit the closure was copied from, and
that name is only allowed when every closure file is committed as it stands;
--snapshot NAME names it otherwise. A name the archive already holds is reused
only when every file it holds for the report hashes to what the report
records. Refused, writing nothing: a live file that does not hash to the
recorded sha256 (the tree is not the one that was simulated -- commit or check
out first), a report that already has an entry (records are append-only;
re-pointing one is a reviewed hand edit), and an index or report that cannot
be read. Exit 0 archived, 1 refused, 2 usage.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RECORDS = "verification/functional/records"
ARCHIVE = f"{RECORDS}/archive"
INDEX = f"{ARCHIVE}/index.json"


def sha256(path):
    with open(path, "rb") as handle:
        return hashlib.sha256(handle.read()).hexdigest()


def refuse(message):
    print(f"error: {message}", file=sys.stderr)
    sys.exit(1)


def main(argv):
    named = len(argv) == 3 and argv[1] == "--snapshot"
    if not (len(argv) == 1 or named):
        print(__doc__.strip(), file=sys.stderr)
        return 2
    report = os.path.relpath(os.path.abspath(argv[0]), ROOT)
    if not re.fullmatch(r".+\.report\.json", report):
        refuse(f"{argv[0]} is not a *.report.json path inside the repository")
    if not os.path.isfile(os.path.join(ROOT, report)):
        refuse(f"{report} does not exist")
    with open(os.path.join(ROOT, report), "rb") as handle:
        raw = handle.read()
    try:
        closure = json.loads(raw.decode("utf-8"))["environment"]["netlist_closure"]
    except (UnicodeDecodeError, ValueError, KeyError, TypeError):
        refuse(f"{report} is not a klt sim report with an environment.netlist_closure")
    try:
        with open(os.path.join(ROOT, INDEX), "rb") as handle:
            index = json.loads(handle.read().decode("utf-8"))
        entries = index["reports"]
    except (OSError, UnicodeDecodeError, ValueError, KeyError, TypeError):
        refuse(f"cannot read {INDEX}")
    if any(isinstance(entry, dict) and entry.get("report") == report for entry in entries):
        refuse(f"{INDEX} already lists {report}: a report is archived once; to re-point it "
               "at another snapshot, edit the entry by hand and say why in the PR")
    if not named:
        head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True)
        if head.returncode != 0:
            refuse("cannot name the snapshot after HEAD (no git commit here); pass --snapshot NAME")
        dirty = subprocess.run(["git", "status", "--porcelain", "--", *(entry["path"] for entry in closure)],
                               cwd=ROOT, capture_output=True, text=True)
        if dirty.returncode != 0 or dirty.stdout.strip():
            refuse("a closure file is not committed as it stands: commit the tree the report "
                   "simulated, or name the snapshot with --snapshot NAME")
        snapshot = head.stdout.strip()
        source = f"The git blobs at commit {snapshot}, copied from the working tree by scripts/archive_sim_report.py."
    else:
        snapshot = argv[2]
        source = "Copied from the working tree by scripts/archive_sim_report.py; the name was given by hand."
    if not re.fullmatch(r"[0-9A-Za-z][0-9A-Za-z._-]*", snapshot):
        refuse(f"snapshot name {snapshot!r} is not a plain directory name")
    if any(not isinstance(entry, dict) or not isinstance(entry.get("path"), str)
           or not isinstance(entry.get("sha256"), str) for entry in closure):
        refuse(f"{report} has a closure entry without a path and a sha256")
    for entry in closure:
        live = os.path.join(ROOT, entry["path"])
        if not os.path.isfile(live) or sha256(live) != entry["sha256"]:
            refuse(f"{entry['path']} in the working tree does not hash to the sha256 {report} "
                   f"records ({entry['sha256']}): the tree is not the one that was simulated")
    copies = []
    for entry in closure:
        target = os.path.join(ROOT, ARCHIVE, snapshot, entry["path"])
        if os.path.exists(target) and sha256(target) != entry["sha256"]:
            refuse(f"snapshot {snapshot} already holds different bytes for {entry['path']}: "
                   "choose another --snapshot NAME")
        copies.append((os.path.join(ROOT, entry["path"]), target))
    for live, target in copies:
        os.makedirs(os.path.dirname(target), exist_ok=True)
        shutil.copyfile(live, target)
    entries.append({"report": report, "sha256": hashlib.sha256(raw).hexdigest(), "snapshot": snapshot})
    index.setdefault("snapshots", {}).setdefault(snapshot, {"source": source})
    with open(os.path.join(ROOT, INDEX), "w", encoding="utf-8") as handle:
        json.dump(index, handle, indent=2)
        handle.write("\n")
    print(f"ok: archived {len(copies)} inputs of {report} in {ARCHIVE}/{snapshot} and listed it in {INDEX}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
