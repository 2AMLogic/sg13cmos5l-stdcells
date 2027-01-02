#!/usr/bin/env python3
"""Checks for the corner-matrix timing-arc evidence (issue #120).

The arc list decides what the corner sweep measures, so it is checked against
two things it must not be allowed to drift from:

  * the **RTL models** -- the arcs are derived by evaluating the boolean
    expressions in `design/cells.json`, and are only as good as that
    evaluation. Every cell's every vector is compared against the exhaustive
    truth tables `rtl/<cell>.v` prints through iverilog (the same oracle
    `compare.py` uses), so an expression this sweep reads differently from
    the shipped RTL fails here rather than silently mis-measuring the
    library. The arc evaluator and RTL generator share a parser. A second
    oracle evaluates the raw catalog expression with Python bitwise operators
    so a parser error shared by the two is visible.
  * the **characterized Liberty** -- the arc count must equal the number of
    `timing ()` groups in the recorded TT `.lib`, so an arc the
    characterization found but this sweep does not measure (or vice versa) is
    a failure.

Then every recorded single-state report is checked for shape -- the historical
`records/corners.report.json` and `records/corners_resized.report.json`, the
same request re-run after the output-PMOS resize of decision record 0008
(issue #221): every arc measured once, with a finite delay, at each ratified
corner, the three corners being the ratified (process, Vdd, temperature)
tuples and not merely three entries, every measurement limited and spec-row
tagged. Whether those measurements *passed* is the report's own verdict and is
printed, not asserted -- a recorded failure is evidence, not a broken test
(spec/decision-records/0005). What the re-run moved against the historical
record is printed beside it, so the numbers the README quotes are re-derived
on every run.

The same two checks run over the all-state sweep (issue #124), which measures
every side-input state that propagates an arc rather than the first one:

  * the **enumeration** -- `arc_states()` must agree with `arcs()` about which
    arcs exist and about each arc's first state (both read the one shared
    `propagating_states()` helper, so a disagreement means that helper is
    being called inconsistently), its measurement names must be unique, and
    every non-unate arc must end up measuring each output edge from *both*
    input-edge directions. That last one is the property the single-state
    sweep cannot have, so it is asserted rather than assumed.
  * the **report** -- `records/corner_states.report.json`, if recorded, must
    cover every (arc, state, output edge) at every ratified corner. Verdict
    printed, not asserted, as above; when both reports are present the
    per-arc worst-over-states is printed against the single-state record so
    the comparison is reproducible rather than transcribed.

Every assertion over the all-state sweep carries a committed negative control
that proves it still bites (issue #148), and so does every assertion over the
single-state record (issue #244). Both reports are checked by the one
`check_arc_report`, but through two separate callers -- `check_report` and
`check_state_report` -- so each record has its own controls: one that only
reaches the all-state caller proves nothing about `check_report` dropping or
mislabelling its call. The controls live in the sibling `arc_controls.py`,
which `--negative-control` delegates to; they run in-process over deep copies
of the enumeration and of each parsed report, so no control writes to,
doctors, or restores any committed record:

    python3 verification/functional/test_arcs.py
    python3 verification/functional/test_arcs.py --negative-control
"""
from __future__ import annotations

import argparse
import collections
import json
import math
import re
import sys
from pathlib import Path
from typing import Callable

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(HERE))

import gen_functional as g  # noqa: E402

TT_LIB = ROOT / "sim" / "characterize" / "records" / "s5l_tt_1p20v_25c.lib"
REPORT = HERE / "records" / "corners.report.json"
# The same request re-run on the live netlists after decision record 0008
# resized three cells (issue #221). Records are append-only, so the re-run is
# a second file and the historical one above is untouched.
RESIZED_REPORT = HERE / "records" / "corners_resized.report.json"
STATE_REPORT = HERE / "records" / "corner_states.report.json"
PY_OP = {"!": "~", "*": "&", "+": "|", "^": "^", "(": "(", ")": ")"}


