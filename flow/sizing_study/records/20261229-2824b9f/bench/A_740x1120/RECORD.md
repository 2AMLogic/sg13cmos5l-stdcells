# Comparative post-synthesis benchmark (issue #518)

Record written by `flow/benchmark/run_benchmark.py`; `benchmark.json` is the machine-readable
copy of everything below. Tools: openroad 26Q3-1510-g6cb3f2b704, yosys 0.67+post.
Configuration: `flow/sizing_study/records/20261229-2824b9f/bench/A_740x1120.config.json` (sha256 `158c93319e8218525c4a18d320f5c8ae31eb6b9ecfde1c92549a3c9f76722d22`; the copy that ran is `config.json`).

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
| pdk_restricted | 257 | 2086.56 | 3.705 |
| project | 257 | 3000.2112 | 3.155 |

| Comparison (numerator / denominator) | Area ratio | Delay ratio |
|---|---|---|
| project/pdk_restricted | 1.4379x | 0.8516x |

### pdk_restricted

- Liberty: `libs.ref/sg13cmos5l_stdcell/lib/sg13cmos5l_stdcell_typ_1p20V_25C.lib` (in the installed variant; sha256 `34163f3e7de9f854afac57332ba06f1739b78e7ac35660a8a5ddd39c570124ad`).
- LEF: `libs.ref/sg13cmos5l_stdcell/lef/sg13cmos5l_stdcell.lef` (in the installed variant; sha256 `c47c436758ae87288324aa1f5a84fcc8faf813bf19df1a400b32258fff4e1219`); technology LEF: `libs.ref/sg13cmos5l_stdcell/lef/sg13cmos5l_tech.lef` (in the installed variant; sha256 `3edd5a1ad31e8307be537d0d1b85c3258fefeb21aac04aaa476e4f72de4cffd5`).
- `synth_exclude.cells`: `libs.tech/librelane/sg13cmos5l_stdcell/synth_exclude.cells` (in the installed variant; sha256 `2f54a4f8fb71ca60c1655aed4704874819a7e27c2b87ef1b0c28e9805a6e1f14`); allowlist: sg13cmos5l_and2_1, sg13cmos5l_and2_2, sg13cmos5l_buf_1, sg13cmos5l_buf_2, sg13cmos5l_buf_4, sg13cmos5l_inv_2, sg13cmos5l_inv_4.
- Eligible mapping set: 7 cells: sg13cmos5l_and2_1, sg13cmos5l_and2_2, sg13cmos5l_buf_1, sg13cmos5l_buf_2, sg13cmos5l_buf_4, sg13cmos5l_inv_2, sg13cmos5l_inv_4.
- Excluded cells: ff: sg13cmos5l_dfrbp_1, sg13cmos5l_dfrbpq_1, sg13cmos5l_dfrbpq_2, sg13cmos5l_sdfrbp_1, sg13cmos5l_sdfrbp_2, sg13cmos5l_sdfrbpq_1, sg13cmos5l_sdfrbpq_2; function_not_of_all_inputs: sg13cmos5l_ebufn_2, sg13cmos5l_ebufn_4, sg13cmos5l_ebufn_8, sg13cmos5l_einvn_2, sg13cmos5l_einvn_4, sg13cmos5l_einvn_8; latch: sg13cmos5l_dlhq_1, sg13cmos5l_dlhr_1, sg13cmos5l_dlhrq_1, sg13cmos5l_dllr_1, sg13cmos5l_dllrq_1; not_boolean_function: sg13cmos5l_tiehi, sg13cmos5l_tielo; not_in_allowlist: sg13cmos5l_a21o_1, sg13cmos5l_a21o_2, sg13cmos5l_a21oi_1, sg13cmos5l_a21oi_2, sg13cmos5l_a221oi_1, sg13cmos5l_a22oi_1, sg13cmos5l_and3_1, sg13cmos5l_and3_2, sg13cmos5l_and4_1, sg13cmos5l_and4_2, sg13cmos5l_buf_16, sg13cmos5l_buf_8, sg13cmos5l_dlygate4sd1_1, sg13cmos5l_dlygate4sd2_1, sg13cmos5l_dlygate4sd3_1, sg13cmos5l_inv_1, sg13cmos5l_inv_16, sg13cmos5l_inv_8, sg13cmos5l_mux2_1, sg13cmos5l_mux2_2, sg13cmos5l_mux4_1, sg13cmos5l_nand2_1, sg13cmos5l_nand2_2, sg13cmos5l_nand2b_1, sg13cmos5l_nand2b_2, sg13cmos5l_nand3_1, sg13cmos5l_nand3b_1, sg13cmos5l_nand4_1, sg13cmos5l_nor2_1, sg13cmos5l_nor2_2, sg13cmos5l_nor2b_1, sg13cmos5l_nor2b_2, sg13cmos5l_nor3_1, sg13cmos5l_nor3_2, sg13cmos5l_nor4_1, sg13cmos5l_nor4_2, sg13cmos5l_o21ai_1, sg13cmos5l_or2_1, sg13cmos5l_or2_2, sg13cmos5l_or3_1, sg13cmos5l_or3_2, sg13cmos5l_or4_1, sg13cmos5l_or4_2, sg13cmos5l_xnor2_1, sg13cmos5l_xor2_1; not_single_output: sg13cmos5l_antennanp, sg13cmos5l_decap_4, sg13cmos5l_decap_8, sg13cmos5l_fill_1, sg13cmos5l_fill_2, sg13cmos5l_fill_4, sg13cmos5l_fill_8; synth_exclude: sg13cmos5l_dfrbp_2, sg13cmos5l_lgcp_1, sg13cmos5l_sdfbbp_1, sg13cmos5l_sighold, sg13cmos5l_slgcp_1.
- Netlist: `add16/pdk_restricted/add16.v` (sha256 `94395bf76bbf30609762b526b033c66dfbf8f6dcb3fa2e82225ceecfce154d22`), 257 instances,
  every one in the eligible set: True; equivalence to the RTL, output by output: equivalent (cout: proven; sum: proven).
