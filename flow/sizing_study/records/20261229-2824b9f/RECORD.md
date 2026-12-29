# Unit-width study record (issue #359)

Written by `flow/sizing_study/run_study.py`; `study.json` is the machine-readable copy. Every delay is
**simulated** (TT, 1.20 V, 25 C characterization; pre-route static timing) and every ratio is a
**preliminary synthesis result**, not measured. Unit widths are written NMOS/PMOS in nm;
740/1120 is the committed sizing. Layouts here are placement and LEF only: **no DRC, LVS or
extraction was run on the resized cells.** No committed cell view, config value or spec row changed.

## Common cell subsets

Every ratio names one set. A set holds the cells that place at all of its pairs.
**Set C is the width comparison**: one denominator across all four pairs. A and B are supplementary;
ratios from different sets are not comparable with each other.

- **Set C** (pairs 740/1120, 500/800, 370/560, 300/450), 5 cells: and2_1, and2_2, buf_1, buf_2, inv_2.
- **Set A** (pairs 740/1120, 500/800, 370/560), 7 cells: and2_1, and2_2, buf_1, buf_2, buf_4, inv_2, inv_4.
- **Set B** (pairs 740/1120, 370/560, 300/450), 6 cells: and2_1, and2_2, buf_1, buf_2, inv_2, nor2_2.

Each set includes only cells that place and have timing at all of its pairs.

**Missing timing**

- 500/800: nand2_1, nand2_2.
  The batch fleet refused launches for nand2_1, nand2_2 at its capacity limits.
- 370/560: inv_1, nand2_1, nand2_2, nor2_1, nor2b_1, nor3_2.
  The batch fleet refused launches for inv_1, nand2_1, nand2_2, nor2_1, nor2b_1, nor3_2 at its capacity limits.
- 300/450: buf_4, inv_4, nor2_1, or2_2.
  The batch fleet refused launches for buf_4, inv_4, nor2_1, or2_2 at its capacity limits.

- Set C would hold 9 cells by placement: and2_1, and2_2, buf_1, buf_2, buf_4, inv_1, inv_2, inv_4, nand2_1.
- Set A would hold 11 cells by placement: and2_1, and2_2, buf_1, buf_2, buf_4, inv_1, inv_2, inv_4, nand2_1, nand2_2, nor3_2.
- Set B would hold 13 cells by placement: and2_1, and2_2, buf_1, buf_2, buf_4, inv_1, inv_2, inv_4, nand2_1, nor2_1, nor2_2, nor2b_1, or2_2.

## Placement and cell width

Width in um (row height 3.36 um); `—` is a refusal, quoted below. PDK is the counterpart's LEF width
(its row height is 3.78 um, so area ratio = width ratio x 3.36 / 3.78).

| Cell | 740/1120 | 500/800 | 370/560 | 300/450 | PDK |
|---|---|---|---|---|---|
| a21o_1 | 7.56 | — | — | — | 3.36 |
| a21o_2 | 7.98 | — | — | — | 3.84 |
| a21oi_1 | 5.88 | — | — | — | 2.40 |
| a21oi_2 | 8.40 | — | 5.88 | — | 3.84 |
| a22oi_1 | 7.98 | — | — | — | 2.88 |
| a221oi_1 | 9.66 | — | — | — | 3.84 |
| and2_1 | 5.46 | 3.36 | 3.36 | 3.36 | 2.40 |
| and2_2 | 5.88 | 3.78 | 3.36 | 3.36 | 2.88 |
| and3_1 | 6.30 | — | — | — | 3.36 |
| and3_2 | 6.72 | — | — | — | 3.36 |
| and4_1 | 13.02 | — | — | — | 3.84 |
| buf_1 | 1.68 | 1.68 | 2.94 | 1.68 | 1.92 |
| buf_2 | 3.36 | 3.36 | 2.94 | 2.94 | 2.40 |
| buf_4 | 4.62 | 4.62 | 3.36 | 3.36 | 3.84 |
| inv_1 | 1.26 | 1.26 | 1.26 | 1.26 | 1.44 |
| inv_2 | 1.68 | 1.68 | 1.26 | 1.26 | 1.92 |
| inv_4 | 2.52 | 2.52 | 1.68 | 1.68 | 2.88 |
| mux2_1 | 11.76 | — | — | — | 4.80 |
| mux2_2 | 12.18 | — | — | — | 5.28 |
| mux4_1 | — | — | — | — | 10.08 |
| nand2_1 | 3.78 | 1.68 | 1.68 | 1.68 | 1.92 |
| nand2_2 | 5.46 | 3.78 | 3.78 | — | 2.88 |
| nand2b_1 | 5.46 | — | — | — | 2.40 |
| nand3_1 | 4.62 | — | — | 3.36 | 2.40 |
| nand3b_1 | 6.30 | — | — | — | 3.36 |
| nand4_1 | 11.34 | — | — | — | 2.88 |
| nor2_1 | 3.78 | — | 2.94 | 2.94 | 1.92 |
| nor2_2 | 5.46 | — | 3.78 | 3.78 | 2.88 |
| nor2b_1 | 5.46 | — | 3.36 | 3.36 | 2.40 |
| nor3_1 | 4.62 | — | — | — | 2.40 |
| nor3_2 | 10.92 | 8.40 | 4.62 | — | 4.32 |
| nor4_1 | 11.34 | 11.34 | — | — | 2.88 |
| o21ai_1 | 5.88 | — | — | — | 2.40 |
| or2_1 | 5.46 | — | — | 3.36 | 2.40 |
| or2_2 | 5.88 | — | 3.36 | 3.36 | 2.88 |
| or3_1 | 6.30 | — | — | — | 3.36 |
| or3_2 | 6.72 | — | — | — | 3.84 |
| or4_1 | 13.02 | 13.02 | — | — | 3.84 |
| xnor2_1 | 12.18 | — | — | — | 3.84 |
| xor2_1 | 13.86 | — | — | — | 3.84 |
| **cells placing** | 39 | 13 | 16 | 15 | 40 |

