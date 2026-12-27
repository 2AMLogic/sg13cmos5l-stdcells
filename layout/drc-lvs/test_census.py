"""Offline checks on the first DRC/LVS census, at its recorded input revision."""

import hashlib
import json
import re
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "layout"))
import gen_layouts


def read(path):
    return json.loads((HERE / path).read_text())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class CensusTest(unittest.TestCase):
    def test_cell_reports_and_summary(self):
        config = gen_layouts.build_config()
        names = (HERE / "cells.txt").read_text().splitlines()
        self.assertEqual(names, sorted(set(names)))
        selected = {c["name"]: c for c in config["cells"]}
        self.assertEqual({p.stem for p in (ROOT / "layout/gds").glob("*.gds")}, selected.keys())
        cells = {name: selected[name] for name in names}
        self.assertEqual(len(cells), 35)
        for directory in (HERE / "drc", HERE / "lvs"):
            self.assertEqual({p.stem for p in directory.glob("*.json")}, cells.keys())

        summary = (HERE / "README.md").read_text()
        self.assertEqual(summary.count("| `s5l_"), len(cells))
        pin = read("../toolchain.json")["klt"]
        coverage = read("controls/row.json")["coverage"]
        for key in ("layers_in_stream_without_rules", "rules_skipped", "deck_scope"):
            self.assertIn(f"`coverage.{key}` `{json.dumps(coverage[key])}`", summary)
        options = read("lvs/s5l_inv_1.json")["options"]
        self.assertIs(options["combine_devices"], True)
        gn = gen_layouts.engine.gn
        floor = gn.contact_floor_nm(config["layout"])
        for name, cell in cells.items():
            with self.subTest(cell=name):
                drc, lvs = read(f"drc/{name}.json"), read(f"lvs/{name}.json")
                spice = ROOT / f"design/netlists/{name}.spice"
                layout_hash = digest(ROOT / f"layout/gds/{name}.gds")
                for report in (drc, lvs):
                    self.assertEqual(report["top"], name)
                    self.assertEqual(report["provenance"]["input"]["content_hash"], f"sha256:{layout_hash}")
                    self.assertEqual(report["provenance"]["klt_version"], pin["version_reported"])
                self.assertEqual(drc["coverage"], coverage)
                self.assertEqual(lvs["environment"]["reference_sha256"], digest(spice))
                self.assertEqual(lvs["options"], options)
                self.assertEqual(lvs["category_counts"], {"device.body_unverified": 2})
                self.assertEqual(lvs["power_connectivity"]["status"], "unchecked")

                drawn = gn.build(cell, config["process"], floor).devices
                committed = [int(n) for n in re.findall(r" ng=(\d+)", spice.read_text())]
                self.assertEqual(len(committed), len(drawn))
                differs = "yes" if committed != [d[-1] for d in drawn] else "no"
                rules = ", ".join(drc["rule_counts"]) or "—"
                findings = ", ".join(lvs["category_counts"]) or "—"
                self.assertIn(
                    f"| `{name}` | {differs} | [{drc['status']}](drc/{name}.json) | {rules} | "
                    f"[{lvs['status']}](lvs/{name}.json) | {findings} |",
                    summary,
                )

    def test_ng_is_the_only_change(self):
        for name, count in [("s5l_inv_1", 1), ("s5l_nand2_1", 2)]:
            original = (ROOT / f"design/netlists/{name}.spice").read_bytes()
            variant = HERE / f"controls/{name}.ng2.spice"
            self.assertEqual(original.count(b"w=1120n l=130n ng=1"), count)
            self.assertEqual(
                variant.read_bytes(), original.replace(b"w=1120n l=130n ng=1", b"w=1120n l=130n ng=2")
            )
            for combine in (True, False):
                base = read(f"lvs/{name}.json" if combine else f"controls/{name}.uncombined.json")
                suffix = "" if combine else ".uncombined"
                changed = read(f"controls/{name}.ng2{suffix}.json")
                self.assertIs(base["options"]["combine_devices"], combine)
                self.assertEqual(
                    base["environment"]["reference_sha256"], hashlib.sha256(original).hexdigest()
                )
                self.assertEqual(changed["environment"]["reference_sha256"], digest(variant))
                # Only reference paths and digests may differ between reports.
                for report in (base, changed):
                    del report["reference"]
                    del report["environment"]["reference_sha256"]
                    del report["environment"]["reference_netlist_closure"]
                self.assertEqual(base, changed)
                self.assertEqual(base["status"], "match" if combine or name == "s5l_inv_1" else "mismatch")

    def test_row_and_negative_controls(self):
        row = read("controls/row.json")
        self.assertEqual(row["status"], "clean")
        self.assertEqual(row["top"], "row")
        self.assertEqual(read("drc/s5l_inv_1.json")["status"], "clean")
        spacing = read("controls/spacing.json")
        self.assertEqual(spacing["status"], "violations")
        self.assertEqual(spacing["coverage"], row["coverage"])
        self.assertEqual(spacing["rule_counts"], {"metal1.space.1": 1})
        inv = read("lvs/s5l_inv_1.json")
        self.assertEqual(inv["status"], "match")
        width = read("controls/width.json")
        original = (ROOT / "design/netlists/s5l_inv_1.spice").read_bytes()
        changed = original.replace(b"w=740n", b"w=940n", 1)
        self.assertEqual(width["environment"]["reference_sha256"], hashlib.sha256(changed).hexdigest())
        self.assertEqual(width["provenance"], inv["provenance"])
        self.assertEqual(width["status"], "mismatch")
        self.assertEqual(width["options"], inv["options"])
        self.assertEqual(width["category_error_counts"]["device.property"], 1)


if __name__ == "__main__":
    unittest.main()
