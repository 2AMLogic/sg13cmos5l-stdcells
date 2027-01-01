"""Row placement and GDS writing shared by the DRC/LVS and ERC censuses.

Each census chooses its own (cell, mirrored) sequence. Paths are relative to
the repo root, like the censuses' own.
"""

import json
from pathlib import Path

try:
    from klayout import db
except ImportError:  # the offline tests import the censuses without KLayout
    db = None

GDS = Path("layout/gds")
# Byte-identical to layout/gds at eb9ff9d, before the tap-column change.
OUTPUT_STAGE_GDS = Path("flow/routed/records/20261231-8d1ba95/inputs/layout/gds")
CONFIG = Path(__file__).resolve().with_name("sg13cmos5l-cells.config.json")
LAYERS = json.loads(CONFIG.read_text())["layout"]["layers"]


def write_gds(layout, path):
    # The reports hash the entire stream, including any GDS timestamps.
    options = db.SaveLayoutOptions()
    options.gds2_write_timestamps = False
    layout.write(str(path), options)


def write_row(placements, path):
    """Place (cell, mirrored) pairs left to right at y = 0, each after the last rail span.

    Return the top cell name and, per placed instance in order, its slot
    (cell, left, right) in row database units.
    """
    layout = db.Layout()
    row = layout.create_cell("row")
    cells = {}
    slots = []
    x = 0
    for name, mirrored in placements:
        if name not in cells:
            layout.read(str(GDS / f"{name}.gds"))
            cells[name] = layout.cell(name)
        # The rails span [0, W]. Well overhang makes the full bbox too wide.
        rails = cells[name].bbox_per_layer(layout.layer(*LAYERS["metal1"]))
        if mirrored:
            # A left-right mirror sends [left, right] to [x0 - right, x0 - left]:
            # the origin goes at the right edge of the new slot, not the left.
            trans = db.Trans(x + rails.right, 0) * db.Trans.M90
        else:
            trans = db.Trans(x, 0)
        placed = rails.transformed(trans)
        slot = (x, rails.bottom, x + rails.width(), rails.top)
        if (placed.left, placed.bottom, placed.right, placed.top) != slot:
            raise RuntimeError(f"{name} mirrored={mirrored}: rails {placed} outside slot {slot}")
        row.insert(db.CellInstArray(cells[name].cell_index(), trans))
        slots.append((name, x, x + rails.width()))
        x += rails.width()
    write_gds(layout, path)
    return row.name, slots
