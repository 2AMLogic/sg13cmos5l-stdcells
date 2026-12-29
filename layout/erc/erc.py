"""Run the supply and body-tie ERC on the committed cells and one abutted row.

Invoke via layout/erc/run.sh --output-stage. Compare the fresh ERC, LVS and
extraction reports to the published records for the redrawn streams.
"""

import hashlib
import json
import subprocess
import tempfile
from pathlib import Path

from klayout import db

HERE = Path("layout/erc")
GDS = Path("layout/gds")
SPEC = HERE / "sg13cmos5l-supply.json"
LAYERS = json.loads(Path("layout/sg13cmos5l-cells.config.json").read_text())["layout"]["layers"]
DECK = "sg13cmos5l"
# The row control asserts the substrate continues this far beyond the row.
MARGIN_UM = 1.0
ERC_FLAGS = ["--deck", DECK, "--findings-only", "--omit-antenna-tables"]
LVS_REQUEST = {
    "schema": "klt.lvs.request/1",
    "engine": "klayout",
    "layout": {"file": "", "top": "", "deck": DECK, "label_layers": {}},
    "reference": {"netlist": "", "form": "subckt-call", "deck": DECK},
    "options": {"combine_devices": True},
}


def check_toolchain():
    pin = json.loads(Path("layout/toolchain.json").read_text())["klt"]
    version = subprocess.check_output(["klt", "--version"], text=True).strip()
    if version != f"klt {pin['version_reported']}":
        raise SystemExit(f"Found {version}, install {pin['install_spec']} via run.sh")
    for command in [*pin["klt_required_commands"], "extract"]:
        if subprocess.run(["klt", command, "--help"], check=False, stdout=subprocess.DEVNULL).returncode:
            raise SystemExit(f"Missing klt {command}, install {pin['install_spec']} via run.sh")


def run(command, *args, cwd=None):
    """Exit 3 (violations, mismatch) and 4 (findings-only erc) are evidence only if status agrees."""
    proc = subprocess.run(["klt", command, *args, "--format", "json"], check=False, stdout=subprocess.PIPE, cwd=cwd)
    if proc.returncode not in (0, 3, 4):
        proc.check_returncode()
    report = json.loads(proc.stdout)
    verdict = {("erc", 3): "violations", ("erc", 4): "not_checked", ("lvs", 0): "match", ("lvs", 3): "mismatch"}
    if report["status"] != verdict[(command, proc.returncode)]:
        raise RuntimeError(f"status {report['status']} with exit {proc.returncode}")
    return proc.stdout, report


def record(command, path, *args, cwd=None):
    output, report = run(command, *args, cwd=cwd)
    path.write_bytes(output)
    print(path, report["erc_status"] if command == "erc" else report["status"], flush=True)


def erc(layout, top, spec, output, cwd=None):
    record("erc", output, str(layout), str(spec), "--top", top, *ERC_FLAGS, cwd=cwd)


def write_gds(layout, path):
    # The reports hash the entire stream, including any GDS timestamps.
    options = db.SaveLayoutOptions()
    options.gds2_write_timestamps = False
    layout.write(str(path), options)


def write_spec(path, comment, edit):
    spec = json.loads(SPEC.read_text())
    spec["_comment"] = comment
    edit(spec)
    path.write_text(json.dumps(spec, indent=2) + "\n")


def read_cell(name):
    layout = db.Layout()
    layout.read(str(GDS / f"{name}.gds"))
    return layout, layout.top_cell()


def build_row(names, scratch):
    layout = db.Layout()
    row = layout.create_cell("row")
    x = 0
    offsets = {}
    for name in names:
        layout.read(str(GDS / f"{name}.gds"))
        cell = layout.cell(name)
        # The rails span [0, W]. Well overhang makes the full bbox too wide.
        rails = cell.bbox_per_layer(layout.layer(*LAYERS["metal1"]))
        row.insert(db.CellInstArray(cell.cell_index(), db.Trans(x, 0)))
        offsets[name] = (x, x + rails.width())
        x += rails.width()
    path = scratch / "row.gds"
    write_gds(layout, path)
    return path, offsets


