#!/usr/bin/env python3
"""Paired synthesis-stage benchmark: this library against the PDK's own
`sg13cmos5l_stdcell` at the typical corner (issue #352).

Four legs per design, each mapped and timed by the same flow: `project` (the
eligible cells of this library), `pdk_general` (the PDK's general-purpose
combinational set), `pdk_restricted` (the PDK reduced to the catalog
counterparts of the eligible cells) and `pdk_control` (a second, independent
run of `pdk_general`). Every leg maps the RTL with Yosys + ABC against a gate
library generated from its Liberty (cell functions) and LEF (cell area),
proves each output of the mapped netlist equivalent to the RTL with a Yosys
miter + SAT proof, and times the netlist with OpenSTA (OpenROAD) under one
virtual clock, one input slew, one output load and no wire parasitics.
Area is the sum over cell types of instance count x LEF macro width x
height. A netlist that instantiates a cell outside its leg's set, keeps an
unmapped Yosys gate, or leaves one output unproven fails the run. Stdlib only.

    python3 flow/benchmark/run_benchmark.py --record DIR [--scratch DIR]

Prerequisites (flow/benchmark/README.md): `scripts/setup-env.sh` for the
pinned PDK, `yosys` and `openroad` on PATH. The record directory receives
the netlists, the tool scripts and logs, the mapping libraries and
`benchmark.json` + `RECORD.md`. It is staged beside its destination and
appears there only after every leg succeeds, so a failed run can be retried
with the same `--record`; an existing destination is never overwritten.
Outside it only the scratch directory is written. Scratch and record must
lie inside the checkout without whitespace: the containerised `openroad`
mounts only the invocation directory, and Yosys hands ABC its temporary
directory unquoted. Every path written into a script or record is relative
to the checkout root, so a record carries no host path.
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
PDK_VARIANT = "ihp-sg13cmos5l"
PDK_STDCELL = Path("libs.ref/sg13cmos5l_stdcell")
CATALOG = Path("design/cells.json")
PDK_PIN = Path("sim/pdk.json")
PROJECT_LIB = Path("sim/characterize/records/s5l_tt_1p20v_25c.lib")
PROJECT_LEF = Path("layout/lef/sg13cmos5l-stdcells.lef")
PDK_LIB = PDK_STDCELL / "lib/sg13cmos5l_stdcell_typ_1p20V_25C.lib"
PDK_LEF = PDK_STDCELL / "lef/sg13cmos5l_stdcell.lef"
TECH_LEF = PDK_STDCELL / "lef/sg13cmos5l_tech.lef"
DESIGNS = Path("flow/benchmark/designs")
#: Each design is purely combinational (this library has no flip-flops) and
#: has a different shape; the reason is rendered into the record.
DESIGN_ORDER = (
    ("add16", "arithmetic carry logic: a 16-bit adder, whose carry ripple is a long, mostly linear "
              "chain of XOR/XNOR and 2-3-input stages, so per-stage delay dominates"),
    ("mult8x8", "a multiplier: 64 partial-product AND terms feeding a triangular array of adders, "
                "wide and shallow, so area rather than logic depth dominates"),
    ("ctrl", "irregular Boolean logic: a hand-written masked priority encoder with shared product "
             "terms, mixed-polarity inputs and XOR/parity-like flags, exercising AOI/OAI/NAND/NOR "
             "mapping without any arithmetic inference"),
)
LEGS = ("project", "pdk_general", "pdk_restricted", "pdk_control")
#: Identical on every leg. The 10 ns virtual clock follows the origin's
#: benchmark; the input slew and output load are points of both Liberty grids
#: (the baseline's own 7x7 index set), so the boundary arcs are read without
#: interpolation. No wire parasitics: a net carries its pin capacitance and,
#: at an output port, the fixed load.
STA = {
    "clock_period_ns": 10.0,
    "input_transition_ns": 0.0966,
    "output_load_pf": 0.0234,
    "input_delay_ns": 0.0,
    "output_delay_ns": 0.0,
    "wire_parasitics": "none: a net's capacitance is the sum of its pin capacitances, plus the fixed load at an output port",
}
#: The ratified T1 rows the ratios are read against (spec/target-spec.md).
#: The clock-period row's verdict belongs to the routed benchmark (#30).
TARGETS = {"area": 1.00, "delay": 1.10}
ABC_PLACEHOLDERS = (
    "GATE ABC_ZERO 1 Y=CONST0;",
    "GATE ABC_ONE 1 Y=CONST1;",
    "GATE ABC_BUF 1000 Y=A; PIN * NONINV 1 999 100 0 100 0",
)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rel(path: Path) -> str:
    """A path relative to the checkout root; anything else is reported as given."""
    try:
        return str(path.resolve().relative_to(ROOT))
    except ValueError:
        return str(path)


def absolute(path: Path) -> Path:
    """The same path, absolute, for the filesystem and for TMPDIR only: nothing written
    into a script, log or record carries it."""
    return path if path.is_absolute() else ROOT / path


def run(argv, log: Path | None = None, env: dict | None = None) -> subprocess.CompletedProcess:
    """Run from the checkout root; a non-zero exit is a failed run."""
    argv = [str(a) for a in argv]
    proc = subprocess.run(argv, cwd=ROOT, env=env, capture_output=True, text=True, check=False)
    if log:
        log.write_text("$ " + " ".join(argv) + "\n\n" + proc.stdout + proc.stderr)
    if proc.returncode:
        raise SystemExit(f"{argv[0]} exited {proc.returncode}:\n{(proc.stdout + proc.stderr)[-4000:]}")
    return proc


def publish(src: Path, dst: Path) -> Path:
    """Copy one artifact into the record. A script or log is copied with the checkout root and
    the Yosys install tree elided, so the record carries no host path; anything else is byte-identical."""
    src, dst = Path(src), Path(dst)
    if dst.suffix in (".log", ".ys"):
        text = absolute(src).read_text().replace(str(ROOT) + "/", "")
        text = re.sub(r"\S+/share/yosys/", "<yosys>/share/yosys/", text)
        absolute(dst).write_text(text)
        return dst
    shutil.copyfile(absolute(src), absolute(dst))
    return dst


def tool_env(tmp: Path) -> dict:
    """Yosys hands ABC its temporary directory unquoted, so TMPDIR is the scratch directory."""
    return {**os.environ, "TMPDIR": str(absolute(tmp)), "COLUMNS": "1000"}


def tool_version(argv: list[str], pattern: str) -> str:
    out = subprocess.run(argv, capture_output=True, text=True, check=False).stdout
    match = re.search(pattern, out)
    if not match:
        raise SystemExit(f"cannot read a version from {argv}: {out[:200]!r}")
    return match[1]


def inside_checkout(label: str, path: Path) -> Path:
    resolved = path.resolve()
    if any(c.isspace() for c in str(resolved)):
        raise SystemExit(f"{label} {str(resolved)!r} contains whitespace: `openroad` cannot mount it and "
                         "Yosys hands ABC its temporary directory unquoted")
    if not resolved.is_relative_to(ROOT):
        raise SystemExit(f"{label} {str(resolved)!r} is outside the checkout: `openroad` mounts only the "
                         "invocation directory")
    return resolved


# --- Liberty and LEF ----------------------------------------------------------------------------


def _groups(text: str, kind: str):
    """(name, body) of every `<kind> (name) { ... }` group closed at its own indentation."""
    pattern = rf"^([ \t]*){kind}\s*\((\w*)\)\s*\{{(.*?)^\1\}}"
    for match in re.finditer(pattern, text, re.MULTILINE | re.DOTALL):
        yield match[2], match[3]


def _attr(body: str, key: str) -> str | None:
    match = re.search(rf'^\s*{key}\s*:\s*"?([^";]+)"?;', body, re.MULTILINE)
    return match[1].strip() if match else None


def liberty_cells(text: str) -> dict:
    """Area (None when the Liberty carries none), and direction, function and
    capacitance of every pin, of every cell; the raw cell body is kept too."""
    cells = {}
    for name, body in _groups(text, "cell"):
        pins = {pin: {"direction": _attr(pin_body, "direction"), "function": _attr(pin_body, "function"),
                      "capacitance_pf": float(_attr(pin_body, "capacitance") or "nan")}
                for pin, pin_body in _groups(body, "pin")}
        area = _attr(body, "area")
        cells[name] = {"area_um2": float(area) if area else None, "pins": pins, "raw": body}
    return cells


def lef_macros(text: str) -> dict:
    """WIDTH x HEIGHT of every MACRO, in LEF units (microns for both libraries)."""
    macros = {}
    for match in re.finditer(r"^MACRO\s+(\S+)\s*$(.*?)^END\s+\1\s*$", text, re.MULTILINE | re.DOTALL):
        size = re.search(r"^\s*SIZE\s+([\d.]+)\s+BY\s+([\d.]+)\s*;", match[2], re.MULTILINE)
        if not size:
            raise SystemExit(f"LEF macro {match[1]} has no SIZE")
        width, height = float(size[1]), float(size[2])
        macros[match[1]] = {"width_um": width, "height_um": height, "area_um2": width * height}
    return macros


def outputs(cells: dict, name: str) -> dict:
    return {p: v["function"] for p, v in cells[name]["pins"].items() if v["direction"] == "output"}


def inputs(cells: dict, name: str) -> list:
    return [p for p, v in cells[name]["pins"].items() if v["direction"] == "input"]


def eligible_project(cells: dict, macros: dict) -> tuple[list, dict]:
    """Catalog cells with both a Liberty and a LEF view; the rest, with the reason."""
    eligible = sorted(n for n in cells if n in macros)
    excluded = {n: "Liberty cell without a LEF macro" for n in sorted(set(cells) - set(macros))}
    for name in eligible:
        if len(outputs(cells, name)) != 1:
            raise SystemExit(f"{name}: only single-output cells can be mapped")
    return eligible, excluded


def eligible_pdk(cells: dict) -> tuple[list, dict]:
    """The PDK's general-purpose combinational set: every cell whose outputs are
    Boolean functions of its inputs. Everything else is left out with a reason."""
    general, excluded = [], {}
    for name in sorted(cells):
        outs, raw = outputs(cells, name), cells[name]["raw"]
        if re.search(r"^\s*(ff|latch)\s*\(", raw, re.MULTILINE):
            excluded[name] = "sequential (ff or latch group)"
        elif re.search(r"^\s*three_state\s*:", raw, re.MULTILINE):
            excluded[name] = "tri-state enable cell"
        elif not outs or any(f is None for f in outs.values()):
            excluded[name] = "no output function (physical or clock-gating cell)"
        elif all(re.fullmatch(r"[01']+", f) for f in outs.values()):
            excluded[name] = "constant tie-off"
        elif re.search(r"^\s*dont_use\s*:\s*true", raw, re.MULTILINE):
            excluded[name] = "dont_use in the Liberty"
        else:
            general.append(name)
    return general, excluded


def restricted_set(catalog: dict, eligible: list) -> list:
    """The PDK cells the eligible catalog cells name as their counterpart."""
    pairs = {c["name"]: c["pdk_counterpart"] for c in catalog["cells"]}
    missing = [n for n in eligible if n not in pairs]
    if missing:
        raise SystemExit(f"catalog has no entry for eligible cell(s): {', '.join(missing)}")
    return sorted({pairs[n] for n in eligible})


def verilog_function(function: str) -> str:
    """A Liberty `function` as a Verilog expression: Liberty's `*`/`+` are AND/OR, not arithmetic."""
    return function.translate(str.maketrans({"*": "&", "+": "|", "!": "~"}))


