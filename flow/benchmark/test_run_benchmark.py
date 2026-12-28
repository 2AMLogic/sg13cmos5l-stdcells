import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import run_benchmark as rb

LIB = """
library (x) {
  time_unit : "1ns";
  cell (lib_inv_1) {
    area : 4.2;
    pin (A) {
      direction : "input";
      capacitance : 0.002;
    }
    pin (Y) {
      direction : "output";
      function : "!(A)";
    }
  }
  cell (lib_nand2_1) {
    pin (A) {
      direction : "input";
      capacitance : 0.003;
    }
    pin (B) {
      direction : "input";
    }
    pin (Y) {
      direction : "output";
      function : "!(A*B)";
    }
  }
  cell (lib_mux4_1) {
    pin (S) {
      direction : "input";
    }
    pin (X) {
      direction : "output";
      function : "(A*!S)+(B*S)";
    }
  }
  cell (lib_mux2_2) {
    pin (S) {
      direction : "input";
    }
    pin (X) {
      direction : "output";
      function : "(A*!S)+(B*S)";
    }
  }
  cell (lib_dfr_1) {
    ff (IQ, IQN) { clocked_on : "CLK"; }
    pin (CLK) {
      direction : "input";
    }
    pin (Q) {
      direction : "output";
      function : "IQ";
    }
  }
  cell (lib_fill_1) {
    area : 1.0;
  }
  cell (lib_tiehi) {
    pin (L) {
      direction : "output";
      function : "1";
    }
  }
  cell (lib_ebufn_1) {
    pin (A) {
      direction : "input";
    }
    pin (Z) {
      direction : "output";
      function : "A";
      three_state : "TE_B";
    }
  }
  cell (lib_or2_1) {
    area : 9.0;
    pin (A) {
      direction : "input";
    }
    pin (B) {
      direction : "input";
    }
    pin (X) {
      direction : "output";
      function : "(A+B)";
    }
  }
  cell (lib_dly_1) {
    area : 9.0;
    dont_use : true;
    pin (A) {
      direction : "input";
    }
    pin (X) {
      direction : "output";
      function : "A";
    }
  }
}
"""
LEF = """
MACRO lib_inv_1
  SIZE 1.26 BY 3.36 ;
END lib_inv_1
MACRO lib_nand2_1
  SIZE 3.78 BY 3.36 ;
END lib_nand2_1
MACRO lib_mux2_2
  SIZE 5.88 BY 3.36 ;
END lib_mux2_2
MACRO lib_or2_1
  SIZE 2.4 BY 3.78 ;
END lib_or2_1
"""


class Views(unittest.TestCase):
    def setUp(self):
        self.cells = rb.liberty_cells(LIB)
        self.macros = rb.lef_macros(LEF)

    def test_liberty_cells_reads_pins_area_and_raw(self):
        self.assertEqual(self.cells["lib_inv_1"]["area_um2"], 4.2)
        self.assertIsNone(self.cells["lib_nand2_1"]["area_um2"])
        self.assertEqual(self.cells["lib_inv_1"]["pins"]["Y"]["function"], "!(A)")
        self.assertEqual(self.cells["lib_inv_1"]["pins"]["A"]["capacitance_pf"], 0.002)
        self.assertIn("ff (IQ", self.cells["lib_dfr_1"]["raw"])

    def test_lef_macros(self):
        self.assertEqual(self.macros["lib_nand2_1"], {"width_um": 3.78, "height_um": 3.36, "area_um2": 12.7008})
        self.assertEqual(set(self.macros), {"lib_inv_1", "lib_nand2_1", "lib_mux2_2", "lib_or2_1"})

    def test_eligible_project_needs_both_views(self):
        eligible, excluded = rb.eligible_project(self.cells, self.macros)
        self.assertEqual(eligible, ["lib_inv_1", "lib_mux2_2", "lib_nand2_1", "lib_or2_1"])
        self.assertEqual(excluded, {n: "Liberty cell without a LEF macro" for n in
                                    ("lib_dfr_1", "lib_dly_1", "lib_ebufn_1", "lib_fill_1", "lib_mux4_1", "lib_tiehi")})

    def test_eligible_project_refuses_multi_output(self):
        self.cells["lib_inv_1"]["pins"]["Z"] = {"direction": "output", "function": "A", "capacitance_pf": float("nan")}
        with self.assertRaises(SystemExit):
            rb.eligible_project(self.cells, self.macros)

    def test_eligible_pdk(self):
        general, excluded = rb.eligible_pdk(self.cells)
        self.assertEqual(general, ["lib_inv_1", "lib_mux2_2", "lib_mux4_1", "lib_nand2_1", "lib_or2_1"])
        self.assertEqual(excluded, {
            "lib_dfr_1": "sequential (ff or latch group)",
            "lib_fill_1": "no output function (physical or clock-gating cell)",
            "lib_tiehi": "constant tie-off",
            "lib_ebufn_1": "tri-state enable cell",
            "lib_dly_1": "dont_use in the Liberty",
        })

    def test_restricted_set(self):
        catalog = {"cells": [{"name": "a_1", "pdk_counterpart": "p_x_1"}, {"name": "b_1", "pdk_counterpart": "p_y_1"}]}
        self.assertEqual(rb.restricted_set(catalog, ["b_1", "a_1"]), ["p_x_1", "p_y_1"])
        with self.assertRaises(SystemExit):
            rb.restricted_set(catalog, ["a_1", "c_1"])


