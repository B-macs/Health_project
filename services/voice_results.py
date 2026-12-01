"""The voice checks as results: the voice card on Home and the Voice page (2026-12-01).

The owner, of the voice app's metrics: "So I see the training in training, but
where is all the other metrics from the orginal Git repo ?" Only the recording
had moved into Health: every take was stored with its measures, and no screen
showed them. Asked whether Home should get a voice card that leads with how the
voice carries, opening a page with every measure per language, and whether the
numbers should show plainly until his own range is set: "Yes, build it".

Three layers, as for the check itself:

  services/voice/tracking_stats.py   the owner's own range and a real change
  this module                        WHICH numbers of which takes, per day and
                                     language, and what they are against the range
  app/src/screens/VoiceResults.tsx   HOW the card and the page draw them

WHAT A FIGURE IS. One number of one check: a measure of one take (the held
vowel's clarity), or a difference between the check's two readings (how much
louder the carried reading is than the everyday one). FIGURES lists them in
the order the page shows them; the card shows the first three, the voice
carrying.

THE VOICE APP'S HOARSENESS MEASURES (the owner, asked which metrics work came
first: "Add the app's measures"): the held vowel's jitter and shimmer, and the
hoarseness index with its spectral slope and tilt, which the everyday reading
stores with the check's held vowel joined to it (voice_session). They are read
only against the owner's own range, as every figure here. The voice app's
0-100 score and its breathiness estimate are not among them: over the first
sessions both moved more than a real change (the design note).

WHICH TAKES COUNT.
  - Only takes of the newest analysis version, the version of the newest stored
    take: two analysis versions are never compared (tracking_stats). A new
    version starts every series again until the kept sound is measured again.
  - The newest take of a kind in a check is the check's take, as in
    voice_session; it counts only when it is usable. A take with a note
    (limited) is stored and kept out of the series (the design note, section 3).
  - One value per day: when a day holds two checks, the newer check that has
    the figure gives it.
  - A check reads one language, and a figure is compared only with the same
    figure in the same language. The first content's German checks belong to
    no language of the check now and are left out.

THE OWNER'S OWN RANGE. The first tracking_stats.MIN_BASELINE_CHECKS days of a
figure in a language are its baseline (tracking_stats.noise_band). Until they
exist a figure is shown with no judgement. Then a later day is "higher" or
"lower" when it lies further from the baseline's centre than
tracking_stats.minimal_detectable_change allows for one check, and "usual"
otherwise; a baseline day is not judged. The days after the baseline, as one
period, are compared with it by tracking_stats.judge_change. Higher and lower
are differences, never better or worse.

NOTHING HERE READS A CLOCK OR RUNS THE ANALYSIS. The day is the caller's (the
phone's). The figures are read from the stored rows; Praat is not imported.
"""
from __future__ import annotations

import math
from collections import namedtuple
from dataclasses import dataclass
from datetime import date
from typing import Callable

from services import metabolism_screen
from services import voice_session as vs
from services.voice import check_content as content

#: The figure's numbers as the engine stores them, by the task a take is measured as.
Takes = dict[str, dict]


def _number(value) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _measure(task: str, field: str) -> Callable[[Takes], float | None]:
    def read(takes: Takes) -> float | None:
        row = takes.get(task)
        return _number(row["record"]["measures"].get(field)) if row else None
    return read


def _spoken(task: str, field: str, scale: float = 1.0) -> Callable[[Takes], float | None]:
    def read(takes: Takes) -> float | None:
        row = takes.get(task)
        value = _number((row["record"].get("pronunciation") or {}).get(field)) if row else None
        return None if value is None else value * scale
    return read


def _hoarse(field: str) -> Callable[[Takes], float | None]:
    """The everyday reading's hoarseness block (voice_session): counted only
    when the held vowel it joined was usable too, as the reading must be."""
    def read(takes: Takes) -> float | None:
        row = takes.get(content.TASK_READING)
        block = (row["record"].get("hoarseness") or {}) if row else {}
        return _number(block.get(field)) if block.get("vowel_status") == "usable" else None
    return read


def _carry(field: str, pitch: bool = False) -> Callable[[Takes], float | None]:
    """The carried reading against the everyday reading of the same check, as
    voice_check.session_summary reads it (tests/test_voice_results.py keeps the
    two equal): a difference in dB, or for pitch the rise in semitones."""
    def read(takes: Takes) -> float | None:
        everyday = _measure(content.TASK_READING, field)(takes)
        carried = _measure(content.TASK_READING_CARRIED, field)(takes)
        if everyday is None or carried is None:
            return None
        if pitch:
            return 12.0 * math.log2(carried / everyday) if everyday > 0 and carried > 0 else None
        return carried - everyday
    return read


