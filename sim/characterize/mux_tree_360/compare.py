#!/usr/bin/env python3
"""Compare the compound-gate and mux-tree s5l_mux4_1 Liberty records (issue #360).

Writes comparison.csv (every delay / output-slew point of both circuits) and
comparison.md (per-arc summary, pin capacitance, leakage per state, and the
largest passing load at SS). All values are SIMULATED and pre-layout.

    python3 compare.py            # write both files
    python3 compare.py --check    # exit 1 if either is stale

The compound circuit is read from the existing library records, which older
klt builds (and at TT an older ngspice) produced. control/control*.json rerun
two of the 49 grid points with today's tools, and comparison.md says how far the
results moved there.
"""
import csv
import hashlib
import io
import json
import pathlib
import statistics
import sys

HERE = pathlib.Path(__file__).resolve().parent
CHAR = HERE.parent
sys.path.insert(0, str(CHAR))
import margin  # noqa: E402  (LIMIT_NS and the Liberty reader)

CELL = "s5l_mux4_1"
CORNERS = {"tt_1p20v_25c": "s5l_tt_1p20v_25c.lib",
           "ff_1p32v_m40c": "s5l_mux4_1.ff_1p32v_m40c.lib",
           "ss_1p08v_125c": "s5l_mux4_1.ss_1p08v_125c.lib"}
PINS = ["A0", "A1", "A2", "A3", "S0", "S1"]
# design/netlists/s5l_mux4_1.spice as committed when the compound records were
# made (commit 4c00ca7 and earlier); 818e959 later changed one header comment.
COMPOUND_NETLIST_SHA256 = "83c6755dffa2e072d0e9e80907beec405a0f15fe849efab8d6998dc33d0a060c"
COMPOUND_BODY_SHA256 = "742090ffc39b14212c29c7b3e55340ea8db2627507c1fc3c7e6ba1b6d2b4a744"


def lib_paths(corner):
    return {"compound": CHAR / "records" / CORNERS[corner],
            "tree": HERE / "records" / f"{CELL}.tree.{corner}.lib"}


def read_json(path):
    return json.loads(path.read_text())


def body_sha(text):
    """sha256 of a netlist with its comment lines removed."""
    lines = [l for l in text.splitlines() if l.strip() and not l.startswith("*")]
    return hashlib.sha256("\n".join(lines).encode()).hexdigest()


def sources():
    """Per (corner, circuit): netlist sha256, klt, ngspice, fleet job; checked against the files."""
    netlist = CHAR.parents[1] / "design" / "netlists" / f"{CELL}.spice"
    out = {}
    for corner in CORNERS:
        old = CHAR / "records" / CORNERS[corner].replace(".lib", ".provenance.json")
        old, lib = read_json(old), lib_paths(corner)["compound"]
        assert hashlib.sha256(lib.read_bytes()).hexdigest() == old["lib_sha256"], f"{lib}: hash"
        job = (old["cells"][CELL]["fleet_job_id"] if "cells" in old
               else f"{len(old['grid_legs'])} legs, see {CORNERS[corner].replace('.lib', '.provenance.json')}")
        ngspice = "ngspice-46" if corner.startswith("tt") else "ngspice-47"
        assert ngspice in json.dumps(old), f"{corner}: engine"
        # a note in the record's klt string (TT: versions varied across resumes) means
        # the run-wide string does not identify this cell's build: carry it whole
        klt = (f"exact build for this cell not recorded; run-wide record: {old['klt']}"
               if "varied" in old["klt"] else old["klt"].split()[0])
        out[corner, "compound"] = (COMPOUND_NETLIST_SHA256, klt, ngspice, job)
        new = read_json(HERE / "records" / f"{CELL}.tree.{corner}.provenance.json")
        lib = lib_paths(corner)["tree"]
        assert hashlib.sha256(lib.read_bytes()).hexdigest() == new["lib_sha256"], f"{lib}: hash"
        tree = HERE / "netlists" / f"{CELL}.spice"
        assert hashlib.sha256(tree.read_bytes()).hexdigest() == new["netlist_file_sha256"]
        assert new["models_lib_sha256"] == old.get("models_lib_sha256", new["models_lib_sha256"])
        assert new["pdk_commit"] == old["pdk_commit"]
        out[corner, "tree"] = (new["netlist_file_sha256"], new["klt"], new["ngspice"], new["fleet_job_id"])
    assert body_sha(netlist.read_text()) == COMPOUND_BODY_SHA256, "compound netlist body changed"
    return out


