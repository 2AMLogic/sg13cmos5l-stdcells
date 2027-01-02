#!/usr/bin/env python3
"""The negative controls behind `test_arcs.py --negative-control` (issue #148).

Every assertion in `test_arcs.py` over the all-state sweep, and every one over
the single-state record (issue #244), has a committed control here that proves
it still bites. PR #146 added `check_arc_states` and `check_state_report` and
justified them with negative controls reported in its description and
committed nowhere, so nothing re-checked that the assertions still bit after a
later edit. These are those controls, re-derived and committed, in the shape
this directory already uses for `compare.py --negative-control`.

A control that merely makes a check exit nonzero is not enough. Four of the
five enumeration controls are caught by the *same* assertion -- the oracle
state-list comparison -- so a mutation can be rejected for the wrong reason
and still look green. Each control therefore declares the diagnosis it
expects and is **failed** if a different assertion catches it. That is not
hypothetical: the obvious way to build the name-collision control, by
mutating `side`, is shadowed by the oracle comparison and asserts nothing
about name uniqueness. `SHADOW_PROBE` below is that control, and the runner
asserts it is reported as shadowed.

The single-state record's `check_report` had no control at all (issue #244):
every report-side control reached the shared `check_arc_report` only through
`check_state_report`, so its logic was guarded while `check_report` dropping
or mislabelling its call was invisible. The `single_report` controls go
through `check_report` itself, one per assertion, and their expected
diagnoses name the single-state record (`arcs: missing`, the label `report
measures`) where the all-state ones name theirs, so a control caught by the
other record's wording is reported shadowed, not rejected. The label is
pinned with the `^` anchor: `report` is a tail of `all-state report`, so a
`check_report` passing the all-state label would otherwise read as its own.

The two records differ only in the caller, the `label` and `unit` it passes
`check_arc_report`, and how its controls are named; the nine mutations and the
assertions they target are the same. So the report-side table is one
nine-entry specification (`REPORT_MUTATIONS`) expanded over the two
`REPORT_TARGETS`, not two hand-copied blocks that drift whenever an assertion
is added to `check_arc_report`.

Four of the nine came with issue #221, which recorded a second single-state
report and needed the shared check to say more than it did: a report whose
slow corner was a second copy of the typical one still had three corner
entries and every delay name, and passed. `check_arc_report` now asserts which
corners a report holds, that no name is listed twice (in the rollup or at a
corner) and that every delay is a finite number; `wrong_corner`,
`repeated_rollup_name`, `repeated_{noun}_at_ss` and `missing_value_at_ss` are
their controls. `check_report` validates both single-state records, the
historical one and the re-run, so the `single_report` controls guard both.

`test_arcs.py --negative-control` is the entry point and delegates here; this
module has no CLI of its own. It imports `test_arcs` back for the checks it
mutates copies of, so `test_arcs.py` imports it lazily, inside `main()`. Every
control runs over a deep copy in memory, so no control writes to, doctors, or
restores any committed record.

That seam is only as good as the checkers make it: a checker that takes a
parsed record and then opens something else still depends on the caller's
filesystem. Until issue #288 `check_state_report` re-read the committed
single-state record to print the cross-record comparison. `run_checks` now
prints it from the two copies it validated, and `run_io_probe` holds that
line -- with every file open refused, each checker must validate the parsed
record it is handed.
"""
from __future__ import annotations

import contextlib
import copy
import io
import json
import sys
from pathlib import Path
from typing import Callable, NamedTuple
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import gen_functional as g  # noqa: E402
import test_arcs as ta  # noqa: E402

EXIT_CONTROL_QUIET = 1  # a control was not rejected by the assertion it names


class Control(NamedTuple):
    """One mutation that must be rejected by one named assertion.

    `expect` holds the substrings the diagnosis must contain -- or, written
    with a leading `^`, the text it must open with, which is how a control
    pins a label that another record's label ends with (`report` against
    `all-state report`, issue #244). `mutate` returns any further ones it can
    only name once it has chosen its target (the arc it
    dropped a state from, the measurement it untagged), which is what keeps a
    control from being satisfied by the right assertion firing about the wrong
    arc. `reproduces` names the silent failure mode the mutation stands for,
    after the origin harness's `sabotage()` controls (its `corners.py` is no
    longer vendored here — decision record 0009).
    """

    name: str
    target: str  # "enumeration" (mutate arc_states()) | "report" (inject the
                 # all-state record) | "single_report" (the single-state one)
    assertion: str
    reproduces: str
    expect: tuple[str, ...]
    mutate: Callable[..., tuple[str, ...]]