def function_models(cells: dict, names: list) -> str:
    """A zero-delay behavioural module per cell, its `assign` taken from the Liberty function."""
    lines = ["/* Zero-delay models generated from the Liberty `function` of each cell. */"]
    for name in names:
        ins, outs = inputs(cells, name), outputs(cells, name)
        lines += [f"module {name} ({', '.join(ins + list(outs))});", *(f"  input {p};" for p in ins),
                  *(f"  output {p};" for p in outs),
                  *(f"  assign {p} = {verilog_function(f)};" for p, f in outs.items()), "endmodule"]
    return "\n".join(lines) + "\n"


def blackbox_declarations(cells: dict, names: list) -> str:
    lines = ["/* Blackbox declarations of every mappable cell. */"]
    for name in names:
        pins = cells[name]["pins"]
        lines += [f"module {name} ({', '.join(pins)});", *(f"  {v['direction']} {p};" for p, v in pins.items()),
                  "endmodule"]
    return "\n".join(lines) + "\n"


def genlib(cells: dict, names: list, areas: dict) -> str:
    """ABC gate library: each cell's function and its LEF area, unit pin delay."""
    lines = list(ABC_PLACEHOLDERS)
    for name in names:
        (pin, function), = outputs(cells, name).items()
        lines.append(f"GATE {name} {areas[name]:.6g} {pin}={function}; PIN * UNKNOWN 1 999 1 0 1 0")
    return "\n".join(lines) + "\n"


