"""Fill the empty sites of a routed DEF (decision record 0015).

Standard library only. `fill_def` reads OpenROAD's routed DEF, finds every
site of every row that no component holds, and inserts filler components
there, the widest filler that fits first. A row that holds no logic cell
stays empty: the filler has no body tie, so a well made of fillers alone
would have none. The result is a byte-deterministic copy of the DEF with the
fillers appended to `COMPONENTS`, plus the counts the record reports.
"""

import re
from fractions import Fraction

ROW = re.compile(r"^ROW (\S+) (\S+) (-?\d+) (-?\d+) (\S+) DO (\d+) BY (\d+) STEP (-?\d+) (-?\d+) ;$", re.M)
COMPONENT = re.compile(r"-\s+(\S+)\s+(\S+)\s+\+\s+(?:PLACED|FIXED)\s+\(\s+(-?\d+)\s+(-?\d+)\s+\)\s+(\S+)")
NUMBER = r"(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?"
SIZE = re.compile(rf"SIZE\s+(\+?{NUMBER})\s+BY\s+(\+?{NUMBER})\s*;")


def macro_size(lef, name, statement):
    """Convert both dimensions exactly, without rounding a sub-DBU measurement."""
    match = SIZE.fullmatch(statement)
    if not match:
        raise ValueError(f"{lef}: invalid SIZE for {name}")
    dimensions = [Fraction(value) * 1000 for value in match.groups()]
    if any(d <= 0 or d.denominator != 1 for d in dimensions):
        raise ValueError(f"{lef}: SIZE for {name} must be in positive whole database units")
    return tuple(map(int, dimensions))


def lef_sizes(*lefs, fillers=()):
    """Read macro dimensions at 1000 DBU/µm and check any requested physical spacers."""
    sizes = {}
    for lef in lefs:
        name = None
        properties = False
        for line in lef.read_text().splitlines():
            statement = line.partition("#")[0].strip()
            words = statement.split()
            # The PDK declares a MACRO property before the actual macro definitions.
            if words == ["PROPERTYDEFINITIONS"]:
                properties = True
            elif words == ["END", "PROPERTYDEFINITIONS"]:
                properties = False
            elif properties or not words:
                continue
            elif words[0] == "MACRO":
                if name or len(words) != 2 or words[1] in sizes:
                    raise ValueError(f"{lef}: invalid or duplicate MACRO {words}")
                name, size = words[1], None
                classes, pins, pin = [], {}, None
            elif not name:
                continue
            elif words[0] == "SIZE":
                if size is not None:
                    raise ValueError(f"{lef}: duplicate SIZE for {name}")
                size = macro_size(lef, name, statement)
            elif words == ["END", name]:
                if size is None:
                    raise ValueError(f"{lef}: missing SIZE for {name}")
                if name in fillers and (classes != ["CORE SPACER"] or pins != {"VDD": "POWER", "VSS": "GROUND"}):
                    raise ValueError(f"{lef}: {name} must be a CORE SPACER with only VDD and VSS supply pins")
                sizes[name] = size
                name = None
            elif name in fillers:
                if words[0] == "CLASS":
                    classes.append(" ".join(words[1:]).removesuffix(";").strip())
                elif words[0] == "PIN":
                    if len(words) != 2 or words[1] in pins:
                        raise ValueError(f"{lef}: invalid or duplicate PIN for {name}")
                    pin = words[1]
                    pins[pin] = None
                elif words[0] == "USE":
                    if pin is None or pins[pin] is not None:
                        raise ValueError(f"{lef}: invalid or duplicate pin USE for {name}")
                    pins[pin] = " ".join(words[1:]).removesuffix(";").strip()
                elif words == ["END", pin]:
                    pin = None
        if name:
            raise ValueError(f"{lef}: unterminated MACRO {name}")
    missing = set(fillers) - sizes.keys()
    if missing:
        raise ValueError(f"fillers outside the LEF: {sorted(missing)}")
    return sizes


def sites(width, step):
    """A width in database units as whole sites; anything else is an error."""
    if width <= 0 or step <= 0:
        raise ValueError("cell width and site step must be positive")
    count, rest = divmod(width, step)
    if rest:
        raise ValueError(f"width {width} is not a multiple of the {step} site")
    return int(count)


