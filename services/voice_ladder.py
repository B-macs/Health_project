"""The French grade ladder, climbed in Health (2026-12-02): where he stands, and what the phone sends.

WHAT each grade asks, and the lines a test must reach, live in services/voice/ladder_content.py.
This module says WHERE he stands, from his French checks and from the record of the ladder's
own tests, and stores the three things the phone sends: a take of the ladder's own recordings
(the contrast, grade 8's paragraph), the throat answer after grade 8's test, and his own answer
on a grade of his own answer.

The owner, 2026-12-02: "Start on the French grade ladder. Do you think the program will be smart
enough to ear the difference ?", then "Yes, all three" to the three recommendations of that day
(ladder_content says what they are).

WHEN IT OPENS. After the voice training's ten days (his answer 6 of 2026-12-02): once the plan
is complete, the VHI-10 after day 10 kept. His five French range days come before day 1, so the
lines are compared with them before the ladder opens.

WHERE HE STANDS (`view`):
  `locked`    the plan is not complete;
  `contrast`  the one-off contrast is not recorded yet;
  `grade`     the current grade: its passing days, and today's test or what it waits for;
  `complete`  all eight grades passed.

HOW A TEST IS FOUND (`climb`), day by day from the day the contrast was finished:
  - one test a day, whatever the grade: the day's test is the current grade's;
  - a grade of his own answer: his answer stored for it that day;
  - a grade judged on the check (2, 3 and 7, unless the contrast could not hear 2 or 3): the
    day's first French check that holds every take a French check asks for, with that check's
    own throat answer;
  - grade 8: the day's first complete test of its own (both readings), with its throat answer;
  - a test passes when every line holds and the throat was "easy" (and his answer "yes" on a
    grade of his own answer); after PASS_DAYS passing days on different dates the next grade
    opens, from the next day; a grade never goes down.
It is all worked out again from what is stored at every read, so a throat answer given later
about a check counts on that check's day.

THE CONTRAST (his answer 2) is frozen on the day it was finished: a take of it on a later day is
refused, so a grade's test never changes once the climb began. On that day a take may still be
recorded again (the newest of each kind counts), as in a check.

STORAGE: one config row (LADDER_KEY), as the training's: no new table, his word. The ladder's
takes are never check takes: they are kept in this record, their sounds under `ladder/` in the
voice bucket, so the check's own rules (which take is today's check, the turn of the languages,
his range) never see them.

NOT TRAINING LOAD, as the voice training: no training session is written.
"""

from __future__ import annotations

import json
import math
import threading
from datetime import date, datetime

from services import voice_session as vs
from services import voice_training as vt
from services.voice import check_content as check
from services.voice import ladder_content as content

LADDER_KEY = "voice_french_ladder"
RECORD_VERSION = "voice_ladder_record_v1"

#: One writer at a time: every save reads the record, adds to it and writes it back.
_WRITE = threading.Lock()

_GRADES = len(content.GRADES)


