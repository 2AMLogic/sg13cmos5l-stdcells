# Comparative post-synthesis benchmark (issue #518)

Record written by `flow/benchmark/run_benchmark.py`; `benchmark.json` is the machine-readable
copy of everything below. Tools: openroad 26Q3-1510-g6cb3f2b704, yosys 0.67+post.
Configuration: `flow/sizing_study/records/20261229-2824b9f/bench/B_740x1120.config.json` (sha256 `e78dbd78915f2158d057f68e845efa877b38c910c8c49f9d6ccc36c39d64f3bb`; the copy that ran is `config.json`).

## Setup

- PDK variant `ihp-sg13cmos5l`, installed version `f7bca32694fe3d58be0cc7d9df4b9f5db7161a14`; required commit `f7bca32694fe3d58be0cc7d9df4b9f5db7161a14` verified.
- Its baseline Liberty: `libs.ref/sg13cmos5l_stdcell/lib/sg13cmos5l_stdcell_typ_1p20V_25C.lib` (in the installed variant; sha256 `34163f3e7de9f854afac57332ba06f1739b78e7ac35660a8a5ddd39c570124ad`); cell LEF: `libs.ref/sg13cmos5l_stdcell/lef/sg13cmos5l_stdcell.lef` (in the installed variant; sha256 `c47c436758ae87288324aa1f5a84fcc8faf813bf19df1a400b32258fff4e1219`);
  technology LEF: `libs.ref/sg13cmos5l_stdcell/lef/sg13cmos5l_tech.lef` (in the installed variant; sha256 `3edd5a1ad31e8307be537d0d1b85c3258fefeb21aac04aaa476e4f72de4cffd5`); `synth_exclude.cells`: `libs.tech/librelane/sg13cmos5l_stdcell/synth_exclude.cells` (in the installed variant; sha256 `2f54a4f8fb71ca60c1655aed4704874819a7e27c2b87ef1b0c28e9805a6e1f14`).
- Area mode `lef`: macro width x height from the leg's LEF (um2), for ABC's genlib costs and for every count x area figure; the Liberty `area` is not read.
- Selection: single-output combinational cells (no ff, latch or statetable group) whose output `function` is a Boolean expression naming every input pin and nothing else, not matched by `exclude_patterns`, not listed in `synth_exclude`, on the leg's `allowlist` when it names one, and -- in LEF area mode -- with a LEF macro of positive SIZE dimensions.
- Synthesis: yosys: synth -noabc, then ABC's standard `&nf` mapping script with a 10000 ps delay target over a genlib generated from the selected cells (cell area and Liberty function, unit pin delay); no driving cell, load, buffering or sizing.
- Proof: Yosys miter -equiv -make_outputs of the mapped netlist (cells expanded to their Liberty functions) against the design's RTL, then one sat -prove gold_<output> gate_<output> per output port of the RTL, a vector port as a whole: the record names every output's verdict and an unproven output fails the run; the census rejects any instance outside the selected set and any logic left unmapped.
- Timing: openroad -no_init -exit, one virtual clock with no clock port, report_checks -path_delay max -format json; worst path: arrival at the output port minus arrival at the input port, so the input and output delays are excluded; cross-checked against the slack.
- Constraints on every leg: 10.0 ns clock, 2.0 ns input and 2.0 ns output delays, 0.0966 ns input transition, 0.0234 pF output load; parasitics: none: pin capacitance only, no wire load model, no estimation (pre-route).
- Delay figures are pre-route and exclude the I/O delays; the same settings apply to every leg of a design,
  so the ratios compare libraries under one flow, not placements.
Designs (top, RTL, how the top was chosen, and why each is compared): `add16` (`flow/benchmark/designs/add16.v`, top = file stem): arithmetic carry logic: a long, mostly linear carry chain, so per-stage delay dominates; `ctrl` (`flow/benchmark/designs/ctrl.v`, top = file stem): irregular Boolean logic: a hand-written masked priority encoder with shared product terms and parity-like flags, mapped without any arithmetic inference; `mult8x8` (`flow/benchmark/designs/mult8x8.v`, top = file stem): a multiplier: partial products feeding a triangular adder array, wide and shallow, so area rather than logic depth dominates.

