#!/usr/bin/env python3
"""Paired synthesis-stage benchmark of this library against the PDK's own
`sg13cmos5l_stdcell` (issue #352).

Selection, mapping, census, the proof of each output, clockless timing, the
seeded-vector switching energy, ratios, the repeated control, the design rationales and record checking are the shared
runner of `sg13g2-stdcells`, vendored unedited under `flow/vendor/` and pinned in
`reuse.lock.json`. The runner reads `config.json` beside this file. This port
checks the relationships between its legs and adds family area differences,
the report, log normalization, OpenROAD timing precision and a catalog copy that
lets a record be checked without the PDK (spec/decision-records/0012). It also
stages the project Liberty from two characterization records (issue #416).
Stdlib only.

    python3 flow/benchmark/run_benchmark.py --record DIR [--scratch DIR]
    python3 flow/benchmark/run_benchmark.py --record DIR --check [--record-local]

An existing record is never overwritten. Each run works in a directory of its
own under `--scratch` and removes only that directory.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import re
import shutil
import sys
import tempfile
from contextlib import contextmanager, nullcontext
from contextvars import ContextVar
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import staged_liberty  # noqa: E402  the post-resize project Liberty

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
CONTROL_PAIR = ["pdk_general", "pdk_control"]
#: The catalog as the run read it, kept in the record for `--record-local`.
RECORD_CATALOG = "cells.json"
#: The project Liberty a run stages in its own record when the leg has `staged_from`.
STAGED_LIBERTY = "staged/project_tt.lib"
#: The TT Liberty characterized before the NAND output PMOS was resized to
#: 1680 nm; a report made from it says so (re-characterizing is issue #220).
PRE_RESIZE_TT_LIBERTY = "5b80e2acda6e43356fdbe0fc8ae7ed9f95c26a77363d429bb45f95642acc6843"
#: The project LEF redrawn with that resize.
REDRAWN_LEF = "eea21acaa91c882cd0312432c71c0705260aec2d0f5a2ee653173ea951269304"
#: The proof description of the committed schema 2 record, written before the
#: shared runner recorded a verdict per output (schema 3 uses its own).
LEGACY_PROOF = ("Yosys miter of each mapped netlist against the elaborated RTL; the whole miter is "
                "proven by SAT, covering every output listed per design in `proven_outputs`.")
# Both the publisher and the checker call the pinned worst_path. Its half-ULP
# hook needs the original numeric tokens: sta.json has lost their trailing zeros.
_shared_worst_path = shared.worst_path
_shared_run_leg = shared.run_leg
_shared_check_leg = shared.check_leg
_shared_half_ulp_ns = shared.half_ulp_ns
_leg_out = ContextVar("leg_out", default=None)
_leg_rounding = ContextVar("leg_rounding", default=None)


def half_quantum_ns(seconds: Decimal) -> float:
    """Half the place value of the last printed decimal in seconds, converted to ns."""
    return 0.5 * 10.0 ** (seconds.as_tuple().exponent + 9) if seconds else 0.0


def endpoint_times(report: dict) -> tuple:
    path = min((p for p in report["checks"] if p["path_type"] == "max"), key=lambda p: p["slack"])
    stages = path["source_path"]
    return stages[0]["arrival"], stages[-1]["arrival"], path["slack"]


def transcript_rounding(out: Path) -> dict:
    log = (out / "openroad.log").read_text()
    decoder = json.JSONDecoder(parse_float=Decimal, parse_int=Decimal)
    report, _ = decoder.raw_decode(log, log.index('{"checks"'))
    printed = endpoint_times(report)
    saved = endpoint_times(json.loads((out / "sta.json").read_text()))
    if tuple(map(float, printed)) != saved:
        raise ValueError("timing values differ from the OpenROAD transcript")
    return {float(value): half_quantum_ns(value) for value in printed}


def arithmetic_error_ns(constraints: dict, arrival_ns: float, slack_ns: float) -> float:
    """Allow for single-precision timing arithmetic before decimal formatting."""
    clock = constraints["clock_period_ns"]
    output_delay = constraints["output_delay_ns"]
    # Binary32 rounds by at most 2^-24 times the magnitude per operation.
    # Include constraint conversion, required time and slack subtraction.
    # The two estimates share the same accumulated path arrival.
    operands = (clock, constraints["input_delay_ns"], output_delay,
                clock - output_delay, arrival_ns, slack_ns)
    return 2.0 ** -24 * sum(map(abs, operands))


def worst_path(report: dict, constraints: dict) -> dict:
    times = endpoint_times(report)
    out = _leg_out.get()
    if out is None:
        # Without a transcript, retain at least the four digits of the oldest
        # supported format and any visible digits.
        rounding = {value: min(_shared_half_ulp_ns(value), half_quantum_ns(Decimal(str(value))))
                    for value in times}
    else:
        rounding = transcript_rounding(out)

    # The pin sums three allowances. Include the arithmetic error once in
    # slack, even when its numeric value coincides with an arrival.
    _, last, slack = times
    arithmetic = arithmetic_error_ns(constraints, last * 1e9, slack * 1e9)
    rounding[slack] += arithmetic / times.count(slack)
    token = _leg_rounding.set(rounding)
    try:
        return _shared_worst_path(report, constraints)
    finally:
        _leg_rounding.reset(token)


def half_ulp_ns(seconds: float) -> float:
    rounding = _leg_rounding.get()
    return _shared_half_ulp_ns(seconds) if rounding is None else rounding[seconds]


@contextmanager
def timing_transcript(out: Path):
    token = _leg_out.set(out)
    try:
        yield
    finally:
        _leg_out.reset(token)


def run_leg(leg, rtl, top, config, work, out, *args):
    with timing_transcript(out):
        return _shared_run_leg(leg, rtl, top, config, work, out, *args)


def check_leg(out, *args):
    with timing_transcript(out):
        return _shared_check_leg(out, *args)


shared.worst_path = worst_path
shared.half_ulp_ns = half_ulp_ns
shared.run_leg = run_leg
shared.check_leg = check_leg


def check_leg_relationships(summary: dict, catalog_path: Path | None = None) -> list[str]:
    """Validate the shared runner's resolved legs before publication or during replay."""
    baseline, repeat = CONTROL_PAIR
    if summary["settings"]["control"] != CONTROL_PAIR:
        return [f"config.json: control must repeat {baseline} as {repeat}"]

    cells = json.loads((catalog_path or CATALOG).read_text())["cells"]
    catalog = {c["name"]: c["pdk_counterpart"] for c in cells}
    problems = []
    for top, design in summary["designs"].items():
        legs = design["legs"]
        general, control = legs[baseline], legs[repeat]
        inputs = ("liberty", "lef", "tech_lef", "eligible_cells")
        differences = [key for key in inputs if general[key] != control[key]]
        if differences:
            problems.append(f"{top}: {repeat} must use the same mapping and timing inputs as {baseline} "
                            f"({', '.join(differences)} differ)")

        project = set(legs["project"]["eligible_cells"])
        if missing := project - catalog.keys():
            problems.append(f"{top}: eligible project cells lack catalog counterparts: {', '.join(sorted(missing))}")
            continue
        expected = {catalog[name] for name in project}
        restricted = set(legs["pdk_restricted"]["eligible_cells"])
        if restricted != expected:
            problems.append(f"{top}: pdk_restricted eligible cells differ from the catalog counterparts "
                            f"of eligible project cells (missing {sorted(expected - restricted)}, "
                            f"unexpected {sorted(restricted - expected)})")
    return problems


