"""The French grade ladder through the engine API (2026-12-02).

Through the real Repository over a fake Supabase (tests/_record_store.py), and the real analysis:
the contrast's and grade 8's takes are made-up sounds (tests/formant_synth.py, tests/voice_synth.py)
judged as the check judges a take. Every value is made up.

What it pins:

- GET /api/voice/training carries the ladder: locked until the plan is complete, then the
  contrast first;
- the contrast through GET /api/voice/ladder/recording and POST /api/voice/ladder/takes: an
  English "oo" with the tongue back against a French "u", gliding English vowels against held
  French ones; the app tells them apart, so grades 2 and 3 stay measured; the takes are kept in
  the ladder's record, their sounds under ladder/, and no check take is written;
- his own answers through POST /api/voice/ladder/attempts, grade 2 judged on a French check with
  its throat answer, and grade 8's test of its own with its answer;
- an entry sent twice is stored once; a wrong request is refused with its reason; the record is
  one config row, and no training session is written.
"""

from __future__ import annotations

import base64
import json
from datetime import date, timedelta

import numpy as np
import pytest

pytest.importorskip("fastapi")
pytest.importorskip("parselmouth")

from fastapi.testclient import TestClient  # noqa: E402

from healthapi.deps import get_repository  # noqa: E402
from healthapi.main import create_app  # noqa: E402
from services import record_cache, supabase_store  # noqa: E402
from services import voice_ladder as vl  # noqa: E402
from services import voice_training as vt  # noqa: E402
from services.voice import check_content as check  # noqa: E402
from services.voice import ladder_content as lc  # noqa: E402
from services.voice import training_content as tc  # noqa: E402
from tests import formant_synth as formants  # noqa: E402
from tests import voice_synth as synth  # noqa: E402
from tests._record_store import FakeStore, new_local_copy, record_repo  # noqa: E402

KEY = "test-engine-key"
START = date(2026, 12, 14)
OPEN = START + timedelta(days=10)
GOOD_CAPTURE = {"device": "iPhone Microphone", "voice_processing_off": True, "bluetooth": False,
                "track_settings": {"echoCancellation": False, "sampleRate": 48000, "channelCount": 1},
                "context_sample_rate_hz": 48000, "app_version": "test"}


def _b64(samples: np.ndarray, rate: int) -> str:
    return base64.b64encode(synth.wav_bytes(samples, rate=rate)).decode("ascii")


def _glide(end) -> str:
    pad = formants.silence(0.5)
    return _b64(formants.join(pad, formants.synth_vowel(formants.glide(formants.I, end, 1.6, 2.0), 3.6), pad),
                formants.SR)


def _word_list(*vowels) -> str:
    gap = formants.silence(0.4)
    pieces = [gap]
    for vowel in vowels:
        start, end = vowel if isinstance(vowel, list) else (vowel, vowel)
        pieces += [formants.synth_vowel(formants.glide(start, end, 0.10, 0.28), 0.32), gap]
    return _b64(formants.join(*pieces), formants.SR)


@pytest.fixture(scope="module")
def sounds() -> dict[str, str]:
    reading, _ = synth.reading(stretches=(1.6,) * 8)
    return {
        "contrast_glide_en": _glide(formants.U),
        "contrast_glide_fr": _glide(formants.Y),
        "contrast_words_en": _word_list(*([formants.O, formants.OU_OFFGLIDE], [formants.E, formants.EI_OFFGLIDE]) * 4),
        "contrast_words_fr": _word_list(*(formants.O, formants.E) * 4),
        "carryover_fr": _b64(reading, 48000),
        "carryover_en": _b64(reading, 48000),
    }


@pytest.fixture(autouse=True)
def _empty_outbox():
    supabase_store.OUTBOX.drain()
    yield
    supabase_store.OUTBOX.drain()