## Design `add16`

RTL: `flow/benchmark/designs/add16.v` (sha256 `4d16d1cc65d9de97085ef3372aa6668ca26e398aea42cd03e42b836e52350525`).
Rationale: arithmetic carry logic: a long, mostly linear carry chain, so per-stage delay dominates.

| Leg | Instances | Area (um2) | Worst input-to-output delay (ns) |
|---|---|---|---|
| pdk_restricted | 132 | 1313.6256 | 2.549 |
| project | 132 | 2218.4064 | 2.162 |

| Comparison (numerator / denominator) | Area ratio | Delay ratio |
|---|---|---|
| project/pdk_restricted | 1.6888x | 0.8482x |

### pdk_restricted

- Liberty: `libs.ref/sg13cmos5l_stdcell/lib/sg13cmos5l_stdcell_typ_1p20V_25C.lib` (in the installed variant; sha256 `34163f3e7de9f854afac57332ba06f1739b78e7ac35660a8a5ddd39c570124ad`).
- LEF: `libs.ref/sg13cmos5l_stdcell/lef/sg13cmos5l_stdcell.lef` (in the installed variant; sha256 `c47c436758ae87288324aa1f5a84fcc8faf813bf19df1a400b32258fff4e1219`); technology LEF: `libs.ref/sg13cmos5l_stdcell/lef/sg13cmos5l_tech.lef` (in the installed variant; sha256 `3edd5a1ad31e8307be537d0d1b85c3258fefeb21aac04aaa476e4f72de4cffd5`).
- `synth_exclude.cells`: `libs.tech/librelane/sg13cmos5l_stdcell/synth_exclude.cells` (in the installed variant; sha256 `2f54a4f8fb71ca60c1655aed4704874819a7e27c2b87ef1b0c28e9805a6e1f14`); allowlist: sg13cmos5l_and2_1, sg13cmos5l_and2_2, sg13cmos5l_buf_1, sg13cmos5l_buf_2, sg13cmos5l_inv_2, sg13cmos5l_nor2_2.
- Eligible mapping set: 6 cells: sg13cmos5l_and2_1, sg13cmos5l_and2_2, sg13cmos5l_buf_1, sg13cmos5l_buf_2, sg13cmos5l_inv_2, sg13cmos5l_nor2_2.
- Excluded cells: ff: sg13cmos5l_dfrbp_1, sg13cmos5l_dfrbpq_1, sg13cmos5l_dfrbpq_2, sg13cmos5l_sdfrbp_1, sg13cmos5l_sdfrbp_2, sg13cmos5l_sdfrbpq_1, sg13cmos5l_sdfrbpq_2; function_not_of_all_inputs: sg13cmos5l_ebufn_2, sg13cmos5l_ebufn_4, sg13cmos5l_ebufn_8, sg13cmos5l_einvn_2, sg13cmos5l_einvn_4, sg13cmos5l_einvn_8; latch: sg13cmos5l_dlhq_1, sg13cmos5l_dlhr_1, sg13cmos5l_dlhrq_1, sg13cmos5l_dllr_1, sg13cmos5l_dllrq_1; not_boolean_function: sg13cmos5l_tiehi, sg13cmos5l_tielo; not_in_allowlist: sg13cmos5l_a21o_1, sg13cmos5l_a21o_2, sg13cmos5l_a21oi_1, sg13cmos5l_a21oi_2, sg13cmos5l_a221oi_1, sg13cmos5l_a22oi_1, sg13cmos5l_and3_1, sg13cmos5l_and3_2, sg13cmos5l_and4_1, sg13cmos5l_and4_2, sg13cmos5l_buf_16, sg13cmos5l_buf_4, sg13cmos5l_buf_8, sg13cmos5l_dlygate4sd1_1, sg13cmos5l_dlygate4sd2_1, sg13cmos5l_dlygate4sd3_1, sg13cmos5l_inv_1, sg13cmos5l_inv_16, sg13cmos5l_inv_4, sg13cmos5l_inv_8, sg13cmos5l_mux2_1, sg13cmos5l_mux2_2, sg13cmos5l_mux4_1, sg13cmos5l_nand2_1, sg13cmos5l_nand2_2, sg13cmos5l_nand2b_1, sg13cmos5l_nand2b_2, sg13cmos5l_nand3_1, sg13cmos5l_nand3b_1, sg13cmos5l_nand4_1, sg13cmos5l_nor2_1, sg13cmos5l_nor2b_1, sg13cmos5l_nor2b_2, sg13cmos5l_nor3_1, sg13cmos5l_nor3_2, sg13cmos5l_nor4_1, sg13cmos5l_nor4_2, sg13cmos5l_o21ai_1, sg13cmos5l_or2_1, sg13cmos5l_or2_2, sg13cmos5l_or3_1, sg13cmos5l_or3_2, sg13cmos5l_or4_1, sg13cmos5l_or4_2, sg13cmos5l_xnor2_1, sg13cmos5l_xor2_1; not_single_output: sg13cmos5l_antennanp, sg13cmos5l_decap_4, sg13cmos5l_decap_8, sg13cmos5l_fill_1, sg13cmos5l_fill_2, sg13cmos5l_fill_4, sg13cmos5l_fill_8; synth_exclude: sg13cmos5l_dfrbp_2, sg13cmos5l_lgcp_1, sg13cmos5l_sdfbbp_1, sg13cmos5l_sighold, sg13cmos5l_slgcp_1.
- Netlist: `add16/pdk_restricted/add16.v` (sha256 `4cfabfc735a7ad6333a31c3b83cca78e43ac231637b560c49d69646e45416c6e`), 132 instances,
  every one in the eligible set: True; equivalence to the RTL, output by output: equivalent (cout: proven; sum: proven).
