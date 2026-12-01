# Brought over from B-macs/health-voice-training@4fe534f (tests/test_voice_check.py), 2026-11-30.
# The test bodies are unchanged; the made-up voices come from tests/voice_synth.py.
"""The voice-check measures, against signals whose answer is known.

Every signal here is built so the right value can be worked out by hand: a
harmonic series with chosen amplitudes has a known band ratio and a known
first-to-second harmonic difference, a signal scaled by two is 6.02 dB louder,
and a reading made of voiced stretches and pauses holds a known number of
voiced seconds. A real voice is not used: these tests ask whether the code
reads what is there, not what a voice should measure.
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pytest

from services.voice import voice_check as vc
from services.voice.audio import concatenate
from services.voice.avqi import compute_avqi
from services.voice.window import standardize_sample
from tests.voice_synth import SR, synth_voice
from tests.voice_synth import harmonics as _harmonics
from tests.voice_synth import reading as _reading
from tests.voice_synth import room as _room
from tests.voice_synth import sound as _sound
from tests.voice_synth import vowel as _vowel


# ---- Level ------------------------------------------------------------------

def test_level_follows_the_gain_of_the_file_exactly():
    """Level is the one measure the first protocol threw away. Twice the
    amplitude is 6.02 dB, and nothing in the module may normalise it out."""
    samples = _vowel()
    quiet = vc.measure_take(_sound(samples), vc.KIND_VOWEL)
    loud = vc.measure_take(_sound(2.0 * samples), vc.KIND_VOWEL)
    assert loud.level_dbfs - quiet.level_dbfs == pytest.approx(20 * math.log10(2.0), abs=0.05)


def test_quality_measures_do_not_follow_the_gain():
    samples = _vowel()
    quiet = vc.measure_take(_sound(samples), vc.KIND_VOWEL)
    loud = vc.measure_take(_sound(2.0 * samples), vc.KIND_VOWEL)
    assert loud.upper_tone_share_db == pytest.approx(quiet.upper_tone_share_db, abs=0.05)
    assert loud.pitch_median_hz == pytest.approx(quiet.pitch_median_hz, abs=0.2)
    assert loud.lowest_tone_dominance_db == pytest.approx(quiet.lowest_tone_dominance_db, abs=0.1)


def test_level_is_read_on_the_voice_and_not_on_the_pauses():
    """A reading with long pauses is not a quieter reading. The first
    protocol's RMS over a whole window fell with every pause in it."""
    samples, _ = _reading(pause=0.35)
    spaced, _ = _reading(pause=1.2)
    close = vc.measure_take(_sound(samples), vc.KIND_READING)
    far = vc.measure_take(_sound(spaced), vc.KIND_READING)
    assert far.level_dbfs == pytest.approx(close.level_dbfs, abs=0.3)
    whole_file = vc.level_dbfs(spaced)
    assert whole_file < far.level_dbfs - 2.0


# ---- Voiced speech and pitch ------------------------------------------------

def test_voiced_seconds_count_the_voice_and_drop_the_pauses():
    samples, voiced_in = _reading()
    measures = vc.measure_take(_sound(samples), vc.KIND_READING)
    assert measures.voiced_seconds == pytest.approx(voiced_in, abs=0.4)
    joined = vc.voiced_only(vc.prepare(_sound(samples)))
    assert joined.duration == pytest.approx(measures.voiced_seconds, abs=0.01)
    assert joined.duration < samples.size / SR - 2.0


def test_unvoiced_noise_between_words_is_not_counted_as_voice():
    """Fricatives are noise, not voice. A burst of hiss between two voiced
    stretches must not join them."""
    hiss = 0.05 * np.random.default_rng(9).standard_normal(int(0.25 * SR))
    voice = 0.3 * synth_voice(1.5, f0=125.0, seed=4)
    signal = np.concatenate([np.zeros(int(0.3 * SR)), voice, hiss, voice, np.zeros(int(0.3 * SR))])
    measures = vc.measure_take(_sound(signal + _room(signal.size / SR)), vc.KIND_READING)
    assert measures.voiced_seconds == pytest.approx(3.0, abs=0.25)


