"""The voice training's cards and its 10-day plan: WHAT each card asks, and which cards each day runs.

Content only. Nothing here decides where the owner stands or stores anything:
services/voice_training.py does that, and the phone shows a card as it is
written here (app/src/screens/VoiceCard.tsx).

WHERE IT COMES FROM. The voice app (B-macs/health-voice-training, `ui/exercise_library.py`
and `ui/training_plan.py` at 5a7d0c8, with the reasons in its
`docs/training_activity_catalogue.md`). The owner, 2026-12-02, of the voice app's Training tab:
"it is actual training, currently we only have the recording part added". Asked how it should
come over, he answered "All else is as recommended" to the plan of that day. So the 43 cards and
the 10 days come over as the voice app wrote them, with these changes:

  - The German practice texts are English: the voice app's own English practice paragraph, and
    its English easy-onset paragraph, which it had and never used. French cards keep their French
    sentences. Learn the easy voice where it comes easier, then carry it into French.
  - The voice check is the day's recording (services/voice_session.py). It comes before the
    cards, so practice never warms up the voice it measures.
  - No back-pain and no dizziness lines in a card (Key Rule 24: "There is no need for a warning
    in any of the messages"; the lightheadedness caution is not true for him). Every card keeps
    its throat stop rule: back-of-throat tightness or soreness is the signal this training is
    built around.
  - Every card says where to be (sitting in a supported chair or standing easily), plain words
    stand in for terms such as "phonate" or "/v/", the categories are plain groups, and one
    card that named a code id to the reader names the move instead.
  - "Tongue Home Base" mouths its syllables silently instead of whispering them: every other card
    says not to whisper, because whispering takes more effort, not less.
  - Day 10's melody card reads its own question, then the same words as an answer ("Le magasin
    ouvre à midi ?"). The voice app's card read its French ladder's test sentences, which the
    French check records, so the check's melody figures would have read practice of those two
    sentences (the owner, 2026-12-02: "Give the melody card a different pair").
  - The two French ladder drills that held the check's own items take their own words: "Lips
    Round, Tongue Stays" held its "si → su", "fée" and "ces", and "Pure Vowels, No Glide" four of
    its eight words (the owner, the same day: "Yes, change them"). No card holds a text the check
    records, so the check measures the voice and not practice of its own words.

WHY THE CARDS ARE WHAT THEY ARE (the voice app's catalogue, rebuilt there in August 2026 around
less effort in the throat): release first, then an easy voice, then carrying it into speech, and
a cool-down; never anything that trains a firmer closure of the voice, and no hold to the end of
a breath, because the end of a breath is where the throat takes over. Each card records its goal
and its reason (`goal`, `reason`), the record every exercise in this repo carries (Key Rule 25);
neither is shown on the screen (Key Rule 20).

THE PLAN (the voice app's rules, kept): each day the check, then a release, the day's easy-voice
or carryover work and the cool-down; at most 15 minutes a day on the voice app's own budget (2
minutes for its recording and each card's longest time); a release on all ten days; easy-voice
work on eight days, never days 1 or 3; carryover on days 3-10; one French sound a day on days
6-10 (R, nasal vowels, rounded vowels, consonants, melody), melody last because it starts from
the pitch anchor of day 5; the Pulmo-Train on days 6, 8 and 9; days 1-3 the shortest and with no
device. There is no day 11: the measures are read before the next ten days are written.
"""

from __future__ import annotations

from dataclasses import dataclass

#: Changes whenever a card's words, a card or a day changes: a stored entry names the version it
#: was done under. v2 (2026-12-02, the day v1 went live): the melody card's own pair; v3 (the same
#: day): the two ladder drills' own words. No card could be stored under v1 or v2: the plan waits
#: for ten range check days, and a library card records nothing.
CONTENT_VERSION = "voice_training_v3"

SOURCE = ("the voice app's card library (B-macs/health-voice-training, ui/exercise_library.py and "
          "docs/training_activity_catalogue.md at 5a7d0c8)")

PULMO_TRAIN = "Pulmo-Train"

# ── The texts read on a card ───────────────────────────────────────────────────────────────
# The voice app's own (config.py), except the melody pair. None is a text the check measures:
# the practice paragraphs are content-matched across the languages and are NOT the check's
# reading ("The North Wind and the Sun"), and the melody pair is not the check's question and
# answer, so practice never rehearses what the check measures.

