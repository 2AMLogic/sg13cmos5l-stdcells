# DRC and LVS census

One dated section per run of the curated SG13CMOS5L deck, oldest first. Every
verdict below comes from klt 0.10.9 and KLayout 0.30.14 at
[the repository pin](../toolchain.json), and **clean covers only the modelled
rules**: the [DRC coverage](#drc-coverage) and [LVS limits](#lvs-requests-and-limits)
of the first run apply to every report here.

The 2026-12-25 and 2026-12-28 sections report the streams as drawn before
issue #222, with the 1120 nm output PMOS, against the netlists of that date.
The [2026-12-29 section](#2026-12-29--three-cells-redrawn-with-the-1680-nm-output-pmos)
reports the three redrawn NAND cells against the committed netlists; the
other 36 streams are byte-identical in both. The January 1 run uses all
39 new streams and adds [occupied flipped rows](#occupied-flipped-rows).

## 2026-12-25 · 35 cells and one row

The curated SG13CMOS5L deck reported **zero DRC violations** on each of
the 35 committed cells and on one abutted row. **All 35 LVS comparisons
matched** with device combining enabled. Every match carried two
`device.body_unverified` warnings. The separate power connectivity check
was `unchecked` throughout.

This run covers the streams available at `c900585`. Five of the 40 catalog
cells still lacked layouts (#24). The [signoff record](../../manifests/sg13cmos5l-stdcells.signoff.json)
keeps T1 items 3 and 4 `unmet` (`no_evidence`). Issues #25 and #26 cover
all 40 cells.

### Per-cell results

Each verdict links to the complete report. A dash means no violated rule.
The `ng` column marks the 15 cells where the [layout generator draws
different finger counts](../census.md#drawn-finger-counts-against-the-committed-spice)
from the committed SPICE at the same total widths.

| Cell | `ng` differs | DRC | Rule IDs | LVS | Finding types |
|---|---|---|---|---|---|
| `s5l_a21o_1` | yes | [clean](drc/s5l_a21o_1.json) | — | [match](lvs/s5l_a21o_1.json) | device.body_unverified |
| `s5l_a21o_2` | yes | [clean](drc/s5l_a21o_2.json) | — | [match](lvs/s5l_a21o_2.json) | device.body_unverified |
| `s5l_a21oi_1` | yes | [clean](drc/s5l_a21oi_1.json) | — | [match](lvs/s5l_a21oi_1.json) | device.body_unverified |
| `s5l_a21oi_2` | yes | [clean](drc/s5l_a21oi_2.json) | — | [match](lvs/s5l_a21oi_2.json) | device.body_unverified |
| `s5l_a221oi_1` | no | [clean](drc/s5l_a221oi_1.json) | — | [match](lvs/s5l_a221oi_1.json) | device.body_unverified |
| `s5l_a22oi_1` | no | [clean](drc/s5l_a22oi_1.json) | — | [match](lvs/s5l_a22oi_1.json) | device.body_unverified |
| `s5l_and2_1` | yes | [clean](drc/s5l_and2_1.json) | — | [match](lvs/s5l_and2_1.json) | device.body_unverified |
| `s5l_and2_2` | yes | [clean](drc/s5l_and2_2.json) | — | [match](lvs/s5l_and2_2.json) | device.body_unverified |
| `s5l_and3_1` | no | [clean](drc/s5l_and3_1.json) | — | [match](lvs/s5l_and3_1.json) | device.body_unverified |
| `s5l_and3_2` | no | [clean](drc/s5l_and3_2.json) | — | [match](lvs/s5l_and3_2.json) | device.body_unverified |
| `s5l_and4_1` | no | [clean](drc/s5l_and4_1.json) | — | [match](lvs/s5l_and4_1.json) | device.body_unverified |
| `s5l_buf_1` | no | [clean](drc/s5l_buf_1.json) | — | [match](lvs/s5l_buf_1.json) | device.body_unverified |
| `s5l_buf_2` | no | [clean](drc/s5l_buf_2.json) | — | [match](lvs/s5l_buf_2.json) | device.body_unverified |
| `s5l_buf_4` | no | [clean](drc/s5l_buf_4.json) | — | [match](lvs/s5l_buf_4.json) | device.body_unverified |
| `s5l_inv_1` | no | [clean](drc/s5l_inv_1.json) | — | [match](lvs/s5l_inv_1.json) | device.body_unverified |
| `s5l_inv_2` | no | [clean](drc/s5l_inv_2.json) | — | [match](lvs/s5l_inv_2.json) | device.body_unverified |
| `s5l_inv_4` | no | [clean](drc/s5l_inv_4.json) | — | [match](lvs/s5l_inv_4.json) | device.body_unverified |
| `s5l_nand2_1` | yes | [clean](drc/s5l_nand2_1.json) | — | [match](lvs/s5l_nand2_1.json) | device.body_unverified |
| `s5l_nand2_2` | yes | [clean](drc/s5l_nand2_2.json) | — | [match](lvs/s5l_nand2_2.json) | device.body_unverified |
| `s5l_nand2b_1` | yes | [clean](drc/s5l_nand2b_1.json) | — | [match](lvs/s5l_nand2b_1.json) | device.body_unverified |
| `s5l_nand3_1` | no | [clean](drc/s5l_nand3_1.json) | — | [match](lvs/s5l_nand3_1.json) | device.body_unverified |
| `s5l_nand3b_1` | no | [clean](drc/s5l_nand3b_1.json) | — | [match](lvs/s5l_nand3b_1.json) | device.body_unverified |
| `s5l_nand4_1` | no | [clean](drc/s5l_nand4_1.json) | — | [match](lvs/s5l_nand4_1.json) | device.body_unverified |
| `s5l_nor2_1` | yes | [clean](drc/s5l_nor2_1.json) | — | [match](lvs/s5l_nor2_1.json) | device.body_unverified |
| `s5l_nor2_2` | yes | [clean](drc/s5l_nor2_2.json) | — | [match](lvs/s5l_nor2_2.json) | device.body_unverified |
| `s5l_nor2b_1` | yes | [clean](drc/s5l_nor2b_1.json) | — | [match](lvs/s5l_nor2b_1.json) | device.body_unverified |
| `s5l_nor3_1` | no | [clean](drc/s5l_nor3_1.json) | — | [match](lvs/s5l_nor3_1.json) | device.body_unverified |
| `s5l_nor3_2` | no | [clean](drc/s5l_nor3_2.json) | — | [match](lvs/s5l_nor3_2.json) | device.body_unverified |
| `s5l_nor4_1` | no | [clean](drc/s5l_nor4_1.json) | — | [match](lvs/s5l_nor4_1.json) | device.body_unverified |
| `s5l_o21ai_1` | yes | [clean](drc/s5l_o21ai_1.json) | — | [match](lvs/s5l_o21ai_1.json) | device.body_unverified |
| `s5l_or2_1` | yes | [clean](drc/s5l_or2_1.json) | — | [match](lvs/s5l_or2_1.json) | device.body_unverified |
| `s5l_or2_2` | yes | [clean](drc/s5l_or2_2.json) | — | [match](lvs/s5l_or2_2.json) | device.body_unverified |
| `s5l_or3_1` | no | [clean](drc/s5l_or3_1.json) | — | [match](lvs/s5l_or3_1.json) | device.body_unverified |
| `s5l_or3_2` | no | [clean](drc/s5l_or3_2.json) | — | [match](lvs/s5l_or3_2.json) | device.body_unverified |
| `s5l_or4_1` | no | [clean](drc/s5l_or4_1.json) | — | [match](lvs/s5l_or4_1.json) | device.body_unverified |

### DRC coverage

**Clean covers only the modelled rules.** The 35 cells, row and spacing
control have identical coverage. The curated `sg13cmos5l` deck at
`sha256:fabcfa5293acf50dcf62c6212dc74ad5af1a0830143e93a93615b0a19a63690d`
checked 21 rules. These fields come from the [inverter report](drc/s5l_inv_1.json).

- `coverage.layers_in_stream_without_rules` `["8/25"]`
- `coverage.rules_skipped` `["metal1.enclosing.via1.1", "metal2.enclosing.via1.1", "metal2.enclosing.via2.1", "metal2.space.1", "metal2.width.1", "metal3.enclosing.via2.1", "metal3.enclosing.via3.1", "metal3.space.1", "metal3.width.1", "metal4.enclosing.topvia1.1", "metal4.enclosing.via3.1", "metal4.space.1", "metal4.width.1", "topmetal1.enclosing.topvia1.1", "topmetal1.space.1", "topmetal1.width.1", "topvia1.space.1", "topvia1.width.1", "via1.space.1", "via1.width.1", "via2.space.1", "via2.width.1", "via3.space.1", "via3.width.1"]`
- `coverage.deck_scope` `["5.1 NWell", "5.16 Metal1", "5.17 Metaln", "5.19 Via1", "5.20 Vian", "5.21 TopVia1", "5.22 TopMetal1", "5.5 Activ", "5.8 GatPoly", "Via1 upper-landing containment (curated)", "Via2 upper-landing containment (curated)", "Via3 upper-landing containment (curated)"]`

All 24 skipped rules appear in `coverage.inapplicable` with reason
`no_applicable_geometry`. Layer `8/25` carries Metal1 text. The curated
deck covers only part of the PDK rules.

For the [row check](controls/row.json), the runner places each cell once,
unmirrored, in filename order from left to right at y = 0. Each x offset
advances by the Metal1 rail span. The wells overhang the rails, so using
the full bounding box would leave a gap. The row spans 221.76 µm of rail
and tests 34 adjacencies in this order only.

### LVS requests and limits

Every per-cell request uses `engine: klayout`, the `sg13cmos5l` deck on
both sides, the cell name as layout top, `layout.label_layers` set to
`{"metal1": [8, 25]}` and `reference.form: subckt-call` against
[`design/netlists/<cell>.spice`](../../design/netlists). The complete
request `options` for all 35 and the width control are
`{"combine_devices": true}`. Only the four uncombined control reports
below use `{"combine_devices": false}`. Each report echoes the expanded
options including klt defaults.

Combining lets the comparer match parallel extracted fingers to a single
reference device of the same total width. Both MOS classes list
`["L", "W"]` in `device_parameter_coverage[].compared`. Each cell has
zero LVS errors but one warning per MOS class about a synthesized body
net. The reports show one layout pin (`vsubs`) and no top-level pin
anchoring. A match therefore leaves body ties and pin naming unverified.
The reference includes supply nets in the ordinary comparison. With
`subckt-call`, `power_connectivity.status: unchecked` gives no separate
power verification.

### Finger-count controls

**Changing only reference `ng` left every verdict unchanged with both settings.**
Within each pair the layout hash and options are identical. Only the
reference path and hash change in the reports. The inverter starts from
a match at both settings. Its [variant](controls/s5l_inv_1.ng2.spice)
changes `XMP0` from `ng=1` to `ng=2` while the drawing stays at one
finger. The [NAND variant](controls/s5l_nand2_1.ng2.spice) changes
`XMP0` and `XMP1` from 1 to 2 to agree with the drawing.

| Layout and original SPICE | `combine_devices` | Original | Changed `ng` |
|---|---|---|---|
| [s5l_inv_1](../../design/netlists/s5l_inv_1.spice) | true | [match](lvs/s5l_inv_1.json) | [match](controls/s5l_inv_1.ng2.json) |
| [s5l_inv_1](../../design/netlists/s5l_inv_1.spice) | false | [match](controls/s5l_inv_1.uncombined.json) | [match](controls/s5l_inv_1.ng2.uncombined.json) |
| [s5l_nand2_1](../../design/netlists/s5l_nand2_1.spice) | true | [match](lvs/s5l_nand2_1.json) | [match](controls/s5l_nand2_1.ng2.json) |
| [s5l_nand2_1](../../design/netlists/s5l_nand2_1.spice) | false | [mismatch](controls/s5l_nand2_1.uncombined.json) | [mismatch](controls/s5l_nand2_1.ng2.uncombined.json) |

Without combining, both NAND comparisons see eight layout devices against
four reference devices and report four `device.unmerged_fingers` and
twelve `net.unmatched` errors. Correcting the reference finger counts
alone leaves this mismatch intact. With combining, both see four devices
on each side and match. These results concern LVS at this pin. They say
nothing about parasitics or post-layout timing (#29).

### Negative controls

- The [inverter DRC baseline](drc/s5l_inv_1.json) is `clean`. A scratch
  copy adds one 160 nm square on Metal1, 100 nm from Y instead of the
  minimum 180 nm. The [spacing report](controls/spacing.json) records
  exactly one violation of `metal1.space.1`.
- The [inverter LVS baseline](lvs/s5l_inv_1.json) is `match`. Changing
  only `XMN0` width from 740 nm to 940 nm in a scratch reference yields
  [mismatch](controls/width.json) with one `device.property` error on
  `w_um` and three `topology` errors. The layout and options stay fixed.

## 2026-12-28 · four more cells and a 39-cell row

The four streams committed on 2026-12-27 at layout pin `304a877` went
through the same deck, tool and options as the first census. The deck
reported **zero DRC violations** on each and **all four LVS comparisons
matched** with `combine_devices` on, each with the same two
`device.body_unverified` warnings and the same `unchecked` power check. A
new [row check](controls/row39.json) places all 39 committed cells, each of
the four beside itself and beside its own mirror, and reports **zero DRC
violations**. Nothing failed, so nothing is waived. The 2026-12-25 reports
and its row are unchanged byte for byte. `s5l_mux4_1` is still unplaced
(#24), so T1 items 3 and 4 stay `unmet` (#25, #26).

### Per-cell results

Same columns and the same request options as the first census. All four draw
finger counts that differ from the committed SPICE at the same total widths
([layout census](../census.md)) and match with combining enabled. No
uncombined control was run for them.

| Cell | `ng` differs | DRC | Rule IDs | LVS | Finding types |
|---|---|---|---|---|---|
| `s5l_mux2_1` | yes | [clean](drc/s5l_mux2_1.json) | — | [match](lvs/s5l_mux2_1.json) | device.body_unverified |
| `s5l_mux2_2` | yes | [clean](drc/s5l_mux2_2.json) | — | [match](lvs/s5l_mux2_2.json) | device.body_unverified |
| `s5l_xnor2_1` | yes | [clean](drc/s5l_xnor2_1.json) | — | [match](lvs/s5l_xnor2_1.json) | device.body_unverified |
| `s5l_xor2_1` | yes | [clean](drc/s5l_xor2_1.json) | — | [match](lvs/s5l_xor2_1.json) | device.body_unverified |

Each DRC input hash is the committed GDS and each LVS reference hash is the
committed netlist under `design/netlists/`. The four `coverage` blocks equal
the first census's: 21 rules checked, 24 skipped for
`no_applicable_geometry`, layer `8/25` without rules and the same
`deck_scope` ([DRC coverage](#drc-coverage)). The
[LVS requests and limits](#lvs-requests-and-limits) of the first census apply
unchanged: bodies and pin naming remain unverified on these four too.

### The 39-cell row

The [runner](census.py) places the 39 cells once each in filename order at
y = 0, advancing by the Metal1 rail span as before. After each of the four
new cells it places that cell again, then a left-right mirror of it
(KLayout `M90`: a reflection in the vertical axis, so the columns reverse
while VDD and VSS keep their y). The added cells therefore appear as

```text
… | s5l_inv_4 | s5l_mux2_1 | s5l_mux2_1 | s5l_mux2_1 mirrored | s5l_mux2_2 | s5l_mux2_2 | s5l_mux2_2 mirrored | s5l_nand2_1 | …
… | s5l_or4_1 | s5l_xnor2_1 | s5l_xnor2_1 | s5l_xnor2_1 mirrored | s5l_xor2_1 | s5l_xor2_1 | s5l_xor2_1 mirrored
```

Every new cell has a self-adjacency (`X | X`) and an adjacency to a mirrored
neighbour (`X | mirrored X`), and each mirrored instance touches the next
cell. The row has 47 instances, 46 adjacencies and 371.70 µm of rail. A
mirrored instance's origin sits at the right edge of its slot, not the
left, so the runner checks each instance's rails against its slot before
writing the stream. The [report](controls/row39.json) is `clean` with the
first census's coverage. Like the first row, it tests these adjacencies in
this order only.

### Width control

The [`s5l_mux2_1` LVS baseline](lvs/s5l_mux2_1.json) is `match`. Changing
only `XMN0` width from 740 nm to 940 nm in a scratch reference yields
[mismatch](controls/s5l_mux2_1.width.json) with one `device.property` error
on `w_um` (0.74 against 0.94) and three `topology` errors. The layout hash
and options are those of the baseline. This repeats the first census's
inverter control on a new cell: here too the comparison reports a changed
width as `mismatch`.

## 2026-12-29 · three cells redrawn with the 1680 nm output PMOS

Issue #222 moved the layout pin to `855f7a27` and redrew `s5l_nand3_1`,
`s5l_nand3b_1` and `s5l_nand4_1` through the generator with the output PMOS
of [decision record 0008](../../spec/decision-records/0008-item-5-margin-gap.md):
each of the ten devices is two 840 nm fingers, as the committed SPICE has
drawn them since #219. The cells keep their widths (4620, 6300 and 11340 nm
of rail) and their gate columns; the other 36 streams are byte-identical to
the 2026-12-28 section's. This section's reports live under
[`output-stage/`](output-stage/); the two sections above are unchanged.

The streams went through the same deck, tool and options as the first
census. The deck reported **zero DRC violations** on each of the three and
on both rows, the 35-cell row and the 39-cell row, rebuilt from the
committed streams. **All three LVS comparisons matched** their committed
netlists with `combine_devices` on, each with the same two
`device.body_unverified` warnings and the same `unchecked` power check as
every other cell. Nothing failed, so nothing is waived. `s5l_mux4_1` is
still unplaced (#24), so T1 items 3 and 4 stay `unmet` (#25, #26).

### Per-cell results

Same columns and the same request options as the first census. `ng` differs
is `no` on all three: the layouts now draw every device with the committed
finger count, the ten sized PMOS at `ng=2` and the `s5l_nand3b_1` input
inverter at `ng=1`.

| Cell | `ng` differs | DRC | Rule IDs | LVS | Finding types |
|---|---|---|---|---|---|
| `s5l_nand3_1` | no | [clean](output-stage/drc/s5l_nand3_1.json) | — | [match](output-stage/lvs/s5l_nand3_1.json) | device.body_unverified |
| `s5l_nand3b_1` | no | [clean](output-stage/drc/s5l_nand3b_1.json) | — | [match](output-stage/lvs/s5l_nand3b_1.json) | device.body_unverified |
| `s5l_nand4_1` | no | [clean](output-stage/drc/s5l_nand4_1.json) | — | [match](output-stage/lvs/s5l_nand4_1.json) | device.body_unverified |

Each DRC input hash is the committed GDS and each LVS reference hash is the
committed netlist under `design/netlists/`. The `coverage` blocks equal the
first census's: 21 rules checked, 24 skipped for `no_applicable_geometry`,
layer `8/25` without rules and the same `deck_scope`
([DRC coverage](#drc-coverage)), deck
`sha256:fabcfa5293acf50dcf62c6212dc74ad5af1a0830143e93a93615b0a19a63690d`.
The [LVS requests and limits](#lvs-requests-and-limits) of the first census
apply unchanged: `L` and `W` are compared, `ng` is not, and bodies and pin
naming remain unverified. The three comparisons see 6, 8 and 8 devices on
each side, all matched, with zero errors.

### The rows

The [35-cell row](output-stage/controls/row.json) and the
[39-cell row](output-stage/controls/row39.json) are the same placements as
before, built from the committed streams, so each of the three cells stands
once between its neighbours (`s5l_nand2b_1 | s5l_nand3_1 | s5l_nand3b_1 |
s5l_nand4_1 | s5l_nor2_1`). Both are `clean` with the first census's
coverage. Their input hashes differ from the earlier rows' because three
streams differ; the earlier reports stay as they were.

### Widths alone did not place

The override widens a device and `keep_fingers` keeps its fold. Without the
key the engine folds each sized PMOS to the largest `ng` on its gate net,
the NMOS stack's, and the fold needs more than the one channel track the
row allows: `s5l_nand3_1` reports `nets ['Y', 'n1', 'n2'] need 3 channel
tracks, config allows 1`, and the two others `need 4` (sg13g2-stdcells#530).
The config carries the key, and `layout/tests/test_gen_layouts.py` holds
the three refusals and the drawn fingers to it.

## 2027-01-01 · tap columns

All 39 [redrawn cells](../census.md) passed the curated deck individually,
in the [35-instance row](tap-column/controls/row.json) and in the
[47-instance row](tap-column/controls/row39.json). All 39 LVS comparisons
matched the committed netlists with device combining. The same
[coverage](#drc-coverage) and [LVS limits](#lvs-requests-and-limits) apply.
Each comparison has two `device.body_unverified` warnings and leaves power
connectivity `unchecked`. [Supply ERC and controls](../erc/README.md#tap-columns)

| Cell | `ng` differs | DRC | Rule IDs | LVS | Finding types |
|---|---|---|---|---|---|
| `s5l_a21o_1` | yes | [clean](tap-column/drc/s5l_a21o_1.json) | — | [match](tap-column/lvs/s5l_a21o_1.json) | device.body_unverified |
| `s5l_a21o_2` | yes | [clean](tap-column/drc/s5l_a21o_2.json) | — | [match](tap-column/lvs/s5l_a21o_2.json) | device.body_unverified |
| `s5l_a21oi_1` | yes | [clean](tap-column/drc/s5l_a21oi_1.json) | — | [match](tap-column/lvs/s5l_a21oi_1.json) | device.body_unverified |
| `s5l_a21oi_2` | yes | [clean](tap-column/drc/s5l_a21oi_2.json) | — | [match](tap-column/lvs/s5l_a21oi_2.json) | device.body_unverified |
| `s5l_a221oi_1` | no | [clean](tap-column/drc/s5l_a221oi_1.json) | — | [match](tap-column/lvs/s5l_a221oi_1.json) | device.body_unverified |
| `s5l_a22oi_1` | no | [clean](tap-column/drc/s5l_a22oi_1.json) | — | [match](tap-column/lvs/s5l_a22oi_1.json) | device.body_unverified |
| `s5l_and2_1` | yes | [clean](tap-column/drc/s5l_and2_1.json) | — | [match](tap-column/lvs/s5l_and2_1.json) | device.body_unverified |
| `s5l_and2_2` | yes | [clean](tap-column/drc/s5l_and2_2.json) | — | [match](tap-column/lvs/s5l_and2_2.json) | device.body_unverified |
| `s5l_and3_1` | no | [clean](tap-column/drc/s5l_and3_1.json) | — | [match](tap-column/lvs/s5l_and3_1.json) | device.body_unverified |
| `s5l_and3_2` | no | [clean](tap-column/drc/s5l_and3_2.json) | — | [match](tap-column/lvs/s5l_and3_2.json) | device.body_unverified |
| `s5l_and4_1` | no | [clean](tap-column/drc/s5l_and4_1.json) | — | [match](tap-column/lvs/s5l_and4_1.json) | device.body_unverified |
| `s5l_buf_1` | no | [clean](tap-column/drc/s5l_buf_1.json) | — | [match](tap-column/lvs/s5l_buf_1.json) | device.body_unverified |
| `s5l_buf_2` | no | [clean](tap-column/drc/s5l_buf_2.json) | — | [match](tap-column/lvs/s5l_buf_2.json) | device.body_unverified |
| `s5l_buf_4` | no | [clean](tap-column/drc/s5l_buf_4.json) | — | [match](tap-column/lvs/s5l_buf_4.json) | device.body_unverified |
| `s5l_inv_1` | no | [clean](tap-column/drc/s5l_inv_1.json) | — | [match](tap-column/lvs/s5l_inv_1.json) | device.body_unverified |
| `s5l_inv_2` | no | [clean](tap-column/drc/s5l_inv_2.json) | — | [match](tap-column/lvs/s5l_inv_2.json) | device.body_unverified |
| `s5l_inv_4` | no | [clean](tap-column/drc/s5l_inv_4.json) | — | [match](tap-column/lvs/s5l_inv_4.json) | device.body_unverified |
| `s5l_mux2_1` | yes | [clean](tap-column/drc/s5l_mux2_1.json) | — | [match](tap-column/lvs/s5l_mux2_1.json) | device.body_unverified |
| `s5l_mux2_2` | yes | [clean](tap-column/drc/s5l_mux2_2.json) | — | [match](tap-column/lvs/s5l_mux2_2.json) | device.body_unverified |
| `s5l_nand2_1` | yes | [clean](tap-column/drc/s5l_nand2_1.json) | — | [match](tap-column/lvs/s5l_nand2_1.json) | device.body_unverified |
| `s5l_nand2_2` | yes | [clean](tap-column/drc/s5l_nand2_2.json) | — | [match](tap-column/lvs/s5l_nand2_2.json) | device.body_unverified |
| `s5l_nand2b_1` | yes | [clean](tap-column/drc/s5l_nand2b_1.json) | — | [match](tap-column/lvs/s5l_nand2b_1.json) | device.body_unverified |
| `s5l_nand3_1` | no | [clean](tap-column/drc/s5l_nand3_1.json) | — | [match](tap-column/lvs/s5l_nand3_1.json) | device.body_unverified |
| `s5l_nand3b_1` | no | [clean](tap-column/drc/s5l_nand3b_1.json) | — | [match](tap-column/lvs/s5l_nand3b_1.json) | device.body_unverified |
| `s5l_nand4_1` | no | [clean](tap-column/drc/s5l_nand4_1.json) | — | [match](tap-column/lvs/s5l_nand4_1.json) | device.body_unverified |
| `s5l_nor2_1` | yes | [clean](tap-column/drc/s5l_nor2_1.json) | — | [match](tap-column/lvs/s5l_nor2_1.json) | device.body_unverified |
| `s5l_nor2_2` | yes | [clean](tap-column/drc/s5l_nor2_2.json) | — | [match](tap-column/lvs/s5l_nor2_2.json) | device.body_unverified |
| `s5l_nor2b_1` | yes | [clean](tap-column/drc/s5l_nor2b_1.json) | — | [match](tap-column/lvs/s5l_nor2b_1.json) | device.body_unverified |
| `s5l_nor3_1` | no | [clean](tap-column/drc/s5l_nor3_1.json) | — | [match](tap-column/lvs/s5l_nor3_1.json) | device.body_unverified |
| `s5l_nor3_2` | no | [clean](tap-column/drc/s5l_nor3_2.json) | — | [match](tap-column/lvs/s5l_nor3_2.json) | device.body_unverified |
| `s5l_nor4_1` | no | [clean](tap-column/drc/s5l_nor4_1.json) | — | [match](tap-column/lvs/s5l_nor4_1.json) | device.body_unverified |
| `s5l_o21ai_1` | yes | [clean](tap-column/drc/s5l_o21ai_1.json) | — | [match](tap-column/lvs/s5l_o21ai_1.json) | device.body_unverified |
| `s5l_or2_1` | yes | [clean](tap-column/drc/s5l_or2_1.json) | — | [match](tap-column/lvs/s5l_or2_1.json) | device.body_unverified |
| `s5l_or2_2` | yes | [clean](tap-column/drc/s5l_or2_2.json) | — | [match](tap-column/lvs/s5l_or2_2.json) | device.body_unverified |
| `s5l_or3_1` | no | [clean](tap-column/drc/s5l_or3_1.json) | — | [match](tap-column/lvs/s5l_or3_1.json) | device.body_unverified |
| `s5l_or3_2` | no | [clean](tap-column/drc/s5l_or3_2.json) | — | [match](tap-column/lvs/s5l_or3_2.json) | device.body_unverified |
| `s5l_or4_1` | no | [clean](tap-column/drc/s5l_or4_1.json) | — | [match](tap-column/lvs/s5l_or4_1.json) | device.body_unverified |
| `s5l_xnor2_1` | yes | [clean](tap-column/drc/s5l_xnor2_1.json) | — | [match](tap-column/lvs/s5l_xnor2_1.json) | device.body_unverified |
| `s5l_xor2_1` | yes | [clean](tap-column/drc/s5l_xor2_1.json) | — | [match](tap-column/lvs/s5l_xor2_1.json) | device.body_unverified |

### Occupied flipped rows

All 415,896 expected placements passed the curated deck. The sweep
checked 115 sheets of the redrawn cells and 108 of the control.

[The sweep](flipped.py) places both left-right orientations of every cell
in one period, in filename order. Even rows use N and FN (R0 and MY).
Odd rows use FS and S (MX and R180) and shift through every site in the
period. Each odd row faces VDD below and VSS above. All rows extend with
whole cells more than one maximum cell width past both ends of the period.
There are no gaps inside a row. This keeps even a one-site overlap surrounded
by occupied sites.

For an upright cell of width `a` and a flipped cell of width `b` in sites,
the flipped left edge relative to the upright one can range from `1 − b`
through `a − 1`. Each offset occurs at one shift modulo the period. The
expected count is the sum of `a + b − 1` over 39 × 39 ordered pairs,
including self pairs, times four horizontal orientation combinations per
rail. The runner reads the GDS back, checks rail positions, padding,
orientations and contiguity, and compares the two observed sets of tuples
against that enumeration. It counts each tuple once per rail after klt
has checked the sheet.

| Streams | Shifts | Expected across both rails | Checked VDD | Checked VSS | `activ.space.1` | `nwell.enclosing.pactiv.1` |
|---|---:|---:|---:|---:|---:|---:|
| [`eb9ff9d` control](tap-column/control.json) | 1,294 | 391,560 | 195,780 | 195,780 | 1,580,451 | 5,016 |
| [Tap columns](tap-column/flipped.json) | 1,372 | 415,896 | 207,948 | 207,948 | 0 | 0 |

Marker counts cover entire sheets, including the padding. One placement
can cause several markers. Each report preserves the input hashes,
tool and deck provenance, coverage, and the per-sheet stream hashes and
rule counts. The [control streams](../../flow/routed/records/20261231-8d1ba95/inputs/layout/gds/)
match the GDS at `eb9ff9d` byte for byte. The [PDK maximal deck](maximal.md#tap-columns)
is a separate check. **The routed blocks are DRC clean once filled.** Empty
sites break the N-well rules; [`layout/fill/`](../fill/controls/controls.json)
isolates each one on two cells, and the three filled blocks pass the deck in the
[January 1 verification](../../flow/routed/verification/20270101-22e3d6c/RECORD.md).

## Reproduce

From the repository root, run the published census with Git, Python 3 and `uv`.
No PDK checkout is needed.

```bash
layout/drc-lvs/run.sh
```

The [runner](run.sh) creates a temporary detached worktree at
`2bcf44d3210eab8cd4dab2e3cf3505882450a7eb`, which contains the 39 GDS
files, pre-resize SPICE references and original census runner. This keeps the
input paths in the klt reports reproducible. It compares the regenerated
`drc/`, `lvs/` and `controls/` directories byte for byte with the published
files in this checkout. A shallow clone needs the pinned commit locally
(`git fetch origin 2bcf44d3210eab8cd4dab2e3cf3505882450a7eb`).

Run the following command to compare the **current** GDS and SPICE.

```bash
layout/drc-lvs/run.sh --current
```

Each run prints its own output directory under `layout/drc-lvs/.cache/current-*/`,
including the row streams and control references. To replay the
[2026-12-29 section](#2026-12-29--three-cells-redrawn-with-the-1680-nm-output-pmos)
in a temporary checkout of `eb9ff9d`, run

```bash
layout/drc-lvs/run.sh --output-stage
```

It compares the three cell pairs and both row reports byte for byte with
`output-stage/`. Each invocation uses a private scratch directory (the runner
refuses a `--out` directory that already holds files). Run
`python3 -I layout/drc-lvs/test_parallel_replay.py` to exercise two
simultaneous comparisons.

All runs use the [35 cell names](cells.txt) in their original abutment
order and the [four added names](added.txt) in filename order. They use klt
0.10.9 from [the repository pin](../toolchain.json) and KLayout 0.30.14.
Exit 3 from klt records a `violations` or `mismatch` verdict and the census
continues. Tool errors stop the run.

To check the published reports, both tables, row placements and controlled
pairs offline, run `python3 -I layout/drc-lvs/test_census.py`. The first two
sections use the GDS and SPICE checksums from the historical revision in
[`pre-resize.sha256`](pre-resize.sha256). The historical replay also compares
that file with the original inputs and the two generated width controls.
The December 29 offline checks use the clocked snapshot and the unchanged
netlists. Fetch `eb9ff9d4668c6e9a0eda3533d15b3f45f6079e21` if the historical
replay needs that revision.

For January 1, run the standalone comparisons and both single rows,
then the two sweeps. The latter split the shifts into sheets of up to
12 shifts (25 rows). Adjust `--jobs` for local CPU capacity. Each output
must be a new file.

```bash
layout/drc-lvs/run.sh --tap-column
spec=$(jq -r .klt.install_spec layout/toolchain.json)
out=$(mktemp -d)
for name in control flipped; do
    flags=()
    if [[ $name == control ]]; then flags+=(--control); fi
    uv run --no-project --with "$spec" --with klayout==0.30.14 python layout/drc-lvs/flipped.py \
        "${flags[@]}" --jobs 8 --out "$out/$name.json"
    cmp "layout/drc-lvs/tap-column/$name.json" "$out/$name.json"
done
```

For a faster replay, run `uv run --no-project --with klayout==0.30.14 python -I layout/drc-lvs/test_flipped.py`.
It rebuilds each sheet, compares its hash with the DRC input and checks
its placement coverage. Without KLayout the offline tests check the
reported counts, source hashes, LEF widths and phase ranges.
