import re
import tempfile
import unittest
from pathlib import Path

from factory.assemble import build_karaoke_ass
from factory.subtitles import align_scene, align_script_subtitles


def heard(items):
    return [
        {"text": text, "start": float(i), "end": float(i + 1)}
        for i, text in enumerate(items)
    ]


class SubtitleTests(unittest.TestCase):
    def render_events(self, narration, transcription):
        script = {"scenes": [{"id": "s", "narration": narration}]}
        whisper = heard(transcription)
        timings = {
            "scenes": [
                {
                    "id": "s",
                    "start_sec": 0.0,
                    "end_sec": float(max(len(whisper), 1)),
                    "words": whisper,
                    "whisper_words": whisper,
                }
            ]
        }
        words = align_script_subtitles(script, timings)
        with tempfile.TemporaryDirectory() as d:
            p = build_karaoke_ass(words, Path(d) / "test.ass")
            events = []
            for line in p.read_text(encoding="utf-8").splitlines():
                if line.startswith("Dialogue:"):
                    text = line.split(",", 9)[9]
                    events.append(re.sub(r"\{[^}]*\}", "", text).replace("\\N", " "))
        reconstructed = []
        for w in words:
            reconstructed.extend(w.get("spoken_text", w["text"]).split())
        self.assertEqual(reconstructed, narration.split())
        return words, events

    def test_dropped_word_and_merged_numbers(self):
        _, events = self.render_events(
            "Al dividir doscientos ochenta entre tres coma treinta y siete, la cuenta da ochenta y tres días.",
            ["Al", "dividir", "283", ",37,", "la", "cuenta", "da", "83", "días."],
        )
        self.assertIn("Al dividir 280 entre 3,37,", events)
        self.assertTrue(any("83 días." in e for e in events))

    def test_merged_minimum_and_fragmented_thousands(self):
        _, events = self.render_events(
            "Con su máximo de ochenta y cinco mil, serían treinta y ocho días. "
            "Con su mínimo de ocho mil, cuatrocientos cinco días.",
            ["Con", "su", "máximo", "de", "85", ".000", "serían", "38", "días.",
             "Con", "su", "mínimo", "de", "8", ".405", "días."],
        )
        self.assertTrue(any("85.000," in e for e in events))
        self.assertTrue(any("8.000," in e for e in events))
        self.assertTrue(any("405 días." in e for e in events))
        self.assertFalse(any(e.startswith((".000", ",37")) for e in events))

    def test_number_and_compound_unit_stay_together(self):
        _, events = self.render_events(
            "El Orinoco descarga en promedio treinta y nueve mil metros cúbicos por segundo.",
            ["El", "Orinoco", "descarga", "en", "promedio", "39", "mil", "metros", "cúbicos",
             "por", "segundo."],
        )
        self.assertTrue(any("39.000 metros cúbicos por segundo." in e for e in events))

    def test_no_whisper_words_falls_back_to_script(self):
        words = align_scene("Texto original con 85.000 y 3,37 kilómetros cúbicos.", [], "s", 2.0, 6.0)
        self.assertEqual(
            " ".join(w["text"] for w in words),
            "Texto original con 85.000 y 3,37 kilómetros cúbicos.",
        )
        self.assertEqual(words[0]["start"], 2.0)
        self.assertAlmostEqual(words[-1]["end"], 6.0, places=2)
        for left, right in zip(words, words[1:]):
            self.assertLessEqual(left["start"], right["start"])
            self.assertLessEqual(left["end"], right["start"])

    def test_digits_in_script_are_preserved(self):
        _, events = self.render_events(
            "El volumen es 280 km³.",
            ["El", "volumen", "es", "289", "km³."],
        )
        self.assertIn("280 km³.", " | ".join(events))


if __name__ == "__main__":
    unittest.main()
