"""Offline checks for the occupied-row census and its failing control."""

import hashlib
import json
import re
import sys
import tempfile
import unittest
from collections import Counter
from itertools import pairwise
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import flipped

SWEEPS = {"control": flipped.OUTPUT_STAGE_GDS, "flipped": flipped.GDS}


class FlippedTest(unittest.TestCase):
    def test_periodic_padding_and_offsets(self):
        widths = {"small": 2, "large": 5}
        period = 2 * sum(widths.values())
        fixed = flipped.row(widths, 0)
        checked = set()
        for phase in range(period):
            moving = flipped.row(widths, phase)
            self.assertLess(moving[0][0], -max(widths.values()))
            self.assertGreater(moving[-1][0] + widths[moving[-1][1]], period + max(widths.values()))
            for (x, name, _), (right, _, _) in pairwise(moving):
                self.assertEqual(right - x, widths[name])
            cases = list(flipped.overlaps(widths, fixed, moving))
            self.assertTrue(checked.isdisjoint(cases))
            checked.update(cases)
        self.assertEqual(checked, flipped.expected(widths))

    def test_published_sweeps(self):
        widths = {}
        for filename, source in SWEEPS.items():
            with self.subTest(filename=filename):
                report = json.loads((HERE / "tap-column" / f"{filename}.json").read_text())
                inputs = {p.stem: hashlib.sha256(p.read_bytes()).hexdigest()
                          for p in (ROOT / source).glob("*.gds")}
                self.assertEqual(len(inputs), 39)
                self.assertEqual(report["gds_sha256"], inputs)
                # Independently count offsets using the corresponding LEF, in nm.
                lef = (ROOT / source.parent / "lef/sg13cmos5l-stdcells.lef").read_text()
                macros = re.findall(r"^MACRO (\w+)\n.*?^  SIZE ([\d.]+) BY 3\.360 ;", lef, re.MULTILINE | re.DOTALL)
                spans = widths[filename] = {name: round(float(w) * 1000) for name, w in macros}
                self.assertEqual(spans.keys(), inputs.keys())
                self.assertTrue(all(w % 420 == 0 for w in spans.values()))
                total = 8 * sum((a + b) // 420 - 1 for a in spans.values() for b in spans.values())
                self.assertEqual(report["expected"], total)
                self.assertEqual(report["checked"], {"VDD": total // 2, "VSS": total // 2})
                phase, rules = 0, Counter()
                for sheet in report["sheets"]:
                    self.assertEqual(sheet["first_phase"], phase)
                    self.assertGreater(sheet["phases"], 0)
                    self.assertRegex(sheet["input"], r"^sha256:[0-9a-f]{64}$")
                    phase += sheet["phases"]
                    rules.update(sheet["rule_counts"])
                self.assertEqual(phase, 2 * sum(spans.values()) // 420)
                self.assertEqual(dict(rules), report["rule_counts"])
                baseline = json.loads((HERE / "drc/s5l_inv_1.json").read_text())
                self.assertEqual(report["coverage"], baseline["coverage"])
                self.assertEqual(report["provenance"], {k: v for k, v in baseline["provenance"].items() if k != "input"})
                if filename == "control":
                    self.assertGreater(report["rule_counts"]["activ.space.1"], 0)
                else:
                    self.assertEqual(report["rule_counts"], {})
                    self.assertTrue(all(not sheet["rule_counts"] for sheet in report["sheets"]))
        self.assertEqual(widths.keys(), SWEEPS.keys())
        census = (ROOT / "layout/census.md").read_text()
        for name, width in widths["control"].items():
            self.assertEqual(widths["flipped"][name], width + 420)
            self.assertIn(f"| `{name}` | {width} | {width + 420} |", census)

    @unittest.skipUnless(flipped.db, "regenerating the checked streams needs KLayout")
    def test_sheet_inputs_and_actual_placements(self):
        for filename, source in SWEEPS.items():
            report = json.loads((HERE / "tap-column" / f"{filename}.json").read_text())
            widths, _ = flipped.library(ROOT / source)
            target = flipped.expected(widths)
            seen = {"VDD": set(), "VSS": set()}
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "sheet.gds"
                for sheet in report["sheets"]:
                    first = sheet["first_phase"]
                    phases = range(first, first + sheet["phases"])
                    flipped.write_sheet(ROOT / source, widths, phases, path)
                    self.assertEqual("sha256:" + hashlib.sha256(path.read_bytes()).hexdigest(), sheet["input"])
                    for rail, pairs in flipped.readback(path, widths, len(phases)).items():
                        self.assertTrue(seen[rail].isdisjoint(pairs))
                        seen[rail].update(pairs)
            for rail, pairs in seen.items():
                self.assertTrue(pairs == target, f"{filename} {rail}: {len(pairs ^ target)} differences")


if __name__ == "__main__":
    unittest.main()
