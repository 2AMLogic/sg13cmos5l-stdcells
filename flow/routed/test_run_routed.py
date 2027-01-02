"""PDK-free tests of the routed comparison (issue #362)."""

import gzip
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("run_routed", HERE / "run_routed.py")
routed = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(routed)
VERIFY_SPEC = importlib.util.spec_from_file_location("verify_clocked", HERE / "verify_clocked.py")
verify = importlib.util.module_from_spec(VERIFY_SPEC)
VERIFY_SPEC.loader.exec_module(verify)
FILLED_SPEC = importlib.util.spec_from_file_location("verify_filled", HERE / "verify_filled.py")
verify_filled = importlib.util.module_from_spec(FILLED_SPEC)
FILLED_SPEC.loader.exec_module(verify_filled)
RECORDS = sorted((HERE / "records").iterdir())
VERIFICATIONS = HERE / "verification"
BASELINE = HERE / "records/20261228-9e674fe"
CLOCKED = HERE / "records/20261231-8d1ba95"
FILLED = HERE / "records/20270101-22e3d6c"
VERIFIED = VERIFICATIONS / "20270101-22e3d6c"
RESIZED = HERE / "records/20270102-bac954e"


class Fill(unittest.TestCase):
    """The post-route fill of a routed DEF (decision record 0015)."""

    HEAD = ("VERSION 5.8 ;\nDESIGN t ;\nUNITS DISTANCE MICRONS 1000 ;\nDIEAREA ( 0 0 ) ( 8400 10080 ) ;\n"
            "ROW ROW_0 S 420 0 N DO 20 BY 1 STEP 420 0 ;\nROW ROW_1 S 420 3360 FS DO 20 BY 1 STEP 420 0 ;\n"
            "ROW ROW_2 S 420 6720 N DO 20 BY 1 STEP 420 0 ;\n"
            "TRACKS X 480 DO 17 STEP 480 LAYER Metal2 ;\n")
    COMPONENTS = ("COMPONENTS 3 ;\n    - a big + PLACED ( 420 0 ) N ;\n    - b small + PLACED ( 4620 0 ) N ;\n"
                  "    - c small + PLACED ( 1260 3360 ) FS ;\n")
    TAIL = "END COMPONENTS\nPINS 0 ;\nNETS 1 ;\n    - n ( a A ) ( b Y ) + ROUTED Metal2 ( 0 0 ) ( 100 100 ) ;\nEND NETS\nEND DESIGN\n"
    WIDTHS = {"big": 1680, "small": 840, "f4": 1680, "f2": 840, "f1": 420}
    FILLERS = ["f4", "f2", "f1"]

    def test_fills_widest_first_and_leaves_a_row_without_logic_empty(self):
        text, counts = routed.fill.fill_def(self.HEAD + self.COMPONENTS + self.TAIL, self.WIDTHS, self.FILLERS)
        added = [line for line in text.splitlines() if "FILLER_" in line]
        # `a` holds sites 0-3 and `b` sites 10-11 of ROW_0 (origin x = 420): 6 free sites then 8.
        # `c` holds sites 2-3 of ROW_1; ROW_2 holds no logic cell and stays empty.
        self.assertEqual(added, [
            "   - FILLER_ROW_0_4 f4 + PLACED ( 2100 0 ) N ;",
            "   - FILLER_ROW_0_8 f2 + PLACED ( 3780 0 ) N ;",
            "   - FILLER_ROW_0_12 f4 + PLACED ( 5460 0 ) N ;",
            "   - FILLER_ROW_0_16 f4 + PLACED ( 7140 0 ) N ;",
            "   - FILLER_ROW_1_0 f2 + PLACED ( 420 3360 ) FS ;",
            "   - FILLER_ROW_1_4 f4 + PLACED ( 2100 3360 ) FS ;",
            "   - FILLER_ROW_1_8 f4 + PLACED ( 3780 3360 ) FS ;",
            "   - FILLER_ROW_1_12 f4 + PLACED ( 5460 3360 ) FS ;",
            "   - FILLER_ROW_1_16 f4 + PLACED ( 7140 3360 ) FS ;",
        ])
        self.assertEqual(counts, {
            "rows": 3, "site_width_um": 0.42, "sites": 60, "logic_instances": 3, "empty_sites": 52,
            "fill_instances_by_type": {"f4": 7, "f2": 2, "f1": 0}, "fill_sites": 32, "remaining_empty_sites": 20,
            "rows_without_logic": ["ROW_2"]})
        self.assertIn("COMPONENTS 12 ;\n    - a big + PLACED ( 420 0 ) N ;\n", text)
        self.assertTrue(text.startswith(self.HEAD))
        self.assertTrue(text.endswith("END COMPONENTS\n" + self.TAIL[len("END COMPONENTS\n"):]))
        # Filling a filled DEF adds nothing: the result is a fixed point.
        again, again_counts = routed.fill.fill_def(text, self.WIDTHS, self.FILLERS)
        self.assertEqual((again, again_counts["fill_sites"]), (text, 0))

    def test_rejects_a_def_it_cannot_fill(self):
        fill = routed.fill.fill_def
        good = self.HEAD + self.COMPONENTS + self.TAIL
        with self.assertRaisesRegex(ValueError, "off the site grid"):
            fill(good.replace("( 4620 0 )", "( 4621 0 )"), self.WIDTHS, self.FILLERS)
        with self.assertRaisesRegex(ValueError, "outside the LEF"):
            fill(good.replace("small + PLACED ( 1260", "other + PLACED ( 1260"), self.WIDTHS, self.FILLERS)
        with self.assertRaisesRegex(ValueError, "overlaps"):
            fill(good.replace("( 4620 0 )", "( 1260 0 )"), self.WIDTHS, self.FILLERS)
        with self.assertRaisesRegex(ValueError, "leaves its row"):
            fill(good.replace("( 4620 0 )", "( 8400 0 )"), self.WIDTHS, self.FILLERS)
        with self.assertRaisesRegex(ValueError, "not a multiple of the 420 site"):
            fill(good, {**self.WIDTHS, "small": 1000}, self.FILLERS)
        with self.assertRaisesRegex(ValueError, "widest first"):
            fill(good, self.WIDTHS, ["f1", "f2", "f4"])
        with self.assertRaisesRegex(ValueError, "no filler fits"):
            fill(good, self.WIDTHS, ["f4"])
        with self.assertRaisesRegex(ValueError, "header disagrees"):
            fill(self.HEAD + self.COMPONENTS.replace("COMPONENTS 3", "COMPONENTS 4") + self.TAIL,
                 self.WIDTHS, self.FILLERS)
        with self.assertRaisesRegex(ValueError, "not placed"):
            fill(self.HEAD + "COMPONENTS 1 ;\n    - a big + UNPLACED ;\n" + self.TAIL, self.WIDTHS, self.FILLERS)

    def test_lef_dimensions_must_be_positive_whole_database_units(self):
        with tempfile.TemporaryDirectory() as tmp:
            lef = Path(tmp) / "fill.lef"
            for size in ("0 BY 3.36", "0.42 BY 0", "0.4201 BY 3.36", "0.42 BY 3.3601", "1e-4 BY 3.36",
                         "0.4200000000000000000000000000001 BY 3.36"):
                with self.subTest(size=size), self.assertRaisesRegex(ValueError, "positive whole database units"):
                    lef.write_text(f"MACRO f1\n  SIZE {size} ;\nEND f1\n")
                    routed.fill.lef_sizes(lef)

    def test_site_counts_cannot_be_zero_or_negative(self):
        for width in (0, -420):
            with self.subTest(width=width), self.assertRaisesRegex(ValueError, "positive"):
                routed.fill.sites(width, 420)
        with self.assertRaisesRegex(ValueError, "positive"):
            routed.fill.fill_def(self.HEAD.replace("STEP 420", "STEP 0") + self.COMPONENTS + self.TAIL,
                                 self.WIDTHS, self.FILLERS)


