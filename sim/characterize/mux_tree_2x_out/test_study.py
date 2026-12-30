#!/usr/bin/env python3
"""Unit tests and committed-file checks of the issue #377 study. No PDK, no SPICE."""
import importlib.util
import json
import pathlib
import sys
import tempfile
import unittest

HERE = pathlib.Path(__file__).resolve().parent


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


compare = load("mux_tree_2x_compare", HERE / "compare.py")
requests = load("mux_tree_2x_gen_requests", HERE / "gen_requests.py")
functional = load("mux_tree_2x_functional", HERE / "functional" / "check_functional.py")

ONE = "* c\nXMN10 X a n VSS m w=740n l=130n ng=1 m=1\n"
TWO = "* other\nXMN10 X a n VSS m w=1480n l=130n ng=2 m=1\n"


class VariantTest(unittest.TestCase):
    def test_reports_only_resized_devices(self):
        self.assertEqual(compare.variant_changes(ONE, TWO),
                         {"XMN10": (("740n", "1"), ("1480n", "2"))})
        self.assertEqual(compare.variant_changes(ONE, ONE), {})

    def test_refuses_any_other_difference(self):
        for bad in (TWO.replace(" a ", " b "), TWO.replace("l=130n", "l=150n"), TWO + "XMN0 a b c d m\n"):
            with self.assertRaises(ValueError):
                compare.variant_changes(ONE, bad)

    def test_committed_variant(self):
        compare.check_variant()


class NumbersTest(unittest.TestCase):
    def test_ratio_skips_reference_values_under_the_floor(self):
        self.assertEqual(compare.ratio([[0.01, 1.0, 2.0]], [[9.0, 2.0, 2.0]]), "1.50 (1.00 to 2.00)")

    def test_passing_load_and_slews_over(self):
        data = {"grid": ([0.1], [0.001, 0.3]), "arcs": {("A0", "rise"): {
            "delay": [[1.0, 3.0]], "slew": [[1.0, 2.6]]}}}
        self.assertEqual(compare.passing_text(data), "0.001 pF")
        self.assertEqual(compare.slews_over({"ss": {"k": data}}),
                         [("ss", "k", "A0", "rise", 0.1, 0.3, 2.6)])
        self.assertEqual(compare.worst(data, "delay"), (3.0, "A0", "rise", 0.1, 0.3))


class FunctionalTest(unittest.TestCase):
    def test_flags_a_wrong_or_intermediate_level(self):
        expect = functional.base.function()[1]
        good = [1.2 * expect(s) for s in functional.base.states()]
        self.assertEqual(functional.evaluate(good, 1.2, expect)["mismatches"], [])
        bad = list(good)
        bad[0] = 0.6
        self.assertEqual(len(functional.evaluate(bad, 1.2, expect)["mismatches"]), 1)


class PdkMarkerTest(unittest.TestCase):
    def test_reads_either_install_layout(self):
        for name, text in ((".fetched-version", "abc123\n"), (".pdk-store.json", '{"version": "abc123"}')):
            with tempfile.TemporaryDirectory() as tmp:
                pdk = pathlib.Path(tmp)
                (pdk / name).write_text(text)
                self.assertEqual(functional.pdk_commit(pdk), "abc123", name)


class LibraryConditionsTest(unittest.TestCase):
    """Uses the committed #360 tree libraries as real Liberty inputs."""

    def lib(self, corner):
        return compare.base.lib_paths(corner)["tree"]

    def test_accepts_each_corner(self):
        for corner in compare.CORNERS:
            compare.check_conditions(self.lib(corner), corner)

    def test_refuses_a_swapped_corner(self):
        with self.assertRaises(ValueError):
            compare.check_conditions(self.lib("ff_1p32v_m40c"), compare.SS)

    def test_refuses_one_wrong_condition(self):
        text = self.lib(compare.SS).read_text()
        for old, new in (("nom_voltage : 1.08", "nom_voltage : 1.2"),
                         ("nom_temperature : 125", "nom_temperature : 25"),
                         ("    voltage : 1.08", "    voltage : 1.2"),
                         ("    temperature : 125", "    temperature : 25"),
                         ('default_operating_conditions : "ss', 'default_operating_conditions : "tt')):
            self.assertIn(old, text)
            with tempfile.TemporaryDirectory() as tmp:
                path = pathlib.Path(tmp) / "x.lib"
                path.write_text(text.replace(old, new))
                with self.assertRaises(ValueError, msg=old):
                    compare.check_conditions(path, compare.SS)


class EngineNoteTest(unittest.TestCase):
    def test_reports_the_recorded_engine(self):
        src = {(c, k): (None, None, None, f"ngspice-{n}") for c in compare.CORNERS
               for n, k in enumerate(compare.CIRCUITS, 46)}
        self.assertIn("tree 2x ngspice-48", compare.engine_note(src))


class PlacementRecordTest(unittest.TestCase):
    """Reads the committed trial record; the router itself is not rerun here."""

    def setUp(self):
        record = json.loads((HERE / "placement" / "results.json").read_text())
        self.record = record
        self.trials = {(t["settings"], t["circuit"], t["stage_order"]): t for t in record["trials"]}

    def test_every_combination_was_tried(self):
        self.assertEqual(len(self.trials), 8)
        for t in self.trials.values():
            self.assertIn("width_nm" if t["placed"] else "diagnostic", t)

    def test_1x_control_reproduces_upstream_gds(self):
        control = self.trials["upstream", "1x", True]
        self.assertEqual(control["gds_sha256"], self.record["upstream_1x_gds_sha256"])


class FreshnessTest(unittest.TestCase):
    def test_requests_are_fresh(self):
        for corner in ("tt", "ff", "ss"):
            path = HERE / "requests" / f"{corner}.request.json"
            self.assertEqual(path.read_text(), requests.build(corner), path.name)

    # The characterization is still to be run (issue #377). This activates as soon
    # as records/ or a comparison file exists, so a partial set of records fails.
    @unittest.skipUnless(any((HERE / n).exists() for n in ("records", "comparison.md", "comparison.csv")),
                         "no 2x-tree characterization record yet (issue #377)")
    def test_comparison_is_fresh(self):
        self.assertEqual(compare.main(["--check"]), 0)


if __name__ == "__main__":
    sys.exit(unittest.main())
