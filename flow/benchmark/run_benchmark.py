#!/usr/bin/env python3
"""Paired synthesis-stage benchmark of this library against the PDK's own
`sg13cmos5l_stdcell` (issue #352).

Selection, mapping, census, clockless timing, ratios, the repeated control and
record checking are the shared runner of `sg13g2-stdcells`, vendored unedited
under `flow/vendor/` and pinned in `reuse.lock.json`; `config.json` beside this
file is its configuration. What is added here is only what that runner does not
provide (spec/decision-records/0012): a proof inventory per output, the reason
each design was chosen, the cell families behind each area difference, and a
record free of host paths. Stdlib only.

    python3 flow/benchmark/run_benchmark.py --record DIR [--scratch DIR]
    python3 flow/benchmark/run_benchmark.py --record DIR --check

An existing record is never overwritten. Each run works in a directory of its
own under `--scratch` and removes only that directory.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
# The pinned shared runner has this file's name, so it is loaded under its own.
_SPEC = importlib.util.spec_from_file_location(
    "sg13g2_run_benchmark", ROOT / "flow/vendor/sg13g2-stdcells/flow/benchmark/run_benchmark.py")
shared = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(shared)

# The shared runner resolves configured paths against its own checkout root.
shared.ROOT = ROOT

CONFIG = ROOT / "flow/benchmark/config.json"
CATALOG = ROOT / "design/cells.json"
PROOF = ("Yosys miter of each mapped netlist against the elaborated RTL; the whole miter is "
         "proven by SAT, covering every output listed per design in `proven_outputs`.")
#: Each design is purely combinational (this library has no flip-flops) and has a
#: different shape.
WHY = {
    "add16": "arithmetic carry logic: a long, mostly linear carry chain, so per-stage delay dominates",
    "mult8x8": "a multiplier: partial products feeding a triangular adder array, wide and shallow, "
               "so area rather than logic depth dominates",
    "ctrl": "irregular Boolean logic: a hand-written masked priority encoder with shared product terms "
            "and parity-like flags, mapped without any arithmetic inference",
}


def output_ports(rtl: Path, top: str, work: Path) -> list[str]:
    """The output ports of the elaborated design, never scraped from the RTL text.

    The shared proof asserts the whole miter of these ports, so a passing leg has
    proven each of them; this is the inventory the record lists.
    """
    work.mkdir(parents=True)
    (work / f"{top}.v").write_bytes(Path(rtl).read_bytes())
    shared.run(["yosys", "-q", "-p", f"read_verilog {top}.v; hierarchy -check -top {top}; proc; "
                                     "write_json ports.json"], work)
    ports = json.loads((work / "ports.json").read_text())["modules"][top]["ports"]
    outputs = sorted(name for name, port in ports.items() if port["direction"] == "output")
    if not outputs:
        raise SystemExit(f"{top}: the elaborated design has no output port")
    return outputs


def check_allowlist(config: dict) -> None:
    """The restricted leg must list exactly the catalog counterparts of the eligible cells."""
    own = config["legs"]["project"]
    cells = shared.liberty_cells(ROOT / own["liberty"])
    eligible, _ = shared.select_cells(cells, shared.lef_macros([ROOT / p for p in own["lef"]]))
    catalog = {c["name"]: c["pdk_counterpart"] for c in json.loads(CATALOG.read_text())["cells"]}
    expected = sorted({catalog[n] for n in eligible})
    if sorted(config["legs"]["pdk_restricted"]["allowlist"]) != expected:
        raise SystemExit("config.json: the pdk_restricted allowlist differs from the catalog counterparts "
                         "of the eligible project cells")


def family(cell: str) -> str:
    """Library prefix and drive suffix removed (s5l_nand2_1 -> nand2)."""
    return re.sub(r"^(s5l_|sg13cmos5l_)", "", re.sub(r"_\d+$", "", cell))


def family_deltas(a: dict, b: dict) -> dict:
    """The five largest per-family area differences (um2), leg `a` minus leg `b`."""
    totals: dict = {}
    for leg, sign in ((a, 1), (b, -1)):
        for cell, area in leg["area_by_type_um2"].items():
            totals[family(cell)] = totals.get(family(cell), 0.0) + sign * area
    ranked = sorted(totals.items(), key=lambda kv: (-abs(kv[1]), kv[0]))
    return {name: round(value, 6) for name, value in ranked[:5]}


def comparison_deltas(design: dict) -> dict:
    legs = design["legs"]
    deltas = {}
    for pair in design["ratios"]:
        numerator, denominator = pair.split("/")
        deltas[pair] = family_deltas(legs[numerator], legs[denominator])
    return deltas


def difference(ratio: float, less: str, more: str) -> str:
    percent = round((ratio - 1) * 100)
    return "equal" if percent == 0 else f"{abs(percent)} % {less if percent < 0 else more}"


def render(b: dict) -> str:
    c = b["settings"]["constraints"]
    lines = [
        "# Synthesis-stage benchmark record (issue #352)", "",
        "Written by `flow/benchmark/run_benchmark.py`; `benchmark.json` is the machine-readable copy, with",
        "eligible and excluded cells, counts by type, paths and hashes. Every number is **simulated**",
        "(synthesis and pre-route static timing), not measured, and every ratio is a **preliminary",
        "synthesis result**. The ratified area, energy and clock-period rows are graded by the routed",
        "comparison (#30); this record gives no verdict on them.", "",
        "- Tools: " + ", ".join(f"{k} {v}" for k, v in b["tools"].items()) + ".",
        f"- PDK `{b['pdk']['variant']}` at commit `{b['pdk']['commit']}`.",
        f"- Constraints on every leg: {c['clock_period_ns']} ns virtual clock, {c['input_delay_ns']} ns input and",
        f"  {c['output_delay_ns']} ns output delay (both excluded from the delay), input slew",
        f"  {c['input_transition_ns']} ns, output load {c['output_load_pf']} pF, no wire parasitics.",
        f"- Mapping: {b['settings']['abc']['script']}; {b['settings']['abc']['library']}.",
        f"- Proof: {b['proof']}",
        "", "## Designs", "",
    ]
    lines += [f"- `{d}`: {v['why']} (`{v['rtl']['path']}`)." for d, v in b["designs"].items()]
    lines += ["", "## Results per design and leg", "",
              "| Design | Leg | Instances | Area (um2) | Worst delay (ns) | Slack (ns) | Outputs proven |",
              "|---|---|---|---|---|---|---|"]
    for name, design in b["designs"].items():
        for leg_name, leg in design["legs"].items():
            w = leg["worst_path"]
            lines.append(f"| {name} | {leg_name} | {leg['instance_count']} | {leg['area_um2']} | "
                         f"{w['data_path_delay_ns']} | {w['slack_ns']} | {len(design['proven_outputs'])} |")
    lines += ["", "## Comparisons (preliminary synthesis results)", "",
              "Differences are of the numerator leg relative to the denominator leg. Family deltas are",
              "count x area summed over drive variants, numerator minus denominator.", "",
              "| Design | Numerator / denominator | Area ratio | Area | Delay ratio | Pre-route delay | "
              "Largest area deltas by family (um2) |",
              "|---|---|---|---|---|---|---|"]
    for name, design in b["designs"].items():
        for pair, r in design["ratios"].items():
            deltas = ", ".join(f"{k} {v:+g}" for k, v in design["family_deltas_um2"][pair].items() if v)
            lines.append(f"| {name} | {pair} | {r['area']}x | {difference(r['area'], 'smaller', 'larger')} | "
                         f"{r['delay']}x | {difference(r['delay'], 'shorter', 'longer')} | {deltas or 'none'} |")
    lines += ["", "The control leg `pdk_control` reproduced the counts, areas and delays of `pdk_general`",
              "exactly on every design (a difference fails the run).", "",
              "## Checking and reproducing", "", "```",
              "python3 flow/benchmark/run_benchmark.py --record <this record> --check",
              "scripts/setup-env.sh && source .cache/env.sh",
              "python3 flow/benchmark/run_benchmark.py --record <new record dir>", "```", ""]
    return "\n".join(lines)


def check_configured_inputs(record: Path, summary: dict, config: dict) -> list[str]:
    """Verify that the shared selection check used the inputs configured for each named leg."""
    pdk = shared.resolve_pdk(config["pdk"], record)
    installed = pdk["installed"]

    def entry(source):
        return shared._file_entry(*source, installed) if source else None

    # Use the same resolver as mapping to apply global and per-leg restrictions.
    expected_legs = {}
    for name, leg in shared.comparison_legs(config, pdk).items():
        expected_legs[name] = {
            "liberty": entry(leg["liberty"]),
            "lef": [entry(source) for source in leg["lef"]],
            "tech_lef": entry(leg["tech_lef"]) if leg["lef"] else None,
            "synth_exclude": entry(leg["synth_exclude"]),
            "allowlist": leg["allowlist"],
            "exclude_patterns": leg["exclude_patterns"],
        }

    problems = []
    for key, source in (("liberty", "baseline_liberty"), ("cell_lef", "cell_lef"),
                        ("tech_lef", "tech_lef"), ("synth_exclude", "synth_exclude")):
        expected = entry((pdk[source], "pdk")) if pdk[source] else None
        if summary["pdk"][key] != expected:
            problems.append(f"PDK: {key} differs from the saved configuration")
    for key in ("variant", "commit"):
        if summary["pdk"][key] != pdk[key]:
            problems.append(f"PDK: {key} differs from the saved configuration")
    for source in config["designs"]:
        rtl = shared._read(source)
        top = rtl.stem
        design = summary["designs"][top]
        if design["rtl"] != entry((rtl, "repo")):
            problems.append(f"{top}: RTL differs from the saved configuration")
        for name, expected in expected_legs.items():
            recorded = design["legs"][name]
            for key, value in expected.items():
                if recorded[key] != value:
                    problems.append(f"{top}/{name}: {key} differs from the saved configuration")
    return problems


def check_record(record: Path) -> list[str]:
    """Verify the shared evidence, its configuration, and the local report."""
    try:
        problems = shared.check_record(record)
        if problems:
            return problems

        summary = json.loads((record / "benchmark.json").read_text())
        config = shared.load_config(record / "config.json")
        problems = check_configured_inputs(record, summary, config)
        if problems:
            return problems

        if summary.get("catalog") != shared._file_entry(CATALOG, "repo", ROOT):
            problems.append("catalog: the path or digest differs from design/cells.json")
        else:
            check_allowlist(config)
        if summary.get("proof") != PROOF:
            problems.append("the proof description differs from the whole-miter method")
        with tempfile.TemporaryDirectory(prefix="benchmark-check-") as scratch:
            for top, design in summary["designs"].items():
                if top not in WHY:
                    problems.append(f"{top}: no such design in this benchmark")
                    continue
                outputs = output_ports(ROOT / design["rtl"]["path"], top, Path(scratch) / top)
                if design.get("proven_outputs") != outputs:
                    problems.append(f"{top}: proven_outputs differs from the elaborated RTL outputs")
                if design.get("family_deltas_um2") != comparison_deltas(design):
                    problems.append(f"{top}: family area deltas differ from the verified leg areas")
                if design.get("why") != WHY[top]:
                    problems.append(f"{top}: the design rationale differs from the benchmark runner")
        report = record / "RECORD.md"
        if not problems and (not report.is_file() or report.read_bytes() != render(summary).encode()):
            problems.append("RECORD.md differs from the rendered benchmark summary")
        return problems
    except SystemExit as error:
        return [str(error)]
    except shared._EVIDENCE_ERRORS as error:
        return [f"the evidence does not recompute ({error!r})"]


def normalize_log(text: str, scratch: Path) -> str:
    text = re.sub(r"/[^\s`'\"]+/share/yosys/", "<yosys>/share/yosys/", text)
    return text.replace(f"{scratch}/", "").replace(f"{ROOT}/", "")


def build(record: Path, scratch: Path) -> dict:
    """Run the shared comparison into `record`, then add what it does not record."""
    config = shared.load_config(CONFIG)
    check_allowlist(config)
    summary = shared.build_comparison(record, scratch, config, CONFIG)
    summary["proof"] = PROOF
    catalog = shared._file_entry(CATALOG, "repo", ROOT)
    summary["catalog"] = catalog
    for top, design in summary["designs"].items():
        design["why"] = WHY[top]
        design["proven_outputs"] = output_ports(ROOT / design["rtl"]["path"], top, scratch / "ports" / top)
        design["family_deltas_um2"] = comparison_deltas(design)
        for name, leg in design["legs"].items():
            # Elide host paths before committing their digests to the summary.
            for artifact in leg["artifacts"]:
                path = record / top / name / artifact
                if path.suffix == ".log":
                    path.write_text(normalize_log(path.read_text(), scratch))
                    leg["artifacts"][artifact] = shared.sha256(path)
    (record / "benchmark.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    # Read back so the report sees the key order the published JSON has.
    (record / "RECORD.md").write_text(render(json.loads((record / "benchmark.json").read_text())))
    return summary


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--scratch", type=Path, default=ROOT / "flow/build/benchmark",
                    help="parent of this run's private work directory (default flow/build/benchmark)")
    ap.add_argument("--record", type=Path, required=True, help="record directory to write, or to --check")
    ap.add_argument("--check", action="store_true", help="read-only: re-verify a record without running STA")
    args = ap.parse_args(argv)
    record = args.record.resolve()
    if args.check:
        if not record.is_dir():
            ap.error(f"record {str(record)!r} does not exist")
        problems = check_record(record)
        for problem in problems:
            print(problem, file=sys.stderr)
        print(json.dumps({"record": str(record), "status": "fail" if problems else "pass",
                          "problems": len(problems)}, indent=1))
        return 1 if problems else 0
    if record.exists():
        ap.error(f"record {str(record)!r} already exists; records are never overwritten")
    parent = args.scratch.resolve()
    if parent.is_relative_to(record):
        ap.error(f"scratch path {str(parent)!r} is the record or inside it")
    parent.mkdir(parents=True, exist_ok=True)
    record.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="run-", dir=parent) as work, \
            tempfile.TemporaryDirectory(prefix=".staging-", dir=record.parent) as holder:
        staged = Path(holder) / "record"
        staged.mkdir()
        summary = build(staged, Path(work))
        staged.rename(record)
    print(json.dumps({t: d["ratios"] for t, d in summary["designs"].items()}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
