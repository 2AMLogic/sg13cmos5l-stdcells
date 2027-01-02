#!/usr/bin/env python3
"""Preliminary routed comparison of this library against the PDK's own cells.

For each design and leg it takes the mapped netlist of the committed synthesis
record, places and routes it with the pinned `klt place-and-route`, extracts the
routed wires with OpenRCX and the PDK's rules, and times the as-routed netlist
with OpenSTA. The record is a new directory and is never overwritten.

    source .cache/env.sh
    python3 -I flow/routed/run_routed.py --record flow/routed/records/<date>-<sha>
    python3 -I flow/routed/run_routed.py --record <record> --check

`--check` needs no tools: it re-hashes the saved files and archived inputs,
re-derives every figure from the saved files and re-renders RECORD.md.
Stdlib only; a fresh run also needs the KLayout wheel of the pinned klt.
"""

from __future__ import annotations

import argparse
import errno
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fill  # noqa: E402  the post-route fill step (decision record 0015)

ROOT = Path(__file__).resolve().parents[2]
CONFIG_PATH = "flow/routed/config.json"
CONFIG = ROOT / CONFIG_PATH
LEGS = ("project", "pdk_restricted")
STAGES = ("floorplan", "place", "cts", "route")
SYNTHESIS_STAGED_LIBERTY = "staged/project_tt.lib"
STAGED_LIBERTY = "staged/project.lib"
TAP_COLUMN_LEF = "56713c6ecad85eb6522f0a0f7b83e31cc6f7a65b3a6a9b8477f7793aa7e08da8"
PROJECT_GDS = Path("layout/gds")
FILLED_DEF = "{}_filled.def"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path: Path) -> dict:
    return json.loads(path.read_text())


def lef_areas(lef: Path) -> dict:
    """Project macro areas in square microns, from the same dimensions used for fill."""
    return {name: format(Decimal(w * h).scaleb(-6).normalize(), "f")
            for name, (w, h) in fill.lef_sizes(lef).items()}


def liberty_with_areas(liberty: Path, lef: Path, eligible: set) -> bytes:
    """Splice only direct cell area attributes. Keep all characterized bytes."""
    areas = lef_areas(lef)
    source = liberty.read_bytes()
    # Ignore comments between tokens and keep source offsets for the edits.
    lexer = re.compile(rb'''
        /\* .*? \*/ | // [^\r\n]*
        | (?P<word> "(?:\\.|[^"\\])*" | [^\s(){}:;,/"]+ )
        | (?P<symbol> [(){}:;,/"] )
    ''', re.S | re.X)
    tokens = [token for token in lexer.finditer(source) if token.lastgroup]
    seen, edits = set(), []
    depth, name = 0, None
    for index, token in enumerate(tokens):
        if token[0] == b"cell":
            header = tokens[index + 1:index + 5]
            if len(header) != 4 or header[0][0] != b"(" or not header[1]["word"]:
                continue
            if header[2][0] != b")" or header[3][0] != b"{":
                continue
            name = header[1][0].strip(b'"').decode()
            if name in seen:
                raise ValueError(f"{liberty}: duplicate cell {name}")
            seen.add(name)
            cell_depth, insert_at, has_area = depth + 1, header[3].end(), False
        elif token[0] == b"{":
            depth += 1
        elif token[0] == b"}":
            if name and depth == cell_depth:
                if name in areas and not has_area:
                    edits.append((insert_at, insert_at, f"\n    area : {areas[name]};".encode()))
                name = None
            depth -= 1
        elif token[0] == b"area" and name in areas and depth == cell_depth:
            assignment = tokens[index + 1:index + 4]
            if not assignment or assignment[0][0] != b":":
                continue
            if len(assignment) != 3 or not assignment[1]["word"] or assignment[2][0] != b";":
                raise ValueError(f"{liberty}: unreadable cell area for {name}")
            if has_area:
                raise ValueError(f"{liberty}: duplicate area for {name}")
            edits.append((*assignment[1].span(), areas[name].encode()))
            has_area = True
    if depth or name:
        raise ValueError(f"{liberty}: unclosed group")
    missing = eligible - (areas.keys() & seen)
    if missing:
        raise ValueError(f"eligible cells missing from LEF or Liberty: {sorted(missing)}")
    parts, start = [], 0
    for begin, end, replacement in edits:
        parts.extend((source[start:begin], replacement))
        start = end
    return b"".join([*parts, source[start:]])


def project_views(inputs: Path, config: dict, synthesis: dict) -> dict:
    """Describe the archived project files in the paths used by synthesis."""
    project = config["legs"]["project"]
    views = {key: {"in": "repo", "path": project[key], "sha256": sha256(inputs / project[key])}
             for key in ("liberty", "cell_lef")}
    liberty = views["liberty"]
    staged_path = f"{config['synthesis_record']}/{SYNTHESIS_STAGED_LIBERTY}"
    if "staged_liberty" in synthesis:
        staged = synthesis["staged_liberty"]
        if (liberty["path"] != staged_path or staged["path"] != SYNTHESIS_STAGED_LIBERTY
                or liberty["sha256"] != staged["sha256"]):
            raise ValueError(f"{liberty['path']}: differs from the synthesis record's staged Liberty")
        # Synthesis names its own staged file relative to the record.
        liberty["path"] = staged["path"]
    elif liberty["path"] in (staged_path, SYNTHESIS_STAGED_LIBERTY):
        raise ValueError(f"{liberty['path']}: missing staged_liberty in the synthesis record")
    return views


def project_deck(inputs: Path, config: dict, synthesis: dict) -> bytes:
    spec = config["legs"]["project"]
    eligible = {cell for design in config["designs"]
                for cell in synthesis["designs"][design]["legs"]["project"]["eligible_cells"]}
    return liberty_with_areas(inputs / spec["liberty"], inputs / spec["cell_lef"], eligible)


# ---------------------------------------------------------------- derivation

def instances(verilog: str) -> dict:
    """Instance count per cell type of a flat OpenROAD `write_verilog` netlist."""
    counts: dict = {}
    keywords = {"module", "input", "output", "inout", "wire", "assign", "endmodule"}
    for statement in re.sub(r"//.*|\(\*.*?\*\)", "", verilog).split(";"):
        match = re.match(r"\s*(?:endmodule\s+)?([A-Za-z_]\w*)\s+(\\\S+\s|[A-Za-z_][\w$]*)\s*\(", statement)
        if match and match[1] not in keywords:
            counts[match[1]] = counts.get(match[1], 0) + 1
    return counts


def sta_delay(log: str, label: str, input_delay_ns: float) -> dict:
    """Worst max-path data delay of the `report_checks` JSON printed after `label`."""
    start = log.index('{"checks"', log.index(f"===STA_{label}==="))
    report, _ = json.JSONDecoder().raw_decode(log, start)
    path = min((p for p in report["checks"] if p["path_type"] == "max"), key=lambda p: p["slack"])
    stages = path["source_path"]
    return {"delay_ns": round(stages[-1]["arrival"] * 1e9 - input_delay_ns, 4),
            "startpoint": stages[0]["pin"], "endpoint": stages[-1]["pin"]}


