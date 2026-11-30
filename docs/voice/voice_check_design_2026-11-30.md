> **Where this note comes from.** It was written in the voice app's repository (B-macs/health-voice-training, branch voice-check-analysis, commit 4fe534f) and is kept here unchanged below this box. The code it describes now lives in Health: read `analysis/voice_check.py` as `services/voice/voice_check.py`, `analysis/tracking_stats.py` as `services/voice/tracking_stats.py`, `analysis/take_table.py` as `services/voice/take_table.py` and `analysis/indices.py` as the voice app's own file (Health carries only its hoarseness index, `services/voice/avqi.py`). The two scripts and the reference database stay in the voice app's repository. `tests/test_voice_parity.py` holds the values that code gave, so the two copies cannot drift unseen. The recorder that section 6 asks for is built: `voice_check_in_health_2026-11-30.md` in this folder says what it does and what is still open.

# Voice check: better input data and better statistics, 2026-11-30

The two scores this app tracks cannot show a voice changing. Their noise is larger than a real change, and they leave out level, speaking pitch and carrying power. This note records what was measured, what was built to fix the statistics, and what the recorder must do to fix the input data.

Built now, with no change to the live app: `analysis/voice_check.py`, `analysis/tracking_stats.py`, `analysis/take_table.py`, two scripts and their tests. Not built yet: the recorder, the raw-audio store and any screen. Those belong to the move into the Health phone app.

The owner's aim (2026-11-30): *"how to improve the stats and the input data, so that we have a better understanding to work off later."*

## 1. What was measured

Three sources were used.

- **Five hand-saved sessions** of July 2026 (a held vowel and a German reading each, three of them on one day). They are the only raw audio that exists: the app stores none. They were run through the current pipeline (`voice_quality_v2_reference_parity`). Per-recording values stay out of this repository; only summaries are given here.
- **The Saarbruecken Voice Database** (local copy): 259 healthy men and 46 men with hyperfunctional dysphonia.
- **Two literature checks** (section 8).

### 1.1 The scores move more than a real change

Over the five sessions the hoarseness index (AVQI) ranged over about 2 points, with a spread (SD) of 0.74. A change that a clinician notices is 0.95 points, and one that a patient notices is 1.36 (Hosokawa et al. 2024, as reported by Nylen et al. 2025). The breathiness estimate had the same spread, 0.75, against a decision line of 2.10.

### 1.2 Where the noise is

Each held vowel was cut into three windows.

| Measure | Spread inside one recording | Spread between sessions, one window | Between sessions, median of three windows |
| --- | --- | --- | --- |
| Clarity, CPPS (dB) | 0.39 | 0.71 | 0.72 |
| HNR (dB) | 0.75 | 1.28 | 1.15 |
| Lowest-tone dominance, H1-H2 (dB) | 0.85 | 3.10 | 3.06 |
| Pitch (Hz) | 1.1 | 7.4 | 7.4 |

The noise is between sessions, not inside a recording. The median of three windows is no steadier across sessions than one window. So more takes in one sitting do not help. Fixed conditions and more days do.

### 1.3 Level is the largest uncontrolled input

The reading was recorded at levels about 15 dB apart between sessions. The session with the loudest reading scored 1.3 points better on the index than the other four. Smoothed cepstral peak prominence rises about 2.2 dB for each 10 dB of voice level (Brockmann-Bauser et al. 2021), which predicts a shift of about that size. `analysis/indices.py` scales every sound to 70 dB before it measures. That removes the level and leaves its effect in the scores, and no stored field says how loud a take was.

### 1.4 The speech sample was too short and held pauses

The first protocol analyses one contiguous 3 s window of the reading, with its pauses and unvoiced consonants. The reference protocol joins the voiced parts. With voiced-only speech:

| Measure | 3 s window | Voiced-only speech |
| --- | --- | --- |
| Hoarseness index, spread over the four sessions of similar level | 0.27 | 0.15 |
| Hoarseness index, spread over all five | 0.74 | 0.60 |
| Speech clarity (CPPS), spread over all five | 1.05 dB | 0.70 dB |

The July readings hold only 4 to 6 s of voice. The index needs far more speech than that for a stable value (Nylen et al. 2025).

### 1.5 The breathiness estimate is not stable enough to track

- The model's starting value is 2.31 on its 0-10 scale. Its own decision line is 2.10. A voice at the training set's average on every input is already over the line.
- One input decides the result. `gne_max` moved 0.092 between sessions; the mean of the same GNE matrix moved 0.015. The between-speaker spread in the training set is 0.071.
- On one session the estimate moved by more than a point, depending only on which slice of the reading went in.

This is the likely reason for "breathy in 9 of 10 sessions" against an examination that found efficient closure (decision log, open items). It is a property of the model and the recording chain. It does not settle what the voice does.

### 1.6 The saved recordings were processed