### Refusals (the generator's diagnostic, verbatim)

**740/1120**

```
PlaceError: cell 's5l_mux4_1': nets ['X', 'n1', 'n10', 'n11', 'n2', 'n3', 'n4', 'n5', 'n6', 'n7', 'n8', 'n9', 'S0_b', 'S1_b', 'X_i'] need 15 channel tracks, config allows 1
```

**500/800**

```
PlaceError: cell 's5l_a21o_1': nets ['n1', 'n2', 'X_i'] need 3 channel tracks, config allows 1
PlaceError: cell 's5l_a21o_2': nets ['n1', 'n2', 'X_i'] need 3 channel tracks, config allows 1
PlaceError: cell 's5l_a21oi_1': nets ['Y', 'n1', 'n2'] need 3 channel tracks, config allows 1
PlaceError: cell 's5l_a21oi_2': nets ['Y', 'n1', 'n2'] need 3 channel tracks, config allows 1
PlaceError: cell 's5l_a22oi_1': nets ['Y', 'n1', 'n2', 'n3'] need 4 channel tracks, config allows 1
PlaceError: cell 's5l_a221oi_1': nets ['Y', 'n1', 'n2', 'n3', 'n4'] need 5 channel tracks, config allows 1
PlaceError: cell 's5l_and3_1': nets ['n1', 'n2', 'X_i'] need 3 channel tracks, config allows 1
PlaceError: cell 's5l_and3_2': nets ['n1', 'n2', 'X_i'] need 3 channel tracks, config allows 1
PlaceError: cell 's5l_and4_1': nets ['n1', 'n2', 'n3', 'X_i'] need 4 channel tracks, config allows 1
PlaceError: cell 's5l_mux2_1': gate net S drives adjacent devices whose NMOS and PMOS finger counts differ; the shared poly bridge needs full-height stripes
PlaceError: cell 's5l_mux2_2': gate net S drives adjacent devices whose NMOS and PMOS finger counts differ; the shared poly bridge needs full-height stripes
PlaceError: cell 's5l_mux4_1': nets ['X', 'n1', 'n10', 'n11', 'n2', 'n3', 'n4', 'n5', 'n6', 'n7', 'n8', 'n9', 'S0_b', 'S1_b', 'X_i'] need 15 channel tracks, config allows 1
PlaceError: cell 's5l_nand2b_1': nets ['Y', 'A_N_b'] need 2 channel tracks, config allows 1
PlaceError: cell 's5l_nand3_1': nets ['Y', 'n1', 'n2'] need 3 channel tracks, config allows 1
PlaceError: cell 's5l_nand3b_1': nets ['Y', 'n1', 'n2', 'A_N_b'] need 4 channel tracks, config allows 1
PlaceError: cell 's5l_nand4_1': nets ['Y', 'n1', 'n2', 'n3'] need 4 channel tracks, config allows 1
PlaceError: cell 's5l_nor2_1': nets ['Y', 'n1'] need 2 channel tracks, config allows 1
PlaceError: cell 's5l_nor2_2': nets ['Y', 'n1'] need 2 channel tracks, config allows 1
PlaceError: cell 's5l_nor2b_1': nets ['Y', 'n1', 'B_N_b'] need 3 channel tracks, config allows 1
PlaceError: cell 's5l_nor3_1': nets ['Y', 'n1', 'n2'] need 3 channel tracks, config allows 1
PlaceError: cell 's5l_o21ai_1': nets ['Y', 'n1', 'n2'] need 3 channel tracks, config allows 1
PlaceError: cell 's5l_or2_1': nets ['n1', 'X_i'] need 2 channel tracks, config allows 1
PlaceError: cell 's5l_or2_2': nets ['n1', 'X_i'] need 2 channel tracks, config allows 1
PlaceError: cell 's5l_or3_1': nets ['n1', 'n2', 'X_i'] need 3 channel tracks, config allows 1
PlaceError: cell 's5l_or3_2': nets ['n1', 'n2', 'X_i'] need 3 channel tracks, config allows 1
PlaceError: cell 's5l_xnor2_1': gate net B drives adjacent devices whose NMOS and PMOS finger counts differ; the shared poly bridge needs full-height stripes
PlaceError: cell 's5l_xor2_1': gate net A drives adjacent devices whose NMOS and PMOS finger counts differ; the shared poly bridge needs full-height stripes
```