- Counts by type, each with its area contribution (count x cell area, um2): sg13cmos5l_and2_1 x122 = 1106.784; sg13cmos5l_inv_2 x135 = 979.776.
- Largest area contributions: sg13cmos5l_and2_1 (53.0 %), sg13cmos5l_inv_2 (47.0 %).
- Total area: 2086.56 um2.
- Worst input-to-output path: b[0] -> sum[15], data delay 3.705 ns (61 cells, arrival 5.705 ns, slack 2.295 ns).

### project

- Liberty: `flow/sizing_study/records/20261229-2824b9f/pairs/740x1120/tt.lib` (in the project; sha256 `5b80e2acda6e43356fdbe0fc8ae7ed9f95c26a77363d429bb45f95642acc6843`).
- LEF: `flow/sizing_study/records/20261229-2824b9f/pairs/740x1120/cells.lef` (in the project; sha256 `e2cc1b1f6d0302272ba85a03e1cbc3b8fc5af09561f91e16c445cc74240cf4b9`); technology LEF: `libs.ref/sg13cmos5l_stdcell/lef/sg13cmos5l_tech.lef` (in the installed variant; sha256 `3edd5a1ad31e8307be537d0d1b85c3258fefeb21aac04aaa476e4f72de4cffd5`).
- `synth_exclude.cells`: none; allowlist: s5l_and2_1, s5l_and2_2, s5l_buf_1, s5l_buf_2, s5l_buf_4, s5l_inv_2, s5l_inv_4.
- Eligible mapping set: 7 cells: s5l_and2_1, s5l_and2_2, s5l_buf_1, s5l_buf_2, s5l_buf_4, s5l_inv_2, s5l_inv_4.
- Excluded cells: no_lef_macro: s5l_a21o_1, s5l_a21o_2, s5l_a21oi_1, s5l_a21oi_2, s5l_a221oi_1, s5l_a22oi_1, s5l_and3_1, s5l_and3_2, s5l_and4_1, s5l_mux2_1, s5l_mux2_2, s5l_mux4_1, s5l_nand2b_1, s5l_nand3_1, s5l_nand3b_1, s5l_nand4_1, s5l_nor3_1, s5l_nor4_1, s5l_o21ai_1, s5l_or2_1, s5l_or3_1, s5l_or3_2, s5l_or4_1, s5l_xnor2_1, s5l_xor2_1; not_in_allowlist: s5l_inv_1, s5l_nand2_1, s5l_nand2_2, s5l_nor2_1, s5l_nor2_2, s5l_nor2b_1, s5l_nor3_2, s5l_or2_2.
- Netlist: `add16/project/add16.v` (sha256 `e6f8b33344d0f30dfe833d8651f143118eedb7e0d942e2dcfd1d82b20217b192`), 257 instances,
  every one in the eligible set: True; equivalence to the RTL, output by output: equivalent (cout: proven; sum: proven).
