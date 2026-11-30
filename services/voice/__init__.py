"""The voice check: what a recorded take of the owner's voice measures.

WHY THIS PACKAGE EXISTS (2026-11-30). The owner asked for the voice app to
move into Health: "how to improve the stats and the input data, so that we
have a better understanding to work off later." A review of that app's
measurement found that its two tracked scores move more between two days'
recordings than a real change would move them, and that they leave out
level, speaking pitch and carrying power. The analysis that fixes the
statistics was built in the voice app's repository first
(B-macs/health-voice-training, branch voice-check-analysis, commit 4fe534f),
tested there against that app's reference recordings, and brought here.

WHERE EACH FILE CAME FROM. Five files are copies with only their imports
changed, and each says so in its first lines:

  praat_metrics.py   analysis/parselmouth_metrics.py   the Praat calls
  window.py          analysis/recording_protocol.py    the 3 s vowel window
  voice_check.py     analysis/voice_check.py           one take's measures
  tracking_stats.py  analysis/tracking_stats.py        the owner's noise band
  take_table.py      analysis/take_table.py            one stored row per take

Two take only part of their source:

  avqi.py   the hoarseness index from analysis/indices.py. The breathiness
            estimate in that file is NOT here: on the owner's recordings one
            unstable input decided it, and its starting value sits above its
            own decision line (docs/voice/voice_check_design_2026-11-30.md).
  audio.py  mono, one sample rate, joining sounds; reading a WAV and writing
            FLAC. No ffmpeg: the phone sends uncompressed sound.

THE VOICE APP'S COPY IS FROZEN. From here on a change to the analysis is made
in this package, with its test. tests/test_voice_parity.py holds the values
the voice app's code gave for fixed takes, so a difference between the two
copies cannot appear unseen.

WHAT IS DELIBERATELY NOT HERE. No norm, cutoff, score or flag: every measure
is read against the owner's own earlier takes (tracking_stats.noise_band). No
Streamlit and no store: the store is services/repository.py, and the session
around a take is services/voice_session.py.

IMPORT COST. These modules import Praat (parselmouth). Nothing outside this
package imports them when the engine starts; a route imports what it needs
inside the call, so an engine start does not pay for Praat.
"""
