"""The voice checks as results: the voice card on Home and the Voice page (services/voice_results.py).

Made-up rows only: no value of the owner's own voice is written here (the repo
is public). What it pins:

- the card's three figures are how the voice carries, read as the analysis's
  own session_summary reads the two readings;
- which takes count: the newest take of a kind in a check, usable only; the
  newest analysis version only; a language of the check now only; one value
  per day; nothing after the day asked;
- the owner's own range is set by the first five days of a figure in a
  language, and judges the days after it; before that nothing is judged;
- the card is the newest day with the voice carrying, in either language,
  with that check's throat answer and the language's own day count.
"""
from __future__ import annotations

import math
from datetime import date

import pytest

from services import voice_results as vr
from services.voice import check_content as content
from services.voice import tracking_stats as stats

V2 = "voice_check_v2"
EVERYDAY = {"level_dbfs": -40.0, "snr_db": 36.0, "pitch_median_hz": 120.0, "pitch_sd_st": 2.0,
            "cpps_db": 8.0, "upper_tone_share_db": -20.0}
CARRIED = {"level_dbfs": -32.0, "snr_db": 44.0, "pitch_median_hz": 140.0, "pitch_sd_st": 2.4,
           "cpps_db": 9.0, "upper_tone_share_db": -15.0}
VOWEL = {"level_dbfs": -36.0, "pitch_median_hz": 118.0, "cpps_db": 12.0, "hnr_db": 20.0,
         "upper_tone_share_db": -22.0, "lowest_tone_dominance_db": 4.0,
         "jitter_local_pct": 0.42, "jitter_ppq5_pct": 0.25, "shimmer_local_pct": 3.1,
         "shimmer_local_db": 0.28, "shimmer_apq11_pct": 2.6}
HOARSE = {"vowel_take_id": "v", "vowel_status": "usable", "avqi": 2.4, "chunks": 4,
          "slope_db": -24.0, "tilt_db": -10.5}


class _Store:
    def __init__(self, rows: list[dict], answers: list[dict] | None = None):
        self.rows = sorted(rows, key=lambda r: (r["captured_on"], r["stored_at"], r["take_id"]))
        self.answers = answers or []

    def get_voice_takes(self) -> list[dict]:
        return self.rows

    def get_voice_check_answers(self) -> list[dict]:
        return self.answers


def _row(day: str, session: str, kind: str, at: str, measures: dict | None = None, *, spoken: dict | None = None,
         hoarse: dict | None = None, status: str = "usable", version: str = V2) -> dict:
    record = {"measures": dict(measures or {}), "quality": {"warnings": [], "reasons": []}}
    if spoken is not None:
        record["pronunciation"] = spoken
    if hoarse is not None:
        record["hoarseness"] = hoarse
    return {"take_id": f"{session}-{kind}-{at}", "session_id": session, "captured_on": day, "kind": kind,
            "language": content.take_for(kind)["language"], "status": status, "analysis_version": version,
            "record": record, "stored_at": f"{day}T{at}+00:00"}


def _check(day: str, language: str = "en", session: str | None = None, at: str = "08:00", *,
           everyday: dict | None = None, carried: dict | None = None, status: str = "usable",
           version: str = V2, hoarse: dict | None = HOARSE, vowel_status: str = "usable") -> list[dict]:
    session = session or f"{language}-{day}-{at}"
    every, carry = content.reading_kind(language, carried=False), content.reading_kind(language, carried=True)
    return [
        _row(day, session, "room", f"{at}:00", {"noise_dbfs": -80.0}, version=version),
        _row(day, session, "vowel", f"{at}:10", VOWEL, status=vowel_status, version=version),
        _row(day, session, every, f"{at}:20", {**EVERYDAY, **(everyday or {})}, hoarse=hoarse, status=status,
             version=version),
        _row(day, session, carry, f"{at}:30", {**CARRIED, **(carried or {})}, version=version),
    ]


def _french_extras(day: str, session: str, at: str = "08:00") -> list[dict]:
    return [
        _row(day, session, "glide_fr", f"{at}:40", spoken={"f2_retention": 0.8}),
        _row(day, session, "words_fr", f"{at}:41", spoken={"median_drift_bark": 0.3}),
        _row(day, session, "hum_fr", f"{at}:42", spoken={"pitch_hz": 110.0}),
        _row(day, session, "question_fr", f"{at}:43", spoken={"end_rise_st": 4.0, "start_above_anchor_st": 2.0}),
        _row(day, session, "answer_fr", f"{at}:44", spoken={"end_rise_st": -3.0, "start_above_anchor_st": 1.0}),
    ]


