# Brought over from B-macs/health-voice-training@4fe534f (analysis/recording_protocol.py), 2026-11-30.
# Only the imports and file paths differ. Change it here from now on: the voice
# app's copy is frozen (services/voice/__init__.py says why).
"""Versioned, deterministic capture preparation for Voxplot.

The published German AVQI v03.01 validation equalised a sustained vowel and
voiced connected-speech sample to about three seconds each. Voxplot cannot
claim byte-for-byte parity with the licensed reference script, but it can
avoid feeding arbitrary 0.05--10 second manual trims into its trend model.

This module therefore selects one contiguous, activity-rich three-second
window from each user-approved sample, records transparent quality metadata,
and rejects only mechanically unusable audio. It does not retain audio bytes
and it does not silently change a historical session.
"""
from __future__ import annotations

from dataclasses import dataclass
import math

import numpy as np
import parselmouth

# The voice app reads this from its config. Health has one reading language for
# the voice check today; the constant only names the protocol below.
ANALYSIS_LANGUAGE = "de"


PROTOCOL_VERSION = f"{ANALYSIS_LANGUAGE}_windowed_3s_v2"
"""Derived from the analysis language rather than hardcoded (2026-08-11).

For German this still evaluates to the literal "de_windowed_3s_v2", so every
stored record keeps its existing provenance string and nothing in the history
is invalidated. The string always claimed to encode the language; this just
makes it true.

The point is comparability. ui/aggregation.py's filter_comparable_records keys
on protocol_version, scoring_version and QC status -- NOT on analysis_language,
even though provenance.py records it. With a hardcoded version a French
capture would have been stamped "de_windowed_3s_v2", passed the comparability
gate as though it were German, and merged into the German trend line and daily
medians with nothing to distinguish it and no in-app way to remove it
(voice_sessions grants the app select and insert only). Deriving the version
means a French session is stamped "fr_windowed_3s_v2" and is excluded from the
German trend automatically, by the filter that already exists."""
QUALITY_RULESET_VERSION = "recording_qc_v2"
"""v2 corrected the activity threshold in _activity_mask (see its comment).
A stored active_fraction from v1 is not comparable to a v2 one for a sample
that contained little or no silence: v1 measured such a sample against its
own dynamic range and could score continuous phonation as low as ~65%."""
TARGET_SECONDS = 3.0
FRAME_SECONDS = 0.020
HOP_SECONDS = 0.010
MIN_SIGNAL_DBFS = -50.0
MAX_CLIPPING_FRACTION = 0.02
WARNING_CLIPPING_FRACTION = 0.001
MIN_ACTIVITY_FRACTION = {"sv": 0.85, "cs": 0.55}


@dataclass(frozen=True)
class SampleQuality:
    """Non-audio quality summary for one selected recording."""

    status: str
    duration_seconds: float
    rms_dbfs: float | None
    peak: float
    clipping_fraction: float
    active_fraction: float
    active_seconds: float
    estimated_snr_db: float | None
    failures: tuple[str, ...]
    warnings: tuple[str, ...]

    # DETERMINISTIC: serialize non-audio quality findings; fallback is a JSON-safe summary.
    def as_dict(self) -> dict:
        return {
            "status": self.status,
            "duration_seconds": self.duration_seconds,
            "rms_dbfs": self.rms_dbfs,
            "peak": self.peak,
            "clipping_fraction": self.clipping_fraction,
            "active_fraction": self.active_fraction,
            "active_seconds": self.active_seconds,
            "estimated_snr_db": self.estimated_snr_db,
            "failures": list(self.failures),
            "warnings": list(self.warnings),
        }


@dataclass(frozen=True)
class StandardizedSample:
    """A selected three-second analysis window plus its transparent QC."""

    sample_type: str
    sound: parselmouth.Sound | None
    source_seconds: float
    selected_start_seconds: float | None
    selected_end_seconds: float | None
    quality: SampleQuality

    # DETERMINISTIC: expose provenance without returning or persisting audio samples.
    def as_dict(self) -> dict:
        return {
            "sample_type": self.sample_type,
            "source_seconds": self.source_seconds,
            "selected_start_seconds": self.selected_start_seconds,
            "selected_end_seconds": self.selected_end_seconds,
            "target_seconds": TARGET_SECONDS,
            "quality": self.quality.as_dict(),
        }


