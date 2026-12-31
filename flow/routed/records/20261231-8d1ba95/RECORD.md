# Clocked routed comparison (issue #393)

Written by `flow/routed/run_routed.py`; `routed.json` is the machine-readable copy.
**Preliminary**: typical corner only (tt / 1.20 V / 25 C), pre-layout cell timing (the project
Liberty is characterized from schematic netlists), and the abutment and coverage limits below.
Every number is **simulated**, not measured. It grades no spec row; #30 owns the graded comparison.

- klt 0.10.9 (the repo pin), openroad 26Q3-1510-g6cb3f2b704.
- PDK `ihp-sg13cmos5l` at commit `f7bca32694fe3d58be0cc7d9df4b9f5db7161a14`.
- Input netlists: the mapped netlists of `flow/benchmark/records/20261229-b320b4f`.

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
| Power grid | none on either leg: no rails, straps, taps, fill or endcaps (`request.power` omitted) |
| Antenna repair | off on both legs (`antenna_diode: null`); the antenna check still runs |
| Seed | 1 |
| Wire extraction | OpenRCX with the PDK's `libs.tech/librelane/IHP_rcx_patterns.rules` |

## Placement areas and cell timing

The December 28 clocked project runs stopped at legalization (DPL-0038).
OpenROAD's rebuffering pass had assigned zero area cost to buffers.
This run supplies the LEF macro width × height in µm² for each matching project Liberty cell.
Both place-and-route and extracted-wire STA read that staged Liberty. The PDK leg uses its synthesis Liberty.
[Earlier comparison](../20261228-9e674fe/RECORD.md) · [Clocked placement diagnosis](../../diagnostics/20261231-fa40bce/RECORD.md)

- [Characterized project Liberty](inputs/sim/characterize/records/s5l_tt_1p20v_25c.lib), SHA-256 `5b80e2acda6e43356fdbe0fc8ae7ed9f95c26a77363d429bb45f95642acc6843`.
- [Staged project Liberty](staged/project.lib), SHA-256 `03e0c98fbcd496083d452605be6bcf9f87aef2353ac13835cb1d7ebd0945be4d`.
- The redrawn LEF supplies 39 cell footprints. MUX4 has no macro and is excluded.
- The TT timing and power tables predate the 1680 nm output PMOS resize in `s5l_nand3_1`, `s5l_nand3b_1` and `s5l_nand4_1` (#220).

## Routed results

| Design | Leg | Status | Effective placement density | Instances | Instance area (um2) | Core area (um2) | Utilization | Wire (um) | Route violations | Unrouted / signal nets | Pin connectivity | Antenna violations | Delay, extracted wires (ns) | Delay, no wires (ns) | Cells outside allowed set |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| add16 | project | routed | 0.60 | 104 | 1747.0656 | 3358.66 | 52.02 % | 3344 | 0 | 0 / 137 | unchecked | 0 | 1.754 | 1.537 | none |
| add16 | pdk_restricted | routed | 0.61 | 82 | 847.3248 | 1524.1 | 55.6 % | 2351 | 0 | 0 / 115 | unchecked | 0 | 2.539 | 2.153 | none |
| mult8x8 | project | routed | 0.60 | 360 | 7435.6128 | 14323.7 | 51.91 % | 10188 | 0 | 0 / 376 | unchecked | 0 | 1.838 | 1.668 | none |
| mult8x8 | pdk_restricted | routed | 0.60 | 320 | 3287.6928 | 6096.38 | 53.93 % | 6755 | 0 | 0 / 336 | unchecked | 0 | 2.877 | 2.648 | none |
| ctrl | project | routed | 0.64 | 45 | 858.0096 | 1521.27 | 56.4 % | 1101 | 0 | 0 / 59 | unchecked | 0 | 0.609 | 0.557 | none |
| ctrl | pdk_restricted | routed | 0.60 | 40 | 413.6832 | 749.347 | 55.21 % | 864 | 0 | 0 / 54 | unchecked | 0 | 0.896 | 0.826 | none |

Effective placement density is the target OpenROAD reported in `GPL-0023` in each `par.log`.
OpenROAD can raise this target above the request. Utilization is the instance area divided by core area.

The unrouted count covers signal nets with at least two terminals and no wire in the routed DEF.
A zero count establishes wire presence only. The pin connectivity column gives klt's separate
check status. An unchecked result leaves individual pin connections unverified.

Route violations are OpenROAD's detailed router's own count against the tech LEF rules; no
`klt drc` or LVS was run on the routed blocks. The census is of each run's **as-routed** netlist,
against the leg's eligible cells in the synthesis record.

## Ratios, project / pdk_restricted

| Design | Area: synthesis | Area: routed instances | Area: routed core | Wire length | Delay: synthesis | Delay: routed, no wires | Delay: routed, extracted wires |
|---|---|---|---|---|---|---|---|
| add16 | 2.0619x | 2.0619x | 2.2037x | 1.4224x | 0.7139x | 0.7139x | 0.6908x |
| mult8x8 | 2.2617x | 2.2617x | 2.3495x | 1.5082x | 0.6299x | 0.6299x | 0.6389x |
| ctrl | 2.0741x | 2.0741x | 2.0301x | 1.2743x | 0.6743x | 0.6743x | 0.6797x |

Without wires, the delay ratios of the as-routed netlists equal the synthesis record's on every design.

Both legs were floorplanned at the same **fixed target utilization**, so the core-area ratio
largely follows the instance-area ratio (plus site snapping). It does **not** measure the highest
density each library can reach, and it is not an achievable-area result.

## Limits

- Preliminary: one corner; cell timing is pre-layout for the project library; wires are extracted,
  cell interiors are not.
- Placement starts from the delay-blind x1 synthesis mappings and enables timing-driven repair.
- No power grid, taps, fill, endcaps, antenna diodes or clock tree on either leg. The project library
  has no fill, tap, antenna or clock-buffer cells, and no drive above what `design/cells.json` lists.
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
