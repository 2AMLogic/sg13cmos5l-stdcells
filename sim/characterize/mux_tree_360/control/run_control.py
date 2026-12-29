#!/usr/bin/env python3
"""One-grid-point rerun of the compound gate with today's klt and ngspice (issue #360).

The compound Liberty records being reused were made with older klt builds (and,
at TT, ngspice-46). This reruns one (slew, load) point of each corner on the
batch fleet (the runner the tree records used) and writes control*.json: every delay and output slew at
that point, recorded versus rerun. SIMULATED, never measured; pre-layout.

    PDK_ROOT=<dir holding ihp-sg13cmos5l> python3 run_control.py <scratch dir> [--out DIR] [--collect-only]

Results go to --out (default: the scratch dir), never over an existing file, so
the committed control*.json stay as they are. A point is reused from the scratch
dir only if stamp.json, written after klt exited 0, matches the request, netlist,
models and outputs; anything else there fails the collection.
"""
import argparse
import concurrent.futures as futures
import hashlib
import json
import os
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import compare  # noqa: E402

POINTS = {"mid": (2, 3, "control.json"), "first": (0, 0, "control_first.json")}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inputs(request, netlist):
    """Hashes of everything the simulation reads: request, netlist, PDK models and OSDI."""
    pdk_root = pathlib.Path(os.environ["PDK_ROOT"])
    req = json.loads(request.read_text())
    pdk = pdk_root / req["models"]["pdk"]
    models = sorted(f for f in (pdk / req["models"]["lib"]).parent.iterdir() if f.is_file())
    osdi = [pathlib.Path(o.replace("$PDK_ROOT", str(pdk_root))) for o in req["options"]["osdi_preload"]]
    assert models, "no model files under PDK_ROOT"
    return {"request": sha(request), "netlist": sha(netlist),
            **{f"pdk:{f.relative_to(pdk_root)}": sha(f) for f in models + osdi}}


def check_liberty(lib, corner, slew, load):
    """The Liberty must be this corner, with exactly this one grid point."""
    assert lib.args[0] == f"s5l_{corner}", f"Liberty corner is {lib.args[0]}, not {corner}"
    cell = next(c for c in lib.children if c.name == "cell")
    tables = [t for pin in cell.children if pin.name == "pin"
              for arc in pin.children if arc.name == "timing" for t in arc.children]
    templates = [t for t in lib.children if t.name == "lu_table_template"]
    for t in templates + tables:
        for key, want in (("index_1", slew), ("index_2", load)):
            got = compare.margin._floats(t.attrs[key][0])
            assert got == [want], f"{corner}: {t.name} {key} is {got}, not [{want}]"
    return cell


