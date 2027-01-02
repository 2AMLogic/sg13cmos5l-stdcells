"""Tests of what this port adds around the pinned shared runner, and of the
behaviour of that runner the port relies on. PDK-free; the proof tests need
`yosys` and are skipped without it, except under CI, where they must run."""

import contextlib
import io
import json
import os
import pathlib
import re
import shutil
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import run_benchmark as rb

shared = rb.shared
# GitHub Actions sets CI: there a missing yosys errors instead of skipping.
needs_yosys = unittest.skipUnless(shutil.which("yosys") or os.environ.get("CI"), "yosys not installed")

CELLS = {"lib_inv_1": {"pins": {"A": {"direction": "input", "function": None},
                                "Y": {"direction": "output", "function": "!(A)"}}}}


@needs_yosys
class Proof(unittest.TestCase):
    """`output y, z`: a wrong `z` must fail although only `y` follows the keyword."""

    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.work = pathlib.Path(holder.name)
        self.rtl = self.work / "source.v"
        self.rtl.write_text("module t(a, b, y, z);\n  input a, b;\n  output y, z;\n"
                            "  assign y = ~a;\n  assign z = ~b;\n endmodule\n")

    def prove(self, z_input):
        netlist = self.work / "t.v"
        netlist.write_text("module t(a, b, y, z);\n  input a, b;\n  output y, z;\n"
                           f"  lib_inv_1 u (.A(a), .Y(y));\n  lib_inv_1 v (.A({z_input}), .Y(z));\nendmodule\n")
        return shared.prove_outputs(netlist, CELLS, self.work, "t", self.rtl)

    def test_correct_netlist_is_proven(self):
        self.assertEqual(self.prove("b"), {"verdict": "equivalent", "outputs": {"y": "proven", "z": "proven"}})

    def test_wrong_second_output_fails(self):
        with self.assertRaisesRegex(SystemExit, "unproven output z"):
            self.prove("a")


def timing_json(first, last, slack):
    """OpenROAD's numeric literals, including trailing zeros lost in sta.json."""
    return f'''{{"checks": [{{
      "path_type": "max", "startpoint": "a", "endpoint": "y", "slack": {slack},
      "source_path": [{{"instance": "", "arrival": {first}}}, {{"instance": "u", "arrival": {first}}},
                      {{"instance": "u", "arrival": {last}}}, {{"instance": "", "arrival": {last}}}]
    }}]}}'''


class Timing(unittest.TestCase):
    CONSTRAINTS = {"clock_period_ns": 10.0, "input_delay_ns": 2.0, "output_delay_ns": 2.0}

    def measure(self, first, last, slack, constraints=None):
        constraints = self.CONSTRAINTS if constraints is None else constraints
        transcript = timing_json(first, last, slack)
        with tempfile.TemporaryDirectory() as holder:
            out = pathlib.Path(holder)
            report = shared.report_json(transcript)
            (out / "openroad.log").write_text(transcript)
            (out / "sta.json").write_text(json.dumps(report))
            with rb.timing_transcript(out):
                return rb.worst_path(report, constraints)

    def test_a_path_longer_than_the_clock_is_still_measured(self):
        path = self.measure("2.000e-9", "1.400e-8", "-6.000e-9")
        self.assertEqual((path["data_path_delay_ns"], path["slack_ns"]), (12.0, -6.0))

    def test_rounded_arrival_and_slack_are_accepted(self):
        # As OpenROAD printed it for a 120-stage mux cascade: 6.446 against 6.4465 ns.
        path = self.measure("2.000e-9", "8.446e-9", "-4.465e-10")
        self.assertEqual((path["data_path_delay_ns"], path["slack_ns"]), (6.446, -0.4465))

    def test_a_disagreement_beyond_the_rounding_fails(self):
        with self.assertRaisesRegex(SystemExit, "disagrees with slack-derived"):
            self.measure("2.000e-9", "8.446e-9", "-4.485e-10")

    def test_four_digit_gap_smaller_than_the_old_fixed_tolerance(self):
        constraints = {"clock_period_ns": 1.0, "input_delay_ns": 0.2, "output_delay_ns": 0.2}
        with self.assertRaisesRegex(SystemExit, "disagrees with slack-derived"):
            self.measure("2.000e-10", "8.446e-10", "-4.475e-11", constraints)

    def test_openroad_adder_at_25_ns(self):
        # OpenROAD 26Q4-4932, add16/project. The two delays differ by 2.042 fs.
        constraints = dict(self.CONSTRAINTS, clock_period_ns=25.0)
        first, last = "1.999999943e-09", "3.536717141e-09"
        path = self.measure(first, last, "1.946328076e-08", constraints)
        self.assertEqual(path["data_path_delay_ns"], 1.536717)
        with self.assertRaisesRegex(SystemExit, "disagrees with slack-derived"):
            self.measure(first, last, "1.946428076e-08", constraints)

    def test_long_path_with_negative_slack_at_ten_digits(self):
        # Subtract the binary32 arrival from the 8 ns required time in binary32.
        path = self.measure("1.999999943e-09", "2.290300039e-08", "-1.490300150e-08")
        self.assertEqual(path["data_path_delay_ns"], 20.903)

    def test_ten_digit_adder_rejects_one_picosecond_of_added_slack(self):
        # add16/project from OpenROAD 26Q4-4932 at the committed constraints.
        first, last = "1.999999943e-09", "3.536717141e-09"
        self.assertEqual(self.measure(first, last, "4.463282632e-09")["data_path_delay_ns"], 1.536717)
        with self.assertRaisesRegex(SystemExit, "disagrees with slack-derived"):
            self.measure(first, last, "4.464282632e-09")


