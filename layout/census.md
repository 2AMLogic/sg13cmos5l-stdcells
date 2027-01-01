# SG13CMOS5L layout placement census

One dated section per run at one upstream pin, newest first. A section is a
record and is not rewritten: each offers all 40 catalog cells to the upstream
generator on the 3360 nm row (420 nm pitch, one Metal1 channel track) and
reports what placed, why the rest did not, and how the committed streams
relate to the generator. T1 item 2 remains `unmet` in every section. The
40-cell scope stays, and nothing here is an item-2 evidence entry. The
[2026-12-25 DRC and LVS census](drc-lvs/README.md) follows up on the 35
placed cells and the question about finger counts below. Where a dated
section compares the layouts with "the committed SPICE" or names a netlist
pin, it means the netlists of that date.

## 2027-01-01 · one site for both body ties

The [layout config](sg13cmos5l-cells.config.json) now uses the tap column
at the existing `855f7a27` pin (#399). The generator still places 39 of 40
cells on the 3360 nm row with 420 nm pitch. MUX4 still requests 15 Metal1
tracks. The generator, device sizing, finger counts and SPICE are unchanged.
All 139 signal pins in the [new LEF](lef/sg13cmos5l-stdcells.lef) cover a
grid point. KLayout 0.30.14 read back all 39 macros with the pinned technology LEF.

Previously the inverter's well tie crossed VDD at y = 3360 nm. Its reflection
reached y = 3140 nm, only 110 nm from PMOS Activ at 3030 nm. The curated
minimum is 210 nm. A 420 nm column moves both ties beside their device
strips and preserves every signal's grid phase. The inverter now leaves
660 nm between facing PMOS strips and 700 nm between facing NMOS strips.
The wells reach the side edges and end at VDD, so the flipped well joins
along the rail. The column is one site, the smallest positive whole-site
increase. The well overhang is outside the placement width.

The tie Activ spans x = 105–405 nm. Two reflected ties therefore meet the
210 nm spacing limit. The first device implant starts at x = 510 nm
(840 − 150 − 180). The chosen 105 nm tap enclosure uses that gap without
overlapping the opposite implant. It gives small taps more implant area
than the 40 nm trial. The generator lets the layout choose this enclosure.
See the [maximal-deck results](drc-lvs/maximal.md#tap-columns).

| Cell | `eb9ff9d` width (nm) | New cell width (nm) |
|---|---:|---:|
| `s5l_a21o_1` | 7560 | 7980 |
| `s5l_a21o_2` | 7980 | 8400 |
| `s5l_a21oi_1` | 5880 | 6300 |
| `s5l_a21oi_2` | 8400 | 8820 |
| `s5l_a221oi_1` | 9660 | 10080 |
| `s5l_a22oi_1` | 7980 | 8400 |
| `s5l_and2_1` | 5460 | 5880 |
| `s5l_and2_2` | 5880 | 6300 |
| `s5l_and3_1` | 6300 | 6720 |
| `s5l_and3_2` | 6720 | 7140 |
| `s5l_and4_1` | 13020 | 13440 |
| `s5l_buf_1` | 1680 | 2100 |
| `s5l_buf_2` | 3360 | 3780 |
| `s5l_buf_4` | 4620 | 5040 |
| `s5l_inv_1` | 1260 | 1680 |
| `s5l_inv_2` | 1680 | 2100 |
| `s5l_inv_4` | 2520 | 2940 |
| `s5l_mux2_1` | 11760 | 12180 |
| `s5l_mux2_2` | 12180 | 12600 |
| `s5l_nand2_1` | 3780 | 4200 |
| `s5l_nand2_2` | 5460 | 5880 |
| `s5l_nand2b_1` | 5460 | 5880 |
| `s5l_nand3_1` | 4620 | 5040 |
| `s5l_nand3b_1` | 6300 | 6720 |
| `s5l_nand4_1` | 11340 | 11760 |
| `s5l_nor2_1` | 3780 | 4200 |
| `s5l_nor2_2` | 5460 | 5880 |
| `s5l_nor2b_1` | 5460 | 5880 |
| `s5l_nor3_1` | 4620 | 5040 |
| `s5l_nor3_2` | 10920 | 11340 |
| `s5l_nor4_1` | 11340 | 11760 |
| `s5l_o21ai_1` | 5880 | 6300 |
| `s5l_or2_1` | 5460 | 5880 |
| `s5l_or2_2` | 5880 | 6300 |
| `s5l_or3_1` | 6300 | 6720 |
| `s5l_or3_2` | 6720 | 7140 |
| `s5l_or4_1` | 13020 | 13440 |
| `s5l_xnor2_1` | 12180 | 12600 |
| `s5l_xor2_1` | 13860 | 14280 |
| **Sum** | **271740** | **288120** |

The [archived LEF](../flow/routed/records/20261231-8d1ba95/inputs/layout/lef/sg13cmos5l-stdcells.lef)
and new LEF differ by 420 nm on every macro, or 6.03% in total. Each
instance gains 1.4112 µm². Holding the [December 31 instance counts](../flow/routed/records/20261231-8d1ba95/routed.json)
fixed gives +8.40% on add16 (104), +6.83% on mult8x8 (360) and +7.40% on
ctrl (45). These estimates exclude any changes in mapping and routing.

The [occupied-row census](drc-lvs/README.md#occupied-flipped-rows) checks
both supply seams. The [ERC controls](erc/README.md#tap-columns) isolate
substrate clipping. **The routed blocks are still not DRC clean.**
[Issue #401](https://github.com/2AMLogic/sg13cmos5l-stdcells/issues/401)
covers empty sites, the filler decision and the reruns. Items 2–4 remain open.

Reproduce the streams, MUX4 refusal and pin checks from the repository root.

```bash
python3 -I layout/gen_layouts.py --out layout/gds --check
python3 -I layout/tests/test_gen_layouts.py
uv run --no-project --with klayout==0.30.14 python -I layout/gen_lef.py --check
```

## 2026-12-29 · upstream `855f7a27` draws the three resized NAND cells

The layout pin in `reuse.lock.json` moved from `304a877` to
`855f7a27d6c939c493e2d318b54e0f9c34732909`, the merge of
[sg13g2-stdcells#533](https://github.com/2AMLogic/sg13g2-stdcells/pull/533)
(issue #530), so that `s5l_nand3_1`, `s5l_nand3b_1` and `s5l_nand4_1` draw
the output PMOS of [decision record
0008](../spec/decision-records/0008-item-5-margin-gap.md) that the committed
SPICE has carried since #219 (issue #222). The engine now imports a maze
router, `layout/maze.py`, vendored beside it at the same pin; the
layout-side netlist module at `855f7a27` is byte-identical to the design
pin's `b53b797f` copy, since `design/gen_netlists.py` did not change between
the two. `layout/gen_layouts.py` hands `process.output_stage_sizing` to the
engine as `sizing.output_stage`, as `design/gen_netlists.py` does, and the
config sets `keep_fingers` on each of the three overrides.

**Placement: 39 of 40, as before.** Both the upstream generator at
`855f7a27` and the vendored pair through `layout/gen_layouts.py` place the
same 39 cells and refuse `s5l_mux4_1` with the diagnostic of the section
below. Every placed stream is byte-identical between the two runs and to
the committed file. The 36 cells the override does not name are byte-identical
to their streams at `f9394c7`; only the three redrawn cells changed:

| Cell | GDS sha256 at `f9394c7` → now | Rail | Gate columns | PMOS output strip |
|---|---|---:|---:|---|
| `s5l_nand3_1` | `c238688e…` → `8a2fc642…` | 4620 nm | 9 | 1120 → 840 nm, 3 → 6 fingers |
| `s5l_nand3b_1` | `a89c9d48…` → `6c239a77…` | 6300 nm | 10 | 1120 → 840 nm, 3 → 6 fingers; the input inverter stays 1120 nm, 1 finger |
| `s5l_nand4_1` | `424bfa3d…` → `67db2f52…` | 11340 nm | 16 | 1120 → 840 nm, 4 → 8 fingers |

### Finger counts at `855f7a27`

The engine draws `gn.build(cell, process, contact_floor_nm(layout),
output_stage_units(config, cell))`. Across all 39 placed cells the device
list agrees with the committed SPICE on kind, drain, gate, source and total
width, and `ng` is the one value that may differ. It differs in the same
[19 cells as at `304a877`](#finger-counts-at-304a877) (the fifteen tabulated
on 2026-12-22 and the four additional ones), nowhere else. The three NAND
cells draw every device with the committed finger count: the ten sized PMOS
at `w=1680n ng=2`, two 840 nm fingers each, and every other device as
before. A gate column is one x position where poly crosses active, counted
once when both the NMOS and the PMOS strips cross it there. Each sized
device takes two gate columns of its gate net's block, and the block's
remaining NMOS-only columns (one on the NAND3 cells, two on the NAND4) stop
below the PMOS strip, so the cells keep their width and their gate columns.

### Widths alone do not place

Without `keep_fingers` the engine folds each sized PMOS to the largest
`ng` on its gate net, the NMOS stack's: three 560 nm fingers on the NAND3
cells and four 420 nm fingers on the NAND4. That fold needs more channel
tracks than the row allows, and each cell exits `3`:

```text
gen_layouts: cannot place: cell 's5l_nand3_1': nets ['Y', 'n1', 'n2'] need 3 channel tracks, config allows 1
gen_layouts: cannot place: cell 's5l_nand3b_1': nets ['Y', 'n1', 'n2', 'A_N_b'] need 4 channel tracks, config allows 1
gen_layouts: cannot place: cell 's5l_nand4_1': nets ['Y', 'n1', 'n2', 'n3'] need 4 channel tracks, config allows 1
```

With the key, each device keeps the fold of its own width and the three
cells place in the row they had. In the netlists the key changes nothing:
`design/gen_netlists.py --check` reports 40 netlists fresh.

### What the redrawn streams verify as

The [2026-12-29 DRC and LVS section](drc-lvs/README.md#2026-12-29--three-cells-redrawn-with-the-1680-nm-output-pmos)
reports the curated deck `clean` on each of the three and on both rows, and
LVS `match` against the committed netlists. The [maximal deck](drc-lvs/maximal.md#output-stage-redraw)
still fails them, by 13 more markers each on the same five rules. The
[ERC](erc/README.md#output-stage-redraw) verdicts are unchanged.

### Reproduce the 39-cell result

From this revision, run the per-cell census command below with
`855f7a27d6c939c493e2d318b54e0f9c34732909` as the commit in the `git fetch`
line, with one change to the `upstream` branch: the upstream engine reads
`sizing.output_stage` at the top of its config, which this repo's config
carries as `process.output_stage_sizing`, so the `jq` filter also lifts it
and keeps the one selector that names the cell (an empty `output_stage` is
refused, so it is dropped when nothing applies):

```bash
jq --arg cell "$cell" --slurpfile catalog design/cells.json '
    .cells = [$catalog[0].cells[] | select(.name == $cell)]
    | .sizing = {output_stage: {cells: (.process.output_stage_sizing.cells | with_entries(select(.key == $cell)))}}
    | if .sizing.output_stage.cells == {} then del(.sizing) else . end
' layout/sg13cmos5l-cells.config.json > "$dir/config.json"
```

The `vendored` branch needs no change: `layout/gen_layouts.py` makes that
hand-off itself, and its shadow tree selects the one cell. To check the
committed selection, the mux4 diagnostic, the sized devices and the finger
counts locally, run

```bash
python3 -I layout/gen_layouts.py --out layout/gds --check
python3 -I layout/tests/test_gen_layouts.py
```

## 2026-12-27 · upstream `304a877` places 39 of 40

The upstream layout and netlist generators at
`304a877b2ecd8fe54490af96d6909e5cd2846532` and the pair in
`layout/vendor/sg13g2-stdcells/layout/` each placed **39 of 40** cells on the
3360 nm row. Both used the catalog, process and layout rules from downstream
`4e8f10fd90606bc7c81bc04f37b0afd0d50947ca`. T1 item 2 remains `unmet`
(`no_evidence`).

| Cells | Exit | GDS comparison |
|---|---:|---|
| [35 cells placed on 2026-12-22](#placed-35) | 0 | Both runs reproduce every stream from the build base byte-for-byte. |
| `s5l_mux2_1`, `s5l_mux2_2`, `s5l_xnor2_1`, `s5l_xor2_1` | 0 | Both runs reproduce the four new committed streams byte-for-byte. |
| `s5l_mux4_1` | 3 | Both runs give the diagnostic below and produce no stream. |

```text
gen_layouts: cannot place: cell 's5l_mux4_1': nets ['X', 'n1', 'n10', 'n11', 'n2', 'n3', 'n4', 'n5', 'n6', 'n7', 'n8', 'n9', 'S0_b', 'S1_b', 'X_i'] need 15 channel tracks, config allows 1
```

The remaining mux4 placement is tracked in
[sg13g2-stdcells#496](https://github.com/2AMLogic/sg13g2-stdcells/issues/496).

### Finger counts at `304a877`

Across all 39 placed cells the layout engine's device list agrees with the
committed SPICE on drain, gate, source and total width. The design netlist
pin is `73c8294b`. In 19 cells the layout engine draws a different number of
fingers. The [15 cells and device counts tabulated on 2026-12-22](#drawn-finger-counts-against-the-committed-spice)
reproduce exactly. The table gives the differences in the four additional cells.

| Cell | Gate | SPICE devices | Committed `ng` | Drawn `ng` |
|---|---|---|---:|---:|
| `s5l_mux2_1`, `s5l_mux2_2` | S | XMN0, XMP0 | 1 | 2 |
| `s5l_xnor2_1`, `s5l_xor2_1` | B | XMN1, XMP0 | 1 | 2 |
| `s5l_xnor2_1`, `s5l_xor2_1` | A | XMN3, XMP1 | 1 | 2 |

All other devices in the four new cells retain their committed finger counts.

### Reproduce the 39-cell result

From this revision, run the [per-cell census command](#reproduce-the-census)
with `304a877b2ecd8fe54490af96d6909e5cd2846532` as the commit in the
`git fetch` line. This runs each of the 40 cells separately through upstream
and through the vendored adapter, prints each exit code and stderr, and
byte-compares every successful stream with `layout/gds/`. To check the
committed selection, the mux4 diagnostic and the finger counts locally, run

```bash
python3 -I layout/gen_layouts.py --out layout/gds --check
python3 -I layout/tests/test_gen_layouts.py CensusTest
```

## 2026-12-22: upstream `233aaf6` places 35 of 40

Upstream `2AMLogic/sg13g2-stdcells` commit
`233aaf6140a99d729eb77936060ae7ebb47801b8` generated GDS for **35 of 40**
catalog cells. The other five exited with a placement error, every one on the
channel track count. The count equals the 35-cell baseline in issue #315,
which was measured at the same two revisions: no placement outcome differs
from that baseline.

Inputs: downstream `16475306c13a9274afac96cdc365be03daa7ab8a` (the build base:
catalog `design/cells.json`, and the `process` and `layout` blocks of
`layout/sg13cmos5l-cells.config.json`), with both upstream generators at
`233aaf6140a9`, the layout pin in `reuse.lock.json`. Upstream's own account of
what changed since `b1773cd4` is the `layout/README.md` of that repository
(issues #384, #385, #386 and #387; the one-track count is recorded there as
rising from 31 to 35 of 40 in PR #461). Upstream's per-cell DRC and LVS
results are upstream's, on upstream's netlists; no such claim is made here.

### Two netlist engines, one per pin

The layout generator calls `gn.contact_floor_nm` at this pin, which the
`73c8294b` netlist engine does not have, so the two pins can no longer share
one netlist file. The layout engine now gets the netlist module of its own
commit, vendored for layout use only at
`layout/vendor/sg13g2-stdcells/layout/gen_netlists.py`, and
`design/netlists/` is still generated by the `73c8294b` engine at
`layout/vendor/sg13g2-stdcells/design/gen_netlists.py`. All 40 committed
netlists, and every file under `sim/characterize/records/` and
`verification/functional/records/`, are byte-identical to the build base.

That is why the netlist pin stays where it is. The `233aaf6` module folds
devices on one gate net to the gate's largest `ng` (upstream issue #385), so
generating the netlists with it changes finger counts in 24 of the 40 cells
and breaks the electrical identities of the three functional reports. The
layouts draw through it regardless, so [15 of the 35 placed cells draw finger
counts that differ from the committed SPICE](#drawn-finger-counts-against-the-committed-spice);
that is recorded below as an input to #26 and #29.

### Reproduce the census

Run from the repository root with Python 3, git and jq. Each invocation gives
the generator the same process and layout rules and one cell of the catalog.
The `upstream` run is a scratch checkout of the pin, both generators from
upstream. The `vendored` run is this repository's pair through
`layout/gen_layouts.py`, which takes no `--config` and resolves the
repository from its own location, so it runs as a copy in a shadow tree that
selects the one cell. Every stream either run writes is compared with the
committed `layout/gds/<cell>.gds`.

```bash
(
set -euo pipefail
probe=$(mktemp -d)
trap 'rm -rf "$probe"' EXIT
git init -q "$probe/upstream"
git -C "$probe/upstream" fetch -q --depth 1 https://github.com/2AMLogic/sg13g2-stdcells.git \
    233aaf6140a99d729eb77936060ae7ebb47801b8
git -C "$probe/upstream" checkout -q --detach FETCH_HEAD
root=$PWD

for run in upstream vendored; do
    jq -r '.cells[].name' design/cells.json | while read -r cell; do
        dir="$probe/$run-results/$cell"
        mkdir -p "$dir"
        if [ "$run" = upstream ]; then
            jq --arg cell "$cell" --slurpfile catalog design/cells.json \
                '.cells = [$catalog[0].cells[] | select(.name == $cell)]' \
                layout/sg13cmos5l-cells.config.json > "$dir/config.json"
            gen="$probe/upstream/layout/gen_layouts.py"
            set -- --config "$dir/config.json"
        else
            # The adapter takes no --config and resolves the repo from its own
            # location: run a copy from a shadow tree that selects one cell.
            mkdir -p "$dir/tree/layout" "$dir/tree/design"
            cp layout/gen_layouts.py "$dir/tree/layout/gen_layouts.py"
            ln -s "$root/layout/vendor" "$dir/tree/layout/vendor"
            cp design/cells.json "$dir/tree/design/cells.json"
            jq --arg cell "$cell" '.cells = [$cell]' \
                layout/sg13cmos5l-cells.config.json > "$dir/tree/layout/sg13cmos5l-cells.config.json"
            gen="$dir/tree/layout/gen_layouts.py"
            set --
        fi
        rc=0
        python3 -I "$gen" "$@" --out "$dir/gds" > "$dir/stdout" 2> "$dir/stderr" || rc=$?
        echo "$rc" > "$dir/exit"
        printf '%s %s %s %s\n' "$run" "$cell" "$rc" "$(cat "$dir/stderr")"
        if [ "$rc" -eq 0 ]; then
            cmp "$dir/gds/$cell.gds" "layout/gds/$cell.gds"
        elif [ "$rc" -ne 3 ]; then
            exit "$rc"
        fi
    done
done
)
```

Both runs give the same 40 outcomes: exit code and diagnostic are identical
cell for cell, and all 35 placed streams are byte-identical to the committed
files and to each other. `python3 -I layout/gen_layouts.py --check` reports
`35 GDS fresh` for the selection as committed.

### Placed (35)

The generator returned exit 0 for `s5l_a21o_1`, `s5l_a21o_2`, `s5l_a21oi_1`,
`s5l_a21oi_2`, `s5l_a22oi_1`, `s5l_a221oi_1`, `s5l_and2_1`, `s5l_and2_2`,
`s5l_and3_1`, `s5l_and3_2`, `s5l_and4_1`, `s5l_buf_1`, `s5l_buf_2`, `s5l_buf_4`,
`s5l_inv_1`, `s5l_inv_2`, `s5l_inv_4`, `s5l_nand2_1`, `s5l_nand2_2`,
`s5l_nand2b_1`, `s5l_nand3_1`, `s5l_nand3b_1`, `s5l_nand4_1`, `s5l_nor2_1`,
`s5l_nor2_2`, `s5l_nor2b_1`, `s5l_nor3_1`, `s5l_nor3_2`, `s5l_nor4_1`,
`s5l_o21ai_1`, `s5l_or2_1`, `s5l_or2_2`, `s5l_or3_1`, `s5l_or3_2` and
`s5l_or4_1`. Each is selected in `layout/sg13cmos5l-cells.config.json` and its
stream is committed under `layout/gds/`.

### Refused (5): channel track count

All five refusals are the one gap the row config cannot absorb: the nets the
cell needs to join in the channel exceed the one Metal1 track it allows.

| Cell | Exit | Generator stderr |
|---|---:|---|
| `s5l_mux2_1` | 3 | `gen_layouts: cannot place: cell 's5l_mux2_1': nets ['n1', 'n2', 'n3', 'S_b', 'X_i'] need 5 channel tracks, config allows 1` |
| `s5l_mux2_2` | 3 | `gen_layouts: cannot place: cell 's5l_mux2_2': nets ['n1', 'n2', 'n3', 'S_b', 'X_i'] need 5 channel tracks, config allows 1` |
| `s5l_mux4_1` | 3 | `gen_layouts: cannot place: cell 's5l_mux4_1': nets ['X', 'n1', 'n10', 'n11', 'n2', 'n3', 'n4', 'n5', 'n6', 'n7', 'n8', 'n9', 'S0_b', 'S1_b', 'X_i'] need 15 channel tracks, config allows 1` |
| `s5l_xnor2_1` | 3 | `gen_layouts: cannot place: cell 's5l_xnor2_1': nets ['Y', 'n1', 'n2', 'n3', 'A_b', 'B_b'] need 6 channel tracks, config allows 1` |
| `s5l_xor2_1` | 3 | `gen_layouts: cannot place: cell 's5l_xor2_1': nets ['n1', 'n2', 'n3', 'A_b', 'B_b', 'X_i'] need 6 channel tracks, config allows 1` |

They stay out of the selection and wait on upstream
[`sg13g2-stdcells#384`](https://github.com/2AMLogic/sg13g2-stdcells/issues/384)
through #24. A second channel track, a taller row or hand-drawn geometry are
not used here.

### Outcomes changed from 2026-12-07

Against the 2026-12-07 census below, 29 cells moved from refused to placed:
the 25 it refused on the channel track count, and four of the five it refused
for a diffusion too short for a contact (`s5l_and4_1`, `s5l_nand4_1`,
`s5l_nor4_1`, `s5l_or4_1`). The six that placed then still place, and their
committed streams are byte-identical: the sha256 of each of the six files is
unchanged.

The five still refused are the mux and XOR cells, and each now reports the
channel track count where the 2026-12-07 run reported a different gap:
`s5l_mux4_1` a diffusion too short for a contact (upstream #385),
`s5l_mux2_1` an N-well notch (upstream #387), and `s5l_mux2_2`,
`s5l_xnor2_1` and `s5l_xor2_1` a gate net shared by two devices (upstream
#386). Upstream closed those three issues in between, and the four cells it
had refused for a diffusion too short for a contact now place. For the five,
the channel is the first gap the generator reaches; whether another gap lies
behind it is not something this run measures.

### Drawn finger counts against the committed SPICE

The engine draws what `gn.build(cell, process, contact_floor_nm(layout))`
returns: a device of F fingers is F adjacent columns. The contact floor is
`cont_nm` 160 + 2 × `activ_enc_cont_nm` 70 = 300 nm, the shortest finger a
diffusion contact fits in. At this pin a gate is eligible for folding to its
largest `ng` when every width on the gate divides into that many fingers on
the 5 nm grid. Each eligible device takes that count if its resulting finger
width is at least the contact floor. Otherwise it keeps its own count.
The committed SPICE is generated by the `73c8294b` engine, which does not
fold. The two are compared device for device below, in file order, on kind,
drain, gate, source and width. All 35 cells have the same devices at the same
total widths, and `ng` is the only value that differs.

It differs in 15 cells. In each, the parallel device of a two-input gate is
drawn with the `ng` of the series device on the same gate: a doubling, never a
change of width. On three-input stacks at least one width on each shared gate
fails the grid-divisibility check. On four-input stacks the widths do divide
into four fingers on the 5 nm grid. The parallel PMOS in `s5l_and4_1` and
`s5l_nand4_1` would fold 1120 nm into four 280 nm fingers, and the parallel
NMOS in `s5l_or4_1` and `s5l_nor4_1` would fold 740 nm into four 185 nm
fingers. Both resulting finger widths are below the 300 nm contact floor,
so the parallel devices keep `ng=1`. The three- and four-input stacks thus
retain their committed finger counts.

| Cell | Device drawn differently (SPICE name, gate net) | Series device sharing the gate | Committed `ng` | Drawn `ng` | Drawn finger width |
|---|---|---|---:|---:|---:|
| `s5l_a21o_1` | `XMN2`, `B1` | `XMP2` (`ng=2`) | 1 | 2 | 370 nm |
| `s5l_a21o_2` | `XMN2`, `B1` | `XMP2` (`ng=2`) | 1 | 2 | 370 nm |
| `s5l_a21oi_1` | `XMN2`, `B1` | `XMP2` (`ng=2`) | 1 | 2 | 370 nm |
| `s5l_a21oi_2` | `XMN2`, `B1` | `XMP2` (`ng=4`) | 2 | 4 | 370 nm |
| `s5l_and2_1` | `XMP0`, `XMP1` (`A`, `B`) | `XMN0`, `XMN1` (`ng=2`) | 1 | 2 | 560 nm |
| `s5l_and2_2` | `XMP0`, `XMP1` (`A`, `B`) | `XMN0`, `XMN1` (`ng=2`) | 1 | 2 | 560 nm |
| `s5l_nand2_1` | `XMP0`, `XMP1` (`A`, `B`) | `XMN0`, `XMN1` (`ng=2`) | 1 | 2 | 560 nm |
| `s5l_nand2_2` | `XMP0`, `XMP1` (`A`, `B`) | `XMN0`, `XMN1` (`ng=4`) | 2 | 4 | 560 nm |
| `s5l_nand2b_1` | `XMP1`, `XMP2` (`A_N_b`, `B`) | `XMN1`, `XMN2` (`ng=2`) | 1 | 2 | 560 nm |
| `s5l_nor2_1` | `XMN0`, `XMN1` (`A`, `B`) | `XMP0`, `XMP1` (`ng=2`) | 1 | 2 | 370 nm |
| `s5l_nor2_2` | `XMN0`, `XMN1` (`A`, `B`) | `XMP0`, `XMP1` (`ng=4`) | 2 | 4 | 370 nm |
| `s5l_nor2b_1` | `XMN0`, `XMN2` (`A`, `B_N_b`) | `XMP1`, `XMP2` (`ng=2`) | 1 | 2 | 370 nm |
| `s5l_o21ai_1` | `XMP2`, `B1` | `XMN2` (`ng=2`) | 1 | 2 | 560 nm |
| `s5l_or2_1` | `XMN0`, `XMN1` (`A`, `B`) | `XMP0`, `XMP1` (`ng=2`) | 1 | 2 | 370 nm |
| `s5l_or2_2` | `XMN0`, `XMN1` (`A`, `B`) | `XMP0`, `XMP1` (`ng=2`) | 1 | 2 | 370 nm |

The input inverters of the two `b` cells, and the output inverters of the
buffered cells, sit alone on their gate and keep the committed counts. In the
table a row's committed `ng` is the same for every device it names.

The example from issue #315, read off the committed stream of
`s5l_nand2_1`: `XMP0` and `XMP1` are `w=1120n ng=1` in
`design/netlists/s5l_nand2_1.spice` and are drawn with `ng=2`. The PMOS
diffusion is 560 nm tall, both gate columns of each two-column block cross
it, forming two fingers per device. At y = 2750 nm the PMOS contacts at
x = 420, 840, 1260, 2940 and 3360 nm connect through Metal1 to Y, VDD, Y,
VDD and Y, respectively. Each two-finger block has three contacted islands
in the order Y, VDD, Y, and the blocks share the middle Y island at
x = 1260 nm. The gate column count of every cell is the sum over its
gate nets of the largest `ng` on the gate, which is the same at either
count: the folding changes how many columns the shorter device occupies, not
how many columns the cell has.

The other 20 cells draw the committed counts exactly: `s5l_a22oi_1`,
`s5l_a221oi_1`, `s5l_and3_1`, `s5l_and3_2`, `s5l_and4_1`, `s5l_buf_1`,
`s5l_buf_2`, `s5l_buf_4`, `s5l_inv_1`, `s5l_inv_2`, `s5l_inv_4`, `s5l_nand3_1`,
`s5l_nand3b_1`, `s5l_nand4_1`, `s5l_nor3_1`, `s5l_nor3_2`, `s5l_nor4_1`,
`s5l_or3_1`, `s5l_or3_2`, `s5l_or4_1`.

For #26 and #29 this is the input, not a result: a layout device is its
committed device at the same total width with a different finger count, and
whether the extraction and the LVS compare read `ng` as a device parameter is
the first question #26 asks. This comparison is generator output against
generator output; nothing here is a DRC, LVS or extraction claim.
`layout/tests/test_gen_layouts.py` holds this section to the engines: the
fifteen cells are exactly those whose drawn `ng` differs, and each differing
device takes the largest committed `ng` on its gate.

## 2026-12-07: upstream `b1773cd` places 6 of 40

Recorded at the pins of that date: the layout generator at
`b1773cd40f95d546ceae380941e9e4b0b9ff1a46`, the netlist generator at
`73c8294be16a063d9c79de6ecd2c9d63b65bed63`. It is kept as written. Its
`vendored` run reads `layout/vendor/` from the working tree, so reproduce it
from a tree that still holds that pair, the build base of the section above
(`16475306c13a9274afac96cdc365be03daa7ab8a`); on a later tree the vendored
pair is the one the 2026-12-22 section measures.

On 2026-12-07, upstream `2AMLogic/sg13g2-stdcells` commit
`b1773cd40f95d546ceae380941e9e4b0b9ff1a46` generated GDS for **6 of 40**
catalog cells on the 3360 nm row (420 nm pitch, one Metal1 channel track).
The other 34 exited with a placement error. T1 item 2 remains `unmet`.

The layout generator in `reuse.lock.json` is at this commit. The netlist
generator is pinned separately at `73c8294be16a063d9c79de6ecd2c9d63b65bed63`.
Using the newer netlist generator would change transistor finger counts
in 24 committed SPICE netlists and invalidate the electrical identities
in the TT, corners and corner-states simulation reports. Both combinations
place exactly the same cells and produce byte-identical GDS for each.
The tables report the full upstream run first, followed by the differences
when reproducing from the vendored files.

### Reproduce the census

Run from the repository root with Python 3 and jq. Each invocation uses
the same process and layout rules and a single cell from the full design
catalog. Separate output directories preserve each successful stream.

```bash
(
set -euo pipefail
probe=$(mktemp -d)
trap 'rm -rf "$probe"' EXIT
git init -q "$probe/upstream"
git -C "$probe/upstream" fetch -q --depth 1 https://github.com/2AMLogic/sg13g2-stdcells.git \
    b1773cd40f95d546ceae380941e9e4b0b9ff1a46
git -C "$probe/upstream" checkout -q --detach FETCH_HEAD

for run in upstream vendored; do
    case "$run" in
        upstream) gen="$probe/upstream/layout/gen_layouts.py" ;;
        vendored) gen=layout/vendor/sg13g2-stdcells/layout/gen_layouts.py ;;
    esac
    jq -r '.cells[].name' design/cells.json | while read -r cell; do
        dir="$probe/$run-results/$cell"
        mkdir -p "$dir"
        jq --arg cell "$cell" --slurpfile catalog design/cells.json \
            '.cells = [$catalog[0].cells[] | select(.name == $cell)]' \
            layout/sg13cmos5l-cells.config.json > "$dir/config.json"
        rc=0
        python3 -I "$gen" --config "$dir/config.json" --out "$dir/gds" \
            > "$dir/stdout" 2> "$dir/stderr" || rc=$?
        echo "$rc" > "$dir/exit"
        printf '%s %s %s %s\n' "$run" "$cell" "$rc" "$(cat "$dir/stderr")"
        if [ "$rc" -eq 0 ]; then
            cmp "$dir/gds/$cell.gds" "layout/gds/$cell.gds"
        elif [ "$rc" -ne 3 ]; then
            exit "$rc"
        fi
    done
done
)
```

### Placed (6)

The generator returned exit 0 for `s5l_buf_1`, `s5l_buf_2`, `s5l_buf_4`, `s5l_inv_1`, `s5l_inv_2`, `s5l_inv_4`.

### Channel track count (25)

| Failed cell | Exit | Generator stderr |
|---|---:|---|
| `s5l_a21o_1` | 3 | `gen_layouts: cannot place: cell 's5l_a21o_1': nets ['n1', 'n2', 'X_i'] need 3 channel tracks, config allows 1` |
| `s5l_a21o_2` | 3 | `gen_layouts: cannot place: cell 's5l_a21o_2': nets ['n1', 'n2', 'X_i'] need 3 channel tracks, config allows 1` |
| `s5l_a21oi_1` | 3 | `gen_layouts: cannot place: cell 's5l_a21oi_1': nets ['Y', 'n1', 'n2'] need 3 channel tracks, config allows 1` |
| `s5l_a21oi_2` | 3 | `gen_layouts: cannot place: cell 's5l_a21oi_2': nets ['Y', 'n1', 'n2'] need 3 channel tracks, config allows 1` |
| `s5l_a22oi_1` | 3 | `gen_layouts: cannot place: cell 's5l_a22oi_1': nets ['Y', 'n1', 'n2', 'n3'] need 4 channel tracks, config allows 1` |
| `s5l_a221oi_1` | 3 | `gen_layouts: cannot place: cell 's5l_a221oi_1': nets ['Y', 'n1', 'n2', 'n3', 'n4'] need 5 channel tracks, config allows 1` |
| `s5l_and2_1` | 3 | `gen_layouts: cannot place: cell 's5l_and2_1': nets ['n1', 'X_i'] need 2 channel tracks, config allows 1` |
| `s5l_and2_2` | 3 | `gen_layouts: cannot place: cell 's5l_and2_2': nets ['n1', 'X_i'] need 2 channel tracks, config allows 1` |
| `s5l_and3_1` | 3 | `gen_layouts: cannot place: cell 's5l_and3_1': nets ['n1', 'n2', 'X_i'] need 3 channel tracks, config allows 1` |
| `s5l_and3_2` | 3 | `gen_layouts: cannot place: cell 's5l_and3_2': nets ['n1', 'n2', 'X_i'] need 3 channel tracks, config allows 1` |
| `s5l_nand2_1` | 3 | `gen_layouts: cannot place: cell 's5l_nand2_1': nets ['Y', 'n1'] need 2 channel tracks, config allows 1` |
| `s5l_nand2_2` | 3 | `gen_layouts: cannot place: cell 's5l_nand2_2': nets ['Y', 'n1'] need 2 channel tracks, config allows 1` |
| `s5l_nand2b_1` | 3 | `gen_layouts: cannot place: cell 's5l_nand2b_1': nets ['Y', 'n1', 'A_N_b'] need 3 channel tracks, config allows 1` |
| `s5l_nand3_1` | 3 | `gen_layouts: cannot place: cell 's5l_nand3_1': nets ['Y', 'n1', 'n2'] need 3 channel tracks, config allows 1` |
| `s5l_nand3b_1` | 3 | `gen_layouts: cannot place: cell 's5l_nand3b_1': nets ['Y', 'n1', 'n2', 'A_N_b'] need 4 channel tracks, config allows 1` |
| `s5l_nor2_1` | 3 | `gen_layouts: cannot place: cell 's5l_nor2_1': nets ['Y', 'n1'] need 2 channel tracks, config allows 1` |
| `s5l_nor2_2` | 3 | `gen_layouts: cannot place: cell 's5l_nor2_2': nets ['Y', 'n1'] need 2 channel tracks, config allows 1` |
| `s5l_nor2b_1` | 3 | `gen_layouts: cannot place: cell 's5l_nor2b_1': nets ['Y', 'n1', 'B_N_b'] need 3 channel tracks, config allows 1` |
| `s5l_nor3_1` | 3 | `gen_layouts: cannot place: cell 's5l_nor3_1': nets ['Y', 'n1', 'n2'] need 3 channel tracks, config allows 1` |
| `s5l_nor3_2` | 3 | `gen_layouts: cannot place: cell 's5l_nor3_2': nets ['Y', 'n1', 'n2'] need 3 channel tracks, config allows 1` |
| `s5l_o21ai_1` | 3 | `gen_layouts: cannot place: cell 's5l_o21ai_1': nets ['Y', 'n1', 'n2'] need 3 channel tracks, config allows 1` |
| `s5l_or2_1` | 3 | `gen_layouts: cannot place: cell 's5l_or2_1': nets ['n1', 'X_i'] need 2 channel tracks, config allows 1` |
| `s5l_or2_2` | 3 | `gen_layouts: cannot place: cell 's5l_or2_2': nets ['n1', 'X_i'] need 2 channel tracks, config allows 1` |
| `s5l_or3_1` | 3 | `gen_layouts: cannot place: cell 's5l_or3_1': nets ['n1', 'n2', 'X_i'] need 3 channel tracks, config allows 1` |
| `s5l_or3_2` | 3 | `gen_layouts: cannot place: cell 's5l_or3_2': nets ['n1', 'n2', 'X_i'] need 3 channel tracks, config allows 1` |

### Diffusion height for a contact (5)

| Failed cell | Exit | Generator stderr |
|---|---:|---|
| `s5l_and4_1` | 3 | `gen_layouts: cannot place: cell 's5l_and4_1': diffusion 280 nm tall is too short for a contact: PMOS on gate A (4 fingers of 280 nm)` |
| `s5l_mux4_1` | 3 | `gen_layouts: cannot place: cell 's5l_mux4_1': diffusion 185 nm tall is too short for a contact: NMOS on gate S0 (4 fingers of 185 nm)` |
| `s5l_nand4_1` | 3 | `gen_layouts: cannot place: cell 's5l_nand4_1': diffusion 280 nm tall is too short for a contact: PMOS on gate A (4 fingers of 280 nm)` |
| `s5l_nor4_1` | 3 | `gen_layouts: cannot place: cell 's5l_nor4_1': diffusion 185 nm tall is too short for a contact: NMOS on gate A (4 fingers of 185 nm)` |
| `s5l_or4_1` | 3 | `gen_layouts: cannot place: cell 's5l_or4_1': diffusion 185 nm tall is too short for a contact: NMOS on gate A (4 fingers of 185 nm)` |

### Routing a gate shared by two devices (3)

| Failed cell | Exit | Generator stderr |
|---|---:|---|
| `s5l_mux2_2` | 3 | `gen_layouts: cannot place: cell 's5l_mux2_2': gate net S drives the columns of two different devices; joining them needs more routing than one track model` |
| `s5l_xnor2_1` | 3 | `gen_layouts: cannot place: cell 's5l_xnor2_1': gate net A drives the columns of two different devices; joining them needs more routing than one track model` |
| `s5l_xor2_1` | 3 | `gen_layouts: cannot place: cell 's5l_xor2_1': gate net A drives the columns of two different devices; joining them needs more routing than one track model` |

### N-well notch spacing (1)

| Failed cell | Exit | Generator stderr |
|---|---:|---|
| `s5l_mux2_1` | 3 | `gen_layouts: cannot place: cell 's5l_mux2_1': PMOS strip height profile [1120, 1120, 1120, 1120, 1120, 1120, 560, 560, 1120, 1120, 1120] nm notches over columns 6..7, leaving an opening of 550 nm in nwell between the taller runs, under the 620 nm nwell.space minimum (space-or-notch rule); the short device is PMOS on gate S (2 fingers of 560 nm)` |

### Vendored pair

With the netlist generator at `73c8294b`, 29 cells exceed the channel
track count and five need routing for a gate shared by multiple devices.
The following seven diagnostics change. All other rows above reproduce
verbatim, including their exit codes.

| Failed cell | Exit | Gap | Generator stderr |
|---|---:|---|---|
| `s5l_and4_1` | 3 | Channel track count | `gen_layouts: cannot place: cell 's5l_and4_1': nets ['n1', 'n2', 'n3', 'X_i'] need 4 channel tracks, config allows 1` |
| `s5l_mux2_1` | 3 | Shared gate routing | `gen_layouts: cannot place: cell 's5l_mux2_1': gate net S drives the columns of two different devices; joining them needs more routing than one track model` |
| `s5l_mux4_1` | 3 | Shared gate routing | `gen_layouts: cannot place: cell 's5l_mux4_1': gate net S0 drives the columns of two different devices; joining them needs more routing than one track model` |
| `s5l_nand4_1` | 3 | Channel track count | `gen_layouts: cannot place: cell 's5l_nand4_1': nets ['Y', 'n1', 'n2', 'n3'] need 4 channel tracks, config allows 1` |
| `s5l_nor4_1` | 3 | Channel track count | `gen_layouts: cannot place: cell 's5l_nor4_1': nets ['Y', 'n1', 'n2', 'n3'] need 4 channel tracks, config allows 1` |
| `s5l_or4_1` | 3 | Channel track count | `gen_layouts: cannot place: cell 's5l_or4_1': nets ['n1', 'n2', 'n3', 'X_i'] need 4 channel tracks, config allows 1` |
| `s5l_xnor2_1` | 3 | Shared gate routing | `gen_layouts: cannot place: cell 's5l_xnor2_1': gate net B drives the columns of two different devices; joining them needs more routing than one track model` |
