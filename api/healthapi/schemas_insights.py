"""Request and response models of the Insights screens, the Sync tab's data
and actions, the Oura login and Settings (services/insights_screens.py,
services/flexibility_screen.py, services/engine_actions.py). Part of the
contract exported to shared/openapi.json (healthapi.export_openapi). Never
hand-edit the exported files; change a model here and export again.

A deep structure a service already defines (the stage status, a slope row,
the shadow report) is carried as an object of its own keys rather than
re-declared field by field here: the service is the specification.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from pydantic import BaseModel


# ── Strength ─────────────────────────────────────────────────────────────────

class MetricOption(BaseModel):
    label: str
    key: str
    unit: str
    short: str | None = None


class StrengthReadout(BaseModel):
    current: float | None
    previous: float | None
    unit: str
    points: bool
    delta: float | None
    pct: float | None
    #: up, down, flat, or None without both weeks.
    tone: str | None
    labels: list[str]


class Sector(BaseModel):
    kg: float
    sets: int
    unloaded_reps: float
    unloaded_seconds: float
    #: Reps on a machine whose stack shows units, not kilograms (never in `kg`).
    unit_reps: float = 0.0


class TonnageWeekOut(BaseModel):
    week_start: date
    training_days: int
    overall: Sector
    upper_body: Sector
    core: Sector
    lower_body: Sector


class TextLine(BaseModel):
    label: str
    text: str


class SplitPart(BaseModel):
    region: str
    points: float
    pct: float


class RegionCard(BaseModel):
    region: str
    points: float
    pct: float
    confidence: float
    index_label: str
    index_text: str
    band: str
    tone: str
    off: bool


class TrendWeek(BaseModel):
    label: str
    #: That week's lifts as a % of 2025; None without a lift.
    measured: float | None
    #: The headline as it read that week.
    level: float | None


class AreaRow(BaseModel):
    region: str
    #: measured, too_few, none or hold_time (services/strength_screen.AREA_*).
    state: str
    pct_of_2025: float | None
    #: How far a too-early area is toward showing a number (0-1).
    progress: float | None
    lifts: int
    hold_date: date | None


class BalancePair(BaseModel):
    """One pair of the muscle balance (WP-44, services/imbalance.py): the two
    sides' values (a % of the lift's standard, or left and right around 100),
    the left side's share of the two, which side is stronger (None: about even
    or no data), how far apart, the sentence, and what it was read from."""
    key: str
    left: str
    right: str
    left_value: float | None
    right_value: float | None
    left_share: float | None
    stronger: str | None
    difference_pct: float | None
    words: str
    parts: list[str]


class BalanceOut(BaseModel):
    pairs: list[BalancePair]
    body_weight_kg: float | None
    method: str


class LiftRow(BaseModel):
    """One lift against its 2025 best (WP-38): its latest session's best set,
    the one-rep max of both, the % and how close the two lifts are (same,
    close, machine or rough)."""
    name: str
    region: str
    pct_of_2025: float
    weight_kg: float
    reps: int
    date: date
    one_rm_kg: float
    one_rm_2025_kg: float
    match: str


class VolumeWeek(BaseModel):
    label: str
    upper_body: float
    core: float
    lower_body: float
    total: float
    #: The caller's own week, not finished.
    current: bool


class VolumeFull(BaseModel):
    label: str
    kg: float
    previous_label: str
    previous_kg: float
    delta: float
    pct: float | None
    tone: str


class VolumeNow(BaseModel):
    label: str
    kg: float
    days: int


class VolumeLine(BaseModel):
    #: last_full or this_week.
    week: str
    area: str
    text: str


class VolumeOut(BaseModel):
    weeks: list[VolumeWeek]
    hi: float
    last_full: VolumeFull | None
    this_week: VolumeNow | None
    unloaded: list[VolumeLine]


class StrengthOut(BaseModel):
    today: date
    load_error: str | None
    overall: float | None
    calibrating: bool
    metrics: list[MetricOption]
    metric: str
    readout: StrengthReadout
    axis: dict[str, float]
    score_series: list[dict[str, Any]]
    tonnage: list[TonnageWeekOut]
    week_labels: list[str]
    unloaded: list[TextLine]
    split: list[SplitPart]
    regions: list[RegionCard]
    unmapped: list[str]
    imbalances: dict[str, Any]
    imbalance_count: int | None
    trend: list[TrendWeek] = []
    trend_axis: dict[str, float] = {}
    areas: list[AreaRow] = []
    volume: VolumeOut | None = None
    lifts: list[LiftRow] = []
    balance: BalanceOut | None = None


# ── Metabolism ───────────────────────────────────────────────────────────────

class MetabolismMetric(BaseModel):
    label: str
    key: str
    unit: str
    dp: int
    span: float
    src: str
    better: str | None


class PeriodOption(BaseModel):
    label: str
    kind: str


class DatedValue(BaseModel):
    date: date
    value: float


class PeriodWindow(BaseModel):
    kind: str
    offset: int
    start: date
    end: date
    label: str
    sub: str


class ChartAxis(BaseModel):
    """The progress chart's scale (metabolism_screen.chart_axis): the value range and
    the labels, five from the top and five dates across."""
    lo: float
    hi: float
    y_labels: list[str]
    x_labels: list[str]


class MetabolismSeries(BaseModel):
    window: PeriodWindow
    can_back: bool
    can_forward: bool
    points: list[DatedValue]
    runs: list[list[DatedValue]]
    first: DatedValue | None
    last: DatedValue | None
    change: float | None
    #: good, bad, neutral, flat, or None (fault F11).
    tone: str | None
    #: None without a reading in the period.
    axis: ChartAxis | None = None


class LatestWeighIn(BaseModel):
    date: date
    weight_kg: float
    fat_mass_kg: float | None
    fat_free_mass_kg: float | None
    body_fat_pct: float | None


class SecaFigure(BaseModel):
    key: str
    label: str
    unit: str
    dp: int
    #: None: the machine left it blank (not measured).
    value: float | None
    #: Against the scan before; None for the first scan.
    change: float | None


class SecaSide(BaseModel):
    label: str
    left_kg: float
    right_kg: float
    right_vs_left_pct: float | None


class SecaOut(BaseModel):
    """The latest SECA scan (WP-37), its own lane: never set against the scale
    or the InBody."""
    date: date
    device: str
    count: int
    days_old: int
    height_cm: int | None
    figures: list[SecaFigure]
    sides: list[SecaSide]
    torso_kg: float | None


class WeightHeadline(BaseModel):
    """The newest weight from either device, for the Insights tile (WP-37)."""
    date: date
    weight_kg: float
    #: scale or seca.
    source: str


class SecaImportIn(BaseModel):
    """The SECA's export as text (its table view, a CSV in German)."""
    csv: str