def staging(config: dict) -> dict | None:
    """The project leg's `staged_from`: the full Liberty, the resized one and the cells it replaces."""
    leg = config["legs"].get("project", {})
    if "staged_from" not in leg:
        if Path(leg.get("liberty", "")) == Path(STAGED_LIBERTY):
            raise SystemExit(f"config.json: {STAGED_LIBERTY} requires staged_from")
        return None
    spec = leg["staged_from"]
    if (not isinstance(spec, dict) or set(spec) != {"full", "resized", "replace"}
            or not all(isinstance(spec[key], str) and spec[key] for key in ("full", "resized"))
            or not isinstance(spec["replace"], list) or not spec["replace"]
            or not all(isinstance(name, str) and name for name in spec["replace"])
            or len(set(spec["replace"])) != len(spec["replace"])):
        raise SystemExit("config.json: staged_from must name full and resized Liberty paths and the cells to replace")
    if leg.get("liberty") != STAGED_LIBERTY:
        raise SystemExit(f"config.json: a project leg with staged_from must read {STAGED_LIBERTY}")
    return spec


def stage_liberty(spec: dict) -> tuple[bytes, dict]:
    """Merge and hash the same snapshot of each source."""
    try:
        sources = {key: (ROOT / spec[key]).read_bytes() for key in ("full", "resized")}
        merged = staged_liberty.merge(sources["full"], sources["resized"], spec["replace"],
                                      (spec["full"], spec["resized"]))
    except (OSError, ValueError) as error:
        raise SystemExit(f"staged Liberty: {error}")
    return merged, {
        "path": STAGED_LIBERTY, "sha256": hashlib.sha256(merged).hexdigest(),
        "replaced_cells": sorted(spec["replace"]),
        "sources": {key: {"path": spec[key], "sha256": hashlib.sha256(data).hexdigest()}
                    for key, data in sources.items()},
    }


