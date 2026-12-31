"""The shared klt preflight, against a fake klt (no klt or KLayout needed)."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

LAYOUT = Path(__file__).resolve().parents[1]
PIN = json.loads((LAYOUT / "toolchain.json").read_text())


class ToolchainPinTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        shutil.copy(LAYOUT / "toolchain_pin.py", self.tmp)
        self.write_pin(PIN)
        self.klt = self.tmp / "klt"
        self.fake_klt()

    def write_pin(self, pin):
        (self.tmp / "toolchain.json").write_text(json.dumps(pin))

    def fake_klt(self, version=PIN["klt"]["version_reported"], missing="none"):
        self.klt.write_text(
            f'#!/bin/sh\n[ "$1" = --version ] && {{ echo "klt {version}"; exit 0; }}\n[ "$1" != {missing} ]\n'
        )
        self.klt.chmod(0o755)

    def check(self, klt=None):
        """Run the check the way setup-env.sh does."""
        return subprocess.run(
            [sys.executable, "-I", self.tmp / "toolchain_pin.py", "--klt", klt or self.klt, "--hint", "via the test"],
            check=False, capture_output=True, text=True,
        )

    def assert_refused(self, message, klt=None):
        run = self.check(klt)
        self.assertEqual(run.returncode, 1, run.stderr)
        self.assertIn(message, run.stderr)
        self.assertNotIn("Traceback", run.stderr)

    def test_pinned_klt_passes(self):
        run = self.check()
        self.assertEqual((run.returncode, run.stderr), (0, ""))

    def test_missing_command(self):
        self.fake_klt(missing="lvs")
        self.assert_refused(f"Missing klt lvs, install {PIN['klt']['install_spec']} via the test")

    def test_stale_version(self):
        self.fake_klt(version="0.0.1")
        self.assert_refused("Found klt 0.0.1, install ")

    def test_missing_binary(self):
        self.assert_refused("Cannot run ", klt=self.tmp / "absent")

    def test_pin_without_a_usable_command_list(self):
        for commands in (None, [], "drc"):
            with self.subTest(commands=commands):
                pin = json.loads(json.dumps(PIN))
                if commands is None:
                    del pin["klt"]["klt_required_commands"]
                else:
                    pin["klt"]["klt_required_commands"] = commands
                self.write_pin(pin)
                self.assert_refused("klt_required_commands")

    def test_pin_with_an_option_for_a_command(self):
        # The fake klt exits 0 for `--lvs --help`, as the real one does.
        pin = json.loads(json.dumps(PIN))
        pin["klt"]["klt_required_commands"] = ["drc", "erc", "--lvs"]
        self.write_pin(pin)
        self.assert_refused("entry '--lvs' is an option")

    def run_layout_script(self, script, *args):
        # The runners check the klt on PATH, under the same -I as run.sh.
        env = dict(os.environ, PATH=f"{self.tmp}{os.pathsep}{os.environ['PATH']}")
        return subprocess.run(
            [sys.executable, "-I", LAYOUT / script, *args],
            cwd=LAYOUT.parent, env=env, check=False, capture_output=True, text=True,
        )

    def test_census_refuses_before_writing(self):
        self.fake_klt(missing="lvs")
        out = self.tmp / "out"
        run = self.run_layout_script("drc-lvs/census.py", "--out", out)
        self.assertEqual(run.returncode, 1, run.stderr)
        self.assertIn("Missing klt lvs", run.stderr)
        self.assertFalse(out.exists())

    def test_erc_requires_extract(self):
        self.fake_klt(missing="extract")
        run = self.run_layout_script("erc/erc.py")
        self.assertEqual(run.returncode, 1, run.stderr)
        self.assertIn(f"Missing klt extract, install {PIN['klt']['install_spec']} via run.sh", run.stderr)


if __name__ == "__main__":
    unittest.main()
