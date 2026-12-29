"""The study checker's refusals (PR #368 review). Stdlib only: no klayout, PDK or EDA tool."""
import contextlib
import importlib.util
import io
import json
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_study as st  # noqa: E402

RECORD = Path(__file__).resolve().parent / "records/20261229-2824b9f"


class StudyRecordTest(unittest.TestCase):
    def setUp(self):
        build = st.ROOT / "flow/build"
        build.mkdir(parents=True, exist_ok=True)
        holder = tempfile.TemporaryDirectory(dir=build)
        self.addCleanup(holder.cleanup)
        # Same depth below the root as the committed record, so requests match.
        self.copy = Path(holder.name) / RECORD.name
        shutil.copytree(RECORD, self.copy)
        self.study = json.loads((self.copy / "study.json").read_text())

    def test_committed_inputs_are_those_of_their_widths(self):
        self.assertEqual(st.input_problems(self.copy, self.study), [])

    def test_a_width_edit_in_a_netlist_is_refused(self):
        spice = self.copy / "pairs/370x560/netlists/s5l_and2_1.spice"
        text, edits = re.subn(r"w=740n", "w=1480n", spice.read_text())
        self.assertTrue(edits)
        spice.write_text(text)
        self.assertIn("s5l_and2_1.spice", " ".join(st.input_problems(self.copy, self.study)))
        self.assertNotEqual(st.characterization(self.copy, self.study), self.study["characterization"])

    def test_another_pairs_comparison_under_this_name_is_refused(self):
        here = self.copy.relative_to(st.ROOT).as_posix()
        for path in self.copy.glob("bench/**/*.json"):
            path.write_text(path.read_text().replace(RECORD.relative_to(st.ROOT).as_posix(), here))
        bench = self.copy / "bench"
        shutil.rmtree(bench / "C_370x560")
        shutil.copytree(bench / "C_500x800", bench / "C_370x560")
        shutil.copyfile(bench / "C_500x800.config.json", bench / "C_370x560.config.json")
        problems = st.bench_problems(self.copy, self.study, "C", "370x560")
        self.assertEqual(problems, ["C_370x560: the saved configuration is not that of this pair and cell set"])

    def test_restrict_twice_keeps_the_missing_cells(self):
        missing = self.study["not_characterized"]
        self.assertTrue(any(missing.values()))
        for _ in range(2):
            with contextlib.redirect_stdout(io.StringIO()):
                st.restrict(self.copy)
            self.assertEqual(json.loads((self.copy / "study.json").read_text())["not_characterized"], missing)

    def test_the_width_comparison_has_one_cell_set(self):
        common = self.study["sets"]["C"]
        self.assertEqual(common["pairs"], [st.key(p) for p in st.PAIRS])
        self.assertTrue(common["cells"])

    def stored_claims(self):
        """The committed claims, standing in for a regeneration (which needs klayout)."""
        study = json.loads((RECORD / "study.json").read_text())
        return {"placement": study["placement"], "finger_differences": study["finger_differences"],
                "pdk_size_um": study["pdk_size_um"],
                "lef": {st.key(p): (RECORD / "pairs" / st.key(p) / "cells.lef").read_bytes() for p in st.PAIRS}}

    def assert_width_and_finger_edits_refused(self, built):
        self.assertEqual(st.physical_problems(self.copy, self.study, built), [])
        self.study["placement"]["370x560"]["s5l_and2_1"]["width_um"] = 33.6
        self.assertTrue(self.study["finger_differences"]["500x800"])
        self.study["finger_differences"]["500x800"] = {}
        problems = " ".join(st.physical_problems(self.copy, self.study, built))
        self.assertIn("370x560: study.json placement of s5l_and2_1", problems)
        self.assertIn("500x800: study.json finger_differences", problems)

    def test_an_edited_width_or_dropped_finger_difference_is_refused(self):
        self.assert_width_and_finger_edits_refused(self.stored_claims())

    @unittest.skipUnless(importlib.util.find_spec("klayout"), "regeneration needs klayout")
    def test_the_generator_refuses_those_edits(self):
        (st.ROOT / "flow/build").mkdir(parents=True, exist_ok=True)
        built = dict(st.replay_physical(), pdk_size_um=self.study["pdk_size_um"])
        self.assert_width_and_finger_edits_refused(built)

    def test_a_fully_characterized_study_needs_no_restrict(self):
        full = (RECORD / "pairs/740x1120/tt.lib").read_bytes()  # every catalog cell
        for pair in st.PAIRS:
            (self.copy / "pairs" / st.key(pair) / "tt.lib").write_bytes(full)
        del self.study["not_characterized"]
        for s in self.study["sets"].values():
            s["cells"] = s.pop("placing")
        (self.copy / "study.json").write_text(json.dumps(self.study))
        shutil.rmtree(self.copy / "bench")
        with mock.patch.object(st, "run_comparison", return_value={"designs": {}}), \
                contextlib.redirect_stdout(io.StringIO()):
            st.benchmark(self.copy)
        study = json.loads((self.copy / "study.json").read_text())
        for field, value in st.subsets(self.copy, study).items():
            self.assertEqual(study[field], value, field)
        self.assertFalse(any(study["not_characterized"].values()))

    def test_a_failed_comparison_is_not_published_or_skipped(self):
        shutil.rmtree(self.copy / "bench")
        with mock.patch.object(st.rb.shared, "load_config"), \
                mock.patch.object(st.rb.shared, "build_comparison", side_effect=RuntimeError("no openroad")):
            for _ in range(2):
                with self.assertRaisesRegex(RuntimeError, "no openroad"):
                    st.benchmark(self.copy)
                self.assertEqual([p for p in (self.copy / "bench").iterdir() if p.is_dir()], [])

    def test_an_unverified_saved_comparison_is_not_skipped(self):
        shutil.rmtree(self.copy / "bench")
        (self.copy / "bench/C_740x1120").mkdir(parents=True)
        with self.assertRaisesRegex(SystemExit, "C_740x1120: incomplete"):
            st.benchmark(self.copy)

    def test_reports_name_this_studys_commands(self):
        for report in RECORD.glob("bench/*/RECORD.md"):
            text = report.read_text()
            self.assertIn("run_study.py check", text, report)
            self.assertNotIn("run_benchmark.py", text.split("## Checking this record")[1], report)


if __name__ == "__main__":
    unittest.main()