class Derivation(unittest.TestCase):
    def test_staging_changes_only_direct_cell_areas(self):
        with tempfile.TemporaryDirectory() as tmp:
            lib, lef = Path(tmp) / "tt.lib", Path(tmp) / "cells.lef"
            original = b'''library (test) {
  /* cell (fake) { area : 7; } */
  cell (A) {
    comment : "area : 8; }";
    pin (Y) { area : 9; }
  }
  cell ("B") { area /* measured */ : /* estimate */ 0.5 /* um2 */; }
  cell /* resized */ (C) {
    area // estimated
      :0;
  }
  cell (MUX4) { pin (Y) { function : "A"; } }
}
'''
            lib.write_bytes(original)
            lef.write_text("SITE test\n  SIZE 100 BY 100 ;\nEND test\n"
                           "MACRO A\n  SIZE 0.420 BY 3.360 ;\nEND A\n"
                           "MACRO B\n  SIZE .840 BY 336e-2 ;\nEND B\n"
                           "MACRO C\n  SIZE 1.26 BY 3.36 ;\nEND C\n")
            expected = (original.replace(b"cell (A) {", b"cell (A) {\n    area : 1.4112;")
                        .replace(b"0.5 /* um2 */", b"2.8224 /* um2 */")
                        .replace(b":0;", b":4.2336;"))
            for _ in range(2):
                self.assertEqual(routed.liberty_with_areas(lib, lef, {"A", "B", "C"}), expected)
            self.assertEqual(lib.read_bytes(), original)
            lib.write_bytes(expected)
            self.assertEqual(routed.liberty_with_areas(lib, lef, {"A", "B", "C"}), expected)

    def test_commented_area_still_counts_as_a_duplicate(self):
        with tempfile.TemporaryDirectory() as tmp:
            lib, lef = Path(tmp) / "tt.lib", Path(tmp) / "cells.lef"
            lib.write_text("library (test) { cell (A) { area /* measured */ : 0; area : 1; } }")
            lef.write_text("MACRO A\nSIZE 1 BY 2 ;\nEND A\n")
            with self.assertRaisesRegex(ValueError, "duplicate area for A"):
                routed.liberty_with_areas(lib, lef, {"A"})

    def test_missing_or_invalid_eligible_footprint_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            lib, lef = Path(tmp) / "tt.lib", Path(tmp) / "cells.lef"
            lib.write_text("library (test) { cell (A) {} }")
            for macro in ("", "MACRO A\nEND A", "MACRO A\nSIZE 1 BY 0 ;\nEND A",
                          "MACRO A\nSIZE -1 BY 2 ;\nEND A", "MACRO A\nSIZE NaN BY 1 ;\nEND A",
                          "MACRO A\nSIZE 1 BY 2 ;\nSIZE 2 BY 1 ;\nEND A"):
                with self.subTest(macro=macro), self.assertRaises(ValueError):
                    lef.write_text(macro)
                    routed.liberty_with_areas(lib, lef, {"A"})

    def test_census_counts_cells_and_ignores_declarations(self):
        netlist = """module top (a, \\y[0] );
 input a;
 output \\y[0] ;
 wire n1;
 assign n2 = n1;
 s5l_inv_1 _1_ (.A(a),
    .Y(n1));
 s5l_inv_1 \\u.x[0]  (.A(n1), .Y(\\y[0] ));
 buf_9 extra (.A(a));
endmodule
"""
        self.assertEqual(routed.instances(netlist), {"s5l_inv_1": 2, "buf_9": 1})

    def test_missing_figure_is_not_a_zero_ratio(self):
        runs = {"d": {"project": {"delay_ns": None}, "pdk_restricted": {"delay_ns": 1.0}}}
        table = routed.ratios(runs, {"d": {"area": 2.0, "delay": 0.5}})["d"]
        self.assertIsNone(table["delay"])
        self.assertIsNone(table["core_area"])
        self.assertEqual(routed.cell(table["delay"], "x"), "missing")

    def test_signal_net_census_ignores_single_pins_and_power(self):
        definition = """
NETS 4 ;
 - a ( PIN a ) ( u A ) + USE SIGNAL
   + ROUTED Metal2 ( 1 2 ) ( 3 4 ) ;
 - b ( u Y ) ( v A ) + USE SIGNAL ;
 - c ( v Y ) + USE SIGNAL ;
 - vdd ( u VDD ) ( v VDD ) + USE POWER ;
END NETS
"""
        self.assertEqual(routed.signal_nets(definition), (2, ["b"], False))

    def test_only_one_writer_can_publish(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            destination = root / "published"
            stages = [root / name / "record" for name in ("first", "second")]
            for stage in stages:
                stage.mkdir(parents=True)
                (stage / "evidence").write_text(stage.parent.name)
            # Force both writers past the existence check before either rename.
            barrier = threading.Barrier(2, timeout=5)
            rename = Path.rename

            def simultaneous_rename(stage, target):
                barrier.wait()
                return rename(stage, target)

            with patch.object(Path, "rename", simultaneous_rename), ThreadPoolExecutor(2) as pool:
                futures = [pool.submit(routed.publish, stage, destination) for stage in stages]
                winners = [stage for stage, future in zip(stages, futures) if future.exception() is None]
            self.assertEqual(len(winners), 1)
            self.assertEqual(list(destination.iterdir()), [destination / "evidence"])
            self.assertEqual((destination / "evidence").read_text(), winners[0].parent.name)


class CommittedRecords(unittest.TestCase):
    def test_every_record_checks(self):
        self.assertTrue(RECORDS)
        for record in RECORDS:
            self.assertEqual(routed.check_record(record), [], record.name)
        self.assertIn(FILLED, RECORDS)

    def test_derive_loads_each_response_once(self):
        for record in RECORDS:
            with self.subTest(record=record.name), patch.object(routed, "load", wraps=routed.load) as load:
                routed.derive(record)
                paths = [call.args[0] for call in load.call_args_list]
                self.assertCountEqual([p for p in paths if p.name == "response.json"], record.rglob("response.json"))

    def test_failed_route_and_accepted_spef_probe_keep_their_own_results(self):
        record = self.copy()
        main = record / "add16/project/response.json"
        probe = record / "post_route_spef_probe/project/response.json"
        accepted = {**routed.load(main), "spef_sta": {"status": "ok"}}
        probe.write_text(json.dumps(accepted))
        message = "route failed -- openroad invocation: test"
        main.write_text(json.dumps({"error": {"message": message}}))

        summary = routed.derive(record)
        self.assertEqual(summary["runs"]["add16"]["project"], {"status": "failed", "message": message})
        self.assertEqual(summary["post_route_spef_probe"]["project"], 'accepted; spef_sta = {"status": "ok"}')

    def test_filled_record_and_its_verification_check(self):
        for record in (FILLED, RESIZED):
            with self.subTest(record=record.name):
                self.check_filled(record, VERIFICATIONS / record.name)

    def check_filled(self, record, verification):
        summary = routed.load(record / "routed.json")
        self.assertEqual(summary["report_version"], 5 if record == RESIZED else 4)
        self.assertEqual(summary["fill_cells"], {"project": ["s5l_fill_1"],
                                                "pdk_restricted": ["sg13cmos5l_fill_8", "sg13cmos5l_fill_4",
                                                                   "sg13cmos5l_fill_2", "sg13cmos5l_fill_1"]})
        for design, legs in summary["runs"].items():
            for leg, run in legs.items():
                self.assertEqual(run["status"], "routed")
                self.assertEqual(run["fill"]["remaining_empty_sites"], 0)
                self.assertEqual(run["fill"]["empty_sites"], run["fill"]["fill_sites"])
                self.assertEqual(run["fill"]["rows_without_logic"], [])
        self.assertEqual(verify_filled.check(record, verification), None)
        verified = routed.load(verification / "verification.json")
        for design, block in verified["results"]["blocks"].items():
            self.assertEqual(block["status"], "pass", design)
            self.assertEqual(block["drc"]["violations"], 0)
            self.assertEqual(block["wells"]["untied"], 0)
            for rail in ("VDD", "VSS"):
                self.assertEqual(block["rails"][rail]["nets"], block["drawn_rails"][rail])
            unfilled = verified["results"]["unfilled"][design]
            self.assertGreater(unfilled["drc"]["violations"], 0)
            self.assertTrue(any(rule.startswith("nwell.") for rule in unfilled["drc"]["by_rule"]))
            self.assertGreater(unfilled["rails"]["VDD"]["nets"], block["rails"]["VDD"]["nets"])
        self.assertEqual(verified["controls"]["inverted_output"]["bit"], "flags[0]")
        short = verified["results"]["controls"]["rail_short"]
        self.assertEqual(short["unfilled"]["status"], "connected")
        self.assertEqual(short["filled"]["status"], "failed")
        self.assertEqual(short["filled"]["opens"], {})
        self.assertEqual(list(short["filled"]["shorts"].values()),
                         [["VDD", verified["controls"]["rail_short"]["net"]]])

    def test_rail_short_must_reach_the_selected_filler_even_after_rehashing(self):
        record = self.copy(VERIFIED)
        summary = routed.load(record / "verification.json")
        short = summary["controls"]["rail_short"]
        name = "controls/rail-short/pins.json"
        report = routed.load(record / name)
        # Keep the same signal-to-supply short, but move the target filler pin to another rail.
        supply = report["islands_by_net"][short["rail"]]
        pin = f"{short['filler']}/{short['rail']}"
        supply[pin] = next(island for island in supply.values() if island != supply[pin])
        verify_filled.save(record / name, report)
        summary["artifacts"][name] = routed.sha256(record / name)
        verify_filled.save(record / "verification.json", summary)
        with self.assertRaisesRegex(ValueError, "rail-short control"):
            verify_filled.check(FILLED, record)

    def test_filled_verification_detects_a_changed_artifact(self):
        record = self.copy(VERIFIED)
        pins = record / "ctrl/project/pins.json"
        data = json.loads(pins.read_text())
        data["islands_by_net"].pop("VDD")
        pins.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError, "changed artifacts"):
            verify_filled.check(FILLED, record)
        record = self.copy(VERIFIED)
        wells = record / "ctrl/project/wells.json"
        data = json.loads(wells.read_text())
        data["untied"] = 1
        wells.write_text(json.dumps(data))
        summary = routed.load(record / "verification.json")
        summary["artifacts"]["ctrl/project/wells.json"] = routed.sha256(wells)
        (record / "verification.json").write_text(json.dumps(summary))
        # The re-derived block now fails on its well; the saved verdict said it passed.
        with self.assertRaisesRegex(ValueError, "summary disagrees with saved evidence"):
            verify_filled.check(FILLED, record)

    def test_new_reports_link_the_clocked_placement_diagnosis(self):
        summary = routed.load(BASELINE / "routed.json")
        summary["report_version"] = 2
        report = routed.render(summary)
        self.assertIn("fullyRebuffer", report)
        self.assertIn("../../diagnostics/20261231-fa40bce/RECORD.md", report)
        self.assertNotIn("not established", report)

    def copy(self, source=BASELINE):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        record = Path(scratch.name) / "record"
        shutil.copytree(source, record)
        return record

    def replace_artifact(self, record, path, data):
        (record / path).write_bytes(data)
        summary = routed.load(record / "routed.json")
        summary["artifacts"][path] = routed.sha256(record / path)
        (record / "routed.json").write_text(json.dumps(summary))

    def pdk_root(self):
        """A PDK root holding only the cell LEF the default configuration snapshots."""
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        relative = routed.load(routed.CONFIG)["legs"]["pdk_restricted"]["cell_lef"]
        lef = root / "ihp-sg13cmos5l" / relative
        lef.parent.mkdir(parents=True)
        shutil.copyfile(FILLED / "inputs" / relative, lef)
        return root / "ihp-sg13cmos5l"

    def test_default_run_snapshots_the_working_tree_with_the_filler_views(self):
        pdk = self.pdk_root()
        with tempfile.TemporaryDirectory() as tmp:
            record = Path(tmp) / "new"
            routed.snapshot_inputs(record, routed.CONFIG, pdk)
            inputs = record / "inputs"
            config, synthesis = routed.read_inputs(inputs)
            self.assertEqual(config, routed.load(routed.CONFIG))
            self.assertTrue(config["clocked_comparison"])
            self.assertNotIn("input_record", config)
            self.assertEqual(config["synthesis_record"], "flow/benchmark/records/20270102-bac954e")
            gds = routed.hashes(inputs / "layout/gds")
            self.assertEqual(len(gds), 39)
            self.assertEqual(gds, routed.hashes(routed.ROOT / "layout/gds"))
            fill = config["fill"]["project"]
            for key in ("lef", "gds"):
                self.assertEqual(routed.sha256(inputs / fill[key]), routed.sha256(routed.ROOT / fill[key]))
            pdk_lef = inputs / config["legs"]["pdk_restricted"]["cell_lef"]
            self.assertEqual(routed.sha256(pdk_lef), synthesis["pdk"]["cell_lef"]["sha256"])
            sizes = routed.fill_sizes(inputs, config, synthesis)
            self.assertEqual({leg: v["fillers"] for leg, v in sizes.items()},
                             {leg: spec["cells"] for leg, spec in config["fill"].items()})
            self.assertEqual(sizes["project"]["sizes"]["s5l_fill_1"], (420, 3360))
            self.assertEqual(sizes["pdk_restricted"]["sizes"]["sg13cmos5l_fill_8"], (3840, 3780))
            with self.assertRaisesRegex(ValueError, "PDK_ROOT"):
                routed.snapshot_inputs(Path(tmp) / "other", routed.CONFIG, None)
            project = config["legs"]["project"]
            staged = routed.project_deck(inputs, config, synthesis)
            self.assertEqual(staged.count(b"\n    area : "), 39)
            stamped = re.findall(rb"cell \((\w+)\) \{\n    area : ([.\d]+);", staged)
            self.assertEqual({name.decode(): float(area) for name, area in stamped},
                             synthesis["designs"]["add16"]["legs"]["project"]["cell_area_um2"])
            source = (inputs / project["liberty"]).read_bytes()
            self.assertEqual(b"\n".join(line for line in staged.split(b"\n") if not line.startswith(b"    area : ")),
                             source)

    def test_pdk_fill_rejects_logic_even_if_excluded_from_mapping(self):
        for master, error in (("sg13cmos5l_inv_1", "eligible for mapping"),
                              ("sg13cmos5l_inv_8", "CORE SPACER"),
                              ("sg13cmos5l_decap_4", "PDK filler")):
            with self.subTest(master=master):
                record = self.copy(FILLED)
                inputs = record / "inputs"
                config = routed.load(inputs / routed.CONFIG_PATH)
                config["fill"]["pdk_restricted"]["cells"].insert(2, master)
                (inputs / routed.CONFIG_PATH).write_text(json.dumps(config))
                with self.assertRaisesRegex(ValueError, error):
                    routed.read_inputs(inputs)
                self.assertIn(error, "\n".join(routed.check_record(record)))

    def test_fill_masters_must_be_supply_only_spacers_on_both_legs(self):
        for leg in routed.LEGS:
            for old, new in (("CLASS CORE SPACER", "CLASS CORE"), ("USE POWER", "USE SIGNAL")):
                with self.subTest(leg=leg, change=new):
                    inputs = self.copy(FILLED) / "inputs"
                    config, synthesis = routed.read_inputs(inputs)
                    spec = config["fill"][leg]
                    lef = inputs / spec.get("lef", config["legs"][leg]["cell_lef"])
                    before, macro = lef.read_text().split("MACRO " + spec["cells"][0], 1)
                    lef.write_text(before + "MACRO " + spec["cells"][0] + macro.replace(old, new, 1))
                    if leg == "pdk_restricted":
                        synthesis["pdk"]["cell_lef"]["sha256"] = routed.sha256(lef)
                    with self.assertRaisesRegex(ValueError, "CORE SPACER"):
                        routed.fill_sizes(inputs, config, synthesis)

    def test_replay_stages_the_complete_pre_redraw_inputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            record = Path(tmp) / "new"
            previous = routed.load(BASELINE / "routed.json")
            config_path = Path(tmp) / "config.json"
            config_path.write_text(json.dumps({**previous["config"], "input_record": str(BASELINE)}))
            routed.snapshot_inputs(record, config_path)
            routed.read_inputs(record / "inputs")
            expected = {**previous["inputs"], routed.CONFIG_PATH: routed.sha256(config_path)}
            self.assertEqual(routed.hashes(record / "inputs"), expected)

    def test_fresh_run_rejects_missing_project_gds_before_launching_tools(self):
        root = self.copy(CLOCKED) / "inputs"
        (root / "layout/gds/s5l_or4_1.gds").unlink()
        shutil.copyfile(routed.ROOT / "layout/toolchain.json", root / "layout/toolchain.json")
        destination = root.parent / "new"
        with patch.object(routed, "ROOT", root), patch.object(routed.subprocess, "run") as tool:
            tool.side_effect = AssertionError("incomplete snapshot reached the tool runner")
            with self.assertRaisesRegex(ValueError, r"missing: \['s5l_or4_1\.gds'\]"):
                routed.main(["--record", str(destination), "--config", str(root / routed.CONFIG_PATH)])
        self.assertFalse(destination.exists())

    def test_offline_check_matches_gds_names_even_with_updated_digests(self):
        record = self.copy(CLOCKED)
        path = "layout/gds/s5l_or4_1.gds"
        renamed = "layout/gds/wrong_cell.gds"
        (record / "inputs" / path).rename(record / "inputs" / renamed)
        summary = routed.load(record / "routed.json")
        summary["inputs"][renamed] = summary["inputs"].pop(path)
        (record / "routed.json").write_text(json.dumps(summary))
        problems = "\n".join(routed.check_record(record))
        self.assertIn("missing: ['s5l_or4_1.gds']", problems)
        self.assertIn("unexpected: ['wrong_cell.gds']", problems)

    def test_input_digests_cover_a_snapshot_below_a_nested_inputs_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            nested = root / "inputs/inputs/synthesis"
            nested.mkdir(parents=True)
            (nested / "benchmark.json").write_text("{}")
            (root / "tool.log").write_text("")
            self.assertEqual(set(routed.hashes(root / "inputs")), {"inputs/synthesis/benchmark.json"})
            self.assertEqual(set(routed.artifact_hashes(root)), {"tool.log"})

    def test_fresh_run_refuses_a_changed_archived_gds(self):
        archive = self.copy()
        gds = archive / "inputs/layout/gds/s5l_nand3_1.gds"
        gds.write_bytes(gds.read_bytes() + b"changed")
        config = routed.load(routed.CONFIG)
        config["input_record"] = archive.name
        config_path = archive.parent / "changed.json"
        config_path.write_text(json.dumps(config))
        with patch.object(routed, "ROOT", archive.parent):
            with self.assertRaisesRegex(ValueError, "archived inputs differ"):
                routed.snapshot_inputs(archive.parent / "new", config_path)

    def test_live_run_checks_the_lef_against_the_selected_synthesis(self):
        archive = self.copy()
        root = archive / "inputs"
        config_path = root / routed.CONFIG_PATH  # original config uses the working tree
        config = routed.load(config_path)
        lef = root / config["legs"]["project"]["cell_lef"]
        with patch.object(routed, "ROOT", root):
            before = archive.parent / "before"
            routed.snapshot_inputs(before, config_path)
            routed.read_inputs(before / "inputs")
            self.assertNotIn("input_record", config)
            self.assertEqual(routed.hashes(before / "inputs"), routed.hashes(root))
            lef.write_text(lef.read_text() + "# redrawn pins\n")
            after = archive.parent / "after"
            routed.snapshot_inputs(after, config_path)
            with self.assertRaisesRegex(ValueError, "lef: differs from the synthesis record"):
                routed.read_inputs(after / "inputs")

    def test_edited_artifact_is_rejected(self):
        record = self.copy()
        netlist = record / "add16/project/add16.v"
        netlist.write_text(netlist.read_text() + "\n")
        self.assertIn("artifact missing or changed: add16/project/add16.v", routed.check_record(record))

    def test_edited_figure_is_rejected(self):
        record = self.copy()
        summary = json.loads((record / "routed.json").read_text())
        summary["runs"]["add16"]["project"]["drc_violations"] = 7
        (record / "routed.json").write_text(json.dumps(summary))
        self.assertIn("routed.json: runs differs from the saved files", routed.check_record(record))

    def test_summary_cannot_supply_its_own_inputs(self):
        record = self.copy()
        summary = routed.load(record / "routed.json")
        summary["config"]["seed"] = 93
        summary["synthesis_ratios"]["add16"]["area"] = 100
        summary["ratios"]["add16"]["synthesis_area"] = 100
        summary["allowed_cells"]["add16"]["project"].append("extra_cell")
        (record / "routed.json").write_text(json.dumps(summary))
        (record / "RECORD.md").write_text(routed.render(summary))
        problems = routed.check_record(record)
        for key in ("config", "synthesis_ratios", "ratios", "allowed_cells"):
            self.assertIn(f"routed.json: {key} differs from the saved files", problems)

    def test_later_config_change_does_not_invalidate_history(self):
        record = self.copy()
        config = routed.load(routed.CONFIG)
        config["seed"] += 1
        later = record.parent / "config.json"
        later.write_text(json.dumps(config))
        with patch.object(routed, "CONFIG", later), patch.object(routed, "ROOT", record.parent):
            self.assertEqual(routed.check_record(record), [])

    def test_rehashed_request_must_match_archived_config(self):
        record = self.copy()
        path = "add16/project/clocked_attempt/request.json"
        request = routed.load(record / path)
        request["seed"] = 93
        (record / path).write_text(json.dumps(request))
        summary = routed.load(record / "routed.json")
        summary["artifacts"][path] = routed.sha256(record / path)
        (record / "routed.json").write_text(json.dumps(summary))
        self.assertIn("request.json differs from the archived inputs", routed.check_record(record)[0])

    def test_clocked_comparisons_use_both_constraints_and_routed_outputs(self):
        summary = routed.derive(CLOCKED)
        for design in ("ctrl", "add16", "mult8x8"):
            for leg in routed.LEGS:
                with self.subTest(design=design, leg=leg):
                    base = CLOCKED / design / leg
                    self.assertEqual(routed.load(base / "request.json")["constraints"],
                                     {"clock_period_ns": 10, "input_delay_ns": 2, "output_delay_ns": 2})
                    run = summary["runs"][design][leg]
                    self.assertEqual(run["status"], "routed")
                    self.assertEqual(run["drc_violations"], 0)
                    self.assertEqual(run["unrouted_nets"], 0)
                    self.assertGreater(run["signal_nets"], 0)
                    self.assertEqual(run["cells_outside_allowed_set"], [])
                    self.assertEqual(run["pin_connectivity"], "unchecked")
                    self.assertGreater(run["delay_ns"], 0)
                    self.assertFalse((base / "clocked_attempt").exists())

    def test_rehashed_area_still_has_to_match_the_lef(self):
        record = self.copy(CLOCKED)
        path = routed.STAGED_LIBERTY
        staged = record / path
        self.replace_artifact(record, path, staged.read_bytes().replace(b"area : 5.6448;", b"area : 0;", 1))
        self.assertIn("differs from the archived Liberty with LEF areas", routed.check_record(record)[0])

    def test_rehashed_extraction_must_read_the_clocked_routed_database(self):
        record = self.copy(CLOCKED)
        path = "add16/project/extract.tcl"
        script = (record / path).read_bytes().replace(b"add16_route.odb", b"add16_place.odb")
        self.replace_artifact(record, path, script)
        self.assertIn("extract.tcl differs from the routed inputs", routed.check_record(record)[0])

    def test_rehashed_original_must_still_match_synthesis(self):
        record = self.copy(CLOCKED)
        summary = routed.load(record / "routed.json")
        path = summary["config"]["legs"]["project"]["liberty"]
        original = record / "inputs" / path
        original.write_bytes((record / routed.STAGED_LIBERTY).read_bytes())
        summary["inputs"][path] = routed.sha256(original)
        (record / "routed.json").write_text(json.dumps(summary))
        self.assertIn("differs from the synthesis record", routed.check_record(record)[0])

    def test_routed_record_archives_the_liberty_its_synthesis_staged(self):
        record = self.copy(RESIZED)
        summary = routed.load(record / "routed.json")
        config = summary["config"]
        staged = f"{config['synthesis_record']}/staged/project_tt.lib"
        self.assertEqual(config["legs"]["project"]["liberty"], staged)
        digest = summary["inputs"][staged]
        self.assertEqual(digest, routed.sha256(routed.ROOT / staged))
        synthesis = routed.load(record / "inputs" / config["synthesis_record"] / "benchmark.json")
        self.assertEqual(synthesis["staged_liberty"], summary["synthesis_staged_liberty"])
        for design in synthesis["designs"].values():
            self.assertEqual(design["legs"]["project"]["liberty"]["sha256"], digest)
        # The tools read the area-augmented copy, whose cell groups are otherwise the same.
        augmented = (record / routed.STAGED_LIBERTY).read_bytes()
        for design in config["designs"]:
            self.assertEqual(routed.load(record / design / "project/response.json")["provenance"]["deck"]["content_hash"],
                             "sha256:" + routed.sha256(record / routed.STAGED_LIBERTY))
        source = (record / "inputs" / staged).read_bytes()
        self.assertEqual(b"\n".join(line for line in augmented.split(b"\n") if not line.startswith(b"    area : ")),
                         source)
        report = (record / "RECORD.md").read_text()
        for entry in (synthesis["staged_liberty"], *synthesis["staged_liberty"]["sources"].values()):
            self.assertIn(entry["sha256"], report)
        self.assertNotIn("predate the 1680 nm", report)

        (record / "inputs" / staged).write_bytes(source + b"\n")
        summary["inputs"][staged] = routed.sha256(record / "inputs" / staged)
        (record / "routed.json").write_text(json.dumps(summary))
        self.assertIn("project_tt.lib: differs from the synthesis record", routed.check_record(record)[0])

    def test_rehashed_synthesis_staging_must_match_the_archived_input_and_legs(self):
        for field, design in (("sha256", None), ("path", None), ("sha256", "mult8x8"), ("path", "ctrl")):
            with self.subTest(field=field, design=design):
                record = self.copy(RESIZED)
                summary = routed.load(record / "routed.json")
                path = summary["config"]["synthesis_record"] + "/benchmark.json"
                benchmark = record / "inputs" / path
                synthesis = routed.load(benchmark)
                staged = synthesis["staged_liberty"]
                view = synthesis["designs"][design]["legs"]["project"]["liberty"] if design else staged
                view[field] = staged["sources"]["full"][field]
                benchmark.write_text(json.dumps(synthesis))
                summary["inputs"][path] = routed.sha256(benchmark)
                summary["synthesis_staged_liberty"] = staged
                (record / "routed.json").write_text(json.dumps(summary))
                (record / "RECORD.md").write_text(routed.render(summary))
                self.assertIn("differs from the synthesis record", "\n".join(routed.check_record(record)))

    def test_routed_staging_must_be_present_exactly_when_synthesis_staged(self):
        for source in (FILLED, RESIZED):
            with self.subTest(record=source.name):
                record = self.copy(source)
                summary = routed.load(record / "routed.json")
                key = "synthesis_staged_liberty"
                if source == FILLED:
                    summary[key] = routed.load(RESIZED / "routed.json")[key]
                else:
                    del summary[key]
                (record / "routed.json").write_text(json.dumps(summary))
                (record / "RECORD.md").write_text(routed.render(summary))
                self.assertIn(f"routed.json: {key} differs from the saved files", routed.check_record(record))

    def test_tap_column_erc_count_and_historical_rendering(self):
        self.assertIn("one `erc.missing_tie` finding", (RESIZED / "RECORD.md").read_text())
        self.assertEqual(routed.render(routed.load(FILLED / "routed.json")), (FILLED / "RECORD.md").read_text())

    def test_successful_responses_must_name_the_liberty_for_their_leg(self):
        for leg in routed.LEGS:
            with self.subTest(leg=leg):
                record = self.copy(CLOCKED)
                summary = routed.load(record / "routed.json")
                path = f"add16/{leg}/response.json"
                response = routed.load(record / path)
                # Both checksums are valid archived decks, but wrong for this leg.
                wrong = (summary["inputs"][summary["config"]["legs"]["project"]["liberty"]]
                         if leg == "project" else summary["artifacts"][routed.STAGED_LIBERTY])
                response["provenance"]["deck"]["content_hash"] = "sha256:" + wrong
                self.replace_artifact(record, path, json.dumps(response).encode())
                self.assertIn("tool deck differs from the routing Liberty", routed.check_record(record)[0])

    def test_rehashed_sta_script_must_match_archived_constraints(self):
        record = self.copy()
        path = "add16/project/sta.tcl"
        script = (record / path).read_text().replace("set_load 0.0234", "set_load 0.9")
        (record / path).write_text(script)
        summary = routed.load(record / "routed.json")
        summary["artifacts"][path] = routed.sha256(record / path)
        (record / "routed.json").write_text(json.dumps(summary))
        self.assertIn("sta.tcl differs from the archived settings", routed.check_record(record)[0])

    def test_edited_archived_input_is_rejected(self):
        record = self.copy()
        config = record / "inputs" / routed.CONFIG_PATH
        config.write_text(config.read_text() + "\n")
        self.assertIn("routed.json: inputs differs from the saved files", routed.check_record(record))

    def test_effective_density_and_connectivity(self):
        summary = routed.load(BASELINE / "routed.json")
        self.assertEqual(summary["config"]["placement_density"], 0.60)
        self.assertEqual(summary["runs"]["add16"]["pdk_restricted"]["effective_placement_density"], 0.61)
        self.assertEqual(summary["runs"]["ctrl"]["project"]["effective_placement_density"], 0.64)
        for legs in summary["runs"].values():
            for run in legs.values():
                self.assertEqual(run["pin_connectivity"], "unchecked")
        self.assertIn("A zero count establishes wire presence only", routed.render(summary))

    def test_failed_timing_preserves_routed_metrics(self):
        for stage in ("extract", "sta"):
            with self.subTest(stage=stage):
                record = self.copy()
                save = record / "add16/project"
                work = record.parent / "add16-project"
                shutil.copytree(save, work / "out")
                for name in ("extract.log", "extract.tcl", "sta.log", "sta.tcl", "add16.spef"):
                    (save / name).unlink()
                summary = routed.load(record / "routed.json")
                with patch.dict(os.environ, PDK_ROOT=str(work)):
                    runner = routed.Runner(summary["config"], record.parent)
                diagnostic = f"Error: {stage} failed on net a[0]\n  missing input file"

                def openroad(args, **kwargs):
                    if args[-1] == "extract.tcl" and stage == "sta":
                        shutil.copyfile(work / "out/add16.spef", work / "add16.spef")
                        return subprocess.CompletedProcess(args, 0, "", "")
                    return subprocess.CompletedProcess(args, 7, "", diagnostic)

                with patch.object(subprocess, "run", openroad):
                    runner.extract_and_time(work, save, "add16", "project")
                self.assertEqual((save / "sta.log").exists(), stage == "sta")
                summary.update(routed.derive(record))
                run = summary["runs"]["add16"]["project"]
                self.assertEqual(run["signal_nets"], 137)
                self.assertEqual(run["unrouted_nets"], 0)
                self.assertEqual(run["wirelength_um"], 3174)
                self.assertIsNone(run["delay_ns"])
                self.assertIsNone(summary["ratios"]["add16"]["delay"])
                self.assertIn("exited 7", run["delay_missing"])
                self.assertIn(diagnostic, run["delay_missing"])
                self.assertIn(diagnostic, routed.render(summary))

    def test_nonzero_exit_invalidates_even_a_complete_sta_report(self):
        record = self.copy()
        log = record / "add16/project/sta.log"
        log.write_text(log.read_text() + "\nError: late failure\nKLT_EXIT 1\n")
        run = routed.derive(record)["runs"]["add16"]["project"]
        self.assertIsNone(run["delay_ns"])
        self.assertIn("Error: late failure", run["delay_missing"])

    def test_cell_outside_the_allowed_set_is_reported(self):
        base = BASELINE / "add16/project"
        summary = routed.load(BASELINE / "routed.json")
        run = routed.derive_run(base, routed.load(base / "response.json"), "add16", [],
                                summary["cell_areas_um2"]["project"], summary["config"]["constraints"])
        self.assertEqual(run["cells_outside_allowed_set"], sorted(run["instance_counts_by_type"]))


