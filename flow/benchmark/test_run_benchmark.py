"""Tests of what this port adds around the pinned shared runner, and of the
behaviour of that runner the port relies on. PDK-free; the proof tests need
`yosys` and are skipped without it."""

import contextlib
import json
import pathlib
import shutil
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import run_benchmark as rb

shared = rb.shared

CELLS = {"lib_inv_1": {"pins": {"A": {"direction": "input", "function": None},
                                "Y": {"direction": "output", "function": "!(A)"}}}}


@unittest.skipUnless(shutil.which("yosys"), "yosys not installed")
class Proof(unittest.TestCase):
    """`output y, z`: a wrong `z` must fail although only `y` follows the keyword."""

    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.work = pathlib.Path(holder.name)
        self.rtl = self.work / "source.v"
        self.rtl.write_text("module t(a, b, y, z);\n  input a, b;\n  output y, z;\n"
                            "  assign y = ~a;\n  assign z = ~b;\n endmodule\n")

    def prove(self, z_input):
        netlist = self.work / "t.v"
        netlist.write_text("module t(a, b, y, z);\n  input a, b;\n  output y, z;\n"
                           f"  lib_inv_1 u (.A(a), .Y(y));\n  lib_inv_1 v (.A({z_input}), .Y(z));\nendmodule\n")
        return shared.prove_equivalent(netlist, CELLS, self.work, "t", self.rtl)

    def test_correct_netlist_is_proven(self):
        self.assertEqual(self.prove("b"), "equivalent")

    def test_wrong_second_output_fails(self):
        with self.assertRaisesRegex(SystemExit, "did not succeed"):
            self.prove("a")

    def test_output_inventory_comes_from_the_elaborated_design(self):
        self.assertEqual(rb.output_ports(self.rtl, "t", self.work / "ports"), ["y", "z"])


class Timing(unittest.TestCase):
    def test_a_path_longer_than_the_clock_is_still_measured(self):
        report = {"checks": [{"path_type": "max", "startpoint": "a", "endpoint": "y", "slack": -6e-9,
                              "source_path": [{"instance": "", "arrival": 2e-9}, {"instance": "u", "arrival": 2e-9},
                                              {"instance": "u", "arrival": 14e-9}, {"instance": "", "arrival": 14e-9}]}]}
        constraints = {"clock_period_ns": 10.0, "input_delay_ns": 2.0, "output_delay_ns": 2.0}
        worst = shared.worst_path(report, constraints)
        self.assertEqual((worst["data_path_delay_ns"], worst["slack_ns"]), (12.0, -6.0))


class WorkDirectory(unittest.TestCase):
    def test_a_failed_run_leaves_existing_scratch_content_alone(self):
        with tempfile.TemporaryDirectory() as holder:
            parent = pathlib.Path(holder) / "scratch"
            kept = [parent / "add16" / "netlist.v", parent / "diagnostic" / "log", parent / "benchmark.json"]
            for path in kept:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("evidence")
            used = []

            def fail(record, scratch):
                used.append(scratch)
                (scratch / "partial").write_text("x")
                raise SystemExit("PDK validation failed")

            record = pathlib.Path(holder) / "record"
            with mock.patch.object(rb, "build", fail):
                for _ in range(2):
                    with self.assertRaises(SystemExit):
                        rb.main(["--record", str(record), "--scratch", str(parent)])
            self.assertEqual([p.read_text() for p in kept], ["evidence"] * 3)
            self.assertNotEqual(used[0], used[1])
            self.assertEqual({p.name for p in parent.iterdir()}, {"add16", "diagnostic", "benchmark.json"})
            self.assertFalse(record.exists())


class Report(unittest.TestCase):
    def test_differences_are_stated_in_both_directions(self):
        self.assertEqual(rb.difference(0.6299, "shorter", "longer"), "37 % shorter")
        self.assertEqual(rb.difference(2.0619, "smaller", "larger"), "106 % larger")
        self.assertEqual(rb.difference(1.0, "smaller", "larger"), "equal")

    def test_family_deltas_sum_drive_variants(self):
        a = {"area_by_type_um2": {"s5l_nand2_1": 12.0, "s5l_nand2_2": 18.0}}
        b = {"area_by_type_um2": {"sg13cmos5l_nand2_1": 10.0, "sg13cmos5l_inv_1": 4.0}}
        self.assertEqual(rb.family_deltas(a, b), {"nand2": 20.0, "inv": -4.0})

    def test_configured_allowlist_matches_the_catalog(self):
        config = shared.load_config(rb.CONFIG)
        rb.check_allowlist(config)
        config["legs"]["pdk_restricted"]["allowlist"].pop()
        with self.assertRaisesRegex(SystemExit, "allowlist differs"):
            rb.check_allowlist(config)


