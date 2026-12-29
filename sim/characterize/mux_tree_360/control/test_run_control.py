import contextlib
import io
import json
import os
import pathlib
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
        return rc.run(self.tmp, "mid", SHORT, CORNER, True)

    def plant(self, lib):
        """A cached point with a fixture report."""
        report = self.work / "cells" / "s5l_mux4_1" / "sim-report.json"
        report.parent.mkdir(parents=True, exist_ok=True)
        report.write_text(json.dumps({"environment": {"engine_version": "47", "remote": {"job_id": "j"}}}))
        (self.work / "point.lib").write_text(lib)

    def stamp(self):
        """Stamp the planted point as a successful run of the current inputs."""
        netlist = rc.compare.CHAR.parents[1] / "design/netlists/s5l_mux4_1.spice"
        report = self.work / "cells" / "s5l_mux4_1" / "sim-report.json"
        (self.work / "stamp.json").write_text(json.dumps({
            "klt": "x", "inputs": rc.inputs(self.work / "request.json", netlist),
            "lib": rc.sha(self.work / "point.lib"), "report": rc.sha(report)}))

    def full_grid_lib(self, corner):
        return (rc.compare.CHAR / "records" / rc.compare.CORNERS[corner]).read_text()

    def test_unstamped_cache_fails(self):
        self.plant(self.full_grid_lib("ff_1p32v_m40c"))
        with self.assertRaisesRegex(AssertionError, "no stamp"):
            self.collect()

    def test_wrong_corner_and_wrong_axes_fail(self):
        for corner, message in (("ff_1p32v_m40c", "Liberty corner"), (CORNER, "index_1")):
            self.collect()  # writes request.json
            self.plant(self.full_grid_lib(corner))
            self.stamp()
            with self.assertRaisesRegex(AssertionError, message):
                self.collect()
            (self.work / "point.lib").unlink()

    def test_changed_inputs_fail(self):
        self.collect()
        self.plant("library (x) {}")
        self.stamp()
        next((self.tmp / "pdk").rglob("*.lib")).write_text("other model")
        with self.assertRaisesRegex(AssertionError, "different inputs"):
            self.collect()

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


if __name__ == "__main__":
    unittest.main()