**370/560**

```
PlaceError: cell 's5l_a21o_1': nets ['n2', 'X_i'] need 2 channel tracks, config allows 1
PlaceError: cell 's5l_a21o_2': NMOS strip height profile [740, 740, 370, 740] nm notches over columns 2..2, leaving an opening of 120 nm in activ between the taller runs, under the 210 nm activ.space minimum (space-or-notch rule); the short device is NMOS on gate B1 (1 finger of 370 nm)
PlaceError: cell 's5l_a21oi_1': nets ['Y', 'n2'] need 2 channel tracks, config allows 1
PlaceError: cell 's5l_a22oi_1': nets ['Y', 'n3'] need 2 channel tracks, config allows 1
PlaceError: cell 's5l_a221oi_1': nets ['Y', 'n1', 'n2', 'n3', 'n4'] need 5 channel tracks, config allows 1
PlaceError: cell 's5l_and3_1': nets ['n1', 'n2', 'X_i'] need 3 channel tracks, config allows 1
PlaceError: cell 's5l_and3_2': nets ['n1', 'n2', 'X_i'] need 3 channel tracks, config allows 1
PlaceError: cell 's5l_and4_1': nets ['n1', 'n2', 'n3', 'X_i'] need 4 channel tracks, config allows 1
PlaceError: cell 's5l_mux2_1': nets ['n3', 'S_b', 'X_i'] need 3 channel tracks, config allows 1
PlaceError: cell 's5l_mux2_2': nets ['n3', 'S_b', 'X_i'] need 3 channel tracks, config allows 1
PlaceError: cell 's5l_mux4_1': nets ['X', 'n1', 'n10', 'n11', 'n2', 'n3', 'n4', 'n5', 'n6', 'n7', 'n8', 'n9', 'S0_b', 'S1_b', 'X_i'] need 15 channel tracks, config allows 1
PlaceError: cell 's5l_nand2b_1': nets ['Y', 'A_N_b'] need 2 channel tracks, config allows 1
PlaceError: cell 's5l_nand3_1': nets ['Y', 'n1', 'n2'] need 3 channel tracks, config allows 1
PlaceError: cell 's5l_nand3b_1': nets ['Y', 'n1', 'n2', 'A_N_b'] need 4 channel tracks, config allows 1
PlaceError: cell 's5l_nand4_1': nets ['Y', 'n1', 'n2', 'n3'] need 4 channel tracks, config allows 1
PlaceError: cell 's5l_nor3_1': nets ['Y', 'n1', 'n2'] need 3 channel tracks, config allows 1
PlaceError: cell 's5l_nor4_1': nets ['Y', 'n1', 'n2', 'n3'] need 4 channel tracks, config allows 1
PlaceError: cell 's5l_o21ai_1': nets ['Y', 'n1'] need 2 channel tracks, config allows 1
PlaceError: cell 's5l_or2_1': no Metal1-clean spot for the gate contact of B on a grid point (neighbouring stubs/tracks in the way)
PlaceError: cell 's5l_or3_1': nets ['n1', 'n2', 'X_i'] need 3 channel tracks, config allows 1
PlaceError: cell 's5l_or3_2': nets ['n1', 'n2', 'X_i'] need 3 channel tracks, config allows 1
PlaceError: cell 's5l_or4_1': nets ['n1', 'n2', 'n3', 'X_i'] need 4 channel tracks, config allows 1
PlaceError: cell 's5l_xnor2_1': nets ['Y', 'n1', 'n3', 'A_b', 'B_b'] need 5 channel tracks, config allows 1
PlaceError: cell 's5l_xor2_1': gate net A drives the columns of devices that are not adjacent in the gate order; only side-by-side devices are joined (by a poly bridge), a Metal1 join would cross other nets' stubs
```