class Cellular(BaseModel):
    device: str
    days_old: int
    date: date
    phase_angle_deg: float | None
    ecw_tbw: float | None


class MetabolismOut(BaseModel):
    today: date
    load_error: str | None
    latest: LatestWeighIn | None
    split: dict[str, float] | None
    metrics: list[MetabolismMetric]
    ranges: list[PeriodOption]
    metric: str
    kind: str
    offset: int
    series: MetabolismSeries
    cellular: Cellular | None
    #: The body-analysis cards in groups: {group, blurb, cards: [{name, value, dp, unit, source}]}.
    analysis: list[dict[str, Any]]
    seca: SecaOut | None = None
    headline: WeightHeadline | None = None


# ── Flexibility ──────────────────────────────────────────────────────────────

class FlexReading(BaseModel):
    test_key: str
    #: The test's name as the screen writes it (the key is the store's).
    label: str = ""
    side: str
    value: float
    unit: str
    load_kg: float | None
    setup_value: float | None
    voided: bool


class FlexTest(BaseModel):
    key: str
    label: str
    unit: str
    slot: int
    slot_label: str
    bilateral: bool
    setup: str
    lock: str
    measurement: str
    what_youre_testing: str
    adapted_from: str
    safety: str
    input_hint: str
    setup_input: str
    takes_load: bool
    prior_setup: float | None
    prior_setup_from_earlier: bool


