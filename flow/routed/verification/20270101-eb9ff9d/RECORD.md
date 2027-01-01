# Verification of the December 31 clocked routes

The reference for each SAT proof is the benchmark RTL. Yosys expanded the final
routed Verilog with the corresponding synthesis record’s functional cell models.
Each proof covers one output bit for all input combinations.

| Design | Leg | Proven bits | Unproven bits | Transcript |
|---|---|---:|---:|---|
| add16 | project | 17 | 0 | [Yosys](add16/project/equiv.log) |
| add16 | pdk_restricted | 17 | 0 | [Yosys](add16/pdk_restricted/equiv.log) |
| mult8x8 | project | 16 | 0 | [Yosys](mult8x8/project/equiv.log) |
| mult8x8 | pdk_restricted | 16 | 0 | [Yosys](mult8x8/pdk_restricted/equiv.log) |
| ctrl | project | 6 | 0 | [Yosys](ctrl/project/equiv.log) |
| ctrl | pdk_restricted | 6 | 0 | [Yosys](ctrl/pdk_restricted/equiv.log) |

## Project block streams

| Design | Instances | Signal nets | Checked / expected terminals | Open nets | Shorted islands | Gate-level LVS | Anchored / expected I/O | Power | Curated DRC findings |
|---|---:|---:|---:|---:|---:|---|---:|---|---:|
| [add16](add16/project/block.gds) | 104 | 137 | [370 / 370](add16/project/pins.json) | 0 | 0 | [match](add16/project/lvs.json.gz) | 50 / 50 | mismatch | [578](add16/project/drc.json.gz) |
| [mult8x8](mult8x8/project/block.gds) | 360 | 376 | [1201 / 1201](mult8x8/project/pins.json) | 0 | 0 | [match](mult8x8/project/lvs.json.gz) | 32 / 32 | mismatch | [2096](mult8x8/project/drc.json.gz) |
| [ctrl](ctrl/project/block.gds) | 45 | 59 | [169 / 169](ctrl/project/pins.json) | 0 | 0 | [match](ctrl/project/lvs.json.gz) | 20 / 20 | mismatch | [251](ctrl/project/drc.json.gz) |

Each pin table maps a logical terminal to the conductor island reached in that block’s GDS.
An open splits one intended signal net across islands. A short puts distinct nets on
one island, including a signal touching a supply pin. The counts cover signal terminals.
An unresolved terminal makes the result incomplete. LVS uses cell interfaces
and anchors the top-level signal ports by name. Device interiors are outside this block comparison.

The blocks have no routed power grid. The separate power check reports the following
counts of distinct nets reached by each supply pin across the placed instances.

| Design | VDD nets | VSS nets |
|---|---:|---:|
| add16 | 40 | 40 |
| mult8x8 | 139 | 133 |
| ctrl | 12 | 11 |

## Curated SG13CMOS5L deck

| Rule or coverage | add16 | mult8x8 | ctrl |
|---|---:|---:|---:|
| `activ.space.1` | 372 | 1434 | 205 |
| `nwell.enclosing.pactiv.1` | 170 | 592 | 44 |
| `nwell.space.1` | 2 | 4 | 0 |
| `nwell.space.2` | 34 | 66 | 2 |
| Rules checked | 39 | 39 | 39 |
| Rules inapplicable | 6 | 6 | 6 |

The compressed JSON reports contain every marker, its rule and location, the deck scope,
and the checked and inapplicable rules.
The benchmark’s zero-DRC criterion is unmet on these placements.
The curated deck covers part of the PDK rules. The PDK runset was not run on these blocks.
Pin coverage applies to these three project designs at one utilization and seed.
The PDK leg has logic proofs only.

### Flipped rows without routing

Three stacked `s5l_inv_1` cells share both rails, with the outer two flipped as in the
placed rows. No DEF, router output or block assembly is involved.

| Row offset | `activ.space.1` | `nwell.enclosing.pactiv.1` | Evidence |
|---|---:|---:|---|
| 0 nm | 4 | 0 | [Stream](controls/flipped-rows/aligned/block.gds) · [DRC](controls/flipped-rows/aligned/drc.json.gz) |
| 420 nm | 4 | 4 | [Stream](controls/flipped-rows/one-site/block.gds) · [DRC](controls/flipped-rows/one-site/drc.json.gz) |

The cell geometry alone therefore produces both rules when flipped rows abut. The rail
taps extend past the cell boundary toward the neighbouring row’s transistors. The earlier
[cell and row census](../../../../layout/drc-lvs/README.md) is clean on single cells and
single rows, which have no neighbour across a rail. The blocks also have no filler cells.

## Negative controls

Replacing the inverter driving `ctrl.flags[0]` with a buffer produced a SAT counterexample
on that bit. The other five output bits proved. [Mutated Verilog](controls/inverted-output/as_routed.v) · [SAT transcript](controls/inverted-output/equiv.log)

Removing the Via1 at (16800, 7560) DEF units split the formerly connected `_52_/Y` and
`PIN/flags[0]` onto different islands. Both terminals still had conductor geometry.
[Compressed DEF](controls/open-via/ctrl.def.gz) · [Stream](controls/open-via/block.gds) · [Terminal islands](controls/open-via/pins.json)

## Provenance and replay

- Yosys 0.67+post (git sha1 b8e7da6f40ae8f552c116bf6c359b07c6533e159, Release, GNU /usr/bin/c++ 13.3.0).
- klt 0.10.9 at `af4268097dde4c1abbd3bc862dd3fa95b6c5e952`, KLayout 0.30.14, Python 3.12.3.
- IHP SG13CMOS5L technology LEF and stream layer map at `f7bca32694fe3d58be0cc7d9df4b9f5db7161a14`.

The manifest gives SHA-256 digests for the tools, source files, streams and reports,
and lists each proven and unproven bit. The replay uses the saved technology inputs.
[Manifest](verification.json) · [Replay commands](../../README.md#verify-the-clocked-routes)