@dataclass(frozen=True)
class StandardizedPair:
    """The two protocol windows and their combined capture status."""

    sv: StandardizedSample
    cs: StandardizedSample

    # DETERMINISTIC: allow downstream analysis only when both task windows passed hard QC.
    @property
    def is_analysable(self) -> bool:
        return self.sv.sound is not None and self.cs.sound is not None

    # DETERMINISTIC: report the strictest pair-level QC status for provenance and UI.
    @property
    def status(self) -> str:
        statuses = {self.sv.quality.status, self.cs.quality.status}
        if "not_usable" in statuses:
            return "not_usable"
        if "limited" in statuses:
            return "limited"
        return "usable"

    # DETERMINISTIC: serialize pair-level QC; fallback records the strictest sample status.
    def as_dict(self) -> dict:
        return {
            "protocol_version": PROTOCOL_VERSION,
            "quality_ruleset_version": QUALITY_RULESET_VERSION,
            "status": self.status,
            "analysis_allowed": self.is_analysable,
            "sv": self.sv.as_dict(),
            "cs": self.cs.as_dict(),
        }


class RecordingProtocolError(ValueError):
    """Raised only when the selected audio cannot produce a usable window."""


# DETERMINISTIC: reduce a normalized sound to one numeric channel; fallback is channel averaging.
def _mono_samples(sound: parselmouth.Sound) -> np.ndarray:
    values = np.asarray(sound.values, dtype=np.float64)
    if values.ndim == 1:
        return values
    return np.mean(values, axis=0)


# DETERMINISTIC: calculate frame RMS values for a simple energy-based activity proxy.
def _frame_rms(samples: np.ndarray, sample_rate: float) -> tuple[np.ndarray, np.ndarray]:
    frame = max(1, int(round(FRAME_SECONDS * sample_rate)))
    hop = max(1, int(round(HOP_SECONDS * sample_rate)))
    if len(samples) <= frame:
        return np.array([float(np.sqrt(np.mean(samples ** 2)))]), np.array([0])
    starts = np.arange(0, len(samples) - frame + 1, hop, dtype=int)
    values = np.array([
        float(np.sqrt(np.mean(samples[start:start + frame] ** 2)))
        for start in starts
    ])
    return values, starts


# DETERMINISTIC: identify speech-active frames from relative signal energy; fallback marks silence inactive.
def _activity_mask(frame_rms: np.ndarray) -> np.ndarray:
    if frame_rms.size == 0:
        return np.zeros(0, dtype=bool)
    signal = float(np.percentile(frame_rms, 90))
    if not math.isfinite(signal) or signal <= 0:
        return np.zeros(frame_rms.shape, dtype=bool)
    # Threshold on the signal's LEVEL (20 dB below its loud frames), never on
    # the spread between its quiet and loud frames. An earlier version also
    # took `p10 + 0.20 * (p90 - p10)` into account, which silently assumed the
    # clip contains some silence for p10 to sit in. A sustained vowel trimmed
    # to the vowel -- exactly what the fixed 3-second window on the capture
    # step produces, and what an already-trimmed upload is -- has no silence
    # at all, so p10 was the vowel's own quietest moment and the threshold
    # landed inside the vowel. Ordinary vibrato or a gentle decrescendo then
    # pushed a third of the frames "inactive" and the take was rejected at
    # ~65% against the 85% the vowel needs. The cleaner the user's trim, the
    # more certainly it failed.
    threshold = max(10 ** (MIN_SIGNAL_DBFS / 20.0), signal * 0.10)
    active = frame_rms >= threshold
    # Fill or bridge isolated 10 ms gaps, without treating long silence as speech.
    if active.size >= 3:
        neighbours = np.convolve(active.astype(int), np.ones(3, dtype=int), mode="same")
        active = neighbours >= 2
    return active


