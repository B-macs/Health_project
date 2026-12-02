"""The voice training through the engine API (2026-12-02).

Through the real Repository over a fake Supabase (tests/_record_store.py). The checks a
training day counts on are stored as take rows made up here (no recording is analysed: the
training reads which takes a check holds, never their measures).

What it pins:

- GET /api/voice/training needs the phone's day, says where the owner stands and sends every
  card's words;
- the walk from his own range to day 2: the VHI-10, "Is your voice worse today?", the check
  first, the cards in order, the next day opening tomorrow;
- each entry sent twice is stored once; a wrong request is refused with its reason;
- the record is ONE config row (no new table), and no training session is written;
- the Voice page carries the VHI-10 totals.
"""

from __future__ import annotations

import json
from datetime import date, timedelta

import pytest

pytest.importorskip("fastapi")

from fastapi.testclient import TestClient  # noqa: E402

from healthapi.deps import get_repository  # noqa: E402
from healthapi.main import create_app  # noqa: E402
from services import record_cache, supabase_store  # noqa: E402
from services import voice_training as vt  # noqa: E402
from services.voice import check_content as check  # noqa: E402
from services.voice import training_content as tc  # noqa: E402
from tests._record_store import FakeStore, new_local_copy, record_repo  # noqa: E402

KEY = "test-engine-key"
START = date(2026, 12, 14)


@pytest.fixture(autouse=True)
def _empty_outbox():
    supabase_store.OUTBOX.drain()
    yield
    supabase_store.OUTBOX.drain()


class Env:
    def __init__(self, path: str, monkeypatch):
        self.store = FakeStore()
        self.repo = record_repo(path, self.store)
        self.n = 0
        monkeypatch.setenv("HEALTH_ENGINE_KEY", KEY)
        monkeypatch.delenv("HEALTH_PROBES", raising=False)

    def call(self, method: str, path: str, body=None, local: date | None = START):
        app = create_app(startup=False)
        app.dependency_overrides[get_repository] = lambda: self.repo
        headers = {"X-Engine-Key": KEY}
        if local is not None:
            headers["X-Local-Date"] = local.isoformat()
        with TestClient(app) as c:
            return c.get(path, headers=headers) if method == "get" else c.post(path, json=body, headers=headers)

    def state(self, local: date = START) -> dict:
        r = self.call("get", "/api/voice/training", local=local)
        assert r.status_code == 200, r.text
        return r.json()

    def check(self, day: date, language: str) -> None:
        """A complete check on `day`, stored as the engine stores takes (made-up rows)."""
        session = f"check{language}{day.isoformat().replace('-', '')}"
        for minute, kind in enumerate(check.kinds_for(language)):
            self.repo.save_voice_take({
                "take_id": f"{session}-{kind}", "session_id": session, "captured_on": day.isoformat(),
                "captured_at": f"{day.isoformat()}T08:{minute:02d}:00+01:00", "kind": kind,
                "language": (check.take_for(kind) or {}).get("language"), "status": "usable",
                "analysis_version": "voice_check_v3", "record": {"measures": {}}, "audio_object": None,
                "stored_at": f"{day.isoformat()}T07:{minute:02d}:00+00:00"})

    def entry(self) -> str:
        self.n += 1
        return f"ENTRY{self.n:010d}"


@pytest.fixture
def env(tmp_path, monkeypatch):
    path = new_local_copy(tmp_path)
    yield Env(path, monkeypatch)
    record_cache.forget(path)


def _ranges(env: Env) -> None:
    first = START - timedelta(days=12)
    for n in range(10):
        env.check(first + timedelta(days=n), "en" if n % 2 == 0 else "fr")


def test_the_training_needs_the_phones_day(env):
    assert env.call("get", "/api/voice/training", local=None).status_code == 400


def test_before_the_range_is_set_day_1_waits_and_every_card_is_sent(env):
    env.check(START - timedelta(days=1), "en")
    body = env.state()
    assert body["stage"] == "range" and body["day"] is None and body["library"] == []
    assert [(r["code"], r["days"], r["needed"]) for r in body["ranges"]] == [("en", 1, 5), ("fr", 0, 5)]
    assert len(body["cards"]) == 43 and body["plan_days"] == 10
    card = next(c for c in body["cards"] if c["card_id"] == "french_r_carryover")
    assert card["text"] == tc.FRENCH_SENTENCES["r"] and card["text_language"] == "fr" and len(card["steps"]) == 4
    assert len(body["vhi10_questions"]) == 10 and body["vhi10_choices"][0] == "Never"
    assert body["content_version"] == tc.CONTENT_VERSION


