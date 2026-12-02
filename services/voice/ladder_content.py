"""The French grade ladder: its eight grades, how each is tested, and the lines a test must reach.

Content only. Where the owner stands on the ladder, and what is stored, is
services/voice_ladder.py.

WHERE IT COMES FROM. The voice app's ladder (B-macs/health-voice-training,
ui/french_ladder.py and analysis/french_grades.py at 5a7d0c8). The owner, 2026-12-02:
"Start on the French grade ladder. Do you think the program will be smart enough to ear the
difference ?", and to the three recommendations of that day: "Yes, all three". Earlier the same
day (his answer 6): the ladder comes after the 10-day plan, its lines first compared with his
five French range days.

WHY "AND EASY" (the voice app's own reason, kept). French is where his throat works harder.
The posture this ladder teaches (the tongue tip resting behind the bottom front teeth, the
rounding done by the lips, a light R) is the native one and the low-effort one, so correct and
easy should come together: a test passes only when both hold, and a test on which the throat
tightened never counts, however French it sounded.

THE EIGHT GRADES, in the voice app's order: tongue posture first, because the later grades are
built on it (the French "u" is an "i" with the tongue kept at home base; the light R is made
with the tip staying down); melody near the end. Four are MEASURED; four are HIS OWN ANSWER,
because where the tongue tip rests, its return after a consonant, a nasal vowel's place and the
R's friction cannot be read reliably from a phone recording.

HOW EACH IS TESTED (his three answers of 2026-12-02):

  1. Grades 2, 3 and 7 are judged on his French check's own takes (the "i" to "u", the eight
     words, the "mm-hmm", the question and the answer), with the check's own "Did your throat
     stay easy?" as the ease answer. No extra recording, and the practice cards never say the
     check's words (training_content). These grades move only on French check days.
  2. When the ladder opens, a one-off CONTRAST: the glide and eight words said his English way,
     then his French way (CONTRAST_TAKES). A grade the app cannot tell apart on his voice (its
     English take passes the grade's line, or its French take does not) becomes his own answer,
     read on the practice drill's words. The contrast's French takes say the check's own glide
     and words: they have to, to show that the app tells those apart; once is not practice, and
     the ladder opens only after the plan's measures are read.
  3. Grade 8 is a test of its own: the same paragraph in French, then in English, on the same
     day (CARRYOVER_TAKES). The check never holds both languages on one day, and two days
     differ by the day's own voice.

THE RULES (the voice app's, kept): a grade needs PASS_DAYS passing tests on different days; one
test a day, whatever the grade; a grade never goes down; a take the app cannot read is not a
test; a test passes only when every line holds and the throat was "easy" (and, on a grade of his
own answer, "yes" to its question).

THE LINES are the voice app's starting values from textbook French and English acoustics. They
were never run on a real voice, his included, so they are compared with his five French range
days before the ladder opens; a line changed then, or later, changes LADDER_VERSION, which every
stored entry names.
"""
from __future__ import annotations

from dataclasses import dataclass

from services.voice import check_content as check
from services.voice import training_content as training

LADDER_VERSION = "french_ladder_v1"
"""Bump when a line, a grade's test or a pass rule changes, so a test passed under the old rules
stays told apart from one under the new."""

SOURCE = ("the voice app's French grade ladder (B-macs/health-voice-training, ui/french_ladder.py "
          "and analysis/french_grades.py at 5a7d0c8)")

PASS_DAYS = 3
"""Passing tests on different days a grade needs. The days need not follow each other, and a
day that did not pass costs nothing."""

#: How a grade is tested: his own answer after reading the grade's text; judged on the day's
#: French check; or its own short recording (grade 8).
TEST_SELF = "self"
TEST_CHECK = "check"
TEST_OWN = "own_test"

TECHNIQUE_ANSWERS = ("yes", "partly", "not_yet")
"""His answers to a grade's own question. Only "yes" passes: the question asks whether the
technique held the whole way, so "partly" is an honest not yet."""
EASE_ANSWERS = check.THROAT_ANSWERS
"""The answers to "Did your throat stay easy?", the check's own three; only "easy" passes."""

