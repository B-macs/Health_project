# The voice check in Health: the recorder and the take's path, 2026-11-30

The voice check is now part of the Health phone app. It records four short takes, sends each one to the engine at once, and stores the take's measures together with its sound. This note says what was built, what was measured on the way, what the owner must check on his phone, and what is still open.

Why it was built is in `voice_check_design_2026-11-30.md` (the review of the voice app's measurements). That note's section 6 lists what a recorder must do; this note is that recorder.

**Status: live since 2026-12-01 (engine revision 66 (`health-engine-00066-ttr`, from c8608e8) and Worker f2210565); the owner's first check on the iPhone followed the same day.** The engine must not start with the table `voice_takes` registered while Supabase does not have it, so the owner pasted `scripts/migrate_2026-11-30_voice_takes.sql` into the Supabase SQL editor first.

**What his first recordings showed and changed is in `voice_check_first_recordings_2026-12-01.md`:** the analysis is `voice_check_v2` (a tap or a rustle no longer decides what counts as voice or as the room, and a quiet voice is not refused), and the reading is in English or in French, one language per check in turns, in place of German. Where this note names the German text, read that note.

## 1. What a voice check is

Four takes, in this order (`services/voice/check_content.py`). Since 2026-12-01 the two reading takes are in English on one check day and in French on the next, and a French check has two more takes for pronunciation (`voice_check_first_recordings_2026-12-01.md`, section 7):

| Take | Length | What it gives |
| --- | --- | --- |
| The room | 3 s, stops by itself | The noise under the other takes; it also shows at once when the phone processes the sound |
| A held "aah" | 3.5 to 8 s | Clarity, harmonic share and lowest-tone dominance on a steady voice |
| The reading, everyday voice | 12 to 60 s | Level, speaking pitch, upper-tone share, clarity on voiced speech |
| The same reading, carried voice | 12 to 60 s | The same measures when the voice has to carry; the difference between the two readings is the point |

The reading is the first three sentences of the fable "The North Wind and the Sun": in English or in French since 2026-12-01 (one language per check, in turns), in German ("Nordwind und Sonne") before. The phone is held one hand span from the chin (thumb on the chin, little finger on the phone's bottom edge), so the distance is the same each time without a tape measure.

## 2. The path of one take

1. **The phone records** (`app/src/lib/recorder.ts`). It asks for the microphone with echo cancellation off. On iOS that takes Apple's voice-processing unit, and its automatic gain, out of the path. It reads the samples through an AudioWorklet and builds a 16-bit WAV itself: nothing is compressed and no sample is scaled. It refuses a headset or Bluetooth microphone by its name.
2. **The phone reports how it recorded**: what the browser says about the microphone track, the sample rate, the take's length by the clock, the app's version. The engine stores this with the take.
3. **The take goes through the outbox** with ids the phone mints (`app/src/lib/voice.ts`). A take that cannot be sent waits on the phone and is sent later, once.
4. **The engine judges it** (`services/voice_session.py`): usable, limited or rejected, with the reasons in plain words. The phone holds no rule.
   - Rejected: nothing is stored. The page asks for the take again at once, while the phone is still held at its distance.
   - Limited: stored, with a note. The owner keeps it or records it again.
   - A take is limited when the phone did not confirm that its voice processing was off, or when the take holds less sound than the clock says (lost samples).
5. **The sound is kept first, then the row.** The sound goes to the private Storage bucket `voice-audio` as FLAC (lossless, about half the size of the WAV). Then the take's row is written to `voice_takes`. A row without its sound cannot be stored.

A take recorded again in the same check is a new take with a new id. The newest take of a kind is the check's take; the older one stays stored.

## 3. What the page does (`app/src/screens/Voice.tsx`)

- Training has a third tile, "Voice check", on its own row under the two session tiles. It opens `/training/voice`.
- The page shows the distance, the list of the takes with where each stands, and the current take with its words. Which takes there are is the engine's list.
- A take whose answer has not come is listed as "Not checked yet", never as recorded. The page says "Saved on the phone" as soon as a try to send has failed, and goes on to the next take.
- An answer that comes late is taken up: a usable or limited take is listed; a rejected take brings the page back to it with the engine's reasons. A late answer never interrupts a running recording.
- A voice check is not training. It is in no training table, so strain, the load ratio and logged days never see it.

## 4. What was measured while building

| Question | Result |
| --- | --- |
| Does the engine's copy of the analysis give the voice app's numbers? | Yes: 0 differences on made-up takes and on the five saved sessions (`tests/test_voice_parity.py` holds the made-up values) |
| How long does the engine need for one take? | Under 1 s for a 15 s reading and 3.3 s for 60 s on the development PC; the first take of a run also imports the analysis (0.1 s there) |
| How much memory does one take need? | **700 MB at the peak for a 60 s reading, before a fix.** One step built a matrix of all frames (about 470 MB). It now reads the frames in batches, with the same numbers bit for bit: 390 MB at the peak for 60 s, 245 MB for 30 s, 175 MB for 15 s. The engine has 1 GiB. `tests/test_voice_memory.py` |
| How large is the stored sound? | FLAC: about 0.8 MB for 15 s of made-up reading. A check of about 70 s is about 3 MB as real speech. The free Storage holds 1 GB |

The largest part of the memory that is left is the cepstrum of the voiced sound (about 200 MB for 60 s). Splitting it would change the clarity values slightly, so it was left as it is. The engine refuses a take longer than 75 s (`services/voice/audio.MAX_TAKE_SECONDS`).

## 5. What the owner must check on his iPhone

These cannot be tested on the PC. The browser tests use Chromium's made-up microphone.

1. The microphone prompt appears in the Home Screen app, and a take records.
2. The first takes come back **usable**, not "Recorded, with a note". A note that says the phone did not confirm its voice processing was off means iOS reported the setting differently from what the recorder expects; the stored take then holds the phone's own report (`capture.track_settings`), which says how to read it.
3. No take says the phone lost part of it. If takes do, the recorder's worklet can post larger blocks (it posts each 128-sample block now).
4. The hand-span distance works with the reading text on the same screen.
5. A full check of four takes takes about 3 minutes.

Before any level is trusted across days: confirm there is no gain ramp in the first seconds of a take, and note which equalisation the plain audio unit still applies (design note, section 6).

## 6. Defaults taken, each the owner can change

| Question | Default built |
| --- | --- |
| Keep the raw sound? | Yes, FLAC, private bucket, no deletion |
| Is the breathiness estimate shown? | No. It is not in Health at all (the design note shows it cannot be tracked) |
| Where is the tile? | On its own row under the two session tiles |
| Does a check count as training? | No |
| How often, and when? | Not enforced. The page says to use the same room and the same time of day |
| A second check on one day? | Allowed ("Do another check"); a day counts once toward the five baseline days |

## 7. Not built yet

- The statistics screen. The functions exist (`services/voice/tracking_stats.py`: the owner's own noise band from five checks, the real-change test on period medians, the level slope). No screen reads them yet; five baseline checks come first.
- A card on Home.
- The voice app's training cards, its questionnaires and its French ladder. They stay in the voice app (B-macs/health-voice-training) until they move.
- A second copy of the sound. The daily backup copies the tables, so it holds every take's row (its measures). The sound in the bucket `voice-audio` has no second copy, and the bucket is in the same Supabase project as the tables.

## 8. How to re-run

```
python -m pytest tests/test_voice_check.py tests/test_voice_quiet_voice.py tests/test_voice_pronunciation.py tests/test_voice_memory.py tests/test_voice_parity.py tests/test_voice_audio.py tests/test_voice_session.py tests/api/test_api_voice.py
cd app && pnpm exec vitest run src/lib/recorder.test.ts src/lib/voice.test.ts src/screens/voice.test.tsx
cd app && pnpm exec playwright test voice.spec.ts --project chromium
python scripts/make_voice_fixture.py        # after a change to the takes' words: the mock engine's plan
```