class LadderRefused(ValueError):
    """A request that is wrong in itself; sending it again cannot help."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


# ── The record ─────────────────────────────────────────────────────────────────────────────

def empty_record() -> dict:
    return {"version": RECORD_VERSION, "takes": [], "answers": [], "attempts": []}


def load_record(repo) -> dict:
    """The stored record, or an empty one before the first entry. An unreadable record raises."""
    raw = repo.get_config_value(LADDER_KEY)
    if not raw:
        return empty_record()
    record = json.loads(raw)
    for key in ("takes", "answers", "attempts"):
        record.setdefault(key, [])
    return record


def _store(repo, record: dict, today: date) -> None:
    repo.set_config(LADDER_KEY, json.dumps(record, sort_keys=True, ensure_ascii=False,
                                           separators=(",", ":")), today)


def _order(entry: dict) -> tuple[str, str]:
    return entry["stored_at"], entry.get("id") or entry.get("take_id") or ""


# ── The lines ──────────────────────────────────────────────────────────────────────────────

def _line(key: str, passed: bool, value: float | None, line: float) -> dict:
    return {"key": key, "passed": bool(passed), "value": value, "line": line}


def judge_lips(retention: float | None) -> list[dict]:
    """Grade 2: the "u" keeps enough of the "i"'s second resonance (the tongue stayed forward),
    and not all of it (the lips rounded)."""
    known = retention is not None
    return [_line("tongue_forward", known and retention >= content.LIPS_MIN_RETENTION,
                  retention, content.LIPS_MIN_RETENTION),
            _line("lips_rounded", known and retention <= content.LIPS_MAX_RETENTION,
                  retention, content.LIPS_MAX_RETENTION)]


def judge_vowels(drift_bark: float | None) -> list[dict]:
    """Grade 3: the middle of the words' movement stays under the line."""
    return [_line("vowels_held", drift_bark is not None and drift_bark <= content.VOWELS_MAX_DRIFT_BARK,
                  drift_bark, content.VOWELS_MAX_DRIFT_BARK)]


def judge_melody(question_rise: float | None, answer_rise: float | None,
                 start_above: float | None) -> list[dict]:
    """Grade 7: the question rises, the answer settles, and neither starts far above the hum."""
    return [
        _line("question_rises", question_rise is not None and question_rise >= content.QUESTION_MIN_RISE_ST,
              question_rise, content.QUESTION_MIN_RISE_ST),
        _line("answer_settles", answer_rise is not None and answer_rise <= content.ANSWER_MAX_RISE_ST,
              answer_rise, content.ANSWER_MAX_RISE_ST),
        _line("starts_from_anchor", start_above is not None and start_above <= content.MAX_START_ABOVE_ANCHOR_ST,
              start_above, content.MAX_START_ABOVE_ANCHOR_ST),
    ]


def _semitones(hz: float, reference_hz: float) -> float:
    return 12.0 * math.log2(hz / reference_hz)


def judge_carryover(french: dict, english: dict) -> list[dict]:
    """Grade 8: the French reading keeps the English one's voice quality and sits no higher."""
    cpps = (french.get("cpps_db"), english.get("cpps_db"))
    pitch = (french.get("pitch_median_hz"), english.get("pitch_median_hz"))
    quality = cpps[0] - cpps[1] if None not in cpps else None
    above = _semitones(*pitch) if None not in pitch and min(pitch) > 0 else None
    return [_line("quality_holds", quality is not None and quality >= -content.CARRYOVER_CPPS_MARGIN_DB,
                  quality, -content.CARRYOVER_CPPS_MARGIN_DB),
            _line("pitch_holds", above is not None and above <= content.CARRYOVER_MAX_PITCH_ABOVE_ENGLISH_ST,
                  above, content.CARRYOVER_MAX_PITCH_ABOVE_ENGLISH_ST)]


def _holds(lines: list[dict]) -> bool:
    return all(line["passed"] for line in lines)


# ── The contrast ───────────────────────────────────────────────────────────────────────────

_CONTRAST_KINDS = tuple(take["kind"] for take in content.CONTRAST_TAKES)
_CARRYOVER_KINDS = tuple(take["kind"] for take in content.CARRYOVER_TAKES)


def contrast_state(record: dict) -> dict:
    """The contrast: the day it was finished (every take of it stored; None before), the takes
    it counts (the newest of each kind up to that day), and, once finished, whether the app
    told his English from his French for grades 2 and 3 (`heard`)."""
    takes = sorted((t for t in record["takes"] if t["kind"] in _CONTRAST_KINDS), key=_order)
    seen: set[str] = set()
    done_on = None
    for take in takes:
        seen.add(take["kind"])
        if seen >= set(_CONTRAST_KINDS):
            done_on = take["date"]
            break
    newest = {t["kind"]: t for t in takes if done_on is None or t["date"] <= done_on}
    grades: dict[int, dict] = {}
    if done_on is not None:
        for grade in content.GRADES:
            if grade.contrast is None:
                continue
            english, french = (newest[kind]["measures"] for kind in grade.contrast)
            judge = judge_lips if grade.measured_on == content.ON_GLIDE else judge_vowels
            key = "f2_retention" if grade.measured_on == content.ON_GLIDE else "median_drift_bark"
            heard = not _holds(judge(english.get(key))) and _holds(judge(french.get(key)))
            grades[grade.number] = {"heard": heard, "english": english.get(key), "french": french.get(key)}
    return {"done_on": done_on, "newest": newest, "grades": grades}


