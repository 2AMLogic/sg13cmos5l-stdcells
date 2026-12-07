# 0010 — Target spec carries a `Status: ratified` line (metadata only)

- **Status**: accepted
- **Date**: 2026-12-07
- **Issue**: #28 (T1 item 6, Monte Carlo)
- **Ruling**: operator rjwalters, 2026-12-06, attended `/fleet:decide` round
  `20261206-r27`, question `r27-q8-status-line` — option `a`, "Approve adding
  'Status: ratified' to spec/target-spec.md with a new decision record (0005),
  then Builder bumps the klt pin to 0.9.0, cites item 6 and regenerates the
  signoff record". Recorded as a bound resolution on #28 (`option=a`,
  `effect=proceed`).
- **Amends**: the metadata of [0001](0001-ratify-target-spec.md) — by
  addition. No Parameter row, no row reasoning and no ratification in 0001
  changes; 0001 stays the record that ratified the spec.

## Context

T1 item 6 asks for `klt yield` evidence behind every statistical spec row. A
digital partition whose ratified spec has no statistical row discharges the
item with a `not_applicable` citation instead: the spec and a per-row
statement, each bound by content hash (klayout-tools
`docs/design-evidence-tiers.md`). That statement is committed and
drift-checked (`verification/item6-not-applicable.{md,json}`, issues #37, #61
and #67). The citation that grades it is not, because the grader cannot read
the spec's ratification from the file.

The pinned grader (`klayout-tools==0.9.2`, `layout/toolchain.json`) accepts a
markdown spec in the `not_applicable` form only when the file carries a
`Status: <value>` line, and refuses unless the value is `ratified`
(`klayout_tools/signoff_na.py`, `_na_parse_markdown`, and `signoff.py`,
`_REASON_NOT_APPLICABLE_SPEC_UNRATIFIED`; issue klayout-tools#4793).
`spec/target-spec.md` states its ratification in prose — "Ratified by
decision record 0001" — and has no such line, so the citation graded
`invalid_evidence`, "no 'Status: <value>' line found" (builder note on #28).

Adding the line edits the ratified spec. The repo rule is that agents do not
edit the ratified spec on their own, and the issue that asked for the citation
listed spec edits as out of scope, so the question went to the operator. The
ruling is option `a`; options `b` (keep the spec untouched, wait for a klt
adapter) and `c` (close #28 as delivered-in-part) were ranked below it.

Two details of the ruling text are superseded by the tree at this commit:

- the new record's number. The ruling text says 0005; 0005 is the item-5
  timing-margin row, and 0001–0009 exist, so this record is 0010.
- the pin bump. The ruling text says bump the pin to 0.9.0; the pin of record
  is already `klayout-tools==0.9.2` ([0007](0007-klt-pin-bump.md)), and that
  install carries the markdown-table form. No bump is made.

## Decision

Add one metadata paragraph to [`target-spec.md`](../target-spec.md), directly
under the paragraph that names decision record 0001. Its first line is:

    **Status**: ratified ([decision record 0001](decision-records/0001-ratify-target-spec.md)).

and the lines under it say that `klt signoff` reads the line for item 6, that
this record added it as metadata, and that it changes no Parameter row.

1. **The line is metadata, not a ratification.** The spec was ratified by
   0001 on 2026-10-17. This line lets a tool read that fact from the file. It
   does not re-ratify the spec and it ratifies nothing new.
2. **No row changes.** Every Parameters row, its Fallback, Stretch and
   "vs origin" verdict, and every paragraph of the row reasoning are
   byte-identical before and after this record. The README target table,
   which copies the Parameter rows, is unchanged with them.
3. **The statement follows the hash.** The item-6 statement binds the spec by
   its SHA-256, so the statement's recorded hash is refreshed. Its per-row
   table does not change, so the JSON statement `klt signoff` grades is
   byte-identical before and after.
4. **Item 6 is cited.** The block manifest cites the spec (markdown table,
   `Parameter` as the id column) and the JSON statement, each by content hash,
   as item 6's `not_applicable` evidence, and the signoff record is
   regenerated with the pinned klt.

## Consequences

- The spec's SHA-256 moves from
  `cf2688fb8414feb158a8f0b11c67a2d79026a9b3343c64b5d5cf98f8c5d817b0` to
  `105f689ea5d7e6c269f031370c935743f59a8a4968e4706faf650e10da80333a`. Before
  this change the item-6 statement was the only file in the repo that bound
  the spec by hash (`git grep` for the old hash). It is re-recorded in the
  same change, and the manifest's new item-6 citation binds the new one, so
  `scripts/check_item6_statement.py` and `scripts/check_signoff.sh` both
  stay green.
- The grader takes the status from the **first** line of the file that reads
  `Status: <word>`. A later edit must not place another such line above this
  one. The existing "**Status vocabulary.**" paragraph does not match the
  pattern (no colon follows the word), so it is unaffected.
- The grader also scans every cited spec row for statistical wording and
  refuses the citation on a hit. This record changes no row, so that scan
  reads exactly what it read before.
- A later spec edit moves the hash again, and the statement must be
  re-recorded in the same change — the check that already fails CI on a stale
  hash. The tool-side follow-up so other repos avoid this hash churn is
  klayout-tools#9257.
- `item6-not-applicable` remains a statement about the rows as they stand. If
  a later record adds a row with a tolerance, spread, sigma, yield, offset or
  matching claim, the statement no longer applies and that row needs
  `klt yield` evidence.

## Alternatives rejected

- **Keep the spec untouched and cite item 6 through another spec form
  (ruling option `b`).** The pinned klt offers no form that reads a
  ratification without the line; the alternative is a derived JSON spec, a
  second source of truth beside the ratified one, which is a larger departure
  than one metadata line.
- **Close #28 as delivered-in-part (ruling option `c`).** Leaves a known T1
  gap open when a metadata-only, operator-approved fix closes it.
