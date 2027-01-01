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

    def test_subset_netlists_keep_cell_specific_output_stage_sizing(self):
        # The other two cells with output-stage overrides are outside this subset.
        names = ["s5l_nand3_1", "s5l_inv_1"]
        expected = {f"{n}.spice": (st.ROOT / "design/netlists" / f"{n}.spice").read_text() for n in names}
        self.assertEqual(st.pair_netlists(st.BASE_PAIR, names), expected)

    def test_layout_versions_select_only_the_requested_cell(self):
        for name in ("s5l_nand3_1", "s5l_inv_1"):
            original = st.layout_config(name, st.BASE_PAIR, original=True)
            self.assertNotIn("tap_column_nm", original["layout"])
            self.assertNotIn("sizing", original)
            live = st.layout_config(name, st.BASE_PAIR, original=False)
            self.assertEqual(live["layout"]["tap_column_nm"], 420)
            if name == "s5l_inv_1":
                self.assertNotIn("sizing", live)
            else:
                self.assertEqual(list(live["sizing"]["output_stage"]["cells"]), [name])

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

    def test_logic_and_pin_directions_must_match_the_characterization_request(self):
        path = self.copy / "pairs/370x560/tt.lib"
        before, cell, after = path.read_text().partition("  cell (s5l_nor2_2) {")
        self.assertTrue(cell)
        function = 'function : "!(A+B)";'
        for original, replacement, error in (
            (function, 'function : "!(A*B)";', "s5l_nor2_2.Y function"),
            (function, "", "s5l_nor2_2.Y function"),
            (function, f"/*\n      {function}\n      */\n      " + 'function : "!(A*B)";',
             "readers disagree on the pins of s5l_nor2_2"),
            ('direction : "input";', 'direction : "output";', "s5l_nor2_2 pin names or directions"),
            ("pin (A)", "pin (C)", "s5l_nor2_2 pin names or directions"),
        ):
            with self.subTest(replacement=replacement):
                self.assertIn(original, after)
                path.write_text(before + cell + after.replace(original, replacement, 1))
                with self.assertRaisesRegex(SystemExit, error):
                    st.benchmark(self.copy)
        path.write_text(before + cell + after.replace(function, 'function : "(!A*!B)";', 1))
        st.read_library(self.copy, (370, 560))

    def test_restrict_twice_keeps_the_missing_cells(self):
        missing = self.study["not_characterized"]
        self.assertTrue(any(missing.values()))
        for _ in range(2):
            with contextlib.redirect_stdout(io.StringIO()):
                st.restrict(self.copy)
            self.assertEqual(json.loads((self.copy / "study.json").read_text())["not_characterized"], missing)

    def test_wrong_library_stops_restriction_mapping_reporting_and_replay(self):
        target = self.copy / "pairs/370x560/tt.lib"
        config = self.copy / "bench/C_370x560.config.json"
        config.write_text(json.dumps(st.bench_config(self.copy, self.study, "C", "370x560")))
        error = "expected library s5l_370x560_tt_1p20v_25c"
        for source in (RECORD / "pairs/500x800/tt.lib",
                       st.ROOT / "sim/characterize/records/s5l_ss_1p08v_125c.lib"):
            with self.subTest(source=source):
                shutil.copyfile(source, target)
                with mock.patch.object(st, "run_comparison") as run, \
                        mock.patch.object(st, "replay_physical", return_value=self.stored_claims()), \
                        mock.patch.object(st, "counterpart_sizes", return_value=self.study["pdk_size_um"]):
                    for command in (st.restrict, st.benchmark, st.report, st.check):
                        with self.assertRaisesRegex(SystemExit, error):
                            command(self.copy)
                    with self.assertRaisesRegex(SystemExit, error):
                        st.rerun(self.copy, "C_370x560", str(self.copy / "rerun"))
                    run.assert_not_called()

    def test_tt_name_alone_does_not_establish_the_operating_corner(self):
        target = self.copy / "pairs/370x560/tt.lib"
        text = target.read_text()
        for original, replacement in (("    voltage : 1.2;", "    voltage : 1.08;"),
                                      ("    temperature : 25;", "    temperature : 125;"),
                                      ("    process : 1;", "    process : 0.9;"),
                                      ("nom_temperature : 25;", "nom_temperature : 125;"),
                                      ("operating_conditions (tt_1p20v_25c)", "operating_conditions (ss_1p08v_125c)"),
                                      ('default_operating_conditions : "tt_1p20v_25c";',
                                       'default_operating_conditions : "ss_1p08v_125c";')):
            with self.subTest(field=original):
                self.assertIn(original, text)
                target.write_text(text.replace(original, replacement))
                with self.assertRaisesRegex(SystemExit, "expected .*tt_1p20v_25c"):
                    st.restrict(self.copy)

    def test_a_truncated_grid_stops_restriction_mapping_and_replay(self):
        target = self.copy / "pairs/370x560/tt.lib"
        text = target.read_text()

        def first_two(m):
            return m[1] + ", ".join(m[2].split(", ")[:2]) + m[3]

        short = re.sub(r'(index_[12] \(")([^"]*)("\))', first_two, text)
        short = re.sub(r"values \((.*?)\);", lambda m: "values (" + ", ".join(
            '"' + ", ".join(r.split(", ")[:2]) + '"' for r in re.findall(r'"([^"]*)"', m[1])[:2]) + ");",
            short, flags=re.S)
        start = text.index("        rise_transition (")
        no_table = text[:start] + text[text.index("        cell_fall (", start):]
        start = text.index("      timing () {")
        no_arc = text[:start] + text[text.index("      timing () {", start + 1):]
        for broken, error in ((short, "not the requested slew x load grid"),
                              (no_table, "rise_transition: table is missing"),
                              (no_arc, "timing arc is missing")):
            with self.subTest(error=error):
                target.write_text(broken)
                with mock.patch.object(st, "run_comparison") as run, \
                        mock.patch.object(st, "replay_physical", return_value=self.stored_claims()), \
                        mock.patch.object(st, "counterpart_sizes", return_value=self.study["pdk_size_um"]):
                    for command in (st.restrict, st.benchmark, st.report, st.check):
                        with self.assertRaisesRegex(SystemExit, error):
                            command(self.copy)
                    run.assert_not_called()

    def test_baseline_attribution_does_not_need_the_fresh_cross_check(self):
        (self.copy / "pairs/740x1120/tt.fresh-partial.lib").unlink()
        self.assertTrue(st.committed_baseline(self.copy))
        self.study["cross_check"] = st.cross_check(self.copy)
        self.assertIsNone(self.study["cross_check"])
        text = st.render(self.study)
        self.assertIn(f"uses the committed record `{st.COMMITTED_TT}`", text)
        self.assertNotIn("tt.fresh-partial.lib", text)

    def test_committed_library_exception_requires_exact_baseline_bytes(self):
        target = self.copy / "pairs/740x1120/tt.lib"
        target.write_bytes(target.read_bytes() + b"\n")
        with self.assertRaisesRegex(SystemExit, "expected library s5l_740x1120"):
            st.restrict(self.copy)

    def test_missing_timing_is_not_automatically_a_capacity_refusal(self):
        target = self.copy / "pairs/370x560/tt.lib"
        text = target.read_text()
        target.write_text(text[:text.index("  cell (s5l_and2_2)")] + text[text.index("  cell (s5l_buf_1)"):])
        with contextlib.redirect_stdout(io.StringIO()):
            st.restrict(self.copy)
        study = json.loads((self.copy / "study.json").read_text())
        missing = st.render(study).split("**Missing timing**")[1].split("## Placement")[0]
        self.assertIn("370/560: and2_2, inv_1", missing)
        self.assertIn("refused launches for inv_1", missing)
        self.assertNotIn("refused launches for and2_2", missing)
        del study["capacity_refusals"]
        self.assertNotIn("capacity", st.render(study))

    def test_the_original_study_renders_byte_for_byte(self):
        self.assertNotIn("layout", self.study)
        self.assertEqual(st.render(self.study).encode(), (RECORD / "RECORD.md").read_bytes())

    def test_a_tap_column_report_has_no_rail_tap_area_baseline(self):
        heading = "## Does this extend to the full library?"
        original = st.render(self.study)
        full = json.loads((st.FULL_RECORD / "benchmark.json").read_text())["designs"]
        # No archived ratio is even read for the new layout.
        with mock.patch.object(st, "FULL_RECORD", st.ROOT / "flow/benchmark/records/absent"):
            tap = st.render(dict(self.study, layout="tap-column"))
        self.assertEqual(tap.split(heading)[0], original.split(heading)[0])
        section = tap.split(heading)[1]
        self.assertIn("Not checked.", section)
        self.assertNotIn("| Design |", section)
        self.assertNotIn("The reading of these tables is in", section)
        for top, design in full.items():
            ratio = f"{design['ratios']['project/pdk_restricted']['area']}x"
            with self.subTest(design=top):
                self.assertIn(ratio, original.split(heading)[1])
                self.assertNotIn(ratio, tap)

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
        built = dict(st.replay_physical(original=True), pdk_size_um=self.study["pdk_size_um"])
        self.assert_width_and_finger_edits_refused(built)

    def test_a_fully_characterized_study_needs_no_restrict(self):
        # Fill every requested cell with a complete baseline pin/arc fixture.
        baseline = (st.ROOT / st.COMMITTED_TT).read_text()
        groups = list(re.finditer(r"^  cell \((\w+)\) \{.*?^  \}", baseline, re.M | re.S))
        for pair in st.PAIRS[1:]:
            path = self.copy / "pairs" / st.key(pair) / "tt.lib"
            text = path.read_text()
            cells = st.requested_cells(self.study["placement"], pair)
            body = "\n".join(m[0] for m in groups if m[1] in cells)
            path.write_text(text[:text.index("  cell (")] + body + "\n}\n")
        del self.study["not_characterized"]
        del self.study["capacity_refusals"]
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

    def test_a_timed_cell_excluded_by_the_mapper_blocks_publication(self):
        # Timing is complete for set B. Without its LEF macro the real mapper
        # still drops NOR, which would turn this into a five-vs-six comparison.
        pair = (370, 560)
        pdir = self.copy / "pairs" / st.key(pair)
        config = st.bench_config(self.copy, self.study, "B", st.key(pair))
        self.assertIn("s5l_nor2_2", {p.cell for p in st.margin.compute(st.read_library(self.copy, pair))[0]})
        macros = st.rb.shared.lef_macros([pdir / "cells.lef"])
        del macros["s5l_nor2_2"]
        eligible, excluded = st.rb.shared.select_cells(st.rb.shared.liberty_cells(pdir / "tt.lib"), macros,
                                                      allowlist=config["legs"]["project"]["allowlist"])
        self.assertEqual(excluded["s5l_nor2_2"], "no_lef_macro")

        config_path = self.copy / "bench/B_370x560.config.json"
        config_path.write_text(json.dumps(config))
        summary = json.loads((self.copy / "bench/B_370x560/benchmark.json").read_text())
        summary["designs"]["ctrl"]["legs"]["project"]["eligible_cells"] = eligible
        out = self.copy / "new-run"
        with mock.patch.object(st.rb.shared, "build_comparison", return_value=summary):
            with self.assertRaisesRegex(SystemExit, "ctrl/project: eligible cells differ"):
                st.run_comparison(out, config_path, self.copy)
        self.assertFalse(out.exists())

    def test_a_saved_pdk_exclusion_blocks_resume_rerun_report_and_replay(self):
        run = self.copy / "bench/C_740x1120"
        config_path = run.with_suffix(".config.json")
        config = st.bench_config(self.copy, self.study, "C", "740x1120")
        for target in (config_path, run / "config.json"):
            target.write_text(json.dumps(config))
        path = run / "benchmark.json"
        summary = json.loads(path.read_text())
        summary["config"]["path"] = config_path.relative_to(st.ROOT).as_posix()
        summary["designs"]["ctrl"]["legs"]["pdk_restricted"]["eligible_cells"].remove("sg13cmos5l_inv_2")
        path.write_text(json.dumps(summary))

        error = "ctrl/pdk_restricted: eligible cells differ"
        with mock.patch.object(st, "run_comparison") as mapping, \
                mock.patch.object(st, "replay_physical", return_value=self.stored_claims()), \
                mock.patch.object(st, "counterpart_sizes", return_value=self.study["pdk_size_um"]):
            for command in (st.benchmark, st.report):
                with self.assertRaisesRegex(SystemExit, error):
                    command(self.copy)
            with self.assertRaisesRegex(SystemExit, error):
                st.rerun(self.copy, "C_740x1120", str(self.copy / "rerun"))
            with contextlib.redirect_stderr(io.StringIO()) as errors, contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(st.check(self.copy), 1)
            self.assertIn(error, errors.getvalue())
            mapping.assert_not_called()

    def test_reports_name_this_studys_commands(self):
        for report in RECORD.glob("bench/*/RECORD.md"):
            text = report.read_text()
            self.assertIn("run_study.py check", text, report)
            self.assertNotIn("run_benchmark.py", text.split("## Checking this record")[1], report)


