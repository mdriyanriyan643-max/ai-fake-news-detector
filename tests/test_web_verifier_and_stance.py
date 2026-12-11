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
            if self.mode == "fake_amitabh":
                xml = """<rss><channel>
                <item>
                  <title>Amitabh Bachchan falls prey to a viral death hoax - Times of India</title>
                  <link>https://news.google.com/rss/articles/5</link>
                  <description>Fans dismissed viral false rumours claiming Amitabh Bachchan died on November 30.</description>
                  <source url="https://timesofindia.indiatimes.com">Times of India</source>
                </item>
                <item>
                  <title>Amitabh Bachchan Mourns Chandra Barot's Death - NDTV</title>
                  <link>https://news.google.com/rss/articles/6</link>
                  <description>Actor Amitabh Bachchan paid tribute following the demise of director Chandra Barot.</description>
                  <source url="https://www.ndtv.com">NDTV</source>
                </item>
                <item>
                  <title>Amitabh Bachchan, Abhishek Bachchan Receive Death Threats - NDTV</title>
                  <link>https://news.google.com/rss/articles/7</link>
                  <description>Police investigated death threats made against the actor.</description>
                  <source url="https://www.ndtv.com">NDTV</source>
                </item>
                </channel></rss>"""
                return _MockResponse(200, text=xml)
            if self.mode == "real_nana":
                xml = """<rss><channel>
                <item>
                  <title>Bollywood actor Nana Patekar dies at 75 - Reuters</title>
                  <link>https://news.google.com/rss/articles/8</link>
                  <description>Actor and filmmaker Nana Patekar passed away at 75.</description>
                  <source url="https://www.reuters.com">Reuters</source>
                </item>
                <item>
                  <title>Outspoken Indian actor Nana Patekar dies suddenly at 75 - BBC News</title>
                  <link>https://news.google.com/rss/articles/9</link>
                  <description>Indian actor Nana Patekar has died at the age of 75.</description>
                  <source url="https://www.bbc.com">BBC News</source>
                </item>
                </channel></rss>"""
                return _MockResponse(200, text=xml)
            if self.mode == "fake_dhoni":
                xml = """<rss><channel>
                <item>
                  <title>From MS Dhoni's death stare to T20 World Cup heroics - Times of India</title>
                  <link>https://news.google.com/rss/articles/10</link>
                  <description>Sports roundup covering MS Dhoni in IPL.</description>
                  <source url="https://timesofindia.indiatimes.com">Times of India</source>
                </item>
                <item>
                  <title>MS Dhoni's batting drill at death: Steer Bumrah's yorkers - Indian Express</title>
                  <link>https://news.google.com/rss/articles/11</link>
                  <description>Cricket strategy on batting at death overs.</description>
                  <source url="https://indianexpress.com">The Indian Express</source>
                </item>
                </channel></rss>"""
                return _MockResponse(200, text=xml)
            if self.mode == "fake_srk":
                xml = """<rss><channel>
                <item>
                  <title>Shahrukh Khan | FAKE ALERT: No, Shah Rukh Khan did not donate Rs 45 crore - Times of India</title>
                  <link>https://news.google.com/rss/articles/12</link>
                  <description>Fact check confirms Shah Rukh Khan did not donate his wealth.</description>
                  <source url="https://timesofindia.indiatimes.com">Times of India</source>
                </item>
                <item>
                  <title>Shah Rukh Khan donates Rs 1 cr for Chennai flood victims - The Indian Express</title>
                  <link>https://news.google.com/rss/articles/13</link>
                  <description>Bollywood actor contributed relief aid for flood victims.</description>
                  <source url="https://indianexpress.com">The Indian Express</source>
                </item>
                </channel></rss>"""
                return _MockResponse(200, text=xml)
            return _MockResponse(200, text="<rss><channel></channel></rss>")

        if "bing.com/news" in url:
            if self.mode == "real_nana":
                xml = """<rss><channel>
                <item>
                  <title>Veteran actor Nana Patekar dies at 75 - NDTV</title>
                  <link>https://www.bing.com/news/apiclick.aspx?ref=FexRss&amp;aid=&amp;url=https%3A%2F%2Fwww.ndtv.com%2Findia-news%2Fnana-patekar-dies</link>
                  <description>Bollywood veteran actor Nana Patekar passed away at age 75.</description>
                </item>
                </channel></rss>"""
                return _MockResponse(200, text=xml)
            return _MockResponse(200, text="<rss><channel></channel></rss>")

        if "news.google.com/rss" in url and self.mode in ("fake_amitabh", "real_nana"):
            pass  # handled below if needed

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
            if self.mode == "fake_srk":
                return _MockResponse(
                    200,
                    json_data={
                        "query": {
                            "search": [
                                {
                                    "title": "Aishwarya Rai",
                                    "snippet": "She starred with Bollywood superstar Shah Rukh Khan in several hit films.",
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

    def test_death_hoax_rejects_living_bio_and_tributes(self) -> None:
        text = "Amitabh Bachchan passed away on 30 november 2026"
        ling = analyze_linguistics(text)
        claims = decompose_claims(text, max_claims=3)
        evs, _, summary = verify_claims_across_web(claims, self.sources, self.settings, session=_MockWebSession("fake_amitabh"))
        self.assertEqual(summary["tier1_supports"] + summary["tier2_supports"], 0)
        self.assertGreater(summary["refute_score"], 0.0)
        ai_res = self.clf.predict(text)
        verdict, _, status, _, _ = compute_final_verdict(
            "text", text, claims, evs, summary, SourceProfile(), ling, ai_res, None, LLMReasoningResult(), self.settings
        )
        self.assertEqual(verdict, "FAKE")
        self.assertEqual(status, "DEBUNKED_BY_RELIABLE_SOURCES")

    def test_misspelled_hinglish_death_news_corroborated_and_bing_unwrapped(self) -> None:
        text = "nana pataker has death ha"
        ling = analyze_linguistics(text)
        claims = decompose_claims(text, max_claims=3)
        evs, _, summary = verify_claims_across_web(claims, self.sources, self.settings, session=_MockWebSession("real_nana"))
        self.assertGreaterEqual(summary["tier1_supports"], 2)
        self.assertTrue(any(ev.domain == "ndtv.com" and ev.stance == "SUPPORTS" for ev in evs))
        ai_res = self.clf.predict(text)
        verdict, _, status, _, _ = compute_final_verdict(
            "text", text, claims, evs, summary, SourceProfile(), ling, ai_res, None, LLMReasoningResult(), self.settings
        )
        self.assertEqual(verdict, "REAL")
        self.assertEqual(status, "CORROBORATED_BY_RELIABLE_SOURCES")

    def test_uncorroborated_death_claim_is_fake(self) -> None:
        text = "Famous actor Amitabh Bachchan died on 30 november 2026"
        ling = analyze_linguistics(text)
        claims = decompose_claims(text, max_claims=3)
        evs, _, summary = verify_claims_across_web(claims, self.sources, self.settings, session=_MockWebSession("empty_reachable"))
        ai_res = self.clf.predict(text)
        verdict, _, status, _, _ = compute_final_verdict(
            "text", text, claims, evs, summary, SourceProfile(), ling, ai_res, None, LLMReasoningResult(), self.settings
        )
        self.assertEqual(verdict, "FAKE")
        self.assertEqual(status, "UNCORROBORATED_HIGH_RISK_CLAIM")

    def test_cricket_death_overs_and_stare_never_confirm_death(self) -> None:
        text = "MS Dhoni cricket has death"
        ling = analyze_linguistics(text)
        claims = decompose_claims(text, max_claims=3)
        evs, _, summary = verify_claims_across_web(claims, self.sources, self.settings, session=_MockWebSession("fake_dhoni"))
        self.assertEqual(summary["tier1_supports"] + summary["tier2_supports"], 0)
        ai_res = self.clf.predict(text)
        verdict, _, status, _, _ = compute_final_verdict(
            "text", text, claims, evs, summary, SourceProfile(), ling, ai_res, None, LLMReasoningResult(), self.settings
        )
        self.assertEqual(verdict, "FAKE")
        self.assertEqual(status, "UNCORROBORATED_HIGH_RISK_CLAIM")

    def test_donation_hoax_rejects_costar_wikis_and_partial_charity(self) -> None:
        text = "srk Shah Rukh Khan bollywood star is donated his full property"
        ling = analyze_linguistics(text)
        claims = decompose_claims(text, max_claims=3)
        evs, _, summary = verify_claims_across_web(claims, self.sources, self.settings, session=_MockWebSession("fake_srk"))
        self.assertEqual(summary["tier1_supports"] + summary["tier2_supports"], 0)
        self.assertGreater(summary["refute_score"], 0.0)
        ai_res = self.clf.predict(text)
        verdict, _, status, _, _ = compute_final_verdict(
            "text", text, claims, evs, summary, SourceProfile(), ling, ai_res, None, LLMReasoningResult(), self.settings
        )
        self.assertEqual(verdict, "FAKE")
        self.assertEqual(status, "DEBUNKED_BY_RELIABLE_SOURCES")


if __name__ == "__main__":
    unittest.main()