def grade_tests(contrast: dict) -> dict[int, str]:
    """How each grade is tested for him: a measured grade the contrast could not hear on his
    voice is his own answer."""
    tests = {grade.number: grade.test for grade in content.GRADES}
    for number, verdict in contrast["grades"].items():
        if not verdict["heard"]:
            tests[number] = content.TEST_SELF
    return tests


# ── Where a test comes from ────────────────────────────────────────────────────────────────

def _newest_by_kind(takes: list[dict]) -> dict[str, dict]:
    return {take["kind"]: take for take in sorted(takes, key=lambda t: (t["stored_at"], t["take_id"]))}


def _completed_at(takes: list[dict], kinds: tuple[str, ...]) -> str | None:
    """When the takes first held every kind of `kinds`: the stored_at of the take that did it."""
    seen: set[str] = set()
    for take in sorted(takes, key=lambda t: (t["stored_at"], t["take_id"])):
        seen.add(take["kind"])
        if seen >= set(kinds):
            return take["stored_at"]
    return None


def french_checks(rows: list[dict], check_answers: list[dict]) -> dict[str, dict]:
    """Each day's first French check that holds every take a French check asks for: its takes
    (the newest of each kind, the check's own rule) and its throat answer (None while none)."""
    throat = {a["session_id"]: a["throat"] for a in check_answers}
    kinds = check.kinds_for("fr")
    by_day: dict[str, dict] = {}
    for day, session_id, takes in vs.full_checks(rows, "fr"):
        at = _completed_at(takes, kinds)
        if day not in by_day or at < by_day[day]["at"]:
            by_day[day] = {"at": at, "session_id": session_id, "newest": _newest_by_kind(takes),
                           "throat": throat.get(session_id)}
    return by_day


def _spoken(newest: dict[str, dict], kind: str) -> dict:
    return ((newest.get(kind) or {}).get("record") or {}).get("pronunciation") or {}


def check_lines(number: int, newest: dict[str, dict]) -> list[dict]:
    """A grade judged on the check, on that check's takes."""
    if number == 2:
        return judge_lips(_spoken(newest, "glide_fr").get("f2_retention"))
    if number == 3:
        return judge_vowels(_spoken(newest, "words_fr").get("median_drift_bark"))
    if number == 7:
        question, answer = _spoken(newest, "question_fr"), _spoken(newest, "answer_fr")
        starts = [s.get("start_above_anchor_st") for s in (question, answer)]
        return judge_melody(question.get("end_rise_st"), answer.get("end_rise_st"),
                            None if None in starts else max(starts))
    raise ValueError(f"grade {number} is not judged on the check")


def _latest_answer(record: dict, test_id: str) -> str | None:
    answers = sorted((a for a in record["answers"] if a["test_id"] == test_id), key=_order)
    return answers[-1]["throat"] if answers else None


def own_tests(record: dict) -> dict[str, dict]:
    """Each day's first complete test of grade 8 (both readings), its takes and its throat answer."""
    by_test: dict[tuple[str, str], list[dict]] = {}
    for take in record["takes"]:
        if take["kind"] in _CARRYOVER_KINDS:
            by_test.setdefault((take["date"], take["test_id"]), []).append(take)
    by_day: dict[str, dict] = {}
    for (day, test_id), takes in by_test.items():
        at = _completed_at(takes, _CARRYOVER_KINDS)
        if at is not None and (day not in by_day or at < by_day[day]["at"]):
            by_day[day] = {"at": at, "test_id": test_id, "newest": _newest_by_kind(takes),
                           "throat": _latest_answer(record, test_id)}
    return by_day


