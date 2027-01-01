#!/usr/bin/env python3
"""Unit-width study (issue #359): what smaller unit devices save, and cost.

Changes only `process.unit_n_nm` / `unit_p_nm`, in memory, and writes every
view into a new record directory. No committed netlist, GDS, LEF, Liberty
record, config value or spec row is read for writing. Every number is
SIMULATED or a synthesis result, never measured.

    source .cache/env.sh
    python3 flow/sizing_study/run_study.py prepare   RECORD   # placement, netlists, LEF, requests
    klt characterize RECORD/pairs/<N>x<P>/tt.request.json ...  # once per pair (README.md)
    python3 flow/sizing_study/run_study.py benchmark RECORD   # map and time each set x pair
    python3 flow/sizing_study/run_study.py report    RECORD   # RECORD.md and study.json
    python3 flow/sizing_study/run_study.py check     RECORD   # replay the evidence
    python3 flow/sizing_study/run_study.py rerun     RECORD SET_<N>x<P> NEW_DIR   # repeat one comparison

RECORD must be a directory inside this checkout. `prepare` refuses an existing one.
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import itertools
import json
import math
import re
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for _p in ("layout", "design", "sim/characterize", "flow/benchmark"):
    sys.path.insert(0, str(ROOT / _p))

import gen_netlists as gn  # noqa: E402
import gen_requests as gr  # noqa: E402
import margin  # noqa: E402
import run_benchmark as rb  # noqa: E402

#: (NMOS, PMOS) unit widths in nm. The first is the committed sizing.
PAIRS = [(740, 1120), (500, 800), (370, 560), (300, 450)]
#: Named comparisons: the cells of a set are those placing at all of its pairs.
#: C has one denominator for all four widths; A and B are supplementary.
SETS = {
    "C": PAIRS,
    "A": [(740, 1120), (500, 800), (370, 560)],
    "B": [(740, 1120), (370, 560), (300, 450)],
}
BASE_PAIR = PAIRS[0]
COMMITTED_TT = "sim/characterize/records/s5l_tt_1p20v_25c.lib"
TARGETS = (1.20, 1.00)
FULL_RECORD = ROOT / "flow/benchmark/records/20261228-0770e09"


def key(pair) -> str:
    return f"{pair[0]}x{pair[1]}"


def label(pair) -> str:
    return f"{pair[0]}/{pair[1]}"


def catalog() -> list[dict]:
    return json.loads((ROOT / "design/cells.json").read_text())["cells"]


def process_for(pair) -> dict:
    return dict(gn.process(), unit_n_nm=pair[0], unit_p_nm=pair[1])


# ---------------------------------------------------------------- prepare
def layout_config(name, pair, original):
    import gen_layouts as gl

    config = gl.build_config([name])
    config["process"] = process_for(pair)
    if original:
        # The 2824b9f study predates both the NAND redraw and tap columns.
        config.pop("sizing", None)
        config["process"].pop("output_stage_sizing", None)
        for key in ("tap_column_nm", "cell_width_step_nm", "nwell_to_edges"):
            config["layout"].pop(key, None)
        config["layout"]["rules"].pop("tap_implant_enc_nm", None)
    return config


def place(pair, gds: Path, original: bool) -> dict:
    """Every catalog cell, one at a time, through the pinned layout engine and
    the LEF builder: {cell: {"width_um"} or {"refusal"}}."""
    import gen_layouts as gl  # needs `klayout`, as does gen_lef
    import gen_lef

    rows, result = {}, {}
    gds.mkdir(parents=True)
    for cell in catalog():
        name = cell["name"]
        config = layout_config(name, pair, original)
        try:
            files = gl.engine.generate(config)
            one = gds / name
            one.mkdir()
            (one / f"{name}.gds").write_bytes(files[f"{name}.gds"])
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                try:
                    lef = gen_lef.generate(one).decode()
                except ValueError as error:
                    raise ValueError(f"gen_lef: {error}: {err.getvalue().strip()}")
            width = float(re.search(rf"MACRO {name}\n.*?SIZE ([\d.]+) BY", lef, re.S).group(1))
            rows[name] = one / f"{name}.gds"
            result[name] = {"width_um": width}
        except (gl.engine.PlaceError, ValueError) as error:
            result[name] = {"refusal": f"{type(error).__name__}: {error}"}
    return result


def finger_differences(cell: dict, pair, netlist: str, original: bool) -> list[dict]:
    """Devices whose `ng` in the characterized netlist differs from the drawn one."""
    import gen_layouts as gl

    config = layout_config(cell["name"], pair, original)
    net = gl.engine.gn
    drawn = net.build(cell, config["process"], net.contact_floor_nm(config["layout"]),
                      net.output_stage_units(config, cell)).devices
    spice = []
    for m in re.finditer(r"^XM([NP])\d+ (\S+) (\S+) (\S+) \S+ \S+ w=(\d+)n l=\S+ ng=(\d+)", netlist, re.M):
        spice.append((m[1].lower(), m[2], m[3], m[4], int(m[5]), int(m[6])))
    a, b = sorted(spice), sorted(drawn)
    if [d[:5] for d in a] != [d[:5] for d in b]:
        raise SystemExit(f"{cell['name']} at {label(pair)}: netlist and layout devices differ beyond ng")
    return [{"kind": x[0], "gate": x[2], "w_nm": x[4], "netlist_ng": x[5], "layout_ng": y[5]}
            for x, y in zip(a, b) if x[5] != y[5]]


def placing_sets(placement: dict) -> dict:
    """{set: the cells that place at all of its pairs}."""
    return {name: [c["name"] for c in catalog() if all("width_um" in placement[key(p)][c["name"]] for p in pairs)]
            for name, pairs in SETS.items()}


def requested_cells(placement: dict, pair) -> list[str]:
    """The cells a pair's characterization request names. Derived from placement,
    so it does not move when `restrict` shrinks the sets."""
    wanted = {c for name, cells in placing_sets(placement).items() if pair in SETS[name] for c in cells}
    return [c["name"] for c in catalog() if c["name"] in wanted]


def pair_netlists(pair, used: list[str]) -> dict:
    # Sizing selectors refer to the full catalog, including cells outside the
    # study. Apply them in that context before taking the requested netlists.
    config = dict(gn.build_config(), process=process_for(pair))
    files = gn.engine.generate(config, config_name=gn.CONFIG_NAME)
    return {f"{cell}.spice": files[f"{cell}.spice"] for cell in used}


def tt_request(pair) -> dict:
    request = gr.build("tt")
    request["library"] = {"name": f"s5l_{key(pair)}_{request['corner']['name']}"}
    return request


def pair_request(record: Path, pair, used: list[str]) -> str:
    k = key(pair)
    request = tt_request(pair)
    request["_comment"] = (f"Issue #359 unit widths {label(pair)} nm: subset NLDM characterization at TT. "
                           "SIMULATED, never measured.")
    request["cells"] = [e for e in request["cells"] if e["name"] in used]
    for entry in request["cells"]:
        entry["netlist"] = f"netlists/{entry['name']}.spice"
    rel = "../" * len((record / "pairs" / k).relative_to(ROOT).parts)
    request["output"] = {"outdir": f"{rel}flow/build/sizing/{record.name}/{k}", "lib": "tt.lib"}
    return json.dumps(request, indent=2) + "\n"


def physical(scratch: Path, original: bool) -> dict:
    """Every physical claim of a study, from the pinned layout engine and netlist
    generator alone (never from a record): placement and cell widths, finger-count
    differences and each pair's subset LEF. `prepare` writes these and `check`
    regenerates them. Needs `klayout`."""
    import gen_lef

    cells = {c["name"]: c for c in catalog()}
    placement = {key(p): place(p, scratch / key(p), original) for p in PAIRS}
    fingers, lefs = {}, {}
    for pair in PAIRS:
        k = key(pair)
        used = requested_cells(placement, pair)
        gds = scratch / f"{k}-subset"
        gds.mkdir()
        for c in used:
            shutil.copyfile(scratch / k / c / f"{c}.gds", gds / f"{c}.gds")
        with contextlib.redirect_stdout(io.StringIO()):
            lefs[k] = gen_lef.generate(gds)
        netlists = pair_netlists(pair, used)
        fingers[k] = {}
        for name in used:
            differences = finger_differences(cells[name], pair, netlists[f"{name}.spice"], original)
            if differences:
                fingers[k][name] = differences
    return {"placement": placement, "finger_differences": fingers, "lef": lefs}


def replay_physical(*, original=False) -> dict:
    with tempfile.TemporaryDirectory(prefix="sizing-", dir=ROOT / "flow/build") as scratch:
        return physical(Path(scratch), original)


def prepare(record: Path) -> None:
    record.mkdir(parents=True)
    built = replay_physical()
    placement = built["placement"]
    sets = {name: {"pairs": [key(p) for p in SETS[name]], "cells": placing}
            for name, placing in placing_sets(placement).items()}
    study = {"layout": "tap-column", "pairs": [list(p) for p in PAIRS], "sets": sets, "placement": placement,
             "characterized": {}, "finger_differences": built["finger_differences"]}
    for pair in PAIRS:
        k = key(pair)
        used = requested_cells(placement, pair)
        study["characterized"][k] = used
        pdir = record / "pairs" / k
        (pdir / "netlists").mkdir(parents=True)
        for fname, text in pair_netlists(pair, used).items():
            (pdir / "netlists" / fname).write_text(text)
            if pair == BASE_PAIR and text != (ROOT / "design/netlists" / fname).read_text():
                raise SystemExit(f"{fname}: the baseline pair does not reproduce the committed netlist")
        (pdir / "cells.lef").write_bytes(built["lef"][k])
        (pdir / "tt.request.json").write_text(pair_request(record, pair, used))
    (record / "study.json").write_text(json.dumps(study, indent=2) + "\n")
    for name, s in sets.items():
        print(name, len(s["cells"]), " ".join(c[4:] for c in s["cells"]))


def grid_problems(lib: margin.Group, request: dict) -> list[str]:
    """Where a library falls short of the request's grid: every delay and
    transition table on exactly its slews and loads, and all four tables for
    every input-to-output arc of each requested cell present."""
    grid = request["grid"]
    axes = (grid["input_transition_ns"], grid["output_load_pf"])
    kinds = ("cell_rise", "cell_fall", "rise_transition", "fall_transition")
    wanted = {e["name"]: e["pins"] for e in request["cells"]}
    templates = {g.args[0]: (g.attrs.get("variable_1"), g.attrs.get("variable_2"))
                 for g in lib.children if g.name == "lu_table_template"}
    problems = []
    if lib.attrs.get("time_unit") != "1ns" or lib.attrs.get("capacitive_load_unit") != ["1", "pf"]:
        problems.append("units are not 1 ns and 1 pF")
    for cell in (g for g in lib.children if g.name == "cell"):
        name = cell.args[0]
        arcs = set()
        for pin in (g for g in cell.children if g.name == "pin"):
            for arc in (g for g in pin.children if g.name == "timing"):
                related = arc.attrs.get("related_pin", "")
                arcs.add((pin.args[0], related))
                tables = {t.name: t for t in arc.children}
                for kind in kinds:
                    where = f"{name} {pin.args[0]}<-{related} {kind}"
                    table = tables.get(kind)
                    if table is None:
                        problems.append(f"{where}: table is missing")
                        continue
                    found = tuple(margin._floats(table.attrs.get(i, "")) for i in ("index_1", "index_2"))
                    rows = [margin._floats(r) for r in table.attrs.get("values", [])]
                    if (found != axes or len(rows) != len(axes[0]) or any(len(r) != len(axes[1]) for r in rows)
                            or templates.get(" ".join(table.args)) != ("input_net_transition",
                                                                      "total_output_net_capacitance")):
                        problems.append(f"{where}: not the requested slew x load grid")
        pins = wanted.get(name, [])
        expected = {(o["name"], i["name"]) for o in pins if o["direction"] == "output"
                    for i in pins if i["direction"] == "input"}
        problems += [f"{name} {o}<-{i}: timing arc is missing" for o, i in sorted(expected - arcs)]
    return problems


def same_function(actual: str | None, expected: str, inputs: list[str]) -> bool:
    """Compare truth tables in the catalog's Liberty expression grammar."""
    if not actual or rb.shared.function_identifiers(actual) != set(inputs):
        return False
    try:
        expression = gn.parse(actual)
    except ValueError:
        return False
    reference = gn.parse(expected)
    for bits in itertools.product((0, 1), repeat=len(inputs)):
        state = dict(zip(inputs, bits))
        if gn.evaluate(expression, state) != gn.evaluate(reference, state):
            return False
    return True


