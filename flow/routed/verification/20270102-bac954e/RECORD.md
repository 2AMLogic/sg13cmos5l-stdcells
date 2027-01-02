# Verification of the filled routes in `flow/routed/records/20270102-bac954e`

The reference for each SAT proof is the benchmark RTL. Yosys expanded the final
routed Verilog with the corresponding synthesis record's functional cell models.
Each proof covers one output bit for all input combinations.

| Design | Leg | Proven bits | Unproven bits | Transcript |
|---|---|---:|---:|---|
| add16 | project | 17 | 0 | [Yosys](add16/project/equiv.log) |
| add16 | pdk_restricted | 17 | 0 | [Yosys](add16/pdk_restricted/equiv.log) |
| mult8x8 | project | 16 | 0 | [Yosys](mult8x8/project/equiv.log) |
| mult8x8 | pdk_restricted | 16 | 0 | [Yosys](mult8x8/pdk_restricted/equiv.log) |
| ctrl | project | 6 | 0 | [Yosys](ctrl/project/equiv.log) |
| ctrl | pdk_restricted | 6 | 0 | [Yosys](ctrl/pdk_restricted/equiv.log) |

## Filled project block streams

Each stream is the filled DEF with every abstract replaced by its cell GDS.
The probe maps each expected signal terminal, and each VDD and VSS pin of every
logic cell and filler, to the conductor island it reaches. A short puts distinct
nets on one island, a signal touching a rail included. Rails are the distinct
islands each supply reaches against the rails the DEF rows draw. A well is an
N-well island; it is tied when Activ and nSD inside it meet Metal1 through a Cont.

| Design | Verdict | Logic cells | Fillers | Signal nets | Checked / expected terminals | Open nets | Shorted islands | Gate-level LVS | Anchored / expected I/O | VDD nets / rails | VSS nets / rails | Well islands / untied | Curated DRC findings |
|---|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|
| [add16](add16/project/block.gds) | **pass** | 101 | 1281 | 134 | [369 / 369](add16/project/pins.json) | 0 | 0 | [match](add16/project/lvs.json.gz) | 50 / 50 | 9 / 9 | 10 / 10 | 9 / 0 | [0](add16/project/drc.json.gz) |
| [mult8x8](mult8x8/project/block.gds) | **pass** | 345 | 5448 | 361 | [1156 / 1156](mult8x8/project/pins.json) | 0 | 0 | [match](mult8x8/project/lvs.json.gz) | 32 / 32 | 19 / 19 | 19 / 19 | 19 / 0 | [0](mult8x8/project/drc.json.gz) |
| [ctrl](ctrl/project/block.gds) | **pass** | 41 | 563 | 55 | [161 / 161](ctrl/project/pins.json) | 0 | 0 | [match](ctrl/project/lvs.json.gz) | 20 / 20 | 6 / 6 | 7 / 7 | 6 / 0 | [0](ctrl/project/drc.json.gz) |

### Curated SG13CMOS5L deck on the filled streams

| Rule or coverage | add16 | mult8x8 | ctrl |
|---|---:|---:|---:|
| Rules checked | 39 | 39 | 33 |
| Rules inapplicable | 6 | 6 | 12 |

The three filled placements pass every rule the curated deck checks.
The curated deck covers part of the PDK rules; the PDK runset was not run on these blocks.
The PDK leg has logic proofs only. On both legs OpenRCX read the unfilled routing
database. The reported delays omit coupling between signal wires and filler rails.

## Control: the same DEF without fillers

| Design | VDD nets / rails | VSS nets / rails | Curated DRC findings | N-well rules |
|---|---:|---:|---:|---|
| [add16](add16/unfilled/block.gds) | 38 / 9 | 40 / 10 | [24](add16/unfilled/drc.json.gz) | `nwell.space.1` x3, `nwell.space.2` x18, `nwell.width.1` x3 |
| [mult8x8](mult8x8/unfilled/block.gds) | 139 / 19 | 148 / 19 | [107](mult8x8/unfilled/drc.json.gz) | `nwell.space.1` x10, `nwell.space.2` x88, `nwell.width.1` x9 |
| [ctrl](ctrl/unfilled/block.gds) | 14 / 6 | 15 / 7 | [14](ctrl/unfilled/drc.json.gz) | `nwell.space.2` x14 |

After fill each supply is one net per drawn rail. Without it the rails are cut at
every empty site and the wells of neighbouring cells fall under the N-well rules.
The controls in `layout/fill/controls/` isolate each rule on two cells.

## Negative controls

Replacing the inverter `_44_` that drives `ctrl.flags[0]`
with a buffer produced a SAT counterexample on that bit. The other bits proved.
[Mutated Verilog](controls/inverted-output/as_routed.v) · [SAT transcript](controls/inverted-output/equiv.log)

Removing the via `NEW Metal1 ( 18060 10920 ) Via1_YY ;` from net `flags[0]` split that net's
terminals onto different islands. All its terminals still had conductor geometry,
no short appeared and no terminal was lost.
[Compressed DEF](controls/open-via/ctrl.def.gz) · [Stream](controls/open-via/block.gds) · [Terminal islands](controls/open-via/pins.json)

Adding `NEW Metal1 ( 38880 20160 ) Via1_YY` to `_02_` put a Metal1 landing
in a gap between rows. The signal stayed connected without a short before fill.
After fill the probe found exactly one short, to `VDD` on
`FILLER_ROW_5_87`. All signal terminals remained covered, with no opens.

| Via control | DEF | Stream | Terminal islands |
|---|---|---|---|
| Before fill | [DEF](controls/rail-short/unfilled/ctrl.def.gz) | [GDS](controls/rail-short/unfilled/block.gds) | [Probe](controls/rail-short/unfilled/pins.json) |
| After fill | [DEF](controls/rail-short/ctrl.def.gz) | [GDS](controls/rail-short/block.gds) | [Probe](controls/rail-short/pins.json) |

### Flipped rows without routing

Three stacked `s5l_inv_1` cells share both rails, the outer two flipped as the rows are placed.
With the tap-column cells both offsets are clean; a finding here would be cell geometry.

| Row offset | Findings | Evidence |
|---|---:|---|
| 0 nm | 0 | [Stream](controls/flipped-rows/aligned/block.gds) · [DRC](controls/flipped-rows/aligned/drc.json.gz) |
| 420 nm | 0 | [Stream](controls/flipped-rows/one-site/block.gds) · [DRC](controls/flipped-rows/one-site/drc.json.gz) |

## Provenance and replay

- Yosys 0.67+post (git sha1 b8e7da6f40ae8f552c116bf6c359b07c6533e159, Release, GNU /usr/bin/c++ 13.3.0).
- klt 0.10.9 at `af4268097dde4c1abbd3bc862dd3fa95b6c5e952`, KLayout 0.30.14, Python 3.13.18.
- IHP SG13CMOS5L technology LEF and stream layer map at `f7bca32694fe3d58be0cc7d9df4b9f5db7161a14`.
- Routed record `flow/routed/records/20270102-bac954e`; every input is cross-checked against its digests.

The manifest gives SHA-256 digests for the tools, source files, streams and reports.
[Manifest](verification.json) · [Replay commands](../../README.md#verify-the-filled-routes)