**300/450**

```
PlaceError: cell 's5l_a21o_1': nets ['n2', 'X_i'] need 2 channel tracks, config allows 1
PlaceError: cell 's5l_a21o_2': NMOS strip height profile [600, 600, 300, 600] nm notches over columns 2..2, leaving an opening of 120 nm in activ between the taller runs, under the 210 nm activ.space minimum (space-or-notch rule); the short device is NMOS on gate B1 (1 finger of 300 nm)
PlaceError: cell 's5l_a21oi_1': nets ['Y', 'n2'] need 2 channel tracks, config allows 1
PlaceError: cell 's5l_a21oi_2': nets ['Y', 'n1', 'n2'] need 3 channel tracks, config allows 1
PlaceError: cell 's5l_a22oi_1': nets ['Y', 'n3'] need 2 channel tracks, config allows 1
PlaceError: cell 's5l_a221oi_1': nets ['Y', 'n1', 'n2', 'n3', 'n4'] need 5 channel tracks, config allows 1
PlaceError: cell 's5l_and3_1': no Metal1-clean spot for the gate contact of B on a grid point (neighbouring stubs/tracks in the way)
PlaceError: cell 's5l_and3_2': no Metal1-clean spot for the gate contact of B on a grid point (neighbouring stubs/tracks in the way)
PlaceError: cell 's5l_and4_1': nets ['n1', 'n2', 'n3', 'X_i'] need 4 channel tracks, config allows 1
PlaceError: cell 's5l_mux2_1': nets ['n3', 'S_b', 'X_i'] need 3 channel tracks, config allows 1
PlaceError: cell 's5l_mux2_2': nets ['n3', 'S_b', 'X_i'] need 3 channel tracks, config allows 1
PlaceError: cell 's5l_mux4_1': nets ['X', 'n1', 'n10', 'n11', 'n2', 'n3', 'n4', 'n5', 'n6', 'n7', 'n8', 'n9', 'S0_b', 'S1_b', 'X_i'] need 15 channel tracks, config allows 1
PlaceError: cell 's5l_nand2_2': nets ['Y', 'n1'] need 2 channel tracks, config allows 1
PlaceError: cell 's5l_nand2b_1': nets ['Y', 'A_N_b'] need 2 channel tracks, config allows 1
PlaceError: cell 's5l_nand3b_1': nets ['Y', 'A_N_b'] need 2 channel tracks, config allows 1
PlaceError: cell 's5l_nand4_1': nets ['Y', 'n1', 'n2', 'n3'] need 4 channel tracks, config allows 1
PlaceError: cell 's5l_nor3_1': nets ['Y', 'n1', 'n2'] need 3 channel tracks, config allows 1
PlaceError: cell 's5l_nor3_2': nets ['Y', 'n1', 'n2'] need 3 channel tracks, config allows 1
PlaceError: cell 's5l_nor4_1': nets ['Y', 'n1', 'n2', 'n3'] need 4 channel tracks, config allows 1
PlaceError: cell 's5l_o21ai_1': nets ['Y', 'n1'] need 2 channel tracks, config allows 1
PlaceError: cell 's5l_or3_1': nets ['n1', 'n2', 'X_i'] need 3 channel tracks, config allows 1
PlaceError: cell 's5l_or3_2': nets ['n1', 'n2', 'X_i'] need 3 channel tracks, config allows 1
PlaceError: cell 's5l_or4_1': nets ['n1', 'n2', 'n3', 'X_i'] need 4 channel tracks, config allows 1
PlaceError: cell 's5l_xnor2_1': nets ['Y', 'n1', 'n3', 'A_b', 'B_b'] need 5 channel tracks, config allows 1
PlaceError: cell 's5l_xor2_1': gate net A drives the columns of devices that are not adjacent in the gate order; only side-by-side devices are joined (by a poly bridge), a Metal1 join would cross other nets' stubs
```