def signal_nets(definition: str) -> tuple:
    """Count multi-terminal signal nets directly in OpenROAD's routed DEF."""
    section = definition[definition.index("\nNETS "):definition.index("\nEND NETS")]
    nets, unwired = 0, []
    for net in re.findall(r"^\s*-\s+(\S+[\s\S]*?)(?<!\\);", section, re.M):
        # Only connection tuples precede the first option. Route points also use parentheses.
        pins = re.split(r"\s+\+\s+", net, maxsplit=1)[0]
        terminals = re.findall(r"\(\s+\S+\s+\S+\s+\)", pins)
        if len(terminals) < 2 or re.search(r"\+\s+USE\s+(POWER|GROUND)\b", net):
            continue
        nets += 1
        if not re.search(r"\+\s+(ROUTED|FIXED|COVER)\b", net):
            unwired.append(net.split()[0])
    return nets, unwired, bool(re.search(r"\b(ROUTED|NEW) TopMetal1\b", section))


def stage_error(log: str, stage: str) -> str | None:
    """Keep the tool diagnostic even if the exit came after a partial report."""
    exit_code = re.search(r"^KLT_EXIT (-?\d+)$", log, re.M)
    output = log[:exit_code.start()] if exit_code else log
    error = re.search(r"^(?:\[ERROR\b|Error:)", output, re.M)
    diagnostic = output[error.start():].rstrip() if error else output.rstrip()
    if exit_code and exit_code[1] != "0":
        return f"{stage} exited {exit_code[1]}\n{diagnostic}"
    return diagnostic if error else None


def extract_script(files: Path, work: Path, design: str, leg: str) -> str:
    return f"""read_liberty {files}/{leg}.lib
read_db {work}/out/{design}_route.odb
define_process_corner -ext_model_index 0 X
extract_parasitics -ext_model_file {files}/rcx.rules
write_spef {work}/{design}.spef
"""


def sta_script(files: Path, work: Path, design: str, leg: str, k: dict) -> str:
    report = "report_checks -path_delay max -group_path_count 1 -endpoint_path_count 1 -format json -digits 9"
    return f"""read_liberty {files}/{leg}.lib
read_lef {files}/tech.lef
read_lef {files}/{leg}.lef
read_verilog {work}/out/{design}.v
link_design {design}
set_cmd_units -time ns -capacitance pF
create_clock -name clk -period {k['clock_period_ns']}
set_input_delay {k['input_delay_ns']} -clock clk [all_inputs]
set_output_delay {k['output_delay_ns']} -clock clk [all_outputs]
set_input_transition {k['input_transition_ns']} [all_inputs]
set_load {k['output_load_pf']} [all_outputs]
puts "===STA_NOWIRE==="
{report}
read_spef {work}/{design}.spef
report_parasitic_annotation
puts "===STA_SPEF==="
{report}
"""


def derive_timing(run_dir: Path, design: str, constraints: dict) -> dict:
    extract = (run_dir / "extract.log").read_text()
    error = stage_error(extract, "extraction")
    if error:
        return {"delay_ns": None, "delay_missing": error}
    if not (run_dir / f"{design}.spef").is_file():
        return {"delay_ns": None, "delay_missing": f"extraction produced no SPEF\n{extract.rstrip()}"}
    sta = (run_dir / "sta.log").read_text()
    error = stage_error(sta, "STA")
    if error:
        return {"delay_ns": None, "delay_missing": error}
    try:
        annotation = re.search(r"Found (\d+) unannotated drivers\.[\s\S]*?"
                               r"Found (\d+) partially unannotated drivers\.", sta)
        if not annotation or annotation.groups() != ("0", "0"):
            raise ValueError("parasitic annotation is incomplete: "
                             + (annotation[0] if annotation else "no annotation report"))
        wired = sta_delay(sta, "SPEF", constraints["input_delay_ns"])
        wired["delay_without_wires_ns"] = sta_delay(sta, "NOWIRE", constraints["input_delay_ns"])["delay_ns"]
        return wired
    except (ValueError, KeyError, IndexError, TypeError) as error:
        return {"delay_ns": None, "delay_missing": f"STA: {error}\n{sta.rstrip()}"}


def derive_fill(run_dir: Path, design: str, sizes: dict, fillers: list) -> dict:
    """The committed filled DEF must be the deterministic fill of the routed one."""
    routed = (run_dir / f"{design}.def").read_text()
    text, counts = fill.fill_def(routed, {name: w for name, (w, _) in sizes.items()}, fillers)
    saved = run_dir / FILLED_DEF.format(design)
    if not saved.is_file() or saved.read_text() != text:
        raise ValueError(f"{run_dir.name}: {saved.name} is missing or differs from the fill of the routed DEF")
    area = sum(counts["fill_instances_by_type"][f] * sizes[f][0] * sizes[f][1] for f in fillers)
    counts["fill_area_um2"] = round(area / 1e6, 4)
    return counts


def derive_run(run_dir: Path, response: dict, design: str, allowed: list, areas: dict, constraints: dict,
               sizes: dict = None, fillers: list = None) -> dict:
    """Every figure of one routed run, from its validated response and saved files. Missing stays missing."""
    if "error" in response:
        return {"status": "failed", "message": response["error"]["message"]}
    counts = instances((run_dir / f"{design}.v").read_text())
    outside = sorted(set(counts) - set(allowed))
    definition = (run_dir / f"{design}.def").read_text()
    nets, unwired, topmetal = signal_nets(definition)
    components = int(re.search(r"^COMPONENTS (\d+) ;", definition, re.M)[1])
    if sum(counts.values()) != components:
        raise ValueError(f"{run_dir.name}: netlist census {sum(counts.values())} != DEF {components}")
    density = re.findall(r"GPL-0023\] Placement target density:\s+([\d.]+)", (run_dir / "par.log").read_text())
    instance_area = utilization = None
    if counts.keys() <= areas.keys():
        area = sum(areas[c] * n for c, n in counts.items())
        instance_area = round(area, 4)
        utilization = round(100 * area / response["core_area_um2"], 2)
    result = {
        "status": "routed",
        "effective_placement_density": float(density[-1]) if density else None,
        "instance_count": sum(counts.values()),
        "instance_counts_by_type": dict(sorted(counts.items())),
        "cells_outside_allowed_set": outside,
        "instance_area_um2": instance_area,
        "core_area_um2": response["core_area_um2"],
        "core_utilization_pct": utilization,
        "wirelength_um": response["wirelength_um"],
        "drc_violations": response["route_drc_violation_count"],
        "antenna_violations": response["antenna_violation_count"],
        "signal_nets": nets,
        "unrouted_nets": len(unwired),
        "unrouted_names": unwired,
        "pin_connectivity": response["congestion"]["completeness"]["pin_connectivity"]["status"],
        "uses_topmetal1": topmetal,
    }
    result.update(derive_timing(run_dir, design, constraints))
    if fillers:
        result["fill"] = derive_fill(run_dir, design, sizes, fillers)
    return result


