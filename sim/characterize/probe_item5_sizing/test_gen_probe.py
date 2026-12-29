"""Check the historical output-PMOS experiments without running SPICE."""

import tempfile
import unittest
from pathlib import Path

from sim.characterize.probe_item5_sizing import gen_probe


class ProbeTest(unittest.TestCase):
    def test_output_pmos_variants(self):
        variants = {
            "v0_baseline": ("w=1120n", "ng=1"),
            "v1_pmos_2240": ("w=2240n", "ng=2"),
            "v4_pmos_1680": ("w=1680n", "ng=2"),
        }
        cells = {"s5l_nand3_1": 3, "s5l_nand3b_1": 3, "s5l_nand4_1": 4}
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            for variant, (width, ng) in variants.items():
                gen_probe.testbench(directory, variant)
                for cell, count in cells.items():
                    with self.subTest(variant=variant, cell=cell):
                        lines = (directory / f"{cell}.spice").read_text().splitlines()
                        pmos = [line.split() for line in lines if line.startswith("XMP")]
                        output_sizes = [row[6:9] for row in pmos if row[1] == "Y"]
                        self.assertEqual(output_sizes, [[width, "l=130n", ng]] * count)
                        if cell == "s5l_nand3b_1":
                            self.assertIn(
                                "XMP0 A_N_b A_N VDD VDD sg13_lv_pmos w=1120n l=130n ng=1 m=1", lines
                            )
