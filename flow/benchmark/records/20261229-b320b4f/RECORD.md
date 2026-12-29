# Synthesis-stage benchmark record (issue #352)

Written by `flow/benchmark/run_benchmark.py`; `benchmark.json` is the machine-readable copy, with
eligible and excluded cells, counts by type, paths and hashes. Every number is **simulated**
(synthesis and pre-route static timing), not measured, and every ratio is a **preliminary
synthesis result**. The ratified area, energy and clock-period rows are graded by the routed
comparison (#30); this record gives no verdict on them.

- Tools: iverilog 13.0, openroad 26Q3-1510-g6cb3f2b704, yosys 0.67+post.
- PDK `ihp-sg13cmos5l` at commit `f7bca32694fe3d58be0cc7d9df4b9f5db7161a14`.
- Constraints on every leg: 10.0 ns virtual clock, 2.0 ns input and
  2.0 ns output delay (both excluded from the delay), input slew
  0.0966 ns, output load 0.0234 pF, no wire parasitics.
- Mapping: synth -noabc; abc -genlib <leg> -D 10000; genlib generated from each leg's selected cells (cell area and Liberty function, unit pin delay).
- Proof: Yosys miter -equiv -make_outputs of the mapped netlist (cells expanded to their Liberty functions) against the design's RTL, then one sat -prove gold_<output> gate_<output> per output port of the RTL, a vector port as a whole: the record names every output's verdict and an unproven output fails the run; the census rejects any instance outside the selected set and any logic left unmapped
- Stimulus: seed 1, 1000 vectors per design; per design, `vector_count` words of Python random.Random(seed).getrandbits over the RTL's input ports concatenated in declaration order (first port most significant); every leg applies the same ordered vectors.
- Activity: zero-delay gate-level simulation (Icarus), one vector per cycle: toggles per cycle and high-time fraction of every instance pin, functional toggles only (no glitching).
- Power: set_power_activity on every instance pin, then report_power in the timing session, under the same virtual period, output load and absent parasitics.
- Energy: energy_pj = total power in mW x vector_count x clock_period_ns (mW*ns = pJ); total power is internal + switching + leakage. It is a **simulated**, preliminary synthesis-stage figure:
  no glitching and no wire capacitance. The routed energy row is graded by #30.
- **Stale project timing and power data:** the project TT Liberty used for delay and energy
  predates the 1680 nm resize of `s5l_nand3_1`, `s5l_nand3b_1` and `s5l_nand4_1`. The LEF (and so
  the area) is the redrawn one; delay and energy of those three cells are not (#220).

## Designs

- `add16`: arithmetic carry logic: a long, mostly linear carry chain, so per-stage delay dominates (`flow/benchmark/designs/add16.v`).
- `ctrl`: irregular Boolean logic: a hand-written masked priority encoder with shared product terms and parity-like flags, mapped without any arithmetic inference (`flow/benchmark/designs/ctrl.v`).
- `mult8x8`: a multiplier: partial products feeding a triangular adder array, wide and shallow, so area rather than logic depth dominates (`flow/benchmark/designs/mult8x8.v`).

## Results per design and leg

| Design | Leg | Instances | Area (um2) | Worst delay (ns) | Slack (ns) | Outputs proven | Internal (mW) | Switching (mW) | Leakage (mW) | Total (mW) | Energy (pJ) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| add16 | pdk_control | 82 | 847.3248 | 2.153 | 3.847 | 2 | 0.0177688 | 0.027984 | 1.13365e-05 | 0.0457641 | 457.641181 |
| add16 | pdk_general | 82 | 847.3248 | 2.153 | 3.847 | 2 | 0.0177688 | 0.027984 | 1.13365e-05 | 0.0457641 | 457.641181 |
| add16 | pdk_restricted | 82 | 847.3248 | 2.153 | 3.847 | 2 | 0.0177688 | 0.027984 | 1.13365e-05 | 0.0457641 | 457.641181 |
| add16 | project | 104 | 1747.0656 | 1.537 | 4.463 | 2 | 0.0245456 | 0.0355525 | 1.86207e-05 | 0.0601168 | 601.167922 |
| ctrl | pdk_control | 40 | 413.6832 | 0.826 | 5.174 | 3 | 0.00746802 | 0.00863117 | 5.47131e-06 | 0.0161047 | 161.046664 |
| ctrl | pdk_general | 40 | 413.6832 | 0.826 | 5.174 | 3 | 0.00746802 | 0.00863117 | 5.47131e-06 | 0.0161047 | 161.046664 |
| ctrl | pdk_restricted | 40 | 413.6832 | 0.826 | 5.174 | 3 | 0.00746802 | 0.00863117 | 5.47131e-06 | 0.0161047 | 161.046664 |
| ctrl | project | 45 | 858.0096 | 0.557 | 5.443 | 3 | 0.00860892 | 0.0113299 | 8.92724e-06 | 0.0199477 | 199.477145 |
| mult8x8 | pdk_control | 320 | 3287.6928 | 2.648 | 3.352 | 1 | 0.057221 | 0.0725795 | 4.2174e-05 | 0.129843 | 1298.426068 |
| mult8x8 | pdk_general | 320 | 3287.6928 | 2.648 | 3.352 | 1 | 0.057221 | 0.0725795 | 4.2174e-05 | 0.129843 | 1298.426068 |
| mult8x8 | pdk_restricted | 320 | 3287.6928 | 2.648 | 3.352 | 1 | 0.057221 | 0.0725795 | 4.2174e-05 | 0.129843 | 1298.426068 |
| mult8x8 | project | 360 | 7435.6128 | 1.668 | 4.332 | 1 | 0.0864611 | 0.0917427 | 7.37545e-05 | 0.178278 | 1782.775071 |

## Comparisons (preliminary synthesis results)

Differences are of the numerator leg relative to the denominator leg. Family deltas are
count x area summed over drive variants, numerator minus denominator.

| Design | Numerator / denominator | Area ratio | Area | Delay ratio | Pre-route delay | Energy ratio | Total energy | Largest area deltas by family (um2) |
|---|---|---|---|---|---|---|---|---|
| add16 | pdk_control/pdk_general | 1.0x | equal | 1.0x | equal | 1.0x | equal | none |
| add16 | pdk_general/pdk_restricted | 1.0x | equal | 1.0x | equal | 1.0x | equal | none |
| add16 | project/pdk_general | 2.0619x | 106 % larger | 0.7139x | 29 % shorter | 1.3136x | 31 % higher | a21oi +92.9376, inv +71.9712, nand2 +254.016, nor2 +121.565, xnor2 +232.445 |
| add16 | project/pdk_restricted | 2.0619x | 106 % larger | 0.7139x | 29 % shorter | 1.3136x | 31 % higher | a21oi +92.9376, inv +71.9712, nand2 +254.016, nor2 +121.565, xnor2 +232.445 |
| ctrl | pdk_control/pdk_general | 1.0x | equal | 1.0x | equal | 1.0x | equal | none |
| ctrl | pdk_general/pdk_restricted | 1.0x | equal | 1.0x | equal | 1.0x | equal | none |
| ctrl | project/pdk_general | 2.0741x | 107 % larger | 0.6743x | 33 % shorter | 1.2386x | 24 % higher | mux2 +60.8832, nand2 +56.2464, nor2 +68.9472, nor3 +62.0928, xnor2 +146.563 |
| ctrl | project/pdk_restricted | 2.0741x | 107 % larger | 0.6743x | 33 % shorter | 1.2386x | 24 % higher | mux2 +60.8832, nand2 +56.2464, nor2 +68.9472, nor3 +62.0928, xnor2 +146.563 |
| mult8x8 | pdk_control/pdk_general | 1.0x | equal | 1.0x | equal | 1.0x | equal | none |
| mult8x8 | pdk_general/pdk_restricted | 1.0x | equal | 1.0x | equal | 1.0x | equal | none |
| mult8x8 | project/pdk_general | 2.2617x | 126 % larger | 0.6299x | 37 % shorter | 1.373x | 37 % higher | a22oi +249.782, nand2 +424.57, nand3 +274.176, nor2 +518.918, xnor2 +1900.08 |
| mult8x8 | project/pdk_restricted | 2.2617x | 126 % larger | 0.6299x | 37 % shorter | 1.373x | 37 % higher | a22oi +249.782, nand2 +424.57, nand3 +274.176, nor2 +518.918, xnor2 +1900.08 |

The control leg `pdk_control` reproduced the counts, areas, delays and energy of `pdk_general`
exactly on every design (a difference fails the run).

## Checking and reproducing

```
python3 flow/benchmark/run_benchmark.py --record <this record> --check
# without the PDK: the record's own evidence only
python3 flow/benchmark/run_benchmark.py --record <this record> --check --record-local
scripts/setup-env.sh && source .cache/env.sh
python3 flow/benchmark/run_benchmark.py --record <new record dir>
```
