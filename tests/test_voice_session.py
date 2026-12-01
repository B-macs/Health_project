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
    for take in (*content.TAKES, *content.RETIRED_TAKES):
        assert take["measure_as"] in vc.TAKE_KINDS, take["kind"]


def test_the_baseline_length_is_the_statistics_own():
    """Written out in voice_session.py so the plan can be answered without
    importing the analysis; the two must not drift."""
    assert vs.BASELINE_DAYS == ts.MIN_BASELINE_CHECKS


def test_the_rejected_word_is_the_analysis_own():
    assert vs.STATUS_REJECTED == vc.STATUS_REJECTED


@pytest.mark.parametrize("module", ["services/voice_session.py", "services/voice/check_content.py",
                                    "api/healthapi/routes/voice.py", "api/healthapi/schemas_voice.py"])
def test_nothing_read_at_engine_start_imports_praat(module):
    """Praat is imported when the first take arrives. A module-level import in
    any of these would put it back into every cold start."""
    tree = ast.parse((ROOT / module).read_text(encoding="utf-8"))
    heavy = {"parselmouth", "soundfile", "numpy", "services.voice.voice_check", "services.voice.audio",
             "services.voice.avqi", "services.voice.praat_metrics", "services.voice.window",
             "services.voice.take_table", "services.voice.tracking_stats"}
    top_level = []
    for node in tree.body:
        if isinstance(node, ast.Import):
            top_level += [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module:
            top_level += [node.module] + [f"{node.module}.{alias.name}" for alias in node.names]
    assert not heavy & set(top_level), sorted(heavy & set(top_level))


# ── the takes ───────────────────────────────────────────────────────────────

def test_every_take_has_its_words_and_a_length_the_quality_check_can_pass():
    for take in content.TAKES:
        assert take["title"] and take["position"] and take["task"]
        assert 0 < take["min_seconds"] <= take["max_seconds"]
        if take["kind"] != content.KIND_ROOM:
            # The shortest take the phone lets through, less the two ends that are not measured.
            measured = take["min_seconds"] - 2 * vs.TAP_SECONDS
            assert measured >= vc.MIN_VOICED_SECONDS_REJECT[take["measure_as"]], take["kind"]


def test_the_room_take_stops_itself_and_the_others_are_stopped_by_hand():
    by_kind = {t["kind"]: t for t in content.TAKES}
    assert by_kind["room"]["stops_itself"] and by_kind["room"]["min_seconds"] == by_kind["room"]["max_seconds"]
    assert not any(take["stops_itself"] for take in content.TAKES if take["kind"] != "room")


@pytest.mark.parametrize("language", [*content.CHECK_LANGUAGES, *content.RETIRED_LANGUAGES])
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


def test_a_check_reads_french_then_english_and_german_is_set_aside():
    """The owner, 2026-12-01: French is where the issue is, he speaks French
    and English fluently and is still learning German."""
    assert content.KINDS == ("room", "vowel", "reading_fr", "reading_carried_fr",
                             "reading_en", "reading_carried_en")
    assert [t["language"] for t in content.TAKES] == [None, None, "fr", "fr", "en", "en"]
    assert tuple(t["kind"] for t in content.RETIRED_TAKES) == ("reading", "reading_carried")
    assert {t["language"] for t in content.RETIRED_TAKES} == {"de"}
    assert content.take_for("reading")["reading_id"] == "de_nordwind_und_sonne_three_sentences_v1"
    assert content.take_for("humming") is None


def test_a_kind_names_one_take_in_one_language():
    """Takes are compared by their kind. Two languages under one kind would be
    two voices in one series."""
    every = (*content.TAKES, *content.RETIRED_TAKES)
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


def test_a_check_is_complete_by_the_content_it_was_recorded_under():
    assert vs._is_complete({"room", "vowel", "reading", "reading_carried"})
    assert vs._is_complete(set(content.KINDS))
    assert not vs._is_complete({"room", "vowel", "reading_fr", "reading_carried_fr"})
    assert not vs._is_complete({"room", "vowel", "reading", "reading_carried_fr"})
    assert content.CHECKS[content.CONTENT_VERSION] == content.KINDS


def test_every_reading_shares_one_usual_speaking_pitch_and_the_vowel_has_its_own():
    for kind in ("reading_fr", "reading_carried_fr", "reading_en", "reading_carried_en", "reading", "reading_carried"):
        assert vs._pitch_group(kind) == "speech", kind
    assert vs._pitch_group("vowel") == "vowel"
    assert vs._pitch_group("room") is None and vs._pitch_group("humming") is None


def test_the_vowel_is_not_a_longest_possible_vowel():
    """A maximum-duration task ends at low lung volume. The words must say to
    stop before the air runs out, and the take ends by itself after 8 s."""
    vowel = next(t for t in content.TAKES if t["kind"] == "vowel")
    assert "before you run out of air" in vowel["task"] and vowel["max_seconds"] <= 8


def test_the_carried_reading_does_not_coach_the_voice():
    """The check measures what the voice does when it carries. A cue about
    pitch or consonants in the instruction would be measured as the voice."""
    carried = [t for t in (*content.TAKES, *content.RETIRED_TAKES) if t["measure_as"] == content.TASK_READING_CARRIED]
    assert len(carried) == len(content.CHECK_LANGUAGES) + len(content.RETIRED_LANGUAGES)
    for take in carried:
        task = take["task"].lower()
        assert "do not shout" in task and "stop if your throat hurts" in task
        assert not re.search(r"pitch|consonant|higher|lower|louder|articulat", task)


def test_each_take_says_the_body_position_and_the_words_do_not_hedge():
    hedges = re.compile(r"\b(maybe|perhaps|if you like|if you want|try to|it does not matter|either way)\b", re.I)
    for take in content.TAKES:
        assert re.search(r"\b(sit|stand)\b", take["position"], re.I), take["kind"]
        assert not hedges.search(take["position"] + " " + take["task"]), take["kind"]
    assert not hedges.search(content.DISTANCE)
    assert "thumb on your chin" in content.DISTANCE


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
