"""Prove the netlists of a filled routed record and verify its project block streams.

    python3 -I flow/routed/verify_filled.py --routed <routed record> --record <new directory> [--pdk DIR]
    python3 -I flow/routed/verify_filled.py --routed <routed record> --record <record> --check

The routed record (flow/routed/run_routed.py, decision record 0015) supplies
the mapped netlists, the routed DEFs and the filled DEFs. Yosys proves each
final Verilog against the benchmark RTL on both legs. Each project block is
assembled from its filled DEF, the LEF macros and the cell streams, then
graded on the curated deck, by gate-level LVS against its as-routed Verilog,
and by a conductor probe of every expected signal terminal and every rail
pin, fillers included. The rails are counted against the DEF rows and every
N-well island is checked for a tie. The same DEF without fillers is the
control: its rails are fragmented and its wells break the deck. Negative controls
flip an output, remove a via and add a via where fill shorts a signal to a rail.
They use the record's own data. `--check` needs no tools: it re-hashes the
files and re-derives every verdict from the saved reports.
"""

import argparse
import gzip
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT / "flow/benchmark"), str(ROOT / "layout")]
import block_connectivity as block
import fill
import run_benchmark as benchmark
import toolchain_pin
import verify_clocked as vc
from run_routed import FILLED_DEF, LEGS, hashes, load, publish, sha256

require, save = vc.require, vc.save
# Only the port order is used. These snapshots survive later transistor resizes.
SPICE = ROOT / "verification/functional/records/archive/e06d761153bba9906bb72b363d50ad4319c2b97f/design/netlists"
TECH = "libs.ref/sg13cmos5l_stdcell/lef/sg13cmos5l_tech.lef"
MAP = "libs.tech/klayout/tech/sg13cmos5l.map"
MAP_SHA = "b02e4d9966222e13c9fd2b994f1a8951d4d748afea128ce3f5b2360feab12c68"
DECK = "sg13cmos5l"
ROW_CELL = "s5l_inv_1"
ROW_HEIGHT = 3360
ROW_OFFSETS = {"aligned": 0, "one-site": 420}
WELL, ACTIV, NSD, CONT, METAL = (31, 0), (1, 0), (7, 0), (6, 0), (8, 0)
INVERTER = re.compile(r"s5l_inv_1 (\w+) \(\.A\((\w+)\),\n\s+\.Y\(([\w\[\]]+)\)\)")
VIA = re.compile(r"\n\s+NEW (Metal\d) \( (-?\d+) (-?\d+) \) (Via\w+) ;")
NET_START = re.compile(r"\n    - (\S+) ")
VERTICAL_M2 = re.compile(r"Metal2 \( (\d+) (\d+) \) \( \* (\d+) \)")


def routes(definition):
    """Name and span of each routed net in the OpenROAD DEF, including the semicolon."""
    for m in NET_START.finditer(definition, definition.index("\nNETS "), definition.index("\nEND NETS")):
        yield m[1], m.start(), definition.index(";", m.end()) + 1


