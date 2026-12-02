"""The French grade ladder, in Health (2026-12-02).

The owner: "Start on the French grade ladder. Do you think the program will be smart enough to
ear the difference ?", then, to the three recommendations of that day, "Yes, all three": grades
2, 3 and 7 judged on his French check's own takes, a one-off contrast when the ladder opens, and
grade 8 a test of its own.

What it pins:

- the voice app's eight grades in its order, its lines and its rules (three passing days, one
  test a day, never down, only "easy" passes, "yes" on a grade of his own answer);
- the contrast: a grade the app cannot tell apart on his voice is his own answer, and the
  contrast is frozen on the day it was finished;
- the climb: it opens after the plan, the contrast first; a measured grade moves only on a
  French check day, with that check's own throat answer; grade 8 is its own test;
- the saves: an entry sent twice is stored once, a wrong request is refused, the record is one
  config row, and no ladder take is a check take.

Every value here is made up.
"""

from __future__ import annotations

import json
import re
from datetime import date, datetime, timedelta, timezone

import pytest

from services import voice_ladder as vl
from services import voice_training as vt
from services.voice import check_content as check
from services.voice import ladder_content as lc
from services.voice import training_content as tc

OPEN = date(2027, 1, 4)
NOW = datetime(2027, 1, 4, 9, 0, tzinfo=timezone.utc)
TRAINING_DONE = {"stage": "complete", "vhi10": [{"when": "before", "date": "2026-12-13", "total": 10},
                                                {"when": "after", "date": OPEN.isoformat(), "total": 6}]}
TRAINING_ON = {"stage": "day", "vhi10": [{"when": "before", "date": "2026-12-13", "total": 10}]}


def _day(n: int) -> date:
    return OPEN + timedelta(days=n)


def _stamp(day: date, minute: int = 0, hour: int = 8) -> str:
    return f"{day.isoformat()}T{hour:02d}:{minute:02d}:00+00:00"


def _ladder_take(kind: str, day: date, measures: dict, *, minute: int = 0, test_id: str | None = None) -> dict:
    return {"take_id": f"{kind}-{day.isoformat()}-{minute}", "test_id": test_id or f"test-{day.isoformat()}",
            "test": lc.test_of(kind), "kind": kind, "date": day.isoformat(), "status": "usable",
            "warnings": [], "measures": measures, "stored_at": _stamp(day, minute)}


def _contrast(day: date = OPEN, *, glide=(0.40, 0.82), drift=(1.0, 0.2)) -> list[dict]:
    """His English way then his French way: by default the app tells them apart."""
    return [_ladder_take("contrast_glide_en", day, {"f2_retention": glide[0]}, minute=1),
            _ladder_take("contrast_glide_fr", day, {"f2_retention": glide[1]}, minute=2),
            _ladder_take("contrast_words_en", day, {"median_drift_bark": drift[0]}, minute=3),
            _ladder_take("contrast_words_fr", day, {"median_drift_bark": drift[1]}, minute=4)]


def _record(takes=(), attempts=(), answers=()) -> dict:
    record = vl.empty_record()
    record["takes"] += list(takes)
    record["attempts"] += list(attempts)
    record["answers"] += list(answers)
    return record


def _own(day: date, grade: int, technique: str = "yes", ease: str = "easy", n: int = 0) -> dict:
    return {"id": f"self-{day.isoformat()}-{grade}-{n}", "date": day.isoformat(), "grade": grade,
            "technique": technique, "ease": ease, "stored_at": _stamp(day, 30 + n, hour=18)}