#: The general practice text.
ENGLISH_PRACTICE = (
    "On a quiet morning, I walk slowly through the park and hear birds in the trees. "
    "Afterwards, I buy fresh bread and discuss the day at a calm, everyday volume. "
    "At home, I drink a glass of water and take a short break."
)
#: Words that start on a vowel, where a voice starts hard: the easy-onset card's text.
ENGLISH_EASY_ONSET = (
    "In the evening I open all the windows and let one easy breath out. "
    "I eat an apple and I tell everyone about an ordinary, easy afternoon."
)
#: The French carryover text: the French sounds at ordinary density.
FRENCH_PRACTICE = (
    "Le matin, je marche lentement dans le parc et j'écoute les oiseaux dans les arbres. "
    "Ensuite, j'achète du pain frais et je parle de ma journée à voix normale et calme. "
    "À la maison, je bois un verre d'eau et je fais une courte pause."
)
#: One French sound per sentence, for the five French days.
FRENCH_SENTENCES = {
    "r": "Robert regarde le grand train rouge arriver près de la rivière.",
    "nasal": "Un bon vin blanc accompagne enfin le grand dîner d'Étienne.",
    "rounded": "Une jeune Européenne heureuse cueille deux fleurs bleues.",
    "consonant": "Le petit chat blanc traverse doucement le plancher de la cuisine.",
    # Health's own pair, not the voice app's (the French check records that one): a question
    # asked without inversion, then the same words as an answer, so only the melody changes.
    # Every sound of it is voiced, so the melody is heard unbroken. The no-break space keeps the
    # "?" on its line, as in the check's question.
    "melody": "Le magasin ouvre à midi\u00a0? Le magasin ouvre à midi.",
}
#: The tongue-position drills of the French grade ladder's first three grades. The second and
#: third take their own words, never the check's: not its "si → su" and none of its eight words,
#: nor their syllables inside a longer word, as "café" and "côté" held them. The voice app's
#: drills held the ladder's test words, which the French check records.
FRENCH_DRILLS = {
    "home_base": "mi · mé · ma · mo · mou — pas · mais · beau · vous",
    "rounding": "vie → vu · mi → mu · lit → lu · dé → deux · blé → bleu",
    "pure_vowels": "beau · mot · chaud — nez · les · chez — vélo · bébé · nouveau",
}

# ── A card ─────────────────────────────────────────────────────────────────────────────────

#: The library's groups, in the order the library lists them.
GROUPS = ("Setup", "Release", "Breathing", "Easy voice", "Pulmo-Train", "Glides and pitch",
          "Into speech", "Voice care", "French", "Cool-down")


@dataclass(frozen=True)
class Card:
    """One card: four steps on the screen, a text to read when it has one, and one countdown.

    `budget_minutes` is the voice app's longest time for the card (its "3-4m" read as 4), which
    the 15-minute day is counted on. `goal` and `reason` are the card's record and are never
    shown."""
    id: str
    title: str
    group: str
    seconds: int
    budget_minutes: int
    steps: tuple[str, str, str, str]
    goal: str
    reason: str
    text: str | None = None
    text_language: str | None = None
    device: str | None = None


_SIT = "Sit in a supported chair with your feet supported, or stand easily"

