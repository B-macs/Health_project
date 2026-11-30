# Brought over from B-macs/health-voice-training@4fe534f (analysis/parselmouth_metrics.py), 2026-11-30.
# Only the imports and file paths differ. Change it here from now on: the voice
# app's copy is frozen (services/voice/__init__.py says why).
"""The 14 single acoustic parameters, computed via parselmouth/Praat.

Convention (documented, since the spec doesn't pin every parameter to a
specific sample): period-based measures (F0, jitter, shimmer, HNR, GNE,
H1-H2) are computed on the sustained vowel [a:], since Praat's own
recommendations restrict these to sustained phonation. CPPS is computed
separately on both samples (CPPSsv, CPPScs) as explicitly requested. LTAS
Slope/Tilt are computed on the concatenated sample, matching the AVQI
convention (Maryn & Weenink 2015).
"""
from __future__ import annotations

from dataclasses import dataclass
import math

import numpy as np
import parselmouth
from parselmouth.praat import call

PITCH_FLOOR = 75.0
PITCH_CEILING = 500.0
"""RETAINED FOR REFERENCE ONLY -- no longer used by any measurement.

Until scoring version voice_quality_v1 these were the fixed pitch bounds for
every signal. voice_quality_v2 (2026-08-11) replaced them with the reference
script's own per-signal derivation, analysis_range() below. They are kept as
named constants because stored v1 records were computed with them, and because
a reader comparing a v1 number to a v2 one needs to know what changed."""

PERIOD_FLOOR = 0.0001
PERIOD_CEILING = 0.02
MAX_PERIOD_FACTOR = 1.3
MAX_AMPLITUDE_FACTOR = 1.6

# LTAS geometry, matching VOXplot 2.3.0's getSlope procedure
# (praat_analysis.praat:174-180) exactly. Before voice_quality_v2 this module
# used a 100 Hz analysis bandwidth and the signal's own nyquist as the upper
# bound, which made both slope and tilt sample-rate dependent -- the parity
# study measured the resulting slope offset as -3.69 dB at 44.1 kHz and -4.07 dB
# at 48 kHz for the same recordings. A fixed 10 kHz upper bound removes that
# dependence and is what the published AVQI coefficients were fitted against.
LTAS_BANDWIDTH_HZ = 1
LTAS_UPPER_HZ = 10000
LTAS_TREND_LOWER_HZ = 1

# Frozen, explicit CPPS recipe, matching VOXplot 2.3.0's getCPPS procedure
# (praat_analysis.praat:166-170) argument for argument. Praat documents that
# subtracting the trend before smoothing changes CPPS whenever smoothing is
# active.
#
# subtract_trend_before_smoothing was True until 2026-08-11 and is now False,
# which is what the reference passes ("no"). It was the single argument that
# differed. The parity study measured the consequence: CPPS ran 6.2-7.3% low on
# every one of five recordings, which via the negative AVQI coefficient inflated
# AVQI by +0.44 -- 40% of a total +1.09 overstatement. Changed under scoring
# version voice_quality_v2; see docs/decision_log.md decision 16.
CPPS_SETTINGS = {
    "subtract_trend_before_smoothing": False,
    "time_averaging_window_seconds": 0.01,
    "quefrency_averaging_window_seconds": 0.001,
    "pitch_floor_hz": 60,
    "pitch_ceiling_hz": 330,
    "tolerance": 0.05,
    "interpolation": "parabolic",
    "trend_line_lower_quefrency_seconds": 0.001,
    "trend_line_upper_quefrency_seconds": 0,
    "trend_type": "Straight",
    "fit_method": "Robust",
}


SV_CS_RANGE_WIDTH = 1.5
MX_RANGE_WIDTH = 2.5


# DETERMINISTIC: two-pass pitch range after Hirst (2011); fallback is Praat's 70-600 Hz default.
def analysis_range(sound: parselmouth.Sound, width: float = SV_CS_RANGE_WIDTH) -> tuple[float, float]:
    """Per-signal pitch floor and ceiling, matching the reference script's own
    `analysisRange` procedure (VOXplot 2.3.0, praat_analysis.praat:147-162).

    A first pass over a wide 60-700 Hz window gives the signal's own quartiles;
    the floor is 75% of Q1 (never below 60) and the ceiling is Q3 times `width`.
    The reference uses width 1.5 for a single task and 2.5 for the concatenated
    vowel+speech signal, whose pitch spread is genuinely wider.

    Adopted 2026-08-11 (scoring version voice_quality_v2). Before that this
    module used a fixed 75/500 for every signal, which the parity study priced
    at +0.074 AVQI against the reference."""
    pitch = call(sound, "To Pitch", 0.01, 60, 700)
    q1 = call(pitch, "Get quantile", 0, 0, 0.25, "Hertz")
    q3 = call(pitch, "Get quantile", 0, 0, 0.75, "Hertz")
    if math.isnan(q1) or math.isnan(q3):
        return 70.0, 600.0  # the reference's own undefined-pitch fallback
    return float(max(60.0, round(q1 * 0.75))), float(round(q3 * width))


