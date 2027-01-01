"""Reproduce the PDK maximal-deck census from the repo root. See maximal.md."""

import json
from collections import Counter
from pathlib import Path

import flipped
from census import DECK as CURATED_DECK
from census import GDS, HERE, LAYERS, SCRATCH, db, record, row39, toolchain_pin, write_gds, write_row

PDK = json.loads(Path("sim/pdk.json").read_text())
DECK = Path("pdks/ihp-open-pdk") / PDK["variant"] / "libs.tech/klayout/tech/drc/rule_decks/sg13cmos5l_maximal.drc"
DECK_HASH = "sha256:e793b434ff6a2fc0fd44a3bbad3688ca6019aa89bdb8367632a848d1b6586bf9"
OPTIONS = ["--engine", "klayout", "--deck-file", str(DECK), "--deck-var", "threads=2",
           "--expect-deck-hash", DECK_HASH, "--expect-rule-categories", "271", "--max-violations", "0"]
CACHE = SCRATCH / "maximal"
INVERTER = "s5l_inv_1"


def check(layout, top):
    return record(CACHE / f"{layout.stem}.json", "drc", *OPTIONS,
                  "--keep-deck-artifacts", CACHE / layout.stem, "--top", top, layout)


def break_landing(path):
    """Isolate the middle PMOS drain contact on Y by cutting its Metal1 above and below."""
    layout = db.Layout()
    layout.read(str(GDS / f"{INVERTER}.gds"))
    metal = layout.cell(INVERTER).shapes(layout.layer(*LAYERS["metal1"]))
    region = db.Region(metal)
    for bottom, top in [(2.210, 2.390), (2.550, 2.730)]:
        gap = db.DBox(1.180, bottom, 1.340, top).to_itype(layout.dbu)
        region -= db.Region(gap)
    metal.clear()
    metal.insert(region)
    write_gds(layout, path)


def write_summary(cells, row, stacked, broken, curated):
    baseline = cells[INVERTER]
    provenance = baseline["provenance"]
    totals = Counter()
    for report in cells.values():
        totals.update(report["rule_counts"])
    rules = sorted(totals.keys() | row["rule_counts"].keys() | stacked["rule_counts"].keys() | broken["rule_counts"].keys())

    def table_row(label, count, by_rule):
        columns = [label, str(count)] + [str(by_rule.get(rule, 0)) for rule in rules]
        return "| " + " | ".join(columns) + " |"

    lines = [
        "# Maximal-deck violation counts", "",
        f"PDK commit `{PDK['pinned_commit']}`, deck `{provenance['deck']['content_hash']}`. "
        f"klt {provenance['klt_version']}, KLayout application {provenance['klayout_version']}. "
        f"The deck declared {len(baseline['coverage']['rule_categories'])} rule categories. "
        "Every category omitted from the tables had zero markers on all inputs. "
        "[Tap columns and reproduction](maximal.md#tap-columns)",
        "", "Command from the repository root for each input and top cell below.", "",
        "```bash", 'stem=$(basename "$input" .gds)',
        f'klt drc {" ".join(OPTIONS)} --keep-deck-artifacts "{CACHE}/$stem" --top "$top" "$input" --format json',
        "```", "",
        f"## {len(cells)} standalone cells", "",
        "Each top cell is the filename stem of `layout/gds/<cell>.gds`.", "",
    ]
    header = ["| Input | Total | " + " | ".join(rules) + " |", "|" + "---|" * (2 + len(rules))]
    lines.extend(header)
    for name, report in cells.items():
        lines.append(table_row(name, report["violation_count"], report["rule_counts"]))
    lines.append(table_row("Standalone sum", totals.total(), totals))

    for title, layout, report in [("Abutted row", "row39", row),
                                  ("Three occupied rows", "flipped", stacked),
                                  ("Broken inverter", "broken", broken)]:
        lines.extend(["", f"## {title}", "",
                      f"Input `{CACHE / (layout + '.gds')}`, top `{report['top']}`, "
                      f"`{report['provenance']['input']['content_hash']}`.", "", *header,
                      table_row(layout, report["violation_count"], report["rule_counts"])])
    lines.extend(["", f"The curated `{CURATED_DECK}` deck reports `{curated['status']}` "
                  f"({curated['violation_count']} violations) on the same broken GDS."])
    counts = CACHE / "maximal-counts-tap-column.md"
    counts.write_text("\n".join(lines) + "\n")
    published = HERE / counts.name
    if counts.read_bytes() != published.read_bytes():
        raise SystemExit(f"Maximal-deck counts differ: diff -u {published} {counts}")
    print(f"Reproduced {published}")


def main():
    toolchain_pin.check("via run.sh")
    CACHE.mkdir(parents=True, exist_ok=True)
    first = (HERE / "cells.txt").read_text().splitlines()
    added = (HERE / "added.txt").read_text().splitlines()
    cells = {name: check(GDS / f"{name}.gds", name) for name in sorted(first + added)}

    path = CACHE / "row39.gds"
    top, _ = write_row(row39(first, added), path)
    row = check(path, top)

    path = CACHE / "flipped.gds"
    widths, _ = flipped.library(GDS)
    top = flipped.write_sheet(GDS, widths, range(1, 2), path)
    stacked = check(path, top)

    path = CACHE / "broken.gds"
    break_landing(path)
    broken = check(path, INVERTER)
    for rule in ("M1.c1", "M1.d"):
        if broken["rule_counts"].get(rule, 0) <= cells[INVERTER]["rule_counts"].get(rule, 0):
            raise SystemExit(f"Broken landing did not increase {rule} on {INVERTER}")
    curated = record(CACHE / "broken-curated.json", "drc", "--deck", CURATED_DECK, "--top", INVERTER, path)
    write_summary(cells, row, stacked, broken, curated)


if __name__ == "__main__":
    main()
