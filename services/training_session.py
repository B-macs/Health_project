"""Today's training session for the phone's API (rebuild Phase 2, milestone
5): the session as it runs today, its completion figures, its save, the
Garmin checks and the heart-rate match; and the "+" menu's accessory
session, yoga flows and outdoor activities.

THE PHONE KEEPS THE SESSION, THE ENGINE KEEPS THE RULES. A session lives on
the phone until it is saved (offline at the gym is the normal case), so the
plan is sent whole when the session starts: every exercise as dosed today,
each with its seeded numbers (services/prescription.py) and its captions,
and the guided flow walked in advance (guided_flow.walk), so the phone steps
through a list and holds no step rule of its own. The save is one complete
session with caller-minted ids (services/session_save.py), so the same save
sent three times stores one session (rebuild rule 4).

Garmin reads here are the athlete's own, made on a tap (the watch check
before a save, a walk's minutes, the activity list of a day): each runs
under the engine's sync-runner lock (Key Rule 16), so it never overlaps the
engine's own sync.
"""

from __future__ import annotations

import threading
from datetime import date, datetime, time, timedelta

from services import accessory as acc
from services import daily_session as dly
from services import egym_session as egs
from services import equipment, replacements
from services import flexibility_screen as fxs
from services import guided_flow, prescription, session_order, session_save, strain_regions
from services import mobility_session as mob
from services import sessions as sess
from services import supplementary_save
from services import training_screen as ts
from services import yoga as yg


class SessionRefused(ValueError):
    """A session request that cannot be answered: `code` names why."""

    def __init__(self, code: str, details: list[str] | None = None):
        super().__init__(code if not details else f"{code}: {'; '.join(details)}")
        self.code = code
        self.details = list(details or [])


#: One supplementary save at a time in this process (the Training page's
#: _SUPPLEMENTARY_SAVE_LOCK): with the live read-back in supplementary_save,
#: a second request continues the first one's session instead of starting
#: another.
SUPPLEMENTARY_SAVE_LOCK = threading.Lock()

#: The kinds of session the save takes: the plan day, the accessory session
#: (the "+" button), the daily tendon session (the Training tab's second
#: tile, WP-40), the EGYM session (the "+" button, 2026-11-08) and the evening
#: mobility session (the second tile on its evenings, 2026-11-11), the last
#: four stored under their own Type so they never mark a plan day done
#: (Repository.SUPPLEMENTARY_SESSION_TYPES).
PLAN, ACCESSORY, DAILY, EGYM, MOBILITY = "plan", "accessory", "daily", "egym", "mobility"

#: The Type each kind's rows are stored under; a plan exercise keeps its own
#: movement type (None).
_STORED_TYPE = {PLAN: None, ACCESSORY: acc.ACCESSORY_TYPE, DAILY: dly.DAILY_TYPE,
                EGYM: egs.EGYM_TYPE, MOBILITY: mob.MOBILITY_TYPE}


def _try(read, default):
    try:
        return read()
    except Exception:
        return default


# ─── The session as it runs today ────────────────────────────────────────────

def _warning_strains(repo, today: date) -> tuple[dict | None, dict | None]:
    """(today's, yesterday's) per-region strain for the warning gate
    (strain_regions.warning_strains); (None, None), the gate's fail-open
    signal, when the read fails."""
    try:
        rows = repo.get_daily_region_au(days=31, today=today)["rows"]
        stage = int(repo.get_current_stage())
    except Exception:
        return None, None
    return strain_regions.warning_strains(rows, stage, today)


def timer_kind(ex: dict) -> str | None:
    """Which timer an exercise runs: "stopwatch" for a timed test or a timed
    lift such as the farmer walk (it counts up and asks for the seconds,
    sessions.counts_up), "hold" for a held exercise, "duration" for
    an activity, None for reps and for a test of the flexibility retest (its
    reading is typed, WP-33)."""
    if ex.get("battery_test"):
        return None
    if sess.counts_up(ex):
        return "stopwatch"
    if ex.get("type") in sess.HOLD_TIMER_TYPES:
        return "hold"
    if ex.get("type") == "duration":
        return "duration"
    return None


#: The exercise fields the phone reads to draw and step an exercise. The
#: reasoning fields are never sent (Key Rule 20).
EXERCISE_FIELDS = ("name", "type", "laterality", "sets", "reps", "reps_in_set", "hold_seconds",
                   "duration_minutes", "rest_seconds", "tempo", "rep_min", "rep_max",
                   "equipment_type", "increment_size", "increment_unit", "weight_kg",
                   "band_tier", "lead_in_seconds", "fine_step", "effort")


