"""The voice check's takes: WHAT is recorded, in which order, and the words for each.

Content only. This file measures nothing and stores nothing; services/
voice_session.py decides which take is next and what happens to a take, and
the phone's recorder (app/src/lib/recorder.ts) does the recording.

WHY THESE TAKES (docs/voice/voice_check_design_2026-11-30.md).

  room             The room's own level. Every other take is judged against
                   it, and a silent room that reads as digital silence shows
                   at once that the phone is processing the sound.
  vowel            A held "aah": pitch, clarity, upper tones and how far the
                   lowest tone dominates, on steady voice.
  a reading        Speech in the everyday voice, in the language of the
                   check. 20 seconds or more: a 3 s sample moved the
                   hoarseness index twice as much between sessions as voiced
                   speech of a full reading.
  the same reading The same text in a carried voice. Level, pitch and upper
  carried          tones are then read as differences between two takes that
                   share the phone, the room and the minute.

FRENCH AND ENGLISH FIRST, GERMAN LATER (the owner, 2026-12-01, after his
first check: "I think I want to switch to French or English words as well.
Rather than German, Because French is where the issue is ... as im still only
learning german but speak french and english fluently I think it makes more
sense to do them first"). A reading in a language that is still being learned
measures the reading: its pauses, its restarts and a held-back voice belong
to the language, not to the voice. His first German readings ran far over the
time a fluent reader takes. So a check reads the same fable in French, where
he says the issue is, or in English. German comes back when he reads it as he
reads the other two. Its two takes stay known (RETIRED_TAKES), so their
stored rows keep their meaning and a recording of them is still taken in.

ONE LANGUAGE PER CHECK, IN TURNS (the owner, the same day, asked whether both
languages go into every check: "One language per check and switch between
each 1 day english then one day French"; and of the length: "3 senteces is
ok"). A check is four takes again: the room, the vowel and the reading pair
of ONE language. Which language a day reads is decided in
services/voice_session.py (day_language): the one whose turn it is after the
last day with a complete check, English first. What it costs: each language
has a check every second check day, so its five baseline days take ten check
days; and French is compared with English across days, never inside one
check, so that comparison needs the middle of several checks of each.

A LANGUAGE IS NEVER POOLED WITH ANOTHER. A voice sits differently in each
language, so a French reading is compared with French readings only. The
take's KIND carries the language ("reading_fr"): whatever groups takes by
their kind keeps the languages apart without having to remember to. How a
take is MEASURED is a second field, `measure_as`: one of the four tasks the
analysis knows.

THE SAME FABLE IN EVERY LANGUAGE. "The North Wind and the Sun" is the
standard reading passage of phonetics, with a set text in each language. The
first three sentences are read: the same part of the story each time, about
half a minute for a fluent reader, and well over the 8 s of voice a usable
reading needs. Only the text being the SAME every time matters for a
comparison of one voice with itself.

PRONUNCIATION, ON FRENCH DAYS (the owner, 2026-12-01, asked whether the check
should measure only the voice or pronunciation too: "Add pronunciation";
then, asked about the melody test: "Yes, add melody"). A French check
records five more takes, after its readings:

  the "i" to "u"   One breath: a long "i" that becomes the French "u" by
                   rounding the lips. Shows whether the tongue stayed
                   forward (French) or pulled back (an English "oo").
  eight words      One-syllable words with the vowels of "peau" and "thé",
                   each after a voiceless consonant. Shows whether a vowel
                   holds one shape or glides as in English.
  "mm-hmm"         An easy hum of agreement: the speaker's own easy pitch,
                   the anchor of the two sentences after it. It stops by
                   itself after 3 seconds, as the room does.
  a question       "Tu viens avec nous demain matin ?", asked without
                   inversion: its end should rise.
  the answer       "Oui, je viens avec vous demain matin.": its end should
                   come down. Both sentences are read for where they start
                   against the "mm-hmm".

All five come from the voice app's French grade ladder (its grades 2, 3 and
7, with the ladder's own words and sentences), which measures four skills
from recordings and rates four others (where the tongue tip rests and how
it returns, the nasal vowels, the R) by the speaker's own answer, because a
phone recording cannot show them. Its fourth measured skill, French against
English, is read here from the two languages' readings across check days.
services/voice/pronunciation.py reads the five takes. Here they are
measurements, with no pass line: the ladder's grades stay in the ladder.
The ladder's test list has four words; the check asks for eight, four of
each vowel, because the figure is the middle of the words and more words
make it steadier. English has no such take: it is the owner's own language,
and the French readings are compared with the English ones.

Unlike the carried reading, these words DO say how: "round your lips",
"hold each vowel still", "let your voice rise at the end". The task is the
skill itself, so the instruction names it, as the ladder's test does. They
do NOT say where to start a sentence: where it starts against the "mm-hmm"
is the habit the melody takes measure.

ONE HELD VOWEL, NOT THREE. Measured on the owner's own recordings: the
median of three windows of a vowel was no steadier across sessions than one
window. The noise is between days, so a second and third vowel buy nothing.

NO MAXIMUM-DURATION TASK. The vowel's words say to stop before the air runs
out: a longest-possible vowel ends every repetition at low lung volume, which
the voice app's training removed on purpose.

THE WORDS DO NOT COACH. The carried reading asks for a listener far away and
says not to shout. It says nothing about pitch or consonants: the check
measures what the voice does when it carries, and a cue in the instruction
would be measured as if it were the voice.

THE DISTANCE IS SET BY THE OWNER'S OWN HAND, every take, because a change in
distance is a change in level: 10% further is about 0.8 dB quieter. A hand
span is the same length every day and needs no tool.
"""
from __future__ import annotations