def check_staging(record: Path, summary: dict, record_local: bool) -> list[str]:
    """The staged Liberty is the recorded one, every project leg read it and, in a full
    check, the two characterization records still produce it."""
    spec = staging(json.loads((record / "config.json").read_text()))
    staged = record / STAGED_LIBERTY
    if spec is None:
        if "staged_liberty" in summary or staged.parent.exists():
            return ["staged Liberty: the configuration that ran stages none"]
        return []
    entry = summary.get("staged_liberty")
    if not isinstance(entry, dict):
        return ["staged Liberty: benchmark.json does not describe it"]
    data = staged.read_bytes() if staged.is_file() else None
    if data is None or hashlib.sha256(data).hexdigest() != entry["sha256"]:
        return [f"staged Liberty: {STAGED_LIBERTY} is missing or changed since the run"]
    problems = []
    if [path.name for path in staged.parent.iterdir()] != [staged.name]:
        problems.append(f"staged Liberty: {staged.parent.name}/ holds files that benchmark.json does not list")
    if (entry["path"] != STAGED_LIBERTY or entry["replaced_cells"] != sorted(spec["replace"])
            or {key: source["path"] for key, source in entry["sources"].items()}
            != {key: spec[key] for key in ("full", "resized")}):
        problems.append("staged Liberty: its path, sources or replaced cells differ from the configuration that ran")
    if not all(re.fullmatch("[0-9a-f]{64}", source["sha256"]) for source in entry["sources"].values()):
        problems.append("staged Liberty: invalid characterization source digest")
    expected = {"in": "repo", "path": STAGED_LIBERTY, "sha256": entry["sha256"]}
    problems += [f"{top}/project: the Liberty is not the staged one" for top, design in summary["designs"].items()
                 if design["legs"]["project"]["liberty"] != expected]
    if not problems and not record_local:
        rebuilt, provenance = stage_liberty(spec)
        if entry["sources"] != provenance["sources"]:
            problems.append("staged Liberty: a characterization source changed since the run")
        elif data != rebuilt:
            problems.append("staged Liberty: the characterization sources do not produce it")
    return problems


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


def row(values: list) -> str:
    return "| " + " | ".join(map(str, values)) + " |"