def arc_key(a: dict) -> tuple[str, str, str]:
    return (a["cell"], a["output"], a["pin"])


def expected(expr: str, inputs: dict[str, int]) -> int:
    """Evaluate the catalog directly. Only bits and bitwise operators reach eval."""
    tokens = re.findall(r"[A-Za-z_]\w*|\S", expr)
    py = " ".join(str(inputs[t]) if t in inputs else PY_OP[t] for t in tokens)
    return eval(py, {"__builtins__": {}}) & 1


def check_evaluator_against_rtl() -> tuple[int, dict]:
    """Check both catalog evaluators against every Icarus vector/output pair."""
    import compare

    rtl = compare.rtl_tables()
    if not rtl:
        raise SystemExit("no RTL truth tables; iverilog/vvp produced nothing")
    checked = 0
    for c in g.cells():
        ins = c["inputs"]
        for o, expr in c["outputs"].items():
            node = g.expression(expr, ins)
            for k, vec in enumerate(g.vectors(len(ins))):
                want = rtl.get((c["name"], o, k))
                if want is None:
                    raise SystemExit(f"no RTL table for {c['name']}.{o}[{k}]")
                inputs = dict(zip(ins, vec))
                got = int(g.evaluate(node, inputs))
                if got != want:
                    raise SystemExit(
                        f"evaluating {expr!r} disagrees with rtl/{c['name']}.v "
                        f"at vector {k} ({inputs}): {got} != {want}")
                independent = expected(expr, inputs)
                if independent != want:
                    raise SystemExit(
                        f"independent catalog oracle for {c['name']}.{o} at vector {k} "
                        f"({inputs}): {expr!r} gives {independent}, RTL gives {want}")
                checked += 1
    return checked, rtl


def states_from_rtl(rtl: dict) -> dict[tuple[str, str, str], list[tuple[dict, bool]]]:
    """Every arc's propagating states, derived from the iverilog truth tables.

    An **independent** oracle for what `gen_functional.propagating_states()`
    returns. These tables come from `rtl/<cell>.v` elaborated by iverilog, so
    nothing on this path shares code with the arc enumeration under test.

    Without it the non-unateness assertion below is circular, and provably so:
    an earlier draft of this test derived "which arcs are non-unate" from the
    same `out_on_rise` field it was checking, and therefore *accepted* a
    non-unate arc flattened to unate -- the flattened arc simply dropped out
    of the set being checked. A negative control caught it. The oracle is the
    fix: the expected state list, including each state's output direction, is
    asserted against the RTL rather than against itself.
    """
    out = {}
    for c in g.cells():
        ins = c["inputs"]
        n = len(ins)
        for o in c["outputs"]:
            for p in ins:
                rest = [q for q in ins if q != p]
                found = []
                for k in range(1 << len(rest)):
                    v = {q: bool((k >> (len(rest) - 1 - b)) & 1)
                         for b, q in enumerate(rest)}

                    def vector(pin_high: bool, v=v, p=p, ins=ins, n=n) -> int:
                        bits = {**v, p: pin_high}
                        return sum(int(bits[q]) << (n - 1 - j)
                                   for j, q in enumerate(ins))

                    try:
                        lo = rtl[(c["name"], o, vector(False))]
                        hi = rtl[(c["name"], o, vector(True))]
                    except KeyError as exc:
                        raise SystemExit(
                            f"no RTL table entry for {c['name']}.{o} {exc}")
                    if lo != hi:
                        found.append((v, bool(hi)))
                out[(c["name"], o, p)] = found
    return out