def _group(states: list[dict], k: tuple[str, str, str]) -> list[dict]:
    return [s for s in states if ta.arc_key(s) == k]


def _first_multi_state(states: list[dict]) -> tuple[str, str, str]:
    """The first arc with more than one propagating state, in enumeration order."""
    seen: dict[tuple[str, str, str], int] = {}
    for s in states:
        seen[ta.arc_key(s)] = seen.get(ta.arc_key(s), 0) + 1
    for k, n in seen.items():
        if n > 1:
            return k
    raise SystemExit("no multi-state arc to mutate: the enumeration controls "
                     "assume this library has at least one")


def _first_nonunate(ctx: dict) -> tuple[str, str, str]:
    """The first arc the RTL oracle calls non-unate, by sorted arc key."""
    nonunate = sorted(k for k, v in ctx["oracle"].items()
                      if len({h for _, h in v}) > 1)
    if not nonunate:
        raise SystemExit("the RTL oracle finds no non-unate arc to flatten")
    return nonunate[0]


# --- enumeration-side mutations: the states list, never the RTL oracle -----

def _drop_state(states: list[dict], ctx: dict) -> tuple[str, ...]:
    k = _first_multi_state(states)
    states.remove(_group(states, k)[-1])
    return (f"{k}: arc_states() yields",)


def _flatten_nonunate(states: list[dict], ctx: dict) -> tuple[str, ...]:
    k = _first_nonunate(ctx)
    for s in _group(states, k):
        s["out_on_rise"] = True
    return (f"{k}: arc_states() yields",)


def _invert_directions(states: list[dict], ctx: dict) -> tuple[str, ...]:
    for s in states:
        if s["out_on_rise"] is not None:
            s["out_on_rise"] = not s["out_on_rise"]
    return ()


def _swap_states(states: list[dict], ctx: dict) -> tuple[str, ...]:
    k = _first_multi_state(states)
    a, b = _group(states, k)[:2]
    # Swap the two states but leave `state_index` alone, so the index run
    # 0..n-1 still holds and only the enumeration *order* has moved -- the
    # index check must not be what catches this.
    a["side"], b["side"] = b["side"], a["side"]
    a["out_on_rise"], b["out_on_rise"] = b["out_on_rise"], a["out_on_rise"]
    return (f"{k}: arc_states() yields",)


def _collide_names(states: list[dict], ctx: dict) -> tuple[str, ...]:
    k = _first_multi_state(states)
    group = _group(states, k)
    # Truncate only `side_order`, which the oracle state-list comparison does
    # not read, so this reaches the name-collision check. Mutating `side`
    # instead would collide the names too but be rejected by the oracle
    # comparison first -- see SHADOW_PROBE.
    for s in group:
        s["side_order"] = []
    return (g.arc_state_meas_name(group[0], "f"),)


def _collide_names_via_side(states: list[dict], ctx: dict) -> tuple[str, ...]:
    k = _first_multi_state(states)
    group = _group(states, k)
    group[1]["side"] = dict(group[0]["side"])
    return ()


# --- report-side mutations: a parsed copy, never the file on disk ----------
#
# Record-agnostic on purpose: the record-specific wording lives in each
# target's fill of the specification below, so the single-state controls
# reuse these rather than carry a second copy of each.

def _drop_triple_at_ss(report: dict, ctx: dict) -> tuple[str, ...]:
    corner = next(c for c in report["corners"]
                  if c["corner_id"].startswith("ss"))
    # Drop the lexicographically first name so it is inside the diagnosis's
    # truncated `missing [...]` head and this control can require it by name.
    gone = min(corner["measurements"], key=lambda m: m["name"])
    corner["measurements"].remove(gone)
    return (f"corner {corner['corner_id']} measures", gone["name"])