def check_library_pins(path: Path, lib: margin.Group, request: dict) -> None:
    """Check the pins and functions as the mapper reads them, before using any timing."""
    mapped = rb.shared.liberty_cells(path)
    timed = [cell for cell in lib.children if cell.name == "cell"]
    if sorted(mapped) != sorted(cell.args[0] for cell in timed):
        raise SystemExit(f"{path}: the timing and mapping readers disagree on the Liberty cells")
    requested = {c["name"]: c["pins"] for c in request["cells"]}
    for cell in timed:
        name = cell.args[0]
        if name not in requested:
            raise SystemExit(f"{path}: {name} is outside the characterization catalog")
        pins = mapped[name]["pins"]
        declared = {p.args[0]: (p.attrs.get("direction"), p.attrs.get("function"))
                    for p in cell.children if p.name == "pin"}
        if declared != {p: (v["direction"], v["function"]) for p, v in pins.items()}:
            raise SystemExit(f"{path}: the timing and mapping readers disagree on the pins of {name}")
        expected = requested[name]
        directions = {p["name"]: p["direction"] for p in expected}
        if {p: v["direction"] for p, v in pins.items()} != directions:
            raise SystemExit(f"{path}: {name} pin names or directions differ from the request")
        inputs = [p["name"] for p in expected if p["direction"] == "input"]
        for pin in expected:
            if pin["direction"] == "output":
                function = pins[pin["name"]]["function"]
                if not same_function(function, pin["function"], inputs):
                    raise SystemExit(f"{path}: {name}.{pin['name']} function {function!r} "
                                     f"differs from requested {pin['function']!r}")


