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

The voice training (2026-12-02, services/voice_training.py): GET /api/voice/training
says where the owner stands in the voice app's 10-day plan, with every card's words;
POST /api/voice/training/cards stores a card done or skipped, /readiness the answer
to "Is your voice worse today?" before day 1, and /vhi10 a VHI-10. Each entry's id is
the phone's, so an entry sent twice is stored once; a card keeps the phone's day it
was done on (the outbox sends that day as X-Local-Date).

The French grade ladder (2026-12-02, services/voice_ladder.py): GET /api/voice/training
also carries where the owner stands on it. GET /api/voice/ladder/recording?test= answers
one of the ladder's own recordings (the contrast, grade 8's paragraph) in the check's own
shape, so the check's page records it; POST /api/voice/ladder/takes takes one of its takes,
judged as a check take and kept in the ladder's record, never as a check take;
/api/voice/ladder/answers stores the throat answer after grade 8's test, and
/api/voice/ladder/attempts his own answer on a grade of his own answer.

The caller's day comes from X-Local-Date (rebuild rule 3): a take belongs to
the phone's day, never the server's. The take's id is the phone's: the same
take sent twice is stored once (rebuild rule 4).

Praat is imported by the service when the first take arrives, not here: this
module is imported when the engine starts.
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query

from services import home, voice_results
from services import voice_ladder as vl
from services import voice_session as vs
from services import voice_training as vt
from services.repository import Repository

from ..deps import get_repository, local_today
from ..schemas_voice import (VoiceAnswerIn, VoiceAnswerOut, VoiceCardIn, VoiceCardOut, VoiceCheckOut,
                             VoiceLadderAttemptIn, VoiceLadderAttemptOut, VoiceLadderRecordingOut,
                             VoiceReadinessIn, VoiceReadinessOut, VoiceResultsOut, VoiceTakeIn, VoiceTakeOut,
                             VoiceTrainingOut, VoiceVhi10In, VoiceVhi10Out)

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
    return {**voice_results.results(repo, shown), "vhi10": vt.vhi10_totals(repo)}


# ── The voice training (2026-12-02) ─────────────────────────────────────────────────────

@router.get("/api/voice/training", response_model=VoiceTrainingOut)
def get_voice_training(
    today: date = Depends(local_today),
    repo: Repository = Depends(get_repository),
) -> dict:
    training = vt.state(repo, today)
    return {**training, "ladder": vl.state(repo, today, training)}


def _refused(exc: vt.TrainingRefused) -> HTTPException:
    return HTTPException(status_code=422, detail=f"invalid_training: {exc.code}")


@router.post("/api/voice/training/cards", response_model=VoiceCardOut)
def post_voice_training_card(
    body: VoiceCardIn,
    today: date = Depends(local_today),
    repo: Repository = Depends(get_repository),
) -> dict:
    try:
        return vt.save_card(repo, today=today, now=datetime.now(timezone.utc), entry_id=body.id,
                            plan_day=body.plan_day, card_id=body.card_id, outcome=body.outcome, at=body.at)
    except vt.TrainingRefused as exc:
        raise _refused(exc) from None


@router.post("/api/voice/training/readiness", response_model=VoiceReadinessOut)
def post_voice_training_readiness(
    body: VoiceReadinessIn,
    today: date = Depends(local_today),
    repo: Repository = Depends(get_repository),
) -> dict:
    try:
        return vt.answer_readiness(repo, today=today, now=datetime.now(timezone.utc), entry_id=body.id,
                                   answer=body.answer, at=body.at)
    except vt.TrainingRefused as exc:
        raise _refused(exc) from None


@router.post("/api/voice/training/vhi10", response_model=VoiceVhi10Out)
def post_voice_training_vhi10(
    body: VoiceVhi10In,
    today: date = Depends(local_today),
    repo: Repository = Depends(get_repository),
) -> dict:
    try:
        return vt.save_vhi10(repo, today=today, now=datetime.now(timezone.utc), entry_id=body.id,
                             when=body.when, answers=list(body.answers), at=body.at)
    except vt.TrainingRefused as exc:
        raise _refused(exc) from None


# ── The French grade ladder (2026-12-02) ────────────────────────────────────────────────

def _ladder_refused(exc: vl.LadderRefused) -> HTTPException:
    return HTTPException(status_code=422, detail=f"invalid_ladder: {exc.code}")


@router.get("/api/voice/ladder/recording", response_model=VoiceLadderRecordingOut)
def get_voice_ladder_recording(
    test: Literal["contrast", "carryover"] = Query(...),
    today: date = Depends(local_today),
    repo: Repository = Depends(get_repository),
) -> dict:
    return vl.recording_state(repo, today, test)


@router.post("/api/voice/ladder/takes", response_model=VoiceTakeOut)
def post_voice_ladder_take(
    body: VoiceTakeIn,
    today: date = Depends(local_today),
    repo: Repository = Depends(get_repository),
) -> dict:
    try:
        return vl.submit_take(
            repo, today=today, now=datetime.now(timezone.utc),
            test_id=body.session_id, take_id=body.take_id, kind=body.kind,
            captured_at=body.captured_at,
            capture=body.capture.model_dump(exclude_none=True) if body.capture else None,
            audio_wav_base64=body.audio_wav_base64,
        )
    except vl.LadderRefused as exc:
        raise _ladder_refused(exc) from None
    except vs.TakeRefused as exc:
        raise HTTPException(status_code=422, detail=f"invalid_take: {exc.code}") from None


@router.post("/api/voice/ladder/answers", response_model=VoiceAnswerOut)
def post_voice_ladder_answer(
    body: VoiceAnswerIn,
    today: date = Depends(local_today),
    repo: Repository = Depends(get_repository),
) -> dict:
    try:
        return vl.answer_test(repo, today=today, now=datetime.now(timezone.utc), test_id=body.session_id,
                              throat=body.throat, answered_at=body.answered_at)
    except vl.LadderRefused as exc:
        raise _ladder_refused(exc) from None


@router.post("/api/voice/ladder/attempts", response_model=VoiceLadderAttemptOut)
def post_voice_ladder_attempt(
    body: VoiceLadderAttemptIn,
    today: date = Depends(local_today),
    repo: Repository = Depends(get_repository),
) -> dict:
    try:
        return vl.save_attempt(repo, today=today, now=datetime.now(timezone.utc), entry_id=body.id,
                               grade=body.grade, technique=body.technique, ease=body.ease, at=body.at)
    except vl.LadderRefused as exc:
        raise _ladder_refused(exc) from None
