"""Offline checks on the DRC and LVS census, at its recorded input revisions.

The 2026-12-25 and 2026-12-28 sections report the streams as drawn before
issue #222 resized the output PMOS of three NAND cells. Their input digests
come from the bytes at 2bcf44d3210eab8cd4dab2e3cf3505882450a7eb
(pre-resize.sha256). The December 29 streams survive in the clocked routed
snapshot. The January 1 section checks the working tree.
"""

import contextlib
import hashlib
import importlib.util
import io
import json
import re
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
spec = importlib.util.spec_from_file_location("census", HERE / "census.py")
census = importlib.util.module_from_spec(spec)
spec.loader.exec_module(census)
from census_row import OUTPUT_STAGE_GDS

FIRST = "## 2026-12-25 · "
ADDED = "## 2026-12-28 · "
RESIZED = "## 2026-12-29 · "
TAPS = "## 2027-01-01 · "
SIZED = ("s5l_nand3_1", "s5l_nand3b_1", "s5l_nand4_1")
# Where each section's reports live, relative to this directory.
FIRST_REPORTS, RESIZED_REPORTS = "", "output-stage"


def report_path(reports, *parts):
    """A report's path relative to this directory, as the README links it."""
    return Path(reports, *parts).as_posix()


def read(reports, *parts):
    return json.loads((HERE / report_path(reports, *parts)).read_text())


def digest(data):
    return hashlib.sha256(data).hexdigest()


def names(file):
    return (HERE / file).read_text().splitlines()


# sha256sum --check also verifies these paths in the detached historical replay.
PRE_RESIZE = {path: checksum for checksum, path in
              (line.split() for line in (HERE / "pre-resize.sha256").read_text().splitlines())}