def climb(record: dict, rows: list[dict], check_answers: list[dict], opened_on: str) -> dict:
    """The ladder climbed from the stored record and checks: the current grade (len(GRADES) + 1
    once all are passed), the passing days of each grade, and every test that counted."""
    contrast = contrast_state(record)
    out = {"contrast": contrast, "tests": grade_tests(contrast), "grade": 1,
           "passing": {grade.number: [] for grade in content.GRADES}, "attempts": [], "start": None}
    if contrast["done_on"] is None:
        return out
    start = max(opened_on, contrast["done_on"])
    tests = out["tests"]
    checks = {day: c for day, c in french_checks(rows, check_answers).items() if day >= start}
    own = {day: t for day, t in own_tests(record).items() if day >= start}
    selfs: dict[str, list[dict]] = {}
    for entry in sorted(record["attempts"], key=_order):
        if entry["date"] >= start:
            selfs.setdefault(entry["date"], []).append(entry)

    grade = 1
    for day in sorted(set(checks) | set(own) | set(selfs)):
        if grade > _GRADES:
            break
        test = tests[grade]
        attempt = None
        if test == content.TEST_SELF:
            mine = [a for a in selfs.get(day, []) if a["grade"] == grade]
            if mine:
                attempt = {"source": test, "lines": [], "ease": mine[0]["ease"],
                           "technique": mine[0]["technique"]}
        elif test == content.TEST_CHECK and day in checks:
            found = checks[day]
            attempt = {"source": test, "lines": check_lines(grade, found["newest"]),
                       "ease": found["throat"], "session_id": found["session_id"]}
        elif test == content.TEST_OWN and day in own:
            found = own[day]
            measures = {kind: found["newest"].get(kind, {}).get("measures") or {} for kind in _CARRYOVER_KINDS}
            attempt = {"source": test, "lines": judge_carryover(measures["carryover_fr"], measures["carryover_en"]),
                       "ease": found["throat"], "test_id": found["test_id"]}
        if attempt is None:
            continue
        attempt.update(date=day, grade=grade)
        attempt["passed"] = (_holds(attempt["lines"]) and attempt["ease"] == "easy"
                             and (test != content.TEST_SELF or attempt.get("technique") == "yes"))
        out["attempts"].append(attempt)
        if attempt["passed"]:
            out["passing"][grade].append(day)
            if len(out["passing"][grade]) >= content.PASS_DAYS:
                grade += 1
    out.update(grade=grade, start=start)
    return out


# ── Where he stands ────────────────────────────────────────────────────────────────────────

def opened_on(training: dict) -> str | None:
    """The day the ladder opened: the day of the VHI-10 after day 10, once the plan is complete."""
    if training["stage"] != "complete":
        return None
    after = next((v for v in training["vhi10"] if v["when"] == "after"), None)
    return after["date"] if after else None


def _attempt_out(attempt: dict) -> dict:
    """A test as the screen shows it: each line in words (the phone holds them), never a figure."""
    lines = [{"key": line["key"], "passed": line["passed"]} for line in attempt["lines"]]
    if attempt["source"] == content.TEST_SELF:
        lines.append({"key": f"technique_{attempt['technique']}", "passed": attempt["technique"] == "yes"})
    ease = attempt["ease"]
    lines.append({"key": f"throat_{ease}" if ease else "throat_unanswered", "passed": ease == "easy"})
    return {"date": attempt["date"], "grade": attempt["grade"], "passed": attempt["passed"],
            "source": attempt["source"], "lines": lines}


