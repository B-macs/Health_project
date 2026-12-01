"""GET /api/voice/check, POST /api/voice/takes and POST /api/voice/answers: the voice check
(services/voice_session.py).

GET answers what a check asks for (the takes in order, with their words) and
where today's check stands. POST takes one recorded take, reads and judges
it, and stores it with its sound when it passes; a rejected take stores
nothing and the answer says why, so the phone asks for it again at once.
POST /api/voice/answers stores the answer given at the end of a check ("Did
your throat stay easy?"), one per check. GET /api/voice/results answers the
voice card on Home and the Voice page from the stored takes, for the day Home
shows (`date` and `picked_on`, as GET /api/today takes them).

The caller's day comes from X-Local-Date (rebuild rule 3): a take belongs to
the phone's day, never the server's. The take's id is the phone's: the same
take sent twice is stored once (rebuild rule 4).

Praat is imported by the service when the first take arrives, not here: this
module is imported when the engine starts.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query

from services import home, voice_results
from services import voice_session as vs
from services.repository import Repository

from ..deps import get_repository, local_today
from ..schemas_voice import (VoiceAnswerIn, VoiceAnswerOut, VoiceCheckOut, VoiceResultsOut, VoiceTakeIn,
                             VoiceTakeOut)

router = APIRouter()


@router.get("/api/voice/check", response_model=VoiceCheckOut)
def get_voice_check(
    today: date = Depends(local_today),
    repo: Repository = Depends(get_repository),
) -> dict:
    return vs.check_state(repo, today)


@router.post("/api/voice/takes", response_model=VoiceTakeOut)
def post_voice_take(
    body: VoiceTakeIn,
    today: date = Depends(local_today),
    repo: Repository = Depends(get_repository),
) -> dict:
    try:
        return vs.submit_take(
            repo, today=today, now=datetime.now(timezone.utc),
            session_id=body.session_id, take_id=body.take_id, kind=body.kind,
            captured_at=body.captured_at,
            capture=body.capture.model_dump(exclude_none=True) if body.capture else None,
            audio_wav_base64=body.audio_wav_base64,
        )
    except vs.TakeRefused as exc:
        raise HTTPException(status_code=422, detail=f"invalid_take: {exc.code}") from None


@router.post("/api/voice/answers", response_model=VoiceAnswerOut)
def post_voice_answer(
    body: VoiceAnswerIn,
    today: date = Depends(local_today),
    repo: Repository = Depends(get_repository),
) -> dict:
    try:
        return vs.answer_check(
            repo, today=today, now=datetime.now(timezone.utc), session_id=body.session_id,
            throat=body.throat, answered_at=body.answered_at,
        )
    except vs.AnswerRefused as exc:
        raise HTTPException(status_code=422, detail=f"invalid_answer: {exc.code}") from None


@router.get("/api/voice/results", response_model=VoiceResultsOut)
def get_voice_results(
    day: date | None = Query(default=None, alias="date"),
    picked_on: date | None = Query(default=None),
    today: date = Depends(local_today),
    repo: Repository = Depends(get_repository),
) -> dict:
    shown, _before, _after = home.day_bounds(home.opening_day(day, picked_on, today), today)
    return voice_results.results(repo, shown)
