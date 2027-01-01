#!/usr/bin/env python3
"""Fill controls: the curated deck on unfilled and filled rows of committed cells.

Usage: controls.py [--check]

Each case places `s5l_inv_1` and `s5l_nand2_1` from layout/gds, with and without
`s5l_fill_1` from this directory, on whole 420 nm sites of 3.36 um rows; even
rows are upright (N), odd rows flipped (FS), as OpenROAD places them, and a
mirrored cell is the left-right mirror of its row. The unfilled controls are
the gaps and VDD-side offsets that break the N-well; the treated versions fill
every empty site of each row that holds a logic cell, as flow/routed/fill.py
does after routing. `klt drc --deck sg13cmos5l` grades every stream. Reports
and streams are committed under controls/; `--check` needs no klt and verifies
them against the committed cells (KLayout, when installed, also regenerates
the streams byte for byte).
"""

import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
LAYOUT = HERE.parent
ROOT = LAYOUT.parent
sys.path.insert(0, str(LAYOUT))
from census_row import write_gds  # noqa: E402

try:
    from klayout import db
except ImportError:  # the offline check reads reports only
    db = None

import toolchain_pin  # noqa: E402

DECK = "sg13cmos5l"
TOP = "fill"
SITE, HEIGHT, ROW_SITES = 420, 3360, 20
INV, NAND, FILL = "s5l_inv_1", "s5l_nand2_1", "s5l_fill_1"
GDS = LAYOUT / "gds"
FILL_GDS = HERE / f"{FILL}.gds"
OUT = HERE / "controls"
BASELINE = LAYOUT / "drc-lvs/tap-column/drc/s5l_inv_1.json"
SPACING = {"nwell.space.1", "nwell.space.2"}
FAR = {"nwell.space.2"}
NECK = {"nwell.width.1"}


def case(name, rows, fill, rules):
    return {"name": name, "rows": rows, "fill": fill, "rules": sorted(rules)}


# (row index, [(site, cell, mirrored)]). An unfilled control and its treated
# version share a placement; the rule set is what the curated deck must report.
CASES = [
    case(f"same-row-gap-{n}-unfilled", [(0, [(0, INV, False), (4 + n, INV, False)])], False, SPACING if n == 1 else FAR)
    for n in range(1, 5)
] + [
    case(f"same-row-gap-{n}-filled", [(0, [(0, INV, False), (4 + n, INV, False)])], True, set()) for n in range(1, 5)
] + [
    case("vdd-corner-unfilled", [(0, [(0, INV, False)]), (1, [(4, INV, False)])], False, NECK),
    case("vdd-overlap-one-site-unfilled", [(0, [(0, INV, False)]), (1, [(3, INV, False)])], False, NECK),
    case("vdd-corner-filled", [(0, [(0, INV, False)]), (1, [(4, INV, False)])], True, set()),
    case("vdd-overlap-one-site-filled", [(0, [(0, INV, False)]), (1, [(3, INV, False)])], True, set()),
    case("row-ends-filled", [(0, [(0, INV, False), (10, NAND, False)])], True, set()),
    case("row-end-fillers-filled", [(0, [(4, INV, False), (10, NAND, True)])], True, set()),
    case("vss-seam-filled", [(0, [(0, INV, False)]), (1, [(0, NAND, False)]), (2, [(2, INV, True)])], True, set()),
    case("mirrors-filled", [(0, [(0, INV, True), (7, NAND, False)]), (1, [(0, NAND, True), (10, INV, False)]),
                            (2, [(0, INV, False), (6, INV, True)])], True, set()),
]


def widths():
    """Cell widths in sites, from the Metal1 rail span of each committed stream."""
    from census_row import LAYERS
    out = {}
    for path in (GDS / f"{INV}.gds", GDS / f"{NAND}.gds", FILL_GDS):
        layout = db.Layout()
        layout.read(str(path))
        rails = layout.top_cell().bbox_per_layer(layout.layer(*LAYERS["metal1"]))
        sites, rest = divmod(rails.width(), SITE)
        if layout.dbu != 0.001 or rails.left or rest:
            raise ValueError(f"{path.name}: rails off the site grid")
        out[path.stem] = sites
    return out


def write(spec, widths, path):
    """One stream per case: the cells on their sites, then the fill of every empty site."""
    layout = db.Layout()
    top = layout.create_cell(TOP)
    for name in widths:
        layout.read(str(FILL_GDS if name == FILL else GDS / f"{name}.gds"))
    for i, placements in spec["rows"]:
        held = {x + k for x, cell, _ in placements for k in range(widths[cell])}
        placed = list(placements)
        if spec["fill"]:
            placed += [(x, FILL, False) for x in sorted(set(range(ROW_SITES)) - held)]
        for x, cell, mirror in placed:
            trans = db.Trans((x + widths[cell]) * SITE if mirror else x * SITE, (i + i % 2) * HEIGHT)
            if mirror:
                trans *= db.Trans.M90
            if i % 2:
                trans *= db.Trans.M0
            top.insert(db.CellInstArray(layout.cell(cell).cell_index(), trans))
    write_gds(layout, path)