- Counts by type, each with its area contribution (count x cell area, um2): sg13cmos5l_and2_1 x36 = 326.592; sg13cmos5l_inv_2 x16 = 116.1216; sg13cmos5l_nor2_2 x80 = 870.912.
- Largest area contributions: sg13cmos5l_nor2_2 (66.3 %), sg13cmos5l_and2_1 (24.9 %), sg13cmos5l_inv_2 (8.8 %).
- Total area: 1313.6256 um2.
- Worst input-to-output path: b[0] -> sum[15], data delay 2.549 ns (34 cells, arrival 4.549 ns, slack 3.451 ns).

### project

- Liberty: `flow/sizing_study/records/20261229-2824b9f/pairs/740x1120/tt.lib` (in the project; sha256 `5b80e2acda6e43356fdbe0fc8ae7ed9f95c26a77363d429bb45f95642acc6843`).
- LEF: `flow/sizing_study/records/20261229-2824b9f/pairs/740x1120/cells.lef` (in the project; sha256 `e2cc1b1f6d0302272ba85a03e1cbc3b8fc5af09561f91e16c445cc74240cf4b9`); technology LEF: `libs.ref/sg13cmos5l_stdcell/lef/sg13cmos5l_tech.lef` (in the installed variant; sha256 `3edd5a1ad31e8307be537d0d1b85c3258fefeb21aac04aaa476e4f72de4cffd5`).
- `synth_exclude.cells`: none; allowlist: s5l_and2_1, s5l_and2_2, s5l_buf_1, s5l_buf_2, s5l_inv_2, s5l_nor2_2.
- Eligible mapping set: 6 cells: s5l_and2_1, s5l_and2_2, s5l_buf_1, s5l_buf_2, s5l_inv_2, s5l_nor2_2.
- Excluded cells: no_lef_macro: s5l_a21o_1, s5l_a21o_2, s5l_a21oi_1, s5l_a21oi_2, s5l_a221oi_1, s5l_a22oi_1, s5l_and3_1, s5l_and3_2, s5l_and4_1, s5l_mux2_1, s5l_mux2_2, s5l_mux4_1, s5l_nand2b_1, s5l_nand3_1, s5l_nand3b_1, s5l_nand4_1, s5l_nor3_1, s5l_nor4_1, s5l_o21ai_1, s5l_or2_1, s5l_or3_1, s5l_or3_2, s5l_or4_1, s5l_xnor2_1, s5l_xor2_1; not_in_allowlist: s5l_buf_4, s5l_inv_1, s5l_inv_4, s5l_nand2_1, s5l_nand2_2, s5l_nor2_1, s5l_nor2b_1, s5l_nor3_2, s5l_or2_2.
- Netlist: `add16/project/add16.v` (sha256 `a07718e64e61947091bbdc108e2ab8e8557b49ea24bede0191191a4c6164f83c`), 132 instances,
  every one in the eligible set: True; equivalence to the RTL, output by output: equivalent (cout: proven; sum: proven).
