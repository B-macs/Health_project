"""The voice check as the phone runs it: what it asks for, one take in, where a check stands.

Three layers, as for the training sessions:

  services/voice/check_content.py   WHAT   the takes, their words, the reading text
  this module                       WHICH  what is still to record, what a take's
                                           verdict is, what is stored
  app/src/lib/recorder.ts           HOW    the recording itself

WHY THE PHONE SENDS EVERY TAKE HERE AT ONCE. The quality verdict is a rule,
and the phone holds no rule: it shows what the engine answers. A rejected
take is asked for again while the owner still holds the phone at its
distance; a take that could only be judged later would be judged when nothing
can be done about it.

WHAT IS STORED, AND IN WHICH ORDER.

  1. The take is read and judged. A REJECTED take stores nothing: it is asked
     for again and never enters the history (voice_check.judge_take).
  2. The sound is kept first, as FLAC, in a private Storage bucket. FLAC is
     lossless, so a later analysis reads the same samples.
  3. Then the take's row is written, with the name of its sound.

Sound before row, on purpose. A row without its sound is the state the voice
app was in: measures that no later analysis can read again. If the sound
cannot be kept, the request fails, the phone keeps the take in its outbox and
sends it again, and nothing half-stored is left behind.

A TAKE SENT TWICE IS ONE TAKE (rebuild rule 4). The phone mints the take's id.
A take that is already stored answers as it was stored and is not measured
again.

THE ENDS OF A TAKE ARE NOT MEASURED (TAP_SECONDS). A recording starts and
ends with a tap on the phone, and the tap is in the sound: on the first
recordings from the phone the tap on Stop was the loudest thing in a reading
by far. The kept sound is the whole take; the measures leave out the first
and the last quarter second.

A CHECK READS ONE LANGUAGE, AND THE LANGUAGES TAKE TURNS (day_language; the
owner, 2026-12-01: "One language per check and switch between each 1 day
english then one day French"). A check is the room, the vowel and the reading
pair of one language. The next day with a check reads the next language of
check_content.CHECK_LANGUAGES. The turn moves on only after a COMPLETE check,
so a check left unfinished is asked for again in the same language, and both
languages get the same number of complete checks. A day keeps the language
its check started reading, also for a second check on that day.

A FRENCH CHECK ALSO MEASURES PRONUNCIATION (the owner, 2026-12-01: "Add
pronunciation", then "Yes, add melody"): five more takes after its
readings, read by services/voice/pronunciation.py. A question and an
answer are read against the check's newest "mm-hmm", as every take is read
against the check's newest room. They do not decide whose turn it is and
they are not needed for a baseline day: a check counts once it holds the
room, the vowel and both readings. A check that lacks them is still open
on its own day, and the page asks for them. A take the pronunciation module
cannot read is rejected in its plain words and stored nowhere.

A TAKE'S KIND CARRIES ITS LANGUAGE ("reading_fr"). A take is MEASURED as one
of the analysis's four tasks (the take's `measure_as`), and stored under its
own kind, so takes grouped by kind never mix two languages.

A TAKE RECORDED AGAIN IS A NEW TAKE. A stored take with a note (limited) may
be recorded again in the same check, under a new id. The NEWEST take of a
kind is then the check's take: the page shows it, and the newest room take is
the one the takes after it are judged against. The older take stays stored
with its sound; a later analysis reads the newest of each kind per check.

THE DAY IS THE PHONE'S (rebuild rule 3). `today` and the take's own day come
from the caller; nothing here reads a clock. `now` is the instant the route
read, used only to stamp the row.

THE EVERYDAY READING CARRIES THE CHECK'S HOARSENESS INDEX (the owner, asked
which metrics work came first: "Add the app's measures"). The index is read
on the held vowel joined to voiced speech (voice_check.avqi_balanced), so the
reading reads the check's newest held vowel back from its kept sound and
stores the index, with the formula's spectral slope and tilt, in its own row
(`hoarseness`). The index is secondary: a vowel whose sound cannot be read
leaves it out, never the reading. The held vowel itself records jitter and
shimmer (voice_check v3).

A CHECK ENDS WITH A QUESTION (the owner, 2026-12-01, asked whether each
check should end with "Did your throat stay easy?": "Yes, add it"). Once
today's check holds every take of its plan, the answer names it (`throat`:
its id and the answer given, or none yet), because the next recording
starts a new check and the finished one's id is no longer `session_id`. The
answers are the voice app's own three (check_content.THROAT_ANSWERS). One
answer per check, kept beside its recordings (voice_check_answers); a later
answer about the same check replaces the first. It decides nothing: a check
counts, and the turn moves on, with an answer or without one.

NOTHING HERE COUNTS AS TRAINING. A voice check is not a session: it is in no
training table, so strain, the load ratio, logged days and the failed-week
rule never see it.
"""
from __future__ import annotations