class Sources:
    """The routed record a verification reads, and the paths inside it."""

    def __init__(self, routed: Path):
        self.routed = routed
        summary = load(routed / "routed.json")
        self.summary, config = summary, summary["config"]
        require(summary.get("report_version", 1) >= 4 and "fill_cells" in summary, f"{routed}: not a filled record")
        # The functional models are read from the committed synthesis record; the routed
        # record's copy of its summary cross-checks that both are the same record.
        self.config, self.synth = config, ROOT / config["synthesis_record"]
        require(sha256(routed / "inputs" / config["synthesis_record"] / "benchmark.json") == sha256(self.synth / "benchmark.json"),
                f"{routed}: synthesis summary differs from {self.synth}")
        self.designs = config["designs"]
        project = config["legs"]["project"]
        self.lef, self.gds = routed / "inputs" / project["cell_lef"], routed / "inputs/layout/gds"
        self.fill_lef = routed / "inputs" / config["fill"]["project"]["lef"]
        self.fill_gds = routed / "inputs" / config["fill"]["project"]["gds"]
        self.fillers = config["fill"]["project"]["cells"]
        require(self.fillers == ["s5l_fill_1"], "this runner verifies the one-site project filler")

    def run_file(self, top, leg, suffix):
        return self.routed / top / leg / f"{top}.{suffix}"

    def filled_def(self, top):
        return self.routed / top / "project" / FILLED_DEF.format(top)

    def artifact(self, path):
        return self.digest(path, self.summary["artifacts"][str(path.relative_to(self.routed))])

    def input(self, path):
        return self.digest(path, self.summary["inputs"][str(path.relative_to(self.routed / "inputs"))])

    @staticmethod
    def digest(path, expected=None):
        digest = sha256(path)
        require(expected is None or digest == expected, f"input digest differs: {path}")
        return digest

    def logical(self, top, leg):
        """Masters and expected terminals of one leg's final Verilog."""
        return block.logical_terminals(self.run_file(top, leg, "v").read_text(), top)

    def physical(self, top, definition):
        """Masters and terminals of a project block, fillers included with their rail pins."""
        masters, nets = self.logical(top, "project")
        for name, master, *_ in fill.parse(definition)[4]:
            if master in self.fillers:
                require(name not in masters, f"{top}: filler {name} shadows an instance")
                masters[name] = master
        for rail in block.SUPPLIES:
            nets[rail] = sorted([*nets[rail], *(f"{i}/{rail}" for i, m in masters.items() if m in self.fillers)])
        return masters, nets

    def rails(self, definition):
        """Distinct VDD and VSS rails the DEF rows draw, by their y coordinate."""
        rows = fill.parse(definition)[0]
        return {rail: len({row["y"] + (ROW_HEIGHT if (row["orient"] == "N") == (rail == "VDD") else 0)
                           for row in rows.values()}) for rail in block.SUPPLIES}

    def inverted_output(self):
        """The first inverter that drives one top-level output bit from one net."""
        v = self.run_file("ctrl", "project", "v").read_text()
        _, nets = self.logical("ctrl", "project")
        m = next(m for m in INVERTER.finditer(v) if len(nets[m[3]]) == 2 and nets[m[3]][0].startswith("PIN/"))
        return {"instance": m[1], "bit": m[3], "text": v.replace(m[0], f"s5l_buf_1 {m[1]} (.A({m[2]}),\n    .X({m[3]}))")}

    def open_via(self):
        """The first via that ends a routed net with a top-level port."""
        definition = self.run_file("ctrl", "project", "def").read_text()
        for net, begin, end in routes(definition):
            if re.search(r"\( PIN \S+ \)", definition[begin:end]):
                via = VIA.search(definition, begin, end)
                if via:
                    return {"net": net, "via": via[0].strip(),
                            "text": definition[:via.start()] + " ;" + definition[via.end():]}
        raise ValueError("ctrl: no routed net with a port and a via")

    def rail_short(self):
        """Land a Metal2 signal on Metal1 where only the fillers will draw a rail."""
        rows, *_, components = fill.parse(self.filled_def("ctrl").read_text())
        fillers = {(int(x), int(y)): name for name, master, x, y, _ in components if master in self.fillers}
        definition = self.run_file("ctrl", "project", "def").read_text()
        for net, begin, end in routes(definition):
            for wire in VERTICAL_M2.finditer(definition, begin, end):
                x, y0, y1 = map(int, wire.groups())
                for row in rows.values():
                    y = row["y"]
                    if not min(y0, y1) < y < max(y0, y1):
                        continue
                    offset = (x - row["x"]) % row["step"]
                    # Keep the Via1_YY Metal1 pad (105 nm half-width) inside the gap on both sides.
                    if not 105 < offset < row["step"] - 105:
                        continue
                    site = x - offset
                    if (site, y) in fillers and (site, y - ROW_HEIGHT) in fillers:
                        via = f"NEW Metal1 ( {x} {y} ) Via1_YY"
                        return {"net": net, "rail": "VDD" if row["orient"] == "FS" else "VSS",
                                "filler": fillers[site, y], "via": via,
                                "text": definition[:end - 1].rstrip() + f"\n      {via} ;" + definition[end:]}
        raise ValueError("ctrl: no Metal2 signal crosses a rail between two fillers")

    def mutations(self):
        return {"inverted_output": self.inverted_output(), "open_via": self.open_via(), "rail_short": self.rail_short()}

    def control_defs(self, mutations):
        """Apply the same post-route fill to the via defect as to the original block."""
        short = mutations["rail_short"]["text"]
        widths = {name: w for name, (w, _) in fill.lef_sizes(self.lef, self.fill_lef).items()}
        filled, _ = fill.fill_def(short, widths, self.fillers)
        return {"open-via": mutations["open_via"]["text"], "rail-short/unfilled": short, "rail-short": filled}


