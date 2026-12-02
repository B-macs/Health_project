"""Voice training: the voice app's 10-day plan, run day by day in Health (2026-12-02).

The owner, of the voice app's Training tab: "it is actual training, currently we only have the
recording part added". To the plan of that day he answered "All else is as recommended", with
one change: "Im limited to only one Supabase table so I cant create another".

WHAT a card asks lives in services/voice/training_content.py. This module says WHERE he stands,
from the record of what he did, and stores the three things the phone sends: a card done or
skipped, the answer to "Is your voice worse today?", and a VHI-10.

WHERE HE STANDS (`view`), in this order:

1. `range`: his own range is not set in both languages yet (BASELINE_DAYS complete check days
   in English and in French). Day 1 waits, and so does the card library: with a check every
   training day, a plan started now would make the whole ten days his range, and nothing in it
   would be compared with his voice before training (his answer 1, "after your own range is
   set").
2. `vhi10_before`: the VHI-10, close to day 1.
3. `readiness`: "Is your voice worse today?", the voice app's question before day 1 only.
   "Worse" asks again on the next day; "No" starts day 1 that day. An unanswered day is a day
   not started.
4. `day`: today's plan day, the check first and then the cards in order.
5. `done_today`: today's plan day is done; the next one opens tomorrow.
6. `vhi10_after`, then `complete`: after day 10 the VHI-10, then the plan stops until the
   measures are read and the next ten days are written (his answer 5; the voice app's own
   rule).

A PLAN DAY COUNTS when its check (a complete check: the room, the vowel and both readings of
one language, the rule a range day counts on) and every one of its cards are done on ONE date,
a date after the one the day before it counted on (the next day opens tomorrow). A skipped card
counts as done for the day and is stored as a skip (the voice app stored a skip as done). A day
started and left is started again from the check on the next date: its cards from the earlier
date count for nothing. A missed date costs nothing: the day waits.

STORAGE: one config row (BLOCK_KEY), a JSON record of entries, each with the id the phone
minted, so an entry sent twice is stored once. No new table, by the owner's word above. A value
grows by about 200 characters a card; ten days are well inside the 200,000 a config value
holds (services/clients/notion.rich_text refuses more rather than cut it).

NOT TRAINING LOAD (his answer 4): no training session is written, so strain, the load ratio,
the logged days and the week strip never see voice training.
"""

from __future__ import annotations

import json
import threading
from datetime import date, datetime

from services import voice_session as vs
from services.voice import check_content as check
from services.voice import training_content as content

BLOCK_KEY = "voice_training_block_1"
RECORD_VERSION = "voice_training_record_v1"

READINESS_ANSWERS = ("worse", "not_worse")
OUTCOMES = ("done", "skipped")
VHI10_WHEN = ("before", "after")

#: A card's four steps are read before its timer starts: the day's time counts them.
READ_SECONDS_PER_CARD = 20

#: One writer at a time: every save reads the record, adds to it and writes it back.
_WRITE = threading.Lock()


