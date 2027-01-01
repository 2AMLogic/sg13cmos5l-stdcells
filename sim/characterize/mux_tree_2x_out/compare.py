#!/usr/bin/env python3
"""Compare the 2x-output mux tree with the compound gate and the 1x tree (issue #377).

Writes comparison.csv (every delay / output-slew point of the three circuits)
and comparison.md. Reads only committed files: no PDK, no SPICE. All values are
SIMULATED and pre-layout. The Liberty reader, the passing-load rule and the
compound/1x provenance checks are those of ../mux_tree_360/compare.py.

    python3 compare.py            # write both files
    python3 compare.py --check    # exit 1 if either is stale
"""
import csv
import hashlib
import importlib.util
import io
import json
import pathlib
import statistics
import sys

HERE = pathlib.Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location(
    "mux_tree_360_compare", HERE.parent / "mux_tree_360" / "compare.py")
base = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(base)

CELL, PINS, LIMIT = base.CELL, base.PINS, base.margin.LIMIT_NS
CORNERS = list(base.CORNERS)
SS = "ss_1p08v_125c"
CIRCUITS = ["compound", "tree 1x", "tree 2x"]
NETLIST = HERE / "netlists" / f"{CELL}.spice"
NETLIST_1X = base.HERE / "netlists" / f"{CELL}.spice"
OUTPUT_DEVICES = {f"XM{k}{i}" for k in "NP" for i in range(10, 14)}
FLOOR_NS = 0.025  # ratios skip reference values under this, as in #360


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def variant_changes(one, two):
    """{device: ((w, ng) in `one`, (w, ng) in `two`)} between two netlist texts.

    Comment lines are ignored. Raises ValueError if anything other than a
    device's w= / ng= tokens differs."""
    def body(text):
        return [l.split() for l in text.splitlines() if l.strip() and not l.startswith("*")]
    a, b = body(one), body(two)
    if len(a) != len(b):
        raise ValueError("netlists have different numbers of lines")
    out = {}
    for x, y in zip(a, b):
        if x == y:
            continue
        strip = lambda t: [v for v in t if not v.startswith(("w=", "ng="))]
        if strip(x) != strip(y):
            raise ValueError(f"more than width and fingers differ: {' '.join(x)}")
        size = lambda t: tuple(v.split("=")[1] for v in t if v.startswith(("w=", "ng=")))
        out[x[0]] = (size(x), size(y))
    return out


def check_variant():
    changes = variant_changes(NETLIST_1X.read_text(), NETLIST.read_text())
    expect = {d: ((("740n", "1"), ("1480n", "2")) if d[2] == "N" else (("1120n", "1"), ("2240n", "2")))
              for d in OUTPUT_DEVICES}
    if changes != expect:
        raise ValueError(f"variant netlist is not the 1x tree with a doubled output stage: {changes}")


def lib_paths(corner):
    old = base.lib_paths(corner)
    return {"compound": old["compound"], "tree 1x": old["tree"],
            "tree 2x": HERE / "records" / f"{CELL}.tree2x.{corner}.lib"}


def check_conditions(path, corner):
    """Raise ValueError unless the .lib at `path` declares the corner, voltage
    and temperature of this study's request for `corner`. A file name and a
    matching hash do not show which run produced the tables. (nom_process is 1
    at every corner, so the process shows only in the condition's name.)"""
    want = json.loads((HERE / "requests" / f"{corner.split('_')[0]}.request.json").read_text())["corner"]
    lib = base.margin.parse_liberty(path.read_text())
    named = [g for g in lib.children if g.name == "operating_conditions" and g.args == [corner]]
    declared = (lib.attrs.get("default_operating_conditions"), len(named),
                *(float(lib.attrs[k]) for k in ("nom_voltage", "nom_temperature")),
                *(float(g.attrs[k]) for g in named for k in ("voltage", "temperature")))
    volt, temp = float(want["supply_v"]), float(want["temperature_c"])
    if want["name"] != corner or declared != (corner, 1, volt, temp, volt, temp):
        raise ValueError(f"{path}: not a {corner} library ({volt} V, {temp} C); declares {declared}")