def _drop_spec_row(report: dict, ctx: dict) -> tuple[str, ...]:
    m = report["measurements"][0]
    del m["spec_row"]
    return (m["name"],)


def _empty_limits(report: dict, ctx: dict) -> tuple[str, ...]:
    m = report["measurements"][0]
    m["limits"] = {}
    return (m["name"],)


def _drop_corner(report: dict, ctx: dict) -> tuple[str, ...]:
    report["corners"] = [c for c in report["corners"]
                         if not c["corner_id"].startswith("ss")]
    return ()


def _drop_rollup_name(report: dict, ctx: dict) -> tuple[str, ...]:
    # Drop the lexicographically first name so it leads the diagnosis's
    # truncated `missing [...]` head, and require it *there*: the diagnosis
    # prints both a missing and an unexpected list, so the bare name alone
    # would not say which side of the set difference it fell on.
    gone = min(report["measurements"], key=lambda m: m["name"])
    report["measurements"].remove(gone)
    return (f"missing ['{gone['name']}",)


def _ss_corner(report: dict) -> dict:
    return next(c for c in report["corners"]
                if c["corner_id"].startswith("ss"))


def _replace_ss_with_tt(report: dict, ctx: dict) -> tuple[str, ...]:
    # The slow corner becomes a second copy of the typical one: still three
    # entries, still every name at each, so only an assertion about *which*
    # corners the report holds can see it. This is the substitution the
    # count-only check accepted (issue #221).
    tt = next(c for c in report["corners"]
              if c["corner_id"].startswith("tt"))
    report["corners"] = [copy.deepcopy(tt) if c["corner_id"].startswith("ss")
                         else c for c in report["corners"]]
    # The diagnosis prints the recorded tuples sorted: two typical corners
    # side by side, and no slow one, is this mutation and no other.
    twice = repr(ta.corner_tuple(tt))
    return (f"{twice}, {twice}]",)


def _repeat_rollup_name(report: dict, ctx: dict) -> tuple[str, ...]:
    again = min(report["measurements"], key=lambda m: m["name"])
    report["measurements"].append(copy.deepcopy(again))
    return (f"lists ['{again['name']}'] more than once",)


def _repeat_triple_at_ss(report: dict, ctx: dict) -> tuple[str, ...]:
    corner = _ss_corner(report)
    again = min(corner["measurements"], key=lambda m: m["name"])
    corner["measurements"].append(copy.deepcopy(again))
    return (f"corner {corner['corner_id']} lists ['{again['name']}'] "
            "more than once",)


def _null_value_at_ss(report: dict, ctx: dict) -> tuple[str, ...]:
    corner = _ss_corner(report)
    m = min(corner["measurements"], key=lambda m: m["name"])
    m["value"] = None
    return (f"corner {corner['corner_id']} records no finite delay for "
            f"{m['name']} ",)


_ORACLE_CMP = ("arc_states() yields", "iverilog RTL truth tables give")

_ENUMERATION_CONTROLS: tuple[Control, ...] = (
    Control(
        name="dropped_state",
        target="enumeration",
        assertion="the oracle state-list comparison in check_arc_states",
        reproduces="arc_states() stops emitting one of a multi-state arc's "
                   "states, so the sweep silently measures fewer states than "
                   "propagate the arc",
        expect=_ORACLE_CMP,
        mutate=_drop_state,
    ),
    Control(
        name="unate_flattening",
        target="enumeration",
        assertion="the oracle state-list comparison in check_arc_states",
        reproduces="a non-unate arc's states all claim the same output "
                   "direction, which is the mutation an earlier draft of this "
                   "test accepted because it derived non-unateness from the "
                   "same out_on_rise field it was checking",
        expect=_ORACLE_CMP,
        mutate=_flatten_nonunate,
    ),
    Control(
        name="inverted_directions",
        target="enumeration",
        assertion="the oracle state-list comparison in check_arc_states",
        reproduces="every state's out_on_rise is inverted, so the deck "
                   "measures each delay from the wrong input edge",
        expect=_ORACLE_CMP,
        mutate=_invert_directions,
    ),
    Control(
        name="swapped_states",
        target="enumeration",
        assertion="the oracle state-list comparison in check_arc_states",
        reproduces="two states of one arc come out of propagating_states() "
                   "order, so state_index no longer names the state the "
                   "report's measurement name says it holds",
        expect=_ORACLE_CMP,
        mutate=_swap_states,
    ),
    Control(
        name="name_collision",
        target="enumeration",
        assertion="the measurement-name uniqueness check in check_arc_states",
        reproduces="two states of one arc produce the same .meas name, so one "
                   "silently overwrites the other in the report and a state "
                   "goes unmeasured while the count still looks right",
        expect=("all-state measurement names collide",),
        mutate=_collide_names,
    ),
)