def _series(answer: dict, key: str, language: str = "en") -> dict | None:
    entry = next((e for e in answer["languages"] if e["code"] == language), None)
    return next((s for s in entry["series"] if s["key"] == key), None) if entry else None


DAY = date(2026, 12, 10)


# ── the card leads with how the voice carries ───────────────────────────────

def test_the_carry_figures_are_read_as_the_analysis_reads_the_two_readings():
    vc = pytest.importorskip("services.voice.voice_check")
    everyday = vc.TakeMeasures(kind=vc.KIND_READING, duration_s=20.0, sample_rate_hz=16000.0, **EVERYDAY)
    carried = vc.TakeMeasures(kind=vc.KIND_READING_CARRIED, duration_s=20.0, sample_rate_hz=16000.0, **CARRIED)
    summary = vc.session_summary({vc.KIND_READING: everyday, vc.KIND_READING_CARRIED: carried})
    takes = {content.TASK_READING: {"record": {"measures": everyday.as_dict()}},
             content.TASK_READING_CARRIED: {"record": {"measures": carried.as_dict()}}}
    read = {f.key: f.read(takes) for f in vr.FIGURES if f.group == "carry"}
    assert read["carry_loudness"] == pytest.approx(summary["carry_gain_db"])
    assert read["carry_upper_tones"] == pytest.approx(summary["carry_upper_tone_change_db"])
    assert read["carry_pitch"] == pytest.approx(summary["carry_pitch_rise_st"])
    assert read["carry_clarity"] == pytest.approx(summary["carry_cpps_change_db"])


def test_no_check_means_no_card_and_no_language():
    assert vr.results(_Store([]), DAY) == {"date": DAY.isoformat(), "card": None, "languages": []}


def test_a_check_gives_the_card_its_three_carry_figures():
    answer = vr.results(_Store(_check("2026-12-09")), DAY)
    card = answer["card"]
    assert (card["date"], card["language"]) == ("2026-12-09", "English")
    assert [f["key"] for f in card["figures"]] == list(vr.CARD_FIGURES)
    assert [f["display"] for f in card["figures"]] == ["+8.0 dB", "+5.0 dB", f"+{12 * math.log2(140 / 120):.1f} semitones"]
    assert all(f["against_range"] is None for f in card["figures"]), "nothing is judged before the range is set"
    assert card["baseline"] == {"days": 1, "needed": 5, "language": "English"}
    assert card["throat"] is None


def test_the_card_carries_the_throat_answer_about_its_own_check():
    rows = _check("2026-12-08", session="old") + _check("2026-12-09", session="new")
    store = _Store(rows, answers=[{"session_id": "old", "throat": "tight"}])
    assert vr.results(store, DAY)["card"]["throat"] is None
    store.answers.append({"session_id": "new", "throat": "slightly_tight"})
    answer = vr.results(store, DAY)
    assert answer["card"]["throat"] == "slightly_tight"
    assert answer["languages"][0]["throat"] == [{"date": "2026-12-08", "answer": "tight"},
                                                 {"date": "2026-12-09", "answer": "slightly_tight"}]


def test_the_card_is_the_newest_day_in_either_language():
    rows = _check("2026-12-08", "en") + _check("2026-12-09", "fr")
    answer = vr.results(_Store(rows), DAY)
    assert (answer["card"]["date"], answer["card"]["language"]) == ("2026-12-09", "French")
    assert answer["card"]["baseline"] == {"days": 1, "needed": 5, "language": "French"}
    assert [e["code"] for e in answer["languages"]] == ["en", "fr"]


# ── every figure, per language ──────────────────────────────────────────────

def test_an_english_check_gives_every_figure_of_its_takes_and_a_french_one_its_spoken_ones_too():
    rows = _check("2026-12-08", "en") + _check("2026-12-09", "fr", session="f") + _french_extras("2026-12-09", "f")
    answer = vr.results(_Store(rows), DAY)
    english = [s["key"] for s in answer["languages"][0]["series"]]
    french = [s["key"] for s in answer["languages"][1]["series"]]
    spoken = [f.key for f in vr.FIGURES if f.group in ("pronunciation", "melody")]
    assert english == [f.key for f in vr.FIGURES if f.group not in ("pronunciation", "melody")]
    assert french == [f.key for f in vr.FIGURES]
    assert not set(spoken) & set(english)
    glide = _series(answer, "glide_kept", "fr")
    assert glide["latest"]["display"] == "80%" and glide["unit"] == "%"
    assert _series(answer, "answer_end", "fr")["latest"]["display"] == "−3.0 semitones"


