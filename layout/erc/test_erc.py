"""Offline checks on the supply and body-tie ERC, at its recorded input revision."""

import hashlib
import json
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE.parent))
from census_row import OUTPUT_STAGE_GDS

# Rail inner edges in nm: VSS is centred on y = 0 and VDD on y = row_height.
CHANNEL = (220, 3140)
ORPHAN = {"left": 1150, "bottom": 3140, "right": 1260, "top": 3580}
TIES = ['erc.missing_tie:["nwell_tie"]', 'erc.missing_tie:["substrate_tie"]']
SUBSTRATE = TIES[1]
CONNECTIVITY = TIES + ['erc.net_connectivity:["VDD"]', 'erc.net_connectivity:["VSS"]', "erc.supply_short", "erc.supply_short.substrate"]
CHANNEL_BOX = [-1.0, 0.22, 1000.0, 3.14]


def read(path):
    return json.loads((HERE / path).read_text())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def nets(report):
    return {net["name"]: net for net in report["nets"]}


def findings(report, rule):
    return [f for f in report["erc_findings"] if f["rule"] == rule]


def in_channel(bbox):
    return bbox["bottom"] >= CHANNEL[0] and bbox["top"] <= CHANNEL[1]


class ErcTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sums = (HERE.parent / "drc-lvs/pre-resize.sha256").read_text().splitlines()
        cls.historical = {path: checksum for checksum, path in (line.split() for line in sums)}
        cls.pin = read("../toolchain.json")["klt"]
        cls.spec = json.loads((HERE / "sg13cmos5l-supply.json").read_text())
        cls.names = (HERE / "cells.txt").read_text().splitlines()
        cls.cells = {name: read(f"cells/{name}.json") for name in cls.names}
        cls.row = read("row.json")
        cls.controls = {p.stem: json.loads(p.read_text()) for p in (HERE / "controls").glob("*.json")}
        cls.lvs = {p.stem: json.loads(p.read_text()) for p in (HERE / "controls/lvs").glob("*.json")}
        cls.summary = (HERE / "README.md").read_text()

    def assert_pinned_run(self, report, spec_hash):
        provenance = report["provenance"]
        self.assertEqual(provenance["klt_version"], self.pin["version_reported"])
        self.assertEqual(provenance["spec"]["content_hash"], spec_hash)
        self.assertEqual(provenance["deck"], self.row["provenance"]["deck"])
        self.assertEqual(provenance["deck"]["name"], "sg13cmos5l")
        self.assertIs(report["findings_only"], True)
        self.assertIs(report["antenna_tables_omitted"], True)
        self.assertIsNone(report["pdk"])
        # The antenna half is not checked on this PDK; erc_status is the verdict.
        self.assertEqual(report["status"], "violations" if report["erc_findings"] else "not_checked")
        self.assertEqual(report["erc_finding_count"], len(report["erc_findings"]))
        self.assertEqual(report["coverage"]["checked"], [])
        coverage = report["erc_coverage"]
        self.assertEqual(coverage["skipped"], [])
        self.assertEqual(coverage["inapplicable"], [])
        self.assertIs(coverage["missing_tie_checked"], True)
        for identity in CONNECTIVITY:
            self.assertIn(identity, coverage["checked"])
        self.assertEqual(coverage["checked_by_assertion"], [])
        self.assertEqual(coverage["layers_in_stream_without_declaration"], [])
        for net in nets(report).values():
            self.assertEqual((net["matched_islands"], net["expected_islands"]), (1, 1))
            self.assertEqual(net["roles"], ["metal1"])

    def test_spec_declares_the_config(self):
        config = json.loads((ROOT / "layout/sg13cmos5l-cells.config.json").read_text())["layout"]
        layers = {name: f"{layer[0]}/{layer[1]}" for name, layer in config["layers"].items()}
        gate, metal = self.spec["stackup"]
        self.assertEqual((gate["name"], gate["layer"], gate["role"], gate["active_layer"]), ("gatpoly", layers["gatpoly"], "gate", layers["activ"]))
        self.assertEqual((metal["name"], metal["layer"], metal["label_layer"]), ("metal1", layers["metal1"], layers["metal1_label"]))
        via, = self.spec["vias"]
        self.assertEqual((via["layer"], via["between"]), (layers["cont"], ["gatpoly", "metal1"]))
        self.assertEqual([(net["name"], net["kind"], net["roles"]) for net in self.spec["nets"]], [("VDD", "supply", ["metal1"]), ("VSS", "supply", ["metal1"])])
        # The carve-out is the channel between the rails, from the row geometry.
        half_rail = config["rules"]["rail_width_nm"] / 2 / 1000
        for net in self.spec["nets"]:
            self.assertEqual(net["unlabelled_allowed_boxes"], [CHANNEL_BOX])
            self.assertEqual(CHANNEL_BOX[1], half_rail)
            self.assertAlmostEqual(CHANNEL_BOX[3], config["row_height_nm"] / 1000 - half_rail, places=6)
        self.assertEqual((CHANNEL_BOX[1], CHANNEL_BOX[3]), (CHANNEL[0] / 1000, CHANNEL[1] / 1000))
        well, substrate = self.spec["ties"]
        self.assertEqual((well["well_layer"], well["tap_layer"], well["tap_requires"], well["net"]), (layers["nwell"], layers["activ"], [layers["nsd"]], "VDD"))
        self.assertEqual((substrate["well_layer"], substrate["well_complement_of"], substrate["tap_layer"], substrate["tap_requires"], substrate["net"]), (None, layers["nwell"], layers["activ"], [layers["psd"]], "VSS"))
        for tie in self.spec["ties"]:
            self.assertEqual((tie["connect_to"], tie["through"]), ("metal1", "cont"))
        self.assertNotIn("common_native_substrate", self.spec)
        self.assertIn("erc", self.pin["klt_required_commands"])

    def test_cells(self):
        self.assertEqual(self.names, sorted(set(self.names)))
        self.assertEqual({Path(path).stem for path in self.historical if path.startswith("layout/gds/")}, set(self.names))
        self.assertEqual(len(self.names), 39)
        self.assertEqual({p.stem for p in (HERE / "cells").glob("*.json")}, set(self.names))
        spec_hash = f"sha256:{digest(HERE / 'sg13cmos5l-supply.json')}"
        for name, report in self.cells.items():
            with self.subTest(cell=name):
                self.assertEqual(report["top"], name)
                self.assertEqual(report["file"], {"path": f"layout/gds/{name}.gds", "scope": "repo"})
                self.assertEqual(report["provenance"]["input"]["content_hash"], f"sha256:{self.historical[f'layout/gds/{name}.gds']}")
                self.assert_pinned_run(report, spec_hash)
                self.assertEqual(report["erc_status"], "clean")
                self.assertEqual(report["erc_findings"], [])
                self.assertEqual(report["erc_coverage"]["checked_by_well_assertion"], [SUBSTRATE])
                self.assertEqual([i for i in report["erc_coverage"]["checked"] if i.startswith("erc.floating_gate")], [f'erc.floating_gate:["gate{i}"]' for i in range(report["gate_count"])])
                for net in nets(report).values():
                    # Every unlabelled island lies wholly in the channel carve-out.
                    self.assertEqual(net["unlabelled_islands"], net["unlabelled_allowed_islands"])
                self.assertEqual({x["net"]: (x["boxes"], x["excluded_islands"]) for x in report["provenance"]["net_exclusions"]}, {name: ([CHANNEL_BOX], nets(report)[name]["unlabelled_islands"]) for name in ("VDD", "VSS")})
                raw = nets(report)["VDD"]["unlabelled_islands"]
                self.assertEqual(raw, nets(report)["VSS"]["unlabelled_islands"])
                self.assertIn(
                    f"| `{name}` | [clean](cells/{name}.json) | {report['gate_count']} | 1 / 1 | {raw} → 0 | checked | checked | 0 | — |",
                    self.summary,
                )
        self.assertEqual(sum(r["gate_count"] for r in self.cells.values()), 127)
        self.assertEqual(sum(nets(r)["VDD"]["unlabelled_islands"] for r in self.cells.values()), 67)
        self.assertEqual(sum(r["provenance"]["label_layers"][0]["label_text_count"] for r in self.cells.values()), 244)

    def test_row(self):
        row = self.row
        self.assertEqual((row["top"], row["file"]), ("row", {"path": None, "scope": "external"}))
        self.assert_pinned_run(row, f"sha256:{digest(HERE / 'sg13cmos5l-supply.json')}")
        self.assertEqual(row["erc_status"], "violations")
        self.assertEqual(row["erc_coverage"]["checked_by_well_assertion"], [SUBSTRATE])
        # One run over the same cells: every gate, label and unlabelled bar is there.
        self.assertEqual(row["gate_count"], sum(r["gate_count"] for r in self.cells.values()))
        self.assertEqual(row["provenance"]["label_layers"], [{"name": "metal1", "label_layer": "8/25", "label_text_count": 244}])
        for net in nets(row).values():
            self.assertEqual((net["unlabelled_islands"], net["unlabelled_allowed_islands"]), (67, 67))
            self.assertTrue(in_channel(net["unlabelled_bbox"]))
        self.assertEqual({(x["net"], x["excluded_islands"]) for x in row["provenance"]["net_exclusions"]}, {("VDD", 67), ("VSS", 67)})
        # The only findings are four 20 nm substrate strips along the row's top edge.
        strips = findings(row, "erc.missing_tie")
        self.assertEqual(row["erc_finding_count"], len(strips))
        self.assertEqual(len(strips), 4)
        for strip in strips:
            self.assertEqual((strip["net"], strip["layer"]), ("VSS", "substrate_tie"))
            self.assertEqual((strip["bbox"]["bottom"], strip["bbox"]["top"]), (3820, 3840))
        self.assertEqual([(s["bbox"]["left"], s["bbox"]["right"]) for s in strips], [(-40, 29780), (39520, 175520), (202480, 219620), (245740, 271780)])
        self.assertEqual(row["provenance"]["substrate_bodies"], [{"kind": "substrate", "id": "vsubs", "ties": ["substrate_tie"]}, {"kind": "well", "id": "-40,1600,271780,3840", "ties": ["nwell_tie"]}])
        self.assertIn("| `row` | [violations](row.json) | 127 | 1 / 1 | 67 → 0 | checked | checked | 4 | `erc.missing_tie` ×4 |", self.summary)

    def test_missing_well_tap_control(self):
        intact, control = self.cells["s5l_inv_1"], self.controls["s5l_inv_1.no-well-tap"]
        self.assertEqual(control["top"], "s5l_inv_1")
        self.assertEqual(control["provenance"]["spec"], intact["provenance"]["spec"])
        self.assertNotEqual(control["provenance"]["input"], intact["provenance"]["input"])
        self.assert_pinned_run(control, intact["provenance"]["spec"]["content_hash"])
        self.assertEqual(control["erc_coverage"], intact["erc_coverage"])
        self.assertEqual(control["erc_status"], "violations")
        self.assertEqual([(f["rule"], f["net"], f["layer"], f["bbox"]) for f in control["erc_findings"]], [("erc.missing_tie", "VDD", "nwell_tie", {"left": -40, "bottom": 1600, "right": 1300, "top": 3820})])
        self.assertEqual(control["erc_findings"][0]["description"], "well/tub tap is not connected to declared net 'VDD'")
        self.assertEqual([b["ties"] for b in control["provenance"]["substrate_bodies"]], [["substrate_tie"], []])
        self.assertEqual(intact["provenance"]["substrate_bodies"][1]["ties"], ["nwell_tie"])
        self.assertEqual(findings(intact, "erc.missing_tie"), [])

    def test_cut_vdd_control(self):
        intact, control = self.cells["s5l_inv_1"], self.controls["s5l_inv_1.cut-vdd"]
        self.assertEqual(control["provenance"]["spec"], intact["provenance"]["spec"])
        self.assertNotEqual(control["provenance"]["input"], intact["provenance"]["input"])
        self.assert_pinned_run(control, intact["provenance"]["spec"]["content_hash"])
        self.assertEqual(control["erc_coverage"], intact["erc_coverage"])
        self.assertEqual(control["erc_status"], "violations")
        # One labelled island, one unlabelled orphan in the VDD rail track, reported once per claimant of metal1.
        for net in nets(control).values():
            self.assertEqual((net["matched_islands"], net["unlabelled_islands"], net["unlabelled_allowed_islands"]), (1, 1, 0))
            self.assertEqual(net["unlabelled_bbox"], ORPHAN)
        self.assertFalse(in_channel(ORPHAN))
        orphaned = findings(control, "erc.unlabelled_conductor")
        self.assertEqual(control["erc_finding_count"], 2)
        self.assertEqual([f["net"] for f in orphaned], ["VDD", "VSS"])
        for finding in orphaned:
            self.assertEqual((finding["layer"], finding["bbox"]), ("metal1", ORPHAN))
            self.assertEqual([(i["kind"], i["layer"], i["shape_count"]) for i in finding["islands"]], [("floating", "metal1", 1)])
        self.assertEqual(findings(intact, "erc.unlabelled_conductor"), [])
        self.assertEqual(control["provenance"]["substrate_bodies"], intact["provenance"]["substrate_bodies"])

    def test_row_controls(self):
        ungated, enclosing = self.controls["row.ungated"], self.controls["row.enclosing-substrate"]
        for control in (ungated, enclosing):
            self.assertEqual((control["top"], control["file"]), ("row", {"path": None, "scope": "external"}))
            # The same row stream; only the spec differs.
            self.assertEqual(control["provenance"]["input"], self.row["provenance"]["input"])
            self.assertNotEqual(control["provenance"]["spec"], self.row["provenance"]["spec"])
            self.assertEqual(control["erc_coverage"]["checked"], self.row["erc_coverage"]["checked"])

        # Without the carve-out every unlabelled bar gates: all are single Metal1 shapes in the channel.
        self.assertEqual(findings(ungated, "erc.missing_tie"), findings(self.row, "erc.missing_tie"))
        self.assertEqual(ungated["erc_status"], "violations")
        self.assertEqual(ungated["erc_finding_count"], 6)
        self.assertEqual(ungated["provenance"]["net_exclusions"], [])
        bars = [island for finding in findings(ungated, "erc.unlabelled_conductor") for island in finding["islands"]]
        self.assertEqual([f["net"] for f in findings(ungated, "erc.unlabelled_conductor")], ["VDD", "VSS"])
        self.assertEqual(len(bars), 2 * 67)
        for net in nets(ungated).values():
            self.assertEqual((net["unlabelled_islands"], net["unlabelled_allowed_islands"]), (67, 0))
        self.assertEqual({(i["kind"], i["layer"], i["shape_count"], i["bbox"]["top"] - i["bbox"]["bottom"]) for i in bars}, {("floating", "metal1", 1, 160)})
        self.assertEqual({(i["bbox"]["left"], i["bbox"]["bottom"], i["bbox"]["right"], i["bbox"]["top"]) for i in bars[:67]}, {(i["bbox"]["left"], i["bbox"]["bottom"], i["bbox"]["right"], i["bbox"]["top"]) for i in bars[67:]})
        self.assertTrue(all(in_channel(i["bbox"]) for i in bars))

        # Asserting the substrate continues around the row joins the strips to the tapped body.
        self.assertEqual(enclosing["erc_status"], "clean")
        self.assertEqual(enclosing["erc_findings"], [])
        self.assertEqual(enclosing["nets"], self.row["nets"])
        self.assertEqual(enclosing["erc_coverage"]["skipped"], [])
        self.assertEqual(enclosing["erc_coverage"]["checked_by_well_assertion"], [SUBSTRATE])
        coverage, = enclosing["erc_coverage"]["well_assertion_coverage"]
        self.assertEqual((coverage["id"], coverage["tap_layer"], coverage["uncovered_tap_area_um2"], coverage["uncovered_tap_fraction"]), (SUBSTRATE, "1/0", 0.0, 0.0))
        # Every Activ shape outside the wells: the 39 substrate taps and the NMOS diffusion.
        self.assertEqual(coverage["drawn_tap_area_um2"], 201.2556)
        self.assertTrue(0 < coverage["extent_uncovered_fraction"] < 1)
        # The summary quotes the fraction the committed report carries.
        self.assertIn(f"`extent_uncovered_fraction` `{coverage['extent_uncovered_fraction']}`", self.summary)
        self.assertEqual(self.row["erc_coverage"]["well_assertion_coverage"], [])

    def test_bars_are_internal_nets(self):
        record = read("controls/row.bar-nets.json")
        bars = record["bars"]
        self.assertEqual(record["provenance"]["klt_version"], self.pin["version_reported"])
        self.assertEqual(record["provenance"]["deck"], self.row["provenance"]["deck"])
        self.assertEqual(record["layout_sha256"], {bar["cell"]: self.historical[f"layout/gds/{bar['cell']}.gds"] for bar in bars})
        # One probe for every island the ungated control lists, in its own cell.
        self.assertEqual(len(bars), 67)
        for name, report in self.cells.items():
            self.assertEqual(sum(bar["cell"] == name for bar in bars), nets(report)["VDD"]["unlabelled_islands"], name)
        for bar in bars:
            with self.subTest(cell=bar["cell"], probe=bar["probe_um"]):
                self.assertTrue(in_channel(bar["cell_bbox_nm"]))
                self.assertEqual((bar["pin"], bar["label_count"]), (False, 0))
                self.assertNotIn(bar["net"], ("VDD", "VSS", "vsubs"))
                self.assertGreater(bar["device_count"], 0)

    def test_lvs_body_net_controls(self):
        self.assertEqual(set(self.lvs), {"metal0", "metal1"})
        good, bad = self.lvs["metal0"], self.lvs["metal1"]
        self.assertEqual(bad, read("../drc-lvs/lvs/s5l_inv_1.json"))
        for name in self.names:
            with self.subTest(cell=name):
                census = read(f"../drc-lvs/lvs/{name}.json")
                self.assertEqual(census["label_layers"], bad["label_layers"])
                self.assertEqual(census["body_verification"]["status"], "unverified")
                self.assertEqual(census["category_counts"], bad["category_counts"])
        self.assertEqual((good["label_layers"], bad["label_layers"]), ({"metal0": [8, 25]}, {"metal1": [8, 25]}))
        for report in (good, bad):
            self.assertEqual(report["status"], "match")
            self.assertEqual(report["layout"], {"path": "layout/gds/s5l_inv_1.gds", "scope": "repo"})
            self.assertEqual(report["environment"]["layout_sha256"], self.historical["layout/gds/s5l_inv_1.gds"])
            self.assertEqual(report["environment"]["reference_sha256"], self.historical["design/netlists/s5l_inv_1.spice"])
            self.assertEqual(report["provenance"]["klt_version"], self.pin["version_reported"])
            self.assertEqual(report["provenance"]["deck"], self.row["provenance"]["deck"])
            self.assertIs(report["options"]["combine_devices"], True)
        # Only the label role differs between the two requests.
        for key in ("layout", "reference", "reference_top", "top", "options", "environment", "provenance", "power_connectivity", "device_parameter_coverage"):
            self.assertEqual(good[key], bad[key])
        self.assertEqual(good["body_verification"]["status"], "verified")
        self.assertEqual(good["body_verification"]["findings"], [])
        self.assertEqual((good["category_counts"], good["mismatch_count"], good["counts"]["pins"]), ({}, 0, {"layout": 4, "reference": 4, "matched": 4}))
        self.assertEqual(good["pin_set_difference"]["deck_synthesized_layout_pins"], [])
        self.assertEqual(bad["body_verification"]["status"], "unverified")
        self.assertEqual(bad["body_verification"]["findings"], [{"class": "nfet", "device_count": 1}, {"class": "pfet", "device_count": 1}])
        self.assertEqual((bad["category_counts"], bad["counts"]["pins"]), ({"device.body_unverified": 2}, {"layout": 1, "reference": 4, "matched": 4}))
        self.assertEqual(bad["pin_set_difference"]["deck_synthesized_layout_pins"], ["vsubs"])
        self.assertEqual(bad["pin_set_difference"]["reference_only_pins"], ["A", "VDD", "VSS", "Y"])

    def test_output_stage_records(self):
        directory = HERE / "output-stage"
        cells = ("s5l_nand3_1", "s5l_nand3b_1", "s5l_nand4_1")
        paths = {"row.json", "controls/row.ungated.json", "controls/row.enclosing-substrate.json",
                 "controls/row.bar-nets.json", *(f"cells/{name}.json" for name in cells)}
        self.assertEqual({str(p.relative_to(directory)) for p in directory.rglob("*.json")}, paths)
        for path in paths:
            with self.subTest(report=path):
                self.assertIn(f"](output-stage/{path})", self.summary)
                self.assertNotEqual((directory / path).read_bytes(), (HERE / path).read_bytes())

        for name in cells:
            report = read(f"output-stage/cells/{name}.json")
            self.assertEqual(report["top"], name)
            self.assert_pinned_run(report, self.cells[name]["provenance"]["spec"]["content_hash"])
            self.assertEqual(report["provenance"]["input"]["content_hash"], f"sha256:{digest(ROOT / OUTPUT_STAGE_GDS / f'{name}.gds')}")
            self.assertEqual((report["erc_status"], report["erc_findings"]), ("clean", []))

        row = read("output-stage/row.json")
        self.assertEqual(row["erc_status"], "violations")
        self.assertEqual(row["erc_findings"], self.row["erc_findings"])
        self.assertNotEqual(row["provenance"]["input"], self.row["provenance"]["input"])
        for control in ("row.ungated", "row.enclosing-substrate"):
            report = read(f"output-stage/controls/{control}.json")
            self.assertEqual(report["provenance"]["input"], row["provenance"]["input"])
            self.assertEqual(report["erc_status"], self.controls[control]["erc_status"])
        bars = read("output-stage/controls/row.bar-nets.json")
        self.assertEqual(bars["layout_sha256"], {name: digest(ROOT / OUTPUT_STAGE_GDS / f"{name}.gds")
                                                 for name in {bar["cell"] for bar in bars["bars"]}})

    def test_tap_column_substrate_controls(self):
        directory = HERE / "tap-column"
        spec_hash = f"sha256:{digest(HERE / 'sg13cmos5l-supply.json')}"
        for name in self.names + ["row"]:
            with self.subTest(name=name):
                if name == "row":
                    report = read("tap-column/row.json")
                    control = read("tap-column/controls/row.enclosing-substrate.json")
                    self.assertEqual(report["gate_count"], 127)
                else:
                    report = read(f"tap-column/cells/{name}.json")
                    control = read(f"tap-column/controls/enclosing-substrate/{name}.json")
                    gds = ROOT / f"layout/gds/{name}.gds"
                    self.assertEqual(report["provenance"]["input"]["content_hash"], f"sha256:{digest(gds)}")
                self.assertEqual(report["top"], name)
                self.assert_pinned_run(report, spec_hash)
                self.assertEqual(report["erc_status"], "violations")
                finding, = report["erc_findings"]
                self.assertEqual((finding["rule"], finding["layer"], finding["net"]),
                                 ("erc.missing_tie", "substrate_tie", "VSS"))
                self.assertEqual((finding["bbox"]["bottom"], finding["bbox"]["top"]), (3360, 3580))
                self.assertEqual(control["provenance"]["input"], report["provenance"]["input"])
                variant = control["provenance"]["spec"]["content_hash"]
                self.assertNotEqual(variant, spec_hash)
                self.assert_pinned_run(control, variant)
                self.assertEqual((control["erc_status"], control["erc_findings"]), ("clean", []))
                coverage, = control["erc_coverage"]["well_assertion_coverage"]
                self.assertEqual((coverage["id"], coverage["uncovered_tap_area_um2"]), (SUBSTRATE, 0))
        self.assertEqual({p.stem for p in (directory / "cells").glob("*.json")}, set(self.names))
        broken = read("tap-column/controls/s5l_inv_1.no-well-tap.json")
        self.assertEqual({f["layer"] for f in findings(broken, "erc.missing_tie")}, {"nwell_tie", "substrate_tie"})
        cut = read("tap-column/controls/s5l_inv_1.cut-vdd.json")
        self.assertEqual({f["net"] for f in findings(cut, "erc.unlabelled_conductor")}, {"VDD", "VSS"})
        bars = read("tap-column/controls/row.bar-nets.json")
        self.assertEqual(len(bars["bars"]), 67)
        self.assertEqual(bars["layout_sha256"], {name: digest(ROOT / f"layout/gds/{name}.gds")
                                                 for name in {bar["cell"] for bar in bars["bars"]}})

    def test_summary(self):
        self.assertEqual(self.summary.count("| `s5l_"), 39)
        for fact in (
            "`erc_status` `clean`",
            "klt 0.10.9",
            "`missing_tie_checked` is `true`",
            "`erc.supply_short.substrate`",
            "label_text_count` `244`",
            "`body_verification` `verified`",
        ):
            self.assertIn(fact, self.summary)
        for path in ("cells/s5l_inv_1.json", "row.json", "controls/s5l_inv_1.no-well-tap.json", "controls/s5l_inv_1.cut-vdd.json", "controls/row.ungated.json", "controls/row.enclosing-substrate.json", "controls/row.bar-nets.json", "controls/lvs/metal0.json", "controls/lvs/metal1.json", "sg13cmos5l-supply.json", "erc.py", "run.sh", "test_erc.py"):
            self.assertIn(f"]({path})", self.summary)


if __name__ == "__main__":
    unittest.main()
