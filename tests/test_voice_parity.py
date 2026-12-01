"""Health's copy of the voice analysis gives the numbers the voice app's code gave.

tests/voice_parity_snapshot.json was first written by the VOICE APP's own
modules (B-macs/health-voice-training@4fe534f, analysis/voice_check.py), run
on the fixed made-up takes of tests/voice_synth.parity_takes(). This test runs
Health's copy (services/voice/) on the same takes and compares every value.

Why it exists: the code was copied between two repositories, and the voice
app's copy is frozen. A copy that drifted would keep passing its own tests.
On 2026-11-30 the two were compared in one process, on these takes and on
the owner's five saved sessions: 0 differences.

FROM 2026-12-01 THE FILE HOLDS HEALTH'S OWN VALUES (voice_check_v2). Against
the voice app's file, on these takes, 17 entries differ and no other:
  - the two version names, and the rule-set name in each of the four verdicts;
  - `voiced_peak_dbfs`, new in each of the four takes;
  - the room's figure (-68.000 -> -68.018: the steady level, a median, where
    v1 took the mean) in the four takes, and the voice-to-room figure read
    against it in the three voiced takes, by the same 0.018 dB.
Every other measure of the voice app's analysis keeps its number exactly: on a
take whose loudest sample is voice, the new silence line is Praat's own.

It is also the drift guard of this package, in the way the voice app's
regression snapshot guards that app: a change made for one measure cannot
move another unseen.

If it fails:
  1. Did you mean to change this measure? If not, it is a regression.
  2. If you did: check that only that measure moved, bump
     services.voice.voice_check.VOICE_CHECK_ANALYSIS_VERSION (stored take rows
     of the old version must not be compared with new ones), then store the
     new values with
         UPDATE_VOICE_SNAPSHOT=1 python -m pytest tests/test_voice_parity.py
     From then on the file holds Health's own values, not the voice app's;
     say so in the commit.
"""
from __future__ import annotations

import json
import math
import os
from pathlib import Path

import pytest

from services.voice import voice_check as vc
from tests.voice_synth import parity_takes, sound

SNAPSHOT = Path(__file__).parent / "voice_parity_snapshot.json"
REL_TOL = 1e-6


def _compute() -> dict:
    takes = {kind: sound(samples) for kind, samples in parity_takes().items()}
    room = takes[vc.KIND_ROOM]
    measured = {
        vc.KIND_ROOM: vc.measure_take(room, vc.KIND_ROOM),
        vc.KIND_VOWEL: vc.measure_take(takes[vc.KIND_VOWEL], vc.KIND_VOWEL, room=room),
        vc.KIND_READING: vc.measure_take(takes[vc.KIND_READING], vc.KIND_READING, room=room),
        vc.KIND_READING_CARRIED: vc.measure_take(takes[vc.KIND_READING_CARRIED], vc.KIND_READING_CARRIED, room=room),
    }
    return json.loads(json.dumps({
        "analysis_version": vc.VOICE_CHECK_ANALYSIS_VERSION,
        "qc_version": vc.VOICE_CHECK_QC_VERSION,
        "takes": {kind: m.as_dict() for kind, m in measured.items()},
        "quality": {kind: vc.judge_take(m).as_dict() for kind, m in measured.items()},
        "session": vc.session_summary(measured),
        "avqi_balanced": vc.avqi_balanced(takes[vc.KIND_VOWEL], takes[vc.KIND_READING]),
    }))


def _compare(actual, expected, path: str, problems: list[str]) -> None:
    if isinstance(expected, dict):
        if not isinstance(actual, dict) or set(actual) != set(expected):
            problems.append(f"{path}: keys differ")
            return
        for key in expected:
            _compare(actual[key], expected[key], f"{path}.{key}", problems)
    elif isinstance(expected, list):
        if not isinstance(actual, list) or len(actual) != len(expected):
            problems.append(f"{path}: length differs")
            return
        for index, (a, e) in enumerate(zip(actual, expected)):
            _compare(a, e, f"{path}[{index}]", problems)
    elif isinstance(expected, float) and isinstance(actual, (int, float)) and not isinstance(actual, bool):
        if not math.isclose(actual, expected, rel_tol=REL_TOL, abs_tol=1e-9):
            problems.append(f"{path}: {actual!r} != {expected!r}")
    elif actual != expected:
        problems.append(f"{path}: {actual!r} != {expected!r}")


def test_healths_copy_gives_the_voice_apps_values():
    actual = _compute()
    if os.environ.get("UPDATE_VOICE_SNAPSHOT") == "1":
        SNAPSHOT.write_text(json.dumps(actual, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
        pytest.skip(f"snapshot written to {SNAPSHOT.name}")
    expected = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    problems: list[str] = []
    _compare(actual, expected, "snapshot", problems)
    assert not problems, "the voice check's values moved:\n  " + "\n  ".join(problems[:20])


def test_the_parity_takes_exercise_the_paths_that_matter():
    """Takes that skip the voiced-frame search or the room figure would guard
    nothing. These are the properties the fixtures must keep, whatever the
    numbers are."""
    data = _compute()
    reading = data["takes"][vc.KIND_READING]
    assert data["quality"][vc.KIND_VOWEL]["status"] == vc.STATUS_USABLE
    assert data["quality"][vc.KIND_READING]["status"] == vc.STATUS_USABLE
    assert reading["noise_source"] == "room_take"
    assert reading["voiced_seconds"] < reading["duration_s"] - 2.0
    assert data["session"]["carry_gain_db"] == pytest.approx(20 * math.log10(1.8), abs=0.05)
    assert data["avqi_balanced"]["chunks"] >= 3


def test_the_snapshot_names_the_analysis_that_made_it():
    expected = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    assert expected["analysis_version"] == vc.VOICE_CHECK_ANALYSIS_VERSION
    assert expected["qc_version"] == vc.VOICE_CHECK_QC_VERSION