def family(cell: str) -> str:
    """The cell's logic family: library prefix and drive suffix removed (s5l_nand2_1 -> nand2)."""
    return re.sub(r"^(s5l_|sg13cmos5l_)", "", re.sub(r"_\d+$", "", cell))


def by_family(counts: dict, areas: dict) -> dict:
    """Area per logic family: the sum of count x area over that family's drive variants."""
    out: dict = {}
    for cell, n in counts.items():
        out[family(cell)] = out.get(family(cell), 0.0) + n * areas[cell]
    return {k: round(v, 6) for k, v in out.items()}


def check_counts(design: str, leg: str, counts: dict, names: list, netlist: Path) -> None:
    """Every instantiated cell is in the leg's set, nothing is unmapped or constant-driven."""
    unknown = sorted(set(counts) - set(names))
    if unknown:
        raise SystemExit(f"{design}/{leg}: netlist instantiates cells outside its set: {', '.join(unknown)}")
    unmapped = sorted(c for c in counts if c.startswith("$"))
    if unmapped:
        raise SystemExit(f"{design}/{leg}: netlist keeps unmapped logic: {', '.join(unmapped)}")
    if re.search(r"^\s*assign\s+\S+\s*=\s*(1'b[01]|[01]);", netlist.read_text(), re.MULTILINE):
        raise SystemExit(f"{design}/{leg}: netlist has a constant-driven net")
    if leg == "project" and "s5l_mux4_1" in counts:
        raise SystemExit(f"{design}/{leg}: netlist instantiates s5l_mux4_1")


# --- stages -------------------------------------------------------------------------------------


def synthesize(design: str, genlib: Path, work: Path, tmp: Path) -> Path:
    """Map `designs/<design>.v` onto a gate library; the script is the same on every leg."""
    netlist = work / f"{design}.v"
    script = "\n".join([
        f"read_verilog {DESIGNS / f'{design}.v'}",
        f"hierarchy -check -top {design}",
        f"synth -top {design} -noabc",
        f"abc -genlib {genlib}",
        "opt_clean",
        f"write_verilog -noattr {netlist}",
        "",
    ])
    (work / "synthesize.ys").write_text(script)
    run(["yosys", "-q", "-l", work / "yosys.log", work / "synthesize.ys"], env=tool_env(tmp))
    return netlist


