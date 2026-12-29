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
models and outputs. Each retry gets an empty klt directory. A completed point
with a missing or mismatched stamp fails collection.
"""
import argparse
import concurrent.futures as futures
import hashlib
import json
import os
import pathlib
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import compare  # noqa: E402

POINTS = {"mid": (2, 3, "control.json"), "first": (0, 0, "control_first.json")}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inputs(req):
    """Hashes of everything the simulation reads: request, netlist, PDK models and OSDI."""
    pdk_root = pathlib.Path(os.environ["PDK_ROOT"])
    pdk = pdk_root / req["models"]["pdk"]
    models = sorted(f for f in (pdk / req["models"]["lib"]).parent.iterdir() if f.is_file())
    osdi = [pathlib.Path(o.replace("$PDK_ROOT", str(pdk_root))) for o in req["options"]["osdi_preload"]]
    if not models:
        raise ValueError("no model files under PDK_ROOT")
    netlist = pathlib.Path(req["cells"][0]["netlist"])
    return {"request": hashlib.sha256(json.dumps(req, indent=2).encode()).hexdigest(), "netlist": sha(netlist),
            **{f"pdk:{f.relative_to(pdk_root)}": sha(f) for f in models + osdi}}


def check_liberty(lib, corner, slew, load):
    """The Liberty must be this corner, with exactly this one grid point."""
    if lib.args != [f"s5l_{corner}"]:
        raise ValueError(f"Liberty corner is {lib.args}, expected {corner}")
    cells = [c for c in lib.children if c.name == "cell"]
    if [c.args for c in cells] != [[compare.CELL]]:
        raise ValueError(f"{corner}: expected a single {compare.CELL} cell")
    cell = cells[0]
    tables = [t for pin in cell.children if pin.name == "pin"
              for arc in pin.children if arc.name == "timing" for t in arc.children]
    templates = [t for t in lib.children if t.name == "lu_table_template"]
    for t in templates + tables:
        for key, want in (("index_1", slew), ("index_2", load)):
            got = compare.margin._floats(t.attrs[key])
            if got != [want]:
                raise ValueError(f"{corner}: {t.name} {key} is {got}, expected [{want}]")
    return cell


def point_request(work, name, corner):
    slew_i, load_j, _ = POINTS[name]
    short = corner.split("_", 1)[0]
    req = json.loads((HERE.parent / "requests" / f"{short}.compound.request.json").read_text())
    slew = req["grid"]["input_transition_ns"][slew_i]
    load = req["grid"]["output_load_pf"][load_j]
    req["grid"] = {"input_transition_ns": [slew], "output_load_pf": [load]}
    req["cells"][0]["netlist"] = str(compare.CHAR.parents[1] / "design/netlists/s5l_mux4_1.spice")
    req["output"] = {"outdir": str(work), "lib": str(work / "point.lib")}
    return req


def collect(work, name, corner):
    """Collect only a completed point made from the requested simulation inputs."""
    stamp_path, point = work / "stamp.json", work / "point.lib"
    report_path = work / "cells" / compare.CELL / "sim-report.json"
    if not stamp_path.is_file():
        raise ValueError(f"{work}: point.lib has no stamp of a successful run; use a fresh dir")
    stamp = json.loads(stamp_path.read_text())
    req = point_request(work, name, corner)
    want = inputs(req)
    if stamp["inputs"] != want or sha(work / "request.json") != want["request"]:
        raise ValueError(f"{work}: cached point was made from different inputs")
    if (stamp["lib"], stamp["report"]) != (sha(point), sha(report_path)):
        raise ValueError(f"{work}: cached outputs changed")

    slew_i, load_j, _ = POINTS[name]
    slew, = req["grid"]["input_transition_ns"]
    load, = req["grid"]["output_load_pf"]
    env = json.loads(report_path.read_text())["environment"]
    cell = check_liberty(compare.margin.parse_liberty(point.read_text()), corner, slew, load)
    old = compare.load(compare.CHAR / "records" / compare.CORNERS[corner])
    points = []
    for pin in (c for c in cell.children if c.name == "pin"):
        for arc in (c for c in pin.children if c.name == "timing"):
            for t in arc.children:
                kind = "delay" if t.name.startswith("cell_") else "slew"
                edge = "rise" if "rise" in t.name else "fall"
                values = compare.margin._floats(t.attrs["values"])
                if len(values) != 1:
                    raise ValueError(f"{corner}: expected one value in {t.name}")
                new = values[0]
                ref = old["arcs"][(arc.attrs["related_pin"], edge)][kind][slew_i][load_j]
                points.append({"arc": arc.attrs["related_pin"], "edge": edge, "quantity": kind,
                               "recorded_ns": ref, "rerun_ns": new})
    cap = {p.args[0]: {"recorded_pf": old["cap"][p.args[0]], "rerun_pf": float(p.attrs["capacitance"])}
           for p in cell.children if p.name == "pin" and p.attrs.get("direction") == "input"}
    leak = [abs(float(g.attrs["value"]) / old["leak"][g.attrs["when"]] - 1)
            for g in cell.children if g.name == "leakage_power"]
    if len(points) != 24 or len(cap) != 6 or len(leak) != 64:
        raise ValueError(f"{corner}: expected 24 timing values, 6 capacitances and 64 leakage states")
    # near-zero delays make a ratio meaningless, so the floor matches compare.py
    worst = max(abs(p["rerun_ns"] - p["recorded_ns"]) / max(abs(p["recorded_ns"]), 0.025) for p in points)
    print(name, corner, "max relative delta", worst, flush=True)
    return {"klt": stamp["klt"], "input_slew_ns": slew, "load_pf": load, "ngspice": "ngspice-" + env["engine_version"],
            "fleet_job_id": env["remote"]["job_id"], "max_abs_relative_delta": round(worst, 6),
            "max_abs_relative_leakage_delta": max(leak), "capacitance": cap, "points": points}


def cached_result(work, name, corner):
    completed = work / "completed"
    if completed.is_symlink():
        return collect(completed.resolve(strict=True), name, corner)
    if completed.exists():
        raise ValueError(f"{completed}: expected a link to a validated attempt")
    if (work / "point.lib").exists():
        raise ValueError(f"{work}: legacy point.lib may have reused an older simulation; use a fresh scratch dir")
    return None


def run(work, name, corner):
    """Run klt in an empty directory and publish the result after validation."""
    work.mkdir(parents=True, exist_ok=True)
    attempt = pathlib.Path(tempfile.mkdtemp(prefix="attempt-", dir=work))
    req = point_request(attempt, name, corner)
    path = attempt / "request.json"
    path.write_text(json.dumps(req, indent=2))
    fingerprint = inputs(req)
    version = subprocess.run(["klt", "--version"], capture_output=True, text=True,
                             check=True).stdout.split()[-1]
    with open(attempt / "klt.err", "w") as err:
        done = subprocess.run(["klt", "characterize", str(path), "--backend", "batch",
                               "--wait-for-capacity", "1800", "--timeout-s", "3000",
                               "--format", "json", "-o", str(attempt)],
                              check=False, stdout=subprocess.DEVNULL, stderr=err)
    point = attempt / "point.lib"
    if done.returncode != 0 or not point.is_file():
        return None
    report = attempt / "cells" / compare.CELL / "sim-report.json"
    (attempt / "stamp.json").write_text(json.dumps({"klt": version, "inputs": fingerprint,
                                                  "lib": sha(point), "report": sha(report)}, indent=2))
    result = collect(attempt, name, corner)
    # Publish the successfully validated attempt in one step. An interrupted or
    # concurrent run has its own directory and cannot replace this result.
    try:
        (work / "completed").symlink_to(attempt.name, target_is_directory=True)
    except FileExistsError:
        return cached_result(work, name, corner)
    return result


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
    destinations = [out / f for _, _, f in POINTS.values()]
    taken = [str(path) for path in destinations if path.exists() or path.is_symlink()]
    if taken or not os.access(out, os.W_OK):
        ap.error(f"cannot write new results in {out}; existing: {taken}")
    points = {(name, corner): scratch / f"{name}.{corner.split('_', 1)[0]}"
              for name in POINTS for corner in compare.CORNERS}
    results = {key: cached_result(work, *key) for key, work in points.items()}
    if not args.collect_only:
        with futures.ThreadPoolExecutor(6) as pool:
            jobs = {key: pool.submit(run, work, *key) for key, work in points.items() if results[key] is None}
            results.update({key: job.result() for key, job in jobs.items()})
    for name, (_, _, out_name) in POINTS.items():
        got = {corner: results[name, corner] for corner in compare.CORNERS if results[name, corner] is not None}
        record = {"label": "SIMULATED (never measured); pre-layout; append-only", "issue": 360,
                  "circuit": "compound", "backend": "batch",
                  "not_obtained": [c for c in compare.CORNERS if c not in got], "corners": got}
        for tool in ("klt", "ngspice"):
            versions = {v[tool] for v in got.values()}
            if len(versions) == 1:
                record[tool], = versions
        with open(out / out_name, "x") as f:
            f.write(json.dumps(record, indent=2) + "\n")


if __name__ == "__main__":
    main()