def _check_rows(day: date, language: str, *, session: str | None = None, hour: int = 7, **spoken) -> list[dict]:
    """The take rows of one complete check, made up, with the pronunciation blocks the ladder reads."""
    session = session or f"check-{language}-{day.isoformat()}-{hour}"
    blocks = {
        "glide_fr": {"f2_retention": spoken.get("retention", 0.82)},
        "words_fr": {"median_drift_bark": spoken.get("drift", 0.2)},
        "hum_fr": {"pitch_hz": 110.0},
        "question_fr": {"end_rise_st": spoken.get("q_rise", 3.0), "start_above_anchor_st": spoken.get("q_start", 1.0)},
        "answer_fr": {"end_rise_st": spoken.get("a_rise", -1.0), "start_above_anchor_st": spoken.get("a_start", 0.5)},
    }
    return [{"take_id": f"{session}-{kind}", "session_id": session, "captured_on": day.isoformat(), "kind": kind,
             "language": (check.take_for(kind) or {}).get("language"), "status": "usable",
             "stored_at": _stamp(day, minute, hour), "record": {"pronunciation": blocks[kind]} if kind in blocks else {}}
            for minute, kind in enumerate(check.kinds_for(language))]


def _throat(rows: list[dict], answer: str = "easy") -> dict:
    return {"session_id": rows[0]["session_id"], "throat": answer}


def _view(record: dict, rows=(), answers=(), today: date = OPEN, training: dict = TRAINING_DONE) -> dict:
    return vl.view(record, list(rows), list(answers), training, today)


def _climb(record: dict, rows=(), answers=()) -> dict:
    return vl.climb(record, list(rows), list(answers), OPEN.isoformat())


def _grade_1_passed() -> list[dict]:
    return [_own(_day(n), 1) for n in range(3)]


# ── the grades ─────────────────────────────────────────────────────────────────────────────

def test_the_voice_apps_eight_grades_in_its_order():
    assert [g.title for g in lc.GRADES] == [
        "Home base", "Lips round, tongue stays", "Pure vowels", "Return to base", "Nasal vowels forward",
        "Light R", "Melody from the anchor", "Carryover"]
    assert [g.number for g in lc.GRADES] == list(range(1, 9))
    assert {g.number for g in lc.GRADES if g.test == lc.TEST_SELF} == {1, 4, 5, 6}
    assert {g.number: g.test for g in lc.GRADES if g.test != lc.TEST_SELF} == {
        2: lc.TEST_CHECK, 3: lc.TEST_CHECK, 7: lc.TEST_CHECK, 8: lc.TEST_OWN}
    assert lc.PASS_DAYS == 3 and lc.TECHNIQUE_ANSWERS == ("yes", "partly", "not_yet")
    assert lc.EASE_ANSWERS == check.THROAT_ANSWERS
    assert "health-voice-training" in lc.SOURCE


def test_the_lines_are_the_voice_apps_starting_values():
    assert (lc.LIPS_MIN_RETENTION, lc.LIPS_MAX_RETENTION) == (0.70, 0.93)
    assert lc.VOWELS_MAX_DRIFT_BARK == 0.6
    assert (lc.QUESTION_MIN_RISE_ST, lc.ANSWER_MAX_RISE_ST, lc.MAX_START_ABOVE_ANCHOR_ST) == (2.0, 1.0, 3.0)
    assert (lc.CARRYOVER_CPPS_MARGIN_DB, lc.CARRYOVER_MAX_PITCH_ABOVE_ENGLISH_ST) == (0.5, 1.5)


def test_every_grade_names_library_cards_that_exist():
    for grade in lc.GRADES:
        assert grade.card_ids and all(card in tc.CARD_BY_ID for card in grade.card_ids), grade.id


def test_a_grade_that_can_be_his_own_answer_reads_a_text_and_asks_its_question():
    """Grades 1, 4, 5 and 6 always; 2 and 3 when the contrast cannot hear them. 7 and 8 never."""
    for grade in lc.GRADES:
        if grade.number in (7, 8):
            assert grade.prompt is grade.text is grade.self_check is None, grade.id
            continue
        assert re.search(r"\b(sit|stand)\b", grade.prompt, re.IGNORECASE), grade.id
        assert grade.text and grade.text_language == "fr" and grade.self_check.endswith("?"), grade.id
        assert "whisper" not in grade.prompt.lower(), grade.id
        assert not re.search(r"[äöüß]", grade.text + grade.prompt + grade.self_check), grade.id
    assert {g.number for g in lc.GRADES if g.contrast} == {2, 3}


def _words(text: str) -> set[str]:
    return set(re.findall(r"\w+", text.lower()))