def exercise_out(ex: dict, index: int, seed, lift_index: int | None, strains: tuple,
                 garmin_ok: bool, move: dict | None = None,
                 reading: dict | None = None) -> dict:
    """One exercise as the guided flow shows it today: its fields, the
    prescription with the seeded numbers in it (sessions.displayed_
    prescription), the how-to, the safety warning only when its own body
    area is over the strain threshold (Key Rule 20), its timer, the lift a
    ramp set prepares, the stepper's starting values, the previous session
    and the difference, where today's numbers came from, a contradiction the
    resolution reported, whether a walk or run pulls its minutes from the
    watch, and its move group (session_order.move_groups, WP-27)."""
    entry = seed.entry if seed is not None else None
    previous = seed.previous if seed is not None else None
    warning = ""
    if ex.get("warning") and strain_regions.warning_is_due(ex["name"], *strains)["due"]:
        warning = ex["warning"]
    pulls = bool(garmin_ok and ex.get("type") == "duration" and sess.is_run_or_walk(ex))
    minutes = ex.get("duration_minutes") or 0
    return {
        "index": index,
        **{k: ex.get(k) for k in EXERCISE_FIELDS},
        "icon": sess.type_icon(ex),
        "warmup": bool(ex.get("warmup")),
        "timed_test": sess.is_timed_test(ex),
        # A timed lift's aim in seconds (WP-47): the seconds rule's, not the plan's.
        **({"hold_seconds": entry["hold_seconds"]}
           if entry and entry.get("hold_seconds") is not None else {}),
        "timer": timer_kind(ex),
        "prescription": sess.prescription_label(sess.displayed_prescription(ex, entry)),
        "mechanics": ex.get("mechanics") or "",
        "warning": warning,
        "ramp_for": lift_index,
        "reps_editable": sess.reps_are_editable(ex),
        "entry": entry,
        "previous": previous,
        "previous_caption": sess.previous_caption(previous) if previous is not None else "",
        "delta": sess.prescription_delta(entry, previous) if previous is not None else "",
        "delta_direction": sess.delta_direction(entry, previous) if previous is not None else "",
        "entry_caption": sess.actual_caption(entry) if entry else "",
        "contradiction": seed.contradiction if seed is not None else None,
        "garmin_pull": pulls,
        "garmin_window": ([max(0, minutes - sess.GARMIN_ACTIVITY_BUFFER_MINUTES),
                           minutes + sess.GARMIN_ACTIVITY_BUFFER_MINUTES] if pulls else None),
        # The save screen's review shows this when the watch verified no time
        # (sessions.review_figures' estimate, fault F20).
        "estimated_minutes": max(1, round(sess.exercise_duration_seconds(ex) / 60)),
        # Which exercises move together when a machine is busy, and which never
        # move (WP-27): the phone moves whole groups of the walked steps.
        "move": move,
        # A test of the flexibility retest: what its reading asks for (WP-33).
        "reading": reading,
        # The EGYM session: the phone asks for the tonnage the machine shows,
        # never reps or weight (egym_circuit.py).
        "tonnage_entry": bool(ex.get("tonnage_entry")),
    }


def _egym_entries(repo, today: date, exercises: list[dict]) -> list[dict]:
    """The EGYM machines as the phone shows them, in the "+" menu's session and
    in session D of the block: no reps stepper, and the last session's tonnage
    set by set. Every other exercise is returned as it is."""
    if not any(ex.get("tonnage_entry") for ex in exercises):
        return exercises
    last = egs.last_tonnage(_try(repo.get_all_training_exercises_raw, []), today)
    minutes = max(1, round(egs.ec.SETS * egs.ec.SET_SECONDS / 60))
    return [{**ex, "reps_editable": False,
             "previous_caption": egs.tonnage_caption(last.get(ex["name"])),
             "estimated_minutes": minutes} if ex.get("tonnage_entry") else ex
            for ex in exercises]


def egym_day(exercises: list[dict]) -> bool:
    """Every entry is an EGYM machine: the "+" menu's session, or session D of
    the block from week 4 (goal_block.EGYM_D_FROM_WEEK)."""
    return bool(exercises) and all(ex.get("tonnage_entry") for ex in exercises)


def _seeder(repo, today: date, plan_ex: list[dict], dosed: list[dict], policy: dict,
            modifier: dict):
    """seed_for(i): exercise i's seeded numbers, each seeded once, a ramp set
    after the lift it prepares (its weight follows the lift's)."""
    seeds: dict[int, object] = {}

    def seed_for(i: int):
        if i not in seeds:
            lift = sess.ramp_lift_index(plan_ex, i)
            lift_entry = None
            if lift is not None:
                lift_seed = seed_for(lift)
                lift_entry = lift_seed.entry if lift_seed is not None else None
            seeds[i] = prescription.seed_exercise(
                repo, dosed[i], streak_label=modifier.get("streak_label", "unknown"),
                policy=policy, today=today, lift_entry=lift_entry)
        return seeds[i]

    return seed_for


def _alternatives(repo, today: date, plan_ex: list[dict], dosed: list[dict], moves: list,
                  first: str, strains: tuple, garmin_ok: bool, policy: dict, modifier: dict,
                  day_type: str | None, settings: equipment.Settings,
                  stored_replacements: dict) -> list[dict]:
    """Each lift's swaps when its equipment is in use: the block's own (WP-28,
    session_order.alternatives_for) and every replacement made in a session
    (WP-46, services/replacements.py), each with its entries dosed and seeded as
    they would run today, from their own history, with their own walk,
    numbered from 0, and the replaced group's move. The phone puts one in the
    group's place only when the athlete swaps."""
    out, done = [], set()
    for i, ex in enumerate(dosed):
        name = ex.get("name") or ""
        move = moves[i]
        if move is None or move["group"] in done:
            continue
        groups = []
        code = session_order.alternatives_for(name)
        if code:
            groups.append([equipment.apply(a, settings) for a in code])
        ramp = plan_ex[i - 1] if i > 0 and sess.ramp_lift_index(plan_ex, i - 1) == i else None
        for entry in stored_replacements.get(name, []):
            groups.append(replacements.exercises_for(plan_ex[i], entry, settings, ramp))
        if not groups:
            continue
        done.add(move["group"])
        for alt in groups:
            alt_dosed = sess.dosed_day(alt, policy["volume_factor"], day_type)
            seed_for = _seeder(repo, today, alt, alt_dosed, policy, modifier)
            out.append({
                "for_group": move["group"],
                "name": alt[-1]["name"],
                "exercises": [exercise_out(a, j, seed_for(j), sess.ramp_lift_index(alt, j), strains,
                                           garmin_ok, move) for j, a in enumerate(alt_dosed)],
                "steps": guided_flow.walk(alt_dosed, first),
            })
    return out