# ── The lines (the voice app's analysis/french_grades.py) ─────────────────────────────────
# Grade 2. The second resonance of a vowel follows how far forward the tongue is. A French "u"
# is an "i" with rounded lips: rounding lowers that resonance a little, to about 0.8 of the
# "i"'s for a native speaker; an English "oo" with the tongue pulled back drops it to about a
# third. The "u" must keep at least the lower line (the tongue stayed forward) and at most the
# upper one (the lips rounded: an "i" held all the way would pass the lower line alone).
LIPS_MIN_RETENTION = 0.70
LIPS_MAX_RETENTION = 0.93
# Grade 3. How far a vowel moves between its early and late part, on the Bark scale: a held
# vowel barely moves, an English "oh-oo" or "ay-ee" about one Bark; the line leaves room for the
# tracker's own noise on a real voice. The figure is the middle of the check's eight words.
VOWELS_MAX_DRIFT_BARK = 0.6
# Grade 7. A French question said without inversion rises at its end; the answer settles; both
# start from the "mm-hmm" pitch, not above it (his habit in French is a lifted start). A spoken
# sentence often starts a little above its speaker's habitual pitch: three semitones allow it.
QUESTION_MIN_RISE_ST = 2.0
ANSWER_MAX_RISE_ST = 1.0
MAX_START_ABOVE_ANCHOR_ST = 3.0
# Grade 8. French must cost no voice quality (CPPS) and sit no higher than the same paragraph
# in English. Half a decibel is about the day-to-day noise of CPPS on read speech.
CARRYOVER_CPPS_MARGIN_DB = 0.5
CARRYOVER_MAX_PITCH_ABOVE_ENGLISH_ST = 1.5

#: What a measured grade is judged on.
ON_GLIDE = "glide"
ON_WORDS = "words"
ON_MELODY = "melody"
ON_CARRYOVER = "carryover"

_SIT = "Sit in a supported chair or stand easily."


@dataclass(frozen=True)
class Grade:
    """One grade. A grade of his own answer (or grade 2 or 3 when the contrast could not hear
    the difference) shows `prompt` and `text`, then asks `self_check` and the throat question.
    Grades 7 and 8 are always measured, and have none of the three."""
    number: int
    id: str
    title: str
    skill: str
    test: str
    #: The library cards that practise it.
    card_ids: tuple[str, ...]
    prompt: str | None = None
    text: str | None = None
    text_language: str | None = None
    self_check: str | None = None
    #: What a measured grade is judged on; None for a grade of his own answer.
    measured_on: str | None = None
    #: The contrast take pair that decides whether the app can hear this grade on his voice.
    contrast: tuple[str, str] | None = None


GRADES: tuple[Grade, ...] = (
    Grade(
        1, "home_base", "Home base",
        "The tongue tip rests behind the bottom front teeth while the vowels change.",
        TEST_SELF, ("french_home_base",),
        f"{_SIT} Mouth the syllables once with no sound, then say them at half voice.",
        training.FRENCH_DRILLS["home_base"], "fr",
        "Did your tongue tip stay resting behind your bottom front teeth the whole way, with no hard "
        "bulge under your chin on 'mo' and 'mou'?"),
    Grade(
        2, "lips_round", "Lips round, tongue stays",
        "The French 'u' and 'eu' come from the lips; the tongue stays forward.",
        TEST_CHECK, ("french_lips_round_tongue_stays", "french_rounded_vowels"),
        f"{_SIT} Say each pair on one breath: the first word, then round only your lips into the second.",
        training.FRENCH_DRILLS["rounding"], "fr",
        "Did your tongue stay forward while only your lips rounded, so no 'u' or 'eu' slid toward an "
        "English 'oo'?",
        measured_on=ON_GLIDE, contrast=("contrast_glide_en", "contrast_glide_fr")),
    Grade(
        3, "pure_vowels", "Pure vowels",
        "Each vowel holds one shape to the end, with no English glide.",
        TEST_CHECK, ("french_pure_vowels",),
        f"{_SIT} Say the words slowly, letting each vowel simply stop at its end.",
        training.FRENCH_DRILLS["pure_vowels"], "fr",
        "Did every vowel hold one shape to its end, with no slide into 'oo' or 'ee'?",
        measured_on=ON_WORDS, contrast=("contrast_words_en", "contrast_words_fr")),
    Grade(
        4, "return_to_base", "Return to base",
        "The tip taps up for t, d, n, l and s, then drops straight back.",
        TEST_SELF, ("french_articulation_ease",),
        f"{_SIT} Read it at an ordinary speaking pace.",
        training.FRENCH_SENTENCES["consonant"], "fr",
        "Did your tongue tip drop straight back behind your bottom teeth after every t, d, n, l and s, "
        "with the clarity coming from your lips and tip rather than your throat?"),
    Grade(
        5, "nasals_forward", "Nasal vowels forward",
        "The four nasal vowels buzz in the face, not squeezed at the back.",
        TEST_SELF, ("french_nasal_vowels",),
        f"{_SIT} Hum a soft 'mmm' first, then read it.",
        training.FRENCH_SENTENCES["nasal"], "fr",
        "Did every nasal vowel buzz forward in your face, with no squeeze at the back of your throat?"),
    Grade(
        6, "light_r", "Light R",
        "The R is a soft breath of friction at the back; the tongue tip stays down.",
        TEST_SELF, ("open_throat_french_r", "french_r_carryover"),
        f"{_SIT} Start from the roomy throat of the start of a yawn, then read it slowly.",
        training.FRENCH_SENTENCES["r"], "fr",
        "Was every R a soft, breathy sound on flowing air, with no scrape, rattle or catch, and your "
        "tongue tip still resting behind your bottom teeth?"),
    Grade(
        7, "melody", "Melody from the anchor",
        "Questions rise and answers settle, both starting from your 'mm-hmm' pitch.",
        TEST_CHECK, ("habitual_pitch_anchor", "french_intonation_range"),
        measured_on=ON_MELODY),
    Grade(
        8, "carryover", "Carryover",
        "Ordinary French costs no more voice than the same text in English.",
        TEST_OWN, ("french_carryover_easy_voice",),
        measured_on=ON_CARRYOVER),
)
GRADE_BY_NUMBER = {grade.number: grade for grade in GRADES}

