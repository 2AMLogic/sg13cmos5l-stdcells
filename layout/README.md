# layout

Physical-verification toolchain pin ([`toolchain.json`](toolchain.json)) and the
DRC/LVS smoke on a PDK reference cell ([`smoke/`](smoke/README.md)).

Generated cell layouts come from the origin's cell layout generator, taken by
pinned reference and driven by this repo's SG13CMOS5L configuration. **39 of
the 40 catalog cells place** on the ratified row at the current pin and their
streams are committed. [`census.md`](census.md) is the dated record of all 40,
with the `s5l_mux4_1` refusal and the finger counts each cell draws.
The tap column adds one 420 nm site per cell, moving both body ties off
shared rails. All 39 standalone cells, both single rows and all 415,896
occupied flipped placements passed [curated DRC](drc-lvs/README.md#occupied-flipped-rows).
The empty sites of a placed block are filled with [`s5l_fill_1`](fill/), a
one-site cell drawn here
([decision record 0015](../spec/decision-records/0015-fill-cells.md)); the
three [filled routed blocks](../flow/routed/verification/20270101-22e3d6c/RECORD.md)
pass the curated deck. All 39 cells still fail
[PDK maximal DRC](drc-lvs/maximal.md#tap-columns), with 2,440 standalone
markers and 2,836 on the 47-instance row.

[Supply and body-tie ERC](erc/README.md#tap-columns) reports one clipped
substrate strip per cell and one on the 39-cell row. The enclosing-substrate
controls are clean.
Items 2, 3 and 4 remain `unmet` pending the full 40 cells (#24, #25, #26).

| Path | What it is | Owner |
|---|---|---|
| [`vendor/sg13g2-stdcells/`](vendor/sg13g2-stdcells) | the origin's layout generator, its netlist module and its maze router, vendored byte-identical at one upstream commit (`layout/`), and the origin's netlist generator at the separate design pin (`design/`) — every file at its commit in [`/reuse.lock.json`](../reuse.lock.json) | `2AMLogic/sg13g2-stdcells` — **never edited here** |
| [`sg13cmos5l-cells.config.json`](sg13cmos5l-cells.config.json) | the SG13CMOS5L configuration: process sizing (the output-stage override of decision record 0008 included), row geometry, layer map, cited design rules, and the **names** of the placed cells — it carries no cell definitions | this repo |
| [`gen_layouts.py`](gen_layouts.py) | the SG13CMOS5L layout adapter: resolves each selected name against [`design/cells.json`](../design/cells.json), hands the assembled config, the sizing included, to the vendored generator, as [`design/gen_netlists.py`](../design/gen_netlists.py) builds the netlists from the same catalog. The one entry point for the vendored pair | this repo |
| [`gds/`](gds) | the generated GDS, one per selected cell | generator output |
| [`gen_lef.py`](gen_lef.py) | extracts the Metal1 ports and obstructions and checks signal pin access | this repo |
| [`lef/sg13cmos5l-stdcells.lef`](lef/sg13cmos5l-stdcells.lef) | one core macro per GDS stream and their shared placement site | generator output |
| [`fill/`](fill/) | the one-site filler `s5l_fill_1`: [`gen_fill.py`](fill/gen_fill.py) draws its stream and LEF macro from the config and the `s5l_inv_1` well edges; [`controls.py`](fill/controls.py) grades unfilled and filled rows on the curated deck and commits the streams and reports under [`fill/controls/`](fill/controls/controls.json) | this repo |
| [`census.md`](census.md) | placement results and generator diagnostics for all 40 catalog cells, one dated section per run, with reproduction commands | this repo |
| [`drc-lvs/`](drc-lvs/README.md) | per-cell DRC and LVS reports, row abutment, finger-count comparisons and negative controls | this repo |
| [`erc/`](erc/README.md) | `klt erc` spec, per-cell and row supply-continuity and body-tie reports on the 39 streams, scratch controls and the LVS body-net comparison | this repo |

```bash
# regenerate
python3 -I layout/gen_layouts.py --out layout/gds
# freshness gate (also run by CI and `npm run check:ci`, through
# `npm run check:design-rtl`)
npm run check:design-rtl
```

Exit codes: `0` wrote/fresh, `1` stale, `2` invalid config, `3` a cell cannot be
placed (the reason is named, and no partial GDS is written for any cell).

## Library LEF and signal pin access

Run these commands from the repo root with `uv`. They use the KLayout
Python wheel and the committed inputs. The LEF checks run separately
from `npm run check:ci`.

```bash
uv run --no-project --with klayout==0.30.14 python -I layout/gen_lef.py
uv run --no-project --with klayout==0.30.14 python -I layout/gen_lef.py --check
```

Both commands check every signal and print `PASS cell/pin (x, y) nm` for a
covered grid point or `FAIL cell/pin` with the reason. Pin or rail errors exit 2
and leave the library untouched. `--check` regenerates in memory and exits 1
if the LEF is missing or differs by even one byte. For a scratch run use
`--gds DIR --out FILE`.

The `S5LCore` site is 0.42 × 3.36 µm. A site step preserves the horizontal
pin grid. The PDK library's `CoreSite` is 0.48 × 3.78 µm. Each macro spans
the common width of the two Metal1 rails in whole sites, from the VSS
centerline at y = 0 to the VDD centerline at y = 3.36 µm. The supply pins
use `SHAPE ABUTMENT`. Both 0.44 µm rails extend 0.22 µm outside the row.
For example, `s5l_inv_1` occupies
1.68 × 3.36 µm even though its full GDS bounding box is 1.855 × 3.80 µm.

[`design/cells.json`](../design/cells.json) supplies signal names and
directions. The [layout config](sg13cmos5l-cells.config.json) supplies
VDD and VSS, the layer map and row dimensions. Each required label (8/25)
must occur once and identify one merged Metal1 component (8/0) with no
other label. The port covers that component exactly. All other Metal1
goes into `OBS`, including internal nets such as `X_i` in `s5l_buf_1`.
For each signal, the check looks for a point on the 0.42 × 0.42 µm grid
anchored at (0, 0) in any rectangle of its port. A label alone cannot
establish access.

### Read back the library

The [tests](tests/test_gen_lef.py) read the LEF with KLayout, compare
the outlines, ports and obstructions with the GDS, and exercise missing
and edited output, displaced metal, label errors and unequal rails on
scratch copies. Set `TECH_LEF` to include the technology file. The following
fetches just that file at the [PDK pin](../sim/pdk.json).

```bash
pin=$(jq -r .pinned_commit sim/pdk.json)
mkdir -p .cache
curl -fsSL "https://raw.githubusercontent.com/IHP-GmbH/IHP-Open-PDK/$pin/ihp-sg13cmos5l/libs.ref/sg13cmos5l_stdcell/lef/sg13cmos5l_tech.lef" \
  -o .cache/sg13cmos5l_tech.lef
TECH_LEF=.cache/sg13cmos5l_tech.lef uv run --no-project --with klayout==0.30.14 python -I layout/tests/test_gen_lef.py
```

On 2026-12-25, with GDS from `c900585` and the technology LEF from PDK
`f7bca32694fe3d58be0cc7d9df4b9f5db7161a14`, **KLayout 0.30.14 loaded
35 macros**. All **125 signal pins passed** the grid check. The
[DRC and LVS smoke results](smoke/README.md) cover the PDK reference
inverter. The [census](drc-lvs/README.md) covers those same 35 layouts.
At layout pin `304a877`, KLayout 0.30.14 reads back 39 macros and all
139 signal pins pass the grid check. After issue #222 redrew the three NAND
cells at pin `855f7a27`, the LEF was regenerated with the same result: 39
macros, 139 signal pins, all passing. The January 1 tap-column redraw also
passed all 139 pin checks and the 39-macro readback. Access from the router's upper metal
tracks remains a
[benchmark question](../spec/target-spec.md).

## Cells are selected here and defined in the catalog

`sg13cmos5l-cells.config.json` lists the placed cells by name. The
2026-12-27 selection contains 39 names. `design/cells.json` defines each
cell’s drive, inputs and outputs once. The
netlists (`design/gen_netlists.py`) and the layouts are generated from that one
definition, so a catalog edit reaches the GDS freshness check instead of leaving
it green on a cell the catalog no longer defines (issue #299: the config used
to carry six copied cell rows). A selected name that the catalog does not
define, a name selected twice, or a definition pasted back into the config exits
`2` before anything is drawn. `layout/gen_layouts.py` is the one entry point
for regeneration and for the check; the vendored generator does not read this
config directly, and is not run directly (see the next two sections).

## Why the generator is vendored under `vendor/`, not in place

`gen_layouts.py` imports the netlist generator through a `sys.path.insert`
resolved **relative to its own grandparent**, so upstream keeps the two files
in the `…/layout/gen_layouts.py` + `…/design/gen_netlists.py` shape under one
root. That root cannot be the repo root: `/design/gen_netlists.py` here is
this repo's SG13CMOS5L adapter (decision record 0006 — it merges
`design/cells.json` with the layout config's `process` sizing and delegates
to the vendored engine), and `rtl/gen_models.py` imports the shared
Liberty-function parser through it. The vendor subtree keeps the upstream
files, with no edit to any of them.

## Two netlist engines, at two pins

The layout generator and the netlist generator behind the committed SPICE are
pinned at different upstream commits, and since the 2026-12-22 bump they have
to be:

| Vendored file | Upstream commit | Used by |
|---|---|---|
| `vendor/sg13g2-stdcells/layout/gen_layouts.py` | `855f7a27` | `layout/gen_layouts.py` |
| `vendor/sg13g2-stdcells/layout/gen_netlists.py` | `855f7a27` | the layout engine above, which calls `contact_floor_nm` in it |
| `vendor/sg13g2-stdcells/layout/maze.py` | `855f7a27` | the layout engine's maze router (the opt-in maze-routed plan, `stage_order`; no cell here takes it) |
| `vendor/sg13g2-stdcells/design/gen_netlists.py` | `b53b797f` | `design/gen_netlists.py`: the 40 committed netlists and the Liberty parser `rtl/gen_models.py` imports. The recorded characterization and functional results predate this pin's output-stage resize |

The first three are one `imports[]` element in `reuse.lock.json`: the engine
calls into its netlist module and its maze router, so the three files must
come from the same commit. The fourth is the design pin, at its own local
path and its own lock entry. `design/gen_netlists.py` did not change between
`b53b797f` and `855f7a27`, so the layout-side companion and the design engine
are the same bytes at two pins; `layout/tests/test_gen_layouts.py` holds that.

**Why the two pins differ.** The design pin is `b53b797f`, the revision with
per-cell output-stage sizing, which
[decision record 0008](../spec/decision-records/0008-item-5-margin-gap.md)
needs; the layout pin is the later revision that draws the sized NAND cells
(issue #222, upstream #530). Both engines can share the largest finger count
across the devices on one gate net (upstream issue #385).
`design/gen_netlists.py` turns that off with a netlist-only switch
(`NO_SHARED_FOLD`), so the committed netlists keep the characterized finger
counts. The layouts share it: in 19 placed cells, devices on one gate draw a
larger `ng` than in the committed SPICE, at the same total width. In the
three sized NAND cells `keep_fingers` keeps each sized PMOS at the fold of
its own width, two 840 nm fingers, as the committed SPICE has it; widths
alone do not place in this row. [`census.md`](census.md) names the devices
and the counts. The [LVS controls](drc-lvs/README.md#finger-count-controls)
isolate the effect of changing `ng` on comparison. Its effect on post-layout
characterization remains open (#29).

**How the adapter keeps the two apart.** `layout/gen_layouts.py` loads the
layout-side `gen_netlists.py` by path and binds it as `gen_netlists` for
exactly the length of the engine's import, then puts back whatever the
process had under that name and on `sys.path`; the maze router is bound the
same way, as `maze`. It registers the module as
`sg13g2_stdcells_layout_gen_netlists`, not as the design adapter's
`sg13g2_stdcells_gen_netlists`. So whichever adapter a process imports
first, each engine keeps its own netlist module;
`layout/tests/test_gen_layouts.py` runs both adapters in one process, in
either order, and checks exactly that.

**Run the vendored engine only through the adapter.** The engine finds its
netlist module by putting its own `../design` on `sys.path`, and in this tree
that directory holds the *design* pin. Only the adapter binds the engine to
the matching layout-side module. Run `python3 -I layout/gen_layouts.py`.
It validates `process.output_stage_sizing` against the full catalog, then
passes the applicable cell and family rules to the engine as `sizing.output_stage`.
The per-cell census drives a copy of the adapter from a shadow tree ([`census.md`](census.md), "Reproduce the census").

## What the retarget probe established (issue #151, one cell)

The generator **retargets to SG13CMOS5L by configuration alone**, and
`s5l_inv_1` **places on the ratified 3.36 µm row**. Measured on this host at the
original generator commit `26935d33` and the PDK pin in [`/sim/pdk.json`](../sim/pdk.json)
(`f7bca32694fe3d58be0cc7d9df4b9f5db7161a14`):

- `--out layout/gds` exits `0`; `--check` exits `0` and prints `1 GDS fresh`.
- Byte-deterministic: three independent runs give
  `sha256 8a50b81ec2fbb5fe64ca4c6887918067944c474cbdc78376570ae78ddd08ca0b`.
- Cell is **0.84 µm × 3.36 µm**; rails are Metal1 0.44 µm centred on the row
  boundary; NMOS strip 740 nm tall at y = 350 nm, PMOS strip 1120 nm topping at
  y = 3030 nm; one well tap and one substrate tap, 300 nm tall, under their rails.
- Devices agree with the committed netlist: the generator's `build()` returns
  `('n','Y','A','VSS',740,1)` and `('p','Y','A','VDD',1120,1)`, and its rendered
  device lines are identical to those in
  [`/design/netlists/s5l_inv_1.spice`](../design/netlists/s5l_inv_1.spice).

The original retarget probe checked generator output against generator
input. It ran no rule deck. The [later DRC and LVS census](drc-lvs/README.md)
uses the streams from the newer layout pin and makes no manufacturability
claim. A simulated or generated number is never called measured.

### The original rail-tap probe’s margin budget

The original probe varied only `n_diff_y0_nm` and `p_diff_top_margin_nm`.
Sweeping each boundary to the 5 nm grid gave the following feasible
region for `s5l_inv_1` with taps on the rails.

| Constraint | Bound | What fails past it (exit 3) |
|---|---|---|
| `n_diff_y0_nm` | **≥ 280** | `VSS tap Metal1 is not 180 nm clear of Y` |
| `p_diff_top_margin_nm` | **≥ 260** | `VDD tap Metal1 is not 180 nm clear of Y` |
| sum of the two | **≤ 750** | `channel too short for track 1 of net Y` |

Confirmed at each edge: `275/300` and `340/255` fail, `280/300` and `340/260`
pass; `340/410` (sum 750) passes and `340/415` (sum 755) fails.

The config uses **350 / 330**, the maximin point of that region — 70 nm of slack
on each of the three constraints. The two lower bounds are new with the tap
bands; the sum bound is the one that moves, because wider devices shrink the
channel. **That sum is the number issue #24 will have to re-derive** for the
widest of the 40 cells, since the config carries one value for all of them.

`row_height_nm` is **not** relaxed here. `spec/target-spec.md` leaves 3.36 µm as
a target "not claimed achievable" and permits the 3.78 µm fallback only through
a new decision record citing generator evidence; that record belongs to #24. On
this cell the fallback is not needed.

### `nsd` (7/0) is required, and that reverses issue #151's AC8

AC8 asked for `layout.layers.nsd` to be **omitted**, on the evidence that the
PDK's own `sg13cmos5l_stdcell` cells draw no `7/0` and the generator listed
`nsd` in `OPTIONAL_LAYERS`. **That premise is false at the pinned commit.** The
generator now draws a well tap and a substrate tap per cell so extraction puts
the device bodies on VDD/VSS instead of synthesized well/substrate nets
(origin issue #73), and it refuses to place without `nsd`:

```
layout.layers.nsd is missing, so the n-well tap cannot be drawn as a well tie
(the deck derives the tie as activ & nsd); give the config an nsd layer
```

Reproduced here: dropping `nsd` from the config exits `3` with exactly that
message. `nsd` is `7/0` in this PDK (`layers_def.drc:131`,
`nsd_drw = get_polygons(7, 0)`), so the config carries it. The implants abut
rather than overlap — `psd` runs −380…170 nm and `nsd` 170…1270 nm on the VSS
side — because `psd` over `nsd` is not a mask either tool can resolve.

At `26935d33`, the validator accepted a config without `nsd` and the placer
rejected it. The current pin requires the layer during config validation.
The original finding was filed as
[`2AMLogic/sg13g2-stdcells#80`](https://github.com/2AMLogic/sg13g2-stdcells/issues/80).

### Four cited rules are not implemented in the default deck

Each of the probe's 15 rule values carries its citation in the config's
`layout._citations`. Eleven resolve to a rule implemented in the default deck's
`feol/`/`beol/` rule files. Four — `Gat.c` (poly end cap), `NW.c`, `NW.e`
(the well-tie enclosure the tap needs) and `pSD.c` — have values in
`sg13cmos5l_tech_default.json` and rule text in `sg13cmos5l_maximal.drc`, but no
implementation in the default deck's rule files. The config uses the documented
values. The maximal deck reported zero for all four on the 39 standalone
cells and the test row. Its failing rules are listed in the
[maximal-deck census](drc-lvs/maximal.md#output-stage-redraw).
