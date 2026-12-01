# normalize_sound and concatenate are taken from B-macs/health-voice-training@4fe534f
# (analysis/audio_io.py), unchanged. The rest of this file is new: the voice app decoded
# compressed browser audio with ffmpeg; the phone app sends uncompressed sound.
"""Sound in and out of the voice check: read a WAV, keep it lossless.

THE PHONE SENDS A WAV. The recorder writes 16-bit PCM itself from the
microphone's samples, with the phone's voice processing off, so nothing lossy
sits between the voice and the analysis. A compressed take changes the
measures: MP3 at 32 to 128 kbit/s kept pitch but moved HNR, H1-H2, clarity
and shimmer (Cavalcanti et al. 2023, as read by a research check on
2026-11-30). So this module refuses anything that is not PCM, and no
transcoder is in the engine image.

THE TAKE IS KEPT AS FLAC. FLAC is lossless: the stored file decodes to the
same samples the phone sent, at about half the size of the WAV. The raw audio
is the one thing no later analysis can do without (the voice app kept none,
which is why only five hand-saved sessions could be studied).

`prepare` in voice_check.py brings every sound to TARGET_SR and mono before
it is measured, and never scales it: level must survive.
"""
from __future__ import annotations

import io

import numpy as np
import parselmouth
from parselmouth.praat import call

TARGET_SR = 44100
MAX_TAKE_SECONDS = 75.0
"""A take longer than this is refused before it is decoded. The phone ends a
reading by itself at 60 s (check_content.py), and a reading takes about
half a minute. The limit guards the engine's memory: measured 2026-11-30, the
analysis of a 60 s reading needs about 280 MB over the engine's own, and the
need grows with the length (the cepstrum of the voiced sound is the largest
part); the engine has 1 GiB."""


class AudioError(ValueError):
    """The bytes are not a sound this module accepts. The message is plain
    words for the screen."""


def _to_parselmouth_sound(samples: np.ndarray, sr: int) -> parselmouth.Sound:
    if samples.ndim == 1:
        data = samples[np.newaxis, :]
    else:
        # soundfile returns (n_frames, n_channels); parselmouth wants (n_channels, n_frames)
        data = samples.T
    return parselmouth.Sound(data.astype(np.float64), sampling_frequency=sr)


def normalize_sound(sound: parselmouth.Sound) -> parselmouth.Sound:
    """Ensure mono + TARGET_SR, regardless of the source's original format."""
    if sound.n_channels > 1:
        sound = call(sound, "Convert to mono")
    if abs(sound.sampling_frequency - TARGET_SR) > 1e-6:
        sound = call(sound, "Resample", TARGET_SR, 50)
    return sound


def concatenate(*sounds: parselmouth.Sound) -> parselmouth.Sound:
    """Concatenate normalized sounds end-to-end (used to build the AVQI sample)."""
    normalized = [normalize_sound(s) for s in sounds]
    return call(normalized, "Concatenate")


# DETERMINISTIC: the sound without its first and last `seconds`; a sound too short for that comes back whole.
def without_ends(sound: parselmouth.Sound, seconds: float) -> parselmouth.Sound:
    """The same samples with `seconds` cut off each end, at the sound's own
    rate and level. A sound shorter than four times `seconds` is returned as
    it is: what is left would be less than half of it."""
    values = np.asarray(sound.values, dtype=np.float64)
    n = int(round(seconds * float(sound.sampling_frequency)))
    if n <= 0 or values.shape[-1] < 4 * n:
        return sound
    return parselmouth.Sound(values[..., n:-n].copy(), sampling_frequency=float(sound.sampling_frequency))


# DETERMINISTIC: a PCM WAV as a sound with what the file says about itself; raises AudioError otherwise.
def sound_from_wav(data: bytes) -> tuple[parselmouth.Sound, dict]:
    """Decode an uncompressed WAV. Returns the sound exactly as recorded (its
    own sample rate and channels) and the file's own facts for the take row."""
    import soundfile as sf

    try:
        info = sf.info(io.BytesIO(data))
    except Exception:
        raise AudioError("the recording could not be read as a sound file") from None
    if info.format != "WAV" or not info.subtype.startswith("PCM_"):
        raise AudioError("the recording is not uncompressed sound")
    if info.frames <= 0:
        raise AudioError("the recording is empty")
    if info.frames / info.samplerate > MAX_TAKE_SECONDS:
        raise AudioError("the recording is too long")
    samples, rate = sf.read(io.BytesIO(data), dtype="float64", always_2d=False)
    facts = {
        "container": f"WAV {info.subtype}",
        "source_sample_rate_hz": int(rate),
        "channels": int(info.channels),
        "frames": int(info.frames),
    }
    return _to_parselmouth_sound(np.asarray(samples), int(rate)), facts


def sound_from_flac(data: bytes) -> parselmouth.Sound:
    """Decode a take's kept sound (FLAC, written by flac_from_wav), exactly as
    it was recorded: a later take of the same check reads an earlier one's
    sound this way (the hoarseness index joins the held vowel to the reading)."""
    import soundfile as sf

    try:
        samples, rate = sf.read(io.BytesIO(data), dtype="float64", always_2d=False)
    except Exception:
        raise AudioError("the kept sound could not be read") from None
    return _to_parselmouth_sound(np.asarray(samples), int(rate))


# DETERMINISTIC: the same samples as FLAC bytes; a round trip gives the WAV's samples back exactly.
def flac_from_wav(data: bytes) -> bytes:
    """Re-pack a PCM WAV as FLAC without touching a sample: same rate, same
    channels, same bit depth."""
    import soundfile as sf

    info = sf.info(io.BytesIO(data))
    subtype = info.subtype if info.subtype in ("PCM_16", "PCM_24") else "PCM_24"
    samples, rate = sf.read(io.BytesIO(data), dtype="int32", always_2d=True)
    out = io.BytesIO()
    sf.write(out, samples, rate, format="FLAC", subtype=subtype)
    return out.getvalue()
