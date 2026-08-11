"""
Unit tests for AI Video Analyzer & Clip Extraction Engine (v0.3.0).
"""

import unittest
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from ai_analyzer import analyze_transcript


class TestAIAnalyzer(unittest.TestCase):
    def setUp(self):
        self.sample_transcript = [
            {"start": 0.0, "end": 15.0, "text": "Bem-vindos a esta palestra incrível sobre tecnologia e futuro."},
            {"start": 15.0, "end": 35.0, "text": "Atenção para o segredo principal: esta dica transforma os seus resultados!"},
            {"start": 35.0, "end": 55.0, "text": "A conclusão é simples: a inovação contínua é fundamental para vencer."},
            {"start": 55.0, "end": 80.0, "text": "Como funciona este processo educativo? Vamos explicar passo a passo."},
            {"start": 80.0, "end": 100.0, "text": "Em resumo, vimos os principais fatos e as melhores decisões."}
        ]

    def test_analyze_viral_shorts(self):
        clips = analyze_transcript(self.sample_transcript, mode="viral_shorts")
        self.assertGreater(len(clips), 0)
        first = clips[0]
        self.assertIn("start_time", first)
        self.assertIn("end_time", first)
        self.assertIn("confidence", first)
        self.assertIn("reason", first)

    def test_analyze_impactful_quotes(self):
        clips = analyze_transcript(self.sample_transcript, mode="impactful")
        self.assertGreater(len(clips), 0)
        self.assertTrue(any("conclusão" in c["text"].lower() or "fundamental" in c["text"].lower() for c in clips))

    def test_analyze_keywords(self):
        clips = analyze_transcript(self.sample_transcript, mode="keywords", keywords_query="tecnologia, segredo")
        self.assertGreater(len(clips), 0)
        found_reasons = [c["reason"] for c in clips]
        self.assertTrue(any("Palavra-chave" in r for r in found_reasons))

    def test_analyze_summary(self):
        clips = analyze_transcript(self.sample_transcript, mode="summary")
        self.assertGreaterEqual(len(clips), 1)
        self.assertTrue(any("Resumo" in c["reason"] for c in clips))


if __name__ == "__main__":
    unittest.main()
