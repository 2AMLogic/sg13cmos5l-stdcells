"""Run the curated deck on committed cells. Invoke via layout/drc-lvs/run.sh."""

import json
import subprocess
from pathlib import Path

from klayout import db

HERE = Path("layout/drc-lvs")
CONTROLS = HERE / "controls"
SCRATCH = HERE / ".cache"
GDS = Path("layout/gds")
SPICE = Path("design/netlists")
LAYERS = json.loads(Path("layout/sg13cmos5l-cells.config.json").read_text())["layout"]["layers"]
DECK = "sg13cmos5l"


def check_toolchain():
    pin = json.loads(Path("layout/toolchain.json").read_text())["klt"]
    version = subprocess.check_output(["klt", "--version"], text=True).strip()
    if version != f"klt {pin['version_reported']}":
        raise SystemExit(f"Found {version}, install {pin['install_spec']} via run.sh")
    for command in pin["klt_required_commands"]:
        if subprocess.run(["klt", command, "--help"], check=False, stdout=subprocess.DEVNULL).returncode:
            raise SystemExit(f"Missing klt {command}, install {pin['install_spec']} via run.sh")


def record(path, command, *args):
    """Exit 3 is evidence only if it accompanies the corresponding verdict."""
    proc = subprocess.run(["klt", command, *args, "--format", "json"], check=False, stdout=subprocess.PIPE)
    if proc.returncode not in (0, 3):
        proc.check_returncode()
    report = json.loads(proc.stdout)
    expected = {"drc": {0: "clean", 3: "violations"}, "lvs": {0: "match", 3: "mismatch"}}
    if report["status"] != expected[command][proc.returncode]:
        raise RuntimeError(f"{path}: {report['status']} with exit {proc.returncode}")
    path.write_bytes(proc.stdout)
    findings = report["rule_counts" if command == "drc" else "category_counts"]
    print(path, report["status"], findings, flush=True)


def drc(layout, top, output):
    record(output, "drc", "--deck", DECK, "--top", top, layout)


def lvs(name, reference, output, combine=True):
    request = {
        "schema": "klt.lvs.request/1",
        "engine": "klayout",
        "layout": {
            "file": str(GDS / f"{name}.gds"),
            "top": name,
            "deck": DECK,
            "label_layers": {"metal1": LAYERS["metal1_label"]},
        },
        "reference": {"netlist": str(reference), "form": "subckt-call", "deck": DECK},
        "options": {"combine_devices": combine},
    }
    record(output, "lvs", json.dumps(request))


def write_gds(layout, path):
    # The reports hash the entire stream, including any GDS timestamps.
    options = db.SaveLayoutOptions()
    options.gds2_write_timestamps = False
    layout.write(str(path), options)


def abut(streams):
    layout = db.Layout()
    row = layout.create_cell("row")
    x = 0
    for stream in streams:
        layout.read(str(stream))
        cell = layout.cell(stream.stem)
        # The rails span [0, W]. Well overhang makes the full bbox too wide.
        rails = cell.bbox_per_layer(layout.layer(*LAYERS["metal1"]))
        row.insert(db.CellInstArray(cell.cell_index(), db.Trans(x, 0)))
        x += rails.width()
    path = SCRATCH / "row.gds"
    write_gds(layout, path)
    drc(path, row.name, CONTROLS / "row.json")


def negative_controls():
    name = "s5l_inv_1"
    layout = db.Layout()
    layout.read(str(GDS / f"{name}.gds"))
    # Leave a 100 nm gap to Y's right edge at x = 920 nm.
    metal = layout.layer(*LAYERS["metal1"])
    layout.top_cell().shapes(metal).insert(db.DBox(1.020, 1.000, 1.180, 1.160))
    write_gds(layout, SCRATCH / "spacing.gds")
    drc(SCRATCH / "spacing.gds", name, CONTROLS / "spacing.json")

    original = (SPICE / f"{name}.spice").read_bytes()
    width = SCRATCH / "width.spice"
    width.write_bytes(original.replace(b"w=740n", b"w=940n", 1))
    lvs(name, width, CONTROLS / "width.json")


def finger_controls(name):
    original = SPICE / f"{name}.spice"
    variant = CONTROLS / f"{name}.ng2.spice"
    variant.write_bytes(original.read_bytes().replace(b"w=1120n l=130n ng=1", b"w=1120n l=130n ng=2"))
    # The census already supplies the original with combining enabled.
    lvs(name, variant, CONTROLS / f"{name}.ng2.json")
    lvs(name, original, CONTROLS / f"{name}.uncombined.json", combine=False)
    lvs(name, variant, CONTROLS / f"{name}.ng2.uncombined.json", combine=False)


def main():
    check_toolchain()
    for directory in (HERE / "drc", HERE / "lvs", CONTROLS, SCRATCH):
        directory.mkdir(exist_ok=True)
    names = (HERE / "cells.txt").read_text().splitlines()
    streams = [GDS / f"{name}.gds" for name in names]
    for stream in streams:
        name = stream.stem
        drc(stream, name, HERE / f"drc/{name}.json")
        lvs(name, SPICE / f"{name}.spice", HERE / f"lvs/{name}.json")
    abut(streams)
    negative_controls()
    finger_controls("s5l_inv_1")
    finger_controls("s5l_nand2_1")


if __name__ == "__main__":
    main()