def test_speaking_pitch_is_the_median_of_the_voiced_frames():
    samples, _ = _reading()
    measures = vc.measure_take(_sound(samples), vc.KIND_READING)
    assert 118.0 <= measures.pitch_median_hz <= 135.0
    assert measures.pitch_p05_hz < measures.pitch_median_hz < measures.pitch_p95_hz
    assert measures.pitch_sd_st > 0.5
    held = vc.measure_take(_sound(_vowel(f0=150.0)), vc.KIND_VOWEL)
    assert held.pitch_median_hz == pytest.approx(150.0, abs=0.5)
    assert held.pitch_sd_st < 0.2


# ---- The two pitch guards ---------------------------------------------------

def _doubled_period(seconds: float = 3.0) -> np.ndarray:
    """A 200 Hz voice with a faint 100 Hz subharmonic: the signal a pitch
    tracker settles an octave low on."""
    amplitudes = {2 * k: 1.0 / k for k in range(1, 13)}
    amplitudes[1] = 0.02
    return _harmonics(100.0, amplitudes, seconds)


def test_a_take_tracked_an_octave_low_corrects_itself(monkeypatch):
    """With no earlier pitch to go by, the range comes from the take. Forced
    here onto the subharmonic, the take gives itself away -- its "first
    harmonic" holds no energy -- and is tracked again an octave up."""
    monkeypatch.setattr(vc, "analysis_range", lambda sound, *width: (60.0, 150.0))
    frames = vc.voiced_frames(vc.prepare(_sound(_doubled_period())))
    assert frames.range_source == "octave_corrected"
    assert float(np.median(frames.f0[frames.voiced])) == pytest.approx(200.0, abs=1.0)


def test_the_low_octave_alone_reads_an_impossible_first_harmonic(monkeypatch):
    """The reading the correction keys on, pinned so the threshold cannot
    drift away from what an octave-low track actually produces."""
    sound = vc.prepare(_sound(_doubled_period()))
    low = vc._track(sound, 60.0, 150.0, "this_take")
    assert float(np.median(low.f0[low.voiced])) == pytest.approx(100.0, abs=1.0)
    assert vc.lowest_tone_dominance_db(sound, low) < vc.OCTAVE_LOW_DOMINANCE_DB - 10.0


def test_the_speakers_own_pitch_keeps_the_tracker_on_the_right_octave(monkeypatch):
    monkeypatch.setattr(vc, "analysis_range", lambda sound, *width: (60.0, 150.0))
    measures = vc.measure_take(_sound(_doubled_period()), vc.KIND_VOWEL, expected_pitch_hz=200.0)
    assert measures.pitch_range_source == "own_pitch"
    assert measures.pitch_median_hz == pytest.approx(200.0, abs=1.0)


def test_frames_far_from_the_takes_own_pitch_are_dropped_and_counted():
    """Guard three. A short stretch 15 semitones above the rest is a slip, not
    intonation: it leaves the voiced frames, and the share dropped is kept so
    the verdict can say the tracker was unsure."""
    low = 0.3 * synth_voice(2.5, f0=120.0, seed=11)
    high = 0.3 * synth_voice(0.4, f0=290.0, seed=12)
    sound = vc.prepare(_sound(np.concatenate([low, high])))
    frames = vc._track(sound, 60.0, 700.0, "this_take")
    assert float(np.max(frames.f0)) < 200.0
    assert frames.slip_fraction == pytest.approx(0.4 / 2.9, abs=0.04)
    measures = vc.TakeMeasures(kind=vc.KIND_VOWEL, duration_s=2.9, sample_rate_hz=SR, level_dbfs=-20.0,
                               voiced_seconds=3.2, pitch_slip_fraction=frames.slip_fraction)
    quality = vc.judge_take(measures)
    assert quality.status == vc.STATUS_LIMITED
    assert any("pitch could not be followed" in w for w in quality.warnings)


def test_ordinary_intonation_is_not_dropped_as_a_slip():
    samples, _ = _reading()
    measures = vc.measure_take(_sound(samples), vc.KIND_READING)
    assert measures.pitch_slip_fraction == 0.0


def test_own_pitch_range_cannot_reach_half_or_double():
    floor, ceiling = vc._own_range(150.0)
    assert floor > 75.0 and ceiling < 300.0
    assert floor < 150.0 * 2 ** (-5 / 12) and ceiling > 150.0 * 2 ** (9 / 12)


# ---- Upper tones and the lowest tone ----------------------------------------