def _readings(repo, today: date, dosed: list[dict]) -> dict[int, dict]:
    """What each test of the flexibility retest asks for, by exercise index
    (WP-33); the setup numbers offered back come from the stored assessments,
    and a failed read offers none."""
    keys = {i: ex["battery_test"] for i, ex in enumerate(dosed) if ex.get("battery_test")}
    if not keys:
        return {}
    earlier = _try(repo.get_flexibility_assessments, ())
    return {i: fxs.session_reading(key, earlier, today) for i, key in keys.items()}


def compose(repo, today: date, *, kind: str, day_num: int | None, content: dict,
            decided: dict) -> dict:
    """A session as it runs today, from a plan day's content (or the
    accessory session's, accessory.build_day): every exercise dosed by the
    one load decision (sessions.dosed_day), each seeded in order, a ramp set
    after the lift it prepares; the walk; the modelled minutes and the
    clock's floor; the first side; the banner and the adaptation; and each
    lift's swap (WP-28)."""
    policy, modifier = decided["policy"], decided["modifier"]
    # The equipment list's steps (WP-46): with nothing stored, the block's own.
    settings = equipment.from_stored(_try(repo.get_equipment_steps, None))
    stored_replacements = _try(repo.get_replacements, {}) if kind == PLAN else {}
    replacements.register(stored_replacements)
    plan_ex = [equipment.apply(ex, settings) for ex in content["exercises"]]
    # The daily tendon session runs its full dose on every day: readiness lowers
    # only the gym's main work (Key Rule 23 (6)), and Baar's dose is the hold time.
    # The EGYM session has nothing to lower: EGYM sets the weight and the reps.
    factor = 1.0 if kind in (DAILY, EGYM) else policy["volume_factor"]
    dosed = sess.dosed_day(plan_ex, factor, content.get("day_type"))
    first = sess.first_side(today)
    strains = _warning_strains(repo, today)
    garmin_ok = bool(_try(repo.garmin_configured, False))
    # An EGYM machine records a tonnage only: nothing of it is seeded (prescription.py).
    seeder = _seeder(repo, today, plan_ex, dosed, policy, modifier)

    def seed_for(i: int):
        return None if dosed[i].get("tonnage_entry") else seeder(i)

    # The accessory session moves nothing: its items are not the block's cards.
    # The EGYM machines move freely, in the "+" menu's session and in session D
    # of the block (egym_session.move_groups).
    egym = egym_day(dosed)
    moves = (egs.move_groups(dosed) if egym
             else session_order.move_groups(dosed) if kind == PLAN else [None] * len(dosed))
    readings = _readings(repo, today, dosed)
    exercises = [exercise_out(ex, i, seed_for(i), sess.ramp_lift_index(plan_ex, i), strains,
                              garmin_ok, moves[i], readings.get(i))
                 for i, ex in enumerate(dosed)]
    exercises = _egym_entries(repo, today, exercises)
    # The daily session has its own time model: it never leaves one room, so
    # the gym's measured changeovers do not apply (daily_session.modelled_seconds).
    # The EGYM session too: EGYM's own set length (egym_session.modelled_seconds).
    model_minutes = (dly.modelled_minutes(dosed) if kind == DAILY
                     else egs.modelled_minutes(dosed) if egym
                     else sess.estimate_duration(dosed))
    alternatives = (_alternatives(repo, today, plan_ex, dosed, moves, first, strains, garmin_ok,
                                  policy, modifier, content.get("day_type"), settings,
                                  stored_replacements) if kind == PLAN else [])
    return {
        "kind": kind,
        "date": today,
        "day_num": day_num,
        "objective": content.get("objective") or "",
        "phase": content.get("phase") or "",
        "rpe_target": content.get("session_rpe_target"),
        "first_side": first,
        "banner": ts.verdict_banner(decided["verdict"], decided["directive"]),
        "adaptation": ts.adaptation(policy),
        "exercises": exercises,
        "steps": guided_flow.walk(dosed, first),
        "model_minutes": model_minutes,
        "min_minutes": sess.MIN_SESSION_MINUTES if kind == PLAN else sess.MIN_ACCESSORY_MINUTES,
        # The save asks which length to keep when the clock runs past this (T93;
        # sessions.duration_needs_a_check), sent with the plan so the phone can ask
        # it offline without holding the rule. Every kind asks, against its own
        # time model (the owner, 2026-11-09): the daily session of 2026-11-03 was
        # left open and saved at 850 minutes, 4,250 AU, because only the plan
        # session asked.
        "ask_length_above_minutes": sess.DURATION_CHECK_RATIO * model_minutes,
        "rest_taken_max_seconds": guided_flow.REST_TAKEN_MAX_SECONDS,
        "garmin_configured": garmin_ok,
        "band_tiers": [{"tier": t, "label": sess.BAND_TIER_LABELS.get(t, "")}
                       for t in sess.BAND_TIERS],
        "reasons": list(content.get("accessory_reasons") or ()),
        "alternatives": alternatives,
    }


