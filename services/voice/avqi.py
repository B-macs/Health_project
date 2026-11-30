# Taken from B-macs/health-voice-training@4fe534f (analysis/indices.py), 2026-11-30:
# compute_avqi and what it needs, unchanged. The breathiness estimate that shares that
# file is left behind on purpose (services/voice/__init__.py says why).
"""The hoarseness index (AVQI v03.01), a SECONDARY number.

Reimplemented from the published coefficients (Barsties v. Latoszek et al.,
open-access validation paper, PMC10743486):

    AVQI = [4.152 - 0.177*CPPs - 0.006*HNR - 0.037*Shim% + 0.941*ShdB
            + 0.01*Slope + 0.093*Tilt] * 2.8902

It is a general hoarseness measure. It carries nothing about effort, level or
carrying power, and one take's value moves by more than the change a patient
notices (docs/voice/voice_check_design_2026-11-30.md). `voice_check.
avqi_balanced` is the only caller: it feeds the formula the input it was
fitted on, 3 s of vowel joined to 3 s of voiced speech.

The formula's inputs are measured on an intensity-normalised COPY, as the
voice app always did. That is right for this one index, whose inputs are
ratios, and it is the only place in services/voice/ where a sound is scaled:
`voice_check.measure_take` reads level from the sound as it was recorded.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import parselmouth
from parselmouth.praat import call

from services.voice.praat_metrics import (
    MX_RANGE_WIDTH,
    analysis_range,
    compute_cpps,
    compute_hnr,
    compute_ltas_slope_tilt,
    compute_shimmer,
)

TARGET_INTENSITY_DB = 70.0


def _intensity_normalized(sound: parselmouth.Sound) -> parselmouth.Sound:
    """An intensity-normalised copy. The index's inputs are differences and
    ratios, so the scaling changes none of them; it is kept because the voice
    app's values were produced this way and the two copies must agree."""
    normalized = sound.copy()
    call(normalized, "Scale intensity", TARGET_INTENSITY_DB)
    return normalized


@dataclass
class AVQIResult:
    avqi: float
    raw_avqi: float
    was_clipped: bool
    cpps_db: float
    hnr_db: float
    shimmer_local_pct: float
    shimmer_local_db: float
    slope_db: float
    tilt_db: float

    def as_dict(self) -> dict:
        return {
            "avqi": self.avqi,
            "raw_avqi": self.raw_avqi,
            "was_clipped": self.was_clipped,
            "components": {
                "cpps_db": self.cpps_db,
                "hnr_db": self.hnr_db,
                "shimmer_local_pct": self.shimmer_local_pct,
                "shimmer_local_db": self.shimmer_local_db,
                "slope_db": self.slope_db,
                "tilt_db": self.tilt_db,
            },
        }


def _clip_0_10(value: float) -> float:
    return float(np.clip(value, 0.0, 10.0))


def compute_avqi(combined_sound: parselmouth.Sound) -> AVQIResult:
    combined_sound = _intensity_normalized(combined_sound)
    # Width 2.5, not 1.5: the reference widens the ceiling for the joined
    # signal, because vowel plus speech spans a wider pitch range than either.
    mx_range = analysis_range(combined_sound, MX_RANGE_WIDTH)
    cpps = compute_cpps(combined_sound)
    hnr = compute_hnr(combined_sound, mx_range)
    shimmer = compute_shimmer(combined_sound, mx_range)
    ltas = compute_ltas_slope_tilt(combined_sound)

    raw = (
        4.152
        - 0.177 * cpps
        - 0.006 * hnr
        - 0.037 * shimmer["shimmer_local_pct"]
        + 0.941 * shimmer["shimmer_local_db"]
        + 0.01 * ltas["ltas_slope_db"]
        + 0.093 * ltas["ltas_tilt_db"]
    )
    raw_avqi = raw * 2.8902
    avqi = _clip_0_10(raw_avqi)

    return AVQIResult(
        avqi=avqi,
        raw_avqi=float(raw_avqi),
        was_clipped=not np.isclose(avqi, raw_avqi),
        cpps_db=cpps,
        hnr_db=hnr,
        shimmer_local_pct=shimmer["shimmer_local_pct"],
        shimmer_local_db=shimmer["shimmer_local_db"],
        slope_db=ltas["ltas_slope_db"],
        tilt_db=ltas["ltas_tilt_db"],
    )