CARDS: tuple[Card, ...] = (
    # ── Pulmo-Train ─────────────────────────────────────────────────────────────────────
    Card(
        "pulmo_warmup_hum", "Pulmo-Train Warm-Up Hum", "Pulmo-Train", 180, 4,
        (f"{_SIT}, and seal your lips gently around the Pulmo-Train mouthpiece, with no clamping or pressing.",
         "Take a relaxed breath, then hum a comfortable, soft pitch through the tube for about 5 seconds.",
         "Release, rest for 2 seconds, and keep repeating the hum and the rest until the timer runs out.",
         "Keep the loudness soft to moderate throughout: this is a warm-up, not a push. Stop if your "
         "throat starts to feel tight."),
        goal="An easy voice through a narrow tube, which lowers the effort of voicing.",
        reason="Easy-voice work on days 6 and 9.", device=PULMO_TRAIN),
    Card(
        "pulmo_pitch_glides", "Pulmo-Train Pitch Glides", "Pulmo-Train", 240, 5,
        (f"{_SIT}, seal the tube gently in your lips, and take a relaxed breath.",
         "Starting at your lowest comfortable pitch, glide smoothly up to your highest comfortable pitch, "
         "like a siren.",
         "Glide back down just as smoothly to where you started, on the same breath when it feels easy.",
         "Rest, then keep repeating the glide up and down until the timer runs out. Stop short of any note "
         "that feels like a reach."),
        goal="Pitch movement with little effort, through the tube.",
        reason="Library card, not in the plan.", device=PULMO_TRAIN),
    Card(
        "pulmo_water_resistance", "Pulmo-Train Water Resistance", "Pulmo-Train", 240, 4,
        ("Sit in a supported chair with your feet supported. Fill a glass with water and put the end of "
         "the Pulmo-Train tube 1 to 2 cm under the surface.",
         "Take a breath and make a steady 'oo' through the tube, so the bubbles come out in an even stream.",
         "Keep the bubbling going for 8 to 10 seconds per breath, steady rather than gasping.",
         "Rest between breaths and keep going until the timer runs out. Stop if your throat starts to feel "
         "tight."),
        goal="An easy voice against the gentle back-pressure of water.",
        reason="Easy-voice work on day 8.", device=PULMO_TRAIN),
    Card(
        "pulmo_reading_carryover", "Pulmo-Train Reading Carryover", "Pulmo-Train", 270, 5,
        (f"{_SIT}. Seal the tube gently in your lips and read the text below aloud through it, at a "
         "comfortable pitch and loudness.",
         "Aim for steady air and an even tone, not loudness.",
         "Take the tube out and read the same text again at once without it.",
         "Carry the same easy, connected feeling over from the tube until the timer runs out. Stop if your "
         "throat starts to work harder."),
        goal="Carry the easy voice of the tube into reading.",
        reason="Library card; the first to come back into the plan when a day needs one.",
        text=ENGLISH_PRACTICE, text_language="en", device=PULMO_TRAIN),
    # ── Glides and pitch ────────────────────────────────────────────────────────────────
    Card(
        "vfe_sustained_i", "Sustained 'ee' Warm-Up", "Glides and pitch", 180, 3,
        (f"{_SIT}, and let your shoulders and jaw relax.",
         "Take a relaxed breath in.",
         "Hold a clear 'ee' at a comfortable, soft pitch, and stop the sound while it still feels easy.",
         "Rest, then keep repeating until the timer runs out. There is no length to beat: stop each sound "
         "well before your breath runs out."),
        goal="A steady, easy voice on one vowel.",
        reason="Library card; its longest-hold goal was removed in the voice app.",),
    Card(
        "vfe_ascending_glide", "Ascending Glide (Stretch)", "Glides and pitch", 210, 4,
        (f"{_SIT}, and take a relaxed breath in.",
         "Starting at your lowest note, glide smoothly and softly up to your highest comfortable note on "
         "'whoop'.",
         "Keep it light the whole way up, with no straining or pushing near the top.",
         "Rest, then keep repeating until the timer runs out."),
        goal="Pitch range with little effort.",
        reason="Library card, not in the plan."),
    Card(
        "vfe_descending_glide", "Descending Glide (Release)", "Glides and pitch", 210, 4,
        (f"{_SIT}, and take a relaxed breath in.",
         "Starting at your highest comfortable note, glide smoothly down to your lowest comfortable note on "
         "'whoop'.",
         "Let the sound get easier and lighter on the way down; a little breathiness is fine.",
         "Rest, then keep repeating until the timer runs out."),
        goal="Letting the voice come down and get lighter.",
        reason="Library card, not in the plan."),
    Card(
        "loudness_range_glide", "Soft-to-Loud Range Glide", "Glides and pitch", 210, 4,
        (f"{_SIT}, and hold a comfortable 'ah', starting very softly.",
         "Grow gradually over about 5 to 6 seconds while keeping your pitch steady, stopping at an ordinary "
         "conversational volume, never louder.",
         "Fade back down to soft over another 5 to 6 seconds.",
         "Rest, then keep repeating until the timer runs out. Back off at once if the growing half starts "
         "to feel like pushing."),
        goal="Loudness that grows without pushing, up to an ordinary speaking volume.",
        reason="Library card; taken off the plan in the voice app, and capped there at an ordinary "
               "speaking volume."),
    Card(
        "small_step_pitch_pattern", "Small-Step Pitch Pattern", "Glides and pitch", 180, 3,
        (f"{_SIT}, and choose a comfortable middle pitch.",
         "On 'oo', move one small step above that pitch, back to the middle, then one small step below it.",
         "Keep the notes separate and gentle rather than sliding, and stay away from your top and bottom "
         "notes.",
         "Rest between the patterns until the timer runs out. Stop instead of reaching for a note that "
         "feels effortful."),
        goal="Small pitch steps around the middle of the voice.",
        reason="Library card, not in the plan."),
    # ── Easy voice ──────────────────────────────────────────────────────────────────────
    Card(
        "resonant_humming", "Resonant Humming to Forward Placement", "Easy voice", 180, 3,
        (f"{_SIT}. Close your lips gently and let your jaw relax.",
         "Hum 'mmm' at a comfortable pitch, feeling a light buzz on your lips and nose.",
         "Once the buzz feels easy, open into 'mmm-ah', keeping the same easy buzz as the vowel opens.",
         "Keep repeating the hum into the vowel until the timer runs out. If the buzz moves into your "
         "throat, go back to the hum."),
        goal="A voice that buzzes at the front of the face rather than working in the throat.",
        reason="Easy-voice work on day 2."),
    Card(
        "lip_trill_ease", "Lip Trill Ease", "Easy voice", 180, 3,
        (f"{_SIT}; change position whenever you want.",
         "Let your lips vibrate on a quiet, comfortable middle pitch with an easy stream of air.",
         "Use short trills with quiet rests. If your lips will not trill easily, skip this card rather "
         "than pressing.",
         "Keep the sound light rather than louder or higher until the timer runs out, and stop if strain "
         "builds."),
        goal="An easy voice behind loosely closed lips, with no device.",
        reason="Easy-voice work on day 4."),
    Card(
        "voiced_v_flow", "Voiced 'v' Flow", "Easy voice", 180, 3,
        (f"{_SIT}; change position whenever you want.",
         "On an easy breath out, let a light 'vvv' flow into 'voo' at a comfortable middle pitch.",
         "Keep the start gentle and connected: do not hold your breath or start the sound hard.",
         "Use short sound-and-rest cycles until the timer runs out, without getting louder. Stop if your "
         "throat starts to work."),
        goal="An easy voice on a flowing 'v', with no device.",
        reason="Library card; among the first the voice app reaches for when a card is swapped."),
    Card(
        "nasal_resonance_ladder", "Nasal Resonance Ladder", "Easy voice", 180, 3,
        (f"{_SIT}; change position whenever you want.",
         "Make a soft 'mmm', then 'nnn', then 'ng' as in 'sing', keeping only a light buzz in your face.",
         "Let the last sound open into an easy vowel such as 'mee', without getting louder.",
         "Rest or change position between the sound ladders until the timer runs out. Stop if your throat "
         "becomes less comfortable."),
        goal="A light buzz in the face, carried into a vowel.",
        reason="Library card; among the first the voice app reaches for when a card is swapped."),
    Card(
        "easy_onset_h_bridge", "Easy Onset Bridge", "Easy voice", 180, 3,
        (f"{_SIT}, and let your jaw and tongue soften.",
         "Start a comfortable 'ah' with a soft 'h' in front of it, 'haah', so the air is already moving "
         "before the sound arrives.",
         "Make the 'h' quieter and quieter until it disappears, keeping the same easy, unhurried start to "
         "the vowel.",
         "Use the same soft start on the text below, which is full of words beginning with a vowel. Stop "
         "and reset if a start begins to feel like a click or a catch."),
        goal="Words that start softly instead of with a hard catch in the throat.",
        reason="Day 3, the day of easy starts and throat care; counts as carryover.",
        text=ENGLISH_EASY_ONSET, text_language="en"),
    Card(
        "confidential_voice_practice", "Confidential Voice Practice", "Easy voice", 180, 3,
        (f"{_SIT}, and imagine telling someone beside you something private.",
         "Read the text below in that quiet, light, slightly airy voice, at about the volume you would use "
         "across a small table.",
         "This is a soft voice, not a whisper: keep the voice switched on, because whispering takes more "
         "effort, not less.",
         "Keep the loudness low and the start of every word gentle until the timer runs out. Stop if you "
         "find yourself pushing to be heard."),
        goal="Speech at low effort and low loudness.",
        reason="Easy-voice work and carryover on day 5.",
        text=ENGLISH_PRACTICE, text_language="en"),
    Card(
        "forward_focus_chewing", "Chewing Voice into Speech", "Easy voice", 180, 3,
        (f"{_SIT}, and let your jaw hang loose.",
         "Chew gently with your mouth open and add an easy voice to it, letting a loose 'yam-yam-yam' "
         "come out with the movement.",
         "Keeping the same loose, buzzy, forward feeling, slide straight into reading the text below aloud.",
         "Keep alternating chewing and speaking until the timer runs out, with the buzz on your lips and "
         "face rather than in your throat. Ease off if your jaw tires."),
        goal="A loose jaw and a forward buzz, carried into speech.",
        reason="Easy-voice work and carryover on day 7.",
        text=ENGLISH_PRACTICE, text_language="en"),
    # ── Breathing ───────────────────────────────────────────────────────────────────────
    Card(
        "breath_sz_ratio", "Breath and Voice, 's' and 'z'", "Breathing", 210, 4,
        (f"{_SIT}, and take a quiet, relaxed breath in.",
         "Let a soft 'sss' flow out on easy air, and stop while there is still breath left.",
         "On a fresh breath, let a 'zzz' start just as easily, and notice how little effort it needs to "
         "begin.",
         "Keep alternating the two until the timer runs out. This is about an easy start, not about how "
         "long either sound lasts."),
        goal="An easy start of the voice on moving air.",
        reason="Library card; taken off the plan in the voice app because a timed 's' and 'z' invites "
               "running the breath down."),
    Card(
        "diaphragmatic_breathing_reset", "Belly Breathing Reset", "Breathing", 180, 3,
        ("Sit in a supported chair with your feet supported, or lie on your back; change position "
         "whenever you need to.",
         "Rest one hand on your upper chest and the other on your belly, without pressing.",
         "Breathe in quietly through your nose so the belly hand moves first and the chest hand stays as "
         "still as it comfortably can.",
         "Let each breath out slowly and unforced until the timer runs out. Stop if your breathing becomes "
         "less comfortable."),
        goal="Quiet, low breathing instead of high chest breathing.",
        reason="The release on day 8; breath work supports the voice and does not lead."),
    Card(
        "belly_breath_phonation", "Belly Breath into Voice", "Breathing", 180, 3,
        (f"{_SIT}, with one hand resting on your belly.",
         "Take a quiet, low breath in, then let an easy 'ah' begin as the breath turns around, with no "
         "hard start.",
         "Keep the sound soft and steady on the moving air rather than pushed from the throat, and stop "
         "each sound while it still feels easy.",
         "Use short sound-and-rest cycles until the timer runs out. Stop if your throat starts to work "
         "harder."),
        goal="A voice that starts on low, quiet breath.",
        reason="Library card, not in the plan."),
    Card(
        "breath_hold_awareness", "Breath-Hold Check", "Breathing", 120, 2,
        (f"{_SIT}, and leave your breathing exactly as it is for a moment.",
         "Notice without changing anything: are you holding your breath, or breathing high and shallow in "
         "your chest?",
         "If so, let one slow sigh out and let the next breath arrive low and quiet on its own.",
         "Keep noticing and gently resetting until the timer runs out. There is nothing to achieve or "
         "push for here."),
        goal="Noticing and letting go of a held breath.",
        reason="Library card; the first to come back into the plan as a release."),
    Card(
        "phrase_breath_placement", "Breath Placement in Phrases", "Breathing", 180, 3,
        (f"{_SIT}, with the text below ready.",
         "Read one short phrase, then take a quiet breath at the very next natural break, before you feel "
         "any need for one.",
         "Stop each phrase with air to spare: running a phrase down to the last of your breath is what "
         "makes the throat take over.",
         "Keep reading phrase by phrase until the timer runs out, adding more breath stops rather than "
         "fewer if a sentence feels long."),
        goal="Phrases that end with air to spare.",
        reason="Library card; it carries the plan's breath work when a card is swapped.",
        text=ENGLISH_PRACTICE, text_language="en"),
    # ── Setup and release ───────────────────────────────────────────────────────────────
    Card(
        "supported_voice_reset", "Supported Voice Reset", "Setup", 120, 2,
        ("Sit in a chair with back support and both feet supported, or stand easily; change position "
         "whenever you want.",
         "Let your jaw, tongue and shoulders soften, and hold the phone high enough that you do not lean "
         "forward.",
         "Breathe quietly through your nose, then make a soft mid-range 'mmm' only while it feels easy.",
         "Reset or change position whenever you need to until the timer runs out. Stop if your throat or "
         "your breathing becomes less comfortable."),
        goal="A supported position and a soft first sound.",
        reason="Opens day 1, the light first day; the release follows it."),
    Card(
        "larynx_lowering_yawn_sigh", "Yawn-Sigh Throat Release", "Release", 180, 3,
        (f"{_SIT}; change position whenever you need to.",
         "Begin the start of a yawn through an open mouth and notice your throat feeling wide and roomy at "
         "the back.",
         "Let the yawn turn into a quiet, falling sigh on 'haaah', letting the sound drop rather than "
         "placing it.",
         "Keep alternating the start of the yawn and the sigh until the timer runs out. If you rest a "
         "fingertip above the notch of your voice box, only notice what it does: never press, hold or move "
         "it."),
        goal="A wide, relaxed throat before voice work.",
        reason="The release at the throat, on days 1, 2, 5, 7 and 10."),
    Card(
        "laryngeal_tension_release", "Neck & Jaw Tension Release", "Release", 180, 3,
        (f"{_SIT}; keep every movement small and comfortable.",
         "Let your jaw hang loose and move it gently as if chewing softly, without forcing the range.",
         "Roll your shoulders slowly and let them drop, then let out an easy sigh on 'huh' at a "
         "comfortable pitch.",
         "Keep alternating the jaw movement, the shoulder release and the sigh until the timer runs out. "
         "Leave out any movement that bothers your neck."),
        goal="A loose jaw, neck and shoulders before voice work.",
        reason="The release at the jaw and neck, on days 3, 4, 6 and 9."),
    # ── Into speech ─────────────────────────────────────────────────────────────────────
    Card(
        "resonant_phrase_carryover", "Resonant Phrase Carryover", "Into speech", 180, 3,
        (f"{_SIT}, with the text below ready.",
         "Begin with a soft 'mmm', then let it lead straight into each sentence.",
         "Use a light, normal speaking volume: do not whisper, call, or push for extra volume.",
         "Pause and reset between phrases until the timer runs out. Stop if your throat starts to work "
         "harder."),
        goal="The hum's easy buzz carried into sentences.",
        reason="Easy-voice work and carryover on day 4.",
        text=ENGLISH_PRACTICE, text_language="en"),
    Card(
        "habitual_pitch_anchor", "Habitual Pitch Anchor", "Into speech", 180, 3,
        (f"{_SIT}, with the text below ready.",
         "Say a relaxed, agreeing 'mm-hmm' as if answering yes, then hold that same pitch on an easy hum: "
         "that pitch is your anchor.",
         "Start each sentence of the text from the anchor and let the sentence move naturally away from it.",
         "Go back to the hum between sentences to find the anchor again until the timer runs out. If the "
         "anchor feels low or dull at first, that is expected: do not lift it."),
        goal="Sentences that start from the voice's own easy pitch.",
        reason="Carryover on day 5; the melody card of day 10 starts from this anchor.",
        text=ENGLISH_PRACTICE, text_language="en"),
    Card(
        "gentle_phrase_pacing", "Gentle Phrase Pacing", "Into speech", 180, 3,
        (f"{_SIT}, with the text below ready.",
         "Say one short phrase on an easy breath out, then pause at a natural phrase end before breathing "
         "again.",
         "Let the next breath be quiet and unforced; do not rush to finish a whole sentence on one breath.",
         "Keep the speak-and-pause pattern going until the timer runs out. Stop if you get breathless or "
         "your throat starts to strain."),
        goal="Speech paced in short phrases on easy breath.",
        reason="Library card, not in the plan.",
        text=ENGLISH_PRACTICE, text_language="en"),
    Card(
        "easy_articulation", "Easy Articulation Practice", "Into speech", 180, 3,
        (f"{_SIT}, with the text below ready.",
         "Speak slowly and clearly, letting your lips and tongue do the work rather than getting louder.",
         "Keep the pitch and the volume comfortable; reduce the precision if your jaw or throat starts to "
         "catch or tire.",
         "Pause and reset between phrases until the timer runs out, with no whispering and no forced "
         "projection."),
        goal="Clear speech made at the front of the mouth, not by loudness.",
        reason="Library card, not in the plan.",
        text=ENGLISH_PRACTICE, text_language="en"),
    Card(
        "chant_to_speech_bridge", "Chant-to-Speech Bridge", "Into speech", 180, 3,
        (f"{_SIT}, with the sentence below ready.",
         "Say the sentence on one comfortable, gentle note, like a short chant.",
         "Then say the same sentence as natural speech, keeping the same low-effort feeling.",
         "Keep alternating the chant and the speech until the timer runs out. Stop if strain or hoarseness "
         "builds."),
        goal="The ease of a chanted note carried into ordinary speech.",
        reason="Library card, not in the plan.",
        text=ENGLISH_PRACTICE.split(". ")[0] + ".", text_language="en"),
    # ── Voice care ──────────────────────────────────────────────────────────────────────
    Card(
        "throat_clear_substitution", "Throat-Clearing Substitution", "Voice care", 120, 2,
        ("Sit in a supported chair with your feet supported and water within reach, and notice the urge to "
         "clear your throat rather than acting on it.",
         "When the urge comes, use one replacement instead: a firm silent swallow, a sip of water, or a "
         "soft voiceless huff of air.",
         "Notice that the tickle usually fades on its own within a few seconds, without any clearing.",
         "Keep noticing and replacing until the timer runs out. Never whisper and never clear your throat "
         "to test your voice: both irritate more than they relieve."),
        goal="Fewer throat clears, each replaced by something gentler.",
        reason="Day 3, the day of easy starts and throat care."),
    Card(
        "voice_recovery_break", "Brief Voice Recovery Break", "Voice care", 120, 2,
        (f"{_SIT}; change position rather than holding still.",
         "Rest quietly and take a sip of water. Do not whisper or keep clearing your throat.",
         "Breathe quietly through your nose and soften your jaw and shoulders, checking that your throat "
         "stays comfortable.",
         "At the end, say one easy, normal sentence only if your throat stayed comfortable; otherwise "
         "finish with quiet rest."),
        goal="A short rest for a tired voice.",
        reason="Library card, for when the voice needs a rest rather than practice."),
    # ── French ──────────────────────────────────────────────────────────────────────────
    Card(
        "open_throat_french_r", "Open-Throat French R", "French", 180, 3,
        (f"{_SIT}, and start from the wide, roomy throat of the start of a yawn.",
         "Make a soft French 'r' on flowing air, so it sounds like a light, breathy hum at the back rather "
         "than a scrape or a rattle.",
         "Add the nasal vowels of 'un bon vin blanc' lightly and forward, letting them buzz in your face "
         "rather than squeezing your throat.",
         "Read the French text below with the same wide throat until the timer runs out. Stop if the back "
         "of your throat starts to feel tight or sore."),
        goal="A French R and nasal vowels made on an open throat.",
        reason="Library card; practice for the French ladder's R.",
        text=FRENCH_PRACTICE, text_language="fr"),
    Card(
        "french_r_carryover", "French R in a Sentence", "French", 180, 3,
        (f"{_SIT}, and start from the wide, roomy throat of the start of a yawn.",
         "Read the sentence below slowly; it has the French 'r' eight times in ordinary words.",
         "Let every 'r' be a soft, breathy hum at the back on flowing air: never a scrape, a rattle or a "
         "hard catch.",
         "Keep going until the timer runs out, and stop if the back of your throat starts to feel tight or "
         "sore: that is the signal this card is here to notice."),
        goal="The French R without effort at the back of the throat.",
        reason="The French sound of day 6.",
        text=FRENCH_SENTENCES["r"], text_language="fr"),
    Card(
        "french_nasal_vowels", "French Nasal Vowels, Forward", "French", 180, 3,
        (f"{_SIT}, and let your jaw hang loose.",
         "Hum a soft 'mmm' first and notice the buzz on your lips and nose: that is where these vowels "
         "should sit.",
         "Read the sentence below, which has all four French nasal vowels, letting each one buzz forward in "
         "your face.",
         "Keep the sound light until the timer runs out. If a nasal vowel makes you squeeze at the back, go "
         "back to the hum and start that word again."),
        goal="French nasal vowels made forward, not squeezed at the back.",
        reason="The French sound of day 7.",
        text=FRENCH_SENTENCES["nasal"], text_language="fr"),
    Card(
        "french_rounded_vowels", "French Rounded Vowels, Loose Jaw", "French", 180, 3,
        (f"{_SIT}; let your jaw stay soft and slightly open.",
         "Round your lips for these vowels and leave your jaw and throat as they are: the rounding comes "
         "from the lips only.",
         "Read the sentence below at an easy volume, keeping your tongue forward and your throat as open as "
         "it was for the yawn-sigh.",
         "Rest between readings until the timer runs out. If the pitch creeps up as you round, stop and "
         "find your 'mm-hmm' anchor again before going on."),
        goal="The French rounded vowels made with the lips, the voice box left low.",
        reason="The French sound of day 8.",
        text=FRENCH_SENTENCES["rounded"], text_language="fr"),
    Card(
        "french_articulation_ease", "French Articulation without Push", "French", 180, 3,
        (f"{_SIT}, with the sentence below ready.",
         "Say it clearly at an ordinary speaking volume, letting your lips and the tip of your tongue do "
         "all the work.",
         "Clarity comes from the front of the mouth, never from the throat or from getting louder: if it "
         "starts to feel like effort, reduce the precision, not the ease.",
         "Pause and reset between readings until the timer runs out, with no whispering and no "
         "projecting."),
        goal="French consonants made at the front of the mouth.",
        reason="The French sound of day 9.",
        text=FRENCH_SENTENCES["consonant"], text_language="fr"),
    Card(
        "french_intonation_range", "French Melody without Lifting", "French", 180, 3,
        (f"{_SIT}. Find your 'mm-hmm' pitch anchor first, then use the pair below: the same words as a "
         "question, then as an answer.",
         "Say the question so the melody rises at the end, and the answer so it settles back down.",
         "Let the pitch move away from the anchor and come back to it: the melody comes from where the "
         "voice travels, not from starting higher or pushing louder.",
         "Keep alternating the question and the answer until the timer runs out. If either one starts "
         "higher than the anchor, stop and find the anchor again."),
        goal="French question and answer melody, starting from the anchor.",
        reason="The French melody of day 10, after the anchor of day 5. Its own pair, never the "
               "check's question and answer, so the check measures the melody and not practice of "
               "its sentences.",
        text=FRENCH_SENTENCES["melody"], text_language="fr"),
    Card(
        "french_carryover_easy_voice", "French Resonant Carryover", "French", 180, 3,
        (f"{_SIT}, with the French text below ready.",
         "Begin with a soft 'mmm' and let it lead straight into each French sentence, carrying the buzz "
         "forward with it.",
         "Use a light, ordinary speaking volume: do not lift the pitch, project, or work harder because the "
         "language is harder.",
         "Pause and hum again between sentences until the timer runs out. Stop if your throat starts to "
         "work harder."),
        goal="Ordinary French in the same easy voice as English.",
        reason="Closes day 10 on ordinary French; counts as easy-voice work.",
        text=FRENCH_PRACTICE, text_language="fr"),
    Card(
        "french_pitch_pacing_carryover", "French Pitch & Pacing Carryover", "French", 180, 3,
        (f"{_SIT}, and find your 'mm-hmm' pitch anchor first.",
         "Say one short French phrase of the text below per easy breath out, starting each one from that "
         "anchor rather than above it.",
         "Breathe at the end of a phrase with air still to spare, instead of pushing on to the end of the "
         "sentence.",
         "Keep the pattern of anchor, phrase and breath going until the timer runs out. If you notice the "
         "pitch creeping up, stop and find the anchor again rather than correcting mid-sentence."),
        goal="French phrases that start from the anchor, on easy breath.",
        reason="Library card; the melody card replaced it in the plan.",
        text=FRENCH_PRACTICE, text_language="fr"),
    Card(
        "french_home_base", "Tongue Home Base", "French", 180, 3,
        (f"{_SIT}. Close your lips, let your jaw hang with a small gap between your back teeth, and let "
         "your tongue spread wide and flat on the floor of your mouth.",
         "Let the very tip rest lightly behind your bottom front teeth, lazy and wide, not pointed or "
         "pressed. If it keeps drifting back, rest it on your bottom lip for a while first.",
         "Mouth the syllables below slowly with no sound, then say them at half voice, rolling the middle "
         "of your tongue forward for each vowel instead of pulling the tip back.",
         "Keep going until the timer runs out. A thumb resting under your chin should feel no hard bulge on "
         "'mo' and 'mou'; if it does, lighten the volume and let the tip settle again."),
        goal="The tongue tip resting behind the bottom teeth while the vowels change.",
        reason="Library card; practice for the French ladder's first grade. The voice app whispered the "
               "syllables first; they are mouthed silently here, because whispering is out on every other "
               "card.",
        text=FRENCH_DRILLS["home_base"], text_language="fr"),
    Card(
        "french_lips_round_tongue_stays", "Lips Round, Tongue Stays", "French", 180, 3,
        (f"{_SIT}. With your tongue tip at home base behind your bottom front teeth and your jaw loose, say "
         "a long, easy 'i' as in 'vie'.",
         "Without moving your tongue at all, round your lips forward as if to whistle. The 'i' turns into "
         "the French 'u' of 'vu': only the lips moved.",
         "Read the pairs below the same way, 'é' into 'eu' as well as 'i' into 'u', checking in a mirror "
         "that the tip stays visible behind your bottom teeth.",
         "Keep alternating until the timer runs out. If a 'u' slides toward an English 'oo', your tongue "
         "has pulled back: stop, let the tip settle, and start again from the 'i'."),
        goal="The French 'u' and 'eu' made with the lips while the tongue stays forward.",
        reason="Library card; practice for the French ladder's second grade, in its own pairs, never "
               "the check's 'si → su', 'fée' or 'ces'.",
        text=FRENCH_DRILLS["rounding"], text_language="fr"),
    Card(
        "french_pure_vowels", "Pure Vowels, No Glide", "French", 180, 3,
        (f"{_SIT}. With your tongue tip at home base and your jaw loose, hold each French vowel in one "
         "shape from start to finish, where English slides 'oh' into 'oh-oo' and 'ay' into 'ay-ee'.",
         "Say 'beau' and keep the 'o' still to the very end, lips rounded. Then 'nez', holding the 'é' "
         "without drifting toward 'ee'.",
         "Read the words below slowly, ending each vowel by simply letting the sound stop, with no closing "
         "glide.",
         "Keep going at an easy volume until the timer runs out. If a vowel starts to feel clipped or "
         "forced, let it be shorter rather than tighter."),
        goal="French vowels held in one shape, without an English glide.",
        reason="Library card; practice for the French ladder's third grade, in its own words, never "
               "the check's eight.",
        text=FRENCH_DRILLS["pure_vowels"], text_language="fr"),
    # ── Cool-down ───────────────────────────────────────────────────────────────────────
    Card(
        "cooldown_carryover", "Cool-Down & Carryover Check", "Cool-down", 45, 1,
        (f"{_SIT}, and take three slow, relaxed breaths.",
         "Hum gently for about 10 seconds at a comfortable pitch.",
         "Read the text below as normal conversation, paying attention to how your voice feels.",
         "Compare that feeling with how your voice felt at the start of today's training."),
        goal="Close the day's training with an easy voice, and notice how it feels.",
        reason="The last card of every day.",
        text=ENGLISH_PRACTICE, text_language="en"),
)