def session_plan(repo, today: date) -> dict:
    """Today's plan session, or SessionRefused: no readable phases, no block
    today, a rest day, before the block's first day or after its last, or
    today's plan session already logged (the "already logged" lock, T80: a
    logged plan day can never start again)."""
    r = ts.read(repo, today)
    if r.phases_error:
        raise SessionRefused("phases_unreadable", [r.phases_error])
    if r.active is None:
        raise SessionRefused("no_active_block")
    if sess.today_is_rest(r.active, today):
        raise SessionRefused("rest_day")
    screen = sess.today_screen(r.day_num, len(r.plan), False, False)
    if screen != "overview":
        raise SessionRefused(screen)
    if sess.logged_today(repo, today):
        raise SessionRefused("already_logged")
    decided = ts.todays_decision(repo, r.phases, today)
    out = compose(repo, today, kind=PLAN, day_num=r.day_num, content=r.plan[r.day_num],
                  decided=decided)
    out["plan_days"] = len(r.plan)
    following = r.plan.get(r.day_num + 1)
    out["next_day"] = (None if not following else {
        "day_num": r.day_num + 1, "objective": following["objective"],
        "exercises": [ts.exercise_line(ex) for ex in following.get("exercises", [])]})
    return out


# ─── The equipment list and the replacements (WP-46) ────────────────────────

def equipment_settings(repo) -> dict:
    """Settings › Weight steps: the items and each lift's item and step.
    An unreadable stored list reads as the defaults, and says so."""
    try:
        stored, error = repo.get_equipment_steps(), None
    except Exception as exc:
        stored, error = None, f"{type(exc).__name__}: {exc}"
    return {**equipment.answer(equipment.from_stored(stored), equipment.block_lifts()), "load_error": error}


def save_equipment_settings(repo, body: dict, today: date) -> dict:
    """Store the list the phone sent (the whole list: the same list sent twice
    stores one) and answer with it. SessionRefused("invalid_equipment") with
    the reason when it is refused."""
    try:
        stored = equipment.validated(body, {ex["name"] for ex in equipment.block_lifts()})
    except equipment.InvalidSettings as exc:
        raise SessionRefused("invalid_equipment", [str(exc)]) from None
    repo.save_equipment_steps(stored, today)
    return {**equipment.answer(equipment.from_stored(stored), equipment.block_lifts()), "load_error": None}


def add_replacement(repo, today: date, lift: str, name: str, item_id: str) -> dict:
    """Store a replacement made in a session (services/replacements.py) and
    answer with it and with its swap as today's session offers it (None when
    today has no plan session to run it in). SessionRefused("invalid_replacement")
    with the reason when it is refused."""
    settings = equipment.from_stored(_try(repo.get_equipment_steps, None))
    stored = repo.get_replacements(live=True)
    try:
        new_stored, entry = replacements.validated(
            stored, lift, name, item_id, lift_names={ex["name"] for ex in equipment.block_lifts()},
            known_names=set(sess.exercise_traits()) | {ex["name"] for ex in equipment.block_lifts()},
            settings=settings, today=today)
    except replacements.ReplacementRefused as exc:
        raise SessionRefused("invalid_replacement", [str(exc)]) from None
    if new_stored is not stored:
        repo.save_replacements(new_stored, today)
    replacements.register(new_stored)
    try:
        plan = session_plan(repo, today)
    except SessionRefused:
        plan = {"alternatives": []}
    alt = next((a for a in plan["alternatives"] if a["name"] == entry["name"]), None)
    return {"replacement": entry, "alternative": alt}


def accessory_plan(repo, today: date) -> dict:
    """The accessory session for today (the "+" button), chosen from today's
    projected and yesterday's measured regional strain
    (accessory.read_choice), as a session the same guided flow runs."""
    r = ts.read(repo, today)
    decided = ts.todays_decision(repo, r.phases, today)
    choice = acc.read_choice(repo, r.active, r.day_num, decided["directive"], today)
    day = acc.build_day(choice)
    out = compose(repo, today, kind=ACCESSORY, day_num=None, content=day, decided=decided)
    out["next_day"] = None
    out["note"] = day.get("accessory_note") or ""
    return out