def engine_note(src):
    """The recorded ngspice version of every circuit at every corner."""
    return "; ".join(f"{c}: " + ", ".join(f"{k} {src[c, k][3]}" for k in CIRCUITS) for c in CORNERS)


def sources():
    """Per (corner, circuit): netlist sha256, klt, runner klt, ngspice, PDK commit, fleet jobs."""
    out = {}
    old = base.sources()  # verifies the compound and 1x records against their files
    for c in CORNERS:
        new = json.loads((HERE / "records" / f"{CELL}.tree2x.{c}.provenance.json").read_text())
        assert sha(lib_paths(c)["tree 2x"]) == new["lib_sha256"], f"{c}: lib hash"
        assert sha(NETLIST) == new["netlist_file_sha256"], f"{c}: netlist hash"
        request = HERE / "requests" / f"{c.split('_')[0]}.request.json"
        assert sha(request) == new["request_sha256"], f"{c}: request hash"
        one = json.loads((base.HERE / "records" / f"{CELL}.tree.{c}.provenance.json").read_text())
        assert (new["pdk_commit"], new["models_lib_sha256"]) == (one["pdk_commit"], one["models_lib_sha256"])
        for name, key, runner in (("compound", "compound", "not restated here"),
                                  ("tree 1x", "tree", one["runner_klt"])):
            n, klt, ngspice, job = old[c, key]
            out[c, name] = (n, klt, runner, ngspice, one["pdk_commit"], job)
        out[c, "tree 2x"] = (new["netlist_file_sha256"], new["klt"], new["runner_klt"], new["ngspice"],
                             new["pdk_commit"], new["fleet_job_id"])
    return out


def cells(values):
    return [(i, j) for i in range(len(values)) for j in range(len(values[0]))]


def ratio(x, y):
    """'median (min to max)' of y / x over points whose x is at least FLOOR_NS."""
    r = [y[i][j] / x[i][j] for i, j in cells(x) if x[i][j] >= FLOOR_NS]
    return f"{statistics.median(r):.2f} ({min(r):.2f} to {max(r):.2f})"


def worst(data, kind):
    """(value, pin, edge, slew, load) of the largest `kind` over all arcs."""
    slews, loads = data["grid"]
    return max((v[kind][i][j], p, e, slews[i], loads[j])
               for (p, e), v in data["arcs"].items() for i, j in cells(v[kind]))


def slews_over(data):
    """[(corner, circuit, pin, edge, input slew, load, output slew)] above LIMIT."""
    return [(c, k, p, e, d["grid"][0][i], d["grid"][1][j], v["slew"][i][j])
            for c, ds in data.items() for k, d in ds.items() for (p, e), v in d["arcs"].items()
            for i, j in cells(v["slew"]) if v["slew"][i][j] > LIMIT]


def passing_text(data):
    best, top = base.passing_load(data), data["grid"][1][-1]
    if best is None:
        return "none: the smallest load already fails"
    return f">= {best} pF (the grid's largest)" if best == top else f"{best} pF"


def placement_note(record):
    generator = record["generator"]
    library = record["settings"]["library"]
    upstream = record["settings"]["upstream"]
    return (f"Vendored generator `{generator['repo']}@{generator['commit'][:8]}` (`reuse.lock.json`). "
            f"The [library settings](placement/{library['source']}) use rail taps from `{library['origin']}`. "
            "Both sets use the cell and optional `stage_order` from the "
            f"[upstream MUX4 config](placement/{upstream['source']}). "
            "These trials predate the tap-column layout.")


