"""Tests for layout/gen_layouts.py and the committed layout/gds/*.gds.

layout/gen_layouts.py is the SG13CMOS5L layout adapter (issue #299): it
resolves the cell names layout/sg13cmos5l-cells.config.json selects against
design/cells.json and delegates to the pinned upstream generator
(layout/vendor/sg13g2-stdcells/layout/gen_layouts.py, reuse.lock.json), the
netlist module and the maze router vendored beside it from the same commit
(layout/gen_netlists.py, layout/maze.py), which is not the design pin that
generates design/netlists/ (issue #315). The engine tests pin that
delegation -- the three vendored files by hash and tied to one lock commit,
the netlist module and the maze router the engine holds by path, and each
adapter keeping its own netlist module whichever is imported first -- and
the scratch-tree tests drive the CLI end to end: a catalog edit must reach
the GDS check, and a selection that is not a catalog name must fail before
anything is drawn. The sizing tests hold the output-stage override
(decision record 0008, issue #222) to what it does: the selectors follow the
selection, and the three NAND cells place only with `keep_fingers`. The
census tests hold layout/census.md to what the engines produce: the
selection is every catalog cell that places, the refusal is verbatim, the
devices are the committed SPICE's at the same widths, and the finger counts
drawn differently from the committed SPICE are the nineteen cells the census
names.
"""
import hashlib
import importlib.util
import json
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest

LAYOUT = pathlib.Path(__file__).resolve().parents[1]
REPO = LAYOUT.parent
ADAPTER = LAYOUT / "gen_layouts.py"
CONFIG_PATH = LAYOUT / "sg13cmos5l-cells.config.json"
CATALOG_PATH = REPO / "design" / "cells.json"
GDS = LAYOUT / "gds"
VENDOR = LAYOUT / "vendor" / "sg13g2-stdcells"
VENDORED = VENDOR / "layout" / "gen_layouts.py"
VENDORED_NETLIST = VENDOR / "layout" / "gen_netlists.py"
VENDORED_MAZE = VENDOR / "layout" / "maze.py"
DESIGN_ENGINE = VENDOR / "design" / "gen_netlists.py"
LOCK = json.loads((REPO / "reuse.lock.json").read_text())
LAYOUT_PIN = "855f7a27d6c939c493e2d318b54e0f9c34732909"
DESIGN_PIN = "b53b797f7040aea8c8e9bbf6e4e7fb92213058d3"

# Loaded by path under its own name: the vendored engine is `gen_layouts` too.
_spec = importlib.util.spec_from_file_location("sg13cmos5l_gen_layouts", ADAPTER)
gl = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gl)

CATALOG = json.loads(CATALOG_PATH.read_text())
CONFIG = json.loads(CONFIG_PATH.read_text())
BY_NAME = {c["name"]: c for c in CATALOG["cells"]}
SELECTED = CONFIG["cells"]
REFUSED = {
    "s5l_mux4_1": "nets ['X', 'n1', 'n10', 'n11', 'n2', 'n3', 'n4', 'n5', 'n6', 'n7', 'n8', 'n9', "
                  "'S0_b', 'S1_b', 'X_i'] need 15 channel tracks, config allows 1",
}
# The cells whose drawn finger counts differ from the committed SPICE, as
# layout/census.md records them.
DRAWN_FINGERS_DIFFER = {
    "s5l_a21o_1", "s5l_a21o_2", "s5l_a21oi_1", "s5l_a21oi_2", "s5l_and2_1", "s5l_and2_2",
    "s5l_mux2_1", "s5l_mux2_2", "s5l_xnor2_1", "s5l_xor2_1",
    "s5l_nand2_1", "s5l_nand2_2", "s5l_nand2b_1", "s5l_nor2_1", "s5l_nor2_2", "s5l_nor2b_1",
    "s5l_o21ai_1", "s5l_or2_1", "s5l_or2_2",
}


def lock_entry(local):
    """The one (commit, sha256) the lock records for a vendored local path."""
    found = [(imp["commit"], f["sha256"]) for imp in LOCK["imports"] for f in imp["files"] if f["local"] == local]
    if len(found) != 1:
        raise ValueError(f"reuse.lock.json records {len(found)} entries for {local}, expected one")
    return found[0]