def no_well_tap(scratch, controls):
    layout, top = read_cell("s5l_inv_1")
    contacts = top.shapes(layout.layer(*LAYERS["cont"]))
    # Both well-tap contacts sit above y = 3300 nm; nothing else does.
    removed = [shape for shape in contacts.each() if shape.bbox().bottom >= 3300]
    assert len(removed) == 2, removed
    for shape in removed:
        contacts.erase(shape)
    path = scratch / "no-well-tap.gds"
    write_gds(layout, path)
    erc(path, "s5l_inv_1", SPEC, controls / "s5l_inv_1.no-well-tap.json")


def cut_vdd(scratch, controls):
    layout, top = read_cell("s5l_inv_1")
    metal = layout.layer(*LAYERS["metal1"])
    severed = db.Region(top.shapes(metal)) - db.Region(db.Box(1050, 3100, 1150, 3600))
    top.shapes(metal).clear()
    top.shapes(metal).insert(severed)
    path = scratch / "cut-vdd.gds"
    write_gds(layout, path)
    erc(path, "s5l_inv_1", SPEC, controls / "s5l_inv_1.cut-vdd.json")


def ungated(spec):
    for net in spec["nets"]:
        del net["unlabelled_allowed_boxes"]


def enclosing_substrate_boxes(row_path):
    """Rectangles whose union is (row extent + MARGIN_UM) minus the drawn wells."""
    layout = db.Layout()
    layout.read(str(row_path))
    wells = db.Region(db.RecursiveShapeIterator(layout, layout.cell("row"), layout.layer(31, 0)))
    wells.merge()
    extent = db.Region(layout.cell("row").bbox().enlarged(MARGIN_UM / layout.dbu, MARGIN_UM / layout.dbu))
    substrate = (extent - wells).merged()
    edges = {extent.bbox().bottom, extent.bbox().top}
    edges.update(edge.y1 for polygon in substrate.each() for edge in polygon.each_edge() if edge.dy() == 0)
    edges = sorted(edges)
    boxes = []
    for bottom, top in zip(edges, edges[1:]):
        # No well edge is horizontal inside a slab, so every piece is a rectangle.
        for piece in (substrate & db.Region(db.Box(extent.bbox().left, bottom, extent.bbox().right, top))).merged().each():
            box = piece.bbox()
            assert piece.area() == box.area(), piece
            boxes.append([round(v * layout.dbu, 3) for v in (box.left, box.bottom, box.right, box.top)])
    rebuilt = db.Region([db.Box(*(round(v / layout.dbu) for v in box)) for box in boxes])
    assert (rebuilt ^ substrate).is_empty(), boxes
    return boxes


def row_controls(row_path, replay_root, controls):
    # klt includes the literal spec argument in its JSON. Recreate the original
    # relative names inside this invocation's private directory.
    scratch = HERE / ".cache"
    (replay_root / scratch).mkdir(parents=True)
    ungated_spec = scratch / "row.ungated.json"
    write_spec(replay_root / ungated_spec, "Control: the committed spec without the routing-channel carve-out.", ungated)
    erc(row_path, "row", ungated_spec, controls / "row.ungated.json", cwd=replay_root)

    def assert_substrate(spec):
        substrate_tie = next(tie for tie in spec["ties"] if tie["name"] == "substrate_tie")
        del substrate_tie["well_complement_of"]
        substrate_tie["well_boxes"] = enclosing_substrate_boxes(row_path)

    enclosing_spec = scratch / "row.enclosing-substrate.json"
    write_spec(
        replay_root / enclosing_spec,
        "Control: the substrate is asserted to continue 1 um beyond the row (klt erc docs, 'A row boundary that clips the substrate complement').",
        assert_substrate,
    )
    erc(row_path, "row", enclosing_spec, controls / "row.enclosing-substrate.json", cwd=replay_root)