def run(scratch, name, short, corner, collect_only):
    """One control point, or None if the fleet never returned it."""
    slew_i, load_j, _ = POINTS[name]
    work = scratch / f"{name}.{short}"
    work.mkdir(parents=True, exist_ok=True)
    req = json.loads((HERE.parent / "requests" / f"{short}.compound.request.json").read_text())
    slew = req["grid"]["input_transition_ns"][slew_i]
    load = req["grid"]["output_load_pf"][load_j]
    req["grid"] = {"input_transition_ns": [slew], "output_load_pf": [load]}
    req["cells"][0]["netlist"] = str(compare.CHAR.parents[1] / "design/netlists/s5l_mux4_1.spice")
    req["output"] = {"outdir": str(work), "lib": str(work / "point.lib")}
    path = work / "request.json"
    path.write_text(json.dumps(req, indent=2))
    stamp_path, point = work / "stamp.json", work / "point.lib"
    report_path = work / "cells" / "s5l_mux4_1" / "sim-report.json"
    want = inputs(path, pathlib.Path(req["cells"][0]["netlist"]))
    if not (collect_only or point.is_file()):
        stamp_path.unlink(missing_ok=True)
        version = subprocess.run(["klt", "--version"], capture_output=True, text=True,
                                 check=True).stdout.split()[-1]
        with open(work / "klt.err", "w") as err:
            done = subprocess.run(["klt", "characterize", str(path), "--backend", "batch",
                                   "--wait-for-capacity", "1800", "--timeout-s", "3000", "--resume",
                                   "--format", "json", "-o", str(work)],
                                  check=False, stdout=subprocess.DEVNULL, stderr=err)
        if done.returncode != 0:
            return None
        if point.is_file():
            stamp_path.write_text(json.dumps({"klt": version, "inputs": want, "lib": sha(point),
                                              "report": sha(report_path)}, indent=2))
    if not point.is_file():
        return None
    assert stamp_path.is_file(), f"{work}: point.lib has no stamp of a successful run; use a fresh dir"
    stamp = json.loads(stamp_path.read_text())
    assert stamp["inputs"] == want, f"{work}: cached point was made from different inputs"
    assert (stamp["lib"], stamp["report"]) == (sha(point), sha(report_path)), f"{work}: cached outputs changed"
    env = json.loads(report_path.read_text())["environment"]
    cell = check_liberty(compare.margin.parse_liberty(point.read_text()), corner, slew, load)
    old = compare.load(compare.CHAR / "records" / compare.CORNERS[corner])
    points = []
    for pin in (c for c in cell.children if c.name == "pin"):
        for arc in (c for c in pin.children if c.name == "timing"):
            for t in arc.children:
                kind = "delay" if t.name.startswith("cell_") else "slew"
                edge = "rise" if "rise" in t.name else "fall"
                new = compare.margin._floats(t.attrs["values"][0])[0]
                ref = old["arcs"][(arc.attrs["related_pin"], edge)][kind][slew_i][load_j]
                points.append({"arc": arc.attrs["related_pin"], "edge": edge, "quantity": kind,
                               "recorded_ns": ref, "rerun_ns": new})
    cap = {p.args[0]: {"recorded_pf": old["cap"][p.args[0]], "rerun_pf": float(p.attrs["capacitance"])}
           for p in cell.children if p.name == "pin" and p.attrs.get("direction") == "input"}
    leak = [abs(float(g.attrs["value"]) / old["leak"][g.attrs["when"]] - 1)
            for g in cell.children if g.name == "leakage_power"]
    assert len(points) == 24 and len(cap) == 6 and len(leak) == 64
    # near-zero delays make a ratio meaningless, so the floor matches compare.py
    worst = max(abs(p["rerun_ns"] - p["recorded_ns"]) / max(abs(p["recorded_ns"]), 0.025) for p in points)
    print(name, corner, "max relative delta", worst, flush=True)
    return {"klt": stamp["klt"], "input_slew_ns": slew, "load_pf": load, "ngspice": "ngspice-" + env["engine_version"],
            "fleet_job_id": env["remote"]["job_id"], "max_abs_relative_delta": round(worst, 6),
            "max_abs_relative_leakage_delta": max(leak), "capacitance": cap, "points": points}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("scratch", type=pathlib.Path)
    ap.add_argument("--out", type=pathlib.Path, help="result directory (default: the scratch dir)")
    ap.add_argument("--collect-only", action="store_true")
    args = ap.parse_args(argv)
    scratch = args.scratch.resolve()
    out = (args.out or scratch).resolve()
    # before any job is submitted: every result file must be writable as new
    out.mkdir(parents=True, exist_ok=True)
    taken = [str(out / f) for _, _, f in POINTS.values() if (out / f).exists()]
    if taken or not os.access(out, os.W_OK):
        ap.error(f"cannot write new results in {out}; existing: {taken}")
    corners = (("tt", "tt_1p20v_25c"), ("ff", "ff_1p32v_m40c"), ("ss", "ss_1p08v_125c"))
    with futures.ThreadPoolExecutor(6) as pool:
        jobs = {(n, c): pool.submit(run, scratch, n, k, c, args.collect_only)
                for n in POINTS for k, c in corners}
        for name, (_, _, out_name) in POINTS.items():
            results = {c: jobs[name, c].result() for _, c in corners}
            got = {c: v for c, v in results.items() if v}
            engines = sorted({v["ngspice"] for v in got.values()})
            builds = sorted({v.pop("klt") for v in got.values()})
            record = {"label": "SIMULATED (never measured); pre-layout; append-only", "issue": 360,
                      "circuit": "compound", "klt": ", ".join(builds), "ngspice": ", ".join(engines),
                      "backend": "batch", "not_obtained": [c for c in results if c not in got], "corners": got}
            with open(out / out_name, "x") as f:
                f.write(json.dumps(record, indent=2) + "\n")


if __name__ == "__main__":
    main()