def view(record: dict, rows: list[dict], check_answers: list[dict], training: dict, today: date) -> dict:
    """Where the owner stands on the ladder on `today` (the phone's day)."""
    on = today.isoformat()
    opened = opened_on(training)
    if opened is not None and opened > on:
        opened = None
    climbed = climb(record, rows, check_answers, opened) if opened else None
    contrast = climbed["contrast"] if climbed else contrast_state(record)
    tests = grade_tests(contrast)
    if opened is None:
        stage = "locked"
    elif contrast["done_on"] is None:
        stage = "contrast"
    elif climbed["grade"] > _GRADES:
        stage = "complete"
    else:
        stage = "grade"
    reached = climbed["grade"] if climbed and stage in ("grade", "complete") else 0
    passing = climbed["passing"] if climbed else {g.number: [] for g in content.GRADES}

    grades = []
    for grade in content.GRADES:
        status = "passed" if grade.number < reached else ("current" if grade.number == reached else "locked")
        grades.append({"number": grade.number, "title": grade.title, "skill": grade.skill,
                       "test": tests[grade.number], "status": status,
                       "passing_days": len(passing[grade.number]),
                       "heard": contrast["grades"].get(grade.number, {}).get("heard")})

    today_attempt = next((a for a in climbed["attempts"] if a["date"] == on), None) if climbed else None
    current = None
    if stage == "grade":
        grade = content.GRADE_BY_NUMBER[reached]
        test = tests[reached]
        own_answer = test == content.TEST_SELF
        current = {
            "number": grade.number, "title": grade.title, "skill": grade.skill, "test": test,
            "card_ids": list(grade.card_ids), "passing_days": len(passing[reached]),
            "prompt": grade.prompt if own_answer else None,
            "text": grade.text if own_answer else None,
            "text_language": grade.text_language if own_answer else None,
            "self_check": grade.self_check if own_answer else None,
            "check_language_today": (check.READINGS[vs.day_language(rows, today)]["name"]
                                     if test == content.TEST_CHECK else None),
        }
    recorded = len(set(contrast["newest"]))
    return {
        "date": on,
        "stage": stage,
        "opened_on": opened,
        "pass_days": content.PASS_DAYS,
        "grades": grades,
        "current": current,
        "tested_today": today_attempt is not None,
        "today": _attempt_out(today_attempt) if today_attempt else None,
        "contrast": {"done": contrast["done_on"] is not None, "done_on": contrast["done_on"],
                     "recorded": recorded, "needed": len(_CONTRAST_KINDS),
                     "grades": [{"number": n, "heard": v["heard"]} for n, v in sorted(contrast["grades"].items())]},
        "technique_answers": list(content.TECHNIQUE_ANSWERS),
        "version": content.LADDER_VERSION,
    }


def state(repo, today: date, training: dict | None = None) -> dict:
    rows = repo.get_voice_takes()
    training = training or vt.view(vt.load_record(repo), rows, today)
    return view(load_record(repo), rows, repo.get_voice_check_answers(), training, today)


# ── The ladder's own recordings (the contrast, grade 8) ────────────────────────────────────

def _take_plan(take: dict, stored: dict | None) -> dict:
    """One take of a ladder recording, in the check's own shape (VoiceTakePlan)."""
    return {
        "kind": take["kind"], "title": take["title"], "position": take["position"], "task": take["task"],
        "text": take["text"], "language": take["language"], "min_seconds": take["min_seconds"],
        "max_seconds": take["max_seconds"], "stops_itself": take["stops_itself"],
        "status": stored["status"] if stored else "to_record",
        "warnings": list(stored["warnings"]) if stored else [],
        "take_id": stored["take_id"] if stored else None,
    }


