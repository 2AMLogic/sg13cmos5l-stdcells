"""Physical signal-terminal accounting for the archived OpenROAD block netlists."""

import re
from collections import defaultdict
from pathlib import Path

SUPPLIES = ("VDD", "VSS")
ROW_HEIGHT = 3360


def port_bits(name, msb, lsb):
    if msb is None:
        return [name]
    step = 1 if int(lsb) <= int(msb) else -1
    return [f"{name}[{i}]" for i in range(int(lsb), int(msb) + step, step)]


def logical_terminals(verilog, top):
    """Read the scalar named connections and bus ports of these structural netlists.

    Reject unsupported statements rather than silently dropping a terminal.
    The independent klt LVS reader takes the original Verilog as its reference.
    """
    statements = verilog.strip().split(";")
    if not re.fullmatch(rf"module\s+{top}\s*\([^()]+\)", statements[0].strip()) or statements[-1].strip() != "endmodule":
        raise ValueError(f"expected a single {top} module")
    masters, nets = {}, defaultdict(list)
    for statement in map(str.strip, statements[1:-1]):
        decl = re.fullmatch(r"(input|output|wire)\s+(?:\[(\d+):(\d+)\]\s+)?(\w+)", statement)
        if decl:
            direction, msb, lsb, name = decl.groups()
            if direction != "wire":
                for pin in port_bits(name, msb, lsb):
                    nets[pin].append(f"PIN/{pin}")
            continue
        cell = re.fullmatch(r"(\w+)\s+(\w+)\s*\((.+)\)", statement, re.DOTALL)
        if not cell or cell[2] in masters:
            raise ValueError(f"unsupported or duplicate instance in {top}: {statement}")
        master, instance, connections = cell.groups()
        masters[instance] = master
        seen = set()
        for entry in connections.split(","):
            pair = re.fullmatch(r"\.(\w+)\((\w+(?:\[\d+\])?)\)", entry.strip())
            if not pair or pair[1] in seen:
                raise ValueError(f"invalid named connection on {instance}: {entry}")
            seen.add(pair[1])
            nets[pair[2]].append(f"{instance}/{pair[1]}")
    if not masters or not nets:
        raise ValueError(f"empty {top} reference")
    # The signal-only Verilog omits these declared master pins. Probe their
    # metal as well: an otherwise connected signal could be shorted to a rail.
    for rail in SUPPLIES:
        if rail in nets:
            raise ValueError(f"{top}: expected a signal-only reference")
        nets[rail] = [f"{inst}/{rail}" for inst in masters]
    return masters, {net: sorted(pins) for net, pins in sorted(nets.items())}


def assemble(def_file, top, tech, layer_map, lefs, masters_dirs, destination):
    """Read actual DEF routes and LEF vias, replacing each placed abstract with its GDS.

    `lefs` and `masters_dirs` each name one file or directory, or several: a
    filled DEF names the logic cells and the filler, whose macros and streams
    are kept apart.
    """
    from census_row import write_gds
    from klayout import db
    from klayout_tools.place_and_route_gds_merge import read_routed_def

    lefs = [lefs] if isinstance(lefs, (str, Path)) else list(lefs)
    masters_dirs = [masters_dirs] if isinstance(masters_dirs, (str, Path)) else list(masters_dirs)
    layout, _ = read_routed_def(str(def_file), [str(tech), *map(str, lefs)], str(layer_map), 1000,
                                read_lef_with_def=False)
    block = layout.cell(top)
    for name in sorted({inst.cell.name for inst in block.each_inst()}):
        if name.startswith("VIA_"):
            continue
        source = db.Layout()
        for directory in masters_dirs:
            if (directory / f"{name}.gds").is_file():
                source.read(str(directory / f"{name}.gds"))
                break
        else:
            raise ValueError(f"{name}: no stream under {list(map(str, masters_dirs))}")
        if source.dbu != layout.dbu or source.top_cell().name != name:
            raise ValueError(f"{name}: cell stream or database unit differs from DEF")
        master = layout.cell(name)
        master.clear()
        master.copy_tree(source.top_cell())
    # The LEF reader can create unused macros. Stream only the placed hierarchy.
    output = db.Layout()
    output.dbu = layout.dbu
    output.create_cell(top).copy_tree(block)
    write_gds(output, destination)