- Counts by type, each with its area contribution (count x cell area, um2): s5l_and2_1 x122 = 2238.1632; s5l_inv_2 x135 = 762.048.
- Largest area contributions: s5l_and2_1 (74.6 %), s5l_inv_2 (25.4 %).
- Total area: 3000.2112 um2.
- Worst input-to-output path: b[0] -> sum[15], data delay 3.155 ns (61 cells, arrival 5.155 ns, slack 2.845 ns).

## Design `ctrl`

RTL: `flow/benchmark/designs/ctrl.v` (sha256 `0c819a28121eb40c7e1201b5a03c5db0cd1dfab975e3c8a6c5f7829ccbf79ab3`).
Rationale: irregular Boolean logic: a hand-written masked priority encoder with shared product terms and parity-like flags, mapped without any arithmetic inference.

| Leg | Instances | Area (um2) | Worst input-to-output delay (ns) |
|---|---|---|---|
| pdk_restricted | 126 | 1039.6512 | 1.096 |
| project | 126 | 1587.6 | 0.943 |

| Comparison (numerator / denominator) | Area ratio | Delay ratio |
|---|---|---|
| project/pdk_restricted | 1.5271x | 0.8604x |

### pdk_restricted

- Liberty: `libs.ref/sg13cmos5l_stdcell/lib/sg13cmos5l_stdcell_typ_1p20V_25C.lib` (in the installed variant; sha256 `34163f3e7de9f854afac57332ba06f1739b78e7ac35660a8a5ddd39c570124ad`).
- LEF: `libs.ref/sg13cmos5l_stdcell/lef/sg13cmos5l_stdcell.lef` (in the installed variant; sha256 `c47c436758ae87288324aa1f5a84fcc8faf813bf19df1a400b32258fff4e1219`); technology LEF: `libs.ref/sg13cmos5l_stdcell/lef/sg13cmos5l_tech.lef` (in the installed variant; sha256 `3edd5a1ad31e8307be537d0d1b85c3258fefeb21aac04aaa476e4f72de4cffd5`).
- `synth_exclude.cells`: `libs.tech/librelane/sg13cmos5l_stdcell/synth_exclude.cells` (in the installed variant; sha256 `2f54a4f8fb71ca60c1655aed4704874819a7e27c2b87ef1b0c28e9805a6e1f14`); allowlist: sg13cmos5l_and2_1, sg13cmos5l_and2_2, sg13cmos5l_buf_1, sg13cmos5l_buf_2, sg13cmos5l_buf_4, sg13cmos5l_inv_2, sg13cmos5l_inv_4.
- Eligible mapping set: 7 cells: sg13cmos5l_and2_1, sg13cmos5l_and2_2, sg13cmos5l_buf_1, sg13cmos5l_buf_2, sg13cmos5l_buf_4, sg13cmos5l_inv_2, sg13cmos5l_inv_4.
- Excluded cells: ff: sg13cmos5l_dfrbp_1, sg13cmos5l_dfrbpq_1, sg13cmos5l_dfrbpq_2, sg13cmos5l_sdfrbp_1, sg13cmos5l_sdfrbp_2, sg13cmos5l_sdfrbpq_1, sg13cmos5l_sdfrbpq_2; function_not_of_all_inputs: sg13cmos5l_ebufn_2, sg13cmos5l_ebufn_4, sg13cmos5l_ebufn_8, sg13cmos5l_einvn_2, sg13cmos5l_einvn_4, sg13cmos5l_einvn_8; latch: sg13cmos5l_dlhq_1, sg13cmos5l_dlhr_1, sg13cmos5l_dlhrq_1, sg13cmos5l_dllr_1, sg13cmos5l_dllrq_1; not_boolean_function: sg13cmos5l_tiehi, sg13cmos5l_tielo; not_in_allowlist: sg13cmos5l_a21o_1, sg13cmos5l_a21o_2, sg13cmos5l_a21oi_1, sg13cmos5l_a21oi_2, sg13cmos5l_a221oi_1, sg13cmos5l_a22oi_1, sg13cmos5l_and3_1, sg13cmos5l_and3_2, sg13cmos5l_and4_1, sg13cmos5l_and4_2, sg13cmos5l_buf_16, sg13cmos5l_buf_8, sg13cmos5l_dlygate4sd1_1, sg13cmos5l_dlygate4sd2_1, sg13cmos5l_dlygate4sd3_1, sg13cmos5l_inv_1, sg13cmos5l_inv_16, sg13cmos5l_inv_8, sg13cmos5l_mux2_1, sg13cmos5l_mux2_2, sg13cmos5l_mux4_1, sg13cmos5l_nand2_1, sg13cmos5l_nand2_2, sg13cmos5l_nand2b_1, sg13cmos5l_nand2b_2, sg13cmos5l_nand3_1, sg13cmos5l_nand3b_1, sg13cmos5l_nand4_1, sg13cmos5l_nor2_1, sg13cmos5l_nor2_2, sg13cmos5l_nor2b_1, sg13cmos5l_nor2b_2, sg13cmos5l_nor3_1, sg13cmos5l_nor3_2, sg13cmos5l_nor4_1, sg13cmos5l_nor4_2, sg13cmos5l_o21ai_1, sg13cmos5l_or2_1, sg13cmos5l_or2_2, sg13cmos5l_or3_1, sg13cmos5l_or3_2, sg13cmos5l_or4_1, sg13cmos5l_or4_2, sg13cmos5l_xnor2_1, sg13cmos5l_xor2_1; not_single_output: sg13cmos5l_antennanp, sg13cmos5l_decap_4, sg13cmos5l_decap_8, sg13cmos5l_fill_1, sg13cmos5l_fill_2, sg13cmos5l_fill_4, sg13cmos5l_fill_8; synth_exclude: sg13cmos5l_dfrbp_2, sg13cmos5l_lgcp_1, sg13cmos5l_sdfbbp_1, sg13cmos5l_sighold, sg13cmos5l_slgcp_1.
- Netlist: `ctrl/pdk_restricted/ctrl.v` (sha256 `b8fc2bb0541d4087d72dea3f0113b8df85fe353a65b7f49e532871edf6091033`), 126 instances,
  every one in the eligible set: True; equivalence to the RTL, output by output: equivalent (flags: proven; grant: proven; valid: proven).
