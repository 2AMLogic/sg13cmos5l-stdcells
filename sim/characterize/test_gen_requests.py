import contextlib
import io
import pathlib
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import gen_requests as gr

COMMITTED = pathlib.Path(__file__).parent / "requests"


def run(*argv):
    with mock.patch.object(sys, "argv", ["gen_requests.py", *argv]):
        return gr.main()


class GenRequestsTest(unittest.TestCase):
    def test_committed_requests_fresh(self):
        self.assertEqual(run("--check"), 0)

    def test_check_without_requests_dir_fails_and_creates_nothing(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(gr, "HERE", pathlib.Path(d)):
            out = pathlib.Path(d) / "requests"
            self.assertEqual(run("--check"), 1)
            self.assertFalse(out.exists())

    def test_write_matches_the_committed_requests(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(gr, "HERE", pathlib.Path(d)):
            self.assertEqual(run(), 0)
            for key in gr.CORNERS:
                written = (pathlib.Path(d) / "requests" / f"{key}.request.json").read_bytes()
                self.assertEqual(written, (COMMITTED / f"{key}.request.json").read_bytes(), key)

    def test_check_names_a_stray_request(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(gr, "HERE", pathlib.Path(d)):
            out = pathlib.Path(d) / "requests"
            self.assertEqual(run(), 0)
            (out / "sf.request.json").write_bytes((out / "tt.request.json").read_bytes())
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                self.assertEqual(run("--check"), 1)
            self.assertIn("sf.request.json", err.getvalue())

    def test_check_names_a_stale_request(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(gr, "HERE", pathlib.Path(d)):
            self.assertEqual(run(), 0)
            (pathlib.Path(d) / "requests" / "ff.request.json").write_text("{}\n")
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                self.assertEqual(run("--check"), 1)
            self.assertIn("ff.request.json", err.getvalue())


if __name__ == "__main__":
    unittest.main()
