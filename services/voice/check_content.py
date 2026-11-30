"""The voice check's takes: WHAT is recorded, in which order, and the words for each.

Content only. This file measures nothing and stores nothing; services/
voice_session.py decides which take is next and what happens to a take, and
the phone's recorder (app/src/lib/recorder.ts) does the recording.

WHY THESE FOUR TAKES (docs/voice/voice_check_design_2026-11-30.md).

  room             The room's own level. Every other take is judged against
                   it, and a silent room that reads as digital silence shows
                   at once that the phone is processing the sound.
  vowel            A held "aah": pitch, clarity, upper tones and how far the
                   lowest tone dominates, on steady voice.
  reading          Speech in the everyday voice. 20 seconds or more: a 3 s
                   sample moved the hoarseness index twice as much between
                   sessions as voiced speech of a full reading.
  reading_carried  The same text in a carried voice. Level, pitch and upper
                   tones are then read as differences between two takes that
                   share the phone, the room and the minute.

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

# The take kinds, as voice_check.py names them. Written out here, not imported: that module
# imports Praat, and this file is read when the engine answers what a check asks for, long
# before a take arrives. tests/test_voice_session.py fails if the two lists differ.
KIND_ROOM = "room"
KIND_VOWEL = "vowel"
KIND_READING = "reading"
KIND_READING_CARRIED = "reading_carried"

CONTENT_VERSION = "voice_check_content_v1"
"""Bump when a take's task changes (its text, its length, its distance rule):
takes recorded under two versions answer two different tasks."""

READING_LANGUAGE = "de"
READING_ID = "de_nordwind_und_sonne_three_sentences_v1"
READING_TEXT = (
    "Einst stritten sich Nordwind und Sonne, wer von ihnen beiden wohl der Stärkere wäre, "
    "als ein Wanderer, der in einen warmen Mantel gehüllt war, des Weges daherkam. "
    "Sie wurden einig, dass derjenige für den Stärkeren gelten sollte, der den Wanderer "
    "zwingen würde, seinen Mantel abzunehmen. "
    "Der Nordwind blies mit aller Macht, aber je mehr er blies, desto fester hüllte sich "
    "der Wanderer in seinen Mantel ein."
)
"""The first three sentences of "Nordwind und Sonne", the fable used as the
standard German reading passage in phonetics. The voice app read only the
opening clause (about 6 s, 4 to 6 s of voice); three sentences take about
25 s and hold well over the 8 s of voice a usable reading needs. German
because the owner's earlier recordings read this text. Only the text being
the SAME every time matters for a comparison of one voice with itself."""

DISTANCE = (
    "Hold the phone upright in front of your mouth, with the screen toward you. "
    "Set the distance with your free hand: thumb on your chin, little finger on the bottom edge of the phone. "
    "Take the hand away and keep the phone there until the recording ends."
)
DISTANCE_RULE = "one_hand_span_chin_to_phone"

TAKES: tuple[dict, ...] = (
    {
        "kind": KIND_ROOM,
        "title": "The room",
        "position": "Sit or stand where you will record, with the phone at its distance.",
        "task": "Stay silent until the recording stops.",
        "text": None,
        "language": None,
        "min_seconds": 3.0,
        "max_seconds": 3.0,
        "stops_itself": True,
    },
    {
        "kind": KIND_VOWEL,
        "title": "A held \"aah\"",
        "position": "Sit or stand upright, with the phone at its distance.",
        "task": ("Breathe in. Say \"aah\" at your everyday pitch and loudness for about 5 seconds. "
                 "Stop before you run out of air."),
        "text": None,
        "language": None,
        "min_seconds": 3.5,
        "max_seconds": 8.0,
        "stops_itself": False,
    },
    {
        "kind": KIND_READING,
        "title": "Reading, everyday voice",
        "position": "Sit or stand upright, with the phone at its distance.",
        "task": "Read the text in your everyday voice, as you speak to one person across a table.",
        "text": READING_TEXT,
        "language": READING_LANGUAGE,
        "min_seconds": 12.0,
        "max_seconds": 60.0,
        "stops_itself": False,
    },
    {
        "kind": KIND_READING_CARRIED,
        "title": "Reading, carried voice",
        "position": "Sit or stand upright, with the phone at the same distance as before.",
        "task": ("Read the same text again for a listener on the far side of a busy room. "
                 "Carry your voice; do not shout. Stop if your throat hurts."),
        "text": READING_TEXT,
        "language": READING_LANGUAGE,
        "min_seconds": 12.0,
        "max_seconds": 60.0,
        "stops_itself": False,
    },
)

KINDS = tuple(take["kind"] for take in TAKES)
