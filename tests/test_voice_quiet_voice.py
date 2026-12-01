"""A quiet voice is measured: a noise that is not voice does not decide what counts as voice.

The owner's first check from the phone (2026-12-01) showed four faults that
all fall on a quiet voice, the voice this check is for.

1. The tap on Stop was recorded at the end of a reading, far over the
   loudest syllable. Praat's pitch tracker calls a frame silent when it is
   about 30 dB under the loudest SAMPLE of the sound, so the tap moved that
   line up and the quieter syllables fell under it: about half of the voice
   was counted, and the level, read over the louder half only, came out
   about 2 dB too high. The take was judged usable. voice_check._track now
   measures the line from the loudest VOICED moment.
2. A take was refused as "too quiet to measure" under -50 dBFS. On the
   phone's raw capture an everyday voice reads only a few decibels over
   that, well clear of the room. A refused take is stored nowhere, so the
   quietest takes would have left no trace.
3. The room's level was the mean of the room take. A rustle in its last half
   second raised it by about 3 dB, and every take is judged by its distance
   to the room. voice_check.room_noise_dbfs now reads the steady level (the
   median).
4. A take was called "processed by the phone" when its quiet parts fell under
   -85 dBFS. A raw room take from the phone read within a decibel of that.

The numbers in these tests are made up to stand at such levels; none is a
recording's own value.

Made-up voices only (tests/voice_synth.py): a reading whose every second
stretch is 20 dB quieter, with a short noise put where no voice is.
"""
from __future__ import annotations

import math

import numpy as np
import pytest

from services.voice import voice_check as vc
from services.voice.praat_metrics import analysis_range
from tests.voice_synth import SR, room, sound, synth_voice

STRETCH_SECONDS = 1.2
PITCHES = (118.0, 131.0, 124.0, 140.0, 112.0, 128.0, 135.0, 121.0)
VOICE_SECONDS = STRETCH_SECONDS * len(PITCHES)


def _reading(loud: float = 0.3, quiet: float = 0.03, room_dbfs: float = -85.0) -> np.ndarray:
    """Eight voiced stretches with pauses; every second stretch at `quiet`."""
    parts = [np.zeros(int(0.6 * SR))]
    for index, f0 in enumerate(PITCHES):
        gain = loud if index % 2 == 0 else quiet
        parts += [gain * synth_voice(STRETCH_SECONDS, f0=f0, seed=60 + index), np.zeros(int(0.4 * SR))]
    signal = np.concatenate(parts)
    return signal + room(signal.size / SR, seed=77, level_dbfs=room_dbfs)


def _with_noise(samples: np.ndarray, at_seconds: float, peak: float = 0.95) -> np.ndarray:
    """The take with a 5 ms burst of noise at `at_seconds`, its loudest sample at `peak`."""
    n = int(0.005 * SR)
    burst = np.random.default_rng(9).standard_normal(n) * np.exp(-np.arange(n) / (0.0015 * SR))
    burst = burst / np.max(np.abs(burst)) * peak
    out = samples.copy()
    start = int(at_seconds * SR)
    out[start:start + n] += burst
    return out


def _db(a: float) -> float:
    return 20.0 * math.log10(a)


@pytest.fixture(scope="module")
def clean() -> vc.TakeMeasures:
    return vc.measure_take(sound(_reading()), vc.KIND_READING)


# ── the tap ─────────────────────────────────────────────────────────────────

def test_the_made_up_reading_holds_the_voice_put_into_it(clean):
    assert clean.voiced_seconds == pytest.approx(VOICE_SECONDS, abs=0.5)
    assert clean.voiced_peak_dbfs == pytest.approx(clean.peak_dbfs, abs=0.01)


@pytest.mark.parametrize("where", ["in the lead-in", "between two words", "at the very end"])
def test_a_noise_louder_than_the_voice_does_not_take_the_quiet_syllables_away(clean, where):
    samples = _reading()
    at = {"in the lead-in": 0.2, "between two words": 0.6 + STRETCH_SECONDS + 0.2,
          "at the very end": samples.size / SR - 0.05}[where]
    noisy = vc.measure_take(sound(_with_noise(samples, at)), vc.KIND_READING)
    assert noisy.peak_dbfs > noisy.voiced_peak_dbfs + 15, "the noise is the take's loudest sample by far"
    assert noisy.voiced_seconds == pytest.approx(clean.voiced_seconds, abs=0.05)
    assert noisy.level_dbfs == pytest.approx(clean.level_dbfs, abs=0.05)
    assert noisy.voiced_peak_dbfs == pytest.approx(clean.voiced_peak_dbfs, abs=0.05)
    assert noisy.pitch_median_hz == pytest.approx(clean.pitch_median_hz, abs=0.5)
    assert noisy.cpps_db == pytest.approx(clean.cpps_db, abs=0.1)


