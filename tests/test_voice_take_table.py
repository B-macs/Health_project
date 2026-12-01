# Brought over from B-macs/health-voice-training@4fe534f (tests/test_take_table.py), 2026-11-30.
# The test bodies are unchanged; the made-up voices come from tests/voice_synth.py.
"""One row per take, readable later without the code that wrote it."""
from __future__ import annotations

import csv
import io

import pytest

from services.voice import voice_check as vc
from services.voice.take_table import CAPTURE_FIELDS, TAKE_SCHEMA, build_take_record, flatten_record, records_to_csv


def _record(**overrides) -> dict:
    measures = vc.TakeMeasures(kind=vc.KIND_READING, duration_s=22.0, sample_rate_hz=44100.0,
                               level_dbfs=-31.5, pitch_median_hz=128.0, voiced_seconds=9.5)
    quality = vc.TakeQuality(status=vc.STATUS_LIMITED, warnings=["the room is a little loud (27 dB between voice and room)"])
    values = dict(session_id="s1", take_id="s1-2", kind=vc.KIND_READING, measures=measures, quality=quality,
                  captured_on="2026-12-01", language="de")
    values.update(overrides)
    return build_take_record(**values)


def test_a_row_names_its_schema_and_the_analysis_that_read_it():
    record = _record()
    assert record["schema"] == TAKE_SCHEMA
    assert record["analysis_version"] == vc.VOICE_CHECK_ANALYSIS_VERSION
    assert record["quality"]["ruleset"] == vc.VOICE_CHECK_QC_VERSION


def test_unknown_capture_conditions_are_stored_as_not_known():
    """A hand-saved file knows nothing about how it was captured. The row
    must say so, field by field, and not leave the fields out."""
    record = _record()
    assert set(record["capture"]) == set(CAPTURE_FIELDS)
    assert set(record["capture"].values()) == {None}


def test_known_capture_conditions_are_kept_and_unknown_names_are_dropped():
    record = _record(capture={"distance_cm": 30, "voice_processing_off": True, "favourite_colour": "blue"})
    assert record["capture"]["distance_cm"] == 30 and record["capture"]["voice_processing_off"] is True
    assert "favourite_colour" not in record["capture"]


def test_the_measures_are_stored_raw_and_the_kind_is_stored_once():
    record = _record()
    assert "kind" not in record["measures"]
    assert record["measures"]["level_dbfs"] == -31.5
    assert record["measures"]["cpps_db"] is None


def test_a_row_holds_no_score_no_norm_and_no_audio():
    flat = flatten_record(_record(source={"file": "reading.wav", "sample_rate_hz": 48000}))
    assert not [name for name in flat if any(word in name for word in ("score", "norm", "cutoff", "in_range", "bytes"))]


def test_a_take_measured_as_an_unknown_task_is_refused():
    with pytest.raises(ValueError):
        _record(measures=vc.TakeMeasures(kind="humming", duration_s=1.0, sample_rate_hz=44100.0))
    with pytest.raises(ValueError):
        _record(kind="")


def test_the_kind_is_the_checks_take_and_the_task_is_stored_beside_it():
    """A French reading is the kind "reading_fr", measured as a reading. Takes
    grouped by their kind then never mix two languages (2026-12-01)."""
    record = _record(kind="reading_fr", language="fr")
    assert (record["kind"], record["measured_as"], record["language"]) == ("reading_fr", vc.KIND_READING, "fr")
    assert _record()["measured_as"] == vc.KIND_READING
    assert TAKE_SCHEMA == "voice_take_v2"


def test_a_pronunciation_take_carries_its_block_and_no_other_take_has_the_key():
    block = {"ruleset": "pronunciation_v1", "task": "glide", "f2_retention": 0.8}
    record = _record(kind="glide_fr", language="fr", pronunciation=block,
                     measures=vc.TakeMeasures(kind=vc.KIND_GLIDE, duration_s=4.0, sample_rate_hz=44100.0))
    assert record["pronunciation"] == block and record["measured_as"] == vc.KIND_GLIDE
    assert "pronunciation" not in _record()
    assert flatten_record(record)["pronunciation.f2_retention"] == 0.8


def test_the_csv_has_one_line_per_take_and_joins_lists():
    text = records_to_csv([_record(), _record(take_id="s1-3", kind=vc.KIND_READING_CARRIED)])
    rows = list(csv.DictReader(io.StringIO(text)))
    assert len(rows) == 2
    assert rows[0]["measures.level_dbfs"] == "-31.5"
    assert rows[0]["quality.warnings"].startswith("the room is a little loud")
    assert rows[1]["kind"] == vc.KIND_READING_CARRIED


def test_only_a_take_with_a_hoarseness_index_carries_the_block():
    """The everyday reading stores the check's index (2026-12-01); no other take has the key."""
    from services.voice import voice_check as vc

    measures = vc.TakeMeasures(kind=vc.KIND_READING, duration_s=20.0, sample_rate_hz=16000.0)
    quality = vc.TakeQuality(status=vc.STATUS_USABLE)
    plain = build_take_record(session_id="s", take_id="t", kind="reading_en", measures=measures,
                                         quality=quality)
    assert "hoarseness" not in plain
    block = {"avqi": 2.1, "slope_db": -20.0, "tilt_db": -9.0, "vowel_take_id": "v", "vowel_status": "usable"}
    record = build_take_record(session_id="s", take_id="t", kind="reading_en", measures=measures,
                                          quality=quality, hoarseness=block)
    assert record["hoarseness"] == block
