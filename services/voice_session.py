"""The voice check as the phone runs it: what it asks for, one take in, where a check stands.

Three layers, as for the training sessions:

  services/voice/check_content.py   WHAT   the takes, their words, the reading text
  this module                       WHICH  what is still to record, what a take's
                                           verdict is, what is stored
  app/src/lib/recorder.ts           HOW    the recording itself

WHY THE PHONE SENDS EVERY TAKE HERE AT ONCE. The quality verdict is a rule,
and the phone holds no rule: it shows what the engine answers. A rejected
take is asked for again while the owner still holds the phone at its
distance; a take that could only be judged later would be judged when nothing
can be done about it.

WHAT IS STORED, AND IN WHICH ORDER.

  1. The take is read and judged. A REJECTED take stores nothing: it is asked
     for again and never enters the history (voice_check.judge_take).
  2. The sound is kept first, as FLAC, in a private Storage bucket. FLAC is
     lossless, so a later analysis reads the same samples.
  3. Then the take's row is written, with the name of its sound.

Sound before row, on purpose. A row without its sound is the state the voice
app was in: measures that no later analysis can read again. If the sound
cannot be kept, the request fails, the phone keeps the take in its outbox and
sends it again, and nothing half-stored is left behind.

A TAKE SENT TWICE IS ONE TAKE (rebuild rule 4). The phone mints the take's id.
A take that is already stored answers as it was stored and is not measured
again.

A TAKE RECORDED AGAIN IS A NEW TAKE. A stored take with a note (limited) may
be recorded again in the same check, under a new id. The NEWEST take of a
kind is then the check's take: the page shows it, and the newest room take is
the one the takes after it are judged against. The older take stays stored
with its sound; a later analysis reads the newest of each kind per check.

THE DAY IS THE PHONE'S (rebuild rule 3). `today` and the take's own day come
from the caller; nothing here reads a clock. `now` is the instant the route
read, used only to stamp the row.

NOTHING HERE COUNTS AS TRAINING. A voice check is not a session: it is in no
training table, so strain, the load ratio, logged days and the failed-week
rule never see it.
"""
from __future__ import annotations

import base64
import binascii
from datetime import date, datetime

from services.voice import check_content as content

#: Days with a complete check before the owner's own noise band is trusted
#: (services/voice/tracking_stats.MIN_BASELINE_CHECKS; written out here so the
#: plan can be answered without importing the analysis).
BASELINE_DAYS = 5

STATUS_REJECTED = "rejected"
#: What a take's kind is called when its pitch is compared with earlier takes:
#: both readings share one usual pitch, the held vowel has its own.
_PITCH_GROUP = {content.KIND_VOWEL: "vowel", content.KIND_READING: "speech",
                content.KIND_READING_CARRIED: "speech"}

MAX_WAV_BYTES = 16 * 1024 * 1024
"""A take larger than this is refused before it is decoded. A minute of
48 kHz 16-bit mono is under 6 MB."""


class TakeRefused(ValueError):
    """The request itself is wrong (an unknown kind, no sound, a day that does
    not match). `code` is the engine's short refusal name."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def audio_object_name(captured_on: str, session_id: str, take_id: str, kind: str) -> str:
    """Where a take's sound is kept: one folder per day, then per check."""
    return f"{captured_on}/{session_id}/{take_id}-{kind}.flac"


def _takes_on(rows: list[dict], day: date) -> list[dict]:
    return [r for r in rows if r["captured_on"] == day.isoformat()]


def _latest_session(rows: list[dict]) -> str | None:
    """The check a day's newest take belongs to."""
    return max(rows, key=lambda r: (r["stored_at"], r["take_id"]))["session_id"] if rows else None


def _complete_days(rows: list[dict]) -> int:
    """Days on which one check holds all four takes."""
    by_check: dict[tuple[str, str], set[str]] = {}
    for row in rows:
        by_check.setdefault((row["captured_on"], row["session_id"]), set()).add(row["kind"])
    return len({day for (day, _), kinds in by_check.items() if kinds >= set(content.KINDS)})


