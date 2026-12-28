# Synthesis-stage benchmark record (issue #352)

Written by `flow/benchmark/run_benchmark.py`; `benchmark.json` is the machine-readable copy of
everything below. Every number is **simulated** (synthesis and static timing analysis), not measured,
and every ratio is a **preliminary synthesis result**: no placement, routing or clock tree exists,
and the ratified benchmark rows are graded by the routed comparison (#30).

## Method

- Tools: yosys 0.67+post, openroad 26Q3-1510-g6cb3f2b704.
- Mapping: Yosys `synth -noabc`, then ABC against a gate library generated from each leg's Liberty
  (cell functions) and LEF (cell area, WIDTH x HEIGHT): unit pin delays, no driving cell, no
  output load, no buffering and no sizing; the same script on every leg.
- Timing: OpenSTA over the linked netlist with no DEF: a 10.0 ns virtual clock, input
  slew 0.0966 ns, output load 0.0234 pF and zero I/O delay.
  Wire parasitics: none: a net's capacitance is the sum of its pin capacitances, plus the fixed load at an output port.
  The worst input-to-output delay is the data arrival time of the worst `max` path.
- Equivalence: Yosys miter + SAT, each mapped netlist's cells expanded to their Liberty functions,
  one proof per output. A run with an unproven output, a cell outside its set, an unresolved module
  or an unmapped gate fails before a record is written.
- Area: sum over cell types of instance count x LEF WIDTH x HEIGHT. The mapper optimises the same
  quantity on every leg.

## Eligible sets and exclusions

- **project** (39 cells): catalog cells with both a Liberty and a LEF macro.
  Excluded: `s5l_mux4_1` (Liberty cell without a LEF macro).
- **pdk_general** (52 cells): every PDK cell whose outputs are
  Boolean functions of its inputs, with no `ff`/`latch` group, no `three_state` and no `dont_use`.
  - no output function (physical or clock-gating cell) (10): `sg13cmos5l_antennanp`, `sg13cmos5l_decap_4`, `sg13cmos5l_decap_8`, `sg13cmos5l_fill_1`, `sg13cmos5l_fill_2`, `sg13cmos5l_fill_4`, `sg13cmos5l_fill_8`, `sg13cmos5l_lgcp_1`, `sg13cmos5l_sighold`, `sg13cmos5l_slgcp_1`
  - sequential (ff or latch group) (14): `sg13cmos5l_dfrbp_1`, `sg13cmos5l_dfrbp_2`, `sg13cmos5l_dfrbpq_1`, `sg13cmos5l_dfrbpq_2`, `sg13cmos5l_dlhq_1`, `sg13cmos5l_dlhr_1`, `sg13cmos5l_dlhrq_1`, `sg13cmos5l_dllr_1`, `sg13cmos5l_dllrq_1`, `sg13cmos5l_sdfbbp_1`, `sg13cmos5l_sdfrbp_1`, `sg13cmos5l_sdfrbp_2`, `sg13cmos5l_sdfrbpq_1`, `sg13cmos5l_sdfrbpq_2`
  - tri-state enable cell (6): `sg13cmos5l_ebufn_2`, `sg13cmos5l_ebufn_4`, `sg13cmos5l_ebufn_8`, `sg13cmos5l_einvn_2`, `sg13cmos5l_einvn_4`, `sg13cmos5l_einvn_8`
  - constant tie-off (2): `sg13cmos5l_tiehi`, `sg13cmos5l_tielo`
- **pdk_restricted** (39 cells): the `pdk_counterpart` of each
  eligible project cell; a subset of `pdk_general`.

## Designs

- `add16`: arithmetic carry logic: a 16-bit adder, whose carry ripple is a long, mostly linear chain of XOR/XNOR and 2-3-input stages, so per-stage delay dominates (`flow/benchmark/designs/add16.v`, sha256 `4d16d1cc65d9de97085ef3372aa6668ca26e398aea42cd03e42b836e52350525`).
- `mult8x8`: a multiplier: 64 partial-product AND terms feeding a triangular array of adders, wide and shallow, so area rather than logic depth dominates (`flow/benchmark/designs/mult8x8.v`, sha256 `d6cbe1671228f10e50ba66d6b66d8a8860f138acfc16392583f3bcf4cac096d8`).
- `ctrl`: irregular Boolean logic: a hand-written masked priority encoder with shared product terms, mixed-polarity inputs and XOR/parity-like flags, exercising AOI/OAI/NAND/NOR mapping without any arithmetic inference (`flow/benchmark/designs/ctrl.v`, sha256 `0c819a28121eb40c7e1201b5a03c5db0cd1dfab975e3c8a6c5f7829ccbf79ab3`).

## Results per design and leg

| Design | Leg | Instances | Area (um2) | Worst delay (ns) | Worst path | Outputs proven |
|---|---|---|---|---|---|---|
| add16 | project | 104 | 1747.0656 | 1.537 | b[0] -> sum[15] | 2/2 |
| add16 | pdk_general | 82 | 847.3248 | 2.153 | a[0] -> sum[15] | 2/2 |
| add16 | pdk_restricted | 82 | 847.3248 | 2.153 | a[0] -> sum[15] | 2/2 |
| add16 | pdk_control | 82 | 847.3248 | 2.153 | a[0] -> sum[15] | 2/2 |
| mult8x8 | project | 360 | 7435.6128 | 1.668 | b[4] -> p[15] | 1/1 |
| mult8x8 | pdk_general | 320 | 3287.6928 | 2.648 | b[3] -> p[15] | 1/1 |
| mult8x8 | pdk_restricted | 320 | 3287.6928 | 2.648 | b[3] -> p[15] | 1/1 |
| mult8x8 | pdk_control | 320 | 3287.6928 | 2.648 | b[3] -> p[15] | 1/1 |
| ctrl | project | 45 | 858.0096 | 0.5572 | mask[1] -> flags[1] | 3/3 |
| ctrl | pdk_general | 40 | 413.6832 | 0.8262 | mask[0] -> flags[1] | 3/3 |
| ctrl | pdk_restricted | 40 | 413.6832 | 0.8262 | mask[0] -> flags[1] | 3/3 |
| ctrl | pdk_control | 40 | 413.6832 | 0.8262 | mask[0] -> flags[1] | 3/3 |

## Comparisons (preliminary synthesis results)

Ratios are the first leg over the second. The largest area deltas are per logic family
(drive variants summed), positive where the first leg has more.

| Design | Comparison | Area ratio | Delay ratio | Instance ratio | Largest area deltas by family (um2) |
|---|---|---|---|---|---|
| add16 | pdk_general | 2.0619x | 0.7139x | 1.2683x | nand2 +254.016, xnor2 +232.445, nor2 +121.565, a21oi +92.9376, inv +71.9712 |
| add16 | pdk_restricted | 2.0619x | 0.7139x | 1.2683x | nand2 +254.016, xnor2 +232.445, nor2 +121.565, a21oi +92.9376, inv +71.9712 |
| add16 | pdk_restricted | 1.0x | 1.0x | 1.0x |  |
| add16 | pdk_general | 1.0x | 1.0x | 1.0x |  |
| mult8x8 | pdk_general | 2.2617x | 0.6299x | 1.125x | xnor2 +1900.08, nor2 +518.918, nand2 +424.57, nand3 +274.176, a22oi +249.782 |
| mult8x8 | pdk_restricted | 2.2617x | 0.6299x | 1.125x | xnor2 +1900.08, nor2 +518.918, nand2 +424.57, nand3 +274.176, a22oi +249.782 |
| mult8x8 | pdk_restricted | 1.0x | 1.0x | 1.0x |  |
| mult8x8 | pdk_general | 1.0x | 1.0x | 1.0x |  |
| ctrl | pdk_general | 2.0741x | 0.6744x | 1.125x | xnor2 +146.563, nor2 +68.9472, nor3 +62.0928, mux2 +60.8832, nand2 +56.2464 |
| ctrl | pdk_restricted | 2.0741x | 0.6744x | 1.125x | xnor2 +146.563, nor2 +68.9472, nor3 +62.0928, mux2 +60.8832, nand2 +56.2464 |
| ctrl | pdk_restricted | 1.0x | 1.0x | 1.0x |  |
| ctrl | pdk_general | 1.0x | 1.0x | 1.0x |  |

- Repeated PDK control (pdk_control over pdk_general): equal counts, areas and delays on every design; area and delay ratios 1.00.
- Read against the ratified rows (area <= 1.00x, clock period within 10 %): `add16` area over pdk_general misses and delay within 10 %; `mult8x8` area over pdk_general misses and delay within 10 %; `ctrl` area over pdk_general misses and delay within 10 %. The clock-period row itself is graded by the routed benchmark (#30).

## Inputs

| Input | Path | sha256 |
|---|---|---|
| project_liberty | `sim/characterize/records/s5l_tt_1p20v_25c.lib` | `5b80e2acda6e43356fdbe0fc8ae7ed9f95c26a77363d429bb45f95642acc6843` |
| project_lef | `layout/lef/sg13cmos5l-stdcells.lef` | `12b056a096e03a7b9ade4acbffff26878c8bab360f454fa39f8146af2f3ec471` |
| catalog | `design/cells.json` | `abb752e1976149d36065d3179b670fffc636ee95252d8444918340772933c38e` |
| pdk_pin | `sim/pdk.json` | `347e850a98716441947d27c3bd057ff66368ab831a1625b0a4597a82634053b1` |
| pdk_liberty | `pdks/ihp-open-pdk/ihp-sg13cmos5l/libs.ref/sg13cmos5l_stdcell/lib/sg13cmos5l_stdcell_typ_1p20V_25C.lib` | `34163f3e7de9f854afac57332ba06f1739b78e7ac35660a8a5ddd39c570124ad` |
| pdk_lef | `pdks/ihp-open-pdk/ihp-sg13cmos5l/libs.ref/sg13cmos5l_stdcell/lef/sg13cmos5l_stdcell.lef` | `c47c436758ae87288324aa1f5a84fcc8faf813bf19df1a400b32258fff4e1219` |
| pdk_tech_lef | `pdks/ihp-open-pdk/ihp-sg13cmos5l/libs.ref/sg13cmos5l_stdcell/lef/sg13cmos5l_tech.lef` | `3edd5a1ad31e8307be537d0d1b85c3258fefeb21aac04aaa476e4f72de4cffd5` |
| project_genlib | `flow/benchmark/records/20261228-347caae/project.genlib` | `5a00a3b12e691eeac1aaef6d2386a27384b5676d7960b34749824a31e4fc0dbf` |
| pdk_general_genlib | `flow/benchmark/records/20261228-347caae/pdk_general.genlib` | `babeb009aa8573e3e0f9d52a227874584472f003f54b9f2be158509ec7648161` |
| pdk_restricted_genlib | `flow/benchmark/records/20261228-347caae/pdk_restricted.genlib` | `af58ff5311022736354107feeb21d0dd90f11e213d96e4cec2d2770669eb9b8d` |
| pdk_control_genlib | `flow/benchmark/records/20261228-347caae/pdk_control.genlib` | `babeb009aa8573e3e0f9d52a227874584472f003f54b9f2be158509ec7648161` |
| project_models | `flow/benchmark/records/20261228-347caae/project_func.v` | `37db1cb72a32a614c64bb1b7a3605127171441ec5c97dead8aa84e7eae3137d9` |
| pdk_general_models | `flow/benchmark/records/20261228-347caae/pdk_general_func.v` | `b596e241d9cf44c56dbeb4a9ce8cfae955a86e7d6a2426b0bb5f6496278da593` |
| pdk_restricted_models | `flow/benchmark/records/20261228-347caae/pdk_restricted_func.v` | `1b8ac31cae7171157aba35a1df0b61eb13800ea2830386703c9ed736c3b4151c` |
| pdk_control_models | `flow/benchmark/records/20261228-347caae/pdk_control_func.v` | `b596e241d9cf44c56dbeb4a9ce8cfae955a86e7d6a2426b0bb5f6496278da593` |
| add16_rtl | `flow/benchmark/designs/add16.v` | `4d16d1cc65d9de97085ef3372aa6668ca26e398aea42cd03e42b836e52350525` |
| mult8x8_rtl | `flow/benchmark/designs/mult8x8.v` | `d6cbe1671228f10e50ba66d6b66d8a8860f138acfc16392583f3bcf4cac096d8` |
| ctrl_rtl | `flow/benchmark/designs/ctrl.v` | `0c819a28121eb40c7e1201b5a03c5db0cd1dfab975e3c8a6c5f7829ccbf79ab3` |

## Observation: `abc -liberty` mapping

`abc -liberty`, Yosys converting a Liberty itself, on three inputs per design. Counts only, not a
measured leg (`benchmark.json` `diagnostics`). This library's committed Liberty carries no `area`,
so that mapping is area-blind; with `area` added from the LEF it comes within 1 % of the gate-library
mapping above (see `flow/benchmark/README.md`, "Why a gate library").

| Design | Liberty | Instances under `abc -liberty` | Gate-library instances (same leg) |
|---|---|---|---|
| add16 | project_committed_liberty | 78 | 104 |
| add16 | project_liberty_with_lef_area | 104 | 104 |
| add16 | pdk_general_committed_liberty | 82 | 82 |
| mult8x8 | project_committed_liberty | 301 | 360 |
| mult8x8 | project_liberty_with_lef_area | 362 | 360 |
| mult8x8 | pdk_general_committed_liberty | 315 | 320 |
| ctrl | project_committed_liberty | 38 | 45 |
| ctrl | project_liberty_with_lef_area | 45 | 45 |
| ctrl | pdk_general_committed_liberty | 40 | 40 |

## Reproduction

```
scripts/setup-env.sh && source .cache/env.sh   # PDK at the pin in sim/pdk.json
python3 flow/benchmark/run_benchmark.py --record <new record dir>
```

`flow/benchmark/README.md` describes the flow, the designs and its limits.
