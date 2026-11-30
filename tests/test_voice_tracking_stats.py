# Brought over from B-macs/health-voice-training@4fe534f (tests/test_tracking_stats.py), 2026-11-30.
# The test bodies are unchanged; the made-up voices come from tests/voice_synth.py.
"""The arithmetic that decides when a difference between checks is real."""
from __future__ import annotations

import math
from datetime import date

import pytest

from services.voice import tracking_stats as ts


# ---- The t value and the noise band -----------------------------------------

def test_t_values_match_the_table_and_fall_back_to_the_normal():
    assert ts.t_975(4) == pytest.approx(2.776)
    assert ts.t_975(1) == pytest.approx(12.706)
    assert ts.t_975(30) == pytest.approx(2.042)
    assert ts.t_975(31) == pytest.approx(1.960)
    with pytest.raises(ValueError):
        ts.t_975(0)


def test_noise_band_is_the_median_and_the_sample_spread():
    band = ts.noise_band([10.0, 12.0, 11.0, 13.0, 9.0])
    assert band.n == 5 and band.centre == 11.0
    assert band.sd == pytest.approx(math.sqrt(2.5))
    assert band.trusted


def test_noise_band_ignores_missing_values_and_needs_two():
    assert ts.noise_band([None, float("nan"), 3.0]) is None
    band = ts.noise_band([None, 3.0, 5.0])
    assert band.n == 2 and not band.trusted


def test_a_baseline_under_five_checks_is_shown_but_not_trusted():
    assert not ts.noise_band([1.0, 2.0, 3.0, 4.0]).trusted
    assert ts.noise_band([1.0, 2.0, 3.0, 4.0, 5.0]).trusted


def test_minimal_detectable_change_is_the_t_formula():
    band = ts.NoiseBand(n=5, centre=0.0, sd=1.0, trusted=True)
    assert ts.minimal_detectable_change(band, 5) == pytest.approx(ts.MEDIAN_NOISE_FACTOR * 2.776 * math.sqrt(0.4))
    assert ts.minimal_detectable_change(band, 1) == pytest.approx(ts.MEDIAN_NOISE_FACTOR * 2.776 * math.sqrt(1.2))
    assert ts.MEDIAN_NOISE_FACTOR == pytest.approx(math.sqrt(math.pi / 2), abs=1e-4)
    with pytest.raises(ValueError):
        ts.minimal_detectable_change(band, 0)


def test_more_later_checks_need_a_smaller_change():
    band = ts.NoiseBand(n=5, centre=0.0, sd=1.0, trusted=True)
    needed = [ts.minimal_detectable_change(band, n) for n in (1, 3, 5, 12)]
    assert needed == sorted(needed, reverse=True)


def test_a_longer_baseline_needs_a_smaller_change():
    short = ts.NoiseBand(n=5, centre=0.0, sd=1.0, trusted=True)
    long = ts.NoiseBand(n=10, centre=0.0, sd=1.0, trusted=True)
    assert ts.minimal_detectable_change(long, 5) < ts.minimal_detectable_change(short, 5)


# ---- The verdict ------------------------------------------------------------

BASELINE = [10.0, 10.4, 9.7, 10.2, 9.9]


def test_a_shift_beyond_the_noise_is_a_real_change():
    verdict = ts.judge_change(BASELINE, [11.4, 11.6, 11.2, 11.5, 11.3])
    assert verdict.real is True and verdict.reason == "real change"
    assert verdict.difference == pytest.approx(1.4, abs=0.01)
    assert abs(verdict.difference) > verdict.needed


def test_a_shift_inside_the_noise_is_not_a_change_yet():
    verdict = ts.judge_change(BASELINE, [10.1, 10.3, 9.9])
    assert verdict.real is False and verdict.reason == "no real change yet"


def test_the_verdict_is_the_same_size_in_either_direction():
    up = ts.judge_change(BASELINE, [11.5, 11.4, 11.6])
    down = ts.judge_change(BASELINE, [8.6, 8.5, 8.7])
    assert up.real and down.real
    assert down.difference < 0 < up.difference


def test_no_verdict_is_given_on_a_short_baseline():
    verdict = ts.judge_change(BASELINE[:3], [15.0, 15.2])
    assert verdict.real is None
    assert "5" in verdict.reason and verdict.difference is not None


def test_no_verdict_without_later_checks():
    assert ts.judge_change(BASELINE, []).real is None
    assert ts.judge_change([], [1.0]).real is None