CARD_BY_ID: dict[str, Card] = {card.id: card for card in CARDS}

# ── The 10-day plan ────────────────────────────────────────────────────────────────────────
# Each day: the voice check first (services/voice_session.py), then these cards in order.

PLAN: tuple[tuple[str, ...], ...] = (
    ("supported_voice_reset", "larynx_lowering_yawn_sigh", "cooldown_carryover"),
    ("larynx_lowering_yawn_sigh", "resonant_humming", "cooldown_carryover"),
    ("laryngeal_tension_release", "throat_clear_substitution", "easy_onset_h_bridge", "cooldown_carryover"),
    ("laryngeal_tension_release", "lip_trill_ease", "resonant_phrase_carryover", "cooldown_carryover"),
    ("larynx_lowering_yawn_sigh", "habitual_pitch_anchor", "confidential_voice_practice", "cooldown_carryover"),
    ("laryngeal_tension_release", "pulmo_warmup_hum", "french_r_carryover", "cooldown_carryover"),
    ("larynx_lowering_yawn_sigh", "forward_focus_chewing", "french_nasal_vowels", "cooldown_carryover"),
    ("diaphragmatic_breathing_reset", "pulmo_water_resistance", "french_rounded_vowels", "cooldown_carryover"),
    ("laryngeal_tension_release", "pulmo_warmup_hum", "french_articulation_ease", "cooldown_carryover"),
    ("larynx_lowering_yawn_sigh", "french_intonation_range", "french_carryover_easy_voice", "cooldown_carryover"),
)
PLAN_DAYS = len(PLAN)

