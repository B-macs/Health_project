"""Made-up vowels with KNOWN formants and pitch, for the pronunciation measures.

tests/voice_synth.py has no vocal tract: its voices are a harmonic series with
no formants to find. This adds one, after the voice app's own test
synthesiser (B-macs/health-voice-training, tests/formant_synth.py): an impulse
train (the glottal pulses) through a -6 dB/octave tilt, then five two-pole
resonators in a row whose centre frequencies follow a given track, then the
lips' radiation.

numpy only, so the tests also run in the engine's environment (the voice
app's version filters with scipy, which the engine does not carry). The
filters are written out as plain loops; a three-second vowel takes about half
a second to make.

Five formants are always given, because Praat's Burg tracker is asked for
five under the ceiling. With fewer it puts the spare one into the widest
valley of the spectrum, which on an "i" is between the first and the second
formant, and the second formant then reads far too low.

Nothing here is a recording.
"""
from __future__ import annotations

import math
from typing import Callable, Sequence

import numpy as np
import parselmouth

SR = 44100
BANDWIDTHS = (60.0, 90.0, 120.0, 150.0, 200.0)
HOP_SECONDS = 0.005

# Adult male reference vowels (Hz), the first five formants. French /i y u e o/ after
# the classic tables; the two off-glides are where an English "ay" and "oh" end.
I = (280, 2250, 3000, 3600, 4500)
Y = (260, 1800, 2100, 3300, 4500)
U = (300, 800, 2300, 3300, 4500)
E = (400, 2000, 2600, 3500, 4500)
EI_OFFGLIDE = (300, 2250, 2900, 3500, 4500)
O = (420, 850, 2400, 3300, 4500)
OU_OFFGLIDE = (330, 720, 2300, 3300, 4500)

Track = Callable[[float], Sequence[float]]


def steady(formants: Sequence[float]) -> Track:
    return lambda _t: formants


def glide(start: Sequence[float], end: Sequence[float], t0: float, t1: float) -> Track:
    """Hold `start` until t0, move in a straight line to `end` by t1, then hold."""
    def track(t: float) -> Sequence[float]:
        w = min(1.0, max(0.0, (t - t0) / (t1 - t0)))
        return [a + (b - a) * w for a, b in zip(start, end)]
    return track


def linear_f0(start_hz: float, end_hz: float) -> Callable[[np.ndarray], np.ndarray]:
    return lambda frac: start_hz + (end_hz - start_hz) * frac


def _one_pole(x: np.ndarray, pole: float) -> np.ndarray:
    """y[n] = x[n] + pole * y[n-1]."""
    out = np.empty_like(x)
    last = 0.0
    for n, value in enumerate(x.tolist()):
        last = value + pole * last
        out[n] = last
    return out


def _resonator(x: np.ndarray, centre_hz: Callable[[int], float], bandwidth_hz: float, hop: int) -> np.ndarray:
    """A two-pole resonator with unit gain at 0 Hz; its centre moves every `hop` samples."""
    out = np.empty_like(x)
    r = math.exp(-math.pi * bandwidth_hz / SR)
    a2 = r * r
    y1 = y2 = 0.0
    values = x.tolist()
    for start in range(0, len(values), hop):
        a1 = -2.0 * r * math.cos(2.0 * math.pi * centre_hz(start) / SR)
        gain = 1.0 + a1 + a2
        for n in range(start, min(start + hop, len(values))):
            y = gain * values[n] - a1 * y1 - a2 * y2
            y2, y1 = y1, y
            out[n] = y
    return out


def synth_vowel(
    formants: Track,
    seconds: float,
    f0: Callable[[np.ndarray], np.ndarray] | float = 115.0,
    breathiness: float = 0.0,
    seed: int = 0,
) -> np.ndarray:
    """One voiced stretch, its loudest sample at 0.5. `f0` is a constant or a
    function of the 0..1 fraction of the way through the stretch."""
    n = int(SR * seconds)
    frac = np.arange(n) / max(n - 1, 1)
    f0_track = f0(frac) if callable(f0) else np.full(n, float(f0))
    phase = np.cumsum(f0_track / SR)
    out = _one_pole(np.diff(np.floor(phase), prepend=0.0), 0.97)
    hop = int(HOP_SECONDS * SR)
    for k, bandwidth in enumerate(BANDWIDTHS):
        out = _resonator(out, lambda start, k=k: formants(start / SR)[k], bandwidth, hop)
    out = np.concatenate([[out[0]], out[1:] - 0.95 * out[:-1]])   # the lips' radiation
    out = out / np.max(np.abs(out)) * 0.5
    if breathiness > 0:
        spectrum = np.fft.rfft(np.random.default_rng(seed).standard_normal(n))
        spectrum[np.fft.rfftfreq(n, 1.0 / SR) < 1500.0] = 0.0
        hiss = np.fft.irfft(spectrum, n)
        out = (1 - breathiness) * out + breathiness * hiss / np.max(np.abs(hiss)) * 0.5
    # Short fades, so a stretch never starts or stops on a click.
    ramp = min(int(0.01 * SR), n // 2)
    out[:ramp] *= np.linspace(0.0, 1.0, ramp)
    out[n - ramp:] *= np.linspace(1.0, 0.0, ramp)
    return out


def silence(seconds: float) -> np.ndarray:
    return np.zeros(int(SR * seconds))


def room(samples: int, level_dbfs: float = -70.0, seed: int = 1) -> np.ndarray:
    """A steady room of `samples` samples at this level."""
    noise = np.random.default_rng(seed).standard_normal(samples)
    return noise / np.sqrt(np.mean(noise ** 2)) * 10 ** (level_dbfs / 20.0)


def join(*pieces: np.ndarray, room_dbfs: float | None = -70.0) -> np.ndarray:
    """The pieces end to end, over a quiet room (None: digital silence between them)."""
    samples = np.concatenate(pieces)
    return samples if room_dbfs is None else samples + room(samples.size, room_dbfs)


def to_sound(*pieces: np.ndarray, room_dbfs: float | None = -70.0) -> parselmouth.Sound:
    return parselmouth.Sound(join(*pieces, room_dbfs=room_dbfs), sampling_frequency=SR)