def test_no_test_of_his_own_answer_says_a_take_of_the_check():
    """The rule of the practice cards (tests/test_voice_training.py): the check measures the voice,
    not practice of its own words."""
    takes = {t["kind"]: t["text"] for t in check.takes_for("fr")}
    eight = _words(takes["words_fr"])
    for grade in lc.GRADES:
        if grade.text is None:
            continue
        said = _words(grade.text + " " + grade.prompt)
        assert not said & eight, grade.id
        assert not {"si", "su"} <= said, grade.id
        assert takes["question_fr"] not in grade.text and takes["answer_fr"] not in grade.text, grade.id


def test_the_contrast_says_each_pair_his_english_way_then_his_french_way():
    kinds = [t["kind"] for t in lc.CONTRAST_TAKES]
    assert kinds == ["contrast_glide_en", "contrast_glide_fr", "contrast_words_en", "contrast_words_fr"]
    assert [t["measure_as"] for t in lc.CONTRAST_TAKES] == [check.TASK_GLIDE] * 2 + [check.TASK_WORDS] * 2
    by_kind = {t["kind"]: t for t in lc.CONTRAST_TAKES}
    for kind in ("glide_fr", "words_fr"):
        french, theirs = by_kind[f"contrast_{kind}"], check.take_for(kind)
        assert (french["text"], french["task"], french["items"]) == (theirs["text"], theirs["task"], theirs["items"])
    english = by_kind["contrast_words_en"]["text"].split(" · ")
    french = by_kind["contrast_words_fr"]["text"].split(" · ")
    sound = {"q": "k", "c": "s"}
    assert len(english) == len(french) == by_kind["contrast_words_en"]["items"] == 8
    assert [w[0].lower() for w in english] == [sound.get(w[0], w[0]) for w in french], "the same first consonants"
    assert {t["language"] for t in lc.CONTRAST_TAKES} == {"en", "fr"}


def test_grade_8_reads_the_same_paragraph_in_french_then_in_english():
    assert [t["kind"] for t in lc.CARRYOVER_TAKES] == ["carryover_fr", "carryover_en"]
    assert [t["text"] for t in lc.CARRYOVER_TAKES] == [tc.FRENCH_PRACTICE, tc.ENGLISH_PRACTICE]
    assert all(t["measure_as"] == check.TASK_READING for t in lc.CARRYOVER_TAKES)


def test_no_ladder_take_is_a_check_take():
    for test, takes in lc.TESTS.items():
        for take in takes:
            assert check.take_for(take["kind"]) is None, take["kind"]
            assert lc.take_for(take["kind"]) is take and lc.test_of(take["kind"]) == test
    assert lc.take_for("glide_fr") is None and lc.test_of("room") is None


# ── the lines ──────────────────────────────────────────────────────────────────────────────

def _passed(lines: list[dict]) -> list[bool]:
    return [line["passed"] for line in lines]


def test_grade_2_needs_the_tongue_forward_and_the_lips_rounded():
    assert _passed(vl.judge_lips(0.82)) == [True, True]
    assert _passed(vl.judge_lips(0.36)) == [False, True], "an English 'oo': the tongue pulled back"
    assert _passed(vl.judge_lips(1.0)) == [True, False], "an 'i' held all the way: no rounding"
    assert _passed(vl.judge_lips(None)) == [False, False]


def test_grade_3_needs_the_vowels_held():
    assert _passed(vl.judge_vowels(0.15)) == [True] and _passed(vl.judge_vowels(1.0)) == [False]
    assert _passed(vl.judge_vowels(None)) == [False]


def test_grade_7_needs_a_rising_question_a_settling_answer_and_a_start_from_the_hum():
    assert _passed(vl.judge_melody(3.0, -1.0, 1.0)) == [True, True, True]
    assert _passed(vl.judge_melody(0.5, -1.0, 1.0)) == [False, True, True], "a flat question"
    assert _passed(vl.judge_melody(3.0, 2.0, 1.0)) == [True, False, True], "an answer that rose"
    assert _passed(vl.judge_melody(3.0, -1.0, 4.0)) == [True, True, False], "a lifted start"
    assert _passed(vl.judge_melody(3.0, -1.0, None)) == [True, True, False], "no 'mm-hmm' to start from"