ROW_TOP = "flipped_rows"


def stack_rows(master_gds, offset, destination):
    """Stack one cell in three rows, flipping the outer two about the shared rails."""
    from census_row import write_gds
    from klayout import db

    source = db.Layout()
    source.read(str(master_gds))
    layout = db.Layout()
    layout.dbu = source.dbu
    top = layout.create_cell(ROW_TOP)
    master = layout.create_cell(source.top_cell().name)
    master.copy_tree(source.top_cell())
    for mirror, x, y in [(True, offset, 0), (False, 0, 0), (True, offset, 2 * ROW_HEIGHT)]:
        top.insert(db.CellInstArray(master.cell_index(), db.Trans(0, mirror, x, y)))
    write_gds(layout, destination)


# KLayout's deck roles are zero-based. The SG13CMOS5L map puts NAME Metal*/PIN
# text on datatype 25. Metal conductors and via cuts come from the extraction deck.
LABELS = {f"metal{i}": [layer, 25] for i, layer in enumerate((8, 10, 30, 50, 126))}


def probe(gds, top, masters, expected):
    from klayout_tools.decks import get_extraction_deck
    from klayout_tools.place_and_route_pin_connectivity import _Stream

    deck = get_extraction_deck("sg13cmos5l").with_label_layers(
        {role: tuple(layer) for role, layer in LABELS.items()})
    # The pinned klt stream probe builds a flat metal/cut graph. It probes
    # local, labeled conductors after applying the placed instance's transform.
    stream = _Stream(str(gds), top, deck)
    observed = {}
    for net, terms in expected.items():
        pins = {}
        for term in terms:
            inst, pin = term.split("/")
            if inst == "PIN":
                islands = stream.terminal(None, pin)
            elif (ref := stream.instances.get(inst)) is not None and ref.cell.name == masters[inst]:
                islands = stream.terminal(inst, pin)
            else:
                islands = set()
            # Multiple candidate islands cannot establish a unique connection.
            pins[term] = next(iter(islands)) if len(islands) == 1 else None
        observed[net] = pins
    return observed


def connectivity(expected, observed):
    """Grade only geometry-probed identities. Names never join conductor islands."""
    if set(expected) != set(observed):
        raise ValueError("signal net inventory differs from the logical reference")
    missing, opens, owners = [], {}, defaultdict(set)
    total = 0
    missing_rails = []
    for net, terms in expected.items():
        pins = observed[net]
        if set(terms) != set(pins):
            raise ValueError(f"{net}: terminal inventory differs from the logical reference")
        signal = net not in SUPPLIES
        if signal:
            total += len(terms)
        groups = defaultdict(list)
        for term in terms:
            island = pins[term]
            if island is None:
                (missing if signal else missing_rails).append(term)
            elif type(island) is int and island > 0:
                groups[island].append(term)
                owners[island].add(net)
            else:
                raise ValueError(f"{net} {term}: invalid island {island}")
        if signal and len(groups) > 1:
            opens[net] = sorted(groups.values())
    shorts = {str(i): sorted(names) for i, names in owners.items() if len(names) > 1}
    status = "failed" if opens or shorts else "connected"
    if missing or missing_rails:
        status = "incomplete"
    return {"status": status, "nets": len(set(expected).difference(SUPPLIES)),
            "expected_terminals": total, "checked_terminals": total - len(missing),
            "uncovered_terminals": missing, "uncovered_rail_pins": missing_rails, "opens": opens, "shorts": shorts}
