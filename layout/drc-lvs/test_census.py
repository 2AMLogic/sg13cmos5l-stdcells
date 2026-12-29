"""Offline checks on the DRC and LVS census, at its recorded input revisions."""

import hashlib
import importlib.util
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "layout"))
import gen_layouts

spec = importlib.util.spec_from_file_location("census", HERE / "census.py")
census = importlib.util.module_from_spec(spec)
spec.loader.exec_module(census)

FIRST = "## 2026-12-25 · "
ADDED = "## 2026-12-28 · "


def read(path):
    return json.loads((HERE / path).read_text())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def names(file):
    return (HERE / file).read_text().splitlines()

# Output PMOS devices resized in the netlists but not yet in the layouts.
RESIZED = {
    "s5l_nand3_1": ("XMP0", "XMP1", "XMP2"),
    "s5l_nand3b_1": ("XMP1", "XMP2", "XMP3"),
    "s5l_nand4_1": ("XMP0", "XMP1", "XMP2", "XMP3"),
}
NEW_SIZE, OLD_SIZE = b"w=1680n l=130n ng=2", b"w=1120n l=130n ng=1"


class CensusTest(unittest.TestCase):
    def check_reference(self, path, expected_hash):
        reference = path.read_bytes()
        # Until #222, only undo the ten output PMOS changes since the census,
        # each on its own named device.
        for device in RESIZED.get(path.stem, ()):
            line = rb"(?m)^(" + device.encode() + rb" .* )" + re.escape(NEW_SIZE) + rb"(?= )"
            reference, count = re.subn(line, rb"\g<1>" + OLD_SIZE, reference)
            self.assertEqual(count, 1, f"{path.name}: {device} is not resized")
        self.assertEqual(hashlib.sha256(reference).hexdigest(), expected_hash, path.name)
        return reference

    def test_reference_hash_detects_changed_line_endings(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name in ("s5l_buf_1", *RESIZED):
                with self.subTest(cell=name):
                    original = ROOT / f"design/netlists/{name}.spice"
                    changed = Path(tmp) / original.name
                    changed.write_bytes(original.read_bytes().replace(b"\n", b"\r\n"))
                    expected = read(f"lvs/{name}.json")["environment"]["reference_sha256"]
                    with self.assertRaisesRegex(AssertionError, expected):
                        self.check_reference(changed, expected)

    def test_resize_on_the_wrong_device_is_rejected(self):
        """Same width counts, but XMP1's sizing moved to the input inverter."""
        original = ROOT / "design/netlists/s5l_nand3b_1.spice"
        lines = original.read_bytes().split(b"\n")
        for i, line in enumerate(lines):
            if line.startswith(b"XMP0 "):
                lines[i] = line.replace(OLD_SIZE, NEW_SIZE)
            elif line.startswith(b"XMP1 "):
                lines[i] = line.replace(NEW_SIZE, OLD_SIZE)
        swapped = b"\n".join(lines)
        self.assertEqual(swapped.count(NEW_SIZE), original.read_bytes().count(NEW_SIZE))
        with tempfile.TemporaryDirectory() as tmp:
            changed = Path(tmp) / original.name
            changed.write_bytes(swapped)
            expected = read("lvs/s5l_nand3b_1.json")["environment"]["reference_sha256"]
            with self.assertRaisesRegex(AssertionError, "XMP1 is not resized"):
                self.check_reference(changed, expected)

    def check_cells(self, cells, section):
        config = gen_layouts.build_config()
        pin = read("../toolchain.json")["klt"]
        coverage = read("controls/row.json")["coverage"]
        options = read("lvs/s5l_inv_1.json")["options"]
        deck = read("drc/s5l_inv_1.json")["provenance"]["deck"]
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
                    self.assertEqual(report["provenance"]["deck"], deck)
                self.assertEqual(drc["coverage"], coverage)
                reference = self.check_reference(spice, lvs["environment"]["reference_sha256"])
                self.assertEqual(lvs["options"], options)
                self.assertEqual(lvs["category_counts"], {"device.body_unverified": 2})
                self.assertEqual(lvs["power_connectivity"]["status"], "unchecked")

                drawn = gn.build(cell, config["process"], floor).devices
                committed = [int(n) for n in re.findall(rb" ng=(\d+)", reference)]
                self.assertEqual(len(committed), len(drawn))
                differs = "yes" if committed != [d[-1] for d in drawn] else "no"
                rules = ", ".join(drc["rule_counts"]) or "—"
                findings = ", ".join(lvs["category_counts"]) or "—"
                self.assertIn(
                    f"| `{name}` | {differs} | [{drc['status']}](drc/{name}.json) | {rules} | "
                    f"[{lvs['status']}](lvs/{name}.json) | {findings} |",
                    section,
                )

    def section(self, start, end):
        return (HERE / "README.md").read_text().split(start, 1)[1].split(end, 1)[0]

    def test_cell_reports_and_summary(self):
        first, added = names("cells.txt"), names("added.txt")
        self.assertEqual(len(first), 35)
        self.assertEqual(len(added), 4)
        self.assertFalse(set(first) & set(added))
        selected = {c["name"]: c for c in gen_layouts.build_config()["cells"]}
        self.assertEqual({p.stem for p in (ROOT / "layout/gds").glob("*.gds")}, selected.keys())
        self.assertEqual(selected.keys(), set(first) | set(added))
        cells = {name: selected[name] for name in first}
        for directory in (HERE / "drc", HERE / "lvs"):
            self.assertEqual({p.stem for p in directory.glob("*.json")}, set(first) | set(added))

        section = self.section(FIRST, ADDED)
        self.assertEqual(section.count("| `s5l_"), len(cells))
        coverage = read("controls/row.json")["coverage"]
        for key in ("layers_in_stream_without_rules", "rules_skipped", "deck_scope"):
            self.assertIn(f"`coverage.{key}` `{json.dumps(coverage[key])}`", section)
        self.assertIs(read("lvs/s5l_inv_1.json")["options"]["combine_devices"], True)
        self.check_cells(cells, section)

    def test_added_cells_and_39_cell_row(self):
        first, added = names("cells.txt"), names("added.txt")
        for group in (first, added):
            self.assertEqual(group, sorted(set(group)))
        selected = {c["name"]: c for c in gen_layouts.build_config()["cells"]}
        section = self.section(ADDED, "## Reproduce")
        self.assertEqual(section.count("| `s5l_"), len(added))
        self.check_cells({name: selected[name] for name in added}, section)
        self.assertIn("[DRC coverage](#drc-coverage)", section)

        row = read("controls/row39.json")
        first_row = read("controls/row.json")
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

        baseline, width = read("lvs/s5l_mux2_1.json"), read("controls/s5l_mux2_1.width.json")
        original = (ROOT / "design/netlists/s5l_mux2_1.spice").read_bytes()
        self.assertEqual(original.count(b"w=740n"), 2)
        changed = original.replace(b"w=740n", b"w=940n", 1)
        self.assertEqual(width["environment"]["reference_sha256"], hashlib.sha256(changed).hexdigest())
        self.assertEqual(width["provenance"], baseline["provenance"])
        self.assertEqual(width["options"], baseline["options"])
        self.assertEqual(width["status"], "mismatch")
        self.assertEqual(width["category_error_counts"], {"device.property": 1, "topology": 3})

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
