"""The voice training: the voice app's 10-day plan, in Health (2026-12-02).

The owner, of the voice app's Training tab: "it is actual training, currently we only have the
recording part added"; to the plan of that day: "All else is as recommended", and "Im limited to
only one Supabase table so I cant create another".

What it pins:

- the cards and the ten days come over as the voice app has them (43 cards, 21 in the plan, the
  same budget, the same day shape), with English texts in place of the German ones and no back
  or dizziness lines;
- where he stands: his own range first, then the VHI-10, then "Is your voice worse today?", then
  the plan day by day, then the VHI-10 after day 10;
- a plan day counts on one date, with its check, every card and a date after the day before;
  a day left half done starts again; a missed day costs nothing; a skip counts and is stored
  as a skip;
- the saves: an entry sent twice is stored once, a wrong request is refused, the record is one
  config row, and nothing is training load.
"""

from __future__ import annotations

import json
import re
from datetime import date, datetime, timedelta

import pytest

from services import voice_session as vs
from services import voice_training as vt
from services.voice import check_content as check
from services.voice import training_content as tc

START = date(2026, 12, 14)


# ── the cards and the plan ─────────────────────────────────────────────────────────────────

def test_the_voice_apps_43_cards_and_ten_days_come_over():
    assert len(tc.CARDS) == 43 and len(tc.CARD_BY_ID) == 43
    planned = {card for day in tc.PLAN for card in day}
    assert tc.PLAN_DAYS == 10 and len(planned) == 21 and planned <= set(tc.CARD_BY_ID)
    # The voice app's own countdowns, day by day (its training table).
    assert [sum(tc.CARD_BY_ID[c].seconds for c in day) for day in tc.PLAN] == [
        345, 405, 525, 585, 585, 585, 585, 645, 585, 585]


def test_each_day_fits_the_voice_apps_15_minutes():
    """At most 15 minutes, its recording's 2 minutes included, on each card's longest time."""
    budgets = [tc.RECORDING_BUDGET_MINUTES + sum(tc.CARD_BY_ID[c].budget_minutes for c in day)
               for day in tc.PLAN]
    assert budgets == [8, 9, 11, 12, 12, 13, 12, 13, 13, 12]
    assert max(budgets) <= tc.DAY_BUDGET_MINUTES


def test_the_days_keep_the_voice_apps_shape():
    for number, day in enumerate(tc.PLAN, start=1):
        assert day[-1] == tc.COOL_DOWN, number
        assert tc.COOL_DOWN not in day[:-1]
        first = day[1] if number == 1 else day[0]
        assert first in tc.RELEASE, f"day {number} opens with a release"
    assert tc.PLAN[0][0] == "supported_voice_reset"
    easy = [n for n, day in enumerate(tc.PLAN, start=1) if set(day) & tc.EASY_VOICE]
    assert easy == [2, 4, 5, 6, 7, 8, 9, 10], "easy-voice work on 8 days, never days 1 or 3"
    carry = [n for n, day in enumerate(tc.PLAN, start=1) if set(day) & tc.CARRYOVER]
    assert carry == list(range(3, 11))
    french = [[c for c in day if tc.CARD_BY_ID[c].group == "French"] for day in tc.PLAN]
    assert all(not cards for cards in french[:5]), "no French before day 6"
    assert [cards[0] for cards in french[5:]] == list(tc.FRENCH_DAYS)
    assert [len([c for c in cards if c in tc.FRENCH_DAYS]) for cards in french[5:]] == [1] * 5
    pulmo = [n for n, day in enumerate(tc.PLAN, start=1)
             if any(tc.CARD_BY_ID[c].device == tc.PULMO_TRAIN for c in day)]
    assert pulmo == [6, 8, 9]
    assert all(tc.CARD_BY_ID[c].device is None for day in tc.PLAN[:3] for c in day)


def test_no_card_reads_german():
    """German is set aside (2026-12-01); the general cards read English, the French cards French."""
    for card in tc.CARDS:
        words = " ".join((*card.steps, card.text or ""))
        assert not re.search(r"[äöüßÄÖÜ]", words), card.id
        if card.text is None:
            assert card.text_language is None, card.id
            continue
        if card.group == "French":
            assert card.text_language == "fr", card.id
        else:
            assert card.text_language == "en", card.id
            assert card.text in (tc.ENGLISH_PRACTICE, tc.ENGLISH_EASY_ONSET) or tc.ENGLISH_PRACTICE.startswith(card.text)
    assert tc.CARD_BY_ID["easy_onset_h_bridge"].text == tc.ENGLISH_EASY_ONSET
    assert tc.CARD_BY_ID["cooldown_carryover"].text == tc.ENGLISH_PRACTICE


