"""Insights › Flexibility's rules (move INS-3, rebuild Phase 2, 2026-10-19), so
the phone's assessment screens follow the Streamlit page step for step: the
screen's read, the capture flow (its order, its progress ticks, the battery's
early answer, the leg-day check, the setup number offered back, the readings
merged in), filling in a missing reading, and the slot counts.

The METHOD stays where it is: services/battery.py runs the slots and stops at
the first failure, the cluster module (cluster_a_battery.py) owns its tests
and their order, and services/flexibility.py joins the layers. This module
only asks them, so a screen can never disagree with the evaluator.

Fault F10: the populated screen printed "of 4 slots run" and counted "4 minus
the slots run" as not measured, with the 4 typed in; the battery has three
slots since gate 0 was removed, so a full run read "3 of 4" and claimed a slot
was skipped. The count is the battery's own (slots_total).
"""

from __future__ import annotations

from datetime import date, timedelta

from services import battery as btry
from services import flexibility as fx


def _battery(cluster: str | None = None):
    return fx.CLUSTERS.get(cluster or fx.DEFAULT_CLUSTER, fx.CLUSTERS[fx.DEFAULT_CLUSTER])["battery"]


def read_data(repo, today: date, cluster: str | None = None) -> dict:
    """{"report", "count"}: the cluster's latest assessment run through the
    battery, with every stored assessment of that cluster counted toward the
    baseline mornings. The cluster is the flexibility goal's unless named
    (fx.GOAL_CLUSTER: the front split from 2026-11-11)."""
    key = cluster or fx.GOAL_CLUSTER
    own = fx.of_cluster(repo.get_flexibility_assessments(), key)
    latest = own[-1] if own else None
    return {"report": fx.assess(latest, today, baseline_sessions=len(own), cluster_key=key),
            "count": len(own)}


def slots_total(report) -> int:
    """How many slots the report's battery has (fault F10)."""
    return len(_battery(report.cluster).SLOT_EVALUATORS)


def slots_not_run(report) -> int:
    """Slots below the one that stopped: not measured, by the method."""
    run = len(report.result.slots) if report.result else 0
    return max(0, slots_total(report) - run)


# ─── The capture flow ────────────────────────────────────────────────────────

def begin(today: date, cold: bool, cluster: str | None = None) -> btry.Assessment:
    """A new, empty assessment of today, cold or warm."""
    return btry.Assessment(cluster=cluster or fx.DEFAULT_CLUSTER, taken_on=today,
                           readings=(), cold=cold)


def capture_order(draft: btry.Assessment) -> list[str]:
    """The tests to take, in order, asked of the battery module (a neutral
    reading well off the floor puts a comparison out of scope)."""
    battery = _battery(draft.cluster)
    applicable = getattr(battery, "applicable_tests", None)
    return list(applicable(draft) if applicable else battery.AVAILABLE_TESTS)


def skip_notes(draft: btry.Assessment) -> list[str]:
    """Why each test not in today's order is skipped, as the module words it."""
    battery = _battery(draft.cluster)
    order = set(capture_order(draft))
    notes = getattr(battery, "SKIP_NOTES", {})
    return [notes[key] for key in battery.AVAILABLE_TESTS
            if key not in order and notes.get(key)]


def clamp_step(step: int, order: list[str]) -> int:
    return max(0, min(int(step), len(order) - 1))


def step_ticks(order: list[str], step: int, draft: btry.Assessment | None) -> list[str]:
    """One tick per test: "now", "done" (a usable reading is in) or ""."""
    done = {r.test_key for r in draft.readings if r.usable} if draft else set()
    return ["now" if i == step else ("done" if key in done else "")
            for i, key in enumerate(order)]


def live_result(draft: btry.Assessment):
    """The battery run over what is in so far. A pattern means the slot that
    stopped has answered: a reading below a failure cannot be interpreted,
    so collecting more wastes the session."""
    return btry.run(draft.cluster, _battery(draft.cluster).SLOT_EVALUATORS, draft)


def legs_loaded_yesterday(repo, today: date) -> bool:
    """Yesterday's session loaded the legs: a cold reading today measures
    the leg day, not the baseline. A warning, never a block; a failed read is
    no warning."""
    try:
        return (today - timedelta(days=1)) in fx.leg_loading_days(
            repo.get_recent_sessions(days=3, today=today))
    except Exception:
        return False