def drc(path):
    """Exit 3 is evidence only if it accompanies the corresponding verdict."""
    proc = subprocess.run(["klt", "drc", "--deck", DECK, "--top", TOP, "--max-violations", "0", "--format", "json",
                           str(path)], cwd=ROOT, check=False, stdout=subprocess.PIPE)
    if proc.returncode not in (0, 3):
        proc.check_returncode()
    report = json.loads(proc.stdout)
    if report["status"] != {0: "clean", 3: "violations"}[proc.returncode]:
        raise RuntimeError(f"{path}: {report['status']} with exit {proc.returncode}")
    return proc.stdout


def grade(report, rules):
    """The verdict a case must have: exactly its rule set, and nothing when filled."""
    counts = report["rule_counts"]
    if report["violation_count"] != sum(counts.values()) or set(counts) != rules or \
            report["status"] != ("violations" if rules else "clean"):
        raise RuntimeError(f"{report['top']}: expected {sorted(rules)}, got {counts}")
    return {"status": report["status"], "violations": report["violation_count"], "by_rule": counts}


def build(out):
    toolchain_pin.check("via run.sh or `uv run --with klayout-tools==<pin>`")
    if out.exists():
        raise SystemExit(f"{out} exists; controls are never overwritten")
    sizes = widths()
    out.mkdir(parents=True)
    inputs = {p.stem: hashlib.sha256(p.read_bytes()).hexdigest()
              for p in (GDS / f"{INV}.gds", GDS / f"{NAND}.gds", FILL_GDS)}
    cases, tool, coverage = {}, None, None
    for spec in CASES:
        folder = out / spec["name"]
        folder.mkdir()
        stream = folder / "block.gds"
        write(spec, sizes, stream)
        (folder / "drc.json").write_bytes(drc(stream.relative_to(ROOT)))
        report = json.loads((folder / "drc.json").read_bytes())
        provenance = report["provenance"]
        if provenance.pop("input")["content_hash"] != "sha256:" + hashlib.sha256(stream.read_bytes()).hexdigest():
            raise RuntimeError(f"{spec['name']}: report ran on a different stream")
        if tool is None:
            tool, coverage = provenance, report["coverage"]
        elif provenance != tool or report["coverage"] != coverage:
            raise RuntimeError("inconsistent tool or rule coverage")
        cases[spec["name"]] = {"fill": spec["fill"], "rows": len(spec["rows"]),
                               "stream_sha256": hashlib.sha256(stream.read_bytes()).hexdigest(),
                               **grade(report, set(spec["rules"]))}
        print(f"{spec['name']}: {report['status']} {report['rule_counts']}", flush=True)
    summary = {"deck": DECK, "site_nm": SITE, "row_height_nm": HEIGHT, "row_sites": ROW_SITES,
               "widths_sites": sizes, "inputs_sha256": inputs, "provenance": tool, "coverage": coverage,
               "cases": cases}
    (out / "controls.json").write_text(json.dumps(summary, indent=2) + "\n")


def check(out):
    problems = []
    summary = json.loads((out / "controls.json").read_text())
    inputs = {p.stem: hashlib.sha256(p.read_bytes()).hexdigest()
              for p in (GDS / f"{INV}.gds", GDS / f"{NAND}.gds", FILL_GDS)}
    if summary["inputs_sha256"] != inputs:
        problems.append("cell or filler streams differ from the ones the controls ran on")
    baseline = json.loads(BASELINE.read_text())
    if summary["coverage"] != baseline["coverage"] or \
            summary["provenance"] != {k: v for k, v in baseline["provenance"].items() if k != "input"}:
        problems.append("tool or rule coverage differs from the census")
    if [c["name"] for c in CASES] != list(summary["cases"]):
        problems.append("case list differs")
    for spec in CASES:
        folder = out / spec["name"]
        report = json.loads((folder / "drc.json").read_text())
        stream = folder / "block.gds"
        saved = summary["cases"][spec["name"]]
        try:
            if report["provenance"]["input"]["content_hash"] != "sha256:" + hashlib.sha256(stream.read_bytes()).hexdigest():
                problems.append(f"{spec['name']}: report ran on a different stream")
            if saved["stream_sha256"] != hashlib.sha256(stream.read_bytes()).hexdigest():
                problems.append(f"{spec['name']}: stream digest differs")
            if report["provenance"]["deck"]["name"] != DECK:
                problems.append(f"{spec['name']}: deck differs")
            if grade(report, set(spec["rules"])) != {k: saved[k] for k in ("status", "violations", "by_rule")}:
                problems.append(f"{spec['name']}: saved verdict differs from the report")
            if (saved["fill"] != spec["fill"]) or saved["rows"] != len(spec["rows"]):
                problems.append(f"{spec['name']}: saved placement differs")
            if db:
                with tempfile.TemporaryDirectory() as tmp:
                    path = Path(tmp) / "block.gds"
                    write(spec, summary["widths_sites"], path)
                    if path.read_bytes() != stream.read_bytes():
                        problems.append(f"{spec['name']}: stream differs from its placement")
        except (RuntimeError, KeyError, TypeError) as error:
            problems.append(f"{spec['name']}: {error}")
    return problems


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args(argv)
    if args.check:
        problems = check(args.out)
        for problem in problems:
            print(f"check: {problem}", file=sys.stderr)
        print("check: FAIL" if problems else f"check: OK ({len(CASES)} controls)")
        return 1 if problems else 0
    build(args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