class WorkDirectory(unittest.TestCase):
    def test_a_failed_run_leaves_existing_scratch_content_alone(self):
        with tempfile.TemporaryDirectory() as holder:
            parent = pathlib.Path(holder) / "scratch"
            kept = [parent / "add16" / "netlist.v", parent / "diagnostic" / "log", parent / "benchmark.json"]
            for path in kept:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("evidence")
            used = []

            def fail(record, scratch):
                used.append(scratch)
                (scratch / "partial").write_text("x")
                raise SystemExit("PDK validation failed")

            record = pathlib.Path(holder) / "record"
            with mock.patch.object(rb, "build", fail):
                for _ in range(2):
                    with self.assertRaises(SystemExit):
                        rb.main(["--record", str(record), "--scratch", str(parent)])
            self.assertEqual([p.read_text() for p in kept], ["evidence"] * 3)
            self.assertNotEqual(used[0], used[1])
            self.assertEqual({p.name for p in parent.iterdir()}, {"add16", "diagnostic", "benchmark.json"})
            self.assertFalse(record.exists())


class Report(unittest.TestCase):
    def test_differences_are_stated_in_both_directions(self):
        self.assertEqual(rb.difference(0.6299, "shorter", "longer"), "37 % shorter")
        self.assertEqual(rb.difference(2.0619, "smaller", "larger"), "106 % larger")
        self.assertEqual(rb.difference(1.0, "smaller", "larger"), "equal")

    def test_family_deltas_sum_drive_variants(self):
        a = {"area_by_type_um2": {"s5l_nand2_1": 12.0, "s5l_nand2_2": 18.0}}
        b = {"area_by_type_um2": {"sg13cmos5l_nand2_1": 10.0, "sg13cmos5l_inv_1": 4.0}}
        self.assertEqual(rb.family_deltas(a, b), {"nand2": 20.0, "inv": -4.0})


