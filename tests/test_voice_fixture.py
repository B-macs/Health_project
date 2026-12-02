"""The mock engine's voice check is the engine's own answer (scripts/make_voice_fixture.py).

The phone's browser tests walk app/dev/voice_fixture.json. A fixture written
by hand would let those tests pass on words and lengths the engine no longer
sends, so the file must be this script's output, and the script must be the
engine's own function over an empty store.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

pytest.importorskip("fastapi")

ROOT = Path(__file__).resolve().parents[1]
for extra in (ROOT, ROOT / "api"):
    if str(extra) not in sys.path:
        sys.path.insert(0, str(extra))


def _script():
    spec = importlib.util.spec_from_file_location("make_voice_fixture", ROOT / "scripts" / "make_voice_fixture.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_fixture_is_what_the_engine_answers_today():
    script = _script()
    assert script.OUT.read_text(encoding="utf-8") == script.render(), (
        "app/dev/voice_fixture.json is stale: run python scripts/make_voice_fixture.py")


def test_the_fixture_is_an_empty_day_with_the_engines_own_words():
    from services.voice import check_content as content

    fixture = json.loads(_script().OUT.read_text(encoding="utf-8"))
    # A day with nothing stored reads the first language in turn.
    first = content.CHECK_LANGUAGES[0]
    assert [t["kind"] for t in fixture["takes"]] == list(content.kinds_for(first))
    assert all(t["status"] == "to_record" and t["take_id"] is None for t in fixture["takes"])
    assert fixture["session_id"] is None and fixture["done"] is False
    assert fixture["distance"] == content.DISTANCE
    assert fixture["takes"][2]["text"] == fixture["takes"][3]["text"] == content.READINGS[first]["text"]
    assert fixture["baseline"] == {"days": 0, "needed": 5, "language": content.READINGS[first]["name"]}
    assert fixture["about_minutes"] == content.ABOUT_MINUTES[first]


def test_the_results_fixture_is_what_the_engine_answers_over_made_up_checks():
    """The card on Today and the Voice page in the phone's browser tests walk the
    engine's own results (2026-12-01), over checks invented in the script."""
    script = _script()
    assert script.RESULTS_OUT.read_text(encoding="utf-8") == script.render_results(), (
        "app/dev/voice_results_fixture.json is stale: run python scripts/make_voice_fixture.py")
    fixture = json.loads(script.RESULTS_OUT.read_text(encoding="utf-8"))
    assert fixture["card"] is not None and [lang["code"] for lang in fixture["languages"]] == ["en", "fr"]
    # One language with its range set and a later day judged, one without: both states are walked.
    english, french = fixture["languages"]
    assert english["baseline"]["days"] >= 5 and english["series"][0]["band"] is not None
    assert any(f["against_range"] for f in fixture["card"]["figures"])
    assert french["baseline"]["days"] < 5 and french["series"][0]["band"] is None
    assert {s["group"] for s in french["series"]} >= {"pronunciation", "melody"}


def test_the_training_fixture_is_what_the_engine_answers_at_each_stage():
    """The voice training in the phone's browser tests walks the engine's own answers
    (2026-12-02), at each stage of the plan, over check days and records invented in the
    script."""
    script = _script()
    assert script.TRAINING_OUT.read_text(encoding="utf-8") == script.render_training(), (
        "app/dev/voice_training_fixture.json is stale: run python scripts/make_voice_fixture.py")
    fixture = json.loads(script.TRAINING_OUT.read_text(encoding="utf-8"))
    assert len(fixture["cards"]) == 43 and fixture["library"]
    stages = {name: answer["stage"] for name, answer in fixture["stages"].items()}
    # The plan's own stages, then the plan done, under the French grade ladder's steps.
    assert set(stages.values()) == {"range", "vhi10_before", "readiness", "day", "done_today", "complete"}
    day = fixture["stages"]["day"]["day"]
    assert [i["state"] for i in day["items"]][:2] == ["done", "next"], "the check done, the first card next"
    assert fixture["stages"]["day_check"]["day"]["items"][0]["state"] == "next"


def test_the_training_fixture_walks_the_french_ladder_step_by_step():
    """The French grade ladder (2026-12-02) in the phone's browser tests: the engine's own answers
    over a made-up finished plan and made-up ladder records; locked during the plan."""
    fixture = json.loads(_script().TRAINING_OUT.read_text(encoding="utf-8"))
    ladders = {name: answer["ladder"] for name, answer in fixture["stages"].items()}
    assert {ladders[name]["stage"] for name, answer in fixture["stages"].items()
            if answer["stage"] != "complete"} == {"locked"}
    steps = {name: (ladder["stage"], (ladder["current"] or {}).get("number"), (ladder["current"] or {}).get("test"))
             for name, ladder in ladders.items() if name.startswith("ladder_")}
    assert steps == {
        "ladder_contrast": ("contrast", None, None),
        "ladder_grade1": ("grade", 1, "self"),
        "ladder_grade1_tested": ("grade", 1, "self"),
        "ladder_grade2_french": ("grade", 2, "check"),
        "ladder_grade2_english": ("grade", 2, "check"),
        "ladder_grade2_tested": ("grade", 2, "check"),
        "ladder_grade3_own": ("grade", 3, "self"),
        "ladder_grade8": ("grade", 8, "own_test"),
        "ladder_complete": ("complete", None, None),
    }
    assert ladders["ladder_grade1_tested"]["today"]["passed"] and ladders["ladder_grade2_tested"]["today"]["passed"]
    assert ladders["ladder_grade2_french"]["current"]["check_language_today"] == "French"
    assert ladders["ladder_grade2_english"]["current"]["check_language_today"] == "English"
    assert [g["heard"] for g in ladders["ladder_grade3_own"]["contrast"]["grades"]] == [True, False]
    assert [len(r["takes"]) for r in fixture["recordings"].values()] == [4, 2]