class FlexCapture(BaseModel):
    cluster: str
    taken_on: date
    cold: bool
    order: list[FlexTest]
    done: list[str]
    readings: list[FlexReading]
    #: The battery's early answer: a pattern means stop here.
    early_pattern: str | None
    early_pattern_label: str
    #: Why the slot that stopped answered as it did (empty with no early answer).
    early_reason: str = ""
    skip_notes: list[str]
    progress: dict[str, int]


class FlexReport(BaseModel):
    cluster_label: str = ""
    assessed_on: date | None
    pattern: str | None
    pattern_label: str
    #: The slot the battery stopped at.
    stopped_at: str = ""
    trusted: bool
    cold: bool
    baseline_sessions: int
    baseline_required: int
    reason: str
    ladder: list[dict[str, Any]]
    slots: list[dict[str, Any]]
    slots_total: int
    slots_not_run: int
    readings: list[FlexReading]
    #: What the battery is waiting on when there is no pattern.
    missing: list[dict[str, Any]]
    stack: dict[str, Any] | None
    stack_refused: str
    retest: dict[str, Any] | None
    retest_text: str


class FlexGoal(BaseModel):
    """A flexibility goal the screen offers (flexibility.GOAL_CLUSTERS)."""
    key: str
    label: str


class FlexibilityOut(BaseModel):
    #: empty, populated, or unreadable (with load_error), for the goal shown.
    state: str
    load_error: str | None = None
    count: int
    report: FlexReport | None
    capture: FlexCapture | None
    legs_loaded_yesterday: bool
    guide: dict[str, Any]
    #: The goal this answer shows (a key of `goals`).
    goal: str
    #: The goals to choose between, in the screen's order; the first is the default.
    goals: list[FlexGoal]
    #: The goal the evening mobility session trains (a key of `goals`).
    training_goal: str


class TrainingGoalIn(BaseModel):
    #: The goal the evening mobility session trains from now on (a key of goals).
    cluster: str


class CaptureStartIn(BaseModel):
    cold: bool
    #: The goal to test (a key of FlexibilityOut.goals); the first goal when absent.
    cluster: str | None = None


class CaptureStepIn(BaseModel):
    test_key: str
    #: {side: value}: "left" and "right" for a two-sided test, "" otherwise.
    entered: dict[str, float | None]
    load: float | None = None
    setup_value: float | None = None
    void: bool = False


class MissingEntry(BaseModel):
    test_key: str
    side: str = ""
    setup: bool = False
    value: float | None


class MissingIn(BaseModel):
    entries: list[MissingEntry]
    #: The goal whose latest assessment the readings complete; the first when absent.
    cluster: str | None = None


class ClearedOut(BaseModel):
    cleared: bool


# ── Engine Data ──────────────────────────────────────────────────────────────

class EngineDataOut(BaseModel):
    today: date
    load_error: str | None
    directive: dict[str, Any] | None = None
    stage: dict[str, Any] | None = None
    traffic_light: dict[str, Any] | None = None
    acwr: dict[str, Any] | None = None
    volume: list[dict[str, Any]] = []
    #: The volume chart's rounded top (the AU chart's is acwr.chart.hi).
    volume_hi: float | None = None


# ── The Processing Queue, Macro Trends and Sleep Architecture ────────────────

class QueueEntry(BaseModel):
    level: str
    source: str
    parts: str
    summary: str
    movement: str | None = None