def control_descriptions(mutations):
    return {name: {k: v for k, v in entry.items() if k != "text"} for name, entry in mutations.items()}


def input_hashes(record, s: Sources):
    """Resolve the frozen input set, cross-checking the routed record's digests."""
    sources = {}

    def keep(path, digest):
        key = f"<record>/{path.relative_to(record)}" if path.is_relative_to(record) else path.relative_to(ROOT)
        sources[str(key)] = digest

    keep(s.routed / "routed.json", sha256(s.routed / "routed.json"))
    keep(s.synth / "benchmark.json", s.input(s.routed / "inputs" / s.config["synthesis_record"] / "benchmark.json"))
    for path in (s.lef, s.fill_lef, s.fill_gds):
        keep(path, s.input(path))
    keep(record / "inputs" / TECH, s.summary["pdk_files"][TECH])
    keep(record / "inputs" / MAP, s.digest(record / "inputs" / MAP, MAP_SHA))
    synth = load(s.synth / "benchmark.json")
    for top in s.designs:
        design = synth["designs"][top]
        keep(record / "inputs" / f"{top}_rtl.v", s.digest(record / "inputs" / f"{top}_rtl.v", design["rtl"]["sha256"]))
        for leg in LEGS:
            keep(s.synth / top / leg / "cells_func.v", design["legs"][leg]["artifacts"]["cells_func.v"])
            keep(s.run_file(top, leg, "v"), s.artifact(s.run_file(top, leg, "v")))
        for path in (s.run_file(top, "project", "def"), s.run_file(top, "project", "v"), s.filled_def(top)):
            keep(path, s.artifact(path))
        masters, _ = s.physical(top, s.filled_def(top).read_text())
        for master in sorted(set(masters.values()) - set(s.fillers)):
            keep(s.gds / f"{master}.gds", s.input(s.gds / f"{master}.gds"))
            keep(SPICE / f"{master}.spice", sha256(SPICE / f"{master}.spice"))
    return sources


def proof_inputs(s: Sources, record, top, leg, verilog):
    return {"cells_func.v": s.synth / top / leg / "cells_func.v", "as_routed.v": verilog,
            f"{top}_rtl.v": record / "inputs" / f"{top}_rtl.v"}


def assemble_and_probe(record, out, top, definition, lefs, masters_dirs, masters, nets):
    out.mkdir(parents=True, exist_ok=True)
    gds = out / "block.gds"
    block.assemble(definition, top, record / "inputs" / TECH, record / "inputs" / MAP, lefs, masters_dirs, gds)
    save(out / "pins.json", {"layout_sha256": sha256(gds), "islands_by_net": block.probe(gds, top, masters, nets)})
    return gds


def well_ties(gds):
    """Count the N-well islands of a stream and those without a tie to Metal1.

    A tie is Activ and nSD inside the well that a Cont joins to a Metal1 shape.
    Whether that Metal1 is VDD is the conductor probe's business.
    """
    from klayout import db
    layout = db.Layout()
    layout.read(str(gds))
    top = layout.top_cell()

    def region(layer):
        return db.Region(top.begin_shapes_rec(layout.layer(*layer))).merged()

    wells, tap, cont, metal = region(WELL), region(ACTIV) & region(NSD), region(CONT), region(METAL)
    untied = 0
    for shape in wells.each():  # merged polygons carry the streams' properties
        well = db.Region([shape])
        joined = cont & (tap & well)
        if (tap & well).is_empty() or joined.is_empty() or (metal & joined).is_empty():
            untied += 1
    return {"islands": wells.count(), "untied": untied}


def rail_nets(pins):
    """Distinct conductor islands reached by each supply's pins, and the pins without one."""
    out = {}
    for rail in block.SUPPLIES:
        values = list(pins[rail].values())
        out[rail] = {"pins": len(values), "nets": len(set(values) - {None}), "uncovered": values.count(None)}
    return out


def pin_result(out, nets):
    pins = load(out / "pins.json")
    require(pins["layout_sha256"] == sha256(out / "block.gds"), f"{out}: pin probe used a different stream")
    return pins, block.connectivity(nets, pins["islands_by_net"])


def drc_folder(out, top, gds):
    with tempfile.TemporaryDirectory() as tmp:
        shutil.copyfile(gds, Path(tmp) / "block.gds")
        vc.klt_report("drc", ["--deck", DECK, "--top", top, "block.gds"], Path(tmp), out)