In all five sessions the pauses are digital silence. A raw microphone never records that: room and microphone noise sit far above. The device or the recording app gated the sound, so the level and the spectrum of those files are not the voice's own. `voice_check.judge_take` now marks such a take.

### 1.7 Which measures repeat

Two halves of one held vowel, for the 183 men of the database whose vowel is long enough (`scripts/measure_repeatability.py`). Agreement is the intraclass correlation of the two halves: 1.00 means the halves always agree.

| Measure | Agreement | Noise SD |
| --- | --- | --- |
| Pitch | 1.00 | 0.94 Hz |
| Lowest-tone dominance (H1-H2) | 0.95 | 0.75 dB |
| Upper-tone share (2-4 kHz) | 0.90 | 1.54 dB |
| HNR | 0.89 | 1.46 dB |
| Clarity (CPPS) | 0.89 | 0.88 dB |
| Alpha ratio | 0.88 | 1.42 dB |
| Level | 0.73 | 1.47 dB |

With the app's own functions on the same vowels (the five slipped pairs of 1.8 left out), jitter agreed at 0.66 and shimmer at 0.79. A half is about 0.6 s, so every figure is a floor: a 3 s vowel agrees better. The halves share the microphone and the minute, so this is the noise of the measure. The noise between days is larger (1.2).

### 1.8 The pitch tracker slips an octave

In 5 of 186 recordings the two-pass range of `analysis_range` put one half of a vowel an octave from the other half. Every measure that depends on pitch then goes wrong with it. Those five pairs alone took the agreement of H1-H2 from 0.98 to 0.77. An earlier reading of this work blamed the H1-H2 method; that was wrong, and the method is kept.

`voice_check.voiced_frames` has three guards:

1. When the speaker's usual pitch is known, the tracker looks only between 0.60 and 1.90 times that pitch. Half and double are out of reach.
2. With no earlier pitch, a take tracked an octave low gives itself away: its "first harmonic" holds almost no energy, so H1-H2 reads about -40 dB where a voice reads 0 to +6 dB. Below -20 dB the take is tracked again one octave up.
3. A frame more than 9 semitones from the take's own median is dropped, and the share dropped is stored.

`tracking_stats.expected_pitch` gives the usual pitch and leaves out earlier takes that sit an octave off.

## 2. The voice check

A voice check is a short set of takes. Each take is measured and judged alone.

| Take | What it gives |
| --- | --- |
| `room` (2 s of silence) | The room's level, used as the noise under the other takes |
| `vowel` (held "a") | Level, pitch, clarity, HNR, upper-tone share, lowest-tone dominance |
| `reading` (everyday voice, 20 s or more) | Level, speaking pitch and its movement, upper-tone share, clarity |
| `reading_carried` (the same text, carried voice) | The same, at a second level |

`session_summary` compares the two readings of one check: the gain in level, the rise in pitch, the change in upper tones and in clarity. Both readings share the phone, the room and the minute, so these differences are the voice's own.

**Level** is in dB re digital full scale over the voiced part. It is not a sound pressure level. A change in it is a change in dB only when the chain is fixed: the same phone, the same distance, voice processing off, no automatic gain (Baker & Miles 2025 found uncalibrated phones linear against a sound level meter).

**Upper-tone share** is the energy at 2-4 kHz against the energy below 2 kHz, over the voiced frames. In noise, understanding follows level and a flatter spectrum, and a higher pitch does not help (Lu & Cooke 2009). The share follows loudness, so it is read against level.

**The hoarseness index** is kept as a secondary number. `avqi_balanced` gives the formula the input it was fitted on: 3 s of vowel joined to 3 s of voiced speech. A longer reading gives more chunks, and their mean is reported.

Nothing in `voice_check.py` carries a norm, a cutoff, a score or a flag.

## 3. Quality of a take

`judge_take` returns usable, limited or rejected, with the reasons in plain words. A rejected take is asked for again and never stored as a measurement. A limited take is stored and kept out of the comparable trend.

| Check | Rejected | Limited |
| --- | --- | --- |
| Voice in a held vowel | under 1.5 s | under 3 s |
| Voice in a reading | under 3 s | under 8 s |
| Voice above room noise | under 20 dB | under 30 dB |
| Clipped samples | over 2% | over 0.1% |
| Level | under -50 dBFS | |
| Pauses at digital silence | | marked as processed |
| Pitch frames dropped as slips | | over 10% |

These lines are starting values. Each verdict stores `voice_check_qc_v1`.

## 4. The take table

`analysis/take_table.py` builds one row per take: its raw measures, its quality verdict, the conditions it was recorded under and the versions of the code that read it. Unknown conditions are stored as not known. A row holds no score and no audio.

Sessions, days and trends are worked out from the rows. With the raw audio kept beside the table, a later analysis version can read every take again and write new rows beside the old ones. Today nothing stored can be read again, which is why only five hand-saved sessions could be studied.