def census(netlist: Path, cells: dict, names: list, design: str, leg: str) -> dict:
    """Instance count per cell type, read back by Yosys with the leg's cells declared.

    `hierarchy -check` fails on an unresolved module and `check -assert` on an
    undriven or multiply-driven net.
    """
    work = netlist.parent
    (work / "cells_blackbox.v").write_text(blackbox_declarations(cells, names))
    script = "\n".join([
        f"read_verilog {work / 'cells_blackbox.v'} {netlist}",
        f"hierarchy -check -top {design}",
        "check -assert",
        f"tee -q -o {work / 'census.json'} stat -json",
        "",
    ])
    (work / "census.ys").write_text(script)
    run(["yosys", "-q", "-l", work / "census.log", work / "census.ys"], env=tool_env(work))
    module = json.loads((work / "census.json").read_text())["modules"][f"\\{design}"]
    counts = {cell.lstrip("\\"): n for cell, n in module["num_cells_by_type"].items()}
    check_counts(design, leg, counts, names, netlist)
    return dict(sorted(counts.items()))


def prove(netlist: Path, models: Path, design: str, leg: str) -> dict:
    """Mitre the mapped netlist (cells expanded to their Liberty functions) against the
    RTL and prove every output equal for every input; an unproven output fails the run."""
    rtl = DESIGNS / f"{design}.v"
    # ANSI or non-ANSI port declarations, comments stripped.
    ports = re.findall(r"\boutput\s+(?:\[[^\]]+\]\s+)?(\w+)",
                       re.sub(r"//[^\n]*", "", rtl.read_text()))
    if not ports:
        raise SystemExit(f"{rtl}: no output port found")
    work = netlist.parent
    script = "\n".join([
        f"read_verilog {models}",
        f"read_verilog {netlist}",
        f"hierarchy -check -top {design}",
        "flatten",
        "proc",
        "opt_clean",
        f"rename {design} gate",
        f"read_verilog {rtl}",
        "proc",
        "techmap",
        "opt_clean",
        f"rename {design} gold",
        "miter -equiv -flatten -make_outcmp gold gate miter",
        "hierarchy -top miter",
        # cmp_<output> is high exactly where the gold and gate outputs are equal.
        "sat -verify " + " ".join(f"-prove cmp_{p} 1" for p in ports) + " miter",
        "",
    ])
    (work / "equiv.ys").write_text(script)
    run(["yosys", "-q", "-l", work / "equiv.log", work / "equiv.ys"], env=tool_env(work))
    log = (work / "equiv.log").read_text()
    # `sat` proves every -prove constraint in one problem: SUCCESS covers each imported cmp_<output>.
    proven = sorted(set(re.findall(r"Import proof-constraint: \\cmp_(\S+) = 1'1", log)))
    if proven != sorted(ports) or log.count("SAT proof finished - no model found: SUCCESS!") != 1 or "FAIL" in log:
        raise SystemExit(f"{design}/{leg}: {len(set(proven) & set(ports))} of {len(ports)} outputs proven equivalent to the RTL")
    return {p: "proven" for p in ports}


STA_TCL = """\
read_lef {tech_lef}
read_lef {lef}
read_liberty {liberty}
read_verilog {netlist}
link_design {top}
create_clock -name vclk -period {clock_period_ns}
set_input_transition {input_transition_ns} [all_inputs]
set_load {output_load_pf} [all_outputs]
set_input_delay {input_delay_ns} -clock vclk [all_inputs]
set_output_delay {output_delay_ns} -clock vclk [all_outputs]
report_checks -path_delay max -format json
"""


def sta(liberty: Path, lef: Path, tech_lef: Path, netlist: Path, design: str, leg: str, pdk_root: Path) -> dict:
    """OpenSTA over the linked netlist: the worst input-to-output path under the shared constraints."""
    work = netlist.parent
    tcl = work / "sta.tcl"
    # Every path relative to the checkout root, the invocation directory `openroad` mounts.
    tcl.write_text(STA_TCL.format(tech_lef=rel(tech_lef), lef=rel(lef), liberty=rel(liberty), netlist=rel(netlist),
                                    top=design, **STA))
    proc = run(["openroad", "-exit", "-no_init", tcl], log=work / "sta.log", env={**os.environ, "PDK_ROOT": str(pdk_root)})
    text = proc.stdout
    start = text.find('{"checks"')
    if start < 0:
        raise SystemExit(f"{design}/{leg}: openroad reported no path:\n{text[-2000:]}")
    report, _ = json.JSONDecoder().raw_decode(text[start:])
    (work / "sta.json").write_text(json.dumps(report, indent=1) + "\n")
    worst = max(report["checks"], key=lambda c: c["data_arrival_time"])
    if worst["slack"] <= 0:
        raise SystemExit(f"{design}/{leg}: worst path misses the {STA['clock_period_ns']} ns virtual clock")
    return {
        "delay_ns": round(worst["data_arrival_time"] * 1e9, 6),
        "startpoint": worst["startpoint"],
        "endpoint": worst["endpoint"],
        "stages": len({s["instance"] for s in worst["source_path"] if s["instance"]}),
    }


