"""The ERC replays must reject a changed report in the caller's checkout.

Needs neither klt nor the historical revision: a stand-in `git` supplies
a checkout of the committed reports whose runner succeeds, leaving only
the comparison in layout/replay-pre-resize.sh under test.
"""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

LAYOUT = Path(__file__).resolve().parents[1]
REPORTS = ("cells", "controls", "row.json", "output-stage")
GIT = """#!/usr/bin/env bash
case "$1 $2" in
    "cat-file -e") ;;
    "worktree add") cp -R "$HISTORICAL/." "${@: -2:1}" ;;
    "worktree remove") rm -rf "${@: -1}" ;;
    *) echo "unexpected git $*" >&2; exit 99 ;;
esac
"""


def copy_reports(tree):
    erc = tree / "layout/erc"
    erc.mkdir(parents=True)
    for name in REPORTS:
        source = LAYOUT / "erc" / name
        (shutil.copytree if source.is_dir() else shutil.copyfile)(source, erc / name)
    return erc


def executable(path, text):
    path.write_text(text)
    path.chmod(0o755)


class ErcReplayTest(unittest.TestCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        root = Path(holder.name)
        self.caller = copy_reports(root / "caller")
        self.script = root / "caller/layout/replay-pre-resize.sh"
        shutil.copy(LAYOUT / "replay-pre-resize.sh", self.script)
        executable(copy_reports(root / "historical") / "run.sh", "#!/bin/sh\n")
        (root / "bin").mkdir()
        executable(root / "bin/git", GIT)
        self.env = dict(os.environ, HISTORICAL=str(root / "historical"),
                        PATH=f"{root / 'bin'}{os.pathsep}{os.environ['PATH']}")

    def replay(self, *mode):
        return subprocess.run([self.script, "erc", *mode], env=self.env, text=True,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT)

    def test_unchanged_reports_pass(self):
        for mode in ((), ("--output-stage",)):
            with self.subTest(mode=mode):
                run = self.replay(*mode)
                self.assertEqual((run.returncode, run.stdout), (0, ""))

    def test_an_altered_report_fails(self):
        inherited = ("cells/s5l_inv_2.json", "controls/lvs/metal0.json", "row.json")
        cases = [((), name) for name in inherited]
        cases += [(("--output-stage",), name) for name in (*inherited, "output-stage/cells/s5l_nand3_1.json")]
        for mode, name in cases:
            with self.subTest(mode=mode, report=name):
                report = self.caller / name
                original = report.read_bytes()
                report.write_bytes(original.replace(b"3820", b"3900") if b"3820" in original else original + b"\n")
                run = self.replay(*mode)
                report.write_bytes(original)
                self.assertEqual(run.returncode, 1, run.stdout)
                self.assertIn(name, run.stdout)

    def test_a_missing_or_extra_inherited_report_fails(self):
        report = self.caller / "cells/s5l_inv_2.json"
        report.rename(report.with_name("extra.json"))
        run = self.replay("--output-stage")
        self.assertEqual(run.returncode, 1, run.stdout)
        for name in ("s5l_inv_2.json", "extra.json"):
            self.assertIn(name, run.stdout)


if __name__ == "__main__":
    unittest.main()
