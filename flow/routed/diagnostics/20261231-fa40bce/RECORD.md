# Why clocked placement overflowed the project rows

The project TT Liberty omitted cell `area`. During timing-driven global
placement, OpenROAD's `fullyRebuffer` pass could add buffers at zero cost in
its area model. Detailed placement had to fit their full LEF footprints.
Adding **only the three buffer areas** to a scratch copy of the Liberty
eliminated the growth on all three December 28 clocked requests.

| Project design | First pass inserts, original → with areas | Detailed placement utilization, original → with areas | With areas | Router violations |
|---|---:|---:|---|---:|
| [ctrl](ctrl/response.json) | 95 → 0 | 126.2% → 56.4% | routed | 0 |
| [add16](add16/response.json) | 193 → 0 | 117.2% → 52.0% | routed | 0 |
| [mult8x8](mult8x8/response.json) | 782 → 0 | 113.1% → 51.9% | routed | 0 |

The original three project runs stopped at `DPL-0038`. All three original
PDK runs routed with zero timing-driven area growth. The table uses the
archived originals and the diagnostics here. A fresh `ctrl` control reproduced
the original insertion counts, utilization and error. Pin connectivity in
the three successful responses is still `unchecked`.
[Original requests and logs](../../records/20261228-9e674fe/RECORD.md#the-clock-is-not-given-to-place-and-route) ·
[Control log](ctrl-baseline/par.log)

## Which pass inserted the buffers

Specifying the 10 ns virtual clock enables `global_placement -timing_driven`
in klt's placement script. Both I/O delays are 2 ns. In the first
iteration on `ctrl`, the electrical repair table ends with zero resizes,
buffers and repaired nets. The **next** table counts buffers removed and
inserted by full rebuffering. [Control log](ctrl-baseline/par.log)

```text
Iteration |   Area    | Resized | Buffers | Nets repaired | Remaining
    final |     +0.0% |       0 |       0 |             0 |         0
   Iter   |    Area   | Removed | Inserted |   Pins
          |           | Buffers | Buffers  | Remaining
    final |   +125.0% |       0 |       95 |         0
[INFO GPL-0106] Timing-driven: worst slack 5.2656777e-09
[INFO GPL-0107] Timing-driven: repair_design delta area: 1072.512 um^2 (+110.47%)
```

With placement parasitics, `Resizer::findResizeSlacks` calls electrical
`repairDesign` and then `fullyRebuffer`. The latter optimizes each eligible
signal driver's tree for timing and then minimizes area subject to a
relaxed slack target. This runs even with positive setup slack. A buffer's
cost comes from `LibertyCell::area()`, which defaults to zero. A buffered tree
can therefore tie an unbuffered one on area. GPL-0107 reports the combined
physical growth. The standalone `repair_timing` later reports
`[INFO RSZ-0098] No setup violations found`.
[Call order](https://github.com/The-OpenROAD-Project/OpenROAD/blob/6cb3f2b704604a8961573218e1c8adaae9fe9937/src/rsz/src/Resizer.cc#L3170-L3194) ·
[Slack target and area recovery](https://github.com/The-OpenROAD-Project/OpenROAD/blob/6cb3f2b704604a8961573218e1c8adaae9fe9937/src/rsz/src/Rebuffer.cc#L2236-L2315) ·
[Buffer area cost](https://github.com/The-OpenROAD-Project/OpenROAD/blob/6cb3f2b704604a8961573218e1c8adaae9fe9937/src/rsz/src/BufferedNet.cc#L239) ·
[OpenSTA default](https://github.com/The-OpenROAD-Project/OpenSTA/blob/509913b1398b36eda23caa1f1f380167465dceee/include/sta/Liberty.hh#L666)

Iteration two removed 95 buffers and inserted 94. The final control and
area-only runs show the effect at legalization. [Control](ctrl-baseline/par.log) ·
[With buffer areas](ctrl/par.log)

```text
[INFO DPL-0009] Utilization: 126.2%
[ERROR DPL-0038] Utilization greater than 100%, impossible to legalize
```

```text
[INFO GPL-1013] Total timing-driven delta area: 0.00 (+0.00%)
[INFO DPL-0009] Utilization: 56.4%
[INFO DRT-0199]   Number of violations = 0.
```

## Liberty inputs at 1.20 V and 25 °C

| Attribute | Project `s5l` | PDK `sg13cmos5l_stdcell` |
|---|---|---|
| Buffer cell `area`, drives 1 / 2 / 4 (µm²) | Absent in all 40 cells. Probe supplies 5.6448 / 11.2896 / 15.5232 to the buffers | 7.2576 / 9.072 / 14.5152 |
| Time / capacitance units, slew and delay thresholds | 1 ns / 1 pF, 20–80% slew, 50% delay | Same |
| `default_max_transition` / explicit buffer input `max_transition` (ns) | 2.5074 / absent | 2.5074 / 2.5074 |
| Buffer output `max_capacitance`, drives 1 / 2 / 4 (pF) | 0.3 / 0.3 / 0.3 | 0.3 / 0.6 / 1.2 |
| Buffer output `min_capacitance` (pF) | Absent | 0.001 |
| `default_max_capacitance` (pF) / `default_max_fanout` / `default_fanout_load` | Absent | 0.3 / 8 / 1 |
| Default input / inout / output pin capacitance (pF) | Absent | 0.006 / 0.006 / 0 |
| Wire-load model and selection | Absent | Tables present, default model `1k` |

The probe changes one attribute. Each inserted value is the product of
the matching buffer's LEF `SIZE` dimensions. It retains all timing tables,
pin capacitances, electrical limits and request settings. The tighter
project limits on the 2× and 4× buffers also apply in the successful runs.
[Three-line Liberty change](buffer-area.patch) ·
[Archived project LEF](../../records/20261228-9e674fe/inputs/layout/lef/sg13cmos5l-stdcells.lef) ·
[Project Liberty](../../records/20261228-9e674fe/inputs/sim/characterize/records/s5l_tt_1p20v_25c.lib) ·
[Pinned PDK Liberty](https://github.com/IHP-GmbH/IHP-Open-PDK/blob/f7bca32694fe3d58be0cc7d9df4b9f5db7161a14/ihp-sg13cmos5l/libs.ref/sg13cmos5l_stdcell/lib/sg13cmos5l_stdcell_typ_1p20V_25C.lib)

Both `ctrl` runs report `ORD-2056` for **`s5l_mux4_1`**. It is characterized
in Liberty and already in the request's `dont_use`. Its compound-gate
layout requires 15 Metal1 channel tracks where the row allows one, so the
LEF contains 39 masters for 40 Liberty cells. [Request](ctrl/request.json) ·
[Layout census](../../../../layout/census.md)

For production views, supply each available LEF footprint as `cells[].area`
in the characterization request generator. Pinned klt 0.10.9 passes the
field to its Liberty writer. Publish a fresh version of the views using the
LEF revision they describe. [Request generator](../../../../sim/characterize/gen_requests.py) ·
[klt characterization](https://github.com/2AMLogic/klayout-tools/blob/af4268097dde4c1abbd3bc862dd3fa95b6c5e952/src/klayout_tools/characterize.py#L1920) ·
[Liberty writer](https://github.com/2AMLogic/klayout-tools/blob/af4268097dde4c1abbd3bc862dd3fa95b6c5e952/src/klayout_tools/liberty_writer.py#L210-L211)

## Reproduce the clocked control and probe

These runs used klt 0.10.9, the Linux x86-64 OpenROAD binary
`26Q3-1510-g6cb3f2b704` from the pinned `openroad/orfs` image, and the
PDK views identified by the December 28 record's `pdk_files` hashes.
The stage logs use portable paths and omit trailing whitespace.
[OpenROAD image pin](https://github.com/2AMLogic/klayout-tools/blob/af4268097dde4c1abbd3bc862dd3fa95b6c5e952/scripts/install-openroad-docker.sh) ·
[Input hashes](../../records/20261228-9e674fe/routed.json)

Run from the repository root after sourcing `.cache/env.sh`. This stages
the December 28 pre-redraw inputs in a fresh scratch directory and saves
both responses and stage logs there. Set `design` to `add16` or `mult8x8`
for the other requests. The successful responses record the patched Liberty
SHA-256 `810e8a7278c111f1cb4fc918ed6127cd16f639832d2bd56b333118f0eb7e48f1`
and the mapped netlist digest under `provenance`. The original Liberty
SHA-256 is `5b80e2acda6e43356fdbe0fc8ae7ed9f95c26a77363d429bb45f95642acc6843`.

```bash
.venv/bin/python -I - <<'PY'
from pathlib import Path
import subprocess, sys, tempfile

flow = Path("flow/routed").resolve()
sys.path.insert(0, str(flow))
from run_routed import Runner, load

design = "ctrl"
archive = flow / "records/20261228-9e674fe"
inputs = archive / "inputs"
config = load(inputs / "flow/routed/config.json")
request = load(archive / design / "project/clocked_attempt/request.json")
netlist = inputs / config["synthesis_record"] / design / "project" / f"{design}.v"
scratch = Path(tempfile.mkdtemp()).resolve()
runner = Runner(config, scratch)
runner.stage_pdk(inputs)
runner.par(scratch / "run-original", request, netlist, scratch / "original")
patch = flow / "diagnostics/20261231-fa40bce/buffer-area.patch"
subprocess.run(["patch", "-p0", "-i", str(patch)], cwd=runner.root / "files", check=True)
runner.par(scratch / "run-area", request, netlist, scratch / "with-area")
print(scratch)
PY
```