def load(path):
    """(arcs, pin capacitance pF, leakage pW by state) of CELL in one .lib."""
    lib = margin.parse_liberty(path.read_text())
    assert lib.attrs["time_unit"] == "1ns" and lib.attrs["leakage_power_unit"] == "1pW"
    cell = next(c for c in lib.children if c.name == "cell" and c.args[0] == CELL)
    arcs, cap, grid = {}, {}, None
    for pin in (c for c in cell.children if c.name == "pin"):
        if pin.attrs.get("direction") == "input":
            cap[pin.args[0]] = float(pin.attrs["capacitance"])
        for arc in (c for c in pin.children if c.name == "timing"):
            tabs = {t.name: t for t in arc.children}
            for edge in ("rise", "fall"):
                key = (arc.attrs["related_pin"], edge)
                assert key not in arcs, f"{path}: two arcs for {key}"
                vals = {}
                for kind, name in (("delay", f"cell_{edge}"), ("slew", f"{edge}_transition")):
                    t = tabs[name].attrs
                    axes = (margin._floats(t["index_1"]), margin._floats(t["index_2"]))
                    assert grid in (None, axes), f"{path}: grid differs between tables"
                    grid = axes
                    rows = [margin._floats(r) for r in t["values"]]
                    assert len(rows) == 7 and all(len(r) == 7 for r in rows), f"{path}: not 7x7"
                    vals[kind] = rows
                arcs[key] = vals
    leak = {g.attrs["when"]: float(g.attrs["value"])
            for g in cell.children if g.name == "leakage_power"}
    assert set(arcs) == {(p, e) for p in PINS for e in ("rise", "fall")}, f"{path}: missing arcs"
    assert set(cap) == set(PINS) and len(leak) == 64, f"{path}: missing caps or leakage"
    return {"arcs": arcs, "cap": cap, "leak": leak, "grid": grid}


def passing_load(data):
    """Largest grid load with every arc's delay <= LIMIT_NS at every slew, at
    that load and every smaller one (None if the smallest load already fails)."""
    slews, loads = data["grid"]
    best = None
    for j, load_pf in enumerate(loads):
        if any(a["delay"][i][j] > margin.LIMIT_NS
               for a in data["arcs"].values() for i in range(len(slews))):
            break
        best = load_pf
    return best


def render_controls(control, p):
    p("## Control: compound gate rerun with newer tools\n")
    p("One grid point per run on the batch fleet. The table shows the largest absolute relative "
      "change over the 24 delays and output slews, and over the 64 leakage states. "
      "The timing denominator is the recorded magnitude with a 25 ps floor. "
      "These are observations at two of the 49 grid points; the other 47 have no measured toolchain "
      "bound.\n")
    p("| corner | input slew ns | load pF | delay and slew | leakage | klt | ngspice |")
    p("|---|---|---|---|---|---|---|")
    for rec in control.values():
        # Legacy records only identify klt per file. An aggregate list of
        # builds cannot identify which build produced a given corner.
        common_klt = rec.get("klt", "")
        legacy_klt = common_klt if common_klt and "," not in common_klt else "unrecorded"
        for c in rec["not_obtained"]:
            p(f"| {c} | - | - | not obtained | not obtained | - | - |")
        for c, v in rec["corners"].items():
            p(f"| {c} | {v['input_slew_ns']} | {v['load_pf']} | {v['max_abs_relative_delta']:.2%} "
              f"| {v['max_abs_relative_leakage_delta']:.3%} | {v.get('klt', legacy_klt)} | {v['ngspice']} |")


