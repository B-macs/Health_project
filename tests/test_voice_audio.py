"""Sound in and out of the voice check: an uncompressed WAV in, lossless FLAC kept."""
from __future__ import annotations

import io

import numpy as np
import pytest

from services.voice import audio
from services.voice import voice_check as vc
from tests.voice_synth import SR, synth_voice, vowel, wav_bytes


def test_a_wav_is_read_as_it_was_recorded():
    """The take keeps its own sample rate and channel count until
    voice_check.prepare brings it to the analysis rate. Nothing is scaled."""
    samples = 0.3 * synth_voice(2.0, f0=150.0, seed=1)
    sound, facts = audio.sound_from_wav(wav_bytes(samples, rate=48000))
    assert facts == {"container": "WAV PCM_16", "source_sample_rate_hz": 48000, "channels": 1, "frames": 2 * SR}
    assert sound.sampling_frequency == 48000
    assert float(np.max(np.abs(sound.values))) == pytest.approx(float(np.max(np.abs(samples))), abs=1e-4)


def test_the_level_of_a_wav_take_survives_the_whole_path():
    """Twice the amplitude in the file is 6.02 dB in the measure: reading,
    resampling and measuring keep the level the phone recorded."""
    samples = vowel()
    quiet, _ = audio.sound_from_wav(wav_bytes(samples, rate=48000))
    loud, _ = audio.sound_from_wav(wav_bytes(2.0 * samples, rate=48000))
    difference = vc.measure_take(loud, vc.KIND_VOWEL).level_dbfs - vc.measure_take(quiet, vc.KIND_VOWEL).level_dbfs
    assert difference == pytest.approx(6.02, abs=0.05)


def test_a_stereo_take_is_measured_as_mono():
    samples = 0.3 * synth_voice(3.5, f0=150.0, seed=2)
    stereo = np.stack([samples, samples], axis=1)
    sound, facts = audio.sound_from_wav(wav_bytes(stereo, rate=48000))
    assert facts["channels"] == 2
    mono, _ = audio.sound_from_wav(wav_bytes(samples, rate=48000))
    assert vc.measure_take(sound, vc.KIND_VOWEL).level_dbfs == pytest.approx(
        vc.measure_take(mono, vc.KIND_VOWEL).level_dbfs, abs=0.01)


@pytest.mark.parametrize("subtype", ["PCM_16", "PCM_24"])
def test_flac_gives_back_every_sample(subtype):
    """Lossless means the stored take decodes to the samples the phone sent.
    A later analysis must be able to read the same sound again."""
    import soundfile as sf

    data = wav_bytes(vowel(), rate=48000, subtype=subtype)
    packed = audio.flac_from_wav(data)
    original, rate = sf.read(io.BytesIO(data), dtype="int32")
    restored, restored_rate = sf.read(io.BytesIO(packed), dtype="int32")
    assert restored_rate == rate == 48000
    assert np.array_equal(original, restored)
    assert len(packed) < len(data)


def test_what_is_not_a_sound_is_refused_in_plain_words():
    with pytest.raises(audio.AudioError, match="could not be read"):
        audio.sound_from_wav(b"this is not a recording")
    with pytest.raises(audio.AudioError, match="could not be read"):
        audio.sound_from_wav(b"")


def test_a_compressed_recording_is_refused():
    """A lossy take changes the measures, so only uncompressed sound enters."""
    import soundfile as sf

    out = io.BytesIO()
    sf.write(out, 0.3 * synth_voice(1.0, seed=3), 48000, format="FLAC", subtype="PCM_16")
    with pytest.raises(audio.AudioError, match="not uncompressed"):
        audio.sound_from_wav(out.getvalue())
    ogg = io.BytesIO()
    sf.write(ogg, 0.3 * synth_voice(1.0, seed=3), 48000, format="OGG", subtype="VORBIS")
    with pytest.raises(audio.AudioError, match="not uncompressed"):
        audio.sound_from_wav(ogg.getvalue())


def test_a_take_longer_than_two_minutes_is_refused():
    long_take = np.zeros(int(48000 * (audio.MAX_TAKE_SECONDS + 1)))
    with pytest.raises(audio.AudioError, match="too long"):
        audio.sound_from_wav(wav_bytes(long_take, rate=48000))


# ── the ends of a take ──────────────────────────────────────────────────────

def test_the_ends_are_cut_off_and_nothing_else_changes():
    """The taps that start and stop a recording sit at its ends
    (voice_session.TAP_SECONDS). What is left is the same samples at the same
    rate and level."""
    samples = 0.3 * synth_voice(2.0, f0=150.0, seed=4)
    whole, _ = audio.sound_from_wav(wav_bytes(samples, rate=48000))
    part = audio.without_ends(whole, 0.25)
    assert part.sampling_frequency == 48000
    assert part.values.shape[-1] == whole.values.shape[-1] - 2 * 12000
    assert np.array_equal(part.values[0], whole.values[0][12000:-12000])


def test_a_take_too_short_to_lose_its_ends_is_left_whole():
    samples = 0.3 * synth_voice(0.9, f0=150.0, seed=4)
    whole, _ = audio.sound_from_wav(wav_bytes(samples, rate=48000))
    assert audio.without_ends(whole, 0.25) is whole
    assert audio.without_ends(whole, 0.0) is whole


def test_both_channels_lose_the_same_ends():
    samples = 0.3 * synth_voice(2.0, f0=150.0, seed=4)
    stereo, _ = audio.sound_from_wav(wav_bytes(np.stack([samples, 0.5 * samples], axis=1), rate=48000))
    part = audio.without_ends(stereo, 0.25)
    assert part.values.shape == (2, stereo.values.shape[-1] - 24000)


def test_a_kept_sound_reads_back_with_the_samples_it_was_kept_with():
    """A later take of a check reads an earlier take's kept sound (the hoarseness
    index joins the held vowel to the reading, 2026-12-01)."""
    import io

    import soundfile as sf

    wav = wav_bytes(vowel(seconds=1.0))
    kept = audio.sound_from_flac(audio.flac_from_wav(wav))
    original, _facts = audio.sound_from_wav(wav)
    assert kept.sampling_frequency == original.sampling_frequency
    assert np.array_equal(kept.values, original.values)
    with pytest.raises(audio.AudioError):
        audio.sound_from_flac(b"not a sound")
    assert sf.info(io.BytesIO(audio.flac_from_wav(wav))).format == "FLAC"