def energy_setup(b: dict) -> list[str]:
    """The setup lines of a record that holds switching energy."""
    s = b["settings"]
    method = s["energy"]
    lines = [
        f"- Stimulus: seed {s['stimulus']['seed']}, {s['stimulus']['vector_count']} vectors per design; "
        f"{method['stimulus']}.",
        f"- Activity: {method['activity']}.",
        f"- Power: {method['power']}.",
        f"- Energy: {method['derivation']}. It is a **simulated**, preliminary synthesis-stage figure:",
        "  no glitching and no wire capacitance. The routed energy row is graded by #30.",
    ]
    liberties = {d["legs"]["project"]["liberty"]["sha256"] for d in b["designs"].values()}
    if PRE_RESIZE_TT_LIBERTY in liberties:
        lefs = {e["sha256"] for d in b["designs"].values() for e in d["legs"]["project"]["lef"]}
        area = (("The LEF (and so", "the area) is the redrawn one; delay and energy of those three cells are not (#220).")
                if lefs == {REDRAWN_LEF} else
                ("Area comes from", "the recorded LEF; delay and energy of those three cells predate the resize (#220)."))
        lines += [
            "- **Stale project timing and power data:** the project TT Liberty used for delay and energy",
            f"  predates the 1680 nm resize of `s5l_nand3_1`, `s5l_nand3b_1` and `s5l_nand4_1`. {area[0]}",
            f"  {area[1]}",
        ]
    if staged := b.get("staged_liberty"):
        full, resized = staged["sources"]["full"], staged["sources"]["resized"]
        leg = next(iter(b["designs"].values()))["legs"]["project"]
        others = len(leg["eligible_cells"]) + len(leg["excluded_cells"]) - len(staged["replaced_cells"])
        lines += [
            f"- **Project timing and power data:** [`{staged['path']}`]({staged['path']}), SHA-256",
            f"  `{staged['sha256']}`, staged from two pre-layout characterization records:",
            f"  - {', '.join(f'`{name}`' for name in staged['replaced_cells'])}, characterized after the 1680 nm",
            f"    output PMOS resize: `{resized['path']}`, SHA-256 `{resized['sha256']}`.",
            f"  - The other {others} cells and the library header: `{full['path']}`, SHA-256 `{full['sha256']}`.",
        ]
    return lines


def render(b: dict) -> str:
    c = b["settings"]["constraints"]
    legacy = b["schema_version"] == shared.LEGACY_SCHEMA_VERSION
    proof = b["proof"] if legacy else b["settings"]["proof"]
    energy = b["schema_version"] == shared.COMPARISON_SCHEMA_VERSION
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
        f"- Proof: {proof}",
    ]
    if energy:
        lines += energy_setup(b)
    lines += ["", "## Designs", ""]
    lines += [f"- `{d}`: {v['why']} (`{v['rtl']['path']}`)." for d, v in b["designs"].items()]
    columns = ["Design", "Leg", "Instances", "Area (um2)", "Worst delay (ns)", "Slack (ns)", "Outputs proven"]
    if energy:
        columns += [f"{k.capitalize()} (mW)" for k in shared.POWER_COMPONENTS] + ["Energy (pJ)"]
    lines += ["", "## Results per design and leg", "", row(columns), "|---" * len(columns) + "|"]
    for name, design in b["designs"].items():
        for leg_name, leg in design["legs"].items():
            w = leg["worst_path"]
            outputs = design["proven_outputs"] if legacy else leg["equivalence"]["outputs"]
            values = [name, leg_name, leg["instance_count"], leg["area_um2"],
                      w["data_path_delay_ns"], w["slack_ns"], len(outputs)]
            if energy:
                values += [f"{leg['power_mw'][k]:.6g}" for k in shared.POWER_COMPONENTS] + [leg["energy_pj"]]
            lines.append(row(values))
    lines += ["", "## Comparisons (preliminary synthesis results)", "",
              "Differences are of the numerator leg relative to the denominator leg. Family deltas are",
              "count x area summed over drive variants, numerator minus denominator.", "",
              ]
    columns = ["Design", "Numerator / denominator", "Area ratio", "Area", "Delay ratio", "Pre-route delay"]
    if energy:
        columns += ["Energy ratio", "Total energy"]
    columns.append("Largest area deltas by family (um2)")
    lines += [row(columns), "|---" * len(columns) + "|"]
    for name, design in b["designs"].items():
        for pair, r in design["ratios"].items():
            deltas = ", ".join(f"{k} {v:+g}" for k, v in design["family_deltas_um2"][pair].items() if v)
            values = [name, pair, f"{r['area']}x", difference(r["area"], "smaller", "larger"),
                      f"{r['delay']}x", difference(r["delay"], "shorter", "longer")]
            if energy:
                values += [f"{r['energy']}x", difference(r["energy"], "lower", "higher")]
            lines.append(row(values + [deltas or "none"]))
    if b["designs"] and all(
        d["control"] and d["control"]["legs"] == CONTROL_PAIR and d["control"]["identical"]
        for d in b["designs"].values()
    ):
        figures = "counts, areas, delays and energy" if energy else "counts, areas and delays"
        lines += ["", f"The control leg `pdk_control` reproduced the {figures} of `pdk_general`",
                  "exactly on every design (a difference fails the run)."]
    lines += ["", "## Checking and reproducing", "", "```",
              "python3 flow/benchmark/run_benchmark.py --record <this record> --check",
              *(["# without the PDK: the record's own evidence only",
                 "python3 flow/benchmark/run_benchmark.py --record <this record> --check --record-local"]
                if energy else []),
              "scripts/setup-env.sh && source .cache/env.sh",
              "python3 flow/benchmark/run_benchmark.py --record <new record dir>", "```", ""]
    return "\n".join(lines)


