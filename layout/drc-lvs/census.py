"""Run the curated deck on the working tree. Invoke via layout/drc-lvs/run.sh (--current, --output-stage)."""

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.append(str(ROOT / "layout"))  # python -I leaves the script's own directories off the path
from census_row import GDS, LAYERS, db, write_gds, write_row  # noqa: E402

# klt records the paths it is given, so these stay relative to the repo root (run.sh cds there).
HERE = Path("layout/drc-lvs")
SCRATCH = HERE / ".cache"
SPICE = Path("design/netlists")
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
    return report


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


def abut(placements, path, output):
    top, _ = write_row(placements, path)
    drc(path, top, output)


def row39(names, added):
    """Every cell once in filename order, each added cell followed by itself and by its own mirror."""
    row = []
    for name in sorted(names + added):
        row.append((name, False))
        if name in added:
            row += [(name, False), (name, True)]
    return row


def negative_controls(controls):
    name = "s5l_inv_1"
    layout = db.Layout()
    layout.read(str(GDS / f"{name}.gds"))
    # Leave a 100 nm gap to Y's right edge at x = 920 nm.
    metal = layout.layer(*LAYERS["metal1"])
    layout.top_cell().shapes(metal).insert(db.DBox(1.020, 1.000, 1.180, 1.160))
    write_gds(layout, controls / "spacing.gds")
    drc(controls / "spacing.gds", name, controls / "spacing.json")
    width_control(name, controls / "width.json")


def width_control(name, output):
    original = (SPICE / f"{name}.spice").read_bytes()
    width = output.with_suffix(".spice")
    width.write_bytes(original.replace(b"w=740n", b"w=940n", 1))
    lvs(name, width, output)


def finger_controls(name, controls):
    original = SPICE / f"{name}.spice"
    variant = controls / f"{name}.ng2.spice"
    variant.write_bytes(original.read_bytes().replace(b"w=1120n l=130n ng=1", b"w=1120n l=130n ng=2"))
    # The census already supplies the original with combining enabled.
    lvs(name, variant, controls / f"{name}.ng2.json")
    lvs(name, original, controls / f"{name}.uncombined.json", combine=False)
    lvs(name, variant, controls / f"{name}.ng2.uncombined.json", combine=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split(".")[0])
    parser.add_argument("--cells", help="comma-separated cell names for the per-cell DRC and LVS (default: cells.txt and added.txt)")
    parser.add_argument("--out", type=Path, help="new or empty output directory (default: a new .cache/current-*)")
    parser.add_argument("--no-controls", action="store_true", help="skip the negative, width and finger-count controls")
    a = parser.parse_args()
    # Never mix a run into an earlier census: a selected subset would leave the other reports in place.
    if a.out and a.out.exists() and (not a.out.is_dir() or any(a.out.iterdir())):
        parser.error(f"--out {a.out} is not an empty directory")
    check_toolchain()
    SCRATCH.mkdir(exist_ok=True)
    output = a.out or Path(tempfile.mkdtemp(prefix="current-", dir=SCRATCH))
    print(f"Current census output: {output}", flush=True)
    controls = output / "controls"
    output.mkdir(parents=True, exist_ok=True)
    for directory in (output / "drc", output / "lvs", controls):
        directory.mkdir()  # fails if another invocation claimed the same empty directory
    names = (HERE / "cells.txt").read_text().splitlines()
    added = (HERE / "added.txt").read_text().splitlines()
    selected = names + added if a.cells is None else a.cells.split(",")
    for name in selected:
        drc(GDS / f"{name}.gds", name, output / f"drc/{name}.json")
        lvs(name, SPICE / f"{name}.spice", output / f"lvs/{name}.json")
    abut([(name, False) for name in names], controls / "row.gds", controls / "row.json")
    abut(row39(names, added), controls / "row39.gds", controls / "row39.json")
    if a.no_controls:
        return
    negative_controls(controls)
    width_control("s5l_mux2_1", controls / "s5l_mux2_1.width.json")
    finger_controls("s5l_inv_1", controls)
    finger_controls("s5l_nand2_1", controls)


if __name__ == "__main__":
    main()