class CommittedRecords(unittest.TestCase):
    RECORDS = rb.ROOT / "flow/benchmark/records"

    def assert_publication(self, record):
        """What `20261229-b320b4f` publishes, beyond being a self-consistent record."""
        self.assertEqual(shared.record_links(record), [])
        designs = json.loads((record / "benchmark.json").read_text())["designs"]
        self.assertEqual(set(designs), {"add16", "mult8x8", "ctrl"})
        pairs = {"project/pdk_general", "project/pdk_restricted", "pdk_general/pdk_restricted",
                 "pdk_control/pdk_general"}
        for top, design in designs.items():
            self.assertEqual(set(design["legs"]), {"project", "pdk_general", "pdk_restricted", "pdk_control"}, top)
            self.assertEqual(set(design["ratios"]), pairs, top)
            for pair, ratios in design["ratios"].items():
                self.assertEqual(set(ratios), {"area", "delay", "energy"}, f"{top} {pair}")
            self.assertEqual(design["ratios"]["pdk_control/pdk_general"],
                             {"area": 1.0, "delay": 1.0, "energy": 1.0}, top)

    def test_publication_requires_every_comparison(self):
        with tempfile.TemporaryDirectory() as tmp:
            record = pathlib.Path(tmp) / "record"
            shutil.copytree(self.RECORDS / "20261229-b320b4f", record)
            config = json.loads((record / "config.json").read_text())
            config["comparisons"] = [["pdk_control", "pdk_general"]]
            (record / "config.json").write_text(json.dumps(config))
            summary = json.loads((record / "benchmark.json").read_text())
            summary["settings"]["comparisons"] = config["comparisons"]
            summary["config"]["sha256"] = shared.sha256(record / "config.json")
            for design in summary["designs"].values():
                for key in ("ratios", "family_deltas_um2"):
                    design[key] = {"pdk_control/pdk_general": design[key]["pdk_control/pdk_general"]}
            (record / "benchmark.json").write_text(json.dumps(summary, sort_keys=True))
            (record / "RECORD.md").write_text(rb.render(json.loads((record / "benchmark.json").read_text())))
            self.assertEqual(rb.check_record(record, record_local=True), [])
            with self.assertRaisesRegex(AssertionError, "project/pdk_general"):
                self.assert_publication(record)

    def test_a_linked_summary_is_rejected_before_it_is_read(self):
        with tempfile.TemporaryDirectory() as tmp:
            record = pathlib.Path(tmp) / "record"
            record.mkdir()
            outside = pathlib.Path(tmp) / "outside.json"
            outside.write_text("not JSON")
            (record / "benchmark.json").symlink_to(outside)
            for local in (True, False):
                with self.subTest(record_local=local):
                    self.assertEqual(rb.check_record(record, record_local=local),
                                     ["benchmark.json is a symbolic link; a record holds its own files"])

    def test_energy_record_checks_without_the_pdk_or_any_tool(self):
        record = self.RECORDS / "20261229-b320b4f"
        self.assert_publication(record)
        forbidden = AssertionError("record-local checking reached outside the record")
        with mock.patch.dict(os.environ), \
                mock.patch.object(shared, "find_pdk", side_effect=forbidden), \
                mock.patch.object(shared, "run", side_effect=forbidden), \
                contextlib.redirect_stdout(io.StringIO()):
            os.environ.pop("PDK_ROOT", None)
            self.assertEqual(rb.check_record(record, record_local=True), [])
            self.assertEqual(rb.main(["--record", str(record), "--check", "--record-local"]), 0)

    def test_post_resize_record_holds_the_staged_liberty_of_the_committed_sources(self):
        record = self.RECORDS / "20270102-bac954e"
        self.assert_publication(record)
        summary = json.loads((record / "benchmark.json").read_text())
        spec = rb.staging(json.loads((record / "config.json").read_text()))
        self.assertEqual(rb.check_staging(record, summary, record_local=False), [])
        data, entry = rb.stage_liberty(spec)
        self.assertEqual((record / rb.STAGED_LIBERTY).read_bytes(), data)
        self.assertEqual(summary["staged_liberty"], entry)
        self.assertEqual(rb.check_record(record, record_local=True), [])
        self.assertNotIn("Stale", (record / "RECORD.md").read_text())
        with tempfile.TemporaryDirectory() as tmp:
            copy = pathlib.Path(tmp) / "record"
            shutil.copytree(record, copy)
            staged = copy / rb.STAGED_LIBERTY
            staged.write_bytes(staged.read_bytes() + b"\n")
            self.assertEqual(rb.check_record(copy, record_local=True),
                             ["staged Liberty: staged/project_tt.lib is missing or changed since the run"])

    def test_record_local_requires_both_source_digests(self):
        record = self.RECORDS / "20270102-bac954e"
        for key in ("full", "resized"):
            with self.subTest(source=key):
                summary = json.loads((record / "benchmark.json").read_text())
                summary["staged_liberty"]["sources"][key]["sha256"] = ""
                self.assertIn("invalid characterization source digest",
                              "\n".join(rb.check_staging(record, summary, record_local=True)))

    def test_staged_path_cannot_be_downgraded_to_an_unstaged_liberty(self):
        with tempfile.TemporaryDirectory() as tmp:
            record = pathlib.Path(tmp) / "record"
            shutil.copytree(self.RECORDS / "20270102-bac954e", record)
            config_path = record / "config.json"
            config = json.loads(config_path.read_text())
            summary = json.loads((record / "benchmark.json").read_text())
            del summary["staged_liberty"]
            (record / "benchmark.json").write_text(json.dumps(summary))
            (record / "RECORD.md").write_text(rb.render(summary))
            for local in (False, True):
                with self.subTest(record_local=local):
                    self.assertIn("benchmark.json does not describe it", "\n".join(rb.check_record(record, local)))

            # Remove both declarations and rehash the pre-resize file in place.
            spec = config["legs"]["project"].pop("staged_from")
            config_path.write_text(json.dumps(config))
            summary["config"]["sha256"] = shared.sha256(config_path)
            staged = record / rb.STAGED_LIBERTY
            shutil.copyfile(rb.ROOT / spec["full"], staged)
            digest = shared.sha256(staged)
            for design in summary["designs"].values():
                design["legs"]["project"]["liberty"]["sha256"] = digest
            (record / "benchmark.json").write_text(json.dumps(summary))
            (record / "RECORD.md").write_text(rb.render(summary))
            for local in (False, True):
                with self.subTest(record_local=local):
                    self.assertIn("staged_from", "\n".join(rb.check_record(record, record_local=local)))

    def test_record_local_requires_at_least_one_design(self):
        published = self.RECORDS / "20261229-b320b4f"
        for tops in ([], ["add16"]):
            with self.subTest(tops=tops), tempfile.TemporaryDirectory() as tmp:
                record = pathlib.Path(tmp)
                config = json.loads((published / "config.json").read_text())
                config["designs"] = [d for d in config["designs"] if d["top"] in tops]
                (record / "config.json").write_text(json.dumps(config))
                summary = json.loads((published / "benchmark.json").read_text())
                summary["designs"] = {top: summary["designs"][top] for top in tops}
                summary["config"]["sha256"] = shared.sha256(record / "config.json")
                (record / "benchmark.json").write_text(json.dumps(summary))
                (record / "RECORD.md").write_text(rb.render(summary))
                shutil.copyfile(published / "cells.json", record / "cells.json")
                for top in tops:
                    shutil.copytree(published / top, record / top)

                problems = rb.check_record(record, record_local=True)
                if tops:
                    self.assertEqual(problems, [])
                else:
                    self.assertIn("designs must be a non-empty list", "\n".join(problems))

    def test_earlier_reports_render_as_published(self):
        for name in ("20261228-6993baa", "20261228-0770e09"):
            with self.subTest(record=name):
                summary = json.loads((self.RECORDS / name / "benchmark.json").read_text())
                self.assertEqual(rb.render(summary), (self.RECORDS / name / "RECORD.md").read_text())


class PublishedViews(unittest.TestCase):
    def test_published_records_resolve_their_project_views(self):
        for name in ("20261228-6993baa", "20261228-0770e09", "20261229-b320b4f",
                     "20270101-22e3d6c", "20270102-bac954e"):
            record = rb.ROOT / "flow/benchmark/records" / name
            summary = json.loads((record / "benchmark.json").read_text())
            with self.subTest(record=name), rb.replay_project(record, summary) as project:
                for design in summary["designs"].values():
                    leg = design["legs"]["project"]
                    for view in [leg["liberty"], *leg["lef"]]:
                        self.assertEqual(shared.sha256(project / view["path"]), view["sha256"])


