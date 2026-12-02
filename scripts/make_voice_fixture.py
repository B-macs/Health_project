# -*- coding: utf-8 -*-
"""The voice check's plan and results for the phone app's mock engine (2026-11-30, 2026-12-01).

    python scripts/make_voice_fixture.py           # write both files
    python scripts/make_voice_fixture.py --check   # 1 when a file is not this output

The phone shows the engine's words for each recording and holds none of its
own. So the mock's voice check is the ENGINE's answer for a day with nothing
recorded (services/voice_session.check_state over an empty store), shaped by
the engine's response model. A phone test that walks this file walks what the
engine sends. tests/test_voice_fixture.py fails when a file is stale.

The mock's voice results (the card on Today and the Voice page, 2026-12-01)
are the engine's own answer (services/voice_results.results) over MADE-UP
checks: eight check days in two languages, with numbers invented here. No
value of the owner's own voice is written into this repo (it is public).

The mock's voice training (2026-12-02) is the engine's own answer
(services/voice_training.view) at each stage of the plan, over made-up check
days and a made-up record: the cards and the library once, then one answer per
stage without them (the mock puts them back). Each answer carries the French
grade ladder (services/voice_ladder.view): locked during the plan, then, after a
made-up finished plan, the ladder at each of its steps; and the ladder's two
recordings before anything is recorded (services/voice_ladder.recording_state).
"""
from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for extra in (ROOT, ROOT / "api"):
    if str(extra) not in sys.path:
        sys.path.insert(0, str(extra))

OUT = ROOT / "app" / "dev" / "voice_fixture.json"
RESULTS_OUT = ROOT / "app" / "dev" / "voice_results_fixture.json"
TRAINING_OUT = ROOT / "app" / "dev" / "voice_training_fixture.json"
DAY = date(2026, 10, 20)


class _EmptyStore:
    def get_voice_takes(self) -> list:
        return []

    def get_voice_check_answers(self) -> list:
        return []


# ── made-up checks for the results ──────────────────────────────────────────
# English: five days that set the range, then one day above it. French: two days with
# the pronunciation and melody takes. Every number is invented.
_ENGLISH = (("2026-10-05", 8.0), ("2026-10-07", 8.6), ("2026-10-09", 7.4), ("2026-10-12", 8.2),
            ("2026-10-14", 7.9), ("2026-10-19", 10.5))
_FRENCH = (("2026-10-06", 6.5), ("2026-10-13", 7.0))
_ANSWERS = {"en-2026-10-19": "easy", "en-2026-10-14": "slightly_tight", "fr-2026-10-13": "easy"}


def _row(day: str, session: str, kind: str, minute: int, measures: dict | None = None,
         spoken: dict | None = None, hoarse: dict | None = None) -> dict:
    from services.voice import check_content as content

    record = {"measures": dict(measures or {}), "quality": {"warnings": [], "reasons": []}}
    if spoken is not None:
        record["pronunciation"] = spoken
    if hoarse is not None:
        record["hoarseness"] = hoarse
    return {"take_id": f"{session}-{kind}", "session_id": session, "captured_on": day, "kind": kind,
            "language": content.take_for(kind)["language"], "status": "usable",
            "analysis_version": "voice_check_v3", "record": record,
            "stored_at": f"{day}T08:{minute:02d}:00+00:00"}


def _check(day: str, language: str, gain: float, n: int) -> list[dict]:
    from services.voice import check_content as content

    session = f"{language}-{day}"
    everyday = {"level_dbfs": -42.0 + 0.3 * n, "snr_db": 34.0 + 0.5 * n, "pitch_median_hz": 118.0 + n,
                "pitch_sd_st": 2.1, "cpps_db": 7.5 + 0.1 * n, "upper_tone_share_db": -21.0}
    carried = {**everyday, "level_dbfs": everyday["level_dbfs"] + gain, "snr_db": everyday["snr_db"] + gain,
               "pitch_median_hz": everyday["pitch_median_hz"] * 1.15, "pitch_sd_st": 2.6,
               "cpps_db": everyday["cpps_db"] + 1.0, "upper_tone_share_db": -21.0 + gain * 0.6}
    vowel = {"level_dbfs": -38.0, "pitch_median_hz": 116.0 + n, "cpps_db": 11.0 + 0.2 * n, "hnr_db": 19.0,
             "upper_tone_share_db": -23.0, "lowest_tone_dominance_db": 4.5,
             "jitter_local_pct": 0.45 - 0.02 * n, "jitter_ppq5_pct": 0.27, "shimmer_local_pct": 3.4 - 0.1 * n,
             "shimmer_local_db": 0.30, "shimmer_apq11_pct": 2.8}
    hoarse = {"vowel_take_id": f"{session}-vowel", "vowel_status": "usable", "avqi": 2.6 - 0.05 * n,
              "chunks": 5, "slope_db": -23.0, "tilt_db": -10.0}
    rows = [
        _row(day, session, "room", 0, {"noise_dbfs": -78.0}),
        _row(day, session, "vowel", 1, vowel),
        _row(day, session, content.reading_kind(language, carried=False), 2, everyday, hoarse=hoarse),
        _row(day, session, content.reading_kind(language, carried=True), 3, carried),
    ]
    if language == "fr":
        rows += [
            _row(day, session, "glide_fr", 4, spoken={"f2_retention": 0.55 + 0.05 * n}),
            _row(day, session, "words_fr", 5, spoken={"median_drift_bark": 0.6 - 0.05 * n}),
            _row(day, session, "hum_fr", 6, spoken={"pitch_hz": 112.0}),
            _row(day, session, "question_fr", 7, spoken={"end_rise_st": 3.5 + 0.2 * n, "start_above_anchor_st": 2.5}),
            _row(day, session, "answer_fr", 8, spoken={"end_rise_st": -2.5, "start_above_anchor_st": 1.5}),
        ]
    return rows