# DETERMINISTIC: compute numeric quality evidence for a proposed contiguous window.
def _quality_from_window(
    samples: np.ndarray,
    sample_rate: float,
    sample_type: str,
    active_fraction: float,
) -> SampleQuality:
    duration = len(samples) / sample_rate if sample_rate else 0.0
    peak = float(np.max(np.abs(samples))) if samples.size else 0.0
    rms = float(np.sqrt(np.mean(samples ** 2))) if samples.size else 0.0
    rms_dbfs = 20.0 * math.log10(rms) if rms > 0 else None
    clipping = float(np.mean(np.abs(samples) >= 0.999)) if samples.size else 0.0
    frame_rms, _ = _frame_rms(samples, sample_rate)
    active = _activity_mask(frame_rms)
    noise_floor = float(np.percentile(frame_rms, 10)) if frame_rms.size else 0.0
    signal_level = float(np.median(frame_rms[active])) if active.any() else 0.0
    if active.any() and noise_floor > 0 and signal_level > noise_floor * 1.10:
        estimated_snr = 20.0 * math.log10(
            max(signal_level, 1e-12) / max(noise_floor, 1e-12)
        )
    else:
        estimated_snr = None

    # Reasons are phrased as sentence fragments naming the problem and, where
    # there is one, the fix -- protocol_error_message() prefixes each with the
    # recording it belongs to (SAMPLE_LABELS), so they deliberately don't
    # repeat the "sv"/"cs" code the caller already knows.
    failures: list[str] = []
    warnings: list[str] = []
    required_activity = MIN_ACTIVITY_FRACTION[sample_type]
    too_short = duration + 1e-9 < TARGET_SECONDS
    if too_short:
        failures.append(f"the selection is shorter than {TARGET_SECONDS:g} seconds")
    too_quiet = rms_dbfs is None or rms_dbfs < MIN_SIGNAL_DBFS
    if too_quiet:
        failures.append("it was too quiet, or silent — move closer to the mic, or check the right mic is selected")
    # Silence trivially scores 0% activity, and a sample too short to window
    # never had its activity measured at all -- standardize_sample passes 0.0
    # as a placeholder in that case. Reporting either alongside would state a
    # number that was never measured and bury the one real, actionable fault.
    if not too_quiet and not too_short and active_fraction < required_activity:
        failures.append(
            f"only {active_fraction:.0%} of it was continuous sound, but {required_activity:.0%} is needed "
            "— it probably faded out, or had a pause or breath in the middle"
        )
    if clipping >= MAX_CLIPPING_FRACTION:
        failures.append(f"it was too loud and distorting ({clipping:.1%} clipped) — move a little further from the mic")
    elif clipping >= WARNING_CLIPPING_FRACTION:
        warnings.append(f"it contains some clipped samples ({clipping:.2%})")
    if estimated_snr is not None and estimated_snr < 10.0:
        warnings.append(f"it has limited signal-to-noise separation ({estimated_snr:.1f} dB estimate)")

    status = "not_usable" if failures else ("limited" if warnings else "usable")
    return SampleQuality(
        status=status,
        duration_seconds=round(duration, 4),
        rms_dbfs=round(rms_dbfs, 2) if rms_dbfs is not None else None,
        peak=round(peak, 6),
        clipping_fraction=round(clipping, 8),
        active_fraction=round(active_fraction, 4),
        active_seconds=round(active_fraction * duration, 4),
        estimated_snr_db=round(estimated_snr, 2) if estimated_snr is not None else None,
        failures=tuple(failures),
        warnings=tuple(warnings),
    )


# DETERMINISTIC: choose a contiguous 3-second window with the most active signal; fallback is no window.
def _best_window_start(
    samples: np.ndarray,
    sample_rate: float,
    target_samples: int,
) -> tuple[int, float] | None:
    if len(samples) < target_samples:
        return None
    frame_rms, frame_starts = _frame_rms(samples, sample_rate)
    active = _activity_mask(frame_rms)
    if not active.any():
        return 0, 0.0
    frame_centres = frame_starts + max(1, int(round(FRAME_SECONDS * sample_rate))) / 2.0
    hop = max(1, int(round(HOP_SECONDS * sample_rate)))
    starts = np.arange(0, len(samples) - target_samples + 1, hop, dtype=int)
    if starts[-1] != len(samples) - target_samples:
        starts = np.append(starts, len(samples) - target_samples)
    target_centre = len(samples) / 2.0
    best: tuple[float, float, int] | None = None
    for start in starts:
        in_window = (frame_centres >= start) & (frame_centres < start + target_samples)
        fraction = float(np.mean(active[in_window])) if in_window.any() else 0.0
        # Prefer the centre only when candidate windows have equal activity;
        # this avoids selecting a vowel onset/offset by accident.
        midpoint_distance = abs((start + target_samples / 2.0) - target_centre) / max(len(samples), 1)
        score = fraction - midpoint_distance * 1e-4
        candidate = (score, fraction, int(start))
        if best is None or candidate[0] > best[0]:
            best = candidate
    assert best is not None
    return best[2], best[1]


# DETERMINISTIC: locate the window this module would analyse; fallback is the clip start.
def best_window_start_seconds(
    samples: np.ndarray,
    sample_rate: float,
    target_seconds: float = TARGET_SECONDS,
) -> float:
    """Where standardize_sample() would place its analysis window in `samples`.

    Exposed so the capture UI can *seed* a fixed-width trim selection at the
    same place the analyser would pick on its own. A fixed window that always
    started at 0.0 would hand the analyser the recording's opening -- usually
    a second of silence or an intake of breath -- and fail the activity check
    on audio that is perfectly fine a moment later."""
    if sample_rate <= 0 or samples.size == 0:
        return 0.0
    target_samples = int(round(target_seconds * sample_rate))
    found = _best_window_start(samples, sample_rate, target_samples)
    if found is None:
        return 0.0
    return found[0] / sample_rate


