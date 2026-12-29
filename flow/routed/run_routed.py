#!/usr/bin/env python3
"""Preliminary routed comparison of this library against the PDK's own cells.

For each design and leg it takes the mapped netlist of the committed synthesis
record, places and routes it with the pinned `klt place-and-route`, extracts the
routed wires with OpenRCX and the PDK's rules, and times the as-routed netlist
with OpenSTA. The record is a new directory and is never overwritten.

    source .cache/env.sh
    python3 -I flow/routed/run_routed.py --record flow/routed/records/<date>-<sha>
    python3 -I flow/routed/run_routed.py --record <record> --check

`--check` needs no tools: it re-hashes the saved files and repo inputs,
re-derives every figure from the saved files and re-renders RECORD.md.
Stdlib only; a fresh run also needs the KLayout wheel of the pinned klt.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "flow/routed/config.json"
LEGS = ("project", "pdk_restricted")
STAGES = ("floorplan", "place", "cts", "route")


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path: Path) -> dict:
    return json.loads(path.read_text())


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


def lef_areas(lef: str) -> dict:
    areas = {}
    for name, body in re.findall(r"^MACRO (\S+)$(.*?)^END \1$", lef, re.M | re.S):
        width, height = re.search(r"\bSIZE\s+([\d.]+)\s+BY\s+([\d.]+)", body).groups()
        areas[name] = float(width) * float(height)
    return areas


def sta_delay(log: str, label: str, input_delay_ns: float) -> dict:
    """Worst max-path data delay of the `report_checks` JSON printed after `label`."""
    start = log.index('{"checks"', log.index(f"===STA_{label}==="))
    report, _ = json.JSONDecoder().raw_decode(log, start)
    path = min((p for p in report["checks"] if p["path_type"] == "max"), key=lambda p: p["slack"])
    stages = path["source_path"]
    return {"delay_ns": round(stages[-1]["arrival"] * 1e9 - input_delay_ns, 4),
            "startpoint": stages[0]["pin"], "endpoint": stages[-1]["pin"]}


def derive_run(run_dir: Path, design: str, allowed: list, areas: dict, constraints: dict) -> dict:
    """Every figure of one routed run, from its saved files. Missing stays missing."""
    response = load(run_dir / "response.json")
    if "error" in response:
        return {"status": "failed", "message": response["error"]["message"]}
    counts = instances((run_dir / f"{design}.v").read_text())
    outside = sorted(set(counts) - set(allowed))
    extract = (run_dir / "extract.log").read_text()
    nets, unrouted, odb_insts = map(int, re.search(
        r"^KLT_NETS (\d+) UNROUTED (\d+) INSTANCES (\d+)$", extract, re.M).groups())
    if sum(counts.values()) != odb_insts:
        raise ValueError(f"{run_dir.name}: netlist census {sum(counts.values())} != database {odb_insts}")
    instance_area = sum(areas[c] * n for c, n in counts.items() if c in areas)
    definition = (run_dir / f"{design}.def").read_text()
    routed_nets = definition[definition.index("\nNETS "):definition.index("\nEND NETS")]
    result = {
        "status": "routed",
        "instance_count": sum(counts.values()),
        "instance_counts_by_type": dict(sorted(counts.items())),
        "cells_outside_allowed_set": outside,
        "instance_area_um2": round(instance_area, 4),
        "core_area_um2": response["core_area_um2"],
        "core_utilization_pct": round(100 * instance_area / response["core_area_um2"], 2),
        "wirelength_um": response["wirelength_um"],
        "drc_violations": response["route_drc_violation_count"],
        "antenna_violations": response["antenna_violation_count"],
        "signal_nets": nets,
        "unrouted_nets": unrouted,
        "unrouted_names": re.findall(r"^KLT_UNROUTED (.*)$", extract, re.M),
        "uses_topmetal1": bool(re.search(r"\b(ROUTED|NEW) TopMetal1\b", routed_nets)),
    }
    sta = (run_dir / "sta.log").read_text()
    try:
        annotation = re.search(r"Found (\d+) unannotated drivers\.[\s\S]*?"
                               r"Found (\d+) partially unannotated drivers\.", sta)
        if not annotation or annotation.groups() != ("0", "0"):
            raise ValueError("parasitic annotation is incomplete: "
                             + (annotation[0] if annotation else "no annotation report"))
        wired = sta_delay(sta, "SPEF", constraints["input_delay_ns"])
        result.update(delay_ns=wired["delay_ns"], startpoint=wired["startpoint"], endpoint=wired["endpoint"],
                      delay_without_wires_ns=sta_delay(sta, "NOWIRE", constraints["input_delay_ns"])["delay_ns"])
    except (ValueError, KeyError) as error:
        result.update(delay_ns=None, delay_missing=str(error))
    return result


def derive_attempt(attempt_dir: Path) -> dict:
    """A run of the same request with the clock given to place-and-route."""
    response = load(attempt_dir / "response.json")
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


def derive(record: Path, summary: dict, areas: dict) -> tuple:
    config = summary["config"]
    runs, attempts = {}, {}
    for design in config["designs"]:
        runs[design], attempts[design] = {}, {}
        for leg in LEGS:
            base = record / design / leg
            runs[design][leg] = derive_run(base, design, summary["allowed_cells"][design][leg],
                                           areas[leg], config["constraints"])
            attempts[design][leg] = derive_attempt(base / "clocked_attempt")
    return runs, attempts, ratios(runs, summary["synthesis_ratios"])


# ---------------------------------------------------------------- report

def cell(value, unit: str = "") -> str:
    return "missing" if value is None else f"{value}{unit}"


def no_wire_note(table: dict) -> str:
    same = all(r["delay_without_wires"] == r["synthesis_delay"] for r in table.values())
    if same:
        return "Without wires, the delay ratios of the as-routed netlists equal the synthesis record's on every design."
    return "Without wires, the delay ratios **differ from** the synthesis record's on at least one design."


def render(b: dict) -> str:
    c, k = b["config"], b["config"]["constraints"]
    f = c["floorplan"]
    lines = [
        "# Routed comparison record (issue #362): PRELIMINARY",
        "",
        "Written by `flow/routed/run_routed.py`; `routed.json` is the machine-readable copy.",
        "**Preliminary**: typical corner only (tt / 1.20 V / 25 C), pre-layout cell timing (the project",
        "Liberty is characterized from schematic netlists), and the abutment and coverage limits below.",
        "Every number is **simulated**, not measured. It grades no spec row; #30 owns the graded comparison.",
        "",
        f"- klt {b['tools']['klt']} (the repo pin), {b['tools']['openroad']}.",
        f"- PDK `ihp-sg13cmos5l` at commit `{b['pdk_commit']}`.",
        f"- Input netlists: the mapped netlists of `{c['synthesis_record']}`.",
        "",
        "## Settings, identical on all six runs",
        "",
        "| Setting | Value |",
        "|---|---|",
        f"| Clock | {k['clock_period_ns']} ns virtual clock; input delay {k['input_delay_ns']} ns, output delay "
        f"{k['output_delay_ns']} ns; input slew {k['input_transition_ns']} ns; output load {k['output_load_pf']} pF |",
        "| Where the clock applies | extracted-wire timing only; **not** given to place-and-route (see below) |",
        f"| Target utilization | {f['utilization_pct']} % |",
        f"| Placement density | {c['placement_density']} |",
        f"| Floorplan | `{f['method']}`, aspect ratio {f['aspect_ratio']}, core margin {f['core_margin_um']} um, "
        "snapped by OpenROAD to each library's site (`S5LCore` 0.42 x 3.36 um, `CoreSite` 0.48 x 3.78 um) |",
        f"| IO pins | {c['io']['layer_h']} horizontal edges, {c['io']['layer_v']} vertical |",
        f"| Signal routing layers | {c['route_layers']['low']} to {c['route_layers']['high']} |",
        "| Power grid | none on either leg: no rails, straps, taps, fill or endcaps (`request.power` omitted) |",
        "| Antenna repair | off on both legs (`antenna_diode: null`); the antenna check still runs |",
        f"| Seed | {c['seed']} |",
        f"| Wire extraction | OpenRCX with the PDK's `{c['rcx_rules']}` |",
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
        lines += ["",
                  "These stop in placement, before routing, so they name no cell pin. The stage logs",
                  "(`<design>/<leg>/clocked_attempt/par.log`) show buffers inserted by the timing-driven placement",
                  "loop; why it does so on these views and not on the PDK's is **not established**. To treat both",
                  "legs alike, the six runs below give place-and-route no clock: placement is not timing-driven and",
                  "the tool inserts and resizes nothing."]
    lines += [
        "",
        "## Routed results",
        "",
        "| Design | Leg | Status | Instances | Instance area (um2) | Core area (um2) | Utilization | Wire (um) | "
        "Route violations | Unrouted / signal nets | Antenna violations | Delay, extracted wires (ns) | "
        "Delay, no wires (ns) | Cells outside allowed set |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    notes = []
    for design, legs in b["runs"].items():
        for leg, r in legs.items():
            if r["status"] != "routed":
                lines.append(f"| {design} | {leg} | failed |" + " missing |" * 11)
                notes.append(f"- `{design}` / `{leg}` did not route: `{r['message']}`")
                continue
            lines.append(
                f"| {design} | {leg} | routed | {r['instance_count']} | {r['instance_area_um2']} | "
                f"{r['core_area_um2']} | {r['core_utilization_pct']} % | {cell(r['wirelength_um'])} | "
                f"{cell(r['drc_violations'])} | {r['unrouted_nets']} / {r['signal_nets']} | "
                f"{cell(r['antenna_violations'])} | {cell(r['delay_ns'])} | {cell(r.get('delay_without_wires_ns'))} | "
                f"{', '.join(r['cells_outside_allowed_set']) or 'none'} |")
            if r["delay_ns"] is None:
                notes.append(f"- `{design}` / `{leg}` delay is missing: {r['delay_missing']}")
            if r["unrouted_names"]:
                notes.append(f"- `{design}` / `{leg}` unrouted nets: {', '.join(r['unrouted_names'])}")
    lines += [""] + notes + [""] if notes else [""]
    lines += [
        "Route violations are OpenROAD's detailed router's own count against the tech LEF rules; no",
        "`klt drc` or LVS was run on the routed blocks. The census is of each run's **as-routed** netlist,",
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
        "- The netlists are the delay-blind x1 mappings of the synthesis record, and nothing is buffered or",
        "  resized afterwards. Neither library's timing-optimised delay is shown.",
        "- No power grid, taps, fill, endcaps, antenna diodes or clock tree on either leg. The project library",
        "  has no fill, tap, antenna or clock-buffer cells, and no drive above what `design/cells.json` lists.",
        "- Abutment: its DRC rows are clean only for the curated deck's rules and the tested orderings",
        "  (`layout/drc-lvs/README.md`). The 39-cell ERC row reports four `erc.missing_tie` findings, which",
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
    def __init__(self, config: dict, work: Path):
        self.config, self.work = config, work
        self.pdk = Path(os.environ["PDK_ROOT"]) / "ihp-sg13cmos5l"
        self.root = work / "ihp-sg13cmos5l"
        self.env = {**os.environ, "PDK_ROOT": str(self.root)}

    def clean(self, text: str) -> str:
        for path, name in ((self.work, "$SCRATCH"), (ROOT, "$REPO"), (Path.home(), "$HOME")):
            text = text.replace(str(path), name)
        return text

    def stage_pdk(self) -> None:
        """A `klt-pdk.json` root: both libraries over one tech LEF."""
        from klayout import db  # the pinned klt's wheel

        files = self.root / "files"
        files.mkdir(parents=True)
        descriptor = {"schema_version": 1, "variant": "ihp-sg13cmos5l",
                      "assets": {"libs_ref": "files", "klayout": None}, "liberty": {}, "views": {}}
        shutil.copy(self.pdk / self.config["tech_lef"], files / "tech.lef")
        shutil.copy(self.pdk / self.config["rcx_rules"], files / "rcx.rules")
        for leg, spec in self.config["legs"].items():
            base = ROOT if leg == "project" else self.pdk
            library = spec["cell_library"]
            shutil.copy(base / spec["liberty"], files / f"{leg}.lib")
            shutil.copy(base / spec["cell_lef"], files / f"{leg}.lef")
            if leg == "project":
                layout = db.Layout()
                for gds in sorted((ROOT / "layout/gds").glob("*.gds")):
                    layout.read(str(gds))
                layout.write(str(files / f"{leg}.gds"))
            else:
                shutil.copy(self.pdk / "libs.ref/sg13cmos5l_stdcell/gds/sg13cmos5l_stdcell.gds",
                            files / f"{leg}.gds")
            descriptor["liberty"][library] = {self.config["corner"]: f"files/{leg}.lib"}
            descriptor["views"][library] = {"cell_lef": f"files/{leg}.lef", "gds": f"files/{leg}.gds",
                                            "tech_lef": {"nom": "files/tech.lef"}}
        (self.root / "klt-pdk.json").write_text(json.dumps(descriptor, indent=2) + "\n")

    def request(self, design: str, leg: str, allowed: list, clocked: bool) -> dict:
        c, spec = self.config, self.config["legs"][leg]
        cells = re.findall(r'^\s*cell\s*\(\s*"?(\w+)', (self.root / "files" / f"{leg}.lib").read_text(), re.M)
        request = {
            "schema": "klt.place_and_route.request/1", "engine": "openroad",
            "netlist": f"{design}_synth.v", "hdl_toplevel": design,
            "pdk": {"cell_library": spec["cell_library"], "corner": c["corner"], "sweep_corners": []},
            "floorplan": {**c["floorplan"], "site": spec["site"]},
            "placement_density": c["placement_density"], "io": c["io"],
            "library": {"cts_buffer": spec["cts_buffer"], "antenna_diode": None,
                        "route_layers": c["route_layers"], "dont_use": sorted(set(cells) - set(allowed))},
            "seed": c["seed"], "target_stage": "route", "portable_paths": True,
            "outputs": {"dir": "out"},
        }
        if clocked:
            request["constraints"] = {key: c["constraints"][key]
                                      for key in ("clock_period_ns", "input_delay_ns", "output_delay_ns")}
        return request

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

    def openroad(self, work: Path, save: Path, name: str, script: str) -> None:
        (work / f"{name}.tcl").write_text(script)
        done = subprocess.run(["openroad", "-no_init", "-exit", f"{name}.tcl"], cwd=work, env=self.env,
                              capture_output=True, text=True)
        (save / f"{name}.tcl").write_text(self.clean(script))
        (save / f"{name}.log").write_text(self.clean(done.stdout + done.stderr))
        if done.returncode:
            print(f"{work.name}: openroad {name} failed; see {save / name}.log", file=sys.stderr)

    def extract_and_time(self, work: Path, save: Path, design: str, leg: str) -> None:
        files, k = self.root / "files", self.config["constraints"]
        self.openroad(work, save, "extract", f"""read_liberty {files}/{leg}.lib