- Counts by type, each with its area contribution (count x cell area, um2): s5l_and2_1 x36 = 660.4416; s5l_inv_2 x16 = 90.3168; s5l_nor2_2 x80 = 1467.648.
- Largest area contributions: s5l_nor2_2 (66.2 %), s5l_and2_1 (29.8 %), s5l_inv_2 (4.1 %).
- Total area: 2218.4064 um2.
- Worst input-to-output path: b[0] -> cout, data delay 2.162 ns (34 cells, arrival 4.162 ns, slack 3.838 ns).

## Design `ctrl`

RTL: `flow/benchmark/designs/ctrl.v` (sha256 `0c819a28121eb40c7e1201b5a03c5db0cd1dfab975e3c8a6c5f7829ccbf79ab3`).
Rationale: irregular Boolean logic: a hand-written masked priority encoder with shared product terms and parity-like flags, mapped without any arithmetic inference.

| Leg | Instances | Area (um2) | Worst input-to-output delay (ns) |
|---|---|---|---|
| pdk_restricted | 80 | 742.0896 | 0.897 |
| project | 81 | 1257.3792 | 0.756 |

| Comparison (numerator / denominator) | Area ratio | Delay ratio |
|---|---|---|
| project/pdk_restricted | 1.6944x | 0.8428x |

### pdk_restricted

