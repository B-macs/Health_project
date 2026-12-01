# Brought over from B-macs/health-voice-training@4fe534f (analysis/voice_check.py), 2026-11-30.
# Change it here from now on: the voice app's copy is frozen (services/voice/__init__.py
# says why). Differences from that copy: the imports and file paths, and (the same day)
# the two frame-by-frame spectra read their frames in batches (FRAME_BATCH) to stay inside
# the engine's memory. The numbers are the same, bit for bit (tests/test_voice_memory.py,
# and tests/test_voice_parity.py against the voice app's own values).
# From 2026-12-01 (voice_check_v2) the copies differ in what they measure: the pitch
# tracker's silence line follows the loudest VOICE of a take, not its loudest sample
# (`_track`); the room's level is its steady level (`room_noise_dbfs`); and two quality
# lines moved off the phone's raw capture (MIN_LEVEL_DBFS, PROCESSED_NOISE_FLOOR_DBFS).
# All four came from the owner's first recordings on the phone. On a take whose loudest
# sample is voice, every v1 measure but the room's figure, and the voice-to-room figure
# read against it, keeps its v1 number.
# From the same day (voice_check_v3) a held vowel also records the voice app's jitter and
# shimmer, on the voice app's own 3 s window, and `avqi_balanced` also returns the
# spectral slope and tilt of the formula's input. No v2 measure changed.
"""Voice check: what one recorded take measures, with its level kept.

## Why this module exists (2026-11-30)

The voice app's two headline numbers (the hoarseness index and a breathiness
estimate) could not show a voice changing. A review of the measurement process
found four reasons, each one measured rather than argued
(docs/voice/voice_check_design_2026-11-30.md):

  - Level was thrown away. Every sub-measure of the two indices ran on an
    intensity-normalised copy, and no parameter records how loud the take was.
    Level is the thing a weak voice lacks, and it also moves the quality
    measures: smoothed cepstral peak prominence rises about 2.2 dB for each
    10 dB of voice level (Brockmann-Bauser et al. 2021). Normalising removes
    the level and leaves its effect inside the scores.
  - Speech was a 3-second window with the pauses and unvoiced consonants still
    in it. The reference protocol concatenates the voiced parts.
  - Speaking pitch was never measured. `compute_f0_stats` ran on the held
    vowel only.
  - Nothing measured carrying power. In noise, understanding follows level and
    a flatter spectrum, and not a higher pitch (Lu & Cooke 2009).

So this module measures one TAKE at a time and keeps the take in the form it
was recorded in. Nothing here is normalised before level is read.

## What a take is

A voice check is a short set of takes: room noise, a held vowel, the reading
passage in an everyday voice, and the same passage in a carried voice. Each
take gets its own measures and its own quality verdict. `session_summary`
then compares the takes of one check with each other, and
`services/voice/tracking_stats.py` compares checks over time.

## What "level" means here

Level is in dB relative to digital full scale (dBFS), over the voiced part of
the take. It is NOT a sound pressure level. It can be compared between takes
only when the capture chain is fixed: the same phone, the same distance, the
phone's voice processing off and no automatic gain. A phone used that way is
linear against a sound level meter (Baker & Miles 2025), so a CHANGE in dBFS is
a change in dB. The voice app's Streamlit recorder could not give that chain;
the phone app's recorder (app/src/lib/recorder.ts) is built to. A take whose
row does not say the phone's voice processing was off has a level that
describes the file, not the voice.

## What is deliberately not here

No norm, no cutoff, no score and no flag. Each measure is read against the
speaker's own earlier takes (tracking_stats.noise_band), never against a
population.
"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field

import numpy as np
import parselmouth
from parselmouth.praat import call

from services.voice.audio import concatenate, normalize_sound
from services.voice.avqi import compute_avqi
from services.voice.praat_metrics import (SV_CS_RANGE_WIDTH, analysis_range, compute_cpps, compute_hnr,
                                           compute_jitter, compute_shimmer)
from services.voice.window import standardize_sample

VOICE_CHECK_ANALYSIS_VERSION = "voice_check_v3"
"""Bump when any measure in this module changes meaning. tracking_stats never
compares takes across two values of this string.

v2 (2026-12-01): which frames count as voice no longer depends on a noise that
is not voice (`_track`, PRAAT_SILENCE_THRESHOLD); the room's level is its
steady level (`room_noise_dbfs`); and a take row carries the loudest moment of
its voice (`voiced_peak_dbfs`).

v3 (2026-12-01): a held vowel also records the voice app's jitter (local,
ppq5) and shimmer (local %, local dB, apq11) on its 3 s window, and
`avqi_balanced` returns the mean spectral slope and tilt of its chunks (the
owner, asked which metrics work came first: "Add the app's measures"). Every
v2 measure keeps its number; no v2 take was stored."""

VOICE_CHECK_QC_VERSION = "voice_check_qc_v2"
"""Bump when a quality threshold below changes.

v2 (2026-12-01): MIN_LEVEL_DBFS -50 -> -60, PROCESSED_NOISE_FLOOR_DBFS -85 ->
-90. Both lines were set on processed recordings and sat too close to the
phone's raw capture."""

