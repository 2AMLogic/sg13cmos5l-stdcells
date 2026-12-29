# Routed comparison record (issue #362): PRELIMINARY

Written by `flow/routed/run_routed.py`; `routed.json` is the machine-readable copy.
**Preliminary**: typical corner only (tt / 1.20 V / 25 C), pre-layout cell timing (the project
Liberty is characterized from schematic netlists), and the abutment and coverage limits below.
Every number is **simulated**, not measured. It grades no spec row; #30 owns the graded comparison.

- klt 0.10.9 (the repo pin), openroad 26Q3-1510-g6cb3f2b704.
- PDK `ihp-sg13cmos5l` at commit `f7bca32694fe3d58be0cc7d9df4b9f5db7161a14`.
- Input netlists: the mapped netlists of `flow/benchmark/records/20261228-0770e09`.

## Shared request settings

| Setting | Value |
|---|---|
| Clock | 10.0 ns virtual clock; input delay 2.0 ns, output delay 2.0 ns; input slew 0.0966 ns; output load 0.0234 pF |
| Where the clock applies | extracted-wire timing only; **not** given to place-and-route (see below) |
| Target utilization | 50 % |
| Requested placement density | 0.60 |
| Floorplan | `utilization`, aspect ratio 1.0, core margin 2.0 um, snapped by OpenROAD to each library's site (`S5LCore` 0.42 x 3.36 um, `CoreSite` 0.48 x 3.78 um) |
| IO pins | Metal3 horizontal edges, Metal2 vertical |
| Signal routing layers | Metal2 to TopMetal1 |
| Power grid | none on either leg: no rails, straps, taps, fill or endcaps (`request.power` omitted) |
| Antenna repair | off on both legs (`antenna_diode: null`); the antenna check still runs |
| Seed | 1 |
| Wire extraction | OpenRCX with the PDK's `libs.tech/librelane/IHP_rcx_patterns.rules` |

## The clock is not given to place-and-route

With a clock in the request, `klt place-and-route` turns on timing-driven placement and repair.
Each design was also run that way on both legs:

| Design | Leg | Outcome with clock | Timing-driven area change | Core area (um2) | Wire (um) | Violations |
|---|---|---|---|---|---|---|
| add16 | project | failed | 2190.18 (+115.97%) | missing | missing | missing |
| add16 | pdk_restricted | routed | 0.00 (+0.00%) | 1524.1 | 2351 | 0 |
| mult8x8 | project | failed | 8760.73 (+104.65%) | missing | missing | missing |
| mult8x8 | pdk_restricted | routed | 0.00 (+0.00%) | 6096.38 | 6755 | 0 |
| ctrl | project | failed | 1061.22 (+109.31%) | missing | missing | missing |
| ctrl | pdk_restricted | routed | 0.00 (+0.00%) | 749.347 | 864 | 0 |

Exact messages of the failed runs:

- `add16` / `project`: `openroad 'place' stage failed: [ERROR DPL-0038] Utilization greater than 100%, impossible to legalize`
- `mult8x8` / `project`: `openroad 'place' stage failed: [ERROR DPL-0038] Utilization greater than 100%, impossible to legalize`
- `ctrl` / `project`: `openroad 'place' stage failed: [ERROR DPL-0038] Utilization greater than 100%, impossible to legalize`

These stop in placement, before routing, so they name no cell pin. The stage logs
(`<design>/<leg>/clocked_attempt/par.log`) show buffers inserted by the timing-driven placement
loop; why it does so on these views and not on the PDK's is **not established**. To treat both
legs alike, the six runs below give place-and-route no clock: placement is not timing-driven and
the tool inserts and resizes nothing.

## Routed results

| Design | Leg | Status | Effective placement density | Instances | Instance area (um2) | Core area (um2) | Utilization | Wire (um) | Route violations | Unrouted / signal nets | Pin connectivity | Antenna violations | Delay, extracted wires (ns) | Delay, no wires (ns) | Cells outside allowed set |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| add16 | project | routed | 0.60 | 104 | 1747.0656 | 3358.66 | 52.02 % | 3174 | 0 | 0 / 137 | unchecked | 0 | 1.725 | 1.537 | none |
| add16 | pdk_restricted | routed | 0.61 | 82 | 847.3248 | 1524.1 | 55.6 % | 2290 | 0 | 0 / 115 | unchecked | 0 | 2.51 | 2.153 | none |
| mult8x8 | project | routed | 0.60 | 360 | 7435.6128 | 14323.7 | 51.91 % | 9867 | 0 | 0 / 376 | unchecked | 0 | 1.904 | 1.668 | none |
| mult8x8 | pdk_restricted | routed | 0.60 | 320 | 3287.6928 | 6096.38 | 53.93 % | 6707 | 0 | 0 / 336 | unchecked | 0 | 2.97 | 2.648 | none |
| ctrl | project | routed | 0.64 | 45 | 858.0096 | 1521.27 | 56.4 % | 1217 | 0 | 0 / 59 | unchecked | 0 | 0.617 | 0.557 | none |
| ctrl | pdk_restricted | routed | 0.60 | 40 | 413.6832 | 749.347 | 55.21 % | 895 | 0 | 0 / 54 | unchecked | 0 | 0.925 | 0.826 | none |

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
| add16 | 2.0619x | 2.0619x | 2.2037x | 1.386x | 0.7139x | 0.7139x | 0.6873x |
| mult8x8 | 2.2617x | 2.2617x | 2.3495x | 1.4711x | 0.6299x | 0.6299x | 0.6411x |
| ctrl | 2.0741x | 2.0741x | 2.0301x | 1.3598x | 0.6743x | 0.6743x | 0.667x |

Without wires, the delay ratios of the as-routed netlists equal the synthesis record's on every design.

Both legs were floorplanned at the same **fixed target utilization**, so the core-area ratio
largely follows the instance-area ratio (plus site snapping). It does **not** measure the highest
density each library can reach, and it is not an achievable-area result.

## Limits

- Preliminary: one corner; cell timing is pre-layout for the project library; wires are extracted,
  cell interiors are not.
- The netlists are the delay-blind x1 mappings of the synthesis record, and nothing is buffered or
  resized afterwards. Neither library's timing-optimised delay is shown.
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
