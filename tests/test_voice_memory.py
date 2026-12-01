"""The take analysis stays inside the engine's memory (2026-11-30).

Measured before the first take was ever sent: the analysis of a 60 s reading
peaked at 700 MB, on an engine with 1 GiB. One step held it: the two
frame-by-frame spectra (the upper-tone spectrum and the lowest-tone
dominance) built ONE matrix of all the frames, about 470 MB for 4 700 frames
with an 8 192-point spectrum each. They now read the frames in batches
(voice_check.FRAME_BATCH); the same reading peaks at about 390 MB.

What this file pins:

- the batches change the memory, never the result: every batch size gives
  the same numbers, bit for bit, as one matrix of all the frames;
- both spectra do read in batches, and no batch holds more rows than
  FRAME_BATCH;
- the engine refuses a take much longer than the longest one the check asks
  for, so a wrong client cannot ask for more memory than was measured.

Made-up voices only (tests/voice_synth.py).
"""
from __future__ import annotations

import numpy as np
import pytest

from services.voice import audio
from services.voice import check_content as content
from services.voice import voice_check as vc
from tests.voice_synth import reading as _reading
from tests.voice_synth import sound as _sound
from tests.voice_synth import vowel as _vowel

ONE_MATRIX = 10 ** 9
"""A batch size no take reaches: all the frames in one matrix, as before."""


def _spectra(samples: np.ndarray):
    sound = vc.prepare(_sound(samples))
    frames = vc.voiced_frames(sound)
    freqs, power = vc.voiced_spectrum(sound, frames)
    return int(frames.voiced.sum()), freqs, power, vc.lowest_tone_dominance_db(sound, frames)


@pytest.mark.parametrize("batch", [1, 7, 256])
@pytest.mark.parametrize("take", ["reading", "vowel"])
def test_every_batch_size_gives_the_numbers_of_one_matrix(monkeypatch, batch, take):
    samples = _reading()[0] if take == "reading" else _vowel(seconds=4.0)
    monkeypatch.setattr(vc, "FRAME_BATCH", ONE_MATRIX)
    voiced, freqs, power, dominance = _spectra(samples)
    assert voiced > 300, "the take must span several batches for this to test anything"
    monkeypatch.setattr(vc, "FRAME_BATCH", batch)
    _, freqs_b, power_b, dominance_b = _spectra(samples)
    assert np.array_equal(freqs, freqs_b)
    assert np.array_equal(power, power_b), "the power must be added in the same order, frame after frame"
    assert dominance == dominance_b


def test_the_whole_take_measure_does_not_depend_on_the_batch_size(monkeypatch):
    samples, _ = _reading()
    monkeypatch.setattr(vc, "FRAME_BATCH", ONE_MATRIX)
    one = vc.measure_take(_sound(samples), vc.KIND_READING)
    monkeypatch.setattr(vc, "FRAME_BATCH", 64)
    assert vc.measure_take(_sound(samples), vc.KIND_READING) == one


def test_both_spectra_read_their_frames_in_batches_of_the_set_size(monkeypatch):
    """A change back to one matrix of all the frames would pass every value
    test and bring the 470 MB back."""
    seen: list[int] = []
    real = vc._frame_batches

    def spy(samples, starts, n):
        for at, rows in real(samples, starts, n):
            seen.append(rows.shape[0])
            yield at, rows

    monkeypatch.setattr(vc, "_frame_batches", spy)
    monkeypatch.setattr(vc, "FRAME_BATCH", 100)
    sound = vc.prepare(_sound(_reading()[0]))
    frames = vc.voiced_frames(sound)
    voiced = int(frames.voiced.sum())
    seen.clear()
    vc.voiced_spectrum(sound, frames)
    spectrum_batches = list(seen)
    seen.clear()
    vc.lowest_tone_dominance_db(sound, frames)
    dominance_batches = list(seen)
    for batches in (spectrum_batches, dominance_batches):
        assert len(batches) >= voiced // 100 >= 3
        assert max(batches) <= 100
        assert sum(batches) <= voiced


def test_the_default_batch_keeps_one_batch_small():
    """One batch of the larger spectrum: its windowed rows, their complex
    spectrum and its magnitude, in MB. A few tens of MB, whatever the take's
    length."""
    sr = audio.TARGET_SR
    rows = vc.FRAME_BATCH * int(round(vc.HARMONIC_WINDOW_SECONDS * sr)) * 8
    spectrum = vc.FRAME_BATCH * (vc.HARMONIC_FFT_POINTS // 2 + 1) * (16 + 8)
    assert (rows + spectrum) / 1e6 < 40


def test_the_engine_refuses_a_take_much_longer_than_the_check_asks_for():
    longest_asked = max(take["max_seconds"] for take in content.ALL_TAKES)
    assert longest_asked < audio.MAX_TAKE_SECONDS <= 1.5 * longest_asked