def abc_liberty_diagnostic(scratch: Path, project_lib: Path, project_cells: dict, project_macros: dict,
                           pdk_lib: Path) -> dict:
    """Observation, not a measured leg: how many cells `abc -liberty` maps each design to when
    Yosys converts a Liberty itself: the committed project Liberty, the same with `area` added
    from its LEF, and the PDK Liberty. The committed project Liberty carries no `area`, so the
    mapper is area-blind on it; the record shows what the attribute changes (README, "Limits")."""
    with_area = scratch / "project_with_lef_area.lib"
    with_area.write_text(re.sub(
        r"^(  cell \((\w+)\) \{\n)",
        lambda m: m.group(1) + (f"    area : {project_macros[m.group(2)]['area_um2']:.6g};\n"
                                if m.group(2) in project_macros else ""), project_lib.read_text(), flags=re.MULTILINE))
    variants = {"project_committed_liberty": project_lib, "project_liberty_with_lef_area": with_area,
                "pdk_general_committed_liberty": pdk_lib}
    out = {}
    for design, _ in DESIGN_ORDER:
        out[design] = {}
        for variant, liberty in variants.items():
            work = scratch / "diagnostic" / design / variant
            work.mkdir(parents=True)
            script = "\n".join([
                f"read_verilog {DESIGNS / f'{design}.v'}", f"hierarchy -check -top {design}",
                f"synth -top {design} -noabc", f"abc -liberty {liberty}", "opt_clean",
                f"tee -q -o {work / 'stat.json'} stat -json", "",
            ])
            (work / "abc.ys").write_text(script)
            run(["yosys", "-q", "-l", work / "abc.log", work / "abc.ys"], env=tool_env(work))
            module = json.loads(absolute(work / "stat.json").read_text())["modules"][f"\\{design}"]
            by_type = {c.lstrip("\\"): n for c, n in module["num_cells_by_type"].items()}
            out[design][variant] = {"instance_count": sum(by_type.values()),
                                    "instance_counts_by_type": dict(sorted(by_type.items()))}
    shutil.rmtree(absolute(scratch / "diagnostic"))
    return out


# --- record -------------------------------------------------------------------------------------


def comparison(over: str, a: dict, b: dict) -> dict:
    """Ratios of leg `a` over leg `b`, and the cell families that explain most of the area gap."""
    exact = {"area": a["area_um2"] / b["area_um2"],
             "delay": a["worst_input_to_output_delay"]["delay_ns"] / b["worst_input_to_output_delay"]["delay_ns"],
             "instances": a["instance_count"] / b["instance_count"]}
    fa, fb = a["area_by_family_um2"], b["area_by_family_um2"]
    deltas = {f: round(fa.get(f, 0.0) - fb.get(f, 0.0), 6) for f in set(fa) | set(fb)}
    return {
        "over": over,
        "ratios": {k: round(v, 4) for k, v in exact.items()},
        "meets_target": {k: exact[k] <= TARGETS[k] for k in TARGETS},
        "area_delta_um2": round(a["area_um2"] - b["area_um2"], 6),
        "largest_area_deltas_by_family_um2": dict(sorted(deltas.items(), key=lambda kv: -abs(kv[1]))[:5]),
    }


def control_equal(a: dict, b: dict) -> bool:
    return (a["instance_counts_by_type"] == b["instance_counts_by_type"] and a["area_um2"] == b["area_um2"]
            and a["netlist_sha256"] == b["netlist_sha256"]
            and a["worst_input_to_output_delay"]["delay_ns"] == b["worst_input_to_output_delay"]["delay_ns"])