class TrainingRefused(ValueError):
    """A request that is wrong in itself; sending it again cannot help."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


# ── The record ─────────────────────────────────────────────────────────────────────────────

def empty_record() -> dict:
    return {"version": RECORD_VERSION, "readiness": [], "cards": [], "vhi10": []}


def load_record(repo) -> dict:
    """The stored record, or an empty one before the first entry. An unreadable record raises:
    the screen says so rather than "nothing done"."""
    raw = repo.get_config_value(BLOCK_KEY)
    if not raw:
        return empty_record()
    record = json.loads(raw)
    for key in ("readiness", "cards", "vhi10"):
        record.setdefault(key, [])
    return record


def _store(repo, record: dict, today: date) -> None:
    repo.set_config(BLOCK_KEY, json.dumps(record, sort_keys=True, ensure_ascii=False,
                                          separators=(",", ":")), today)


def _known(record: dict, entry_id: str) -> dict | None:
    for key in ("readiness", "cards", "vhi10"):
        for entry in record[key]:
            if entry["id"] == entry_id:
                return entry
    return None


# ── Where he stands ────────────────────────────────────────────────────────────────────────

def ranges(rows: list[dict]) -> list[dict]:
    """His own range in each language of the check: its complete check days so far."""
    return [{"language": check.READINGS[code]["name"], "code": code,
             "days": vs.complete_days(rows, code), "needed": vs.BASELINE_DAYS}
            for code in check.CHECK_LANGUAGES]


def ranges_set(rows: list[dict]) -> bool:
    return all(r["days"] >= r["needed"] for r in ranges(rows))


def started_on(record: dict) -> str | None:
    """The day of the first "No, not worse": the day day 1 opened."""
    days = [a["date"] for a in record["readiness"] if a["answer"] == "not_worse"]
    return min(days) if days else None


def completed_days(record: dict, check_days: set[str], start: str | None) -> list[str]:
    """The date each plan day counted on, day 1 first; as many as have counted."""
    if start is None:
        return []
    done: list[str] = []
    for number in range(1, content.PLAN_DAYS + 1):
        needed = set(content.day_cards(number))
        by_date: dict[str, set[str]] = {}
        for entry in record["cards"]:
            if entry["plan_day"] == number:
                by_date.setdefault(entry["date"], set()).add(entry["card"])
        after = done[-1] if done else None
        dates = sorted(day for day, got in by_date.items()
                       if got >= needed and day in check_days and day >= start
                       and (after is None or day > after))
        if not dates:
            break
        done.append(dates[0])
    return done


def _latest(entries: list[dict]) -> dict | None:
    """The entry stored last (the engine's clock, not the phone's)."""
    return max(entries, key=lambda e: (e["stored_at"], e["id"])) if entries else None


def _vhi10(record: dict) -> dict[str, dict]:
    """The VHI-10 kept for each `when`: a later one replaces the first."""
    kept: dict[str, dict] = {}
    for when in VHI10_WHEN:
        entry = _latest([e for e in record["vhi10"] if e["when"] == when])
        if entry is not None:
            kept[when] = entry
    return kept


def _day_items(record: dict, number: int, today: str, check_done: bool) -> list[dict]:
    outcomes: dict[str, str] = {}
    for entry in sorted(record["cards"], key=lambda e: (e["stored_at"], e["id"])):
        if entry["date"] == today and entry["plan_day"] == number:
            outcomes[entry["card"]] = entry["outcome"]
    items = [{"kind": "check", "card_id": None, "state": "done" if check_done else None}]
    items += [{"kind": "card", "card_id": card, "state": outcomes.get(card)}
              for card in content.day_cards(number)]
    waiting = False
    for item in items:
        if item["state"] is None:
            item["state"] = "upcoming" if waiting else "next"
            waiting = True
    return items


def day_minutes(number: int, language: str) -> int:
    """About how long a plan day takes: the check in the day's language, the cards' countdowns
    and the reading of their steps."""
    cards = content.day_cards(number)
    seconds = sum(content.CARD_BY_ID[c].seconds for c in cards) + READ_SECONDS_PER_CARD * len(cards)
    return check.ABOUT_MINUTES[language] + -(-seconds // 60)


def view(record: dict, rows: list[dict], today: date) -> dict:
    """Where the owner stands on `today` (the phone's day), from the record and the stored takes."""
    on = today.isoformat()
    range_rows = ranges(rows)
    check_days = vs.check_days(rows)
    start = started_on(record)
    started = start is not None and start <= on
    done = completed_days(record, check_days, start) if started else []
    kept = _vhi10(record)
    readiness_today = None
    day = None
    if not started:
        if not all(r["days"] >= r["needed"] for r in range_rows):
            stage = "range"
        elif "before" not in kept:
            stage = "vhi10_before"
        else:
            stage = "readiness"
            answer = _latest([a for a in record["readiness"] if a["date"] == on])
            readiness_today = "worse" if answer and answer["answer"] == "worse" else None
    elif len(done) >= content.PLAN_DAYS:
        stage = "complete" if "after" in kept else "vhi10_after"
    elif done and done[-1] == on:
        stage = "done_today"
    else:
        stage = "day"
        number = len(done) + 1
        language = vs.day_language(rows, today)
        day = {"number": number, "check_language": check.READINGS[language]["name"],
               "about_minutes": day_minutes(number, language),
               "items": _day_items(record, number, on, on in check_days)}
    return {
        "date": on,
        "stage": stage,
        "plan_days": content.PLAN_DAYS,
        "days_done": len(done),
        "started_on": start if started else None,
        "ranges": range_rows,
        "day": day,
        "readiness_today": readiness_today,
        "vhi10_due": {"vhi10_before": "before", "vhi10_after": "after"}.get(stage),
        "vhi10": [{"when": when, "date": kept[when]["date"], "total": kept[when]["total"]}
                  for when in VHI10_WHEN if when in kept],
        "vhi10_questions": list(content.VHI10_QUESTIONS),
        "vhi10_choices": list(content.VHI10_CHOICES),
        "cards": [_card(card) for card in content.CARDS],
        "library": content.library() if started else [],
        "content_version": content.CONTENT_VERSION,
    }


def _card(card: content.Card) -> dict:
    return {"card_id": card.id, "title": card.title, "group": card.group, "seconds": card.seconds,
            "steps": list(card.steps), "text": card.text, "text_language": card.text_language,
            "device": card.device}


def state(repo, today: date) -> dict:
    return view(load_record(repo), repo.get_voice_takes(), today)


def vhi10_totals(repo) -> list[dict]:
    """The VHI-10 totals kept, before day 1 first: for the Voice page."""
    kept = _vhi10(load_record(repo))
    return [{"when": when, "date": kept[when]["date"], "total": kept[when]["total"]}
            for when in VHI10_WHEN if when in kept]


# ── What the phone sends ───────────────────────────────────────────────────────────────────

def _stamp(now: datetime) -> str:
    return now.isoformat(timespec="seconds")


def save_card(repo, *, today: date, now: datetime, entry_id: str, plan_day: int, card_id: str,
              outcome: str, at: str | None) -> dict:
    """Store one card done or skipped on a plan day. `today` is the phone's day when it was
    done (the outbox keeps it), so a card sent late keeps its own day."""
    if outcome not in OUTCOMES:
        raise TrainingRefused("unknown_outcome")
    if not 1 <= plan_day <= content.PLAN_DAYS or card_id not in content.day_cards(plan_day):
        raise TrainingRefused("not_on_this_day")
    with _WRITE:
        record = load_record(repo)
        if _known(record, entry_id):
            return {"id": entry_id, "stored": True, "already_stored": True}
        start = started_on(record)
        if start is None or start > today.isoformat():
            raise TrainingRefused("plan_not_started")
        record["cards"].append({
            "id": entry_id, "date": today.isoformat(), "plan_day": plan_day, "card": card_id,
            "outcome": outcome, "at": at, "stored_at": _stamp(now), "version": content.CONTENT_VERSION,
        })
        _store(repo, record, today)
    return {"id": entry_id, "stored": True, "already_stored": False}


def answer_readiness(repo, *, today: date, now: datetime, entry_id: str, answer: str,
                     at: str | None) -> dict:
    """Store the answer to "Is your voice worse today?". Asked once his range is set and the
    VHI-10 before day 1 is kept; an answer after day 1 opened changes nothing."""
    if answer not in READINESS_ANSWERS:
        raise TrainingRefused("unknown_answer")
    with _WRITE:
        record = load_record(repo)
        if _known(record, entry_id):
            return {"id": entry_id, "answer": answer, "stored": True, "already_stored": True}
        start = started_on(record)
        if start is not None and start <= today.isoformat():
            return {"id": entry_id, "answer": answer, "stored": False, "already_stored": True}
        if not ranges_set(repo.get_voice_takes()):
            raise TrainingRefused("range_not_set")
        if "before" not in _vhi10(record):
            raise TrainingRefused("vhi10_first")
        record["readiness"].append({"id": entry_id, "date": today.isoformat(), "answer": answer,
                                    "at": at, "stored_at": _stamp(now)})
        _store(repo, record, today)
    return {"id": entry_id, "answer": answer, "stored": True, "already_stored": False}


def save_vhi10(repo, *, today: date, now: datetime, entry_id: str, when: str, answers: list[int],
               at: str | None) -> dict:
    """Store a VHI-10: ten answers, each 0 (never) to 4 (always). "before" while day 1 has not
    opened, "after" once day 10 has counted. A later one replaces the first of the same `when`."""
    if when not in VHI10_WHEN:
        raise TrainingRefused("unknown_when")
    if len(answers) != len(content.VHI10_QUESTIONS) or any(
            not isinstance(a, int) or isinstance(a, bool) or not 0 <= a <= 4 for a in answers):
        raise TrainingRefused("incomplete_answers")
    total = sum(answers)
    with _WRITE:
        record = load_record(repo)
        if _known(record, entry_id):
            return {"id": entry_id, "when": when, "total": total, "stored": True, "already_stored": True}
        start = started_on(record)
        started = start is not None and start <= today.isoformat()
        if when == "before" and started:
            raise TrainingRefused("plan_started")
        if when == "after":
            done = completed_days(record, vs.check_days(repo.get_voice_takes()), start) if started else []
            if len(done) < content.PLAN_DAYS:
                raise TrainingRefused("plan_not_finished")
        record["vhi10"].append({
            "id": entry_id, "date": today.isoformat(), "when": when, "answers": list(answers), "total": total,
            "at": at, "stored_at": _stamp(now), "version": content.VHI10_VERSION,
        })
        _store(repo, record, today)
    return {"id": entry_id, "when": when, "total": total, "stored": True, "already_stored": False}