import base64
import binascii
import logging
from dataclasses import dataclass, field
from datetime import date, datetime

from services.voice import check_content as content

#: Days with a complete check before the owner's own noise band is trusted
#: (services/voice/tracking_stats.MIN_BASELINE_CHECKS; written out here so the
#: plan can be answered without importing the analysis).
BASELINE_DAYS = 5

_log = logging.getLogger(__name__)

STATUS_REJECTED = "rejected"
#: What a take is called when its pitch is compared with earlier takes: every
#: reading, in any language, shares one usual speaking pitch (the range it sets
#: is wide, 0.60 to 1.90 times that pitch); the held vowel has its own.
#: The glide is two held vowels and shares the vowel's pitch; the words are speech.
_PITCH_GROUP = {content.TASK_VOWEL: "vowel", content.TASK_READING: "speech",
                content.TASK_READING_CARRIED: "speech", content.TASK_GLIDE: "vowel",
                content.TASK_WORDS: "speech", content.TASK_HUM: "speech",
                content.TASK_QUESTION: "speech", content.TASK_ANSWER: "speech"}
_PRONUNCIATION_TASKS = (content.TASK_GLIDE, content.TASK_WORDS, content.TASK_HUM,
                        content.TASK_QUESTION, content.TASK_ANSWER)
_SENTENCES = (content.TASK_QUESTION, content.TASK_ANSWER)

TAP_SECONDS = 0.25
"""What the measures leave out at each end of a take: the tap that started it
and the tap that stopped it. On the first recordings from the phone the tap on
Stop sat within the last 60 ms; a quarter second leaves room for a slower
finger and takes nothing from a take that matters (the room take is 3 s)."""

MAX_WAV_BYTES = 16 * 1024 * 1024
"""A take larger than this is refused before it is decoded. A minute of
48 kHz 16-bit mono is under 6 MB."""


class TakeRefused(ValueError):
    """The request itself is wrong (an unknown kind, no sound, a day that does
    not match). `code` is the engine's short refusal name."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


class AnswerRefused(TakeRefused):
    """An answer at the end of a check that cannot be stored: not one of the
    answers, or about a check with no stored take."""


def audio_object_name(captured_on: str, session_id: str, take_id: str, kind: str) -> str:
    """Where a take's sound is kept: one folder per day, then per check."""
    return f"{captured_on}/{session_id}/{take_id}-{kind}.flac"


def _takes_on(rows: list[dict], day: date) -> list[dict]:
    return [r for r in rows if r["captured_on"] == day.isoformat()]


def _latest_session(rows: list[dict]) -> str | None:
    """The check a day's newest take belongs to."""
    return max(rows, key=lambda r: (r["stored_at"], r["take_id"]))["session_id"] if rows else None


def _pitch_group(kind: str) -> str | None:
    take = content.take_for(kind)
    return _PITCH_GROUP.get(take["measure_as"]) if take else None


def _check_language(kinds: set[str]) -> str | None:
    """The language a COMPLETE check read: it holds the room, the vowel and
    both readings of one language. None while it is not complete. The first
    content's German check is complete by the same rule."""
    if not {content.KIND_ROOM, content.KIND_VOWEL} <= kinds:
        return None
    for language in content.READING_LANGUAGES:
        if {content.reading_kind(language, carried=False), content.reading_kind(language, carried=True)} <= kinds:
            return language
    return None


def _is_complete(kinds: set[str]) -> bool:
    return _check_language(kinds) is not None


def _checks(rows: list[dict]) -> dict[tuple[str, str], list[dict]]:
    """The stored takes by check: one check is one day's takes under one id."""
    by_check: dict[tuple[str, str], list[dict]] = {}
    for row in rows:
        by_check.setdefault((row["captured_on"], row["session_id"]), []).append(row)
    return by_check