def test_grade_8_needs_the_french_to_keep_the_englishs_quality_and_pitch():
    english = {"cpps_db": 12.0, "pitch_median_hz": 110.0}
    assert _passed(vl.judge_carryover({"cpps_db": 11.7, "pitch_median_hz": 115.0}, english)) == [True, True]
    assert _passed(vl.judge_carryover({"cpps_db": 11.0, "pitch_median_hz": 110.0}, english)) == [False, True]
    assert _passed(vl.judge_carryover({"cpps_db": 12.0, "pitch_median_hz": 125.0}, english)) == [True, False]
    assert _passed(vl.judge_carryover({}, english)) == [False, False]


# ── the contrast ───────────────────────────────────────────────────────────────────────────

def test_the_contrast_hears_his_difference_when_his_english_fails_and_his_french_passes():
    contrast = vl.contrast_state(_record(takes=_contrast()))
    assert contrast["done_on"] == OPEN.isoformat()
    assert contrast["grades"] == {2: {"heard": True, "english": 0.40, "french": 0.82},
                                  3: {"heard": True, "english": 1.0, "french": 0.2}}
    assert vl.grade_tests(contrast) == {g.number: g.test for g in lc.GRADES}


def test_a_grade_the_contrast_cannot_hear_is_his_own_answer():
    """A fronted English 'oo' (many accents) passes grade 2's line; a French list that glided
    fails grade 3's. Either way the app has not shown it tells the two apart on his voice."""
    tests = vl.grade_tests(vl.contrast_state(_record(takes=_contrast(glide=(0.75, 0.84), drift=(1.0, 0.7)))))
    assert tests[2] == tests[3] == lc.TEST_SELF and tests[7] == lc.TEST_CHECK and tests[8] == lc.TEST_OWN


def test_the_contrast_is_frozen_on_the_day_it_was_finished():
    takes = _contrast() + [
        _ladder_take("contrast_glide_en", OPEN, {"f2_retention": 0.30}, minute=40),          # again, same day
        _ladder_take("contrast_words_fr", _day(1), {"median_drift_bark": 0.9}, minute=5),   # a later day
    ]
    contrast = vl.contrast_state(_record(takes=takes))
    assert contrast["grades"][2]["english"] == 0.30, "recorded again on the day: the newest counts"
    assert contrast["grades"][3]["french"] == 0.2, "a take on a later day changes nothing"


def test_an_unfinished_contrast_has_no_verdict():
    contrast = vl.contrast_state(_record(takes=_contrast()[:3]))
    assert contrast["done_on"] is None and contrast["grades"] == {} and len(contrast["newest"]) == 3


# ── where he stands ────────────────────────────────────────────────────────────────────────

def test_the_ladder_waits_for_the_plan():
    body = _view(vl.empty_record(), training=TRAINING_ON)
    assert body["stage"] == "locked" and body["current"] is None and body["opened_on"] is None
    assert [g["status"] for g in body["grades"]] == ["locked"] * 8 and len(body["grades"]) == 8
    assert body["version"] == lc.LADDER_VERSION and body["pass_days"] == 3


def test_after_the_plan_the_contrast_comes_first():
    body = _view(vl.empty_record())
    assert body["stage"] == "contrast" and body["opened_on"] == OPEN.isoformat()
    assert body["contrast"] == {"done": False, "done_on": None, "recorded": 0, "needed": 4, "grades": []}
    assert _view(_record(takes=_contrast()[:2]))["contrast"]["recorded"] == 2
    assert _view(vl.empty_record(), today=OPEN - timedelta(days=1))["stage"] == "locked"


