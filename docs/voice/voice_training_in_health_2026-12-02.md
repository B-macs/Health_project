# The voice training in Health (2026-12-02)

The owner, of the voice app's Training tab: *"it is actual training, currently we only have the
recording part added"*. The plan of that day (eight questions, each with a recommendation) and his
answers: *"All else is as recommended, I do have the pulmo train"*, and to the storage question,
*"Im limited to only one Supabase table so I cant create another"*.

## What came over

- **The 10-day plan** of the voice app (B-macs/health-voice-training, `ui/training_plan.py` at
  5a7d0c8): each day the voice check, then 2 to 4 timed cards: a release, the day's easy-voice or
  carryover work, and a cool-down. French sounds on days 6 to 10, one a day (R, nasal vowels,
  rounded vowels, consonants, melody); the Pulmo-Train on days 6, 8 and 9; days 1 to 3 the
  shortest and with no device. The day budgets are the voice app's own (8 to 13 minutes on its
  15-minute cap, its recording counted at 2 minutes).
- **All 43 cards** (`services/voice/training_content.py`): 21 in the plan, 22 in a library. Each
  card is four steps, a text to read when it has one, and one countdown. Each records its goal and
  its reason (from the voice app's catalogue), as every exercise in this repo does, and neither is
  shown.
- **The day rules**: a day counts when its check and every card are done on one date, a date after
  the day before counted (the next day opens tomorrow). A day left half done starts again from
  the check; a missed date costs nothing.
- **"Is your voice worse today?"** before day 1 only; "worse" asks again the next day.
- **The VHI-10** (Rosen et al. 2004) before day 1 and after day 10; both totals on the Voice page.

## What changed, and why

| Change | Why |
|---|---|
| The German practice texts are English (the voice app's own English paragraph, and its English easy-onset text it never used); French cards keep French | German is set aside (2026-12-01); learn the easy voice where it comes easier, then carry it into French (his answer 3) |
| Health's voice check is the day's recording, and it comes first | Practice must not warm up the voice the check measures |
| A day's check counts with every take its language asks for, a French check's pronunciation and melody takes included | The plan's French days practise the very sounds those takes measure |
| Day 1 waits until his own range is set (5 check days in each language), and the library opens with day 1 | With a check every training day, a plan started at once would make the whole ten days his range (his answer 1) |
| A skipped card is stored as a skip; it still moves the day on | The voice app stored a skip as done |
| No back-pain or dizziness lines; position stated on every card; plain words for "phonate", "/v/" and the like; plain groups for the categories | Key Rule 24, the screen-text rules, and his word that the lightheadedness caution is not true for him |
| "Tongue Home Base" mouths its syllables silently instead of whispering them | Every other card says not to whisper |
| The day turns at his midnight; a recording after a finished day counts for nothing; the VHI-10 after day 10 always comes due | Three faults of the voice app (from reading its code) |
| Day 10's melody card reads its own question, then the same words as an answer: "Le magasin ouvre à midi ?" (content `voice_training_v2`) | The voice app's pair is the question and answer the French check records, so the check's melody figures would have read practice of those two sentences. His word, the same day: *"Give the melody card a different pair"* |
| The library's two ladder drills take their own words: "vie → vu · mi → mu · lit → lu · dé → deux · blé → bleu" and "beau · mot · chaud — nez · les · chez — vélo · bébé · nouveau" (content `voice_training_v3`) | They held the ladder's test words, which the French check records: the "si → su", fée and ces, and peau, thé, faux and quai. His answer: *"Yes, change them"* |

**Left out** (his answer 8): XP, streak and freeze (two of them never connected), the results
screen of placeholders, the four pictures every card shared, the 10-slider check-in and the
YouTube follow-along tag (both stored there, never read).

**The French grade ladder** (built the same day: `docs/voice/french_ladder_in_health_2026-12-02.md`)
opens after the plan (his answer 6): its pass lines were set without a real voice, so his five
French range days are compared with them before it opens. Its measured grades read the French
check's own takes.

## Where it lives

- Engine: `services/voice_training.py` (where he stands and the saves), `GET /api/voice/training`,
  `POST /api/voice/training/cards`, `/readiness`, `/vhi10`. Each entry carries the id the phone
  minted, so an entry sent twice is stored once.
- Storage: **one config row**, `voice_training_block_1`, a JSON record; no new table (his word).
  About 200 characters a card; ten days are well inside the 200,000 a config value holds.
- **Not training load** (his answer 4): no training session is written, so strain, the load
  ratio, the logged days and the week strip never see it.
- Phone: `app/src/screens/VoiceTraining.tsx` (the tile and the page), `VoiceCard.tsx` (a card,
  with the session's own countdown, ticks and end bell), `VoiceVhi10.tsx`,
  `app/src/lib/voiceTraining.ts`. A card sent and not yet confirmed shows as done at once, and so
  does the day's check once every take of it is recorded on the phone; only the engine counts a
  day.

## Practice never rehearses the check

No card shares three words in a row with a sentence the check records (the two readings, the
French question and answer), or has him say one of the French check's eight words or its "i"
to "u" example, in its text or its steps (`tests/test_voice_training.py`). Day 10's melody card first read the
check's own question and answer, the voice app's pair; it now reads its own (the table above).
The new pair is the same words twice, so only the melody changes, and every sound of it is
voiced, so the melody is heard unbroken.

The library's two French ladder drills held the ladder's test words, which the check records:
"Lips Round, Tongue Stays" the check's "si → su", fée and ces, and "Pure Vowels, No Glide" peau,
thé, faux and quai, with the check's sounds inside "café" and "côté" as well. They take their own
words now, with the same sounds and none of the check's syllables, so the ladder, once built,
will test the skill on words he has not practised.