def test_practice_never_rehearses_the_checks_reading():
    for code in check.CHECK_LANGUAGES:
        reading = check.READINGS[code]["text"]
        for card in tc.CARDS:
            assert card.text is None or card.text not in reading, card.id
        assert tc.ENGLISH_PRACTICE not in reading and tc.FRENCH_PRACTICE not in reading


def _runs_of_three(text: str) -> set[tuple[str, ...]]:
    """Every three words in a row of a text, lower-case and without punctuation."""
    words = re.findall(r"\w+", text.lower())
    return {tuple(words[i:i + 3]) for i in range(len(words) - 2)}


def _check_texts() -> tuple[dict[str, str], list[str], set[str]]:
    """The French check's takes by kind, the sentences it records and its eight words."""
    takes = {take["kind"]: take["text"] for take in check.takes_for("fr")}
    sentences = [takes["question_fr"], takes["answer_fr"],
                 *(check.READINGS[code]["text"] for code in check.CHECK_LANGUAGES)]
    return takes, sentences, set(re.findall(r"\w+", takes["words_fr"].lower()))


def _rehearsed(text: str, steps: tuple[str, ...] = ()) -> list[str]:
    """What of the check a card would have him say: three words in a row of a sentence it records
    (in the card's text), or one of its eight French words or its "si" to "su" (in the text or in
    the steps, which name words to say)."""
    _, sentences, eight = _check_texts()
    found = [sentence for sentence in sentences if _runs_of_three(text) & _runs_of_three(sentence)]
    words = set(re.findall(r"\w+", " ".join((*steps, text)).lower()))
    found += sorted(words & eight)
    if {"si", "su"} <= words:
        found.append("si → su")
    return found


def test_no_card_rehearses_a_take_of_the_check():
    """The owner, 2026-12-02, of day 10's melody card, which read the check's own question and
    answer: "Give the melody card a different pair"; then, of the two library drills that held the
    check's French words and its "si → su": "Yes, change them". So no card has him say a text the
    check records, and the check measures the voice, not practice of its own words. The check's
    "mm-hmm" is left out on purpose: it is the easy pitch the cards teach, not a text."""
    takes, _, eight = _check_texts()
    assert len(eight) == 8 and "si → su" in takes["glide_fr"]
    for card in tc.CARDS:
        found = _rehearsed(card.text or "", card.steps)
        assert not found, (card.id, found)


def test_the_voice_apps_texts_fail_the_rule():
    """The rule above is not empty: the voice app's melody pair and its two ladder drills fail it."""
    takes, _, _ = _check_texts()
    found = _rehearsed("Tu viens avec nous demain matin\u00a0? Oui, je viens avec vous demain matin.")
    assert takes["question_fr"] in found and takes["answer_fr"] in found
    assert _rehearsed("si → su · vie → vu · mi → mu · fée → feu · ces → ceux") == ["ces", "fée", "si → su"]
    assert _rehearsed("peau · thé · faux · quai — beau · mai · mot · café · côté") == ["faux", "peau", "quai", "thé"]


def test_the_melody_card_reads_a_question_then_the_same_words_as_an_answer():
    """Only the melody changes between the two, and the "?" never starts a line on the phone."""
    card = tc.CARD_BY_ID["french_intonation_range"]
    assert card.text == tc.FRENCH_SENTENCES["melody"] and card.text_language == "fr"
    question, answer = card.text.split("\u00a0? ")
    assert answer == f"{question}." and " ?" not in card.text


def test_the_ladder_drills_name_only_their_own_words_in_their_steps():
    """The words a drill's steps tell him to say are words of its own list."""
    rounding = tc.CARD_BY_ID["french_lips_round_tongue_stays"]
    assert "vie → vu" in rounding.text and "'vie'" in rounding.steps[0] and "'vu'" in rounding.steps[1]
    pure = tc.CARD_BY_ID["french_pure_vowels"]
    assert {"beau", "nez"} <= set(re.findall(r"\w+", pure.text))
    assert "'beau'" in pure.steps[1] and "'nez'" in pure.steps[1]


