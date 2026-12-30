#!/usr/bin/env python3
"""64-state transistor-level truth table of the 2x-output mux tree (issue #377).

Reuses the #360 deck, states and expected function
(../../mux_tree_360/functional/check_functional.py) on this study's netlist.
SIMULATED, never measured; pre-layout.

    PDK_ROOT=<dir holding ihp-sg13cmos5l> python3 check_functional.py [--record]

`--record` writes results.json beside this script (refuses to overwrite).
Exit status: 0 every state at every corner matches, 1 otherwise.
"""
import hashlib
import importlib.util
import json
import os
import pathlib
import re
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
NETLIST = HERE.parent / "netlists" / "s5l_mux4_1.spice"
_spec = importlib.util.spec_from_file_location(
    "mux_tree_360_check_functional",
    HERE.parents[1] / "mux_tree_360" / "functional" / "check_functional.py")
base = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(base)


def evaluate(values, vdd, expect):
    """One run's summary from the 64 X voltages, by the #360 90 % / 10 % rule."""
    states = base.states()
    bad = [{"state": s, "expected": expect(s), "x_v": v} for s, v in zip(states, values, strict=True)
           if not (v > 0.9 * vdd if expect(s) else v < 0.1 * vdd)]
    return {"states": len(states), "mismatches": bad,
            "min_high_over_vdd": round(min(v / vdd for s, v in zip(states, values) if expect(s)), 4),
            "max_low_over_vdd": round(max(v / vdd for s, v in zip(states, values) if not expect(s)), 4)}


def pdk_commit(pdk):
    """Installed PDK revision: the pinned fetch script writes .fetched-version
    (scripts/setup-env.sh); a store-managed install has .pdk-store.json."""
    marker = pdk / ".fetched-version"
    if marker.is_file():
        return marker.read_text().strip()
    return json.loads((pdk / ".pdk-store.json").read_text())["version"]


def main():
    pdk = pathlib.Path(os.environ["PDK_ROOT"]) / "ihp-sg13cmos5l"
    text, expect = base.function()
    ngspice = re.search(r"ngspice-\d+", subprocess.run(
        ["ngspice", "--version"], capture_output=True, text=True).stdout)[0]
    record = {
        "label": "SIMULATED (never measured); pre-layout; append-only", "issue": 377,
        "function": text, "analysis": "64 DC operating points", "ngspice": ngspice,
        "klt": "not used (ngspice run directly)",
        "pdk_commit": pdk_commit(pdk),
        "models_lib_sha256": hashlib.sha256(
            (pdk / "libs.tech/ngspice/models/cornerMOSlv.lib").read_bytes()).hexdigest(),
        "netlist_sha256": hashlib.sha256(NETLIST.read_bytes()).hexdigest(), "runs": []}
    bad = 0
    for name in ("tt", "ff", "ss"):
        corner = json.loads(
            (HERE.parents[1] / "requests" / f"{name}.request.json").read_text())["corner"]
        result = evaluate(base.run(NETLIST, corner, pdk), corner["supply_v"], expect)
        record["runs"].append({"corner": corner["name"], **result})
        bad += len(result["mismatches"])
        print(f"{corner['name']}: {64 - len(result['mismatches'])}/64 match")
    if "--record" in sys.argv[1:]:
        with open(HERE / "results.json", "x") as f:
            f.write(json.dumps(record, indent=2) + "\n")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