def read_library(record: Path, pair, filename: str = "tt.lib") -> margin.Group:
    """Validate the corner, logic and timing tables against the generated request."""
    path = record / "pairs" / key(pair) / filename
    data = path.read_bytes()
    lib = margin.parse_liberty(data.decode())
    request = tt_request(pair)
    name = request["library"]["name"]
    committed = pair == BASE_PAIR and filename == "tt.lib" and data == (ROOT / COMMITTED_TT).read_bytes()
    if not committed and lib.args != [name]:
        raise SystemExit(f"{path}: expected library {name}, found {lib.args}")

    corner = request["corner"]
    conditions = [g for g in lib.children if g.name == "operating_conditions"]
    if (lib.attrs.get("default_operating_conditions") != corner["name"]
            or len(conditions) != 1 or conditions[0].args != [corner["name"]]):
        raise SystemExit(f"{path}: expected single operating corner {corner['name']}")
    for field, expected in (("process", 1), ("temperature", corner["temperature_c"]),
                            ("voltage", corner["supply_v"])):
        for attrs, attr in ((lib.attrs, f"nom_{field}"), (conditions[0].attrs, field)):
            value = attrs.get(attr)
            try:
                actual = float(value)
            except (TypeError, ValueError):
                actual = None
            if actual != expected:
                raise SystemExit(f"{path}: expected {attr} = {expected} for {corner['name']}, found {value}")
    if problems := grid_problems(lib, request):
        raise SystemExit(f"{path}: {len(problems)} table problem(s), first: {problems[0]}")
    check_library_pins(path, lib, request)
    return lib


def subsets(record: Path, study: dict) -> dict:
    """The study's cell lists, derived from the requested cells and the Liberty
    files alone (never from a list an earlier `restrict` shrank)."""
    requested = {key(p): requested_cells(study["placement"], p) for p in PAIRS}
    have = {key(p): {pt.cell for pt in margin.compute(read_library(record, p))[0]} for p in PAIRS}
    return {
        "sets": {name: {"pairs": [key(p) for p in SETS[name]],
                        "cells": [c for c in placing if all(c in have[key(p)] for p in SETS[name])],
                        "placing": placing}
                 for name, placing in placing_sets(study["placement"]).items()},
        "characterized": {k: [c for c in cells if c in have[k]] for k, cells in requested.items()},
        "not_characterized": {k: [c for c in cells if c not in have[k]] for k, cells in requested.items()},
    }