# Published synthesis records and the routed snapshots preserving their views.
ROUTED = ROOT / "flow/routed/records"
ARCHIVES = {
    "20261228-0770e09": ROUTED / "20261228-9e674fe/inputs",
    "20261228-6993baa": ROUTED / "20261228-9e674fe/inputs",
    "20261229-b320b4f": ROUTED / "20261231-8d1ba95/inputs",
    "20270101-22e3d6c": ROUTED / "20270101-22e3d6c/inputs",
    "20270102-bac954e": ROUTED / "20270102-bac954e/inputs",
}
_replay_root = ContextVar("replay_root", default=None)
_shared_project_root = shared.project_root


def project_root(config_path: Path) -> Path:
    return _replay_root.get() or _shared_project_root(config_path)


shared.project_root = project_root


def artifact_digests(summary: dict) -> dict:
    return {(top, name): leg["artifacts"] for top, design in summary["designs"].items()
            for name, leg in design["legs"].items()}


def archived_project_inputs(summary: dict, archive: Path) -> bool:
    """Whether every repository view the project legs record is the archived one."""
    try:
        # A staged Liberty is the record's own file, so no archive has to hold it.
        entries = [entry for design in summary["designs"].values()
                   for entry in (design["legs"]["project"]["liberty"], *design["legs"]["project"]["lef"])
                   if entry["path"] != STAGED_LIBERTY]
        return bool(entries) and all(
            entry["in"] == "repo" and shared.sha256(archive / entry["path"]) == entry["sha256"]
            for entry in entries)
    except (KeyError, TypeError, OSError):
        return False  # not archived; the shared checker reports what is wrong


def archive_for(record: Path, summary: dict) -> Path | None:
    records = ROOT / "flow/benchmark/records"
    if record.parent == records and record.name in ARCHIVES:
        return ARCHIVES[record.name]
    if summary.get("schema_version") not in (shared.COMPARISON_SCHEMA_VERSION, shared.PROOF_SCHEMA_VERSION,
                                             shared.LEGACY_SCHEMA_VERSION):
        return None

    # Recognize a moved record by the outputs of its run, independently of
    # the input hashes we are about to check. The shared checker rehashes
    # those artifacts from disk as well.
    digests = artifact_digests(summary)
    for name, archive in ARCHIVES.items():
        published = records / name / "benchmark.json"
        if published.is_file() and digests == artifact_digests(json.loads(published.read_text())):
            return archive
    # An independent run of the pre-redraw views differs from the published
    # ones in its logs (run time, memory), so select it by its recorded inputs.
    # Both checkers then rehash the archived files and the run's artifacts.
    return next((a for a in dict.fromkeys(ARCHIVES.values()) if archived_project_inputs(summary, a)), None)


@contextmanager
def project_root_at(project: Path):
    token = _replay_root.set(project)
    try:
        yield project
    finally:
        _replay_root.reset(token)


