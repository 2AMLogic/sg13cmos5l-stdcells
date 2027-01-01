"""Prove the six clocked route netlists and verify the three project block streams."""

import argparse
import gzip
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from importlib import metadata
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT / "flow/benchmark"), str(ROOT / "layout")]
import block_connectivity as block
import run_benchmark as benchmark
import toolchain_pin
from run_routed import LEGS, hashes, load, publish, sha256

CLOCKED = HERE / "records/20261231-8d1ba95"
SYNTH = ROOT / "flow/benchmark/records/20261229-b320b4f"
# Only the port order is used. These snapshots survive future transistor resizes.
SPICE = ROOT / "verification/functional/records/archive/e06d761153bba9906bb72b363d50ad4319c2b97f/design/netlists"
LEF = CLOCKED / "inputs/layout/lef/sg13cmos5l-stdcells.lef"
GDS = CLOCKED / "inputs/layout/gds"
DESIGNS = ("add16", "mult8x8", "ctrl")
TECH = "libs.ref/sg13cmos5l_stdcell/lef/sg13cmos5l_tech.lef"
MAP = "libs.tech/klayout/tech/sg13cmos5l.map"
MAP_SHA = "b02e4d9966222e13c9fd2b994f1a8951d4d748afea128ce3f5b2360feab12c68"
DECK = "sg13cmos5l"
CONTROL_NET = "flags[0]"
CONTROL_PINS = [["PIN/flags[0]"], ["_52_/Y"]]
# Flipped rows of one cell, without DEF or routing, show which findings the cells cause.
ROW_CELL = "s5l_inv_1"
ROW_CONTROLS = {"aligned": (0, ["activ.space.1"]),
                "one-site": (420, ["activ.space.1", "nwell.enclosing.pactiv.1"])}