def _resolve_range(
    sound: parselmouth.Sound, pitch_range: tuple[float, float] | None, width: float,
) -> tuple[float, float]:
    return pitch_range if pitch_range is not None else analysis_range(sound, width)


def _point_process(
    sound: parselmouth.Sound, pitch_range: tuple[float, float] | None = None,
) -> parselmouth.Data:
    floor, ceiling = _resolve_range(sound, pitch_range, SV_CS_RANGE_WIDTH)
    return call(sound, "To PointProcess (periodic, cc)", floor, ceiling)


def compute_f0_stats(
    sound: parselmouth.Sound, pitch_range: tuple[float, float] | None = None,
) -> dict:
    floor, ceiling = _resolve_range(sound, pitch_range, SV_CS_RANGE_WIDTH)
    pitch = call(sound, "To Pitch", 0.0, floor, ceiling)
    mean_hz = call(pitch, "Get mean", 0, 0, "Hertz")
    sd_hz = call(pitch, "Get standard deviation", 0, 0, "Hertz")
    sd_st = call(pitch, "Get standard deviation", 0, 0, "semitones")
    return {
        "f0_mean_hz": float(mean_hz),
        "f0_sd_hz": float(sd_hz),
        "f0_sd_st": float(sd_st),
    }


def compute_jitter(
    sound: parselmouth.Sound, pitch_range: tuple[float, float] | None = None,
) -> dict:
    pp = _point_process(sound, pitch_range)
    local = call(pp, "Get jitter (local)", 0, 0, PERIOD_FLOOR, PERIOD_CEILING, MAX_PERIOD_FACTOR)
    ppq5 = call(pp, "Get jitter (ppq5)", 0, 0, PERIOD_FLOOR, PERIOD_CEILING, MAX_PERIOD_FACTOR)
    return {
        "jitter_local_pct": float(local) * 100.0,
        "jitter_ppq5_pct": float(ppq5) * 100.0,
    }


def compute_shimmer(
    sound: parselmouth.Sound, pitch_range: tuple[float, float] | None = None,
) -> dict:
    pp = _point_process(sound, pitch_range)
    args = (0, 0, PERIOD_FLOOR, PERIOD_CEILING, MAX_PERIOD_FACTOR, MAX_AMPLITUDE_FACTOR)
    local = call([sound, pp], "Get shimmer (local)", *args)
    local_db = call([sound, pp], "Get shimmer (local_dB)", *args)
    apq11 = call([sound, pp], "Get shimmer (apq11)", *args)
    return {
        "shimmer_local_pct": float(local) * 100.0,
        "shimmer_local_db": float(local_db),
        "shimmer_apq11_pct": float(apq11) * 100.0,
    }


def compute_hnr(
    sound: parselmouth.Sound, pitch_range: tuple[float, float] | None = None,
) -> float:
    floor, _ = _resolve_range(sound, pitch_range, SV_CS_RANGE_WIDTH)
    harmonicity = call(sound, "To Harmonicity (cc)", 0.01, floor, 0.1, 1.0)
    hnr = call(harmonicity, "Get mean", 0, 0)
    return float(hnr)


def compute_cpps(sound: parselmouth.Sound) -> float:
    pcg = call(sound, "To PowerCepstrogram", 60, 0.002, 5000, 50)
    cpps = call(
        pcg, "Get CPPS",
        CPPS_SETTINGS["subtract_trend_before_smoothing"],
        CPPS_SETTINGS["time_averaging_window_seconds"],
        CPPS_SETTINGS["quefrency_averaging_window_seconds"],
        CPPS_SETTINGS["pitch_floor_hz"],
        CPPS_SETTINGS["pitch_ceiling_hz"],
        CPPS_SETTINGS["tolerance"],
        CPPS_SETTINGS["interpolation"],
        CPPS_SETTINGS["trend_line_lower_quefrency_seconds"],
        CPPS_SETTINGS["trend_line_upper_quefrency_seconds"],
        CPPS_SETTINGS["trend_type"],
        CPPS_SETTINGS["fit_method"],
    )
    return float(cpps)


# DETERMINISTIC: expose the frozen CPPS recipe for record provenance; fallback returns a copy.
def cpps_configuration() -> dict:
    return dict(CPPS_SETTINGS)


def compute_ltas_slope_tilt(sound: parselmouth.Sound) -> dict:
    # Matches the reference's getSlope procedure since voice_quality_v2. The
    # previous settings (100 Hz bandwidth, nyquist as the upper bound for both
    # the slope band and the trend line) made these two parameters depend on
    # sample rate, which is why the parity study's slope offset differed
    # between 44.1 and 48 kHz for the same recordings. See LTAS_* above.
    ltas = call(sound, "To Ltas", LTAS_BANDWIDTH_HZ)
    slope = call(ltas, "Get slope", 0, 1000, 1000, LTAS_UPPER_HZ, "energy")

    # Tilt = slope (0-1000 Hz vs 1000-Nyquist, dB) of the *trend line* fitted
    # through the LTAS -- Praat's native "Compute trend line" + "Get slope",
    # not a raw per-Hz regression slope (which is ~1000x too small to match
    # the published AVQI/ABI coefficient's expected order of magnitude).
    trend = call(ltas, "Compute trend line", LTAS_TREND_LOWER_HZ, LTAS_UPPER_HZ)
    tilt = call(trend, "Get slope", 0, 1000, 1000, LTAS_UPPER_HZ, "energy")
    return {"ltas_slope_db": float(slope), "ltas_tilt_db": float(tilt)}