def check_arcs_against_liberty(arcs: list[dict]) -> None:
    """One arc per `timing ()` group of the recorded TT Liberty, no gaps."""
    gaps = [a for a in arcs if a["side"] is None]
    if gaps:
        raise SystemExit("arcs with no propagating state (declared gaps): "
                         + ", ".join(f"{a['cell']}.{a['pin']}->{a['output']}"
                                     for a in gaps))
    cells = {c["name"] for c in g.cells()}
    covered = {a["cell"] for a in arcs}
    if covered != cells:
        raise SystemExit(f"arcs cover {len(covered)} cells, not all {len(cells)}: "
                         f"missing {sorted(cells - covered)}")
    groups = len(re.findall(r"^\s*timing \(\)", TT_LIB.read_text(), re.M))
    if groups != len(arcs):
        raise SystemExit(
            f"{len(arcs)} derived arcs but {groups} `timing ()` groups in "
            f"{TT_LIB.relative_to(ROOT)}: the sweep and the characterized "
            "Liberty disagree about which arcs exist")


def check_arc_states(arcs: list[dict], states: list[dict],
                     rtl: dict) -> None:
    """The all-state enumeration against the RTL oracle and against `arcs()`.

    Asserts, in order: `arc_states()` reproduces the oracle's state list for
    every arc -- the states themselves *and* each one's output direction; it
    covers exactly the arcs `arcs()` does and starts each from the state
    `arcs()` measures; its measurement names are unique; and for every arc the
    oracle calls non-unate, the sweep measures each output edge from both
    input-edge directions. That last property is what the single-state sweep
    cannot have, so it is asserted, not assumed.
    """
    oracle = states_from_rtl(rtl)
    by_arc: dict[tuple[str, str, str], list[dict]] = {}
    for s in states:
        by_arc.setdefault(arc_key(s), []).append(s)

    if set(by_arc) != set(oracle):
        raise SystemExit(
            "arc_states() and the RTL oracle disagree about which arcs exist: "
            f"{sorted(set(by_arc) ^ set(oracle))[:5]}")
    if set(by_arc) != {arc_key(a) for a in arcs}:
        raise SystemExit(
            "arc_states() and arcs() disagree about which arcs exist: "
            f"{sorted(set(by_arc) ^ {arc_key(a) for a in arcs})[:5]}")

    for k, want in oracle.items():
        got = by_arc[k]
        if not want:
            if len(got) != 1 or got[0]["side"] is not None:
                raise SystemExit(f"{k} propagates in no state per the RTL, so "
                                 f"it must appear once as a declared gap; got "
                                 f"{len(got)} entries")
            continue
        if [(s["side"], s["out_on_rise"]) for s in got] != want:
            raise SystemExit(
                f"{k}: arc_states() yields "
                f"{[(g.held_tag(s), s['out_on_rise']) for s in got]} but the "
                f"iverilog RTL truth tables give "
                f"{[({q: int(b) for q, b in v.items()}, h) for v, h in want]}")
        if [s["state_index"] for s in got] != list(range(len(got))):
            raise SystemExit(f"{k} has state indices "
                             f"{[s['state_index'] for s in got]}, not 0..n-1")
        if any(s["state_count"] != len(want) for s in got):
            raise SystemExit(f"{k} disagrees about its state count")

    for a in arcs:
        got = by_arc[arc_key(a)]
        if got[0]["side"] != a["side"] or got[0]["out_on_rise"] != a["out_on_rise"]:
            raise SystemExit(
                f"{arc_key(a)}: arcs() measures state {a['side']} but "
                f"arc_states()[0] is {got[0]['side']} -- the two enumerations "
                "are not reading the same propagating_states() order")
        if a["state_count"] != len(oracle[arc_key(a)]):
            raise SystemExit(f"{arc_key(a)}: arcs() reports "
                             f"{a['state_count']} propagating states, the RTL "
                             f"gives {len(oracle[arc_key(a)])}")

    names = [g.arc_state_meas_name(s, e) for s in states
             if s["side"] is not None for e in ("r", "f")]
    if len(names) != len(set(names)):
        dupes = sorted({n for n in names if names.count(n) > 1})
        raise SystemExit(f"all-state measurement names collide: {dupes[:5]}")

    nonunate = sorted(k for k, v in oracle.items() if len({h for _, h in v}) > 1)
    if not nonunate:
        raise SystemExit("the RTL oracle finds no non-unate arc; this library "
                         "has mux and xor cells, so that cannot be right")
    for k in nonunate:
        for edge in ("r", "f"):
            dirs = {g.trig_edge(s, edge) for s in by_arc[k]}
            if dirs != {"RISE", "FALL"}:
                raise SystemExit(
                    f"non-unate arc {k} measures its {edge} output edge from "
                    f"{sorted(dirs)} only; covering every state must give both")
    multi = [k for k, v in by_arc.items() if len(v) > 1]
    print(f"ok: {len(states)} (arc, state) pairs over {len(by_arc)} arcs "
          f"({len(multi)} multi-state, {len(nonunate)} non-unate), every state "
          f"and its output direction matching the iverilog RTL truth tables; "
          f"{len(names)} unique delay names; every non-unate arc measures both "
          f"output edges from both input-edge directions")