def render():
    out, rows = io.StringIO(), []
    p = lambda *a: print(*a, file=out)
    check_variant()
    src = sources()
    for c in CORNERS:
        for path in lib_paths(c).values():
            check_conditions(path, c)
    data = {c: {k: base.load(v) for k, v in lib_paths(c).items()} for c in CORNERS}
    func = json.loads((HERE / "functional" / "results.json").read_text())
    assert func["netlist_sha256"] == sha(NETLIST), "functional check ran on another netlist"

    p("# s5l_mux4_1: compound gate vs 1x and 2x-output mux trees (SIMULATED, pre-layout)\n")
    p("Generated by `compare.py`; do not edit. `tree 1x` is the #360 netlist; `tree 2x` doubles its "
      "eight output-stage devices. No value here is measured, and none includes layout parasitics.\n")
    p("## Summary\n")
    p("| | " + " | ".join(CIRCUITS) + " |\n|---|---|---|---|")
    row = lambda name, f: p("| " + name + " | " + " | ".join(f(k) for k in CIRCUITS) + " |")
    row(f"every SS arc delay <= {LIMIT} ns up to {data[SS]['tree 2x']['grid'][1][-1]} pF",
        lambda k: "yes" if base.passing_load(data[SS][k]) == data[SS][k]["grid"][1][-1] else "**no**")
    row("largest passing SS load", lambda k: passing_text(data[SS][k]))
    row("largest SS delay, ns", lambda k: f"{worst(data[SS][k], 'delay')[0]:.4f}")
    row("largest SS output slew, ns", lambda k: f"{worst(data[SS][k], 'slew')[0]:.4f}")
    over = slews_over(data)
    row(f"output-slew points above {LIMIT} ns, all corners",
        lambda k: str(sum(o[1] == k for o in over)))
    for c in CORNERS:
        row(f"mean leakage pW, {c}", lambda k: f"{statistics.mean(data[c][k]['leak'].values()):.0f}")
    p("\n## Sources\n")
    p("| corner | circuit | netlist file sha256 | klt | runner klt | ngspice | PDK commit | fleet jobs |")
    p("|---|---|---|---|---|---|---|---|")
    for (c, k), v in src.items():
        p(f"| {c} | {k} | `{v[0][:16]}` | {v[1]} | {v[2]} | {v[3]} | `{v[4][:8]}` | {v[5]} |")
    p("\n**Toolchain mismatch:** the three circuits were not characterized with one klt build. "
      f"Recorded engines: {engine_note(src)}. "
      "`../mux_tree_360/comparison.md` bounds the compound drift at two grid points only; no control "
      "bounds the 1x-to-2x tool drift.\n")
    p("## Function\n")
    p(f"Tree 2x, 64 input states per corner, {func['ngspice']}, DC operating points "
      "(`functional/results.json`):\n")
    p("| corner | matching states | lowest high / VDD | highest low / VDD |\n|---|---|---|---|")
    for r in func["runs"]:
        p(f"| {r['corner']} | {r['states'] - len(r['mismatches'])}/{r['states']} "
          f"| {r['min_high_over_vdd']} | {r['max_low_over_vdd']} |")

    for c, d in data.items():
        assert d["compound"]["grid"] == d["tree 1x"]["grid"] == d["tree 2x"]["grid"], f"{c}: grids"
        slews, loads = d["compound"]["grid"]
        p(f"\n## {c}\n")
        for kind, title in (("delay", "Delay"), ("slew", "Output slew")):
            p(f"### {title} per arc\n")
            p("Ratios are median (min to max) over the grid points whose reference value is at least "
              f"{FLOOR_NS} ns. The ns triple is compound / 1x / 2x at slew {slews[2]} ns, load "
              f"{loads[3]} pF. Every grid point is in `comparison.csv`.\n")
            p("| arc | X edge | 2x / compound | 2x / 1x | ns | largest 2x ns |\n|---|---|---|---|---|---|")
            for pin in PINS:
                for edge in ("rise", "fall"):
                    x, y, z = (d[k]["arcs"][(pin, edge)][kind] for k in CIRCUITS)
                    p(f"| {pin} | {edge} | {ratio(x, z)} | {ratio(y, z)} "
                      f"| {x[2][3]:.3f} / {y[2][3]:.3f} / {z[2][3]:.3f} | {max(map(max, z)):.4f} |")
                    rows += [[c, pin, edge, kind, s, l, x[i][j], y[i][j], z[i][j]]
                             for i, s in enumerate(slews) for j, l in enumerate(loads)]
            p("")
        p("### Input capacitance per pin (pF)\n")
        p("klt takes it at the grid's first slew and load for all three.\n")
        p("| pin | compound | tree 1x | tree 2x | 2x / compound | 2x / 1x |\n|---|---|---|---|---|---|")
        for pin in PINS:
            x, y, z = (d[k]["cap"][pin] for k in CIRCUITS)
            p(f"| {pin} | {x:.5f} | {y:.5f} | {z:.5f} | {z / x:.2f} | {z / y:.2f} |")
        p("\n### Leakage per input state (pW)\n")
        p("State bits are `A0 A1 A2 A3 S0 S1`.\n")
        p("| state | compound | tree 1x | tree 2x | 2x / compound | 2x / 1x |\n|---|---|---|---|---|---|")
        a, b, z = (d[k]["leak"] for k in CIRCUITS)
        assert set(a) == set(b) == set(z)
        bits = lambda w: "".join("0" if t.startswith("!") else "1" for t in w.split("&"))
        for w in sorted(a, key=bits):
            p(f"| {bits(w)} | {a[w]:.0f} | {b[w]:.0f} | {z[w]:.0f} | {z[w] / a[w]:.2f} | {z[w] / b[w]:.2f} |")
        for name, f in (("mean", statistics.mean), ("max", max)):
            x, y, v = (f(t.values()) for t in (a, b, z))
            p(f"| **{name}** | {x:.0f} | {y:.0f} | {v:.0f} | {v / x:.2f} | {v / y:.2f} |")

    p(f"\n## SS: largest passing load and largest delay (limit {LIMIT} ns)\n")
    for k in CIRCUITS:
        v = worst(data[SS][k], "delay")
        p(f"- **{k}**: {passing_text(data[SS][k])}. Largest delay {v[0]:.4f} ns "
          f"({v[1]} {v[2]}, slew {v[3]}, load {v[4]}).")
    p(f"\n## Output slews above {LIMIT} ns (every one, all corners and circuits)\n")
    if over:
        p("| corner | circuit | arc | X edge | input slew ns | load pF | output slew ns |")
        p("|---|---|---|---|---|---|---|")
        for o in over:
            p("| " + " | ".join(str(v) for v in o) + " |")
    else:
        p("None.")

    p("\n## Placement (scratch only; DRC and LVS were NOT run)\n")
    placement = json.loads((HERE / "placement" / "results.json").read_text())
    trials = placement["trials"]
    p(placement_note(placement) + "\n")
    p("| settings | circuit | stage_order | result |\n|---|---|---|---|")
    for t in trials:
        result = f"placed, {t['width_nm'] / 1000} um wide" if t["placed"] else f"`{t['diagnostic']}`"
        p(f"| {t['settings']} | tree {t['circuit']} | {'yes' if t['stage_order'] else 'no'} | {result} |")
    diffs = next(t for t in trials if t["circuit"] == "2x")["netlist_differences"]
    if diffs:
        p("\nConnectivity and total widths of the generator's 2x devices match the simulated netlist. "
          "Finger counts differ on these devices:\n")
        p("| device | width nm | generator fingers | simulated fingers |\n|---|---|---|---|")
        for f in diffs:
            p(f"| {f['device']} | {f['width_nm']} | {f['generator_fingers']} | {f['simulated_fingers']} |")

    table = io.StringIO()
    w = csv.writer(table, lineterminator="\n")
    w.writerow(["corner", "arc", "edge", "quantity", "input_slew_ns", "load_pf",
                "compound_ns", "tree_1x_ns", "tree_2x_ns"])
    w.writerows(rows)
    return {HERE / "comparison.md": out.getvalue(), HERE / "comparison.csv": table.getvalue()}


def main(argv):
    files = render()
    if "--check" in argv:
        stale = [f.name for f, t in files.items() if not f.is_file() or f.read_text() != t]
        for name in stale:
            print(f"stale: {name}", file=sys.stderr)
        return 1 if stale else 0
    for f, t in files.items():
        f.write_text(t)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