@dataclass(frozen=True)
class Figure:
    key: str
    group: str
    unit: str
    dp: int
    signed: bool
    min_span: float
    """The chart's least height, in the figure's unit, so that a quiet run of
    near-equal days is not drawn as a large swing."""
    read: Callable[[Takes], float | None]


_R, _C, _V = content.TASK_READING, content.TASK_READING_CARRIED, content.TASK_VOWEL

FIGURES: tuple[Figure, ...] = (
    # How the voice carries: the carried reading against the everyday reading of one check.
    Figure("carry_loudness", "carry", "dB", 1, True, 3.0, _carry("level_dbfs")),
    Figure("carry_upper_tones", "carry", "dB", 1, True, 3.0, _carry("upper_tone_share_db")),
    Figure("carry_pitch", "carry", "semitones", 1, True, 2.0, _carry("pitch_median_hz", pitch=True)),
    Figure("carry_clarity", "carry", "dB", 1, True, 2.0, _carry("cpps_db")),
    # The everyday reading.
    Figure("everyday_loudness", "everyday", "dB", 1, False, 4.0, _measure(_R, "level_dbfs")),
    Figure("everyday_above_room", "everyday", "dB", 1, False, 4.0, _measure(_R, "snr_db")),
    Figure("everyday_pitch", "everyday", "Hz", 0, False, 20.0, _measure(_R, "pitch_median_hz")),
    Figure("everyday_pitch_movement", "everyday", "semitones", 1, False, 1.0, _measure(_R, "pitch_sd_st")),
    Figure("everyday_clarity", "everyday", "dB", 1, False, 2.0, _measure(_R, "cpps_db")),
    Figure("everyday_upper_tones", "everyday", "dB", 1, False, 3.0, _measure(_R, "upper_tone_share_db")),
    # The carried reading.
    Figure("carried_loudness", "carried", "dB", 1, False, 4.0, _measure(_C, "level_dbfs")),
    Figure("carried_above_room", "carried", "dB", 1, False, 4.0, _measure(_C, "snr_db")),
    Figure("carried_pitch", "carried", "Hz", 0, False, 20.0, _measure(_C, "pitch_median_hz")),
    Figure("carried_pitch_movement", "carried", "semitones", 1, False, 1.0, _measure(_C, "pitch_sd_st")),
    Figure("carried_clarity", "carried", "dB", 1, False, 2.0, _measure(_C, "cpps_db")),
    Figure("carried_upper_tones", "carried", "dB", 1, False, 3.0, _measure(_C, "upper_tone_share_db")),
    # The held "aah".
    Figure("vowel_loudness", "vowel", "dB", 1, False, 4.0, _measure(_V, "level_dbfs")),
    Figure("vowel_pitch", "vowel", "Hz", 0, False, 20.0, _measure(_V, "pitch_median_hz")),
    Figure("vowel_clarity", "vowel", "dB", 1, False, 2.0, _measure(_V, "cpps_db")),
    Figure("vowel_hnr", "vowel", "dB", 1, False, 3.0, _measure(_V, "hnr_db")),
    Figure("vowel_upper_tones", "vowel", "dB", 1, False, 3.0, _measure(_V, "upper_tone_share_db")),
    Figure("vowel_lowest_tone", "vowel", "dB", 1, False, 3.0, _measure(_V, "lowest_tone_dominance_db")),
    # The voice app's hoarseness measures: the index and its spectral slope and tilt on the
    # held "aah" joined to the everyday reading, jitter and shimmer on the "aah" alone.
    Figure("avqi", "hoarseness", "", 2, False, 1.0, _hoarse("avqi")),
    Figure("jitter_local", "hoarseness", "%", 2, False, 0.5, _measure(_V, "jitter_local_pct")),
    Figure("jitter_ppq5", "hoarseness", "%", 2, False, 0.5, _measure(_V, "jitter_ppq5_pct")),
    Figure("shimmer_local", "hoarseness", "%", 1, False, 2.0, _measure(_V, "shimmer_local_pct")),
    Figure("shimmer_db", "hoarseness", "dB", 2, False, 0.2, _measure(_V, "shimmer_local_db")),
    Figure("shimmer_apq11", "hoarseness", "%", 1, False, 2.0, _measure(_V, "shimmer_apq11_pct")),
    Figure("spectral_slope", "hoarseness", "dB", 1, False, 3.0, _hoarse("slope_db")),
    Figure("spectral_tilt", "hoarseness", "dB", 1, False, 2.0, _hoarse("tilt_db")),
    # French days: pronunciation (services/voice/pronunciation.py).
    Figure("glide_kept", "pronunciation", "%", 0, False, 20.0,
           _spoken(content.TASK_GLIDE, "f2_retention", scale=100.0)),
    Figure("words_movement", "pronunciation", "Bark", 2, False, 0.5, _spoken(content.TASK_WORDS, "median_drift_bark")),
    # French days: melody.
    Figure("hum_pitch", "melody", "Hz", 0, False, 20.0, _spoken(content.TASK_HUM, "pitch_hz")),
    Figure("question_end", "melody", "semitones", 1, True, 2.0, _spoken(content.TASK_QUESTION, "end_rise_st")),
    Figure("question_start", "melody", "semitones", 1, True, 2.0,
           _spoken(content.TASK_QUESTION, "start_above_anchor_st")),
    Figure("answer_end", "melody", "semitones", 1, True, 2.0, _spoken(content.TASK_ANSWER, "end_rise_st")),
    Figure("answer_start", "melody", "semitones", 1, True, 2.0, _spoken(content.TASK_ANSWER, "start_above_anchor_st")),
)
CARD_FIGURES = ("carry_loudness", "carry_upper_tones", "carry_pitch")
"""The card's three: how much louder the carried voice is, how much more upper
tone it has, and how much higher its pitch goes. Level and a flatter spectrum,
not pitch, carry speech in noise (Lu & Cooke 2009, the design note): the pitch
is shown because a voice pushed up in pitch is working harder."""


