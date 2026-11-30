"""The voice check's request and response models (services/voice_session.py).

shared/openapi.json is exported from these, and the phone's types come from
that file. Never hand-edit either; change a model here and export again.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

TakeKind = Literal["room", "vowel", "reading", "reading_carried"]


class VoiceTakePlan(BaseModel):
    """One take of the check: its words, its length, and where it stands."""
    kind: TakeKind
    title: str
    position: str
    task: str
    text: str | None
    language: str | None
    min_seconds: float
    max_seconds: float
    stops_itself: bool
    status: Literal["to_record", "usable", "limited"]
    warnings: list[str]
    take_id: str | None


class VoiceBaseline(BaseModel):
    """Days with a complete check, against the days the owner's own noise band needs."""
    days: int
    needed: int


class VoiceCheckOut(BaseModel):
    date: str
    #: The check in progress today, or null: the phone then mints a new id.
    session_id: str | None
    done: bool
    distance: str
    takes: list[VoiceTakePlan]
    baseline: VoiceBaseline
    content_version: str


class VoiceCapture(BaseModel):
    """What the recorder knows about how the take was captured. Every field
    may be absent: the engine stores "not known", never a guess."""
    device: str | None = None
    voice_processing_off: bool | None = None
    bluetooth: bool | None = None
    track_settings: dict[str, Any] | None = None
    context_sample_rate_hz: float | None = None
    clock_seconds: float | None = None
    app_version: str | None = None


class VoiceTakeIn(BaseModel):
    #: Both ids are minted by the phone: the same take sent twice is stored once.
    session_id: str = Field(min_length=8, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")
    take_id: str = Field(min_length=8, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")
    kind: TakeKind
    #: The phone's clock when the take ended, ISO 8601 with its offset.
    captured_at: str | None = Field(default=None, max_length=40)
    capture: VoiceCapture | None = None
    #: The take as an uncompressed PCM WAV, base64.
    audio_wav_base64: str


class VoiceTakeOut(BaseModel):
    take_id: str
    kind: TakeKind
    #: `rejected`: nothing was stored; record the take again. The reasons say why.
    status: Literal["usable", "limited", "rejected"]
    reasons: list[str]
    warnings: list[str]
    stored: bool
    already_stored: bool