def ratified_corner_tuples() -> list[tuple]:
    """The ratified corners as a report records them: (process, Vdd, temp).

    From `g.char.CORNERS`, the table `build_arc_request` writes the request's
    corner units from, so the expectation cannot drift from what is swept.
    """
    return [(key, c["supply_v"], c["temperature_c"])
            for key, c in g.char.CORNERS.items()]


def corner_tuple(corner: dict) -> tuple:
    """What one report corner says it simulated, in the same three fields.

    Read from the corner's own `process`, `supply_v` and `temperature_c`, not
    parsed out of its `corner_id`: the id is a label klt derives from them.
    """
    supply = corner.get("supply_v")
    return (corner.get("process"),
            supply.get("Vdd") if isinstance(supply, dict) else None,
            corner.get("temperature_c"))


def repeated(names: list[str]) -> list[str]:
    """The names that occur more than once, sorted."""
    return sorted(n for n, k in collections.Counter(names).items() if k > 1)


def is_finite_delay(value: object) -> bool:
    """A delay klt measured: a real, finite number. `None` is a `.meas` that
    never completed; `bool` is excluded because it is an `int` in Python."""
    return (isinstance(value, (int, float)) and not isinstance(value, bool)
            and math.isfinite(value))


def check_arc_report(entries: list[dict], report: dict, *,
                     name: Callable[[dict, str], str] = g.arc_meas_name,
                     label: str = "report",
                     unit: str = "arcs") -> set[str]:
    """The shape every `klt sim` timing-arc report must have, whichever sweep.

    One validator for both the single-state record (`corners.report.json`,
    checked by `check_report`) and the all-state one
    (`corner_states.report.json`, checked by `check_state_report`),
    parameterized by the measurement namer exactly as
    `gen_functional.build_arc_request` is, so the two records cannot be judged
    by different rules and the report-side negative controls (`arc_controls`)
    guard both code paths. Asserts, in order: the rollup measures exactly the
    expected `(entry, output edge)` names -- a missing *and* an unexpected one
    are both diagnosed, and an arc with no propagating state (a declared gap)
    is not expected, as in `build_corner_measurements` -- and lists each of
    them once; every rollup entry carries `limits.max` and is tagged with
    `g.SPEC_ROW`; the report has one entry per ratified corner, and those
    entries are the ratified (process, Vdd, temperature) tuples, each once;
    and every corner measures the full name set, each name once and with a
    finite delay. Returns that set for the caller's own reporting.

    The corner identity, the once-each counts and the finite delay were not
    asserted before issue #221: a report whose slow corner was a second copy
    of the typical one still had three entries and every name, and passed.
    """
    want = {name(a, e) for a in entries if a["side"] is not None
            for e in ("r", "f")}
    listed = [m["name"] for m in report["measurements"]]
    rollup = {m["name"]: m for m in report["measurements"]}
    if set(rollup) != want:
        raise SystemExit(
            f"{label} measures {len(rollup)} names, expected {len(want)}: "
            f"missing {sorted(want - set(rollup))[:5]}, "
            f"unexpected {sorted(set(rollup) - want)[:5]}")
    if len(listed) != len(rollup):
        raise SystemExit(
            f"{label} lists {repeated(listed)[:5]} more than once in its "
            f"rollup: {len(listed)} entries for {len(rollup)} names")
    for meas_name, m in rollup.items():
        if not m.get("limits", {}).get("max"):
            raise SystemExit(f"{meas_name} carries no limits.max")
        if m.get("spec_row") != g.SPEC_ROW:
            raise SystemExit(f"{meas_name} is not tagged spec_row "
                             f"{g.SPEC_ROW!r}")

    corner_ids = [c["corner_id"] for c in report["corners"]]
    if len(corner_ids) != len(g.char.CORNERS):
        raise SystemExit(f"{label} has corners {corner_ids}, expected one per "
                         f"ratified corner ({list(g.char.CORNERS)})")
    recorded = collections.Counter(corner_tuple(c) for c in report["corners"])
    if recorded != collections.Counter(ratified_corner_tuples()):
        raise SystemExit(
            f"{label} records corners {sorted(recorded.elements(), key=repr)}"
            f", expected each ratified (process, Vdd, temperature) exactly "
            f"once: {sorted(ratified_corner_tuples(), key=repr)}")
    for corner in report["corners"]:
        listed = [m["name"] for m in corner["measurements"]]
        names = set(listed)
        if names != want:
            raise SystemExit(f"corner {corner['corner_id']} measures "
                             f"{len(names)} of {len(want)} {unit}: missing "
                             f"{sorted(want - names)[:5]}")
        if len(listed) != len(names):
            raise SystemExit(f"corner {corner['corner_id']} lists "
                             f"{repeated(listed)[:5]} more than once: "
                             f"{len(listed)} entries for {len(names)} {unit}")
        for m in corner["measurements"]:
            if not is_finite_delay(m.get("value")):
                raise SystemExit(
                    f"corner {corner['corner_id']} records no finite delay "
                    f"for {m['name']} (value {m.get('value')!r}): a "
                    "measurement that did not complete bounds nothing")
    return want


