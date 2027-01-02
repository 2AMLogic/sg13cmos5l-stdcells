"""Replace whole cell groups of a characterized Liberty with those of a later,
additive record of the same corner (issue #416). Stdlib only.

Both inputs stay as they are. The result keeps the bytes of every cell group and
of the full library's header, and starts with a comment naming the two sources.
"""

from __future__ import annotations

import re
from pathlib import Path

# Comments are skipped; source offsets are kept so that groups can be spliced.
_LEXER = re.compile(r'''
    /\* .*? \*/ | // [^\r\n]*
    | (?P<word> "(?:\\.|[^"\\])*" | [^\s(){}:;,/"]+ )
    | (?P<symbol> [(){}:;,/"] )
''', re.S | re.X)

#: Library statements that carry an operating condition, besides the group of that name.
_CONDITIONS = ("default_operating_conditions", "nom_process", "nom_temperature", "nom_voltage")


def _kind(name: str) -> str:
    if name.endswith("_unit"):
        return "units"
    if name == "operating_conditions" or name in _CONDITIONS:
        return "operating conditions"
    return {"lu_table_template": "timing templates", "power_lut_template": "power templates"}.get(
        name, "library settings")


def parse(text: str, label: str) -> tuple[dict, dict]:
    """The library statements outside its cells, as {kind: [tokens]}, and the (start, end)
    offsets of every cell group. The free-text `comment` attribute is left out."""
    tokens = [t for t in _LEXER.finditer(text) if t.lastgroup]
    words = [t[0] for t in tokens]
    if words[:2] != ["library", "("] or words[3:5] != [")", "{"]:
        raise ValueError(f"{label}: does not start with a library group")
    statements: dict = {"library settings": [("library", words[2])]}
    cells: dict = {}
    start, depth = 5, 1
    for index in range(5, len(words)):
        word = words[index]
        depth += {"{": 1, "}": -1}.get(word, 0)
        if depth == 0:
            if index != start or index != len(words) - 1:
                raise ValueError(f"{label}: unreadable text at the end of the library group")
            return statements, cells
        if depth > 1 or word not in (";", "}"):
            continue
        statement, name = tuple(words[start:index + 1]), words[start]
        if name == "cell":
            if len(statement) < 6 or statement[1] != "(" or statement[3:5] != (")", "{"):
                raise ValueError(f"{label}: unreadable cell group")
            cell = statement[2].strip('"')
            if cell in cells:
                raise ValueError(f"{label}: duplicate cell {cell}")
            cells[cell] = (tokens[start].start(), tokens[index].end())
        elif name != "comment":
            statements.setdefault(_kind(name), []).append(statement)
        start = index + 1
    raise ValueError(f"{label}: unclosed library group")


def merge(full: Path, resized: Path, replaced: list[str], names: tuple[str, str]) -> bytes:
    """`full` with the groups of `replaced` taken from `resized`; `names` are the two
    paths as the configuration gives them, for the leading comment and for errors."""
    text, donor = full.read_bytes().decode(), resized.read_bytes().decode()
    (settings, cells), (donor_settings, donor_cells) = parse(text, names[0]), parse(donor, names[1])
    if set(donor_cells) != set(replaced) or len(set(replaced)) != len(replaced):
        raise ValueError(f"{names[1]}: holds cells {sorted(donor_cells)}, the configuration replaces {sorted(replaced)}")
    if missing := sorted(donor_cells.keys() - cells.keys()):
        raise ValueError(f"{names[0]}: lacks the resized cells {', '.join(missing)}")
    if different := sorted(kind for kind in settings.keys() | donor_settings.keys()
                           if sorted(settings.get(kind, [])) != sorted(donor_settings.get(kind, []))):
        raise ValueError(f"{names[1]}: {', '.join(different)} differ from {names[0]}")
    parts = [f"/* Staged by flow/benchmark/run_benchmark.py.\n"
             f" * {', '.join(sorted(replaced))}: {names[1]}\n"
             f" * Library header and the other {len(cells) - len(replaced)} cells: {names[0]}\n */\n"]
    position = 0
    for cell, (begin, end) in cells.items():
        if cell in donor_cells:
            parts += [text[position:begin], donor[slice(*donor_cells[cell])]]
            position = end
    return "".join([*parts, text[position:]]).encode()