def derive_attempt(attempt_dir: Path, response: dict) -> dict:
    """A run of the same request with the clock given to place-and-route."""
    log = (attempt_dir / "par.log").read_text()
    repair = re.findall(r"GPL-1013\] Total timing-driven delta area: (.*)$", log, re.M)
    result = {"timing_driven_area_delta": repair[-1].strip() if repair else None}
    if "error" in response:
        message = response["error"]["message"].split(" -- openroad invocation:")[0]
        return {**result, "status": "failed", "message": message}
    return {**result, "status": "routed", "core_area_um2": response["core_area_um2"],
            "wirelength_um": response["wirelength_um"],
            "drc_violations": response["route_drc_violation_count"]}


def ratios(runs: dict, synthesis: dict) -> dict:
    out = {}
    for design, legs in runs.items():
        project, pdk = legs["project"], legs["pdk_restricted"]

        def ratio(key):
            a, b = project.get(key), pdk.get(key)
            return None if a is None or b is None or not b else round(a / b, 4)

        out[design] = {
            "synthesis_area": synthesis[design]["area"], "synthesis_delay": synthesis[design]["delay"],
            "instance_area": ratio("instance_area_um2"), "core_area": ratio("core_area_um2"),
            "wirelength": ratio("wirelength_um"), "delay": ratio("delay_ns"),
            "delay_without_wires": ratio("delay_without_wires_ns"),
        }
    return out


def request(config: dict, design: str, leg: str, excluded: dict, clocked: bool) -> dict:
    c, spec = config, config["legs"][leg]
    request = {
        "schema": "klt.place_and_route.request/1", "engine": "openroad",
        "netlist": f"{design}_synth.v", "hdl_toplevel": design,
        "pdk": {"cell_library": spec["cell_library"], "corner": c["corner"], "sweep_corners": []},
        "floorplan": {**c["floorplan"], "site": spec["site"]},
        "placement_density": c["placement_density"], "io": c["io"],
        "library": {"cts_buffer": spec["cts_buffer"], "antenna_diode": None,
                    "route_layers": c["route_layers"], "dont_use": sorted(excluded)},
        "seed": c["seed"], "target_stage": "route", "portable_paths": True,
        "outputs": {"dir": "out"},
    }
    if clocked:
        request["constraints"] = {key: c["constraints"][key]
                                  for key in ("clock_period_ns", "input_delay_ns", "output_delay_ns")}
    return request


def validate_request(folder: Path, expected: dict, source: dict, deck_sha256: str) -> dict:
    """Check the saved request and return its tool error or provenance-checked response."""
    if load(folder / "request.json") != expected:
        raise ValueError(f"{folder}/request.json differs from the archived inputs")
    response = load(folder / "response.json")
    if "error" in response:
        return response
    if response["cell_exclusions"]["requested"] != expected["library"]["dont_use"]:
        raise ValueError(f"{folder}: cell exclusions differ from the request")
    if response["applied"]["placement_density"] != expected["placement_density"]:
        raise ValueError(f"{folder}: requested density differs from the klt report")
    if response["stage_reached"] != expected["target_stage"]:
        raise ValueError(f"{folder}: klt did not reach the requested stage")
    if "constraints" in expected and response["timing_status"] != "constrained":
        raise ValueError(f"{folder}: tool reports unconstrained timing for the clocked request")
    provenance = response["provenance"]
    if provenance["input"]["content_hash"] != "sha256:" + source["netlist_sha256"]:
        raise ValueError(f"{folder}: netlist differs from the synthesis record")
    if provenance["deck"]["content_hash"] != "sha256:" + deck_sha256:
        raise ValueError(f"{folder}: tool deck differs from the routing Liberty")
    return response


def read_inputs(inputs: Path) -> tuple:
    config = load(inputs / CONFIG_PATH)
    synthesis_dir = inputs / config["synthesis_record"]
    synthesis = load(synthesis_dir / "benchmark.json")
    if synthesis["settings"]["constraints"] != config["constraints"]:
        raise ValueError("config.json: constraints differ from the synthesis record")
    if config["tech_lef"] != synthesis["pdk"]["tech_lef"]["path"]:
        raise ValueError("config.json: tech LEF differs from the synthesis record")
    project = project_views(inputs, config, synthesis)
    for design in config["designs"]:
        for leg in LEGS:
            source = synthesis["designs"][design]["legs"][leg]
            netlist = synthesis_dir / design / leg / source["netlist"]
            if sha256(netlist) != source["netlist_sha256"]:
                raise ValueError(f"{netlist}: differs from the synthesis record")
            if set(source["eligible_cells"]) != source["cell_area_um2"].keys():
                raise ValueError(f"{design}/{leg}: cell areas differ from the eligible set")
            if set(source["eligible_cells"]) & source["excluded_cells"].keys():
                raise ValueError(f"{design}/{leg}: an eligible cell is excluded")
            spec = config["legs"][leg]
            for key, view in (("liberty", source["liberty"]), ("cell_lef", source["lef"][0])):
                matches = view == project[key] if leg == "project" else view["path"] == spec[key]
                if not matches:
                    raise ValueError(f"{spec[key]}: differs from the synthesis record for {design}/{leg}")
    gds_dir = inputs / PROJECT_GDS
    project_lef = inputs / config["legs"]["project"]["cell_lef"]
    expected_gds = {f"{name}.gds" for name in lef_areas(project_lef)}
    actual_gds = {path.name for path in gds_dir.glob("*.gds") if path.is_file()}
    if actual_gds != expected_gds:
        raise ValueError(f"{gds_dir}: GDS streams differ from project LEF "
                         f"(missing: {sorted(expected_gds - actual_gds)}, "
                         f"unexpected: {sorted(actual_gds - expected_gds)})")
    fill_sizes(inputs, config, synthesis)
    return config, synthesis


def fill_sizes(inputs: Path, config: dict, synthesis: dict) -> dict:
    """LEF sizes of every macro each leg's DEF may name, and its filler masters widest first.

    A configuration without `fill` describes the records that predate decision
    record 0015; they carry no filled DEF and this returns an empty mapping.
    """
    if "fill" not in config:
        return {}
    sizes = {}
    for leg in LEGS:
        spec = config["fill"][leg]
        fillers = spec["cells"]
        if not fillers or len(set(fillers)) != len(fillers):
            raise ValueError(f"config.json: fill.{leg}.cells must name distinct fillers")
        eligible = {cell for design in config["designs"]
                    for cell in synthesis["designs"][design]["legs"][leg]["eligible_cells"]}
        overlap = eligible.intersection(fillers)
        if overlap:
            raise ValueError(f"config.json: {leg} fillers eligible for mapping: {sorted(overlap)}")
        cell_lef = inputs / config["legs"][leg]["cell_lef"]
        if leg == "project":
            if spec["gds"] != f"layout/fill/{fillers[0]}.gds" or not (inputs / spec["gds"]).is_file():
                raise ValueError(f"{spec['gds']}: the filler stream must be layout/fill/<first filler>.gds")
            macros = fill.lef_sizes(cell_lef, inputs / spec["lef"], fillers=fillers)
        else:
            if sha256(cell_lef) != synthesis["pdk"]["cell_lef"]["sha256"]:
                raise ValueError(f"{cell_lef}: differs from the synthesis record")
            macros = fill.lef_sizes(cell_lef, fillers=fillers)
            # The PDK also classifies decoupling capacitors as CORE SPACER.
            if any(not name.startswith("sg13cmos5l_fill_") for name in fillers):
                raise ValueError("config.json: PDK fillers must be sg13cmos5l_fill_* cells")
        sizes[leg] = {"sizes": macros, "fillers": fillers}
    return sizes


