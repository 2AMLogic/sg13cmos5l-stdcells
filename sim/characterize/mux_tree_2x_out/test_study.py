#!/usr/bin/env python3
"""Unit tests and committed-file checks of the issue #377 study. No PDK, no SPICE."""
import importlib.util
import json
import math
import os
import pathlib
import sys
import tempfile
import unittest
from contextlib import ExitStack
from importlib import metadata
from itertools import product
from unittest import mock

HERE = pathlib.Path(__file__).resolve().parent


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


compare = load("mux_tree_2x_compare", HERE / "compare.py")
requests = load("mux_tree_2x_gen_requests", HERE / "gen_requests.py")
functional = load("mux_tree_2x_functional", HERE / "functional" / "check_functional.py")
launcher = load("mux_tree_2x_launch_legs", HERE / "launch_legs.py")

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
    def test_shared_grader_uses_strict_voltage_cutoffs(self):
        self.assertIs(functional.evaluate, functional.base.grade_voltages)
        expect = functional.base.function()[1]
        states = functional.base.states()
        vdd = 1.2
        low, high = 0.1 * vdd, 0.9 * vdd
        values = [vdd * expect(s) for s in states]
        # The first three states expect low and the last three expect high.
        values[:3] = [low, math.nextafter(low, 0.0), 0.976543 * vdd]
        values[-3:] = [0.023456 * vdd, math.nextafter(high, vdd), high]
        self.assertEqual(functional.evaluate(values, vdd, expect), {
            "states": 64,
            "mismatches": [
                {"state": states[0], "expected": 0, "x_v": low},
                {"state": states[2], "expected": 0, "x_v": values[2]},
                {"state": states[-3], "expected": 1, "x_v": values[-3]},
                {"state": states[-1], "expected": 1, "x_v": high},
            ],
            "min_high_over_vdd": 0.0235,
            "max_low_over_vdd": 0.9765,
        })

    def test_flags_a_wrong_or_intermediate_level(self):
        expect = functional.base.function()[1]
        good = [1.2 * expect(s) for s in functional.base.states()]
        self.assertEqual(functional.evaluate(good, 1.2, expect)["mismatches"], [])
        bad = list(good)
        bad[0] = 0.6
        self.assertEqual(len(functional.evaluate(bad, 1.2, expect)["mismatches"]), 1)

    def test_rejects_an_expression_the_catalog_grammar_rejects(self):
        for expr in ("A0 + A1 ^ S0", "A0 + BAD"):
            with self.subTest(expr=expr), tempfile.TemporaryDirectory() as tmp:
                root = pathlib.Path(tmp)
                (root / "design").mkdir()
                (root / "design" / "cells.json").write_text(json.dumps({"cells": [{
                    "name": "s5l_mux4_1", "inputs": functional.base.INPUTS, "outputs": {"X": expr}}]}))
                with mock.patch.object(functional.base, "ROOT", root), self.assertRaises(ValueError):
                    functional.base.function()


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
    """Check the replay inputs and committed trials without running the router."""

    def setUp(self):
        record = json.loads((HERE / "placement" / "results.json").read_text())
        self.record = record
        self.trials = {(t["settings"], t["circuit"], t["stage_order"]): t for t in record["trials"]}

    def test_every_combination_was_tried(self):
        expected = product(("library", "upstream"), ("1x", "2x"), (True, False))
        self.assertEqual(set(self.trials), set(expected))
        for t in self.trials.values():
            self.assertIn("width_nm" if t["placed"] else "diagnostic", t)

    def test_1x_control_reproduces_upstream_gds(self):
        control = self.trials["upstream", "1x", True]
        self.assertEqual(control["gds_sha256"], self.record["upstream_1x_gds_sha256"])

    def test_replay_uses_the_recorded_settings(self):
        with mock.patch.object(sys, "path", sys.path.copy()):
            place = load("mux_tree_2x_place", HERE / "placement" / "try_place.py")
        for name, settings in self.record["settings"].items():
            snapshot = HERE / "placement" / settings["source"]
            self.assertEqual(compare.sha(snapshot), settings["sha256"])
            archived = json.loads(snapshot.read_text())
            for circuit, ordered in product(("1x", "2x"), (True, False)):
                with self.subTest(name=name, circuit=circuit, ordered=ordered):
                    config = place.build(name, circuit, ordered)
                    self.assertNotIn("tap_column_nm", config["layout"])
                    self.assertNotIn("cell_width_step_nm", config["layout"])
                    self.assertEqual(config["layout"], archived["layout"])
                    self.assertEqual(config["process"], archived["process"])

    def test_comparison_identifies_the_historical_settings(self):
        note = compare.placement_note(self.record)
        self.assertIn("rail taps", note)
        self.assertIn("9603e8c", note)
        for settings in self.record["settings"].values():
            self.assertIn("placement/" + settings["source"], note)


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


def has_pinned_klt():
    try:
        return metadata.version("klayout-tools") == launcher.KLT_VERSION
    except metadata.PackageNotFoundError:
        return False