def compute_gne(sound: parselmouth.Sound) -> float:
    # step must stay coarse (Praat default 80 Hz) -- a fine step (e.g. 10 Hz)
    # segfaults Praat's native GNE implementation (verified empirically).
    gne_matrix = call(sound, "To Harmonicity (gne)", 500, 4500, 1000, 80)
    return float(np.max(gne_matrix.values))


def compute_h1_h2(sound: parselmouth.Sound, f0_hz: float, halfwidth_hz: float = 20.0) -> float:
    if not np.isfinite(f0_hz):
        return float("nan")
    spectrum = call(sound, "To Spectrum", "yes")

    def band_energy_db(center: float) -> float:
        energy = call(spectrum, "Get band energy", center - halfwidth_hz, center + halfwidth_hz)
        return 10.0 * np.log10(energy) if energy > 0 else float("-inf")

    h1 = band_energy_db(f0_hz)
    h2 = band_energy_db(2.0 * f0_hz)
    return float(h1 - h2)


def compute_psd_seconds(
    sound: parselmouth.Sound, pitch_range: tuple[float, float] | None = None,
) -> float:
    """Period standard deviation, in seconds (used as an ABI sub-measure)."""
    pp = _point_process(sound, pitch_range)
    psd = call(pp, "Get stdev period", 0, 0, PERIOD_FLOOR, PERIOD_CEILING, MAX_PERIOD_FACTOR)
    return float(psd)


@dataclass
class SingleParameters:
    f0_mean_hz: float
    f0_sd_hz: float
    f0_sd_st: float
    jitter_local_pct: float
    jitter_ppq5_pct: float
    shimmer_local_pct: float
    shimmer_local_db: float
    shimmer_apq11_pct: float
    hnr_db: float
    cpps_sv_db: float
    cpps_cs_db: float
    ltas_slope_db: float
    ltas_tilt_db: float
    gne: float
    h1_h2_db: float

    def as_dict(self) -> dict:
        return {
            "f0_mean_hz": self.f0_mean_hz,
            "f0_sd_hz": self.f0_sd_hz,
            "f0_sd_st": self.f0_sd_st,
            "jitter_local_pct": self.jitter_local_pct,
            "jitter_ppq5_pct": self.jitter_ppq5_pct,
            "shimmer_local_pct": self.shimmer_local_pct,
            "shimmer_local_db": self.shimmer_local_db,
            "shimmer_apq11_pct": self.shimmer_apq11_pct,
            "hnr_db": self.hnr_db,
            "cpps_sv_db": self.cpps_sv_db,
            "cpps_cs_db": self.cpps_cs_db,
            "ltas_slope_db": self.ltas_slope_db,
            "ltas_tilt_db": self.ltas_tilt_db,
            "gne": self.gne,
            "h1_h2_db": self.h1_h2_db,
        }


def analyze_single_parameters(
    sv_sound: parselmouth.Sound,
    cs_sound: parselmouth.Sound,
    combined_sound: parselmouth.Sound,
) -> SingleParameters:
    # One derived range per signal, exactly as the reference does it: passage 0
    # computes sv_floor/sv_ceiling once and every later passage reuses them.
    # Deriving it here rather than inside each metric also keeps the five
    # sustained-vowel measures below on a single, consistent range.
    sv_range = analysis_range(sv_sound, SV_CS_RANGE_WIDTH)

    f0 = compute_f0_stats(sv_sound, sv_range)
    jitter = compute_jitter(sv_sound, sv_range)
    shimmer = compute_shimmer(sv_sound, sv_range)
    hnr = compute_hnr(sv_sound, sv_range)
    cpps_sv = compute_cpps(sv_sound)
    cpps_cs = compute_cpps(cs_sound)
    ltas = compute_ltas_slope_tilt(combined_sound)
    gne = compute_gne(sv_sound)
    h1_h2 = compute_h1_h2(sv_sound, f0["f0_mean_hz"])

    return SingleParameters(
        f0_mean_hz=f0["f0_mean_hz"],
        f0_sd_hz=f0["f0_sd_hz"],
        f0_sd_st=f0["f0_sd_st"],
        jitter_local_pct=jitter["jitter_local_pct"],
        jitter_ppq5_pct=jitter["jitter_ppq5_pct"],
        shimmer_local_pct=shimmer["shimmer_local_pct"],
        shimmer_local_db=shimmer["shimmer_local_db"],
        shimmer_apq11_pct=shimmer["shimmer_apq11_pct"],
        hnr_db=hnr,
        cpps_sv_db=cpps_sv,
        cpps_cs_db=cpps_cs,
        ltas_slope_db=ltas["ltas_slope_db"],
        ltas_tilt_db=ltas["ltas_tilt_db"],
        gne=gne,
        h1_h2_db=h1_h2,
    )