@unittest.skipUnless(shutil.which("yosys"), "yosys not installed")
class SavedEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        resources = contextlib.ExitStack()
        cls.addClassCleanup(resources.close)
        root = pathlib.Path(resources.enter_context(tempfile.TemporaryDirectory()))
        repo = root / "repo"
        pdk = root / "test-pdk"
        repo.mkdir()
        pdk.mkdir()
        (repo / "add16.v").write_text("module add16(input a, output y, z);\n"
                                     "  assign y = ~a;\n  assign z = a;\nendmodule\n")
        catalog = repo / "cells.json"
        catalog.write_text(json.dumps({"cells": [{"name": "s5l_inv_1", "pdk_counterpart": "sg13cmos5l_inv_1"}]}))
        cls.write_views(repo, {"s5l_inv_1": "!A"})
        cls.write_views(pdk, {"sg13cmos5l_inv_1": "!A", "sg13cmos5l_buf_1": "A"})
        (pdk / "synth_exclude.cells").touch()
        (pdk / ".fetched-version").write_text("test\n")
        config = repo / "config.json"
        config.write_text(json.dumps({
            "designs": ["add16.v"],
            "pdk": {"variant": "test-pdk", "root": str(pdk), "commit": "test",
                    "baseline_liberty": "cells.lib", "cell_lef": "cells.lef",
                    "synth_exclude": "synth_exclude.cells"},
            "legs": {
                "project": {"liberty": "cells.lib", "lef": ["cells.lef"]},
                "pdk_general": {"library": "pdk"},
                "pdk_restricted": {"library": "pdk", "allowlist": ["sg13cmos5l_inv_1"]},
                "pdk_control": {"library": "pdk"},
            },
            "comparisons": [["project", "pdk_general"], ["pdk_general", "pdk_restricted"],
                            ["pdk_control", "pdk_general"]],
            "control": ["pdk_general", "pdk_control"],
        }))
        resources.enter_context(mock.patch.multiple(rb, ROOT=repo, CONFIG=config, CATALOG=catalog))
        resources.enter_context(mock.patch.object(shared, "ROOT", repo))
        cls.original = root / "record"
        cls.original.mkdir()
        cls.scratch = root / "private-scratch"
        cls.scratch.mkdir()
        with mock.patch.object(shared, "tool_version", return_value="test"), \
                mock.patch.object(shared, "sta_clockless", cls.stub_timing):
            rb.build(cls.original, cls.scratch)

    @staticmethod
    def write_views(directory, cells):
        lib = "".join(f'  cell ({cell}) {{\n'
                      '    pin (A) {\n      direction : input;\n    }\n'
                      f'    pin (Y) {{\n      direction : output;\n      function : "{function}";\n    }}\n'
                      '  }\n' for cell, function in cells.items())
        (directory / "cells.lib").write_text(f"library (test) {{\n{lib}}}\n")
        (directory / "cells.lef").write_text("".join(f"MACRO {cell}\n  SIZE 1 BY 1 ;\nEND {cell}\n"
                                                     for cell in cells))

    @staticmethod
    def stub_timing(liberty, lefs, netlist, top, constraints, work):
        (work / "openroad.log").write_text("Fixture uses a 1 ns path.\n")
        report = {"checks": [{"path_type": "max", "startpoint": "a", "endpoint": "y", "slack": 5e-9,
                              "source_path": [{"instance": "", "arrival": 2e-9},
                                              {"instance": "u", "arrival": 3e-9},
                                              {"instance": "", "arrival": 3e-9}]}]}
        return report, shared.sta_script(liberty.name, [f"{i}_{p.name}" for i, p in enumerate(lefs)],
                                         netlist.name, top, constraints)

    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.record = pathlib.Path(holder.name) / "record"
        shutil.copytree(self.original, self.record)
        self.summary = json.loads((self.record / "benchmark.json").read_text())

    def save_summary(self, *, render=True):
        (self.record / "benchmark.json").write_text(json.dumps(self.summary, sort_keys=True))
        if render:
            (self.record / "RECORD.md").write_text(rb.render(self.summary))

    def assert_rejected(self, message):
        problems = rb.check_record(self.record)
        self.assertTrue(any(message in problem for problem in problems), problems)

    def test_valid_record_and_normalized_logs(self):
        self.assertEqual(rb.check_record(self.record), [])
        for log in self.record.glob("*/*/yosys.log"):
            self.assertNotIn(str(self.scratch), log.read_text())
        self.assertEqual(rb.normalize_log(f"ABC: + read_library {self.scratch}/cells.genlib\n", self.scratch),
                         "ABC: + read_library cells.genlib\n")

    def test_rejects_swapped_legs_with_valid_artifact_hashes(self):
        design = self.record / "add16"
        general = design / "pdk_general"
        restricted = design / "pdk_restricted"
        spare = design / "spare"
        general.rename(spare)
        restricted.rename(general)
        spare.rename(restricted)
        legs = self.summary["designs"]["add16"]["legs"]
        legs["pdk_general"], legs["pdk_restricted"] = legs["pdk_restricted"], legs["pdk_general"]
        self.save_summary(render=False)
        self.assert_rejected("add16/pdk_restricted: allowlist differs")

    def test_rejects_wrong_catalog_digest(self):
        self.summary["catalog"]["sha256"] = "0" * 64
        self.save_summary()
        self.assert_rejected("catalog: the path or digest differs")

    def test_rejects_nonexistent_proven_output(self):
        self.summary["designs"]["add16"]["proven_outputs"] = ["y", "nonexistent"]
        self.save_summary()
        self.assert_rejected("proven_outputs differs from the elaborated RTL outputs")

    def test_rejects_wrong_family_delta(self):
        self.summary["designs"]["add16"]["family_deltas_um2"]["project/pdk_general"]["inv"] = -1000000.0
        self.save_summary()
        self.assert_rejected("family area deltas differ from the verified leg areas")

    def test_rejects_edited_report(self):
        path = self.record / "RECORD.md"
        path.write_text(path.read_text().replace("| project | 1 | 1.0 |", "| project | 1 | 0.01 |"))
        self.assert_rejected("RECORD.md differs from the rendered benchmark summary")


if __name__ == "__main__":
    unittest.main()