## Liberty sources

Each pair's `tt.lib` is a `klt characterize` run on the batch fleet at TT of the netlists beside it.
`study.json` binds each to the digests of its request and per-cell netlists, and `check` regenerates
both from the widths. Those digests were recorded from the record's files after the runs; the fleet's
own input manifests were not kept.
**Exception: 740/1120** uses the committed record `sim/characterize/records/s5l_tt_1p20v_25c.lib`. Its netlists are
byte-identical to this study's at that pair (`prepare` asserts it).
The fresh run's 11 cells are kept in `tt.fresh-partial.lib` and agree with
the committed record at 1568 delay points to within 0.0 ns.

## Netlist against layout finger counts

Characterized netlists come from the design generator, areas from the placed layout, which folds some
parallel devices into more fingers. Total widths agree; only `ng` differs. Listed per pair, subset cells only.

- **740/1120**: `and2_1` (P gate A 1→2, P gate B 1→2); `and2_2` (P gate A 1→2, P gate B 1→2); `nor2_2` (N gate A 2→4, N gate B 2→4).
- **500/800**: `and2_2` (N gate X_i 1→2); `buf_2` (N gate X_i 1→2); `buf_4` (N gate X_i 2→4, N gate A 1→2); `inv_2` (N gate A 1→2); `inv_4` (N gate A 2→4).
- **370/560**: `nor2_2` (N gate A 1→2, N gate B 1→2).
- **300/450**: `nor2_2` (N gate A 1→2, N gate B 1→2).

## Results, subset against subset

Numerator: this library's set at the pair. Denominator: the PDK cells that are the counterparts of the
same set. Mapping, constraints and timing are those of `flow/benchmark/config.json`.

| Set | Design | Pair | Area (um2) | PDK area | Area ratio | ≤1.20x | ≤1.00x | Delay (ns) | PDK delay | Delay ratio |
|---|---|---|---|---|---|---|---|---|---|---|
| C | add16 | 740/1120 | 3000.2 | 2086.6 | 1.4379x | no | no | 3.155 | 3.705 | 0.8516x |
| C | add16 | 500/800 | 2139.4 | 2086.6 | 1.0253x | yes | no | 3.339 | 3.705 | 0.9012x |
| C | add16 | 370/560 | 1948.9 | 2086.6 | 0.934x | yes | yes | 3.491 | 3.705 | 0.9422x |
| C | add16 | 300/450 | 1948.9 | 2086.6 | 0.934x | yes | yes | 3.543 | 3.705 | 0.9563x |
| C | ctrl | 740/1120 | 1587.6 | 1039.7 | 1.5271x | no | no | 0.943 | 1.096 | 0.8604x |
| C | ctrl | 500/800 | 1100.7 | 1039.7 | 1.0588x | yes | no | 1.019 | 1.096 | 0.9297x |
| C | ctrl | 370/560 | 1020.3 | 1039.7 | 0.9814x | yes | yes | 1.081 | 1.096 | 0.9863x |
| C | ctrl | 300/450 | 1020.3 | 1039.7 | 0.9814x | yes | yes | 1.12 | 1.096 | 1.0219x |
| C | mult8x8 | 740/1120 | 10886.0 | 7348.3 | 1.4814x | no | no | 3.509 | 4.122 | 0.8513x |
| C | mult8x8 | 500/800 | 7654.3 | 7348.3 | 1.0416x | yes | no | 3.714 | 4.122 | 0.901x |
| C | mult8x8 | 370/560 | 7033.4 | 7348.3 | 0.9571x | yes | yes | 3.87 | 4.122 | 0.9389x |
| C | mult8x8 | 300/450 | 7033.4 | 7348.3 | 0.9571x | yes | yes | 3.921 | 4.122 | 0.9512x |
| A | add16 | 740/1120 | 3000.2 | 2086.6 | 1.4379x | no | no | 3.155 | 3.705 | 0.8516x |
| A | add16 | 500/800 | 2139.4 | 2086.6 | 1.0253x | yes | no | 3.339 | 3.705 | 0.9012x |
| A | add16 | 370/560 | 1948.9 | 2086.6 | 0.934x | yes | yes | 3.491 | 3.705 | 0.9422x |
| A | ctrl | 740/1120 | 1587.6 | 1039.7 | 1.5271x | no | no | 0.943 | 1.096 | 0.8604x |
| A | ctrl | 500/800 | 1100.7 | 1039.7 | 1.0588x | yes | no | 1.019 | 1.096 | 0.9297x |
| A | ctrl | 370/560 | 1020.3 | 1039.7 | 0.9814x | yes | yes | 1.081 | 1.096 | 0.9863x |
| A | mult8x8 | 740/1120 | 10886.0 | 7348.3 | 1.4814x | no | no | 3.509 | 4.122 | 0.8513x |
| A | mult8x8 | 500/800 | 7654.3 | 7348.3 | 1.0416x | yes | no | 3.714 | 4.122 | 0.901x |
| A | mult8x8 | 370/560 | 7033.4 | 7348.3 | 0.9571x | yes | yes | 3.87 | 4.122 | 0.9389x |
| B | add16 | 740/1120 | 2218.4 | 1313.6 | 1.6888x | no | no | 2.162 | 2.549 | 0.8482x |
| B | add16 | 370/560 | 1490.2 | 1313.6 | 1.1344x | yes | no | 2.35 | 2.549 | 0.9219x |
| B | add16 | 300/450 | 1490.2 | 1313.6 | 1.1344x | yes | no | 2.373 | 2.549 | 0.931x |
| B | ctrl | 740/1120 | 1257.4 | 742.1 | 1.6944x | no | no | 0.756 | 0.897 | 0.8428x |
| B | ctrl | 370/560 | 819.9 | 742.1 | 1.1049x | yes | no | 0.843 | 0.897 | 0.9398x |
| B | ctrl | 300/450 | 819.9 | 742.1 | 1.1049x | yes | no | 0.863 | 0.897 | 0.9621x |
| B | mult8x8 | 740/1120 | 8678.9 | 5013.2 | 1.7312x | no | no | 2.419 | 2.877 | 0.8408x |
| B | mult8x8 | 370/560 | 5769.0 | 5013.2 | 1.1508x | yes | no | 2.614 | 2.877 | 0.9086x |
| B | mult8x8 | 300/450 | 5769.0 | 5013.2 | 1.1508x | yes | no | 2.638 | 2.877 | 0.9169x |