def rel(path):
    return path.relative_to(REPO).as_posix()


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
        _, recorded = lock_entry(rel(VENDORED))
        self.assertEqual(hashlib.sha256(VENDORED.read_bytes()).hexdigest(), recorded)

    def test_vendored_netlist_companion_matches_the_reuse_pin(self):
        """Same pin of record for the netlist module the engine draws through."""
        _, recorded = lock_entry(rel(VENDORED_NETLIST))
        self.assertEqual(hashlib.sha256(VENDORED_NETLIST.read_bytes()).hexdigest(), recorded)

    def test_vendored_maze_router_matches_the_reuse_pin(self):
        """And for the maze router the engine imports (the opt-in maze-routed plan)."""
        _, recorded = lock_entry(rel(VENDORED_MAZE))
        self.assertEqual(hashlib.sha256(VENDORED_MAZE.read_bytes()).hexdigest(), recorded)

    def test_the_layout_side_files_are_one_upstream_commit(self):
        """The engine calls into its netlist module (`contact_floor_nm`) and its
        maze router (`maze.RouteError`, `maze.stages`), so the three have to
        come from the same upstream commit: one lock element, one commit,
        exactly those three files."""
        commit = lock_entry(rel(VENDORED))[0]
        self.assertEqual(lock_entry(rel(VENDORED_NETLIST))[0], commit)
        self.assertEqual(lock_entry(rel(VENDORED_MAZE))[0], commit)
        elements = [imp for imp in LOCK["imports"] if imp["commit"] == commit]
        self.assertEqual(len(elements), 1)
        self.assertEqual(
            {f["local"] for f in elements[0]["files"]},
            {rel(VENDORED), rel(VENDORED_NETLIST), rel(VENDORED_MAZE)},
        )
        self.assertEqual(commit, LAYOUT_PIN)

    def test_the_design_netlist_engine_is_a_separate_pin(self):
        """design/netlists/ comes from the b53b797f engine, vendored at its own
        path under its own commit; the layout pin is the later revision that
        draws the resized NAND cells (issue #222). Two local paths, two lock
        commits. The bytes are the same, and that is a fact about upstream,
        not a shared file: `design/gen_netlists.py` did not change between
        the two pins (`git diff b53b797f 855f7a27 -- design/gen_netlists.py`
        is empty), so the layout-side companion is that engine verbatim."""
        layout_commit, layout_sha = lock_entry(rel(VENDORED_NETLIST))
        design_commit, design_sha = lock_entry(rel(DESIGN_ENGINE))
        self.assertNotEqual(rel(VENDORED_NETLIST), rel(DESIGN_ENGINE))
        self.assertNotEqual(layout_commit, design_commit)
        self.assertEqual(layout_commit, LAYOUT_PIN)
        self.assertEqual(design_commit, DESIGN_PIN)
        self.assertEqual(layout_sha, design_sha)
        self.assertEqual(hashlib.sha256(DESIGN_ENGINE.read_bytes()).hexdigest(), design_sha)
        self.assertEqual(VENDORED_NETLIST.read_bytes(), DESIGN_ENGINE.read_bytes())

    def test_engine_holds_the_layout_side_netlist_module_under_its_own_name(self):
        """The engine imports its netlist generator as `gen_netlists`, the name
        this repo's design/gen_netlists.py adapter has too, and finds it by
        putting `../design` on sys.path, which points at the separate design
        pin. The engine must hold the layout-side copy and restore the shared
        module name and sys.path so both adapters can run in either import
        order. Its maze router is imported the same way, as `maze` from the
        engine's own directory: bound to the vendored copy, then put back."""
        self.assertEqual(pathlib.Path(gl.engine.gn.__file__).resolve(), VENDORED_NETLIST.resolve())
        self.assertIs(gl.sync_outputs, gl.engine.gn.sync_outputs)
        self.assertTrue(callable(gl.engine.gn.contact_floor_nm))
        self.assertEqual(pathlib.Path(gl.engine.maze.__file__).resolve(), VENDORED_MAZE.resolve())
        self.assertTrue(callable(gl.engine.maze.RouteError) and callable(gl.engine.maze.stages))
        shared = sys.modules.get("gen_netlists")
        self.assertTrue(
            shared is None or pathlib.Path(shared.__file__).resolve() != VENDORED_NETLIST.resolve(),
            f"the vendored netlist engine is registered as `gen_netlists`: {shared}",
        )
        shared_maze = sys.modules.get("maze")
        self.assertTrue(
            shared_maze is None or pathlib.Path(shared_maze.__file__).resolve() != VENDORED_MAZE.resolve(),
            f"the vendored maze router is registered as `maze`: {shared_maze}",
        )
        for directory in (VENDORED.parent, DESIGN_ENGINE.parent):
            self.assertNotIn(str(directory), sys.path)