# How a take is MEASURED: the four tasks, as voice_check.py names them. Written out here,
# not imported: that module imports Praat, and this file is read when the engine answers
# what a check asks for, long before a take arrives. tests/test_voice_session.py fails if
# the two lists differ.
TASK_ROOM = "room"
TASK_VOWEL = "vowel"
TASK_READING = "reading"
TASK_READING_CARRIED = "reading_carried"
TASK_GLIDE = "glide"
TASK_WORDS = "words"
TASK_HUM = "hum"
TASK_QUESTION = "question"
TASK_ANSWER = "answer"
TASKS = (TASK_ROOM, TASK_VOWEL, TASK_READING, TASK_READING_CARRIED, TASK_GLIDE, TASK_WORDS,
         TASK_HUM, TASK_QUESTION, TASK_ANSWER)

KIND_ROOM = "room"
KIND_VOWEL = "vowel"

CONTENT_VERSION = "voice_check_content_v5"
"""Bump when a take's task changes (its text, its length, its distance rule),
or what a check holds: takes recorded under two versions answer two different
tasks.

v2 (2026-12-01): a French and an English reading in place of the German one,
both in every check. No take was ever recorded under v2.
v3 (the same day): one language per check, English and French in turns.
v4 (the same day): a French check also records two pronunciation takes. No
take was recorded under v3 either.
v5 (the same day): a French check also records the three melody takes. No
take was recorded under v4 either."""

READINGS: dict[str, dict] = {
    "fr": {
        "name": "French",
        "reading_id": "fr_la_bise_et_le_soleil_three_sentences_v1",
        "text": (
            "La bise et le soleil se disputaient, chacun assurant qu’il était le plus fort, "
            "quand ils ont vu un voyageur qui s’avançait, enveloppé dans son manteau. "
            "Ils sont tombés d’accord que celui qui arriverait le premier à faire ôter son manteau "
            "au voyageur serait regardé comme le plus fort. "
            "Alors, la bise s’est mise à souffler de toute sa force mais plus elle soufflait, "
            "plus le voyageur serrait son manteau autour de lui et à la fin, "
            "la bise a renoncé à le lui faire ôter."
        ),
    },
    "en": {
        "name": "English",
        "reading_id": "en_the_north_wind_and_the_sun_three_sentences_v1",
        "text": (
            "The North Wind and the Sun were disputing which was the stronger, "
            "when a traveller came along wrapped in a warm cloak. "
            "They agreed that the one who first succeeded in making the traveller take his cloak off "
            "should be considered stronger than the other. "
            "Then the North Wind blew as hard as he could, but the more he blew "
            "the more closely did the traveller fold his cloak around him; "
            "and at last the North Wind gave up the attempt."
        ),
    },
    "de": {
        "name": "German",
        "reading_id": "de_nordwind_und_sonne_three_sentences_v1",
        "text": (
            "Einst stritten sich Nordwind und Sonne, wer von ihnen beiden wohl der Stärkere wäre, "
            "als ein Wanderer, der in einen warmen Mantel gehüllt war, des Weges daherkam. "
            "Sie wurden einig, dass derjenige für den Stärkeren gelten sollte, der den Wanderer "
            "zwingen würde, seinen Mantel abzunehmen. "
            "Der Nordwind blies mit aller Macht, aber je mehr er blies, desto fester hüllte sich "
            "der Wanderer in seinen Mantel ein."
        ),
    },
}
"""The first three sentences of "The North Wind and the Sun" in each language,
in the wording phonetics uses as its standard passage ("La bise et le
soleil", "Nordwind und Sonne"). The voice app read only the opening clause of
the German text (about 6 s, 4 to 6 s of voice)."""