def restrict(record: Path) -> None:
    """When the fleet did not finish every cell: shrink each set to the cells
    characterized at all of its pairs, and record what was dropped."""
    study = json.loads((record / "study.json").read_text())
    study.update(subsets(record, study))
    (record / "study.json").write_text(json.dumps(study, indent=2) + "\n")
    for name, s in study["sets"].items():
        print(name, len(s["cells"]), "of", len(s["placing"]), " ".join(c[4:] for c in s["cells"]))


# ---------------------------------------------------------------- benchmark
def bench_config(record: Path, study: dict, set_name: str, k: str) -> dict:
    cells = study["sets"][set_name]["cells"]
    counterpart = {c["name"]: c["pdk_counterpart"] for c in catalog()}
    base = json.loads((ROOT / "flow/benchmark/config.json").read_text())
    pdir = (record / "pairs" / k).relative_to(ROOT)
    return {
        "designs": base["designs"],
        "pdk": base["pdk"],
        "legs": {
            "project": {"liberty": str(pdir / "tt.lib"), "lef": [str(pdir / "cells.lef")], "allowlist": cells},
            "pdk_restricted": {"library": "pdk", "allowlist": sorted(counterpart[c] for c in cells)},
        },
        "comparisons": [["project", "pdk_restricted"]],
        "area_mode": base["area_mode"],
        "constraints": base["constraints"],
    }


def report_runner(summary: dict):
    """The pinned runner that words this comparison's report. Schema 3 comparisons predate
    switching energy, which the current renderer requires (spec/decision-records/0012)."""
    if summary["schema_version"] != rb.shared.PROOF_SCHEMA_VERSION:
        return rb.shared
    spec = importlib.util.spec_from_file_location(
        "sg13g2_run_benchmark_schema3",
        ROOT / "flow/vendor/sg13g2-stdcells-5d7ce39/flow/benchmark/run_benchmark.py")
    runner = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(runner)
    return runner


def render_bench(summary: dict, record: Path, name: str) -> str:
    """The shared report, with this study's commands: the shared ones name an
    entry point that neither checks nor repeats a study comparison."""
    text = report_runner(summary).render_comparison(summary)
    head = text[:text.index("## Checking this record")]
    rel = record.relative_to(ROOT).as_posix()
    return head + "\n".join([
        "## Checking this record", "", "```",
        f"python3 flow/sizing_study/run_study.py check {rel}",
        "```", "",
        "checks the whole study read-only, this comparison included: its configuration against the pair and cell",
        "set, every input and artifact hash, and the recomputed figures. It runs no synthesis or STA.", "",
        "## Reproduction", "", "```",
        f"PDK_ROOT=<dir containing the variant> python3 flow/sizing_study/run_study.py rerun {rel} {name} <new dir>",
        "```", "",
        "`flow/sizing_study/README.md` describes the study.", ""])


def eligibility_problems(summary: dict, config: dict) -> list[str]:
    """Each design must actually admit the study cells and their catalog counterparts."""
    problems = []
    for spec in config["designs"]:
        _, top, _ = rb.shared.design_spec(spec)
        for leg, settings in config["legs"].items():
            actual = sorted(summary["designs"][top]["legs"][leg]["eligible_cells"])
            expected = sorted(settings["allowlist"])
            if actual != expected:
                problems.append(f"{top}/{leg}: eligible cells differ from the study set "
                                f"(expected {expected}, found {actual})")
    return problems