def physical(s: Sources, record, top):
    """Assemble, probe and grade the filled block and its unfilled control."""
    filled, routed = s.filled_def(top), s.run_file(top, "project", "def")
    out = record / top / "project"
    masters, nets = s.physical(top, filled.read_text())
    gds = assemble_and_probe(record, out, top, filled, [s.lef, s.fill_lef], [s.gds, s.fill_gds.parent], masters, nets)
    save(out / "wells.json", {"layout_sha256": sha256(gds), **well_ties(gds)})
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        shutil.copyfile(s.run_file(top, "project", "v"), work / "as_routed.v")
        shutil.copyfile(gds, work / "block.gds")
        logic = {k: v for k, v in masters.items() if v not in s.fillers}
        (work / "pin_order.spice").write_text(vc.library_interfaces(logic))
        save(out / "lvs-request.json", vc.lvs_request(top))
        shutil.copyfile(out / "lvs-request.json", work / "lvs-request.json")
        vc.klt_report("drc", ["--deck", DECK, "--top", top, "block.gds"], work, out)
        vc.klt_report("lvs", ["lvs-request.json"], work, out)
    control = record / top / "unfilled"
    logic, nets_logic = s.logical(top, "project")
    drc_folder(control, top, assemble_and_probe(record, control, top, routed, [s.lef], [s.gds], logic, nets_logic))


def controls(s: Sources, record, mutations):
    """Negative controls chosen from the record's own ctrl data."""
    out = record / "controls/inverted-output"
    out.mkdir(parents=True)
    (out / "as_routed.v").write_text(mutations["inverted_output"]["text"])
    vc.run_proof(out, "ctrl", proof_inputs(s, record, "ctrl", "project", out / "as_routed.v"))
    for name, definition in s.control_defs(mutations).items():
        out = record / "controls" / name
        out.mkdir(parents=True, exist_ok=True)
        broken = out / "ctrl.def"
        broken.write_text(definition)
        masters, nets = s.physical("ctrl", definition)
        assemble_and_probe(record, out, "ctrl", broken, [s.lef, s.fill_lef], [s.gds, s.fill_gds.parent], masters, nets)
        (out / "ctrl.def.gz").write_bytes(gzip.compress(broken.read_bytes(), mtime=0))
        broken.unlink()
    for name, offset in ROW_OFFSETS.items():
        out = record / "controls/flipped-rows" / name
        out.mkdir(parents=True)
        block.stack_rows(s.gds / f"{ROW_CELL}.gds", offset, out / "block.gds")
        vc.klt_report("drc", ["--deck", DECK, "--top", block.ROW_TOP, "block.gds"], out, out)