def prior_setup(draft: btry.Assessment, earlier: tuple, test_key: str) -> tuple[float | None, bool]:
    """The setup number to offer back for a test, and whether it came from
    an earlier assessment. The setup number is the SAME every session by
    design: re-measuring it fresh by eye makes two sessions incomparable."""
    own = next((r.setup_value for r in draft.readings
                if r.test_key == test_key and r.setup_value is not None), None)
    if own is not None:
        return own, False
    for past in reversed(earlier or ()):
        value = next((r.setup_value for r in past.readings
                      if r.test_key == test_key and r.setup_value is not None), None)
        if value is not None:
            return value, True
    return None, False


def apply_entries(draft: btry.Assessment, test_key: str, entered: dict[str, float | None], *,
                  load: float | None = None, setup_value: float | None = None,
                  void: bool = False) -> btry.Assessment:
    """The step's readings merged into the draft, one per side typed (a side
    left blank is not a reading). Load and setup number travel with each
    reading: they are one datum."""
    test = _battery(draft.cluster).TESTS[test_key]
    updated = draft
    for side, value in entered.items():
        if value is None:
            continue
        updated = fx.merge_reading(updated, btry.Reading(
            test_key=test_key, value=float(value), unit=test.unit, side=side,
            load_kg=load, setup_value=setup_value, voided=bool(void)))
    return updated


def missing_inputs(assessment: btry.Assessment, report) -> list:
    """The one or two readings the battery is waiting on (the cluster module
    decides which)."""
    return list(_battery(assessment.cluster).missing_inputs(assessment, report.result))


def fill_missing(assessment: btry.Assessment, entered: dict) -> btry.Assessment:
    """The missing readings merged into the stored assessment, so the battery
    re-runs over them by the path a live reading takes. A setup number joins
    the reading it belongs to, every other field carried through."""
    battery = _battery(assessment.cluster)
    updated = assessment
    for item, value in entered.items():
        if value is None:
            continue
        if item.setup:
            existing = updated.reading(item.test_key)
            if existing is None:
                continue
            updated = fx.merge_reading(updated, btry.Reading(
                test_key=existing.test_key, value=existing.value, unit=existing.unit,
                side=existing.side, load_kg=existing.load_kg, setup_value=float(value),
                note=existing.note, voided=existing.voided))
        else:
            updated = fx.merge_reading(updated, btry.Reading(
                test_key=item.test_key, value=float(value),
                unit=battery.TESTS[item.test_key].unit, side=item.side))
    return updated


def finish(repo, draft: btry.Assessment) -> None:
    """Store the assessment, then drop the draft."""
    repo.save_flexibility_assessment(draft)
    repo.clear_flexibility_draft()


# ─── The retest inside the training session (WP-33) ──────────────────────────
#
# The 12-week block runs the retest as one session entry per test (goal_block.
# FLEXIBILITY_TESTS). Each entry's reading is typed on the session screen and
# rides in the session's save; the save stores them as ONE cold assessment of
# that morning, through the same merge the capture screen uses, so Insights ›
# Flexibility reads them. The battery's early answer is asked after each test:
# a pattern means the tests left are not needed that morning.

def session_reading(test_key: str, earlier: tuple, today: date) -> dict:
    """What a retest entry asks for: the test's unit and sides, the hint at the
    input, the setup number with the one from the last assessment offered
    back, and whether the step takes an added load."""
    # The block's retest entries are Cluster A's tests (weeks 1-2, WP-33), so
    # this path reads Cluster A whatever the goal is now.
    shown = test_out(_battery(fx.DEFAULT_CLUSTER).TESTS[test_key], earlier,
                     begin(today, cold=True, cluster=fx.DEFAULT_CLUSTER))
    return {"test_key": test_key, "unit": shown["unit"],
            "sides": ["left", "right"] if shown["bilateral"] else [""],
            "input_hint": shown["input_hint"].replace("**", ""),
            "setup_input": shown["setup_input"] or None,
            "prior_setup": shown["prior_setup"], "takes_load": shown["takes_load"]}


