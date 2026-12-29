import contextlib
import io
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import run_control as rc

CORNER, SHORT = "tt_1p20v_25c", "tt"


class RunControlTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = pathlib.Path(tmp.name)
        self.work = self.tmp / f"mid.{SHORT}"
        req = json.loads((rc.HERE.parent / "requests" / f"{SHORT}.compound.request.json").read_text())
        pdk = self.tmp / "pdk"
        for name in (req["models"]["lib"], *(o.split(req["models"]["pdk"] + "/")[1]
                                            for o in req["options"]["osdi_preload"])):
            f = pdk / req["models"]["pdk"] / name
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text("model")
        env = mock.patch.dict(os.environ, {"PDK_ROOT": str(pdk)})
        env.start()
        self.addCleanup(env.stop)

    def collect(self):
        return rc.cached_result(self.work, "mid", CORNER)

    def write_report(self, work, job):
        report = work / "cells" / rc.compare.CELL / "sim-report.json"
        report.parent.mkdir(parents=True, exist_ok=True)
        report.write_text(json.dumps({"environment": {"engine_version": "47", "remote": {"job_id": job}}}))
        return report

    def plant(self, lib, stamped=True):
        """Plant a fixture in the layout of a published attempt."""
        attempt = self.work / "attempt-fixture"
        report = self.write_report(attempt, "fixture")
        point = attempt / "point.lib"
        point.write_text(lib)
        req = rc.point_request(attempt, "mid", CORNER)
        (attempt / "request.json").write_text(json.dumps(req, indent=2))
        if stamped:
            (attempt / "stamp.json").write_text(json.dumps({
                "klt": "fixture-build", "inputs": rc.inputs(req), "lib": rc.sha(point), "report": rc.sha(report)}))
        completed = self.work / "completed"
        if not completed.is_symlink():
            completed.symlink_to(attempt.name, target_is_directory=True)
        return attempt

    def full_grid_lib(self, corner):
        return rc.compare.lib_paths(corner)["compound" if corner != CORNER else "tree"].read_text()

    def one_point_lib(self, req):
        corner = req["corner"]["name"]
        old = rc.compare.load(rc.compare.lib_paths(corner)["compound"])
        slew, = req["grid"]["input_transition_ns"]
        load, = req["grid"]["output_load_pf"]
        lines = [f"library (s5l_{corner}) {{", f"  cell ({rc.compare.CELL}) {{"]
        for state, power in old["leak"].items():
            lines.append(f'    leakage_power () {{ when : "{state}"; value : {power}; }}')
        for pin in rc.compare.PINS:
            lines.append(f"    pin ({pin}) {{ direction : input; capacitance : 0.01; }}")
        lines.append("    pin (X) { direction : output;")
        for pin in rc.compare.PINS:
            lines.append(f'      timing () {{ related_pin : "{pin}";')
            for name in ("cell_rise", "cell_fall", "rise_transition", "fall_transition"):
                lines.append(f'        {name} (lut) {{ index_1 ("{slew}"); index_2 ("{load}"); values ("0.1"); }}')
            lines.append("      }")
        return "\n".join(lines + ["    }", "  }", "}"])

    def test_unstamped_cache_fails(self):
        self.plant(self.full_grid_lib("ff_1p32v_m40c"), stamped=False)
        with self.assertRaisesRegex(ValueError, "no stamp"):
            self.collect()

    def test_wrong_corner_and_wrong_axes_fail(self):
        for corner, message in (("ff_1p32v_m40c", "Liberty corner"), (CORNER, "index_1")):
            with self.subTest(corner=corner):
                self.plant(self.full_grid_lib(corner))
                with self.assertRaisesRegex(ValueError, message):
                    self.collect()

    def test_changed_inputs_fail_even_under_optimized_python(self):
        req = rc.point_request(self.work, "mid", CORNER)
        self.plant(self.one_point_lib(req))
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(len(self.collect()["points"]), 24)
        next((self.tmp / "pdk").rglob("*.lib")).write_text("other model")
        with self.assertRaisesRegex(ValueError, "different inputs"):
            self.collect()
        result = subprocess.run([sys.executable, "-O", str(rc.HERE / "run_control.py"), str(self.tmp),
                                 "--collect-only"], capture_output=True, text=True, check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("different inputs", result.stderr)
        self.assertFalse((self.tmp / "control.json").exists())

    def test_changed_outputs_fail_before_any_job(self):
        attempt = self.plant(self.full_grid_lib(CORNER))
        self.write_report(attempt, "other job")
        with mock.patch.object(rc, "run") as run:
            with self.assertRaisesRegex(ValueError, "cached outputs changed"):
                rc.main([str(self.tmp)])
        run.assert_not_called()

    def test_legacy_cache_fails_before_any_job(self):
        self.work.mkdir()
        (self.work / "point.lib").write_text(self.full_grid_lib(CORNER))
        (self.work / "stamp.json").write_text("{}")
        with mock.patch.object(rc, "run") as run:
            with self.assertRaisesRegex(ValueError, "legacy point.lib"):
                rc.main([str(self.tmp)])
        run.assert_not_called()

    def test_retry_with_changed_netlist_starts_a_fresh_attempt(self):
        netlist = self.tmp / "compound.spice"
        netlist.write_text("old compound netlist")
        attempts = []
        point_request = rc.point_request

        def request_for(work, name, corner):
            req = point_request(work, name, corner)
            req["cells"][0]["netlist"] = str(netlist)
            return req

        def klt(args, **kwargs):
            if args == ["klt", "--version"]:
                return subprocess.CompletedProcess(args, 0, stdout="klt producing-build\n")
            self.assertNotIn("--resume", args)
            path = pathlib.Path(args[2])
            attempt = pathlib.Path(args[args.index("-o") + 1])
            self.assertEqual(path.parent, attempt)
            self.assertNotIn(attempt, attempts)
            self.assertFalse((attempt / "cells").exists())
            attempts.append(attempt)
            if len(attempts) == 1:
                self.write_report(attempt, "interrupted-job")
                return subprocess.CompletedProcess(args, 1)
            req = json.loads(path.read_text())
            (attempt / "point.lib").write_text(self.one_point_lib(req))
            self.write_report(attempt, "fresh-job")
            return subprocess.CompletedProcess(args, 0)

        with mock.patch.object(rc, "point_request", side_effect=request_for), \
                mock.patch.object(rc.subprocess, "run", side_effect=klt), contextlib.redirect_stdout(io.StringIO()):
            self.assertIsNone(rc.run(self.work, "mid", CORNER))
            self.assertIsNone(self.collect())
            netlist.write_text("changed compound netlist")
            result = rc.run(self.work, "mid", CORNER)
            self.assertEqual(self.collect(), result)
        self.assertEqual(len(attempts), 2)
        self.assertFalse((attempts[0] / "stamp.json").exists())
        self.assertEqual(result["fleet_job_id"], "fresh-job")
        self.assertEqual(result["klt"], "producing-build")
        stamp = json.loads((attempts[1] / "stamp.json").read_text())
        self.assertEqual(stamp["inputs"]["netlist"], rc.sha(netlist))

    def test_existing_result_stops_before_any_job(self):
        (self.tmp / "control.json").write_text("old")
        with mock.patch.object(rc, "run") as run, contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit):
                rc.main([str(self.tmp)])
        run.assert_not_called()

    def test_clean_collect_writes_to_scratch(self):
        rc.main([str(self.tmp), "--collect-only"])
        record = json.loads((self.tmp / "control.json").read_text())
        self.assertEqual(len(record["not_obtained"]), 3)

    def test_builds_are_preserved_per_corner_and_point(self):
        def cached(work, name, corner):
            build = "first-build" if name == "first" else f"mid-{corner.split('_', 1)[0]}-build"
            return {"klt": build, "ngspice": "ngspice-47", "input_slew_ns": 0.174, "load_pf": 0.0648,
                    "max_abs_relative_delta": 0, "max_abs_relative_leakage_delta": 0}

        with mock.patch.object(rc, "cached_result", side_effect=cached):
            rc.main([str(self.tmp), "--collect-only"])
        mid = json.loads((self.tmp / "control.json").read_text())
        first = json.loads((self.tmp / "control_first.json").read_text())
        self.assertNotIn("klt", mid)
        self.assertEqual(first["klt"], "first-build")
        self.assertEqual({c: v["klt"] for c, v in mid["corners"].items()},
                         {c: cached(None, "mid", c)["klt"] for c in rc.compare.CORNERS})
        for v in first["corners"].values():
            self.assertEqual(v["klt"], "first-build")
            del v["klt"]  # The committed controls use the older shared-build format.
        lines = []
        rc.compare.render_controls({"mid": mid, "first": first}, lines.append)
        for corner in rc.compare.CORNERS:
            matching = [line for line in lines if line.startswith(f"| {corner} |")]
            self.assertEqual(len(matching), 2)
            self.assertTrue(matching[0].endswith(f"| {mid['corners'][corner]['klt']} | ngspice-47 |"))
            self.assertTrue(matching[1].endswith("| first-build | ngspice-47 |"))


if __name__ == "__main__":
    unittest.main()