class ImportOrderTest(unittest.TestCase):
    """Both adapters in one process, whichever is imported first: each keeps
    its own netlist engine under its own module name. The design adapter is
    imported the way rtl/gen_models.py imports it; the layout adapter the way
    this file does."""

    PROBE = textwrap.dedent(
        """
        import importlib.util, json, pathlib, sys
        root, order = pathlib.Path(sys.argv[1]), sys.argv[2]

        def layout_adapter():
            spec = importlib.util.spec_from_file_location("probe_gen_layouts", root / "layout" / "gen_layouts.py")
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            return module

        def design_adapter():
            sys.path.insert(0, str(root / "design"))
            import gen_netlists
            return gen_netlists

        if order == "layout-first":
            gl, gn = layout_adapter(), design_adapter()
        else:
            gn, gl = design_adapter(), layout_adapter()
        print(json.dumps({
            "layout_gn": pathlib.Path(gl.engine.gn.__file__).resolve().as_posix(),
            "design_engine": pathlib.Path(gn.engine.__file__).resolve().as_posix(),
            "shared": pathlib.Path(sys.modules["gen_netlists"].__file__).resolve().as_posix(),
            "design_name_is_engine": sys.modules["sg13g2_stdcells_gen_netlists"] is gn.engine,
            "layout_name_is_companion": sys.modules["sg13g2_stdcells_layout_gen_netlists"] is gl.engine.gn,
            "parser_is_design_engine": gn.parse is gn.engine.parse,
            "parser_is_companion": gn.parse is gl.engine.gn.parse,
            "vendor_dirs_on_path": [p for p in sys.path
                                    if p.endswith(("sg13g2-stdcells/layout", "sg13g2-stdcells/design"))],
        }))
        """
    )

    def probe(self, order):
        r = subprocess.run(
            [sys.executable, "-I", "-c", self.PROBE, str(REPO), order],
            capture_output=True, text=True, timeout=120, cwd=str(REPO),
        )
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_layout_adapter_first(self):
        self.assert_engines_are_kept_apart(self.probe("layout-first"))

    def test_design_adapter_first(self):
        self.assert_engines_are_kept_apart(self.probe("design-first"))

    def assert_engines_are_kept_apart(self, seen):
        self.assertEqual(seen["layout_gn"], VENDORED_NETLIST.resolve().as_posix())
        self.assertEqual(seen["design_engine"], DESIGN_ENGINE.resolve().as_posix())
        self.assertEqual(seen["shared"], (REPO / "design" / "gen_netlists.py").resolve().as_posix())
        self.assertTrue(seen["design_name_is_engine"])
        self.assertTrue(seen["layout_name_is_companion"])
        # The design adapter's re-exported parser is its own engine's: the
        # layout-side module never becomes "the one shared parser".
        self.assertTrue(seen["parser_is_design_engine"])
        self.assertFalse(seen["parser_is_companion"])
        self.assertEqual(seen["vendor_dirs_on_path"], [])


