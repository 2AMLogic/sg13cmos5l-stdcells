"""Sweep all overlapping placements across occupied VDD and VSS seams."""

import argparse
import hashlib
import json
import tempfile
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from itertools import pairwise, product
from pathlib import Path

from census import DECK, GDS, LAYERS, db, record, toolchain_pin, write_gds
from census_row import OUTPUT_STAGE_GDS

SITE, HEIGHT, RAIL = 420, 3360, 440
PHASES_PER_SHEET = 12


def expected(widths):
    """(upright, flipped, signed displacement) for one rail, in sites."""
    orientations = list(product(widths, (False, True)))
    return {(a, b, dx) for a in orientations for b in orientations
            for dx in range(1 - widths[b[0]], widths[a[0]])}


def row(widths, phase):
    """One period of both orientations of each cell, with full cells past both ends."""
    period = 2 * sum(widths.values())
    margin = max(widths.values()) + 1
    slots = []
    x = phase
    for name, mirror in product(widths, (False, True)):
        left = x % period
        for start in (left - period, left, left + period):
            if start + widths[name] > -margin and start < period + margin:
                slots.append((start, name, mirror))
        x += widths[name]
    return sorted(slots)


def overlaps(widths, upright, flipped):
    period = 2 * sum(widths.values())
    for x, a, am in upright:
        if 0 <= x < period:
            for y, b, bm in flipped:
                if x < y + widths[b] and y < x + widths[a]:
                    yield (a, am), (b, bm), y - x


def readback(path, widths, count):
    """Count what was written, including the actual orientation and rail span."""
    layout = db.Layout()
    layout.read(str(path))
    metal = layout.layer(*LAYERS["metal1"])
    rows = defaultdict(list)
    for inst in layout.top_cell().each_inst():
        box = inst.cell.bbox_per_layer(metal).transformed(inst.trans)
        i, dy = divmod(box.bottom + RAIL // 2, HEIGHT)
        x, dx = divmod(box.left, SITE)
        if dx or dy or box.width() != SITE * widths[inst.cell.name] or box.height() != HEIGHT + RAIL:
            raise ValueError(f"off-grid rails {box}")
        normal, mirrored = (db.Trans.M0, db.Trans.R180) if i % 2 else (db.Trans.R0, db.Trans.M90)
        if inst.trans.rot not in (normal.rot, mirrored.rot):
            raise ValueError(f"wrong orientation on row {i}: {inst.trans}")
        rows[i].append((x, inst.cell.name, inst.trans.rot == mirrored.rot))
    if sorted(rows) != list(range(2 * count + 1)):
        raise ValueError("missing or extra row")
    period, margin = 2 * sum(widths.values()), max(widths.values())
    for slots in rows.values():
        slots.sort()
        last, name, _ = slots[-1]
        if slots[0][0] >= -margin or last + widths[name] <= period + margin:
            raise ValueError("incomplete boundary padding")
        for (x, name, _), (right, _, _) in pairwise(slots):
            if x + widths[name] != right:
                raise ValueError("gap or overlap within a row")
    # Odd rows share VDD with the row below and VSS with the one above.
    return {rail: {case for i in range(1, 2 * count, 2)
                   for case in overlaps(widths, rows[i + side], rows[i])}
            for rail, side in (("VDD", -1), ("VSS", 1))}


def write_sheet(source, widths, phases, path):
    """Sandwich each shifted, flipped row between two unshifted upright rows."""
    layout = db.Layout()
    top = layout.create_cell("flipped")
    for name in widths:
        layout.read(str(source / f"{name}.gds"))
    for i in range(2 * len(phases) + 1):
        phase = phases[i // 2] if i % 2 else 0
        for x, name, mirror in row(widths, phase):
            # A reflection moves the origin to the opposite edge of the slot.
            origin = x + widths[name] if mirror else x
            trans = db.Trans(origin * SITE, (i + i % 2) * HEIGHT)
            if mirror:
                trans *= db.Trans.M90
            if i % 2:
                trans *= db.Trans.M0
            top.insert(db.CellInstArray(layout.cell(name).cell_index(), trans))
    write_gds(layout, path)
    return top.name


def sheet(job):
    source, widths, phases = job
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / f"phase-{phases.start}.gds"
        top = write_sheet(source, widths, phases, path)
        cases = readback(path, widths, len(phases))
        report = record(path.with_suffix(".json"), "drc", "--deck", DECK, "--top", top,
                        "--max-violations", "0", path)
    return cases, report


def library(source):
    widths = {}
    inputs = {}
    for path in sorted(source.glob("*.gds")):
        layout = db.Layout()
        layout.read(str(path))
        rails = layout.top_cell().bbox_per_layer(layout.layer(*LAYERS["metal1"]))
        widths[path.stem], extra = divmod(rails.width(), SITE)
        if layout.dbu != 0.001 or rails.left or extra:
            raise ValueError(f"unexpected grid in {path}")
        inputs[path.stem] = hashlib.sha256(path.read_bytes()).hexdigest()
    directory = Path(__file__).resolve().parent
    names = (directory / "cells.txt").read_text().splitlines() + (directory / "added.txt").read_text().splitlines()
    if set(widths) != set(names):
        raise ValueError(f"incomplete library at {source}")
    return widths, inputs


def sweep(source, jobs):
    widths, inputs = library(source)
    period = 2 * sum(widths.values())
    phases = [range(i, min(i + PHASES_PER_SHEET, period)) for i in range(0, period, PHASES_PER_SHEET)]
    checked = {"VDD": set(), "VSS": set()}
    rules = Counter()
    sheets = []
    tool = coverage = None
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        results = pool.map(sheet, ((source, widths, p) for p in phases))
        for batch, (cases, report) in zip(phases, results):
            if report["violation_count"] != sum(report["rule_counts"].values()):
                raise ValueError("incomplete DRC rule counts")
            provenance = report["provenance"]
            digest = provenance.pop("input")["content_hash"]
            if not sheets:
                tool, coverage = provenance, report["coverage"]
            elif provenance != tool or report["coverage"] != coverage:
                raise ValueError("inconsistent tool or rule coverage")
            for rail, placements in cases.items():
                checked[rail].update(placements)
            rules.update(report["rule_counts"])
            sheets.append({"first_phase": batch.start, "phases": len(batch), "input": digest,
                           "rule_counts": report["rule_counts"]})
    target = expected(widths)
    for rail, placements in checked.items():
        if placements != target:
            raise ValueError(f"{rail}: {len(placements ^ target)} placements differ")
    return {"gds_sha256": inputs, "expected": 2 * len(target),
            "checked": {rail: len(pairs) for rail, pairs in checked.items()},
            "rule_counts": dict(rules), "provenance": tool, "coverage": coverage, "sheets": sheets}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--control", action="store_true", help="use the eb9ff9d streams")
    parser.add_argument("--jobs", type=int, default=1)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists():
        parser.error(f"output already exists: {args.out}")
    toolchain_pin.check("via uv")
    result = sweep(OUTPUT_STAGE_GDS if args.control else GDS, args.jobs)
    with args.out.open("x") as output:
        json.dump(result, output, indent=2)
        output.write("\n")
    if args.control:
        if not result["rule_counts"].get("activ.space.1"):
            raise SystemExit("control did not reproduce activ.space.1")
    elif result["rule_counts"]:
        raise SystemExit(f"DRC violations: {result['rule_counts']}")