def test_a_series_carries_its_points_its_scale_and_no_range_before_five_days():
    rows = _check("2026-12-08") + _check("2026-12-09", carried={"level_dbfs": -30.0})
    series = _series(vr.results(_Store(rows), DAY), "carry_loudness")
    assert series["points"] == [{"date": "2026-12-08", "value": 8.0}, {"date": "2026-12-09", "value": 10.0}]
    assert series["band"] is None and series["since_baseline"] is None and series["latest"]["against_range"] is None
    axis = series["axis"]
    assert axis["lo"] < 8.0 < 10.0 < axis["hi"] and len(axis["y_labels"]) == len(axis["x_labels"]) == 5
    # The chart runs from the first day with the figure to the day asked, and says so.
    assert (series["start"], series["end"]) == ("2026-12-08", DAY.isoformat())


# ── the voice app's hoarseness measures (2026-12-01) ────────────────────────

def test_the_hoarseness_measures_come_from_the_aah_and_the_everyday_reading():
    answer = vr.results(_Store(_check("2026-12-09")), DAY)
    shown = {s["key"]: s["latest"]["display"] for s in answer["languages"][0]["series"] if s["group"] == "hoarseness"}
    assert shown == {"avqi": "2.40", "jitter_local": "0.42%", "jitter_ppq5": "0.25%", "shimmer_local": "3.1%",
                     "shimmer_db": "0.28 dB", "shimmer_apq11": "2.6%", "spectral_slope": "−24.0 dB",
                     "spectral_tilt": "−10.5 dB"}


def test_the_hoarseness_index_counts_only_when_its_aah_was_usable():
    """A take with a note stays out of the numbers: the index joins the "aah" to the
    reading, so an "aah" with a note keeps the index out too, and its own jitter."""
    answer = vr.results(_Store(_check("2026-12-09", vowel_status="limited",
                                      hoarse={**HOARSE, "vowel_status": "limited"})), DAY)
    keys = {s["key"] for s in answer["languages"][0]["series"]}
    assert not keys & {"avqi", "spectral_slope", "spectral_tilt", "jitter_local", "shimmer_local"}
    assert "carry_loudness" in keys, "the readings still count"
    no_index = vr.results(_Store(_check("2026-12-09", hoarse=None)), DAY)
    assert "avqi" not in {s["key"] for s in no_index["languages"][0]["series"]}


# ── which takes count ───────────────────────────────────────────────────────

def test_a_take_with_a_note_is_left_out():
    answer = vr.results(_Store(_check("2026-12-09", status="limited")), DAY)
    assert answer["card"] is None, "the everyday reading is limited, so the voice carrying has no figure"
    assert _series(answer, "carry_loudness") is None and _series(answer, "everyday_pitch") is None
    assert _series(answer, "carried_pitch") is not None and _series(answer, "vowel_clarity") is not None


def test_the_newest_take_of_a_kind_is_the_checks_take():
    kept_note = _check("2026-12-09", session="a") + [
        _row("2026-12-09", "a", "reading_en", "08:50", EVERYDAY, status="limited")]
    assert vr.results(_Store(kept_note), DAY)["card"] is None
    recorded_again = _check("2026-12-09", session="b", status="limited") + [
        _row("2026-12-09", "b", "reading_en", "08:50", EVERYDAY)]
    assert vr.results(_Store(recorded_again), DAY)["card"]["figures"][0]["value"] == pytest.approx(8.0)


def test_a_day_with_two_checks_gives_one_value_from_the_newer_check():
    rows = _check("2026-12-09", session="a", at="08:00") + _check(
        "2026-12-09", session="b", at="19:00", carried={"level_dbfs": -28.0})
    series = _series(vr.results(_Store(rows), DAY), "carry_loudness")
    assert series["points"] == [{"date": "2026-12-09", "value": 12.0}]