CHECK_LANGUAGES = ("en", "fr")
"""The languages a check reads, in the order of their turns: one language per
check, and the next day with a check reads the next one ("1 day english then
one day French"). services/voice_session.day_language takes the turns."""
RETIRED_LANGUAGES = ("de",)
"""Read by the first check (content v1) and set aside on 2026-12-01; see the
module's note. Not removed: German comes back when he reads it fluently."""

DISTANCE = (
    "Hold the phone upright in front of your mouth, with the screen toward you. "
    "Set the distance with your free hand: thumb on your chin, little finger on the bottom edge of the phone. "
    "Take the hand away and keep the phone there until the recording ends."
)
DISTANCE_RULE = "one_hand_span_chin_to_phone"

ABOUT_MINUTES = {"en": 3, "fr": 5}
"""What a whole check takes in each language, for the tile's line: a little
over a minute of recording and the time to read each instruction; a French
check has five more short takes."""

THROAT_ANSWERS = ("easy", "slightly_tight", "tight")
"""The answers to the question at the end of a check, "Did your throat stay
easy?" (the owner, 2026-12-01: "Yes, add it"). They are the voice app's own
(its French ladder's EASE_OPTIONS: "Easy, no tightness", "A little tight",
"Tight or sore"), so an answer here and an answer there mean the same thing.
The ladder counts a test only on "easy"; the check keeps the answer beside its
recordings and decides nothing with it. The phone holds the words."""
ANSWER_VERSION = "voice_check_answer_v1"


def reading_kind(language: str, carried: bool) -> str:
    """The kind of a reading take. German keeps the names of content v1
    ("reading", "reading_carried"): its stored rows carry them."""
    base = TASK_READING_CARRIED if carried else TASK_READING
    return base if language == "de" else f"{base}_{language}"


def _reading_takes(language: str) -> tuple[dict, dict]:
    reading = READINGS[language]
    shared = {"text": reading["text"], "language": language, "reading_id": reading["reading_id"],
              "min_seconds": 12.0, "max_seconds": 60.0, "stops_itself": False}
    return (
        {
            "kind": reading_kind(language, carried=False),
            "measure_as": TASK_READING,
            "title": f"{reading['name']}, everyday voice",
            "position": "Sit or stand upright, with the phone at its distance.",
            "task": "Read the text in your everyday voice, as you speak to one person across a table.",
            **shared,
        },
        {
            "kind": reading_kind(language, carried=True),
            "measure_as": TASK_READING_CARRIED,
            "title": f"{reading['name']}, carried voice",
            "position": "Sit or stand upright, with the phone at the same distance as before.",
            "task": ("Read the same text again for a listener on the far side of a busy room. "
                     "Carry your voice; do not shout. Stop if your throat hurts."),
            **shared,
        },
    )


ROOM_TAKE: dict = {
    "kind": KIND_ROOM,
    "measure_as": TASK_ROOM,
    "title": "The room",
    "position": "Sit or stand where you will record, with the phone at its distance.",
    "task": "Stay silent until the recording stops.",
    "text": None,
    "language": None,
    "reading_id": None,
    "min_seconds": 3.0,
    "max_seconds": 3.0,
    "stops_itself": True,
}
VOWEL_TAKE: dict = {
    "kind": KIND_VOWEL,
    "measure_as": TASK_VOWEL,
    "title": "A held \"aah\"",
    "position": "Sit or stand upright, with the phone at its distance.",
    "task": ("Breathe in. Say \"aah\" at your everyday pitch and loudness for about 5 seconds. "
             "Stop before you run out of air."),
    "text": None,
    "language": None,
    "reading_id": None,
    "min_seconds": 3.5,
    "max_seconds": 8.0,
    "stops_itself": False,
}

