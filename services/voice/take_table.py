# Brought over from B-macs/health-voice-training@4fe534f (analysis/take_table.py), 2026-11-30.
# Only the imports and file paths differ. Change it here from now on: the voice
# app's copy is frozen (services/voice/__init__.py says why).
"""The take table: one row per recorded take, with everything needed to read it later.

## Why a table of takes (2026-11-30)

A stored session used to be one record holding two indices and fifteen
parameters, computed on audio that was then thrown away. When the method
improved, nothing stored could be measured again, and a question the record
was not built for -- how loud was that reading, what pitch was it spoken at --
had no answer.

A take row is built the other way round. It holds the raw measures of ONE
take, the conditions it was recorded under, its quality verdict, and the
versions of the code that read it. Sessions, days and trends are worked out
from the rows; nothing is summed before it is stored. With the raw audio kept
beside the table (the recorder's job, not this module's), a later version of
`services/voice/voice_check.py` can read every take again and write a new row
beside the old one.

## What a row is NOT

It is not a score. No norm, cutoff or flag is stored: those belong to the
reader, and they change. It holds no audio, and the `source` block names a
file, never its bytes.
"""
from __future__ import annotations

import csv
import io
from typing import Any, Iterable, Mapping

from services.voice.voice_check import (
    TAKE_KINDS,
    VOICE_CHECK_ANALYSIS_VERSION,
    TakeMeasures,
    TakeQuality,
)

TAKE_SCHEMA = "voice_take_v2"
"""v2 (2026-12-01): `kind` names the check's take ("reading_fr"), which may be
more than how it was measured, and `measured_as` holds the analysis's task
("reading"). In a v1 row the two were one field. A pronunciation take also
carries a `pronunciation` block (services/voice/pronunciation.py); no other
take has the key."""

CAPTURE_FIELDS = (
    "device", "distance_cm", "voice_processing_off", "bluetooth", "container", "source_sample_rate_hz",
    # Added in Health (2026-11-30), for the phone's recorder: the microphone track's own
    # settings as the browser reported them, the audio context's rate, the take's length by
    # the clock (against the samples received), and the app build that recorded it.
    "track_settings", "context_sample_rate_hz", "clock_seconds", "app_version",
)
"""What the recorder knows about how a take was captured. Every field may be
None: a hand-saved file knows none of them, and a row must say "not known"
rather than guess. `voice_processing_off` is the one the level measures stand
on -- with the phone's own gain control running, a dBFS level describes the
phone, not the voice."""


# DETERMINISTIC: one stored row for one take; raises ValueError for an unknown kind.
def build_take_record(
    *,
    session_id: str,
    take_id: str,
    kind: str,
    measures: TakeMeasures,
    quality: TakeQuality,
    captured_on: str | None = None,
    captured_at: str | None = None,
    language: str | None = None,
    source: Mapping[str, Any] | None = None,
    capture: Mapping[str, Any] | None = None,
    pronunciation: Mapping[str, Any] | None = None,
    hoarseness: Mapping[str, Any] | None = None,
) -> dict:
    """`captured_on` is the speaker's local calendar day (YYYY-MM-DD) as the
    recorder gave it; this module never works a date out for itself.

    `kind` is the take as the check names it; a reading carries its language
    there ("reading_fr"), so takes grouped by kind never mix two languages.
    How it was measured is `measures.kind`, one of TAKE_KINDS.

    `pronunciation` is the French takes' own block (services/voice/
    pronunciation.py); `hoarseness` is the everyday reading's hoarseness index
    with the held vowel of its check (voice_check.avqi_balanced). A take that
    has neither has neither key."""
    if not kind:
        raise ValueError("A take needs its kind")
    if measures.kind not in TAKE_KINDS:
        raise ValueError(f"Unknown take kind: {measures.kind!r}")
    capture = capture or {}
    record = {
        "schema": TAKE_SCHEMA,
        "analysis_version": VOICE_CHECK_ANALYSIS_VERSION,
        "session_id": session_id,
        "take_id": take_id,
        "kind": kind,
        "measured_as": measures.kind,
        "language": language,
        "captured_on": captured_on,
        "captured_at": captured_at,
        "source": dict(source or {}),
        "capture": {name: capture.get(name) for name in CAPTURE_FIELDS},
        "quality": quality.as_dict(),
        "measures": {k: v for k, v in measures.as_dict().items() if k != "kind"},
    }
    if pronunciation is not None:
        record["pronunciation"] = dict(pronunciation)
    if hoarseness is not None:
        record["hoarseness"] = dict(hoarseness)
    return record


# DETERMINISTIC: a single-level copy of a record, lists joined with " | ".
def flatten_record(record: Mapping[str, Any]) -> dict:
    flat: dict[str, Any] = {}
    for key, value in record.items():
        if isinstance(value, Mapping):
            for inner, inner_value in value.items():
                flat[f"{key}.{inner}"] = " | ".join(map(str, inner_value)) if isinstance(inner_value, list) else inner_value
        else:
            flat[key] = value
    return flat


# DETERMINISTIC: the records as CSV text, columns in first-seen order.
def records_to_csv(records: Iterable[Mapping[str, Any]]) -> str:
    rows = [flatten_record(r) for r in records]
    columns: list[str] = []
    for row in rows:
        for name in row:
            if name not in columns:
                columns.append(name)
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=columns, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue()