@contextmanager
def project_views(record: Path, layout: Path, sim: Path, parent: Path | None = None):
    """A project root with the repository's relative paths and the record's own `staged/`."""
    with tempfile.TemporaryDirectory(prefix="benchmark-inputs-", dir=parent) as holder:
        project = Path(holder)
        for name, target in (("layout", layout), ("sim", sim), ("flow", ROOT / "flow"),
                             ("staged", record / "staged")):
            (project / name).symlink_to(target, target_is_directory=True)
        with project_root_at(project):
            yield project


@contextmanager
def replay_project(record: Path, summary: dict):
    """Give both checkers the same repository-relative paths as the run."""
    archive, staged = archive_for(record, summary), "staged_liberty" in summary
    if archive is None and not staged:
        views = project_root_at(ROOT)
    else:
        # A staged Liberty came from the append-only characterization records.
        views = project_views(record, (archive or ROOT) / "layout", (ROOT if staged else archive) / "sim")
    with views as project:
        yield project


def check_configured_inputs(record: Path, summary: dict, config: dict, project: Path) -> list[str]:
    """Verify that the shared selection check used the inputs configured for each named leg."""
    pdk = shared.resolve_pdk(config["pdk"], record)
    installed = pdk["installed"]

    def entry(source):
        return shared._file_entry(*source, installed, project) if source else None

    # Use the same resolver as mapping to apply global and per-leg restrictions.
    expected_legs = {}
    for name, leg in shared.comparison_legs(config, pdk, project).items():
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
        rtl_path, top, _ = shared.design_spec(source)
        rtl = shared._read(rtl_path, project)
        design = summary["designs"][top]
        if design["rtl"] != entry((rtl, "repo")):
            problems.append(f"{top}: RTL differs from the saved configuration")
        for name, expected in expected_legs.items():
            recorded = design["legs"][name]
            for key, value in expected.items():
                if recorded[key] != value:
                    problems.append(f"{top}/{name}: {key} differs from the saved configuration")
    return problems


def check_legacy_additions(summary: dict) -> list[str]:
    """What a schema 2 record holds locally and the shared checker does not verify for it."""
    problems = []
    if summary.get("proof") != LEGACY_PROOF:
        problems.append("the proof description differs from the whole-miter method")
    why = {top: reason for _, top, reason in map(shared.design_spec, shared.load_config(CONFIG)["designs"])}
    with tempfile.TemporaryDirectory(prefix="benchmark-check-") as scratch:
        for top, design in summary["designs"].items():
            work = Path(scratch) / top
            work.mkdir()
            (work / f"{top}_rtl.v").write_bytes((ROOT / design["rtl"]["path"]).read_bytes())
            if design.get("proven_outputs") != sorted(shared.output_ports(top, work)):
                problems.append(f"{top}: proven_outputs differs from the elaborated RTL outputs")
            if design.get("why") != why.get(top):
                problems.append(f"{top}: the design rationale differs from the configuration")
    return problems


def check_saved_config(path: Path) -> list[str]:
    """The runner's configuration rules that need no file but `path` itself.

    The runner also opens each design's RTL. Every RTL path is made to resolve to
    a non-file here, and the resulting complaint is the one dropped.
    """
    read = shared._read
    shared._read = lambda configured, project: Path(os.devnull)
    try:
        shared.load_config(path)
    except SystemExit as error:
        header, *found = str(error).split("\n  ")
        kept = [p for p in found if not (p.startswith("design ") and p.endswith(" is not a file"))]
        return [f"config.json: {p}" for p in kept] if found else [header]
    finally:
        shared._read = read
    return []


def check_replayed(record: Path, summary: dict) -> list[str]:
    """The shared checks against the recorded inputs, which need the PDK."""
    with replay_project(record.resolve(), summary) as project:
        problems = shared.check_record(record)
        if problems:
            return problems
        config = shared.load_config(record / "config.json")
        return check_configured_inputs(record, summary, config, project)