PRONUNCIATION_TAKES: dict[str, tuple[dict, ...]] = {
    "fr": (
        {
            "kind": "glide_fr",
            "measure_as": TASK_GLIDE,
            "title": "French, \"i\" to \"u\"",
            "position": "Sit or stand upright, with the phone at its distance.",
            "task": ("On one breath, say a long \"i\" as in \"si\", then round your lips into the French \"u\" "
                     "as in \"su\". Keep your tongue where it is. Hold each sound for about 2 seconds."),
            "text": "iiii → uuuu   (si → su)",
            "language": "fr",
            "reading_id": "fr_i_to_u_glide_v1",
            "items": None,
            "min_seconds": 3.0,
            "max_seconds": 8.0,
            "stops_itself": False,
        },
        {
            "kind": "words_fr",
            "measure_as": TASK_WORDS,
            "title": "French, eight short words",
            "position": "Sit or stand upright, with the phone at its distance.",
            "task": ("Say each word once, with a short pause after each word. "
                     "Hold each vowel still to its end."),
            "text": "peau · thé · faux · quai · tôt · fée · seau · ces",
            "language": "fr",
            "reading_id": "fr_eight_pure_vowel_words_v1",
            "items": 8,
            "min_seconds": 5.0,
            "max_seconds": 20.0,
            "stops_itself": False,
        },
        {
            "kind": "hum_fr",
            "measure_as": TASK_HUM,
            "title": "An easy \"mm-hmm\"",
            "position": "Sit or stand upright, with the phone at its distance.",
            "task": "Say an easy \"mm-hmm\", as if you agree with someone.",
            "text": "mm-hmm",
            "language": "fr",
            "reading_id": "fr_melody_hum_v1",
            "items": None,
            "min_seconds": 3.0,
            "max_seconds": 3.0,
            "stops_itself": True,
        },
        {
            "kind": "question_fr",
            "measure_as": TASK_QUESTION,
            "title": "French, a question",
            "position": "Sit or stand upright, with the phone at its distance.",
            "task": "Ask it as a question: let your voice rise at the end.",
            "text": "Tu viens avec nous demain matin\u00a0?",
            "language": "fr",
            "reading_id": "fr_melody_question_v1",
            "items": None,
            "min_seconds": 2.0,
            "max_seconds": 8.0,
            "stops_itself": False,
        },
        {
            "kind": "answer_fr",
            "measure_as": TASK_ANSWER,
            "title": "French, the answer",
            "position": "Sit or stand upright, with the phone at its distance.",
            "task": "Now answer it: let your voice come down at the end.",
            "text": "Oui, je viens avec vous demain matin.",
            "language": "fr",
            "reading_id": "fr_melody_answer_v1",
            "items": None,
            "min_seconds": 2.0,
            "max_seconds": 8.0,
            "stops_itself": False,
        },
    ),
}
"""The pronunciation takes of a check, by language, recorded after its
readings. `items` is the number of words a list holds: the engine looks for
that many vowels. Every word of the list starts on a voiceless consonant
(p, t, f, k, s), so the voiced part of a word is its vowel alone."""

READING_LANGUAGES = (*CHECK_LANGUAGES, *RETIRED_LANGUAGES)
"""Every language a reading take exists in: those a check reads now, then
those set aside."""
_READING_TAKES = {language: _reading_takes(language) for language in READING_LANGUAGES}

RETIRED_TAKES: tuple[dict, ...] = tuple(
    take for language in RETIRED_LANGUAGES for take in _READING_TAKES[language])
"""Takes no check asks for now. Still known: a stored row of one keeps its
words, and a recording of one that reaches the engine late is taken in."""

ALL_TAKES: tuple[dict, ...] = (
    ROOM_TAKE, VOWEL_TAKE, *(take for language in READING_LANGUAGES for take in _READING_TAKES[language]),
    *(take for takes in PRONUNCIATION_TAKES.values() for take in takes))
"""Every take the engine knows, in a check now or set aside."""

_BY_KIND = {take["kind"]: take for take in ALL_TAKES}


def takes_for(language: str) -> tuple[dict, ...]:
    """The takes of a check that reads `language`, in the order they are recorded."""
    return (ROOM_TAKE, VOWEL_TAKE, *_READING_TAKES[language], *PRONUNCIATION_TAKES.get(language, ()))


def kinds_for(language: str) -> tuple[str, ...]:
    return tuple(take["kind"] for take in takes_for(language))


def take_for(kind: str) -> dict | None:
    """The take of this kind, in a check now or set aside; None for a kind that never was one."""
    return _BY_KIND.get(kind)