def daily_plan(repo, today: date, day: date | None = None) -> dict:
    """The Training tab's second tile for `day` (today when None). On the
    evening of the second of two training days with no strength the next day it
    is the evening mobility session (mobility_session.is_due, the athlete's rule
    of 2026-11-11 and 2026-11-18: "The mobility training will replace the tendon
    training on those days"); on every other day the daily tendon session
    (WP-40), with its 8-hour line on today only. Either one says whether it is
    done that day, and either is offered whatever was done: when to do it is the
    athlete's decision, never a lock. Unreadable phases give the tendon
    session, which runs on any day.

    ANOTHER DAY (2026-11-18: "When I select each day today every one of them is
    mobility ? Tomorrow should be tendon?"): the week page's tile follows the
    day picked in the strip. A day ahead is read as the plan stands today, a day
    before today as the log has it (mobility_session.is_due's `asked_on`).

    SWAPS (2026-11-19): the athlete's swaps between two days apply over the
    rule's answer (mobility_session.apply_swaps); `swap_targets` lists the days
    the day's session can swap with (swap_evening)."""
    d = day or today
    r = ts.read(repo, today)
    decided = ts.todays_decision(repo, r.phases, today)
    week = _tile_week(repo, r, today, d)
    day_sessions = week["sessions"][d]
    targets = _swap_targets(week, today, d)
    if week["kinds"][d] == MOBILITY:
        # The stack of the flexibility goal he trains (his pick, 2026-12-02;
        # the front split until he picks another) for that goal's newest test;
        # before its first test, the stack for the expected result.
        goal, pattern = mob.training_pattern(repo, today)
        out = compose(repo, d, kind=MOBILITY, day_num=None, content=mob.build_day(pattern, goal),
                      decided=decided)
        out["next_day"] = None
        out["note"] = mob.note(pattern, goal)
        out["reminder"] = None
        out["done_today"] = mob.done_today(day_sessions)
        out["swap_targets"] = targets
        return out
    out = compose(repo, d, kind=DAILY, day_num=None, content=dly.build_day(), decided=decided)
    out["next_day"] = None
    out["note"] = dly.dt.NOTE
    out["reminder"] = (dly.reminder(day_sessions, _plan_still_to_do(repo, r, today))
                       if d == today else None)
    out["done_today"] = dly.done_today(day_sessions)
    out["swap_targets"] = targets
    return out


def _tile_week(repo, r, today: date, d: date) -> dict:
    """The second tile's session on each day of `d`'s week, as asked on
    `today`: {"kinds": {day: daily | mobility}, "mobility_done", "daily_done",
    "sessions"}. The rule decides each day (mobility_session.is_due), the
    athlete's swaps move it (apply_swaps), and an evening session logged on a
    day keeps that day an evening, whatever a move or a swap did later."""
    monday = d - timedelta(days=d.weekday())
    days = [monday + timedelta(days=i) for i in range(7)]
    sessions = {x: dly.read_day_sessions(repo, x) if x <= today else [] for x in days}
    mobility_done = {x for x in days if mob.done_today(sessions[x])}
    daily_done = {x for x in days if dly.done_today(sessions[x])}
    # The days trained: the evening is on the second of two training days in a
    # row (2026-11-18), and a day before today counts only when it was trained.
    # A log that cannot be read gives the tendon session, which runs any day.
    try:
        trained_on = {date.fromisoformat(x) for x in repo.get_logged_session_dates(
            min(monday, today) - timedelta(days=1), today, include_supplementary=False)}
    except Exception:
        trained_on = None
    base = {}
    for x in days:
        # An evening done earlier that week is not owed again (2026-11-11).
        due = (not r.phases_error and trained_on is not None and mob.is_due(
            r.phases, x, [y for y in mobility_done if y < x], trained_on, asked_on=today))
        base[x] = MOBILITY if (x in mobility_done or due) else DAILY
    try:
        swaps = mob.read_swaps(repo)
    except Exception:
        swaps = []
    kinds = mob.apply_swaps(base, swaps)
    kinds = {x: (MOBILITY if x in mobility_done else k) for x, k in kinds.items()}
    return {"kinds": kinds, "mobility_done": mobility_done, "daily_done": daily_done,
            "sessions": sessions}


def _swap_targets(week: dict, today: date, d: date) -> list[dict]:
    """The days `d`'s session can swap with: the other days of its week from
    today on that hold the other session, neither day's session done."""
    done = week["mobility_done"] | week["daily_done"]
    if d < today or d in done:
        return []
    kinds = week["kinds"]
    return [{"date": x, "kind": kinds[x]} for x in sorted(kinds)
            if x >= today and x != d and x not in done and kinds[x] != kinds[d]]


#: One swap at a time: each reads the stored swaps and writes them back.
_EVENING_SWAP_LOCK = threading.Lock()


def swap_evening(repo, today: date, day: date, to: date) -> dict:
    """Swap two days' second-tile sessions (the athlete, 2026-11-19: "If for
    what ever reason I dont want to do Evening mobility today or if I dont want
    to do daily tendon, I should be able to swap with another day"): `day`
    gets what `to` holds and `to` gets what `day` holds. Both days in the same
    week (the week owes its evenings, mobility_session.is_due), neither before
    today, holding different sessions, neither one done. Refused with
    training_screen.ActionRefused otherwise; stored with mobility_session.
    store_swap."""
    if day == to:
        raise ts.ActionRefused("evening_swap_same_day")
    if min(day, to) < today:
        raise ts.ActionRefused("evening_swap_past")
    if day - timedelta(days=day.weekday()) != to - timedelta(days=to.weekday()):
        raise ts.ActionRefused("evening_swap_week")
    with _EVENING_SWAP_LOCK:
        r = ts.read(repo, today)
        if r.phases_error:
            raise ts.ActionRefused("phases_unreadable")
        week = _tile_week(repo, r, today, day)
        done = week["mobility_done"] | week["daily_done"]
        if day in done or to in done:
            raise ts.ActionRefused("evening_swap_done")
        if week["kinds"][day] == week["kinds"][to]:
            raise ts.ActionRefused("evening_swap_same_session")
        mob.store_swap(repo, day, to, today)
    return {"stored": True}