class Env:
    def __init__(self, path: str, monkeypatch):
        self.store = FakeStore()
        self.repo = record_repo(path, self.store)
        self.kept: dict[str, bytes] = {}
        monkeypatch.setattr(self.repo, "keep_voice_audio", lambda name, data: self.kept.__setitem__(name, data))
        monkeypatch.setenv("HEALTH_ENGINE_KEY", KEY)
        monkeypatch.delenv("HEALTH_PROBES", raising=False)
        self.n = 0

    def call(self, method: str, path: str, body=None, local: date | None = OPEN):
        app = create_app(startup=False)
        app.dependency_overrides[get_repository] = lambda: self.repo
        headers = {"X-Engine-Key": KEY}
        if local is not None:
            headers["X-Local-Date"] = local.isoformat()
        with TestClient(app) as c:
            return c.get(path, headers=headers) if method == "get" else c.post(path, json=body, headers=headers)

    def ladder(self, local: date = OPEN) -> dict:
        r = self.call("get", "/api/voice/training", local=local)
        assert r.status_code == 200, r.text
        return r.json()["ladder"]

    def check(self, day: date, language: str, **spoken) -> str:
        """A complete check on `day`, made up, with the pronunciation blocks a French check holds."""
        session = f"check{language}{day.isoformat().replace('-', '')}"
        blocks = {"glide_fr": {"f2_retention": spoken.get("retention", 0.82)},
                  "words_fr": {"median_drift_bark": 0.2}, "hum_fr": {"pitch_hz": 110.0},
                  "question_fr": {"end_rise_st": 3.0, "start_above_anchor_st": 1.0},
                  "answer_fr": {"end_rise_st": -1.0, "start_above_anchor_st": 0.5}}
        for minute, kind in enumerate(check.kinds_for(language)):
            record = {"measures": {}}
            if kind in blocks:
                record["pronunciation"] = blocks[kind]
            self.repo.save_voice_take({
                "take_id": f"{session}-{kind}", "session_id": session, "captured_on": day.isoformat(),
                "captured_at": f"{day.isoformat()}T08:{minute:02d}:00+01:00", "kind": kind,
                "language": (check.take_for(kind) or {}).get("language"), "status": "usable",
                "analysis_version": "voice_check_v3", "record": record, "audio_object": None,
                "stored_at": f"{day.isoformat()}T07:{minute:02d}:00+00:00"})
        return session

    def plan_complete(self) -> None:
        """His range, then the ten days of the plan and the VHI-10 after day 10, made up."""
        for n in range(10):
            self.check(START - timedelta(days=12 - n), "en" if n % 2 == 0 else "fr")
        record = vt.empty_record()
        record["vhi10"].append({"id": "vhi-before", "date": "2026-12-13", "when": "before", "answers": [1] * 10,
                                "total": 10, "stored_at": "2026-12-13T08:00:00+00:00"})
        record["readiness"].append({"id": "ready", "date": START.isoformat(), "answer": "not_worse",
                                    "stored_at": f"{START.isoformat()}T07:00:00+00:00"})
        for number in range(1, tc.PLAN_DAYS + 1):
            day = START + timedelta(days=number - 1)
            self.check(day, "en" if number % 2 else "fr")
            for n, card in enumerate(tc.day_cards(number)):
                record["cards"].append({"id": f"card-{number}-{n}", "date": day.isoformat(), "plan_day": number,
                                        "card": card, "outcome": "done", "stored_at": f"{day.isoformat()}T09:{n:02d}:00+00:00"})
        record["vhi10"].append({"id": "vhi-after", "date": OPEN.isoformat(), "when": "after", "answers": [0] * 10,
                                "total": 0, "stored_at": f"{OPEN.isoformat()}T08:00:00+00:00"})
        self.repo.set_config(vt.BLOCK_KEY, json.dumps(record), OPEN)

    def take(self, kind: str, audio: str, *, test: str = "LADDERCONTRAST01", local: date = OPEN,
             take_id: str | None = None):
        return self.call("post", "/api/voice/ladder/takes", local=local, body={
            "session_id": test, "take_id": take_id or f"LADDER-{kind}-{local.isoformat()}", "kind": kind,
            "captured_at": f"{local.isoformat()}T18:30:00+01:00", "capture": GOOD_CAPTURE,
            "audio_wav_base64": audio})

    def attempt(self, grade: int, local: date, technique: str = "yes", ease: str = "easy"):
        self.n += 1
        return self.call("post", "/api/voice/ladder/attempts", local=local,
                         body={"id": f"ATTEMPT{self.n:06d}", "grade": grade, "technique": technique, "ease": ease})

    def contrast(self, sounds: dict[str, str]) -> None:
        for take in lc.CONTRAST_TAKES:
            r = self.take(take["kind"], sounds[take["kind"]])
            assert r.status_code == 200 and r.json()["stored"], r.text