def test_grade_1_passes_on_three_days_with_yes_and_easy_and_grade_2_opens_the_next_day():
    attempts = [_own(_day(0), 1), _own(_day(1), 1, technique="partly"), _own(_day(2), 1, ease="slightly_tight"),
                _own(_day(3), 1), _own(_day(4), 1)]
    record = _record(takes=_contrast(), attempts=attempts)
    climbed = _climb(record)
    assert [a["passed"] for a in climbed["attempts"]] == [True, False, False, True, True]
    assert climbed["passing"][1] == [_day(n).isoformat() for n in (0, 3, 4)] and climbed["grade"] == 2

    body = _view(record, today=_day(4))
    assert body["stage"] == "grade" and body["current"]["number"] == 2 and body["tested_today"]
    assert body["today"]["grade"] == 1 and body["today"]["passed"]
    assert [g["status"] for g in body["grades"]][:3] == ["passed", "current", "locked"]
    assert body["grades"][0]["passing_days"] == 3


def test_one_test_a_day_whatever_the_grade():
    """Two answers on one day: the first is the day's test, the second counts for nothing."""
    attempts = [_own(_day(0), 1, technique="partly"), _own(_day(0), 1, n=1)]
    climbed = _climb(_record(takes=_contrast(), attempts=attempts))
    assert [a["passed"] for a in climbed["attempts"]] == [False] and climbed["passing"][1] == []


def test_a_measured_grade_moves_only_on_a_french_check_day_with_its_throat_easy():
    rows, answers = [], []
    for n in (3, 5, 7):
        french = _check_rows(_day(n), "fr")
        rows += french
        answers.append(_throat(french))
        rows += _check_rows(_day(n + 1), "en")        # English days: no test of grade 2
    climbed = _climb(_record(takes=_contrast(), attempts=_grade_1_passed()), rows, answers)
    assert [(a["grade"], a["date"]) for a in climbed["attempts"]][3:] == [
        (2, _day(3).isoformat()), (2, _day(5).isoformat()), (2, _day(7).isoformat())]
    assert climbed["grade"] == 3 and climbed["attempts"][3]["source"] == lc.TEST_CHECK


def test_a_check_without_its_throat_answer_does_not_pass_and_a_later_answer_counts_on_its_day():
    french = _check_rows(_day(3), "fr")
    record = _record(takes=_contrast(), attempts=_grade_1_passed())
    unanswered = _climb(record, french)["attempts"][-1]
    assert not unanswered["passed"] and unanswered["ease"] is None
    assert _view(record, french, today=_day(3))["today"]["lines"][-1] == {"key": "throat_unanswered", "passed": False}
    answered = _climb(record, french, [_throat(french)])["attempts"][-1]
    assert answered["passed"] and answered["date"] == _day(3).isoformat()
    tight = _climb(record, french, [_throat(french, "slightly_tight")])["attempts"][-1]
    assert not tight["passed"], "a test on which the throat tightened never counts"


def test_a_check_whose_u_pulled_back_does_not_pass_grade_2():
    french = _check_rows(_day(3), "fr", retention=0.45)
    attempt = _climb(_record(takes=_contrast(), attempts=_grade_1_passed()), french, [_throat(french)])["attempts"][-1]
    assert not attempt["passed"] and _passed(attempt["lines"]) == [False, True]


def test_the_days_first_complete_french_check_is_its_test():
    early = _check_rows(_day(3), "fr", retention=0.45, hour=7)
    late = _check_rows(_day(3), "fr", hour=19)
    climbed = _climb(_record(takes=_contrast(), attempts=_grade_1_passed()), early + late,
                     [_throat(early), _throat(late)])
    assert len(climbed["attempts"]) == 4 and not climbed["attempts"][-1]["passed"]


def test_grade_3_falls_back_to_his_own_answer_when_the_contrast_could_not_hear_it():
    attempts = _grade_1_passed() + [_own(_day(4), 3)]
    rows, answers = [], []
    for n in (5, 6, 7):
        french = _check_rows(_day(n), "fr")
        rows, answers = rows + french, answers + [_throat(french)]
    record = _record(takes=_contrast(drift=(1.0, 0.7)), attempts=attempts)
    climbed = _climb(record, rows, answers)
    assert climbed["tests"][3] == lc.TEST_SELF and climbed["grade"] == 3
    body = _view(record, rows, answers, today=_day(8))
    assert body["current"]["test"] == lc.TEST_SELF and body["current"]["text"] == tc.FRENCH_DRILLS["pure_vowels"]
    assert body["contrast"]["grades"] == [{"number": 2, "heard": True}, {"number": 3, "heard": False}]