def readings_from_session(entries: list[dict], day: date) -> btry.Assessment:
    """The readings a session typed into its retest entries, as one cold
    assessment of `day`. Each entry: {"test_key", "values": {side: value},
    "setup_value", "load_kg"}; a side left blank is not a reading. Raises
    CaptureRefused on a test or a side the battery does not have. Cluster A's
    tests: the block's retest entries are its (see session_reading)."""
    draft = begin(day, cold=True, cluster=fx.DEFAULT_CLUSTER)
    order = capture_order(draft)
    for e in entries:
        key = e.get("test_key")
        if key not in order:
            raise CaptureRefused("unknown_test", [str(key)])
        test = _battery(draft.cluster).TESTS[key]
        sides = {"left", "right"} if test.bilateral else {""}
        values = {side: v for side, v in (e.get("values") or {}).items() if v is not None}
        if set(values) - sides:
            raise CaptureRefused("unknown_side", sorted(set(values) - sides))
        draft = apply_entries(draft, key, values, load=e.get("load_kg"),
                              setup_value=e.get("setup_value"))
    return draft


def session_check(entries: list[dict], day: date) -> dict:
    """The battery's early answer over the readings typed so far: a pattern
    means the slot that stopped has answered, and the tests left cannot be
    interpreted."""
    import cluster_a_battery as cba
    live = live_result(readings_from_session(entries, day))
    return {"pattern": live.pattern,
            "label": cba.PATTERNS.get(live.pattern, "") if live.pattern else "",
            "reason": live.slots[-1].reason if live.pattern and live.slots else ""}


def save_session_readings(repo, entries: list[dict], day: date) -> bool:
    """Store a session's retest readings as the assessment of `day`; False when
    none was typed. The same date replaces (save_flexibility_assessment), so
    the same session sent again stores one assessment."""
    assessment = readings_from_session(entries, day)
    if not assessment.readings:
        return False
    repo.save_flexibility_assessment(assessment)
    return True


# ─── The screen, served (GET /api/insights/flexibility and the capture
#     actions; rebuild Phase 2, milestone 5) ──────────────────────────────────

class CaptureRefused(ValueError):
    """A capture action that cannot be taken: `code` names why."""

    def __init__(self, code: str, details: list[str] | None = None):
        super().__init__(code if not details else f"{code}: {'; '.join(details)}")
        self.code = code


def reading_out(r: btry.Reading, cluster: str | None = None) -> dict:
    test = _battery(cluster).TESTS.get(r.test_key)
    return {"test_key": r.test_key, "label": test.label if test else r.test_key,
            "side": r.side, "value": r.value, "unit": r.unit,
            "load_kg": r.load_kg, "setup_value": r.setup_value, "voided": r.voided}


def test_out(test, earlier: tuple = (), draft: btry.Assessment | None = None) -> dict:
    """One test's protocol as the capture screen shows it, with the setup
    number to offer back when it has one (prior_setup) and whether the step
    takes an added load (an isometric spectrum test: load and reading are
    one datum)."""
    prior, from_earlier = (prior_setup(draft, earlier, test.key)
                           if draft is not None and test.setup_input else (None, False))
    return {
        "key": test.key, "label": test.label, "unit": test.unit, "slot": test.slot,
        "slot_label": btry.SLOT_LABELS[test.slot], "bilateral": test.bilateral,
        "setup": test.setup, "lock": test.lock, "measurement": test.measurement,
        "what_youre_testing": test.what_youre_testing, "adapted_from": test.adapted_from,
        "safety": test.safety, "input_hint": test.input_hint,
        "setup_input": test.setup_input,
        "takes_load": test.slot == btry.SLOT_SPECTRUM and "isometric" in test.key,
        "prior_setup": prior, "prior_setup_from_earlier": from_earlier,
    }