@unittest.skipUnless(has_pinned_klt(), f"requires klayout-tools {launcher.KLT_VERSION}")
class BatchLaunchTest(unittest.TestCase):
    """Build real klt batch job specs against fixture files, with no submission."""

    def setUp(self):
        from klayout_tools import characterize, sim

        stack = ExitStack()
        self.addCleanup(stack.close)
        self.root = pathlib.Path(stack.enter_context(tempfile.TemporaryDirectory()))
        pdk_root = self.root / "pdks"
        stack.enter_context(mock.patch.dict(os.environ, {
            "PDK_ROOT": str(pdk_root), "PARALLEL_LEGS_DEADLINE_S": "0",
        }))
        tech = pdk_root / "ihp-sg13cmos5l" / "libs.tech" / "ngspice"
        (tech / "models").mkdir(parents=True)
        (tech / "osdi").mkdir()
        self.model = tech / "models" / "mos.inc"
        self.model.write_text("* fixture model\n")
        (tech / "models" / "cornerMOSlv.lib").write_text('.include "mos.inc"\n')
        self.osdi = tech / "osdi" / "psp103.osdi"
        self.osdi.write_bytes(b"fixture OSDI")
        self.netlist = self.root / "s5l_mux4_1.spice"
        self.netlist.write_bytes(compare.NETLIST_1X.read_bytes())
        self.sim = stack.enter_context(mock.patch.object(sim, "run_sim", side_effect=self.simulate))
        stack.enter_context(mock.patch.object(characterize, "roundtrip_check_cells", return_value={
            "engine": "mock", "status": "pass", "message": "", "probe_netlist": None,
        }))

    def request(self, corner):
        request = json.loads((HERE / "requests" / f"{corner}.request.json").read_text())
        request["cells"][0]["netlist"] = self.netlist.name
        path = self.root / f"{corner}.request.json"
        path.write_text(json.dumps(request))
        return path

    def simulate(self, request_path, *, backend, capacity_wait_s, **kwargs):
        from klayout_tools.sim_batch_contract_jobspec import _build_batch_job_spec
        from klayout_tools.sim_remote import _build_remote_request

        self.assertEqual(backend, "batch")
        self.assertEqual(capacity_wait_s, 600)
        request = json.loads(pathlib.Path(request_path).read_text())
        remote = _build_remote_request(request, timeout_s=3000, keep_artifacts=False, want_waveforms=False)
        job = _build_batch_job_spec(
            remote, request["netlist"], corner_count=1, timeout_s=3000,
            request_dir=str(pathlib.Path(request_path).parent),
        )
        inputs = {f.name: f for f in job.inputs}
        worker = json.loads(inputs["request.json"].content)
        self.assertIs(worker["options"]["stage_model_inputs"], True)
        self.assertIn(worker["models"]["lib"], inputs)
        self.assertIn("mos.inc", inputs)
        self.assertEqual(worker["options"]["osdi_preload"], ["psp103.osdi"])
        self.assertEqual(pathlib.Path(inputs["psp103.osdi"].local_path).read_bytes(), self.osdi.read_bytes())
        included = inputs[self.netlist.name]
        netlist = included.content if included.content is not None else pathlib.Path(included.local_path).read_bytes()
        value = 2e-10 if b"w=1480n" in netlist else 1e-10
        return {"corners": [{"status": "pass", "corner_id": "fixture", "runtime_s": 1,
                             "measurements": [{"name": m["name"], "value": value}
                                              for m in request["measurements"]]}]}

    def test_every_grid_leg_ships_model_library_dependency_and_osdi(self):
        for corner, legs in (("tt", 2), ("ff", 2), ("ss", 4)):
            with self.subTest(corner=corner):
                self.sim.reset_mock()
                launcher.run(self.request(corner), self.root / "scratch")
                self.assertEqual(self.sim.call_count, legs)

    def test_retry_reuses_legs_until_an_input_changes(self):
        request = self.request("tt")
        scratch = self.root / "scratch"
        first = launcher.run(request, scratch)
        self.assertEqual(self.sim.call_count, 2)
        self.sim.reset_mock()
        retry = launcher.run(request, scratch)
        self.assertEqual(self.sim.call_count, 0)
        self.assertEqual(retry["liberty"], first["liberty"])

        self.netlist.write_bytes(compare.NETLIST.read_bytes())
        resized = launcher.run(request, scratch)
        self.assertEqual(self.sim.call_count, 2)
        self.assertNotEqual(resized["liberty"]["sha256"], first["liberty"]["sha256"])
        self.assertEqual(resized["provenance"]["input"]["content_hash"], "sha256:" + compare.sha(self.netlist))

        last = resized["liberty"]["path"]
        for source in (request, self.model, self.osdi):
            with self.subTest(source=source.name):
                source.write_bytes(source.read_bytes() + b"\n")
                self.sim.reset_mock()
                changed = launcher.run(request, scratch)
                self.assertEqual(self.sim.call_count, 2)
                self.assertNotEqual(changed["liberty"]["path"], last)
                last = changed["liberty"]["path"]


if __name__ == "__main__":
    sys.exit(unittest.main())