class ReportTarget(NamedTuple):
    """One record `check_arc_report` is reached through, and everything about
    its controls that is the record's rather than the mutation's.

    Both reports are checked by that one validator but through two callers,
    so a control that only reaches the all-state caller proves nothing about
    `check_report` dropping or mislabelling its call -- hence one target per
    record, each expanded over the same `REPORT_MUTATIONS`. The fields are
    the `label` and `unit` the caller passes the validator (and so the
    wording its diagnoses carry) and the record's own vocabulary; `{...}`
    fields in a mutation are filled from them.
    """

    target: str  # the Control's target, and the control_context() key the
                 # mutated copy is taken from
    caller: Callable[..., None]
    label: str   # what the caller passes check_arc_report as `label`
    unit: str    # ... and as `unit`
    prefix: str  # tells this record's control names from the other's
    noun: str    # one of what a corner measures, short enough for a name
    item: str    # the same, spelled out in `reproduces`
    claim: str   # what a missing corner shortchanges
    anchor: bool  # pin `label` to the start of the diagnosis with `^`: needed
                  # by a label another record's ends with (`report` against
                  # `all-state report`, issue #244)

    def pinned_label(self) -> str:
        return "^" + self.label if self.anchor else self.label


class ReportMutation(NamedTuple):
    """One report-side mutation and the record-independent half of its control.

    A template: `{caller}`, `{label}`, `{unit}`, `{noun}`, `{item}` and
    `{claim}` are filled from the `ReportTarget` it is expanded for. The
    assertion and the expected diagnosis it names are the same for both
    records apart from that wording, which is what the two hand-copied
    blocks this replaces used to drift in.
    """

    name: str
    assertion: str
    reproduces: str
    expect: tuple[str, ...]
    mutate: Callable[..., tuple[str, ...]]


REPORT_TARGETS: tuple[ReportTarget, ...] = (
    ReportTarget(
        target="report",
        caller=ta.check_state_report,
        label="all-state report",
        unit="(arc, state, edge) triples",
        prefix="",
        noun="triple",
        item="(arc, state, output edge)",
        claim="the all-state claim",
        anchor=False,
    ),
    ReportTarget(
        target="single_report",
        caller=ta.check_report,
        label="report",
        unit="arcs",
        prefix="single_",
        noun="arc",
        item="(arc, output edge)",
        claim="the corner-matrix claim",
        anchor=True,
    ),
)