- Counts by type, each with its area contribution (count x cell area, um2): sg13cmos5l_and2_1 x69 = 625.968; sg13cmos5l_inv_2 x57 = 413.6832.
- Largest area contributions: sg13cmos5l_and2_1 (60.2 %), sg13cmos5l_inv_2 (39.8 %).
- Total area: 1039.6512 um2.
- Worst input-to-output path: mask[0] -> flags[1], data delay 1.096 ns (17 cells, arrival 3.096 ns, slack 4.904 ns).

### project

- Liberty: `flow/sizing_study/records/20261229-2824b9f/pairs/740x1120/tt.lib` (in the project; sha256 `5b80e2acda6e43356fdbe0fc8ae7ed9f95c26a77363d429bb45f95642acc6843`).
- LEF: `flow/sizing_study/records/20261229-2824b9f/pairs/740x1120/cells.lef` (in the project; sha256 `e2cc1b1f6d0302272ba85a03e1cbc3b8fc5af09561f91e16c445cc74240cf4b9`); technology LEF: `libs.ref/sg13cmos5l_stdcell/lef/sg13cmos5l_tech.lef` (in the installed variant; sha256 `3edd5a1ad31e8307be537d0d1b85c3258fefeb21aac04aaa476e4f72de4cffd5`).
- `synth_exclude.cells`: none; allowlist: s5l_and2_1, s5l_and2_2, s5l_buf_1, s5l_buf_2, s5l_buf_4, s5l_inv_2, s5l_inv_4.
- Eligible mapping set: 7 cells: s5l_and2_1, s5l_and2_2, s5l_buf_1, s5l_buf_2, s5l_buf_4, s5l_inv_2, s5l_inv_4.
- Excluded cells: no_lef_macro: s5l_a21o_1, s5l_a21o_2, s5l_a21oi_1, s5l_a21oi_2, s5l_a221oi_1, s5l_a22oi_1, s5l_and3_1, s5l_and3_2, s5l_and4_1, s5l_mux2_1, s5l_mux2_2, s5l_mux4_1, s5l_nand2b_1, s5l_nand3_1, s5l_nand3b_1, s5l_nand4_1, s5l_nor3_1, s5l_nor4_1, s5l_o21ai_1, s5l_or2_1, s5l_or3_1, s5l_or3_2, s5l_or4_1, s5l_xnor2_1, s5l_xor2_1; not_in_allowlist: s5l_inv_1, s5l_nand2_1, s5l_nand2_2, s5l_nor2_1, s5l_nor2_2, s5l_nor2b_1, s5l_nor3_2, s5l_or2_2.
- Netlist: `ctrl/project/ctrl.v` (sha256 `3db610b7dd3aed534fa422df02aefef6f2604517ef76fde4162b903028d3fa2d`), 126 instances,
  every one in the eligible set: True; equivalence to the RTL, output by output: equivalent (flags: proven; grant: proven; valid: proven).
