"""The voice check's request and response models (services/voice_session.py).

shared/openapi.json is exported from these, and the phone's types come from
that file. Never hand-edit either; change a model here and export again.
"""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import BaseModel, Field

#: The name of a take as the check gives it ("room", "vowel", "reading_fr", ...). A word,
#: not a fixed list: which takes a check holds is the engine's content
#: (services/voice/check_content.py), and the phone holds no rule about a kind. It shows
#: the takes the engine lists and sends a take back under the kind it was listed with.
TakeKind = Annotated[str, Field(min_length=2, max_length=40, pattern=r"^[a-z][a-z_]*$")]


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
    """Days with a complete check in today's language, against the days the
    owner's own noise band needs. Each language has its own count."""
    days: int
    needed: int
    #: The name of today's language ("English"), for the line that shows the count.
    language: str | None = None


#: The answers to the question at the end of a check, "Did your throat stay easy?"
#: (services/voice/check_content.THROAT_ANSWERS; tests/api/test_api_voice.py keeps the two equal).
ThroatAnswer = Literal["easy", "slightly_tight", "tight"]


class VoiceThroat(BaseModel):
    """The question at the end of today's check, once it holds every take."""
    #: The finished check the question is about (no longer `session_id`: the next
    #: recording starts a new check).
    session_id: str
    #: The answer given about it, or null while there is none.
    answer: ThroatAnswer | None


class VoiceCheckOut(BaseModel):
    date: str
    #: The check in progress today, or null: the phone then mints a new id.
    session_id: str | None
    done: bool
    distance: str
    takes: list[VoiceTakePlan]
    baseline: VoiceBaseline
    content_version: str
    #: About how long a whole check takes, for the tile's line.
    about_minutes: int
    #: The question at the end of today's check: null while the check is not finished.
    throat: VoiceThroat | None = None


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


class VoiceAnswerIn(BaseModel):
    """The answer given at the end of a check. The check's id is the phone's: the
    same answer sent twice is one row, and a later answer replaces the first."""
    session_id: str = Field(min_length=8, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")
    throat: ThroatAnswer
    #: The phone's clock when the answer was given, ISO 8601 with its offset.
    answered_at: str | None = Field(default=None, max_length=40)


class VoiceAnswerOut(BaseModel):
    session_id: str
    throat: ThroatAnswer
    stored: bool


# ── The voice results: the card on Home and the Voice page (2026-12-01) ─────────────────
# services/voice_results.py builds them from the stored takes.

class VoiceFigure(BaseModel):
    """One number of one check, as the screen shows it."""
    key: str
    #: The day of the check it comes from.
    date: str
    value: float
    display: str
    #: Against the owner's own range: null until the range is set, and on a day of the range itself.
    against_range: Literal["usual", "higher", "lower"] | None


class VoicePoint(BaseModel):
    date: str
    value: float


class VoiceBand(BaseModel):
    """The owner's own range of one figure, from its first five days."""
    centre: float
    low: float
    high: float


class VoiceAxis(BaseModel):
    lo: float
    hi: float
    y_labels: list[str]
    x_labels: list[str]


class VoiceSeries(BaseModel):
    """One figure over the check days of one language."""
    key: str
    group: Literal["carry", "everyday", "carried", "vowel", "hoarseness", "pronunciation", "melody"]
    unit: str
    dp: int
    latest: VoiceFigure
    points: list[VoicePoint]
    band: VoiceBand | None
    #: The days after the range against it, as one period: null until there are such days.
    since_baseline: Literal["no_change_yet", "higher", "lower"] | None
    #: The chart's first and last day: the axis's dates run between them.
    start: str
    end: str
    axis: VoiceAxis | None


class VoiceThroatDay(BaseModel):
    date: str
    answer: ThroatAnswer


class VoiceLanguageResults(BaseModel):
    code: str
    language: str
    baseline: VoiceBaseline
    series: list[VoiceSeries]
    throat: list[VoiceThroatDay]


class VoiceCard(BaseModel):
    """The newest check day with the voice carrying, for Home."""
    date: str
    language: str
    figures: list[VoiceFigure]
    baseline: VoiceBaseline
    throat: ThroatAnswer | None


class VoiceResultsOut(BaseModel):
    date: str
    #: Null before the first check with both readings usable.
    card: VoiceCard | None
    languages: list[VoiceLanguageResults]