def test_german_checks_and_an_older_analysis_version_are_left_out():
    german = [_row("2026-12-01", "g", kind, f"10:0{n}", m) for n, (kind, m) in enumerate(
        [("room", {}), ("vowel", VOWEL), ("reading", EVERYDAY), ("reading_carried", CARRIED)])]
    assert vr.results(_Store(german), DAY) == {"date": DAY.isoformat(), "card": None, "languages": []}
    older = _check("2026-12-08", version="voice_check_v1", session="v1")
    newer = _check("2026-12-09", session="v2")
    series = _series(vr.results(_Store(older + newer), DAY), "carry_loudness")
    assert [p["date"] for p in series["points"]] == ["2026-12-09"]


def test_nothing_after_the_day_asked_is_shown():
    rows = _check("2026-12-08") + _check("2026-12-11", carried={"level_dbfs": -20.0})
    answer = vr.results(_Store(rows), DAY)
    assert answer["card"]["date"] == "2026-12-08"
    assert [p["date"] for p in _series(answer, "carry_loudness")["points"]] == ["2026-12-08"]
    assert answer["languages"][0]["baseline"]["days"] == 1


# ── the owner's own range ───────────────────────────────────────────────────

GAINS = (8.0, 8.5, 7.5, 8.0, 8.2)


def _days(gains: tuple[float, ...]) -> list[dict]:
    rows = []
    for n, gain in enumerate(gains):
        rows += _check(f"2026-12-{n + 1:02d}", carried={"level_dbfs": EVERYDAY["level_dbfs"] + gain})
    return rows


def test_the_first_five_days_set_the_range_and_are_not_judged():
    series = _series(vr.results(_Store(_days(GAINS)), DAY), "carry_loudness")
    band = stats.noise_band(GAINS)
    half = stats.minimal_detectable_change(band, 1)
    assert series["band"] == pytest.approx({"centre": band.centre, "low": band.centre - half, "high": band.centre + half})
    assert series["latest"]["against_range"] is None, "a day of the range is not judged against it"
    assert series["since_baseline"] is None, "no day after the range yet"
    assert series["axis"]["lo"] <= series["band"]["low"] and series["axis"]["hi"] >= series["band"]["high"]


def test_a_day_after_the_range_is_usual_higher_or_lower():
    for gain, word in ((8.1, "usual"), (14.0, "higher"), (2.0, "lower")):
        answer = vr.results(_Store(_days(GAINS + (gain,))), DAY)
        assert _series(answer, "carry_loudness")["latest"]["against_range"] == word, gain
        card = answer["card"]["figures"][0]
        assert (card["key"], card["against_range"]) == ("carry_loudness", word)


def test_the_days_after_the_range_are_compared_with_it_as_one_period():
    later = (14.0, 13.5, 14.5)
    series = _series(vr.results(_Store(_days(GAINS + later)), DAY), "carry_loudness")
    verdict = stats.judge_change(GAINS, later)
    assert verdict.real and series["since_baseline"] == "higher"
    same = _series(vr.results(_Store(_days(GAINS + (8.1, 7.9))), DAY), "carry_loudness")
    assert same["since_baseline"] == "no_change_yet"


# ── how a value is written ──────────────────────────────────────────────────

@pytest.mark.parametrize("key,value,text", [
    ("carry_loudness", 8.04, "+8.0 dB"),
    ("carry_clarity", -1.5, "−1.5 dB"),
    ("everyday_pitch", 121.4, "121 Hz"),
    ("everyday_loudness", -40.25, "−40.2 dB"),
    ("glide_kept", 79.6, "80%"),
    ("words_movement", 0.314, "0.31 Bark"),
    ("question_end", 4.0, "+4.0 semitones"),
])
def test_a_value_is_written_with_its_unit_its_sign_and_a_true_minus(key, value, text):
    figure = next(f for f in vr.FIGURES if f.key == key)
    assert vr.display(value, figure) == text


def test_the_numbers_are_sent_rounded_so_two_machines_answer_alike():
    """The engine's own Python and the checkout's differ in the last digit of a log."""
    series = _series(vr.results(_Store(_check("2026-12-09")), DAY), "carry_pitch")
    assert series["latest"]["value"] == round(12 * math.log2(140 / 120), vr.SENT_DECIMALS)
    assert series["points"][0]["value"] == series["latest"]["value"]


def test_every_figure_has_a_key_of_its_own_and_the_card_reads_three_of_them():
    keys = [f.key for f in vr.FIGURES]
    assert len(keys) == len(set(keys))
    assert set(vr.CARD_FIGURES) <= set(keys)
    assert {f.group for f in vr.FIGURES} == {"carry", "everyday", "carried", "vowel", "hoarseness",
                                             "pronunciation", "melody"}
