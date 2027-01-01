#!/usr/bin/env python3
"""Draw the one-site filler cell and its LEF macro (decision record 0015).

Usage: gen_fill.py [--check]

The pinned upstream generator has no filler cell, so this repository draws
`s5l_fill_1` itself: one `S5LCore` site carrying the two Metal1 rails and an
N-well strip, and nothing else. The strip takes its overhang and its lower
edge from the committed `s5l_inv_1` stream (135 nm past the left edge, 40 nm past the right one, as in every logic
cell), so a filler merges with the well of every logic cell it abuts and ends,
like them, on the VDD centreline. It has no
body tie: the library's 300 nm tie column repeated on every 420 nm site would
put adjacent ties 120 nm apart against the 210 nm `activ.space.1` minimum. Every
well island therefore takes its ties from the logic cells it joins, and the
fill step leaves a row that holds no logic cell empty.

The layer numbers, row height, site and rail width come from
layout/sg13cmos5l-cells.config.json. Output is byte-deterministic; `--check`
regenerates in memory and exits 1 on any difference against the committed
stream and macro.
"""

import argparse
import json
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
LAYOUT = HERE.parent
sys.path.insert(0, str(LAYOUT))
from census_row import write_gds  # noqa: E402

from klayout import db  # noqa: E402

CONFIG = json.loads((LAYOUT / "sg13cmos5l-cells.config.json").read_text())
LAYERS = CONFIG["layout"]["layers"]
SITE = CONFIG["layout"]["gate_pitch_nm"]
HEIGHT = CONFIG["layout"]["row_height_nm"]
RAIL = CONFIG["layout"]["rules"]["rail_width_nm"]
VDD = CONFIG["process"]["vdd_net"]
VSS = CONFIG["process"]["vss_net"]
NAME = "s5l_fill_1"
SITE_NAME = "S5LCore"


def um(nm):
    return f"{nm / 1000:.3f}"


def well_edges():
    """The N-well overhangs past both cell edges and its lower edge, from `s5l_inv_1`."""
    source = db.Layout()
    source.read(str(LAYOUT / "gds" / "s5l_inv_1.gds"))
    well = source.top_cell().bbox_per_layer(source.layer(*LAYERS["nwell"]))
    rails = source.top_cell().bbox_per_layer(source.layer(*LAYERS["metal1"]))
    if source.dbu != 0.001 or rails.left or rails.width() != SITE * 4 or well.top != HEIGHT:
        raise ValueError("s5l_inv_1: unexpected well or rail geometry")
    return -well.left, well.right - rails.right, well.bottom


def views():
    left, right, bottom = well_edges()
    layout = db.Layout()
    layout.dbu = 0.001
    cell = layout.create_cell(NAME)
    well, metal, label = (layout.layer(*LAYERS[name]) for name in ("nwell", "metal1", "metal1_label"))
    cell.shapes(well).insert(db.Box(-left, bottom, SITE + right, HEIGHT))
    half = RAIL // 2
    cell.shapes(metal).insert(db.Box(0, -half, SITE, half))
    cell.shapes(metal).insert(db.Box(0, HEIGHT - half, SITE, HEIGHT + half))
    for name, y in ((VSS, 0), (VDD, HEIGHT)):
        cell.shapes(label).insert(db.Text(name, db.Trans(SITE // 2, y), 0, -1))
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / f"{NAME}.gds"
        write_gds(layout, path)
        stream = path.read_bytes()
    lef = "\n".join([
        f"MACRO {NAME}",
        "  CLASS CORE SPACER ;",
        "  ORIGIN 0 0 ;",
        f"  SIZE {um(SITE)} BY {um(HEIGHT)} ;",
        "  SYMMETRY X Y ;",
        f"  SITE {SITE_NAME} ;",
        f"  PIN {VSS}",
        "    DIRECTION INOUT ;",
        "    USE GROUND ;",
        "    SHAPE ABUTMENT ;",
        "    PORT",
        "      LAYER Metal1 ;",
        f"        RECT {um(0)} {um(-half)} {um(SITE)} {um(half)} ;",
        "    END",
        f"  END {VSS}",
        f"  PIN {VDD}",
        "    DIRECTION INOUT ;",
        "    USE POWER ;",
        "    SHAPE ABUTMENT ;",
        "    PORT",
        "      LAYER Metal1 ;",
        f"        RECT {um(0)} {um(HEIGHT - half)} {um(SITE)} {um(HEIGHT + half)} ;",
        "    END",
        f"  END {VDD}",
        f"END {NAME}",
        "",
    ]).encode()
    return {f"{NAME}.gds": stream, f"{NAME}.lef": lef}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--check", action="store_true", help="fail if the committed views differ from regenerated ones")
    parser.add_argument("--out", default=str(HERE))
    args = parser.parse_args(argv)
    out = Path(args.out)
    files = views()
    if not args.check:
        for name, data in files.items():
            (out / name).write_bytes(data)
            print(f"wrote {out / name}")
        return 0
    stale = [name for name, data in files.items() if not (out / name).is_file() or (out / name).read_bytes() != data]
    for name in stale:
        print(f"missing or stale: {out / name}", file=sys.stderr)
    if not stale:
        print(f"fill views fresh: {', '.join(files)}")
    return 1 if stale else 0


if __name__ == "__main__":
    sys.exit(main())