def complete_days(rows: list[dict], language: str) -> int:
    """Days with a complete check in this language. Each language has its own
    count: a French reading is compared with French readings only."""
    return len({day for (day, _), takes in _checks(rows).items()
                if _check_language({take["kind"] for take in takes}) == language})


def check_days(rows: list[dict]) -> set[str]:
    """The days with a check that holds every take its language asks for now (a French check's
    pronunciation and melody takes included): the days a voice training day can count on
    (services/voice_training.py). The check comes first on a training day so the practice
    never warms up the voice it measures, and on French days the plan practises the very
    sounds those takes measure. The first content's German check is not one."""
    days = set()
    for (day, _), takes in _checks(rows).items():
        kinds = {take["kind"] for take in takes}
        language = _check_language(kinds)
        if language in content.CHECK_LANGUAGES and kinds >= set(content.kinds_for(language)):
            days.add(day)
    return days


def full_checks(rows: list[dict], language: str) -> list[tuple[str, str, list[dict]]]:
    """Every check that holds every take `language` asks for now, as (its day, its id, its takes
    oldest first): the checks the French grade ladder judges (services/voice_ladder.py)."""
    needed = set(content.kinds_for(language))
    found = []
    for (day, session_id), takes in _checks(rows).items():
        kinds = {take["kind"] for take in takes}
        if _check_language(kinds) == language and kinds >= needed:
            found.append((day, session_id, sorted(takes, key=lambda t: (t["stored_at"], t["take_id"]))))
    return found


def day_language(rows: list[dict], today: date) -> str:
    """The language today's check reads.

    1. A day keeps the language its check started reading: when today's newest
       check holds a reading in a language of the check, that is the day's.
    2. Else the languages take turns by the last EARLIER day with a complete
       check: today reads the language after that one. With no such day, the
       first language of check_content.CHECK_LANGUAGES.

    The turn does not follow the calendar. Three checks a week on Monday,
    Wednesday and Friday read English, French, English, and the week after
    French, English, French. A day without a check changes nothing, and
    neither does a check that was left unfinished."""
    turns = content.CHECK_LANGUAGES
    todays = _takes_on(rows, today)
    session_id = _latest_session(todays)
    started = [r for r in todays if r["session_id"] == session_id and r["language"] in turns]
    if started:
        return max(started, key=lambda r: (r["stored_at"], r["take_id"]))["language"]
    earlier = []
    for (day, _), takes in _checks(rows).items():
        language = _check_language({take["kind"] for take in takes})
        if day < today.isoformat() and language in turns:
            earlier.append((day, max(take["stored_at"] for take in takes), language))
    if not earlier:
        return turns[0]
    return turns[(turns.index(max(earlier)[2]) + 1) % len(turns)]


def _take_state(take: dict, stored: dict | None) -> dict:
    quality = stored["record"]["quality"] if stored else None
    return {
        "kind": take["kind"],
        "title": take["title"],
        "position": take["position"],
        "task": take["task"],
        "text": take["text"],
        "language": take["language"],
        "min_seconds": take["min_seconds"],
        "max_seconds": take["max_seconds"],
        "stops_itself": take["stops_itself"],
        "status": stored["status"] if stored else "to_record",
        "warnings": list(quality["warnings"]) if quality else [],
        "take_id": stored["take_id"] if stored else None,
    }


def check_state(repo, today: date) -> dict:
    """What a voice check asks for, and where today's check stands.

    The takes asked for are those of today's language (day_language).
    Today's check is the one today's newest stored take belongs to. Once it
    holds every take of today's plan it is finished, and the next recording
    starts a new check (`session_id` is then None: the phone mints one).

    A check finished in a language no check reads now (the first content's
    German check) is finished too, but it is not today's check in the form a
    check has now: the answer then shows every take to record, and `done` is
    false. Its room and its vowel are not carried into the next check, which
    records its own. A check that was still open when the content changed
    goes on with the takes it has.

    `done` needs every take of today's plan, the pronunciation takes of a
    French check included. A French check with its readings and without
    them is still open on its day; it has already counted as a baseline day
    and has moved the turn on.

    `baseline` counts the days of today's language only, and names it.

    `throat` is the question at the end of today's check: once the check holds
    every take of its plan, its id and the answer given about it (null while
    none is); null while the check is not finished, and after a check in
    another language."""
    rows = repo.get_voice_takes()
    todays = _takes_on(rows, today)
    session_id = _latest_session(todays)
    stored = {r["kind"]: r for r in todays if r["session_id"] == session_id}
    language = day_language(rows, today)
    takes = content.takes_for(language)
    # A check that read another language than today's (the first content's German check) is
    # over: none of its takes is shown, and the next recording starts a new check.
    read = _check_language(set(stored))
    other = read is not None and read != language
    if other:
        stored = {}
    done = set(stored) >= {take["kind"] for take in takes}
    finished = done or other
    throat = None
    if done:
        given = next((a for a in repo.get_voice_check_answers() if a["session_id"] == session_id), None)
        throat = {"session_id": session_id, "answer": given["throat"] if given else None}
    return {
        "date": today.isoformat(),
        "session_id": None if finished else session_id,
        "done": done,
        "distance": content.DISTANCE,
        "takes": [_take_state(take, stored.get(take["kind"])) for take in takes],
        "baseline": {"days": complete_days(rows, language), "needed": BASELINE_DAYS,
                     "language": content.READINGS[language]["name"]},
        "content_version": content.CONTENT_VERSION,
        "about_minutes": content.ABOUT_MINUTES[language],
        "throat": throat,
    }