def derive(record: Path) -> dict:
    """Derive claims from archived inputs and tool evidence, never from routed.json."""
    inputs = record / "inputs"
    config, synthesis = read_inputs(inputs)
    clocked = config.get("clocked_comparison", False)
    project_sha = None
    if clocked:
        staged_lib = record / STAGED_LIBERTY
        if staged_lib.read_bytes() != project_deck(inputs, config, synthesis):
            raise ValueError(f"{STAGED_LIBERTY} differs from the archived Liberty with LEF areas")
        project_sha = sha256(staged_lib)
    allowed, areas, synthesis_ratios = {}, {}, {}
    runs, attempts, probe = {}, {}, {}
    fillers = fill_sizes(inputs, config, synthesis)
    for design in config["designs"]:
        mapped = synthesis["designs"][design]
        synthesis_ratios[design] = mapped["ratios"]["project/pdk_restricted"]
        allowed[design], runs[design] = {}, {}
        for leg in LEGS:
            base = record / design / leg
            source = mapped["legs"][leg]
            allowed[design][leg] = source["eligible_cells"]
            areas.setdefault(leg, source["cell_area_um2"])
            if areas[leg] != source["cell_area_um2"]:
                raise ValueError(f"{design}/{leg}: inconsistent synthesis cell areas")
            comparison = request(config, design, leg, source["excluded_cells"], clocked)
            deck_sha = project_sha if project_sha and leg == "project" else source["liberty"]["sha256"]
            response = validate_request(base, comparison, source, deck_sha)
            if not clocked:
                attempt = base / "clocked_attempt"
                clock_request = request(config, design, leg, source["excluded_cells"], True)
                attempt_response = validate_request(attempt, clock_request, source, deck_sha)
                attempts.setdefault(design, {})[leg] = derive_attempt(attempt, attempt_response)
            fill_leg = (fillers[leg]["sizes"], fillers[leg]["fillers"]) if leg in fillers else (None, None)
            runs[design][leg] = derive_run(base, response, design, allowed[design][leg], areas[leg],
                                           config["constraints"], *fill_leg)
            files = Path("$SCRATCH/ihp-sg13cmos5l/files")
            work = Path("$SCRATCH") / f"{design}-{leg}"
            if clocked and runs[design][leg]["status"] == "routed":
                if (base / "extract.tcl").read_text() != extract_script(files, work, design, leg):
                    raise ValueError(f"{base}/extract.tcl differs from the routed inputs")
            if (base / "sta.log").is_file() or (base / "sta.tcl").is_file():
                script = sta_script(files, work, design, leg, config["constraints"])
                if (base / "sta.tcl").read_text() != script:
                    raise ValueError(f"{base}/sta.tcl differs from the archived settings")
            if design == config["designs"][0]:
                folder = record / "post_route_spef_probe" / leg
                answer = validate_request(folder, {**comparison, "post_route_spef": True}, source, deck_sha)
                probe[leg] = (answer["error"]["message"].split(" -- openroad invocation:")[0]
                              if "error" in answer else
                              f"accepted; spef_sta = {json.dumps(answer.get('spef_sta'))}")
    return {
        "config": config,
        "inputs": hashes(inputs),
        "allowed_cells": allowed,
        "cell_areas_um2": areas,
        "synthesis_ratios": synthesis_ratios,
        "post_route_spef_probe": probe,
        "runs": runs,
        **({"clocked_attempts": attempts} if attempts else {}),
        **({"synthesis_staged_liberty": synthesis["staged_liberty"]} if "staged_liberty" in synthesis else {}),
        **({"fill_cells": {leg: f["fillers"] for leg, f in fillers.items()}} if fillers else {}),
        "ratios": ratios(runs, synthesis_ratios),
    }


# ---------------------------------------------------------------- report

def cell(value, unit: str = "") -> str:
    return "missing" if value is None else f"{value}{unit}"


def no_wire_note(table: dict) -> str:
    if any(r["delay_without_wires"] is None for r in table.values()):
        return "A missing no-wire delay leaves the corresponding ratio unavailable."
    same = all(r["delay_without_wires"] == r["synthesis_delay"] for r in table.values())
    if same:
        return "Without wires, the delay ratios of the as-routed netlists equal the synthesis record's on every design."
    return "Without wires, the delay ratios **differ from** the synthesis record's on at least one design."


def historical_attempts(b: dict) -> list:
    lines = [
        "",
        "## The clock is not given to place-and-route",
        "",
        "With a clock in the request, `klt place-and-route` turns on timing-driven placement and repair.",
        "Each design was also run that way on both legs:",
        "",
        "| Design | Leg | Outcome with clock | Timing-driven area change | Core area (um2) | Wire (um) | Violations |",
        "|---|---|---|---|---|---|---|",
    ]
    for design, legs in b["clocked_attempts"].items():
        for leg, a in legs.items():
            lines.append(f"| {design} | {leg} | {a['status']} | {cell(a['timing_driven_area_delta'])} | "
                         f"{cell(a.get('core_area_um2'))} | {cell(a.get('wirelength_um'))} | "
                         f"{cell(a.get('drc_violations'))} |")
    failures = [(d, leg, a["message"]) for d, legs in b["clocked_attempts"].items()
                for leg, a in legs.items() if a["status"] == "failed"]
    if failures:
        lines += ["", "Exact messages of the failed runs:", ""]
        lines += [f"- `{d}` / `{leg}`: `{message}`" for d, leg, message in failures]
    if b.get("report_version", 1) >= 2:
        lines += ["",
                  "In the December 28 project runs, timing-driven placement's `fullyRebuffer` pass",
                  "assigned zero area cost to buffers because their Liberty cells omitted `area`.",
                  "Supplying their LEF areas eliminated the placement growth on all three designs.",
                  "[Clocked placement diagnosis](../../diagnostics/20261231-fa40bce/RECORD.md)",
                  "",
                  "The comparison runs below apply the virtual clock during extracted-wire timing only."]
    elif failures:
        # Reproduce the original Markdown from the December 28 record.
        lines += ["",
                  "These stop in placement, before routing, so they name no cell pin. The stage logs",
                  "(`<design>/<leg>/clocked_attempt/par.log`) show buffers inserted by the timing-driven placement",
                  "loop; why it does so on these views and not on the PDK's is **not established**. To treat both",
                  "legs alike, the six runs below give place-and-route no clock: placement is not timing-driven and",
                  "the tool inserts and resizes nothing."]
    return lines