class StagedLiberty(unittest.TestCase):
    """The committed configuration's two characterization records, and edited copies of them."""
    CONFIG = json.loads(rb.CONFIG.read_text())
    SPEC = CONFIG["legs"]["project"]["staged_from"]
    FULL = (rb.ROOT / SPEC["full"]).read_text()
    RESIZED = (rb.ROOT / SPEC["resized"]).read_text()

    @staticmethod
    def groups(text):
        """Cell groups by indentation, independently of the staging parser."""
        return re.findall(r"^  cell \((\w+)\) (\{\n.*?^  \})$", text, re.M | re.S)

    def run_edited(self, full, resized, replace=None):
        """A benchmark run on edited inputs; no tool may start before the staging succeeds."""
        with tempfile.TemporaryDirectory() as holder:
            work = pathlib.Path(holder)
            (work / "full.lib").write_text(full)
            (work / "resized.lib").write_text(resized)
            config = json.loads(json.dumps(self.CONFIG))
            config["legs"]["project"]["staged_from"] = {
                "full": str(work / "full.lib"), "resized": str(work / "resized.lib"),
                "replace": replace or self.SPEC["replace"]}
            for design in config["designs"]:
                design["rtl"] = str(rb.ROOT / design["rtl"])
            (work / "config.json").write_text(json.dumps(config))
            record = work / "records/new"
            with mock.patch.object(rb, "CONFIG", work / "config.json"), \
                    mock.patch.object(shared, "build_comparison", side_effect=SystemExit("staging succeeded")), \
                    self.assertRaises(SystemExit) as raised:
                rb.main(["--record", str(record), "--scratch", str(work / "scratch")])
            self.assertEqual(list(record.parent.iterdir()), [])
            return str(raised.exception)

    def test_resized_groups_replace_the_original_ones_whole(self):
        data, _ = rb.stage_liberty(self.SPEC)
        merged = data.decode()
        names = [name for name, _ in self.groups(merged)]
        self.assertEqual(len(names), 40)
        self.assertEqual(names, [name for name, _ in self.groups(self.FULL)])
        self.assertEqual(sorted(set(names)), sorted(names))
        full, resized, staged = map(dict, map(self.groups, (self.FULL, self.RESIZED, merged)))
        self.assertEqual(set(resized), {"s5l_nand3_1", "s5l_nand3b_1", "s5l_nand4_1"})
        for name, group in staged.items():
            self.assertEqual(group, resized.get(name, full[name]), name)
        for name, group in resized.items():
            self.assertNotEqual(group, full[name])
            for table in ("cell_rise", "fall_transition", "rise_power", "leakage_power"):
                self.assertIn(table, group)
        # Outside the cells only the leading comment is new.
        self.assertTrue(merged.endswith(self.FULL[self.FULL.rindex("  cell ("):]))
        header = self.FULL[:self.FULL.index("  cell (")]
        self.assertTrue(merged[:merged.index("  cell (")].endswith(header))
        self.assertEqual(self.run_edited(self.FULL, self.RESIZED), "staging succeeded")

    def test_a_resized_cell_missing_from_the_full_file_is_rejected(self):
        full = self.FULL.replace("cell (s5l_nand3b_1)", "cell (s5l_other_1)")
        self.assertRegex(self.run_edited(full, self.RESIZED), "lacks the resized cells s5l_nand3b_1$")

    def test_each_library_mismatch_is_rejected(self):
        template = 'index_2 ("0.001, 0.0234, 0.039, 0.0648, 0.108, 0.18, 0.3");'
        start = self.RESIZED.index("power_lut_template (klt_char_power_template)")
        timing = self.RESIZED[:start].replace(template, template.replace("0.18", "0.19")) + self.RESIZED[start:]
        power = self.RESIZED[:start] + self.RESIZED[start:].replace(template, template.replace("0.18", "0.19"), 1)
        for kind, resized in (
            ("units", self.RESIZED.replace('time_unit : "1ns"', 'time_unit : "1ps"')),
            ("units", self.RESIZED.replace("capacitive_load_unit (1, pf)", "capacitive_load_unit (1, ff)")),
            ("timing templates", timing),
            ("power templates", power),
            ("operating conditions", self.RESIZED.replace("    temperature : 25;", "    temperature : 125;")),
            ("operating conditions", self.RESIZED.replace("nom_voltage : 1.2;", "nom_voltage : 1.08;")),
            ("library settings", self.RESIZED.replace("slew_lower_threshold_pct_rise : 20", "slew_lower_threshold_pct_rise : 10")),
        ):
            with self.subTest(kind=kind):
                self.assertNotEqual(resized, self.RESIZED)
                self.assertRegex(self.run_edited(self.FULL, resized), rf"resized\.lib: {kind} differ from ")

    def test_unexpected_duplicate_or_truncated_cells_are_rejected(self):
        self.assertIn("the configuration replaces", self.run_edited(self.FULL, self.RESIZED, ["s5l_nand3_1"]))
        duplicate = self.FULL.replace("cell (s5l_inv_2)", "cell (s5l_inv_1)")
        self.assertIn("duplicate cell s5l_inv_1", self.run_edited(duplicate, self.RESIZED))
        self.assertIn("unclosed library group", self.run_edited(self.FULL, self.RESIZED.rstrip()[:-1]))