- Counts by type, each with its area contribution (count x cell area, um2): s5l_and2_1 x69 = 1265.8464; s5l_inv_2 x57 = 321.7536.
- Largest area contributions: s5l_and2_1 (79.7 %), s5l_inv_2 (20.3 %).
- Total area: 1587.6 um2.
- Worst input-to-output path: en -> flags[1], data delay 0.943 ns (16 cells, arrival 2.943 ns, slack 5.057 ns).

## Design `mult8x8`

RTL: `flow/benchmark/designs/mult8x8.v` (sha256 `d6cbe1671228f10e50ba66d6b66d8a8860f138acfc16392583f3bcf4cac096d8`).
Rationale: a multiplier: partial products feeding a triangular adder array, wide and shallow, so area rather than logic depth dominates.

| Leg | Instances | Area (um2) | Worst input-to-output delay (ns) |
|---|---|---|---|
| pdk_restricted | 898 | 7348.32 | 4.122 |
| project | 898 | 10885.9968 | 3.509 |

| Comparison (numerator / denominator) | Area ratio | Delay ratio |
|---|---|---|
| project/pdk_restricted | 1.4814x | 0.8513x |

### pdk_restricted

- Liberty: `libs.ref/sg13cmos5l_stdcell/lib/sg13cmos5l_stdcell_typ_1p20V_25C.lib` (in the installed variant; sha256 `34163f3e7de9f854afac57332ba06f1739b78e7ac35660a8a5ddd39c570124ad`).
- LEF: `libs.ref/sg13cmos5l_stdcell/lef/sg13cmos5l_stdcell.lef` (in the installed variant; sha256 `c47c436758ae87288324aa1f5a84fcc8faf813bf19df1a400b32258fff4e1219`); technology LEF: `libs.ref/sg13cmos5l_stdcell/lef/sg13cmos5l_tech.lef` (in the installed variant; sha256 `3edd5a1ad31e8307be537d0d1b85c3258fefeb21aac04aaa476e4f72de4cffd5`).
- `synth_exclude.cells`: `libs.tech/librelane/sg13cmos5l_stdcell/synth_exclude.cells` (in the installed variant; sha256 `2f54a4f8fb71ca60c1655aed4704874819a7e27c2b87ef1b0c28e9805a6e1f14`); allowlist: sg13cmos5l_and2_1, sg13cmos5l_and2_2, sg13cmos5l_buf_1, sg13cmos5l_buf_2, sg13cmos5l_buf_4, sg13cmos5l_inv_2, sg13cmos5l_inv_4.
- Eligible mapping set: 7 cells: sg13cmos5l_and2_1, sg13cmos5l_and2_2, sg13cmos5l_buf_1, sg13cmos5l_buf_2, sg13cmos5l_buf_4, sg13cmos5l_inv_2, sg13cmos5l_inv_4.
- Excluded cells: ff: sg13cmos5l_dfrbp_1, sg13cmos5l_dfrbpq_1, sg13cmos5l_dfrbpq_2, sg13cmos5l_sdfrbp_1, sg13cmos5l_sdfrbp_2, sg13cmos5l_sdfrbpq_1, sg13cmos5l_sdfrbpq_2; function_not_of_all_inputs: sg13cmos5l_ebufn_2, sg13cmos5l_ebufn_4, sg13cmos5l_ebufn_8, sg13cmos5l_einvn_2, sg13cmos5l_einvn_4, sg13cmos5l_einvn_8; latch: sg13cmos5l_dlhq_1, sg13cmos5l_dlhr_1, sg13cmos5l_dlhrq_1, sg13cmos5l_dllr_1, sg13cmos5l_dllrq_1; not_boolean_function: sg13cmos5l_tiehi, sg13cmos5l_tielo; not_in_allowlist: sg13cmos5l_a21o_1, sg13cmos5l_a21o_2, sg13cmos5l_a21oi_1, sg13cmos5l_a21oi_2, sg13cmos5l_a221oi_1, sg13cmos5l_a22oi_1, sg13cmos5l_and3_1, sg13cmos5l_and3_2, sg13cmos5l_and4_1, sg13cmos5l_and4_2, sg13cmos5l_buf_16, sg13cmos5l_buf_8, sg13cmos5l_dlygate4sd1_1, sg13cmos5l_dlygate4sd2_1, sg13cmos5l_dlygate4sd3_1, sg13cmos5l_inv_1, sg13cmos5l_inv_16, sg13cmos5l_inv_8, sg13cmos5l_mux2_1, sg13cmos5l_mux2_2, sg13cmos5l_mux4_1, sg13cmos5l_nand2_1, sg13cmos5l_nand2_2, sg13cmos5l_nand2b_1, sg13cmos5l_nand2b_2, sg13cmos5l_nand3_1, sg13cmos5l_nand3b_1, sg13cmos5l_nand4_1, sg13cmos5l_nor2_1, sg13cmos5l_nor2_2, sg13cmos5l_nor2b_1, sg13cmos5l_nor2b_2, sg13cmos5l_nor3_1, sg13cmos5l_nor3_2, sg13cmos5l_nor4_1, sg13cmos5l_nor4_2, sg13cmos5l_o21ai_1, sg13cmos5l_or2_1, sg13cmos5l_or2_2, sg13cmos5l_or3_1, sg13cmos5l_or3_2, sg13cmos5l_or4_1, sg13cmos5l_or4_2, sg13cmos5l_xnor2_1, sg13cmos5l_xor2_1; not_single_output: sg13cmos5l_antennanp, sg13cmos5l_decap_4, sg13cmos5l_decap_8, sg13cmos5l_fill_1, sg13cmos5l_fill_2, sg13cmos5l_fill_4, sg13cmos5l_fill_8; synth_exclude: sg13cmos5l_dfrbp_2, sg13cmos5l_lgcp_1, sg13cmos5l_sdfbbp_1, sg13cmos5l_sighold, sg13cmos5l_slgcp_1.
- Netlist: `mult8x8/pdk_restricted/mult8x8.v` (sha256 `548f945dbb1aa3ab879b1401e2a389279f7bf66b6d494cb51421ef624d5f2850`), 898 instances,
  every one in the eligible set: True; equivalence to the RTL, output by output: equivalent (p: proven).