def parse(definition):
    """Rows, the COMPONENTS header and every placed component."""
    rows = {}
    for line in ROW.finditer(definition):
        name, site, x, y, orient, count, _, step, _ = line.groups()
        if name in rows:
            raise ValueError(f"duplicate row {name}")
        rows[name] = {"site": site, "x": int(x), "y": int(y), "orient": orient,
                      "count": int(count), "step": int(step)}
    start = definition.index("\nCOMPONENTS ")
    header = re.match(r"COMPONENTS (\d+) ;", definition[start + 1:])
    end = definition.index("\nEND COMPONENTS", start)
    body = definition[start:end]
    components = [m.groups() for m in COMPONENT.finditer(body)]
    if len(components) != int(header[1]) or len(re.findall(r"^\s*- ", body, re.M)) != len(components):
        raise ValueError("COMPONENTS header disagrees with its statements, or a component is not placed")
    return rows, start, header.end(), end, components


def fill_def(definition, widths, fillers):
    """Return (filled DEF text, counts).

    `widths` maps every master in the DEF, fillers included, to its SIZE
    width in database units; `fillers` names the filler masters widest
    first. Counts cover the sites of every row (`sites`), the sites no
    component holds before filling (`empty_sites`), the sites the fillers
    hold (`fill_sites`) and the empty sites left in rows without a logic
    cell (`remaining_empty_sites`).
    """
    rows, start, header_end, end, components = parse(definition)
    step = {row["step"] for row in rows.values()}
    if len(step) != 1:
        raise ValueError("rows disagree on the site")
    step = step.pop()
    if step <= 0:
        raise ValueError("site step must be positive")
    sizes = {name: sites(widths[name], step) for name in fillers}
    if list(sizes.values()) != sorted(set(sizes.values()), reverse=True) or len(sizes) != len(fillers):
        raise ValueError("fillers must be named widest first with distinct widths")
    at_y = {row["y"]: name for name, row in rows.items()}
    held = {name: [0] * row["count"] for name, row in rows.items()}
    for _, master, x, y, _ in components:
        x, y = int(x), int(y)
        if master not in widths or y not in at_y or (x - rows[at_y[y]]["x"]) % step:
            raise ValueError(f"{master} at ({x}, {y}) is off the site grid, off a row or outside the LEF")
        first = (x - rows[at_y[y]]["x"]) // step
        slots = held[at_y[y]]
        last = first + sites(widths[master], step)
        if first < 0 or last > len(slots):
            raise ValueError(f"{master} at ({x}, {y}) leaves its row")
        if any(slots[first:last]):
            raise ValueError(f"{master} at ({x}, {y}) overlaps another component")
        for i in range(first, last):
            slots[i] = 1
    added, empty_rows = [], []
    empty = remaining = 0
    instances = dict.fromkeys(sizes, 0)
    for name, row in rows.items():
        slots = held[name]
        free = slots.count(0)
        empty += free
        if free == row["count"]:
            empty_rows.append(name)
            remaining += free
            continue
        i = 0
        while i < row["count"]:
            run = 0
            while i + run < row["count"] and not slots[i + run]:
                run += 1
            while run:
                filler = next((f for f in sizes if sizes[f] <= run), None)
                if filler is None:
                    raise ValueError(f"{name}: no filler fits the remaining {run} sites")
                added.append(f"   - FILLER_{name}_{i} {filler} + PLACED ( {row['x'] + i * step} {row['y']} ) {row['orient']} ;")
                instances[filler] += 1
                i, run = i + sizes[filler], run - sizes[filler]
            i += 1
    text = (definition[:start + 1] + f"COMPONENTS {len(components) + len(added)} ;"
            + definition[start + 1 + header_end:end].rstrip("\n") + "\n" + "".join(line + "\n" for line in added)
            + definition[end:])
    counts = {
        "rows": len(rows),
        "site_width_um": round(step / 1000, 3),
        "sites": sum(row["count"] for row in rows.values()),
        "logic_instances": len(components),
        "empty_sites": empty,
        "fill_instances_by_type": instances,
        "fill_sites": empty - remaining,
        "remaining_empty_sites": remaining,
        "rows_without_logic": sorted(empty_rows),
    }
    return text, counts
