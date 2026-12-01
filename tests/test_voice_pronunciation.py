"""The two pronunciation measures of the French check (services/voice/pronunciation.py).

Run against tests/formant_synth.py, so every expected value is known: the
synthesiser was told the formants and the pitch. Each test asks whether the
measure reads them back, and whether it tells the French sound from the
English habit it exists to show. After the voice app's own tests of its
French grade ladder (tests/test_french_grades.py there).

These are measurements. No test here asks for a pass or a fail: an English
"oo" is measured and stored like a French "u", and its number says which one
it was. Only a take that cannot be read at all is refused.

Made-up vowels only; nothing here is a recording.
"""
from __future__ import annotations

import json

import numpy as np
import pytest

from services.voice import pronunciation as pron
from services.voice import voice_check as vc
from tests.formant_synth import (
    E, EI_OFFGLIDE, I, O, OU_OFFGLIDE, SR, U, Y, glide, silence, steady, synth_vowel, to_sound,
)

PAD = silence(0.4)
GAP = silence(0.35)


def _glide_from_i(end, seconds: float = 3.6, f0: float = 115.0):
    return to_sound(PAD, synth_vowel(glide(I, end, 1.6, 2.0), seconds, f0=f0), PAD)


def _word(start, end=None) -> np.ndarray:
    return synth_vowel(glide(start, end or start, 0.10, 0.28), 0.32)


def _words(*vowels) -> object:
    pieces = [GAP]
    for vowel in vowels:
        pieces += [_word(*vowel) if isinstance(vowel, list) else _word(vowel), GAP]
    return to_sound(*pieces)


def _measure_glide(sound, usual=None) -> dict:
    return pron.measure_glide(sound, vc.voiced_frames(sound, usual), usual)


def _measure_words(sound, words: int = 8, usual=None) -> dict:
    return pron.measure_words(sound, vc.voiced_frames(sound, usual), words, usual)


FRENCH_WORDS = (O, E, O, E, O, E, O, E)
ENGLISH_WORDS = ([O, OU_OFFGLIDE], [E, EI_OFFGLIDE]) * 4


# ── the "i" to "u" glide ────────────────────────────────────────────────────

def test_a_french_u_keeps_most_of_the_second_formant_of_the_i():
    measured = _measure_glide(_glide_from_i(Y))
    assert measured["i_f2_hz"] == pytest.approx(2250, rel=0.05)
    assert measured["u_f2_hz"] == pytest.approx(1800, rel=0.05)
    assert measured["f2_retention"] == pytest.approx(0.80, abs=0.04)
    assert measured["glide_seconds"] == pytest.approx(3.6, abs=0.15)


def test_an_english_oo_is_measured_too_and_its_number_says_so():
    """The tongue pulled back: the second formant falls to about a third. It
    is a result, not a refusal: this module holds no pass line."""
    measured = _measure_glide(_glide_from_i(U))
    assert measured["f2_retention"] == pytest.approx(0.36, abs=0.05)
    assert measured["f2_retention"] < 0.5 < _measure_glide(_glide_from_i(Y))["f2_retention"]


def test_an_i_held_all_the_way_reads_as_no_rounding():
    assert _measure_glide(to_sound(PAD, synth_vowel(steady(I), 3.6), PAD))["f2_retention"] == pytest.approx(1.0, abs=0.03)


def test_a_glide_that_does_not_start_on_i_is_not_measured():
    with pytest.raises(pron.MeasurementError, match='did not sound like an "i"'):
        _measure_glide(to_sound(PAD, synth_vowel(steady(O), 3.6), PAD))


def test_too_short_a_glide_is_not_measured():
    with pytest.raises(pron.MeasurementError, match="no steady voice of one second"):
        _measure_glide(to_sound(PAD, synth_vowel(steady(I), 0.6), PAD))


def test_a_knock_before_the_glide_does_not_hide_it():
    """The voiced stretches come from voice_check, whose silence line follows
    the voice. With Praat's own line, a noise far over the vowel would have
    left no steady voice to find."""
    samples = np.concatenate([PAD, 0.02 * synth_vowel(glide(I, Y, 1.6, 2.0), 3.6), PAD])
    burst = np.random.default_rng(9).standard_normal(220) * np.exp(-np.arange(220) / 66.0)
    samples[4410:4630] += burst / np.max(np.abs(burst)) * 0.95
    measured = _measure_glide(to_sound(samples, room_dbfs=-85.0))
    assert measured["f2_retention"] == pytest.approx(0.80, abs=0.04)


# ── the words ───────────────────────────────────────────────────────────────

def test_held_french_vowels_barely_move():
    measured = _measure_words(_words(*FRENCH_WORDS))
    assert measured["words_expected"] == measured["words_measured"] == 8
    assert measured["median_drift_bark"] < 0.2
    assert len(measured["words"]) == 8 and all(word["seconds"] == pytest.approx(0.32, abs=0.06) for word in measured["words"])


def test_english_glides_move_about_one_bark():
    """"oh" sliding into "oh-oo" and "ay" into "ay-ee": the movement French
    does not have."""
    measured = _measure_words(_words(*ENGLISH_WORDS))
    assert measured["median_drift_bark"] > 0.8
    assert all(word["drift_bark"] > 0.5 for word in measured["words"])