def render():
    out, rows = io.StringIO(), []
    p = lambda *a: print(*a, file=out)
    data = {c: {k: load(v) for k, v in lib_paths(c).items()} for c in CORNERS}
    p("# s5l_mux4_1: compound gate vs mux tree (SIMULATED, pre-layout)\n")
    p("Generated by `compare.py`; do not edit. `tree / compound` ratios; below 1 the tree is lower.\n")
    p("## Sources\n")
    p("| corner | circuit | netlist file sha256 | klt | ngspice | fleet job |")
    p("|---|---|---|---|---|---|")
    for (c, k), v in sources().items():
        p(f"| {c} | {k} | `{v[0][:16]}` | {v[1]} | {v[2]} | {v[3]} |")
    p("\nNo run of the two circuits is recorded as sharing a klt build. **At tt_1p20v_25c they were "
      "also run on different engines (compound ngspice-46, tree ngspice-47).** The control below "
      "samples what that changes at two grid points.\n")
    control = {n: read_json(HERE / "control" / f"{n}.json") for n in ("control", "control_first")}
    render_controls(control, p)
    for c, d in data.items():
        a, b = d["compound"], d["tree"]
        assert a["grid"] == b["grid"], f"{c}: the two circuits use different grids"
        slews, loads = a["grid"]
        p(f"\n## {c}\n\n### Delay and output slew per arc\n")
        p("Ratio is median (min to max) over the 49 grid points. The ns pair is compound / tree at "
          f"slew {slews[2]} ns, load {loads[3]} pF. Ratios skip points whose compound value is under "
          "25 ps (near-zero or negative delay at the largest slew and smallest load).\n")
        p("| arc | X edge | delay ratio | delay ns | slew ratio | slew ns |")
        p("|---|---|---|---|---|---|")
        for pin in PINS:
            for edge in ("rise", "fall"):
                line = [pin, edge]
                for kind in ("delay", "slew"):
                    x, y = a["arcs"][(pin, edge)][kind], b["arcs"][(pin, edge)][kind]
                    r = [y[i][j] / x[i][j] for i in range(7) for j in range(7) if x[i][j] >= 0.025]
                    line.append(f"{statistics.median(r):.2f} ({min(r):.2f} to {max(r):.2f})")
                    line.append(f"{x[2][3]:.3f} / {y[2][3]:.3f}")
                    rows += [[c, pin, edge, kind, s, l, x[i][j], y[i][j]]
                             for i, s in enumerate(slews) for j, l in enumerate(loads)]
                p("| " + " | ".join(line) + " |")
        p("\n### Input capacitance per pin (pF)\n")
        p("klt takes capacitance at one point, the grid's first slew and load, for both circuits. "
          "The compound rerun is the control at that point with today's tools; the ratio is tree "
          "over rerun. A one-point run at any other grid point moves the capacitance stimulus, so "
          "the mid-grid control's capacitances are not comparable with these.\n")
        p("| pin | compound recorded | compound rerun | tree | tree / rerun |\n|---|---|---|---|---|")
        rerun = control["control_first"]["corners"].get(c)
        for pin in PINS:
            old, new = a["cap"][pin], b["cap"][pin]
            if rerun is None:
                p(f"| {pin} | {old:.5f} | not obtained | {new:.5f} | not comparable |")
                continue
            v = rerun["capacitance"][pin]
            assert v["recorded_pf"] == old
            p(f"| {pin} | {old:.5f} | {v['rerun_pf']:.5f} | {new:.5f} | {new / v['rerun_pf']:.2f} |")
        p("\n### Leakage per input state (pW)\n")
        p("State bits are `A0 A1 A2 A3 S0 S1`.\n\n| state | compound | tree | ratio |\n|---|---|---|---|")
        assert set(a["leak"]) == set(b["leak"])
        bits = lambda w: "".join("0" if t.startswith("!") else "1" for t in w.split("&"))
        for w in sorted(a["leak"], key=bits):
            p(f"| {bits(w)} | {a['leak'][w]:.0f} | {b['leak'][w]:.0f} | {b['leak'][w] / a['leak'][w]:.2f} |")
        for name, f in (("mean", statistics.mean), ("max", max)):
            x, y = f(a["leak"].values()), f(b["leak"].values())
            p(f"| **{name}** | {x:.0f} | {y:.0f} | {y / x:.2f} |")
    p(f"\n## Largest passing load at ss_1p08v_125c (limit {margin.LIMIT_NS} ns)\n")
    top = data["ss_1p08v_125c"]
    for k, d in top.items():
        slews, loads = d["grid"]
        best = passing_load(d)
        text = ("none: the smallest load already fails" if best is None
                else f">= {best} pF (the grid's largest)" if best == loads[-1] else f"{best} pF")
        worst = max((v["delay"][i][j], pin, e, slews[i], loads[j]) for (pin, e), v in d["arcs"].items()
                    for i in range(7) for j in range(7))
        p(f"- **{k}**: {text}. Largest delay on the grid {worst[0]:.4f} ns "
          f"({worst[1]} {worst[2]}, slew {worst[3]}, load {worst[4]}).")
    p("\n## Output slews above 2.5074 ns (all corners)\n")
    over = [(c, k, pin, e, d["grid"][0][i], d["grid"][1][j], v["slew"][i][j])
            for c, ds in data.items() for k, d in ds.items() for (pin, e), v in d["arcs"].items()
            for i in range(7) for j in range(7) if v["slew"][i][j] > margin.LIMIT_NS]
    if not over:
        p("None, for either circuit.")
    else:
        p("| corner | circuit | arc | X edge | input slew ns | load pF | output slew ns |")
        p("|---|---|---|---|---|---|---|")
        for o in over:
            p("| " + " | ".join(str(v) for v in o) + " |")
    table = io.StringIO()
    w = csv.writer(table, lineterminator="\n")
    w.writerow(["corner", "arc", "edge", "quantity", "input_slew_ns", "load_pf", "compound_ns", "tree_ns"])
    w.writerows(rows)
    return {HERE / "comparison.md": out.getvalue(), HERE / "comparison.csv": table.getvalue()}


def main():
    files = render()
    if "--check" in sys.argv[1:]:
        stale = [f.name for f, t in files.items() if not f.is_file() or f.read_text() != t]
        for name in stale:
            print(f"stale: {name}", file=sys.stderr)
        return 1 if stale else 0
    for f, t in files.items():
        f.write_text(t)
    return 0


if __name__ == "__main__":
    sys.exit(main())
