"""Pronunciation in the voice check: what a recording can show of French pronunciation.

## Where this comes from

The owner asked for the check to measure pronunciation too (2026-12-01:
"Add pronunciation", then "Yes, add melody"). The voice app already holds
the method: its French grade ladder (B-macs/health-voice-training,
analysis/french_grades.py) measures four skills from recordings. Three are
takes of the French check and are read here; the fourth, French against
English, is read from the two languages' readings across check days.

  - The French "u" made from an "i". The second formant (F2) follows how far
    forward the tongue body is. A French "u" is an "i" with rounded lips:
    rounding lowers F2 a little, and the tongue stays. An English "oo" pulls
    the tongue back, and F2 falls to about a third. So the share of the "i"'s
    F2 that the "u" keeps says which of the two was made.
  - Vowels that hold one shape. English lets "oh" slide into "oh-oo" and "ay"
    into "ay-ee"; French holds one shape to the end. Measured as the distance
    a vowel moves between its early and its late part, on the Bark scale.
    Every word starts on a voiceless consonant, so the voiced stretch of a
    word is its vowel alone and no speech recogniser is needed to find it.
  - Melody from the easy pitch. Three takes: an easy "mm-hmm" (the anchor:
    the speaker's own easy pitch), a question said without inversion, and
    its answer. A French question of this kind rises at its end and the
    answer settles; the documented pattern of English speakers in French is
    a flatter contour. Both sentences should start near the anchor; the
    voice app records the owner's own report of a lifted starting pitch in
    French. Read as (start, middle, end) pitch of each sentence: the middle
    of its first fifth, of all of it, and of its last tenth; the end against
    the middle in semitones; the start against the anchor in semitones.

The ladder judges four other skills by the speaker's own answer, because a
phone recording cannot show them: where the tongue tip rests and how it
returns, the nasal vowels, and the R. They are not measured here either.
Pretending otherwise would measure the microphone.

## What is different here

  - A measurement, not a test. No pass line and no grade: the ladder's
    thresholds stay in the ladder. A take row holds the raw measures, and they
    are read against the owner's own earlier takes, as every other measure of
    the check is.
  - The voiced stretches come from voice_check.voiced_frames, whose silence
    line follows the voice. A tap or a knock does not hide a quiet vowel.
  - The formant ceiling follows the speaker's USUAL pitch when it is known,
    not the pitch of the take. The ceiling switches at 165 Hz, and a take
    that happens to sit just over it must not move every formant it reads.
  - A question and an answer keep pitch frames up to MELODY_SLIP_SEMITONES
    from their own middle, where every other take keeps 9 semitones: the
    end of a question may rise far, and the rise is the measure.

## A take that cannot be measured

raises MeasurementError with plain words for the screen: no steady voice, a
glide that does not start on an "i", words that run together. The session
then rejects the take and stores nothing, and the page asks for it again. A
recording the engine cannot read is not a result.
"""
from __future__ import annotations

import math
from statistics import median

import numpy as np
import parselmouth
from parselmouth.praat import call

from services.voice.voice_check import (
    KIND_ANSWER, KIND_GLIDE, KIND_HUM, KIND_QUESTION, KIND_WORDS, PITCH_SLIP_SEMITONES, PITCH_STEP_SECONDS,
    VoicedFrames, voiced_frames,
)

PRONUNCIATION_VERSION = "pronunciation_v1"
"""Stored with every measured take. Bump when a measure here changes."""

TASKS = (KIND_GLIDE, KIND_WORDS, KIND_HUM, KIND_QUESTION, KIND_ANSWER)
SENTENCES = (KIND_QUESTION, KIND_ANSWER)

FORMANT_CEILING_LOW_VOICE_HZ = 5000.0
FORMANT_CEILING_HIGH_VOICE_HZ = 5500.0
FORMANT_CEILING_SWITCH_F0_HZ = 165.0
"""Praat's documented ceilings: 5000 Hz for an adult male vocal tract and
5500 Hz for an adult female one, chosen by pitch so that nothing has to be
asked."""
FORMANT_STEP_SECONDS = 0.005
VOICING_BRIDGE_SECONDS = 0.04
"""A gap in the voicing shorter than this is bridged, so one dropped pitch
frame does not cut a vowel in two."""