def test_praats_own_line_alone_loses_half_of_that_voice(clean):
    """What the fault was, so the test above cannot pass on a take that never
    had it: with the line measured from the loudest sample, the quiet
    stretches are silence and the level reads the loud half."""
    take = sound(_with_noise(_reading(), 0.2))
    floor, ceiling = analysis_range(take)
    times, f0 = vc._f0_frames(take, floor, ceiling, vc.PRAAT_SILENCE_THRESHOLD)
    counted = float((f0 > 0).sum() * vc.PITCH_STEP_SECONDS)
    assert counted < 0.6 * clean.voiced_seconds
    loud_only = vc._samples(take)[vc._sample_mask(vc._samples(take).size, SR, times[f0 > 0])]
    assert vc.level_dbfs(loud_only) > clean.level_dbfs + 2.0


def test_the_line_sits_thirty_db_under_the_loudest_voice():
    samples = _reading()
    quiet_take = vc.voiced_frames(sound(samples))
    assert quiet_take.silence_threshold == vc.PRAAT_SILENCE_THRESHOLD, "the loudest sample is voice: Praat's own pass"
    noisy = _with_noise(samples, 0.2)
    frames = vc.voiced_frames(sound(noisy))
    loudest_voice = float(np.max(np.abs(samples)))
    assert frames.silence_threshold == pytest.approx(
        vc.PRAAT_SILENCE_THRESHOLD * loudest_voice / float(np.max(np.abs(noisy))), rel=0.02)
    assert _db(frames.silence_threshold * float(np.max(np.abs(noisy)))) == pytest.approx(
        _db(loudest_voice) + _db(vc.PRAAT_SILENCE_THRESHOLD), abs=0.2)


def test_a_take_whose_loudest_sample_is_voice_is_tracked_once_by_praats_own_call(monkeypatch):
    """v2 gives v1's numbers on such a take: no second pass runs."""
    calls: list[str] = []
    real = vc.call

    def spy(obj, command, *args):
        calls.append(command)
        return real(obj, command, *args)

    monkeypatch.setattr(vc, "call", spy)
    vc._track(sound(_reading()), 80.0, 250.0, "test")
    assert calls == ["To Pitch"]


def test_a_knock_that_hides_the_whole_voice_is_looked_past():
    """A knock more than 30 dB over every syllable puts the whole voice under
    Praat's line: its pass finds no voice at all. The take is then read from
    its loud moments, and the voice found sets the line."""
    samples = _reading(loud=0.02, quiet=0.02, room_dbfs=-86.0)
    quiet = vc.measure_take(sound(samples), vc.KIND_READING)
    assert quiet.voiced_seconds == pytest.approx(VOICE_SECONDS, abs=0.5)
    knocked = sound(_with_noise(samples, 0.2))
    floor, ceiling = analysis_range(knocked)
    _, f0 = vc._f0_frames(knocked, floor, ceiling, vc.PRAAT_SILENCE_THRESHOLD)
    assert not (f0 > 0).any(), "Praat's own line: no voice"
    measured = vc.measure_take(knocked, vc.KIND_READING)
    assert measured.voiced_seconds == pytest.approx(quiet.voiced_seconds, abs=0.1)
    assert measured.level_dbfs == pytest.approx(quiet.level_dbfs, abs=0.1)
    assert vc.judge_take(measured).status == vc.STATUS_USABLE


def test_a_take_that_holds_no_voice_still_holds_none():
    """The second look must not invent a voice in a room."""
    silent = _with_noise(room(6.0, seed=3, level_dbfs=-80.0), 1.0)
    measured = vc.measure_take(sound(silent), vc.KIND_READING)
    assert measured.voiced_seconds == 0.0 and measured.level_dbfs is None and measured.voiced_peak_dbfs is None
    assert vc.judge_take(measured).status == vc.STATUS_REJECTED


# ── the level floor ─────────────────────────────────────────────────────────

def _measures(level: float, noise: float) -> vc.TakeMeasures:
    return vc.TakeMeasures(kind=vc.KIND_READING, duration_s=30.0, sample_rate_hz=float(SR), level_dbfs=level,
                           noise_dbfs=noise, noise_source="room_take", snr_db=level - noise,
                           voiced_seconds=18.0, voiced_fraction=0.6, pitch_median_hz=130.0)