def _answer(row: dict, *, stored: bool, already: bool) -> dict:
    quality = row["record"]["quality"]
    return {
        "take_id": row["take_id"],
        "kind": row["kind"],
        "status": row["status"],
        "reasons": list(quality["reasons"]),
        "warnings": list(quality["warnings"]),
        "stored": stored,
        "already_stored": already,
    }


def _rejected(take_id: str, kind: str, reasons: list[str]) -> dict:
    return {"take_id": take_id, "kind": kind, "status": STATUS_REJECTED, "reasons": reasons,
            "warnings": [], "stored": False, "already_stored": False}


MAX_CLOCK_DRIFT = 0.03
MIN_CLOCK_DRIFT_SECONDS = 0.25


def capture_findings(capture: dict, facts: dict) -> tuple[list[str], list[str]]:
    """What the recorder's own report says about a take: (reasons to reject,
    warnings that make it limited).

    The measures stand on the capture chain, and only the recorder knows it.
    - A Bluetooth microphone is refused: it changes the microphone and the
      sample rate, so the take is another instrument's.
    - Voice processing that was on, or not reported off, makes the take
      limited: with the phone's own gain control running, level describes the
      phone. iOS turns that processing on unless the recorder asks otherwise,
      and reports differ between iOS versions, so "not reported" is not "off".
    - A recording shorter than the clock says lost samples on the way (WebKit
      drops them under load). The lost stretch is a click to the analysis.
    """
    reasons: list[str] = []
    warnings: list[str] = []
    if capture.get("bluetooth") is True:
        reasons.append("a headset or Bluetooth microphone was used; disconnect it and use the phone's own microphone")
    if capture.get("voice_processing_off") is not True:
        warnings.append("the phone did not confirm that its voice processing was off, "
                        "so the level of this take cannot be compared with other takes")
    clock = capture.get("clock_seconds")
    rate = facts.get("source_sample_rate_hz")
    if isinstance(clock, (int, float)) and clock > 0 and rate:
        recorded = facts["frames"] / rate
        if abs(recorded - clock) > max(MIN_CLOCK_DRIFT_SECONDS, MAX_CLOCK_DRIFT * clock):
            warnings.append(f"the recording holds {recorded:.1f} s of sound for {clock:.1f} s on the clock, "
                            "so the phone lost part of it")
    return reasons, warnings


def _check_anchor(rows: list[dict], session_id: str) -> float | None:
    """The pitch of the check's newest "mm-hmm": the anchor a question and an
    answer start from. None when the check holds none."""
    for row in reversed(rows):
        take = content.take_for(row["kind"])
        if row["session_id"] == session_id and take and take["measure_as"] == content.TASK_HUM:
            return (row["record"].get("pronunciation") or {}).get("pitch_hz")
    return None


