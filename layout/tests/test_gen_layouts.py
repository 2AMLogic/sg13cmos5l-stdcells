"""Tests for layout/gen_layouts.py and the committed layout/gds/*.gds.

layout/gen_layouts.py is the SG13CMOS5L layout adapter (issue #299): it
resolves the cell names layout/sg13cmos5l-cells.config.json selects against
design/cells.json and delegates to the pinned upstream generator
(layout/vendor/sg13g2-stdcells/layout/gen_layouts.py, reuse.lock.json). The
engine tests pin that delegation -- the vendored file by hash, the netlist
module it holds by path -- and the scratch-tree tests drive the CLI end to
end: a catalog edit must reach the GDS check, and a selection that is not a
catalog name must fail before anything is drawn.
"""
import hashlib
import importlib.util
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

LAYOUT = pathlib.Path(__file__).resolve().parents[1]
REPO = LAYOUT.parent
ADAPTER = LAYOUT / "gen_layouts.py"
CONFIG_PATH = LAYOUT / "sg13cmos5l-cells.config.json"
CATALOG_PATH = REPO / "design" / "cells.json"
GDS = LAYOUT / "gds"
VENDORED = LAYOUT / "vendor" / "sg13g2-stdcells" / "layout" / "gen_layouts.py"
VENDORED_NETLIST = LAYOUT / "vendor" / "sg13g2-stdcells" / "design" / "gen_netlists.py"

# Loaded by path under its own name: the vendored engine is `gen_layouts` too.
_spec = importlib.util.spec_from_file_location("sg13cmos5l_gen_layouts", ADAPTER)
gl = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gl)

CATALOG = json.loads(CATALOG_PATH.read_text())
CONFIG = json.loads(CONFIG_PATH.read_text())
BY_NAME = {c["name"]: c for c in CATALOG["cells"]}
SELECTED = CONFIG["cells"]


class ResolveCellsTest(unittest.TestCase):
    """The selection rule as an exercised rule: names in, catalog rows out."""

    catalog = [{"name": "c_a", "drive": 1}, {"name": "c_b", "drive": 2}]

    def test_rows_come_back_in_selection_order(self):
        self.assertEqual(gl.resolve_cells(["c_b", "c_a"], self.catalog), [self.catalog[1], self.catalog[0]])
        self.assertEqual(gl.resolve_cells([], self.catalog), [])

    def test_missing_name_is_named(self):
        with self.assertRaises(ValueError) as raised:
            gl.resolve_cells(["c_a", "c_nope"], self.catalog)
        self.assertEqual(str(raised.exception), "cell 'c_nope' is not in design/cells.json")

    def test_duplicate_selection_is_named(self):
        with self.assertRaises(ValueError) as raised:
            gl.resolve_cells(["c_a", "c_b", "c_a"], self.catalog)
        self.assertEqual(str(raised.exception), "cell 'c_a' is selected twice")

    def test_a_copied_definition_is_refused_not_resolved(self):
        """The drift hazard the adapter removes: a cell row pasted back into
        the layout config must not pass as a selection."""
        with self.assertRaises(ValueError) as raised:
            gl.resolve_cells([dict(self.catalog[0])], self.catalog)
        self.assertEqual(
            str(raised.exception),
            "cells entry {'name': 'c_a', 'drive': 1} is not a cell name; cell definitions live in design/cells.json",
        )

    def test_non_list_selection_is_refused(self):
        for selected in (None, "c_a", {"c_a": 1}):
            with self.subTest(selected=selected), self.assertRaises(ValueError) as raised:
                gl.resolve_cells(selected, self.catalog)
            self.assertEqual(str(raised.exception), "cells must be a list of cell names")

    def test_a_catalog_without_cells_is_refused(self):
        with self.assertRaises(ValueError) as raised:
            gl.resolve_cells(["c_a"], None)
        self.assertEqual(str(raised.exception), "design/cells.json has no list of cells")

    def test_duplicate_catalog_name_is_refused(self):
        with self.assertRaises(ValueError) as raised:
            gl.resolve_cells(["c_a"], self.catalog + [dict(self.catalog[0])])
        self.assertEqual(str(raised.exception), "design/cells.json defines cell 'c_a' twice")


