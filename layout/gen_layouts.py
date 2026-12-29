#!/usr/bin/env python3
"""Generate the committed cell layouts with the pinned upstream generator.

Usage: gen_layouts.py [--check] [--out layout/gds]

This file is the SG13CMOS5L layout adapter (issue #299), the layout
counterpart of design/gen_netlists.py (decision record 0006). The layout
config, layout/sg13cmos5l-cells.config.json, carries the process sizing, the
row, layer and rule values -- each with its citation -- and the names of the
cells to draw: the catalog entries that placed in layout/census.md. It
carries no cell definitions. Each name is resolved against the ratified
catalog (design/cells.json) before the assembled config goes to the vendored
upstream generator (layout/vendor/sg13g2-stdcells/layout/gen_layouts.py,
byte-identical to 2AMLogic/sg13g2-stdcells at the `reuse.lock.json` pin),
which does everything else. The engine's own netlist module is vendored
beside it from the same upstream commit
(layout/vendor/sg13g2-stdcells/layout/gen_netlists.py): the engine draws
through it, and it is not the engine that generates design/netlists/ -- that
is the separate design/gen_netlists.py pin, which keeps the characterized
transistor finger counts. The netlists come from the same catalog, so a
cell's drive, inputs and outputs are defined once, and a catalog edit
reaches the GDS freshness check instead of leaving it green on geometry the
catalog no longer defines.

The `process` block goes to the engine as it is, `output_stage_sizing`
included: design/gen_netlists.py hands that block to its engine as
`sizing.output_stage`, and build_config does the same, so the layouts draw
the same device widths as the committed netlists (decision record 0008;
issue #222). The netlist engine validates the sizing rules against the full
catalog. Only the selectors naming a selected cell are handed over,
because the engine refuses a selector for a cell the config does not hold;
so one cell per run (the census) still places every cell. The engine also
imports its maze router (`maze.py`, the opt-in maze-routed plan), vendored
beside it at the same pin and bound the same way as its netlist module.

Default mode (re)writes one `<cell>.gds` per selected cell under --out.
`--check` regenerates in memory and exits 1 on any difference against the
files on disk (changed, missing, or stray `.gds` files). Output is
byte-deterministic, so the check is a byte compare. Exit 2 means the config is
invalid -- a selected entry that is not a cell name, a name selected twice, or
a name the catalog does not define; exit 3 means a cell cannot be placed (the
reason is named, and no partial GDS is written for any cell).
"""
import argparse
import importlib.util
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parent
VENDOR = REPO / "layout" / "vendor" / "sg13g2-stdcells" / "layout" / "gen_layouts.py"
VENDOR_NETLIST = VENDOR.with_name("gen_netlists.py")
VENDOR_MAZE = VENDOR.with_name("maze.py")
CONFIG_NAME = "layout/sg13cmos5l-cells.config.json"
CATALOG_NAME = "design/cells.json"
CONFIG = REPO / CONFIG_NAME
CATALOG = REPO / CATALOG_NAME


def _load_engine():
    """The pinned upstream generator, loaded by path under its own module name.

    Both this adapter and the engine are named `gen_layouts.py`, so a plain
    `import gen_layouts` here could resolve back to this file; the explicit
    spec makes the delegation unambiguous. The engine then imports its own
    netlist generator as `gen_netlists`, a name this repo's
    design/gen_netlists.py adapter has too: the layout-side copy is bound
    under that name for exactly the length of the engine's import, and
    whatever the process had there, and on sys.path, is put back afterwards
    -- so whichever adapter is imported first, each engine keeps its own
    netlist module.

    The engine finds that module by putting its own `../design` on sys.path,
    which in this tree holds the separate design pin. Binding the layout-side
    copy keeps the engine and its netlist module at the same pinned revision.
    That module gets its own name, `sg13g2_stdcells_layout_gen_netlists`.

    The engine then imports its maze router as `maze`, from its own directory
    on sys.path. That name is bound the same way, to the copy vendored beside
    the engine, so a `maze` module already in the process cannot stand in for
    the pinned one; afterwards `maze` and sys.path are put back too.
    """
    net_spec = importlib.util.spec_from_file_location("sg13g2_stdcells_layout_gen_netlists", VENDOR_NETLIST)
    net = importlib.util.module_from_spec(net_spec)
    sys.modules[net_spec.name] = net
    net_spec.loader.exec_module(net)
    maze_spec = importlib.util.spec_from_file_location("sg13g2_stdcells_layout_maze", VENDOR_MAZE)
    maze = importlib.util.module_from_spec(maze_spec)
    sys.modules[maze_spec.name] = maze
    maze_spec.loader.exec_module(maze)
    spec = importlib.util.spec_from_file_location("sg13g2_stdcells_gen_layouts", VENDOR)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    path, had = list(sys.path), sys.modules.get("gen_netlists")
    had_maze = sys.modules.get("maze")
    sys.modules["gen_netlists"] = net
    sys.modules["maze"] = maze
    try:
        spec.loader.exec_module(module)
    finally:
        sys.path[:] = path
        if had is None:
            sys.modules.pop("gen_netlists", None)
        else:
            sys.modules["gen_netlists"] = had
        if had_maze is None:
            sys.modules.pop("maze", None)
        else:
            sys.modules["maze"] = had_maze
    return module