GLIDE_MIN_SECONDS = 1.0
GLIDE_MIN_I_F2_HZ = 1500.0
"""Under this, the first part of the take was not an "i", and a share of its
second formant would mean nothing."""
WORD_MIN_SECONDS = 0.12
WORDS_MAY_BE_MISSING = 2
"""How many words of the list a take may lack and still be measured. A vowel
said very short is not found; one or two missing words leave a median over
the rest, and the take row says how many were measured."""


HUM_MIN_SECONDS = 0.2
SENTENCE_MIN_SECONDS = 0.5
"""How much voice the "mm-hmm" and a sentence need, as the voice app has them."""
MELODY_SLIP_SEMITONES = 11.0
"""How far a pitch frame of a question or an answer may sit from the take's own
middle before it counts as a tracker slip. Every other take keeps 9 semitones
(voice_check.PITCH_SLIP_SEMITONES). A French question can end high over its
middle, and with 9 the top of a large rise was dropped and the rise read short.
An octave slip is 12 semitones and is still dropped."""


class MeasurementError(ValueError):
    """The take could not be measured. The message is plain words for the
    screen, written as a reason: lower case, no full stop."""


# DETERMINISTIC: the critical-band scale used for vowel distances (Zwicker & Terhardt 1980).
def hz_to_bark(hz: float) -> float:
    return 13.0 * math.atan(0.00076 * hz) + 3.5 * math.atan((hz / 7500.0) ** 2)


# DETERMINISTIC: the voiced stretches of a take as (start, end) seconds; short gaps bridged.
def voiced_runs(frames: VoicedFrames, min_seconds: float) -> list[tuple[float, float]]:
    times = frames.times[frames.voiced]
    if times.size == 0:
        return []
    half = PITCH_STEP_SECONDS / 2.0
    runs = []
    start = previous = float(times[0])
    for current in map(float, times[1:]):
        if current - previous > PITCH_STEP_SECONDS + VOICING_BRIDGE_SECONDS:
            runs.append((start - half, previous + half))
            start = current
        previous = current
    runs.append((start - half, previous + half))
    return [(a, b) for a, b in runs if b - a >= min_seconds]


# DETERMINISTIC: Praat's formant ceiling for this speaker, from the usual pitch when it is known.
def formant_ceiling(pitch_hz: float) -> float:
    return FORMANT_CEILING_LOW_VOICE_HZ if pitch_hz < FORMANT_CEILING_SWITCH_F0_HZ else FORMANT_CEILING_HIGH_VOICE_HZ


def _formants(sound: parselmouth.Sound, ceiling: float) -> parselmouth.Formant:
    return call(sound, "To Formant (burg)", 0.0, 5, ceiling, 0.025, 50)


def _f1_f2(formant: parselmouth.Formant, start: float, end: float) -> tuple[float, float] | None:
    """Median first and second formant over [start, end]. Medians, so one
    frame where the tracker swaps two formants cannot pull the value. None
    when the tracker gives nothing there."""
    f1s, f2s = [], []
    for t in np.arange(start, end + 1e-9, FORMANT_STEP_SECONDS):
        f1 = call(formant, "Get value at time", 1, float(t), "Hertz", "Linear")
        f2 = call(formant, "Get value at time", 2, float(t), "Hertz", "Linear")
        if not (math.isnan(f1) or math.isnan(f2)):
            f1s.append(f1)
            f2s.append(f2)
    return (float(median(f1s)), float(median(f2s))) if f2s else None


def _take_pitch(frames: VoicedFrames) -> float | None:
    voiced = frames.f0[frames.voiced]
    return float(np.median(voiced)) if voiced.size else None


def _ceiling_for(frames: VoicedFrames, usual_pitch_hz: float | None) -> float:
    pitch = usual_pitch_hz if usual_pitch_hz and math.isfinite(usual_pitch_hz) and usual_pitch_hz > 0 else _take_pitch(frames)
    return formant_ceiling(pitch if pitch else 0.0)


