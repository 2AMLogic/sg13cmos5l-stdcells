"""A shared parser error must still fail the Icarus truth-table check."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import compare
import test_arcs
from gen_functional import models


class CatalogOracleTest(unittest.TestCase):
    def test_nand_parsed_as_and(self):
        parse = models.gn.parse

        def drop_nand_inversion(expr):
            return parse("A*B" if expr == "!(A*B)" else expr)

        # Both the temporary NAND models and the arc evaluator see the same
        # incorrect parse tree. Only the raw catalog expression still says NAND.
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(models.gn, "parse", drop_nand_inversion),
            patch.object(compare, "ROOT", Path(tmp)),
        ):
            rtl = Path(tmp) / "rtl"
            rtl.mkdir()
            self.assertEqual(models.main(["--outdir", str(rtl)]), 0)
            with self.assertRaisesRegex(
                SystemExit, r"independent catalog oracle.*s5l_nand2_\d+\.Y"
            ):
                test_arcs.check_evaluator_against_rtl()


if __name__ == "__main__":
    unittest.main()