def test_upper_tone_share_reads_a_known_band_ratio():
    """Fifteen harmonics below 2 kHz at full amplitude, fifteen between 2 and
    4 kHz at a tenth: the upper band holds a hundredth of the energy, -20 dB."""
    amplitudes = {k: 1.0 for k in range(1, 16)}
    amplitudes.update({k: 0.1 for k in range(16, 31)})
    measures = vc.measure_take(_sound(_harmonics(130.0, amplitudes, 3.0)), vc.KIND_VOWEL)
    assert measures.upper_tone_share_db == pytest.approx(-20.0, abs=0.5)


def test_stronger_upper_harmonics_raise_the_upper_tone_share():
    base = {k: 1.0 / k for k in range(1, 31)}
    bright = {k: (1.0 / k if k < 16 else 3.0 / k) for k in range(1, 31)}
    dull = vc.measure_take(_sound(_harmonics(130.0, base, 3.0)), vc.KIND_VOWEL)
    ringing = vc.measure_take(_sound(_harmonics(130.0, bright, 3.0)), vc.KIND_VOWEL)
    assert ringing.upper_tone_share_db - dull.upper_tone_share_db == pytest.approx(20 * math.log10(3.0), abs=0.5)
    assert ringing.alpha_ratio_db > dull.alpha_ratio_db


def test_lowest_tone_dominance_reads_the_two_known_harmonics():
    amplitudes = {1: 1.0, 2: 0.5, 3: 0.3, 4: 0.2, 5: 0.1}
    measures = vc.measure_take(_sound(_harmonics(140.0, amplitudes, 3.0)), vc.KIND_VOWEL)
    assert measures.lowest_tone_dominance_db == pytest.approx(20 * math.log10(2.0), abs=0.5)


def test_lowest_tone_dominance_holds_under_vibrato():
    """Each frame finds its two peaks at its own pitch, so a pitch that moves
    3% either way does not move the answer."""
    amplitudes = {1: 1.0, 2: 0.5, 3: 0.3, 4: 0.2, 5: 0.1}
    measures = vc.measure_take(_sound(_harmonics(140.0, amplitudes, 3.0, vibrato=0.03)), vc.KIND_VOWEL)
    assert measures.lowest_tone_dominance_db == pytest.approx(20 * math.log10(2.0), abs=1.0)


# ---- Quality ----------------------------------------------------------------

def test_a_clean_vowel_and_a_long_reading_are_usable():
    vowel = vc.measure_take(_sound(_vowel(seconds=4.0)), vc.KIND_VOWEL)
    assert vc.judge_take(vowel).status == vc.STATUS_USABLE
    reading_samples, _ = _reading(stretches=(1.6,) * 8)
    reading = vc.measure_take(_sound(reading_samples), vc.KIND_READING)
    quality = vc.judge_take(reading)
    assert quality.status == vc.STATUS_USABLE, quality.reasons + quality.warnings
    assert quality.ruleset == vc.VOICE_CHECK_QC_VERSION


def test_a_short_reading_is_kept_but_marked_limited():
    reading_samples, voiced_in = _reading(stretches=(0.9,) * 6)
    assert vc.MIN_VOICED_SECONDS_REJECT[vc.KIND_READING] < voiced_in < vc.MIN_VOICED_SECONDS_USABLE[vc.KIND_READING]
    quality = vc.judge_take(vc.measure_take(_sound(reading_samples), vc.KIND_READING))
    assert quality.status == vc.STATUS_LIMITED
    assert any("steadier" in w for w in quality.warnings)


def test_a_take_with_too_little_voice_is_rejected():
    quality = vc.judge_take(vc.measure_take(_sound(_vowel(seconds=0.8)), vc.KIND_VOWEL))
    assert quality.status == vc.STATUS_REJECTED
    assert any("needs" in r for r in quality.reasons)


def test_a_clipped_take_is_rejected():
    samples = np.clip(8.0 * _vowel(), -1.0, 1.0)
    quality = vc.judge_take(vc.measure_take(_sound(samples), vc.KIND_VOWEL))
    assert quality.status == vc.STATUS_REJECTED
    assert any("clipped" in r for r in quality.reasons)