def guide(cluster: str | None = None) -> dict:
    """The protocol's fixed explanations, as the cluster modules write them:
    the three measures, the gap, the lock, the setup numbers, the progression
    variable, the nerve check and the second note (Cluster A's inside of the
    knee, the front split's front of the hip), the slots and why they run in
    order, and the tests held back for now. The goal's cluster unless named."""
    import flexibility_baselines as fb
    key = cluster or fx.GOAL_CLUSTER
    battery = _battery(key)
    moving_name, moving_why = getattr(battery, "PROGRESSION_VARIABLE", fb.PROGRESSION_VARIABLE)
    frozen = getattr(battery, "FROZEN_CONSTANTS", fb.FROZEN_CONSTANTS)
    # The second note and the code the phone heads it by: Cluster A's inside
    # of the knee, the front split's front of the hip.
    if getattr(battery, "MEDIAL_KNEE_NOTE", ""):
        second_code, second_note = "inner_knee", battery.MEDIAL_KNEE_NOTE
    else:
        second_code, second_note = "front_hip", getattr(battery, "FRONT_HIP_NOTE", "")
    return {
        "measures": [{"measure": m, "short": s, "long": lg}
                     for m, s, lg in fb.MEASURES_EXPLAINED],
        "gap": fb.GAP_EXPLAINED, "lock": fb.LOCK_EXPLAINED,
        "frozen": [{"name": n, "why": w} for n, w in frozen],
        "progression_variable": {"name": moving_name, "why": moving_why},
        "cluster_label": fx.CLUSTERS[key]["label"],
        "nerve_check": battery.NERVE_CHECK, "medial_knee_note": second_note,
        "second_note": second_code,
        "slots": [{"slot": s, "label": btry.SLOT_LABELS[s], "question": btry.SLOT_QUESTIONS[s],
                   "decides": btry.SLOT_DECIDES[s]}
                  for s in sorted(battery.SLOT_TESTS)],
        "held_back": [{"key": k, "label": battery.TESTS[k].label,
                       "until": battery.TESTS[k].deferred_until, "safety": battery.TESTS[k].safety}
                      for k in battery.DEFERRED_TESTS],
        "test_count": len(battery.AVAILABLE_TESTS),
    }


#: The how-to fields of a stack exercise (cluster_a_mechanics.Exercise).
EXERCISE_DETAIL_FIELDS = ("spectrum", "position", "movement", "feel", "stop", "progress",
                          "note", "adapted_from", "reverts_when", "deferred_until")


def _exercise_detail(name: str, cluster: str | None = None) -> dict | None:
    ex = fx.CLUSTERS.get(cluster or fx.DEFAULT_CLUSTER,
                         fx.CLUSTERS[fx.DEFAULT_CLUSTER])["mechanics"].exercise(name)
    if ex is None:
        return None
    return {k: getattr(ex, k, "") or "" for k in EXERCISE_DETAIL_FIELDS}


def report_out(repo, report, today: date) -> dict:
    """The populated screen: the pattern (or why there is none, with the one
    or two readings the battery is waiting on), whether it is trusted yet,
    the ladder (top rung first), the stack with each exercise's how-to, the
    slots run and the ones not run (F10), every reading, and the retest
    status."""
    cap = fx.CLUSTERS.get(report.cluster, fx.CLUSTERS[fx.DEFAULT_CLUSTER])["prescription"]
    result = report.result
    slots = result.slots if result else ()
    out = {
        "cluster_label": report.cluster_label, "stopped_at": report.stopped_at_label,
        "assessed_on": report.assessed_on, "pattern": report.pattern,
        "pattern_label": report.pattern_label, "trusted": report.trusted,
        "cold": bool(result.cold) if result else True,
        "baseline_sessions": result.baseline_sessions if result else 0,
        "baseline_required": btry.BASELINE_SESSIONS_REQUIRED,
        "reason": slots[-1].reason if slots else "",
        "ladder": [{"key": r.key, "label": r.label, "muscle": r.muscle, "state": r.state,
                    "unit": r.unit, "measured": r.measured, "target": r.target,
                    "fraction": r.fraction, "detail": r.detail, "pattern": r.pattern,
                    "provisional": r.provisional} for r in reversed(report.ladder)],
        "slots": [{"slot": s.slot, "label": btry.SLOT_LABELS[s.slot],
                   "question": btry.SLOT_QUESTIONS[s.slot], "passed": s.passed,
                   "indeterminate": s.indeterminate, "basis": s.basis, "reason": s.reason}
                  for s in slots],
        "slots_total": slots_total(report),
        "slots_not_run": slots_not_run(report),
        "readings": ([reading_out(r, report.cluster) for r in (slots[-1].readings or ())]
                     if slots else []),
        "missing": [],
        "stack": None,
        "stack_refused": "",
        "retest": None,
        "retest_text": cap.RETEST,
    }
    if not report.pattern:
        own = fx.latest(repo.get_flexibility_assessments(), report.cluster)
        if own is not None:
            out["missing"] = [{"test_key": m.test_key, "side": m.side, "setup": m.setup,
                               "label": m.label, "hint": m.hint}
                              for m in missing_inputs(own, report)]
    else:
        try:
            stack = fx.prescribe(report)
        except cap.NoPatternError as exc:
            out["stack_refused"] = str(exc)
        else:
            out["stack"] = {
                "pattern": stack.pattern, "limiter": stack.limiter, "outro": stack.outro,
                "items": [{"exercise": i.exercise, "dose": i.dose, "note": i.note,
                           "detail": _exercise_detail(i.exercise, report.cluster)}
                          for i in stack.live_items],
                "held_back": [{"exercise": i.exercise,
                               "detail": _exercise_detail(i.exercise, report.cluster)}
                              for i in stack.items if i.deferred]}
    if report.assessed_on:
        try:
            status, reason = fx.retest_readiness(
                report.assessed_on, today,
                fx.leg_loading_days(repo.get_recent_sessions(days=60, today=today)),
                cluster_key=report.cluster)
            out["retest"] = {"status": status, "reason": reason}
        except Exception:
            out["retest"] = None
    return out