def _through_grade(last: int) -> tuple[list[dict], list[dict], list[dict]]:
    """Every grade up to `last` passed, each on three days of its own (made up)."""
    attempts, rows, answers = [], [], []
    day = 0
    for grade in range(1, last + 1):
        for _ in range(3):
            if grade in (1, 4, 5, 6):
                attempts.append(_own(_day(day), grade))
            elif grade in (2, 3, 7):
                french = _check_rows(_day(day), "fr")
                rows, answers = rows + french, answers + [_throat(french)]
            day += 1
    return attempts, rows, answers


def test_melody_is_judged_on_the_checks_question_and_answer():
    attempts, rows, answers = _through_grade(6)
    day = _day(20)
    flat = _check_rows(day, "fr", q_rise=0.5, a_start=4.0)
    climbed = _climb(_record(takes=_contrast(), attempts=attempts), rows + flat, answers + [_throat(flat)])
    assert climbed["grade"] == 7
    assert _passed(climbed["attempts"][-1]["lines"]) == [False, True, False]


def _carryover(day: date, *, cpps_fr: float = 11.8, test_id: str | None = None, both: bool = True) -> list[dict]:
    test_id = test_id or f"carry-{day.isoformat()}"
    takes = [_ladder_take("carryover_fr", day, {"cpps_db": cpps_fr, "pitch_median_hz": 112.0}, minute=10, test_id=test_id)]
    if both:
        takes.append(_ladder_take("carryover_en", day, {"cpps_db": 12.0, "pitch_median_hz": 110.0}, minute=11,
                                  test_id=test_id))
    return takes


def test_grade_8_is_its_own_test_of_both_readings_and_then_the_ladder_is_complete():
    attempts, rows, answers = _through_grade(7)
    takes = _contrast()
    ladder_answers = []
    for n in (30, 31, 32):
        takes += _carryover(_day(n))
        ladder_answers.append({"test_id": f"carry-{_day(n).isoformat()}", "throat": "easy",
                               "stored_at": _stamp(_day(n), 20)})
    takes += _carryover(_day(29), both=False)                    # one reading only: no test
    record = _record(takes=takes, attempts=attempts, answers=ladder_answers)
    climbed = _climb(record, rows, answers)
    assert [a["source"] for a in climbed["attempts"][-3:]] == [lc.TEST_OWN] * 3
    assert climbed["grade"] == 9
    body = _view(record, rows, answers, today=_day(33))
    assert body["stage"] == "complete" and body["current"] is None
    assert [g["status"] for g in body["grades"]] == ["passed"] * 8


def test_grade_8_does_not_pass_when_french_costs_voice_quality():
    attempts, rows, answers = _through_grade(7)
    takes = _contrast() + _carryover(_day(30), cpps_fr=10.5)
    record = _record(takes=takes, attempts=attempts,
                     answers=[{"test_id": f"carry-{_day(30).isoformat()}", "throat": "easy", "stored_at": _stamp(_day(30))}])
    attempt = _climb(record, rows, answers)["attempts"][-1]
    assert attempt["grade"] == 8 and not attempt["passed"] and _passed(attempt["lines"]) == [False, True]


def test_a_grade_never_goes_down():
    attempts = _grade_1_passed() + [_own(_day(n), 1, technique="not_yet") for n in range(3, 8)]
    climbed = _climb(_record(takes=_contrast(), attempts=attempts))
    assert climbed["grade"] == 2 and len(climbed["attempts"]) == 3, "grade 1's later answers count for nothing"


def test_the_current_grade_says_how_it_is_tested_today():
    record = _record(takes=_contrast(), attempts=_grade_1_passed())
    english_day = _view(record, _check_rows(_day(3), "fr"), today=_day(4))
    assert english_day["current"]["check_language_today"] == "English"
    assert english_day["current"]["prompt"] is None and english_day["current"]["text"] is None
    assert english_day["current"]["card_ids"] == list(lc.GRADE_BY_NUMBER[2].card_ids)
    own = _view(_record(takes=_contrast()), today=_day(0))["current"]
    assert own["test"] == lc.TEST_SELF and own["self_check"] == lc.GRADE_BY_NUMBER[1].self_check
    assert own["check_language_today"] is None and not _view(_record(takes=_contrast()))["tested_today"]


