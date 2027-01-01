# 0015 — Fill the empty sites with a one-site rail-and-well cell drawn here

- **Status**: proposed
- **Date**: 2027-01-01
- **Issue**: #401

## Context

The routed blocks of the [December 31 record](../../flow/routed/records/20261231-8d1ba95/RECORD.md)
have empty sites between cells and at row ends. The [January 1 verification](../../flow/routed/verification/20270101-eb9ff9d/RECORD.md)
found 108 N-well findings on them, against a [benchmark criterion](../target-spec.md)
that requires no DRC violation. The geometry is simple: every logic cell's
N-well overhangs its edges by 135 nm on the left and 40 nm on the right, so
two cells one to four sites apart leave wells 245 to 1505 nm apart, under
the 620 nm `nwell.space.1` and the 1.8 µm `nwell.space.2` of the curated
deck, and across a shared VDD rail two wells that touch at a corner (175 nm)
or overlap by one site (595 nm) make a join narrower than the 620 nm
`nwell.width.1`.
[Controls](../../layout/fill/controls/controls.json) reproduce each rule on
two cells.

The [pinned upstream generator](https://github.com/2AMLogic/sg13g2-stdcells/blob/855f7a27d6c939c493e2d318b54e0f9c34732909/layout/gen_layouts.py#L3073-L3085)
draws each catalog cell from its transistor configuration. It has no path
for a physical-only filler. [Decision 0002](0002-cell-list.md) keeps fill
out of the 40 logic cells.

For both libraries here, `klt place-and-route` 0.10.9
[skips filler placement](https://github.com/2AMLogic/klayout-tools/blob/af4268097dde4c1abbd3bc862dd3fa95b6c5e952/src/klayout_tools/place_and_route_script.py#L1011-L1013)
when `request.power` is absent, even with `library.filler` set. Adding a
power grid would change the comparison.
[klayout-tools #2086](https://github.com/2AMLogic/klayout-tools/issues/2086)
led to reporting the omission. The [row-rail fallback for #1442](https://github.com/2AMLogic/klayout-tools/issues/1442)
protects signals from shorts during fill but [only covers SKY130 HD at this pin](https://github.com/2AMLogic/klayout-tools/blob/af4268097dde4c1abbd3bc862dd3fa95b6c5e952/src/klayout_tools/place_and_route_cell_libraries.py#L127-L129).

## Decision

1. **The filler.** `s5l_fill_1` is one `S5LCore` site, 420 nm by 3.36 µm, with
   the two Metal1 rails of every cell (440 nm, centred on the row boundary),
   an N-well strip with the logic cells' overhangs and lower edge (1600 nm)
   ending on the VDD centreline, and labels VDD and VSS. Nothing else.
2. **Where it is generated.** In this repository, by
   [`layout/fill/gen_fill.py`](../../layout/fill/gen_fill.py) from the
   layout config and the committed `s5l_inv_1` stream.
   [Issue #401](https://github.com/2AMLogic/sg13cmos5l-stdcells/issues/401)
   documents the missing physical-only filler downstream. This decision
   proposes a local exception to the reuse rule until the upstream generator
   can emit that view. Then advance the layout pin and retire `gen_fill.py`.
   The filler has no netlist, Liberty or functional model, so synthesis cannot
   map it. Both legs report its area separately from logic area.
3. **Placement.** After routing, [`flow/routed/fill.py`](../../flow/routed/fill.py)
   puts a filler on every empty site of every row that holds a logic cell,
   widest filler first. The step reads the routed DEF and the LEF widths
   alone, so the filled DEF is reproduced byte for byte by `--check`. The
   PDK leg fills with the PDK's own `sg13cmos5l_fill_*` cells under the same
   rule, so both legs are compared with their sites filled.
4. **Row ends and seams.** A row with at least one logic cell is filled to
   both ends, so its well and rails run the whole row. Across a VDD seam
   the full-width wells join widely; across a VSS seam the rails merge and
   the wells stay apart in the substrate. The filled controls cover row
   ends, VSS seams and left-right mirrors.
5. **Body ties.** The filler has none. The library's tie column is 300 nm of
   Activ; on every 420 nm site adjacent ties would sit 120 nm apart against
   the 210 nm `activ.space.1`. Every logic cell ties its own well to VDD,
   and the filler's well merges with the wells of the cells in its row, so
   each well island keeps a tie through them.
6. **Rows without logic.** They stay empty and are counted as the record's
   remaining empty sites. A row of fillers alone would be a well with no tie.
7. **Verification.** [The routed record's verification](../../flow/routed/README.md#verify-the-filled-routes)
   assembles each project block from its filled DEF and runs the curated
   deck, gate-level LVS and a conductor probe of every signal terminal and
   every rail pin. It counts VDD and VSS nets against the rails the DEF rows
   draw and the N-well islands without a tie. The same DEF unfilled is the
   control.

## Consequences

- The filler is a physical-only cell. ERC, LVS device comparison and
  characterization do not apply to it; its rails and well are checked where
  they matter, in the placed block.
- DRC alone cannot exclude signal-to-rail shorts. The
  [via control](../../flow/routed/verification/20270101-22e3d6c/RECORD.md#negative-controls)
  puts a signal on Metal1 at an empty site. The conductor probe must
  report the short when a filler adds a rail there.
- OpenRCX reads the unfilled routing database on both legs. The reported
  delays omit any capacitive coupling between signal wires and the Metal1
  rails added by the fillers. A Metal2 wire crossing a new rail can couple
  to it even though the filler has no signal pins.
- No spec row changes. The maximal deck and a routed power grid remain out of
  scope.
