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