def render_record(b: dict) -> str:
    s = b["sta"]
    sets = b["eligible_sets"]
    lines = [
        f"# Synthesis-stage benchmark record (issue #352)", "",
        "Written by `flow/benchmark/run_benchmark.py`; `benchmark.json` is the machine-readable copy of",
        "everything below. Every number is **simulated** (synthesis and static timing analysis), not measured,",
        "and every ratio is a **preliminary synthesis result**: no placement, routing or clock tree exists,",
        "and the ratified benchmark rows are graded by the routed comparison (#30).", "",
        "## Method", "",
        "- Tools: " + ", ".join(f"{k} {v}" for k, v in b["tools"].items()) + ".",
        "- Mapping: Yosys `synth -noabc`, then ABC against a gate library generated from each leg's Liberty",
        "  (cell functions) and LEF (cell area, WIDTH x HEIGHT): unit pin delays, no driving cell, no",
        "  output load, no buffering and no sizing; the same script on every leg.",
        f"- Timing: OpenSTA over the linked netlist with no DEF: a {s['clock_period_ns']} ns virtual clock, input",
        f"  slew {s['input_transition_ns']} ns, output load {s['output_load_pf']} pF and zero I/O delay.",
        f"  Wire parasitics: {s['wire_parasitics']}.",
        "  The worst input-to-output delay is the data arrival time of the worst `max` path.",
        "- Equivalence: Yosys miter + SAT, each mapped netlist's cells expanded to their Liberty functions,",
        "  one proof per output. A run with an unproven output, a cell outside its set, an unresolved module",
        "  or an unmapped gate fails before a record is written.",
        f"- Area: sum over cell types of instance count x LEF WIDTH x HEIGHT. The mapper optimises the same",
        "  quantity on every leg.",
        "", "## Eligible sets and exclusions", "",
        f"- **project** ({len(sets['project']['cells'])} cells): catalog cells with both a Liberty and a LEF macro.",
        "  Excluded: " + ("; ".join(f"`{k}` ({v})" for k, v in sets["project"]["excluded"].items()) or "none") + ".",
        "- **pdk_general** (" + str(len(sets["pdk_general"]["cells"])) + " cells): every PDK cell whose outputs are",
        "  Boolean functions of its inputs, with no `ff`/`latch` group, no `three_state` and no `dont_use`.",
    ]
    reasons: dict = {}
    for cell, reason in sets["pdk_general"]["excluded"].items():
        reasons.setdefault(reason, []).append(cell)
    for reason, names in reasons.items():
        lines.append(f"  - {reason} ({len(names)}): " + ", ".join(f"`{n}`" for n in names))
    lines += [
        f"- **pdk_restricted** ({len(sets['pdk_restricted']['cells'])} cells): the `pdk_counterpart` of each",
        "  eligible project cell; a subset of `pdk_general`.", "",
        "## Designs", "",
        *(f"- `{d}`: {w['why']} (`{w['rtl']['path']}`, sha256 `{w['rtl']['sha256']}`)." for d, w in b["designs"].items()),
        "", "## Results per design and leg", "",
        "| Design | Leg | Instances | Area (um2) | Worst delay (ns) | Worst path | Outputs proven |",
        "|---|---|---|---|---|---|---|",
    ]
    for design, d in b["designs"].items():
        for leg in LEGS:
            g = d["legs"][leg]
            w = g["worst_input_to_output_delay"]
            lines.append(f"| {design} | {leg} | {g['instance_count']} | {g['area_um2']} | {w['delay_ns']} | "
                         f"{w['startpoint']} -> {w['endpoint']} | {len(g['equivalence'])}/{len(g['equivalence'])} |")
    lines += ["", "## Comparisons (preliminary synthesis results)", "",
              "Ratios are the first leg over the second. The largest area deltas are per logic family",
              "(drive variants summed), positive where the first leg has more.", "",
              "| Design | Comparison | Area ratio | Delay ratio | Instance ratio | Largest area deltas by family (um2) |",
              "|---|---|---|---|---|---|"]
    for design, d in b["designs"].items():
        for comp in d["comparisons"].values():
            r = comp["ratios"]
            deltas = ", ".join(f"{k} {v:+g}" for k, v in comp["largest_area_deltas_by_family_um2"].items() if v)
            lines.append(f"| {design} | {comp['over']} | {r['area']}x | {r['delay']}x | {r['instances']}x | {deltas} |")
    controls = [d["comparisons"]["pdk_control_over_pdk_general"]["ratios"] for d in b["designs"].values()]
    control_ok = all(r["area"] == 1.0 and r["delay"] == 1.0 for r in controls)
    lines += [
        "", "- Repeated PDK control (pdk_control over pdk_general): "
        + ("equal counts, areas and delays on every design; area and delay ratios 1.00." if control_ok else "DIFFERS."),
        "- Read against the ratified rows (area <= " + f"{TARGETS['area']:.2f}x, clock period within 10 %): "
        + "; ".join(f"`{design}` area over pdk_general {'meets' if c['meets_target']['area'] else 'misses'} and delay "
                    f"{'within' if c['meets_target']['delay'] else 'outside'} 10 %"
                    for design, d in b["designs"].items() for c in [d["comparisons"]["project_over_pdk_general"]])
        + ". The clock-period row itself is graded by the routed benchmark (#30).",
        "", "## Inputs", "", "| Input | Path | sha256 |", "|---|---|---|",
    ]
    for name, item in b["inputs"].items():
        lines.append(f"| {name} | `{item['path']}` | `{item['sha256']}` |")
    lines += [
        "", "## Observation: `abc -liberty` mapping", "",
        "`abc -liberty`, Yosys converting a Liberty itself, on three inputs per design. Counts only, not a",
        "measured leg (`benchmark.json` `diagnostics`). This library's committed Liberty carries no `area`,",
        "so that mapping is area-blind; with `area` added from the LEF it comes within 1 % of the gate-library",
        "mapping above (see `flow/benchmark/README.md`, \"Why a gate library\").", "",
        "| Design | Liberty | Instances under `abc -liberty` | Gate-library instances (same leg) |",
        "|---|---|---|---|",
    ]
    gate = {"project_committed_liberty": "project", "project_liberty_with_lef_area": "project",
            "pdk_general_committed_liberty": "pdk_general"}
    for design, variants in b["diagnostics"]["abc_liberty_mapping"].items():
        for variant, r in variants.items():
            lines.append(f"| {design} | {variant} | {r['instance_count']} | "
                         f"{b['designs'][design]['legs'][gate[variant]]['instance_count']} |")
    lines += [
        "", "## Reproduction", "", "```",
        "scripts/setup-env.sh && source .cache/env.sh   # PDK at the pin in sim/pdk.json",
        f"python3 flow/benchmark/run_benchmark.py --record <new record dir>", "```", "",
        "`flow/benchmark/README.md` describes the flow, the designs and its limits.", "",
    ]
    return "\n".join(lines)