REPORT_MUTATIONS: tuple[ReportMutation, ...] = (
    ReportMutation(
        name="missing_{noun}_at_ss",
        assertion="the per-corner coverage loop in {caller}",
        reproduces="one {item} is absent at the slow corner, so the "
                   "worst-case corner bounds one delay fewer than the rollup "
                   "claims",
        expect=("{unit}: missing",),
        mutate=_drop_triple_at_ss,
    ),
    ReportMutation(
        name="missing_spec_row",
        assertion="the spec_row tag check in {caller}",
        reproduces="a measurement is not tagged with the spec row it bounds, "
                   "so it is evidence for nothing the spec asked for",
        expect=("is not tagged spec_row",),
        mutate=_drop_spec_row,
    ),
    ReportMutation(
        name="missing_limits_max",
        assertion="the limits.max check in {caller}",
        reproduces="a measurement carries no upper bound, so `klt sim` grades "
                   "it no_limits_checked and its pass verdict means nothing",
        expect=("carries no limits.max",),
        mutate=_empty_limits,
    ),
    ReportMutation(
        name="missing_corner",
        assertion="the corner-count check in {caller}",
        reproduces="a ratified corner is absent from the report, so {claim} "
                   "covers fewer corners than the spec ratified",
        expect=("{label} has corners", "expected one per ratified corner"),
        mutate=_drop_corner,
    ),
    ReportMutation(
        name="missing_rollup_name",
        assertion="the rollup name-set check in {caller}",
        reproduces="one {item} is absent from the rollup while every corner "
                   "still measures it, so the worst-case bounds cover one "
                   "delay fewer than the sweep measured and the shortfall is "
                   "never counted",
        expect=("{label} measures", "missing"),
        mutate=_drop_rollup_name,
    ),
    ReportMutation(
        name="wrong_corner",
        assertion="the ratified-corner identity check in {caller}",
        reproduces="the slow corner is a second copy of the typical one, so "
                   "the report still has three corners and every name at "
                   "each while {claim} never reaches the corner that binds",
        expect=("{label} records corners",
                "expected each ratified (process, Vdd, temperature) exactly "
                "once"),
        mutate=_replace_ss_with_tt,
    ),
    ReportMutation(
        name="repeated_rollup_name",
        assertion="the rollup once-each check in {caller}",
        reproduces="one {item} is listed twice in the rollup, so the entry "
                   "count is one more than the delays the sweep bounds and "
                   "two worst cases answer to one name",
        expect=("{label} lists", "in its rollup"),
        mutate=_repeat_rollup_name,
    ),
    ReportMutation(
        name="repeated_{noun}_at_ss",
        assertion="the per-corner once-each check in {caller}",
        reproduces="one {item} is listed twice at the slow corner, so that "
                   "corner's count of passing delays is one more than the "
                   "delays it measured",
        expect=("entries for", "{unit}"),
        mutate=_repeat_triple_at_ss,
    ),
    ReportMutation(
        name="missing_value_at_ss",
        assertion="the finite-delay check in {caller}",
        reproduces="one {item} has no value at the slow corner -- a .meas "
                   "that never completed -- so a delay the report names was "
                   "never bounded there",
        expect=("a measurement that did not complete bounds nothing",),
        mutate=_null_value_at_ss,
    ),
)


def _report_controls(t: ReportTarget) -> list[Control]:
    """`t`'s report-side controls, expanded from the one specification."""
    fill = dict(caller=t.caller.__name__, label=t.pinned_label(), unit=t.unit,
                noun=t.noun, item=t.item, claim=t.claim)
    return [Control(
        name=t.prefix + m.name.format(**fill),
        target=t.target,
        assertion=m.assertion.format(**fill),
        reproduces=m.reproduces.format(**fill),
        expect=tuple(e.format(**fill) for e in m.expect),
        mutate=m.mutate) for m in REPORT_MUTATIONS]


CONTROLS: tuple[Control, ...] = _ENUMERATION_CONTROLS + tuple(
    c for t in REPORT_TARGETS for c in _report_controls(t))

SHADOW_PROBE = Control(
    name="name_collision_via_side",
    target="enumeration",
    assertion="the measurement-name uniqueness check -- which it never reaches",
    reproduces="the name-collision control built the obvious way, by mutating "
               "`side`: the oracle state-list comparison rejects it first, so "
               "it looks green while asserting nothing about name uniqueness",
    expect=("all-state measurement names collide",),
    mutate=_collide_names_via_side,
)


def control_context() -> dict:
    """The honest inputs every control mutates a deep copy of.

    The iverilog oracle is built once and shared: it is 0.1 s of the 0.15 s a
    full pass costs, and every control needs an *unmutated* one -- the
    mutations are applied to the enumeration and to the parsed reports, never
    to the RTL tables the assertions check them against.
    """
    import compare

    rtl = compare.rtl_tables()
    if not rtl:
        raise SystemExit("no RTL truth tables; iverilog/vvp produced nothing")
    for path, sweep in ((ta.REPORT, "single-state"),
                        (ta.STATE_REPORT, "all-state")):
        if not path.exists():
            raise SystemExit(
                f"{path.relative_to(ta.ROOT)} is not recorded, so the {sweep} "
                "report-side controls have nothing to inject a mutated copy "
                "of; the controls read the committed record and never write "
                "one")
    return {"arcs": g.arcs(), "states": g.arc_states(), "rtl": rtl,
            "oracle": ta.states_from_rtl(rtl),
            "report": json.loads(ta.STATE_REPORT.read_text()),
            "single_report": json.loads(ta.REPORT.read_text())}