def egym_plan(repo, today: date) -> dict:
    """The EGYM session (the "+" button, 2026-11-08): his gym's fourteen EGYM
    machines, two sets one after the other on each, the tonnage of each set
    typed from the machine. It is offered on every day: it is extra to the plan
    day and never marks it done."""
    r = ts.read(repo, today)
    decided = ts.todays_decision(repo, r.phases, today)
    out = compose(repo, today, kind=EGYM, day_num=None, content=egs.build_day(), decided=decided)
    out["next_day"] = None
    out["note"] = egs.ec.NOTE
    return out


def _plan_still_to_do(repo, r, today: date) -> bool:
    """Today has a plan session that is not logged yet: session_plan would
    offer it (a block today, not a rest day, the day's overview), and it is
    not logged."""
    try:
        if r.phases_error or r.active is None or sess.today_is_rest(r.active, today):
            return False
        if sess.today_screen(r.day_num, len(r.plan), False, False) != "overview":
            return False
        return not sess.logged_today(repo, today)
    except Exception:
        return False


# ─── Completion ──────────────────────────────────────────────────────────────

def completion(model_minutes: int, start_ts: float, end_ts: float, rpe: int,
               kind: str = PLAN) -> dict:
    """The save screen's figures (the completion rules, fault F16): the
    clock's minutes (at least the floor), whether the clock ran so far past
    the plan that the athlete chooses the length to save
    (sessions.duration_needs_a_check), and the session load for each
    choice. The clock readings are the phone's own."""
    floor = sess.MIN_SESSION_MINUTES if kind == PLAN else sess.MIN_ACCESSORY_MINUTES
    clock = (max(floor, int((end_ts - start_ts) / 60)) if start_ts and start_ts > 0
             else int(model_minutes))
    ask = kind == PLAN and sess.duration_needs_a_check(clock, model_minutes)
    choices = ([{"minutes": int(model_minutes), "source": "plan"},
                {"minutes": clock, "source": "clock"}] if ask
               else [{"minutes": clock, "source": "clock"}])
    return {"clock_minutes": clock, "model_minutes": int(model_minutes), "ask_length": ask,
            "choices": [{**c, "au": sess.session_au(rpe, c["minutes"]),
                         "au_by_rpe": au_by_rpe(c["minutes"])} for c in choices]}


def au_by_rpe(minutes: int | float) -> list[float]:
    """The session load at every rating from 1 to 10, so a rating slider
    shows its load without a request and without the rule."""
    return [sess.session_au(rpe, minutes) for rpe in range(1, 11)]


# ─── The save ────────────────────────────────────────────────────────────────

def _set_log(exercises: list[dict], flow_ex: list[dict]) -> dict[int, list[dict]]:
    """Each exercise's recorded sets: built here from the phone's raw facts
    (session_save.records_from_raw) when it sent them, else as sent. The phone
    walks every exercise of the session and records each set it completes, so
    an exercise with neither was skipped: it gets an empty list, and the save
    stores it with no set done (WP-22) rather than its prescription."""
    out: dict[int, list[dict]] = {}
    for i, e in enumerate(exercises):
        if e.get("raw_sets"):
            out[i] = session_save.records_from_raw(flow_ex[i], list(e["raw_sets"]))
        elif e.get("sets"):
            out[i] = list(e["sets"])
        else:
            out[i] = []
    return out


def sets_by_name(body: dict) -> dict[str, list[dict]]:
    """A saved session's recorded sets keyed by exercise NAME, built exactly as
    the save builds them (_set_log), for the heart-rate match: the phone sends
    the session it saved, and the match reads the same set records the store
    holds. Keyed by name, never by index, for the Training page's reason
    (_sets_by_movement): the name means the same thing on both sides. An
    exercise with no recorded set is left out."""
    exercises = body.get("exercises") or []
    flow_ex = [dict(e.get("exercise") or {}) for e in exercises]
    out: dict[str, list[dict]] = {}
    for i, rows in _set_log(exercises, flow_ex).items():
        name = flow_ex[i].get("name")
        if name and rows:
            out.setdefault(name, []).extend(rows)
    return out


def build_save(body: dict) -> session_save.SessionSave:
    """One SessionSave from the phone's complete session. The phone minted
    every id once, before the first send. Each exercise carries the
    fields the session plan gave it, its stepper's final values (`actual`),
    its recorded sets, its note and its Garmin minutes. A plan exercise is
    stored under its own movement type; the accessory session's and the daily
    session's under their Type (_STORED_TYPE)."""
    kind = body.get("kind", PLAN)
    if kind not in _STORED_TYPE:
        raise SessionRefused("unknown_kind", [str(kind)])
    exercises = body.get("exercises") or []
    pending = {"session_id": body["session_id"], "session_date": str(body["date"]),
               "duration_minutes": int(body["duration_minutes"]),
               "session_rpe": int(body["session_rpe"]),
               "exercise_ids": [e["exercise_id"] for e in exercises]}
    flow_ex = [{k: v for k, v in (e.get("exercise") or {}).items()} for e in exercises]
    for ex in flow_ex:
        if not ex.get("name") or not ex.get("type"):
            raise SessionRefused("exercise_incomplete", ["every exercise needs a name and a type"])
    return session_save.build_session(
        pending, flow_ex,
        actuals={i: e.get("actual") for i, e in enumerate(exercises) if e.get("actual")},
        set_log=_set_log(exercises, flow_ex),
        notes_by_idx={i: e.get("note") or "" for i, e in enumerate(exercises)},
        garmin_minutes={i: e["garmin_minutes"] for i, e in enumerate(exercises)
                        if e.get("garmin_minutes")},
        garmin_detail={i: e["garmin_detail"] for i, e in enumerate(exercises)
                       if e.get("garmin_detail")},
        session_notes=sess.join_notes(body.get("plan_note") or "", body.get("notes") or ""),
        movement_type_override=_STORED_TYPE[kind])