def test_a_loud_room_is_rejected_and_a_middling_one_is_limited():
    vowel = _sound(0.3 * synth_voice(4.0, f0=150.0, seed=3))
    level = vc.measure_take(vowel, vc.KIND_VOWEL).level_dbfs
    loud_room = _sound(_room(2.0, level_dbfs=level - 12.0))
    middling_room = _sound(_room(2.0, level_dbfs=level - 25.0))
    rejected = vc.judge_take(vc.measure_take(vowel, vc.KIND_VOWEL, room=loud_room))
    limited = vc.judge_take(vc.measure_take(vowel, vc.KIND_VOWEL, room=middling_room))
    assert rejected.status == vc.STATUS_REJECTED and any("room" in r for r in rejected.reasons)
    assert limited.status == vc.STATUS_LIMITED and any("room" in w for w in limited.warnings)


def test_the_room_take_stands_for_the_noise_under_the_other_takes():
    room = _sound(_room(2.0, level_dbfs=-62.0))
    measures = vc.measure_take(_sound(_vowel()), vc.KIND_VOWEL, room=room)
    assert measures.noise_source == "room_take"
    assert measures.noise_dbfs == pytest.approx(-62.0, abs=0.2)
    assert measures.snr_db == pytest.approx(measures.level_dbfs + 62.0, abs=0.2)


def test_a_known_room_level_stands_in_for_the_room_take():
    """A server gets the takes of a check one at a time and keeps the room's
    number, not its audio. The number must judge the later takes exactly as
    the room take itself would."""
    room = _sound(_room(2.0, level_dbfs=-62.0))
    vowel = _sound(_vowel())
    level = vc.measure_take(room, vc.KIND_ROOM).noise_dbfs
    with_audio = vc.measure_take(vowel, vc.KIND_VOWEL, room=room)
    with_number = vc.measure_take(vowel, vc.KIND_VOWEL, room_noise=level)
    assert with_number.noise_source == "room_take"
    assert with_number.snr_db == pytest.approx(with_audio.snr_db, abs=1e-9)
    assert vc.judge_take(with_number).as_dict() == vc.judge_take(with_audio).as_dict()


def test_a_vowel_with_no_quiet_part_reports_no_noise_figure():
    """A trimmed held vowel is voice from end to end. Its own quietest moment
    is the vowel, not the room, so no noise figure is made up from it."""
    measures = vc.measure_take(_sound(0.3 * synth_voice(3.5, f0=150.0, seed=3)), vc.KIND_VOWEL)
    assert measures.noise_dbfs is None and measures.snr_db is None
    assert vc.judge_take(measures).status == vc.STATUS_USABLE


def test_digital_silence_between_words_marks_the_take_as_processed():
    """A raw microphone never records exact silence. Pauses at zero mean the
    phone gated the sound, and then level and upper tones are the phone's."""
    stretches = [0.3 * synth_voice(1.5, f0=f0, seed=int(f0)) for f0 in (120.0, 130.0, 125.0, 135.0, 128.0, 122.0)]
    gap = np.zeros(int(0.4 * SR))
    samples = np.concatenate([part for stretch in stretches for part in (gap, stretch)] + [gap])
    quality = vc.judge_take(vc.measure_take(_sound(samples), vc.KIND_READING))
    assert quality.processing_suspected
    assert quality.status == vc.STATUS_LIMITED
    assert any("processed" in w for w in quality.warnings)


def test_a_processed_take_stores_finite_numbers_only():
    """Exact zeros have no level in dB. The row stores a floor value, not
    minus infinity, so it stays valid JSON, and it gives no voice-to-room
    figure: 170 dB above a noise gate says nothing about the room."""
    import json

    stretch = 0.3 * synth_voice(2.0, f0=125.0, seed=7)
    gap = np.zeros(int(0.5 * SR))
    measures = vc.measure_take(_sound(np.concatenate([gap, stretch, gap, stretch, gap, stretch, gap])), vc.KIND_READING)
    assert measures.noise_dbfs == vc.DIGITAL_SILENCE_DBFS
    assert measures.snr_db is None
    json.dumps(measures.as_dict(), allow_nan=False)


def test_a_silent_room_take_marks_the_check_as_processed():
    silent_room = _sound(np.zeros(2 * SR))
    room = vc.measure_take(silent_room, vc.KIND_ROOM)
    assert room.noise_dbfs == vc.DIGITAL_SILENCE_DBFS
    assert vc.judge_take(room).processing_suspected
    vowel = vc.measure_take(_sound(0.3 * synth_voice(3.5, f0=150.0, seed=3)), vc.KIND_VOWEL, room=silent_room)
    quality = vc.judge_take(vowel)
    assert quality.processing_suspected and quality.status == vc.STATUS_LIMITED