class ConfigTest(unittest.TestCase):
    """The assembled config is the selection, resolved from the catalog."""

    def test_selection_is_the_39_placed_catalog_names(self):
        self.assertEqual(SELECTED, [
            "s5l_a21o_1", "s5l_a21o_2", "s5l_a21oi_1", "s5l_a21oi_2", "s5l_a22oi_1", "s5l_a221oi_1",
            "s5l_and2_1", "s5l_and2_2", "s5l_and3_1", "s5l_and3_2", "s5l_and4_1",
            "s5l_buf_1", "s5l_buf_2", "s5l_buf_4", "s5l_inv_1", "s5l_inv_2", "s5l_inv_4",
            "s5l_mux2_1", "s5l_mux2_2",
            "s5l_nand2_1", "s5l_nand2_2", "s5l_nand2b_1", "s5l_nand3_1", "s5l_nand3b_1", "s5l_nand4_1",
            "s5l_nor2_1", "s5l_nor2_2", "s5l_nor2b_1", "s5l_nor3_1", "s5l_nor3_2", "s5l_nor4_1",
            "s5l_o21ai_1", "s5l_or2_1", "s5l_or2_2", "s5l_or3_1", "s5l_or3_2", "s5l_or4_1",
            "s5l_xnor2_1", "s5l_xor2_1",
        ])

    def test_selection_is_in_catalog_order_and_leaves_exactly_the_refused(self):
        self.assertEqual(SELECTED, [c["name"] for c in CATALOG["cells"] if c["name"] in set(SELECTED)])
        self.assertEqual(set(BY_NAME) - set(SELECTED), set(REFUSED))

    def test_config_is_the_selection_resolved_plus_process_layout_and_sizing(self):
        config = gl.build_config()
        self.assertEqual(config["cells"], [BY_NAME[n] for n in SELECTED])
        for key in ("schema_version", "library", "scope", "process", "layout"):
            self.assertEqual(config[key], CONFIG[key], key)
        # The output-stage override follows the selection, as the engine's
        # `sizing.output_stage`; nothing else is added or dropped.
        self.assertEqual(set(config), set(CONFIG) | {"sizing"})
        self.assertEqual(config["sizing"], {"output_stage": CONFIG["process"]["output_stage_sizing"]})

    def test_a_per_cell_selection_takes_only_its_own_sizing(self):
        """The per-cell census runs the adapter on one selected cell at a time."""
        stage = CONFIG["process"]["output_stage_sizing"]["cells"]
        for name in SELECTED:
            with self.subTest(cell=name):
                config = gl.build_config([name])
                self.assertEqual(config["cells"], [BY_NAME[name]])
                self.assertEqual(
                    config.get("sizing"),
                    {"output_stage": {"cells": {name: stage[name]}}} if name in stage else None,
                )


# Decision record 0008 (issue #222): the three cells whose output PMOS the
# config's `process.output_stage_sizing` widens, and the ten devices it
# names. The committed SPICE and the committed GDS draw them alike, and the
# pre-tap widths are those at 1120 ng=1 (layout/census.md, 2026-12-29).
SIZED = {
    "s5l_nand3_1": {"XMP0", "XMP1", "XMP2"},
    "s5l_nand3b_1": {"XMP1", "XMP2", "XMP3"},
    "s5l_nand4_1": {"XMP0", "XMP1", "XMP2", "XMP3"},
}
SIZED_PMOS = (1680, 2)
PRE_TAP_WIDTH_NM = {"s5l_nand3_1": 4620, "s5l_nand3b_1": 6300, "s5l_nand4_1": 11340}
# The NAND3B input inverter sits on its own gate and keeps the unit sizing.
UNIT_PMOS = (1120, 1)
# Widths alone do not place (sg13g2-stdcells#530): without `keep_fingers` the
# engine folds each sized PMOS to the largest `ng` on its gate net -- the
# stack's -- and that fold needs more than the one channel track the row allows.
WIDTHS_ALONE_FOLD = {"s5l_nand3_1": 3, "s5l_nand3b_1": 3, "s5l_nand4_1": 4}
WIDTHS_ALONE_REFUSED = {
    "s5l_nand3_1": "nets ['Y', 'n1', 'n2'] need 3 channel tracks, config allows 1",
    "s5l_nand3b_1": "nets ['Y', 'n1', 'n2', 'A_N_b'] need 4 channel tracks, config allows 1",
    "s5l_nand4_1": "nets ['Y', 'n1', 'n2', 'n3'] need 4 channel tracks, config allows 1",
}
DEVICE_LINE = re.compile(
    r"^(?P<tag>\S+) (?P<drain>\S+) (?P<gate>\S+) (?P<source>\S+) (?P<bulk>\S+) (?P<model>\S+) "
    r"w=(?P<w>\d+)n l=(?P<l>\d+)n ng=(?P<ng>\d+) m=(?P<m>\d+)$"
)


def committed_devices(name):
    """The committed SPICE's devices in file order: (tag, drain, gate, source, w_nm, ng)."""
    lines = (REPO / "design" / "netlists" / f"{name}.spice").read_text().splitlines()
    found = [m.groupdict() for m in map(DEVICE_LINE.match, lines) if m]
    return [(d["tag"], d["drain"], d["gate"], d["source"], int(d["w"]), int(d["ng"])) for d in found]