def test_todays_test_is_shown_in_words_never_in_figures():
    record = _record(takes=_contrast(), attempts=[_own(OPEN, 1, technique="partly")])
    today = _view(record)["today"]
    assert today == {"date": OPEN.isoformat(), "grade": 1, "passed": False, "source": lc.TEST_SELF,
                     "lines": [{"key": "technique_partly", "passed": False}, {"key": "throat_easy", "passed": True}]}


# ── what the phone sends ───────────────────────────────────────────────────────────────────

class FakeRepo:
    """The few reads and writes the ladder makes, in memory."""

    def __init__(self, rows=(), answers=()):
        self.config: dict[str, str] = {}
        self.rows = list(rows)
        self.answers = list(answers)
        self.kept: dict[str, bytes] = {}
        self.writes = 0

    def get_config_value(self, key):
        return self.config.get(key)

    def set_config(self, key, value, today):
        self.config[key] = value
        self.writes += 1

    def get_voice_takes(self):
        return self.rows

    def get_voice_check_answers(self):
        return self.answers

    def keep_voice_audio(self, name, data):
        self.kept[name] = data


@pytest.fixture
def plan_done(monkeypatch):
    monkeypatch.setattr(vl.vt, "view", lambda record, rows, today: TRAINING_DONE)


def _save(repo, grade=1, technique="yes", ease="easy", entry="ATTEMPT0001", today=OPEN):
    return vl.save_attempt(repo, today=today, now=NOW, entry_id=entry, grade=grade, technique=technique,
                           ease=ease, at=None)


def test_nothing_is_taken_before_the_ladder_opens(monkeypatch):
    monkeypatch.setattr(vl.vt, "view", lambda record, rows, today: TRAINING_ON)
    with pytest.raises(vl.LadderRefused, match="ladder_not_open"):
        _save(FakeRepo())


def test_his_own_answer_waits_for_the_contrast(plan_done):
    with pytest.raises(vl.LadderRefused, match="contrast_first"):
        _save(FakeRepo())


def test_an_answer_sent_twice_is_stored_once_in_one_config_row(plan_done):
    repo = FakeRepo()
    repo.config[vl.LADDER_KEY] = json.dumps(_record(takes=_contrast()))
    first, again = _save(repo), _save(repo)
    assert first["already_stored"] is False and again["already_stored"] is True
    assert list(repo.config) == [vl.LADDER_KEY]
    stored = json.loads(repo.config[vl.LADDER_KEY])["attempts"]
    assert [(a["grade"], a["technique"], a["ease"], a["version"]) for a in stored] == [(1, "yes", "easy", lc.LADDER_VERSION)]
    assert _view(json.loads(repo.config[vl.LADDER_KEY]))["tested_today"]


@pytest.mark.parametrize("kwargs,code", [
    ({"grade": 2}, "not_this_grade"),
    ({"technique": "maybe"}, "unknown_answer"),
    ({"ease": "fine"}, "unknown_answer"),
])
def test_a_wrong_answer_is_refused(plan_done, kwargs, code):
    repo = FakeRepo()
    repo.config[vl.LADDER_KEY] = json.dumps(_record(takes=_contrast()))
    with pytest.raises(vl.LadderRefused, match=code):
        _save(repo, **kwargs)


def test_a_second_test_on_one_day_and_an_answer_on_a_measured_grade_are_refused(plan_done):
    repo = FakeRepo()
    repo.config[vl.LADDER_KEY] = json.dumps(_record(takes=_contrast(), attempts=[_own(OPEN, 1, technique="partly")]))
    with pytest.raises(vl.LadderRefused, match="tested_today"):
        _save(repo)
    repo.config[vl.LADDER_KEY] = json.dumps(_record(takes=_contrast(), attempts=_grade_1_passed()))
    with pytest.raises(vl.LadderRefused, match="measured_grade"):
        _save(repo, grade=2, today=_day(5))