def save(repo, body: dict, today: date) -> dict:
    """Store a complete session: idempotent on the caller's ids (the same
    body sent again rewrites the same rows), refused for a day after the
    caller's day. A write that fails partway raises
    session_save.SessionSaveError with how many exercises are stored; the
    same body sent again completes it."""
    day = date.fromisoformat(str(body["date"]))
    if day > today:
        raise SessionRefused("future_day")
    session = build_save(body)
    # The retest's readings (WP-33), checked before anything is written.
    retest = [e["reading"] for e in body.get("exercises") or [] if e.get("reading")]
    try:
        fxs.readings_from_session(retest, day)
    except fxs.CaptureRefused as exc:
        raise SessionRefused("invalid_session", [str(exc)]) from None
    # A logged plan day never takes a second plan session (WP-32, 2026-10-26): the
    # Training tab had shown the morning's copy of the plan with Start after a save,
    # and a second session under new ids would count the day twice. The same
    # session sent again (its own id) still completes a save that stopped partway.
    if body.get("kind", PLAN) == PLAN and repo.get_plan_session_ids(day) - {session.session_id}:
        raise SessionRefused("already_logged")
    try:
        session_save.check(session)
    except ValueError as exc:
        raise SessionRefused("invalid_session", [str(exc)]) from None
    written = session_save.save_session(repo, session)
    if retest:
        # One cold assessment of that morning, in the store Insights reads.
        fxs.save_session_readings(repo, retest, day)
    from services import processing_queue
    processing_queue.parse_after_save(repo)     # the session notes: parse on save (I63)
    return {"stored": True, "session_id": session.session_id, "exercise_ids": written,
            "duration_minutes": session.duration_minutes, "session_rpe": session.session_rpe,
            "au": session.session_au}


def flexibility_check(entries: list[dict], today: date) -> dict:
    """The battery's early answer over the retest readings typed so far
    (WP-33): the phone skips the tests left when it has a pattern."""
    try:
        return fxs.session_check(entries, today)
    except fxs.CaptureRefused as exc:
        raise SessionRefused("invalid_session", [str(exc)]) from None


# ─── Garmin, on a tap ────────────────────────────────────────────────────────

def open_activity(repo, today: date) -> dict:
    """The watch check before a save (T91): today's longest Garmin activity
    when one is saved on Garmin, else None ("stop your watch, then check
    again": an activity in progress is not on Garmin yet)."""
    found = repo.find_open_garmin_activity(today.isoformat())
    return {"found": found is not None,
            "activity": None if not found else {
                "activity_id": str(found.get("activity_id") or ""),
                "name": found.get("name") or "", "type": found.get("type") or "",
                "duration_minutes": found.get("duration_minutes")}}


def activity_minutes(repo, today: date, planned_minutes: float) -> dict:
    """A walk's or run's minutes from the watch (T75): today's most recent
    activity lasting the planned minutes give or take the buffer, with the
    detail the save stores beside it; 0 minutes when none matches."""
    now = datetime.combine(today, time(23, 59))   # the caller's day, never the server's
    minutes, matched = repo.get_recent_garmin_activity_minutes(
        planned_minutes, sess.GARMIN_ACTIVITY_BUFFER_MINUTES, now=now)
    return {"minutes": minutes,
            "detail": sess.summarize_garmin_activities(matched) if minutes > 0 else None,
            "window": [max(0, planned_minutes - sess.GARMIN_ACTIVITY_BUFFER_MINUTES),
                       planned_minutes + sess.GARMIN_ACTIVITY_BUFFER_MINUTES]}


def _candidate(c: dict) -> dict:
    a = c.get("activity") or {}
    return {"activity_id": str(a.get("activity_id") or ""), "name": a.get("name") or "",
            "type": a.get("type") or "", "start_time_local": str(a.get("start_time_local") or ""),
            "duration_minutes": a.get("duration_minutes"),
            "shift_hours": c.get("shift_hours") or 0, "quality": c.get("quality")}


