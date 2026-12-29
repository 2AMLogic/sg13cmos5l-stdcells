"""PDK-free tests of the routed comparison (issue #362)."""

import importlib.util
import json
import shutil
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("run_routed", HERE / "run_routed.py")
routed = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(routed)
RECORDS = sorted((HERE / "records").iterdir())


class Derivation(unittest.TestCase):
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


class CommittedRecords(unittest.TestCase):
    def test_every_record_checks(self):
        self.assertTrue(RECORDS)
        for record in RECORDS:
            self.assertEqual(routed.check_record(record), [], record.name)

    def copy(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        record = Path(scratch.name) / "record"
        shutil.copytree(RECORDS[-1], record)
        return record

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

    def test_cell_outside_the_allowed_set_is_reported(self):
        record = RECORDS[-1]
        summary = json.loads((record / "routed.json").read_text())
        run = routed.derive_run(record / "add16/project", "add16", [], summary["cell_areas_um2"]["project"],
                                summary["config"]["constraints"])
        self.assertEqual(run["cells_outside_allowed_set"], sorted(run["instance_counts_by_type"]))


if __name__ == "__main__":
    unittest.main()