KIND_ROOM = "room"
KIND_VOWEL = "vowel"
KIND_READING = "reading"
KIND_READING_CARRIED = "reading_carried"
KIND_GLIDE = "glide"
KIND_WORDS = "words"
"""The two pronunciation tasks (2026-12-01): one vowel that glides into another on
one breath, and a list of short words with a pause after each. This module
gives them the measures every voiced take has (level, pitch, the room under
them) and judges them as recordings; what they say about pronunciation is
read by services/voice/pronunciation.py."""
KIND_HUM = "hum"
KIND_QUESTION = "question"
KIND_ANSWER = "answer"
"""The three melody tasks (2026-12-01): an easy "mm-hmm" that marks the speaker's
own easy pitch, then a question and its answer. Measured like every voiced
take here; their melody is read by services/voice/pronunciation.py."""
TAKE_KINDS = (KIND_ROOM, KIND_VOWEL, KIND_READING, KIND_READING_CARRIED, KIND_GLIDE, KIND_WORDS,
              KIND_HUM, KIND_QUESTION, KIND_ANSWER)
SPEECH_KINDS = (KIND_READING, KIND_READING_CARRIED)

PITCH_STEP_SECONDS = 0.010
SPECTRUM_WINDOW_SECONDS = 0.040
HARMONIC_WINDOW_SECONDS = 0.050
HARMONIC_FFT_POINTS = 8192
HARMONIC_SEARCH_FRACTION = 0.10
MIN_VOICED_RUN_SECONDS = 0.030
"""A voiced stretch shorter than three pitch frames is treated as a tracker
slip, not as speech."""

PRAAT_SILENCE_THRESHOLD = 0.03
"""Praat's standard silence line. The tracker calls a frame silent, whatever
it holds, when the frame's loudest sample is under this share of the loudest
sample of the WHOLE sound: about 30 dB under it.

So one loud noise that is not voice decides how much of the voice is counted.
Found on the first recordings from the phone (2026-12-01): the tap on Stop was
recorded at the end of a reading, far over the loudest syllable. The line
went up with it, the quieter syllables fell under it, and the take counted
about half of its voice; its level, read over the louder half only, came out
about 2 dB too high, and the take was still judged usable. A quiet voice is
the voice this check is for, and it is the first to fall under a line set by
a tap. `_track` therefore sets the line from the loudest VOICED moment."""
SILENCE_RESCUE_PERCENTILE = 99.0
"""When a noise is so loud that the first pass finds no voice at all, the
line is first set from this percentile of the loudest sample of each 10 ms of
the take: a short noise is under 1% of a take, so the percentile is the level
of its loud moments. The pass after it sets the line from the voice found."""

FRAME_BATCH = 256
"""Frames read at a time by the two frame-by-frame spectra (the upper-tone
spectrum and the lowest-tone dominance). One matrix of all the frames of a
60 s reading is about 470 MB (measured 2026-11-30: 4 700 frames, each with an
8 192-point spectrum), on an engine that has 1 GiB. A frame's spectrum does
not depend on the other frames, so the batches give the same numbers, bit for
bit, as the one matrix did (tests/test_voice_memory.py pins that)."""

OWN_PITCH_FLOOR_FACTOR = 0.60
OWN_PITCH_CEILING_FACTOR = 1.90
"""Pitch range when the speaker's own usual pitch is known. Half the usual
pitch (0.50) and double it (2.00) both fall outside, so the tracker cannot
settle an octave off. Speech moves far less than that: a reading stays within
about 5 semitones of its median (0.75 to 1.33), and a carried voice a few
semitones higher still fits under 1.90."""
PITCH_SLIP_SEMITONES = 9.0
"""A frame this far from the take's own median pitch is a tracker slip, not
intonation. Measured on the reference database: the two-pass range of
`analysis_range` put one half of a held vowel an octave away from the other
half in 5 of 186 recordings, and those five alone took the agreement of
H1-H2 between the halves from 0.98 down to 0.77."""
MAX_PITCH_SLIP_FRACTION = 0.10
OCTAVE_LOW_DOMINANCE_DB = -20.0
"""When the tracker sits an octave low, the harmonic it calls the first is a
subharmonic with almost no energy. No voice has a real first harmonic 20 dB
below its second; see `voiced_frames`."""

LOWER_BAND_HZ = (50.0, 2000.0)
UPPER_BAND_HZ = (2000.0, 4000.0)
"""The upper-tone share compares 2-4 kHz with everything below it. 2-4 kHz is
where the ear is most sensitive and where a trained speaking voice carries its
extra energy (the 3-4 kHz speaker's formant is about 10 dB stronger in
professional male voices, Nawka et al. 1997)."""
ALPHA_LOW_HZ = (50.0, 1000.0)
ALPHA_HIGH_HZ = (1000.0, 5000.0)

NOISE_FRAME_SECONDS = 0.020
MIN_NOISE_SECONDS = 0.20

# ---- Quality thresholds: starting values, not fitted ------------------------
# The signal-to-noise lines follow the usual recommendation for acoustic voice
# analysis (30 dB acceptable). The voiced-seconds lines come from this
# project's own test: a held vowel needs about 3 s, and the hoarseness index
# needs far more speech than the 3 s the first protocol used (Nylen et al.
# 2025). Every verdict stores VOICE_CHECK_QC_VERSION, so a changed line shows
# in the history instead of silently re-judging old takes.
MIN_VOICED_SECONDS_REJECT = {KIND_VOWEL: 1.5, KIND_READING: 3.0, KIND_READING_CARRIED: 3.0,
                             KIND_GLIDE: 2.0, KIND_WORDS: 0.8,
                             KIND_HUM: 0.2, KIND_QUESTION: 0.5, KIND_ANSWER: 0.5}
MIN_VOICED_SECONDS_USABLE = {KIND_VOWEL: 3.0, KIND_READING: 8.0, KIND_READING_CARRIED: 8.0,
                             KIND_GLIDE: 3.0, KIND_WORDS: 1.2,
                             KIND_HUM: 0.4, KIND_QUESTION: 1.0, KIND_ANSWER: 1.0}