def test_the_walk_from_his_range_to_day_2(env):
    _ranges(env)
    assert env.state()["stage"] == "vhi10_before"

    # The VHI-10 before day 1.
    r = env.call("post", "/api/voice/training/vhi10", local=START - timedelta(days=1),
                 body={"id": "VHIBEFORE001", "when": "before", "answers": [1, 0, 2, 0, 0, 1, 1, 0, 0, 0]})
    assert r.status_code == 200, r.text
    assert r.json() == {"id": "VHIBEFORE001", "when": "before", "total": 5, "stored": True, "already_stored": False}

    # "Is your voice worse today?" Yes: asked again tomorrow.
    assert env.state(START - timedelta(days=1))["stage"] == "readiness"
    r = env.call("post", "/api/voice/training/readiness", local=START - timedelta(days=1),
                 body={"id": "READYWORSE01", "answer": "worse"})
    assert r.json()["stored"]
    assert env.state(START - timedelta(days=1))["readiness_today"] == "worse"
    assert env.state(START)["readiness_today"] is None

    # No: day 1 opens today, the check first.
    assert env.call("post", "/api/voice/training/readiness",
                    body={"id": "READYNOTWORSE", "answer": "not_worse", "at": "2026-12-14T08:00:00+01:00"}).status_code == 200
    body = env.state()
    assert body["stage"] == "day" and body["started_on"] == START.isoformat()
    assert [i["state"] for i in body["day"]["items"]] == ["next", "upcoming", "upcoming", "upcoming"]
    assert len(body["library"]) == len(tc.GROUPS)

    assert body["day"]["check_language"] == "English"
    env.check(START, "en")
    assert env.state()["day"]["items"][1]["state"] == "next"
    for card in tc.day_cards(1):
        r = env.call("post", "/api/voice/training/cards",
                     body={"id": env.entry(), "plan_day": 1, "card_id": card, "outcome": "done"})
        assert r.status_code == 200 and r.json()["stored"], r.text
    body = env.state()
    assert body["stage"] == "done_today" and body["days_done"] == 1

    tomorrow = env.state(START + timedelta(days=1))
    assert tomorrow["stage"] == "day" and tomorrow["day"]["number"] == 2
    assert [i["card_id"] for i in tomorrow["day"]["items"][1:]] == list(tc.day_cards(2))


def test_an_entry_sent_twice_is_stored_once_in_one_config_row(env):
    _ranges(env)
    env.call("post", "/api/voice/training/vhi10", local=START, body={"id": "VHIBEFORE001", "when": "before",
                                                                     "answers": [0] * 10})
    env.call("post", "/api/voice/training/readiness", body={"id": "READYNOTWORSE", "answer": "not_worse"})
    body = {"id": "CARDENTRY0001", "plan_day": 1, "card_id": "supported_voice_reset", "outcome": "skipped"}
    first, again = (env.call("post", "/api/voice/training/cards", body=body) for _ in range(2))
    assert first.json()["already_stored"] is False and again.json()["already_stored"] is True
    rows = [r for r in env.store.select_all("config") if r["key"] == vt.BLOCK_KEY]
    assert len(rows) == 1
    record = json.loads(rows[0]["value"])
    assert [c["outcome"] for c in record["cards"]] == ["skipped"]
    assert env.state()["day"]["items"][1]["state"] == "skipped"
    assert env.store.select_all("training_sessions") == [], "voice training is never a training session"


@pytest.mark.parametrize("path,body,code", [
    ("cards", {"id": "CARDENTRY0001", "plan_day": 1, "card_id": "supported_voice_reset", "outcome": "done"},
     "plan_not_started"),
    ("cards", {"id": "CARDENTRY0001", "plan_day": 2, "card_id": "supported_voice_reset", "outcome": "done"},
     "not_on_this_day"),
    ("readiness", {"id": "READYNOTWORSE", "answer": "not_worse"}, "range_not_set"),
    ("vhi10", {"id": "VHIAFTER0001", "when": "after", "answers": [0] * 10}, "plan_not_finished"),
])
def test_a_wrong_request_is_refused_with_its_reason(env, path, body, code):
    r = env.call("post", f"/api/voice/training/{path}", body=body)
    assert r.status_code == 422 and code in r.text, r.text


def test_a_vhi10_with_a_missing_answer_is_refused_before_it_reaches_the_engine(env):
    r = env.call("post", "/api/voice/training/vhi10", body={"id": "VHIBEFORE001", "when": "before",
                                                            "answers": [0] * 9})
    assert r.status_code == 422


def test_the_voice_page_carries_the_vhi10_totals(env):
    env.call("post", "/api/voice/training/vhi10", body={"id": "VHIBEFORE001", "when": "before",
                                                        "answers": [2] * 10})
    body = env.call("get", "/api/voice/results").json()
    assert body["vhi10"] == [{"when": "before", "date": START.isoformat(), "total": 20}]
