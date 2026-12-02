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


class VoiceVhi10Total(BaseModel):
    """A VHI-10 kept: before day 1 or after day 10, and its total of 40."""
    when: Literal["before", "after"]
    date: str
    total: int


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
    #: The VHI-10 totals kept by the voice training (2026-12-02), before day 1 first.
    vhi10: list[VoiceVhi10Total] = Field(default_factory=list)


# ── The voice training: the voice app's 10-day plan (2026-12-02) ─────────────────────────
# services/voice_training.py says where the owner stands; services/voice/training_content.py
# holds the cards. The phone shows the cards' words as sent and holds no rule about a day.

#: An id the phone mints (a ULID): the same entry sent twice is stored once.
EntryId = Annotated[str, Field(min_length=8, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")]
CardId = Annotated[str, Field(min_length=2, max_length=60, pattern=r"^[a-z][a-z0-9_]*$")]
VhiWhen = Literal["before", "after"]


# ── The French grade ladder (2026-12-02): services/voice_ladder.py ──────────────────────

#: How a grade is tested for him: his own answer; judged on the day's French check; or a test
#: of its own (grade 8).
LadderTest = Literal["self", "check", "own_test"]
Technique = Literal["yes", "partly", "not_yet"]


class VoiceLadderGrade(BaseModel):
    number: int
    title: str
    skill: str
    test: LadderTest
    status: Literal["passed", "current", "locked"]
    passing_days: int
    #: Grades 2 and 3 once the contrast is recorded: whether the app told his English from his
    #: French. Null for every other grade, and before the contrast.
    heard: bool | None


class VoiceLadderCurrent(BaseModel):
    """The grade he is on. A grade of his own answer reads `text` and asks `self_check`."""
    number: int
    title: str
    skill: str
    test: LadderTest
    card_ids: list[CardId]
    passing_days: int
    prompt: str | None
    text: str | None
    text_language: str | None
    self_check: str | None
    #: A grade judged on the check: the language today's check reads ("French", "English").
    check_language_today: str | None


class VoiceLadderLine(BaseModel):
    """One thing a test looked at, by its name (the phone holds the words), and whether it held."""
    key: str
    passed: bool


class VoiceLadderTestResult(BaseModel):
    date: str
    grade: int
    passed: bool
    source: LadderTest
    lines: list[VoiceLadderLine]


class VoiceLadderHeard(BaseModel):
    number: int
    heard: bool


class VoiceLadderContrast(BaseModel):
    done: bool
    done_on: str | None
    recorded: int
    needed: int
    grades: list[VoiceLadderHeard]


class VoiceLadder(BaseModel):
    """Where the owner stands on the French grade ladder, on the phone's day.

    `stage`: `locked` (the plan is not complete), `contrast` (the one-off contrast first),
    `grade` (the current grade), `complete`."""
    date: str
    stage: Literal["locked", "contrast", "grade", "complete"]
    opened_on: str | None
    pass_days: int
    grades: list[VoiceLadderGrade]
    current: VoiceLadderCurrent | None
    #: A test counted today, of any grade: the next one is tomorrow.
    tested_today: bool
    today: VoiceLadderTestResult | None
    contrast: VoiceLadderContrast
    technique_answers: list[Technique]
    version: str


class VoiceLadderRecordingOut(BaseModel):
    """One of the ladder's own recordings (the contrast, grade 8's paragraph), in the check's
    own shape, so the check's page records it."""
    date: str
    test: Literal["contrast", "carryover"]
    #: The recording in progress, or null: the phone then mints a new id.
    session_id: str | None
    done: bool
    distance: str
    takes: list[VoiceTakePlan]
    content_version: str
    about_minutes: int
    #: Grade 8's question once its two readings are stored; null otherwise.
    throat: VoiceThroat | None = None


class VoiceLadderAttemptIn(BaseModel):
    """His own answer on today's test of a grade of his own answer."""
    id: EntryId
    grade: int = Field(ge=1, le=8)
    technique: Technique
    ease: ThroatAnswer
    #: The phone's clock, ISO 8601 with its offset.
    at: str | None = Field(default=None, max_length=40)


class VoiceLadderAttemptOut(BaseModel):
    id: str
    grade: int
    stored: bool
    already_stored: bool


class VoiceTrainingRange(BaseModel):
    """His own range in one language: its complete check days so far, of the days it needs."""
    language: str
    code: str
    days: int
    needed: int


class VoiceTrainingCard(BaseModel):
    """One card as the screen shows it: four steps, a text to read when it has one, a countdown."""
    card_id: CardId
    title: str
    group: str
    seconds: int
    steps: list[str]
    text: str | None
    #: "en" or "fr": the language the text is read in.
    text_language: str | None
    #: A device the card needs ("Pulmo-Train"), or null.
    device: str | None


class VoiceTrainingItem(BaseModel):
    """One item of today's plan day: the check (card_id null), then the cards in order."""
    kind: Literal["check", "card"]
    card_id: CardId | None
    state: Literal["done", "skipped", "next", "upcoming"]


class VoiceTrainingDay(BaseModel):
    number: int
    #: The language today's check reads ("English", "French").
    check_language: str
    about_minutes: int
    items: list[VoiceTrainingItem]


class VoiceLibraryGroup(BaseModel):
    group: str
    card_ids: list[CardId]


class VoiceTrainingOut(BaseModel):
    """Where the owner stands in the voice training, on the phone's day.

    `stage`: `range` (his own range is not set in both languages; day 1 waits),
    `vhi10_before`, `readiness` ("Is your voice worse today?"), `day` (today's plan day),
    `done_today` (the next day opens tomorrow), `vhi10_after`, `complete`."""
    date: str
    stage: Literal["range", "vhi10_before", "readiness", "day", "done_today", "vhi10_after", "complete"]
    plan_days: int
    days_done: int
    started_on: str | None
    ranges: list[VoiceTrainingRange]
    day: VoiceTrainingDay | None
    #: "worse" when today's answer was "Yes, worse": asked again tomorrow.
    readiness_today: Literal["worse"] | None
    vhi10_due: VhiWhen | None
    vhi10: list[VoiceVhi10Total]
    vhi10_questions: list[str]
    vhi10_choices: list[str]
    cards: list[VoiceTrainingCard]
    #: Every card by group; empty until day 1 opens.
    library: list[VoiceLibraryGroup]
    content_version: str
    #: The French grade ladder (services/voice_ladder.py). Absent from an answer kept on the
    #: phone from before the ladder.
    ladder: VoiceLadder | None = None


class VoiceCardIn(BaseModel):
    """A card done or skipped on a plan day."""
    id: EntryId
    plan_day: int = Field(ge=1, le=10)
    card_id: CardId
    outcome: Literal["done", "skipped"]
    #: The phone's clock, ISO 8601 with its offset.
    at: str | None = Field(default=None, max_length=40)


class VoiceCardOut(BaseModel):
    id: str
    stored: bool
    already_stored: bool


class VoiceReadinessIn(BaseModel):
    """The answer to "Is your voice worse today?" before day 1."""
    id: EntryId
    answer: Literal["worse", "not_worse"]
    at: str | None = Field(default=None, max_length=40)


class VoiceReadinessOut(BaseModel):
    id: str
    answer: Literal["worse", "not_worse"]
    stored: bool
    already_stored: bool


class VoiceVhi10In(BaseModel):
    """A VHI-10: ten answers, each 0 (never) to 4 (always), in the questions' order."""
    id: EntryId
    when: VhiWhen
    answers: list[Annotated[int, Field(ge=0, le=4)]] = Field(min_length=10, max_length=10)
    at: str | None = Field(default=None, max_length=40)


class VoiceVhi10Out(BaseModel):
    id: str
    when: VhiWhen
    total: int
    stored: bool
    already_stored: bool