@pytest.fixture
def env(tmp_path, monkeypatch):
    path = new_local_copy(tmp_path)
    yield Env(path, monkeypatch)
    record_cache.forget(path)


def test_the_ladder_is_carried_by_the_training_and_waits_for_the_plan(env):
    ladder = env.ladder()
    assert ladder["stage"] == "locked" and [g["title"] for g in ladder["grades"]][0] == "Home base"
    assert env.call("post", "/api/voice/ladder/attempts", body={"id": "ATTEMPT000001", "grade": 1, "technique": "yes",
                                                                 "ease": "easy"}).status_code == 422


def test_the_contrast_tells_an_english_oo_from_a_french_u_and_keeps_its_takes_apart_from_the_check(env, sounds):
    env.plan_complete()
    assert env.ladder()["stage"] == "contrast"
    plan = env.call("get", "/api/voice/ladder/recording?test=contrast").json()
    assert [t["kind"] for t in plan["takes"]] == [t["kind"] for t in lc.CONTRAST_TAKES]
    assert plan["session_id"] is None and plan["throat"] is None and not plan["done"]
    check_rows = len(env.store.select_all("voice_takes"))

    env.contrast(sounds)
    ladder = env.ladder()
    assert ladder["stage"] == "grade" and ladder["current"]["number"] == 1
    assert ladder["contrast"]["grades"] == [{"number": 2, "heard": True}, {"number": 3, "heard": True}]
    record = json.loads(next(r["value"] for r in env.store.select_all("config") if r["key"] == vl.LADDER_KEY))
    measures = {t["kind"]: t["measures"] for t in record["takes"]}
    assert measures["contrast_glide_en"]["f2_retention"] < 0.5 < measures["contrast_glide_fr"]["f2_retention"]
    assert measures["contrast_words_en"]["median_drift_bark"] > 0.6 > measures["contrast_words_fr"]["median_drift_bark"]
    assert len(env.store.select_all("voice_takes")) == check_rows, "a ladder take is never a check take"
    assert sorted(env.kept) == sorted(f"ladder/{OPEN.isoformat()}/LADDERCONTRAST01/LADDER-{kind}-{OPEN.isoformat()}-{kind}.flac"
                                      for kind in measures)
    done = env.call("get", "/api/voice/ladder/recording?test=contrast").json()
    assert done["done"] and done["session_id"] is None
    late = env.take("contrast_glide_en", sounds["contrast_glide_en"], local=OPEN + timedelta(days=1), take_id="LATETAKE0001")
    assert late.status_code == 422 and "contrast_done" in late.text


def test_a_take_sent_twice_is_one_take_and_a_rejected_one_stores_nothing(env, sounds):
    env.plan_complete()
    first = env.take("contrast_glide_fr", sounds["contrast_glide_fr"]).json()
    again = env.take("contrast_glide_fr", sounds["contrast_glide_fr"]).json()
    assert first["already_stored"] is False and again["already_stored"] is True
    silent = env.take("contrast_glide_en", _b64(formants.join(formants.silence(4.0)), formants.SR),
                      take_id="SILENTTAKE01").json()
    assert silent["status"] == "rejected" and not silent["stored"] and silent["reasons"]
    record = json.loads(next(r["value"] for r in env.store.select_all("config") if r["key"] == vl.LADDER_KEY))
    assert [t["kind"] for t in record["takes"]] == ["contrast_glide_fr"]