SENT_DECIMALS = 6
"""The numbers are sent rounded to this many places. The judgements are made on
the unrounded values; the rounding only keeps the answer the same on two
machines, whose log functions can differ in the last of sixteen digits."""


def _sent(value: float) -> float:
    return round(value, SENT_DECIMALS)


def display(value: float, figure: Figure) -> str:
    """A value as the screen shows it: its unit, a sign on a difference, a true minus."""
    number = f"{value:+.{figure.dp}f}" if figure.signed else f"{value:.{figure.dp}f}"
    number = number.replace("-", "−")
    if figure.unit == "%":
        return f"{number}%"
    # The hoarseness index has no unit.
    return f"{number} {figure.unit}" if figure.unit else number


@dataclass
class _Check:
    day: str
    session_id: str
    language: str
    stored_at: str
    takes: Takes


def _checks(rows: list[dict], day: date) -> list[_Check]:
    """The checks up to `day` that read a language of the check now, oldest
    first, each with its usable takes of the newest analysis version by task."""
    if not rows:
        return []
    version = max(rows, key=lambda r: (r["stored_at"], r["take_id"]))["analysis_version"]
    by_check: dict[tuple[str, str], list[dict]] = {}
    for row in rows:
        if row["captured_on"] <= day.isoformat():
            by_check.setdefault((row["captured_on"], row["session_id"]), []).append(row)
    checks = []
    for (captured_on, session_id), takes in by_check.items():
        newest: dict[str, dict] = {}
        for row in sorted(takes, key=lambda r: (r["stored_at"], r["take_id"])):
            newest[row["kind"]] = row
        languages = [r["language"] for r in sorted(takes, key=lambda r: r["stored_at"])
                     if r["language"] in content.CHECK_LANGUAGES]
        if not languages:
            continue
        usable: Takes = {}
        for kind, row in newest.items():
            take = content.take_for(kind)
            if take and row["status"] == "usable" and row["analysis_version"] == version:
                usable[take["measure_as"]] = row
        checks.append(_Check(captured_on, session_id, languages[-1],
                             max(r["stored_at"] for r in takes), usable))
    return sorted(checks, key=lambda c: (c.day, c.stored_at, c.session_id))


def _points(checks: list[_Check], figure: Figure) -> list[dict]:
    """One value per day, from the newest check of the day that has it."""
    by_day: dict[str, dict] = {}
    for check in checks:
        value = figure.read(check.takes)
        if value is not None:
            by_day[check.day] = {"date": check.day, "value": value, "session_id": check.session_id}
    return [by_day[d] for d in sorted(by_day)]