- Liberty: `libs.ref/sg13cmos5l_stdcell/lib/sg13cmos5l_stdcell_typ_1p20V_25C.lib` (in the installed variant; sha256 `34163f3e7de9f854afac57332ba06f1739b78e7ac35660a8a5ddd39c570124ad`).
- LEF: `libs.ref/sg13cmos5l_stdcell/lef/sg13cmos5l_stdcell.lef` (in the installed variant; sha256 `c47c436758ae87288324aa1f5a84fcc8faf813bf19df1a400b32258fff4e1219`); technology LEF: `libs.ref/sg13cmos5l_stdcell/lef/sg13cmos5l_tech.lef` (in the installed variant; sha256 `3edd5a1ad31e8307be537d0d1b85c3258fefeb21aac04aaa476e4f72de4cffd5`).
- `synth_exclude.cells`: `libs.tech/librelane/sg13cmos5l_stdcell/synth_exclude.cells` (in the installed variant; sha256 `2f54a4f8fb71ca60c1655aed4704874819a7e27c2b87ef1b0c28e9805a6e1f14`); allowlist: sg13cmos5l_and2_1, sg13cmos5l_and2_2, sg13cmos5l_buf_1, sg13cmos5l_buf_2, sg13cmos5l_inv_2, sg13cmos5l_nor2_2.
- Eligible mapping set: 6 cells: sg13cmos5l_and2_1, sg13cmos5l_and2_2, sg13cmos5l_buf_1, sg13cmos5l_buf_2, sg13cmos5l_inv_2, sg13cmos5l_nor2_2.
- Excluded cells: ff: sg13cmos5l_dfrbp_1, sg13cmos5l_dfrbpq_1, sg13cmos5l_dfrbpq_2, sg13cmos5l_sdfrbp_1, sg13cmos5l_sdfrbp_2, sg13cmos5l_sdfrbpq_1, sg13cmos5l_sdfrbpq_2; function_not_of_all_inputs: sg13cmos5l_ebufn_2, sg13cmos5l_ebufn_4, sg13cmos5l_ebufn_8, sg13cmos5l_einvn_2, sg13cmos5l_einvn_4, sg13cmos5l_einvn_8; latch: sg13cmos5l_dlhq_1, sg13cmos5l_dlhr_1, sg13cmos5l_dlhrq_1, sg13cmos5l_dllr_1, sg13cmos5l_dllrq_1; not_boolean_function: sg13cmos5l_tiehi, sg13cmos5l_tielo; not_in_allowlist: sg13cmos5l_a21o_1, sg13cmos5l_a21o_2, sg13cmos5l_a21oi_1, sg13cmos5l_a21oi_2, sg13cmos5l_a221oi_1, sg13cmos5l_a22oi_1, sg13cmos5l_and3_1, sg13cmos5l_and3_2, sg13cmos5l_and4_1, sg13cmos5l_and4_2, sg13cmos5l_buf_16, sg13cmos5l_buf_4, sg13cmos5l_buf_8, sg13cmos5l_dlygate4sd1_1, sg13cmos5l_dlygate4sd2_1, sg13cmos5l_dlygate4sd3_1, sg13cmos5l_inv_1, sg13cmos5l_inv_16, sg13cmos5l_inv_4, sg13cmos5l_inv_8, sg13cmos5l_mux2_1, sg13cmos5l_mux2_2, sg13cmos5l_mux4_1, sg13cmos5l_nand2_1, sg13cmos5l_nand2_2, sg13cmos5l_nand2b_1, sg13cmos5l_nand2b_2, sg13cmos5l_nand3_1, sg13cmos5l_nand3b_1, sg13cmos5l_nand4_1, sg13cmos5l_nor2_1, sg13cmos5l_nor2b_1, sg13cmos5l_nor2b_2, sg13cmos5l_nor3_1, sg13cmos5l_nor3_2, sg13cmos5l_nor4_1, sg13cmos5l_nor4_2, sg13cmos5l_o21ai_1, sg13cmos5l_or2_1, sg13cmos5l_or2_2, sg13cmos5l_or3_1, sg13cmos5l_or3_2, sg13cmos5l_or4_1, sg13cmos5l_or4_2, sg13cmos5l_xnor2_1, sg13cmos5l_xor2_1; not_single_output: sg13cmos5l_antennanp, sg13cmos5l_decap_4, sg13cmos5l_decap_8, sg13cmos5l_fill_1, sg13cmos5l_fill_2, sg13cmos5l_fill_4, sg13cmos5l_fill_8; synth_exclude: sg13cmos5l_dfrbp_2, sg13cmos5l_lgcp_1, sg13cmos5l_sdfbbp_1, sg13cmos5l_sighold, sg13cmos5l_slgcp_1.
- Netlist: `ctrl/pdk_restricted/ctrl.v` (sha256 `1290574c17a94d8d6b06a7dfcbcc62ea79b42cd501407c23ab7ed9c579a5d39f`), 80 instances,
  every one in the eligible set: True; equivalence to the RTL, output by output: equivalent (flags: proven; grant: proven; valid: proven).
- Counts by type, each with its area contribution (count x cell area, um2): sg13cmos5l_and2_1 x37 = 335.664; sg13cmos5l_inv_2 x17 = 123.3792; sg13cmos5l_nor2_2 x26 = 283.0464.
- Largest area contributions: sg13cmos5l_and2_1 (45.2 %), sg13cmos5l_nor2_2 (38.1 %), sg13cmos5l_inv_2 (16.6 %).
- Total area: 742.0896 um2.
- Worst input-to-output path: req[7] -> flags[1], data delay 0.897 ns (10 cells, arrival 2.897 ns, slack 5.103 ns).

### project