#: The voice app's own budget for its recording, in its 15-minute day.
RECORDING_BUDGET_MINUTES = 2
DAY_BUDGET_MINUTES = 15

# The voice app's own role sets (its tests/test_training_plan.py), which the plan's rules are
# checked against.
RELEASE = frozenset({"larynx_lowering_yawn_sigh", "laryngeal_tension_release", "breath_hold_awareness",
                     "diaphragmatic_breathing_reset"})
EASY_VOICE = frozenset({"resonant_humming", "lip_trill_ease", "voiced_v_flow", "nasal_resonance_ladder",
                        "resonant_phrase_carryover", "confidential_voice_practice", "forward_focus_chewing",
                        "pulmo_warmup_hum", "pulmo_water_resistance", "pulmo_reading_carryover",
                        "french_carryover_easy_voice"})
CARRYOVER = frozenset({"easy_onset_h_bridge", "resonant_phrase_carryover", "habitual_pitch_anchor",
                       "confidential_voice_practice", "forward_focus_chewing", "chant_to_speech_bridge",
                       "gentle_phrase_pacing", "easy_articulation", "phrase_breath_placement",
                       "french_carryover_easy_voice", "french_pitch_pacing_carryover", "french_r_carryover",
                       "french_nasal_vowels", "french_rounded_vowels", "french_articulation_ease",
                       "french_intonation_range"})