def capture_out(repo, today: date, draft: btry.Assessment) -> dict:
    """The capture screen for a draft: today's order with each test's
    protocol, the tests done, the readings in so far, the battery's early
    answer (a pattern: stop here, a reading below a failure cannot be
    interpreted), the skip notes and the progress."""
    try:
        earlier = tuple(fx.of_cluster(repo.get_flexibility_assessments(), draft.cluster))
    except Exception:
        earlier = ()
    order = capture_order(draft)
    battery = _battery(draft.cluster)
    live = live_result(draft)
    done, total = fx.capture_progress(draft, draft.cluster)
    return {
        "cluster": draft.cluster, "taken_on": draft.taken_on, "cold": draft.cold,
        "order": [test_out(battery.TESTS[k], earlier, draft) for k in order],
        "done": [k for k in order if any(r.test_key == k and r.usable for r in draft.readings)],
        "readings": [reading_out(r, draft.cluster) for r in draft.readings],
        "early_pattern": live.pattern,
        "early_pattern_label": battery.PATTERNS.get(live.pattern, "") if live.pattern else "",
        "early_reason": live.slots[-1].reason if live.pattern and live.slots else "",
        "skip_notes": skip_notes(draft),
        "progress": {"done": done, "total": total},
    }


def chosen_goal(cluster: str | None) -> str:
    """The goal a request names (fx.goal_key: the first goal when none is
    named). Raises CaptureRefused("unknown_goal") for a key that is not one of
    the goals, so a screen never shows a goal the athlete did not choose."""
    key = fx.goal_key(cluster)
    if key is None:
        raise CaptureRefused("unknown_goal", [str(cluster)])
    return key


def training_goal(repo) -> str:
    """The goal the evening session trains (flexibility.training_goal): his
    pick, or the first goal with no pick. A pick that cannot be read reads as
    the first goal, the one the evening session then trains."""
    try:
        return fx.training_goal(repo.get_config_value(fx.TRAINING_GOAL_KEY))
    except Exception:
        return fx.GOAL_CLUSTERS[0]


def set_training_goal(repo, today: date, cluster: str | None) -> dict:
    """"Train this goal" (2026-12-02): store the goal the evening session trains
    from now on, and answer that goal's screen. The same pick sent again stores
    the same row. Raises CaptureRefused("unknown_goal") for a goal not offered."""
    if not cluster:
        raise CaptureRefused("unknown_goal", [""])
    key = chosen_goal(cluster)
    repo.set_config(fx.TRAINING_GOAL_KEY, key)
    return screen(repo, today, key)