def recording_state(repo, today: date, test: str) -> dict:
    """What one of the ladder's recordings asks for, and where it stands, in the check's own
    shape, so the check's page records it. The contrast is one recording across days until it
    is finished; grade 8's test is today's. `throat` is grade 8's question once its two
    readings are stored."""
    if test not in content.TESTS:
        raise LadderRefused("unknown_test")
    takes = content.TESTS[test]
    record = load_record(repo)
    on = today.isoformat()
    throat = None
    if test == "contrast":
        cs = contrast_state(record)
        mine = sorted((t for t in record["takes"] if t["kind"] in _CONTRAST_KINDS
                       and (cs["done_on"] is None or t["date"] <= cs["done_on"])), key=_order)
        stored = cs["newest"]
        session_id = mine[-1]["test_id"] if mine else None
        done = cs["done_on"] is not None
    else:
        todays = sorted((t for t in record["takes"] if t["kind"] in _CARRYOVER_KINDS and t["date"] == on), key=_order)
        session_id = todays[-1]["test_id"] if todays else None
        stored = _newest_by_kind([t for t in todays if t["test_id"] == session_id])
        done = set(stored) >= set(_CARRYOVER_KINDS)
        if done:
            throat = {"session_id": session_id, "answer": _latest_answer(record, session_id)}
    return {
        "date": on,
        "test": test,
        "session_id": None if done else session_id,
        "done": done,
        "distance": check.DISTANCE,
        "takes": [_take_plan(take, stored.get(take["kind"])) for take in takes],
        "content_version": content.LADDER_VERSION,
        "about_minutes": content.ABOUT_MINUTES[test],
        "throat": throat,
    }


def audio_object_name(day: str, test_id: str, take_id: str, kind: str) -> str:
    """Where a ladder take's sound is kept: apart from the check's, under `ladder/`."""
    return f"ladder/{day}/{test_id}/{take_id}-{kind}.flac"


def _kept_measures(task: str, done: vs.Analysed) -> dict:
    """What the ladder judges a take on, and a little around it for a later reading."""
    measures = done.measures
    kept = {"voiced_seconds": measures.voiced_seconds, "pitch_median_hz": measures.pitch_median_hz}
    if task == check.TASK_READING:
        kept.update(cpps_db=measures.cpps_db, level_dbfs=measures.level_dbfs)
    for key in ("f2_retention", "i_f2_hz", "u_f2_hz", "median_drift_bark", "words_measured", "words_expected"):
        if done.spoken and key in done.spoken:
            kept[key] = done.spoken[key]
    return kept


def _take_answer(entry: dict, *, already: bool) -> dict:
    return {"take_id": entry["take_id"], "kind": entry["kind"], "status": entry["status"], "reasons": [],
            "warnings": list(entry["warnings"]), "stored": True, "already_stored": already}


def _opened_for(repo, today: date) -> str:
    opened = opened_on(vt.view(vt.load_record(repo), repo.get_voice_takes(), today))
    if opened is None or opened > today.isoformat():
        raise LadderRefused("ladder_not_open")
    return opened