# The glide is two vowels of about 2 s each on one breath. The words are short by their
# nature (a list of one-syllable words holds 2 to 3 s of voice), and whether enough of
# them were found is the pronunciation module's own check. The melody lines are the
# voice app's own: 0.2 s of voice for the "mm-hmm" and 0.5 s for a sentence.
MIN_SNR_DB_REJECT = 20.0
MIN_SNR_DB_USABLE = 30.0
MIN_LEVEL_DBFS = -60.0
"""Under this level a take holds almost nothing: a 16-bit file then resolves
the wave in about 30 steps. It is a floor for an empty recording, not a
judgement of a quiet voice. Whether a quiet voice can be measured is decided
by its distance to the room (the two lines above).

It was -50 until 2026-12-01, set on the voice app's recordings, which the
browser had processed and which sat far higher. The phone's raw capture is
much lower: an everyday voice at one hand span reads only a few decibels
over -50 dBFS, in a room it stands well clear of. At -50 the check would
have refused a voice a little quieter than that, and a refused take is
stored nowhere: the quietest voice would have left no trace."""
MAX_CLIPPING_FRACTION = 0.02
WARNING_CLIPPING_FRACTION = 0.001
CLIPPING_AMPLITUDE = 0.999
PROCESSED_NOISE_FLOOR_DBFS = -90.0
"""A raw microphone never records digital silence: room and microphone noise
sit above this line. A take whose quiet parts fall below it went through a
noise gate or the phone's voice processing, so its level and its spectrum are
not the voice's own. Found on five hand-saved recordings whose pauses were
exact zeros.

It was -85 until 2026-12-01. The phone's raw capture in a quiet room sits
close to that line: the first room take from the phone read within about one
decibel of it. A slightly quieter moment would have called a raw take
processed. -90 is the level of a 16-bit file that moves by one step; sound
that was gated or suppressed quantises to zeros and reads far under it."""
DIGITAL_SILENCE_DBFS = -200.0
"""The noise figure stored for exact zeros. A real number, not minus infinity,
so a take row stays valid JSON for every reader."""

STATUS_USABLE = "usable"
STATUS_LIMITED = "limited"
STATUS_REJECTED = "rejected"

AVQI_CHUNK_SECONDS = 3.0
AVQI_MIN_SPEECH_SECONDS = 2.0


class TakeError(ValueError):
    """The take cannot be measured at all (no voiced sound, wrong kind)."""


@dataclass(frozen=True)
class VoicedFrames:
    """Pitch frames of one take: the frame times and F0, 0 where unvoiced."""

    times: np.ndarray
    f0: np.ndarray
    floor_hz: float
    ceiling_hz: float
    range_source: str = "this_take"
    slip_fraction: float = 0.0
    silence_threshold: float = PRAAT_SILENCE_THRESHOLD

    @property
    def voiced(self) -> np.ndarray:
        return self.f0 > 0


@dataclass
class TakeMeasures:
    kind: str
    duration_s: float
    sample_rate_hz: float
    level_dbfs: float | None = None
    peak_dbfs: float | None = None
    voiced_peak_dbfs: float | None = None
    clipping_fraction: float = 0.0
    noise_dbfs: float | None = None
    noise_source: str | None = None
    snr_db: float | None = None
    voiced_seconds: float = 0.0
    voiced_fraction: float = 0.0
    pitch_median_hz: float | None = None
    pitch_p05_hz: float | None = None
    pitch_p95_hz: float | None = None
    pitch_sd_st: float | None = None
    pitch_range_source: str | None = None
    pitch_slip_fraction: float = 0.0
    upper_tone_share_db: float | None = None
    alpha_ratio_db: float | None = None
    cpps_db: float | None = None
    hnr_db: float | None = None
    lowest_tone_dominance_db: float | None = None
    # The voice app's cycle-to-cycle measures, held vowel only (v3), on the same 3 s
    # window the voice app read them on (window.standardize_sample, "sv").
    jitter_local_pct: float | None = None
    jitter_ppq5_pct: float | None = None
    shimmer_local_pct: float | None = None
    shimmer_local_db: float | None = None
    shimmer_apq11_pct: float | None = None

    def as_dict(self) -> dict:
        return asdict(self)


@dataclass
class TakeQuality:
    status: str
    reasons: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    processing_suspected: bool = False
    ruleset: str = VOICE_CHECK_QC_VERSION

    def as_dict(self) -> dict:
        return asdict(self)


# DETERMINISTIC: mono samples at the project's analysis rate; the level of the file is unchanged.
def prepare(sound: parselmouth.Sound) -> parselmouth.Sound:
    """Mono at analysis.audio_io.TARGET_SR. Never scaled: level must survive."""
    return normalize_sound(sound)


def _samples(sound: parselmouth.Sound) -> np.ndarray:
    values = np.asarray(sound.values, dtype=np.float64)
    return values[0] if values.ndim > 1 else values


# DETERMINISTIC: mean-square level in dB re full scale; fallback is None for silence.
def level_dbfs(samples: np.ndarray) -> float | None:
    if samples.size == 0:
        return None
    mean_square = float(np.mean(samples ** 2))
    return 10.0 * math.log10(mean_square) if mean_square > 0 else None


def _own_range(pitch_hz: float) -> tuple[float, float]:
    return (float(max(60.0, round(pitch_hz * OWN_PITCH_FLOOR_FACTOR))),
            float(round(pitch_hz * OWN_PITCH_CEILING_FACTOR)))


_MIN_RUN_FRAMES = max(1, int(round(MIN_VOICED_RUN_SECONDS / PITCH_STEP_SECONDS)))