def test_grade_8s_throat_answer_needs_its_test_and_a_later_one_replaces_the_first(plan_done):
    repo = FakeRepo()
    repo.config[vl.LADDER_KEY] = json.dumps(_record(takes=_contrast() + _carryover(_day(30))))
    with pytest.raises(vl.LadderRefused, match="unknown_test"):
        vl.answer_test(repo, today=_day(30), now=NOW, test_id="carry-none", throat="easy", answered_at=None)
    for throat in ("slightly_tight", "easy"):
        vl.answer_test(repo, today=_day(30), now=NOW, test_id=f"carry-{_day(30).isoformat()}", throat=throat,
                       answered_at=None)
    answers = json.loads(repo.config[vl.LADDER_KEY])["answers"]
    assert [a["throat"] for a in answers] == ["easy"]
    with pytest.raises(vl.LadderRefused, match="unknown_answer"):
        vl.answer_test(repo, today=_day(30), now=NOW, test_id=f"carry-{_day(30).isoformat()}", throat="ok",
                       answered_at=None)


def _take(repo, kind, *, today=OPEN, test_id="TESTCONTRAST01", take_id=None):
    return vl.submit_take(repo, today=today, now=NOW, test_id=test_id, take_id=take_id or f"TAKE-{kind}",
                          kind=kind, captured_at=None, capture=None, audio_wav_base64="")


def test_a_ladder_take_is_refused_when_wrong_in_itself(plan_done, monkeypatch):
    repo = FakeRepo()
    with pytest.raises(vl.LadderRefused, match="unknown_take_kind"):
        _take(repo, "glide_fr")
    repo.config[vl.LADDER_KEY] = json.dumps(_record(takes=_contrast()))
    with pytest.raises(vl.LadderRefused, match="contrast_done"):
        _take(repo, "contrast_glide_en", today=_day(1))
    with pytest.raises(vl.LadderRefused, match="not_this_grade"):
        _take(repo, "carryover_fr", test_id="TESTCARRY0001")
    monkeypatch.setattr(vl.vt, "view", lambda record, rows, today: TRAINING_ON)
    with pytest.raises(vl.LadderRefused, match="ladder_not_open"):
        _take(FakeRepo(), "contrast_glide_en")


def test_a_ladder_recording_is_asked_for_in_the_checks_own_shape(plan_done):
    repo = FakeRepo()
    body = vl.recording_state(repo, OPEN, "contrast")
    assert [t["kind"] for t in body["takes"]] == [t["kind"] for t in lc.CONTRAST_TAKES]
    assert body["session_id"] is None and not body["done"] and body["throat"] is None
    assert body["distance"] == check.DISTANCE and body["content_version"] == lc.LADDER_VERSION
    repo.config[vl.LADDER_KEY] = json.dumps(_record(takes=_contrast()[:2]))
    body = vl.recording_state(repo, OPEN, "contrast")
    assert body["session_id"] == f"test-{OPEN.isoformat()}" and [t["status"] for t in body["takes"]] == [
        "usable", "usable", "to_record", "to_record"]
    repo.config[vl.LADDER_KEY] = json.dumps(_record(takes=_contrast() + _carryover(_day(30))))
    body = vl.recording_state(repo, _day(30), "carryover")
    assert body["done"] and body["session_id"] is None
    assert body["throat"] == {"session_id": f"carry-{_day(30).isoformat()}", "answer": None}
    with pytest.raises(vl.LadderRefused, match="unknown_test"):
        vl.recording_state(repo, OPEN, "melody")


def test_the_ladder_is_never_training_load():
    import ast
    import inspect
    tree = ast.parse(inspect.getsource(vl))
    called = {node.func.attr for node in ast.walk(tree)
              if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)}
    assert not {name for name in called if "session" in name and name.startswith("save")}
    assert "save_voice_take" not in called, "a ladder take is never a check take"
    assert vt.BLOCK_KEY != vl.LADDER_KEY
