"""The study checker's refusals (PR #368 review). Stdlib only: no klayout, PDK or EDA tool."""
import contextlib
import io
import json
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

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

    def test_reports_name_this_studys_commands(self):
        for report in RECORD.glob("bench/*/RECORD.md"):
            text = report.read_text()
            self.assertIn("run_study.py check", text, report)
            self.assertNotIn("run_benchmark.py", text.split("## Checking this record")[1], report)


if __name__ == "__main__":
    unittest.main()