class _MadeUpStore:
    def get_voice_takes(self) -> list:
        rows = []
        for n, (day, gain) in enumerate(_ENGLISH):
            rows += _check(day, "en", gain, n)
        for n, (day, gain) in enumerate(_FRENCH):
            rows += _check(day, "fr", gain, n)
        return sorted(rows, key=lambda r: (r["captured_on"], r["stored_at"], r["take_id"]))

    def get_voice_check_answers(self) -> list:
        return [{"session_id": s, "throat": a} for s, a in _ANSWERS.items()]


def render() -> str:
    from healthapi.schemas_voice import VoiceCheckOut
    from services import voice_session

    answer = VoiceCheckOut.model_validate(voice_session.check_state(_EmptyStore(), DAY))
    return json.dumps(answer.model_dump(mode="json"), indent=2, ensure_ascii=False) + "\n"


def render_results() -> str:
    from healthapi.schemas_voice import VoiceResultsOut
    from services import voice_results

    answer = VoiceResultsOut.model_validate(voice_results.results(_MadeUpStore(), DAY))
    return json.dumps(answer.model_dump(mode="json"), indent=2, ensure_ascii=False) + "\n"


def _check_rows(day: date, language: str) -> list[dict]:
    """A complete made-up check on `day`: which takes it holds, as the engine stores them."""
    from services.voice import check_content as content

    session = f"check-{language}-{day.isoformat()}"
    return [{"take_id": f"{session}-{kind}", "session_id": session, "captured_on": day.isoformat(), "kind": kind,
             "language": content.take_for(kind)["language"], "status": "usable", "record": {},
             "stored_at": f"{day.isoformat()}T08:{minute:02d}:00+00:00"}
            for minute, kind in enumerate(content.kinds_for(language))]


def _ladder_check(day: date) -> list[dict]:
    """A complete made-up French check whose pronunciation and melody hold the ladder's lines."""
    from services.voice import check_content as content

    session = f"ladder-fr-{day.isoformat()}"
    spoken = {"glide_fr": {"f2_retention": 0.82}, "words_fr": {"median_drift_bark": 0.25},
              "hum_fr": {"pitch_hz": 112.0}, "question_fr": {"end_rise_st": 3.0, "start_above_anchor_st": 1.0},
              "answer_fr": {"end_rise_st": -1.5, "start_above_anchor_st": 0.5}}
    return [{"take_id": f"{session}-{kind}", "session_id": session, "captured_on": day.isoformat(), "kind": kind,
             "language": content.take_for(kind)["language"], "status": "usable",
             "record": {"pronunciation": spoken[kind]} if kind in spoken else {},
             "stored_at": f"{day.isoformat()}T08:{minute:02d}:00+00:00"}
            for minute, kind in enumerate(content.kinds_for("fr"))]


class _LadderRepo:
    """Nothing recorded on the ladder: its recordings as the engine first asks for them."""

    def get_config_value(self, key):
        return None