def build_record(record: Path, scratch: Path, final: Path) -> dict:
    """Run every leg; the record's files are those of the scratch run, copied into `record`
    once they exist; returns `benchmark.json`'s content, with paths as they will be under `final`."""
    catalog = json.loads((ROOT / CATALOG).read_text())
    pin = json.loads((ROOT / PDK_PIN).read_text())
    pdk_root = Path(os.environ.get("PDK_ROOT", ROOT / "pdks/ihp-open-pdk"))
    pdk = pdk_root / PDK_VARIANT
    installed = (pdk / ".fetched-version").read_text().strip() if (pdk / ".fetched-version").exists() else None
    if installed != pin["pinned_commit"]:
        raise SystemExit(f"{pdk} is not at the pinned commit {pin['pinned_commit']} (found {installed!r}); "
                         "run scripts/setup-env.sh")

    tools = {
        "yosys": tool_version(["yosys", "-V"], r"Yosys (\S+)"),
        "openroad": tool_version(["openroad", "-version"], r"(\S[^\n]*?)\s*(?:\n|$)"),
    }
    project_lib, pdk_lib = ROOT / PROJECT_LIB, pdk / PDK_LIB
    project_lef, pdk_lef = ROOT / PROJECT_LEF, pdk / PDK_LEF
    project_cells, pdk_cells = liberty_cells(project_lib.read_text()), liberty_cells(pdk_lib.read_text())
    project_macros, pdk_macros = lef_macros(project_lef.read_text()), lef_macros(pdk_lef.read_text())
    eligible, project_excluded = eligible_project(project_cells, project_macros)
    general, pdk_excluded = eligible_pdk(pdk_cells)
    restricted = restricted_set(catalog, eligible)
    outside = sorted(set(restricted) - set(general))
    if outside:
        raise SystemExit(f"catalog counterparts outside the PDK general-purpose set: {', '.join(outside)}")

    legs = {
        "project": {"cells": project_cells, "names": eligible, "macros": project_macros, "liberty": PROJECT_LIB, "lef": PROJECT_LEF},
        "pdk_general": {"cells": pdk_cells, "names": general, "macros": pdk_macros, "liberty": pdk_lib, "lef": pdk_lef},
        "pdk_restricted": {"cells": pdk_cells, "names": restricted, "macros": pdk_macros, "liberty": pdk_lib, "lef": pdk_lef},
        "pdk_control": {"cells": pdk_cells, "names": general, "macros": pdk_macros, "liberty": pdk_lib, "lef": pdk_lef},
    }
    areas = {}
    for leg in LEGS:
        missing = sorted(set(legs[leg]["names"]) - set(legs[leg]["macros"]))
        if missing:
            raise SystemExit(f"{leg}: cells without a LEF macro: {', '.join(missing)}")
        areas[leg] = {n: legs[leg]["macros"][n]["area_um2"] for n in legs[leg]["names"]}
        (scratch / f"{leg}.genlib").write_text(genlib(legs[leg]["cells"], legs[leg]["names"], areas[leg]))
        (scratch / f"{leg}_func.v").write_text(function_models(legs[leg]["cells"], legs[leg]["names"]))

    designs = {}
    for design, why in DESIGN_ORDER:
        legs_out = {}
        for leg in LEGS:
            spec = legs[leg]
            work = scratch / design / leg
            work.mkdir(parents=True)
            netlist = synthesize(design, scratch / f"{leg}.genlib", work, scratch)
            counts = census(netlist, spec["cells"], spec["names"], design, leg)
            proven = prove(netlist, scratch / f"{leg}_func.v", design, leg)
            timing = sta(spec["liberty"], spec["lef"], pdk / TECH_LEF, netlist, design, leg, pdk_root)
            by_type = {t: round(n * areas[leg][t], 6) for t, n in counts.items()}
            legs_out[leg] = {
                "liberty": rel(spec["liberty"]), "liberty_sha256": sha256(spec["liberty"]),
                "lef": rel(spec["lef"]), "lef_sha256": sha256(spec["lef"]),
                "netlist": rel(final / design / leg / netlist.name), "netlist_sha256": sha256(netlist),
                "instance_count": sum(counts.values()), "instance_counts_by_type": counts,
                "area_um2": round(sum(by_type.values()), 6), "area_by_type_um2": by_type,
                "area_by_family_um2": by_family(counts, areas[leg]),
                "equivalence": proven, "worst_input_to_output_delay": timing,
            }
        if not control_equal(legs_out["pdk_general"], legs_out["pdk_control"]):
            raise SystemExit(f"{design}: the repeated PDK control differs from its first run")
        r, g, c = legs_out["project"], legs_out["pdk_general"], legs_out["pdk_restricted"]
        designs[design] = {
            "why": why, "rtl": {"path": str(DESIGNS / f"{design}.v"), "sha256": sha256(DESIGNS / f"{design}.v")},
            "legs": legs_out,
            "comparisons": {
                "project_over_pdk_general": comparison("pdk_general", r, g),
                "project_over_pdk_restricted": comparison("pdk_restricted", r, c),
                "pdk_general_over_pdk_restricted": comparison("pdk_restricted", g, c),
                "pdk_control_over_pdk_general": comparison("pdk_general", legs_out["pdk_control"], g),
            },
        }

    diagnostics = {"abc_liberty_mapping": abc_liberty_diagnostic(scratch, ROOT / PROJECT_LIB, project_cells,
                                                                  project_macros, pdk_lib)}
    inputs = {}
    for name, path, published in (
        ("project_liberty", project_lib, project_lib), ("project_lef", project_lef, project_lef),
        ("catalog", ROOT / CATALOG, ROOT / CATALOG), ("pdk_pin", ROOT / PDK_PIN, ROOT / PDK_PIN),
        ("pdk_liberty", pdk_lib, pdk_lib), ("pdk_lef", pdk_lef, pdk_lef), ("pdk_tech_lef", pdk / TECH_LEF, pdk / TECH_LEF),
        *((f"{leg}_genlib", scratch / f"{leg}.genlib", final / f"{leg}.genlib") for leg in LEGS),
        *((f"{leg}_models", scratch / f"{leg}_func.v", final / f"{leg}_func.v") for leg in LEGS),
        *((f"{design}_rtl", DESIGNS / f"{design}.v", DESIGNS / f"{design}.v") for design, _ in DESIGN_ORDER),
    ):
        inputs[name] = {"path": rel(published), "sha256": sha256(path)}
    for leg in LEGS:
        shutil.copyfile(absolute(scratch / f"{leg}.genlib"), absolute(record / f"{leg}.genlib"))
        shutil.copyfile(absolute(scratch / f"{leg}_func.v"), absolute(record / f"{leg}_func.v"))
    for design, _ in DESIGN_ORDER:
        shutil.copytree(scratch / design, record / design, copy_function=publish,
                        ignore=shutil.ignore_patterns("cells_blackbox.v"))
    return {
        "schema_version": 1,
        "kind": "synthesis-stage benchmark: this library against sg13cmos5l_stdcell at tt / 1.20 V / 25 C",
        "status": "pass",
        "label": "preliminary synthesis results: no placement, routing or clock tree; the ratified rows are graded by #30",
        "tools": tools,
        "pdk_commit": pin["pinned_commit"],
        "sta": STA,
        "mapping": {"library": "genlib generated from each leg's Liberty (function) and LEF (area), unit pin delay",
                    "driving_cell": None, "load_ff": None, "buffering_sizing": False},
        "area_basis": "LEF WIDTH x HEIGHT per instance; the mapper's area is the same quantity",
        "liberty_area_differs_from_lef": sorted(
            n for n in general if pdk_cells[n]["area_um2"] is not None
            and abs(pdk_cells[n]["area_um2"] - pdk_macros[n]["area_um2"]) > 1e-6),
        "eligible_sets": {
            "project": {"cells": eligible, "excluded": project_excluded},
            "pdk_general": {"cells": general, "excluded": pdk_excluded},
            "pdk_restricted": {"cells": restricted},
        },
        "targets": TARGETS,
        "inputs": inputs,
        "designs": designs,
        "diagnostics": diagnostics,
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--scratch", type=Path, default=Path("flow/build/benchmark"),
                    help="work directory (default flow/build/benchmark, gitignored); its per-design subdirectories are rebuilt")
    ap.add_argument("--record", type=Path, required=True, help="record directory to write")
    args = ap.parse_args(argv)
    # Every path the run writes is relative to the checkout root (see module docstring).
    os.chdir(ROOT)
    record = inside_checkout("record", ROOT / args.record if not args.record.is_absolute() else args.record)
    scratch = inside_checkout("scratch", ROOT / args.scratch if not args.scratch.is_absolute() else args.scratch)
    if record.exists():
        ap.error(f"record {str(record)!r} already exists; records are never overwritten")
    if scratch.is_relative_to(record):
        ap.error(f"scratch path {str(scratch)!r} is the record or inside it")
    for design, _ in DESIGN_ORDER:
        shutil.rmtree(scratch / design, ignore_errors=True)
    shutil.rmtree(scratch / "diagnostic", ignore_errors=True)
    scratch.mkdir(parents=True, exist_ok=True)
    record.parent.mkdir(parents=True, exist_ok=True)
    # Beside the destination, so publishing is one rename; the artifacts are produced in the
    # scratch directory (deterministic paths, readable in the committed scripts) and copied in.
    with tempfile.TemporaryDirectory(prefix=".staging-", dir=record.parent) as holder:
        staged = Path(holder) / "record"
        staged.mkdir()
        summary = build_record(Path(rel(staged)), Path(rel(scratch)), Path(rel(record)))
        (staged / "benchmark.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
        (staged / "RECORD.md").write_text(render_record(summary))
        staged.rename(record)
    print(json.dumps({d: c["comparisons"]["project_over_pdk_general"]["ratios"] for d, c in summary["designs"].items()}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
