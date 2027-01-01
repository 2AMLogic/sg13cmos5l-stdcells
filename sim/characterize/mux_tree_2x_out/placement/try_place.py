#!/usr/bin/env python3
"""Try placing the 1x and 2x-output mux trees with the vendored layout generator (issue #377).

PDK-free. The generator is the one pinned in reuse.lock.json, loaded through
layout/gen_layouts.py; it is not edited. Two settings are tried, each with and
without the upstream `stage_order` (without it the generator uses its pattern
planner):

  library   library_rail_tap_config.json, the process and layout at 9603e8c
            without comments or the NAND output_stage_sizing override
  upstream  upstream_mux4_config.json, a byte copy of layout/mux4/config.json
            in 2AMLogic/sg13g2-stdcells at 7e6c9fe4

    python3 try_place.py                  # write results.json
    python3 try_place.py --check          # exit 1 if results.json is stale
    python3 try_place.py --gds <scratch>  # also write any placed GDS there

A GDS is never written inside the repository. No DRC or LVS is run here.
"""
import copy
import hashlib
import json
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
STUDY = HERE.parent
ROOT = STUDY.parents[2]
sys.path.insert(0, str(ROOT / "layout"))
import gen_layouts as adapter  # noqa: E402

CELL = "s5l_mux4_1"
LIBRARY = HERE / "library_rail_tap_config.json"
UPSTREAM = HERE / "upstream_mux4_config.json"
NETLISTS = {"1x": STUDY.parent / "mux_tree_360" / "netlists" / f"{CELL}.spice",
            "2x": STUDY / "netlists" / f"{CELL}.spice"}
# The generator's own way to widen an output stage; matches the study netlist.
OUTPUT_2X = {"output_stage": {"cells": {CELL: {"unit_n_nm": 1480, "unit_p_nm": 2240}}}}
# sha256 of layout/mux4/gds/s5l_mux4_1.gds in upstream's layout/mux4/RECORD.md.
UPSTREAM_1X_GDS_SHA256 = "833db6d5d6660b3fba1189604e057a257a6484547080d5c2676b1d269843d851"


def configs():
    """{settings name: a one-cell 1x config with stage_order}."""
    upstream = json.loads(UPSTREAM.read_text())
    library = json.loads(LIBRARY.read_text())
    return {"library": dict(upstream, process=library["process"], layout=library["layout"]),
            "upstream": upstream}


def build(settings, circuit, stage_order):
    config = copy.deepcopy(configs()[settings])
    if not stage_order:
        del config["cells"][0]["stage_order"]
    if circuit == "2x":
        config["sizing"] = copy.deepcopy(OUTPUT_2X)
    return config


def spice_devices(path):
    """Sorted (kind, drain, gate, source, total width nm, fingers) of a netlist."""
    found = re.findall(r"^XM([NP])\d+ (\S+) (\S+) (\S+) \S+ \S+ w=(\d+)n l=\d+n ng=(\d+)",
                       path.read_text(), re.M)
    return sorted((k.lower(), d, g, s, int(w), int(ng)) for k, d, g, s, w, ng in found)


def netlist_differences(config, circuit):
    """Where the generator's devices for `config` differ from the simulated netlist."""
    engine = adapter.engine
    cell, proc = config["cells"][0], config["process"]
    args = [cell, proc, engine.gn.contact_floor_nm(config["layout"])]
    units = engine.gn.output_stage_units(config, cell)
    if units is not None:
        args.append(units)
    drawn = sorted(tuple(d) for d in engine.gn.build(*args).devices)
    simulated = spice_devices(NETLISTS[circuit])
    assert [d[:4] for d in drawn] == [d[:4] for d in simulated], "connectivity differs"
    assert [d[4] for d in drawn] == [d[4] for d in simulated], "total widths differ"
    return [{"device": f"{a[0]}mos drain={a[1]} gate={a[2]} source={a[3]}", "width_nm": a[4],
             "generator_fingers": a[5], "simulated_fingers": b[5]}
            for a, b in zip(drawn, simulated) if a != b]


def trial(settings, circuit, stage_order, gds_dir=None):
    engine = adapter.engine
    config = build(settings, circuit, stage_order)
    out = {"settings": settings, "circuit": circuit, "stage_order": stage_order,
           "netlist_differences": netlist_differences(config, circuit)}
    try:
        engine.validate(config)
        cell = config["cells"][0]
        units = engine.gn.output_stage_units(config, cell)
        width = engine.layout_cell(cell, config["process"], config["layout"], units)[1]
        data = engine.generate(config)[f"{CELL}.gds"]
    except (engine.PlaceError, ValueError) as e:
        return dict(out, placed=False, diagnostic=f"{type(e).__name__}: {e}")
    if gds_dir:
        (gds_dir / f"{settings}.{circuit}.{'stage_order' if stage_order else 'pattern'}.gds").write_bytes(data)
    return dict(out, placed=True, width_nm=width, gds_sha256=hashlib.sha256(data).hexdigest())


def generator():
    lock = json.loads((ROOT / "reuse.lock.json").read_text())
    for imp in lock["imports"]:
        files = {f["local"]: f["sha256"] for f in imp["files"]}
        if str(adapter.VENDOR.relative_to(ROOT)) in files:
            for local, sha in files.items():
                assert hashlib.sha256((ROOT / local).read_bytes()).hexdigest() == sha, local
            return {"repo": imp["from"], "commit": imp["commit"], "files_sha256": files}
    raise AssertionError("vendored layout generator is not in reuse.lock.json")


def render(gds_dir=None):
    library = configs()["library"]
    record = {
        "label": "layout generator trial; scratch only; DRC and LVS NOT run", "issue": 377,
        "generator": generator(),
        "settings": {
            "library": {"source": LIBRARY.name,
                        "sha256": hashlib.sha256(LIBRARY.read_bytes()).hexdigest(),
                        "origin": "9603e8c75785e272d1c6493a79d18e2234cbc617:layout/sg13cmos5l-cells.config.json",
                        "layout": {k: library["layout"][k] for k in
                                   ("row_height_nm", "gate_pitch_nm", "n_diff_y0_nm",
                                    "p_diff_top_margin_nm")}},
            "upstream": {"source": UPSTREAM.name,
                         "sha256": hashlib.sha256(UPSTREAM.read_bytes()).hexdigest()}},
        "output_2x_sizing": OUTPUT_2X,
        "upstream_1x_gds_sha256": UPSTREAM_1X_GDS_SHA256,
        "trials": [trial(s, c, o, gds_dir) for s in ("library", "upstream")
                   for c in ("1x", "2x") for o in (True, False)]}
    return json.dumps(record, indent=2) + "\n"


def main(argv):
    path = HERE / "results.json"
    if "--check" in argv:
        if not path.is_file() or path.read_text() != render():
            print("stale: placement/results.json", file=sys.stderr)
            return 1
        return 0
    gds_dir = None
    if "--gds" in argv:
        gds_dir = pathlib.Path(argv[argv.index("--gds") + 1]).resolve()
        if gds_dir.is_relative_to(ROOT):
            sys.exit("--gds must be outside the repository")
        gds_dir.mkdir(parents=True, exist_ok=True)
    path.write_text(render(gds_dir))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