def _take_state(take: dict, stored: dict | None) -> dict:
    quality = stored["record"]["quality"] if stored else None
    return {
        "kind": take["kind"],
        "title": take["title"],
        "position": take["position"],
        "task": take["task"],
        "text": take["text"],
        "language": take["language"],
        "min_seconds": take["min_seconds"],
        "max_seconds": take["max_seconds"],
        "stops_itself": take["stops_itself"],
        "status": stored["status"] if stored else "to_record",
        "warnings": list(quality["warnings"]) if quality else [],
        "take_id": stored["take_id"] if stored else None,
    }


def check_state(repo, today: date) -> dict:
    """What a voice check asks for, and where today's check stands.

    Today's check is the one today's newest stored take belongs to. Once it
    holds all four takes it is done, and the next recording starts a new
    check (`session_id` is then None: the phone mints one)."""
    rows = repo.get_voice_takes()
    todays = _takes_on(rows, today)
    session_id = _latest_session(todays)
    stored = {r["kind"]: r for r in todays if r["session_id"] == session_id}
    done = set(stored) >= set(content.KINDS)
    return {
        "date": today.isoformat(),
        "session_id": None if done else session_id,
        "done": done,
        "distance": content.DISTANCE,
        "takes": [_take_state(take, stored.get(take["kind"])) for take in content.TAKES],
        "baseline": {"days": _complete_days(rows), "needed": BASELINE_DAYS},
        "content_version": content.CONTENT_VERSION,
    }


def _answer(row: dict, *, stored: bool, already: bool) -> dict:
    quality = row["record"]["quality"]
    return {
        "take_id": row["take_id"],
        "kind": row["kind"],
        "status": row["status"],
        "reasons": list(quality["reasons"]),
        "warnings": list(quality["warnings"]),
        "stored": stored,
        "already_stored": already,
    }


def _rejected(take_id: str, kind: str, reasons: list[str]) -> dict:
    return {"take_id": take_id, "kind": kind, "status": STATUS_REJECTED, "reasons": reasons,
            "warnings": [], "stored": False, "already_stored": False}


MAX_CLOCK_DRIFT = 0.03
MIN_CLOCK_DRIFT_SECONDS = 0.25


def capture_findings(capture: dict, facts: dict) -> tuple[list[str], list[str]]:
    """What the recorder's own report says about a take: (reasons to reject,
    warnings that make it limited).

    The measures stand on the capture chain, and only the recorder knows it.
    - A Bluetooth microphone is refused: it changes the microphone and the
      sample rate, so the take is another instrument's.
    - Voice processing that was on, or not reported off, makes the take
      limited: with the phone's own gain control running, level describes the
      phone. iOS turns that processing on unless the recorder asks otherwise,
      and reports differ between iOS versions, so "not reported" is not "off".
    - A recording shorter than the clock says lost samples on the way (WebKit
      drops them under load). The lost stretch is a click to the analysis.
    """
    reasons: list[str] = []
    warnings: list[str] = []
    if capture.get("bluetooth") is True:
        reasons.append("a headset or Bluetooth microphone was used; disconnect it and use the phone's own microphone")
    if capture.get("voice_processing_off") is not True:
        warnings.append("the phone did not confirm that its voice processing was off, "
                        "so the level of this take cannot be compared with other takes")
    clock = capture.get("clock_seconds")
    rate = facts.get("source_sample_rate_hz")
    if isinstance(clock, (int, float)) and clock > 0 and rate:
        recorded = facts["frames"] / rate
        if abs(recorded - clock) > max(MIN_CLOCK_DRIFT_SECONDS, MAX_CLOCK_DRIFT * clock):
            warnings.append(f"the recording holds {recorded:.1f} s of sound for {clock:.1f} s on the clock, "
                            "so the phone lost part of it")
    return reasons, warnings


