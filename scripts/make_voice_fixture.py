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
stage without them (the mock puts them back).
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


def render_training() -> str:
    """The voice training at each stage on DAY, over made-up check days and records."""
    from datetime import timedelta

    from healthapi.schemas_voice import VoiceTrainingOut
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
    stages = {
        "range": vt.view(vt.empty_record(), some, DAY),
        "vhi10_before": vt.view(vt.empty_record(), ranges, DAY),
        "readiness": vt.view(ready, ranges, DAY),
        "readiness_worse": vt.view(worse, ranges, DAY),
        "day1": vt.view(on_day1, ranges, DAY),
        "day_check": vt.view(day3, two_days, DAY),
        "day": vt.view(day3, today_check, DAY),
        "done_today": vt.view(day3_done, today_check, DAY),
    }
    out = {"cards": None, "library": None, "stages": {}}
    for name, answer in stages.items():
        answer = VoiceTrainingOut.model_validate(answer).model_dump(mode="json")
        out["cards"] = answer.pop("cards")
        library = answer.pop("library")
        if library:
            out["library"] = library
        out["stages"][name] = answer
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
