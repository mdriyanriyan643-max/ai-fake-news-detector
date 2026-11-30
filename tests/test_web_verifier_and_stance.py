"""Unit tests for stance NLI debunk polarity and mocked multi-website verification."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.core.ai_classifier import get_or_train_classifier
from app.core.decision_engine import compute_final_verdict
from app.core.models import LLMReasoningResult, SourceProfile
from app.core.stance_matcher import evaluate_evidence_stance
from app.core.text_analyzer import analyze_linguistics, decompose_claims
from app.core.web_verifier import verify_claims_across_web
from config.settings import DATA_DIR, load_settings, load_trusted_sources


class _MockResponse:
    def __init__(self, status_code: int, text: str = "", json_data=None) -> None:
        self.status_code = status_code
        self.text = text
        self._json = json_data or {}

    def json(self):
        return self._json


class _MockWebSession:
    def __init__(self, mode: str) -> None:
        self.mode = mode  # "debunk_rbi" | "support_isro" | "empty_reachable"

    def get(self, url, **kwargs):
        if "news.google.com/rss" in url:
            if self.mode == "debunk_rbi":
                xml = """<rss><channel>
                <item>
                  <title>PIB Fact Check: Viral claim that RBI banned Rs 500 notes is FAKE - Press Information Bureau</title>
                  <link>https://news.google.com/rss/articles/1</link>
                  <description>RBI has not banned Rs 500 notes. They remain legal tender.</description>
                  <source url="https://pib.gov.in">PIB Fact Check</source>
                </item>
                <item>
                  <title>RBI clarifies Rs 500 notes remain valid, dismisses WhatsApp rumours as false - Reuters</title>
                  <link>https://news.google.com/rss/articles/2</link>
                  <description>Reserve Bank of India dismissed false social media messages claiming 500 rupee notes are banned.</description>
                  <source url="https://www.reuters.com">Reuters</source>
                </item>
                </channel></rss>"""
                return _MockResponse(200, text=xml)
            if self.mode == "support_isro":
                xml = """<rss><channel>
                <item>
                  <title>India's ISRO Chandrayaan-3 achieves historic soft landing near lunar south pole - Reuters</title>
                  <link>https://news.google.com/rss/articles/3</link>
                  <description>ISRO Vikram lander landed near the Moon south pole safely.</description>
                  <source url="https://www.reuters.com">Reuters</source>
                </item>
                <item>
                  <title>Chandrayaan-3: India makes historic landing near Moon's south pole - BBC News</title>
                  <link>https://news.google.com/rss/articles/4</link>
                  <description>ISRO confirmed Chandrayaan-3 Vikram soft landing on the lunar south pole.</description>
                  <source url="https://www.bbc.com">BBC News</source>
                </item>
                </channel></rss>"""
                return _MockResponse(200, text=xml)
            return _MockResponse(200, text="<rss><channel></channel></rss>")

        if "bing.com/news" in url:
            return _MockResponse(200, text="<rss><channel></channel></rss>")

        if "en.wikipedia.org/w/api.php" in url:
            if self.mode == "support_isro":
                return _MockResponse(
                    200,
                    json_data={
                        "query": {
                            "search": [
                                {
                                    "title": "Chandrayaan-3",
                                    "snippet": "Chandrayaan-3 is a lunar mission by ISRO whose Vikram lander soft landed near the lunar south pole.",
                                }
                            ]
                        }
                    },
                )
            return _MockResponse(200, json_data={"query": {"search": []}})

        return _MockResponse(404, text="")

    def post(self, url, **kwargs):
        return _MockResponse(200, text="<html><body></body></html>")


class TestWebVerifierAndStance(unittest.TestCase):
    def setUp(self) -> None:
        self.settings = load_settings()
        self.sources = load_trusted_sources()
        self.clf = get_or_train_classifier(self.settings.model_path, DATA_DIR / "training_corpus.json", self.settings.metrics_path)

    def test_debunk_polarity_never_counts_as_support(self) -> None:
        rel, stance, conf, _ = evaluate_evidence_stance(
            claim_text="RBI banned Rs 500 currency notes from midnight",
            claim_entities=["RBI"],
            title="PIB Fact Check: Viral claim that RBI banned Rs 500 notes is FAKE",
            snippet="The Reserve Bank clarifies Rs 500 notes remain legal tender; rumours are false.",
            trust_tier="FACT_CHECKER",
        )
        self.assertGreater(rel, 0.4)
        self.assertEqual(stance, "REFUTES")
        self.assertGreater(conf, 0.75)

    def test_end_to_end_verdict_debunked_fake(self) -> None:
        text = "Forwarded many times: URGENT! RBI banned Rs 500 notes from midnight tonight and closed all ATMs!"
        ling = analyze_linguistics(text)
        claims = decompose_claims(text, max_claims=3)
        evs, _, summary = verify_claims_across_web(claims, self.sources, self.settings, session=_MockWebSession("debunk_rbi"))
        self.assertGreaterEqual(summary["fact_checker_refutes"], 1)
        ai_res = self.clf.predict(text)
        verdict, conf, status, _, _ = compute_final_verdict(
            "text", text, claims, evs, summary, SourceProfile(), ling, ai_res, None, LLMReasoningResult(), self.settings
        )
        self.assertEqual(verdict, "FAKE")
        self.assertEqual(status, "DEBUNKED_BY_RELIABLE_SOURCES")
        self.assertGreaterEqual(conf, 80.0)

    def test_end_to_end_verdict_corroborated_real(self) -> None:
        text = "ISRO Chandrayaan-3 Vikram lander achieved a historic soft landing near the lunar south pole."
        ling = analyze_linguistics(text)
        claims = decompose_claims(text, max_claims=3)
        evs, _, summary = verify_claims_across_web(claims, self.sources, self.settings, session=_MockWebSession("support_isro"))
        self.assertGreaterEqual(summary["tier1_supports"], 2)
        ai_res = self.clf.predict(text)
        verdict, conf, status, _, _ = compute_final_verdict(
            "text", text, claims, evs, summary, SourceProfile(), ling, ai_res, None, LLMReasoningResult(), self.settings
        )
        self.assertEqual(verdict, "REAL")
        self.assertEqual(status, "CORROBORATED_BY_RELIABLE_SOURCES")
        self.assertGreaterEqual(conf, 80.0)

    def test_uncorroborated_extraordinary_whatsapp_forward_is_fake(self) -> None:
        text = "Forwarded many times: Drinking boiled onion garlic juice cures stage 4 cancer in 24 hours!"
        ling = analyze_linguistics(text)
        claims = decompose_claims(text, max_claims=3)
        evs, _, summary = verify_claims_across_web(claims, self.sources, self.settings, session=_MockWebSession("empty_reachable"))
        self.assertTrue(summary["live_reachable"])
        self.assertEqual(summary["support_score"], 0.0)
        ai_res = self.clf.predict(text)
        verdict, _, status, _, _ = compute_final_verdict(
            "text", text, claims, evs, summary, SourceProfile(), ling, ai_res, None, LLMReasoningResult(), self.settings
        )
        self.assertEqual(verdict, "FAKE")
        self.assertEqual(status, "UNCORROBORATED_HIGH_RISK_CLAIM")


if __name__ == "__main__":
    unittest.main()
