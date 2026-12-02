"""The voice check through the engine API (2026-11-30).

Through the real Repository over a fake Supabase (tests/_record_store.py),
with the kept sound caught in memory instead of Supabase Storage. Made-up
voices only (tests/voice_synth.py); no network.

What it pins:

- GET /api/voice/check asks for the takes in order, with their words (the
  room, the vowel and the reading pair of ONE language), and says where
  today's check stands; English and French take turns from one check day
  to the next, and each language counts its own baseline days;
- a take that passes is stored once, with its sound kept lossless BEFORE its
  row, and a take sent twice is one take;
- a rejected take stores nothing and says why;
- the recorder's own report decides too: Bluetooth is refused, voice
  processing that was not confirmed off and lost samples make a take limited;
- the room take judges the later takes of its check;
- a reading is stored under its language and measured as a reading; the
  German takes of the first content are still taken in; a check finished
  under the first content is not today's check;
- the taps at the ends of a take are kept in its sound and left out of its
  measures;
- a French check also asks for five pronunciation takes; each is stored with
  what was measured, a French sound and an English one alike; a question is
  read against the check's "mm-hmm"; a take the engine cannot read is asked
  for again; a French check with its readings counts as a day and stays
  open for the pronunciation takes;
- a finished check asks how the throat felt; the answer is kept with its
  check, one per check, a later answer replaces the first, an answer about
  no recording is refused, and the answer decides nothing;
- the take's day is the phone's, and a check is never a training session;
- the engine does not import Praat when it starts.
"""

from __future__ import annotations

import base64
import io
import json
import subprocess
import sys
import typing
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("fastapi")

from fastapi.testclient import TestClient  # noqa: E402

from healthapi.deps import get_repository  # noqa: E402
from healthapi.main import create_app  # noqa: E402
from healthapi.schemas_voice import ThroatAnswer  # noqa: E402
from services import record_cache, supabase_store  # noqa: E402
from services import voice_session as vs  # noqa: E402
from services.voice import check_content as content  # noqa: E402
from tests import formant_synth as formants  # noqa: E402
from tests import voice_synth as synth  # noqa: E402
from tests._record_store import FakeStore, new_local_copy, record_repo  # noqa: E402

KEY = "test-engine-key"
TODAY = date(2026, 12, 1)
SESSION = "01JDVOICECHECK0000000000A"
ROOT = Path(__file__).resolve().parents[2]

GOOD_CAPTURE = {"device": "iPhone Microphone", "voice_processing_off": True, "bluetooth": False,
                "track_settings": {"echoCancellation": False, "sampleRate": 48000, "channelCount": 1},
                "context_sample_rate_hz": 48000, "app_version": "test"}


def _b64(samples: np.ndarray, rate: int = 48000) -> str:
    return base64.b64encode(synth.wav_bytes(samples, rate=rate)).decode("ascii")


def _glide(end=formants.Y) -> str:
    """A made-up "i" that becomes another vowel on one breath, as the phone sends it."""
    pad = formants.silence(0.5)
    return _b64(formants.join(pad, formants.synth_vowel(formants.glide(formants.I, end, 1.6, 2.0), 3.6), pad), rate=formants.SR)


def _word_list(*vowels) -> str:
    """Made-up one-syllable words with a pause after each. A vowel given as a
    pair glides from the first to the second, as an English vowel does."""
    gap = formants.silence(0.4)
    pieces = [gap]
    for vowel in vowels:
        start, end = vowel if isinstance(vowel, list) else (vowel, vowel)
        pieces += [formants.synth_vowel(formants.glide(start, end, 0.10, 0.28), 0.32), gap]
    return _b64(formants.join(*pieces), rate=formants.SR)


FRENCH_WORDS = (formants.O, formants.E) * 4


def _hum(hz: float = 110.0) -> str:
    """A made-up easy "mm-hmm" at `hz`, as the phone sends it."""
    pad = formants.silence(1.0)
    return _b64(formants.join(pad, formants.synth_vowel(formants.steady(formants.U), 0.8, f0=hz), pad),
                rate=formants.SR)


def _sentence(contour) -> str:
    """A made-up sentence: one voiced stretch whose pitch follows `contour`."""
    pad = formants.silence(0.5)
    return _b64(formants.join(pad, formants.synth_vowel(formants.steady(formants.E), 1.8, f0=contour), pad),
                rate=formants.SR)


def _question(start_hz: float = 140.0, rise_hz: float = 40.0) -> str:
    return _sentence(lambda frac: start_hz + rise_hz * np.clip((frac - 0.8) / 0.2, 0.0, 1.0))


def _answer(start_hz: float = 115.0, end_hz: float = 95.0) -> str:
    return _sentence(formants.linear_f0(start_hz, end_hz))