def run_comparison(run: Path, config_path: Path, record: Path | None = None) -> dict:
    """One comparison, built beside `run` and renamed to it only once complete
    (with its report, when `record` is given): a failed run leaves nothing."""
    if run.exists():
        raise SystemExit(f"{run}: already exists")
    run.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=f".{run.name}.", dir=run.parent))
    try:
        with tempfile.TemporaryDirectory(prefix="run-", dir=ROOT / "flow/build") as work:
            config = rb.shared.load_config(config_path)
            summary = rb.shared.build_comparison(stage, Path(work), config, config_path)
            if problems := eligibility_problems(summary, config):
                raise SystemExit("\n".join(problems))
            for top, design in summary["designs"].items():
                for leg_name, leg in design["legs"].items():
                    for artifact in leg["artifacts"]:
                        path = stage / top / leg_name / artifact
                        if path.suffix == ".log":
                            path.write_text(rb.normalize_log(path.read_text(), Path(work)))
                            leg["artifacts"][artifact] = rb.shared.sha256(path)
        (stage / "benchmark.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
        summary = json.loads((stage / "benchmark.json").read_text())
        if record:
            (stage / "RECORD.md").write_text(render_bench(summary, record, run.name))
        stage.chmod(0o755)
        stage.rename(run)
    finally:
        shutil.rmtree(stage, ignore_errors=True)
    return summary


def benchmark(record: Path) -> None:
    """Every set x pair that has no run yet. A saved run is skipped only if it
    verifies as that experiment, and is never overwritten."""
    study = json.loads((record / "study.json").read_text())
    derived = subsets(record, study)
    if any(derived["not_characterized"].values()) and study.get("not_characterized") != derived["not_characterized"]:
        raise SystemExit("some requested cells have no timing: finish characterization, or run `restrict` first")
    study.update(derived)
    (record / "study.json").write_text(json.dumps(study, indent=2) + "\n")
    for set_name, s in study["sets"].items():
        for k in s["pairs"]:
            name = f"{set_name}_{k}"
            run = record / "bench" / name
            if run.exists():
                read_comparison(record, study, set_name, k)
                continue
            run.parent.mkdir(parents=True, exist_ok=True)
            config_path = run.parent / f"{name}.config.json"
            config_path.write_text(json.dumps(bench_config(record, study, set_name, k), indent=2) + "\n")
            summary = run_comparison(run, config_path, record)
            print(set_name, k, {t: d["ratios"] for t, d in summary["designs"].items()})


def compared_ratios(summary: dict, schema_version: int) -> dict:
    """The ratios that schema records. Schema 3 predates switching energy, which the
    current runner adds to every repeat of such a comparison."""
    metrics = ["area", "delay"]
    if schema_version != rb.shared.PROOF_SCHEMA_VERSION:
        metrics.append("energy")
    return {top: {pair: {m: ratio[m] for m in metrics} for pair, ratio in design["ratios"].items()}
            for top, design in summary["designs"].items()}


def rerun(record: Path, name: str, out: str) -> int:
    """Repeat one saved comparison into a new directory and compare its ratios."""
    set_name, _, k = name.partition("_")
    pair = next((p for p in SETS.get(set_name, []) if key(p) == k), None)
    if pair is None:
        raise SystemExit(f"{name}: unknown comparison")
    study = json.loads((record / "study.json").read_text())
    config = record / "bench" / f"{name}.config.json"
    saved = read_comparison(record, study, set_name, k)
    summary = run_comparison(Path(out).resolve(), config)
    print(json.dumps({t: d["ratios"] for t, d in summary["designs"].items()}))
    schema = saved["schema_version"]
    return 0 if compared_ratios(summary, schema) == compared_ratios(saved, schema) else 1


# ---------------------------------------------------------------- report
def pdk_widths(study: dict) -> dict:
    """PDK macro widths in um for the catalog counterparts, from a run's recorded LEF input."""
    set_name, s = next(iter(study["sets"].items()))
    config = json.loads((FULL_RECORD / "config.json").read_text())
    pdk = rb.shared.resolve_pdk(config["pdk"], ROOT / "flow/build")
    macros = rb.shared.lef_macros([pdk["cell_lef"]])
    text = Path(pdk["cell_lef"]).read_text()
    widths = {}
    for name in macros:
        m = re.search(rf"^MACRO {name}\b.*?SIZE ([\d.]+) BY ([\d.]+)", text, re.M | re.S)
        widths[name] = (float(m[1]), float(m[2]))
    return widths


def counterpart_sizes(study: dict) -> dict:
    wanted = {c["pdk_counterpart"] for c in catalog()}
    return {k: list(v) for k, v in pdk_widths(study).items() if k in wanted}


def results(record: Path, study: dict) -> dict:
    out = {}
    for set_name, s in study["sets"].items():
        for k in s["pairs"]:
            summary = read_comparison(record, study, set_name, k)
            for top, design in summary["designs"].items():
                project, pdk = design["legs"]["project"], design["legs"]["pdk_restricted"]
                out.setdefault(set_name, {}).setdefault(top, {})[k] = {
                    "area_um2": project["area_um2"], "pdk_area_um2": pdk["area_um2"],
                    "delay_ns": project["worst_path"]["data_path_delay_ns"],
                    "pdk_delay_ns": pdk["worst_path"]["data_path_delay_ns"],
                    "area_ratio": design["ratios"]["project/pdk_restricted"]["area"],
                    "delay_ratio": design["ratios"]["project/pdk_restricted"]["delay"],
                }
    return out


def timing(record: Path, study: dict) -> dict:
    """Per set and pair, over the set's cells: delay at the benchmark's slew and
    load against the committed sizing (geometric mean over arcs), and the
    worst grid point against the timing-margin bound (decision record 0005)."""
    at = json.loads((ROOT / "flow/benchmark/config.json").read_text())["constraints"]
    points = {}
    for pair in PAIRS:
        lib = record / "pairs" / key(pair) / "tt.lib"
        found, missing = margin.compute(read_library(record, pair))
        if missing or not set(study["characterized"][key(pair)]) <= {p.cell for p in found}:
            raise SystemExit(f"{lib}: cells or arc tables are missing")
        points[key(pair)] = found
    out = {}
    for set_name, s in study["sets"].items():
        def reference(k):
            return {(p.cell, p.out_pin, p.related_pin, p.when, p.edge): p.delay_ns for p in points[k]
                    if p.cell in s["cells"] and math.isclose(p.slew_ns, at["input_transition_ns"])
                    and math.isclose(p.load_pf, at["output_load_pf"])}
        base = reference(key(BASE_PAIR))
        for k in s["pairs"]:
            here = reference(k)
            if not base or here.keys() != base.keys():
                raise SystemExit(f"{set_name} {k}: arcs differ from the committed sizing")
            worst = max((p for p in points[k] if p.cell in s["cells"]), key=lambda p: p.delay_ns)
            out.setdefault(set_name, {})[k] = {
                "delay_vs_base": round(math.exp(sum(math.log(here[a] / base[a]) for a in base) / len(base)), 3),
                "arcs": len(base),
                "worst_delay_ns": round(worst.delay_ns, 4),
                "worst_arc": f"{worst.cell} {worst.out_pin}<-{worst.related_pin} {worst.edge}",
                "points_over_limit": sum(not p.passed for p in points[k] if p.cell in s["cells"]),
            }
    return out


def committed_baseline(record: Path) -> bool:
    """Whether the baseline pair's active Liberty is the committed TT record."""
    return (record / "pairs" / key(BASE_PAIR) / "tt.lib").read_bytes() == (ROOT / COMMITTED_TT).read_bytes()


def cross_check(record: Path) -> dict | None:
    """Where the baseline pair uses the committed TT record (same netlists),
    its agreement with the cells this study did characterize afresh."""
    pdir = record / "pairs" / key(BASE_PAIR)
    fresh = pdir / "tt.fresh-partial.lib"
    if not fresh.is_file():
        return None
    if not committed_baseline(record):
        raise SystemExit(f"{pdir / 'tt.lib'} is not {COMMITTED_TT}")

    def table(filename):
        return {(p.cell, p.out_pin, p.related_pin, p.when, p.edge, p.slew_ns, p.load_pf): p.delay_ns
                for p in margin.compute(read_library(record, BASE_PAIR, filename))[0]}
    a, b = table(fresh.name), table("tt.lib")
    if not a or not a.keys() <= b.keys():
        raise SystemExit("the fresh cells are not all in the committed record")
    return {"cells": len({k[0] for k in a}), "points": len(a),
            "max_abs_delta_ns": round(max(abs(a[k] - b[k]) for k in a), 6)}


def render(study: dict) -> str:
    pairs = [key(p) for p in study["pairs"]]
    name_of = {key(p): label(p) for p in study["pairs"]}
    lines = [
        "# Unit-width study record (issue #359)", "",
        "Written by `flow/sizing_study/run_study.py`; `study.json` is the machine-readable copy. Every delay is",
        "**simulated** (TT, 1.20 V, 25 C characterization; pre-route static timing) and every ratio is a",
        "**preliminary synthesis result**, not measured. Unit widths are written NMOS/PMOS in nm;",
        f"{label(BASE_PAIR)} is the committed sizing. Layouts here are placement and LEF only: **no DRC, LVS or",
        "extraction was run on the resized cells.** No committed cell view, config value or spec row changed.", "",
        "## Common cell subsets", "",
        "Every ratio names one set. A set holds the cells that place at all of its pairs.",
        "**Set C is the width comparison**: one denominator across all four pairs. A and B are supplementary;",
        "ratios from different sets are not comparable with each other.", ""]
    for name, s in study["sets"].items():
        lines.append(f"- **Set {name}** (pairs {', '.join(name_of[k] for k in s['pairs'])}), "
                     f"{len(s['cells'])} cells: {', '.join(c[4:] for c in s['cells'])}.")
    dropped = {k: v for k, v in study.get("not_characterized", {}).items() if v}
    if dropped:
        lines += ["", "Each set includes only cells that place and have timing at all of its pairs.", "",
                  "**Missing timing**", ""]
        refusals = study.get("capacity_refusals", {})
        for k, cells in dropped.items():
            lines.append(f"- {name_of[k]}: {', '.join(c[4:] for c in cells)}.")
            refused = [c[4:] for c in cells if c in refusals.get(k, [])]
            if refused:
                lines.append(f"  The batch fleet refused launches for {', '.join(refused)} at its capacity limits.")
        lines.append("")
        lines += [f"- Set {n} would hold {len(s['placing'])} cells by placement: "
                  f"{', '.join(c[4:] for c in s['placing'])}." for n, s in study["sets"].items()]
    lines += ["", "## Placement and cell width", "",
              "Width in um (row height 3.36 um); `—` is a refusal, quoted below. PDK is the counterpart's LEF width",
              "(its row height is 3.78 um, so area ratio = width ratio x 3.36 / 3.78).", "",
              "| Cell | " + " | ".join(name_of[k] for k in pairs) + " | PDK |",
              "|---|" + "---|" * (len(pairs) + 1)]
    for c in catalog():
        row = [f"{study['placement'][k][c['name']]['width_um']:.2f}"
               if "width_um" in study["placement"][k][c["name"]] else "—" for k in pairs]
        pdk = study["pdk_size_um"][c["pdk_counterpart"]][0]
        lines.append(f"| {c['name'][4:]} | " + " | ".join(row) + f" | {pdk:.2f} |")
    lines += ["| **cells placing** | " + " | ".join(
        str(sum("width_um" in v for v in study["placement"][k].values())) for k in pairs)
        + f" | {len(catalog())} |", "", "### Refusals (the generator's diagnostic, verbatim)", ""]
    for k in pairs:
        lines += [f"**{name_of[k]}**", "", "```"]
        lines += [v["refusal"] for v in study["placement"][k].values() if "refusal" in v]
        lines += ["```", ""]
    lines += ["## Liberty sources", "",
              "Each pair's `tt.lib` is a `klt characterize` run on the batch fleet at TT of the netlists beside it.",
              "`study.json` binds each to the digests of its request and per-cell netlists, and `check` regenerates",
              "both from the widths. Those digests were recorded from the record's files after the runs; the fleet's",
              "own input manifests were not kept."]
    if study["committed_baseline"]:
        lines += [f"**Exception: {label(BASE_PAIR)}** uses the committed record `{COMMITTED_TT}`. Its netlists are",
                  "byte-identical to this study's at that pair (`prepare` asserts it)."]
        if c := study["cross_check"]:
            lines += [f"The fresh run's {c['cells']} cells are kept in `tt.fresh-partial.lib` and agree with",
                      f"the committed record at {c['points']} delay points to within {c['max_abs_delta_ns']} ns."]
    lines += ["", "## Netlist against layout finger counts", "",
              "Characterized netlists come from the design generator, areas from the placed layout, which folds some",
              "parallel devices into more fingers. Total widths agree; only `ng` differs. Listed per pair, subset cells only.", ""]
    for k in pairs:
        final = {c for s in study["sets"].values() if k in s["pairs"] for c in s["cells"]}
        diffs = {c: d for c, d in study["finger_differences"][k].items() if c in final}
        lines.append(f"- **{name_of[k]}**: " + ("; ".join(
            f"`{c[4:]}` (" + ", ".join(f"{d['kind'].upper()} gate {d['gate']} {d['netlist_ng']}→{d['layout_ng']}"
                                       for d in ds) + ")" for c, ds in diffs.items()) or "none") + ".")
    lines += ["", "## Results, subset against subset", "",
              "Numerator: this library's set at the pair. Denominator: the PDK cells that are the counterparts of the",
              "same set. Mapping, constraints and timing are those of `flow/benchmark/config.json`.", "",
              "| Set | Design | Pair | Area (um2) | PDK area | Area ratio | ≤1.20x | ≤1.00x | Delay (ns) | PDK delay | Delay ratio |",
              "|---|---|---|---|---|---|---|---|---|---|---|"]
    for set_name, designs in study["results"].items():
        for top, rows in designs.items():
            for k, r in rows.items():
                verdict = ["yes" if r["area_ratio"] <= t else "no" for t in TARGETS]
                lines.append(f"| {set_name} | {top} | {name_of[k]} | {r['area_um2']:.1f} | {r['pdk_area_um2']:.1f} | "
                             f"{r['area_ratio']}x | {verdict[0]} | {verdict[1]} | {r['delay_ns']} | "
                             f"{r['pdk_delay_ns']} | {r['delay_ratio']}x |")
    lines += ["", "## Cell delay and the timing-margin bound (TT only)", "",
              "Over the set's cells. \"Delay against today\" is the geometric mean, over arcs, of the table delay at the",
              "benchmark's input slew and output load divided by the delay at " + label(BASE_PAIR) + ". The worst point is over",
              f"the whole 7 x 7 grid, against the {margin.LIMIT_NS} ns bound of decision record 0005. That row is graded at",
              "every ratified corner; FF and SS were not run here.", "",
              "| Set | Pair | Arcs | Delay against today | Worst grid delay (ns) | Arc | Points over the bound |",
              "|---|---|---|---|---|---|---|"]
    for set_name, rows in study["timing"].items():
        for k, t in rows.items():
            lines.append(f"| {set_name} | {name_of[k]} | {t['arcs']} | {t['delay_vs_base']}x | {t['worst_delay_ns']} | "
                         f"{t['worst_arc']} | {t['points_over_limit']} |")
    lines += ["", "## Does this extend to the full library?", ""]
    decision = "`spec/decision-records/0014-unit-device-width.md`"
    if "layout" in study:
        # FULL_RECORD mapped the narrower rail-tap cells, so its ratios are no baseline here.
        lines += ["Not checked. This study uses the tap-column cells, and the archived full-library benchmark",
                  f"(`{FULL_RECORD.relative_to(ROOT).as_posix()}`) used the narrower rail-tap cells. Comparing the",
                  "subsets with the library needs a full-library benchmark of the tap-column cells."]
        reading = f"{decision} reads the earlier rail-tap study, not these tables."
    else:
        full = json.loads((FULL_RECORD / "benchmark.json").read_text())["designs"]
        lines += ["Check of how well a subset stands for the library: every set includes today's sizing, whose full 39-cell",
                  "ratio is known (`flow/benchmark/records/20261228-0770e09`).", "",
                  "| Design | Full library, " + label(BASE_PAIR) + " | "
                  + " | ".join(f"Set {n}, {label(BASE_PAIR)}" for n in study["sets"]) + " |",
                  "|---|---|" + "---|" * len(study["sets"])]
        for top in next(iter(study["results"].values())):
            lines.append(f"| {top} | {full[top]['ratios']['project/pdk_restricted']['area']}x | " + " | ".join(
                f"{study['results'][n][top][key(BASE_PAIR)]['area_ratio']}x" for n in study["sets"]) + " |")
        reading = f"The reading of these tables is in {decision}."
    lines += ["",
              "Cells that do not place have no area, so no ratio here is a full-library ratio at a smaller size.",
              reading, ""]
    return "\n".join(lines)


def input_problems(record: Path, study: dict) -> list[str]:
    """The saved netlists and TT request of each pair must be exactly what the
    generators give for that pair's widths, whatever digests were recorded."""
    problems = []
    for pair in PAIRS:
        k = key(pair)
        pdir = record / "pairs" / k
        used = requested_cells(study["placement"], pair)
        files = pair_netlists(pair, used)
        if sorted(p.name for p in (pdir / "netlists").iterdir()) != sorted(files):
            problems.append(f"{k}: the netlist files are not those of the requested cells")
        problems += [f"{k}: {f} is not the netlist of the {label(pair)} widths" for f, text in files.items()
                     if not (pdir / "netlists" / f).is_file() or (pdir / "netlists" / f).read_text() != text]
        if (pdir / "tt.request.json").read_text() != pair_request(record, pair, used):
            problems.append(f"{k}: tt.request.json differs from the request for these widths and cells")
    return problems


def physical_problems(record: Path, study: dict, built: dict) -> list[str]:
    """The stored widths, refusals, finger counts, LEFs and PDK sizes against
    `built`, which is regenerated independently of the record."""
    problems = []
    for pair in PAIRS:
        k = key(pair)
        for field in ("placement", "finger_differences"):
            stored, fresh = study[field].get(k, {}), built[field][k]
            problems += [f"{k}: study.json {field} of {c} differs from the generator"
                         for c in sorted(stored.keys() | fresh.keys()) if stored.get(c) != fresh.get(c)]
        if (record / "pairs" / k / "cells.lef").read_bytes() != built["lef"][k]:
            problems.append(f"{k}: cells.lef differs from the generator's LEF")
    if study["pdk_size_um"] != built["pdk_size_um"]:
        problems.append("study.json pdk_size_um differs from the PDK LEF")
    return problems


def characterization(record: Path, study: dict) -> dict:
    """Each pair's Liberty digest with the digests of the request and of the
    per-cell netlists it stands for."""
    out = {}
    for pair in PAIRS:
        k = key(pair)
        pdir = record / "pairs" / k
        out[k] = {"lib_sha256": rb.shared.sha256(pdir / "tt.lib"),
                  "request_sha256": rb.shared.sha256(pdir / "tt.request.json"),
                  "netlist_sha256": {c: rb.shared.sha256(pdir / "netlists" / f"{c}.spice")
                                     for c in study["characterized"][k]}}
    return out


def bench_problems(record: Path, study: dict, set_name: str, k: str, summary: dict | None = None) -> list[str]:
    """One comparison is the experiment its directory names, and is intact."""
    name = f"{set_name}_{k}"
    run = record / "bench" / name
    pair = next((p for p in SETS.get(set_name, []) if key(p) == k), None)
    if pair is None:
        return [f"{name}: unknown comparison"]
    try:
        read_library(record, pair)
    except SystemExit as error:
        return [f"{name}: {error}"]
    expected = bench_config(record, study, set_name, k)
    config_path = record / "bench" / f"{name}.config.json"
    if summary is None:
        summary = json.loads((run / "benchmark.json").read_text())
    if (json.loads(config_path.read_text()) != expected or json.loads((run / "config.json").read_text()) != expected
            or summary["config"]["path"] != config_path.relative_to(ROOT).as_posix()):
        return [f"{name}: the saved configuration is not that of this pair and cell set"]
    problems = eligibility_problems(summary, expected) or rb.check_replayed(run, summary)
    if not problems and (run / "RECORD.md").read_text() != render_bench(summary, record, name):
        problems = ["RECORD.md differs from the rendered summary"]
    return [f"{name}: {p}" for p in problems]


def read_comparison(record: Path, study: dict, set_name: str, k: str) -> dict:
    """Only return a saved comparison after verifying its inputs, selection and results."""
    name = f"{set_name}_{k}"
    try:
        summary = json.loads((record / "bench" / name / "benchmark.json").read_text())
        problems = bench_problems(record, study, set_name, k, summary)
    except (OSError, ValueError, KeyError) as error:
        raise SystemExit(f"{name}: incomplete or unreadable: {error}") from error
    if problems:
        raise SystemExit("\n".join(problems))
    return summary


def report(record: Path) -> None:
    study = json.loads((record / "study.json").read_text())
    study["pdk_size_um"] = counterpart_sizes(study)
    study["timing"] = timing(record, study)
    study["results"] = results(record, study)
    study["committed_baseline"] = committed_baseline(record)
    study["cross_check"] = cross_check(record)
    study.pop("libs_sha256", None)
    if problems := input_problems(record, study):
        raise SystemExit("\n".join(problems))
    study["characterization"] = characterization(record, study)
    (record / "study.json").write_text(json.dumps(study, indent=2) + "\n")
    (record / "RECORD.md").write_text(render(json.loads((record / "study.json").read_text())))


def check(record: Path) -> int:
    """Replay every benchmark run and recompute the report from its evidence."""
    study = json.loads((record / "study.json").read_text())
    problems = []
    if study["pairs"] != [list(p) for p in PAIRS]:
        problems.append("study.json pairs differ from the study's widths")
    if "layout" in study and study["layout"] != "tap-column":
        problems.append("study.json has an unknown layout")
    built = dict(replay_physical(original="layout" not in study), pdk_size_um=counterpart_sizes(study))
    problems += physical_problems(record, study, built)
    if problems:  # the checks below take the placement as given
        print("\n".join(problems), file=sys.stderr)
        print("fail")
        return 1
    derived = subsets(record, study)
    problems += [f"study.json {field} differs from placement and the Liberty files"
                 for field, value in derived.items() if study.get(field) != value]
    problems += input_problems(record, study)
    try:
        if results(record, study) != study["results"]:
            problems.append("study.json results differ from the benchmark records")
    except SystemExit as error:
        problems.append(str(error))
    if timing(record, study) != study["timing"]:
        problems.append("study.json timing differs from the Liberty files")
    if characterization(record, study) != study["characterization"]:
        problems.append("a tt.lib, request or netlist differs from its recorded digest")
    if committed_baseline(record) != study.get("committed_baseline"):
        problems.append("study.json committed_baseline differs from the baseline tt.lib")
    if cross_check(record) != study["cross_check"]:
        problems.append("study.json cross-check differs from the Liberty files")
    if (record / "RECORD.md").read_text() != render(study):
        problems.append("RECORD.md differs from study.json")
    for problem in problems:
        print(problem, file=sys.stderr)
    print("fail" if problems else "pass")
    return 1 if problems else 0


def main(argv) -> int:
    commands = {"prepare": prepare, "restrict": restrict, "benchmark": benchmark, "report": report, "check": check,
                "rerun": rerun}
    if not argv or argv[0] not in commands or len(argv) != (4 if argv[0] == "rerun" else 2):
        print(__doc__, file=sys.stderr)
        return 2
    (ROOT / "flow/build").mkdir(parents=True, exist_ok=True)
    return commands[argv[0]](Path(argv[1]).resolve(), *argv[2:]) or 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
