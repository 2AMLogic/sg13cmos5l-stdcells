"""Fill the empty sites of a routed DEF (decision record 0015).

Standard library only. `fill_def` reads OpenROAD's routed DEF, finds every
site of every row that no component holds, and inserts filler components
there, the widest filler that fits first. A row that holds no logic cell
stays empty: the filler has no body tie, so a well made of fillers alone
would have none. The result is a byte-deterministic copy of the DEF with the
fillers appended to `COMPONENTS`, plus the counts the record reports.
"""

import re
from decimal import Decimal

ROW = re.compile(r"^ROW (\S+) (\S+) (-?\d+) (-?\d+) (\S+) DO (\d+) BY (\d+) STEP (-?\d+) (-?\d+) ;$", re.M)
COMPONENT = re.compile(r"-\s+(\S+)\s+(\S+)\s+\+\s+(?:PLACED|FIXED)\s+\(\s+(-?\d+)\s+(-?\d+)\s+\)\s+(\S+)")
NUMBER = r"(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?"


def lef_sizes(*lefs):
    """MACRO name -> (width, height) in database units at 1000 per micron, over the given LEF files."""
    sizes = {}
    for lef in lefs:
        name = None
        for line in lef.read_text().splitlines():
            words = line.partition("#")[0].strip().split()
            if words[:1] == ["MACRO"] and len(words) == 2:
                name = words[1]
            elif name and words[:1] == ["SIZE"]:
                size = re.fullmatch(rf"SIZE\s+(\+?{NUMBER})\s+BY\s+(\+?{NUMBER})\s*;", " ".join(words))
                if not size or name in sizes:
                    raise ValueError(f"{lef}: invalid or duplicate SIZE for {name}")
                sizes[name] = tuple(int(Decimal(value) * 1000) for value in size.groups())
                name = None
    return sizes


def sites(width, step):
    """A width in database units as whole sites; anything else is an error."""
    count, rest = divmod(Decimal(width), Decimal(step))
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
    at_y = {row["y"]: name for name, row in rows.items()}
    held = {name: [0] * row["count"] for name, row in rows.items()}
    logic = {name: 0 for name in rows}
    for _, master, x, y, _ in components:
        x, y = int(x), int(y)
        if master not in widths or y not in at_y or (x - rows[at_y[y]]["x"]) % step:
            raise ValueError(f"{master} at ({x}, {y}) is off the site grid, off a row or outside the LEF")
        first = (x - rows[at_y[y]]["x"]) // step
        slots = held[at_y[y]]
        if first < 0 or first + sites(widths[master], step) > len(slots):
            raise ValueError(f"{master} at ({x}, {y}) leaves its row")
        if any(slots[first:first + sites(widths[master], step)]):
            raise ValueError(f"{master} at ({x}, {y}) overlaps another component")
        for i in range(first, first + sites(widths[master], step)):
            slots[i] = 1
        logic[at_y[y]] += 1
    sizes = {name: sites(widths[name], step) for name in fillers}
    if list(sizes.values()) != sorted(sizes.values(), reverse=True) or len(set(sizes.values())) != len(sizes):
        raise ValueError("fillers must be named widest first with distinct widths")
    added, empty, remaining, per_row = [], 0, 0, {}
    for name, row in rows.items():
        slots = held[name]
        free = sum(1 for h in slots if not h)
        empty += free
        per_row[name] = {"sites": row["count"], "logic_sites": row["count"] - free, "fill_sites": 0}
        if not logic[name]:
            remaining += free
            continue
        i = 0
        while i < row["count"]:
            run = 0
            while i + run < row["count"] and not slots[i + run]:
                run += 1
            while run:
                filler = next(f for f in sizes if sizes[f] <= run)
                added.append(f"   - FILLER_{name}_{i} {filler} + PLACED ( {row['x'] + i * step} {row['y']} ) {row['orient']} ;")
                per_row[name]["fill_sites"] += sizes[filler]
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
        "fill_instances_by_type": {f: sum(1 for a in added if f" {f} " in a) for f in sizes},
        "fill_sites": sum(per_row[name]["fill_sites"] for name in rows),
        "remaining_empty_sites": remaining,
        "rows_without_logic": sorted(name for name in rows if not logic[name]),
    }
    return text, counts