def clocked_placement_notes(b: dict) -> list:
    project = b["config"]["legs"]["project"]
    original = project["liberty"]
    staged = b.get("synthesis_staged_liberty")
    lines = [
        "",
        "## Placement areas and cell timing",
        "",
        "The December 28 clocked project runs stopped at legalization (DPL-0038).",
        "OpenROAD's rebuffering pass had assigned zero area cost to buffers.",
        "This run supplies the LEF macro width × height in µm² for each matching project Liberty cell.",
        "Both place-and-route and extracted-wire STA read that staged Liberty. The PDK leg uses its synthesis Liberty.",
        "[Earlier comparison](../20261228-9e674fe/RECORD.md) · "
        "[Clocked placement diagnosis](../../diagnostics/20261231-fa40bce/RECORD.md)",
        "",
        f"- [{'Input' if staged else 'Characterized'} project Liberty](inputs/{original}), "
        f"SHA-256 `{b['inputs'][original]}`.",
        f"- [Staged project Liberty]({STAGED_LIBERTY}), SHA-256 `{b['artifacts'][STAGED_LIBERTY]}`.",
    ]
    if b["inputs"][project["cell_lef"]] == "eea21acaa91c882cd0312432c71c0705260aec2d0f5a2ee653173ea951269304":
        lines.append("- The redrawn LEF supplies 39 cell footprints. MUX4 has no macro and is excluded.")
    if b["inputs"][project["cell_lef"]] == TAP_COLUMN_LEF:
        lines.append("- The LEF carries the tap-column cells of #403: 39 cell footprints, MUX4 excluded. It is the "
                     "LEF of the synthesis record, so synthesis and routing share one geometry.")
    if b["inputs"][original] == "5b80e2acda6e43356fdbe0fc8ae7ed9f95c26a77363d429bb45f95642acc6843":
        lines.append("- The TT timing and power tables predate the 1680 nm output PMOS resize in "
                     "`s5l_nand3_1`, `s5l_nand3b_1` and `s5l_nand4_1` (#220).")
    if staged:
        full, resized = staged["sources"]["full"], staged["sources"]["resized"]
        lines += [
            "- The synthesis record staged that input Liberty from two characterization records (#416):",
            f"  - {', '.join(f'`{name}`' for name in staged['replaced_cells'])}, characterized after the 1680 nm",
            f"    output PMOS resize: `{resized['path']}`, SHA-256 `{resized['sha256']}`.",
            f"  - All other cells and the library header: `{full['path']}`, SHA-256 `{full['sha256']}`.",
        ]
    return lines


def fill_section(b: dict) -> list:
    """The post-route fill of each run, from decision record 0015."""
    runs = b["runs"]
    if not any("fill" in r for legs in runs.values() for r in legs.values()):
        return []
    cells = b["fill_cells"]
    project = ("The project leg places `s5l_fill_1`, drawn in this repository"
               if cells.get("project") == ["s5l_fill_1"] else
               "The project leg places " + ", ".join(f"`{c}`" for c in cells["project"]))
    lines = [
        "", "## Fill", "",
        "Empty sites are filled after routing, on both legs, with cells that are not in the",
        "synthesis mapping.", project,
        "([decision record 0015](../../../../spec/decision-records/0015-fill-cells.md)). It occupies",
        "one 420 nm site with two Metal1 rails, an N-well strip and no body tie. The PDK leg places",
        "its own `sg13cmos5l_fill_*` cells, widest first. Rows without logic stay empty so that",
        "no well consists of fillers alone.",
        "",
        "The instance area and DEF census in [Routed results](#routed-results) cover the logic",
        "before fill. The table here counts filler area separately. Each `<design>_filled.def`",
        "is derived from the routed DEF. OpenRCX reads the unfilled routing database, so the",
        "reported delays omit coupling to the added filler rails.",
        "",
        "| Design | Leg | Rows | Sites | Logic sites | Empty sites before fill | Fill instances by type | "
        "Fill sites | Empty sites after fill | Logic area (um2) | Fill area (um2) | Core area (um2) |",
        "|---|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|",
    ]
    for design, legs in runs.items():
        for leg, r in legs.items():
            if "fill" not in r:
                continue
            f = r["fill"]
            by_type = ", ".join(f"`{c}` x{f['fill_instances_by_type'][c]}" for c in cells[leg])
            lines.append(f"| {design} | {leg} | {f['rows']} | {f['sites']} | {f['sites'] - f['empty_sites']} | "
                         f"{f['empty_sites']} | {by_type} | {f['fill_sites']} | {f['remaining_empty_sites']} | "
                         f"{cell(r['instance_area_um2'])} | {cell(f['fill_area_um2'])} | {r['core_area_um2']} |")
    return lines