def test_a_real_room_under_the_pauses_is_not_called_processed():
    samples, _ = _reading(stretches=(1.6,) * 8)
    quality = vc.judge_take(vc.measure_take(_sound(samples), vc.KIND_READING))
    assert not quality.processing_suspected


def test_an_unknown_take_kind_is_refused():
    with pytest.raises(vc.TakeError):
        vc.measure_take(_sound(_vowel()), "humming")


def test_a_room_take_carries_only_its_level():
    measures = vc.measure_take(_sound(_room(2.0, level_dbfs=-58.0)), vc.KIND_ROOM)
    assert measures.level_dbfs == pytest.approx(-58.0, abs=0.2)
    assert measures.pitch_median_hz is None and measures.cpps_db is None
    assert vc.judge_take(measures).status == vc.STATUS_USABLE


# ---- The hoarseness index on voiced speech ----------------------------------

def test_avqi_on_one_chunk_is_the_app_formula_on_vowel_plus_voiced_speech():
    vowel = _sound(_vowel(seconds=4.0))
    reading_samples, _ = _reading(stretches=(0.9, 0.8, 0.9, 0.8))
    result = vc.avqi_balanced(vowel, _sound(reading_samples))
    assert result["chunks"] == 1
    window = standardize_sample(vc.prepare(vowel), "sv").sound
    speech = vc.voiced_only(vc.prepare(_sound(reading_samples)))
    first_three = speech.extract_part(0.0, 3.0)
    assert result["avqi"] == pytest.approx(compute_avqi(concatenate(window, first_three)).raw_avqi, rel=1e-9)