class GeneratedInputs(unittest.TestCase):
    def setUp(self):
        self.cells = rb.liberty_cells(LIB)
        self.names = ["lib_inv_1", "lib_nand2_1"]

    def test_genlib_carries_function_and_lef_area(self):
        text = rb.genlib(self.cells, self.names, {"lib_inv_1": 4.2336, "lib_nand2_1": 12.7008})
        self.assertIn("GATE lib_nand2_1 12.7008 Y=!(A*B); PIN * UNKNOWN 1 999 1 0 1 0", text)
        self.assertIn("GATE ABC_BUF", text)
        self.assertEqual(len(text.strip().splitlines()), len(rb.ABC_PLACEHOLDERS) + 2)

    def test_function_models_translate_liberty_operators(self):
        text = rb.function_models(self.cells, self.names + ["lib_mux4_1"])
        self.assertIn("assign Y = ~(A&B);", text)
        self.assertIn("assign X = (A&~S)|(B&S);", text)
        self.assertIn("module lib_inv_1 (A, Y);", text)

    def test_blackbox_declarations(self):
        text = rb.blackbox_declarations(self.cells, ["lib_nand2_1"])
        self.assertIn("module lib_nand2_1 (A, B, Y);", text)
        self.assertIn("  input A;", text)
        self.assertIn("  output Y;", text)

    def test_family(self):
        self.assertEqual(rb.family("s5l_nand2_1"), "nand2")
        self.assertEqual(rb.family("sg13cmos5l_a21oi_2"), "a21oi")

    def test_by_family_sums_drive_variants(self):
        areas = {"s5l_nand2_1": 12.0, "s5l_nand2_2": 18.0, "s5l_inv_1": 4.0}
        self.assertEqual(rb.by_family({"s5l_nand2_1": 2, "s5l_nand2_2": 1, "s5l_inv_1": 3}, areas),
                         {"inv": 12.0, "nand2": 42.0})


class Checks(unittest.TestCase):
    def setUp(self):
        self.holder = tempfile.TemporaryDirectory()
        self.addCleanup(self.holder.cleanup)
        self.netlist = pathlib.Path(self.holder.name) / "n.v"
        self.netlist.write_text("module t(a, y);\n  input a;\n  output y;\n  lib_inv_1 u (.A(a), .Y(y));\nendmodule\n")

    def test_check_counts_accepts_leg_cells(self):
        rb.check_counts("t", "project", {"lib_inv_1": 1}, ["lib_inv_1", "lib_nand2_1"], self.netlist)

    def test_check_counts_rejects_outside_unmapped_constant_and_mux4(self):
        with self.assertRaisesRegex(SystemExit, "outside its set"):
            rb.check_counts("t", "project", {"lib_or2_1": 1}, ["lib_inv_1"], self.netlist)
        with self.assertRaisesRegex(SystemExit, "unmapped logic"):
            rb.check_counts("t", "project", {"$_AND_": 1}, ["$_AND_"], self.netlist)
        self.netlist.write_text("module t(a, y);\n  output y;\n  assign y = 1'b0;\nendmodule\n")
        with self.assertRaisesRegex(SystemExit, "constant-driven"):
            rb.check_counts("t", "project", {"lib_inv_1": 1}, ["lib_inv_1"], self.netlist)
        self.netlist.write_text("module t(a, y);\nendmodule\n")
        with self.assertRaisesRegex(SystemExit, "s5l_mux4_1"):
            rb.check_counts("t", "project", {"s5l_mux4_1": 1}, ["s5l_mux4_1"], self.netlist)