- Liberty: `flow/sizing_study/records/20261229-2824b9f/pairs/740x1120/tt.lib` (in the project; sha256 `5b80e2acda6e43356fdbe0fc8ae7ed9f95c26a77363d429bb45f95642acc6843`).
- LEF: `flow/sizing_study/records/20261229-2824b9f/pairs/740x1120/cells.lef` (in the project; sha256 `e2cc1b1f6d0302272ba85a03e1cbc3b8fc5af09561f91e16c445cc74240cf4b9`); technology LEF: `libs.ref/sg13cmos5l_stdcell/lef/sg13cmos5l_tech.lef` (in the installed variant; sha256 `3edd5a1ad31e8307be537d0d1b85c3258fefeb21aac04aaa476e4f72de4cffd5`).
- `synth_exclude.cells`: none; allowlist: s5l_and2_1, s5l_and2_2, s5l_buf_1, s5l_buf_2, s5l_inv_2, s5l_nor2_2.
- Eligible mapping set: 6 cells: s5l_and2_1, s5l_and2_2, s5l_buf_1, s5l_buf_2, s5l_inv_2, s5l_nor2_2.
- Excluded cells: no_lef_macro: s5l_a21o_1, s5l_a21o_2, s5l_a21oi_1, s5l_a21oi_2, s5l_a221oi_1, s5l_a22oi_1, s5l_and3_1, s5l_and3_2, s5l_and4_1, s5l_mux2_1, s5l_mux2_2, s5l_mux4_1, s5l_nand2b_1, s5l_nand3_1, s5l_nand3b_1, s5l_nand4_1, s5l_nor3_1, s5l_nor4_1, s5l_o21ai_1, s5l_or2_1, s5l_or3_1, s5l_or3_2, s5l_or4_1, s5l_xnor2_1, s5l_xor2_1; not_in_allowlist: s5l_buf_4, s5l_inv_1, s5l_inv_4, s5l_nand2_1, s5l_nand2_2, s5l_nor2_1, s5l_nor2b_1, s5l_nor3_2, s5l_or2_2.
- Netlist: `ctrl/project/ctrl.v` (sha256 `d3e79f042c63425d9d0cbe0157a97233e88642237898c4c0e8c1420af5d5de43`), 81 instances,
  every one in the eligible set: True; equivalence to the RTL, output by output: equivalent (flags: proven; grant: proven; valid: proven).
- Counts by type, each with its area contribution (count x cell area, um2): s5l_and2_1 x35 = 642.096; s5l_inv_2 x18 = 101.6064; s5l_nor2_2 x28 = 513.6768.
- Largest area contributions: s5l_and2_1 (51.1 %), s5l_nor2_2 (40.9 %), s5l_inv_2 (8.1 %).
- Total area: 1257.3792 um2.
- Worst input-to-output path: req[6] -> flags[1], data delay 0.756 ns (11 cells, arrival 2.756 ns, slack 5.244 ns).

## Design `mult8x8`

RTL: `flow/benchmark/designs/mult8x8.v` (sha256 `d6cbe1671228f10e50ba66d6b66d8a8860f138acfc16392583f3bcf4cac096d8`).
Rationale: a multiplier: partial products feeding a triangular adder array, wide and shallow, so area rather than logic depth dominates.

| Leg | Instances | Area (um2) | Worst input-to-output delay (ns) |
|---|---|---|---|
| pdk_restricted | 507 | 5013.1872 | 2.877 |
| project | 507 | 8678.88 | 2.419 |

| Comparison (numerator / denominator) | Area ratio | Delay ratio |
|---|---|---|
| project/pdk_restricted | 1.7312x | 0.8408x |

### pdk_restricted