def _sample_mask(size: int, sr: float, times: np.ndarray) -> np.ndarray:
    """Per-sample mask of the 10 ms around each of the frame times."""
    mask = np.zeros(size, dtype=bool)
    half = PITCH_STEP_SECONDS / 2.0
    for t in times:
        a = max(0, int(round((t - half) * sr)))
        b = min(size, int(round((t + half) * sr)))
        mask[a:b] = True
    return mask


def _centred(sound: parselmouth.Sound) -> np.ndarray:
    """The samples as Praat reads their loudness: the mean taken out, no sign."""
    samples = _samples(sound)
    return np.abs(samples - np.mean(samples)) if samples.size else samples


def _f0_frames(sound: parselmouth.Sound, floor: float, ceiling: float, silence: float) -> tuple[np.ndarray, np.ndarray]:
    """Frame times and F0 (0 where unvoiced) with the silence line at `silence`.
    Voiced runs shorter than MIN_VOICED_RUN_SECONDS are dropped."""
    if silence == PRAAT_SILENCE_THRESHOLD:
        pitch = call(sound, "To Pitch", PITCH_STEP_SECONDS, floor, ceiling)
    else:
        # The same tracker with its standard settings written out, so that the silence
        # line can be given: 15 candidates, not "very accurate", the silence line, then
        # voicing threshold 0.45, octave cost 0.01, octave-jump cost 0.35 and
        # voiced/unvoiced cost 0.14.
        pitch = call(sound, "To Pitch (ac)", PITCH_STEP_SECONDS, floor, 15, "no", silence,
                     0.45, 0.01, 0.35, 0.14, ceiling)
    f0 = np.nan_to_num(np.asarray(pitch.selected_array["frequency"], dtype=np.float64))
    times = np.asarray(pitch.xs(), dtype=np.float64)
    return times, _drop_short_runs(f0, _MIN_RUN_FRAMES)


# DETERMINISTIC: Praat's silence line, measured from the loudest voice; fallback is Praat's own line.
def silence_threshold(sound: parselmouth.Sound, times: np.ndarray, f0: np.ndarray) -> float:
    """The silence line that sits 30 dB under the loudest VOICED moment.

    Praat measures the line from the loudest sample of the whole sound. When
    that sample is voice, this is Praat's own value and nothing changes. When
    it is a noise (a tap, a knock, a cough between two words), the line comes
    down by the distance between the noise and the loudest voice, which is
    where it would be without the noise."""
    loudness = _centred(sound)
    top = float(loudness.max()) if loudness.size else 0.0
    voiced = f0 > 0
    if top <= 0 or not voiced.any():
        return PRAAT_SILENCE_THRESHOLD
    in_voice = _sample_mask(loudness.size, float(sound.sampling_frequency), times[voiced])
    return PRAAT_SILENCE_THRESHOLD * min(1.0, float(loudness[in_voice].max()) / top)