def screen(repo, today: date, cluster: str | None = None) -> dict:
    """Insights › Flexibility for one goal (the first unless `cluster` names
    another, 2026-12-02): "empty" (no assessment of that goal yet) or
    "populated" with its report; the goals to choose between, the one shown and
    the one the evening session trains;
    a draft in progress rides along as `capture` whatever its goal, and the
    guide (the draft's goal while one is open) and the leg-day warning are
    always there."""
    key = chosen_goal(cluster)
    try:
        draft = repo.get_flexibility_draft()
    except Exception:
        draft = None
    shown = {"goal": key, "goals": fx.goals(), "training_goal": training_goal(repo),
             "guide": guide(draft.cluster if draft is not None else key)}
    try:
        data = read_data(repo, today, key)
    except Exception as exc:
        # "Could not read the flexibility record", never an empty one (I26).
        return {"state": "unreadable", "load_error": f"{type(exc).__name__}: {exc}",
                "count": 0, "report": None, "capture": None,
                "legs_loaded_yesterday": False, **shown}
    return {
        "state": "populated" if data["count"] else "empty",
        "load_error": None,
        "count": data["count"],
        "report": report_out(repo, data["report"], today) if data["count"] else None,
        "capture": capture_out(repo, today, draft) if draft is not None else None,
        "legs_loaded_yesterday": legs_loaded_yesterday(repo, today),
        **shown,
    }


def start_capture(repo, today: date, cold: bool, cluster: str | None = None) -> dict:
    """Begin an assessment of the caller's day (cold or warm) for the chosen
    goal (the first unless `cluster` names another) and store it as the draft;
    the store keeps it, so a restart loses nothing (F13). An assessment already
    in progress is answered, never replaced, whatever its goal."""
    key = chosen_goal(cluster)
    draft = repo.get_flexibility_draft()
    if draft is None:
        draft = begin(today, cold, cluster=key)
        repo.save_flexibility_draft(draft)
    return capture_out(repo, today, draft)


def record_step(repo, today: date, test_key: str, entered: dict, *, load: float | None = None,
                setup_value: float | None = None, void: bool = False) -> dict:
    """One step's readings into the draft (apply_entries), stored, and the
    capture screen as it now stands, with the battery's early answer."""
    draft = repo.get_flexibility_draft()
    if draft is None:
        raise CaptureRefused("no_capture")
    if test_key not in capture_order(draft):
        raise CaptureRefused("unknown_test", [test_key])
    test = _battery(draft.cluster).TESTS[test_key]
    sides = {"left", "right"} if test.bilateral else {""}
    if set(entered) - sides:
        raise CaptureRefused("unknown_side", sorted(set(entered) - sides))
    updated = apply_entries(draft, test_key, entered, load=load, setup_value=setup_value,
                            void=void)
    repo.save_flexibility_draft(updated)
    return capture_out(repo, today, updated)


def cancel_capture(repo) -> None:
    """Drop the assessment in progress."""
    repo.clear_flexibility_draft()


def finish_capture(repo, today: date) -> dict:
    """Store the draft as an assessment and answer the screen of its goal, so
    the result shown is the one just measured."""
    draft = repo.get_flexibility_draft()
    if draft is None:
        raise CaptureRefused("no_capture")
    finish(repo, draft)
    return screen(repo, today, draft.cluster)


def add_missing(repo, today: date, entries: list[dict], cluster: str | None = None) -> dict:
    """The readings the battery is waiting on, merged into the chosen goal's
    latest assessment (fill_missing) and stored, so the battery re-runs over
    them by the path a live reading takes."""
    key = chosen_goal(cluster)
    own = fx.latest(repo.get_flexibility_assessments(), key)
    if own is None:
        raise CaptureRefused("no_assessment")
    battery = _battery(own.cluster)
    entered = {}
    for e in entries:
        if e.get("test_key") not in battery.TESTS:
            raise CaptureRefused("unknown_test", [str(e.get("test_key"))])
        entered[battery.MissingInput(e["test_key"], e.get("side") or "",
                                     bool(e.get("setup")))] = e.get("value")
    updated = fill_missing(own, entered)
    if updated is own:
        raise CaptureRefused("nothing_entered")
    repo.save_flexibility_assessment(updated)
    return screen(repo, today, key)
