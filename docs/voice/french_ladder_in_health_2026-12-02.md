# The French grade ladder in Health (2026-12-02)

The owner: *"Start on the French grade ladder. Do you think the program will be smart enough to
ear the difference ?"* Asked three questions, each with a recommendation, he answered *"Yes, all
three"*. Earlier the same day (his answer 6 to the training plan): the ladder comes after the
10-day plan, its pass lines first compared with his five French range days.

## Can the app hear the difference?

Partly, and the ladder is built around which part.

| Grade | What is judged | Can a phone recording show it? |
|---|---|---|
| 1 Home base | where the tongue tip rests | No: his own answer |
| 2 Lips round, tongue stays | the "u" keeps the "i"'s second resonance (tongue forward) and loses some (lips round) | Yes for the big mistake: on made-up vowels a French "u" reads about 0.80, an English "oo" with the tongue back about 0.36, the line is 0.70. Many English accents say "oo" with the tongue forward, near the line: the contrast decides it on his voice |
| 3 Pure vowels | how far a vowel moves from its start to its end | Yes: held vowels barely move, English "oh-oo" and "ay-ee" about one Bark, the line 0.6, the middle of eight words |
| 4 Return to base | the tip drops back after t, d, n, l, s | No: his own answer |
| 5 Nasal vowels forward | where a nasal vowel sits | No: his own answer |
| 6 Light R | the R's friction, the tip down | No: his own answer |
| 7 Melody from the anchor | the question rises, the answer settles, both start from the "mm-hmm" | Yes: pitch is the most reliable thing measured |
| 8 Carryover | French keeps English's voice quality and pitch, same paragraph, same day | Pitch, yes; the quality line (0.5 dB) is about its own day-to-day noise, so expect to adjust it once there are data |

The lines are the voice app's starting values from textbook acoustics, never run on a real voice.
When this was written no French check existed in the store (only the four German takes of
2026-12-01), so nothing had been measured on his French yet.

## His three answers

1. **Grades 2, 3 and 7 are judged on his French check's own takes** (the "i" to "u", the eight
   words, the "mm-hmm", the question, the answer), with the check's own "Did your throat stay
   easy?" as the ease answer. No extra recording; the practice cards never say the check's words.
   A measured grade moves only on French check days, on the day's first complete French check.
2. **A one-off contrast when the ladder opens**: the glide and eight words said his English way,
   then his French way (English: "see → sue", and "Poe · Tay · foe · Kay · toe · Fay · sew · say",
   the same first consonants as the check's French words). A grade whose English take passes the
   line, or whose French take does not, is one the app cannot tell apart on his voice: it becomes
   his own answer, read on the practice drill's own words. The contrast is frozen on the day it is
   finished (a take of it on a later day is refused), so a grade's test never changes once the
   climb began.
3. **Grade 8 is its own test**: the practice paragraph in French, then in English, the same day,
   with its own throat answer. The check never holds both languages on one day.

## The rules (the voice app's, kept)

- a grade needs three passing tests on different days; the days need not follow each other;
- one test a day, whatever the grade;
- a grade never goes down;
- a test passes only when every line holds and the throat was "easy", and on a grade of his own
  answer only with "yes" to its question ("partly" is an honest not yet);
- a take the app cannot read is not a test.

Everything is worked out again from what is stored at every read, so a throat answer given later
about a check counts on that check's day.

## When it opens

After the 10-day plan: once the plan is complete (the VHI-10 after day 10 kept). His five French
range days come before day 1, so the lines are compared with them before the ladder opens; a line
changed then changes `LADDER_VERSION`, which every stored entry names.

## Where it lives

- Engine: `services/voice/ladder_content.py` (the grades, the lines, the contrast and grade 8
  takes), `services/voice_ladder.py` (where he stands, the climb, the saves). The ladder's
  recordings are judged by the check's own path (`voice_session.analyse_take`, pulled out of
  `submit_take` for this) and kept in the ladder's record, their sounds under `ladder/` in the
  voice bucket: never as check takes, so the check's own rules never see them.
- Storage: **one more config row**, `voice_french_ladder` (no new table, his word).
- API: `GET /api/voice/training` carries `ladder`; `GET /api/voice/ladder/recording?test=`
  (contrast, carryover) in the check's own shape; `POST /api/voice/ladder/takes`, `/answers`
  (grade 8's throat answer), `/attempts` (his own answer).
- Phone: the ladder's section on the voice training page and the test of a grade of his own
  answer (`app/src/screens/VoiceLadder.tsx`); its two recordings on the check's own page
  (`Voice.tsx` takes a source); `app/src/lib/voiceLadder.ts`. A result is shown in words, one line
  for each thing a test looked at, never a figure.
- Not training load: no training session is written.

## Tests

`tests/test_voice_ladder.py`, `tests/api/test_api_voice_ladder.py` (the contrast through the real
analysis on made-up sounds: an English "oo" with the tongue back against a French "u", gliding
English vowels against held French ones), `tests/test_voice_fixture.py`,
`app/src/lib/voiceLadder.test.ts`, `app/src/screens/voice_ladder.test.tsx`,
`app/e2e/voice_ladder.spec.ts`.
