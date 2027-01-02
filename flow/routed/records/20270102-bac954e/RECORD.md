# Filled routed comparison (issue #401)

Written by `flow/routed/run_routed.py`; `routed.json` is the machine-readable copy.
**Preliminary**: typical corner only (tt / 1.20 V / 25 C), pre-layout cell timing (the project
Liberty is characterized from schematic netlists), and the abutment and coverage limits below.
Every number is **simulated**, not measured. It grades no spec row; #30 owns the graded comparison.

- klt 0.10.9 (the repo pin), openroad 26Q3-1510-g6cb3f2b704.
- PDK `ihp-sg13cmos5l` at commit `f7bca32694fe3d58be0cc7d9df4b9f5db7161a14`.
- Input netlists: the mapped netlists of `flow/benchmark/records/20270102-bac954e`.

## Shared request settings

| Setting | Value |
|---|---|
| Clock | 10.0 ns virtual clock; input delay 2.0 ns, output delay 2.0 ns; input slew 0.0966 ns; output load 0.0234 pF |
| Where the clock applies | place-and-route and extracted-wire STA on both legs |
| Target utilization | 50 % |
| Requested placement density | 0.60 |
| Floorplan | `utilization`, aspect ratio 1.0, core margin 2.0 um, snapped by OpenROAD to each library's site (`S5LCore` 0.42 x 3.36 um, `CoreSite` 0.48 x 3.78 um) |
| IO pins | Metal3 horizontal edges, Metal2 vertical |
| Signal routing layers | Metal2 to TopMetal1 |
| Power grid | none on either leg: no straps, taps or endcaps (`request.power` omitted); empty sites are filled after routing (see Fill) |
| Antenna repair | off on both legs (`antenna_diode: null`); the antenna check still runs |
| Seed | 1 |
| Wire extraction | OpenRCX with the PDK's `libs.tech/librelane/IHP_rcx_patterns.rules` |

## Placement areas and cell timing

The December 28 clocked project runs stopped at legalization (DPL-0038).
OpenROAD's rebuffering pass had assigned zero area cost to buffers.
This run supplies the LEF macro width × height in µm² for each matching project Liberty cell.
Both place-and-route and extracted-wire STA read that staged Liberty. The PDK leg uses its synthesis Liberty.
[Earlier comparison](../20261228-9e674fe/RECORD.md) · [Clocked placement diagnosis](../../diagnostics/20261231-fa40bce/RECORD.md)