class Summary(unittest.TestCase):
    def leg(self, area, delay, counts, sha="s", families=None):
        return {"area_um2": area, "worst_input_to_output_delay": {"delay_ns": delay}, "instance_count": sum(counts.values()),
                "instance_counts_by_type": counts, "netlist_sha256": sha,
                "area_by_family_um2": families or {"nand2": area}}

    def test_comparison_ratios_and_deltas(self):
        a = self.leg(200.0, 0.7, {"x_nand2_1": 2}, families={"nand2": 150.0, "inv": 50.0})
        b = self.leg(100.0, 1.0, {"y_nand2_1": 4}, families={"nand2": 100.0})
        c = rb.comparison("b", a, b)
        self.assertEqual(c["ratios"], {"area": 2.0, "delay": 0.7, "instances": 0.5})
        self.assertEqual(c["meets_target"], {"area": False, "delay": True})
        self.assertEqual(c["area_delta_um2"], 100.0)
        self.assertEqual(c["largest_area_deltas_by_family_um2"], {"nand2": 50.0, "inv": 50.0})

    def test_control_equal(self):
        a = self.leg(100.0, 1.0, {"c_1": 1}, "h")
        self.assertTrue(rb.control_equal(a, self.leg(100.0, 1.0, {"c_1": 1}, "h")))
        self.assertFalse(rb.control_equal(a, self.leg(100.0, 1.0, {"c_1": 1}, "other")))
        self.assertFalse(rb.control_equal(a, self.leg(100.0, 1.000001, {"c_1": 1}, "h")))

    def test_sta_tcl_states_every_assumption(self):
        tcl = rb.STA_TCL.format(tech_lef="t.lef", lef="c.lef", liberty="c.lib", netlist="n.v", top="t", **rb.STA)
        for line in ("read_lef t.lef", "read_lef c.lef", "read_liberty c.lib", "read_verilog n.v", "link_design t",
                     f"create_clock -name vclk -period {rb.STA['clock_period_ns']}",
                     f"set_input_transition {rb.STA['input_transition_ns']} [all_inputs]",
                     f"set_load {rb.STA['output_load_pf']} [all_outputs]",
                     "set_input_delay 0.0 -clock vclk [all_inputs]", "set_output_delay 0.0 -clock vclk [all_outputs]",
                     "report_checks -path_delay max -format json"):
            self.assertIn(line, tcl.splitlines())
        self.assertNotIn("set_wire", tcl)
        self.assertNotIn("estimate_parasitics", tcl)

    def sta_with_report(self, slack):
        report = {"checks": [{"startpoint": "a", "endpoint": "y", "slack": slack, "data_arrival_time": 1.25e-09,
                              "source_path": [{"instance": "", "pin": "a"}, {"instance": "u1", "pin": "u1/A"},
                                              {"instance": "u1", "pin": "u1/Y"}, {"instance": "", "pin": "y"}]}]}
        fake = subprocess.CompletedProcess([], 0, stdout="banner\n" + json.dumps(report) + "\n", stderr="")
        saved = rb.run
        rb.run = lambda argv, log=None, env=None: fake
        try:
            with tempfile.TemporaryDirectory() as holder:
                netlist = pathlib.Path(holder) / "t.v"
                netlist.write_text("module t; endmodule\n")
                timing = rb.sta(pathlib.Path("c.lib"), pathlib.Path("c.lef"), pathlib.Path("t.lef"), netlist, "t", "leg", holder)
                self.assertEqual(json.loads((netlist.parent / "sta.json").read_text()), report)
                self.assertTrue((netlist.parent / "sta.tcl").exists())
        finally:
            rb.run = saved
        return timing

    def test_sta_reports_worst_path_in_ns(self):
        timing = self.sta_with_report(5e-9)
        self.assertEqual(timing["delay_ns"], 1.25)
        self.assertEqual((timing["startpoint"], timing["endpoint"], timing["stages"]), ("a", "y", 1))

    def test_sta_fails_a_path_that_misses_the_clock(self):
        with self.assertRaisesRegex(SystemExit, "misses"):
            self.sta_with_report(-1e-9)


if __name__ == "__main__":
    unittest.main()