def render(b: dict) -> str:
    c, k = b["config"], b["config"]["constraints"]
    f = c["floorplan"]
    clocked = c.get("clocked_comparison", False)
    version = b.get("report_version", 1)
    filled = version >= 4
    # Version 4 used the pre-tap-column count even for the January 1 geometry.
    ties = "four `erc.missing_tie` findings"
    if version >= 5 and b["inputs"][c["legs"]["project"]["cell_lef"]] == TAP_COLUMN_LEF:
        ties = "one `erc.missing_tie` finding"
    lines = [
        ("# Filled routed comparison (issue #401)" if filled else
         "# Clocked routed comparison (issue #393)" if clocked else "# Routed comparison record (issue #362): PRELIMINARY"),
        "",
        "Written by `flow/routed/run_routed.py`; `routed.json` is the machine-readable copy.",
        "**Preliminary**: typical corner only (tt / 1.20 V / 25 C), pre-layout cell timing (the project",
        "Liberty is characterized from schematic netlists), and the abutment and coverage limits below.",
        "Every number is **simulated**, not measured. It grades no spec row; #30 owns the graded comparison.",
        "",
        f"- klt {b['tools']['klt']} (the repo pin), {b['tools']['openroad']}.",
        f"- PDK `ihp-sg13cmos5l` at commit `{b['pdk_commit']}`.",
        f"- Input netlists: the mapped netlists of `{c['synthesis_record']}`.",
        *([f"- Netlists and project physical views taken from `{c['input_record']}/inputs/`."]
          if c.get("input_record") else []),
        "",
        "## Shared request settings",
        "",
        "| Setting | Value |",
        "|---|---|",
        f"| Clock | {k['clock_period_ns']} ns virtual clock; input delay {k['input_delay_ns']} ns, output delay "
        f"{k['output_delay_ns']} ns; input slew {k['input_transition_ns']} ns; output load {k['output_load_pf']} pF |",
        ("| Where the clock applies | place-and-route and extracted-wire STA on both legs |" if clocked else
         "| Where the clock applies | extracted-wire timing only; **not** given to place-and-route (see below) |"),
        f"| Target utilization | {f['utilization_pct']} % |",
        f"| Requested placement density | {c['placement_density']:.2f} |",
        f"| Floorplan | `{f['method']}`, aspect ratio {f['aspect_ratio']}, core margin {f['core_margin_um']} um, "
        "snapped by OpenROAD to each library's site (`S5LCore` 0.42 x 3.36 um, `CoreSite` 0.48 x 3.78 um) |",
        f"| IO pins | {c['io']['layer_h']} horizontal edges, {c['io']['layer_v']} vertical |",
        f"| Signal routing layers | {c['route_layers']['low']} to {c['route_layers']['high']} |",
        ("| Power grid | none on either leg: no straps, taps or endcaps (`request.power` omitted); "
         "empty sites are filled after routing (see Fill) |" if filled else
         "| Power grid | none on either leg: no rails, straps, taps, fill or endcaps (`request.power` omitted) |"),
        "| Antenna repair | off on both legs (`antenna_diode: null`); the antenna check still runs |",
        f"| Seed | {c['seed']} |",
        f"| Wire extraction | OpenRCX with the PDK's `{c['rcx_rules']}` |",
    ]
    if clocked:
        lines += clocked_placement_notes(b)
    else:
        lines += historical_attempts(b)
    lines += fill_section(b)
    lines += [
        "",
        "## Routed results",
        "",
        "| Design | Leg | Status | Effective placement density | Instances | Instance area (um2) | "
        "Core area (um2) | Utilization | Wire (um) | Route violations | Unrouted / signal nets | "
        "Pin connectivity | Antenna violations | Delay, extracted wires (ns) | "
        "Delay, no wires (ns) | Cells outside allowed set |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    notes = []
    for design, legs in b["runs"].items():
        for leg, r in legs.items():
            if r["status"] != "routed":
                lines.append(f"| {design} | {leg} | failed |" + " missing |" * 13)
                notes.append(f"- `{design}` / `{leg}` did not route: `{r['message']}`")
                continue
            density = r["effective_placement_density"]
            density_text = "missing" if density is None else f"{density:.2f}"
            lines.append(
                f"| {design} | {leg} | routed | {density_text} | "
                f"{r['instance_count']} | {cell(r['instance_area_um2'])} | "
                f"{r['core_area_um2']} | {cell(r['core_utilization_pct'], ' %')} | {cell(r['wirelength_um'])} | "
                f"{cell(r['drc_violations'])} | {r['unrouted_nets']} / {r['signal_nets']} | "
                f"{r['pin_connectivity']} | {cell(r['antenna_violations'])} | {cell(r['delay_ns'])} | "
                f"{cell(r.get('delay_without_wires_ns'))} | "
                f"{', '.join(r['cells_outside_allowed_set']) or 'none'} |")
            if r["delay_ns"] is None:
                notes.append(f"`{design}` / `{leg}` delay is missing.\n\n```text\n{r['delay_missing']}\n```\n")
            if r["unrouted_names"]:
                notes.append(f"- `{design}` / `{leg}` unrouted nets: {', '.join(r['unrouted_names'])}")
    lines += [""] + notes + [""] if notes else [""]
    lines += [
        "Effective placement density is the target OpenROAD reported in `GPL-0023` in each `par.log`.",
        "OpenROAD can raise this target above the request. Utilization is the instance area divided by core area.",
        "",
        "The unrouted count covers signal nets with at least two terminals and no wire in the routed DEF.",
        "A zero count establishes wire presence only. The pin connectivity column gives klt's separate",
        "check status. An unchecked result leaves individual pin connections unverified.",
        "",
        *(["Route violations are OpenROAD's detailed router's own count against the tech LEF rules.",
           "Curated DRC, gate-level LVS and the signal-terminal probe of the filled project blocks are in",
           "`flow/routed/verification/`. The census is of each run's **as-routed** netlist,"]
          if filled else
          ["Route violations are OpenROAD's detailed router's own count against the tech LEF rules; no",
           "`klt drc` or LVS was run on the routed blocks. The census is of each run's **as-routed** netlist,"]),
        "against the leg's eligible cells in the synthesis record.",
        "",
        "## Ratios, project / pdk_restricted",
        "",
        "| Design | Area: synthesis | Area: routed instances | Area: routed core | Wire length | "
        "Delay: synthesis | Delay: routed, no wires | Delay: routed, extracted wires |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for design, r in b["ratios"].items():
        lines.append(f"| {design} | " + " | ".join(cell(r[key], "x") for key in (
            "synthesis_area", "instance_area", "core_area", "wirelength", "synthesis_delay",
            "delay_without_wires", "delay")) + " |")
    lines += [
        "",
        no_wire_note(b["ratios"]),
        "",
        "Both legs were floorplanned at the same **fixed target utilization**, so the core-area ratio",
        "largely follows the instance-area ratio (plus site snapping). It does **not** measure the highest",
        "density each library can reach, and it is not an achievable-area result.",
        "",
        "## Limits",
        "",
        "- Preliminary: one corner; cell timing is pre-layout for the project library; wires are extracted,",
        "  cell interiors are not.",
        *(["- Placement starts from the delay-blind x1 synthesis mappings and enables timing-driven repair."]
          if clocked else ["- The netlists are the delay-blind x1 mappings of the synthesis record, and nothing is buffered or",
                           "  resized afterwards. Neither library's timing-optimised delay is shown."]),
        *(["- No power grid, straps, endcaps, antenna diodes or clock tree on either leg. The project library",
           "  has no tap, antenna or clock-buffer cells, and no drive above what `design/cells.json` lists.",
           "  Fillers carry the rails and an N-well strip only; a row without a logic cell stays empty."]
          if filled else
          ["- No power grid, taps, fill, endcaps, antenna diodes or clock tree on either leg. The project library",
           "  has no fill, tap, antenna or clock-buffer cells, and no drive above what `design/cells.json` lists."]),
        "- Abutment: its DRC rows are clean only for the curated deck's rules and the tested orderings",
        f"  (`layout/drc-lvs/README.md`). The 39-cell ERC row reports {ties}, which",
        "  `layout/erc/README.md` attributes to the substrate model. Placement here makes new neighbour",
        "  orderings that are unchecked.",
        "- Routability is shown for three small designs at one utilization: router tracks on Metal2/Metal4",
        "  are 0.48 um and project cell pins are on 0.42 um (`spec/target-spec.md`, \"Routing grid\").",
        "- The PDK's extraction rules file declares 7 metal layers while this stack has 5; "
        + ("some runs" if any(r.get("uses_topmetal1") for legs in b["runs"].values() for r in legs.values())
           else "no run") + " routes",
        "  signal wire on TopMetal1, where that difference would matter most. The rules were not validated here.",
        "- `klt place-and-route`'s own `post_route_spef` was not used. Probe on `add16`, exact outcome:",
    ]
    lines += [f"  - `{leg}`: `{message}`" for leg, message in b["post_route_spef_probe"].items()]
    lines += [
        "- One seed. Three designs sample three shapes, not a workload.",
        "",
        "## Checking and reproducing",
        "",
        "The checker uses the configuration, synthesis summary, mapped netlists and project views saved under `inputs/`.",
        "It checks the requests and derives the figures from this record's files.",
        "",
        "```",
        "python3 -I flow/routed/run_routed.py --record <this record> --check",
        "scripts/setup-env.sh && source .cache/env.sh",
        ".venv/bin/python -I flow/routed/run_routed.py --record <new record dir>",
        "```",
        "",
    ]
    return "\n".join(lines)


# ---------------------------------------------------------------- running

class Runner:
    def __init__(self, config: dict, work: Path, sizes: dict = None):
        self.config, self.work, self.sizes = config, work, sizes or {}
        self.pdk = Path(os.environ["PDK_ROOT"]) / "ihp-sg13cmos5l"
        self.root = work / "ihp-sg13cmos5l"
        self.env = {**os.environ, "PDK_ROOT": str(self.root)}

    def clean(self, text: str) -> str:
        for path, name in ((self.work, "$SCRATCH"), (ROOT, "$REPO"), (Path.home(), "$HOME")):
            text = text.replace(str(path), name)
        return text

    def stage_pdk(self, inputs: Path) -> None:
        """A `klt-pdk.json` root: both libraries over one tech LEF."""
        from klayout import db  # the pinned klt's wheel

        files = self.root / "files"
        files.mkdir(parents=True)
        descriptor = {"schema_version": 1, "variant": "ihp-sg13cmos5l",
                      "assets": {"libs_ref": "files", "klayout": None}, "liberty": {}, "views": {}}
        shutil.copy(self.pdk / self.config["tech_lef"], files / "tech.lef")
        shutil.copy(self.pdk / self.config["rcx_rules"], files / "rcx.rules")
        for leg, spec in self.config["legs"].items():
            base = inputs if leg == "project" else self.pdk
            library = spec["cell_library"]
            liberty = files / f"{leg}.lib"
            if leg == "project" and self.config.get("clocked_comparison"):
                synthesis = load(inputs / self.config["synthesis_record"] / "benchmark.json")
                liberty.write_bytes(project_deck(inputs, self.config, synthesis))
            else:
                shutil.copy(base / spec["liberty"], liberty)
            shutil.copy(base / spec["cell_lef"], files / f"{leg}.lef")
            if leg == "project":
                layout = db.Layout()
                for gds in sorted((inputs / PROJECT_GDS).glob("*.gds")):
                    layout.read(str(gds))
                layout.write(str(files / f"{leg}.gds"))
            else:
                shutil.copy(self.pdk / "libs.ref/sg13cmos5l_stdcell/gds/sg13cmos5l_stdcell.gds",
                            files / f"{leg}.gds")
            descriptor["liberty"][library] = {self.config["corner"]: f"files/{leg}.lib"}
            descriptor["views"][library] = {"cell_lef": f"files/{leg}.lef", "gds": f"files/{leg}.gds",
                                            "tech_lef": {"nom": "files/tech.lef"}}
        (self.root / "klt-pdk.json").write_text(json.dumps(descriptor, indent=2) + "\n")

    def par(self, work: Path, request: dict, netlist: Path, save: Path) -> dict:
        work.mkdir(parents=True)
        save.mkdir(parents=True)
        shutil.copy(netlist, work / request["netlist"])
        text = json.dumps(request, indent=2) + "\n"
        (work / "request.json").write_text(text)
        (save / "request.json").write_text(text)
        done = subprocess.run(
            ["klt", "place-and-route", "request.json", "--pdk", "ihp-sg13cmos5l", "--pdk-root", str(self.root),
             "--backend", "local", "--format", "json"], cwd=work, env=self.env, capture_output=True, text=True)
        try:
            response = json.loads(done.stdout or done.stderr[done.stderr.index("{"):])
        except ValueError:
            raise SystemExit(f"klt exit {done.returncode} without a JSON report:\n{done.stderr[-2000:]}")
        (save / "response.json").write_text(self.clean(json.dumps(response, indent=2)) + "\n")
        (save / "warnings.log").write_text(self.clean(done.stderr if done.stdout else ""))
        # The retained logs are in random-named directories; order them by stage.
        logs = {}
        for invocation in (work / "out/openroad-logs").glob("*/invocation.json"):
            logs[load(invocation)["script_name"]] = (invocation.parent / "stdout.log").read_text()
        (save / "par.log").write_text(self.clean("".join(
            f"===== {stage} =====\n{logs[name]}\n" for stage in STAGES
            for name in logs if name.endswith(f"_{stage}.tcl"))))
        return response

    def openroad(self, work: Path, save: Path, name: str, script: str) -> bool:
        (work / f"{name}.tcl").write_text(script)
        done = subprocess.run(["openroad", "-no_init", "-exit", f"{name}.tcl"], cwd=work, env=self.env,
                              capture_output=True, text=True)
        (save / f"{name}.tcl").write_text(self.clean(script))
        log = self.clean(done.stdout + done.stderr)
        (save / f"{name}.log").write_text(f"{log}\nKLT_EXIT {done.returncode}\n")
        return done.returncode == 0 and not stage_error(log, name)

    def extract_and_time(self, work: Path, save: Path, design: str, leg: str) -> None:
        files, k = self.root / "files", self.config["constraints"]
        for name in (f"{design}.v", f"{design}.def", f"{design}_route_drc.rpt"):
            (save / name).write_text(self.clean((work / "out" / name).read_text()))
        if leg in self.sizes:
            spec = self.sizes[leg]
            text, _ = fill.fill_def((save / f"{design}.def").read_text(),
                                    {name: w for name, (w, _) in spec["sizes"].items()}, spec["fillers"])
            (save / FILLED_DEF.format(design)).write_text(text)
        extracted = self.openroad(work, save, "extract", extract_script(files, work, design, leg))
        spef = work / f"{design}.spef"
        if not extracted or not spef.is_file():
            return
        (save / spef.name).write_text(self.clean(spef.read_text()))
        self.openroad(work, save, "sta", sta_script(files, work, design, leg, k))


def hashes(root: Path) -> dict:
    """Digest every file under `root`."""
    return {str(p.relative_to(root)): sha256(p) for p in sorted(root.rglob("*")) if p.is_file()}


def artifact_hashes(record: Path) -> dict:
    """The input snapshot has its own digest map, separate from tool artifacts."""
    return {path: digest for path, digest in hashes(record).items() if Path(path).parts[0] != "inputs"}


def snapshot_inputs(record: Path, config_path: Path = CONFIG, pdk: Path = None) -> None:
    """Freeze the repo inputs before starting the flow. PDK files come from the installed variant."""
    inputs = record / "inputs"
    config_bytes = config_path.read_bytes()
    config = json.loads(config_bytes)
    if previous := config.get("input_record"):
        # Keep the mapped netlists, LEF, Liberty and GDS from one run together.
        archive = ROOT / previous
        shutil.copytree(archive / "inputs", inputs)
        if hashes(inputs) != load(archive / "routed.json")["inputs"]:
            raise ValueError(f"{previous}: archived inputs differ from routed.json")
    else:
        project = config["legs"]["project"]
        synthesis_dir = Path(config["synthesis_record"])
        paths = [synthesis_dir / "benchmark.json", project["liberty"], project["cell_lef"]]
        synthesis = load(ROOT / paths[0])
        for design in config["designs"]:
            for leg in LEGS:
                netlist = synthesis["designs"][design]["legs"][leg]["netlist"]
                paths.append(synthesis_dir / design / leg / netlist)
        paths.extend(p.relative_to(ROOT) for p in sorted((ROOT / PROJECT_GDS).glob("*.gds")))
        if "fill" in config:
            # The filler views and the PDK cell LEF, whose macro sizes the fill of each leg reads.
            paths += [Path(config["fill"]["project"]["lef"]), Path(config["fill"]["project"]["gds"]),
                      Path(config["legs"]["pdk_restricted"]["cell_lef"])]
        for path in paths:
            source = ROOT if (ROOT / path).is_file() else pdk
            if source is None or not (source / path).is_file():
                raise ValueError(f"{path}: not in the repository; set PDK_ROOT to the installed PDK")
            (inputs / path).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source / path, inputs / path)

    saved_config = inputs / CONFIG_PATH
    saved_config.parent.mkdir(parents=True, exist_ok=True)
    saved_config.write_bytes(config_bytes)


def build(record: Path, work: Path, config_path: Path = CONFIG) -> None:
    staged = work / "record"
    pdk = Path(os.environ["PDK_ROOT"]) / "ihp-sg13cmos5l" if os.environ.get("PDK_ROOT") else None
    snapshot_inputs(staged, config_path, pdk)
    config, synthesis = read_inputs(staged / "inputs")
    synthesis_dir = staged / "inputs" / config["synthesis_record"]
    pinned = load(ROOT / "layout/toolchain.json")["klt"]["version_reported"]
    klt = subprocess.run(["klt", "--version"], capture_output=True, text=True, check=True).stdout.strip()
    if klt != f"klt {pinned}":
        raise SystemExit(f"{klt!r} on PATH is not the pinned klt {pinned}; source .cache/env.sh")
    runner = Runner(config, work, fill_sizes(staged / "inputs", config, synthesis))
    pdk_commit = load(ROOT / "sim/pdk.json")["pinned_commit"]
    if (runner.pdk / ".fetched-version").read_text().strip() != pdk_commit:
        raise SystemExit("installed PDK is not at the pinned commit")
    if synthesis["pdk"]["commit"] != pdk_commit:
        raise SystemExit("installed PDK differs from the synthesis record")
    for name in ("tech_lef", "cell_lef", "liberty"):
        view = synthesis["pdk"][name]
        if sha256(runner.pdk / view["path"]) != view["sha256"]:
            raise SystemExit(f"{view['path']}: differs from the synthesis record")
    runner.stage_pdk(staged / "inputs")
    clocked = config.get("clocked_comparison", False)
    if clocked:
        staged_lib = staged / STAGED_LIBERTY
        staged_lib.parent.mkdir()
        shutil.copyfile(runner.root / "files/project.lib", staged_lib)

    for design in config["designs"]:
        legs = synthesis["designs"][design]["legs"]
        for leg in LEGS:
            netlist = synthesis_dir / design / leg / legs[leg]["netlist"]
            save, run = staged / design / leg, work / f"{design}-{leg}"
            excluded = legs[leg]["excluded_cells"]
            comparison = request(config, design, leg, excluded, clocked)
            response = runner.par(run, comparison, netlist, save)
            if "error" not in response:
                runner.extract_and_time(run, save, design, leg)
            if not clocked:
                runner.par(work / f"{design}-{leg}-clocked", request(config, design, leg, excluded, True),
                           netlist, save / "clocked_attempt")
            if design == config["designs"][0]:
                runner.par(work / f"{design}-{leg}-spef", {**comparison, "post_route_spef": True},
                           netlist, staged / "post_route_spef_probe" / leg)
            print(f"{design} / {leg}: done", flush=True)
    shutil.copy(runner.root / "klt-pdk.json", staged / "klt-pdk.json")

    openroad = subprocess.run(["openroad", "-version"], capture_output=True, text=True, check=True).stdout.split()
    summary = {
        "schema_version": 1, "report_version": 5 if "fill" in config else 3 if clocked else 2,
        "kind": "routed-comparison", "status": "preliminary",
        "tools": {"klt": pinned, "openroad": "openroad " + openroad[0]},
        "pdk_commit": pdk_commit,
        "pdk_files": {path: sha256(runner.pdk / path) for path in [
            config["tech_lef"], config["rcx_rules"], config["legs"]["pdk_restricted"]["liberty"],
            config["legs"]["pdk_restricted"]["cell_lef"]]},
        **derive(staged),
        "artifacts": artifact_hashes(staged),
    }
    (staged / "routed.json").write_text(json.dumps(summary, indent=2) + "\n")
    (staged / "RECORD.md").write_text(render(summary))
    publish(staged, record)


def publish(staged: Path, record: Path) -> None:
    """Rename a complete, nonempty directory. A concurrent winner makes rename fail."""
    record.parent.mkdir(parents=True, exist_ok=True)
    if record.exists():
        raise FileExistsError(record)
    try:
        staged.rename(record)
    except OSError as error:
        if error.errno != errno.EXDEV:
            raise
        # --scratch may be on another filesystem. Copy privately, then rename locally.
        with tempfile.TemporaryDirectory(dir=record.parent) as tmp:
            local = Path(tmp) / "record"
            shutil.copytree(staged, local)
            local.rename(record)


def check_record(record: Path) -> list:
    summary = load(record / "routed.json")
    problems = []
    saved = artifact_hashes(record)
    for path in sorted(saved.keys() - summary["artifacts"].keys() - {"routed.json", "RECORD.md"}):
        problems.append(f"file not in the record: {path}")
    for path, digest in summary["artifacts"].items():
        if saved.get(path) != digest:
            problems.append(f"artifact missing or changed: {path}")
    if problems:
        return problems
    try:
        derived = derive(record)
    except (OSError, KeyError, ValueError, TypeError, IndexError) as error:
        return [str(error)]
    for key, value in derived.items():
        if summary.get(key) != value:
            problems.append(f"routed.json: {key} differs from the saved files")
    if "synthesis_staged_liberty" in summary and "synthesis_staged_liberty" not in derived:
        problems.append("routed.json: synthesis_staged_liberty differs from the saved files")
    for design, legs in derived["runs"].items():
        for leg, run in legs.items():
            if run.get("cells_outside_allowed_set"):
                problems.append(f"{design}/{leg}: cells outside the allowed set")
    if not problems and (record / "RECORD.md").read_text() != render(summary):
        problems.append("RECORD.md differs from routed.json")
    return problems


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--record", type=Path, required=True)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--config", type=Path, help="configuration for a new run (default flow/routed/config.json)")
    parser.add_argument("--scratch", type=Path, help="parent of this run's own working directory")
    args = parser.parse_args(argv)
    record = args.record.resolve()
    if args.check:
        if args.config:
            parser.error("--check reads the configuration saved with the record")
        problems = check_record(record)
        for problem in problems:
            print(f"check: {problem}", file=sys.stderr)
        print("check: FAIL" if problems else "check: OK")
        return 1 if problems else 0
    if record.exists():
        print(f"{record} exists; records are never overwritten", file=sys.stderr)
        return 2
    if args.scratch:
        args.scratch.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="routed-", dir=args.scratch) as tmp:
        try:
            build(record, Path(tmp).resolve(), args.config or CONFIG)
        except OSError as error:
            if not isinstance(error, FileExistsError) and error.errno != errno.ENOTEMPTY:
                raise
            print(f"{record} exists; records are never overwritten", file=sys.stderr)
            return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