## Cell delay and the timing-margin bound (TT only)

Over the set's cells. "Delay against today" is the geometric mean, over arcs, of the table delay at the
benchmark's input slew and output load divided by the delay at 740/1120. The worst point is over
the whole 7 x 7 grid, against the 2.5074 ns bound of decision record 0005. That row is graded at
every ratified corner; FF and SS were not run here.

| Set | Pair | Arcs | Delay against today | Worst grid delay (ns) | Arc | Points over the bound |
|---|---|---|---|---|---|---|
| C | 740/1120 | 14 | 1.0x | 1.371 | s5l_inv_2 Y<-A rise | 0 |
| C | 500/800 | 14 | 1.169x | 1.6256 | s5l_inv_2 Y<-A rise | 0 |
| C | 370/560 | 14 | 1.38x | 1.9634 | s5l_buf_1 X<-A rise | 0 |
| C | 300/450 | 14 | 1.543x | 2.3494 | s5l_buf_1 X<-A rise | 0 |
| A | 740/1120 | 18 | 1.0x | 1.371 | s5l_inv_2 Y<-A rise | 0 |
| A | 500/800 | 18 | 1.157x | 1.6256 | s5l_inv_2 Y<-A rise | 0 |
| A | 370/560 | 18 | 1.353x | 1.9634 | s5l_buf_1 X<-A rise | 0 |
| B | 740/1120 | 18 | 1.0x | 1.371 | s5l_inv_2 Y<-A rise | 0 |
| B | 370/560 | 18 | 1.38x | 1.9634 | s5l_buf_1 X<-A rise | 0 |
| B | 300/450 | 18 | 1.546x | 2.3494 | s5l_buf_1 X<-A rise | 0 |

## Does this extend to the full library?

Check of how well a subset stands for the library: every set includes today's sizing, whose full 39-cell
ratio is known (`flow/benchmark/records/20261228-0770e09`).

| Design | Full library, 740/1120 | Set C, 740/1120 | Set A, 740/1120 | Set B, 740/1120 |
|---|---|---|---|---|
| add16 | 2.0619x | 1.4379x | 1.4379x | 1.6888x |
| ctrl | 2.0741x | 1.5271x | 1.5271x | 1.6944x |
| mult8x8 | 2.2617x | 1.4814x | 1.4814x | 1.7312x |

Cells that do not place have no area, so no ratio here is a full-library ratio at a smaller size.
The reading of these tables is in `spec/decision-records/0014-unit-device-width.md`.