def _judged(points: list[dict], figure: Figure) -> tuple[dict | None, str | None, list[str | None]]:
    """The owner's own range for one figure, the period since it against it, and
    each day against it: (band, since, against) with `against` per point."""
    from services.voice import tracking_stats as stats

    values = [p["value"] for p in points]
    baseline = values[:stats.MIN_BASELINE_CHECKS]
    if len(baseline) < stats.MIN_BASELINE_CHECKS:
        return None, None, [None] * len(points)
    band = stats.noise_band(baseline)
    half = stats.minimal_detectable_change(band, 1)
    against: list[str | None] = [None] * len(baseline)
    for value in values[len(baseline):]:
        gap = value - band.centre
        against.append("usual" if abs(gap) <= half else ("higher" if gap > 0 else "lower"))
    verdict = stats.judge_change(baseline, values[len(baseline):])
    since = None
    if verdict.real is False:
        since = "no_change_yet"
    elif verdict.real:
        since = "higher" if verdict.difference > 0 else "lower"
    return {"centre": band.centre, "low": band.centre - half, "high": band.centre + half}, since, against


_Window = namedtuple("_Window", "start end")


def _series(checks: list[_Check], figure: Figure, day: date) -> dict | None:
    points = _points(checks, figure)
    if not points:
        return None
    band, since, against = _judged(points, figure)
    window = _Window(date.fromisoformat(points[0]["date"]), day)
    shown = [(date.fromisoformat(p["date"]), p["value"]) for p in points]
    if band:
        shown += [(window.start, band["low"]), (window.start, band["high"])]
    latest = points[-1]
    axis = metabolism_screen.chart_axis(shown, figure.min_span, figure.dp, window)
    if axis:
        axis = {**axis, "lo": _sent(axis["lo"]), "hi": _sent(axis["hi"])}
    return {
        "key": figure.key,
        "group": figure.group,
        "unit": figure.unit,
        "dp": figure.dp,
        "latest": {"key": figure.key, "date": latest["date"], "value": _sent(latest["value"]),
                   "display": display(latest["value"], figure), "against_range": against[-1]},
        "points": [{"date": p["date"], "value": _sent(p["value"])} for p in points],
        "band": {k: _sent(v) for k, v in band.items()} if band else None,
        "since_baseline": since,
        # The chart's first and last day, and its scale: the scale holds the band too, so the
        # range is never cut off, and the phone places the points between the same two days.
        "start": window.start.isoformat(),
        "end": window.end.isoformat(),
        "axis": axis,
        "_sessions": [p["session_id"] for p in points],
        "_against": against,
    }


def results(repo, day: date) -> dict:
    """The voice card for Home and the Voice page, for the checks up to `day`."""
    rows = repo.get_voice_takes()
    answers = {a["session_id"]: a["throat"] for a in repo.get_voice_check_answers()}
    checks = _checks(rows, day)
    shown_rows = [r for r in rows if r["captured_on"] <= day.isoformat()]
    languages = []
    for language in content.CHECK_LANGUAGES:
        mine = [c for c in checks if c.language == language]
        if not mine:
            continue
        series = [s for s in (_series(mine, figure, day) for figure in FIGURES) if s]
        languages.append({
            "code": language,
            "language": content.READINGS[language]["name"],
            "baseline": {"days": vs.complete_days(shown_rows, language), "needed": vs.BASELINE_DAYS,
                         "language": content.READINGS[language]["name"]},
            "series": series,
            "throat": [{"date": c.day, "answer": answers[c.session_id]} for c in mine if c.session_id in answers],
        })
    card = _card(languages, answers)
    for entry in languages:
        for series in entry["series"]:
            series.pop("_sessions")
            series.pop("_against")
    return {"date": day.isoformat(), "card": card, "languages": languages}


def _card(languages: list[dict], answers: dict[str, str]) -> dict | None:
    """The newest day with the voice carrying, in whichever language read it."""
    newest = None
    for entry in languages:
        by_key = {s["key"]: s for s in entry["series"]}
        lead = by_key.get(CARD_FIGURES[0])
        if lead and (newest is None or lead["latest"]["date"] > newest[1]["latest"]["date"]):
            newest = (entry, lead)
    if newest is None:
        return None
    entry, lead = newest
    day = lead["latest"]["date"]
    session_id = lead["_sessions"][-1]
    figures = []
    for key in CARD_FIGURES:
        series = next((s for s in entry["series"] if s["key"] == key), None)
        if series and series["points"][-1]["date"] == day:
            figures.append(dict(series["latest"]))
    return {"date": day, "language": entry["language"], "figures": figures,
            "baseline": dict(entry["baseline"]), "throat": answers.get(session_id)}