def test_one_noisy_day_does_not_make_a_change():
    """The case the old trend line got wrong: one session far from the rest.
    Compared by their means, these two periods differ by more than the noise
    allows; the odd day alone does that. Compared by medians they do not."""
    baseline, later = [5.0, 5.5, 4.9, 5.1, 5.3], [3.3, 5.2, 5.4]
    verdict = ts.judge_change(baseline, later)
    assert verdict.real is False
    assert verdict.difference == pytest.approx(5.2 - 5.1)
    mean_difference = sum(later) / len(later) - sum(baseline) / len(baseline)
    assert abs(mean_difference) > verdict.needed / ts.MEDIAN_NOISE_FACTOR


# ---- The speaker's own pitch -------------------------------------------------

def test_expected_pitch_is_the_median_of_earlier_takes():
    assert ts.expected_pitch([148.0, 150.0, 146.0, 152.0]) == pytest.approx(149.0)
    assert ts.expected_pitch([200.0]) == 200.0
    assert ts.expected_pitch([]) is None and ts.expected_pitch([None]) is None


def test_expected_pitch_leaves_out_takes_an_octave_off():
    """Two takes tracked an octave low must not drag the range the next take
    is tracked in."""
    assert ts.expected_pitch([148.0, 75.0, 150.0, 74.0, 146.0, 152.0]) == pytest.approx(149.0)
    assert ts.expected_pitch([148.0, 300.0, 150.0, 146.0]) == pytest.approx(148.0)


def test_expected_pitch_keeps_takes_that_are_merely_higher():
    """A carried voice four semitones up is a real pitch, not a slip."""
    assert ts.expected_pitch([148.0, 150.0, 187.0, 146.0, 152.0]) == pytest.approx(150.0)


# ---- Level ------------------------------------------------------------------

def test_level_slope_recovers_a_known_slope():
    pairs = [(-30.0, 9.0, -22.0, 9.0 + 0.22 * 8.0),
             (-31.0, 9.2, -24.0, 9.2 + 0.22 * 7.0),
             (-29.0, 8.8, -20.0, 8.8 + 0.22 * 9.0)]
    assert ts.level_slope(pairs) == pytest.approx(0.22)


def test_level_slope_is_the_median_so_one_odd_check_does_not_move_it():
    pairs = [(-30.0, 9.0, -22.0, 10.76), (-31.0, 9.2, -24.0, 10.74), (-29.0, 8.8, -20.0, 10.78), (-30.0, 9.0, -25.0, 14.0)]
    assert ts.level_slope(pairs) == pytest.approx(0.22, abs=0.01)


def test_level_slope_needs_three_checks_with_a_real_level_step():
    step_too_small = [(-30.0, 9.0, -28.5, 9.4)] * 5
    assert ts.level_slope(step_too_small) is None
    assert ts.level_slope([(-30.0, 9.0, -22.0, 10.8), (-30.0, 9.0, -22.0, 10.8)]) is None
    assert ts.level_slope([(None, 9.0, -22.0, 10.8)] * 4) is None


def test_level_adjusted_puts_a_value_at_the_reference_level():
    assert ts.level_adjusted(11.0, -22.0, -30.0, 0.22) == pytest.approx(11.0 - 0.22 * 8.0)
    assert ts.level_adjusted(9.0, -30.0, -30.0, 0.22) == 9.0


def test_two_readings_at_different_levels_agree_after_adjustment():
    slope = 0.22
    quiet, loud = 9.0, 9.0 + slope * 10.0
    assert ts.level_adjusted(loud, -20.0, -30.0, slope) == pytest.approx(ts.level_adjusted(quiet, -30.0, -30.0, slope))


# ---- Weeks and months --------------------------------------------------------

def test_weeks_start_on_monday():
    rows = ts.period_medians([(date(2026, 11, 30), 1.0), (date(2026, 12, 6), 3.0), (date(2026, 12, 7), 9.0)])
    assert [r["start"] for r in rows] == [date(2026, 11, 30), date(2026, 12, 7)]
    assert rows[0]["median"] == 2.0 and rows[0]["days"] == 2


def test_a_day_of_retries_counts_once():
    rows = ts.period_medians([(date(2026, 12, 1), 1.0), (date(2026, 12, 1), 1.2), (date(2026, 12, 1), 1.1),
                              (date(2026, 12, 2), 5.0)])
    assert rows[0]["days"] == 2
    assert rows[0]["median"] == pytest.approx((1.1 + 5.0) / 2)


def test_months_are_calendar_months_and_missing_values_are_skipped():
    rows = ts.period_medians([(date(2026, 11, 30), 1.0), (date(2026, 12, 1), 3.0), (date(2026, 12, 31), None)], "month")
    assert [(r["start"], r["median"]) for r in rows] == [(date(2026, 11, 1), 1.0), (date(2026, 12, 1), 3.0)]


def test_an_unknown_period_is_refused():
    with pytest.raises(ValueError):
        ts.period_medians([], "fortnight")