def test_avqi_averages_balanced_chunks_of_a_longer_reading():
    reading_samples, voiced_in = _reading(stretches=(1.6,) * 8)
    result = vc.avqi_balanced(_sound(_vowel(seconds=4.0)), _sound(reading_samples))
    assert result["chunks"] == int(result["voiced_speech_seconds"] // 3)
    assert result["chunks"] >= 3
    assert result["avqi"] == pytest.approx(float(np.mean(result["chunk_scores"])), rel=1e-12)
    assert not result["speech_short"]


def test_avqi_is_withheld_when_the_reading_holds_too_little_voice():
    short = np.concatenate([np.zeros(int(0.3 * SR)), 0.3 * synth_voice(1.2, f0=125.0, seed=2), np.zeros(int(0.3 * SR))])
    assert vc.avqi_balanced(_sound(_vowel(seconds=4.0)), _sound(short + _room(short.size / SR))) is None


# ---- One check's takes against each other ------------------------------------

def test_session_summary_reads_the_carried_voice_against_the_everyday_one():
    everyday_samples, _ = _reading()
    everyday = vc.measure_take(_sound(everyday_samples), vc.KIND_READING)
    carried = vc.measure_take(_sound(2.0 * everyday_samples), vc.KIND_READING_CARRIED)
    summary = vc.session_summary({vc.KIND_READING: everyday, vc.KIND_READING_CARRIED: carried})
    assert summary["carry_gain_db"] == pytest.approx(6.02, abs=0.05)
    assert summary["carry_pitch_rise_st"] == pytest.approx(0.0, abs=0.05)
    assert summary["carry_upper_tone_change_db"] == pytest.approx(0.0, abs=0.05)


def test_session_summary_reads_a_pitch_rise_in_semitones():
    low = vc.TakeMeasures(kind=vc.KIND_READING, duration_s=20, sample_rate_hz=SR, level_dbfs=-30.0, pitch_median_hz=120.0)
    high = vc.TakeMeasures(kind=vc.KIND_READING_CARRIED, duration_s=20, sample_rate_hz=SR, level_dbfs=-22.0, pitch_median_hz=150.0)
    summary = vc.session_summary({vc.KIND_READING: low, vc.KIND_READING_CARRIED: high})
    assert summary["carry_gain_db"] == pytest.approx(8.0)
    assert summary["carry_pitch_rise_st"] == pytest.approx(12 * math.log2(150 / 120))


def test_session_summary_without_a_carried_reading_is_all_unknown():
    only = {vc.KIND_READING: vc.TakeMeasures(kind=vc.KIND_READING, duration_s=20, sample_rate_hz=SR, level_dbfs=-30.0)}
    assert set(vc.session_summary(only).values()) == {None}


# ---- The module's own rules --------------------------------------------------

@pytest.mark.parametrize("module", ["voice_check.py", "tracking_stats.py", "take_table.py", "avqi.py", "audio.py",
                                    "praat_metrics.py", "window.py"])
def test_the_voice_modules_do_not_touch_the_screen(module):
    """The engine has no Streamlit (tests/test_no_streamlit_in_services.py checks every
    module of services/; this names the voice package's own files)."""
    source = (Path(vc.__file__).parent / module).read_text(encoding="utf-8")
    assert "import streamlit" not in source and "from streamlit" not in source


def test_no_take_is_normalised_before_its_level_is_read():
    """`Scale intensity` is what services/voice/avqi.py does to the copy it
    measures the index on. It must not appear in voice_check.py."""
    source = Path(vc.__file__).read_text(encoding="utf-8")
    assert "Scale intensity" not in source


# ── the voice app's measures on a held vowel (v3, 2026-12-01) ───────────────

def test_a_held_vowel_records_the_voice_apps_jitter_and_shimmer_on_its_own_window():
    """On the voice app's 3 s window with that window's own range, so the numbers
    mean what they meant in the voice app."""
    from services.voice.praat_metrics import SV_CS_RANGE_WIDTH, analysis_range, compute_jitter, compute_shimmer
    from services.voice.window import standardize_sample

    sound = _sound(synth_voice(4.0, f0=140.0, seed=21))
    measures = vc.measure_take(sound, vc.KIND_VOWEL)
    window = standardize_sample(vc.prepare(sound), "sv").sound
    pitch_range = analysis_range(window, SV_CS_RANGE_WIDTH)
    jitter, shimmer = compute_jitter(window, pitch_range), compute_shimmer(window, pitch_range)
    assert measures.jitter_local_pct == pytest.approx(jitter["jitter_local_pct"])
    assert measures.jitter_ppq5_pct == pytest.approx(jitter["jitter_ppq5_pct"])
    assert measures.shimmer_local_pct == pytest.approx(shimmer["shimmer_local_pct"])
    assert measures.shimmer_local_db == pytest.approx(shimmer["shimmer_local_db"])
    assert measures.shimmer_apq11_pct == pytest.approx(shimmer["shimmer_apq11_pct"])
    assert 0.0 <= measures.jitter_local_pct < 5.0 and 0.0 <= measures.shimmer_local_pct < 20.0


def test_only_a_held_vowel_with_a_window_records_them():
    reading = vc.measure_take(_sound(synth_voice(4.0, f0=140.0, seed=22)), vc.KIND_READING)
    assert reading.jitter_local_pct is None and reading.shimmer_local_db is None
    short = vc.measure_take(_sound(synth_voice(1.2, f0=140.0, seed=23)), vc.KIND_VOWEL)
    assert short.jitter_local_pct is None, "no 3 s window, no number"


def test_the_hoarseness_index_also_returns_the_formulas_slope_and_tilt():
    """The voice app's "LTAS slope" and "LTAS tilt": the formula's own inputs on
    the joined vowel and speech, chunk by chunk, and their mean."""
    from services.voice.avqi import compute_avqi
    from services.voice.audio import concatenate
    from services.voice.window import standardize_sample

    vowel = _sound(synth_voice(4.0, f0=140.0, seed=24))
    reading = _sound(synth_voice(7.0, f0=130.0, seed=25))
    result = vc.avqi_balanced(vowel, reading)
    window = standardize_sample(vc.prepare(vowel), "sv").sound
    speech = vc.voiced_only(vc.prepare(reading))
    chunks = [speech.extract_part(i * vc.AVQI_CHUNK_SECONDS, (i + 1) * vc.AVQI_CHUNK_SECONDS)
              for i in range(int(speech.duration // vc.AVQI_CHUNK_SECONDS))]
    parts = [compute_avqi(concatenate(window, chunk)) for chunk in chunks]
    assert result["chunks"] == len(parts) >= 1
    assert result["slope_db"] == pytest.approx(np.mean([p.slope_db for p in parts]))
    assert result["tilt_db"] == pytest.approx(np.mean([p.tilt_db for p in parts]))