class RerunTest(unittest.TestCase):
    """The ratio comparison alone: the saved reader and the runner are stood in for."""

    def status(self, saved, repeat):
        with mock.patch.object(st, "read_comparison", return_value=saved), \
                mock.patch.object(st, "run_comparison", return_value=repeat), \
                contextlib.redirect_stdout(io.StringIO()):
            return st.rerun(RECORD, "C_740x1120", "unused")

    def test_only_the_metrics_of_the_saved_schema_are_compared(self):
        saved = json.loads((RECORD / "bench/C_740x1120/benchmark.json").read_text())
        self.assertEqual(saved["schema_version"], st.rb.shared.PROOF_SCHEMA_VERSION)
        repeat = json.loads(json.dumps(saved))
        repeat["schema_version"] = st.rb.shared.COMPARISON_SCHEMA_VERSION
        for design in repeat["designs"].values():
            design["ratios"]["project/pdk_restricted"]["energy"] = 1.0837
        self.assertEqual(self.status(saved, repeat), 0)
        for metric in ("area", "delay"):
            with self.subTest(metric=metric):
                changed = json.loads(json.dumps(repeat))
                changed["designs"]["add16"]["ratios"]["project/pdk_restricted"][metric] += 0.0001
                self.assertEqual(self.status(saved, changed), 1)
        changed = json.loads(json.dumps(repeat))
        changed["designs"]["add16"]["ratios"]["project/pdk_restricted"]["energy"] += 0.0001
        self.assertEqual(self.status(repeat, repeat), 0)
        self.assertEqual(self.status(repeat, changed), 1)


class PublishedReportsTest(unittest.TestCase):
    """No PDK and no tool: the renderer alone, against the committed comparisons."""

    def test_committed_comparisons_render_byte_for_byte(self):
        records = sorted((st.ROOT / "flow/sizing_study/records").iterdir())
        runs = [(record, run) for record in records for run in sorted((record / "bench").iterdir())
                if run.is_dir()]
        self.assertTrue(runs)
        for record, run in runs:
            with self.subTest(run=run.name):
                summary = json.loads((run / "benchmark.json").read_text())
                self.assertEqual(st.render_bench(summary, record, run.name).encode(),
                                 (run / "RECORD.md").read_bytes())


if __name__ == "__main__":
    unittest.main()
