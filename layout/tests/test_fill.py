"""Offline checks of the filler views and of the fill controls (decision record 0015)."""

import hashlib
import importlib.util
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

LAYOUT = Path(__file__).resolve().parents[1]
ROOT = LAYOUT.parent
sys.path.insert(0, str(LAYOUT / "fill"))
SPEC = importlib.util.spec_from_file_location("fill_controls", LAYOUT / "fill/controls.py")
controls = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(controls)


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class ControlsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.summary = json.loads((controls.OUT / "controls.json").read_text())
        cls.cases = cls.summary["cases"]

    def test_check_passes(self):
        self.assertEqual(controls.check(controls.OUT), [])

    def test_unfilled_controls_fail_and_treated_versions_pass(self):
        rules = set()
        for spec in controls.CASES:
            with self.subTest(case=spec["name"]):
                case = self.cases[spec["name"]]
                self.assertEqual(case["fill"], spec["fill"])
                self.assertEqual(set(case["by_rule"]), set(spec["rules"]))
                self.assertEqual(case["status"], "violations" if spec["rules"] else "clean")
                self.assertEqual(case["violations"], sum(case["by_rule"].values()))
                rules.update(case["by_rule"])
        self.assertEqual(rules, {"nwell.space.1", "nwell.space.2", "nwell.width.1"})
        unfilled = [spec["name"] for spec in controls.CASES if not spec["fill"]]
        self.assertEqual(len(unfilled), 6)
        for n in range(1, 5):
            self.assertIn(f"same-row-gap-{n}-unfilled", unfilled)
            self.assertIn(f"same-row-gap-{n}-filled", self.cases)
            self.assertEqual(self.cases[f"same-row-gap-{n}-filled"]["fill"], True)
        for name in ("vdd-corner-unfilled", "vdd-overlap-one-site-unfilled"):
            self.assertEqual(self.cases[name]["by_rule"], {"nwell.width.1": 1})
            self.assertEqual(self.cases[name.replace("-unfilled", "-filled")]["by_rule"], {})
        for name in ("row-ends-filled", "row-end-fillers-filled", "vss-seam-filled", "mirrors-filled"):
            self.assertEqual(self.cases[name]["status"], "clean")

    def test_every_report_ran_on_its_committed_stream(self):
        for name, case in self.cases.items():
            with self.subTest(case=name):
                folder = controls.OUT / name
                report = json.loads((folder / "drc.json").read_text())
                self.assertEqual(case["stream_sha256"], sha256(folder / "block.gds"))
                self.assertEqual(report["provenance"]["input"]["content_hash"], "sha256:" + case["stream_sha256"])
                self.assertEqual(report["top"], controls.TOP)
                self.assertEqual(report["deck"], controls.DECK)
                self.assertEqual(report["rule_counts"], case["by_rule"])

    def test_inputs_are_the_committed_cells_and_filler(self):
        inputs = self.summary["inputs_sha256"]
        self.assertEqual(set(inputs), {controls.INV, controls.NAND, controls.FILL})
        for name, digest in inputs.items():
            path = controls.FILL_GDS if name == controls.FILL else controls.GDS / f"{name}.gds"
            self.assertEqual(digest, sha256(path))
        self.assertEqual(self.summary["widths_sites"], {controls.INV: 4, controls.NAND: 10, controls.FILL: 1})
        baseline = json.loads((controls.BASELINE).read_text())
        self.assertEqual(self.summary["coverage"], baseline["coverage"])
        self.assertEqual(self.summary["provenance"],
                         {k: v for k, v in baseline["provenance"].items() if k != "input"})

    def test_a_changed_verdict_fails_the_check(self):
        # Tamper with the saved verdict: the report must win over the summary.
        with tempfile.TemporaryDirectory() as tmp:
            copy = shutil.copytree(controls.OUT, Path(tmp) / "controls")
            path = copy / "controls.json"
            summary = json.loads(path.read_text())
            summary["cases"]["vdd-corner-unfilled"]["status"] = "clean"
            path.write_text(json.dumps(summary))
            problems = controls.check(copy)
            self.assertTrue(any("saved verdict" in p for p in problems), problems)


class ViewsTest(unittest.TestCase):
    @unittest.skipUnless(controls.db, "regenerating the views needs KLayout")
    def test_views_are_fresh_and_carry_only_well_and_rails(self):
        spec = importlib.util.spec_from_file_location("gen_fill", LAYOUT / "fill/gen_fill.py")
        gen_fill = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(gen_fill)
        views = gen_fill.views()
        self.assertEqual(set(views), {"s5l_fill_1.gds", "s5l_fill_1.lef"})
        for name, data in views.items():
            self.assertEqual((LAYOUT / "fill" / name).read_bytes(), data)
        layout = controls.db.Layout()
        layout.read(str(LAYOUT / "fill/s5l_fill_1.gds"))
        top = layout.top_cell()
        self.assertEqual((layout.dbu, top.name), (0.001, "s5l_fill_1"))
        layers = {str(layout.get_info(layer)): top.shapes(layer).size() for layer in layout.layer_indexes()}
        self.assertEqual(layers, {"31/0": 1, "8/0": 2, "8/25": 2})
        def corners(shape):
            b = shape.box
            return (b.left, b.bottom, b.right, b.top)

        self.assertEqual([corners(s) for s in top.shapes(layout.layer(31, 0)).each()], [(-135, 1600, 460, 3360)])
        rails = sorted(corners(shape) for shape in top.shapes(layout.layer(8, 0)).each())
        self.assertEqual(rails, [(0, -220, 420, 220), (0, 3140, 420, 3580)])
        labels = sorted((s.text_string, s.text_pos.x, s.text_pos.y)
                        for s in top.shapes(layout.layer(8, 25)).each() if s.is_text())
        self.assertEqual(labels, [("VDD", 210, 3360), ("VSS", 210, 0)])
        self.assertIn("  CLASS CORE SPACER ;", views["s5l_fill_1.lef"].decode())
        self.assertIn("  SIZE 0.420 BY 3.360 ;", views["s5l_fill_1.lef"].decode())


if __name__ == "__main__":
    unittest.main()