class QueueDay(BaseModel):
    date: date
    in_month: bool
    is_today: bool
    #: flag or monitor on a day with warnings.
    level: str | None
    entries: list[QueueEntry]


class YearMonth(BaseModel):
    year: int
    month: int


class QueueOut(BaseModel):
    pending_notes: int
    pending_readiness: int
    year: int
    month: int
    previous: YearMonth
    next: YearMonth
    weeks: list[list[QueueDay]]


class ProcessOut(BaseModel):
    total: int
    errors: list[str]


class WarningDay(BaseModel):
    date: date
    in_month: bool
    is_today: bool
    #: rest, reduced or held on a day the app lowered or held the load; none else.
    level: str | None = None
    #: The reading the engine named for a rest or a reduced day.
    cause: str = ""


class WarningsOut(BaseModel):
    """Insights › Warnings since 2026-10-21: the days the app told him to
    lower the load (services/load_warnings.py)."""
    year: int
    month: int
    previous: YearMonth
    next: YearMonth
    weeks: list[list[WarningDay]]
    #: Days of the month at each level (rest, reduced, held).
    counts: dict[str, int]


class TrendsOut(BaseModel):
    regions: list[dict[str, Any]]
    timeline: list[dict[str, Any]]
    #: The timeline's 0-10 scale and its dates (insights.score_timeline_axis).
    timeline_axis: dict[str, Any] | None = None
    levels: dict[str, list[dict[str, Any]]]
    gate: dict[str, Any]
    #: Once the data gate opens: the direction, slopes, correlations and interpretation.
    analysis: dict[str, Any] | None


class SleepArchitectureOut(BaseModel):
    load_error: str | None
    counts: dict[str, int] | None = None
    median_phantom_wake: float | None = None
    nights: list[str] = []
    night: dict[str, Any] | None = None
    shadow: dict[str, Any] | None = None


# ── The Sync tab's data and actions ──────────────────────────────────────────

class DataTableOut(BaseModel):
    table: str
    earliest: date | None
    latest: date | None
    rows: list[dict[str, Any]]


class SessionChecksOut(BaseModel):
    warnings: list[str]


class DataCheckTable(BaseModel):
    table: str
    backup_rows: int
    store_rows: int
    #: The backup's rows whose key the store no longer holds.
    missing: int
    #: Up to five of their keys (ids and dates, never a reading).
    examples: list[str]


class DataCheckOut(BaseModel):
    """The daily data check (services/data_check.py): the rows of the newest
    backup that the store no longer holds. Reads only."""
    checked_at: datetime
    backup_name: str | None
    backup_day: date | None
    #: The newest backup is older than two days, so the check misses what came after it.
    backup_stale: bool
    missing_rows: int
    tables: list[DataCheckTable]


class ManualSyncOut(BaseModel):
    kind: str
    result: dict[str, Any]


# ── The Oura login and Settings ──────────────────────────────────────────────

class OuraLoginIn(BaseModel):
    #: Registered on the Oura application; Oura refuses any other.
    redirect_uri: str


class OuraLoginOut(BaseModel):
    authorize_url: str


class OuraCallbackIn(BaseModel):
    code: str
    state: str


class OuraLoginStatus(BaseModel):
    kind: str | None
    state: str | None
    needs_authorisation: bool | None
    expires_at: str | None
    seconds_remaining: float | None
    oauth_configured: bool | None


class SettingsOut(BaseModel):
    plan_start_date: str | None
    #: A plan (any block) is stored: the start date is asked for only on a first run.
    plan_running: bool = True
    writer: str | None
    garmin_configured: bool
    oura_configured: bool
    seeded: bool | None = None
    active_phase: str | None = None
    #: The manual syncs Settings > Data offers (engine_actions.MANUAL_SYNCS).
    manual_syncs: list[str] = []


class PlanStartIn(BaseModel):
    start_date: date
