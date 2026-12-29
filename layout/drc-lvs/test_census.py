"""Offline checks on the DRC and LVS census, at its recorded input revisions.

The 2026-12-25 and 2026-12-28 sections report the streams as drawn before
issue #222 resized the output PMOS of three NAND cells. Their inputs are
reproduced here from the pinned engines with the output-stage override
removed, and every report hash is checked against that. The 2026-12-29
section reports the working tree.
"""

import hashlib
import importlib.util
import json
import re
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "layout"))
import gen_layouts

sys.path.insert(0, str(ROOT / "design"))
import gen_netlists as design

spec = importlib.util.spec_from_file_location("census", HERE / "census.py")
census = importlib.util.module_from_spec(spec)
spec.loader.exec_module(census)

FIRST = "## 2026-12-25 · "
ADDED = "## 2026-12-28 · "
RESIZED = "## 2026-12-29 · "
SIZED = ("s5l_nand3_1", "s5l_nand3b_1", "s5l_nand4_1")
# Where each section's reports live, relative to this directory.
FIRST_REPORTS, RESIZED_REPORTS = "", "output-stage"


def report_path(reports, *parts):
    """A report's path relative to this directory, as the README links it."""
    return "/".join((reports, *parts)) if reports else "/".join(parts)


def read(reports, *parts):
    return json.loads((HERE / report_path(reports, *parts)).read_text())


def digest(data):
    return hashlib.sha256(data).hexdigest()


def names(file):
    return (HERE / file).read_text().splitlines()


def generated(config):
    """The GDS the pinned layout engine draws for the config."""
    return gen_layouts.engine.generate(config)


def without_sizing(config):
    config.pop("sizing", None)
    return config


class CensusTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        config = design.build_config()
        del config["process"]["output_stage_sizing"], config["sizing"]
        cls.pre_resize_netlists = design.engine.generate(config, config_name=design.CONFIG_NAME)

    def pre_resize(self, name):
        """The inputs of the first two sections: what the pinned engines draw
        for `name` without the output-stage override (GDS bytes, SPICE bytes)."""
        config = without_sizing(gen_layouts.build_config([name]))
        return generated(config)[f"{name}.gds"], self.pre_resize_netlists[f"{name}.spice"].encode()

    def current(self, name):
        """The inputs of the 2026-12-29 section: the committed streams."""
        return (ROOT / f"layout/gds/{name}.gds").read_bytes(), (ROOT / f"design/netlists/{name}.spice").read_bytes()

    def drawn_ng(self, name, sized):
        """The finger counts the engine draws for `name`, with or without the override."""
        config = gen_layouts.build_config([name]) if sized else without_sizing(gen_layouts.build_config([name]))
        cell = config["cells"][0]
        gn = gen_layouts.engine.gn
        return [d[-1] for d in gn.build(cell, config["process"], gn.contact_floor_nm(config["layout"]), gn.output_stage_units(config, cell)).devices]

    def check_cells(self, cells, section, reports, inputs, sized):
        config = gen_layouts.build_config()
        pin = read(FIRST_REPORTS, "../toolchain.json")["klt"]
        coverage = read(FIRST_REPORTS, "controls", "row.json")["coverage"]
        options = read(FIRST_REPORTS, "lvs", "s5l_inv_1.json")["options"]
        deck = read(FIRST_REPORTS, "drc", "s5l_inv_1.json")["provenance"]["deck"]
        for name in cells:
            with self.subTest(cell=name):
                drc, lvs = read(reports, "drc", f"{name}.json"), read(reports, "lvs", f"{name}.json")
                gds, spice = inputs(name)
                for report in (drc, lvs):
                    self.assertEqual(report["top"], name)
                    self.assertEqual(report["provenance"]["input"]["content_hash"], f"sha256:{digest(gds)}")
                    self.assertEqual(report["provenance"]["klt_version"], pin["version_reported"])
                    self.assertEqual(report["provenance"]["deck"], deck)
                self.assertEqual(drc["coverage"], coverage)
                self.assertEqual(lvs["environment"]["reference_sha256"], digest(spice))
                self.assertEqual(lvs["options"], options)
                self.assertEqual(lvs["category_counts"], {"device.body_unverified": 2})
                self.assertEqual(lvs["power_connectivity"]["status"], "unchecked")

                committed = [int(n) for n in re.findall(rb" ng=(\d+)", spice)]
                drawn = self.drawn_ng(name, sized)
                self.assertEqual(len(committed), len(drawn))
                differs = "yes" if committed != drawn else "no"
                rules = ", ".join(drc["rule_counts"]) or "—"
                findings = ", ".join(lvs["category_counts"]) or "—"
                self.assertIn(
                    f"| `{name}` | {differs} | [{drc['status']}]({report_path(reports, 'drc', f'{name}.json')}) | {rules} | "
                    f"[{lvs['status']}]({report_path(reports, 'lvs', f'{name}.json')}) | {findings} |",
                    section,
                )

    def section(self, start, end):
        return (HERE / "README.md").read_text().split(start, 1)[1].split(end, 1)[0]

    def test_pre_resize_streams_are_the_engines_without_the_override(self):
        """The three resized cells differ from their pre-resize streams in GDS
        and SPICE alike; every other cell's pre-resize stream is its committed one."""
        for name in names("cells.txt") + names("added.txt"):
            with self.subTest(cell=name):
                old_gds, old_spice = self.pre_resize(name)
                gds, spice = self.current(name)
                self.assertEqual((old_gds == gds, old_spice == spice), (name not in SIZED, name not in SIZED))

    def test_cell_reports_and_summary(self):
        first, added = names("cells.txt"), names("added.txt")
        self.assertEqual(len(first), 35)
        self.assertEqual(len(added), 4)
        self.assertFalse(set(first) & set(added))
        selected = {c["name"]: c for c in gen_layouts.build_config()["cells"]}
        self.assertEqual({p.stem for p in (ROOT / "layout/gds").glob("*.gds")}, selected.keys())
        self.assertEqual(selected.keys(), set(first) | set(added))
        for directory in (HERE / "drc", HERE / "lvs"):
            self.assertEqual({p.stem for p in directory.glob("*.json")}, set(first) | set(added))

        section = self.section(FIRST, ADDED)
        self.assertEqual(section.count("| `s5l_"), len(first))
        coverage = read(FIRST_REPORTS, "controls", "row.json")["coverage"]
        for key in ("layers_in_stream_without_rules", "rules_skipped", "deck_scope"):
            self.assertIn(f"`coverage.{key}` `{json.dumps(coverage[key])}`", section)
        self.assertIs(read(FIRST_REPORTS, "lvs", "s5l_inv_1.json")["options"]["combine_devices"], True)
        self.check_cells(first, section, FIRST_REPORTS, self.pre_resize, sized=False)

    def test_added_cells_and_39_cell_row(self):
        first, added = names("cells.txt"), names("added.txt")
        for group in (first, added):
            self.assertEqual(group, sorted(set(group)))
        section = self.section(ADDED, RESIZED)
        self.assertEqual(section.count("| `s5l_"), len(added))
        self.check_cells(added, section, FIRST_REPORTS, self.pre_resize, sized=False)
        self.assertIn("[DRC coverage](#drc-coverage)", section)

        row = read(FIRST_REPORTS, "controls", "row39.json")
        first_row = read(FIRST_REPORTS, "controls", "row.json")
        self.assertEqual(row["status"], "clean")
        self.assertEqual(row["top"], "row")
        self.assertEqual(row["coverage"], first_row["coverage"])
        for key in ("klt_version", "klayout_version", "deck"):
            self.assertEqual(row["provenance"][key], first_row["provenance"][key])

        placements = census.row39(first, added)
        order = list(dict.fromkeys(name for name, _ in placements))
        self.assertEqual(order, sorted(first + added))
        self.assertEqual(len(placements), 39 + 2 * len(added))
        for name in order:
            at = [i for i, p in enumerate(placements) if p[0] == name]
            if name in added:
                # Itself, then itself again, then its own left-right mirror.
                self.assertEqual(
                    [placements[i] for i in at], [(name, False), (name, False), (name, True)]
                )
                self.assertEqual(at, list(range(at[0], at[0] + 3)))
            else:
                self.assertEqual([placements[i] for i in at], [(name, False)])

        baseline, width = read(FIRST_REPORTS, "lvs", "s5l_mux2_1.json"), read(FIRST_REPORTS, "controls", "s5l_mux2_1.width.json")
        original = (ROOT / "design/netlists/s5l_mux2_1.spice").read_bytes()
        self.assertEqual(original.count(b"w=740n"), 2)
        changed = original.replace(b"w=740n", b"w=940n", 1)
        self.assertEqual(width["environment"]["reference_sha256"], hashlib.sha256(changed).hexdigest())
        self.assertEqual(width["provenance"], baseline["provenance"])
        self.assertEqual(width["options"], baseline["options"])
        self.assertEqual(width["status"], "mismatch")
        self.assertEqual(width["category_error_counts"], {"device.property": 1, "topology": 3})

    def test_resized_cells_and_both_rows(self):
        """The 2026-12-29 section: the three cells redrawn at the resized output
        PMOS, against the committed netlists, and both rows over the committed
        streams. The committed streams are the pinned engines' output with the
        override."""
        for directory in ("drc", "lvs"):
            self.assertEqual({p.stem for p in (HERE / RESIZED_REPORTS / directory).glob("*.json")}, set(SIZED))
        section = self.section(RESIZED, "## Reproduce")
        self.assertEqual(section.count("| `s5l_"), len(SIZED))
        self.check_cells(SIZED, section, RESIZED_REPORTS, self.current, sized=True)
        self.assertIn("[DRC coverage](#drc-coverage)", section)
        self.assertIn("[LVS requests and limits](#lvs-requests-and-limits)", section)
        netlists = design.engine.generate(design.build_config(), config_name=design.CONFIG_NAME)
        for name in SIZED:
            with self.subTest(cell=name):
                gds, spice = self.current(name)
                self.assertEqual(generated(gen_layouts.build_config([name]))[f"{name}.gds"], gds)
                self.assertEqual(netlists[f"{name}.spice"].encode(), spice)
                # Drawn as committed, finger count included: the section's `no`.
                self.assertEqual(self.drawn_ng(name, sized=True), [int(n) for n in re.findall(rb" ng=(\d+)", spice)])

        first_row = read(FIRST_REPORTS, "controls", "row.json")
        for name in ("row", "row39"):
            with self.subTest(row=name):
                row = read(RESIZED_REPORTS, "controls", f"{name}.json")
                self.assertEqual(
                    (row["status"], row["violation_count"], row["top"], row["file"]),
                    ("clean", 0, "row", {"path": None, "scope": "external"}),
                )
                self.assertEqual(row["coverage"], first_row["coverage"])
                for key in ("klt_version", "klayout_version", "deck"):
                    self.assertEqual(row["provenance"][key], first_row["provenance"][key])
                # The same placements over streams that differ in three cells.
                self.assertNotEqual(row["provenance"]["input"], read(FIRST_REPORTS, "controls", f"{name}.json")["provenance"]["input"])
                self.assertIn(f"]({report_path(RESIZED_REPORTS, 'controls', f'{name}.json')})", section)
        self.assertEqual({p.stem for p in (HERE / RESIZED_REPORTS / "controls").glob("*.json")}, {"row", "row39"})

    def test_ng_is_the_only_change(self):
        for name, count in [("s5l_inv_1", 1), ("s5l_nand2_1", 2)]:
            original = (ROOT / f"design/netlists/{name}.spice").read_bytes()
            variant = HERE / f"controls/{name}.ng2.spice"
            self.assertEqual(original.count(b"w=1120n l=130n ng=1"), count)
            self.assertEqual(
                variant.read_bytes(), original.replace(b"w=1120n l=130n ng=1", b"w=1120n l=130n ng=2")
            )
            for combine in (True, False):
                base = read(FIRST_REPORTS, *(("lvs", f"{name}.json") if combine else ("controls", f"{name}.uncombined.json")))
                suffix = "" if combine else ".uncombined"
                changed = read(FIRST_REPORTS, "controls", f"{name}.ng2{suffix}.json")
                self.assertIs(base["options"]["combine_devices"], combine)
                self.assertEqual(
                    base["environment"]["reference_sha256"], hashlib.sha256(original).hexdigest()
                )
                self.assertEqual(changed["environment"]["reference_sha256"], digest(variant.read_bytes()))
                # Only reference paths and digests may differ between reports.
                for report in (base, changed):
                    del report["reference"]
                    del report["environment"]["reference_sha256"]
                    del report["environment"]["reference_netlist_closure"]
                self.assertEqual(base, changed)
                self.assertEqual(base["status"], "match" if combine or name == "s5l_inv_1" else "mismatch")

    def test_row_and_negative_controls(self):
        row = read(FIRST_REPORTS, "controls", "row.json")
        self.assertEqual(row["status"], "clean")
        self.assertEqual(row["top"], "row")
        self.assertEqual(read(FIRST_REPORTS, "drc", "s5l_inv_1.json")["status"], "clean")
        spacing = read(FIRST_REPORTS, "controls", "spacing.json")
        self.assertEqual(spacing["status"], "violations")
        self.assertEqual(spacing["coverage"], row["coverage"])
        self.assertEqual(spacing["rule_counts"], {"metal1.space.1": 1})
        inv = read(FIRST_REPORTS, "lvs", "s5l_inv_1.json")
        self.assertEqual(inv["status"], "match")
        width = read(FIRST_REPORTS, "controls", "width.json")
        original = (ROOT / "design/netlists/s5l_inv_1.spice").read_bytes()
        changed = original.replace(b"w=740n", b"w=940n", 1)
        self.assertEqual(width["environment"]["reference_sha256"], hashlib.sha256(changed).hexdigest())
        self.assertEqual(width["provenance"], inv["provenance"])
        self.assertEqual(width["status"], "mismatch")
        self.assertEqual(width["options"], inv["options"])
        self.assertEqual(width["category_error_counts"]["device.property"], 1)


if __name__ == "__main__":
    unittest.main()
