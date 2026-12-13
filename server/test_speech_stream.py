import unittest
from local_dictation.speech_stream import split_for_playback


class SpeechStreamTests(unittest.TestCase):
    def test_first_sentence_is_ready_before_the_remainder(self):
        text = "Pri jazere bolo ráno ticho. Počuješ vodu? Počkajme chvíľu."
        self.assertEqual(split_for_playback(text), [
            "Pri jazere bolo ráno ticho.", "Počuješ vodu?", "Počkajme chvíľu.",
        ])

    def test_ordinals_and_dialogue_stay_intact(self):
        self.assertEqual(split_for_playback("Dnes je 30. novembra. „Počuješ to?“ Áno."), [
            "Dnes je 30. novembra.", "„Počuješ to?“", "Áno.",
        ])