class CensusTest(unittest.TestCase):
    def inputs(self, name, reports):
        gds = OUTPUT_STAGE_GDS if reports == RESIZED_REPORTS else census.GDS
        return (ROOT / gds / f"{name}.gds").read_bytes(), (ROOT / f"design/netlists/{name}.spice").read_bytes()

    def check_cells(self, cells, section, reports):
        coverage = read(FIRST_REPORTS, "controls", "row.json")["coverage"]
        options = read(FIRST_REPORTS, "lvs", "s5l_inv_1.json")["options"]
        provenance = read(FIRST_REPORTS, "drc", "s5l_inv_1.json")["provenance"]
        for name in cells:
            with self.subTest(cell=name):
                drc, lvs = read(reports, "drc", f"{name}.json"), read(reports, "lvs", f"{name}.json")
                if reports == FIRST_REPORTS:
                    layout_hash = PRE_RESIZE[f"layout/gds/{name}.gds"]
                    reference_hash = PRE_RESIZE[f"design/netlists/{name}.spice"]
                else:
                    gds, spice = self.inputs(name, reports)
                    layout_hash, reference_hash = digest(gds), digest(spice)
                for report in (drc, lvs):
                    self.assertEqual(report["top"], name)
                    self.assertEqual(report["provenance"]["input"]["content_hash"], f"sha256:{layout_hash}")
                    for key in ("klt_version", "klayout_version", "deck"):
                        self.assertEqual(report["provenance"][key], provenance[key])
                self.assertEqual(drc["coverage"], coverage)
                self.assertEqual(lvs["environment"]["reference_sha256"], reference_hash)
                self.assertEqual(lvs["environment"]["layout_sha256"], layout_hash)
                self.assertEqual(lvs["options"], options)
                self.assertEqual(lvs["category_counts"], {"device.body_unverified": 2})
                self.assertEqual(lvs["power_connectivity"]["status"], "unchecked")

                rules = ", ".join(drc["rule_counts"]) or "—"
                findings = ", ".join(lvs["category_counts"]) or "—"
                row = (f"[{drc['status']}]({report_path(reports, 'drc', f'{name}.json')}) | {rules} | "
                       f"[{lvs['status']}]({report_path(reports, 'lvs', f'{name}.json')}) | {findings} |")
                self.assertRegex(section, rf"(?m)^\| `{name}` \| (yes|no) \| {re.escape(row)}$")

    def section(self, start, end):
        return (HERE / "README.md").read_text().split(start, 1)[1].split(end, 1)[0]

    def test_pre_resize_sections(self):
        # Both dated sections, including the finger counts verified by the original
        # census at 2bcf44d3. Later generator changes cannot change their meaning.
        self.assertEqual(digest(self.section(FIRST, RESIZED).encode()),
                         "929d74e0a6561aa802577c4ddcb66fa44ff3b1fbe887b1797330ae2e4e07f383")

    def test_redraw_changes_only_the_three_named_streams(self):
        for name in names("cells.txt") + names("added.txt"):
            with self.subTest(cell=name):
                gds, spice = self.inputs(name, RESIZED_REPORTS)
                self.assertEqual(digest(gds) == PRE_RESIZE[f"layout/gds/{name}.gds"], name not in SIZED)
                self.assertEqual(digest(spice) == PRE_RESIZE[f"design/netlists/{name}.spice"], name not in SIZED)

    def test_cell_reports_and_summary(self):
        first, added = names("cells.txt"), names("added.txt")
        self.assertEqual(len(first), 35)
        self.assertEqual(len(added), 4)
        self.assertFalse(set(first) & set(added))
        for directory in (HERE / "drc", HERE / "lvs"):
            self.assertEqual({p.stem for p in directory.glob("*.json")}, set(first) | set(added))

        section = self.section(FIRST, ADDED)
        self.assertEqual(section.count("| `s5l_"), len(first))
        coverage = read(FIRST_REPORTS, "controls", "row.json")["coverage"]
        for key in ("layers_in_stream_without_rules", "rules_skipped", "deck_scope"):
            self.assertIn(f"`coverage.{key}` `{json.dumps(coverage[key])}`", section)
        self.assertIs(read(FIRST_REPORTS, "lvs", "s5l_inv_1.json")["options"]["combine_devices"], True)
        self.check_cells(first, section, FIRST_REPORTS)

    def test_added_cells_and_39_cell_row(self):
        first, added = names("cells.txt"), names("added.txt")
        for group in (first, added):
            self.assertEqual(group, sorted(set(group)))
        section = self.section(ADDED, RESIZED)
        self.assertEqual(section.count("| `s5l_"), len(added))
        self.check_cells(added, section, FIRST_REPORTS)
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
        self.assertEqual(width["environment"]["reference_sha256"], PRE_RESIZE["layout/drc-lvs/.cache/s5l_mux2_1.width.spice"])
        self.assertEqual(width["provenance"], baseline["provenance"])
        self.assertEqual(width["options"], baseline["options"])
        self.assertEqual(width["status"], "mismatch")
        self.assertEqual(width["category_error_counts"], {"device.property": 1, "topology": 3})

    def test_resized_cells_and_both_rows(self):
        """The 2026-12-29 section: the three cells redrawn at the resized output
        PMOS, against the committed netlists, and both rows over the committed
        streams."""
        for directory in ("drc", "lvs"):
            self.assertEqual({p.stem for p in (HERE / RESIZED_REPORTS / directory).glob("*.json")}, set(SIZED))
        section = self.section(RESIZED, TAPS)
        self.assertEqual(section.count("| `s5l_"), len(SIZED))
        self.check_cells(SIZED, section, RESIZED_REPORTS)
        self.assertIn("[DRC coverage](#drc-coverage)", section)
        self.assertIn("[LVS requests and limits](#lvs-requests-and-limits)", section)
        # The layout generator tests check the drawn fingers against SPICE. Here
        # the dated table and the reports describe the committed input bytes.
        for name in SIZED:
            self.assertIn(f"| `{name}` | no |", section)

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

    def test_tap_column_cells_and_rows(self):
        cells = names("cells.txt") + names("added.txt")
        section = self.section(TAPS, "## Reproduce")
        self.assertEqual(section.count("| `s5l_"), len(cells))
        self.check_cells(cells, section, "tap-column")
        for name in cells:
            with self.subTest(cell=name):
                old = RESIZED_REPORTS if name in SIZED else FIRST_REPORTS
                previous = read(old, "lvs", f"{name}.json")["environment"]
                lvs = read("tap-column", "lvs", f"{name}.json")
                self.assertNotEqual(lvs["environment"]["layout_sha256"], previous["layout_sha256"])
                self.assertEqual(lvs["environment"]["reference_sha256"], previous["reference_sha256"])
                self.assertEqual(read("tap-column", "drc", f"{name}.json")["status"], "clean")
                self.assertEqual(lvs["status"], "match")
        for name in ("row", "row39"):
            row = read("tap-column", "controls", f"{name}.json")
            old = read(RESIZED_REPORTS, "controls", f"{name}.json")
            self.assertEqual((row["status"], row["violation_count"], row["top"]), ("clean", 0, "row"))
            self.assertEqual(row["coverage"], old["coverage"])
            self.assertNotEqual(row["provenance"]["input"], old["provenance"]["input"])

    def test_ng_is_the_only_change(self):
        for name, count in [("s5l_inv_1", 1), ("s5l_nand2_1", 2)]:
            variant = (HERE / f"controls/{name}.ng2.spice").read_bytes()
            folded = b"w=1120n l=130n ng=2"
            self.assertEqual(variant.count(folded), count)
            original = variant.replace(folded, b"w=1120n l=130n ng=1")
            self.assertEqual(digest(original), PRE_RESIZE[f"design/netlists/{name}.spice"])
            for combine in (True, False):
                base = read(FIRST_REPORTS, *(("lvs", f"{name}.json") if combine else ("controls", f"{name}.uncombined.json")))
                suffix = "" if combine else ".uncombined"
                changed = read(FIRST_REPORTS, "controls", f"{name}.ng2{suffix}.json")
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
        self.assertEqual(width["environment"]["reference_sha256"], PRE_RESIZE["layout/drc-lvs/.cache/s5l_inv_1.width.spice"])
        self.assertEqual(width["provenance"], inv["provenance"])
        self.assertEqual(width["status"], "mismatch")
        self.assertEqual(width["options"], inv["options"])
        self.assertEqual(width["category_error_counts"]["device.property"], 1)

    def test_populated_output_directory_is_refused_and_left_intact(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            report = out / "drc/s5l_nand3_1.json"
            report.parent.mkdir()
            report.write_text("earlier evidence\n")
            argv = ["census.py", "--out", str(out), "--cells", "s5l_nand3_1", "--no-controls"]
            with mock.patch("sys.argv", argv), mock.patch.object(census.toolchain_pin, "check") as toolchain, \
                    contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
                census.main()
            self.assertEqual(error.exception.code, 2)
            toolchain.assert_not_called()
            self.assertEqual(sorted(p.relative_to(out).as_posix() for p in out.rglob("*")),
                             ["drc", "drc/s5l_nand3_1.json"])
            self.assertEqual(report.read_text(), "earlier evidence\n")


if __name__ == "__main__":
    unittest.main()