def check_state_report(states: list[dict], report: dict) -> None:
    """Coverage and shape of the all-state report. Verdict printed, not asserted.

    Takes the parsed report rather than reading `STATE_REPORT` itself, which is
    the whole seam the report-side negative controls need: a control injects a
    mutated copy in memory instead of doctoring the committed record on disk
    and restoring it afterwards (issue #148). The shape itself is
    `check_arc_report`, shared with the single-state record. Opens no file:
    the comparison against the single-state record is `print_state_comparison`,
    which `run_checks` calls with the two copies it already validated, so the
    numbers it prints come from the reads that were checked (issue #288).
    """
    want = check_arc_report(states, report, name=g.arc_state_meas_name,
                            label="all-state report",
                            unit="(arc, state, edge) triples")
    corner_ids = [c["corner_id"] for c in report["corners"]]
    print(f"all-state report: status {report['status']}, {len(corner_ids)} "
          f"corners ({', '.join(corner_ids)}), {len(want)} delays each, "
          f"limit {g.LIMIT_NS} ns, batch job "
          f"{report.get('environment', {}).get('remote', {}).get('job_id')}")
    for corner in report["corners"]:
        bad = [m["name"] for m in corner["measurements"] if m["status"] != "pass"]
        print(f"  {corner['corner_id']}: {corner['status']}, "
              f"{len(corner['measurements']) - len(bad)}/{len(want)} pass"
              + (f"; over the bound: {', '.join(bad)}" if bad else ""))


