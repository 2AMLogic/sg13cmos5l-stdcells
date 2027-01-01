"""Exercise the LEF CLI on scratch GDS and read the library back with KLayout."""

import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from collections import defaultdict
from pathlib import Path

from klayout import db

LAYOUT = Path(__file__).resolve().parents[1]
GDS = LAYOUT / "gds"
LEF = LAYOUT / "lef" / "sg13cmos5l-stdcells.lef"
CATALOG = json.loads((LAYOUT.parent / "design/cells.json").read_text())


def generate(*args):
    return subprocess.run(
        [sys.executable, "-I", LAYOUT / "gen_lef.py", *args],
        check=False,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )


class ScratchTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.gds = Path(tmp.name) / "s5l_inv_1.gds"
        self.out = self.gds.with_suffix(".lef")
        self.args = ("--gds", self.gds.parent, "--out", self.out)
        self.layout = db.Layout()
        self.layout.read(str(GDS / self.gds.name))
        self.cell = self.layout.top_cell()
        self.a = next(
            s
            for s in self.cell.shapes(self.layout.layer(8, 25)).each()
            if s.text_string == "A"
        )
        self.layout.write(str(self.gds))

    def test_check_is_read_only(self):
        self.assertEqual(generate(*self.args, "--check").returncode, 1)
        self.assertFalse(self.out.exists())
        result = generate(*self.args)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertEqual(generate(*self.args, "--check").returncode, 0)
        self.out.write_bytes(b"edited")
        self.assertEqual(generate(*self.args, "--check").returncode, 1)
        self.assertEqual(self.out.read_bytes(), b"edited")

    def test_grid_checks_the_port_not_the_label(self):
        # A still covers (840, 1680) when only the label moves.
        self.a.text_pos += db.Vector(20, 0)
        self.layout.write(str(self.gds))
        result = generate(*self.args)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("PASS s5l_inv_1/A", result.stdout)
        original = self.out.read_bytes()

        # Translate both boxes of A and its label between adjacent grid lines.
        for shape in self.cell.shapes(self.layout.layer(8, 0)).each():
            if shape.box.contains(self.a.text_pos):
                shape.box = shape.box.moved(180, 0)
        self.a.text_pos += db.Vector(180, 0)
        self.layout.write(str(self.gds))
        result = generate(*self.args)
        self.assertNotEqual(result.returncode, 0)
        self.assertRegex(result.stdout, r"FAIL s5l_inv_1/A .*grid")
        self.assertIn("PASS s5l_inv_1/Y", result.stdout)
        self.assertEqual(self.out.read_bytes(), original)

    def test_required_label(self):
        self.a.text_string = "internal"
        self.layout.write(str(self.gds))
        result = generate(*self.args, "--check")
        self.assertRegex(result.stdout, r"FAIL s5l_inv_1/A .*label")
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(self.out.exists())

    def test_shared_component(self):
        self.cell.shapes(self.layout.layer(8, 25)).insert(
            db.Text("internal", self.a.text_pos.x + 10, self.a.text_pos.y)
        )
        self.layout.write(str(self.gds))
        result = generate(*self.args)
        self.assertIn(
            "FAIL s5l_inv_1/A Metal1 component also carries label internal",
            result.stdout,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(self.out.exists())

    def test_unequal_rails(self):
        for shape in self.cell.shapes(self.layout.layer(8, 0)).each():
            if shape.box.bottom == 3140 and shape.box.left == 0:
                shape.box = db.Box(0, 3140, shape.box.right + 420, 3580)
        self.layout.write(str(self.gds))
        result = generate(*self.args)
        self.assertIn("rail spans must match", result.stdout)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(self.out.exists())


class LibraryTest(unittest.TestCase):
    def test_library(self):
        result = generate("--check")
        self.assertEqual(result.returncode, 0, result.stdout)
        options = db.LoadLayoutOptions()
        config = options.lefdef_config
        config.pin_property_name = "PIN"
        if "TECH_LEF" in os.environ:
            config.lef_files = [str(Path(os.environ["TECH_LEF"]).resolve(strict=True))]
        options.lefdef_config = config
        library = db.Layout()
        library.read(str(LEF), options)
        self.assertEqual(library.dbu, 0.001)
        names = sorted(p.stem for p in GDS.glob("*.gds"))
        self.assertEqual(sorted(c.name for c in library.each_cell()), names)
        print(f"KLayout {db.__version__} loaded {library.cells()} macros")

        text = LEF.read_text()
        self.assertRegex(
            text,
            r"SITE S5LCore\s+CLASS CORE ;\s+SYMMETRY Y ;\s+SIZE 0\.420 BY 3\.360 ;",
        )
        rows = {c["name"]: c for c in CATALOG["cells"]}
        for name in names:
            with self.subTest(cell=name):
                macro = text.split(f"MACRO {name}\n")[1].split(f"END {name}\n")[0]
                self.assertIn("CLASS CORE ;", macro)
                self.assertIn("SITE S5LCore ;", macro)
                self.assertEqual(macro.count("SHAPE ABUTMENT ;"), 2)
                interface = {"VDD": ("INOUT", "POWER"), "VSS": ("INOUT", "GROUND")}
                for key, direction in [("inputs", "INPUT"), ("outputs", "OUTPUT")]:
                    for pin in rows[name][key]:
                        interface[pin] = (direction, "SIGNAL")
                        self.assertIn(f"PASS {name}/{pin} ", result.stdout)
                fields = re.findall(
                    r"PIN (\w+)\s+DIRECTION (\w+) ;\s+USE (\w+) ;", macro
                )
                self.assertCountEqual(fields, [(p, *v) for p, v in interface.items()])
                self.check_geometry(library, name, interface)

    def check_geometry(self, library, name, interface):
        gds = db.Layout()
        gds.read(str(GDS / f"{name}.gds"))
        cell = gds.top_cell()
        metal = db.Region(cell.shapes(gds.layer(8, 0)))
        labels = {
            s.text_string: s.text_pos for s in cell.shapes(gds.layer(8, 25)).each()
        }
        macro = library.cell(name)
        outline = macro.bbox(library.find_layer("OUTLINE"))
        width = metal.bbox().width()
        self.assertEqual(outline, db.Box(0, 0, width, 3360))
        self.assertEqual(width % 420, 0)

        ports = defaultdict(db.Region)
        for shape in macro.shapes(library.find_layer("Metal1.PIN")).each():
            ports[shape.property("PIN")].insert(shape.polygon)
        self.assertEqual(set(ports), set(interface))
        remaining = metal.dup()
        for pin, port in ports.items():
            drawn = next(p for p in metal.each_merged() if p.inside(labels[pin]))
            self.assertTrue((port ^ db.Region(drawn)).is_empty(), pin)
            if interface[pin][1] == "SIGNAL":
                self.assertTrue(
                    any(
                        p.inside(db.Point(x, y))
                        for p in port.each_merged()
                        for x in range(0, width + 1, 420)
                        for y in range(0, 3361, 420)
                    ),
                    pin,
                )
            remaining -= port
        for pin, y in [("VSS", 0), ("VDD", 3360)]:
            rail = db.Region(db.Box(0, y - 220, width, y + 220))
            self.assertTrue((rail - ports[pin]).is_empty(), pin)
        obs = db.Region(macro.shapes(library.find_layer("Metal1.OBS")))
        self.assertTrue((obs ^ remaining).is_empty())


if __name__ == "__main__":
    unittest.main()