def _rescue_threshold(sound: parselmouth.Sound) -> float:
    """The silence line for a second look when the first found no voice at all:
    measured from the take's loud moments (SILENCE_RESCUE_PERCENTILE), not from
    its one loudest sample."""
    loudness = _centred(sound)
    n = max(1, int(round(PITCH_STEP_SECONDS * float(sound.sampling_frequency))))
    if loudness.size < n or float(loudness.max()) <= 0:
        return PRAAT_SILENCE_THRESHOLD
    peaks = loudness[: (loudness.size // n) * n].reshape(-1, n).max(axis=1)
    loud = float(np.percentile(peaks, SILENCE_RESCUE_PERCENTILE))
    return PRAAT_SILENCE_THRESHOLD * min(1.0, loud / float(loudness.max()))


def _track(sound: parselmouth.Sound, floor: float, ceiling: float, source: str,
           slip_semitones: float = PITCH_SLIP_SEMITONES) -> VoicedFrames:
    """Track the pitch, with the silence line set by the voice (PRAAT_SILENCE_THRESHOLD).

    The first pass is Praat's own. If the take's loudest sample is not in a
    voiced frame, the take is tracked once more with the line measured from
    the loudest voiced moment. The frames that come in are quieter than that
    moment, so one more pass is enough. A take whose loudest sample is voice
    is tracked once, exactly as before."""
    silence = PRAAT_SILENCE_THRESHOLD
    times, f0 = _f0_frames(sound, floor, ceiling, silence)
    if not (f0 > 0).any():
        # No voice at all can mean a noise so loud that every syllable sits under the line.
        rescue = _rescue_threshold(sound)
        if rescue < silence:
            silence = rescue
            times, f0 = _f0_frames(sound, floor, ceiling, silence)
    if (f0 > 0).any():
        by_voice = silence_threshold(sound, times, f0)
        if by_voice != silence:
            silence = by_voice
            times, f0 = _f0_frames(sound, floor, ceiling, silence)
    slip_fraction = 0.0
    voiced = f0 > 0
    if voiced.any():
        median = float(np.median(f0[voiced]))
        off = np.zeros(f0.shape, dtype=bool)
        off[voiced] = np.abs(12.0 * np.log2(f0[voiced] / median)) > slip_semitones
        slip_fraction = float(off.sum() / voiced.sum())
        f0[off] = 0.0
        f0 = _drop_short_runs(f0, _MIN_RUN_FRAMES)
    return VoicedFrames(times=times, f0=f0, floor_hz=floor, ceiling_hz=ceiling,
                        range_source=source, slip_fraction=slip_fraction, silence_threshold=silence)


# DETERMINISTIC: pitch frames, ranged on the speaker's own pitch when it is known; fallback is the two-pass range.
def voiced_frames(sound: parselmouth.Sound, expected_pitch_hz: float | None = None,
                  slip_semitones: float = PITCH_SLIP_SEMITONES) -> VoicedFrames:
    """Pitch frames of a take, with three guards against an octave slip.

    1. `expected_pitch_hz` is the speaker's own usual pitch for this kind of
       take (tracking_stats.expected_pitch). When it is given, the tracker may
       only look between 0.60 and 1.90 times that pitch, so half and double
       are out of reach.
    2. Without it -- the first takes of a new speaker -- the range comes from
       the take itself, as `analysis_range` derives it for the reference
       protocol. That first pass can settle an octave LOW, on a subharmonic.
       The take then gives itself away: the "first harmonic" it found holds
       almost no energy, so H1-H2 reads far below anything a voice produces
       (about -40 dB on the reference recordings where this happened, against
       0 to +6 dB at the true pitch). Below OCTAVE_LOW_DOMINANCE_DB the take is
       tracked again one octave up.
    3. Either way, a frame more than `slip_semitones` (PITCH_SLIP_SEMITONES
       unless a task asks for more) from the take's own median is dropped as
       a slip, and the share of frames dropped is kept so `judge_take` can
       say when the tracker was unsure.

    `range_source` records which path ran: "own_pitch", "this_take" or
    "octave_corrected"."""
    if expected_pitch_hz and math.isfinite(expected_pitch_hz) and expected_pitch_hz > 0:
        return _track(sound, *_own_range(expected_pitch_hz), "own_pitch", slip_semitones)
    frames = _track(sound, *analysis_range(sound), "this_take", slip_semitones)
    if frames.voiced.any():
        dominance = lowest_tone_dominance_db(sound, frames)
        if dominance is not None and dominance < OCTAVE_LOW_DOMINANCE_DB:
            tracked = float(np.median(frames.f0[frames.voiced]))
            frames = _track(sound, *_own_range(2.0 * tracked), "octave_corrected", slip_semitones)
    return frames


def _drop_short_runs(f0: np.ndarray, min_frames: int) -> np.ndarray:
    """Zero every voiced run shorter than `min_frames`."""
    out = f0.copy()
    voiced = out > 0
    start = None
    for i, flag in enumerate(np.append(voiced, False)):
        if flag and start is None:
            start = i
        elif not flag and start is not None:
            if i - start < min_frames:
                out[start:i] = 0.0
            start = None
    return out


# DETERMINISTIC: per-sample mask of the voiced frames; fallback is all False.
def voiced_mask(sound: parselmouth.Sound, frames: VoicedFrames) -> np.ndarray:
    return _sample_mask(_samples(sound).size, float(sound.sampling_frequency), frames.times[frames.voiced])


# DETERMINISTIC: the voiced parts joined end to end, as the reference protocol does; fallback is None.
def voiced_only(sound: parselmouth.Sound, frames: VoicedFrames | None = None) -> parselmouth.Sound | None:
    frames = frames or voiced_frames(sound)
    mask = voiced_mask(sound, frames)
    if not mask.any():
        return None
    return parselmouth.Sound(_samples(sound)[mask], sampling_frequency=float(sound.sampling_frequency))


def _frame_starts(size: int, sr: float, centres: np.ndarray, n: int) -> np.ndarray:
    """The first sample of the window around each centre time; windows that
    would run off either end of the take are dropped."""
    starts = np.round(centres * sr).astype(int) - n // 2
    return starts[(starts >= 0) & (starts + n <= size)]


def _frame_batches(samples: np.ndarray, starts: np.ndarray, n: int):
    """The Hann-windowed frames, FRAME_BATCH rows at a time, with the place of
    each batch's first row."""
    window = np.hanning(n)[None, :]
    offsets = np.arange(n)[None, :]
    for at in range(0, starts.size, FRAME_BATCH):
        yield at, samples[starts[at:at + FRAME_BATCH, None] + offsets] * window


# DETERMINISTIC: mean power spectrum of the voiced frames; fallback is (None, None) with nothing voiced.
def voiced_spectrum(sound: parselmouth.Sound, frames: VoicedFrames) -> tuple[np.ndarray | None, np.ndarray | None]:
    sr = float(sound.sampling_frequency)
    samples = _samples(sound)
    n = int(round(SPECTRUM_WINDOW_SECONDS * sr))
    starts = _frame_starts(samples.size, sr, frames.times[frames.voiced], n)
    if starts.size == 0:
        return None, None
    # The frames' power is added in frame order, one row after the other, as the
    # mean over one matrix of all the frames adds it: the running total leads each
    # batch, so the sum is the same sum.
    total: np.ndarray | None = None
    for _, rows in _frame_batches(samples, starts, n):
        power = np.abs(np.fft.rfft(rows, axis=1)) ** 2
        total = np.add.reduce(power if total is None else np.vstack([total[None, :], power]), axis=0)
    return np.fft.rfftfreq(n, 1.0 / sr), total / starts.size


# DETERMINISTIC: energy of one band against another, in dB; fallback is None for an empty band.
def band_ratio_db(freqs: np.ndarray, power: np.ndarray, band: tuple[float, float], reference: tuple[float, float]) -> float | None:
    top = float(power[(freqs >= band[0]) & (freqs < band[1])].sum())
    bottom = float(power[(freqs >= reference[0]) & (freqs < reference[1])].sum())
    if top <= 0 or bottom <= 0:
        return None
    return 10.0 * math.log10(top / bottom)


# DETERMINISTIC: how far the first harmonic stands above the second, median over frames; fallback is None.
def lowest_tone_dominance_db(sound: parselmouth.Sound, frames: VoicedFrames) -> float | None:
    """H1-H2, uncorrected for formants, read frame by frame.

    the voice app's `compute_h1_h2` takes ONE spectrum of the whole sound
    and reads two fixed bands around the MEAN pitch. Any drift in pitch moves
    the harmonics out of those bands. Here each frame finds its own two peaks
    at its own pitch, and the median over the frames is reported, so a slow
    drift or a vibrato does not move the result.

    Measured on two halves of one held vowel, 186 men of the Saarbruecken
    database: see docs/voice/voice_check_design_2026-11-30.md for the agreement of
    both methods."""
    sr = float(sound.sampling_frequency)
    samples = _samples(sound)
    voiced_times = frames.times[frames.voiced]
    voiced_f0 = frames.f0[frames.voiced]
    n = int(round(HARMONIC_WINDOW_SECONDS * sr))
    starts = np.round(voiced_times * sr).astype(int) - n // 2
    keep = (starts >= 0) & (starts + n <= samples.size)
    starts, voiced_f0 = starts[keep], voiced_f0[keep]
    if starts.size == 0:
        return None
    freqs = np.fft.rfftfreq(HARMONIC_FFT_POINTS, 1.0 / sr)
    differences = []
    for at, rows in _frame_batches(samples, starts, n):
        magnitude = np.abs(np.fft.rfft(rows, n=HARMONIC_FFT_POINTS, axis=1))
        for row, f0 in zip(magnitude, voiced_f0[at:at + FRAME_BATCH]):
            h1 = _peak(row, freqs, f0)
            h2 = _peak(row, freqs, 2.0 * f0)
            if h1 > 0 and h2 > 0:
                differences.append(20.0 * math.log10(h1 / h2))
    return float(np.median(differences)) if differences else None


def _peak(magnitude: np.ndarray, freqs: np.ndarray, centre_hz: float) -> float:
    half = HARMONIC_SEARCH_FRACTION * centre_hz
    band = magnitude[(freqs >= centre_hz - half) & (freqs <= centre_hz + half)]
    return float(band.max()) if band.size else 0.0


# DETERMINISTIC: level of the parts of a take that hold no voice; fallback is None when there are too few.
def quiet_level_dbfs(sound: parselmouth.Sound, frames: VoicedFrames) -> float | None:
    """Level of the quietest tenth of the unvoiced frames: the room, when the
    take has pauses or a lead-in. None when the take is voice from end to end,
    which is what a trimmed held vowel is -- a noise figure made up from the
    vowel's own quiet moments would be the vowel, not the room."""
    samples = _samples(sound)
    sr = float(sound.sampling_frequency)
    unvoiced = samples[~voiced_mask(sound, frames)]
    frame = max(1, int(round(NOISE_FRAME_SECONDS * sr)))
    if unvoiced.size < int(MIN_NOISE_SECONDS * sr):
        return None
    usable = unvoiced[: (unvoiced.size // frame) * frame].reshape(-1, frame)
    mean_square = np.sort(np.mean(usable ** 2, axis=1))
    quietest = mean_square[: max(1, mean_square.size // 10)]
    value = float(np.mean(quietest))
    return max(DIGITAL_SILENCE_DBFS, 10.0 * math.log10(value)) if value > 0 else DIGITAL_SILENCE_DBFS


# DETERMINISTIC: the steady level of a room take as a noise figure; exact silence reads DIGITAL_SILENCE_DBFS.
def room_noise_dbfs(room: parselmouth.Sound) -> float:
    """The room's STEADY level: the median of the levels of its 20 ms frames.

    The room under a voice is what is there all the time. A rustle or a breath
    during the room take is not, but it raised the mean: on the first room take
    from the phone (2026-12-01) a noise in its last half second put the mean
    about 3 dB over the room. Every other take is judged by its distance to
    this figure, so those decibels were taken off a quiet voice. For a steady
    room the median and the mean agree to a few hundredths of a decibel."""
    prepared = prepare(room)
    samples = _samples(prepared)
    frame = max(1, int(round(NOISE_FRAME_SECONDS * float(prepared.sampling_frequency))))
    if samples.size < frame:
        level = level_dbfs(samples)
        return DIGITAL_SILENCE_DBFS if level is None else max(DIGITAL_SILENCE_DBFS, level)
    usable = samples[: (samples.size // frame) * frame].reshape(-1, frame)
    value = float(np.median(np.mean(usable ** 2, axis=1)))
    return max(DIGITAL_SILENCE_DBFS, 10.0 * math.log10(value)) if value > 0 else DIGITAL_SILENCE_DBFS


# DETERMINISTIC: every measure of one take; raises TakeError only for an unknown kind.
def measure_take(
    sound: parselmouth.Sound,
    kind: str,
    room: parselmouth.Sound | None = None,
    expected_pitch_hz: float | None = None,
    room_noise: float | None = None,
) -> TakeMeasures:
    """Measure one take. `room` is the room-noise take of the same check, when
    there is one; its level then stands for the noise under every other take.
    `room_noise` is that level in dBFS when the room take was measured earlier
    and only its row is at hand -- a server that receives the takes of a check
    one by one keeps the room's number, not its audio. `expected_pitch_hz` is
    the speaker's own usual pitch, when earlier takes have set it (see
    `voiced_frames`)."""
    if kind not in TAKE_KINDS:
        raise TakeError(f"Unknown take kind: {kind!r}")
    sound = prepare(sound)
    samples = _samples(sound)
    sr = float(sound.sampling_frequency)
    peak = float(np.max(np.abs(samples))) if samples.size else 0.0
    measures = TakeMeasures(
        kind=kind,
        duration_s=float(sound.duration),
        sample_rate_hz=sr,
        peak_dbfs=20.0 * math.log10(peak) if peak > 0 else None,
        clipping_fraction=float(np.mean(np.abs(samples) >= CLIPPING_AMPLITUDE)) if samples.size else 0.0,
    )
    if kind == KIND_ROOM:
        measures.level_dbfs = level_dbfs(samples)
        measures.noise_dbfs = room_noise_dbfs(sound)
        measures.noise_source = "room_take"
        return measures

    frames = voiced_frames(sound, expected_pitch_hz)
    mask = voiced_mask(sound, frames)
    measures.pitch_range_source = frames.range_source
    measures.pitch_slip_fraction = frames.slip_fraction
    measures.voiced_seconds = float(mask.sum() / sr)
    measures.voiced_fraction = float(mask.mean()) if mask.size else 0.0

    if room is not None:
        measures.noise_dbfs = room_noise_dbfs(room)
        measures.noise_source = "room_take"
    elif room_noise is not None and math.isfinite(room_noise):
        measures.noise_dbfs = max(DIGITAL_SILENCE_DBFS, float(room_noise))
        measures.noise_source = "room_take"
    else:
        measures.noise_dbfs = quiet_level_dbfs(sound, frames)
        measures.noise_source = "quiet_parts_of_take" if measures.noise_dbfs is not None else None

    if not mask.any():
        return measures

    measures.level_dbfs = level_dbfs(samples[mask])
    loudest_voice = float(np.max(np.abs(samples[mask])))
    measures.voiced_peak_dbfs = 20.0 * math.log10(loudest_voice) if loudest_voice > 0 else None
    # No voice-to-room figure against digital silence: 170 dB "above the room"
    # would describe the noise gate, not the room.
    if (measures.level_dbfs is not None and measures.noise_dbfs is not None
            and measures.noise_dbfs >= PROCESSED_NOISE_FLOOR_DBFS):
        measures.snr_db = measures.level_dbfs - measures.noise_dbfs

    f0 = frames.f0[frames.voiced]
    median = float(np.median(f0))
    measures.pitch_median_hz = median
    measures.pitch_p05_hz = float(np.percentile(f0, 5))
    measures.pitch_p95_hz = float(np.percentile(f0, 95))
    measures.pitch_sd_st = float(np.std(12.0 * np.log2(f0 / median)))

    freqs, power = voiced_spectrum(sound, frames)
    if freqs is not None:
        measures.upper_tone_share_db = band_ratio_db(freqs, power, UPPER_BAND_HZ, LOWER_BAND_HZ)
        measures.alpha_ratio_db = band_ratio_db(freqs, power, ALPHA_HIGH_HZ, ALPHA_LOW_HZ)

    voiced_sound = parselmouth.Sound(samples[mask], sampling_frequency=sr)
    if voiced_sound.duration >= 0.5:
        measures.cpps_db = _finite(compute_cpps(voiced_sound))
    if kind == KIND_VOWEL:
        if voiced_sound.duration >= 0.5:
            measures.hnr_db = _finite(compute_hnr(voiced_sound, (frames.floor_hz, frames.ceiling_hz)))
        measures.lowest_tone_dominance_db = lowest_tone_dominance_db(sound, frames)
        _cycle_measures(sound, measures)
    return measures


def _finite(value: float) -> float | None:
    return float(value) if value is not None and math.isfinite(value) else None


# DETERMINISTIC: usable, limited or rejected, each with its reasons in plain words.
def judge_take(measures: TakeMeasures) -> TakeQuality:
    """Whether a take can enter the history.

    Rejected takes are asked for again at once and never stored as a
    measurement. Limited takes are stored and kept out of the comparable trend,
    the same split `services/voice/window.py` makes."""
    reasons: list[str] = []
    warnings: list[str] = []
    processing = False

    if measures.clipping_fraction > MAX_CLIPPING_FRACTION:
        reasons.append("it is clipped: the sound was too loud for the microphone")
    elif measures.clipping_fraction > WARNING_CLIPPING_FRACTION:
        warnings.append("a few samples are clipped")

    noise = measures.noise_dbfs
    if noise is not None and noise < PROCESSED_NOISE_FLOOR_DBFS:
        processing = True
        warnings.append(
            "its quiet parts are digital silence, so the phone processed the sound; "
            "level and upper tones cannot be compared with other takes"
        )

    if measures.kind == KIND_ROOM:
        status = STATUS_REJECTED if reasons else (STATUS_LIMITED if warnings else STATUS_USABLE)
        return TakeQuality(status=status, reasons=reasons, warnings=warnings, processing_suspected=processing)

    reject_at = MIN_VOICED_SECONDS_REJECT[measures.kind]
    usable_at = MIN_VOICED_SECONDS_USABLE[measures.kind]
    if measures.voiced_seconds < reject_at:
        reasons.append(f"it holds {measures.voiced_seconds:.1f} s of voice; it needs {reject_at:.1f} s")
    elif measures.voiced_seconds < usable_at:
        warnings.append(f"it holds {measures.voiced_seconds:.1f} s of voice; {usable_at:g} s gives a steadier result")

    if measures.level_dbfs is None or measures.level_dbfs < MIN_LEVEL_DBFS:
        reasons.append("it is too quiet to measure")

    if measures.pitch_slip_fraction > MAX_PITCH_SLIP_FRACTION:
        warnings.append(
            f"the pitch could not be followed on {measures.pitch_slip_fraction:.0%} of the voiced sound"
        )

    if measures.snr_db is not None and not processing:
        if measures.snr_db < MIN_SNR_DB_REJECT:
            reasons.append(f"the room is too loud ({measures.snr_db:.0f} dB between voice and room; it needs {MIN_SNR_DB_REJECT:.0f})")
        elif measures.snr_db < MIN_SNR_DB_USABLE:
            warnings.append(f"the room is a little loud ({measures.snr_db:.0f} dB between voice and room)")

    status = STATUS_REJECTED if reasons else (STATUS_LIMITED if warnings else STATUS_USABLE)
    return TakeQuality(status=status, reasons=reasons, warnings=warnings, processing_suspected=processing)


# DETERMINISTIC: the voice app's jitter and shimmer on its own 3 s vowel window; left unset without one.
def _cycle_measures(sound: parselmouth.Sound, measures: TakeMeasures) -> None:
    """Jitter and shimmer as the voice app read them: on the steadiest 3 s of
    the held vowel (window.standardize_sample, "sv"), with that window's own
    pitch range (praat_metrics.analysis_range), so a number here and a number
    in the voice app mean the same thing. A vowel with no usable 3 s window
    leaves them unset. They are cycle-to-cycle measures: two halves of one
    vowel agreed at 0.66 (jitter) and 0.79 (shimmer) in the design study, so
    they are read only against the speaker's own range."""
    window = standardize_sample(sound, "sv").sound
    if window is None:
        return
    pitch_range = analysis_range(window, SV_CS_RANGE_WIDTH)
    jitter = compute_jitter(window, pitch_range)
    shimmer = compute_shimmer(window, pitch_range)
    measures.jitter_local_pct = _finite(jitter["jitter_local_pct"])
    measures.jitter_ppq5_pct = _finite(jitter["jitter_ppq5_pct"])
    measures.shimmer_local_pct = _finite(shimmer["shimmer_local_pct"])
    measures.shimmer_local_db = _finite(shimmer["shimmer_local_db"])
    measures.shimmer_apq11_pct = _finite(shimmer["shimmer_apq11_pct"])


# DETERMINISTIC: the hoarseness index on voiced-only speech, averaged over balanced chunks; fallback is None.
def avqi_balanced(vowel: parselmouth.Sound, reading: parselmouth.Sound) -> dict | None:
    """AVQI on the held vowel plus VOICED-ONLY speech, the reference's own input.

    The first protocol fed the formula one contiguous 3 s of the reading,
    pauses and unvoiced consonants included. The formula was fitted on a 3 s
    vowel joined to voiced speech of about the same length, so the balance is
    kept: the voiced speech is cut into 3 s chunks, each chunk is scored with
    the same 3 s of vowel, and the mean is reported. A longer reading therefore
    gives more chunks and a steadier mean, without changing what one score
    means. Returns None when the vowel has no usable 3 s or the reading holds
    under AVQI_MIN_SPEECH_SECONDS of voice.

    Secondary by design: the index is a general hoarseness measure, and its
    published change that a patient notices (about 1 point) is large against a
    single take's noise. See the design note before reading a small movement."""
    vowel_window = standardize_sample(prepare(vowel), "sv").sound
    speech = voiced_only(prepare(reading))
    if vowel_window is None or speech is None or speech.duration < AVQI_MIN_SPEECH_SECONDS:
        return None
    whole = int(speech.duration // AVQI_CHUNK_SECONDS)
    if whole == 0:
        chunks = [speech]
    else:
        chunks = [speech.extract_part(i * AVQI_CHUNK_SECONDS, (i + 1) * AVQI_CHUNK_SECONDS) for i in range(whole)]
    results = [compute_avqi(concatenate(vowel_window, chunk)) for chunk in chunks]
    scores = [r.raw_avqi for r in results]
    return {
        "avqi": float(np.mean(scores)),
        "chunk_scores": [float(s) for s in scores],
        "chunks": len(scores),
        "voiced_speech_seconds": float(speech.duration),
        "speech_short": whole == 0,
        # The formula's own spectral slope and tilt (v3), the voice app's "LTAS slope"
        # and "LTAS tilt": measured on the same joined vowel and speech, chunk by chunk.
        "slope_db": float(np.mean([r.slope_db for r in results])),
        "tilt_db": float(np.mean([r.tilt_db for r in results])),
    }


# DETERMINISTIC: what the takes of one check say against each other; missing takes give None fields.
def session_summary(takes: dict[str, TakeMeasures]) -> dict:
    """Compare the everyday and the carried reading of one check.

    Level, pitch and upper tones are read as DIFFERENCES inside one check,
    where the phone, the distance and the room are the same for both takes."""
    everyday = takes.get(KIND_READING)
    carried = takes.get(KIND_READING_CARRIED)
    summary: dict = {
        "carry_gain_db": None,
        "carry_pitch_rise_st": None,
        "carry_upper_tone_change_db": None,
        "carry_cpps_change_db": None,
    }
    if everyday is None or carried is None:
        return summary
    if everyday.level_dbfs is not None and carried.level_dbfs is not None:
        summary["carry_gain_db"] = carried.level_dbfs - everyday.level_dbfs
    if everyday.pitch_median_hz and carried.pitch_median_hz:
        summary["carry_pitch_rise_st"] = 12.0 * math.log2(carried.pitch_median_hz / everyday.pitch_median_hz)
    if everyday.upper_tone_share_db is not None and carried.upper_tone_share_db is not None:
        summary["carry_upper_tone_change_db"] = carried.upper_tone_share_db - everyday.upper_tone_share_db
    if everyday.cpps_db is not None and carried.cpps_db is not None:
        summary["carry_cpps_change_db"] = carried.cpps_db - everyday.cpps_db
    return summary