#: One French sound a day on days 6-10, in this order.
FRENCH_DAYS = ("french_r_carryover", "french_nasal_vowels", "french_rounded_vowels",
               "french_articulation_ease", "french_intonation_range")
COOL_DOWN = "cooldown_carryover"


def day_cards(number: int) -> tuple[str, ...]:
    """The cards of plan day `number` (1 to PLAN_DAYS), in order."""
    return PLAN[number - 1]


def library() -> list[dict]:
    """Every card by group, in the library's order: the voice app's order within a group."""
    return [{"group": group, "card_ids": [card.id for card in CARDS if card.group == group]}
            for group in GROUPS]


# ── The VHI-10 ─────────────────────────────────────────────────────────────────────────────
# Rosen CA, Lee AS, Osborne J, Zullo T, Murry T. "Development and validation of the Voice
# Handicap Index-10." Laryngoscope 2004;114(9):1549-56. Ten items, each 0-4, total 0-40; higher
# means more trouble with the voice. Once before day 1 and once after day 10, so the two totals
# are directly comparable. The wording is the voice app's.

VHI10_VERSION = "vhi10_v1"
VHI10_QUESTIONS: tuple[str, ...] = (
    "My voice makes it difficult for people to hear me.",
    "People have difficulty understanding me in a noisy room.",
    "My voice difficulties restrict my personal and social life.",
    "I feel left out of conversations because of my voice.",
    "My voice problem causes me to lose income.",
    "I feel as though I have to strain to produce voice.",
    "The clarity of my voice is unpredictable.",
    "My voice problem upsets me.",
    "My voice makes me feel handicapped.",
    'People ask, "What is wrong with your voice?"',
)
VHI10_CHOICES: tuple[str, ...] = ("Never", "Almost never", "Sometimes", "Almost always", "Always")
VHI10_MAX = 4 * len(VHI10_QUESTIONS)