def _ladder_stages(DAY: date) -> tuple[dict[str, dict], dict[str, dict]]:
    """The voice training once its plan is done, with the ladder at each of its steps on DAY,
    over a made-up finished plan and a made-up ladder record; and the ladder's two recordings."""
    from datetime import timedelta

    from services import voice_ladder as vl
    from services import voice_training as vt
    from services.voice import ladder_content as lc
    from services.voice import training_content as tc

    start = DAY - timedelta(days=40)
    rows = [r for n in range(10) for r in _check_rows(start - timedelta(days=12 - n), "en" if n % 2 == 0 else "fr")]
    plan = {**vt.empty_record(),
            "vhi10": [{"id": "vhi-before", "date": (start - timedelta(days=1)).isoformat(), "when": "before",
                       "answers": [1] * 10, "total": 10, "stored_at": f"{start.isoformat()}T07:00:00+00:00"}],
            "readiness": [{"id": "ready", "date": start.isoformat(), "answer": "not_worse",
                           "stored_at": f"{start.isoformat()}T07:30:00+00:00"}]}
    for number in range(1, tc.PLAN_DAYS + 1):
        day = start + timedelta(days=number - 1)
        rows += _check_rows(day, "en" if number % 2 else "fr")
        plan["cards"] += [{"id": f"card-{number}-{n}", "date": day.isoformat(), "plan_day": number, "card": card,
                           "outcome": "done", "stored_at": f"{day.isoformat()}T09:{n:02d}:00+00:00"}
                          for n, card in enumerate(tc.day_cards(number))]
    opened = start + timedelta(days=tc.PLAN_DAYS)
    plan["vhi10"].append({"id": "vhi-after", "date": opened.isoformat(), "when": "after", "answers": [0] * 10,
                          "total": 6, "stored_at": f"{opened.isoformat()}T08:00:00+00:00"})

    def on(n: int) -> date:
        return opened + timedelta(days=n)

    def take(kind: str, day: date, measures: dict, minute: int, test_id: str) -> dict:
        return {"take_id": f"{kind}-{day.isoformat()}", "test_id": test_id, "test": lc.test_of(kind), "kind": kind,
                "date": day.isoformat(), "status": "usable", "warnings": [], "measures": measures,
                "stored_at": f"{day.isoformat()}T08:{minute:02d}:00+00:00"}

    def contrast(drift_fr: float = 0.2) -> list[dict]:
        return [take("contrast_glide_en", opened, {"f2_retention": 0.40}, 1, "contrast"),
                take("contrast_glide_fr", opened, {"f2_retention": 0.82}, 2, "contrast"),
                take("contrast_words_en", opened, {"median_drift_bark": 1.0}, 3, "contrast"),
                take("contrast_words_fr", opened, {"median_drift_bark": drift_fr}, 4, "contrast")]

    def own(day: date, grade: int) -> dict:
        return {"id": f"own-{grade}-{day.isoformat()}", "date": day.isoformat(), "grade": grade, "technique": "yes",
                "ease": "easy", "stored_at": f"{day.isoformat()}T18:00:00+00:00"}

    def through(last: int) -> tuple[list[dict], list[dict], list[dict], list[dict], list[dict]]:
        """Grades 1 to `last` passed, three days each, from the day after the contrast."""
        attempts, checks, answers, takes, ladder_answers = [], [], [], [], []
        day = 1
        for grade in range(1, last + 1):
            for _ in range(lc.PASS_DAYS):
                test = lc.GRADE_BY_NUMBER[grade].test
                if test == lc.TEST_SELF:
                    attempts.append(own(on(day), grade))
                elif test == lc.TEST_CHECK:
                    french = _ladder_check(on(day))
                    checks += french
                    answers.append({"session_id": french[0]["session_id"], "throat": "easy"})
                else:
                    test_id = f"carryover-{on(day).isoformat()}"
                    takes += [take("carryover_fr", on(day), {"cpps_db": 11.8, "pitch_median_hz": 114.0}, 10, test_id),
                              take("carryover_en", on(day), {"cpps_db": 12.0, "pitch_median_hz": 112.0}, 11, test_id)]
                    ladder_answers.append({"test_id": test_id, "date": on(day).isoformat(), "throat": "easy",
                                           "stored_at": f"{on(day).isoformat()}T08:20:00+00:00"})
                day += 1
        return attempts, checks, answers, takes, ladder_answers

    def record(takes=(), attempts=(), answers=()) -> dict:
        return {**vl.empty_record(), "takes": list(takes), "attempts": list(attempts), "answers": list(answers)}

    yesterday = DAY - timedelta(days=1)
    one = through(1)
    two_by_check = through(2)
    seven, eight = through(7), through(8)
    french_today = _ladder_check(DAY)
    steps = {
        "ladder_contrast": (record(), [], []),
        "ladder_grade1": (record(contrast()), [], []),
        "ladder_grade1_tested": (record(contrast(), [own(DAY, 1)]), [], []),
        "ladder_grade2_french": (record(contrast(), one[0]), _check_rows(yesterday, "en"), []),
        "ladder_grade2_english": (record(contrast(), one[0]), _check_rows(yesterday, "fr"), []),
        "ladder_grade2_tested": (record(contrast(), one[0]), french_today,
                                 [{"session_id": french_today[0]["session_id"], "throat": "easy"}]),
        "ladder_grade3_own": (record(contrast(drift_fr=0.7), two_by_check[0]), two_by_check[1], two_by_check[2]),
        "ladder_grade8": (record(contrast(), seven[0]), seven[1], seven[2]),
        "ladder_complete": (record(contrast() + eight[3], eight[0], eight[4]), eight[1], eight[2]),
    }
    stages = {}
    for name, (ladder, checks, answers) in steps.items():
        all_rows = rows + checks
        training = vt.view(plan, all_rows, DAY)
        stages[name] = {**training, "ladder": vl.view(ladder, all_rows, answers, training, DAY)}
    recordings = {test: vl.recording_state(_LadderRepo(), DAY, test) for test in lc.TESTS}
    return stages, recordings