@needs_yosys
class SavedEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        resources = contextlib.ExitStack()
        cls.addClassCleanup(resources.close)
        # Resolved: the runner compares resolved paths, and TMPDIR may be a link.
        root = pathlib.Path(resources.enter_context(tempfile.TemporaryDirectory())).resolve()
        repo = root / "repo"
        pdk = root / "test-pdk"
        repo.mkdir()
        pdk.mkdir()
        (repo / "flow").mkdir()
        (repo / "flow/add16.v").write_text("module add16(input a, output y, z);\n"
                                          "  assign y = ~a;\n  assign z = a;\nendmodule\n")
        catalog = repo / "cells.json"
        catalog.write_text(json.dumps({"cells": [
            {"name": f"s5l_inv_{drive}", "pdk_counterpart": f"sg13cmos5l_inv_{drive}"}
            for drive in (1, 2)
        ]}))
        (repo / "layout").mkdir()
        cls.write_views(repo / "layout", {"s5l_inv_1": "!A", "s5l_inv_2": "!A"})
        cls.write_views(pdk, {"sg13cmos5l_inv_1": "!A", "sg13cmos5l_inv_2": "!A",
                              "sg13cmos5l_buf_1": "A"})
        (pdk / "synth_exclude.cells").touch()
        (pdk / ".fetched-version").write_text("test\n")
        config = repo / "config.json"
        config.write_text(json.dumps({
            "designs": [{"rtl": "flow/add16.v", "top": "add16", "why": "a fixture"}],
            "pdk": {"variant": "test-pdk", "root": str(pdk), "commit": "test",
                    "baseline_liberty": "cells.lib", "cell_lef": "cells.lef",
                    "synth_exclude": "synth_exclude.cells"},
            "legs": {
                "project": {"liberty": "layout/cells.lib", "lef": ["layout/cells.lef"]},
                "pdk_general": {"library": "pdk"},
                "pdk_restricted": {"library": "pdk", "allowlist": ["sg13cmos5l_inv_1", "sg13cmos5l_inv_2"]},
                "pdk_control": {"library": "pdk"},
            },
            "comparisons": [["project", "pdk_general"], ["pdk_general", "pdk_restricted"],
                            ["pdk_control", "pdk_general"]],
            "control": ["pdk_general", "pdk_control"],
        }))
        resources.enter_context(mock.patch.multiple(rb, ROOT=repo, CONFIG=config, CATALOG=catalog))
        resources.enter_context(mock.patch.object(shared, "ROOT", repo))
        cls.original = root / "record"
        cls.original.mkdir()
        cls.scratch = root / "private-scratch"
        cls.scratch.mkdir()
        with mock.patch.object(shared, "tool_version", return_value="test"), \
                mock.patch.object(shared, "simulate_activity", cls.stub_activity), \
                mock.patch.object(shared, "sta_clockless", cls.stub_timing):
            rb.build(cls.original, cls.scratch)

    @staticmethod
    def write_views(directory, cells):
        lib = "".join(f'  cell ({cell}) {{\n'
                      '    pin (A) {\n      direction : input;\n    }\n'
                      f'    pin (Y) {{\n      direction : output;\n      function : "{function}";\n    }}\n'
                      '  }\n' for cell, function in cells.items())
        (directory / "cells.lib").write_text(f"library (test) {{\n{lib}}}\n")
        (directory / "cells.lef").write_text("".join(f"MACRO {cell}\n  SIZE 1 BY 1 ;\nEND {cell}\n"
                                                     for cell in cells))

    @staticmethod
    def stub_activity(netlist, work, vectors, top, inputs, vector_count):
        """In place of Icarus: every instance pin stays low."""
        (work / f"{shared.testbench_name(top)}.v").write_text(shared.stimulus_testbench(top, inputs, vector_count))
        pins = shared.netlist_pins(netlist.read_text(), (work / "cells_func.v").read_text())
        return {pin: {"toggles": 0, "activity": 0.0, "duty": 0.0} for pin in sorted(pins)}

    @staticmethod
    def stub_timing(liberty, lefs, netlist, top, constraints, work, activity=None):
        power = {"internal": 1e-6, "switching": 2e-6, "leakage": 1e-9, "total": 3.001e-6}
        transcript = (timing_json("2.000000000e-09", "3.000000000e-09", "5.000000000e-09")
                      + f"\ninput {len(activity)}\nunannotated 0\n{shared.POWER_MARKER}\n"
                      + json.dumps({"Combinational": power, "Total": power}))
        (work / "openroad.log").write_text(transcript)
        lef_names = [f"{i}_{p.name}" for i, p in enumerate(lefs)]
        script = shared.sta_script(liberty.name, lef_names, netlist.name, top, constraints, activity)
        return shared.report_json(transcript), script

    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.record = pathlib.Path(holder.name) / "record"
        shutil.copytree(self.original, self.record)
        self.summary = json.loads((self.record / "benchmark.json").read_text())

    def save_summary(self, *, render=True):
        (self.record / "benchmark.json").write_text(json.dumps(self.summary, sort_keys=True))
        if render:
            (self.record / "RECORD.md").write_text(rb.render(self.summary))

    def assert_rejected(self, message):
        problems = rb.check_record(self.record)
        self.assertTrue(any(message in problem for problem in problems), problems)

    def run_with_config(self, config, rejection=None):
        with (tempfile.TemporaryDirectory(dir=rb.ROOT) as holder,
              mock.patch.object(shared, "tool_version", return_value="test"),
              mock.patch.object(shared, "simulate_activity", self.stub_activity),
              mock.patch.object(shared, "sta_clockless", self.stub_timing),
              contextlib.redirect_stdout(io.StringIO())):
            work = pathlib.Path(holder)
            config_path = work / "config.json"
            config_path.write_text(json.dumps(config))
            record = work / "record"
            args = ["--record", str(record), "--scratch", str(work / "scratch")]
            with mock.patch.object(rb, "CONFIG", config_path):
                if rejection is None:
                    self.assertEqual(rb.main(args), 0)
                    self.assertEqual(rb.check_record(record), [])
                else:
                    with self.assertRaisesRegex(SystemExit, rejection):
                        rb.main(args)
                    self.assertFalse(record.exists())
                    # Make an otherwise valid record as an older publisher would.
                    with mock.patch.object(rb, "check_leg_relationships", return_value=[]):
                        self.assertEqual(rb.main(args), 0)
                    problems = rb.check_record(record)
                    self.assertTrue(any(rejection in p for p in problems), problems)
            return json.loads((record / "benchmark.json").read_text())["designs"]["add16"]

    def staged_config(self):
        resized = rb.ROOT / "layout/resized.lib"
        self.addCleanup(resized.unlink)
        text = (rb.ROOT / "layout/cells.lib").read_text()
        resized.write_text(text[:text.index("  cell (s5l_inv_2)")].replace(
            "      direction : input;\n", "      direction : input;\n      capacitance : 0.002;\n") + "}\n")
        config = json.loads(rb.CONFIG.read_text())
        config["legs"]["project"].update(liberty=rb.STAGED_LIBERTY, staged_from={
            "full": "layout/cells.lib", "resized": "layout/resized.lib", "replace": ["s5l_inv_1"]})
        config_path = rb.ROOT / "staged-config.json"
        config_path.write_text(json.dumps(config))
        self.addCleanup(config_path.unlink)
        return config_path, resized

    def test_source_changed_during_synthesis_prevents_publication(self):
        config_path, resized = self.staged_config()
        record = self.record.parent / "new"

        def change_donor(*args):
            text = resized.read_text()
            if "0.002" in text:
                resized.write_text(text.replace("0.002", "0.003"))
            return self.stub_activity(*args)

        with mock.patch.object(rb, "CONFIG", config_path), \
                mock.patch.object(shared, "tool_version", return_value="test"), \
                mock.patch.object(shared, "simulate_activity", change_donor), \
                mock.patch.object(shared, "sta_clockless", self.stub_timing), \
                self.assertRaisesRegex(SystemExit, "characterization source changed"):
            rb.main(["--record", str(record), "--scratch", str(self.record.parent / "scratch")])
        self.assertIn("0.003", resized.read_text())
        self.assertFalse(record.exists())

    def test_staged_record_detects_a_changed_liberty_or_source(self):
        config_path, resized = self.staged_config()
        shutil.rmtree(self.record)
        with mock.patch.object(rb, "CONFIG", config_path), \
                mock.patch.object(shared, "tool_version", return_value="test"), \
                mock.patch.object(shared, "simulate_activity", self.stub_activity), \
                mock.patch.object(shared, "sta_clockless", self.stub_timing):
            self.record.mkdir()
            scratch = self.record.parent / "scratch"
            scratch.mkdir()
            rb.build(self.record, scratch)
        staged = self.record / rb.STAGED_LIBERTY
        self.summary = json.loads((self.record / "benchmark.json").read_text())
        entry = self.summary["staged_liberty"]
        self.assertEqual(self.summary["designs"]["add16"]["legs"]["project"]["liberty"],
                         {"in": "repo", "path": rb.STAGED_LIBERTY, "sha256": shared.sha256(staged)})
        self.assertEqual(entry["sources"], {
            key: {"path": f"layout/{name}", "sha256": shared.sha256(rb.ROOT / "layout" / name)}
            for key, name in (("full", "cells.lib"), ("resized", "resized.lib"))})
        report = (self.record / "RECORD.md").read_text()
        for digest in (entry["sha256"], *(source["sha256"] for source in entry["sources"].values())):
            self.assertIn(digest, report)
        for local in (False, True):
            self.assertEqual(rb.check_record(self.record, record_local=local), [])

        original = staged.read_bytes()
        staged.write_bytes(original.replace(b"0.002", b"0.003"))
        for local in (False, True):
            with self.subTest(record_local=local):
                self.assertIn("changed since the run", "\n".join(rb.check_record(self.record, record_local=local)))
        # Updating every digest cannot make the two sources produce the edited file.
        entry["sha256"] = self.summary["designs"]["add16"]["legs"]["project"]["liberty"]["sha256"] = shared.sha256(staged)
        self.save_summary()
        self.assert_rejected("the characterization sources do not produce it")

        staged.write_bytes(original)
        entry["sha256"] = self.summary["designs"]["add16"]["legs"]["project"]["liberty"]["sha256"] = shared.sha256(staged)
        self.save_summary()
        self.assertEqual(rb.check_record(self.record), [])
        resized.write_text(resized.read_text() + "\n")
        self.assert_rejected("a characterization source changed since the run")
        self.assertEqual(rb.check_record(self.record, record_local=True), [])

    def test_control_pair_is_required(self):
        for pair in (None, ["pdk_general", "pdk_general"]):
            with self.subTest(pair=pair):
                config = json.loads(rb.CONFIG.read_text())
                if pair is None:
                    del config["control"]
                else:
                    config["control"] = pair
                design = self.run_with_config(config, "control must repeat pdk_general as pdk_control")
                self.assertNotEqual(design["control"] and design["control"]["legs"], rb.CONTROL_PAIR)

    def test_control_must_use_the_same_selection_even_when_the_figures_match(self):
        config = json.loads(rb.CONFIG.read_text())
        config["legs"]["pdk_control"]["allowlist"] = config["legs"]["pdk_restricted"]["allowlist"]
        design = self.run_with_config(config, "pdk_control must use the same mapping and timing inputs")
        self.assertTrue(design["control"]["identical"])

    def test_restricted_leg_matches_the_actual_project_selection(self):
        config = json.loads(rb.CONFIG.read_text())
        config["legs"]["project"]["exclude_patterns"] = ["_2$"]
        self.run_with_config(config, "pdk_restricted eligible cells differ from the catalog counterparts")

        # Apply the matching restriction through selection as well.
        config["legs"]["pdk_restricted"]["exclude_patterns"] = ["_2$"]
        design = self.run_with_config(config)
        self.assertEqual(design["legs"]["project"]["eligible_cells"], ["s5l_inv_1"])
        self.assertEqual(design["legs"]["pdk_restricted"]["eligible_cells"], ["sg13cmos5l_inv_1"])

    def test_report_requires_a_matching_control_result(self):
        conclusion = "The control leg `pdk_control` reproduced"
        self.assertIn(conclusion, rb.render(self.summary))
        design = self.summary["designs"]["add16"]
        design["control"]["identical"] = False
        self.assertNotIn(conclusion, rb.render(self.summary))
        design["control"] = None
        self.assertNotIn(conclusion, rb.render(self.summary))
        self.summary["designs"].clear()
        self.assertNotIn(conclusion, rb.render(self.summary))

    def test_valid_record_and_normalized_logs(self):
        self.assertEqual(rb.check_record(self.record), [])
        for log in self.record.glob("*/*/yosys.log"):
            self.assertNotIn(str(self.scratch), log.read_text())
        self.assertEqual(rb.normalize_log(f"ABC: + read_library {self.scratch}/cells.genlib\n", self.scratch),
                         "ABC: + read_library cells.genlib\n")

    def test_published_record_and_renamed_copy_use_the_archived_lef(self):
        archive = self.record.parent / "inputs"
        shutil.copytree(rb.ROOT / "layout", archive / "layout")
        published = rb.ROOT / "flow/benchmark/records/fixture"
        shutil.copytree(self.record, published)
        self.addCleanup(shutil.rmtree, published)
        live_lef = rb.ROOT / "layout/cells.lef"
        self.addCleanup(live_lef.write_bytes, live_lef.read_bytes())
        live_lef.write_text(live_lef.read_text() + "# redrawn pins\n")

        with mock.patch.dict(rb.ARCHIVES, {"fixture": archive}):
            for record in (published, self.record):
                with self.subTest(record=record), contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(rb.main(["--record", str(record), "--check"]), 0)
            # Relabelling the copy with today's digest cannot change which
            # inputs produced its saved artifacts.
            lef_entry = self.summary["designs"]["add16"]["legs"]["project"]["lef"][0]
            original_digest = lef_entry["sha256"]
            lef_entry["sha256"] = shared.sha256(live_lef)
            self.save_summary()
            self.assert_rejected("LEF layout/cells.lef changed since the run")

            lef_entry["sha256"] = original_digest
            self.save_summary()
            shutil.copyfile(live_lef, archive / "layout/cells.lef")
            self.assert_rejected("LEF layout/cells.lef changed since the run")

    def test_independent_run_of_the_archived_views_replays_after_a_redraw(self):
        archive = self.record.parent / "inputs"
        shutil.copytree(rb.ROOT / "layout", archive / "layout")
        live_lef = rb.ROOT / "layout/cells.lef"
        self.addCleanup(live_lef.write_bytes, live_lef.read_bytes())
        live_lef.write_text(live_lef.read_text() + "# redrawn pins\n")
        # Another run of the same inputs: only its log, and so its digest, differs.
        log = self.record / "add16/project/yosys.log"
        log.write_text(log.read_text() + "End of script. Time spent: another run\n")
        self.summary["designs"]["add16"]["legs"]["project"]["artifacts"]["yosys.log"] = shared.sha256(log)
        self.save_summary()

        with mock.patch.dict(rb.ARCHIVES, {"fixture": archive}):
            self.assertEqual(rb.check_record(self.record), [])
            log.write_text(log.read_text() + "edited\n")
            self.assert_rejected("yosys.log")
            shutil.copyfile(live_lef, archive / "layout/cells.lef")
            self.assert_rejected("LEF layout/cells.lef changed since the run")

    def test_rejects_swapped_legs_with_valid_artifact_hashes(self):
        design = self.record / "add16"
        general = design / "pdk_general"
        restricted = design / "pdk_restricted"
        spare = design / "spare"
        general.rename(spare)
        restricted.rename(general)
        spare.rename(restricted)
        legs = self.summary["designs"]["add16"]["legs"]
        legs["pdk_general"], legs["pdk_restricted"] = legs["pdk_restricted"], legs["pdk_general"]
        self.save_summary(render=False)
        self.assert_rejected("add16/pdk_restricted: the recorded allowlist differs")

    def test_rejects_wrong_catalog_digest(self):
        self.summary["catalog"]["sha256"] = "0" * 64
        self.save_summary()
        self.assert_rejected("catalog: the path or digest differs")

    def test_rejects_nonexistent_proven_output(self):
        verdicts = self.summary["designs"]["add16"]["legs"]["project"]["equivalence"]["outputs"]
        verdicts["nonexistent"] = verdicts.pop("z")
        self.save_summary()
        self.assert_rejected("the recorded equivalence differs from the proof log")

    def test_schema_three_report_uses_per_leg_outputs_and_proof_description(self):
        original = (self.record / "RECORD.md").read_text()
        self.summary["proof"] = rb.LEGACY_PROOF
        design = self.summary["designs"]["add16"]
        for legacy_outputs in (["y"], []):
            with self.subTest(legacy_outputs=legacy_outputs):
                design["proven_outputs"] = legacy_outputs
                self.save_summary()
                self.assertEqual((self.record / "RECORD.md").read_text(), original)
                self.assertEqual(rb.check_record(self.record), [])

    def test_rejects_wrong_per_output_proof_description(self):
        self.summary["settings"]["proof"] = rb.LEGACY_PROOF
        self.save_summary()
        self.assert_rejected("proof description differs from the per-output method")

    def test_rejects_high_precision_slack_with_matching_hashes_and_summary(self):
        # The two endpoint arrivals lose all nine trailing zeros in sta.json.
        leg = self.summary["designs"]["add16"]["legs"]["project"]
        out = self.record / "add16/project"
        transcript = timing_json("2.000000000e-09", "3.000000000e-09", "5.001000000e-09")
        (out / "openroad.log").write_text(transcript)
        (out / "sta.json").write_text(json.dumps(shared.report_json(transcript)))
        for name in ("openroad.log", "sta.json"):
            leg["artifacts"][name] = shared.sha256(out / name)
        leg["worst_path"]["slack_ns"] = 5.001
        self.save_summary()
        self.assert_rejected("disagrees with slack-derived")

    def test_rejects_wrong_family_delta(self):
        self.summary["designs"]["add16"]["family_deltas_um2"]["project/pdk_general"]["inv"] = -1000000.0
        self.save_summary()
        self.assert_rejected("family area deltas differ from the verified leg areas")

    def test_record_local_check_ignores_later_changes_to_the_live_inputs(self):
        for view in (rb.ROOT / "layout/cells.lef", rb.CATALOG):
            self.addCleanup(view.write_bytes, view.read_bytes())
            view.write_text(view.read_text() + "\n")
        self.assertNotEqual(rb.check_record(self.record), [])
        self.assertEqual(rb.check_record(self.record, record_local=True), [])
        (self.record / rb.RECORD_CATALOG).write_text('{"cells": []}')
        self.assertIn("catalog: the path or digest differs from design/cells.json",
                      rb.check_record(self.record, record_local=True))

    def test_record_local_cli_reads_the_archived_catalog_and_requires_it(self):
        args = ["--record", str(self.record), "--check", "--record-local"]
        kept = self.record / rb.RECORD_CATALOG
        for missing, status in ((rb.CATALOG, 0), (kept, 1)):
            with self.subTest(missing=missing.name, status=status):
                saved = missing.read_bytes()
                missing.unlink()
                errors = io.StringIO()
                try:
                    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(errors):
                        self.assertEqual(rb.main(args), status, errors.getvalue())
                finally:
                    missing.write_bytes(saved)
                if status:
                    self.assertIn("the record's cells.json is missing", errors.getvalue())

    def test_record_local_cli_sends_a_schema_three_record_without_a_catalog_to_the_full_check(self):
        args = ["--record", str(self.record), "--check", "--record-local"]
        self.summary["schema_version"] = shared.PROOF_SCHEMA_VERSION
        self.save_summary(render=False)
        (self.record / rb.RECORD_CATALOG).unlink()
        self.assertTrue(rb.CATALOG.is_file())
        errors = io.StringIO()
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(errors):
            self.assertEqual(rb.main(args), 1)
        self.assertIn("run --check without --record-local", errors.getvalue())

    def test_both_modes_refuse_configurations_the_runner_would_not_run(self):
        config_path = self.record / "config.json"
        original, summary = config_path.read_text(), json.dumps(self.summary)

        def no_comparisons(config, b):
            config["comparisons"] = b["settings"]["comparisons"] = []
            for design in b["designs"].values():
                design["ratios"] = design["family_deltas_um2"] = {}

        def duplicate_design(config, b):
            config["designs"] *= 2

        def negative_seed(config, b):
            config.setdefault("stimulus", {})["seed"] = -1
            b["settings"]["stimulus"]["seed"] = -1
            for design in b["designs"].values():
                design["stimulus"]["seed"] = -1

        for mutate, message in ((no_comparisons, "comparisons must name at least one"),
                                (duplicate_design, "two designs share the top name add16"),
                                (negative_seed, "stimulus may only set seed")):
            config, self.summary = json.loads(original), json.loads(summary)
            mutate(config, self.summary)
            config_path.write_text(json.dumps(config))
            self.summary["config"]["sha256"] = shared.sha256(config_path)
            self.save_summary()
            for local in (True, False):
                with self.subTest(mutate.__name__, record_local=local):
                    self.assertIn(message, "\n".join(rb.check_record(self.record, record_local=local)))

    def test_rejects_an_energy_definition_other_than_the_runners(self):
        self.summary["settings"]["energy"] = dict(
            self.summary["settings"]["energy"], derivation="energy excludes internal and leakage power")
        self.save_summary()
        problems = rb.check_record(self.record, record_local=True)
        self.assertIn("the energy definition differs from that of the pinned runner", problems)

    def test_record_local_check_recomputes_energy(self):
        leg = self.summary["designs"]["add16"]["legs"]["project"]
        leg["energy_pj"] *= 0.5
        self.save_summary()
        problems = rb.check_record(self.record, record_local=True)
        self.assertTrue(any("energy differs from the power report" in p for p in problems), problems)

    def test_report_names_the_stale_liberty_only_when_it_was_used(self):
        note = "predates the 1680 nm resize"
        self.assertNotIn(note, rb.render(self.summary))
        digest = self.summary["designs"]["add16"]["legs"]["project"]["liberty"]["sha256"]
        with mock.patch.object(rb, "PRE_RESIZE_TT_LIBERTY", digest):
            self.assertIn(note, rb.render(self.summary))
            self.assertNotIn("redrawn", rb.render(self.summary))
            lef = self.summary["designs"]["add16"]["legs"]["project"]["lef"][0]["sha256"]
            with mock.patch.object(rb, "REDRAWN_LEF", lef):
                self.assertIn("is the redrawn one", rb.render(self.summary))

    def test_rejects_edited_report(self):
        path = self.record / "RECORD.md"
        path.write_text(path.read_text().replace("| project | 1 | 1.0 |", "| project | 1 | 0.01 |"))
        self.assert_rejected("RECORD.md differs from the rendered benchmark summary")


if __name__ == "__main__":
    unittest.main()