- [Input project Liberty](inputs/flow/benchmark/records/20270102-bac954e/staged/project_tt.lib), SHA-256 `ef9d3ed592bf8c4a0db9f310023ba8e190a5f721018d330442386c64f29ffe66`.
- [Staged project Liberty](staged/project.lib), SHA-256 `cc6b739d66089156686be130d327154d36b4b7f421722ad1f3ddc35eef40ff03`.
- The LEF carries the tap-column cells of #403: 39 cell footprints, MUX4 excluded. It is the LEF of the synthesis record, so synthesis and routing share one geometry.
- The synthesis record staged that input Liberty from two characterization records (#416):
  - `s5l_nand3_1`, `s5l_nand3b_1`, `s5l_nand4_1`, characterized after the 1680 nm
    output PMOS resize: `sim/characterize/records/s5l_resized_nand3_nand3b_nand4.tt_1p20v_25c.lib`, SHA-256 `88ee41d978b7611bdbeb1ed2681bcd0636e91a8e82265c46c0bc9890f2cd7026`.
  - All other cells and the library header: `sim/characterize/records/s5l_tt_1p20v_25c.lib`, SHA-256 `5b80e2acda6e43356fdbe0fc8ae7ed9f95c26a77363d429bb45f95642acc6843`.

## Fill

Empty sites are filled after routing, on both legs, with cells that are not in the
synthesis mapping.
The project leg places `s5l_fill_1`, drawn in this repository
([decision record 0015](../../../../spec/decision-records/0015-fill-cells.md)). It occupies
one 420 nm site with two Metal1 rails, an N-well strip and no body tie. The PDK leg places
its own `sg13cmos5l_fill_*` cells, widest first. Rows without logic stay empty so that
no well consists of fillers alone.

The instance area and DEF census in [Routed results](#routed-results) cover the logic
before fill. The table here counts filler area separately. Each `<design>_filled.def`
is derived from the routed DEF. OpenRCX reads the unfilled routing database, so the
reported delays omit coupling to the added filler rails.

| Design | Leg | Rows | Sites | Logic sites | Empty sites before fill | Fill instances by type | Fill sites | Empty sites after fill | Logic area (um2) | Fill area (um2) | Core area (um2) |
|---|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|
| add16 | project | 18 | 2664 | 1383 | 1281 | `s5l_fill_1` x1281 | 1281 | 0 | 1951.6896 | 1807.7472 | 3759.44 |
| add16 | pdk_restricted | 10 | 840 | 467 | 373 | `sg13cmos5l_fill_8` x22, `sg13cmos5l_fill_4` x26, `sg13cmos5l_fill_2` x29, `sg13cmos5l_fill_1` x35 | 373 | 0 | 847.3248 | 676.7712 | 1524.1 |
| mult8x8 | project | 37 | 11063 | 5615 | 5448 | `s5l_fill_1` x5448 | 5448 | 0 | 7923.888 | 7688.2176 | 15612.1 |
| mult8x8 | pdk_restricted | 20 | 3360 | 1812 | 1548 | `sg13cmos5l_fill_8` x94, `sg13cmos5l_fill_4` x101, `sg13cmos5l_fill_2` x129, `sg13cmos5l_fill_1` x134 | 1548 | 0 | 3287.6928 | 2808.6912 | 6096.38 |
| ctrl | project | 12 | 1212 | 649 | 563 | `s5l_fill_1` x563 | 563 | 0 | 915.8688 | 794.5056 | 1710.37 |
| ctrl | pdk_restricted | 7 | 413 | 228 | 185 | `sg13cmos5l_fill_8` x11, `sg13cmos5l_fill_4` x12, `sg13cmos5l_fill_2` x17, `sg13cmos5l_fill_1` x15 | 185 | 0 | 413.6832 | 335.664 | 749.347 |

## Routed results

| Design | Leg | Status | Effective placement density | Instances | Instance area (um2) | Core area (um2) | Utilization | Wire (um) | Route violations | Unrouted / signal nets | Pin connectivity | Antenna violations | Delay, extracted wires (ns) | Delay, no wires (ns) | Cells outside allowed set |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| add16 | project | routed | 0.60 | 101 | 1951.6896 | 3759.44 | 51.91 % | 3413 | 0 | 0 / 134 | unchecked | 0 | 1.698 | 1.5 | none |
| add16 | pdk_restricted | routed | 0.61 | 82 | 847.3248 | 1524.1 | 55.6 % | 2351 | 0 | 0 / 115 | unchecked | 0 | 2.539 | 2.153 | none |
| mult8x8 | project | routed | 0.60 | 345 | 7923.888 | 15612.1 | 50.75 % | 10133 | 0 | 0 / 361 | unchecked | 0 | 1.877 | 1.689 | none |
| mult8x8 | pdk_restricted | routed | 0.60 | 320 | 3287.6928 | 6096.38 | 53.93 % | 6755 | 0 | 0 / 336 | unchecked | 0 | 2.877 | 2.648 | none |
| ctrl | project | routed | 0.61 | 41 | 915.8688 | 1710.37 | 53.55 % | 1317 | 0 | 0 / 55 | unchecked | 0 | 0.552 | 0.498 | none |
| ctrl | pdk_restricted | routed | 0.60 | 40 | 413.6832 | 749.347 | 55.21 % | 864 | 0 | 0 / 54 | unchecked | 0 | 0.896 | 0.826 | none |

Effective placement density is the target OpenROAD reported in `GPL-0023` in each `par.log`.
OpenROAD can raise this target above the request. Utilization is the instance area divided by core area.

The unrouted count covers signal nets with at least two terminals and no wire in the routed DEF.
A zero count establishes wire presence only. The pin connectivity column gives klt's separate
check status. An unchecked result leaves individual pin connections unverified.

Route violations are OpenROAD's detailed router's own count against the tech LEF rules.
Curated DRC, gate-level LVS and the signal-terminal probe of the filled project blocks are in
`flow/routed/verification/`. The census is of each run's **as-routed** netlist,
against the leg's eligible cells in the synthesis record.

## Ratios, project / pdk_restricted

| Design | Area: synthesis | Area: routed instances | Area: routed core | Wire length | Delay: synthesis | Delay: routed, no wires | Delay: routed, extracted wires |
|---|---|---|---|---|---|---|---|
| add16 | 2.3034x | 2.3034x | 2.4667x | 1.4517x | 0.6967x | 0.6967x | 0.6688x |
| mult8x8 | 2.4102x | 2.4102x | 2.5609x | 1.5001x | 0.6378x | 0.6378x | 0.6524x |
| ctrl | 2.2139x | 2.2139x | 2.2825x | 1.5243x | 0.6029x | 0.6029x | 0.6161x |

Without wires, the delay ratios of the as-routed netlists equal the synthesis record's on every design.

Both legs were floorplanned at the same **fixed target utilization**, so the core-area ratio
largely follows the instance-area ratio (plus site snapping). It does **not** measure the highest
density each library can reach, and it is not an achievable-area result.

## Limits

- Preliminary: one corner; cell timing is pre-layout for the project library; wires are extracted,
  cell interiors are not.
- Placement starts from the delay-blind x1 synthesis mappings and enables timing-driven repair.
- No power grid, straps, endcaps, antenna diodes or clock tree on either leg. The project library
  has no tap, antenna or clock-buffer cells, and no drive above what `design/cells.json` lists.
  Fillers carry the rails and an N-well strip only; a row without a logic cell stays empty.
- Abutment: its DRC rows are clean only for the curated deck's rules and the tested orderings
  (`layout/drc-lvs/README.md`). The 39-cell ERC row reports four `erc.missing_tie` findings, which
  `layout/erc/README.md` attributes to the substrate model. Placement here makes new neighbour
  orderings that are unchecked.
- Routability is shown for three small designs at one utilization: router tracks on Metal2/Metal4
  are 0.48 um and project cell pins are on 0.42 um (`spec/target-spec.md`, "Routing grid").
- The PDK's extraction rules file declares 7 metal layers while this stack has 5; no run routes
  signal wire on TopMetal1, where that difference would matter most. The rules were not validated here.
- `klt place-and-route`'s own `post_route_spef` was not used. Probe on `add16`, exact outcome:
  - `project`: `request.post_route_spef requires a known klt extract deck for cell_library 's5l' (supported: asap7sc7p5t_28_R, asap7sc7p5t_rvt, gf180mcu_fd_sc_mcu7t5v0, gf180mcu_fd_sc_mcu9t5v0, sg13g2_stdcell, sky130_fd_sc_hd)`
  - `pdk_restricted`: `request.post_route_spef requires a known klt extract deck for cell_library 'sg13cmos5l_stdcell' (supported: asap7sc7p5t_28_R, asap7sc7p5t_rvt, gf180mcu_fd_sc_mcu7t5v0, gf180mcu_fd_sc_mcu9t5v0, sg13g2_stdcell, sky130_fd_sc_hd)`
- One seed. Three designs sample three shapes, not a workload.

## Checking and reproducing

The checker uses the configuration, synthesis summary, mapped netlists and project views saved under `inputs/`.
It checks the requests and derives the figures from this record's files.

```
python3 -I flow/routed/run_routed.py --record <this record> --check
scripts/setup-env.sh && source .cache/env.sh
.venv/bin/python -I flow/routed/run_routed.py --record <new record dir>
```