def bar_nets(offsets, controls):
    """Extract the net under the centre of each bar the ungated row control lists."""
    ungated_report = json.loads((controls / "row.ungated.json").read_text())
    # VDD and VSS both claim metal1, so each lists the same islands: take VDD's.
    finding = next(f for f in ungated_report["erc_findings"] if f["rule"] == "erc.unlabelled_conductor" and f["net"] == "VDD")
    probes = {}
    for island in finding["islands"]:
        box = island["bbox"]
        x, y = (box["left"] + box["right"]) // 2, (box["bottom"] + box["top"]) // 2
        name, left = next((name, left) for name, (left, right) in offsets.items() if left <= x < right)
        probes.setdefault(name, []).append(((x - left) / 1000, y / 1000, {side: box[side] - (left if side in ("left", "right") else 0) for side in box}))
    bars = []
    for name, cell_probes in sorted(probes.items()):
        flags = []
        for index, (x, y, _) in enumerate(cell_probes):
            flags += ["--probe", f"name=bar{index},layer=metal0,x={x},y={y}"]
        label_layer = "/".join(map(str, LAYERS["metal1_label"]))
        report = json.loads(subprocess.check_output(["klt", "extract", str(GDS / f"{name}.gds"), "--deck", DECK, "--label-layer", f"metal0={label_layer}", *flags, "--no-netlist", "--format", "json"]))
        nets = {net["name"]: net for net in report["nets"]}
        for (x, y, box), probe in zip(cell_probes, report["probes"]):
            assert probe["found"], (name, probe)
            net = nets[probe["net"]]
            bars.append({"cell": name, "cell_bbox_nm": box, "probe_um": [x, y], "net": probe["net"], "pin": net["pin"], "device_count": net["device_count"], "label_count": len(net["label_positions_um"])})
    path = controls / "row.bar-nets.json"
    provenance = {key: report["provenance"][key] for key in ("klt_version", "klayout_version", "deck")}
    inputs = {name: hashlib.sha256((GDS / f"{name}.gds").read_bytes()).hexdigest() for name in sorted(probes)}
    lines = ",\n".join(f"    {json.dumps(bar)}" for bar in bars)
    header = json.dumps({"provenance": provenance, "layout_sha256": inputs}, indent=2)[:-2]
    path.write_text(f'{header},\n  "bars": [\n{lines}\n  ]\n}}\n')
    print(path, len(bars), flush=True)


def lvs_controls(controls):
    # The deck names Metal1's label role metal0; metal1 is Metal2.
    name = "s5l_inv_1"
    for role in ("metal0", "metal1"):
        request = json.loads(json.dumps(LVS_REQUEST))
        request["layout"].update(file=str(GDS / f"{name}.gds"), top=name, label_layers={role: LAYERS["metal1_label"]})
        request["reference"]["netlist"] = f"design/netlists/{name}.spice"
        record("lvs", controls / "lvs" / f"{role}.json", json.dumps(request))


def generate(output, scratch):
    controls = output / "controls"
    for directory in (output / "cells", controls / "lvs", scratch):
        directory.mkdir(parents=True, exist_ok=True)
    names = (HERE / "cells.txt").read_text().splitlines()
    for name in names:
        erc(GDS / f"{name}.gds", name, SPEC, output / f"cells/{name}.json")
    row_path, offsets = build_row(names, scratch)
    erc(row_path, "row", SPEC, output / "row.json")
    no_well_tap(scratch, controls)
    cut_vdd(scratch, controls)
    row_controls(row_path, scratch, controls)
    bar_nets(offsets, controls)
    lvs_controls(controls)


def main():
    check_toolchain()
    baseline = [HERE / "row.json", *(HERE / "cells").glob("*.json"), *(HERE / "controls").rglob("*.json")]
    expected = {path.relative_to(HERE): path for path in baseline}
    redraw = HERE / "output-stage"
    expected.update((path.relative_to(redraw), path) for path in redraw.rglob("*.json"))
    with tempfile.TemporaryDirectory() as tmp:
        output = Path(tmp) / "reports"
        generate(output, Path(tmp) / "scratch")
        actual = {path.relative_to(output) for path in output.rglob("*.json")}
        if actual != expected.keys():
            raise SystemExit(f"ERC report set differs: {sorted(actual ^ expected.keys())}")
        for name, published in expected.items():
            if (output / name).read_bytes() != published.read_bytes():
                raise SystemExit(f"ERC replay differs from {published}")
    print(f"Reproduced {len(expected)} ERC census reports")


if __name__ == "__main__":
    main()