read_db {work}/out/{design}_route.odb
define_process_corner -ext_model_index 0 X
extract_parasitics -ext_model_file {files}/rcx.rules
write_spef {work}/{design}.spef
set n 0
set u 0
foreach net [[ord::get_db_block] getNets] {{
  if {{[$net getSigType] in {{POWER GROUND}}}} continue
  if {{[llength [$net getITerms]] + [llength [$net getBTerms]] < 2}} continue
  incr n
  if {{[$net getWire] eq "NULL"}} {{ incr u; puts "KLT_UNROUTED [$net getName]" }}
}}
puts "KLT_NETS $n UNROUTED $u INSTANCES [llength [[ord::get_db_block] getInsts]]"
""")
        report = "report_checks -path_delay max -group_path_count 1 -endpoint_path_count 1 -format json -digits 9"
        self.openroad(work, save, "sta", f"""read_liberty {files}/{leg}.lib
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
""")
        for name in (f"{design}.v", f"{design}.def", f"{design}_route_drc.rpt"):
            (save / name).write_text(self.clean((work / "out" / name).read_text()))
        (save / f"{design}.spef").write_text(self.clean((work / f"{design}.spef").read_text()))


def library_areas(config: dict, pdk: Path) -> dict:
    return {leg: lef_areas(((ROOT if leg == "project" else pdk) / spec["cell_lef"]).read_text())
            for leg, spec in config["legs"].items()}


def build(record: Path, work: Path) -> None:
    config = load(CONFIG)
    synthesis_dir = ROOT / config["synthesis_record"]
    synthesis = load(synthesis_dir / "benchmark.json")
    for key, value in synthesis["settings"]["constraints"].items():
        if key in config["constraints"] and config["constraints"][key] != value:
            raise SystemExit(f"config.json: {key} differs from the synthesis record")
    pinned = load(ROOT / "layout/toolchain.json")["klt"]["version_reported"]
    klt = subprocess.run(["klt", "--version"], capture_output=True, text=True, check=True).stdout.strip()
    if klt != f"klt {pinned}":
        raise SystemExit(f"{klt!r} on PATH is not the pinned klt {pinned}; source .cache/env.sh")
    runner = Runner(config, work)
    pdk_commit = load(ROOT / "sim/pdk.json")["pinned_commit"]
    if (runner.pdk / ".fetched-version").read_text().strip() != pdk_commit:
        raise SystemExit("installed PDK is not at the pinned commit")
    runner.stage_pdk()

    staged = work / "record"
    staged.mkdir()
    allowed, probe = {}, {}
    for design in config["designs"]:
        legs = synthesis["designs"][design]["legs"]
        allowed[design] = {leg: legs[leg]["eligible_cells"] for leg in LEGS}
        for leg in LEGS:
            netlist = synthesis_dir / design / leg / legs[leg]["netlist"]
            if sha256(netlist) != legs[leg]["netlist_sha256"]:
                raise SystemExit(f"{netlist}: differs from the synthesis record")
            save, run = staged / design / leg, work / f"{design}-{leg}"
            response = runner.par(run, runner.request(design, leg, allowed[design][leg], False), netlist, save)
            if "error" not in response:
                runner.extract_and_time(run, save, design, leg)
            runner.par(work / f"{design}-{leg}-clocked", runner.request(design, leg, allowed[design][leg], True),
                       netlist, save / "clocked_attempt")
            if design == config["designs"][0]:
                request = runner.request(design, leg, allowed[design][leg], False)
                request["post_route_spef"] = True
                answer = runner.par(work / f"{design}-{leg}-spef", request, netlist,
                                    staged / "post_route_spef_probe" / leg)
                probe[leg] = (answer["error"]["message"].split(" -- openroad invocation:")[0]
                              if "error" in answer else
                              f"accepted; spef_sta = {json.dumps(answer.get('spef_sta'))}")
                probe[leg] = runner.clean(probe[leg])
            print(f"{design} / {leg}: done", flush=True)
    shutil.copy(runner.root / "klt-pdk.json", staged / "klt-pdk.json")

    openroad = subprocess.run(["openroad", "-version"], capture_output=True, text=True, check=True).stdout.split()
    inputs = [config["synthesis_record"] + "/benchmark.json", config["legs"]["project"]["liberty"],
              config["legs"]["project"]["cell_lef"], "flow/routed/config.json"]
    inputs += sorted(str(p.relative_to(ROOT)) for p in (ROOT / "layout/gds").glob("*.gds"))
    summary = {
        "schema_version": 1, "kind": "routed-comparison", "status": "preliminary", "config": config,
        "tools": {"klt": pinned, "openroad": "openroad " + openroad[0]},
        "pdk_commit": pdk_commit,
        "pdk_files": {path: sha256(runner.pdk / path) for path in [
            config["tech_lef"], config["rcx_rules"], config["legs"]["pdk_restricted"]["liberty"],
            config["legs"]["pdk_restricted"]["cell_lef"]]},
        "inputs": {path: sha256(ROOT / path) for path in inputs},
        "allowed_cells": allowed,
        "cell_areas_um2": {leg: {n: round(a, 4) for n, a in areas.items()}
                           for leg, areas in library_areas(config, runner.pdk).items()},
        "synthesis_ratios": {d: synthesis["designs"][d]["ratios"]["project/pdk_restricted"]
                             for d in config["designs"]},
        "post_route_spef_probe": probe,
    }
    summary["runs"], summary["clocked_attempts"], summary["ratios"] = derive(
        staged, summary, summary["cell_areas_um2"])
    summary["artifacts"] = {str(p.relative_to(staged)): sha256(p)
                            for p in sorted(staged.rglob("*")) if p.is_file()}
    (staged / "routed.json").write_text(json.dumps(summary, indent=2) + "\n")
    (staged / "RECORD.md").write_text(render(summary))
    record.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(staged), str(record))


def check_record(record: Path) -> list:
    summary = load(record / "routed.json")
    problems = []
    for path, digest in summary["inputs"].items():
        if not (ROOT / path).is_file() or sha256(ROOT / path) != digest:
            problems.append(f"input changed: {path}")
    saved = {str(p.relative_to(record)) for p in record.rglob("*") if p.is_file()}
    for path in sorted(saved - set(summary["artifacts"]) - {"routed.json", "RECORD.md"}):
        problems.append(f"file not in the record: {path}")
    for path, digest in summary["artifacts"].items():
        if path not in saved or sha256(record / path) != digest:
            problems.append(f"artifact missing or changed: {path}")
    if problems:
        return problems
    derived = derive(record, summary, summary["cell_areas_um2"])
    for key, value in zip(("runs", "clocked_attempts", "ratios"), derived):
        if summary[key] != value:
            problems.append(f"routed.json: {key} differs from the saved files")
    for design, legs in derived[0].items():
        for leg, run in legs.items():
            if run.get("cells_outside_allowed_set"):
                problems.append(f"{design}/{leg}: cells outside the allowed set")
    if (record / "RECORD.md").read_text() != render(summary):
        problems.append("RECORD.md differs from routed.json")
    return problems


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--record", type=Path, required=True)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--scratch", type=Path, help="parent of this run's own working directory")
    args = parser.parse_args(argv)
    record = args.record.resolve()
    if args.check:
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
    work = Path(tempfile.mkdtemp(prefix="routed-", dir=args.scratch)).resolve()
    build(record, work)
    shutil.rmtree(work)
    return 0


if __name__ == "__main__":
    sys.exit(main())