def test_his_own_answers_then_grade_2_on_a_french_check_with_its_throat_answer(env, sounds):
    env.plan_complete()
    env.contrast(sounds)
    for n in range(3):
        r = env.attempt(1, OPEN + timedelta(days=n))
        assert r.status_code == 200 and r.json() == {"id": f"ATTEMPT{n + 1:06d}", "grade": 1, "stored": True,
                                                     "already_stored": False}, r.text
    day = OPEN + timedelta(days=3)
    ladder = env.ladder(day)
    assert ladder["current"]["number"] == 2 and ladder["current"]["test"] == "check"
    assert ladder["current"]["check_language_today"] in ("English", "French")
    refused = env.attempt(2, day)
    assert refused.status_code == 422 and "measured_grade" in refused.text

    session = env.check(day, "fr")
    r = env.call("post", "/api/voice/answers", local=day, body={"session_id": session, "throat": "easy"})
    assert r.status_code == 200, r.text
    ladder = env.ladder(day)
    assert ladder["tested_today"] and ladder["today"]["grade"] == 2 and ladder["today"]["passed"]
    assert ladder["grades"][1]["passing_days"] == 1
    assert ladder["today"]["lines"] == [{"key": "tongue_forward", "passed": True},
                                        {"key": "lips_rounded", "passed": True},
                                        {"key": "throat_easy", "passed": True}]


def test_grade_8_is_its_own_test_with_its_throat_answer(env, sounds):
    env.plan_complete()
    env.contrast(sounds)
    day = OPEN
    for grade in range(1, 8):
        for _ in range(3):
            if lc.GRADE_BY_NUMBER[grade].test == lc.TEST_SELF:
                assert env.attempt(grade, day).status_code == 200
            else:
                session = env.check(day, "fr")
                env.call("post", "/api/voice/answers", local=day, body={"session_id": session, "throat": "easy"})
            day += timedelta(days=1)
    assert env.ladder(day)["current"]["number"] == 8

    plan = env.call("get", "/api/voice/ladder/recording?test=carryover", local=day).json()
    assert [t["text"] for t in plan["takes"]] == [tc.FRENCH_PRACTICE, tc.ENGLISH_PRACTICE]
    for take in lc.CARRYOVER_TAKES:
        r = env.take(take["kind"], sounds[take["kind"]], test="LADDERCARRY0001", local=day)
        assert r.status_code == 200 and r.json()["stored"], r.text
    plan = env.call("get", "/api/voice/ladder/recording?test=carryover", local=day).json()
    assert plan["done"] and plan["throat"] == {"session_id": "LADDERCARRY0001", "answer": None}
    r = env.call("post", "/api/voice/ladder/answers", local=day, body={"session_id": "LADDERCARRY0001", "throat": "easy"})
    assert r.status_code == 200 and r.json() == {"session_id": "LADDERCARRY0001", "throat": "easy", "stored": True}
    ladder = env.ladder(day)
    assert ladder["today"]["grade"] == 8 and ladder["today"]["source"] == "own_test" and ladder["today"]["passed"]
    second = env.take("carryover_fr", sounds["carryover_fr"], test="LADDERCARRY0002", local=day, take_id="SECONDTEST01")
    assert second.status_code == 422 and "tested_today" in second.text
    assert env.store.select_all("training_sessions") == [], "the ladder is never a training session"
    assert [r["key"] for r in env.store.select_all("config")].count(vl.LADDER_KEY) == 1


@pytest.mark.parametrize("path,body,code", [
    ("attempts", {"id": "ATTEMPT000001", "grade": 1, "technique": "yes", "ease": "easy"}, "contrast_first"),
    ("answers", {"session_id": "NOTESTHERE01", "throat": "easy"}, "unknown_test"),
    ("takes", {"session_id": "LADDERTEST001", "take_id": "LADDERTAKE001", "kind": "glide_fr",
               "audio_wav_base64": "AAAA"}, "unknown_take_kind"),
])
def test_a_wrong_request_is_refused_with_its_reason(env, path, body, code):
    env.plan_complete()
    r = env.call("post", f"/api/voice/ladder/{path}", body=body)
    assert r.status_code == 422 and code in r.text, r.text


def test_a_recording_the_ladder_does_not_have_is_refused_before_it_reaches_the_engine(env):
    assert env.call("get", "/api/voice/ladder/recording?test=melody").status_code == 422