def print_state_comparison(states: list[dict], state_report: dict,
                           single_report: dict) -> None:
    """What measuring every state changed, per corner. Printed, never asserted.

    Two spreads, kept apart on purpose, because only one of them is a property
    of the library:

      * the **state spread** -- for each multi-state arc edge, the worst delay
        over its states against that same arc's *first* state, both taken from
        this one all-state run. Same job, same deck, same environment, so the
        difference is the side-input state and nothing else. This is the number
        the single-state sweep could not see.
      * the **run-to-run spread** -- the same delay for every *single*-state
        arc, this run against `corners.report.json`. Those arcs have one state,
        so any difference between the two records is numerical: a larger deck
        means a different matrix and a different adaptive timestep. It is
        printed as the floor under which a state spread is not a real effect.

    Also named: which delays are over the bound, and whether that set differs
    from the single-state record's (an arc that passed single-state and fails
    here is a finding, not a tolerance).
    """
    by_arc: dict[tuple[str, str, str], list[dict]] = {}
    for s in states:
        if s["side"] is not None:
            by_arc.setdefault(arc_key(s), []).append(s)
    limit_s = g.LIMIT_NS * 1e-9
    for corner in state_report["corners"]:
        cid = corner["corner_id"]
        vals = {m["name"]: m["value"] for m in corner["measurements"]}
        single = next((c for c in single_report["corners"]
                       if c["corner_id"] == cid), None)
        over = sorted(m["name"] for m in corner["measurements"]
                      if m["value"] is not None and m["value"] > limit_s)
        print(f"  {cid}: {len(over)} of {len(corner['measurements'])} delays "
              f"over the {g.LIMIT_NS} ns bound")

        spread, noise = [], []
        for k, group in by_arc.items():
            for edge in ("r", "f"):
                got = [(vals[g.arc_state_meas_name(s, edge)], s) for s in group
                       if vals.get(g.arc_state_meas_name(s, edge)) is not None]
                if len(got) != len(group):
                    continue
                worst, s = max(got, key=lambda x: x[0])
                first = next(v for v, q in got if q["state_index"] == 0)
                if len(group) > 1:
                    spread.append((worst - first, worst, first, k, edge, s))
                elif single is not None:
                    was = {m["name"]: m["value"]
                           for m in single["measurements"]}.get(
                               g.arc_meas_name(group[0], edge))
                    if was is not None:
                        noise.append((abs(worst - was), k, edge))
        print(f"    state spread over {len(spread)} multi-state arc edges "
              f"(worst state vs. this run's first state):")
        for d, worst, first, k, edge, s in sorted(spread, reverse=True)[:10]:
            print(f"      {k[0]} {k[2]}->{k[1]} {edge}: {first * 1e9:.4f} -> "
                  f"{worst * 1e9:.4f} ns (+{d * 1e9:.4f}) holding "
                  f"{g.held_tag(s) or '(single input)'}, margin "
                  f"{(limit_s - worst) * 1e9:+.4f} ns")
        if spread:
            print(f"      largest state spread {max(spread)[0] * 1e9:+.4f} ns; "
                  f"{sum(1 for x in spread if x[0] > 0)} of {len(spread)} arc "
                  "edges are slowest in a state the single-state sweep skipped")
        if noise:
            print(f"    run-to-run spread on the {len(noise)} single-state arc "
                  f"edges vs. corners.report.json: max "
                  f"{max(noise)[0] * 1e9:.4f} ns on "
                  f"{max(noise)[1][0]} {max(noise)[1][2]}->{max(noise)[1][1]} "
                  f"{max(noise)[2]} -- these arcs have one state, so this is "
                  "the numerical floor, not an effect")
        if single is None:
            print(f"    {cid} is not in the single-state record; no comparison")
            continue
        was_over = sorted(m["name"] for m in single["measurements"]
                          if m["value"] is not None and m["value"] > limit_s)
        was_arcs = {n.rsplit("_", 1)[0] for n in was_over}
        now_arcs = {g.arc_meas_name(by_arc[arc_key(s)][0], n.rsplit("_", 1)[1])
                    .rsplit("_", 1)[0]
                    for n in over
                    for s in states
                    if s["side"] is not None
                    and g.arc_state_meas_name(s, n.rsplit("_", 1)[1]) == n}
        print(f"    over the bound here: {', '.join(over) or 'none'}")
        if now_arcs - was_arcs:
            print(f"    NEW over the bound, passed single-state: "
                  f"{', '.join(sorted(now_arcs - was_arcs))}")
        elif was_arcs - now_arcs:
            print(f"    over the bound single-state but not here: "
                  f"{', '.join(sorted(was_arcs - now_arcs))}")
        else:
            print("    same arcs over the bound as the single-state record")