# DETERMINISTIC: standardize a manually approved sample; fallback reports a non-usable quality result.
def standardize_sample(sound: parselmouth.Sound, sample_type: str) -> StandardizedSample:
    if sample_type not in MIN_ACTIVITY_FRACTION:
        raise ValueError("sample_type must be 'sv' or 'cs'")
    samples = _mono_samples(sound)
    sample_rate = float(sound.sampling_frequency)
    source_seconds = len(samples) / sample_rate if sample_rate else 0.0
    target_samples = int(round(TARGET_SECONDS * sample_rate))
    selected = _best_window_start(samples, sample_rate, target_samples)
    if selected is None:
        quality = _quality_from_window(samples, sample_rate, sample_type, active_fraction=0.0)
        return StandardizedSample(sample_type, None, source_seconds, None, None, quality)

    start, active_fraction = selected
    window = samples[start:start + target_samples]
    quality = _quality_from_window(window, sample_rate, sample_type, active_fraction)
    if quality.status == "not_usable":
        return StandardizedSample(sample_type, None, source_seconds, start / sample_rate, (start + target_samples) / sample_rate, quality)
    standardized = parselmouth.Sound(window, sampling_frequency=sample_rate)
    return StandardizedSample(
        sample_type,
        standardized,
        source_seconds,
        start / sample_rate,
        (start + target_samples) / sample_rate,
        quality,
    )


# DETERMINISTIC: standardize both tasks together; fallback preserves per-sample failure evidence.
def standardize_pair(sv_sound: parselmouth.Sound, cs_sound: parselmouth.Sound) -> StandardizedPair:
    return StandardizedPair(
        sv=standardize_sample(sv_sound, "sv"),
        cs=standardize_sample(cs_sound, "cs"),
    )


SAMPLE_LABELS = {
    "sv": "Recording 1 (the sustained vowel)",
    "cs": "Recording 2 (the reading passage)",
}
"""User-facing name for each capture step, so a rejection says which of the
two recordings to redo rather than the internal "sv"/"cs" codes. English
only, like the rest of this module's messages -- config.UI_STRINGS covers the
translated interface chrome, but these are assembled here alongside the
thresholds that produce them."""


# DETERMINISTIC: name each failed recording and why; fallback covers an unattributed failure.
def failed_samples(pair: StandardizedPair) -> list[StandardizedSample]:
    """Just the samples that failed hard QC, in capture order."""
    return [s for s in (pair.sv, pair.cs) if s.quality.failures]


def _sample_failure_text(sample: StandardizedSample) -> str:
    """One failed recording, named, with its reasons.

    Markdown: st.error renders it, and several stacked reasons are only
    readable as a list -- run together as prose they blur into one sentence,
    since each reason already carries its own commas and dash."""
    label = SAMPLE_LABELS.get(sample.sample_type, sample.sample_type)
    reasons = sample.quality.failures
    if len(reasons) == 1:
        return f"**{label} couldn't be used** — {reasons[0]}."
    return (
        f"**{label} couldn't be used:**\n"
        + "\n".join(f"- {reason}" for reason in reasons)
    )


# DETERMINISTIC: judge one recording on its own; fallback is None when it passed.
def sample_error_message(sample: StandardizedSample) -> str | None:
    """The rejection message for a single recording, or None if it is usable.

    Lets the capture UI apply the same QC at the moment a recording is
    accepted, instead of only when the pair reaches analysis. Catching it
    there means a bad first take is caught before the user records the
    second sample and fills in the check-in -- the pair-level
    protocol_error_message() stays as the backstop, since standardize_pair
    has to run before analysis regardless."""
    if not sample.quality.failures:
        return None
    return _sample_failure_text(sample) + "\n\nPlease record it again."


# DETERMINISTIC: create a concise retry message from QC failures; fallback names the affected task.
def protocol_error_message(pair: StandardizedPair) -> str:
    failed = failed_samples(pair)
    if not failed:
        return (
            "That recording couldn't be used: its quality could not be established. "
            "Nothing was saved -- please record again."
        )

    parts = [_sample_failure_text(sample) for sample in failed]
    redo = " and ".join(
        SAMPLE_LABELS.get(s.sample_type, s.sample_type).split(" (")[0] for s in failed
    )
    return "\n\n".join(parts) + f"\n\nNothing was saved — please redo {redo}."
