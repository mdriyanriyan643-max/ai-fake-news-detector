"""Unit tests for URL inspector, domain tiers, typosquatting, SSRF guard, and HTML parsing."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.core.url_inspector import (
    classify_domain,
    extract_claim_from_url_slug,
    inspect_url,
    is_safe_public_url,
    parse_article_html,
)
from config.settings import load_trusted_sources


class _FakeResp:
    def __init__(self, url: str, status_code: int, text: str) -> None:
        self.url = url
        self.status_code = status_code
        self.text = text
        self.history = []


class _FakeSession:
    def __init__(self, resp: _FakeResp) -> None:
        self._resp = resp

    def get(self, url, **kwargs):
        return self._resp


class TestUrlInspector(unittest.TestCase):
    def setUp(self) -> None:
        self.sources = load_trusted_sources()

    def test_domain_classification_tiers(self) -> None:
        self.assertEqual(classify_domain("https://www.reuters.com/world/story", self.sources)[0], "TIER1")
        self.assertEqual(classify_domain("https://pib.gov.in/PressRelease.aspx", self.sources)[0], "FACT_CHECKER")
        self.assertEqual(classify_domain("https://www.altnews.in/fact-check", self.sources)[0], "FACT_CHECKER")
        self.assertEqual(classify_domain("https://www.thehindu.com/news", self.sources)[0], "TIER2")
        self.assertEqual(classify_domain("https://theonion.com/article", self.sources)[0], "SATIRE_HOAX")
        self.assertEqual(classify_domain("https://reuters-breaking-news.xyz/hoax", self.sources)[0], "TYPOSQUAT")

    def test_ssrf_blocks_private_hosts(self) -> None:
        self.assertFalse(is_safe_public_url("http://127.0.0.1:8080/admin")[0])
        self.assertFalse(is_safe_public_url("http://169.254.169.254/latest/meta-data")[0])
        self.assertFalse(is_safe_public_url("file:///etc/passwd")[0])
        self.assertTrue(is_safe_public_url("https://www.bbc.com/news")[0])

    def test_html_article_parsing_and_slug_fallback(self) -> None:
        html = """
        <html><head>
          <title>ISRO Aditya-L1 Reaches L1 Orbit</title>
          <meta name="author" content="Science Desk" />
          <script type="application/ld+json">
            {"@type":"NewsArticle","headline":"ISRO Aditya-L1 Reaches Orbit","datePublished":"2026-01-06"}
          </script>
        </head><body>
          <nav>Home | Menu | Privacy Policy</nav>
          <article>
            <p>ISRO confirmed that the Aditya-L1 solar observatory entered halo orbit cleanly.</p>
            <p>Scientists verified all onboard instruments are transmitting nominal telemetry.</p>
          </article>
          <footer>Accept cookies. All rights reserved.</footer>
        </body></html>
        """
        parsed = parse_article_html(html, "https://www.thehindu.com/sci-tech/aditya-l1", self.sources)
        self.assertEqual(parsed["title"], "ISRO Aditya-L1 Reaches Orbit")
        self.assertEqual(parsed["author"], "Science Desk")
        self.assertIn("halo orbit", parsed["body_text"])
        self.assertNotIn("Accept cookies", parsed["body_text"])

        slug = extract_claim_from_url_slug("https://fake-news.xyz/rbi-bans-500-rupee-notes.html")
        self.assertEqual(slug, "rbi bans 500 rupee notes")

    def test_inspect_url_with_mocked_session(self) -> None:
        fake_html = "<html><head><title>RBI Clarifies Rumors</title></head><body><article><p>RBI stated Rs 500 notes remain legal tender and dismissed WhatsApp hoaxes.</p></article></body></html>"
        res = inspect_url(
            "https://www.reuters.com/world/india/rbi-notes",
            self.sources,
            session=_FakeSession(_FakeResp("https://www.reuters.com/world/india/rbi-notes", 200, fake_html)),
        )
        self.assertEqual(res["fetch_status"], "OK")
        self.assertEqual(res["source_profile"].trust_tier, "TIER1")
        self.assertIn("legal tender", res["extracted_text"])


if __name__ == "__main__":
    unittest.main()
