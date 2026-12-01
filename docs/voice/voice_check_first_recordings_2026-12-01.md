# The first recordings from the phone, and what they changed, 2026-12-01

The owner recorded his first voice check on the iPhone on 2026-12-01. The capture worked as designed: all four takes reached the engine at the first try and were stored with their sound. The kept sound was then read again, and it showed four faults in how a take was measured and judged. All four fall on a quiet voice, which is the voice this check is for. The owner also asked for the reading in French and English in place of German. This note says what was found and what changed.

No recording's own value is in this note. The repository is public, so the faults are described in general words.

## 1. What worked on the phone

| Question | Result |
| --- | --- |
| Did every take arrive? | Yes, all four at the first try |
| How long did the engine need? | 2 to 8 s per take; the longest take was a long reading. No memory message, no restart |
| Did the Worker pass a large take on? | Yes. The largest request was 6.5 MB |
| Was the sound raw? | Yes. The phone reported `echoCancellation: false`, its own microphone and 48 kHz |
| Were samples lost? | No. Each take's length by the clock matched its samples |
| Is the kept sound whole? | Yes. Each FLAC reads back with the take's own number of samples. The check's four files are 2.6 MB together |

## 2. Four faults, found by reading the kept sound again

The kept sound is what made these visible. A stored number alone could not have shown any of them.

| Fault | Cause | Change |
| --- | --- | --- |
| **A tap counted as the loudest "voice".** The tap on Stop was recorded at the end of a reading, far over the loudest syllable. The take then counted about half of its voice and read its level about 2 dB too high. It was still judged usable. | Praat's pitch tracker calls a frame silent when it is about 30 dB under the loudest SAMPLE of the whole sound. One loud noise moves that line up, and the quiet syllables fall under it. | The line is measured from the loudest VOICED moment (`voice_check._track`, `PRAAT_SILENCE_THRESHOLD`). A take whose loudest sample is voice is tracked exactly as before. |
| **The taps were measured at all.** | A recording starts and ends with a tap on the phone. | The measures leave out the first and the last quarter second of a take (`voice_session.TAP_SECONDS`). The kept sound is the whole take. |
| **A rustle raised the room.** A noise in the last half second of the room take put its level about 3 dB over the room. Every other take is judged by its distance to the room. | The room's level was the mean of the room take. | The room's level is its steady level, the median of its 20 ms frames (`voice_check.room_noise_dbfs`). |
| **A quiet voice was close to being refused, and a quiet room to being called processed.** | Two quality lines were set on the voice app's recordings, which the browser had processed. The phone's raw capture sits much lower: an everyday voice reads only a few decibels over the "too quiet" line, and a quiet room within about one decibel of the "processed" line. A refused take is stored nowhere. | "Too quiet to measure" moves from -50 to -60 dBFS (`MIN_LEVEL_DBFS`). "Processed" moves from -85 to -90 dBFS (`PROCESSED_NOISE_FLOOR_DBFS`). Whether a quiet voice can be measured is decided by its distance to the room, as before. |

The analysis is now `voice_check_v2` and its quality rules `voice_check_qc_v2`. A take row also carries the loudest moment of its voice (`voiced_peak_dbfs`), so a later reader can see how far a noise stood over the voice.

**What stayed the same.** On the made-up takes of `tests/test_voice_parity.py`, every measure of the voice app's analysis keeps its number exactly. Only the room's figure moved (by 0.018 dB, the median against the mean on a steady room), and the voice-to-room figure read against it.

Tests: `tests/test_voice_quiet_voice.py` (a tap in the lead-in, between two words and at the very end; a knock that hides the whole voice; a quiet voice that must be stored; a rustle in the room; a gated room), `tests/api/test_api_voice.py` (the tap is kept in the sound and left out of the measures).

## 3. The reading is French and English

The owner, after his first check: *"I think I want to switch to French or English words as well. Rather than German, Because French is where the issue is ... as im still only learning german but speak french and english fluently I think it makes more sense to do them first."*

A reading in a language that is still being learned measures the reading. Its pauses and restarts belong to the language, not to the voice.

| | Before (content v1) | Now (content v2) |
| --- | --- | --- |
| Takes of a check | Room, vowel, German reading, German carried | Room, vowel, French reading, French carried, English reading, English carried |
| Length of a check | About 3 minutes | About 5 minutes |
| Text | "Nordwind und Sonne", first three sentences | The same fable, first three sentences: "La bise et le soleil" and "The North Wind and the Sun" |

- **A take's kind carries its language** (`reading_fr`, `reading_carried_en`). Whatever groups takes by their kind keeps the languages apart. How a take is measured is a second field, `measure_as`: one of the analysis's four tasks.
- **German is set aside, not removed.** Its two takes stay known (`check_content.RETIRED_TAKES`), so their stored rows keep their words. It comes back when he reads German as he reads the other two.
- **A check finished under the first content is not today's check.** The next recording starts a new check, with its own room and vowel. The five baseline days count only checks of the content a check has now.
- The phone shows the takes the engine lists. It names no take and holds no list.

## 4. What this means for the takes already stored

- The four takes of 2026-12-01 are rows of analysis `voice_check_v1` and content v1. They stay as they were stored. `tracking_stats` never compares takes across two analysis versions.
- Their kept sound was measured again by the new analysis, in memory, to check the fixes: the take with the tap then counts its whole voice. Nothing was written back. Writing new rows for old takes is a change to stored data and waits for the owner's word.

## 5. Open

1. The owner's check of the new form on his iPhone: six takes, the two texts, that each take comes back "Recorded".
2. His answers: French and English in every check, or one language per check; three sentences or two; when German comes back.
3. The voice-to-room line (30 dB for "usable"). With the steady room figure an everyday voice stands well clear of it. Watch it over the five baseline days before changing anything.
4. A tool that measures stored takes again with a newer analysis and stores the result beside the old row.
