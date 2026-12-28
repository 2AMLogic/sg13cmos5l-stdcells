"""Tests of what this port adds around the pinned shared runner, and of the
behaviour of that runner the port relies on. PDK-free; the proof tests need
`yosys` and are skipped without it."""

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


if __name__ == "__main__":
    unittest.main()