def check_record(record: Path, record_local: bool = False) -> list[str]:
    """Verify the shared evidence, its configuration, and the local report.

    `record_local` opens neither the PDK nor the recorded inputs (see the shared
    checker), so later changes to the library views do not fail an old record.
    """
    try:
        # Before the first read: nothing under the record may lead outside it.
        if links := shared.record_links(record):
            return links
        summary = json.loads((record / "benchmark.json").read_text())
        if record_local and summary.get("schema_version") == shared.LEGACY_SCHEMA_VERSION:
            return ["a schema 2 record cannot be checked record-local: its output names need the RTL"]
        # Record-local reads only the record's own catalog copy. A schema 4 record must hold one;
        # schema 3 records predate it, so those without one need the full check.
        kept = record / RECORD_CATALOG
        energy = summary["schema_version"] == shared.COMPARISON_SCHEMA_VERSION
        if record_local and not kept.is_file():
            hint = "" if energy else "; run --check without --record-local (needs the PDK)"
            return [f"catalog: the record's {RECORD_CATALOG} is missing{hint}"]
        # Validate the record's staged directory before exposing it to replay.
        if problems := check_staging(record, summary, record_local):
            return problems
        problems = (shared.check_record(record, record_local=True) if record_local
                    else check_replayed(record, summary))
        # A full check loads the configuration, and so validates it; record-local must ask.
        if not problems and record_local:
            problems = check_saved_config(record / "config.json")
        if problems:
            return problems

        # A full check also requires the recorded digest to still be that of design/cells.json.
        catalog = kept if record_local else CATALOG
        recorded = summary.get("catalog")
        if energy and not kept.is_file():
            problems.append(f"catalog: the record's {RECORD_CATALOG} is missing")
        elif recorded != {"in": "repo", "path": CATALOG.relative_to(ROOT).as_posix(),
                          "sha256": shared.sha256(catalog)}:
            problems.append("catalog: the path or digest differs from design/cells.json")
        elif kept.is_file() and shared.sha256(kept) != recorded["sha256"]:
            problems.append(f"catalog: the record's {RECORD_CATALOG} differs from the recorded digest")
        else:
            problems += check_leg_relationships(summary, catalog)
        for top, design in summary["designs"].items():
            if design.get("family_deltas_um2") != comparison_deltas(design):
                problems.append(f"{top}: family area deltas differ from the verified leg areas")
        if summary["schema_version"] == shared.LEGACY_SCHEMA_VERSION:
            problems += check_legacy_additions(summary)
        elif summary["settings"].get("proof") != shared.COMPARISON_SETTINGS["proof"]:
            problems.append("the proof description differs from the per-output method")
        # The report states the energy method in the record's words, so hold them to the runner's.
        if (summary["schema_version"] == shared.COMPARISON_SCHEMA_VERSION
                and summary["settings"].get("energy") != shared.COMPARISON_SETTINGS["energy"]):
            problems.append("the energy definition differs from that of the pinned runner")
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
    views = nullcontext()
    if spec := staging(config):
        staged = record / STAGED_LIBERTY
        staged.parent.mkdir()
        data, entry = stage_liberty(spec)
        staged.write_bytes(data)
        views = project_views(record, ROOT / "layout", ROOT / "sim", scratch)
    with views:
        summary = shared.build_comparison(record, scratch, config, CONFIG)
    if spec:
        summary["staged_liberty"] = entry
    if problems := check_leg_relationships(summary):
        raise SystemExit("\n".join(problems))
    summary["catalog"] = shared._file_entry(CATALOG, "repo", ROOT, ROOT)
    shutil.copyfile(CATALOG, record / RECORD_CATALOG)
    for top, design in summary["designs"].items():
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
    if problems := check_staging(record, summary, record_local=False):
        raise SystemExit("\n".join(problems))
    return summary


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--scratch", type=Path, default=ROOT / "flow/build/benchmark",
                    help="parent of this run's private work directory (default flow/build/benchmark)")
    ap.add_argument("--record", type=Path, required=True, help="record directory to write, or to --check")
    ap.add_argument("--check", action="store_true", help="read-only: re-verify a record without running STA")
    ap.add_argument("--record-local", action="store_true",
                    help="with --check: verify the record's own files only, without the PDK or other inputs")
    args = ap.parse_args(argv)
    if args.record_local and not args.check:
        ap.error("--record-local needs --check")
    record = args.record.resolve()
    if args.check:
        if not record.is_dir():
            ap.error(f"record {str(record)!r} does not exist")
        problems = check_record(record, args.record_local)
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
