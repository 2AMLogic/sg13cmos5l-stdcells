#!/usr/bin/env python3
"""Transistor-level truth table of s5l_mux4_1, all 64 input states (issue #360).

One local ngspice run per (circuit, corner) solves a DC operating point for
every combination of the six inputs and reads X. Expected values come
from the cell's function in design/cells.json. An output is logic 1 above 90 %
of the supply, logic 0 below 10 %, and a mismatch in between. SIMULATED,
never measured; pre-layout.

    PDK_ROOT=<dir holding ihp-sg13cmos5l> python3 check_functional.py [--record]

`--record` writes results.json beside this script (refuses to overwrite).
Exit status: 0 every state of every run matches, 1 otherwise.
"""
import hashlib
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[3]
CIRCUITS = {"tree": HERE.parent / "netlists" / "s5l_mux4_1.spice",
            "compound": ROOT / "design" / "netlists" / "s5l_mux4_1.spice"}
INPUTS = ["A0", "A1", "A2", "A3", "S0", "S1"]  # .subckt port order

# The shared Liberty grammar with its pin-name check, and the shared evaluator.
sys.path.insert(0, str(ROOT / "design"))
sys.path.insert(0, str(ROOT / "rtl"))
from gen_models import parse  # noqa: E402
from gen_netlists import evaluate  # noqa: E402


def function():
    cells = json.loads((ROOT / "design" / "cells.json").read_text())["cells"]
    cell = next(c for c in cells if c["name"] == "s5l_mux4_1")
    text = cell["outputs"]["X"]
    node = parse(text, cell["inputs"])
    return text, lambda state: int(evaluate(node, state))


def states():
    return [{n: (i >> (5 - k)) & 1 for k, n in enumerate(INPUTS)} for i in range(64)]


def grade_voltages(values, vdd, expect):
    """Grade the 64 X voltages in state order using strict 90 % / 10 % cutoffs."""
    inputs = states()
    mismatches, highs, lows = [], [], []
    for state, v in zip(inputs, values, strict=True):
        want = expect(state)
        if want:
            highs.append(v / vdd)
            matches = v > 0.9 * vdd
        else:
            lows.append(v / vdd)
            matches = v < 0.1 * vdd
        if not matches:
            mismatches.append({"state": state, "expected": want, "x_v": v})
    return {"states": len(inputs), "mismatches": mismatches,
            "min_high_over_vdd": round(min(highs), 4), "max_low_over_vdd": round(max(lows), 4)}


def deck(netlist, corner, models, osdi):
    vdd = corner["supply_v"]
    out = [f"* s5l_mux4_1 truth table, {corner['name']}",
           f".lib {models} {corner['process']}", f".temp {corner['temperature_c']}",
           f".include {netlist}", f"Vdd vdd 0 DC {vdd}"]
    out += [f"V{name} {name} 0 DC 0" for name in INPUTS]
    out += [f"Xdut {' '.join(INPUTS)} X vdd 0 s5l_mux4_1", ".control", f"pre_osdi {osdi}"]
    for state in states():
        out += [f"alter V{name} dc = {state[name] * vdd}" for name in INPUTS]
        out += ["op", "print v(X)"]
    return "\n".join(out + [".endc", ".end"]) + "\n"


def run(netlist, corner, pdk):
    with tempfile.TemporaryDirectory() as tmp:
        cir = pathlib.Path(tmp) / "tb.cir"
        cir.write_text(deck(netlist, corner, pdk / "libs.tech/ngspice/models/cornerMOSlv.lib",
                            pdk / "libs.tech/ngspice/osdi/psp103.osdi"))
        p = subprocess.run(["ngspice", "-b", str(cir)], cwd=tmp, capture_output=True, text=True,
                           env=dict(os.environ, OMP_NUM_THREADS="1"))
    values = [float(v) for v in re.findall(r"^v\(x\)\s*=\s*(\S+)", p.stdout, re.M | re.I)]
    if len(values) != 64:
        raise RuntimeError(f"ngspice returned {len(values)}/64 values:\n{p.stdout}\n{p.stderr}")
    return values


def main():
    pdk = pathlib.Path(os.environ["PDK_ROOT"]) / "ihp-sg13cmos5l"
    text, expect = function()
    ngspice = re.search(r"ngspice-\d+", subprocess.run(
        ["ngspice", "--version"], capture_output=True, text=True).stdout)[0]
    record = {"label": "SIMULATED (never measured); pre-layout; append-only", "issue": 360,
              "function": text, "analysis": "64 DC operating points", "ngspice": ngspice,
              "models_lib_sha256": hashlib.sha256(
                  (pdk / "libs.tech/ngspice/models/cornerMOSlv.lib").read_bytes()).hexdigest(),
              "runs": []}
    bad = 0
    for name in ("tt", "ff", "ss"):
        corner = json.loads((HERE.parent.parent / "requests" / f"{name}.request.json").read_text())["corner"]
        for circuit, netlist in CIRCUITS.items():
            result = grade_voltages(run(netlist, corner, pdk), corner["supply_v"], expect)
            record["runs"].append({
                "circuit": circuit, "corner": corner["name"],
                "netlist_sha256": hashlib.sha256(netlist.read_bytes()).hexdigest(),
                **result})
            bad += len(result["mismatches"])
            print(f"{corner['name']} {circuit}: {64 - len(result['mismatches'])}/64 match")
    if "--record" in sys.argv[1:]:
        with open(HERE / "results.json", "x") as f:
            f.write(json.dumps(record, indent=2) + "\n")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