class EngineTest(unittest.TestCase):
    """The adapter must run the pinned vendored engine, never a second copy."""

    def test_engine_is_the_pinned_vendored_file(self):
        self.assertEqual(pathlib.Path(gl.engine.__file__).resolve(), VENDORED.resolve())

    def test_vendored_engine_matches_the_reuse_pin(self):
        """sha256 of the vendored file equals the reuse.lock.json entry, so a
        hand-edit of the vendored copy fails here instead of drifting from the
        pin of record."""
        lock = json.loads((REPO / "reuse.lock.json").read_text())
        entries = [
            f
            for imp in lock["imports"]
            for f in imp["files"]
            if f["local"] == "layout/vendor/sg13g2-stdcells/layout/gen_layouts.py"
        ]
        self.assertEqual(len(entries), 1)
        self.assertEqual(hashlib.sha256(VENDORED.read_bytes()).hexdigest(), entries[0]["sha256"])

    def test_engine_holds_the_vendored_netlist_module_under_its_own_name(self):
        """The engine imports its netlist generator as `gen_netlists`, the name
        this repo's design/gen_netlists.py adapter has too. The engine must hold
        the vendored copy, and must leave neither it under the shared name nor
        the vendored design/ directory on sys.path: otherwise whichever of the
        two adapters a process imports first decides which netlist module the
        other one's later `import gen_netlists` returns."""
        self.assertEqual(pathlib.Path(gl.engine.gn.__file__).resolve(), VENDORED_NETLIST.resolve())
        self.assertIs(gl.sync_outputs, gl.engine.gn.sync_outputs)
        shared = sys.modules.get("gen_netlists")
        self.assertTrue(
            shared is None or pathlib.Path(shared.__file__).resolve() != VENDORED_NETLIST.resolve(),
            f"the vendored netlist engine is registered as `gen_netlists`: {shared}",
        )
        self.assertNotIn(str(VENDORED_NETLIST.parent), sys.path)


class ConfigTest(unittest.TestCase):
    """The assembled config is the selection, resolved from the catalog."""

    def test_selection_is_the_six_placed_catalog_names(self):
        self.assertEqual(SELECTED, ["s5l_buf_1", "s5l_buf_2", "s5l_buf_4", "s5l_inv_1", "s5l_inv_2", "s5l_inv_4"])

    def test_config_is_the_selection_resolved_plus_process_and_layout(self):
        config = gl.build_config()
        self.assertEqual(config["cells"], [BY_NAME[n] for n in SELECTED])
        for key in ("schema_version", "library", "scope", "process", "layout"):
            self.assertEqual(config[key], CONFIG[key], key)
        self.assertEqual(set(config), set(CONFIG))


class GeneratorTest(unittest.TestCase):
    def test_committed_gds_are_exactly_the_selection(self):
        self.assertEqual(sorted(p.name for p in GDS.glob("*.gds")), sorted(f"{n}.gds" for n in SELECTED))

    def test_freshness_check_passes_on_committed(self):
        files = gl.generate()
        for name, data in files.items():
            self.assertEqual((GDS / name).read_bytes(), data, name)

    def test_cli_check_exits_0(self):
        r = subprocess.run(
            [sys.executable, "-I", str(ADAPTER), "--out", str(GDS), "--check"],
            capture_output=True, text=True, timeout=300, cwd=str(REPO),
        )
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stderr, "")
        self.assertIn(f"{len(SELECTED)} GDS fresh", r.stdout)

    def test_cli_write_mode_reproduces_the_committed_streams(self):
        out = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, out, ignore_errors=True)
        r = subprocess.run(
            [sys.executable, "-I", str(ADAPTER), "--out", str(out)],
            capture_output=True, text=True, timeout=300, cwd=str(REPO),
        )
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(f"wrote {len(SELECTED)} GDS to", r.stdout)
        for name in SELECTED:
            self.assertEqual((out / f"{name}.gds").read_bytes(), (GDS / f"{name}.gds").read_bytes(), name)


