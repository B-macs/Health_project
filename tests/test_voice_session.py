"""The voice check's content and the rules around a take (services/voice_session.py).

The take's path through the engine is tested end to end in
tests/api/test_api_voice.py. This file pins what that path stands on: the
content names the kinds the analysis knows, the numbers written out twice
agree, the words follow the screen-text rules, and the recorder's report is
read the way the design says.
"""
from __future__ import annotations

import ast
import re
from datetime import date
from pathlib import Path

import pytest

from services import voice_session as vs
from services.voice import check_content as content
from services.voice import tracking_stats as ts
from services.voice import voice_check as vc

ROOT = Path(__file__).resolve().parents[1]
FACTS = {"source_sample_rate_hz": 48000, "frames": 48000 * 20, "channels": 1, "container": "WAV PCM_16"}


# ── the content and the analysis name the same things ───────────────────────

def test_every_take_is_measured_as_a_task_the_analysis_knows():
    assert content.TASKS == vc.TAKE_KINDS
    assert (content.TASK_ROOM, content.TASK_VOWEL, content.TASK_READING, content.TASK_READING_CARRIED) == (
        vc.KIND_ROOM, vc.KIND_VOWEL, vc.KIND_READING, vc.KIND_READING_CARRIED)
    assert (content.KIND_ROOM, content.KIND_VOWEL) == (vc.KIND_ROOM, vc.KIND_VOWEL)
    for take in content.ALL_TAKES:
        assert take["measure_as"] in vc.TAKE_KINDS, take["kind"]


def test_the_baseline_length_is_the_statistics_own():
    """Written out in voice_session.py so the plan can be answered without
    importing the analysis; the two must not drift."""
    assert vs.BASELINE_DAYS == ts.MIN_BASELINE_CHECKS


def test_the_rejected_word_is_the_analysis_own():
    assert vs.STATUS_REJECTED == vc.STATUS_REJECTED


@pytest.mark.parametrize("module", ["services/voice_session.py", "services/voice/check_content.py",
                                    "services/voice_results.py",
                                    "api/healthapi/routes/voice.py", "api/healthapi/schemas_voice.py"])