def submit_take(repo, *, today: date, now: datetime, test_id: str, take_id: str, kind: str,
                captured_at: str | None, capture: dict | None, audio_wav_base64: str) -> dict:
    """Read, judge and keep one take of the ladder's own recordings; the verdict in the check's
    own words (VoiceTakeOut). Judged as a check take is (voice_session.analyse_take); a rejected
    take stores nothing. Its sound is kept before the record names it, as for a check."""
    take = content.take_for(kind)
    if take is None:
        raise LadderRefused("unknown_take_kind")
    if not test_id or not take_id:
        raise LadderRefused("take_without_ids")
    test = content.test_of(kind)
    record = load_record(repo)
    for entry in record["takes"]:
        if entry["take_id"] == take_id:
            return _take_answer(entry, already=True)
    opened = _opened_for(repo, today)
    rows = repo.get_voice_takes()
    if test == "contrast":
        done_on = contrast_state(record)["done_on"]
        if done_on is not None and today.isoformat() > done_on:
            raise LadderRefused("contrast_done")
    else:
        climbed = climb(record, rows, repo.get_voice_check_answers(), opened)
        if climbed["contrast"]["done_on"] is None or climbed["grade"] != content.GRADE_BY_NUMBER[8].number:
            raise LadderRefused("not_this_grade")
        tested = next((a for a in climbed["attempts"] if a["date"] == today.isoformat()), None)
        if tested is not None and tested.get("test_id") != test_id:
            raise LadderRefused("tested_today")

    done = vs.analyse_take(rows, take=take, capture=capture, audio_wav_base64=audio_wav_base64)
    if done.reasons:
        return {"take_id": take_id, "kind": kind, "status": vs.STATUS_REJECTED, "reasons": done.reasons,
                "warnings": [], "stored": False, "already_stored": False}

    from services.voice import audio

    name = audio_object_name(today.isoformat(), test_id, take_id, kind)
    repo.keep_voice_audio(name, audio.flac_from_wav(done.data))
    entry = {
        "take_id": take_id, "test_id": test_id, "test": test, "kind": kind, "date": today.isoformat(),
        "captured_at": captured_at, "status": done.quality.status, "warnings": list(done.quality.warnings),
        "measures": _kept_measures(take["measure_as"], done), "audio_object": name,
        "stored_at": now.isoformat(timespec="seconds"), "version": content.LADDER_VERSION,
    }
    with _WRITE:
        record = load_record(repo)
        for known in record["takes"]:
            if known["take_id"] == take_id:
                return _take_answer(known, already=True)
        record["takes"].append(entry)
        _store(repo, record, today)
    return _take_answer(entry, already=False)


def answer_test(repo, *, today: date, now: datetime, test_id: str, throat: str,
                answered_at: str | None) -> dict:
    """Store the throat answer after grade 8's test. A later answer about the same test replaces
    the first; the same answer sent twice is one entry."""
    if throat not in content.EASE_ANSWERS:
        raise LadderRefused("unknown_answer")
    with _WRITE:
        record = load_record(repo)
        if not any(t["test_id"] == test_id and t["kind"] in _CARRYOVER_KINDS for t in record["takes"]):
            raise LadderRefused("unknown_test")
        record["answers"] = [a for a in record["answers"] if a["test_id"] != test_id]
        record["answers"].append({"test_id": test_id, "date": today.isoformat(), "throat": throat,
                                  "at": answered_at, "stored_at": now.isoformat(timespec="seconds")})
        _store(repo, record, today)
    return {"session_id": test_id, "throat": throat, "stored": True}


def save_attempt(repo, *, today: date, now: datetime, entry_id: str, grade: int, technique: str,
                 ease: str, at: str | None) -> dict:
    """Store his own answer on today's test of a grade of his own answer. Refused when it is not
    today's grade, when the grade is measured for him, or when a test already counted today."""
    if technique not in content.TECHNIQUE_ANSWERS or ease not in content.EASE_ANSWERS:
        raise LadderRefused("unknown_answer")
    with _WRITE:
        record = load_record(repo)
        known = next((a for a in record["attempts"] if a["id"] == entry_id), None)
        if known is not None:
            return {"id": entry_id, "grade": known["grade"], "stored": True, "already_stored": True}
        opened = _opened_for(repo, today)
        rows, answers = repo.get_voice_takes(), repo.get_voice_check_answers()
        climbed = climb(record, rows, answers, opened)
        if climbed["contrast"]["done_on"] is None:
            raise LadderRefused("contrast_first")
        if grade != climbed["grade"]:
            raise LadderRefused("not_this_grade")
        if climbed["tests"][grade] != content.TEST_SELF:
            raise LadderRefused("measured_grade")
        if any(a["date"] == today.isoformat() for a in climbed["attempts"]):
            raise LadderRefused("tested_today")
        record["attempts"].append({
            "id": entry_id, "date": today.isoformat(), "grade": grade, "technique": technique, "ease": ease,
            "at": at, "stored_at": now.isoformat(timespec="seconds"), "version": content.LADDER_VERSION,
        })
        _store(repo, record, today)
    return {"id": entry_id, "grade": grade, "stored": True, "already_stored": False}