class ScratchTreeTest(unittest.TestCase):
    """The CLI end to end on edited inputs. The script resolves REPO from its
    own __file__, so the shadow tree carries a copy of the script and the
    edited config or catalog, and symlinks the pinned engine (a symlinked
    script would resolve back to the real inputs). `--check` reads the
    committed GDS and writes nothing."""

    def tree(self, catalog=None, config=None):
        root = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, root, ignore_errors=True)
        (root / "layout").mkdir()
        (root / "design").mkdir()
        shutil.copy(ADAPTER, root / "layout" / "gen_layouts.py")
        (root / "layout" / "vendor").symlink_to(LAYOUT / "vendor")
        (root / "design" / "cells.json").write_text(json.dumps(CATALOG if catalog is None else catalog))
        (root / "layout" / "sg13cmos5l-cells.config.json").write_text(
            json.dumps(CONFIG if config is None else config)
        )
        return root

    def check(self, root):
        return subprocess.run(
            [sys.executable, "-I", str(root / "layout" / "gen_layouts.py"), "--out", str(GDS), "--check"],
            capture_output=True, text=True, timeout=300, cwd=str(root),
        )

    def test_a_catalog_drive_edit_reaches_the_gds_check(self):
        """The failure the copied rows allowed (issue #299): a catalog edit left
        the GDS check green on the old definition. Resolved, the edited cell is
        the one stale file, and only it."""
        catalog = json.loads(json.dumps(CATALOG))
        next(c for c in catalog["cells"] if c["name"] == "s5l_inv_1")["drive"] = 2
        r = self.check(self.tree(catalog=catalog))
        self.assertEqual(r.returncode, 1, r.stderr)
        stale = [line for line in r.stderr.splitlines() if line.startswith("stale:")]
        self.assertEqual(len(stale), 1, r.stderr)
        self.assertIn("s5l_inv_1.gds", stale[0])
        for other in set(SELECTED) - {"s5l_inv_1"}:
            self.assertNotIn(f"{other}.gds", r.stderr)
        self.assertIn("1 GDS file(s) out of date; run layout/gen_layouts.py", r.stderr)
        self.assertEqual(r.stdout, "")

    def test_untouched_inputs_stay_fresh_through_the_shadow_tree(self):
        """Control for the test above: the shadow tree itself changes nothing."""
        r = self.check(self.tree())
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(f"{len(SELECTED)} GDS fresh", r.stdout)

    def test_a_missing_selection_fails_before_any_gds_is_compared(self):
        r = self.check(self.tree(config=dict(CONFIG, cells=SELECTED + ["s5l_nope_1"])))
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIn("gen_layouts: invalid config layout/sg13cmos5l-cells.config.json: ", r.stderr)
        self.assertIn("cell 's5l_nope_1' is not in design/cells.json", r.stderr)
        self.assertEqual(r.stdout, "")

    def test_a_duplicate_selection_fails_clearly(self):
        r = self.check(self.tree(config=dict(CONFIG, cells=SELECTED + ["s5l_inv_1"])))
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIn("cell 's5l_inv_1' is selected twice", r.stderr)
        self.assertEqual(r.stdout, "")

    def test_a_copied_definition_fails_clearly(self):
        config = dict(CONFIG, cells=list(SELECTED))
        config["cells"][3] = BY_NAME["s5l_inv_1"]
        r = self.check(self.tree(config=config))
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIn("is not a cell name; cell definitions live in design/cells.json", r.stderr)
        self.assertEqual(r.stdout, "")

    def test_an_unplaceable_selection_keeps_the_engine_refusal(self):
        """Exit 3 and the engine's named reason, as the vendored CLI reports it
        (s5l_nand2_1 is a channel-track failure in layout/census.md)."""
        config = dict(CONFIG, cells=list(SELECTED))
        config["cells"][3] = "s5l_nand2_1"
        r = self.check(self.tree(config=config))
        self.assertEqual(r.returncode, 3, r.stderr)
        self.assertIn("gen_layouts: cannot place: cell 's5l_nand2_1': ", r.stderr)
        self.assertEqual(r.stdout, "")


if __name__ == "__main__":
    unittest.main()