engine = _load_engine()

# The tail of every upstream generator CLI, from the engine's own netlist
# module: write the files, or byte-compare them under --check.
sync_outputs = engine.gn.sync_outputs


def resolve_cells(selected, catalog):
    """The catalog row of every selected cell name, in selection order.

    Plain-list arguments make the rule directly testable. Raises ValueError on
    a selection or catalog that is not a list, an entry that is not a cell name
    (a definition belongs in the catalog, never in the layout config), a name
    selected twice, a name the catalog does not define, or a catalog that
    defines a name twice.
    """
    if not isinstance(selected, list):
        raise ValueError("cells must be a list of cell names")
    if not isinstance(catalog, list):
        raise ValueError(f"{CATALOG_NAME} has no list of cells")
    index = {}
    for cell in catalog:
        if cell["name"] in index:
            raise ValueError(f"{CATALOG_NAME} defines cell {cell['name']!r} twice")
        index[cell["name"]] = cell
    rows, seen = [], set()
    for name in selected:
        if not isinstance(name, str):
            raise ValueError(
                f"cells entry {name!r} is not a cell name; cell definitions live in {CATALOG_NAME}"
            )
        if name in seen:
            raise ValueError(f"cell {name!r} is selected twice")
        seen.add(name)
        if name not in index:
            raise ValueError(f"cell {name!r} is not in {CATALOG_NAME}")
        rows.append(index[name])
    return rows


def selected_sizing(stage, cells):
    """Keep the previously validated rules that apply to this layout selection."""
    selected = {}
    for form, key in (("cells", "name"), ("families", "family")):
        names = {cell[key] for cell in cells}
        rules = {name: rule for name, rule in stage.get(form, {}).items() if name in names}
        if rules:
            selected[form] = rules
    return selected


def build_config(selected=None):
    """The config the pinned engine consumes: selected catalog cells + process + layout.

    `selected` defaults to the config's `cells` list. `process.output_stage_sizing`
    goes to the engine as `sizing.output_stage`, the same hand-off
    design/gen_netlists.py makes, so the layouts and the committed netlists
    draw the same devices. That block is the only sizing source: a top-level
    `sizing` in the layout config is refused whatever the selection."""
    config = json.loads(CONFIG.read_text())
    catalog = json.loads(CATALOG.read_text()).get("cells")
    config["cells"] = resolve_cells(config.get("cells") if selected is None else selected, catalog)
    if "sizing" in config:
        raise ValueError("top-level 'sizing' is not an input; sizing comes from process.output_stage_sizing")
    process = config.get("process")
    # A missing or non-object `process` is left for the engine to refuse.
    if isinstance(process, dict) and "output_stage_sizing" in process:
        stage = process["output_stage_sizing"]
        # The netlist engine owns selector, conflict and width validation. Give
        # it the whole catalog before excluding valid rules for unselected cells.
        engine.gn.validate(dict(config, cells=catalog, sizing={"output_stage": stage}))
        rules = selected_sizing(stage, config["cells"])
        if rules:
            config["sizing"] = {"output_stage": rules}
    return config


def generate():
    """{cell.gds: bytes} exactly as committed under the pinned engine."""
    return engine.generate(build_config())


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--check", action="store_true", help="fail if committed GDS differ from regenerated ones")
    ap.add_argument("--out", default=str(HERE / "gds"))
    a = ap.parse_args(argv)
    try:
        files = generate()
    except (ValueError, OSError) as e:
        print(f"gen_layouts: invalid config {CONFIG_NAME}: {e}", file=sys.stderr)
        return 2
    except engine.PlaceError as e:
        print(f"gen_layouts: cannot place: {e}", file=sys.stderr)
        return 3
    return sync_outputs(
        files, pathlib.Path(a.out), "*.gds", check=a.check, tool="gen_layouts",
        script="layout/gen_layouts.py", plural="GDS", out_of_date="GDS file(s)",
    )


if __name__ == "__main__":
    sys.exit(main())