- Counts by type, each with its area contribution (count x cell area, um2): sg13cmos5l_and2_1 x458 = 4154.976; sg13cmos5l_inv_2 x440 = 3193.344.
- Largest area contributions: sg13cmos5l_and2_1 (56.5 %), sg13cmos5l_inv_2 (43.5 %).
- Total area: 7348.32 um2.
- Worst input-to-output path: b[3] -> p[15], data delay 4.122 ns (72 cells, arrival 6.122 ns, slack 1.878 ns).

### project

- Liberty: `flow/sizing_study/records/20261229-2824b9f/pairs/740x1120/tt.lib` (in the project; sha256 `5b80e2acda6e43356fdbe0fc8ae7ed9f95c26a77363d429bb45f95642acc6843`).
- LEF: `flow/sizing_study/records/20261229-2824b9f/pairs/740x1120/cells.lef` (in the project; sha256 `e2cc1b1f6d0302272ba85a03e1cbc3b8fc5af09561f91e16c445cc74240cf4b9`); technology LEF: `libs.ref/sg13cmos5l_stdcell/lef/sg13cmos5l_tech.lef` (in the installed variant; sha256 `3edd5a1ad31e8307be537d0d1b85c3258fefeb21aac04aaa476e4f72de4cffd5`).
- `synth_exclude.cells`: none; allowlist: s5l_and2_1, s5l_and2_2, s5l_buf_1, s5l_buf_2, s5l_buf_4, s5l_inv_2, s5l_inv_4.
- Eligible mapping set: 7 cells: s5l_and2_1, s5l_and2_2, s5l_buf_1, s5l_buf_2, s5l_buf_4, s5l_inv_2, s5l_inv_4.
- Excluded cells: no_lef_macro: s5l_a21o_1, s5l_a21o_2, s5l_a21oi_1, s5l_a21oi_2, s5l_a221oi_1, s5l_a22oi_1, s5l_and3_1, s5l_and3_2, s5l_and4_1, s5l_mux2_1, s5l_mux2_2, s5l_mux4_1, s5l_nand2b_1, s5l_nand3_1, s5l_nand3b_1, s5l_nand4_1, s5l_nor3_1, s5l_nor4_1, s5l_o21ai_1, s5l_or2_1, s5l_or3_1, s5l_or3_2, s5l_or4_1, s5l_xnor2_1, s5l_xor2_1; not_in_allowlist: s5l_inv_1, s5l_nand2_1, s5l_nand2_2, s5l_nor2_1, s5l_nor2_2, s5l_nor2b_1, s5l_nor3_2, s5l_or2_2.
- Netlist: `mult8x8/project/mult8x8.v` (sha256 `476043e70595da2e17d562ac731ba387e1ebf8a36ef1a5d21188dbabbe96256f`), 898 instances,
  every one in the eligible set: True; equivalence to the RTL, output by output: equivalent (p: proven).
- Counts by type, each with its area contribution (count x cell area, um2): s5l_and2_1 x458 = 8402.2848; s5l_inv_2 x440 = 2483.712.
- Largest area contributions: s5l_and2_1 (77.2 %), s5l_inv_2 (22.8 %).
- Total area: 10885.9968 um2.
- Worst input-to-output path: b[3] -> p[15], data delay 3.509 ns (72 cells, arrival 5.509 ns, slack 2.491 ns).

## Checking this record

```
python3 flow/benchmark/run_benchmark.py --record <this record> --check
```

re-verifies every input and artifact hash and recomputes the selection, counts, areas, delays and ratios
from the saved evidence and the inputs without running synthesis or STA; it writes nothing.

## Reproduction

```
PDK_ROOT=<dir containing the variant> python3 flow/benchmark/run_benchmark.py --config flow/sizing_study/records/20261229-2824b9f/bench/A_740x1120.config.json --record <new record dir>
```

`flow/README.md` ("Configured comparisons") describes the configuration and its limits.