- Liberty: `libs.ref/sg13cmos5l_stdcell/lib/sg13cmos5l_stdcell_typ_1p20V_25C.lib` (in the installed variant; sha256 `34163f3e7de9f854afac57332ba06f1739b78e7ac35660a8a5ddd39c570124ad`).
- LEF: `libs.ref/sg13cmos5l_stdcell/lef/sg13cmos5l_stdcell.lef` (in the installed variant; sha256 `c47c436758ae87288324aa1f5a84fcc8faf813bf19df1a400b32258fff4e1219`); technology LEF: `libs.ref/sg13cmos5l_stdcell/lef/sg13cmos5l_tech.lef` (in the installed variant; sha256 `3edd5a1ad31e8307be537d0d1b85c3258fefeb21aac04aaa476e4f72de4cffd5`).
- `synth_exclude.cells`: `libs.tech/librelane/sg13cmos5l_stdcell/synth_exclude.cells` (in the installed variant; sha256 `2f54a4f8fb71ca60c1655aed4704874819a7e27c2b87ef1b0c28e9805a6e1f14`); allowlist: sg13cmos5l_and2_1, sg13cmos5l_and2_2, sg13cmos5l_buf_1, sg13cmos5l_buf_2, sg13cmos5l_inv_2, sg13cmos5l_nor2_2.
- Eligible mapping set: 6 cells: sg13cmos5l_and2_1, sg13cmos5l_and2_2, sg13cmos5l_buf_1, sg13cmos5l_buf_2, sg13cmos5l_inv_2, sg13cmos5l_nor2_2.
- Excluded cells: ff: sg13cmos5l_dfrbp_1, sg13cmos5l_dfrbpq_1, sg13cmos5l_dfrbpq_2, sg13cmos5l_sdfrbp_1, sg13cmos5l_sdfrbp_2, sg13cmos5l_sdfrbpq_1, sg13cmos5l_sdfrbpq_2; function_not_of_all_inputs: sg13cmos5l_ebufn_2, sg13cmos5l_ebufn_4, sg13cmos5l_ebufn_8, sg13cmos5l_einvn_2, sg13cmos5l_einvn_4, sg13cmos5l_einvn_8; latch: sg13cmos5l_dlhq_1, sg13cmos5l_dlhr_1, sg13cmos5l_dlhrq_1, sg13cmos5l_dllr_1, sg13cmos5l_dllrq_1; not_boolean_function: sg13cmos5l_tiehi, sg13cmos5l_tielo; not_in_allowlist: sg13cmos5l_a21o_1, sg13cmos5l_a21o_2, sg13cmos5l_a21oi_1, sg13cmos5l_a21oi_2, sg13cmos5l_a221oi_1, sg13cmos5l_a22oi_1, sg13cmos5l_and3_1, sg13cmos5l_and3_2, sg13cmos5l_and4_1, sg13cmos5l_and4_2, sg13cmos5l_buf_16, sg13cmos5l_buf_4, sg13cmos5l_buf_8, sg13cmos5l_dlygate4sd1_1, sg13cmos5l_dlygate4sd2_1, sg13cmos5l_dlygate4sd3_1, sg13cmos5l_inv_1, sg13cmos5l_inv_16, sg13cmos5l_inv_4, sg13cmos5l_inv_8, sg13cmos5l_mux2_1, sg13cmos5l_mux2_2, sg13cmos5l_mux4_1, sg13cmos5l_nand2_1, sg13cmos5l_nand2_2, sg13cmos5l_nand2b_1, sg13cmos5l_nand2b_2, sg13cmos5l_nand3_1, sg13cmos5l_nand3b_1, sg13cmos5l_nand4_1, sg13cmos5l_nor2_1, sg13cmos5l_nor2b_1, sg13cmos5l_nor2b_2, sg13cmos5l_nor3_1, sg13cmos5l_nor3_2, sg13cmos5l_nor4_1, sg13cmos5l_nor4_2, sg13cmos5l_o21ai_1, sg13cmos5l_or2_1, sg13cmos5l_or2_2, sg13cmos5l_or3_1, sg13cmos5l_or3_2, sg13cmos5l_or4_1, sg13cmos5l_or4_2, sg13cmos5l_xnor2_1, sg13cmos5l_xor2_1; not_single_output: sg13cmos5l_antennanp, sg13cmos5l_decap_4, sg13cmos5l_decap_8, sg13cmos5l_fill_1, sg13cmos5l_fill_2, sg13cmos5l_fill_4, sg13cmos5l_fill_8; synth_exclude: sg13cmos5l_dfrbp_2, sg13cmos5l_lgcp_1, sg13cmos5l_sdfbbp_1, sg13cmos5l_sighold, sg13cmos5l_slgcp_1.
- Netlist: `mult8x8/pdk_restricted/mult8x8.v` (sha256 `ffb718b1262ca05cfcd8cf37efb93773746fac79b92837cb270d699fd70fe9ca`), 507 instances,
  every one in the eligible set: True; equivalence to the RTL, output by output: equivalent (p: proven).
