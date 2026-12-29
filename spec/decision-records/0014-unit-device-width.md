# 0014 — Unit device width: move to 370/560 nm, after the generator can place the library

- **Status**: proposed
- **Date**: 2026-12-29
- **Issue**: #359

## Context

The first benchmark
([`20261228-0770e09`](../../flow/benchmark/records/20261228-0770e09/RECORD.md))
puts the library at 2.06 to 2.26 times the PDK library's area and 0.63 to 0.71
times its delay, at synthesis stage. [`target-spec.md`](../target-spec.md)
asks for at most 1.00 times the area, with a 1.20 times fallback. The unit
devices are 740 nm NMOS and 1120 nm PMOS.

The evidence is
[`flow/sizing_study/records/20261229-2824b9f`](../../flow/sizing_study/records/20261229-2824b9f/RECORD.md):
delays simulated at TT only, ratios preliminary synthesis results, resized
layouts placed but **not** DRC-, LVS- or extraction-checked.

## What was found

- **Area, width against width (set C, 5 cells, one denominator).** Today's
  sizing is 1.44 to 1.53 times. 500/800 nm is 1.03 to 1.06 times: it reaches
  1.20 and not 1.00. 370/560 and 300/450 nm are both 0.93 to 0.98 times and
  reach 1.00.
- **The cell set moves the verdict.** Set B (supplementary: set C plus
  `nor2_2`) gives 1.10 to 1.15 times at 370/560 nm, so there 1.20 is reached
  and 1.00 is not. Set A (supplementary, 7 cells) agrees with set C. No 1.00
  result here is robust to the cells chosen.
- **Delay, on the subsets.** At 370/560 nm the designs are still faster than
  with the PDK subset (0.91 to 0.99 times). At 300/450 nm one of them is not
  (`ctrl` on set C, 1.02 times). Cell for cell both are slower than today's
  (record, "Cell delay").
- **Placement gets much worse.** 39 of 40 cells place today, 13 at 500/800,
  16 at 370/560 and 15 at 300/450.
- **The subsets are small and flatter the result.** The fleet refused some
  characterization launches, so sets C, A and B hold 5, 7 and 6 cells (9, 11
  and 13 place at all their pairs). None has NAND2, XNOR, XOR, MUX or AOI/OAI
  cells, and only B has a NOR. At today's sizing they give 1.44 to 1.73 times where the
  full library gives 2.06 to 2.26.

- **The timing-margin row is at risk.** On these cells the worst TT grid delay
  rises from 1.37 ns to 1.96 ns at 370/560, against the 2.5074 ns bound.
  Scaling by the recorded SS/TT mean of about 1.48 would put it over the bound;
  that is an estimate, not a simulation.

**No verdict for the full library.** Nothing here shows that any pair reaches
1.20 or 1.00 times with all cells: most do not place at the smaller sizes, and
routing them may cost width.

## Recommendation

Adopt **370/560 nm** as the target unit widths, conditional on a full-library
re-measurement.

- At unit drive, the generator sizes each device in a two-device series stack
  to twice the unit width. At 370/560 that gives 740/1120 nm, within the
  1000/1200 nm finger caps. Drive strength also matters. At the same widths,
  the drive-2 `s5l_nor2_2` uses two 2240 nm series PMOS devices with two
  fingers each. At 500/800 even a unit-drive stacked PMOS is 1600 nm and folds.
- It reaches 1.20 on all three sets. 500/800 does too on the two sets that
  include it, but not 1.00.
- 300/450 nm is slower and buys no area over 370/560 on set B or set C.

500/800 keeps more speed and is the fallback if 370/560 fails the timing-margin
row at the corners not run here. Intermediate pairs (for example 500/600) were
not measured.

## Work it would cause

In order; each step can stop the change.

1. **Generator, upstream in `sg13g2-stdcells`** (CLAUDE.md: a generator that
   cannot express a rule is fixed there first): place the cells now refused,
   mostly for needing more than one channel track, also for gate contacts,
   diffusion notches and non-adjacent or unequal-finger shared gates. Then bump
   the pin in `reuse.lock.json`.
2. Change `unit_n_nm` / `unit_p_nm`; regenerate the 40 netlists, GDS and LEF.
3. DRC, LVS and ERC on every cell, and pin access.
4. Re-characterize 40 cells at TT, FF and SS; re-run the functional checks.
5. Re-grade the timing-margin row ([0005](0005-timing-margin-spec-row.md)) and
   revisit the drive sizing of [0008](0008-item-5-margin-gap.md): weaker
   devices have less margin at the slow corner.
6. Re-run the full benchmark and update the signoff citations that hash the
   changed files.

## Consequences

No spec row, config value or committed view changes with this record. Accepting
it starts step 1; if the full library still misses 1.20 times after step 2, the
area row needs its own decision.
