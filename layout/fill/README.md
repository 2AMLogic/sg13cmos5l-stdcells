# fill

`s5l_fill_1` fills the empty sites of a placed block
([decision record 0015](../../spec/decision-records/0015-fill-cells.md)).
It is one `S5LCore` site, 420 nm by 3.36 um, carrying only what an empty
site needs for the row to stay continuous: the two Metal1 rails every cell
draws (440 nm, centred on the row boundary) and an N-well strip with the
logic cells' overhangs and lower edge, ending on the VDD centreline. It has
no body tie, because the library's 300 nm tie column repeated on every
420 nm site would put adjacent ties 120 nm apart against the 210 nm
`activ.space.1`. The filler's well merges with the wells of the logic cells
in its row, and each of those ties its own well.

| File | What it is |
|---|---|
| [`gen_fill.py`](gen_fill.py) | draws the stream and the LEF macro from `layout/sg13cmos5l-cells.config.json` and the N-well edges of the committed `s5l_inv_1`; `--check` byte-compares the committed views |
| [`s5l_fill_1.gds`](s5l_fill_1.gds) · [`s5l_fill_1.lef`](s5l_fill_1.lef) | the committed views; `CLASS CORE SPACER`, pins VDD and VSS only |
| [`controls.py`](controls.py) · [`controls/`](controls/controls.json) | unfilled and filled rows of `s5l_inv_1` and `s5l_nand2_1` on the curated deck, with their streams and reports |
| [`../../flow/routed/fill.py`](../../flow/routed/fill.py) | the placement step: reads a routed DEF and the LEF widths and writes the filled DEF |

The filler is not a catalog cell: it has no netlist, Liberty or model, so
synthesis cannot map it, and the routed comparison reports its area apart
from logic area. [Issue #401](https://github.com/2AMLogic/sg13cmos5l-stdcells/issues/401)
documents the gap in the [pinned upstream generator](https://github.com/2AMLogic/sg13g2-stdcells/blob/855f7a27d6c939c493e2d318b54e0f9c34732909/layout/gen_layouts.py#L3073-L3085).
Once it supports a physical-only filler, advance the pin and retire the
local generator as proposed in decision record 0015.

## Controls

Sixteen streams, each on 20 sites of one to three rows. Even rows are upright
(N) and odd rows flipped (FS), as OpenROAD places them, and a mirrored cell
is the left-right mirror of its row. The unfilled controls are the two
ways empty sites break the N-well: same-row gaps of one to four sites, and
across a VDD seam a corner touch and a one-site overlap. The treated
versions fill every empty site of every row that holds a logic cell, as the
routed flow does. Row ends, a VSS seam and mirrors are filled only.

| Case | Fill | Curated deck | By rule |
|---|---|---|---|
| [`same-row-gap-1-unfilled`](controls/same-row-gap-1-unfilled/block.gds) | no | violations ([report](controls/same-row-gap-1-unfilled/drc.json)) | `nwell.space.1` x1, `nwell.space.2` x2 |
| [`same-row-gap-2-unfilled`](controls/same-row-gap-2-unfilled/block.gds) | no | violations ([report](controls/same-row-gap-2-unfilled/drc.json)) | `nwell.space.2` x2 |
| [`same-row-gap-3-unfilled`](controls/same-row-gap-3-unfilled/block.gds) | no | violations ([report](controls/same-row-gap-3-unfilled/drc.json)) | `nwell.space.2` x2 |
| [`same-row-gap-4-unfilled`](controls/same-row-gap-4-unfilled/block.gds) | no | violations ([report](controls/same-row-gap-4-unfilled/drc.json)) | `nwell.space.2` x2 |
| [`same-row-gap-1-filled`](controls/same-row-gap-1-filled/block.gds) | yes | clean ([report](controls/same-row-gap-1-filled/drc.json)) | — |
| [`same-row-gap-2-filled`](controls/same-row-gap-2-filled/block.gds) | yes | clean ([report](controls/same-row-gap-2-filled/drc.json)) | — |
| [`same-row-gap-3-filled`](controls/same-row-gap-3-filled/block.gds) | yes | clean ([report](controls/same-row-gap-3-filled/drc.json)) | — |
| [`same-row-gap-4-filled`](controls/same-row-gap-4-filled/block.gds) | yes | clean ([report](controls/same-row-gap-4-filled/drc.json)) | — |
| [`vdd-corner-unfilled`](controls/vdd-corner-unfilled/block.gds) | no | violations ([report](controls/vdd-corner-unfilled/drc.json)) | `nwell.width.1` x1 |
| [`vdd-overlap-one-site-unfilled`](controls/vdd-overlap-one-site-unfilled/block.gds) | no | violations ([report](controls/vdd-overlap-one-site-unfilled/drc.json)) | `nwell.width.1` x1 |
| [`vdd-corner-filled`](controls/vdd-corner-filled/block.gds) | yes | clean ([report](controls/vdd-corner-filled/drc.json)) | — |
| [`vdd-overlap-one-site-filled`](controls/vdd-overlap-one-site-filled/block.gds) | yes | clean ([report](controls/vdd-overlap-one-site-filled/drc.json)) | — |
| [`row-ends-filled`](controls/row-ends-filled/block.gds) | yes | clean ([report](controls/row-ends-filled/drc.json)) | — |
| [`row-end-fillers-filled`](controls/row-end-fillers-filled/block.gds) | yes | clean ([report](controls/row-end-fillers-filled/drc.json)) | — |
| [`vss-seam-filled`](controls/vss-seam-filled/block.gds) | yes | clean ([report](controls/vss-seam-filled/drc.json)) | — |
| [`mirrors-filled`](controls/mirrors-filled/block.gds) | yes | clean ([report](controls/mirrors-filled/drc.json)) | — |

The same rules fail on the three unfilled project blocks of the
[January 1 verification](../../flow/routed/verification/20270101-22e3d6c/RECORD.md),
which pass once filled. klt 0.10.9 and KLayout 0.30.14 ran every report; the
deck coverage equals the [census](../drc-lvs/README.md) one.

## Reproduce and check

```bash
# Regenerate the views and controls with the pinned klt and KLayout 0.30.14 in .venv.
.venv/bin/python -I layout/fill/gen_fill.py
PATH="$PWD/.venv/bin:$PATH" .venv/bin/python -I layout/fill/controls.py --out layout/fill/controls.new
.venv/bin/python -I layout/fill/controls.py --check --out layout/fill/controls.new
# Check the committed evidence offline.
python3 -I layout/fill/controls.py --check
python3 -I layout/tests/test_fill.py
```

`--check` compares each report's tool versions, deck and rule coverage with
the census and checks the stream digest and saved verdict. With KLayout
installed it also regenerates every stream from its placement and compares
bytes. Use a fresh output directory for each successful replay.