def test_every_card_has_four_steps_a_place_to_be_and_a_countdown():
    for card in tc.CARDS:
        assert len(card.steps) == 4 and all(s.strip() for s in card.steps), card.id
        assert re.search(r"\b(sit|stand|lie)\b", card.steps[0], re.IGNORECASE), card.id
        assert 30 <= card.seconds <= 300 and card.budget_minutes * 60 >= card.seconds, card.id
        assert card.group in tc.GROUPS, card.id


#: Words a card must not use: the back and dizziness lines (Key Rule 24; the lightheadedness
#: caution is not true for him), terms standing in for plain words, and code.
_BANNED = ("back symptom", "back comfort", "back discomfort", "back becomes", "back pain",
           "dizz", "lightheaded", "phonat", "sovt", "laryngeal", "pharyngeal", "glottal", "/i/", "/v/",
           "&mdash;", "&", "doesn't matter", "does not matter", "either is fine", "whichever")


def test_card_words_follow_the_screen_rules():
    for card in tc.CARDS:
        words = " ".join((card.title, card.group, *card.steps)).lower()
        for banned in _BANNED:
            assert banned not in words.replace("neck & jaw", "neck and jaw").replace(
                "cool-down & carryover", "cool-down and carryover").replace(
                "pitch & pacing", "pitch and pacing"), (card.id, banned)
        assert not re.search(r"\b[a-z]+_[a-z_]+\b", words), (card.id, "a code name")
        assert "whisper the" not in words, card.id


def test_every_card_keeps_a_throat_stop_rule_or_an_easy_limit():
    """The signal this training is built around: stop while it is still easy."""
    for card in tc.CARDS:
        last = " ".join(card.steps).lower()
        assert any(word in last for word in ("stop", "ease off", "back off", "skip", "rest", "go back", "reset", "leave out", "never",
                                              "lighter", "shorter", "lighten", "compare")), card.id


def test_every_card_records_its_goal_and_reason():
    for card in tc.CARDS:
        assert card.goal.strip() and card.reason.strip(), card.id
    assert "health-voice-training" in tc.SOURCE


def test_the_library_lists_every_card_once_by_group():
    listed = [c for group in tc.library() for c in group["card_ids"]]
    assert sorted(listed) == sorted(tc.CARD_BY_ID) and len(listed) == 43
    assert [g["group"] for g in tc.library()] == list(tc.GROUPS)


def test_the_vhi10_has_ten_questions_scored_0_to_4():
    assert len(tc.VHI10_QUESTIONS) == 10 and len(tc.VHI10_CHOICES) == 5 and tc.VHI10_MAX == 40


# ── where he stands ────────────────────────────────────────────────────────────────────────

def _check(day: date, language: str, session: str | None = None, *, kinds=None) -> list[dict]:
    """The take rows of one check on `day`, made up: the engine's own row shape."""
    session = session or f"check-{language}-{day.isoformat()}"
    kinds = kinds or check.kinds_for(language)
    return [{"take_id": f"{session}-{kind}", "session_id": session, "captured_on": day.isoformat(),
             "kind": kind, "language": (check.take_for(kind) or {}).get("language"), "status": "usable",
             "stored_at": f"{day.isoformat()}T08:{minute:02d}:00+00:00", "record": {}}
            for minute, kind in enumerate(kinds)]


def _ranges(first: date = START - timedelta(days=12), days: int = 10) -> list[dict]:
    """Five English and five French check days, in turns, before START (`days` of them)."""
    rows = []
    for n in range(days):
        rows += _check(first + timedelta(days=n), "en" if n % 2 == 0 else "fr")
    return rows


def _record(*, before=True, start: date | None = START, cards=(), after=False) -> dict:
    record = vt.empty_record()
    if before:
        record["vhi10"].append({"id": "vhi-before", "date": "2026-12-13", "when": "before", "answers": [1] * 10,
                                "total": 10, "stored_at": "2026-12-13T08:00:00+00:00"})
    if start:
        record["readiness"].append({"id": "ready", "date": start.isoformat(), "answer": "not_worse",
                                    "stored_at": f"{start.isoformat()}T08:00:00+00:00"})
    for n, (day, number, card, outcome) in enumerate(cards):
        record["cards"].append({"id": f"card-{n}", "date": day.isoformat(), "plan_day": number, "card": card,
                                "outcome": outcome, "stored_at": f"{day.isoformat()}T09:{n % 60:02d}:00+00:00"})
    if after:
        record["vhi10"].append({"id": "vhi-after", "date": "2027-01-01", "when": "after", "answers": [0] * 10,
                                "total": 0, "stored_at": "2027-01-01T08:00:00+00:00"})
    return record