- Counts by type, each with its area contribution (count x cell area, um2): sg13cmos5l_and2_1 x181 = 1642.032; sg13cmos5l_inv_2 x49 = 355.6224; sg13cmos5l_nor2_2 x277 = 3015.5328.
- Largest area contributions: sg13cmos5l_nor2_2 (60.2 %), sg13cmos5l_and2_1 (32.8 %), sg13cmos5l_inv_2 (7.1 %).
- Total area: 5013.1872 um2.
- Worst input-to-output path: b[3] -> p[15], data delay 2.877 ns (38 cells, arrival 4.877 ns, slack 3.123 ns).

### project

- Liberty: `flow/sizing_study/records/20261229-2824b9f/pairs/740x1120/tt.lib` (in the project; sha256 `5b80e2acda6e43356fdbe0fc8ae7ed9f95c26a77363d429bb45f95642acc6843`).
- LEF: `flow/sizing_study/records/20261229-2824b9f/pairs/740x1120/cells.lef` (in the project; sha256 `e2cc1b1f6d0302272ba85a03e1cbc3b8fc5af09561f91e16c445cc74240cf4b9`); technology LEF: `libs.ref/sg13cmos5l_stdcell/lef/sg13cmos5l_tech.lef` (in the installed variant; sha256 `3edd5a1ad31e8307be537d0d1b85c3258fefeb21aac04aaa476e4f72de4cffd5`).
- `synth_exclude.cells`: none; allowlist: s5l_and2_1, s5l_and2_2, s5l_buf_1, s5l_buf_2, s5l_inv_2, s5l_nor2_2.
- Eligible mapping set: 6 cells: s5l_and2_1, s5l_and2_2, s5l_buf_1, s5l_buf_2, s5l_inv_2, s5l_nor2_2.
- Excluded cells: no_lef_macro: s5l_a21o_1, s5l_a21o_2, s5l_a21oi_1, s5l_a21oi_2, s5l_a221oi_1, s5l_a22oi_1, s5l_and3_1, s5l_and3_2, s5l_and4_1, s5l_mux2_1, s5l_mux2_2, s5l_mux4_1, s5l_nand2b_1, s5l_nand3_1, s5l_nand3b_1, s5l_nand4_1, s5l_nor3_1, s5l_nor4_1, s5l_o21ai_1, s5l_or2_1, s5l_or3_1, s5l_or3_2, s5l_or4_1, s5l_xnor2_1, s5l_xor2_1; not_in_allowlist: s5l_buf_4, s5l_inv_1, s5l_inv_4, s5l_nand2_1, s5l_nand2_2, s5l_nor2_1, s5l_nor2b_1, s5l_nor3_2, s5l_or2_2.
- Netlist: `mult8x8/project/mult8x8.v` (sha256 `99e722d446477b1b64571b040886de4bc95d6951aa9c586d5fac77b3403c8d71`), 507 instances,
  every one in the eligible set: True; equivalence to the RTL, output by output: equivalent (p: proven).
- Counts by type, each with its area contribution (count x cell area, um2): s5l_and2_1 x180 = 3302.208; s5l_inv_2 x49 = 276.5952; s5l_nor2_2 x278 = 5100.0768.
- Largest area contributions: s5l_nor2_2 (58.8 %), s5l_and2_1 (38.0 %), s5l_inv_2 (3.2 %).
- Total area: 8678.88 um2.
- Worst input-to-output path: b[3] -> p[14], data delay 2.419 ns (37 cells, arrival 4.419 ns, slack 3.581 ns).

## Checking this record

```
python3 flow/benchmark/run_benchmark.py --record <this record> --check
```

re-verifies every input and artifact hash and recomputes the selection, counts, areas, delays and ratios
from the saved evidence and the inputs without running synthesis or STA; it writes nothing.

## Reproduction

```
PDK_ROOT=<dir containing the variant> python3 flow/benchmark/run_benchmark.py --config flow/sizing_study/records/20261229-2824b9f/bench/B_740x1120.config.json --record <new record dir>
```

`flow/README.md` ("Configured comparisons") describes the configuration and its limits.