def run_control(control: Control, ctx: dict) -> tuple[str, str]:
    """Apply one control to deep copies and classify what its check did.

    Returns one of three verdicts with the diagnosis that produced it:

      * ``rejected`` -- the check raised, and the diagnosis is the one this
        control declares. The only passing verdict.
      * ``shadowed`` -- the check raised, but with a different diagnosis: some
        other assertion caught the mutation first, so this control proves
        nothing about the one it targets.
      * ``quiet`` -- the check did not raise at all. The assertion this
        control targets has been deleted or weakened.
    """
    if control.target == "enumeration":
        subject = copy.deepcopy(ctx["states"])
        extra = control.mutate(subject, ctx)

        def call() -> None:
            ta.check_arc_states(ctx["arcs"], subject, ctx["rtl"])
    elif control.target == "single_report":
        subject = copy.deepcopy(ctx["single_report"])
        extra = control.mutate(subject, ctx)

        def call() -> None:
            ta.check_report(ctx["arcs"], subject)
    else:
        subject = copy.deepcopy(ctx["report"])
        extra = control.mutate(subject, ctx)

        def call() -> None:
            ta.check_state_report(ctx["states"], subject)

    want = [" ".join(w.split()) for w in (*control.expect, *extra)]
    try:
        # A check that fails to bite prints its "ok:" line; keep that out of
        # the control log, where it would read as a pass.
        with contextlib.redirect_stdout(io.StringIO()):
            call()
    except SystemExit as exc:
        diag = " ".join(str(exc.code).split())
        # An expectation opening with `^` must open the diagnosis too: the
        # single-state label `report` is a tail of the all-state one
        # (`all-state report measures ...`), so a bare substring cannot tell
        # a `check_report` that passes the all-state label from one that
        # passes its own.
        if all(diag.startswith(w[1:]) if w.startswith("^") else w in diag
               for w in want):
            return "rejected", diag
        return "shadowed", diag
    return "quiet", ""


def run_io_probe(ctx: dict) -> list[tuple[str, str]]:
    """Refuse every file open and hand each report checker its parsed record.

    The parsed-report seam the controls above inject through is only complete
    if a checker, once handed a record, opens nothing else. Until issue #288
    `check_state_report` silently re-read the committed single-state record
    to print the cross-record comparison, so an in-memory caller still needed
    that file on disk and the normal path compared a second read rather than
    the one it had validated. `run_checks` now prints the comparison from the
    copies it validated; this probe holds that line.

    Returns one `(record, diagnosis)` per checker that opened a file, so the
    caller can name it; empty when neither did. Only `OSError` is a leak: the
    records are the unmutated ones, so a `SystemExit` here would mean one of
    them fails validation outright, which is not this probe's to classify.
    `Path.open` and the `open` builtin are both replaced: every `pathlib`
    read goes through the former, a bare `open()` is the latter.
    """
    checkers = (
        ("all-state",
         lambda: ta.check_state_report(ctx["states"], ctx["report"])),
        ("single-state",
         lambda: ta.check_report(ctx["arcs"], ctx["single_report"])),
    )

    def refuse(target, *args, **kwargs):
        raise PermissionError(13, "refused by the I/O probe", str(target))

    leaks = []
    for record, check in checkers:
        with (patch.object(Path, "open", refuse),
              patch("builtins.open", refuse),
              contextlib.redirect_stdout(io.StringIO())):
            try:
                check()
            except OSError as exc:
                leaks.append((record, " ".join(str(exc).split())))
    return leaks