def heart_rate(repo, session_date: date, sets_by_exercise: dict, duration_minutes: float,
               reported_rpe: int | None, *, activity_id: str | None = None,
               shift_hours: float = 0.0, session_id: str | None = None) -> dict:
    """The heart-rate match after a save (T97-T101): the measured figures
    against the athlete's own rating (sessions.hr_comparison), or the day's
    activities to choose from when none lines up with the session's clock
    (the travel case), or no match. The stored load stays the athlete's
    rating (Key Rule 2b).

    A MATCH IS STORED AT ONCE (the athlete, 2026-11-11: "why didnt it take
    the data over at that stage ?"). Until then the match was display only and
    the day's heart-rate row waited for the next morning's sync. Now a match of
    a stored plan session (`session_id` is one of the day's plan sessions) is
    kept as the background sync keeps it (Repository.store_session_hr): the
    day's row and each exercise's own effort. A refused save, an extra session
    (accessory, daily, the "+" menu's EGYM) or a match with no session id
    stores nothing; the sync still stores those days its own way. The same
    match sent again writes the same row (keyed by date), and the athlete's
    pick in the travel case is stored too, which the sync cannot do."""
    hr = repo.compute_session_hr(session_date, sets_by_exercise,
                                 duration_minutes=duration_minutes,
                                 force_activity_id=activity_id, shift_hours=shift_hours)
    reported_au = (sess.session_au(reported_rpe, duration_minutes)
                   if reported_rpe is not None else None)
    if hr and hr.get("needs_choice"):
        return {"state": "choose", "reason": hr.get("reason") or "",
                "candidates": [_candidate(c) for c in hr.get("candidates") or []],
                "comparison": None}
    if hr and session_id and session_id in repo.get_plan_session_ids(session_date):
        repo.store_session_hr(session_date, hr)
    comparison = sess.hr_comparison(hr, reported_rpe, reported_au)
    if comparison is None:
        return {"state": "no_match", "reason": (hr or {}).get("reason") or "",
                "candidates": [], "comparison": None}
    return {"state": "matched", "reason": "", "candidates": [], "comparison": comparison}


# ─── The "+" menu: yoga and outdoor ─────────────────────────────────────────

def _stage(repo) -> tuple[int, bool]:
    """The stage a pose's safety is judged at, and whether it was read: the
    strictest one when it was not (fault F23), and the screen says so."""
    try:
        return int(repo.get_current_stage()), True
    except Exception:
        return yg.STAGE_WHEN_UNKNOWN, False


def yoga_catalogue(repo) -> dict:
    """Every yoga flow with its safety notes at the stored stage
    (YogaSession.cautions: advisory, nothing here blocks a flow)."""
    stage, read_ok = _stage(repo)
    return {
        "stage_read": read_ok,
        "flows": [{"slug": s.slug, "name": s.name, "minutes": s.total_duration_minutes,
                   "rpe": s.estimated_rpe, "video_url": s.video_url,
                   "poses": [{"name": p.name, "hold_seconds": p.hold_seconds} for p in s.poses],
                   "cautions": [{"pose": pose.name, "severity": severity, "note": note}
                                for pose, severity, note in s.cautions(stage)]}
                  for s in yg.YOGA_LIBRARY],
    }


def log_yoga(repo, today: date, slug: str, session_id: str, pose_ids: list[str],
             note: str = "") -> dict:
    """Store a completed yoga flow for the caller's day
    (supplementary_save.save_yoga): written once whatever is sent again;
    `logged` is False when the flow was already fully logged today."""
    flow = yg.get(slug)
    if flow is None:
        raise SessionRefused("unknown_flow", [slug])
    if len(pose_ids) != len(flow.poses):
        raise SessionRefused("pose_ids", [f"{len(flow.poses)} poses need {len(flow.poses)} ids"])
    stage, _read_ok = _stage(repo)
    with SUPPLEMENTARY_SAVE_LOCK:
        logged = supplementary_save.save_yoga(repo, flow, today, stage, session_id, pose_ids,
                                              note)
    from services import processing_queue
    processing_queue.parse_after_save(repo)     # the flow's note: parse on save (I63)
    return {"logged": bool(logged)}


def outdoor_activities(repo, day: date, today: date) -> dict:
    """A day's Garmin activities for the outdoor import (T111): the hike,
    walk and trail-run family first (supplementary_save.order_activities),
    each with the name it logs under and its minutes."""
    if day > today:
        raise SessionRefused("future_day")
    rows = supplementary_save.order_activities(repo.get_garmin_activities_for_date(day))
    return {"date": day, "activities": [{
        "activity_id": str(a.get("activity_id") or ""), "name": a.get("name") or "",
        "type": a.get("type") or "", "duration_minutes": a.get("duration_minutes"),
        "distance_km": a.get("distance_km"), "avg_hr": a.get("avg_hr"),
        "logs_as": sess.outdoor_exercise_name(a.get("type")),
        "in_family": (a.get("type") or "").lower() in sess.OUTDOOR_EXERCISE_BY_TYPE,
        "minutes": supplementary_save.outdoor_minutes(a),
        "au_by_rpe": au_by_rpe(supplementary_save.outdoor_minutes(a))} for a in rows]}


def log_outdoor(repo, day: date, today: date, activity_id: str, rpe: int, session_id: str,
                exercise_id: str) -> dict:
    """Store one Garmin activity of `day` as an outdoor session
    (supplementary_save.save_outdoor): read again from Garmin by its id,
    written once (the activity id is the duplicate key)."""
    if day > today:
        raise SessionRefused("future_day")
    if not 1 <= int(rpe) <= 10:
        raise SessionRefused("rpe_out_of_range")
    act = next((a for a in repo.get_garmin_activities_for_date(day)
                if str(a.get("activity_id")) == str(activity_id)), None)
    if act is None:
        raise SessionRefused("unknown_activity", [str(activity_id)])
    with SUPPLEMENTARY_SAVE_LOCK:
        logged = supplementary_save.save_outdoor(repo, day, act, int(rpe), session_id,
                                                 exercise_id)
    return {"logged": bool(logged), "au": supplementary_save.outdoor_au(act, int(rpe)),
            "logs_as": sess.outdoor_exercise_name(act.get("type"))}
