# Supply and body-tie ERC · 2026-12-28

The December 28 reports below use the [pre-resize inputs](https://github.com/2AMLogic/sg13cmos5l-stdcells/tree/2bcf44d3210eab8cd4dab2e3cf3505882450a7eb/layout/gds).
The [December 29 redraw](#output-stage-redraw) and [January 1 tap columns](#tap-columns)
have separate reports and replay commands.

`klt erc` at klt 0.10.9 gives `erc_status` `clean` on each of the 39
committed cells: both supplies resolve to one labelled island, every
n-well holds a tap that reaches VDD, the substrate holds a tap that
reaches VSS, no gate floats and the two supplies do not meet through the
substrate. On the 39-cell abutted row both rails stay one island across
all 38 abutments and the merged well is tied, but the row reports
`violations`: four `erc.missing_tie` findings, each on a 20 nm strip of
substrate that the spec's substrate model clips off above the shorter
wells. Two row controls show those strips are the model, not the layout.

This is the first electrical evidence on items 2–4 since the
[DRC and LVS census](../drc-lvs/README.md), whose LVS matches left every
body connection unresolved. It covers the 39 streams in `layout/gds/`
(`s5l_mux4_1` remains unplaced, #24) and changes no signoff grade; item
11 stays `unmet` pending the full library (#32).

## Spec

[`sg13cmos5l-supply.json`](sg13cmos5l-supply.json) is run as
`klt erc <gds> <spec> --top <cell> --deck sg13cmos5l --findings-only
--omit-antenna-tables --format json`.

- **Stackup**: `gatpoly` 5/0 is the gate role with `active_layer` 1/0;
  `metal1` 8/0 carries the pin names on 8/25; `cont` 6/0 joins poly and
  tap diffusion to Metal1. Diffusion is deliberately not a conductor:
  a source/drain shape is one drawn region under the gate, so declaring
  it would short every transistor's source to its drain.
- **Supplies**: `VDD` and `VSS`, `kind: supply`. Each owns `metal1` in
  its rail track and declares the channel between the rails
  (`y` 0.22–3.14 µm, from `rail_width_nm` and `row_height_nm`) as
  expected unlabelled conductor, because that is where the config puts
  the Metal1-only signal routing. An unlabelled island is excluded only
  whole, so a severed rail stub in a track still gates
  `erc.unlabelled_conductor`.
- **Ties**: `nwell_tie` requires an `Activ & nSD` tap inside each merged
  NWell (31/0) reaching VDD through a Cont; `substrate_tie` requires an
  `Activ & pSD` tap in each merged region of the top-cell extent minus
  NWell reaching VSS. The implant is what tells a tap from the
  oppositely doped source/drain in the same region, so neither tie is
  degenerate and both land in `erc_coverage.checked`.
- **Substrate continuity assumption**: no cell draws `nBuLay` (32/0),
  the deck's `substrate_isolation` layer, so the deck derives one shared
  p-substrate body (`vsubs`) that the VSS taps reach, while every n-well
  is its own drawn well body reached by VDD. `erc.supply_short.substrate`
  is evaluated from that, not asserted (`checked_by_assertion` is
  `[]`); it reports nothing because VDD reaches only the well.

## Per-run results

The verdict is `erc_status`; `status` is `not_checked` on every clean run
because SG13CMOS5L has no antenna table in klt and the runs are
findings-only, and `violations` wherever there is a finding, so the exit
code is `4` or `3` and says nothing about connectivity. Labelled islands are `nets[].matched_islands`.
Unlabelled islands are the raw `nets[].unlabelled_islands` on each
supply's owned role and what survives the channel carve-out; VDD and VSS
measure the same islands because both own `metal1`.

| Run | ERC | Gates | VDD / VSS labelled islands | Unlabelled islands raw → gated | `nwell_tie` | `substrate_tie` | Missing ties | Findings |
|---|---|---|---|---|---|---|---|---|
| `s5l_a21o_1` | [clean](cells/s5l_a21o_1.json) | 4 | 1 / 1 | 2 → 0 | checked | checked | 0 | — |
| `s5l_a21o_2` | [clean](cells/s5l_a21o_2.json) | 4 | 1 / 1 | 2 → 0 | checked | checked | 0 | — |
| `s5l_a21oi_1` | [clean](cells/s5l_a21oi_1.json) | 3 | 1 / 1 | 2 → 0 | checked | checked | 0 | — |
| `s5l_a21oi_2` | [clean](cells/s5l_a21oi_2.json) | 3 | 1 / 1 | 2 → 0 | checked | checked | 0 | — |
| `s5l_a221oi_1` | [clean](cells/s5l_a221oi_1.json) | 5 | 1 / 1 | 4 → 0 | checked | checked | 0 | — |
| `s5l_a22oi_1` | [clean](cells/s5l_a22oi_1.json) | 4 | 1 / 1 | 3 → 0 | checked | checked | 0 | — |
| `s5l_and2_1` | [clean](cells/s5l_and2_1.json) | 3 | 1 / 1 | 1 → 0 | checked | checked | 0 | — |
| `s5l_and2_2` | [clean](cells/s5l_and2_2.json) | 3 | 1 / 1 | 1 → 0 | checked | checked | 0 | — |
| `s5l_and3_1` | [clean](cells/s5l_and3_1.json) | 4 | 1 / 1 | 2 → 0 | checked | checked | 0 | — |
| `s5l_and3_2` | [clean](cells/s5l_and3_2.json) | 4 | 1 / 1 | 2 → 0 | checked | checked | 0 | — |
| `s5l_and4_1` | [clean](cells/s5l_and4_1.json) | 5 | 1 / 1 | 3 → 0 | checked | checked | 0 | — |
| `s5l_buf_1` | [clean](cells/s5l_buf_1.json) | 2 | 1 / 1 | 0 → 0 | checked | checked | 0 | — |
| `s5l_buf_2` | [clean](cells/s5l_buf_2.json) | 2 | 1 / 1 | 0 → 0 | checked | checked | 0 | — |
| `s5l_buf_4` | [clean](cells/s5l_buf_4.json) | 2 | 1 / 1 | 0 → 0 | checked | checked | 0 | — |
| `s5l_inv_1` | [clean](cells/s5l_inv_1.json) | 1 | 1 / 1 | 0 → 0 | checked | checked | 0 | — |
| `s5l_inv_2` | [clean](cells/s5l_inv_2.json) | 1 | 1 / 1 | 0 → 0 | checked | checked | 0 | — |
| `s5l_inv_4` | [clean](cells/s5l_inv_4.json) | 1 | 1 / 1 | 0 → 0 | checked | checked | 0 | — |
| `s5l_mux2_1` | [clean](cells/s5l_mux2_1.json) | 5 | 1 / 1 | 3 → 0 | checked | checked | 0 | — |
| `s5l_mux2_2` | [clean](cells/s5l_mux2_2.json) | 5 | 1 / 1 | 3 → 0 | checked | checked | 0 | — |
| `s5l_nand2_1` | [clean](cells/s5l_nand2_1.json) | 2 | 1 / 1 | 1 → 0 | checked | checked | 0 | — |
| `s5l_nand2_2` | [clean](cells/s5l_nand2_2.json) | 2 | 1 / 1 | 1 → 0 | checked | checked | 0 | — |
| `s5l_nand2b_1` | [clean](cells/s5l_nand2b_1.json) | 3 | 1 / 1 | 1 → 0 | checked | checked | 0 | — |
| `s5l_nand3_1` | [clean](cells/s5l_nand3_1.json) | 3 | 1 / 1 | 2 → 0 | checked | checked | 0 | — |
| `s5l_nand3b_1` | [clean](cells/s5l_nand3b_1.json) | 4 | 1 / 1 | 2 → 0 | checked | checked | 0 | — |
| `s5l_nand4_1` | [clean](cells/s5l_nand4_1.json) | 4 | 1 / 1 | 3 → 0 | checked | checked | 0 | — |
| `s5l_nor2_1` | [clean](cells/s5l_nor2_1.json) | 2 | 1 / 1 | 1 → 0 | checked | checked | 0 | — |
| `s5l_nor2_2` | [clean](cells/s5l_nor2_2.json) | 2 | 1 / 1 | 1 → 0 | checked | checked | 0 | — |
| `s5l_nor2b_1` | [clean](cells/s5l_nor2b_1.json) | 3 | 1 / 1 | 1 → 0 | checked | checked | 0 | — |
| `s5l_nor3_1` | [clean](cells/s5l_nor3_1.json) | 3 | 1 / 1 | 2 → 0 | checked | checked | 0 | — |
| `s5l_nor3_2` | [clean](cells/s5l_nor3_2.json) | 3 | 1 / 1 | 2 → 0 | checked | checked | 0 | — |
| `s5l_nor4_1` | [clean](cells/s5l_nor4_1.json) | 4 | 1 / 1 | 3 → 0 | checked | checked | 0 | — |
| `s5l_o21ai_1` | [clean](cells/s5l_o21ai_1.json) | 3 | 1 / 1 | 2 → 0 | checked | checked | 0 | — |
| `s5l_or2_1` | [clean](cells/s5l_or2_1.json) | 3 | 1 / 1 | 1 → 0 | checked | checked | 0 | — |
| `s5l_or2_2` | [clean](cells/s5l_or2_2.json) | 3 | 1 / 1 | 1 → 0 | checked | checked | 0 | — |
| `s5l_or3_1` | [clean](cells/s5l_or3_1.json) | 4 | 1 / 1 | 2 → 0 | checked | checked | 0 | — |
| `s5l_or3_2` | [clean](cells/s5l_or3_2.json) | 4 | 1 / 1 | 2 → 0 | checked | checked | 0 | — |
| `s5l_or4_1` | [clean](cells/s5l_or4_1.json) | 5 | 1 / 1 | 3 → 0 | checked | checked | 0 | — |
| `s5l_xnor2_1` | [clean](cells/s5l_xnor2_1.json) | 4 | 1 / 1 | 3 → 0 | checked | checked | 0 | — |
| `s5l_xor2_1` | [clean](cells/s5l_xor2_1.json) | 5 | 1 / 1 | 3 → 0 | checked | checked | 0 | — |
| `row` | [violations](row.json) | 127 | 1 / 1 | 67 → 0 | checked | checked | 4 | `erc.missing_tie` ×4 |

**The row.** The runner places each of the 39 cells once, unmirrored, in
the [cell list](cells.txt) order (sorted file names) from left to right at
y = 0, advancing each x offset by the Metal1 rail span. The
[DRC census row](../drc-lvs/README.md#the-39-cell-row) adds a second copy
and a mirrored copy of each of the four newer cells for 47 instances.
The ERC row has 271.74 µm of rail, 38 adjacencies, one merged well
`(-40,1600)–(271780,3840)` nm and one substrate body. The row sums the
cells: 127 gate nets, 244 labels
(`provenance.label_layers[].label_text_count` `244`) and 67 unlabelled
bars, each equal to the per-cell totals. Every cell carries its own VDD
and VSS text, so the rails are labelled 39 times over and
`matched_islands: 1` on each is a genuine continuity result across every
abutment, not the single-label bound below.

## Coverage: what ran, what did not

From `erc_coverage` (identical `checked`, `skipped` and `inapplicable` on
all 40 runs apart from the gate ids):

- **Checked** — `erc.floating_gate` on every gate net; `erc.net_connectivity`
  for VDD and VSS (`erc.unconnected_net`, `erc.supply_short`,
  `erc.unlabelled_conductor` all key off the same declaration);
  `erc.supply_short.substrate` (the deck-derived body pass);
  `erc.missing_tie` for `nwell_tie` and `substrate_tie`.
  `missing_tie_checked` is `true` everywhere, so a zero missing-tie count
  on the cells is a checked pass.
- **Skipped** — nothing: `erc_coverage.skipped` is `[]` on all 40 runs. No
  tie was degenerate and no requested check failed to run.
- **Inapplicable** — nothing in the connectivity scope.
- **By assertion** — `checked_by_well_assertion` names `substrate_tie`,
  whose region comes from the complement rule rather than a drawn layer;
  `checked_by_assertion` is `[]`.
- **Not checked, by design** — the antenna scope (`coverage.checked` is
  `[]`, every level skipped `findings_only`): SG13CMOS5L has no
  antenna-ratio table in klt and no antenna question was asked.
- **Disclosed** — `layers_in_stream_without_declaration` is `[]`: every
  drawn layer is named by the spec.

## Explaining the findings

### The 67 unlabelled bars are signal routing, not rail fragments

Both supplies own `metal1`, and 33 cells carry Metal1 that no label
reaches: 67 single-shape bars, 160 nm tall, between y = 470 and 2890 nm.
None touches a rail track (`y ≤ 220` or `y ≥ 3140` nm). Two pieces of
evidence classify them:

- **Position and shape** come from the [ungated row
  control](controls/row.ungated.json): without the channel carve-out it
  reports all 67 with their boxes, every one `floating`, on `metal1`,
  wholly inside the channel.
- **Connectivity** comes from device extraction. The runner probes the
  centre of each of those 67 boxes, translated back into its source cell,
  with `klt extract` and the Metal1 labels enabled. [Every probe](controls/row.bar-nets.json)
  resolves to an internal net: it has device terminals, `pin` is `false`
  and it carries no label. These are internal signal routing, not rail
  fragments.

For example, the bar at (2.10, 0.89) µm in `s5l_nand2_1` is the anonymous
junction between the A and B NMOS devices (four device terminals), which
the reference netlist calls `n1`. ERC reports such a net as `floating`
because diffusion is not a conductor in the stackup (see Spec).

With the carve-out, every cell reports `unlabelled_islands` equal to
`unlabelled_allowed_islands` and the row `67 / 67`. It is why the six cells
without such bars (`buf` ×3, `inv` ×3) and the other 33 all read `clean`;
the issue's scratch run, which declared `roles` without the carve-out,
flagged those same 33.

### The four row strips are the substrate model, not the layout

Seven wells reach y = 3840 nm and the other 32 stop at 3820 nm. The
substrate is the top-cell extent minus NWell. The row's extent runs from
y = −400 to 3840 nm (4240 nm tall), so the 32 shorter wells each leave a 20 nm strip above
them, cut off from the tapped substrate below by the well spanning the
full cell width. Adjacent strips merge into the four findings, over
`s5l_a21o_1`–`s5l_a21oi_2`, `s5l_a22oi_1`–`s5l_nor2b_1`,
`s5l_o21ai_1`–`s5l_or2_2` and `s5l_xnor2_1`–`s5l_xor2_1`. No cell shows
it: a cell's extent ends at its own well top. This is the clipping the
klt erc documentation describes under "A row boundary that clips the
substrate complement": the n-well is shallow and the p-substrate
continues beneath it, so the strip is the tapped body, but a plan-view
complement cannot see under the well. The [enclosing-substrate
control](controls/row.enclosing-substrate.json) asserts the substrate
as rectangles covering the row extent enlarged by 1 µm on every side
minus the wells (20 boxes, derived from the row geometry by the runner),
which joins each strip to the body around the well ends. On the same
row stream it reports `erc_status` `clean`: no findings, both ties in
`checked`, `uncovered_tap_fraction` `0.0` and
`extent_uncovered_fraction` `0.510778` (the wells). The committed row
report keeps the derived substrate so the verdict of record carries the
finding and this explanation rather than a caller's boxes.

## Controls

Both cell controls change only the stream: the spec hash equals the
intact [`s5l_inv_1`](cells/s5l_inv_1.json) run's, the input hash differs,
and `erc_coverage` is identical, so the same checks ran.

| Control | Change to `s5l_inv_1` | ERC | Finding |
|---|---|---|---|
| intact | — | [clean](cells/s5l_inv_1.json) | none |
| [no well tap](controls/s5l_inv_1.no-well-tap.json) | both Cont above y = 3300 nm erased | violations | `erc.missing_tie` on VDD, `nwell_tie`, "well/tub tap is not connected to declared net 'VDD'" |
| [cut VDD rail](controls/s5l_inv_1.cut-vdd.json) | Metal1 removed across x = 1050–1150, y = 3100–3600 nm | violations | `erc.unlabelled_conductor` on VDD and on VSS, island `(1150,3140)–(1260,3580)` nm, `floating` |

- **Missing well tap.** The tap diffusion is still drawn and the well is
  still there; with its two contacts gone it no longer reaches Metal1, so
  `nwell_tie` reports the well `(-40,1600)–(1300,3820)` nm and the body
  pass no longer names the well as reached by VDD. The substrate tie still
  passes; the intact run has no `erc.missing_tie`.
- **Cut VDD rail.** The right end of the rail keeps no label (the VDD
  text sits at x = 420 nm), so VDD still resolves to one labelled island
  and `erc.unconnected_net` stays silent; the orphan lies in the rail
  track, outside the channel carve-out, so `erc.unlabelled_conductor`
  fires with `unlabelled_islands: 1` and `unlabelled_allowed_islands: 0`.
  It is reported once per claimant of `metal1`, which is why VSS carries
  the same finding. The intact run measures no unlabelled island.

## Body nets in the LVS reports

The census LVS reports warn `device.body_unverified` for the NMOS
(against the deck-synthesized `vsubs`) and the PMOS (against an anonymous
well net) on every cell. The pinned deck *does* derive the taps these
cells draw (`tap_nplus` 7/0 inside NWell, `tap_pplus` 14/0 outside) and
a body resolves to the net that names the tap's conductor — but the
census request supplies `layout.label_layers: {"metal1": [8, 25]}`, and
the deck's label roles are zero-indexed by metal level: `metal0` is
Metal1, the level `contact` lands on, and `metal1` is Metal2, which no
cell draws. Metal1's label role stayed at the deck default `Metal1.pin`
8/2, so no 8/25 text was read, no net was named, and the bodies could not
resolve. Two requests on `s5l_inv_1` that differ only in that role name
settle it: [`metal0`](controls/lvs/metal0.json) reads the labels, gives
`body_verification` `verified`, four layout pins (A, VDD, VSS, Y) and no
warning; [`metal1`](controls/lvs/metal1.json) reproduces the census
report exactly — `unverified`, two warnings, `vsubs` the only layout pin.
Both `match`; `combine_devices` is `true` as in the census. The corrected
request verifies the inverter's body nets. All 39 census reports,
including the four added in #350, use `metal1` and report both body
warnings. The silent acceptance of the ineffective
override is reported upstream as
[klayout-tools#11715](https://github.com/2AMLogic/klayout-tools/issues/11715).

## Limits

- **Single-label cells.** Per cell, `erc.unconnected_net` counts one
  labelled island because each cell labels each supply once; it cannot
  see a severed rail on its own. The rail check on the cells is
  `erc.unlabelled_conductor` over the rail tracks, which the cut control
  demonstrates. The row, labelled in every cell, has both.
- **The channel carve-out.** An orphaned supply strap inside the
  channel would be excluded with the signal bars; only orphans in the
  rail tracks gate. The well-tap contacts sit directly under the rail, so
  the tie checks are unaffected.
- **What ERC does not model.** No device recognition, so a tap that
  reaches VDD through a signal net by mistake would still tie the well;
  no tap-to-device spacing (`klt tap-distance`); no rail resistance
  (`klt power`); no DRC. Those stay with LVS, the DRC census and later
  items.
- **Row evidence.** The row stream and the control streams are recreated
  in this directory's ignored `.cache/`; their reports record the input
  and spec by hash (`file.path` is `null`) and replay by re-running
  `run.sh` and diffing. Each of the 39 cell reports replays with
  `klt erc --check <report> --rerun`; without `--rerun`, `--check` only
  compares the input, spec and deck hashes.

## Reproduce

[`run.sh`](run.sh) recreates this evidence from the root of a clean
checkout of this revision with Python 3 and `uv` installed, without
installing klt on the host or fetching a PDK:

```bash
layout/erc/run.sh
git diff --exit-code -- layout/erc
```

The [runner](erc.py) takes klt 0.10.9 from [the repository
pin](../toolchain.json), which now lists `erc` among the required
commands, and uses the KLayout 0.30.14 wheel. No PDK checkout is needed.
It writes the unedited JSON output of `klt erc` and `klt lvs`, condenses
the `klt extract` probes into
[`row.bar-nets.json`](controls/row.bar-nets.json), keeps
reports from exit 3 (`violations` or `mismatch`) and 4 (findings-only),
and continues to the next case; tool errors stop the run. The scratch
GDS, spec variants and the row are rebuilt in `.cache/`. The offline
[test](test_erc.py) checks every committed report against the committed
GDS, spec, pin and this table without klt.

## Output-stage redraw

On 2026-12-29 the three redrawn NAND cells each passed ERC with zero
findings. The 39-cell row again had four `erc.missing_tie` findings on the
same substrate strips. Both runs used the same supply spec and deck.
[Redrawn GDS inputs](https://github.com/2AMLogic/sg13cmos5l-stdcells/tree/cbe5f73687ff67cd7aa078423c4bddc39814b2c5/layout/gds)

| Input | December 28 | December 29 |
|---|---|---|
| NAND3 | [clean](cells/s5l_nand3_1.json) | [clean](output-stage/cells/s5l_nand3_1.json) |
| NAND3B | [clean](cells/s5l_nand3b_1.json) | [clean](output-stage/cells/s5l_nand3b_1.json) |
| NAND4 | [clean](cells/s5l_nand4_1.json) | [clean](output-stage/cells/s5l_nand4_1.json) |
| Row | [4 findings](row.json) | [4 findings](output-stage/row.json) |
| Ungated row | [6 findings](controls/row.ungated.json) | [6 findings](output-stage/controls/row.ungated.json) |
| Enclosing substrate | [clean](controls/row.enclosing-substrate.json) | [clean](output-stage/controls/row.enclosing-substrate.json) |
| Extracted bar nets | [67 bars](controls/row.bar-nets.json) | [67 bars](output-stage/controls/row.bar-nets.json) |

The wells of NAND3 and NAND4 start at y = 1880 nm after the redraw,
up from 1600 nm. In the enclosing-substrate control the
`extent_uncovered_fraction` changed from 0.510778 to 0.505849. Extraction
assigned different anonymous net names to bars in NAND3B and NAND4.

Run `layout/erc/run.sh --output-stage` to replay all 47 published reports
in a temporary checkout of `eb9ff9d4668c6e9a0eda3533d15b3f45f6079e21`. The seven linked redraw
records supply the changed bytes. The other 40 use the original files.
The run then compares the original and redraw reports in your checkout
with the replayed revision and fails if any byte differs.
Run `layout/erc/run.sh` to replay December 28 in a temporary checkout of
`2bcf44d3210eab8cd4dab2e3cf3505882450a7eb`. In a shallow clone, fetch that
revision with `git fetch origin 2bcf44d3210eab8cd4dab2e3cf3505882450a7eb`.

## Tap columns

On 2027-01-01, the [39 cells](tap-column/cells/) and [abutted row](tap-column/row.json)
each reported **one `erc.missing_tie`** under the unchanged supply spec.
Every finding names VSS and lies at y = 3360–3580 nm. The well ends at
the VDD centreline. Metal1 continues 220 nm higher, so the bounding box
used for the substrate complement includes a strip above the well. Clipping
at the sides isolates that strip from the substrate below the well. The
tap contacts now sit beside the devices in the first site. Both supplies
resolve to one labelled island each, with no floating gates or supply shorts.

The [standalone controls](tap-column/controls/enclosing-substrate/) and
[row control](tap-column/controls/row.enclosing-substrate.json) use the
same GDS and extend the substrate model 1 µm past the bounding box on
all sides, subtracting the drawn wells. All 40 give `erc_status` `clean`
with zero uncovered tap area. This isolates the clipping effect. The
controls assume substrate continuity beyond the cell or row. They do
not establish power delivery on a block.

| Additional control | Result with the new streams |
|---|---|
| [Remove the inverter's three well contacts](tap-column/controls/s5l_inv_1.no-well-tap.json) | A separate missing VDD tie inside the well, alongside the VSS strip |
| [Cut VDD](tap-column/controls/s5l_inv_1.cut-vdd.json) | Both Metal1 claimants report the orphan at x = 1570–1680 nm |
| [Remove the channel exclusion](tap-column/controls/row.ungated.json) | Both claimants flag the 67 bars in the 127-gate row, alongside the VSS strip |
| [Extract the bars](tap-column/controls/row.bar-nets.json) | 67 probes resolve, with input digests for each cell |
| [Inverter LVS with `metal0`](tap-column/controls/lvs/metal0.json) and [`metal1`](tap-column/controls/lvs/metal1.json) | Both match. Only `metal0` maps the label layer to the physical Metal1 and reports bodies verified. Both leave the separate power check unchecked. |

Run `layout/erc/run.sh --tap-column` to regenerate and compare the 86
reports. Run `python3 -I layout/erc/test_erc.py` for the offline checks.