def test_nothing_read_at_engine_start_imports_praat(module):
    """Praat is imported when the first take arrives. A module-level import in
    any of these would put it back into every cold start."""
    tree = ast.parse((ROOT / module).read_text(encoding="utf-8"))
    heavy = {"parselmouth", "soundfile", "numpy", "services.voice.voice_check", "services.voice.audio",
             "services.voice.avqi", "services.voice.praat_metrics", "services.voice.window",
             "services.voice.take_table", "services.voice.tracking_stats", "services.voice.pronunciation"}
    top_level = []
    for node in tree.body:
        if isinstance(node, ast.Import):
            top_level += [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module:
            top_level += [node.module] + [f"{node.module}.{alias.name}" for alias in node.names]
    assert not heavy & set(top_level), sorted(heavy & set(top_level))


# ── the takes ───────────────────────────────────────────────────────────────

def test_every_take_has_its_words_and_a_length_the_quality_check_can_pass():
    for take in content.ALL_TAKES:
        assert take["title"] and take["position"] and take["task"]
        assert 0 < take["min_seconds"] <= take["max_seconds"]
        if take["kind"] != content.KIND_ROOM:
            # The shortest take the phone lets through, less the two ends that are not measured.
            measured = take["min_seconds"] - 2 * vs.TAP_SECONDS
            assert measured >= vc.MIN_VOICED_SECONDS_REJECT[take["measure_as"]], take["kind"]


def test_the_room_and_the_mm_hmm_stop_themselves_and_the_others_are_stopped_by_hand():
    by_itself = {take["kind"]: take for take in content.ALL_TAKES if take["stops_itself"]}
    assert set(by_itself) == {"room", "hum_fr"}
    assert all(take["min_seconds"] == take["max_seconds"] == 3.0 for take in by_itself.values())


@pytest.mark.parametrize("language", content.READING_LANGUAGES)
def test_both_readings_of_a_language_read_the_same_text(language):
    """The carried reading is compared with the everyday one; another text
    would be another task."""
    everyday = content.take_for(content.reading_kind(language, carried=False))
    carried = content.take_for(content.reading_kind(language, carried=True))
    reading = content.READINGS[language]
    assert everyday["text"] == carried["text"] == reading["text"]
    assert everyday["language"] == carried["language"] == language
    assert everyday["reading_id"] == carried["reading_id"] == reading["reading_id"]
    assert reading["reading_id"].startswith(f"{language}_")
    assert (everyday["measure_as"], carried["measure_as"]) == (content.TASK_READING, content.TASK_READING_CARRIED)
    assert reading["name"] in everyday["title"] and reading["name"] in carried["title"]
    assert len(reading["text"].split()) >= 55


def test_a_check_reads_one_language_and_german_is_set_aside():
    """The owner, 2026-12-01: French is where the issue is, he speaks French
    and English fluently and is still learning German; then: "One language
    per check and switch between each 1 day english then one day French"."""
    assert content.CHECK_LANGUAGES == ("en", "fr") and content.RETIRED_LANGUAGES == ("de",)
    assert content.kinds_for("en") == ("room", "vowel", "reading_en", "reading_carried_en")
    assert content.kinds_for("fr")[:4] == ("room", "vowel", "reading_fr", "reading_carried_fr")
    assert [t["language"] for t in content.takes_for("fr")][:4] == [None, None, "fr", "fr"]
    assert content.takes_for("en")[:2] == content.takes_for("fr")[:2] == (content.ROOM_TAKE, content.VOWEL_TAKE)
    assert content.ABOUT_MINUTES == {"en": 3, "fr": 5}
    assert tuple(t["kind"] for t in content.RETIRED_TAKES) == ("reading", "reading_carried")
    assert {t["language"] for t in content.RETIRED_TAKES} == {"de"}
    assert content.take_for("reading")["reading_id"] == "de_nordwind_und_sonne_three_sentences_v1"
    assert content.take_for("humming") is None


def test_a_kind_names_one_take_in_one_language():
    """Takes are compared by their kind. Two languages under one kind would be
    two voices in one series."""
    every = content.ALL_TAKES
    kinds = [take["kind"] for take in every]
    assert len(kinds) == len(set(kinds))
    for take in every:
        if take["language"] and take["language"] != "de":
            assert take["kind"].endswith(f"_{take['language']}"), take["kind"]


def test_every_language_reads_the_same_part_of_the_same_fable():
    """Three sentences each: the wind and the sun argue, they agree on the
    test, the wind blows and gives up."""
    for language, reading in content.READINGS.items():
        assert reading["text"].count(".") == 3 and reading["text"].endswith("."), language
    assert "La bise et le soleil" in content.READINGS["fr"]["text"]
    assert "The North Wind and the Sun" in content.READINGS["en"]["text"]
    assert "Nordwind und Sonne" in content.READINGS["de"]["text"]


def test_a_check_is_complete_with_the_room_the_vowel_and_both_readings_of_one_language():
    assert vs._check_language(set(content.kinds_for("en"))) == "en"
    assert vs._check_language(set(content.kinds_for("fr"))) == "fr"
    assert vs._check_language({"room", "vowel", "reading", "reading_carried"}) == "de", "the first content's check"
    for missing in ({"room", "vowel", "reading_fr"}, {"room", "reading_fr", "reading_carried_fr"},
                    {"vowel", "reading_en", "reading_carried_en"}, {"room", "vowel", "reading_en", "reading_carried_fr"},
                    {"room", "vowel", "reading", "reading_carried_fr"}, set()):
        assert vs._check_language(missing) is None and not vs._is_complete(missing), missing


def test_a_french_check_also_records_the_pronunciation_takes_and_an_english_one_does_not():
    """The owner, 2026-12-01: "Add pronunciation", then "Yes, add melody". The
    takes the voice app's French ladder measures from recordings, after the
    readings."""
    assert content.kinds_for("fr") == ("room", "vowel", "reading_fr", "reading_carried_fr", "glide_fr",
                                       "words_fr", "hum_fr", "question_fr", "answer_fr")
    assert content.kinds_for("en") == ("room", "vowel", "reading_en", "reading_carried_en")
    glide, words, hum, question, answer = content.PRONUNCIATION_TAKES["fr"]
    assert [t["measure_as"] for t in (glide, words, hum, question, answer)] == [
        vc.KIND_GLIDE, vc.KIND_WORDS, vc.KIND_HUM, vc.KIND_QUESTION, vc.KIND_ANSWER]
    assert {t["language"] for t in (glide, words, hum, question, answer)} == {"fr"}
    assert "round your lips" in glide["task"] and "si" in glide["text"] and "su" in glide["text"]
    assert set(content.PRONUNCIATION_TAKES) == {"fr"}


def test_the_melody_sentences_are_the_voice_apps_and_do_not_say_where_to_start():
    """A question without inversion and its answer (the ladder's grade 7). The
    words say to let the end rise or come down, as the ladder's test does, and
    nothing about the starting pitch: that is the habit the takes measure."""
    hum, question, answer = (content.take_for(kind) for kind in ("hum_fr", "question_fr", "answer_fr"))
    assert hum["text"] == "mm-hmm" and "agree" in hum["task"]
    assert question["text"] == "Tu viens avec nous demain matin\u00a0?", "no line break before the question mark"
    assert answer["text"] == "Oui, je viens avec vous demain matin."
    assert "rise at the end" in question["task"] and "come down at the end" in answer["task"]
    for take in (question, answer):
        assert not re.search(r"start|pitch|mm-hmm|same|higher|lower", take["task"], re.I), take["kind"]


def test_a_sentence_is_read_against_the_checks_newest_mm_hmm():
    def hum(session, at, pitch):
        return {"session_id": session, "kind": "hum_fr", "stored_at": at,
                "record": {"pronunciation": {"task": "hum", "pitch_hz": pitch}}}
    rows = [hum("a", "1", 108.0), hum("b", "2", 150.0), hum("a", "3", 112.0),
            {"session_id": "a", "kind": "reading_fr", "stored_at": "4", "record": {}}]
    assert vs._check_anchor(rows, "a") == 112.0
    assert vs._check_anchor(rows, "b") == 150.0
    assert vs._check_anchor(rows, "c") is None


def test_the_word_list_is_what_the_engine_can_find_without_a_recogniser():
    """Every word starts on a voiceless consonant, so its voiced part is its
    vowel alone; the list holds as many words as the engine looks for; and
    the two vowels are the two that English glides ("oh", "ay")."""
    words = content.take_for("words_fr")
    listed = words["text"].split(" · ")
    assert len(listed) == words["items"] == 8 and len(set(listed)) == 8
    assert all(word[0] in "ptfqsc" for word in listed), listed
    o_words = {"peau", "faux", "tôt", "seau"}
    e_words = {"thé", "quai", "fée", "ces"}
    assert set(listed) == o_words | e_words
    assert "pause" in words["task"] and words["min_seconds"] >= 5


def test_the_pronunciation_takes_are_not_needed_for_a_baseline_day():
    """A French check counts, and moves the turn on, once it holds the room,
    the vowel and both readings."""
    readings_only = {"room", "vowel", "reading_fr", "reading_carried_fr"}
    assert vs._check_language(readings_only) == "fr"
    assert vs._check_language({"room", "vowel", "glide_fr", "words_fr"}) is None
    rows = _rows(("2026-12-02", "a", "08:00", tuple(readings_only)))
    assert vs.complete_days(rows, "fr") == 1 and vs.day_language(rows, date(2026, 12, 3)) == "en"


def test_every_reading_shares_one_usual_speaking_pitch_and_the_vowel_has_its_own():
    for kind in ("reading_fr", "reading_carried_fr", "reading_en", "reading_carried_en", "reading", "reading_carried"):
        assert vs._pitch_group(kind) == "speech", kind
    assert vs._pitch_group("vowel") == vs._pitch_group("glide_fr") == "vowel"
    assert vs._pitch_group("words_fr") == vs._pitch_group("hum_fr") == "speech"
    assert vs._pitch_group("question_fr") == vs._pitch_group("answer_fr") == "speech"
    assert vs._pitch_group("room") is None and vs._pitch_group("humming") is None


def test_the_vowel_is_not_a_longest_possible_vowel():
    """A maximum-duration task ends at low lung volume. The words must say to
    stop before the air runs out, and the take ends by itself after 8 s."""
    vowel = content.VOWEL_TAKE
    assert "before you run out of air" in vowel["task"] and vowel["max_seconds"] <= 8


def test_the_carried_reading_does_not_coach_the_voice():
    """The check measures what the voice does when it carries. A cue about
    pitch or consonants in the instruction would be measured as the voice."""
    carried = [t for t in content.ALL_TAKES if t["measure_as"] == content.TASK_READING_CARRIED]
    assert len(carried) == len(content.READING_LANGUAGES)
    for take in carried:
        task = take["task"].lower()
        assert "do not shout" in task and "stop if your throat hurts" in task
        assert not re.search(r"pitch|consonant|higher|lower|louder|articulat", task)


def test_each_take_says_the_body_position_and_the_words_do_not_hedge():
    hedges = re.compile(r"\b(maybe|perhaps|if you like|if you want|try to|it does not matter|either way)\b", re.I)
    for take in content.ALL_TAKES:
        assert re.search(r"\b(sit|stand)\b", take["position"], re.I), take["kind"]
        assert not hedges.search(take["position"] + " " + take["task"]), take["kind"]
    assert not hedges.search(content.DISTANCE)
    assert "thumb on your chin" in content.DISTANCE


# ── whose turn it is ────────────────────────────────────────────────────────

def _rows(*checks: tuple[str, str, str, tuple[str, ...]]) -> list[dict]:
    """Stored takes for (day, check id, clock, kinds): made-up rows with the
    fields the turn rule reads."""
    rows = []
    for day, session, clock, kinds in checks:
        for n, kind in enumerate(kinds):
            take = content.take_for(kind)
            rows.append({"captured_on": day, "session_id": session, "kind": kind, "language": take["language"],
                         "stored_at": f"{day}T{clock}:{n:02d}+00:00", "take_id": f"{session}-{kind}"})
    return rows


EN, FR = content.kinds_for("en"), content.kinds_for("fr")
GERMAN = ("room", "vowel", "reading", "reading_carried")


def test_the_first_check_reads_english():
    """The owner: "1 day english then one day French". English is first."""
    assert vs.day_language([], date(2026, 12, 2)) == "en"


def test_the_languages_take_turns_from_one_check_day_to_the_next():
    rows = _rows(("2026-12-02", "a", "08:00", EN))
    assert vs.day_language(rows, date(2026, 12, 3)) == "fr"
    rows += _rows(("2026-12-03", "b", "08:00", FR))
    assert vs.day_language(rows, date(2026, 12, 4)) == "en"
    rows += _rows(("2026-12-04", "c", "08:00", EN))
    assert vs.day_language(rows, date(2026, 12, 5)) == "fr"


def test_the_turn_follows_the_checks_and_not_the_calendar():
    """Monday, Wednesday, Friday: English, French, English. A rule on the
    calendar day would read one language on all three."""
    rows = _rows(("2026-12-07", "a", "08:00", EN))
    assert vs.day_language(rows, date(2026, 12, 8)) == vs.day_language(rows, date(2026, 12, 9)) == "fr"
    rows += _rows(("2026-12-09", "b", "08:00", FR))
    assert vs.day_language(rows, date(2026, 12, 11)) == "en"
    assert vs.day_language(rows, date(2027, 1, 20)) == "en", "weeks later it is still English's turn"


def test_a_check_left_unfinished_does_not_use_up_the_turn():
    rows = _rows(("2026-12-02", "a", "08:00", EN), ("2026-12-03", "b", "08:00", ("room", "vowel", "reading_fr")))
    assert vs.day_language(rows, date(2026, 12, 4)) == "fr"


def test_a_day_keeps_the_language_its_check_started_reading():
    """Also for a second check on that day, and whatever earlier days say."""
    earlier = _rows(("2026-12-02", "a", "08:00", EN))
    today = date(2026, 12, 3)
    assert vs.day_language(earlier, today) == "fr"
    started = earlier + _rows(("2026-12-03", "b", "08:00", ("room", "vowel", "reading_fr")))
    assert vs.day_language(started, today) == "fr"
    finished = earlier + _rows(("2026-12-03", "b", "08:00", FR))
    assert vs.day_language(finished, today) == "fr"
    second = finished + _rows(("2026-12-03", "c", "19:00", ("room",)))
    assert vs.day_language(second, today) == "fr", "a second check on the day, before its first reading"
    assert vs.day_language(finished, date(2026, 12, 4)) == "en"


def test_the_german_check_of_the_first_content_takes_no_turn():
    rows = _rows(("2026-12-01", "a", "10:00", GERMAN))
    assert vs.day_language(rows, date(2026, 12, 1)) == "en", "the same day, after the German check"
    assert vs.day_language(rows, date(2026, 12, 2)) == "en"
    rows += _rows(("2026-12-02", "b", "08:00", EN))
    assert vs.day_language(rows, date(2026, 12, 3)) == "fr"


def test_each_language_counts_its_own_days():
    rows = _rows(("2026-12-01", "g", "10:00", GERMAN), ("2026-12-02", "a", "08:00", EN),
                 ("2026-12-03", "b", "08:00", FR), ("2026-12-04", "c", "08:00", EN),
                 ("2026-12-04", "d", "19:00", EN), ("2026-12-05", "e", "08:00", ("room", "vowel", "reading_fr")))
    assert vs.complete_days(rows, "en") == 2, "two checks on one day are one day"
    assert vs.complete_days(rows, "fr") == 1, "an unfinished check is no day"
    assert vs.complete_days(rows, "de") == 1


# ── the question at the end of a check (2026-12-01) ─────────────────────────

class _Store:
    """The two reads check_state makes, over made-up rows."""

    def __init__(self, rows: list[dict], answers: list[dict] | None = None):
        self.rows = [{**r, "status": "usable", "record": {"quality": {"warnings": [], "reasons": []}}} for r in rows]
        self.answers = answers if answers is not None else []

    def get_voice_takes(self) -> list[dict]:
        return self.rows

    def get_voice_check_answers(self) -> list[dict]:
        return self.answers


def test_the_question_waits_for_every_take_of_the_checks_plan():
    """A French check counts as a day with its readings, and is asked about
    only once its pronunciation takes are recorded too."""
    day = date(2026, 12, 3)
    earlier = _rows(("2026-12-02", "a", "08:00", EN))
    readings = earlier + _rows(("2026-12-03", "b", "08:00", FR[:4]))
    assert vs.check_state(_Store(readings), day)["throat"] is None
    whole = earlier + _rows(("2026-12-03", "b", "08:00", FR))
    assert vs.check_state(_Store(whole), day)["throat"] == {"session_id": "b", "answer": None}


def test_the_question_is_about_the_days_newest_check_and_shows_its_own_answer():
    day = date(2026, 12, 2)
    rows = _rows(("2026-12-02", "a", "08:00", EN), ("2026-12-02", "c", "19:00", EN))
    answers = [{"session_id": "a", "throat": "tight"}]
    assert vs.check_state(_Store(rows, answers), day)["throat"] == {"session_id": "c", "answer": None}
    answers.append({"session_id": "c", "throat": "easy"})
    assert vs.check_state(_Store(rows, answers), day)["throat"] == {"session_id": "c", "answer": "easy"}


def test_a_check_in_another_language_is_not_asked_about():
    """The first content's German check is over and is not today's check."""
    rows = _rows(("2026-12-01", "g", "10:00", GERMAN))
    assert vs.check_state(_Store(rows), date(2026, 12, 1))["throat"] is None


def test_the_question_s_answers_are_screen_free_words():
    """The phone holds the words; the engine sends and stores the answer's
    name, the voice app's own."""
    assert content.THROAT_ANSWERS == ("easy", "slightly_tight", "tight")
    assert all(re.fullmatch(r"[a-z_]+", answer) for answer in content.THROAT_ANSWERS)


# ── the recorder's own report ───────────────────────────────────────────────

def test_a_confirmed_raw_take_has_nothing_against_it():
    assert vs.capture_findings({"voice_processing_off": True, "bluetooth": False, "clock_seconds": 20.1}, FACTS) == ([], [])


def test_bluetooth_is_a_reason_to_reject_and_only_when_it_is_reported():
    reasons, _ = vs.capture_findings({"voice_processing_off": True, "bluetooth": True}, FACTS)
    assert len(reasons) == 1 and "Bluetooth" in reasons[0]
    assert vs.capture_findings({"voice_processing_off": True}, FACTS)[0] == []


@pytest.mark.parametrize("capture", [{}, {"voice_processing_off": False}, {"voice_processing_off": None}])
def test_voice_processing_must_be_reported_off(capture):
    reasons, warnings = vs.capture_findings(capture, FACTS)
    assert reasons == [] and len(warnings) == 1 and "voice processing" in warnings[0]


@pytest.mark.parametrize("clock,lost", [(20.0, False), (20.5, False), (20.7, True), (25.0, True), (19.2, True)])
def test_the_clock_is_compared_with_the_sound_received(clock, lost):
    _, warnings = vs.capture_findings({"voice_processing_off": True, "clock_seconds": clock}, FACTS)
    assert bool(warnings) is lost
    if lost:
        assert "20.0 s of sound" in warnings[0]


def test_a_short_take_is_given_a_quarter_second_before_it_counts_as_lost():
    facts = {**FACTS, "frames": 48000 * 3}
    assert vs.capture_findings({"voice_processing_off": True, "clock_seconds": 3.2}, facts)[1] == []
    assert vs.capture_findings({"voice_processing_off": True, "clock_seconds": 3.3}, facts)[1] != []


# ── names and limits ────────────────────────────────────────────────────────

def test_a_takes_sound_is_kept_under_its_day_its_check_and_its_own_id():
    assert vs.audio_object_name("2026-12-01", "check1", "take9", "reading") == "2026-12-01/check1/take9-reading.flac"


def test_a_wrong_upload_is_refused_before_it_is_decoded():
    for bad, code in (("", "no_audio"), ("not base64 !!", "audio_not_base64"),
                      ("A" * (vs.MAX_WAV_BYTES * 4 // 3 + 8), "audio_too_large")):
        with pytest.raises(vs.TakeRefused) as refused:
            vs.decode_wav(bad)
        assert refused.value.code == code