def drawn_devices(config):
    """What the engine draws for the config's one cell, through the config's
    sizing, tagged as the netlist renderer tags devices."""
    proc, lay, cell = config["process"], config["layout"], config["cells"][0]
    gn = gl.engine.gn
    devices = gn.build(cell, proc, gn.contact_floor_nm(lay), gn.output_stage_units(config, cell)).devices
    counters = {"n": 0, "p": 0}
    out = []
    for kind, drain, gate, source, w, ng in devices:
        out.append((f"{proc[kind + 'mos_prefix']}{counters[kind]}", drain, gate, source, w, ng))
        counters[kind] += 1
    return out


class SizingTest(unittest.TestCase):
    """The output-stage override (decision record 0008), device for device."""

    def one_cell(self, name, sizing=None):
        config = gl.build_config([name])
        if sizing is not None:
            config["sizing"] = sizing
        return config

    def widths_alone(self, name):
        return {"output_stage": {"cells": {name: {"unit_p_nm": SIZED_PMOS[0]}}}}

    def test_sized_devices_are_drawn_as_committed(self):
        """All ten output PMOS devices at 1680 nm in two fingers, as the SPICE has them;
        every other device of the three cells too, finger count included."""
        self.assertEqual(sum(map(len, SIZED.values())), 10)
        for name, tags in SIZED.items():
            committed = {d[0]: d[4:] for d in committed_devices(name)}
            drawn = {d[0]: d[4:] for d in drawn_devices(self.one_cell(name))}
            for tag in sorted(tags):
                self.assertEqual(committed[tag], SIZED_PMOS, (name, tag))
                self.assertEqual(drawn[tag], SIZED_PMOS, (name, tag))
            self.assertEqual(
                {tag: size for tag, size in drawn.items() if tag not in tags},
                {tag: size for tag, size in committed.items() if tag not in tags},
                name,
            )
        self.assertEqual({d[0]: d[4:] for d in committed_devices("s5l_nand3b_1")}["XMP0"], UNIT_PMOS)

    def test_two_fingers_are_drawn_per_sized_device(self):
        """1680 nm over two fingers is an 840 nm PMOS strip, and exactly two gate
        columns of each sized device reach it: the stack's remaining columns stop
        below the strip. Only the new tap site increases the width."""
        finger = SIZED_PMOS[0] // SIZED_PMOS[1]
        for name in SIZED:
            with self.subTest(cell=name):
                config = self.one_cell(name)
                cell = config["cells"][0]
                shapes, width, _ = gl.engine.layout_cell(
                    cell, config["process"], config["layout"], gl.engine.gn.output_stage_units(config, cell)
                )
                self.assertEqual(width, PRE_TAP_WIDTH_NM[name] + 420)
                # PMOS active lies above the channel, to the right of the tap column.
                strips = [b[1:] for b in shapes.boxes if b[0] == "activ" and b[1] >= 420 and b[2] > 1680]
                top = max(y1 for _, _, _, y1 in strips)
                self.assertEqual(sorted(top - y0 for _, y0, _, _ in strips), sorted([finger] + ([UNIT_PMOS[0]] if name == "s5l_nand3b_1" else [])))
                # Gate columns that reach the output strip: one per drawn PMOS finger.
                poly = config["layout"]["rules"]["poly_width_nm"]
                crossing = [b for b in shapes.boxes if b[0] == "gatpoly" and b[3] - b[1] == poly and b[2] <= top - finger and b[4] >= top]
                self.assertEqual(len(crossing), sum(d[5] for d in drawn_devices(config) if d[0].startswith("XMP")))

    def test_widths_alone_do_not_place(self):
        """The `keep_fingers` key is load-bearing: with it dropped, each sized PMOS
        takes the stack's finger count and the cell fails on the channel track
        count, with the diagnostic sg13g2-stdcells#530 records."""
        for name, reason in WIDTHS_ALONE_REFUSED.items():
            with self.subTest(cell=name), self.assertRaises(gl.engine.PlaceError) as raised:
                gl.engine.generate(self.one_cell(name, self.widths_alone(name)))
            self.assertEqual(str(raised.exception), f"cell {name!r}: {reason}")
            fold = {d[5] for d in drawn_devices(self.one_cell(name, self.widths_alone(name))) if d[0] in SIZED[name]}
            self.assertEqual(fold, {WIDTHS_ALONE_FOLD[name]})