# ── The ladder's own recordings ────────────────────────────────────────────────────────────
# Takes in the check's own shape (check_content), so the check's page records them and the
# engine judges them as it judges a check's take (voice_session.analyse_take). They are never
# check takes: they are kept in the ladder's record.

_POSITION = "Sit or stand upright, with the phone at its distance."

CONTRAST_TAKES: tuple[dict, ...] = (
    {
        "kind": "contrast_glide_en", "measure_as": check.TASK_GLIDE,
        "title": "English, \"ee\" to \"oo\"", "position": _POSITION,
        "task": ("On one breath, say a long \"ee\" as in \"see\", then let it become the \"oo\" of \"sue\", "
                 "the way you say it in English. Hold each sound for about 2 seconds."),
        "text": "eeee → oooo   (see → sue)", "language": "en", "reading_id": "en_ee_to_oo_glide_v1",
        "items": None, "min_seconds": 3.0, "max_seconds": 8.0, "stops_itself": False,
    },
    {**check.take_for("glide_fr"), "kind": "contrast_glide_fr"},
    {
        "kind": "contrast_words_en", "measure_as": check.TASK_WORDS,
        "title": "English, eight short words", "position": _POSITION,
        "task": ("Say each word once, the way you say it in English, with a short pause after each word."),
        "text": "Poe · Tay · foe · Kay · toe · Fay · sew · say", "language": "en",
        "reading_id": "en_eight_gliding_vowel_words_v1",
        "items": 8, "min_seconds": 5.0, "max_seconds": 20.0, "stops_itself": False,
    },
    {**check.take_for("words_fr"), "kind": "contrast_words_fr"},
)
"""The contrast, recorded once when the ladder opens: each pair his English way, then his French
way. The English words start on the same voiceless consonants as the check's French ones (Poe
for peau, Tay for thé), so the two lists differ by their vowels alone."""

CARRYOVER_TAKES: tuple[dict, ...] = (
    {
        "kind": "carryover_fr", "measure_as": check.TASK_READING,
        "title": "French, the paragraph", "position": _POSITION,
        "task": "Read it at an easy, ordinary volume, as you speak to one person across a table.",
        "text": training.FRENCH_PRACTICE, "language": "fr", "reading_id": "fr_practice_paragraph_v1",
        "items": None, "min_seconds": 8.0, "max_seconds": 60.0, "stops_itself": False,
    },
    {
        "kind": "carryover_en", "measure_as": check.TASK_READING,
        "title": "English, the same paragraph", "position": _POSITION,
        "task": "Now read the same paragraph in English, the same way.",
        "text": training.ENGLISH_PRACTICE, "language": "en", "reading_id": "en_practice_paragraph_v1",
        "items": None, "min_seconds": 8.0, "max_seconds": 60.0, "stops_itself": False,
    },
)
"""Grade 8's test: the practice paragraph in French, then in English, the same day. The two
paragraphs say the same things."""

TESTS: dict[str, tuple[dict, ...]] = {"contrast": CONTRAST_TAKES, "carryover": CARRYOVER_TAKES}
ABOUT_MINUTES = {"contrast": 2, "carryover": 2}

_BY_KIND = {take["kind"]: (test, take) for test, takes in TESTS.items() for take in takes}


def take_for(kind: str) -> dict | None:
    """The ladder take of this kind; None for a kind the ladder does not record."""
    found = _BY_KIND.get(kind)
    return found[1] if found else None


def test_of(kind: str) -> str | None:
    """Which of the ladder's recordings a take belongs to: "contrast" or "carryover"."""
    found = _BY_KIND.get(kind)
    return found[0] if found else None
