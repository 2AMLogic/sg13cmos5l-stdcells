#!/usr/bin/env python3
"""One-grid-point rerun of the compound gate with today's klt and ngspice (issue #360).

The compound Liberty records being reused were made with older klt builds (and,
at TT, ngspice-46). This reruns one (slew, load) point of each corner on the
batch fleet (the runner the tree records used) and writes control*.json: every delay and output slew at
that point, recorded versus rerun. SIMULATED, never measured; pre-layout.

    PDK_ROOT=<dir holding ihp-sg13cmos5l> python3 run_control.py <scratch dir> [--collect-only]
"""
import concurrent.futures as futures
import json
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import compare  # noqa: E402

POINTS = {"mid": (2, 3, "control.json"), "first": (0, 0, "control_first.json")}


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
    if not (collect_only or (work / "point.lib").is_file()):
        with open(work / "klt.err", "w") as err:
            subprocess.run(["klt", "characterize", str(path), "--backend", "batch", "--wait-for-capacity", "1800",
                            "--timeout-s", "3000", "--resume", "--format", "json", "-o", str(work)],
                           check=False, stdout=subprocess.DEVNULL, stderr=err)
    if not (work / "point.lib").is_file():
        return None
    report = json.loads((work / "cells" / "s5l_mux4_1" / "sim-report.json").read_text())
    env = report["environment"]
    lib = compare.margin.parse_liberty((work / "point.lib").read_text())
    cell = next(c for c in lib.children if c.name == "cell")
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
    return {"input_slew_ns": slew, "load_pf": load, "ngspice": "ngspice-" + env["engine_version"],
            "fleet_job_id": env["remote"]["job_id"], "max_abs_relative_delta": round(worst, 6),
            "max_abs_relative_leakage_delta": max(leak), "capacitance": cap, "points": points}


def main():
    scratch = pathlib.Path(sys.argv[1]).resolve()
    collect_only = "--collect-only" in sys.argv[2:]
    klt = subprocess.run(["klt", "--version"], capture_output=True, text=True).stdout.split()[-1]
    corners = (("tt", "tt_1p20v_25c"), ("ff", "ff_1p32v_m40c"), ("ss", "ss_1p08v_125c"))
    with futures.ThreadPoolExecutor(6) as pool:
        jobs = {(n, c): pool.submit(run, scratch, n, k, c, collect_only) for n in POINTS for k, c in corners}
        for name, (_, _, out_name) in POINTS.items():
            results = {c: jobs[name, c].result() for _, c in corners}
            got = {c: v for c, v in results.items() if v}
            engines = sorted({v["ngspice"] for v in got.values()})
            record = {"label": "SIMULATED (never measured); pre-layout; append-only", "issue": 360,
                      "circuit": "compound", "klt": klt, "ngspice": ", ".join(engines),
                      "backend": "batch", "not_obtained": [c for c in results if c not in got], "corners": got}
            with open(HERE / out_name, "x") as f:
                f.write(json.dumps(record, indent=2) + "\n")


if __name__ == "__main__":
    main()
