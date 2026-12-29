"""Integration regression for concurrent run.sh --output-stage replays. Requires uv."""

import subprocess
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

RUNNER = Path(__file__).resolve().with_name("run.sh")


def replay():
    run = subprocess.run([RUNNER, "--output-stage"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if run.returncode:
        raise AssertionError(run.stdout)
    directory, = [line.removeprefix("Current census output: ") for line in run.stdout.splitlines()
                  if line.startswith("Current census output: ")]
    return directory


class ParallelReplayTest(unittest.TestCase):
    def test_two_replays_compare_the_reports_in_separate_directories(self):
        with ThreadPoolExecutor(max_workers=2) as pool:
            first, second = pool.submit(replay), pool.submit(replay)
            self.assertNotEqual(first.result(), second.result())


if __name__ == "__main__":
    unittest.main()