def render_training() -> str:
    """The voice training at each stage on DAY, over made-up check days and records."""
    from datetime import timedelta

    from healthapi.schemas_voice import VoiceLadderRecordingOut, VoiceTrainingOut
    from services import voice_ladder as vl
    from services import voice_training as vt
    from services.voice import training_content as tc

    first = DAY - timedelta(days=14)
    days = [(first + timedelta(days=n), "en" if n % 2 == 0 else "fr") for n in range(10)]
    ranges = [r for day, language in days for r in _check_rows(day, language)]
    some = [r for day, language in days[:5] for r in _check_rows(day, language)]

    def entry(kind: str, n: int, day: date, **fields) -> dict:
        return {"id": f"{kind}-{n:04d}", "date": day.isoformat(),
                "stored_at": f"{day.isoformat()}T09:{n % 60:02d}:00+00:00", **fields}

    before = entry("vhi", 0, DAY - timedelta(days=3), when="before", answers=[1] * 10, total=10)
    ready = {**vt.empty_record(), "vhi10": [before]}
    worse = {**ready, "readiness": [entry("ready", 1, DAY, answer="worse")]}
    start = DAY - timedelta(days=2)
    started = {**ready, "readiness": [entry("ready", 2, start, answer="not_worse")]}
    on_day1 = {**ready, "readiness": [entry("ready", 3, DAY, answer="not_worse")]}
    # Days 1 and 2 done on the two days before DAY; day 3 is today.
    two_days = ranges + _check_rows(start, "en") + _check_rows(start + timedelta(days=1), "fr")
    cards = [entry("card", n, start + timedelta(days=d), plan_day=d + 1, card=c, outcome="done")
             for d in range(2) for n, c in enumerate(tc.day_cards(d + 1), start=10 * d)]
    day3 = {**started, "cards": cards}
    today_check = two_days + _check_rows(DAY, "en")
    day3_done = {**started, "cards": cards + [entry("card", 40 + n, DAY, plan_day=3, card=c, outcome="done")
                                             for n, c in enumerate(tc.day_cards(3))]}
    plan_stages = {
        "range": (vt.empty_record(), some),
        "vhi10_before": (vt.empty_record(), ranges),
        "readiness": (ready, ranges),
        "readiness_worse": (worse, ranges),
        "day1": (on_day1, ranges),
        "day_check": (day3, two_days),
        "day": (day3, today_check),
        "done_today": (day3_done, today_check),
    }
    stages = {}
    for name, (record, rows) in plan_stages.items():
        training = vt.view(record, rows, DAY)
        stages[name] = {**training, "ladder": vl.view(vl.empty_record(), rows, [], training, DAY)}
    ladder_stages, recordings = _ladder_stages(DAY)
    stages.update(ladder_stages)
    out = {"cards": None, "library": None, "stages": {}, "recordings": {}}
    for name, answer in stages.items():
        answer = VoiceTrainingOut.model_validate(answer).model_dump(mode="json")
        out["cards"] = answer.pop("cards")
        library = answer.pop("library")
        if library:
            out["library"] = library
        out["stages"][name] = answer
    for test, answer in recordings.items():
        out["recordings"][test] = VoiceLadderRecordingOut.model_validate(answer).model_dump(mode="json")
    return json.dumps(out, indent=1, ensure_ascii=False) + "\n"


def main(argv: list[str]) -> int:
    outputs = ((OUT, render()), (RESULTS_OUT, render_results()), (TRAINING_OUT, render_training()))
    if "--check" in argv:
        stale = [path for path, text in outputs
                 if (path.read_text(encoding="utf-8") if path.exists() else "") != text]
        for path in stale:
            print(f"{path.relative_to(ROOT).as_posix()} is stale: run python scripts/make_voice_fixture.py")
        return 1 if stale else 0
    for path, text in outputs:
        path.write_text(text, encoding="utf-8", newline="\n")
        print(f"wrote {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