def test_a_quiet_voice_well_over_the_room_is_not_refused():
    """An everyday voice on the phone's raw capture, 32 dB over its room, and
    the same voice quieter: all are stored as usable."""
    for level in (-47.0, -51.0, -55.0):
        quality = vc.judge_take(_measures(level, level - 32.0))
        assert quality.status == vc.STATUS_USABLE, (level, quality.reasons, quality.warnings)


def test_what_decides_is_the_distance_to_the_room():
    assert vc.judge_take(_measures(-50.0, -75.0)).status == vc.STATUS_LIMITED      # 25 dB: a little loud
    assert vc.judge_take(_measures(-50.0, -65.0)).status == vc.STATUS_REJECTED     # 15 dB: too loud
    assert any("room" in r for r in vc.judge_take(_measures(-50.0, -65.0)).reasons)


def test_a_recording_that_holds_almost_nothing_is_still_refused():
    quality = vc.judge_take(_measures(vc.MIN_LEVEL_DBFS - 1.0, -100.0))
    assert quality.status == vc.STATUS_REJECTED and "it is too quiet to measure" in quality.reasons
    assert vc.MIN_LEVEL_DBFS <= -55.0, "the floor must stay well under a quiet voice on the phone's raw capture"


def test_a_whole_quiet_take_goes_through():
    """End to end: the made-up reading at the level of a quiet voice on the
    phone, over a room 35 dB under it."""
    samples = _reading(loud=0.012, quiet=0.006, room_dbfs=-88.0)
    measured = vc.measure_take(sound(samples), vc.KIND_READING, room_noise=-88.0)
    assert -56.0 < measured.level_dbfs < -48.0
    assert vc.judge_take(measured).status == vc.STATUS_USABLE


# ── the versions say so ─────────────────────────────────────────────────────

def test_both_changes_carry_a_new_version():
    """Stored rows of the old versions must not be compared with new ones
    (tracking_stats reads the analysis version; a verdict stores its rule set).
    v3 (the same day) adds the voice app's jitter and shimmer to a held vowel and
    changes no v2 measure; the rules are still v2."""
    assert vc.VOICE_CHECK_ANALYSIS_VERSION == "voice_check_v3"
    assert vc.VOICE_CHECK_QC_VERSION == "voice_check_qc_v2"


# ── the room ────────────────────────────────────────────────────────────────

def test_a_rustle_in_the_room_take_does_not_raise_the_room():
    """A room take whose last half second is 7 dB over the rest: the mean reads
    well over the room, the steady level does not."""
    steady = room(3.0, seed=11, level_dbfs=-84.0)
    rustle = steady.copy()
    rustle[-int(0.5 * SR):] *= 10 ** (7.0 / 20.0)
    assert vc.room_noise_dbfs(sound(steady)) == pytest.approx(-84.0, abs=0.1)
    assert vc.room_noise_dbfs(sound(rustle)) == pytest.approx(-84.0, abs=0.3)
    assert vc.level_dbfs(rustle) > -84.0 + 1.5, "the mean does follow the rustle"


def test_the_room_take_keeps_its_plain_level_beside_its_steady_one():
    rustle = room(3.0, seed=11, level_dbfs=-84.0)
    rustle[-int(0.5 * SR):] *= 10 ** (7.0 / 20.0)
    measured = vc.measure_take(sound(rustle), vc.KIND_ROOM)
    assert measured.level_dbfs == pytest.approx(vc.level_dbfs(rustle))
    assert measured.noise_dbfs == pytest.approx(-84.0, abs=0.3) and measured.noise_dbfs < measured.level_dbfs - 1.0


def test_a_gated_room_with_one_noise_in_it_still_reads_as_digital_silence():
    """With the mean, one noise let through a noise gate would hide the gate."""
    gated = np.zeros(int(3.0 * SR))
    gated[SR:SR + int(0.2 * SR)] = room(0.2, seed=5, level_dbfs=-50.0)
    assert vc.room_noise_dbfs(sound(gated)) == vc.DIGITAL_SILENCE_DBFS
    assert vc.judge_take(vc.measure_take(sound(gated), vc.KIND_ROOM)).processing_suspected


def test_a_quiet_raw_room_is_not_called_processed():
    """A quiet room on the phone's raw capture reads about -84 dBFS and under.
    The line sat at -85."""
    for level in (-84.0, -86.0, -88.0):
        quality = vc.judge_take(vc.measure_take(sound(room(3.0, seed=2, level_dbfs=level)), vc.KIND_ROOM))
        assert quality.status == vc.STATUS_USABLE and not quality.processing_suspected, level
    assert vc.PROCESSED_NOISE_FLOOR_DBFS <= -90.0