def check_report(arcs: list[dict], report: dict) -> None:
    """Shape of a recorded corner report. Verdict is printed, not asserted.

    Takes the parsed report, as `check_state_report` does, so a newly recorded
    single-state sweep can be validated before it is committed rather than
    hand-checked; the shape is `check_arc_report`, shared with the all-state
    record. `run_checks` calls it once per single-state record -- the
    historical one and the post-resize re-run (issue #221) -- so both are held
    to the one rule, and the controls that guard this caller guard both.
    """
    want = check_arc_report(arcs, report)
    corner_ids = [c["corner_id"] for c in report["corners"]]
    limit_s = g.LIMIT_NS * 1e-9
    worst = max(
        ((m["value"], m["name"], c["corner_id"])
         for c in report["corners"] for m in c["measurements"]
         if m.get("value") is not None),
        default=None)
    print(f"report: status {report['status']}, {len(corner_ids)} corners "
          f"({', '.join(corner_ids)}), {len(want)} arc delays each, "
          f"limit {g.LIMIT_NS} ns, batch job "
          f"{report.get('environment', {}).get('remote', {}).get('job_id')}")
    if worst:
        print(f"  worst arc: {worst[1]} at {worst[2]} = {worst[0] * 1e9:.4f} ns "
              f"(margin {(limit_s - worst[0]) * 1e9:+.4f} ns)")
    for corner in report["corners"]:
        bad = [m["name"] for m in corner["measurements"] if m["status"] != "pass"]
        print(f"  {corner['corner_id']}: {corner['status']}, "
              f"{len(corner['measurements']) - len(bad)}/{len(want)} arcs pass"
              + (f"; over the bound: {', '.join(bad)}" if bad else ""))


def print_rerun_comparison(arcs: list[dict], rerun: dict, before: dict,
                           before_name: str) -> None:
    """What a re-run moved against the earlier single-state record. Printed,
    never asserted.

    Both records come from the one request and the one deck, and the deck
    includes the live netlists, so the two differ by whatever the netlists did
    between the runs -- for `corners_resized.report.json`, decision record
    0008's output-PMOS resize. Per corner: how many delays were over the bound
    before and are now, the tightest margin now, how many delays are
    *identical* to the earlier record and which cells the rest belong to (so
    "only the resized cells moved" is read off the two records, not assumed),
    how far the rise and the fall delays that moved did, then every delay the
    earlier record has over the bound with its delay and signed margin in
    both, and any delay over the bound now that was inside it before. Called
    only with two records `check_report` has validated, so every value here
    is a finite delay and both hold the same names.
    """
    cell_of = {g.arc_meas_name(a, e): a["cell"] for a in arcs
               if a["side"] is not None for e in ("r", "f")}
    limit_s = g.LIMIT_NS * 1e-9
    was = {c["corner_id"]: {m["name"]: m["value"] for m in c["measurements"]}
           for c in before["corners"]}
    print(f"re-run against {before_name} (signed margin = {g.LIMIT_NS} ns "
          "minus delay):")
    for corner in rerun["corners"]:
        cid = corner["corner_id"]
        now = {m["name"]: m["value"] for m in corner["measurements"]}
        old = was.get(cid)
        if old is None:
            print(f"  {cid} is not in {before_name}; no comparison")
            continue
        same = sum(1 for n in now if now[n] == old[n])
        moved = sorted({cell_of[n] for n in now if now[n] != old[n]})
        tight = max(now, key=lambda n: now[n])
        print(f"  {cid}: {sum(v > limit_s for v in old.values())} over the "
              f"bound before, {sum(v > limit_s for v in now.values())} now; "
              f"tightest margin now {(limit_s - now[tight]) * 1e9:+.4f} ns "
              f"({tight}); {same} of {len(now)} delays identical to the "
              f"earlier record, the other {len(now) - same} in "
              f"{', '.join(moved) or 'no cell'}")
        for edge, word in (("r", "rise"), ("f", "fall")):
            delta = [now[n] - old[n] for n in now
                     if now[n] != old[n] and n.endswith(f"_{edge}")]
            if delta:
                print(f"    the {len(delta)} {word} delays that moved: "
                      f"{min(delta) * 1e9:+.4f} to {max(delta) * 1e9:+.4f} ns")
        for n in sorted((n for n in old if old[n] > limit_s),
                        key=lambda n: old[n], reverse=True):
            print(f"    {n}: {old[n] * 1e9:.4f} -> {now[n] * 1e9:.4f} ns, "
                  f"margin {(limit_s - old[n]) * 1e9:+.4f} -> "
                  f"{(limit_s - now[n]) * 1e9:+.4f} ns")
        new_over = sorted(n for n in now
                          if now[n] > limit_s and not old[n] > limit_s)
        if new_over:
            print(f"    NEW over the bound, inside it before: "
                  f"{', '.join(new_over)}")