def test_the_figure_is_the_middle_of_the_words():
    """One glided word in eight does not move it: one slip, or one word the
    tracker misreads, is not the speaker's habit."""
    measured = _measure_words(_words([O, OU_OFFGLIDE], E, O, E, O, E, O, E))
    assert measured["median_drift_bark"] < 0.2
    assert max(word["drift_bark"] for word in measured["words"]) > 0.5


def test_the_words_are_reported_in_the_order_they_were_said():
    measured = _measure_words(_words(*FRENCH_WORDS))
    starts = [word["at_s"] for word in measured["words"]]
    assert starts == sorted(starts)
    first, second = measured["words"][0], measured["words"][1]
    assert first["early_f2_hz"] < 1100 < second["early_f2_hz"], 'an "o", then an "e"'


def test_one_or_two_missing_words_are_measured_and_counted():
    measured = _measure_words(_words(*FRENCH_WORDS[:6]))
    assert (measured["words_expected"], measured["words_measured"]) == (8, 6)


def test_too_few_words_are_not_measured():
    with pytest.raises(pron.MeasurementError, match="5 separate words were found, and the list has 8"):
        _measure_words(_words(*FRENCH_WORDS[:5]))


def test_words_run_together_are_not_measured():
    with pytest.raises(pron.MeasurementError, match="no separate words were found"):
        _measure_words(to_sound(GAP, synth_vowel(steady(O), 1.5), GAP))


def test_a_stray_short_sound_is_not_taken_for_a_word():
    """With more voiced stretches than words, the longest are the vowels."""
    click = synth_vowel(steady(E), 0.15)
    pieces = [GAP, click, GAP]
    for vowel in FRENCH_WORDS:
        pieces += [_word(vowel), GAP]
    measured = _measure_words(to_sound(*pieces))
    assert measured["words_measured"] == 8
    assert min(word["seconds"] for word in measured["words"]) > 0.25


# ── the speaker's own ceiling ───────────────────────────────────────────────

def test_the_formant_ceiling_follows_the_usual_pitch_and_not_the_take():
    """The ceiling switches at 165 Hz. A take said a little higher than usual
    must be read with the same ceiling as every other take of the speaker."""
    assert pron.formant_ceiling(150.0) == 5000.0 and pron.formant_ceiling(180.0) == 5500.0
    high_take = _glide_from_i(Y, f0=175.0)
    assert _measure_glide(high_take)["formant_ceiling_hz"] == 5500.0, "no history: the take's own pitch"
    assert _measure_glide(high_take, usual=150.0)["formant_ceiling_hz"] == 5000.0
    assert _measure_glide(_glide_from_i(Y), usual=150.0)["formant_ceiling_hz"] == 5000.0


# ── the block that is stored ────────────────────────────────────────────────

def test_the_block_names_its_ruleset_and_its_task_and_is_json_safe():
    sound = _glide_from_i(Y)
    block = pron.measure(vc.KIND_GLIDE, sound, vc.voiced_frames(sound))
    assert block["ruleset"] == pron.PRONUNCIATION_VERSION == "pronunciation_v1" and block["task"] == "glide"
    assert json.loads(json.dumps(block)) == block
    words = _words(*FRENCH_WORDS)
    block = pron.measure(vc.KIND_WORDS, words, vc.voiced_frames(words), items=8)
    assert block["task"] == "words" and json.loads(json.dumps(block)) == block


def test_the_block_holds_no_pass_and_no_grade():
    """The ladder's thresholds stay in the ladder. A reader compares the
    numbers with the owner's own earlier takes."""
    sound = _glide_from_i(U)
    block = pron.measure(vc.KIND_GLIDE, sound, vc.voiced_frames(sound))
    flat = json.dumps(block)
    assert not any(word in flat for word in ("passed", "threshold", "grade", "criteria", "score"))


def test_only_the_two_tasks_are_measured_here():
    sound = _glide_from_i(Y)
    frames = vc.voiced_frames(sound)
    with pytest.raises(ValueError):
        pron.measure(vc.KIND_READING, sound, frames)
    with pytest.raises(ValueError):
        pron.measure(vc.KIND_WORDS, sound, frames)        # a list needs its number of words
    assert pron.TASKS == (vc.KIND_GLIDE, vc.KIND_WORDS)
    assert set(pron.TASKS) <= set(vc.TAKE_KINDS)


def test_the_two_tasks_are_judged_as_recordings_by_the_voice_check():
    """Level, the room under them and enough voice: the same rules as every
    other take, with their own lines for how much voice a task holds."""
    glide_take = vc.measure_take(_glide_from_i(Y), vc.KIND_GLIDE)
    assert vc.judge_take(glide_take).status == vc.STATUS_USABLE and glide_take.voiced_seconds > 3.0
    words_take = vc.measure_take(_words(*FRENCH_WORDS), vc.KIND_WORDS)
    assert vc.judge_take(words_take).status == vc.STATUS_USABLE and 2.0 < words_take.voiced_seconds < 3.0
    short = vc.measure_take(to_sound(PAD, synth_vowel(steady(I), 1.2), PAD), vc.KIND_GLIDE)
    assert vc.judge_take(short).status == vc.STATUS_REJECTED


def test_bark_scale_sanity():
    assert pron.hz_to_bark(1000) == pytest.approx(8.5, abs=0.2)
    assert pron.hz_to_bark(2000) > pron.hz_to_bark(1000) > pron.hz_to_bark(500)
    assert SR == 44100
