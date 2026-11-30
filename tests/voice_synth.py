"""Made-up voices for the voice-check tests: every signal has a known answer.

Nothing here is a recording. A harmonic series with chosen amplitudes has a
known band ratio and a known first-to-second harmonic difference; a signal
scaled by two is 6.02 dB louder; a reading built from voiced stretches and
pauses holds a known number of voiced seconds. The tests ask whether the
code reads what is there, never what a voice should measure.

numpy only, so the tests run in the engine's environment too.
"""
from __future__ import annotations

import io

import numpy as np
import parselmouth

SR = 44100
ROOM_DBFS = -70.0


def synth_voice(dur_s: float, f0: float = 150.0, n_harmonics: int = 25,
                breathiness: float = 0.08, seed: int = 0) -> np.ndarray:
    """A harmonic series falling 6 dB per octave, mixed with hiss above
    1.5 kHz. Peak 0.5 before the hiss is mixed in."""
    rng = np.random.default_rng(seed)
    n = int(SR * dur_s)
    phase = 2 * np.pi * f0 * np.arange(n) / SR
    voice = sum((1.0 / k) * np.sin(k * phase) for k in range(1, n_harmonics))
    voice = voice / np.max(np.abs(voice)) * 0.5
    if breathiness <= 0:
        return voice
    spectrum = np.fft.rfft(rng.standard_normal(n))
    spectrum[np.fft.rfftfreq(n, 1.0 / SR) < 1500.0] = 0.0
    hiss = np.fft.irfft(spectrum, n)
    hiss = hiss / np.max(np.abs(hiss)) * 0.5
    return (1 - breathiness) * voice + breathiness * hiss


def harmonics(f0: float, amplitudes: dict[int, float], seconds: float, *, vibrato: float = 0.0) -> np.ndarray:
    """A harmonic series with a stated amplitude per harmonic number.
    `vibrato` moves the pitch by that fraction, five times a second."""
    t = np.arange(int(seconds * SR)) / SR
    phase = 2 * np.pi * f0 * t
    if vibrato:
        phase = phase - (vibrato * f0 / 5.0) * np.cos(2 * np.pi * 5.0 * t)
    signal = sum(a * np.sin(k * phase) for k, a in amplitudes.items())
    return 0.2 * signal / np.max(np.abs(signal))


def room(seconds: float, seed: int = 1, level_dbfs: float = ROOM_DBFS) -> np.ndarray:
    noise = np.random.default_rng(seed).standard_normal(int(seconds * SR))
    return noise / np.sqrt(np.mean(noise ** 2)) * 10 ** (level_dbfs / 20.0)


def vowel(seconds: float = 4.0, f0: float = 150.0, seed: int = 3) -> np.ndarray:
    """A held vowel with a quiet room under it and a short lead-in and tail."""
    pad = np.zeros(int(0.4 * SR))
    signal = np.concatenate([pad, 0.3 * synth_voice(seconds, f0=f0, seed=seed), pad])
    return signal + room(signal.size / SR, seed=seed + 100)


def reading(stretches=(1.2, 0.9, 1.4, 1.1, 1.0, 1.3, 0.8, 1.2), pause: float = 0.35, seed: int = 5) -> tuple[np.ndarray, float]:
    """Voiced stretches at varying pitch with pauses between them, over a
    quiet room. Returns the samples and the voiced seconds put in."""
    pitches = (118.0, 131.0, 124.0, 140.0, 112.0, 128.0, 135.0, 121.0)
    parts = [np.zeros(int(0.5 * SR))]
    for seconds, f0 in zip(stretches, pitches):
        parts += [0.3 * synth_voice(seconds, f0=f0, seed=seed + int(f0)), np.zeros(int(pause * SR))]
    signal = np.concatenate(parts)
    return signal + room(signal.size / SR, seed=seed + 200), float(sum(stretches))


def sound(samples: np.ndarray, rate: int = SR) -> parselmouth.Sound:
    return parselmouth.Sound(np.asarray(samples, dtype=np.float64), sampling_frequency=rate)


def wav_bytes(samples: np.ndarray, rate: int = 48000, subtype: str = "PCM_16") -> bytes:
    """The samples as a WAV file, the form the phone sends a take in."""
    import soundfile as sf

    out = io.BytesIO()
    sf.write(out, np.asarray(samples, dtype=np.float64), rate, format="WAV", subtype=subtype)
    return out.getvalue()


def parity_takes() -> dict[str, np.ndarray]:
    """The fixed takes of tests/test_voice_parity.py. Changing a number here
    changes what the voice app's code was asked, so the stored values must be
    made again with that code (the test's docstring says how)."""
    pad = np.zeros(int(0.5 * SR))
    held = np.concatenate([pad, 0.3 * synth_voice(4.0, f0=150.0, breathiness=0.05, seed=31), pad])
    parts = [np.zeros(int(0.6 * SR))]
    for index, (seconds, f0) in enumerate(((1.5, 118.0), (1.7, 132.0), (1.4, 124.0), (1.8, 140.0),
                                           (1.6, 112.0), (1.5, 128.0), (1.7, 136.0), (1.6, 121.0))):
        parts += [0.3 * synth_voice(seconds, f0=f0, breathiness=0.05, seed=40 + index), np.zeros(int(0.35 * SR))]
    read = np.concatenate(parts)
    read = read + room(read.size / SR, seed=33, level_dbfs=-68.0)
    return {
        "room": room(2.0, seed=34, level_dbfs=-68.0),
        "vowel": held + room(held.size / SR, seed=32, level_dbfs=-68.0),
        "reading": read,
        "reading_carried": 1.8 * read,
    }