# DETERMINISTIC: the "i" and the French "u" of one breath; raises MeasurementError when there is no such glide.
def measure_glide(sound: parselmouth.Sound, frames: VoicedFrames, usual_pitch_hz: float | None = None) -> dict:
    """One breath: a long "i" that becomes a French "u" by rounding the lips.

    The longest voiced stretch is the glide. Its "i" is read between 10% and
    35% of the way through, its "u" between 65% and 90%; the middle, where
    the lips move, is left out. `f2_retention` is the share of the "i"'s
    second formant that the "u" keeps."""
    runs = voiced_runs(frames, GLIDE_MIN_SECONDS)
    if not runs:
        raise MeasurementError("no steady voice of one second was found; hold the \"i\" and then the \"u\" "
                               "on one breath, about 2 seconds each")
    start, end = max(runs, key=lambda run: run[1] - run[0])
    ceiling = _ceiling_for(frames, usual_pitch_hz)
    formant = _formants(sound, ceiling)
    span = end - start
    first = _f1_f2(formant, start + 0.10 * span, start + 0.35 * span)
    second = _f1_f2(formant, start + 0.65 * span, start + 0.90 * span)
    if first is None or second is None:
        raise MeasurementError("the vowel could not be read; record it again")
    if first[1] < GLIDE_MIN_I_F2_HZ:
        raise MeasurementError("the start did not sound like an \"i\"; begin on a long \"i\" as in \"si\", "
                               "then round your lips into the \"u\"")
    return {
        "i_f1_hz": first[0], "i_f2_hz": first[1], "u_f1_hz": second[0], "u_f2_hz": second[1],
        "f2_retention": second[1] / first[1],
        "glide_seconds": span,
        "formant_ceiling_hz": ceiling,
    }


# DETERMINISTIC: how far each word's vowel moves from its early to its late part; raises MeasurementError when the words run together.
def measure_words(sound: parselmouth.Sound, frames: VoicedFrames, words: int,
                  usual_pitch_hz: float | None = None) -> dict:
    """One-syllable words with a pause after each. The vowel of a word is its
    voiced stretch. Its early part (15% to 35%) and its late part (65% to
    85%) are each read as one point in the F1/F2 plane, in Bark; the distance
    between the two points is the word's drift. A held vowel moves almost
    nothing; an English "oh" or "ay" moves about one Bark.

    With more stretches than words, the longest are the vowels and the rest
    are stray sounds."""
    runs = voiced_runs(frames, WORD_MIN_SECONDS)
    if len(runs) < max(2, words - WORDS_MAY_BE_MISSING):
        found = "no separate words were" if len(runs) < 2 else f"{len(runs)} separate words were"
        raise MeasurementError(f"{found} found, and the list has {words}; say each word once, "
                               "with a short pause after each")
    runs = sorted(sorted(runs, key=lambda run: run[1] - run[0], reverse=True)[:words])
    ceiling = _ceiling_for(frames, usual_pitch_hz)
    formant = _formants(sound, ceiling)
    measured = []
    for start, end in runs:
        span = end - start
        early = _f1_f2(formant, start + 0.15 * span, start + 0.35 * span)
        late = _f1_f2(formant, start + 0.65 * span, start + 0.85 * span)
        if early is None or late is None:
            continue
        measured.append({
            "at_s": start, "seconds": span,
            "early_f1_hz": early[0], "early_f2_hz": early[1], "late_f1_hz": late[0], "late_f2_hz": late[1],
            "drift_bark": math.hypot(hz_to_bark(late[0]) - hz_to_bark(early[0]),
                                     hz_to_bark(late[1]) - hz_to_bark(early[1])),
        })
    if len(measured) < max(2, words - WORDS_MAY_BE_MISSING):
        raise MeasurementError("the vowels could not be read; record the words again")
    return {
        "words_expected": words, "words_measured": len(measured),
        "median_drift_bark": float(median(word["drift_bark"] for word in measured)),
        "words": measured,
        "formant_ceiling_hz": ceiling,
    }