def _hoarseness(repo, rows: list[dict], session_id: str, reading) -> dict | None:
    """The check's hoarseness index: its newest held vowel's kept sound joined to
    this reading (voice_check.avqi_balanced), with the formula's spectral slope
    and tilt, and which vowel it read. None when the check holds no held vowel,
    when the vowel's sound cannot be read (logged), or when the vowel or the
    reading is too short for the formula."""
    from services.voice import audio
    from services.voice import voice_check as vc

    vowel = next((r for r in reversed(rows) if r["session_id"] == session_id and r.get("audio_object")
                  and (content.take_for(r["kind"]) or {}).get("measure_as") == content.TASK_VOWEL), None)
    if vowel is None:
        return None
    try:
        kept = audio.sound_from_flac(repo.fetch_voice_audio(vowel["audio_object"]))
    except Exception as exc:  # secondary by design: the reading is stored without it
        _log.warning("voice check %s: the hoarseness index was left out (%s)", session_id, exc)
        return None
    result = vc.avqi_balanced(audio.without_ends(kept, TAP_SECONDS), reading)
    if result is None:
        return None
    return {"vowel_take_id": vowel["take_id"], "vowel_status": vowel["status"], **result}


def decode_wav(audio_wav_base64: str) -> bytes:
    if not audio_wav_base64:
        raise TakeRefused("no_audio")
    if len(audio_wav_base64) > MAX_WAV_BYTES * 4 // 3 + 4:
        raise TakeRefused("audio_too_large")
    try:
        return base64.b64decode(audio_wav_base64, validate=True)
    except (binascii.Error, ValueError):
        raise TakeRefused("audio_not_base64") from None


@dataclass
class Analysed:
    """A take read and judged (analyse_take). `reasons` not empty: it is rejected, and nothing
    else is set."""
    reasons: list[str] = field(default_factory=list)
    data: bytes = b""
    facts: dict | None = None
    sound: object = None
    measured_part: object = None
    measures: object = None
    quality: object = None
    spoken: dict | None = None


def analyse_take(rows: list[dict], *, take: dict, capture: dict | None, audio_wav_base64: str,
                 room_noise: float | None = None, anchor_hz: float | None = None) -> Analysed:
    """Read one take and judge it as the check judges every take.

    The sound is read, its ends left out (TAP_SECONDS), measured against the room's level
    when there is one and against the speaker's usual pitch from `rows` (the stored check
    takes), the recorder's report is added, and a pronunciation task is read by
    services/voice/pronunciation.py (a question or an answer against `anchor_hz`). Raises
    TakeRefused for a body that is no sound at all (decode_wav); every other fault is a
    rejection with its reasons. Shared by the check (submit_take) and the French ladder's own
    recordings (services/voice_ladder.py), so a take is judged the same way wherever it is
    stored."""
    # Praat is imported here, not when the engine starts (services/voice/__init__.py).
    from services.voice import audio, pronunciation
    from services.voice import tracking_stats as stats
    from services.voice import voice_check as vc

    task = take["measure_as"]
    data = decode_wav(audio_wav_base64)
    try:
        sound, facts = audio.sound_from_wav(data)
    except audio.AudioError as exc:
        return Analysed(reasons=[str(exc)])

    group = _PITCH_GROUP.get(task)
    usual_pitch = stats.expected_pitch(
        r["record"]["measures"].get("pitch_median_hz") for r in rows if _pitch_group(r["kind"]) == group
    ) if group else None

    # The taps that start and stop a recording are not measured; the kept sound is whole.
    measured_part = audio.without_ends(sound, TAP_SECONDS)
    measures = vc.measure_take(measured_part, task, expected_pitch_hz=usual_pitch,
                               room_noise=None if task == vc.KIND_ROOM else room_noise)
    quality = vc.judge_take(measures)
    reasons, warnings = capture_findings(capture or {}, facts)
    quality.reasons.extend(reasons)
    quality.warnings.extend(warnings)
    if quality.reasons:
        return Analysed(reasons=list(quality.reasons))

    spoken = None
    if task in _PRONUNCIATION_TASKS:
        prepared = vc.prepare(measured_part)
        try:
            frames = pronunciation.voiced_frames_for(task, prepared, usual_pitch or anchor_hz)
            spoken = pronunciation.measure(task, prepared, frames, items=take.get("items"),
                                           usual_pitch_hz=usual_pitch, anchor_hz=anchor_hz)
        except pronunciation.MeasurementError as exc:
            return Analysed(reasons=[str(exc)])
        if spoken.get("words_measured", 0) < spoken.get("words_expected", 0):
            quality.warnings.append(f"it holds {spoken['words_measured']} of the "
                                    f"{spoken['words_expected']} words")

    if quality.warnings and quality.status == vc.STATUS_USABLE:
        quality.status = vc.STATUS_LIMITED
    return Analysed(data=data, facts=facts, sound=sound, measured_part=measured_part,
                    measures=measures, quality=quality, spoken=spoken)