`scripts/analyse_takes.py` builds the table for a folder of saved files from a manifest.

## 5. Statistics

`analysis/tracking_stats.py`:

- **Noise band.** The spread of a measure over the speaker's own baseline checks. It is trusted from five checks on different days.
- **Real change.** Two periods are compared by their medians, so one odd day cannot make a change. The difference must pass `1.2533 x t x SD x sqrt(1/n_baseline + 1/n_later)`. The t value has `n_baseline - 1` degrees of freedom: with five baseline checks it is 2.776, not 1.96.
- **Level slope.** How much a measure rises per dB of level, from each check's two readings; the median over checks. It needs three checks with a level step of 3 dB or more. No published slope is used as a stand-in.
- **Level-adjusted value.** The measure at the speaker's reference level.
- **Period medians.** One value per week or month; a day with retries counts once.

On the five July sessions the first, rough noise bands say a later period of five checks must differ by about 1.5 dB in clarity and about 1.3 points on the hoarseness index before the difference is real. Those sessions were not recorded under fixed conditions, so a controlled baseline should give narrower bands.

## 6. What the recorder must do (not built)

The Streamlit recorder cannot give a fixed chain. The recorder planned for the Health phone app can.

1. **Phone voice processing off.** WebKit turns Apple's voice-processing unit on by default; it carries automatic gain. `echoCancellation: false` selects the plain unit (WebKit bug 179411). `autoGainControl` and `noiseSuppression` are not implemented in WebKit. Reports differ between iOS versions, so the recorder must read `track.getSettings()` and store the result with each take.
2. **Lossless audio.** PCM through an AudioWorklet, or `audio/mp4;codecs=pcm` through MediaRecorder (Safari 26 release notes). Read the real sample rate and check the sample count against the clock.
3. **No Bluetooth.** It changes the sample rate and the microphone.
4. **A fixed distance**, set the same way each time. A 10% error in distance is about 0.8 dB.
5. **A room take first.** The quality check needs it, and it shows at once when the sound is being processed.
6. **The same time of day**, not just after waking. Voices read worse in the morning (Pierce et al. 2021).
7. **Keep the raw audio**, in a private store, never in this repository.

To confirm on the owner's phone before any level is trusted: that processing is off, that there is no gain ramp in the first seconds, and what equalisation the plain unit still applies.

## 7. What did not change

- `analyze_single_parameters`, `compute_avqi`, `compute_abi`, the capture protocol, the norms and the Voice Quality score. `tests/test_regression_snapshot.py` is untouched and passes.
- `PROTOCOL_VERSION`, `QUALITY_RULESET_VERSION` and `VOICE_QUALITY_SCORING_VERSION`.
- The new code has its own versions, `voice_check_v1` and `voice_check_qc_v1`, and its own snapshot, `tests/snapshots/voice_check.json`.

## 8. Sources and how each was read

| Source | Used for | How it was read |
| --- | --- | --- |
| Brockmann-Bauser et al. 2021, *J Voice*, PMC7295673 | Clarity rises with voice level | Full text by a research check; the paper and its design confirmed by a second search; the slope figure not re-confirmed |
| Nylen et al. 2025, *Front Digit Health*, PMC12682815 | Speech length for the index; the 0.95 and 1.36 change figures (from Hosokawa et al. 2024) | Confirmed by a second search |
| Lu & Cooke 2009, *Speech Commun* 51:1253 | Level and spectral tilt, not pitch, carry speech in noise | PDF by a research check |
| Baker & Miles 2025, *AJSLP*, PMID 40580502 | Uncalibrated phones are linear in level | Abstract |
| Nawka et al. 1997, *J Voice*, PMID 9422276 | The 3-4 kHz region in trained male voices | Abstract |
| Pierce et al. 2021, *JSLHR*, PMID 34269598 | Time of day | Abstract |
| Kratochwill et al. 2010, What Works Clearinghouse | Five points per phase | PDF by a research check |
| WebKit bug 179411; Safari 26.0 release notes | Voice processing and lossless recording on iOS | Confirmed by a second search |

Not confirmed, and not relied on: a test-retest study that gives a minimal detectable change of 0.78 for the index in healthy adults (a research check named it; a second search did not find it).

## 9. Open, for the owner

1. Where the raw audio is kept, and for how long.
2. How often a voice check runs, and at which time of day.
3. Whether the breathiness estimate leaves the screen. This note only shows that it cannot be tracked.
4. The questions to score against the new data: `docs/voice_questions.md` is a draft.

## 10. How to re-run

```
python scripts/measure_repeatability.py --data-root <folder with the database>
python scripts/analyse_takes.py recordings/voice_check/manifest.json
pytest tests/test_voice_check.py tests/test_tracking_stats.py tests/test_take_table.py tests/test_voice_check_snapshot.py
```