class VerificationEvidence(unittest.TestCase):
    def copy_record(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        record = Path(scratch.name) / "verification"
        shutil.copytree(self.source, record)
        return record

    def rehash(self, record, name):
        manifest = record / "verification.json"
        saved = routed.load(manifest)
        if (record / name).exists():
            saved["artifacts"][name] = routed.sha256(record / name)
        else:
            del saved["artifacts"][name]
        verify.save(manifest, saved)

    def edit_report(self, record, name, change):
        path = record / name
        report = json.loads(gzip.decompress(path.read_bytes()))
        change(report)
        path.write_bytes(gzip.compress(json.dumps(report).encode()))
        self.rehash(record, name)


class FilledVerification(VerificationEvidence):
    source = VERIFIED

    def test_relocated_spice_archive_invalidates_source_manifest(self):
        with tempfile.TemporaryDirectory(dir=routed.ROOT) as tmp:
            spice = shutil.copytree(verify_filled.vc.SPICE, Path(tmp) / "netlists")
            with patch.object(verify_filled.vc, "SPICE", spice):
                with self.assertRaisesRegex(ValueError, "source inputs differ"):
                    verify_filled.check(FILLED, VERIFIED)

    def test_drifted_inputs_fail_before_proof_and_in_offline_check(self):
        sources = verify_filled.Sources(FILLED)
        for name in (verify_filled.TECH, "ctrl/project/cells_func.v", "ctrl/pdk_restricted/cells_func.v"):
            with self.subTest(name=name):
                record = self.copy_record()
                root = record.parent / "repo"
                route = root / FILLED.relative_to(routed.ROOT)
                synth = root / sources.config["synthesis_record"]
                spice = root / verify_filled.vc.SPICE.relative_to(routed.ROOT)
                for path in (route, synth, spice, root / "flow/benchmark/designs"):
                    shutil.copytree(routed.ROOT / path.relative_to(root), path)
                path = (record / "inputs" if name == verify_filled.TECH else synth) / name
                path.write_bytes(path.read_bytes() + b"\n")
                if name == verify_filled.TECH:
                    self.rehash(record, f"inputs/{name}")
                with (patch.object(verify_filled, "ROOT", root), patch.object(verify_filled.vc, "SPICE", spice),
                      patch.object(verify_filled.toolchain_pin, "check"),
                      patch.object(verify_filled.vc, "tool_versions", side_effect=AssertionError("started tools"))):
                    with self.assertRaisesRegex(ValueError, f"input digest differs: .*{name}"):
                        verify_filled.build(root / "fresh", route, record / "inputs")
                    with self.assertRaisesRegex(ValueError, f"input digest differs: .*{name}"):
                        verify_filled.check(route, record)

    def test_rehashed_lvs_report_must_compare_the_proved_verilog_and_block(self):
        for field in ("reference_sha256", "layout_sha256"):
            with self.subTest(field=field):
                record = self.copy_record()
                self.edit_report(record, "ctrl/project/lvs.json.gz",
                                 lambda report: report["environment"].update({field: "0" * 64}))
                with self.assertRaisesRegex(ValueError, "ctrl: LVS compared different inputs"):
                    verify_filled.check(FILLED, record)

    def test_empty_end_row_does_not_draw_an_extra_rail(self):
        sources = verify_filled.Sources(FILLED)
        filled = sources.filled_def("ctrl").read_text()
        extra = "ROW ROW_12 S5LCore 2100 43680 N DO 101 BY 1 STEP 420 0 ;\n"
        extended = filled.replace("TRACKS X", extra + "TRACKS X", 1)
        self.assertIn(extra, extended)
        rails = sources.rails(extended)
        self.assertEqual(rails, {"VDD": 6, "VSS": 7})
        summary = routed.load(VERIFIED / "verification.json")
        masters, nets = sources.physical("ctrl", extended)
        block = verify_filled.physical_result(VERIFIED / "ctrl/project", "ctrl", summary["tools"], masters, nets,
                                              sources.run_file("ctrl", "project", "v"), sources.fillers, rails)
        self.assertEqual(block, summary["results"]["blocks"]["ctrl"])


class ClockedVerification(VerificationEvidence):
    source = HERE / "verification/20270101-eb9ff9d"

    def test_committed_verification_checks_without_eda_tools(self):
        subprocess.run([sys.executable, "-I", str(HERE / "verify_clocked.py"),
                        "--record", str(self.source), "--check"], env={**os.environ, "PATH": ""}, check=True)

    def test_changed_gold_input_even_with_updated_artifact_digest(self):
        record = self.copy_record()
        name = "inputs/add16_rtl.v"
        (record / name).write_text((record / name).read_text().replace("a + b", "a - b"))
        self.rehash(record, name)
        with self.assertRaisesRegex(ValueError, "RTL digest differs"):
            verify.check(record)

    def test_raw_drc_verdict_must_agree_with_findings(self):
        record = self.copy_record()
        self.edit_report(record, "ctrl/project/drc.json.gz", lambda report: report.update(status="clean"))
        with self.assertRaisesRegex(ValueError, "inconsistent DRC verdict"):
            verify.check(record)

    def test_drc_coverage_and_deck_must_agree_with_the_claimed_run(self):
        def unrun(coverage):
            rule = coverage["rules_checked"][-1]
            coverage["skipped"].append({"id": rule, "reason": "not_run"})

        changes = {
            "nothing checked": (lambda r: r["coverage"].update(nothing_checked=True), "rule coverage"),
            "skipped rule": (lambda r: unrun(r["coverage"]), "rule coverage"),
            "repeated rule": (lambda r: [r["coverage"][key].append("activ.space.1")
                                         for key in ("checked", "rules_checked")], "rule coverage"),
            "lost inapplicable rule": (lambda r: r["coverage"]["inapplicable"].pop(), "rule coverage"),
            "other deck": (lambda r: r.update(deck="sg13g2"), "deck differs"),
        }
        for name in ("ctrl/project/drc.json.gz", "controls/flipped-rows/aligned/drc.json.gz"):
            for label, (change, message) in changes.items():
                with self.subTest(report=name, change=label):
                    record = self.copy_record()
                    self.edit_report(record, name, change)
                    with self.assertRaisesRegex(ValueError, message):
                        verify.check(record)

    def test_lvs_match_must_pair_every_named_port(self):
        def port(report, name):
            net, = [n for n in report["net_correspondence"] if n["layout_circuit"] == "ctrl" and n["layout"] == name]
            return net

        def swap(report):
            a, b = port(report, "flags[0]"), port(report, "flags[1]")
            for key in ("reference", "reference_id"):
                a[key], b[key] = b[key], a[key]

        changes = {
            "swapped outputs": swap,
            "no layout pins": lambda r: r["counts"]["pins"].update(layout=0),
            "missing pair": lambda r: r["net_correspondence"].remove(port(r, "valid")),
            "unpaired port": lambda r: port(r, "valid").update(reference=None, reference_circuit=None),
            "extra layout pin": lambda r: r["net_correspondence"].append(
                {**port(r, "valid"), "layout": "spare", "reference": None, "reference_circuit": None}),
        }
        for label, change in changes.items():
            with self.subTest(change=label):
                record = self.copy_record()
                self.edit_report(record, "ctrl/project/lvs.json.gz", change)
                with self.assertRaisesRegex(ValueError, "LVS match lacks named ports"):
                    verify.check(record)

    def test_real_lvs_mismatch_stays_recordable(self):
        def mismatch(report):
            report["status"], report["error_count"] = "mismatch", 1
            report["mismatches"].append({"category": "topology", "severity": "error"})
            report["counts"]["pins"]["layout"] -= 1
            report["top_level_pin_anchoring"]["anchored_pin_count"] -= 1
            report["net_correspondence"] = []

        record = self.copy_record()
        self.edit_report(record, "ctrl/project/lvs.json.gz", mismatch)
        masters, nets = verify.block.logical_terminals(
            verify.routed_file("ctrl", "project", "v").read_text(), "ctrl")
        versions = routed.load(record / "verification.json")["tools"]
        lvs = verify.physical_result(record / "ctrl/project", "ctrl", versions, masters, nets)["lvs"]
        self.assertEqual((lvs["status"], lvs["anchored_ports"], lvs["expected_ports"]), ("mismatch", 19, 20))

    def test_rejects_missing_control_evidence_even_when_rehashed(self):
        for name in ("controls/inverted-output/equiv.log", "controls/open-via/pins.json",
                     "controls/flipped-rows/aligned/drc.json.gz"):
            with self.subTest(name=name):
                record = self.copy_record()
                (record / name).unlink()
                self.rehash(record, name)
                with self.assertRaises(FileNotFoundError):
                    verify.check(record)

    def test_logic_control_needs_a_counterexample(self):
        record = self.copy_record()
        name = "controls/inverted-output/equiv.log"
        path = record / name
        path.write_text(path.read_text().replace("SAT proof finished - model found: FAIL!",
                                                  "SAT proof finished - no model found: SUCCESS!"))
        self.rehash(record, name)
        with self.assertRaisesRegex(ValueError, "did not disprove"):
            verify.check(record)

    def test_each_proof_is_one_unconstrained_sat_run_on_the_named_bit(self):
        name = "ctrl/project/equiv.log"
        free = "Final constraint equation: { } = { }\n"
        # Yosys 0.67 prints this for `sat -set in_en 0`.
        fixed = "Import set-constraint: \\in_en = 1'0\nFinal constraint equation: \\in_en = 1'0\n"
        final = "Final proof equation: \\gold_valid = \\gate_valid\n"
        success = "SAT proof finished - no model found: SUCCESS!\n"
        failure = "SAT proof finished - model found: FAIL!\n"
        for label, old, new, message in [
                ("fixed input", free, fixed, "not one unconstrained"),
                ("unreported constraint equation", free, "", "not one unconstrained"),
                ("other final equation", final, final.replace("gate_valid", "gold_valid"), "other signals"),
                ("no verdict", success, "", "not one unconstrained"),
                ("second verdict", success, success + failure, "not one unconstrained"),
                ("unnamed proof", "=== PROOF valid ===\n", "", "not one unconstrained")]:
            with self.subTest(change=label):
                record = self.copy_record()
                text = (record / name).read_text()
                self.assertIn(old, text)
                (record / name).write_text(text.replace(old, new, 1))
                self.rehash(record, name)
                with self.assertRaisesRegex(ValueError, message):
                    verify.check(record)

    def test_flipped_row_control_must_reproduce_the_attributed_rules(self):
        record = self.copy_record()

        def drop_enclosure(report):
            report["violations"] = [v for v in report["violations"] if v["rule"] == "activ.space.1"]
            report["violation_count"] = len(report["violations"])
            report["rule_counts"] = {"activ.space.1": len(report["violations"])}

        self.edit_report(record, "controls/flipped-rows/one-site/drc.json.gz", drop_enclosure)
        with self.assertRaisesRegex(ValueError, "one-site control does not isolate"):
            verify.check(record)

    def test_saved_reports_omit_the_scratch_path_behind_a_symlink(self):
        with tempfile.TemporaryDirectory() as tmp:
            real = Path(tmp).resolve() / "real"
            real.mkdir()
            work = Path(tmp) / "link"
            work.symlink_to(real)
            body = json.dumps({"status": "match", "path": f"{real}/pin_order.spice"}).encode()
            with patch.object(verify.subprocess, "run",
                              return_value=subprocess.CompletedProcess(["klt"], 0, stdout=body)):
                verify.klt_report("lvs", [], work, work)
            saved = json.loads(gzip.decompress((work / "lvs.json.gz").read_bytes()))
            self.assertEqual(saved["path"], "pin_order.spice")

    def test_tool_failure_cannot_publish_a_physical_result(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            for code, body in [(1, b"missing layout"), (3, b'{"status":"clean"}')]:
                with self.subTest(code=code), patch.object(verify.subprocess, "run") as run:
                    run.return_value = subprocess.CompletedProcess(["klt"], code, stdout=body)
                    with self.assertRaises(ValueError):
                        verify.klt_report("drc", [], work, work)
                    self.assertFalse((work / "drc.json.gz").exists())

    def test_open_control_needs_a_new_split_at_the_named_terminal(self):
        record = self.copy_record()
        name = "controls/open-via/pins.json"
        path = record / name
        report = routed.load(path)
        pins = report["islands_by_net"]["flags[0]"]
        pins["_52_/Y"] = pins["PIN/flags[0]"]
        verify.save(path, report)
        self.rehash(record, name)
        with self.assertRaisesRegex(ValueError, "did not isolate"):
            verify.check(record)

    def test_detects_signal_to_supply_shorts_despite_fragmented_rails(self):
        expected = {"a": ["PIN/a", "u/A"], "VDD": ["u/VDD", "v/VDD"]}
        probed = {"a": {"PIN/a": 2, "u/A": 2}, "VDD": {"u/VDD": 1, "v/VDD": 2}}
        result = verify.block.connectivity(expected, probed)
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["opens"], {})
        self.assertEqual(result["shorts"], {"2": ["VDD", "a"]})
        self.assertEqual(result["checked_terminals"], 2)

    def test_one_uncovered_terminal_marks_block_incomplete_and_retains_other_findings(self):
        expected = {"a": ["PIN/a", "u/A"], "b": ["PIN/b", "u/B", "v/Y"]}
        probed = {"a": {"PIN/a": 1, "u/A": 2}, "b": {"PIN/b": 2, "u/B": 2, "v/Y": None}}
        result = verify.block.connectivity(expected, probed)
        self.assertEqual(result["status"], "incomplete")
        self.assertEqual((result["checked_terminals"], result["expected_terminals"]), (4, 5))
        self.assertEqual(result["uncovered_terminals"], ["v/Y"])
        self.assertEqual(result["opens"], {"a": [["PIN/a"], ["u/A"]]})
        self.assertEqual(result["shorts"], {"2": ["a", "b"]})


if __name__ == "__main__":
    unittest.main()
