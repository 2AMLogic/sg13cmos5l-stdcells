#!/usr/bin/env python3
"""Build the standard-cell LEF and check signal access on drawn Metal1."""

import argparse
import json
import sys
from pathlib import Path

from klayout import db

HERE = Path(__file__).resolve().parent
CONFIG = json.loads((HERE / "sg13cmos5l-cells.config.json").read_text())
LAYOUT = CONFIG["layout"]
GRID = LAYOUT["gate_pitch_nm"]
HEIGHT = LAYOUT["row_height_nm"]
RAIL = LAYOUT["rules"]["rail_width_nm"]
VDD = CONFIG["process"]["vdd_net"]
VSS = CONFIG["process"]["vss_net"]
SITE = "S5LCore"


def read_metal(path):
    """The pinned generator writes one flat cell per file, in nanometres."""
    layout = db.Layout()
    layout.read(str(path))
    if (
        layout.dbu != 0.001
        or layout.cells() != 1
        or layout.top_cell().name != path.stem
    ):
        raise ValueError("expected one matching cell with a 1 nm database unit")
    cell = layout.top_cell()
    layers = LAYOUT["layers"]
    metal = db.Region(cell.shapes(layout.layer(*layers["metal1"])))
    text = cell.shapes(layout.layer(*layers["metal1_label"]))
    labels = [(s.text_string, s.text_pos) for s in text.each() if s.is_text()]
    return list(metal.each_merged()), labels


def rectangles(polygon):
    """Horizontal cuts leave each full-width rail in one RECT."""
    if not polygon.is_rectilinear():
        raise ValueError("non-rectilinear Metal1")
    return [
        part.bbox() for part in polygon.decompose_trapezoids(db.Polygon.TD_htrapezoids)
    ]


def component(pin, polygons, labels):
    points = [point for name, point in labels if name == pin]
    if len(points) != 1:
        raise ValueError(f"expected one Metal1 label, found {len(points)}")
    matches = [i for i, poly in enumerate(polygons) if poly.inside(points[0])]
    if len(matches) != 1:
        raise ValueError("label must lie on exactly one Metal1 component")
    index = matches[0]
    for name, point in labels:
        if name != pin and polygons[index].inside(point):
            raise ValueError(f"Metal1 component also carries label {name}")
    return index


def access_point(boxes):
    # Round the lower left of each drawn rectangle up to the origin grid.
    for box in boxes:
        x = box.left + (-box.left % GRID)
        y = box.bottom + (-box.bottom % GRID)
        if x <= box.right and y <= box.top:
            return x, y
    raise ValueError(f"no {GRID} nm grid point on the Metal1 port")


def rail_span(boxes, pin, y):
    for box in boxes:
        if box.left == 0 and box.height() == RAIL and box.center().y == y:
            return box.right
    raise ValueError(f"missing {pin} rail centered at y={y} nm")


def um(nm):
    return f"{nm / 1000:.3f}"


def geometry(boxes, indent):
    lines = [f"{indent}LAYER Metal1 ;"]
    for box in sorted(boxes):
        coords = (box.left, box.bottom, box.right, box.top)
        lines.append(f"{indent}  RECT " + " ".join(map(um, coords)) + " ;")
    return lines


def macro(path, row):
    name = path.stem
    interface = {p: ("INPUT", "SIGNAL") for p in row["inputs"]}
    interface.update({p: ("OUTPUT", "SIGNAL") for p in row["outputs"]})
    interface[VDD] = ("INOUT", "POWER")
    interface[VSS] = ("INOUT", "GROUND")
    polygons, labels = read_metal(path)
    ports = {}
    used = set()
    for pin, (_, use) in interface.items():
        try:
            index = component(pin, polygons, labels)
            boxes = rectangles(polygons[index])
            if use == "SIGNAL":
                x, y = access_point(boxes)
                print(f"PASS {name}/{pin} ({x}, {y}) nm")
            ports[pin] = boxes
            used.add(index)
        except ValueError as error:
            print(f"FAIL {name}/{pin} {error}", file=sys.stderr)
    if len(ports) != len(interface):
        raise ValueError("invalid pins")

    width = rail_span(ports[VSS], VSS, 0)
    if width != rail_span(ports[VDD], VDD, HEIGHT) or width % GRID:
        raise ValueError("rail spans must match and cover whole sites")
    lines = [
        f"MACRO {name}",
        "  CLASS CORE ;",
        "  ORIGIN 0 0 ;",
        f"  SIZE {um(width)} BY {um(HEIGHT)} ;",
        "  SYMMETRY X Y ;",
        f"  SITE {SITE} ;",
    ]
    for pin, (direction, use) in interface.items():
        lines.append(f"  PIN {pin}")
        lines.append(f"    DIRECTION {direction} ;")
        lines.append(f"    USE {use} ;")
        if use in {"POWER", "GROUND"}:
            lines.append("    SHAPE ABUTMENT ;")
        lines.append("    PORT")
        lines.extend(geometry(ports[pin], "      "))
        lines.extend(["    END", f"  END {pin}"])
    obs = [b for i, p in enumerate(polygons) if i not in used for b in rectangles(p)]
    if obs:
        lines.extend(["  OBS", *geometry(obs, "    "), "  END"])
    lines.extend([f"END {name}", ""])
    return lines


def generate(gds):
    catalog = json.loads((HERE.parent / "design/cells.json").read_text())
    rows = {row["name"]: row for row in catalog["cells"]}
    paths = sorted(gds.glob("*.gds"))
    if not paths:
        raise ValueError(f"no GDS in {gds}")
    lines = [
        "# Generated by layout/gen_lef.py from layout/gds",
        "VERSION 5.7 ;",
        'BUSBITCHARS "[]" ;',
        'DIVIDERCHAR "/" ;',
        "",
        f"SITE {SITE}",
        "  CLASS CORE ;",
        "  SYMMETRY Y ;",
        f"  SIZE {um(GRID)} BY {um(HEIGHT)} ;",
        f"END {SITE}",
        "",
    ]
    failed = 0
    for path in paths:
        try:
            if path.stem not in rows:
                raise ValueError("missing from design/cells.json")
            lines.extend(macro(path, rows[path.stem]))
        except (RuntimeError, ValueError) as error:
            print(f"{path.name}: {error}", file=sys.stderr)
            failed += 1
    if failed:
        raise ValueError(f"{failed} invalid layout(s)")
    lines.append("END LIBRARY\n")
    return "\n".join(lines).encode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gds", type=Path, default=HERE / "gds")
    parser.add_argument(
        "--out", type=Path, default=HERE / "lef" / "sg13cmos5l-stdcells.lef"
    )
    parser.add_argument("--check", action="store_true", help="compare without writing")
    args = parser.parse_args()
    try:
        data = generate(args.gds)
        if args.check:
            if not args.out.is_file() or args.out.read_bytes() != data:
                print(f"missing or stale LEF: {args.out}", file=sys.stderr)
                return 1
            print(f"LEF fresh: {args.out}")
        else:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_bytes(data)
            print(f"wrote {args.out}")
    except (OSError, ValueError) as error:
        print(f"gen_lef: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