def submit_take(repo, *, today: date, now: datetime, session_id: str, take_id: str, kind: str,
                captured_at: str | None, capture: dict | None, audio_wav_base64: str) -> dict:
    """Read, judge and store one take; the verdict in the phone's words.

    Raises TakeRefused for a request that is wrong in itself. Every other
    outcome is an answer: usable or limited (stored), or rejected (not stored,
    with the reasons)."""
    take = content.take_for(kind)
    if take is None:
        raise TakeRefused("unknown_take_kind")
    task = take["measure_as"]
    if not session_id or not take_id:
        raise TakeRefused("take_without_ids")

    rows = repo.get_voice_takes()
    for row in rows:
        if row["take_id"] == take_id:
            return _answer(row, stored=True, already=True)

    # The check's room take is its newest one (rows are oldest first): a room take
    # recorded again replaces the first for every take after it.
    room = next((r for r in reversed(rows) if r["session_id"] == session_id and r["kind"] == content.KIND_ROOM), None)
    room_noise = room["record"]["measures"].get("noise_dbfs") if room else None
    anchor = _check_anchor(rows, session_id) if task in _SENTENCES else None
    done = analyse_take(rows, take=take, capture=capture, audio_wav_base64=audio_wav_base64,
                        room_noise=room_noise, anchor_hz=anchor)
    if done.reasons:
        return _rejected(take_id, kind, done.reasons)

    from services.voice import audio, take_table
    from services.voice import voice_check as vc

    hoarseness = _hoarseness(repo, rows, session_id, done.measured_part) if task == content.TASK_READING else None

    facts = done.facts
    conditions = {**(capture or {}), "container": facts["container"],
                  "source_sample_rate_hz": facts["source_sample_rate_hz"]}
    record = take_table.build_take_record(
        session_id=session_id, take_id=take_id, kind=kind, measures=done.measures, quality=done.quality,
        captured_on=today.isoformat(), captured_at=captured_at, language=take["language"],
        source={"channels": facts["channels"], "frames": facts["frames"],
                "content_version": content.CONTENT_VERSION, "distance_rule": content.DISTANCE_RULE,
                "reading_id": take["reading_id"],
                "ends_left_out_s": TAP_SECONDS if done.measured_part is not done.sound else 0.0},
        capture=conditions,
        pronunciation=done.spoken,
        hoarseness=hoarseness,
    )
    name = audio_object_name(today.isoformat(), session_id, take_id, kind)
    repo.keep_voice_audio(name, audio.flac_from_wav(done.data))
    row = {
        "take_id": take_id, "session_id": session_id, "captured_on": today.isoformat(),
        "captured_at": captured_at, "kind": kind, "language": take["language"],
        "status": done.quality.status, "analysis_version": vc.VOICE_CHECK_ANALYSIS_VERSION,
        "record": record, "audio_object": name, "stored_at": now.isoformat(timespec="seconds"),
    }
    repo.save_voice_take(row)
    return _answer(row, stored=True, already=False)


def answer_check(repo, *, today: date, now: datetime, session_id: str, throat: str,
                 answered_at: str | None) -> dict:
    """Store the answer given at the end of a check: how the throat felt during it.

    Refused (AnswerRefused) when the answer is not one of
    check_content.THROAT_ANSWERS, or when no take is stored under the check's
    id: an answer belongs to recordings. The phone's outbox sends in order, so
    the check's takes reach the engine before its answer. `today` is the day
    the answer was given (the phone's), which may be later than the check's
    own day when the phone was offline. A later answer about the same check
    replaces the first, and the same answer sent twice is one row."""
    if throat not in content.THROAT_ANSWERS:
        raise AnswerRefused("unknown_answer")
    if not session_id:
        raise AnswerRefused("answer_without_check")
    takes = [r for r in repo.get_voice_takes() if r["session_id"] == session_id]
    if not takes:
        raise AnswerRefused("unknown_check")
    languages = [r["language"] for r in takes if r["language"]]
    repo.save_voice_check_answer({
        "session_id": session_id, "answered_on": today.isoformat(), "answered_at": answered_at,
        "language": languages[-1] if languages else None, "throat": throat,
        "answer_version": content.ANSWER_VERSION, "stored_at": now.isoformat(timespec="seconds"),
    })
    return {"session_id": session_id, "throat": throat, "stored": True}