def run_negative_controls() -> int:
    """Run every control twice, then the shadow and I/O probes. Exit 0 only if
    every control bites, the shadow probe is shadowed and no file is opened."""
    ctx = control_context()
    by_target = {t: sum(c.target == t for c in CONTROLS)
                 for t in ("enumeration", "report", "single_report")}
    print(f"negative controls: {len(CONTROLS)} mutations -- "
          f"{by_target['enumeration']} of the enumeration (check_arc_states), "
          f"{by_target['report']} of the recorded all-state report "
          f"(check_state_report) and {by_target['single_report']} of the "
          f"recorded single-state report (check_report). Each must be "
          f"rejected by the assertion it names, not merely rejected.")
    first = [run_control(c, ctx) for c in CONTROLS]
    # Run the whole table a second time in the same process: every control
    # mutates a deep copy, so a control that leaked into the shared inputs
    # would change another's verdict here.
    again = [run_control(c, ctx) for c in CONTROLS]

    failed = []
    for c, (verdict, diag) in zip(CONTROLS, first):
        print(f"  {verdict:8} {c.name:28} rejected by {c.assertion}"
              if verdict == "rejected" else
              f"  {verdict:8} {c.name:28} should be rejected by {c.assertion}")
        head = diag[:150] or "(no diagnosis: the check did not raise at all)"
        print(f"           {head}")
        if verdict != "rejected":
            failed.append((c, verdict, diag))

    sys.stdout.flush()  # keep every diagnosis below after the per-control log
    if first != again:
        drifted = [c.name for c, a, b in zip(CONTROLS, first, again) if a != b]
        print("FAIL: controls leaked into one another -- a second pass in the "
              f"same process changed the verdict of {drifted}", file=sys.stderr)
        return EXIT_CONTROL_QUIET
    print(f"  ok: the same {len(CONTROLS)} verdicts on a second pass in this "
          "process, so no control leaks into another's inputs")

    # The shadow probe: the name-collision control built the obvious way must
    # be reported as shadowed, which is what proves the per-control diagnosis
    # match above is doing work rather than accepting any nonzero exit.
    probe, probe_diag = run_control(SHADOW_PROBE, ctx)
    if probe != "shadowed":
        print(f"FAIL: the shadow probe ({SHADOW_PROBE.name}) was reported "
              f"{probe!r}, expected 'shadowed'. It mutates `side`, which the "
              "oracle state-list comparison reads, so it must be caught there "
              "and not by the name-collision check it nominally targets; a "
              "runner that reports it rejected is accepting any nonzero exit "
              f"as proof. Diagnosis: {probe_diag[:200]}", file=sys.stderr)
        return EXIT_CONTROL_QUIET
    print(f"  ok: shadow probe {SHADOW_PROBE.name} is reported shadowed, not "
          "rejected -- it is caught by the oracle state-list comparison "
          "before the name-collision check it targets, so it would prove "
          "nothing about name uniqueness")

    leaks = run_io_probe(ctx)
    for record, diag in leaks:
        print(f"FAIL: the {record} report checker opened a file after being "
              f"handed a parsed record: {diag}. A checker that re-reads a "
              "committed record is a hidden dependency on the caller's "
              "filesystem, and may compare a different read than the one it "
              "validated; the cross-record comparison belongs to run_checks, "
              "which prints it from the copies it already validated",
              file=sys.stderr)
    if leaks:
        return EXIT_CONTROL_QUIET

    if failed:
        for c, verdict, diag in failed:
            why = ("was caught by a different assertion, so it proves nothing "
                   "about the one it targets"
                   if verdict == "shadowed" else
                   "did not fail at all: the assertion it targets is gone or "
                   "weakened")
            print(f"control: {c.name} {why}. It reproduces: {c.reproduces}. "
                  f"Expected a diagnosis containing {list(c.expect)}, got "
                  f"{diag[:200]!r}", file=sys.stderr)
        print(f"control: {len(failed)} of {len(CONTROLS)} negative controls "
              "did not bite; the assertions no longer hold the ground they "
              "are credited with", file=sys.stderr)
        return EXIT_CONTROL_QUIET
    print(f"ok: all {len(CONTROLS)} negative controls rejected, each by the "
          "assertion it names")
    return 0