def _whole_day(day: date, number: int, outcome: str = "done") -> list[tuple]:
    return [(day, number, card, outcome) for card in tc.day_cards(number)]


def test_day_1_waits_for_his_own_range_in_both_languages():
    rows = _ranges(days=9)   # four French days
    body = vt.view(vt.empty_record(), rows, START)
    assert body["stage"] == "range" and body["day"] is None and body["library"] == []
    assert body["ranges"] == [{"language": "English", "code": "en", "days": 5, "needed": vs.BASELINE_DAYS},
                              {"language": "French", "code": "fr", "days": 4, "needed": vs.BASELINE_DAYS}]


def test_a_german_check_counts_toward_no_range_and_no_day():
    rows = _ranges() + _check(START, "de", kinds=(check.KIND_ROOM, check.KIND_VOWEL, "reading", "reading_carried"))
    assert START.isoformat() not in vs.check_days(rows)
    assert [r["days"] for r in vt.view(vt.empty_record(), rows, START)["ranges"]] == [5, 5]


def test_once_the_range_is_set_the_vhi10_then_the_readiness_question():
    rows = _ranges()
    assert vt.view(vt.empty_record(), rows, START)["stage"] == "vhi10_before"
    assert vt.view(vt.empty_record(), rows, START)["vhi10_due"] == "before"
    record = _record(start=None)
    body = vt.view(record, rows, START)
    assert body["stage"] == "readiness" and body["readiness_today"] is None and body["vhi10_due"] is None
    record["readiness"].append({"id": "worse", "date": START.isoformat(), "answer": "worse",
                                "stored_at": f"{START.isoformat()}T07:00:00+00:00"})
    assert vt.view(record, rows, START)["readiness_today"] == "worse"
    tomorrow = vt.view(record, rows, START + timedelta(days=1))
    assert tomorrow["stage"] == "readiness" and tomorrow["readiness_today"] is None, "asked again tomorrow"


def test_no_starts_day_1_that_day_with_the_check_first():
    body = vt.view(_record(), _ranges(), START)
    assert body["stage"] == "day" and body["started_on"] == START.isoformat() and body["days_done"] == 0
    day = body["day"]
    assert day["number"] == 1 and [i["kind"] for i in day["items"]] == ["check", "card", "card", "card"]
    assert [i["state"] for i in day["items"]] == ["next", "upcoming", "upcoming", "upcoming"]
    assert [i["card_id"] for i in day["items"][1:]] == list(tc.day_cards(1))
    assert len(body["library"]) == len(tc.GROUPS) and len(body["cards"]) == 43


def test_after_the_check_the_first_card_is_next():
    rows = _ranges() + _check(START, "en")
    items = vt.view(_record(), rows, START)["day"]["items"]
    assert [i["state"] for i in items] == ["done", "next", "upcoming", "upcoming"]
    items = vt.view(_record(cards=[(START, 1, "supported_voice_reset", "skipped")]), rows, START)["day"]["items"]
    assert [i["state"] for i in items] == ["done", "skipped", "next", "upcoming"]


def test_a_day_counts_with_its_check_and_every_card_on_one_date_and_the_next_opens_tomorrow():
    rows = _ranges() + _check(START, "en")
    record = _record(cards=_whole_day(START, 1))
    body = vt.view(record, rows, START)
    assert body["stage"] == "done_today" and body["days_done"] == 1 and body["day"] is None
    tomorrow = vt.view(record, rows, START + timedelta(days=1))
    assert tomorrow["stage"] == "day" and tomorrow["day"]["number"] == 2
    assert tomorrow["day"]["items"][0]["state"] == "next"


def test_a_french_check_counts_for_a_training_day_with_its_pronunciation_and_melody_takes():
    """The check page asks for all nine takes of a French check; a day counts on the whole
    check, so the French sounds the plan practises keep being measured."""
    core = (check.KIND_ROOM, check.KIND_VOWEL, check.reading_kind("fr", carried=False),
            check.reading_kind("fr", carried=True))
    assert START.isoformat() not in vs.check_days(_check(START, "fr", kinds=core))
    assert START.isoformat() in vs.check_days(_check(START, "fr"))
    assert len(check.kinds_for("fr")) > len(core)


def test_cards_without_the_days_check_do_not_count():
    body = vt.view(_record(cards=_whole_day(START, 1)), _ranges(), START)
    assert body["stage"] == "day" and body["days_done"] == 0
    assert [i["state"] for i in body["day"]["items"]] == ["next", "done", "done", "done"]