def run_checks() -> int:
    arcs = g.arcs()
    states = g.arc_states()
    checked, rtl = check_evaluator_against_rtl()
    print(f"ok: the shared evaluator and independent catalog oracle match the "
          f"RTL truth tables on {checked} vector/output pairs")
    check_arcs_against_liberty(arcs)
    print(f"ok: {len(arcs)} arcs, 0 gaps, all {len(g.cells())} cells, one per "
          f"`timing ()` group of the recorded TT Liberty")
    check_arc_states(arcs, states, rtl)
    single = resized = state = None
    if REPORT.exists():
        single = json.loads(REPORT.read_text())
        print(f"{REPORT.relative_to(ROOT)}:")
        check_report(arcs, single)
    else:
        print(f"skip: {REPORT.relative_to(ROOT)} not recorded yet")
    if RESIZED_REPORT.exists():
        resized = json.loads(RESIZED_REPORT.read_text())
        print(f"{RESIZED_REPORT.relative_to(ROOT)}:")
        check_report(arcs, resized)
        if single is not None:
            print_rerun_comparison(arcs, resized, single, REPORT.name)
    else:
        print(f"skip: {RESIZED_REPORT.relative_to(ROOT)} not recorded yet")
    if STATE_REPORT.exists():
        state = json.loads(STATE_REPORT.read_text())
        check_state_report(states, state)
    else:
        print(f"skip: {STATE_REPORT.relative_to(ROOT)} not recorded yet")
    if single is not None and state is not None:
        print_state_comparison(states, state, single)
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Checks for the corner-matrix timing-arc evidence.")
    ap.add_argument("--checks", action="store_true",
                    help="run the normal pass (the default when no mode is "
                         "given)")
    ap.add_argument("--negative-control", action="store_true",
                    help="run only the committed negative controls: every "
                         "mutation must be rejected by the assertion it names")
    args = ap.parse_args(argv)
    if args.checks and args.negative_control:
        ap.error("--checks cannot be combined with --negative-control: a "
                 "control run asserts that the checks *fail* on a deliberately "
                 "mutated copy, so a zero exit there means the opposite of "
                 "what it means for a normal pass, and one process must not "
                 "report both under one status")
    if args.negative_control:
        # Imported here, not at the top: arc_controls imports this module
        # back for the checks it mutates copies of, and the normal pass has
        # no use for the harness.
        import arc_controls

        return arc_controls.run_negative_controls()
    return run_checks()


if __name__ == "__main__":
    sys.exit(main())
