"""Unit tests for linguistic debugger, entity extraction, and atomic claim decomposition."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.core.text_analyzer import analyze_linguistics, build_search_queries, decompose_claims


class TestTextAndClaims(unittest.TestCase):
    def test_whatsapp_forward_red_flags(self) -> None:
        msg = (
            "Forwarded many times: URGENT ALERT!! Drinking boiled garlic water cures cancer "
            "and diabetes in 48 hours! Share with all groups before deleted!!"
        )
        ling = analyze_linguistics(msg)
        self.assertTrue(ling.is_whatsapp_forward)
        self.assertTrue(ling.extraordinary_claim_detected)
        self.assertGreater(ling.sensationalism_score, 0.45)
        self.assertGreaterEqual(len(ling.red_flags), 3)

    def test_neutral_journalism_low_sensationalism(self) -> None:
        msg = (
            "According to a Reserve Bank of India official press release, the monetary policy "
            "committee kept the benchmark rate unchanged at 6.5 percent."
        )
        ling = analyze_linguistics(msg)
        self.assertFalse(ling.is_whatsapp_forward)
        self.assertLess(ling.sensationalism_score, 0.15)
        self.assertGreater(ling.credibility_style_score, 0.7)
        self.assertIn("Reserve Bank", " ".join(ling.entities["named_entities"]))

    def test_claim_decomposition_and_clean_queries(self) -> None:
        msg = (
            "Share before deleted! URGENT: RBI banned Rs 500 notes from midnight tonight. "
            "All ATMs will stay closed for 10 days. Please share with 10 friends."
        )
        claims = decompose_claims(msg, max_claims=4)
        self.assertGreaterEqual(len(claims), 2)
        self.assertLessEqual(len(claims), 4)
        queries = build_search_queries(claims[0].text, claims[0].entities)
        self.assertTrue(any("fact check" in q.lower() for q in queries))
        self.assertFalse(any("share before deleted" in q.lower() for q in queries))


if __name__ == "__main__":
    unittest.main()