def test_a_day_left_half_done_starts_again_and_a_missed_day_costs_nothing():
    later = START + timedelta(days=3)
    rows = _ranges() + _check(START, "en") + _check(later, "fr")
    record = _record(cards=[(START, 1, "supported_voice_reset", "done")])
    body = vt.view(record, rows, later)
    assert body["day"]["number"] == 1, "the day waits"
    assert [i["state"] for i in body["day"]["items"]] == ["done", "next", "upcoming", "upcoming"], "started again"
    record = _record(cards=[(START, 1, "supported_voice_reset", "done"), *_whole_day(later, 1)])
    assert vt.view(record, rows, later)["stage"] == "done_today"


def test_two_days_on_one_date_count_as_one():
    rows = _ranges() + _check(START, "en")
    record = _record(cards=[*_whole_day(START, 1), *_whole_day(START, 2)])
    assert vt.completed_days(record, vs.check_days(rows), START.isoformat()) == [START.isoformat()]
    rows += _check(START + timedelta(days=1), "fr")
    record["cards"] += [{"id": f"late-{c}", "date": (START + timedelta(days=1)).isoformat(), "plan_day": 2,
                         "card": c, "outcome": "done", "stored_at": "2026-12-15T09:00:00+00:00"}
                        for c in tc.day_cards(2)]
    assert len(vt.completed_days(record, vs.check_days(rows), START.isoformat())) == 2


def test_after_day_10_the_vhi10_then_the_plan_stops():
    rows = list(_ranges())
    cards = []
    for n in range(10):
        day = START + timedelta(days=n)
        rows += _check(day, "en" if n % 2 == 0 else "fr")
        cards += _whole_day(day, n + 1, "skipped" if n == 4 else "done")
    last = START + timedelta(days=9)
    record = _record(cards=cards)
    assert vt.view(record, rows, last)["stage"] == "vhi10_after"
    assert vt.view(record, rows, last + timedelta(days=1))["vhi10_due"] == "after"
    done = vt.view(_record(cards=cards, after=True), rows, last + timedelta(days=1))
    assert done["stage"] == "complete" and done["days_done"] == 10
    assert done["vhi10"] == [{"when": "before", "date": "2026-12-13", "total": 10},
                             {"when": "after", "date": "2027-01-01", "total": 0}]


def test_a_day_takes_its_check_and_its_cards_with_the_reading_of_their_steps():
    assert vt.day_minutes(1, "en") == check.ABOUT_MINUTES["en"] + 7     # 5:45 + 1:00 of reading
    assert vt.day_minutes(8, "fr") == check.ABOUT_MINUTES["fr"] + 13    # 10:45 + 1:20
    rows = _ranges() + _check(START - timedelta(days=1), "en")
    day = vt.view(_record(), rows, START)["day"]
    assert day["check_language"] == "French", "today's check reads the language whose turn it is"


# ── the saves ──────────────────────────────────────────────────────────────────────────────

class FakeRepo:
    """The three things the voice training reads and writes; anything else is a failure."""

    def __init__(self, rows=None):
        self.rows = list(rows or [])
        self.config: dict[str, str] = {}
        self.writes = 0

    def get_voice_takes(self):
        return list(self.rows)

    def get_config_value(self, key):
        return self.config.get(key)

    def set_config(self, key, value, today=None):
        assert len(value) < 200_000
        self.config[key] = value
        self.writes += 1


NOW = datetime(2026, 12, 14, 8, 0)


def _ready(repo: FakeRepo, day: date = START) -> None:
    vt.save_vhi10(repo, today=day - timedelta(days=1), now=NOW, entry_id="vhi-before-1", when="before",
                  answers=[1] * 10, at=None)
    vt.answer_readiness(repo, today=day, now=NOW, entry_id="ready-0001", answer="not_worse", at=None)


def test_the_record_is_one_config_row_and_an_entry_sent_twice_is_stored_once():
    repo = FakeRepo(_ranges() + _check(START, "en"))
    _ready(repo)
    first = vt.save_card(repo, today=START, now=NOW, entry_id="card-0001", plan_day=1,
                         card_id="supported_voice_reset", outcome="done", at="2026-12-14T09:00:00+01:00")
    again = vt.save_card(repo, today=START, now=NOW, entry_id="card-0001", plan_day=1,
                         card_id="supported_voice_reset", outcome="done", at=None)
    assert first == {"id": "card-0001", "stored": True, "already_stored": False}
    assert again["already_stored"] and repo.writes == 3
    assert list(repo.config) == [vt.BLOCK_KEY]
    record = json.loads(repo.config[vt.BLOCK_KEY])
    assert record["version"] == vt.RECORD_VERSION and len(record["cards"]) == 1
    assert record["cards"][0]["date"] == START.isoformat() and record["cards"][0]["version"] == tc.CONTENT_VERSION
    assert vt.state(repo, START)["day"]["items"][1]["state"] == "done"


