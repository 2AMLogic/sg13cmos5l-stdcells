# s5l_mux4_1: compound gate vs mux tree (issue #360)

Everything here is **SIMULATED** (never measured) and **pre-layout**. All files
are new; no existing record, netlist, Liberty file or pin changed.

## Recommendation: keep the compound gate

Do not adopt the mux tree as it is under the name `s5l_mux4_1`. It drives much
less than the cell it would replace.

| | tree relative to compound |
|---|---|
| largest passing grid load at SS (all delays <= 2.5074 ns) | **0.108 pF**, compound >= 0.3 pF |
| output slew | about 2x at mid and large loads; up to 3.79 ns at SS, 0.3 pF |
| delay, median per arc | SS 0.95x to 1.60x (see `comparison.md` for TT and FF) |
| delay at small loads | lower on several arcs, mostly the select arcs |
| input capacitance | 0.27x to 0.41x |
| mean leakage | 0.36x to 0.45x |

The savings are real, so the circuit is worth revisiting. A candidate is to
double the output stage (`XMN10`-`XMN13` to 1480 nm, `XMP10`-`XMP13` to
2240 nm, each as two fingers). **That circuit was not simulated**, so this is a
follow-up to measure and not a recommended size change. It would also add load
on `X0_i` and `X1_i`, and upstream's placement result covers only the
single-finger circuit.

Both results omit layout parasitics. Upstream reports about 59 um of
unquantified Metal1 routing inside the mux tree, which this simulation does not
include. Keeping the compound gate leaves `s5l_mux4_1` without a layout here.

## Function

Both circuits give the `design/cells.json` value of `X` for all 64 input states
at all three corners (`functional/results.json`, DC operating points,
ngspice-47; no mismatch).

## Traceability and comparability

- `netlists/s5l_mux4_1.spice` is a byte-identical copy of
  `layout/mux4/lvs/netlists/s5l_mux4_1.spice` in `2AMLogic/sg13g2-stdcells` at
  `7e6c9fe4a7dab818e7073f44d1281017e831a48b` (PR #528), sha256 `e2bfd168...`.
- Netlist hash, klt and ngspice for every number are in the Sources table of
  `comparison.md`. Same PDK commit (`f7bca326...`), models and 7 x 7 grid.
- **Engine mismatch at TT:** compound ngspice-46, tree ngspice-47. klt builds
  differ at FF and SS; at TT the compound cell's exact build is not recorded
  (see the Sources table).
- The compound gate was rerun at two of the 49 grid points per corner with
  today's tools (`control/`). Observed delays and output slews moved by at most
  2.9 % at the mid-grid point and 7.1 % at the smallest slew and load (A1-A3
  fall delay), and leakage by at most 0.15 %. The other 47 grid points have no
  measured toolchain bound.
- Input capacitance moved by at most 0.15 % **at the first grid point only**,
  where klt takes it for the 7 x 7 records. A one-point request at mid-grid
  also moves the capacitance stimulus, so its values differ by up to 45 %
  (FF A0: 0.0127442 pF against 0.0088046 pF) and are not a toolchain delta.
- The `netlist_sha256` in the older mux4 provenance files is klt's hash of the
  generated testbench, not of the netlist file, so it does not match the file.
  The compound records were made from the file at sha256 `83c6755d...`, which
  differs from today's only in a header comment (`compare.py` checks the body).
- The unsplit SS tree run hit the 3400 s ngspice timeout. The SS record comes
  from a `--split-grid 4` run, submitted concurrently by `parallel_legs.py`.

## Files

| path | what |
|---|---|
| `comparison.md`, `comparison.csv` | per-arc delay and slew, capacitance, leakage per state, passing load, slews over the limit; written by `compare.py` (`--check` verifies) |
| `records/` | tree Liberty and provenance per corner |
| `requests/`, `gen_requests.py` | the six per-circuit requests; the `tree` three were run |
| `control/` | `run_control.py`, its test, and its two result files; reruns write to the scratch directory |
| `functional/` | `check_functional.py` and its results |

`control/run_control.py <scratch> --collect-only --out <new-output-dir>`
collects the completed points from a previous run. Each klt attempt has a
fresh directory so a retry cannot use an earlier simulation report. Completed
point caches from the earlier collector need a fresh scratch directory because
their stamps could include results from a resumed leg. The generated comparison
shows the producing klt and ngspice versions on each control row.

Liberty arcs hold one side-input state each; delays for other states were not
characterized.