# DETERMINISTIC: signed pitch interval in semitones; positive when `hz` is above `reference_hz`.
def semitones(hz: float, reference_hz: float) -> float:
    return 12.0 * math.log2(hz / reference_hz)


# DETERMINISTIC: the voiced frames a task is read on.
def voiced_frames_for(task: str, sound: parselmouth.Sound, usual_pitch_hz: float | None = None) -> VoicedFrames:
    """voice_check.voiced_frames, with the slip guard of the task: wider for a
    question and an answer (MELODY_SLIP_SEMITONES)."""
    slip = MELODY_SLIP_SEMITONES if task in SENTENCES else PITCH_SLIP_SEMITONES
    return voiced_frames(sound, usual_pitch_hz, slip_semitones=slip)


def _voiced_f0(frames: VoicedFrames) -> np.ndarray:
    """The pitch of the voiced frames, in time order."""
    return frames.f0[frames.voiced]


# DETERMINISTIC: the easy pitch of an "mm-hmm"; raises MeasurementError when none was heard.
def measure_hum(frames: VoicedFrames) -> dict:
    f0 = _voiced_f0(frames)
    if f0.size * PITCH_STEP_SECONDS < HUM_MIN_SECONDS:
        raise MeasurementError("no \"mm-hmm\" was heard; say an easy \"mm-hmm\", as if you agree with someone")
    return {"pitch_hz": float(np.median(f0)), "voiced_seconds": f0.size * PITCH_STEP_SECONDS}


# DETERMINISTIC: the melody of one sentence against its own middle and the check's anchor; raises MeasurementError when too little was heard.
def measure_sentence(frames: VoicedFrames, what: str, anchor_hz: float | None = None) -> dict:
    """(start, middle, end) pitch of a sentence, as the voice app reads it:
    the middle of the first fifth of its voiced frames, of all of them, and of
    the last tenth (at least five frames each). `end_rise_st` is the end
    against the middle; `start_above_anchor_st` the start against the check's
    "mm-hmm", None when the check holds none."""
    f0 = _voiced_f0(frames)
    n = f0.size
    if n * PITCH_STEP_SECONDS < SENTENCE_MIN_SECONDS:
        raise MeasurementError(f"too little of the {what} was heard; say the whole sentence at an easy "
                               "speaking volume")
    start = float(np.median(f0[: max(5, n // 5)]))
    middle = float(np.median(f0))
    end = float(np.median(f0[-max(5, n // 10):]))
    anchored = anchor_hz is not None and math.isfinite(anchor_hz) and anchor_hz > 0
    return {
        "start_hz": start, "middle_hz": middle, "end_hz": end,
        "end_rise_st": semitones(end, middle),
        "anchor_hz": float(anchor_hz) if anchored else None,
        "start_above_anchor_st": semitones(start, anchor_hz) if anchored else None,
        "voiced_seconds": n * PITCH_STEP_SECONDS,
    }


# DETERMINISTIC: the pronunciation block of one take; raises MeasurementError when the take cannot be read.
def measure(task: str, sound: parselmouth.Sound, frames: VoicedFrames, *, items: int | None = None,
            usual_pitch_hz: float | None = None, anchor_hz: float | None = None) -> dict:
    """`sound` is the prepared take (voice_check.prepare) and `frames` its
    voiced frames (voiced_frames_for). `items` is the number of words the
    take's list holds; `anchor_hz` the pitch of the check's "mm-hmm"."""
    if task == KIND_GLIDE:
        measures = measure_glide(sound, frames, usual_pitch_hz)
    elif task == KIND_WORDS:
        if not items:
            raise ValueError("a words take needs the number of words in its list")
        measures = measure_words(sound, frames, items, usual_pitch_hz)
    elif task == KIND_HUM:
        measures = measure_hum(frames)
    elif task in SENTENCES:
        measures = measure_sentence(frames, task, anchor_hz)
    else:
        raise ValueError(f"Not a pronunciation task: {task!r}")
    return {"ruleset": PRONUNCIATION_VERSION, "task": task, **measures}