# One whole SAT run. Yosys prints each assumption it imports between the setup line
# and the proof equation, so a constrained run cannot match.
SAT_RUN = re.compile(r"""
\d+\. Executing SAT pass \(solving SAT problems in the circuit\)\.
Using SAT solver `\w+`\.

Setting up SAT problem:
Final constraint equation: \{ \} = \{ \}
Imported \d+ cells to SAT database\.
Import proof-constraint: (?P<imported>.+)
Final proof equation: (?P<final>.+)
(?:Import show expression: \\\w+
)+
Solving problem with \d+ variables and \d+ clauses\.\.
SAT proof finished - (?P<verdict>no model found: SUCCESS|model found: FAIL)!
""")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def save(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def mutated(text, old, new):
    require(text.count(old) == 1, f"control requires exactly one occurrence of {old!r}")
    return text.replace(old, new)


def invert_output(verilog):
    return mutated(verilog, "s5l_inv_1 _52_ (.A(_12_),\n    .Y(flags[0]))",
                   "s5l_buf_1 _52_ (.A(_12_),\n    .X(flags[0]))")


def remove_via(definition):
    return mutated(definition, "\n      NEW Metal1 ( 16800 7560 ) Via1_YY ;", " ;")


def routed_file(top, leg, suffix):
    return CLOCKED / top / leg / f"{top}.{suffix}"


def input_hashes(record):
    """Resolve the frozen input set, cross-checking the parent records' digests."""
    clocked = load(CLOCKED / "routed.json")
    synth = load(SYNTH / "benchmark.json")
    sources = {}

    def source(path, expected=None):
        digest = sha256(path)
        require(expected is None or expected == digest, f"input digest differs: {path}")
        sources[str(path.relative_to(ROOT))] = digest

    source(CLOCKED / "routed.json")
    source(SYNTH / "benchmark.json", clocked["inputs"][str((SYNTH / "benchmark.json").relative_to(ROOT))])
    source(LEF, clocked["inputs"][str(LEF.relative_to(CLOCKED / "inputs"))])
    require(sha256(record / "inputs" / TECH) == clocked["pdk_files"][TECH], "technology LEF digest differs")
    require(sha256(record / "inputs" / MAP) == MAP_SHA, "PDK layer map digest differs")
    for top in DESIGNS:
        design = synth["designs"][top]
        require(sha256(record / "inputs" / f"{top}_rtl.v") == design["rtl"]["sha256"], f"{top} RTL digest differs")
        for leg in LEGS:
            folder = SYNTH / top / leg
            source(folder / "cells_func.v", design["legs"][leg]["artifacts"]["cells_func.v"])
            v = routed_file(top, leg, "v")
            source(v, clocked["artifacts"][str(v.relative_to(CLOCKED))])
        df = routed_file(top, "project", "def")
        source(df, clocked["artifacts"][str(df.relative_to(CLOCKED))])
        masters, _ = block.logical_terminals(df.with_suffix(".v").read_text(), top)
        for master in set(masters.values()):
            gds = GDS / f"{master}.gds"
            source(gds, clocked["inputs"][str(gds.relative_to(CLOCKED / "inputs"))])
            source(SPICE / f"{master}.spice")
    return sources


def output_bits(log, module):
    # Yosys portlist lists the full declared width, including scalar [0:0].
    ports = re.search(rf"^module {module}\n((?:(?:input|output) \[\d+:\d+\] \w+\n)+)", log, re.MULTILINE)
    require(ports, f"no {module} port list in Yosys transcript")
    bits = []
    for msb, lsb, name in re.findall(r"^output \[(\d+):(\d+)\] (\w+)$", ports[1], re.MULTILINE):
        bits.extend([name] if msb == lsb == "0" else block.port_bits(name, msb, lsb))
    require(bits, f"no outputs in {module}")
    return bits


def proof_script(top, bits, inputs):
    # Bind even a successful transcript to the bytes staged for this proof.
    lines = [f"log INPUT {name} {digest}" for name, digest in inputs.items()]
    miter = benchmark.shared.miter_script("as_routed.v", top, "portlist gold",
                                          "miter -equiv -flatten -make_outputs gold gate miter",
                                          "select -list miter/o:*", *benchmark.shared.proof_lines(bits))
    return "\n".join(lines) + "\n" + miter


def proof_inputs(record, top, leg, verilog):
    return {"cells_func.v": SYNTH / top / leg / "cells_func.v", "as_routed.v": verilog,
            f"{top}_rtl.v": record / "inputs" / f"{top}_rtl.v"}


def run_proof(out, top, files):
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        for name, source in files.items():
            shutil.copyfile(source, work / name)
        ports = subprocess.check_output(["yosys", "-Q", "-T", "-p", f"read_verilog {top}_rtl.v; portlist {top}"],
                                        cwd=work, text=True)
        script = proof_script(top, output_bits(ports, top), {name: sha256(work / name) for name in files})
        (work / "equiv.ys").write_text(script)
        log = subprocess.check_output(["yosys", "-T", "-s", "equiv.ys"], cwd=work, text=True)
        portable = benchmark.normalize_log(log, work)
        (out / "equiv.log").write_text("\n".join(line.rstrip() for line in portable.rstrip().splitlines()) + "\n")
        (out / "equiv.ys").write_text(script)


def sat_verdicts(log, top):
    """Read one unconstrained run and verdict per marker. Any other SAT output is an error."""
    preamble, *parts = re.split(r"^=== PROOF (\S+) ===\n", log, flags=re.MULTILINE)
    require("Executing SAT pass" not in preamble, f"{top}: SAT run outside a named proof")
    verdicts = []
    for bit, segment in zip(parts[::2], parts[1::2]):
        run = SAT_RUN.match(segment)
        require(run and not re.search("SAT|Executing", segment[run.end():]), f"{top}: {bit} is not one unconstrained SAT proof")
        # Yosys prints a space before a bit select.
        equations = {run[key].replace(" [", "[") for key in ("imported", "final")}
        require(equations == {f"\\gold_{bit} = \\gate_{bit}"}, f"{top}: {bit} proof compares other signals")
        verdicts.append((bit, "proven" if run["verdict"].endswith("SUCCESS") else "unproven"))
    return verdicts


def proof_result(out, top, files, yosys_version):
    log = (out / "equiv.log").read_text()
    bits = output_bits(log, "gold")
    gate_bits = []
    for msb, lsb, name in re.findall(r"^ +output (?:\[(\d+):(\d+)\] )?(\w+);", files["as_routed.v"].read_text(), re.MULTILINE):
        gate_bits.extend(block.port_bits(name, msb or None, lsb or None))
    require(sorted(bits) == sorted(gate_bits), f"{top}: gold/gate output bit inventory differs")
    inputs = {name: sha256(source) for name, source in files.items()}
    require((out / "equiv.ys").read_text() == proof_script(top, bits, inputs), f"{out.name}: proof script differs")
    require(yosys_version in log and all(f"\nINPUT {n} {h}\n" in log for n, h in inputs.items()),
            f"{top}: proof input or tool identity differs")
    require(benchmark.shared.miter_outputs(log) == {bit.partition("[")[0] for bit in bits}, f"{top}: miter ports differ")
    verdicts = sat_verdicts(log, top)
    require([bit for bit, _ in verdicts] == bits, f"{top}: missing or unexpected output-bit proof")
    return {outcome: [bit for bit, verdict in verdicts if verdict == outcome] for outcome in ("proven", "unproven")}


def library_interfaces(masters):
    headers = []
    for name in sorted(set(masters.values())):
        spice = (SPICE / f"{name}.spice").read_text()
        header, = re.findall(rf"^\.subckt {name} .+$", spice, re.MULTILINE)
        require(set(block.SUPPLIES) <= set(header.split()[2:]), f"{name}: missing supply pins")
        headers.extend([header, f".ends {name}"])
    return "\n".join(headers) + "\n"


def lvs_request(top):
    return {"schema": "klt.lvs.request/1", "engine": "klayout",
            "layout": {"file": "block.gds", "top": top, "deck": DECK,
                       "abstract_cells": ["s5l_*"], "label_layers": block.LABELS},
            "reference": {"netlist": "as_routed.v", "form": "gate-level-verilog",
                          "pin_order_files": ["pin_order.spice"]},
            "options": {"anchor_top_level_pins": True, "strict_top_level_pin_count": True}}


def klt_report(command, args, work, out):
    # Tool/input errors abort the run. Exit 3 must be paired with the physical finding.
    proc = subprocess.run(["klt", command, *args, "--format", "json"], cwd=work, stdout=subprocess.PIPE, check=False)
    statuses = {"drc": {0: "clean", 3: "violations"}, "lvs": {0: "match", 3: "mismatch"}}
    if proc.returncode not in statuses[command]:
        diagnostic = proc.stdout.decode(errors="replace").strip()
        raise ValueError(f"klt {command} failed to run (exit {proc.returncode}): {diagnostic}")
    report = json.loads(proc.stdout)
    require(report["status"] == statuses[command][proc.returncode], f"klt {command}: exit/verdict disagree")
    # The native report includes the ephemeral pin-order file's absolute path,
    # with any symlink in TMPDIR resolved.
    portable = proc.stdout.replace(os.fsencode(work.resolve()) + b"/", b"")
    (out / f"{command}.json.gz").write_bytes(gzip.compress(portable, mtime=0))


def assemble_and_probe(record, out, top, df, masters, nets):
    out.mkdir(parents=True, exist_ok=True)
    gds = out / "block.gds"
    block.assemble(df, top, record / "inputs" / TECH, record / "inputs" / MAP, LEF, GDS, gds)
    save(out / "pins.json", {"layout_sha256": sha256(gds), "islands_by_net": block.probe(gds, top, masters, nets)})


def physical(record, top):
    out = record / top / "project"
    v = routed_file(top, "project", "v")
    masters, nets = block.logical_terminals(v.read_text(), top)
    df = v.with_suffix(".def")
    assemble_and_probe(record, out, top, df, masters, nets)
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        shutil.copyfile(v, work / "as_routed.v")
        shutil.copyfile(out / "block.gds", work / "block.gds")
        (work / "pin_order.spice").write_text(library_interfaces(masters))
        save(out / "lvs-request.json", lvs_request(top))
        shutil.copyfile(out / "lvs-request.json", work / "lvs-request.json")
        klt_report("drc", ["--deck", DECK, "--top", top, "block.gds"], work, out)
        klt_report("lvs", ["lvs-request.json"], work, out)
    if top == "ctrl":
        control = record / "controls/open-via"
        control.mkdir(parents=True)
        with tempfile.TemporaryDirectory() as tmp:
            broken = Path(tmp) / "ctrl.def"
            broken.write_text(remove_via(df.read_text()))
            assemble_and_probe(record, control, top, broken, masters, nets)
            (control / "ctrl.def.gz").write_bytes(gzip.compress(broken.read_bytes(), mtime=0))


def flipped_rows(record):
    for name, (offset, _) in ROW_CONTROLS.items():
        out = record / "controls/flipped-rows" / name
        out.mkdir(parents=True)
        block.stack_rows(GDS / f"{ROW_CELL}.gds", offset, out / "block.gds")
        klt_report("drc", ["--deck", DECK, "--top", block.ROW_TOP, "block.gds"], out, out)


def tool_versions():
    def binary(name):
        path = shutil.which(name)
        require(path, f"{name} is missing")
        return sha256(Path(path))

    # RECORD identifies the installed wheel payload (its per-file digests).
    def wheel(dist):
        package = metadata.distribution(dist)
        record, = [path for path in package.files if path.name == "RECORD"]
        return {"version": package.version, "record_sha256": sha256(Path(package.locate_file(record)))}

    # Resolve the built-in techmap file through the same Yosys executable as SAT.
    read = subprocess.check_output(["yosys", "-Q", "-T", "-p", "read_verilog +/techmap.v"], text=True)
    techmap, = re.findall(r"Executing Verilog-2005 frontend: (.+techmap\.v)$", read, re.MULTILINE)
    version = subprocess.check_output(["yosys", "-V"], text=True).strip()
    return {"yosys": {"version": version, "binary_sha256": binary("yosys"), "techmap_sha256": sha256(Path(techmap))},
            "klayout-tools": {**wheel("klayout-tools"), "launcher_sha256": binary("klt"),
                              "commit": load(toolchain_pin.PIN)["klt"]["commit"]},
            "klayout": wheel("klayout"), "python": sys.version.split()[0]}


def build(record, pdk):
    toolchain_pin.check("in the replay environment")
    inputs = record / "inputs"
    inputs.mkdir(parents=True)
    for top in DESIGNS:
        shutil.copyfile(ROOT / "flow/benchmark/designs" / f"{top}.v", inputs / f"{top}_rtl.v")
    for name in (TECH, MAP):
        (inputs / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(pdk / name, inputs / name)
    sources = input_hashes(record)
    versions = tool_versions()
    for top in DESIGNS:
        for leg in LEGS:
            run_proof(record / top / leg, top, proof_inputs(record, top, leg, routed_file(top, leg, "v")))
        physical(record, top)
    flipped_rows(record)
    control = record / "controls/inverted-output"
    control.mkdir(parents=True)
    v = control / "as_routed.v"
    v.write_text(invert_output(routed_file("ctrl", "project", "v").read_text()))
    run_proof(control, "ctrl", proof_inputs(record, "ctrl", "project", v))
    summary = {"schema_version": 1, "tools": versions, "sources": sources, "artifacts": hashes(record),
               "pdk_commit": load(CLOCKED / "routed.json")["pdk_commit"], "results": derive(record, versions)}
    save(record / "verification.json", summary)
    (record / "RECORD.md").write_text(render(summary))


def klt_result(out, command, top, versions):
    with gzip.open(out / f"{command}.json.gz", "rt") as stream:
        report = json.load(stream)
    prov = report["provenance"]
    require(report["top"] == top and prov["input"]["content_hash"] == "sha256:" + sha256(out / "block.gds"),
            f"{top} {command}: wrong layout")
    require(prov["deck"]["name"] == DECK and prov["klt_version"] == versions["klayout-tools"]["version"]
            and prov["klt_git_commit"] == versions["klayout-tools"]["commit"]
            and prov["klayout_version"] == versions["klayout"]["version"], f"{top} {command}: tool or deck differs")
    return report


def drc_result(drc, top):
    require(drc["deck"] == DECK, f"{top} drc: tool or deck differs")
    coverage = drc["coverage"]
    checked, inapplicable = coverage["checked"], [rule["id"] for rule in coverage["inapplicable"]]
    rules = Counter(v["rule"] for v in drc["violations"])
    require(drc["rule_counts"] == dict(rules) and drc["violation_count"] == sum(rules.values())
            and drc["status"] == ("violations" if rules else "clean"), f"{top}: inconsistent DRC verdict")
    # The record counts checked and inapplicable rules. Refuse a run with any other gap.
    gaps = ("nothing_checked", "nothing_checked_reasons", "skipped", "unknown", "unchecked_rules")
    require(coverage["known"] and checked and not any(coverage[gap] for gap in gaps)
            and coverage["rules_checked"] == checked and coverage["rules_skipped"] == inapplicable
            and len({*checked, *inapplicable}) == len(checked) + len(inapplicable)
            and set(rules) <= set(checked), f"{top}: inconsistent rule coverage")
    return {"status": drc["status"], "violations": drc["violation_count"], "by_rule": drc["rule_counts"],
            "rules_checked": len(checked), "rules_inapplicable": len(inapplicable)}


def block_reports(out, top, versions, masters, nets, reference, fillers=()):
    """Check DRC and LVS against the block stream and the Verilog used for SAT.

    Physical fillers count as placed masters but have no SPICE pin order.
    """
    layout_sha = sha256(out / "block.gds")
    drc, lvs = (klt_result(out, command, top, versions) for command in ("drc", "lvs"))
    require(drc["provenance"]["deck"] == lvs["provenance"]["deck"], f"{top}: DRC/LVS deck identity differs")

    req = lvs_request(top)
    require(load(out / "lvs-request.json") == req and lvs["reference_conversion"]["form"] == req["reference"]["form"]
            and lvs["abstract_cells"] == req["layout"]["abstract_cells"] and lvs["label_layers"] == block.LABELS
            and all(lvs["options"][k] == v for k, v in req["options"].items()), f"{top}: LVS settings differ")
    require(lvs["environment"]["layout_sha256"] == layout_sha and
            lvs["environment"]["reference_sha256"] == sha256(reference),
            f"{top}: LVS compared different inputs")
    logic = {k: v for k, v in masters.items() if v not in fillers}
    pin_order, = lvs["provenance"]["pin_order_sources"]
    require(pin_order["sha256"] == hashlib.sha256(library_interfaces(logic).encode()).hexdigest(),
            f"{top}: LVS cell interfaces differ")
    errors = sum(m["severity"] == "error" for m in lvs["mismatches"])
    require(not lvs["mismatches_omitted"] and errors == lvs["error_count"] and
            lvs["status"] == ("mismatch" if errors else "match"), f"{top}: inconsistent LVS verdict")
    power = lvs["power_connectivity"]
    require(power["finding_count"] == len(power["findings"]) and
            (power["status"] == "mismatch") == any(f["severity"] == "error" for f in power["findings"]),
            f"{top}: inconsistent power verdict")
    anchors = lvs["top_level_pin_anchoring"]
    names = [term.partition("/")[2] for terms in nets.values() for term in terms if term.startswith("PIN/")]
    ports, pins = len(names), lvs["counts"]["pins"]
    require(anchors["enabled"] and pins["reference"] == ports, f"{top}: LVS reference ports differ")
    if lvs["status"] == "match":
        # klt reports reference names in upper case. An unpaired pin has a null side.
        pairs = Counter((net["layout_circuit"], net["layout"], net["reference_circuit"], net["reference"])
                        for net in lvs["net_correspondence"]
                        if net["pin"] and (net["layout_circuit"] == top or net["reference_circuit"] == top.upper()))
        require(pins["layout"] == ports and anchors["anchored_pin_count"] == ports and
                pairs == Counter((top, name, top.upper(), name.upper()) for name in names) and
                {c["cell"]: c["instance_count"] for c in lvs["abstracted_cells"]} == Counter(masters.values()),
                f"{top}: LVS match lacks named ports or placed masters")

    return {"block_gds_sha256": layout_sha,
            "lvs": {"status": lvs["status"], "anchored_ports": anchors["anchored_pin_count"],
                    "expected_ports": ports, "power_status": power["status"],
                    "power_findings": [{"rule": f["rule"], "pin": f["pin"], "nets": len(f.get("nets", []))}
                                       for f in power["findings"]]},
            "drc": drc_result(drc, top)}


def physical_result(out, top, versions, masters, nets):
    reports = block_reports(out, top, versions, masters, nets, routed_file(top, "project", "v"))
    return {**reports, "instances": len(masters), "pin_connectivity": pin_result(out, nets)}


def pin_result(out, nets):
    pins = load(out / "pins.json")
    require(pins["layout_sha256"] == sha256(out / "block.gds"), f"{out.name}: pin probe used different stream")
    return block.connectivity(nets, pins["islands_by_net"])


def derive(record, versions):
    result = {"proofs": {}, "blocks": {}}
    for top in DESIGNS:
        result["proofs"][top] = {}
        for leg in LEGS:
            files = proof_inputs(record, top, leg, routed_file(top, leg, "v"))
            proof = proof_result(record / top / leg, top, files, versions["yosys"]["version"])
            require(not proof["unproven"], f"{top}/{leg}: unproven output bits")
            result["proofs"][top][leg] = proof
        v = routed_file(top, "project", "v")
        masters, nets = block.logical_terminals(v.read_text(), top)
        model_pins = benchmark.shared.netlist_pins(v.read_text(), (SYNTH / top / "project/cells_func.v").read_text())
        connected_pins = {term for net, terms in nets.items() if net not in block.SUPPLIES
                          for term in terms if not term.startswith("PIN/")}
        require(connected_pins == model_pins, f"{top}: routed connections differ from the cell signal-pin inventory")
        result["blocks"][top] = physical_result(record / top / "project", top, versions, masters, nets)

    v = routed_file("ctrl", "project", "v")
    control = record / "controls/inverted-output"
    broken = control / "as_routed.v"
    require(broken.read_text() == invert_output(v.read_text()), "wrong logic control mutation")
    proof = proof_result(control, "ctrl", proof_inputs(record, "ctrl", "project", broken), versions["yosys"]["version"])
    require(proof["unproven"] == [CONTROL_NET], "logic control did not disprove flags[0]")

    control = record / "controls/open-via"
    with gzip.open(control / "ctrl.def.gz", "rt") as stream:
        require(stream.read() == remove_via(v.with_suffix(".def").read_text()), "wrong via deletion")
    _, nets = block.logical_terminals(v.read_text(), "ctrl")
    pins = pin_result(control, nets)
    original = result["blocks"]["ctrl"]
    baseline = original["pin_connectivity"]
    require(sha256(control / "block.gds") != original["block_gds_sha256"] and
            CONTROL_NET not in baseline["opens"] and pins["opens"] == {**baseline["opens"], CONTROL_NET: CONTROL_PINS}
            and not (set(nets[CONTROL_NET]) & set(baseline["uncovered_terminals"]))
            and pins["uncovered_terminals"] == baseline["uncovered_terminals"]
            and pins["uncovered_rail_pins"] == baseline["uncovered_rail_pins"]
            and sorted(pins["shorts"].values()) == sorted(baseline["shorts"].values()),
            "physical control did not isolate the connected ctrl/_52_/Y terminal")
    rows = {}
    for name, (offset, rules) in ROW_CONTROLS.items():
        drc = klt_result(record / "controls/flipped-rows" / name, "drc", block.ROW_TOP, versions)
        rows[name] = {"offset_dbu": offset, **drc_result(drc, block.ROW_TOP)}
        require(sorted(rows[name]["by_rule"]) == rules, f"flipped-row {name} control does not isolate {rules}")
    result["controls"] = {"inverted_output": proof, "open_via": pins, "flipped_rows": rows}
    return result


def render(summary):
    results, tools = summary["results"], summary["tools"]
    lines = [
        "# Verification of the December 31 clocked routes", "",
        "The reference for each SAT proof is the benchmark RTL. Yosys expanded the final",
        "routed Verilog with the corresponding synthesis record’s functional cell models.",
        "Each proof covers one output bit for all input combinations.", "",
        "| Design | Leg | Proven bits | Unproven bits | Transcript |",
        "|---|---|---:|---:|---|",
    ]
    for top in DESIGNS:
        for leg in LEGS:
            proof = results["proofs"][top][leg]
            lines.append(f"| {top} | {leg} | {len(proof['proven'])} | {len(proof['unproven'])} | "
                         f"[Yosys]({top}/{leg}/equiv.log) |")
    lines += [
        "", "## Project block streams", "",
        ("| Design | Instances | Signal nets | Checked / expected terminals | Open nets | Shorted islands | "
        "Gate-level LVS | Anchored / expected I/O | Power | Curated DRC findings |"),
        "|---|---:|---:|---:|---:|---:|---|---:|---|---:|",
    ]
    blocks = results["blocks"]
    for top in DESIGNS:
        b = blocks[top]
        p, lvs, drc = b["pin_connectivity"], b["lvs"], b["drc"]
        lines.append(f"| [{top}]({top}/project/block.gds) | {b['instances']} | {p['nets']} | "
                     f"[{p['checked_terminals']} / {p['expected_terminals']}]({top}/project/pins.json) | "
                     f"{len(p['opens'])} | {len(p['shorts'])} | [{lvs['status']}]({top}/project/lvs.json.gz) | "
                     f"{lvs['anchored_ports']} / {lvs['expected_ports']} | {lvs['power_status']} | "
                     f"[{drc['violations']}]({top}/project/drc.json.gz) |")
    lines += [
        "", "Each pin table maps a logical terminal to the conductor island reached in that block’s GDS.",
        "An open splits one intended signal net across islands. A short puts distinct nets on",
        "one island, including a signal touching a supply pin. The counts cover signal terminals.",
        "An unresolved terminal makes the result incomplete. LVS uses cell interfaces",
        "and anchors the top-level signal ports by name. Device interiors are outside this block comparison.",
        "", "The blocks have no routed power grid. The separate power check reports the following",
        "counts of distinct nets reached by each supply pin across the placed instances.", "",
        "| Design | VDD nets | VSS nets |", "|---|---:|---:|",
    ]
    for top in DESIGNS:
        power = {f["pin"]: f["nets"] for f in blocks[top]["lvs"]["power_findings"] if f["rule"] == "power.inconsistent_pin_net"}
        lines.append(f"| {top} | {power.get('VDD', '—')} | {power.get('VSS', '—')} |")
    lines += ["", "## Curated SG13CMOS5L deck", "", "| Rule or coverage | add16 | mult8x8 | ctrl |", "|---|---:|---:|---:|"]
    counts = [blocks[top]["drc"] for top in DESIGNS]
    for rule in sorted(set().union(*(drc["by_rule"] for drc in counts))):
        lines.append(f"| `{rule}` | " + " | ".join(str(drc["by_rule"].get(rule, 0)) for drc in counts) + " |")
    for label, key in [("Rules checked", "rules_checked"), ("Rules inapplicable", "rules_inapplicable")]:
        lines.append(f"| {label} | " + " | ".join(str(drc[key]) for drc in counts) + " |")
    lines += [
        "", "The compressed JSON reports contain every marker, its rule and location, the deck scope,",
        "and the checked and inapplicable rules.",
        ("The benchmark’s zero-DRC criterion is unmet on these placements." if any(d["violations"] for d in counts)
         else "The three placements pass the rules checked by the curated deck."),
        "The curated deck covers part of the PDK rules. The PDK runset was not run on these blocks.",
        "Pin coverage applies to these three project designs at one utilization and seed.",
        "The PDK leg has logic proofs only.",
        "", "### Flipped rows without routing", "",
        f"Three stacked `{ROW_CELL}` cells share both rails, with the outer two flipped as in the",
        "placed rows. No DEF, router output or block assembly is involved.",
        "", "| Row offset | `activ.space.1` | `nwell.enclosing.pactiv.1` | Evidence |", "|---|---:|---:|---|",
    ]
    for name, row in results["controls"]["flipped_rows"].items():
        folder = f"controls/flipped-rows/{name}"
        lines.append(f"| {row['offset_dbu']} nm | {row['by_rule'].get('activ.space.1', 0)} | "
                     f"{row['by_rule'].get('nwell.enclosing.pactiv.1', 0)} | "
                     f"[Stream]({folder}/block.gds) · [DRC]({folder}/drc.json.gz) |")
    lines += [
        "", "The cell geometry alone therefore produces both rules when flipped rows abut. The rail",
        "taps extend past the cell boundary toward the neighbouring row’s transistors. The earlier",
        "[cell and row census](../../../../layout/drc-lvs/README.md) is clean on single cells and",
        "single rows, which have no neighbour across a rail. The blocks also have no filler cells.",
        "", "## Negative controls", "",
        "Replacing the inverter driving `ctrl.flags[0]` with a buffer produced a SAT counterexample",
        ("on that bit. The other five output bits proved. [Mutated Verilog](controls/inverted-output/as_routed.v) · "
        "[SAT transcript](controls/inverted-output/equiv.log)"), "",
        "Removing the Via1 at (16800, 7560) DEF units split the formerly connected `_52_/Y` and",
        "`PIN/flags[0]` onto different islands. Both terminals still had conductor geometry.",
        ("[Compressed DEF](controls/open-via/ctrl.def.gz) · [Stream](controls/open-via/block.gds) · "
        "[Terminal islands](controls/open-via/pins.json)"), "",
        "## Provenance and replay", "",
        f"- {tools['yosys']['version']}.",
        (f"- klt {tools['klayout-tools']['version']} at `{tools['klayout-tools']['commit']}`, "
        f"KLayout {tools['klayout']['version']}, Python {tools['python']}."),
        f"- IHP SG13CMOS5L technology LEF and stream layer map at `{summary['pdk_commit']}`.",
        "", "The manifest gives SHA-256 digests for the tools, source files, streams and reports,",
        "and lists each proven and unproven bit. The replay uses the saved technology inputs.",
        "[Manifest](verification.json) · [Replay commands](../../README.md#verify-the-clocked-routes)", "",
    ]
    return "\n".join(lines)


def check(record):
    summary = load(record / "verification.json")
    artifacts = hashes(record)
    del artifacts["verification.json"]
    artifacts.pop("RECORD.md", None)
    require(summary["schema_version"] == 1 and artifacts == summary["artifacts"], "missing or changed artifacts")
    require(input_hashes(record) == summary["sources"], "source inputs differ")
    versions = summary["tools"]
    clocked = load(CLOCKED / "routed.json")
    require(summary["pdk_commit"] == clocked["pdk_commit"] and
            versions["klayout-tools"]["version"] == clocked["tools"]["klt"], "PDK or klt pin differs")
    for tool, fields in {"yosys": ["binary_sha256", "techmap_sha256"], "klayout": ["record_sha256"],
                         "klayout-tools": ["record_sha256", "launcher_sha256"]}.items():
        require(all(re.fullmatch("[a-f0-9]{64}", versions[tool][key]) for key in fields), f"{tool} digest missing")
    require(versions["yosys"]["version"].startswith("Yosys "), "missing Yosys version")
    require(summary["results"] == derive(record, versions), "summary disagrees with saved evidence")
    require((record / "RECORD.md").read_text() == render(summary), "RECORD.md differs from the verification results")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record", required=True, type=Path, help="verification record directory")
    parser.add_argument("--check", action="store_true", help="validate saved evidence using Python's standard library")
    parser.add_argument("--pdk", type=Path, help="ihp-sg13cmos5l variant directory containing technology LEF and layer map")
    args = parser.parse_args(argv)
    record = args.record.resolve()
    try:
        if args.check:
            check(record)
            print("Verification record checks out")
            return 0
        require(not record.exists(), f"record already exists: {record}")
        pdk = args.pdk or Path(os.environ["PDK_ROOT"]) / "ihp-sg13cmos5l"
        with tempfile.TemporaryDirectory() as tmp:
            staged = Path(tmp) / "record"
            build(staged, pdk.resolve())
            check(staged)
            publish(staged, record)
        print(f"Published {record}")
        return 0
    except (ValueError, OSError, KeyError, TypeError, EOFError, subprocess.CalledProcessError) as error:
        print(f"verify_clocked: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