@pytest.fixture(scope="module")
def takes() -> dict[str, str]:
    """One good take of each kind, as the phone sends it."""
    reading, _ = synth.reading(stretches=(1.6,) * 8)
    everyday, carried = _b64(reading), _b64(1.8 * reading)
    return {
        "room": _b64(synth.room(3.0, seed=9)),
        "vowel": _b64(synth.vowel(seconds=4.0)),
        "reading_fr": everyday, "reading_carried_fr": carried,
        "reading_en": everyday, "reading_carried_en": carried,
        # The German takes of the first content (2026-11-30), set aside on 2026-12-01.
        "reading": everyday, "reading_carried": carried,
        # The two pronunciation takes of a French check.
        "glide_fr": _glide(), "words_fr": _word_list(*FRENCH_WORDS),
        "hum_fr": _hum(), "question_fr": _question(), "answer_fr": _answer(),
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
        self.keep_calls = 0
        self.monkeypatch = monkeypatch
        monkeypatch.setattr(self.repo, "keep_voice_audio", self._keep)
        # A later take reads an earlier one's kept sound (the hoarseness index, 2026-12-01).
        monkeypatch.setattr(self.repo, "fetch_voice_audio", lambda name: self.kept[name])
        monkeypatch.setenv("HEALTH_ENGINE_KEY", KEY)
        monkeypatch.delenv("HEALTH_PROBES", raising=False)

    def _keep(self, name: str, data: bytes) -> None:
        self.keep_calls += 1
        self.kept[name] = data

    def call(self, method: str, path: str, body=None, local: date | None = TODAY):
        app = create_app(startup=False)
        app.dependency_overrides[get_repository] = lambda: self.repo
        headers = {"X-Engine-Key": KEY}
        if local is not None:
            headers["X-Local-Date"] = local.isoformat()
        with TestClient(app) as c:
            return c.get(path, headers=headers) if method == "get" else c.post(path, json=body, headers=headers)

    def check(self, local: date = TODAY) -> dict:
        r = self.call("get", "/api/voice/check", local=local)
        assert r.status_code == 200, r.text
        return r.json()

    def take(self, kind: str, audio: str, *, take_id: str | None = None, session: str = SESSION,
             capture: dict | None = None, local: date = TODAY, clock: float | None = None):
        conditions = dict(GOOD_CAPTURE if capture is None else capture)
        if clock is not None:
            conditions["clock_seconds"] = clock
        return self.call("post", "/api/voice/takes", local=local, body={
            "session_id": session, "take_id": take_id or f"take-{kind}-{local.isoformat()}",
            "kind": kind, "captured_at": f"{local.isoformat()}T18:30:00+01:00",
            "capture": conditions, "audio_wav_base64": audio})

    def rows(self) -> list[dict]:
        return self.store.select_all("voice_takes")


@pytest.fixture
def env(tmp_path, monkeypatch):
    path = new_local_copy(tmp_path)
    yield Env(path, monkeypatch)
    record_cache.forget(path)


# ── what a check asks for ───────────────────────────────────────────────────

def test_a_check_asks_for_its_takes_in_order_with_their_words(env):
    body = env.check()
    assert [t["kind"] for t in body["takes"]] == ["room", "vowel", "reading_en", "reading_carried_en"]
    assert body["about_minutes"] == content.ABOUT_MINUTES["en"] == 3
    assert all(t["status"] == "to_record" and t["take_id"] is None for t in body["takes"])
    assert body["session_id"] is None and body["done"] is False
    assert body["baseline"] == {"days": 0, "needed": vs.BASELINE_DAYS, "language": "English"}
    assert body["distance"] == content.DISTANCE and body["content_version"] == content.CONTENT_VERSION
    room, vowel, english, english_carried = body["takes"]
    assert room["stops_itself"] and room["text"] is None
    assert english["text"] == english_carried["text"] == content.READINGS["en"]["text"] and english["language"] == "en"
    assert english["title"] == "English, everyday voice" and english_carried["title"] == "English, carried voice"
    assert english["min_seconds"] >= 12 and vowel["max_seconds"] <= 8


def test_the_check_needs_the_phones_day(env):
    assert env.call("get", "/api/voice/check", local=None).status_code == 400


# ── a take that passes ──────────────────────────────────────────────────────

def test_a_good_take_is_stored_with_its_sound_kept_lossless(env, takes):
    import soundfile as sf

    r = env.take("vowel", takes["vowel"])
    assert r.status_code == 200, r.text
    body = r.json()
    assert body == {"take_id": "take-vowel-2026-12-01", "kind": "vowel", "status": "usable",
                    "reasons": [], "warnings": [], "stored": True, "already_stored": False}
    (row,) = env.rows()
    assert row["session_id"] == SESSION and row["captured_on"] == "2026-12-01" and row["status"] == "usable"
    record = json.loads(row["record"])
    assert record["measures"]["pitch_median_hz"] > 100 and record["measures"]["level_dbfs"] < 0
    assert record["capture"]["voice_processing_off"] is True
    assert record["capture"]["container"] == "WAV PCM_16" and record["capture"]["source_sample_rate_hz"] == 48000
    assert record["source"]["distance_rule"] == content.DISTANCE_RULE
    name = "2026-12-01/01JDVOICECHECK0000000000A/take-vowel-2026-12-01-vowel.flac"
    assert row["audio_object"] == name and list(env.kept) == [name]
    sent, _ = sf.read(io.BytesIO(base64.b64decode(takes["vowel"])), dtype="int16")
    kept, rate = sf.read(io.BytesIO(env.kept[name]), dtype="int16")
    assert rate == 48000 and np.array_equal(sent, kept)


def test_a_take_sent_twice_is_one_take(env, takes):
    first = env.take("vowel", takes["vowel"]).json()
    again = env.take("vowel", takes["vowel"]).json()
    assert first["stored"] and not first["already_stored"]
    assert again["stored"] and again["already_stored"] and again["status"] == first["status"]
    assert len(env.rows()) == 1 and env.keep_calls == 1


def test_the_sound_is_kept_before_the_row_and_a_failed_keep_stores_nothing(env, takes):
    """A row without its sound is what the voice app had: measures that no
    later analysis can read again. The phone keeps the take and sends it again."""
    def broken(_name, _data):
        raise RuntimeError("storage did not answer")
    env.monkeypatch.setattr(env.repo, "keep_voice_audio", broken)
    app = create_app(startup=False)
    app.dependency_overrides[get_repository] = lambda: env.repo
    with TestClient(app, raise_server_exceptions=False) as c:
        r = c.post("/api/voice/takes", headers={"X-Engine-Key": KEY, "X-Local-Date": TODAY.isoformat()},
                   json={"session_id": SESSION, "take_id": "take-vowel-1", "kind": "vowel",
                         "capture": GOOD_CAPTURE, "audio_wav_base64": takes["vowel"]})
    assert r.status_code == 500 and r.json() == {"error": "internal"}
    assert env.rows() == []


# ── a take that does not pass ───────────────────────────────────────────────

def test_a_rejected_take_stores_nothing_and_says_why(env):
    r = env.take("vowel", _b64(synth.vowel(seconds=0.8)))
    body = r.json()
    assert r.status_code == 200 and body["status"] == "rejected" and not body["stored"]
    assert any("needs" in reason for reason in body["reasons"])
    assert env.rows() == [] and env.kept == {}


def test_what_is_not_a_recording_is_rejected_in_plain_words(env):
    body = env.take("vowel", base64.b64encode(b"this is not a recording").decode()).json()
    assert body["status"] == "rejected" and body["reasons"] == ["the recording could not be read as a sound file"]
    assert env.rows() == []


def test_a_wrong_request_is_refused(env, takes):
    assert env.take("vowel", "not base64 !!").status_code == 422
    assert env.take("vowel", "").status_code == 422
    assert env.take("humming", takes["vowel"]).status_code == 422
    assert env.take("vowel", takes["vowel"], take_id="short").status_code == 422
    assert env.call("post", "/api/voice/takes", local=None, body={
        "session_id": SESSION, "take_id": "take-vowel-1", "kind": "vowel",
        "audio_wav_base64": takes["vowel"]}).status_code == 400
    assert env.rows() == []


# ── the recorder's own report ───────────────────────────────────────────────

def test_a_bluetooth_microphone_is_refused(env, takes):
    body = env.take("vowel", takes["vowel"], capture={**GOOD_CAPTURE, "bluetooth": True}).json()
    assert body["status"] == "rejected" and "Bluetooth" in body["reasons"][0]
    assert env.rows() == []


@pytest.mark.parametrize("capture", [{}, {"voice_processing_off": False}, {"device": "iPhone Microphone"}])
def test_voice_processing_not_confirmed_off_makes_a_take_limited(env, takes, capture):
    """iOS turns its voice processing on unless asked otherwise, so a take
    that does not SAY it was off cannot have its level compared."""
    body = env.take("vowel", takes["vowel"], capture=capture).json()
    assert body["status"] == "limited" and body["stored"]
    assert any("voice processing" in w for w in body["warnings"])
    assert json.loads(env.rows()[0]["record"])["quality"]["status"] == "limited"


def test_lost_samples_make_a_take_limited(env, takes):
    """The made-up vowel is 4.41 s of sound at the file's 48 kHz. A clock that
    ran 6.5 s for it means the phone dropped two seconds on the way."""
    seconds = synth.vowel(seconds=4.0).size / 48000
    body = env.take("vowel", takes["vowel"], clock=6.5).json()
    assert body["status"] == "limited" and any("lost part" in w for w in body["warnings"])
    ok = env.take("vowel", takes["vowel"], take_id="take-vowel-2", clock=seconds + 0.1).json()
    assert ok["status"] == "usable", ok


# ── the takes of one check ──────────────────────────────────────────────────

def test_the_room_take_judges_the_later_takes_of_its_check(env, takes):
    loud_room = _b64(synth.room(3.0, seed=4, level_dbfs=-28.0))
    assert env.take("room", loud_room).json()["status"] == "usable"
    vowel = env.take("vowel", takes["vowel"]).json()
    assert vowel["status"] == "rejected" and any("room is too loud" in r for r in vowel["reasons"])
    other_check = env.take("vowel", takes["vowel"], take_id="take-vowel-other", session="01JDVOICECHECK0000000000B").json()
    assert other_check["status"] == "usable"


def test_a_take_recorded_again_is_the_checks_take_from_then_on(env, takes):
    """The newest take of a kind is the check's take. A room take recorded
    again replaces the first for the takes after it (with the first, loud room
    the vowel is rejected: the test above), and the page shows the newest.
    The older take stays stored, with its sound."""
    loud_room = _b64(synth.room(3.0, seed=4, level_dbfs=-28.0))
    assert env.take("room", loud_room, take_id="take-room-1").json()["status"] == "usable"
    again = env.take("room", takes["room"], take_id="take-room-2").json()
    assert again["status"] == "usable" and again["stored"] and not again["already_stored"]
    assert env.take("vowel", takes["vowel"]).json()["status"] == "usable"
    body = env.check()
    assert body["takes"][0]["take_id"] == "take-room-2" and body["session_id"] == SESSION
    assert sorted(r["take_id"] for r in env.rows() if r["kind"] == "room") == ["take-room-1", "take-room-2"]
    assert len(env.kept) == 3


def test_a_complete_check_is_done_and_counts_one_day(env, takes):
    for kind in content.kinds_for("en"):
        assert env.take(kind, takes[kind]).json()["status"] == "usable", kind
    body = env.check()
    assert body["done"] and body["session_id"] is None
    assert [t["status"] for t in body["takes"]] == ["usable"] * 4
    assert body["baseline"] == {"days": 1, "needed": vs.BASELINE_DAYS, "language": "English"}
    assert len(env.rows()) == 4 and len(env.kept) == 4
    by_kind = {r["kind"]: r for r in env.rows()}
    english = json.loads(by_kind["reading_en"]["record"])
    assert english["measures"]["noise_source"] == "room_take"
    assert (english["kind"], english["measured_as"], english["language"]) == ("reading_en", "reading", "en")
    assert english["source"]["reading_id"] == content.READINGS["en"]["reading_id"]
    assert english["source"]["content_version"] == content.CONTENT_VERSION
    assert by_kind["reading_en"]["language"] == by_kind["reading_carried_en"]["language"] == "en"
    assert json.loads(by_kind["reading_carried_en"]["record"])["measured_as"] == "reading_carried"
    assert by_kind["reading_en"]["audio_object"].endswith("-reading_en.flac")


# ── the voice app's measures (v3, 2026-12-01) ───────────────────────────────

def test_the_everyday_reading_stores_the_checks_hoarseness_index_with_its_vowel(env, takes):
    _whole_check(env, takes, "en", TODAY, SESSION)
    by_kind = {r["kind"]: (r, json.loads(r["record"])) for r in env.rows()}
    vowel_row, vowel = by_kind["vowel"]
    assert vowel["analysis_version"] == "voice_check_v3"
    assert all(vowel["measures"][k] is not None for k in (
        "jitter_local_pct", "jitter_ppq5_pct", "shimmer_local_pct", "shimmer_local_db", "shimmer_apq11_pct"))
    block = by_kind["reading_en"][1]["hoarseness"]
    assert (block["vowel_take_id"], block["vowel_status"]) == (vowel_row["take_id"], "usable")
    assert all(isinstance(block[k], float) for k in ("avqi", "slope_db", "tilt_db")) and block["chunks"] >= 1
    assert "hoarseness" not in by_kind["reading_carried_en"][1], "the index reads the everyday voice only"
    assert "hoarseness" not in vowel and "hoarseness" not in by_kind["room"][1]


def test_a_vowel_whose_sound_cannot_be_read_leaves_the_index_out_not_the_reading(env, takes):
    def unreadable(_name):
        raise RuntimeError("storage unavailable")

    env.take("room", takes["room"])
    env.take("vowel", takes["vowel"])
    env.monkeypatch.setattr(env.repo, "fetch_voice_audio", unreadable)
    answer = env.take("reading_en", takes["reading_en"]).json()
    assert answer["status"] == "usable" and answer["stored"]
    reading = next(json.loads(r["record"]) for r in env.rows() if r["kind"] == "reading_en")
    assert "hoarseness" not in reading


def test_a_reading_with_no_vowel_in_its_check_has_no_index(env, takes):
    env.take("room", takes["room"])
    env.take("reading_en", takes["reading_en"])
    reading = next(json.loads(r["record"]) for r in env.rows() if r["kind"] == "reading_en")
    assert "hoarseness" not in reading


def test_the_results_show_the_voice_apps_measures(env, takes):
    _whole_check(env, takes, "en", TODAY, SESSION)
    [english] = env.call("get", "/api/voice/results").json()["languages"]
    keys = {s["key"] for s in english["series"] if s["group"] == "hoarseness"}
    assert keys == {"avqi", "jitter_local", "jitter_ppq5", "shimmer_local", "shimmer_db", "shimmer_apq11",
                    "spectral_slope", "spectral_tilt"}


# ── the question at the end of a check (2026-12-01) ─────────────────────────

def _throat(answer: str = "easy", session: str = SESSION) -> dict:
    return {"session_id": session, "throat": answer, "answered_at": f"{TODAY.isoformat()}T18:40:00+01:00"}


def test_the_answers_are_the_voice_apps_own_three():
    """The voice app's French ladder asks the same question with the same three
    answers (EASE_OPTIONS), so an answer means the same thing in both."""
    assert content.THROAT_ANSWERS == typing.get_args(ThroatAnswer) == ("easy", "slightly_tight", "tight")


def test_a_finished_check_asks_how_the_throat_felt(env, takes):
    kinds = content.kinds_for("en")
    for kind in kinds[:-1]:
        env.take(kind, takes[kind])
    assert env.check()["throat"] is None
    env.take(kinds[-1], takes[kinds[-1]])
    body = env.check()
    # The next recording starts a new check, so the finished one is named by the question.
    assert body["done"] and body["session_id"] is None
    assert body["throat"] == {"session_id": SESSION, "answer": None}


def test_the_answer_is_kept_with_its_check_and_a_later_one_replaces_it(env, takes):
    _whole_check(env, takes, "en", TODAY, SESSION)
    r = env.call("post", "/api/voice/answers", _throat("slightly_tight"))
    assert r.status_code == 200, r.text
    assert r.json() == {"session_id": SESSION, "throat": "slightly_tight", "stored": True}
    assert env.check()["throat"] == {"session_id": SESSION, "answer": "slightly_tight"}
    env.call("post", "/api/voice/answers", _throat("slightly_tight"))
    env.call("post", "/api/voice/answers", _throat("easy"))
    [row] = env.store.select_all("voice_check_answers")
    assert (row["session_id"], row["throat"], row["language"]) == (SESSION, "easy", "en")
    assert (row["answered_on"], row["answered_at"]) == (TODAY.isoformat(), f"{TODAY.isoformat()}T18:40:00+01:00")
    assert row["answer_version"] == content.ANSWER_VERSION
    assert env.check()["throat"]["answer"] == "easy"


def test_an_answer_given_the_next_day_is_kept_with_its_check(env, takes):
    """A phone offline until the next day sends the answer then, on that day."""
    _whole_check(env, takes, "en", TODAY, SESSION)
    tomorrow = TODAY + timedelta(days=1)
    assert env.call("post", "/api/voice/answers", _throat("tight"), local=tomorrow).status_code == 200
    [row] = env.store.select_all("voice_check_answers")
    assert row["answered_on"] == tomorrow.isoformat()
    assert env.check()["throat"] == {"session_id": SESSION, "answer": "tight"}
    assert env.check(local=tomorrow)["throat"] is None


def test_an_answer_needs_a_check_and_one_of_the_three_answers(env, takes):
    env.take("room", takes["room"])
    unknown = env.call("post", "/api/voice/answers", _throat(session="01JDVOICECHECKNOTAKES0000"))
    assert unknown.status_code == 422 and unknown.json()["error"] == "invalid_answer: unknown_check"
    assert env.call("post", "/api/voice/answers", _throat("fine")).status_code == 422
    assert env.call("post", "/api/voice/answers", _throat(), local=None).status_code == 400
    assert env.store.select_all("voice_check_answers") == []


def test_the_answer_decides_nothing(env, takes):
    """A check without an answer counts as a day, and the turn moves on."""
    _whole_check(env, takes, "en", TODAY, SESSION)
    assert env.check()["baseline"]["days"] == 1
    assert env.check(local=TODAY + timedelta(days=1))["baseline"]["language"] == "French"


# ── the voice results: the card on Home and the Voice page (2026-12-01) ─────

def test_the_results_answer_the_home_card_and_every_figure_of_the_check(env, takes):
    empty = env.call("get", "/api/voice/results")
    # `vhi10`: the voice training's VHI-10 totals (2026-12-02), none yet.
    assert empty.status_code == 200 and empty.json() == {"date": TODAY.isoformat(), "card": None, "languages": [],
                                                         "vhi10": []}
    _whole_check(env, takes, "en", TODAY, SESSION)
    env.call("post", "/api/voice/answers", _throat("easy"))
    body = env.call("get", "/api/voice/results").json()
    card = body["card"]
    assert (card["date"], card["language"], card["throat"]) == (TODAY.isoformat(), "English", "easy")
    assert [f["key"] for f in card["figures"]] == ["carry_loudness", "carry_upper_tones", "carry_pitch"]
    assert card["baseline"] == {"days": 1, "needed": vs.BASELINE_DAYS, "language": "English"}
    [english] = body["languages"]
    keys = [s["key"] for s in english["series"]]
    assert keys[:4] == ["carry_loudness", "carry_upper_tones", "carry_pitch", "carry_clarity"]
    assert "vowel_clarity" in keys and "glide_kept" not in keys
    stored = {json.loads(r["record"])["kind"]: json.loads(r["record"])["measures"] for r in env.rows()}
    gain = stored["reading_carried_en"]["level_dbfs"] - stored["reading_en"]["level_dbfs"]
    assert card["figures"][0]["value"] == pytest.approx(gain)


def test_the_results_follow_the_day_home_shows(env, takes):
    _whole_check(env, takes, "en", TODAY, SESSION)
    before = env.call("get", f"/api/voice/results?date={(TODAY - timedelta(days=1)).isoformat()}").json()
    assert before["date"] == (TODAY - timedelta(days=1)).isoformat() and before["card"] is None
    later = env.call("get", f"/api/voice/results?date={(TODAY + timedelta(days=3)).isoformat()}").json()
    assert later["date"] == TODAY.isoformat(), "never a day after the phone's own"
    assert env.call("get", "/api/voice/results", local=None).status_code == 400


def test_a_check_in_progress_keeps_its_id_and_shows_what_is_recorded(env, takes):
    env.take("room", takes["room"])
    limited = env.take("vowel", takes["vowel"], capture={}).json()
    body = env.check()
    assert body["session_id"] == SESSION and not body["done"]
    assert [t["status"] for t in body["takes"]] == ["usable", "limited", "to_record", "to_record"]
    assert body["takes"][1]["warnings"] == limited["warnings"] and body["takes"][1]["take_id"] == limited["take_id"]
    assert body["baseline"]["days"] == 0


def test_the_takes_day_is_the_phones_and_the_next_day_starts_empty(env, takes):
    env.take("vowel", takes["vowel"], local=TODAY)
    assert env.rows()[0]["captured_on"] == TODAY.isoformat()
    tomorrow = env.check(local=TODAY + timedelta(days=1))
    assert tomorrow["session_id"] is None and tomorrow["takes"][1]["status"] == "to_record"


def test_a_later_take_is_tracked_in_the_owners_own_pitch_range(env, takes):
    env.take("vowel", takes["vowel"])
    env.take("vowel", takes["vowel"], take_id="take-vowel-day2", session="01JDVOICECHECK0000000000B",
             local=TODAY + timedelta(days=1))
    first, second = (json.loads(r["record"])["measures"] for r in sorted(env.rows(), key=lambda r: r["captured_on"]))
    assert first["pitch_range_source"] == "this_take" and second["pitch_range_source"] == "own_pitch"
    assert second["pitch_median_hz"] == pytest.approx(first["pitch_median_hz"], abs=0.5)


def test_a_voice_check_is_never_a_training_session(env, takes):
    for kind in content.kinds_for("en"):
        env.take(kind, takes[kind])
    assert env.repo.get_logged_session_dates(TODAY - timedelta(days=7), TODAY + timedelta(days=1)) == set()
    assert env.store.select_all("training_sessions") == [] and env.store.select_all("training_exercises") == []


# ── the languages ───────────────────────────────────────────────────────────

def test_the_german_reading_of_the_first_content_is_still_taken_in(env, takes):
    """Set aside, not unknown: a recording of it that reaches the engine late
    is stored with its own words, under its own kind."""
    body = env.take("reading", takes["reading"]).json()
    assert body["status"] == "usable" and body["stored"] and body["kind"] == "reading"
    (row,) = env.rows()
    record = json.loads(row["record"])
    assert row["language"] == "de" and record["source"]["reading_id"] == content.READINGS["de"]["reading_id"]
    assert "reading" not in [t["kind"] for t in env.check()["takes"]]


def test_a_check_finished_under_the_first_content_is_not_todays_check(env, takes):
    """The owner's check of 2026-12-01 held the room, the vowel and the two
    German readings. It is finished, and it is not a check in the form a
    check has now: the next recording starts a new one, with its own room."""
    for kind in ("room", "vowel", "reading", "reading_carried"):
        assert env.take(kind, takes[kind]).json()["stored"], kind
    body = env.check()
    assert body["done"] is False and body["session_id"] is None
    assert [t["kind"] for t in body["takes"]] == list(content.kinds_for("en")), "German takes no turn"
    assert [t["status"] for t in body["takes"]] == ["to_record"] * 4
    assert body["baseline"]["days"] == 0, "a day of another text does not count toward the owner's range"
    tomorrow = env.check(local=TODAY + timedelta(days=1))
    assert [t["kind"] for t in tomorrow["takes"]] == list(content.kinds_for("en"))


def test_a_check_still_open_when_the_content_changed_goes_on_with_its_takes(env, takes):
    env.take("room", takes["room"])
    env.take("vowel", takes["vowel"])
    env.take("reading", takes["reading"])
    body = env.check()
    assert body["session_id"] == SESSION and not body["done"]
    assert [t["status"] for t in body["takes"]] == ["usable", "usable", "to_record", "to_record"]


def test_a_french_and_an_english_reading_are_never_one_series(env, takes):
    """Stored under two kinds, so whatever groups takes by kind keeps the
    languages apart."""
    env.take("reading_fr", takes["reading_fr"])
    env.take("reading_en", takes["reading_en"])
    assert sorted((r["kind"], r["language"]) for r in env.rows()) == [("reading_en", "en"), ("reading_fr", "fr")]


# ── one language per check, in turns ────────────────────────────────────────

def _whole_check(env, takes, language: str, day: date, session: str) -> None:
    for kind in content.kinds_for(language):
        answer = env.take(kind, takes[kind], take_id=f"take-{kind}-{day.isoformat()}-{session[-1]}", session=session, local=day)
        assert answer.json()["status"] == "usable", (kind, answer.text)


def test_english_and_french_take_turns_from_one_check_day_to_the_next(env, takes):
    """The owner, 2026-12-01: "One language per check and switch between each
    1 day english then one day French." Each language counts its own days."""
    day1, day2, day4 = TODAY, TODAY + timedelta(days=1), TODAY + timedelta(days=3)
    first = env.check(local=day1)
    assert [t["language"] for t in first["takes"]] == [None, None, "en", "en"]
    _whole_check(env, takes, "en", day1, "01JDVOICECHECK0000000000A")
    done = env.check(local=day1)
    assert done["done"] and done["baseline"] == {"days": 1, "needed": vs.BASELINE_DAYS, "language": "English"}

    second = env.check(local=day2)
    assert [t["kind"] for t in second["takes"]] == list(content.kinds_for("fr"))
    assert second["takes"][2]["text"] == content.READINGS["fr"]["text"] and second["takes"][2]["title"] == "French, everyday voice"
    assert second["baseline"] == {"days": 0, "needed": vs.BASELINE_DAYS, "language": "French"}
    assert not second["done"] and second["session_id"] is None
    _whole_check(env, takes, "fr", day2, "01JDVOICECHECK0000000000B")
    assert env.check(local=day2)["baseline"] == {"days": 1, "needed": vs.BASELINE_DAYS, "language": "French"}

    # A day without a check changes nothing: after French it is English's turn.
    third = env.check(local=day4)
    assert [t["kind"] for t in third["takes"]] == list(content.kinds_for("en"))
    assert third["baseline"] == {"days": 1, "needed": vs.BASELINE_DAYS, "language": "English"}


def test_a_check_left_unfinished_is_asked_for_again_in_the_same_language(env, takes):
    day1, day2 = TODAY, TODAY + timedelta(days=1)
    for kind in ("room", "vowel", "reading_en"):
        env.take(kind, takes[kind], local=day1)
    tomorrow = env.check(local=day2)
    assert [t["kind"] for t in tomorrow["takes"]] == list(content.kinds_for("en"))
    assert tomorrow["baseline"]["days"] == 0 and tomorrow["session_id"] is None


def test_a_second_check_on_a_day_reads_the_days_language(env, takes):
    _whole_check(env, takes, "en", TODAY, "01JDVOICECHECK0000000000A")
    env.take("room", takes["room"], take_id="take-room-second", session="01JDVOICECHECK0000000000C")
    body = env.check()
    assert body["session_id"] == "01JDVOICECHECK0000000000C" and not body["done"]
    assert [t["kind"] for t in body["takes"]] == list(content.kinds_for("en"))
    assert [t["status"] for t in body["takes"]] == ["usable", "to_record", "to_record", "to_record"]


# ── pronunciation, on French days ───────────────────────────────────────────

FRENCH_DAY = TODAY + timedelta(days=1)


@pytest.fixture
def french_day(env, takes):
    """An English check yesterday, so that today reads French."""
    _whole_check(env, takes, "en", TODAY, "01JDVOICECHECK0000000000A")
    return FRENCH_DAY


def _french(env, kind: str, audio: str, take_id: str):
    return env.take(kind, audio, take_id=take_id, session="01JDVOICECHECK0000000000F", local=FRENCH_DAY)


def _stored(env, take_id: str) -> dict:
    return json.loads(next(r for r in env.rows() if r["take_id"] == take_id)["record"])


def test_a_french_check_also_asks_for_the_pronunciation_takes(env, takes, french_day):
    """The owner, 2026-12-01: "Add pronunciation", then "Yes, add melody"."""
    body = env.check(local=french_day)
    assert [t["kind"] for t in body["takes"]] == [
        "room", "vowel", "reading_fr", "reading_carried_fr", "glide_fr", "words_fr",
        "hum_fr", "question_fr", "answer_fr"]
    assert body["about_minutes"] == 5
    glide, words, hum, question, answer = body["takes"][4:]
    assert hum["title"] == 'An easy "mm-hmm"' and hum["stops_itself"] and hum["max_seconds"] == 3
    assert question["title"] == "French, a question" and question["text"].endswith("matin\u00a0?")
    assert answer["title"] == "French, the answer" and answer["text"] == "Oui, je viens avec vous demain matin."
    assert glide["title"] == 'French, "i" to "u"' and "si → su" in glide["text"] and glide["language"] == "fr"
    assert words["title"] == "French, eight short words" and words["text"].startswith("peau · thé")
    assert not glide["stops_itself"] and glide["max_seconds"] <= 8 and words["max_seconds"] <= 20
    english = env.check(local=TODAY)
    assert [t["kind"] for t in english["takes"]] == list(content.kinds_for("en"))


def test_a_french_u_is_stored_with_what_was_measured(env, takes, french_day):
    body = _french(env, "glide_fr", takes["glide_fr"], "take-glide-1").json()
    assert body["status"] == "usable" and body["stored"] and body["kind"] == "glide_fr"
    record = _stored(env, "take-glide-1")
    spoken = record["pronunciation"]
    assert (spoken["ruleset"], spoken["task"]) == ("pronunciation_v1", "glide")
    assert spoken["f2_retention"] == pytest.approx(0.80, abs=0.04)
    assert spoken["i_f2_hz"] == pytest.approx(2250, rel=0.05)
    assert (record["kind"], record["measured_as"], record["language"]) == ("glide_fr", "glide", "fr")
    assert record["source"]["reading_id"] == "fr_i_to_u_glide_v1"
    assert record["measures"]["level_dbfs"] < 0 and record["measures"]["voiced_seconds"] > 3
    assert any("take-glide-1-glide_fr.flac" in name for name in env.kept)


def test_an_english_oo_is_stored_like_a_french_u(env, takes, french_day):
    """A measurement, not a test: the tongue that pulled back is a result. Its
    number says so, and nothing in the answer calls it a failure."""
    body = _french(env, "glide_fr", _glide(end=formants.U), "take-glide-oo").json()
    assert body["status"] == "usable" and body["stored"] and body["reasons"] == [] and body["warnings"] == []
    assert _stored(env, "take-glide-oo")["pronunciation"]["f2_retention"] == pytest.approx(0.36, abs=0.05)


def test_a_glide_the_engine_cannot_read_is_asked_for_again(env, takes, french_day):
    pad = formants.silence(0.5)
    not_an_i = _b64(formants.join(pad, formants.synth_vowel(formants.steady(formants.O), 3.6), pad), rate=formants.SR)
    body = _french(env, "glide_fr", not_an_i, "take-glide-o").json()
    assert body["status"] == "rejected" and not body["stored"]
    assert body["reasons"] == ['the start did not sound like an "i"; begin on a long "i" as in "si", '
                               'then round your lips into the "u"']
    assert not [r for r in env.rows() if r["take_id"] == "take-glide-o"]
    assert not [name for name in env.kept if "take-glide-o" in name]


def test_the_words_are_stored_with_how_far_each_vowel_moved(env, takes, french_day):
    held = _french(env, "words_fr", takes["words_fr"], "take-words-held").json()
    glided = _french(env, "words_fr", _word_list(*([formants.O, formants.OU_OFFGLIDE], [formants.E, formants.EI_OFFGLIDE]) * 4),
                     "take-words-glided").json()
    assert held["status"] == glided["status"] == "usable"
    french, english = _stored(env, "take-words-held")["pronunciation"], _stored(env, "take-words-glided")["pronunciation"]
    assert french["words_measured"] == english["words_measured"] == french["words_expected"] == 8
    assert french["median_drift_bark"] < 0.2 and english["median_drift_bark"] > 0.8
    assert len(french["words"]) == 8 and _stored(env, "take-words-held")["measured_as"] == "words"


def test_words_that_run_together_are_asked_for_again(env, takes, french_day):
    gap = formants.silence(0.4)
    one_long = _b64(formants.join(gap, formants.synth_vowel(formants.steady(formants.O), 2.5), gap), rate=formants.SR)
    body = _french(env, "words_fr", one_long, "take-words-one").json()
    assert body["status"] == "rejected" and not body["stored"]
    assert body["reasons"] == ["no separate words were found, and the list has 8; say each word once, "
                               "with a short pause after each"]


def test_a_list_with_a_word_missing_is_stored_with_a_note(env, takes, french_day):
    body = _french(env, "words_fr", _word_list(*FRENCH_WORDS[:7]), "take-words-seven").json()
    assert body["status"] == "limited" and body["stored"]
    assert body["warnings"] == ["it holds 7 of the 8 words"]
    assert _stored(env, "take-words-seven")["pronunciation"]["words_measured"] == 7


def test_a_french_check_with_its_readings_counts_and_stays_open_for_the_pronunciation_takes(env, takes, french_day):
    for kind in ("room", "vowel", "reading_fr", "reading_carried_fr"):
        assert _french(env, kind, takes[kind], f"take-{kind}-fr").json()["status"] == "usable", kind
    body = env.check(local=french_day)
    assert body["session_id"] == "01JDVOICECHECK0000000000F" and not body["done"]
    assert [t["status"] for t in body["takes"]] == ["usable"] * 4 + ["to_record"] * 5
    assert body["baseline"] == {"days": 1, "needed": vs.BASELINE_DAYS, "language": "French"}
    # Left like that, the turn has still moved on: the next check day reads English.
    assert [t["kind"] for t in env.check(local=french_day + timedelta(days=1))["takes"]] == list(content.kinds_for("en"))
    for kind in ("glide_fr", "words_fr", "hum_fr", "question_fr", "answer_fr"):
        assert _french(env, kind, takes[kind], f"take-{kind}-fr").json()["status"] == "usable", kind
    done = env.check(local=french_day)
    assert done["done"] and done["session_id"] is None and [t["status"] for t in done["takes"]] == ["usable"] * 9


def test_a_question_is_read_against_the_checks_mm_hmm(env, takes, french_day):
    """Its rise at the end and its start against the "mm-hmm" recorded just
    before it in the same check."""
    hum = _french(env, "hum_fr", _hum(110.0), "take-hum-1").json()
    assert hum["status"] == "usable" and hum["stored"]
    assert _stored(env, "take-hum-1")["pronunciation"]["pitch_hz"] == pytest.approx(110.0, abs=1.0)
    body = _french(env, "question_fr", _question(140.0, 40.0), "take-question-1").json()
    assert body["status"] == "usable" and body["stored"]
    spoken = _stored(env, "take-question-1")["pronunciation"]
    assert spoken["task"] == "question" and spoken["anchor_hz"] == pytest.approx(110.0, abs=1.0)
    assert spoken["start_above_anchor_st"] == pytest.approx(4.18, abs=0.3)
    assert spoken["end_rise_st"] == pytest.approx(3.4, abs=0.4)
    answer = _french(env, "answer_fr", takes["answer_fr"], "take-answer-1").json()
    assert answer["status"] == "usable"
    assert _stored(env, "take-answer-1")["pronunciation"]["end_rise_st"] < -1.0


def test_a_question_without_a_mm_hmm_in_its_check_has_no_start_comparison(env, takes, french_day):
    assert _french(env, "question_fr", takes["question_fr"], "take-question-2").json()["stored"]
    spoken = _stored(env, "take-question-2")["pronunciation"]
    assert spoken["anchor_hz"] is None and spoken["start_above_anchor_st"] is None


def test_a_silent_mm_hmm_is_asked_for_again(env, takes, french_day):
    body = _french(env, "hum_fr", _b64(formants.join(formants.silence(3.0)), rate=formants.SR), "take-hum-0").json()
    assert body["status"] == "rejected" and not body["stored"] and body["reasons"]
    assert not [r for r in env.rows() if r["take_id"] == "take-hum-0"]


def test_no_other_take_carries_a_pronunciation_block(env, takes):
    env.take("vowel", takes["vowel"])
    env.take("reading_en", takes["reading_en"])
    assert all("pronunciation" not in json.loads(r["record"]) for r in env.rows())


# ── the taps at the ends of a take ──────────────────────────────────────────

def _with_tap(samples: np.ndarray, at_seconds: float, peak: float = 0.95) -> np.ndarray:
    n = int(0.005 * synth.SR)
    burst = np.random.default_rng(9).standard_normal(n) * np.exp(-np.arange(n) / (0.0015 * synth.SR))
    out = samples.copy()
    start = int(at_seconds * synth.SR)
    out[start:start + n] += burst / np.max(np.abs(burst)) * peak
    return out


def test_the_tap_on_stop_is_kept_in_the_sound_and_left_out_of_the_measures(env):
    """On the first recordings from the phone the tap on Stop was the loudest
    thing in a reading. The measures leave out the first and the last quarter
    second; the kept sound is the whole take."""
    import soundfile as sf

    reading, _ = synth.reading(stretches=(1.6,) * 8)
    tapped = _with_tap(reading, reading.size / synth.SR - 0.06)
    # A first take sets the usual pitch, so that the two takes compared are tracked in one range.
    env.take("reading_fr", _b64(reading), take_id="take-first-1")
    clean = env.take("reading_fr", _b64(reading), take_id="take-clean-1").json()
    with_tap = env.take("reading_fr", _b64(tapped), take_id="take-tapped-1").json()
    assert clean["status"] == with_tap["status"] == "usable"
    rows = {r["take_id"]: json.loads(r["record"]) for r in env.rows()}
    a, b = rows["take-clean-1"], rows["take-tapped-1"]
    assert a["source"]["ends_left_out_s"] == b["source"]["ends_left_out_s"] == vs.TAP_SECONDS
    for name in ("voiced_seconds", "level_dbfs", "peak_dbfs", "pitch_median_hz", "cpps_db"):
        assert b["measures"][name] == pytest.approx(a["measures"][name], abs=1e-9), name
    # The made-up samples are sent as a 48 kHz file (the phone's rate).
    assert a["measures"]["duration_s"] == pytest.approx(reading.size / 48000 - 2 * vs.TAP_SECONDS, abs=0.01)
    kept, _ = sf.read(io.BytesIO(env.kept[[n for n in env.kept if "take-tapped-1" in n][0]]), dtype="float64")
    assert kept.size == tapped.size and float(np.max(np.abs(kept))) > 0.9, "the kept sound still holds the tap"


def test_a_tap_at_the_start_of_the_room_take_does_not_raise_the_room(env, takes):
    quiet = synth.room(3.0, seed=9)
    assert env.take("room", _b64(_with_tap(quiet, 0.05, peak=0.5)), take_id="take-room-tap").json()["status"] == "usable"
    assert env.take("room", _b64(quiet), take_id="take-room-quiet", session="01JDVOICECHECK0000000000B").json()["status"] == "usable"
    noise = {r["take_id"]: json.loads(r["record"])["measures"]["noise_dbfs"] for r in env.rows()}
    assert noise["take-room-tap"] == pytest.approx(noise["take-room-quiet"], abs=1e-9)


# ── the engine's start ──────────────────────────────────────────────────────

def test_the_engine_starts_without_importing_praat():
    """Praat costs import time at every cold start. The routes import it when
    the first take arrives."""
    code = ("import sys; sys.path[:0] = [r'%s', r'%s']; import healthapi.main; "
            "print('parselmouth' in sys.modules, 'soundfile' in sys.modules)" % (ROOT, ROOT / "api"))
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=120)
    assert out.returncode == 0, out.stderr[-500:]
    assert out.stdout.strip() == "False False"