def decode_wav(audio_wav_base64: str) -> bytes:
    if not audio_wav_base64:
        raise TakeRefused("no_audio")
    if len(audio_wav_base64) > MAX_WAV_BYTES * 4 // 3 + 4:
        raise TakeRefused("audio_too_large")
    try:
        return base64.b64decode(audio_wav_base64, validate=True)
    except (binascii.Error, ValueError):
        raise TakeRefused("audio_not_base64") from None


def submit_take(repo, *, today: date, now: datetime, session_id: str, take_id: str, kind: str,
                captured_at: str | None, capture: dict | None, audio_wav_base64: str) -> dict:
    """Read, judge and store one take; the verdict in the phone's words.

    Raises TakeRefused for a request that is wrong in itself. Every other
    outcome is an answer: usable or limited (stored), or rejected (not stored,
    with the reasons)."""
    if kind not in content.KINDS:
        raise TakeRefused("unknown_take_kind")
    if not session_id or not take_id:
        raise TakeRefused("take_without_ids")

    rows = repo.get_voice_takes()
    for row in rows:
        if row["take_id"] == take_id:
            return _answer(row, stored=True, already=True)

    # Praat is imported here, not when the engine starts (services/voice/__init__.py).
    from services.voice import audio, take_table
    from services.voice import tracking_stats as stats
    from services.voice import voice_check as vc

    data = decode_wav(audio_wav_base64)
    try:
        sound, facts = audio.sound_from_wav(data)
    except audio.AudioError as exc:
        return _rejected(take_id, kind, [str(exc)])

    # The check's room take is its newest one (rows are oldest first): a room take
    # recorded again replaces the first for every take after it.
    room = next((r for r in reversed(rows) if r["session_id"] == session_id and r["kind"] == vc.KIND_ROOM), None)
    room_noise = room["record"]["measures"].get("noise_dbfs") if room else None
    group = _PITCH_GROUP.get(kind)
    usual_pitch = stats.expected_pitch(
        r["record"]["measures"].get("pitch_median_hz") for r in rows if _PITCH_GROUP.get(r["kind"]) == group
    ) if group else None

    measures = vc.measure_take(sound, kind, expected_pitch_hz=usual_pitch,
                               room_noise=None if kind == vc.KIND_ROOM else room_noise)
    quality = vc.judge_take(measures)
    reasons, warnings = capture_findings(capture or {}, facts)
    quality.reasons.extend(reasons)
    quality.warnings.extend(warnings)
    if quality.reasons:
        return _rejected(take_id, kind, list(quality.reasons))
    if quality.warnings and quality.status == vc.STATUS_USABLE:
        quality.status = vc.STATUS_LIMITED

    take = next(t for t in content.TAKES if t["kind"] == kind)
    conditions = {**(capture or {}), "container": facts["container"],
                  "source_sample_rate_hz": facts["source_sample_rate_hz"]}
    record = take_table.build_take_record(
        session_id=session_id, take_id=take_id, kind=kind, measures=measures, quality=quality,
        captured_on=today.isoformat(), captured_at=captured_at, language=take["language"],
        source={"channels": facts["channels"], "frames": facts["frames"],
                "content_version": content.CONTENT_VERSION, "distance_rule": content.DISTANCE_RULE,
                "reading_id": content.READING_ID if take["text"] else None},
        capture=conditions,
    )
    name = audio_object_name(today.isoformat(), session_id, take_id, kind)
    repo.keep_voice_audio(name, audio.flac_from_wav(data))
    row = {
        "take_id": take_id, "session_id": session_id, "captured_on": today.isoformat(),
        "captured_at": captured_at, "kind": kind, "language": take["language"],
        "status": quality.status, "analysis_version": vc.VOICE_CHECK_ANALYSIS_VERSION,
        "record": record, "audio_object": name, "stored_at": now.isoformat(timespec="seconds"),
    }
    repo.save_voice_take(row)
    return _answer(row, stored=True, already=False)
