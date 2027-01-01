# SG13CMOS5L maximal DRC census · 2026-12-29

The first table records the pre-resize streams. The
[output-stage redraw](#output-stage-redraw) and [tap columns](#tap-columns)
have their own tables and replays.

All 39 standalone cells at `e3184f9` fail the PDK maximal deck. It reports
2,901 violations across five rules. The 47-instance abutted row produces
3,549 markers, including 171 for an additional rule, `pSD.b`. The curated
`sg13cmos5l` deck reports zero on these same inputs. The generated tables
give the count for each cell and rule, the separate row and control results,
the deck hash, tool versions and command. [Counts](maximal-counts.md) ·
[Curated census](README.md)

Upstream 0005-R1 requires each standalone cell to pass both decks when drawn
for that requirement. The remaining catalog cell, `s5l_mux4_1`, has no GDS
(#24). The row tests 46 horizontal adjacencies in the original census order,
including self and mirrored neighbours for the four added cells. This is one
placement experiment relevant to proposed 0005-R2, which also specifies
placements across shared supply rails. [Spec 0005](https://github.com/2AMLogic/sg13g2-stdcells/blob/547ec56dc63aa23b22ad9ee4f619194ba9a3d912/spec/0005-maximal-drc-deck.md) ·
[Row construction](README.md#the-39-cell-row)

KLayout reports markers hierarchically. For example, the two upright
`s5l_mux2_1` instances share the markers in `s5l_mux2_1:r0`, and the
mirrored instance has its own set in `s5l_mux2_1:m90`. The five standalone
rules contribute 3,378 row markers, equal to 2,901 plus one additional set
for each of the four mirrored cells (477). The remaining 171 are `pSD.b`.

## Failing rules and generator work for sg13g2-stdcells

The dispositions below refer to the generator code pinned here at `304a877`.
Every standalone failure concerns geometry inside a cell. [Generator](../vendor/sg13g2-stdcells/layout/gen_layouts.py) ·
[SG13CMOS5L settings](../sg13cmos5l-cells.config.json)

| Rule | Disposition | Geometry and change to evaluate |
|---|---|---|
| `Cnt.f` | Generator code | A 160 nm diffusion contact lies midway between 130 nm gates on 420 nm pitch. The edge clearance is (420 − 160 − 130) / 2 = 65 nm against 110 nm required. The centered pattern needs at least 510 nm gate pitch. The pin uses gate pitch for the routing grid too. Size the columns for contact clearance while placing pins on the 420 nm grid. |
| `M1.c1` | Generator code | Metal1 on a contact can end flush with the cut. The rule requires 50 nm endcap enclosure. Extend the contact landings and check enclosure and clearance to neighbouring nets after routing. |
| `M1.d` | Generator code | The inverter's input A has a merged Metal1 pad of 0.0368 µm² against the 0.09 µm² minimum. The pin enforces metal width and space. It also needs to grow undersized connected polygons wherever they occur. |
| `pSD.i` | Generator setting | The PFET gate needs 300 nm implant enclosure. On the inverter the implant projects 180 nm beyond each end of the channel, set by `sd_enc_activ_nm`. Size for the larger enclosure and check fit together with the tap change below. |
| `pSD.j` | Generator code | The inverter's NFET channel starts at y = 350 nm. Its substrate-tap implant ends at 170 nm, leaving 180 nm of the required 300 nm. The pin ties that implant edge to `n_y0 - sd_enc_activ_nm`. Raising the shared setting to 300 nm alone moves the edge into the tap active band (−200 to +100 nm). Give the tap an independent placement and enclosure. |
| `pSD.b` | Generator code, row only | Each standalone report has zero. At the upright/mirrored XOR seam (x = 357.840 µm), the adjacent implant edges are at 357.750 and 357.930 µm. The 180 nm gap violates the 310 nm space-or-notch rule. The pin uses `psd_space_nm` for internal diffusion breaks. Cell-edge geometry must also let adjacent implants merge or leave the full spacing. |

Upstream's SG13G2 NAND2 pilot added independent routing-grid, contact clearance,
Metal1 enclosure and Metal1 area settings. Its later abutment pilot added a tap
column, independent tap implant enclosure and a cell-width step. These are
specific changes to evaluate for the SG13CMOS5L findings above. Both pilot
records cover SG13G2. [Standalone pilot](https://github.com/2AMLogic/sg13g2-stdcells/blob/547ec56dc63aa23b22ad9ee4f619194ba9a3d912/layout/pilot/RECORD.md) ·
[Abutment pilot](https://github.com/2AMLogic/sg13g2-stdcells/pull/532)

## Broken inverter control

Two 180 nm gaps cut the inverter's Y Metal1 strip at x = 760–920 nm, in
the spaces between its three PMOS drain contacts. The two upper contacts
each retain just a 160 × 160 nm Metal1 square. Both now lack an endcap
and have area 0.0256 µm². The maximal deck's `M1.c1` count rises from
5 to 7 and `M1.d` from 1 to 3. The total rises from 19 to 23. The curated
deck reports zero on both streams. Its rule list (`klt drc --deck sg13cmos5l
--list-rules`) includes Metal1 width and space and excludes contact endcap
enclosure and minimum Metal1 area. The runner requires each targeted count
to increase over the same inverter's baseline. [Control counts](maximal-counts.md#broken-inverter)

## Reproduce

From the repository root, use the standalone KLayout 0.30.12 application
on PATH and `uv`. The KLayout 0.30.14 Python wheel writes the row and
control GDS. If the pinned PDK is already installed by `scripts/setup-env.sh`,
start at the second command block. Otherwise fetch just the self-contained
deck using the revision in [the PDK pin](../../sim/pdk.json).

```bash
pin=$(jq -r .pinned_commit sim/pdk.json)
deck=ihp-sg13cmos5l/libs.tech/klayout/tech/drc/rule_decks/sg13cmos5l_maximal.drc
mkdir -p "pdks/ihp-open-pdk/$(dirname "$deck")"
curl -fsSL "https://raw.githubusercontent.com/IHP-GmbH/IHP-Open-PDK/$pin/$deck" \
  -o "pdks/ihp-open-pdk/$deck"
```

```bash
layout/replay-pre-resize.sh maximal
```

This command runs the original census in a temporary checkout of
`2bcf44d3210eab8cd4dab2e3cf3505882450a7eb` and compares its table to
[`maximal-counts.md`](maximal-counts.md). A shallow clone can fetch the pin
with `git fetch origin 2bcf44d3210eab8cd4dab2e3cf3505882450a7eb`.

The runner uses the same [35 original cells](cells.txt) and [four additions](added.txt)
as the curated census. It keeps the deck's default rule switches and sets two threads. klt
checks the deck SHA-256 and 271 declared categories on each native run. It
reads the KLayout report database to give the violation verdict (exit 3).
`--max-violations 0` omits individual marker coordinates from the JSON
while retaining the full counts. The runner records that verdict and continues. Tool and assertion errors
stop the census. The scratch GDS, JSON reports and per-input `report.lyrdb`
files are under the ignored `layout/drc-lvs/.cache/maximal/`. [Runner](maximal.py)

## Output-stage redraw

On 2026-12-29 the maximal deck reported 13 additional markers on each
redrawn NAND cell. The increase was 39 markers for the 39 standalone cells
and 39 for the 47-instance row. Both runs used the same deck, tool versions,
row placements and broken-inverter control.

| Input | Pre-resize markers | Redraw markers |
|---|---:|---:|
| `s5l_nand3_1` | 54 | 67 |
| `s5l_nand3b_1` | 66 | 79 |
| `s5l_nand4_1` | 84 | 97 |
| Standalone sum | 2,901 | 2,940 |
| Abutted row | 3,549 | 3,588 |

The increases came from `Cnt.f` (+6, +6, +5 in table order), `M1.c1`
(+1, +1, 0) and `pSD.i` (+6, +6, +8). The 36 other standalone cells and
the broken inverter reproduced their original counts. The five standalone
rules contributed 3,417 row markers, including 477 from mirrored cells.
The row also had 171 `pSD.b` markers. The standalone top cells, row digests and per-rule
counts are in the two tables.
[Pre-resize counts](maximal-counts.md) · [Pre-resize GDS](https://github.com/2AMLogic/sg13cmos5l-stdcells/tree/2bcf44d3210eab8cd4dab2e3cf3505882450a7eb/layout/gds) ·
[Redraw counts](maximal-counts-output-stage.md) · [Redrawn GDS](https://github.com/2AMLogic/sg13cmos5l-stdcells/tree/cbe5f73687ff67cd7aa078423c4bddc39814b2c5/layout/gds)

With the [pinned deck installed](#reproduce), run
`layout/replay-pre-resize.sh maximal --output-stage` to replay this table
at `eb9ff9d4668c6e9a0eda3533d15b3f45f6079e21`.

## Tap columns

The 2027-01-01 run used the same deck hash, 271 categories, KLayout
application 0.30.12 and Python wheel 0.30.14. All 39 cells still fail.
The [full table](maximal-counts-tap-column.md) includes every cell, input
digests for the rows and the broken inverter, and the invocation.

| Input | Total | Act.d | Cnt.f | M1.c1 | M1.d | NW.d | pSD.b | pSD.i |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Standalone sum | 2,440 | 2 | 1,225 | 823 | 90 | 0 | 0 | 300 |
| Same 47 placements as December 29 | 2,836 | 2 | 1,415 | 966 | 98 | 7 | 0 | 348 |
| Three occupied rows | 9,988 | 8 | 4,900 | 3,292 | 360 | 4 | 224 | 1,200 |

The standalone sum fell by 500 and the single row by 752. The two new
`Act.d` markers are the substrate ties of `s5l_nor2_1` and `s5l_nor2_2`.
Each has 300 × 370 nm of Activ, or 0.111 µm² against 0.122 µm² required.
The [105 nm tap enclosure](../census.md) gives their implant 510 × 580 nm
(0.2958 µm²), above the 0.25 µm² `pSD.k` minimum. No `pSD.k` or `pSD.j`
markers remain. The row adds `NW.d`, the rule for well spacing to external
N+ Activ. The maximal run and its counts use the PDK's own layer derivations.

The three-row sample uses the [occupied-row writer](flipped.py) with
shift one. Its middle row is flipped and displaced 420 nm relative to the
outer rows. Each row holds 78 instances plus four for padding. This sample
adds `pSD.b` markers. Only the [curated sweep](README.md#occupied-flipped-rows)
covers every overlapping offset. Marker counts are hierarchical.

The [broken-inverter control](maximal-counts-tap-column.md#broken-inverter)
now cuts Y at x = 1180–1340 nm, one site to the right. Both `M1.c1` and
`M1.d` increase. The curated deck still reports zero on that control.

With the [pinned deck installed](#reproduce), compare the generated table
with the committed one.

```bash
uv run --no-project --with "$(jq -r .klt.install_spec layout/toolchain.json)" \
  --with klayout==0.30.14 python layout/drc-lvs/maximal.py
```