def build(record, routed, pdk):
    toolchain_pin.check("in the replay environment")
    s = Sources(routed)
    inputs = record / "inputs"
    inputs.mkdir(parents=True)
    for top in s.designs:
        shutil.copyfile(ROOT / "flow/benchmark/designs" / f"{top}.v", inputs / f"{top}_rtl.v")
    for name in (TECH, MAP):
        (inputs / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(pdk / name, inputs / name)
    sources = input_hashes(record, s)
    versions = vc.tool_versions()
    for top in s.designs:
        for leg in LEGS:
            vc.run_proof(record / top / leg, top, proof_inputs(s, record, top, leg, s.run_file(top, leg, "v")))
        physical(s, record, top)
    mutations = s.mutations()
    controls(s, record, mutations)
    summary = {"schema_version": 1, "routed_record": str(routed.relative_to(ROOT)), "designs": s.designs,
               "tools": versions, "sources": sources, "artifacts": hashes(record), "pdk_commit": s.summary["pdk_commit"],
               "controls": control_descriptions(mutations), "results": derive(record, s, versions, mutations)}
    save(record / "verification.json", summary)
    (record / "RECORD.md").write_text(render(summary))


def physical_result(out, top, versions, masters, nets, fillers, rails):
    layout_sha = sha256(out / "block.gds")
    drc, lvs = (vc.klt_result(out, command, top, versions) for command in ("drc", "lvs"))
    require(drc["provenance"]["deck"] == lvs["provenance"]["deck"], f"{top}: DRC/LVS deck identity differs")
    req = vc.lvs_request(top)
    require(load(out / "lvs-request.json") == req and lvs["reference_conversion"]["form"] == req["reference"]["form"]
            and lvs["abstract_cells"] == req["layout"]["abstract_cells"] and lvs["label_layers"] == block.LABELS
            and all(lvs["options"][k] == v for k, v in req["options"].items()), f"{top}: LVS settings differ")
    logic = {k: v for k, v in masters.items() if v not in fillers}
    pin_order, = lvs["provenance"]["pin_order_sources"]
    require(pin_order["sha256"] == hashlib.sha256(vc.library_interfaces(logic).encode()).hexdigest(),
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
        pairs = Counter((net["layout_circuit"], net["layout"], net["reference_circuit"], net["reference"])
                        for net in lvs["net_correspondence"]
                        if net["pin"] and (net["layout_circuit"] == top or net["reference_circuit"] == top.upper()))
        require(pins["layout"] == ports and anchors["anchored_pin_count"] == ports and
                pairs == Counter((top, name, top.upper(), name.upper()) for name in names) and
                {c["cell"]: c["instance_count"] for c in lvs["abstracted_cells"]} == Counter(masters.values()),
                f"{top}: LVS match lacks named ports or placed masters")
    probe, connectivity = pin_result(out, nets)
    supply = rail_nets(probe["islands_by_net"])
    for rail in block.SUPPLIES:
        require(supply[rail]["uncovered"] == 0, f"{top}: {rail} pins without a conductor island")
        require(supply[rail]["nets"] == rails[rail], f"{top}: {rail} reaches {supply[rail]['nets']} nets on "
                f"{rails[rail]} drawn rails")
    wells = load(out / "wells.json")
    require(wells["layout_sha256"] == layout_sha, f"{top}: well count used a different stream")
    klt_nets = {f["pin"]: len(f.get("nets", [])) for f in power["findings"] if f["rule"] == "power.inconsistent_pin_net"}
    require(all(klt_nets.get(rail) == supply[rail]["nets"] for rail in block.SUPPLIES),
            f"{top}: LVS power nets {klt_nets} differ from the probe {supply}")
    d = vc.drc_result(drc, top)
    clean = d["violations"] == 0 and connectivity["status"] == "connected" and lvs["status"] == "match" \
        and wells["untied"] == 0 and wells["islands"] > 0
    return {"status": "pass" if clean else "failing", "block_gds_sha256": layout_sha,
            "logic_instances": len(logic), "fillers": len(masters) - len(logic),
            "pin_connectivity": connectivity, "rails": supply, "drawn_rails": rails, "wells": wells,
            "lvs": {"status": lvs["status"], "anchored_ports": anchors["anchored_pin_count"],
                    "expected_ports": ports, "power_status": power["status"], "power_nets": klt_nets,
                    "power_findings": [{"rule": f["rule"], "pin": f["pin"], "nets": len(f.get("nets", []))}
                                       for f in power["findings"]]},
            "drc": d}


def derive(record, s: Sources, versions, mutations):
    result = {"proofs": {}, "blocks": {}, "unfilled": {}}
    for top in s.designs:
        result["proofs"][top] = {}
        for leg in LEGS:
            proof = vc.proof_result(record / top / leg, top,
                                    proof_inputs(s, record, top, leg, s.run_file(top, leg, "v")), versions["yosys"]["version"])
            require(not proof["unproven"], f"{top}/{leg}: unproven output bits")
            result["proofs"][top][leg] = proof
        filled = s.filled_def(top).read_text()
        masters, nets = s.physical(top, filled)
        model_pins = benchmark.shared.netlist_pins(s.run_file(top, "project", "v").read_text(),
                                                   (s.synth / top / "project/cells_func.v").read_text())
        connected = {term for net, terms in nets.items() if net not in block.SUPPLIES
                     for term in terms if not term.startswith("PIN/")}
        require(connected == model_pins, f"{top}: routed connections differ from the cell signal-pin inventory")
        result["blocks"][top] = physical_result(record / top / "project", top, versions, masters, nets,
                                                s.fillers, s.rails(filled))
        logic, nets_logic = s.logical(top, "project")
        out = record / top / "unfilled"
        probe, _ = pin_result(out, nets_logic)
        d = vc.drc_result(vc.klt_result(out, "drc", top, versions), top)
        rails = rail_nets(probe["islands_by_net"])
        require(d["violations"] > 0 and any(r.startswith("nwell.") for r in d["by_rule"]),
                f"{top}: unfilled control shows no N-well finding")
        require(any(rails[r]["nets"] > result["blocks"][top]["rails"][r]["nets"] for r in block.SUPPLIES),
                f"{top}: unfilled control does not fragment a rail")
        result["unfilled"][top] = {"rails": rails, "drc": d}
    result["controls"] = control_results(record, s, versions, mutations)
    return result


def control_results(record, s, versions, mutations):
    """Recreate the mutations and require the intended failure in each saved probe."""
    inverted = record / "controls/inverted-output"
    require(inverted.joinpath("as_routed.v").read_text() == mutations["inverted_output"]["text"],
            "wrong logic control mutation")
    proof = vc.proof_result(inverted, "ctrl", proof_inputs(s, record, "ctrl", "project", inverted / "as_routed.v"),
                            versions["yosys"]["version"])
    require(proof["unproven"] == [mutations["inverted_output"]["bit"]], "logic control did not disprove the output bit")
    probes = {}
    for name, definition in s.control_defs(mutations).items():
        out = record / "controls" / name
        with gzip.open(out / "ctrl.def.gz", "rt") as stream:
            require(stream.read() == definition, f"{name}: wrong DEF mutation")
        _, expected = s.physical("ctrl", definition)
        probes[name] = pin_result(out, expected)
    _, pins = probes["open-via"]
    _, nets = s.logical("ctrl", "project")
    _, baseline_pins = pin_result(record / "ctrl/unfilled", nets)
    net = mutations["open_via"]["net"]
    require(baseline_pins["status"] == "connected" and set(pins["opens"]) == {net}
            and sorted(sum(pins["opens"][net], [])) == nets[net]
            and pins["shorts"] == baseline_pins["shorts"]
            and pins["uncovered_terminals"] == baseline_pins["uncovered_terminals"]
            and pins["uncovered_rail_pins"] == baseline_pins["uncovered_rail_pins"],
            "physical control did not isolate a terminal of the chosen net")
    short = mutations["rail_short"]
    rail = short["rail"]
    _, before = probes["rail-short/unfilled"]
    probe, after = probes["rail-short"]
    island = probe["islands_by_net"][rail][f"{short['filler']}/{rail}"]
    require(before["status"] == "connected" and after["status"] == "failed" and not after["opens"]
            and after["shorts"] == {str(island): sorted([short["net"], rail])},
            "rail-short control did not short exactly the selected signal to the filler rail after fill")
    rows = {}
    for name, offset in ROW_OFFSETS.items():
        d = vc.drc_result(vc.klt_result(record / "controls/flipped-rows" / name, "drc", block.ROW_TOP, versions),
                          block.ROW_TOP)
        require(d["violations"] == 0, f"flipped-row {name} control is not clean")
        rows[name] = {"offset_dbu": offset, **d}
    return {"inverted_output": proof, "open_via": pins, "flipped_rows": rows,
            "rail_short": {"unfilled": before, "filled": after}}


def render(summary):
    results, tools, spec = summary["results"], summary["tools"], summary["controls"]
    designs = summary["designs"]
    lines = [
        f"# Verification of the filled routes in `{summary['routed_record']}`", "",
        "The reference for each SAT proof is the benchmark RTL. Yosys expanded the final",
        "routed Verilog with the corresponding synthesis record's functional cell models.",
        "Each proof covers one output bit for all input combinations.", "",
        "| Design | Leg | Proven bits | Unproven bits | Transcript |",
        "|---|---|---:|---:|---|",
    ]
    for top in designs:
        for leg in LEGS:
            proof = results["proofs"][top][leg]
            lines.append(f"| {top} | {leg} | {len(proof['proven'])} | {len(proof['unproven'])} | "
                         f"[Yosys]({top}/{leg}/equiv.log) |")
    lines += [
        "", "## Filled project block streams", "",
        "Each stream is the filled DEF with every abstract replaced by its cell GDS.",
        "The probe maps each expected signal terminal, and each VDD and VSS pin of every",
        "logic cell and filler, to the conductor island it reaches. A short puts distinct",
        "nets on one island, a signal touching a rail included. Rails are the distinct",
        "islands each supply reaches against the rails the DEF rows draw. A well is an",
        "N-well island; it is tied when Activ and nSD inside it meet Metal1 through a Cont.", "",
        "| Design | Verdict | Logic cells | Fillers | Signal nets | Checked / expected terminals | Open nets | "
        "Shorted islands | Gate-level LVS | Anchored / expected I/O | VDD nets / rails | VSS nets / rails | "
        "Well islands / untied | Curated DRC findings |",
        "|---|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|",
    ]
    for top in designs:
        b = results["blocks"][top]
        p, lvs, drc, r, w = b["pin_connectivity"], b["lvs"], b["drc"], b["rails"], b["wells"]
        lines.append(f"| [{top}]({top}/project/block.gds) | **{b['status']}** | {b['logic_instances']} | "
                     f"{b['fillers']} | {p['nets']} | [{p['checked_terminals']} / {p['expected_terminals']}]"
                     f"({top}/project/pins.json) | {len(p['opens'])} | {len(p['shorts'])} | "
                     f"[{lvs['status']}]({top}/project/lvs.json.gz) | {lvs['anchored_ports']} / {lvs['expected_ports']} | "
                     f"{r['VDD']['nets']} / {b['drawn_rails']['VDD']} | "
                     f"{r['VSS']['nets']} / {b['drawn_rails']['VSS']} | {w['islands']} / {w['untied']} | "
                     f"[{drc['violations']}]({top}/project/drc.json.gz) |")
    lines += [
        "", "### Curated SG13CMOS5L deck on the filled streams", "",
        "| Rule or coverage | " + " | ".join(designs) + " |", "|---|" + "---:|" * len(designs),
    ]
    counts = [results["blocks"][top]["drc"] for top in designs]
    for rule in sorted(set().union(*(d["by_rule"] for d in counts))):
        lines.append(f"| `{rule}` | " + " | ".join(str(d["by_rule"].get(rule, 0)) for d in counts) + " |")
    for label, key in [("Rules checked", "rules_checked"), ("Rules inapplicable", "rules_inapplicable")]:
        lines.append(f"| {label} | " + " | ".join(str(d[key]) for d in counts) + " |")
    lines += [
        "",
        ("A block with any finding is marked failing whatever the router reported."
         if any(d["violations"] for d in counts) else
         "The three filled placements pass every rule the curated deck checks."),
        "The curated deck covers part of the PDK rules; the PDK runset was not run on these blocks.",
        "The PDK leg has logic proofs only. On both legs OpenRCX read the unfilled routing",
        "database. The reported delays omit coupling between signal wires and filler rails.", "",
        "## Control: the same DEF without fillers", "",
        "| Design | VDD nets / rails | VSS nets / rails | Curated DRC findings | N-well rules |",
        "|---|---:|---:|---:|---|",
    ]
    for top in designs:
        u = results["unfilled"][top]
        wells = ", ".join(f"`{r}` x{u['drc']['by_rule'][r]}" for r in sorted(u["drc"]["by_rule"]) if r.startswith("nwell."))
        lines.append(f"| [{top}]({top}/unfilled/block.gds) | {u['rails']['VDD']['nets']} / {results['blocks'][top]['drawn_rails']['VDD']} | "
                     f"{u['rails']['VSS']['nets']} / {results['blocks'][top]['drawn_rails']['VSS']} | "
                     f"[{u['drc']['violations']}]({top}/unfilled/drc.json.gz) | {wells} |")
    lines += [
        "", "After fill each supply is one net per drawn rail. Without it the rails are cut at",
        "every empty site and the wells of neighbouring cells fall under the N-well rules.",
        "The controls in `layout/fill/controls/` isolate each rule on two cells.",
        "", "## Negative controls", "",
        f"Replacing the inverter `{spec['inverted_output']['instance']}` that drives `ctrl.{spec['inverted_output']['bit']}`",
        "with a buffer produced a SAT counterexample on that bit. The other bits proved.",
        "[Mutated Verilog](controls/inverted-output/as_routed.v) · [SAT transcript](controls/inverted-output/equiv.log)",
        "",
        f"Removing the via `{spec['open_via']['via']}` from net `{spec['open_via']['net']}` split that net's",
        "terminals onto different islands. All its terminals still had conductor geometry,",
        "no short appeared and no terminal was lost.",
        "[Compressed DEF](controls/open-via/ctrl.def.gz) · [Stream](controls/open-via/block.gds) · "
        "[Terminal islands](controls/open-via/pins.json)",
        "",
        f"Adding `{spec['rail_short']['via']}` to `{spec['rail_short']['net']}` put a Metal1 landing",
        "in a gap between rows. The signal stayed connected without a short before fill.",
        f"After fill the probe found exactly one short, to `{spec['rail_short']['rail']}` on",
        f"`{spec['rail_short']['filler']}`. All signal terminals remained covered, with no opens.",
        "",
        "| Via control | DEF | Stream | Terminal islands |",
        "|---|---|---|---|",
        "| Before fill | [DEF](controls/rail-short/unfilled/ctrl.def.gz) | [GDS](controls/rail-short/unfilled/block.gds) "
        "| [Probe](controls/rail-short/unfilled/pins.json) |",
        "| After fill | [DEF](controls/rail-short/ctrl.def.gz) | [GDS](controls/rail-short/block.gds) "
        "| [Probe](controls/rail-short/pins.json) |",
        "",
        "### Flipped rows without routing", "",
        f"Three stacked `{ROW_CELL}` cells share both rails, the outer two flipped as the rows are placed.",
        "With the tap-column cells both offsets are clean; a finding here would be cell geometry.", "",
        "| Row offset | Findings | Evidence |", "|---|---:|---|",
    ]
    for name, row in results["controls"]["flipped_rows"].items():
        lines.append(f"| {row['offset_dbu']} nm | {row['violations']} | "
                     f"[Stream](controls/flipped-rows/{name}/block.gds) · [DRC](controls/flipped-rows/{name}/drc.json.gz) |")
    lines += [
        "", "## Provenance and replay", "",
        f"- {tools['yosys']['version']}.",
        f"- klt {tools['klayout-tools']['version']} at `{tools['klayout-tools']['commit']}`, "
        f"KLayout {tools['klayout']['version']}, Python {tools['python']}.",
        f"- IHP SG13CMOS5L technology LEF and stream layer map at `{summary['pdk_commit']}`.",
        f"- Routed record `{summary['routed_record']}`; every input is cross-checked against its digests.",
        "", "The manifest gives SHA-256 digests for the tools, source files, streams and reports.",
        "[Manifest](verification.json) · [Replay commands](../../README.md#verify-the-filled-routes)", "",
    ]
    return "\n".join(lines)


def check(routed, record):
    summary = load(record / "verification.json")
    artifacts = hashes(record)
    del artifacts["verification.json"]
    artifacts.pop("RECORD.md", None)
    require(summary["schema_version"] == 1 and artifacts == summary["artifacts"], "missing or changed artifacts")
    require(summary["routed_record"] == str(routed.relative_to(ROOT)), "routed record path differs")
    s = Sources(routed)
    require(summary["designs"] == s.designs, "design list differs from the routed record")
    require(input_hashes(record, s) == summary["sources"], "source inputs differ")
    versions = summary["tools"]
    require(summary["pdk_commit"] == s.summary["pdk_commit"] and
            versions["klayout-tools"]["version"] == s.summary["tools"]["klt"], "PDK or klt pin differs")
    for tool, fields in {"yosys": ["binary_sha256", "techmap_sha256"], "klayout": ["record_sha256"],
                         "klayout-tools": ["record_sha256", "launcher_sha256"]}.items():
        require(all(re.fullmatch("[a-f0-9]{64}", versions[tool][key]) for key in fields), f"{tool} digest missing")
    require(versions["yosys"]["version"].startswith("Yosys "), "missing Yosys version")
    mutations = s.mutations()
    require(summary["controls"] == control_descriptions(mutations), "control descriptions differ from the mutations")
    require(summary["results"] == derive(record, s, versions, mutations), "summary disagrees with saved evidence")
    require((record / "RECORD.md").read_text() == render(summary), "RECORD.md differs from the verification results")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--routed", required=True, type=Path, help="filled routed record directory")
    parser.add_argument("--record", required=True, type=Path, help="verification record directory")
    parser.add_argument("--check", action="store_true", help="validate saved evidence using Python's standard library")
    parser.add_argument("--pdk", type=Path, help="ihp-sg13cmos5l variant directory containing technology LEF and layer map")
    args = parser.parse_args(argv)
    routed, record = args.routed.resolve(), args.record.resolve()
    try:
        if args.check:
            check(routed, record)
            print("Verification record checks out")
            return 0
        require(not record.exists(), f"record already exists: {record}")
        pdk = args.pdk or Path(os.environ["PDK_ROOT"]) / "ihp-sg13cmos5l"
        with tempfile.TemporaryDirectory() as tmp:
            staged = Path(tmp) / "record"
            build(staged, routed, pdk.resolve())
            check(routed, staged)
            publish(staged, record)
        print(f"Published {record}")
        return 0
    except (ValueError, OSError, KeyError, TypeError, StopIteration, EOFError, subprocess.CalledProcessError) as error:
        print(f"verify_filled: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
