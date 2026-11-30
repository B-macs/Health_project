# Brought over from B-macs/health-voice-training@4fe534f (analysis/tracking_stats.py), 2026-11-30.
# Only the imports and file paths differ. Change it here from now on: the voice
# app's copy is frozen (services/voice/__init__.py says why).
"""Tracking statistics: when a difference between voice checks is a real change.

## The problem this solves (2026-11-30)

The first version of the trend drew every session's score on one line and let
the eye judge. On five sessions recorded within four days, with no change in
the voice, the hoarseness index ranged over about 2 points -- more than the
change a patient notices (1.36 points, Hosokawa et al. 2024, as reported by
Nylen et al. 2025). A line like that shows the recording conditions, not the
voice.

This module holds the arithmetic that turns repeated checks into a statement
with a known error:

  - `noise_band`: how far one measure moves between checks when nothing has
    changed. It is measured on the speaker's own baseline checks, never taken
    from a population.
  - `judge_change`: whether a later period differs from the baseline by more
    than that noise allows.
  - `level_slope` / `level_adjusted`: how much a quality measure follows the
    voice level, from the speaker's own everyday and carried readings, and the
    measure with that part taken out.
  - `expected_pitch`: the speaker's own usual pitch, which
    `voice_check.voiced_frames` uses to keep the pitch tracker off the wrong
    octave.
  - `period_medians`: one value per week or month.

## What the noise test showed, and why the baseline is in CHECKS

On the same five sessions, a measure moved half as much or less between three
windows of one recording as between the sessions, and the median of three
windows was no steadier across sessions than one window (design note, section
"Where the noise is"). The noise is in the day -- the room, the distance, the
level, the voice that morning -- and more takes in one sitting do not average
it out. So a baseline is counted in checks on different days, and
MIN_BASELINE_CHECKS is five: the usual minimum per phase in single-case
designs (Kratochwill et al. 2010).

## No I/O, no clock

Dates come in as `datetime.date` values the caller chose. Nothing here reads
the clock, a file or a store.
"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from datetime import date, timedelta
from statistics import median
from typing import Iterable, Sequence

MIN_BASELINE_CHECKS = 5
MIN_LEVEL_STEP_DB = 3.0
"""A session's own slope is read only when its two readings differ by at least
this much in level. Below it the division is mostly noise."""
MIN_SLOPE_SESSIONS = 3
OCTAVE_TOLERANCE_ST = 2.0
MEDIAN_NOISE_FACTOR = 1.2533
"""Periods are compared by their MEDIANS, so that one odd day cannot make a
change: on the project's first five sessions one loud recording read more than
a point better than the other four. The median of normal data is noisier than
the mean by the square root of pi/2, about 25%, and the needed difference is
widened by that factor to pay for the robustness."""

# Two-sided 95% points of Student's t for 1..30 degrees of freedom. A baseline
# of five checks estimates its own spread from four degrees of freedom, where
# the normal 1.96 would call noise a change about one time in eight.
_T_975 = (
    12.706, 4.303, 3.182, 2.776, 2.571, 2.447, 2.365, 2.306, 2.262, 2.228,
    2.201, 2.179, 2.160, 2.145, 2.131, 2.120, 2.110, 2.101, 2.093, 2.086,
    2.080, 2.074, 2.069, 2.064, 2.060, 2.056, 2.052, 2.048, 2.045, 2.042,
)


# DETERMINISTIC: two-sided 95% t value; fallback is the normal 1.96 above 30 degrees of freedom.
def t_975(degrees_of_freedom: int) -> float:
    if degrees_of_freedom < 1:
        raise ValueError("At least one degree of freedom is needed.")
    return _T_975[degrees_of_freedom - 1] if degrees_of_freedom <= len(_T_975) else 1.960


def _clean(values: Iterable[float | None]) -> list[float]:
    return [float(v) for v in values if v is not None and math.isfinite(v)]


def _sd(values: Sequence[float]) -> float:
    mean = sum(values) / len(values)
    return math.sqrt(sum((v - mean) ** 2 for v in values) / (len(values) - 1))


@dataclass(frozen=True)
class NoiseBand:
    """How one measure moves between checks when the voice has not changed."""

    n: int
    centre: float
    sd: float
    trusted: bool
    """False under MIN_BASELINE_CHECKS: the band is shown, but no change is
    judged against it."""

    def as_dict(self) -> dict:
        return asdict(self)


# DETERMINISTIC: centre and spread of the baseline checks; fallback is None under two values.
def noise_band(baseline: Iterable[float | None]) -> NoiseBand | None:
    values = _clean(baseline)
    if len(values) < 2:
        return None
    return NoiseBand(n=len(values), centre=float(median(values)), sd=_sd(values),
                     trusted=len(values) >= MIN_BASELINE_CHECKS)


# DETERMINISTIC: the smallest difference of two period medians that the noise cannot explain (95%).
def minimal_detectable_change(band: NoiseBand, n_later: int) -> float:
    """Smallest difference between the baseline median and the median of
    `n_later` later checks that is beyond the noise, at 95%.

    The spread is estimated from the baseline alone, so the t value has
    `band.n - 1` degrees of freedom, and the whole figure is widened by
    MEDIAN_NOISE_FACTOR because medians are compared. More later checks shrink
    it; a longer baseline shrinks it twice, through the median and through
    the t."""
    if n_later < 1:
        raise ValueError("At least one later check is needed.")
    return MEDIAN_NOISE_FACTOR * t_975(band.n - 1) * band.sd * math.sqrt(1.0 / band.n + 1.0 / n_later)


@dataclass(frozen=True)
class ChangeVerdict:
    real: bool | None
    """True or False once the baseline is trusted; None while it is not."""
    difference: float | None
    needed: float | None
    n_baseline: int
    n_later: int
    reason: str

    def as_dict(self) -> dict:
        return asdict(self)


# DETERMINISTIC: real change, no real change yet, or not judged with the reason.
def judge_change(baseline: Iterable[float | None], later: Iterable[float | None]) -> ChangeVerdict:
    """Compare later checks with the baseline checks of the same measure.

    The two periods are compared by their medians. The verdict is about a
    DIFFERENCE, never about better or worse: which direction is good depends
    on the measure, and the caller knows it."""
    base = _clean(baseline)
    after = _clean(later)
    band = noise_band(base)
    if band is None or not after:
        return ChangeVerdict(None, None, None, len(base), len(after), "not enough checks to compare")
    difference = float(median(after)) - float(median(base))
    needed = minimal_detectable_change(band, len(after))
    if not band.trusted:
        return ChangeVerdict(None, difference, needed, len(base), len(after),
                             f"the baseline has {len(base)} checks; it needs {MIN_BASELINE_CHECKS}")
    real = abs(difference) > needed
    return ChangeVerdict(real, difference, needed, len(base), len(after),
                         "real change" if real else "no real change yet")


# DETERMINISTIC: the speaker's own usual pitch, with octave slips left out; fallback is None.
def expected_pitch(pitch_medians_hz: Iterable[float | None]) -> float | None:
    """Median of earlier takes' pitch, for `voice_check.voiced_frames`.

    A take that sits about one octave from the others was itself tracked on
    the wrong octave, so it is left out before the median is taken -- else two
    slipped takes out of five could move the range the next take is tracked
    in."""
    values = _clean(pitch_medians_hz)
    values = [v for v in values if v > 0]
    if not values:
        return None
    centre = float(median(values))
    kept = [v for v in values if abs(abs(12.0 * math.log2(v / centre)) - 12.0) > OCTAVE_TOLERANCE_ST]
    return float(median(kept)) if kept else centre


# DETERMINISTIC: how much a measure rises per dB of level, from the speaker's own readings; fallback is None.
def level_slope(pairs: Iterable[tuple[float | None, float | None, float | None, float | None]]) -> float | None:
    """Units of the measure per dB of level.

    Each pair is one check: (everyday level, everyday value, carried level,
    carried value). The slope of a check is the change in the value over the
    change in level between its two readings; the median over checks is
    returned. Both readings of a check share the phone, the room and the
    minute, so the slope is the voice's own and not the room's.

    None until MIN_SLOPE_SESSIONS checks have a level step of at least
    MIN_LEVEL_STEP_DB. A published slope is not used as a stand-in: for smoothed
    cepstral peak prominence it is about 0.22 dB per dB across speakers
    (Brockmann-Bauser et al. 2021), but one speaker's own slope is what
    adjusts one speaker's values."""
    slopes = []
    for level_a, value_a, level_b, value_b in pairs:
        if None in (level_a, value_a, level_b, value_b):
            continue
        step = level_b - level_a
        if not math.isfinite(step) or abs(step) < MIN_LEVEL_STEP_DB:
            continue
        slopes.append((value_b - value_a) / step)
    slopes = _clean(slopes)
    return float(median(slopes)) if len(slopes) >= MIN_SLOPE_SESSIONS else None


# DETERMINISTIC: the value the measure would have had at the reference level.
def level_adjusted(value: float, level_db: float, reference_level_db: float, slope: float) -> float:
    return value - slope * (level_db - reference_level_db)


# DETERMINISTIC: one median per calendar week (Monday start) or month, oldest first.
def period_medians(dated_values: Iterable[tuple[date, float | None]], period: str = "week") -> list[dict]:
    """Group checks by week or month and return the median of each group.

    A day with several checks counts once, through its own median, so a day of
    retries cannot outweigh a day with one check."""
    if period not in ("week", "month"):
        raise ValueError("period must be 'week' or 'month'")
    by_day: dict[date, list[float]] = {}
    for day, value in dated_values:
        if value is not None and math.isfinite(value):
            by_day.setdefault(day, []).append(float(value))
    groups: dict[date, list[float]] = {}
    for day, values in by_day.items():
        start = day - timedelta(days=day.weekday()) if period == "week" else day.replace(day=1)
        groups.setdefault(start, []).append(float(median(values)))
    return [{"start": start, "median": float(median(values)), "days": len(values)}
            for start, values in sorted(groups.items())]