class CensusTest(unittest.TestCase):
    """layout/census.md, held to what the pinned engines produce."""

    def test_every_cell_not_selected_is_refused_with_the_recorded_reason(self):
        """The selection is every catalog cell that places: each of the others
        raises, with the diagnostic the census records verbatim."""
        for name, reason in REFUSED.items():
            with self.subTest(cell=name), self.assertRaises(gl.engine.PlaceError) as raised:
                gl.engine.generate(gl.build_config([name]))
            self.assertEqual(str(raised.exception), f"cell {name!r}: {reason}")

    def test_every_cell_is_the_committed_spice_in_width_and_order(self):
        """Same devices, same order, same terminal nets, same total widths, in
        every selected cell: the output-stage override reaches the GDS."""
        for name in SELECTED:
            committed, drawn = committed_devices(name), drawn_devices(gl.build_config([name]))
            self.assertTrue(committed, name)
            self.assertEqual(len(committed), len(drawn), name)
            for c, d in zip(committed, drawn):
                self.assertEqual(c[:5], d[:5], (name, c, d))

    def test_finger_counts_differ_from_the_committed_spice_exactly_where_recorded(self):
        """`ng` is the one value the layout pin may draw differently, and it does
        so in the nineteen cells the census names -- nowhere else."""
        differ = set()
        for name in SELECTED:
            committed, drawn = committed_devices(name), drawn_devices(gl.build_config([name]))
            if any(c[5] != d[5] for c, d in zip(committed, drawn)):
                differ.add(name)
        self.assertEqual(differ, DRAWN_FINGERS_DIFFER)
        self.assertFalse(differ & set(SIZED))

    def test_every_differing_device_takes_the_largest_count_on_its_gate(self):
        """The mechanism the census records: a device is drawn with more
        fingers than the committed SPICE only by taking the largest committed
        `ng` of the devices sharing its gate."""
        for name in sorted(DRAWN_FINGERS_DIFFER):
            committed, drawn = committed_devices(name), drawn_devices(gl.build_config([name]))
            largest = {}
            for _tag, _drain, gate, _source, _w, ng in committed:
                largest[gate] = max(largest.get(gate, 1), ng)
            changed = [(c, d) for c, d in zip(committed, drawn) if c[5] != d[5]]
            self.assertTrue(changed, name)
            for c, d in changed:
                self.assertGreater(d[5], c[5], (name, c))
                self.assertEqual(d[5], largest[c[2]], (name, c))

    def test_the_recorded_example(self):
        """s5l_nand2_1: the PMOS is ng=1 in the committed SPICE and drawn ng=2."""

        def by_tag(devices):
            return {tag: ng for tag, _drain, _gate, _source, _w, ng in devices}

        self.assertEqual(by_tag(committed_devices("s5l_nand2_1")), {"XMN0": 2, "XMN1": 2, "XMP0": 1, "XMP1": 1})
        self.assertEqual(by_tag(drawn_devices(gl.build_config(["s5l_nand2_1"]))), {"XMN0": 2, "XMN1": 2, "XMP0": 2, "XMP1": 2})


class GeneratorTest(unittest.TestCase):
    def test_committed_gds_are_exactly_the_selection(self):
        self.assertEqual(sorted(p.name for p in GDS.glob("*.gds")), sorted(f"{n}.gds" for n in SELECTED))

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