def test_a_card_is_refused_when_wrong_in_itself():
    repo = FakeRepo(_ranges())
    with pytest.raises(vt.TrainingRefused, match="plan_not_started"):
        vt.save_card(repo, today=START, now=NOW, entry_id="card-0001", plan_day=1,
                     card_id="supported_voice_reset", outcome="done", at=None)
    _ready(repo)
    for plan_day, card, outcome, code in ((1, "supported_voice_reset", "maybe", "unknown_outcome"),
                                          (2, "supported_voice_reset", "done", "not_on_this_day"),
                                          (11, "cooldown_carryover", "done", "not_on_this_day")):
        with pytest.raises(vt.TrainingRefused, match=code):
            vt.save_card(repo, today=START, now=NOW, entry_id="card-0002", plan_day=plan_day,
                         card_id=card, outcome=outcome, at=None)


def test_the_readiness_answer_waits_for_the_range_and_the_vhi10_and_counts_once():
    repo = FakeRepo(_ranges(days=9))
    with pytest.raises(vt.TrainingRefused, match="range_not_set"):
        vt.answer_readiness(repo, today=START, now=NOW, entry_id="ready-0001", answer="not_worse", at=None)
    repo.rows = _ranges()
    with pytest.raises(vt.TrainingRefused, match="vhi10_first"):
        vt.answer_readiness(repo, today=START, now=NOW, entry_id="ready-0001", answer="not_worse", at=None)
    with pytest.raises(vt.TrainingRefused, match="unknown_answer"):
        vt.answer_readiness(repo, today=START, now=NOW, entry_id="ready-0001", answer="fine", at=None)
    _ready(repo)
    late = vt.answer_readiness(repo, today=START + timedelta(days=1), now=NOW, entry_id="ready-0002",
                               answer="not_worse", at=None)
    assert late == {"id": "ready-0002", "answer": "not_worse", "stored": False, "already_stored": True}
    assert vt.started_on(vt.load_record(repo)) == START.isoformat()


def test_a_vhi10_needs_ten_answers_and_its_moment():
    repo = FakeRepo(_ranges())
    for answers in ([1] * 9, [1] * 9 + [5], [1] * 9 + [True]):
        with pytest.raises(vt.TrainingRefused, match="incomplete_answers"):
            vt.save_vhi10(repo, today=START, now=NOW, entry_id="vhi-0001", when="before", answers=answers, at=None)
    first = vt.save_vhi10(repo, today=START, now=NOW, entry_id="vhi-0001", when="before",
                          answers=[0, 1, 2, 3, 4, 0, 1, 2, 3, 4], at=None)
    assert first["total"] == 20 and first["stored"]
    vt.save_vhi10(repo, today=START, now=NOW.replace(minute=5), entry_id="vhi-0002", when="before",
                  answers=[1] * 10, at=None)
    assert vt.vhi10_totals(repo) == [{"when": "before", "date": START.isoformat(), "total": 10}], "the later one"
    with pytest.raises(vt.TrainingRefused, match="plan_not_finished"):
        vt.save_vhi10(repo, today=START, now=NOW, entry_id="vhi-0003", when="after", answers=[1] * 10, at=None)
    vt.answer_readiness(repo, today=START, now=NOW, entry_id="ready-0001", answer="not_worse", at=None)
    with pytest.raises(vt.TrainingRefused, match="plan_started"):
        vt.save_vhi10(repo, today=START, now=NOW, entry_id="vhi-0004", when="before", answers=[1] * 10, at=None)


def test_voice_training_writes_no_training_session():
    """Not training load (his answer 4): the module reaches the store only through the voice
    takes and its own config row, so strain, the load ratio and the logged days never see it."""
    import ast
    import inspect

    tree = ast.parse(inspect.getsource(vt))
    called = {node.func.attr for node in ast.walk(tree)
              if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
              and isinstance(node.func.value, ast.Name) and node.func.value.id == "repo"}
    assert called == {"get_voice_takes", "get_config_value", "set_config"}