class RedrawCensusTableTest(unittest.TestCase):
    def test_gate_column_counts_match_the_devices(self):
        """One column per finger of the widest fold on each gate net; NMOS and
        PMOS share it."""
        census = (LAYOUT / "census.md").read_text()
        for name in SIZED:
            with self.subTest(cell=name):
                columns = {}
                for _, _, gate, _, _, ng in committed_devices(name):
                    columns[gate] = max(columns.get(gate, 0), ng)
                row = next(line for line in census.splitlines()
                           if line.startswith(f"| `{name}` |") and "nm |" in line)
                self.assertEqual(int(row.split("|")[4]), sum(columns.values()))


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
        """The mux4 still exceeds the channel track count at the layout pin."""
        config = dict(CONFIG, cells=list(SELECTED))
        config["cells"][3] = "s5l_mux4_1"
        r = self.check(self.tree(config=config))
        self.assertEqual(r.returncode, 3, r.stderr)
        self.assertIn(f"gen_layouts: cannot place: cell 's5l_mux4_1': {REFUSED['s5l_mux4_1']}", r.stderr)
        self.assertEqual(r.stdout, "")

    def test_unknown_sizing_selectors_fail_before_selection(self):
        for form, selector in (("cells", "s5l_nand3_typo"), ("families", "missing_family")):
            with self.subTest(form=form):
                config = json.loads(json.dumps(CONFIG))
                stage = config["process"]["output_stage_sizing"]
                stage.setdefault(form, {})[selector] = {"unit_p_nm": 1680}
                r = self.check(self.tree(config=config))
                self.assertEqual(r.returncode, 2, r.stderr)
                self.assertIn(f"sizing.output_stage.{form}[{selector!r}]", r.stderr)
                self.assertEqual(r.stdout, "")

    def test_a_top_level_sizing_is_refused_whatever_the_selection(self):
        """A second sizing source would reach the engine only when no process
        rule applied, so one input drew two different inverters."""
        sizing = {"output_stage": {"cells": {"s5l_inv_1": {"unit_p_nm": 1680, "keep_fingers": True}}}}
        for selected in (SELECTED, ["s5l_inv_1"], ["s5l_inv_1", "s5l_nand3_1"]):
            with self.subTest(selected=len(selected)):
                r = self.check(self.tree(config=dict(CONFIG, cells=selected, sizing=sizing)))
                self.assertEqual(r.returncode, 2, r.stderr)
                self.assertIn("top-level 'sizing' is not an input", r.stderr)
                self.assertEqual(r.stdout, "")

    def test_a_missing_or_non_object_process_is_an_invalid_config(self):
        missing = {key: value for key, value in CONFIG.items() if key != "process"}
        for label, config in (("missing", missing), ("null", dict(CONFIG, process=None)),
                              ("number", dict(CONFIG, process=5))):
            with self.subTest(process=label):
                r = self.check(self.tree(config=config))
                self.assertEqual(r.returncode, 2, r.stderr)
                self.assertIn("config needs a 'process' object", r.stderr)
                self.assertNotIn("Traceback", r.stderr)
                self.assertEqual(r.stdout, "")

    def test_family_sizing_with_valid_rules_outside_the_selection(self):
        selected = ["s5l_inv_1", "s5l_nand3_1"]
        config = dict(CONFIG, cells=selected, process=dict(CONFIG["process"]))
        config["process"]["output_stage_sizing"] = {
            "families": {
                "nand3": {"unit_p_nm": 1680, "keep_fingers": True},
                "nor3": {"unit_p_nm": 1680},
            },
            "cells": {"s5l_mux4_1": {"unit_p_nm": 1680}},
        }
        root = self.tree(config=config)
        out = root / "layout/gds"
        proc = subprocess.run(
            [sys.executable, "-I", str(root / "layout/gen_layouts.py"), "--out", str(out)],
            capture_output=True, text=True, cwd=root, timeout=300,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual({path.stem for path in out.glob("*.gds")}, set(selected))
        for name in selected:
            self.assertEqual((out / f"{name}.gds").read_bytes(), (GDS / f"{name}.gds").read_bytes())

    def test_a_one_cell_shadow_tree_places_sized_and_unsized_alike(self):
        """The per-cell census path (layout/census.md, "Reproduce"): a shadow tree
        selecting one cell, with the config's sizing block naming three other
        cells, places that cell; a sized one places with its override."""
        for name in ("s5l_inv_1", "s5l_mux2_1", *SIZED):
            with self.subTest(cell=name):
                out = pathlib.Path(tempfile.mkdtemp())
                self.addCleanup(shutil.rmtree, out, ignore_errors=True)
                root = self.tree(config=dict(CONFIG, cells=[name]))
                r = subprocess.run(
                    [sys.executable, "-I", str(root / "layout" / "gen_layouts.py"), "--out", str(out)],
                    capture_output=True, text=True, timeout=300, cwd=str(root),
                )
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertIn("wrote 1 GDS to", r.stdout)
                self.assertEqual((out / f"{name}.gds").read_bytes(), (GDS / f"{name}.gds").read_bytes())


if __name__ == "__main__":
    unittest.main()
