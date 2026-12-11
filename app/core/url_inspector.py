"""URL scraping, redirect tracing, domain credibility profiling, and typosquat detection."""

from __future__ import annotations

import ipaddress
import json
import re
import socket
from typing import Any
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup

from app.core.models import SourceProfile

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)


def normalize_domain(host_or_url: str) -> str:
    """Extract normalized lowercase domain without leading www."""
    text = (host_or_url or "").strip().lower()
    if not text:
        return ""
    if "://" in text:
        text = urlparse(text).netloc.lower()
    text = text.split("@")[-1].split(":")[0]
    if text.startswith("www."):
        text = text[4:]
    return text.strip(".")


def _levenshtein(a: str, b: str) -> int:
    if a == b:
        return 0
    if len(a) < len(b):
        a, b = b, a
    if not b:
        return len(a)
    prev = list(range(len(b) + 1))
    for i, ch_a in enumerate(a, start=1):
        curr = [i]
        for j, ch_b in enumerate(b, start=1):
            cost = 0 if ch_a == ch_b else 1
            curr.append(min(curr[-1] + 1, prev[j] + 1, prev[j - 1] + cost))
        prev = curr
    return prev[-1]


def _domain_matches(domain: str, candidates: list[str]) -> bool:
    for c in candidates:
        c_norm = normalize_domain(c)
        if not c_norm:
            continue
        if domain == c_norm or domain.endswith("." + c_norm):
            return True
    return False


def detect_typosquatting(domain: str, trusted_sources: dict[str, Any]) -> str:
    """Detect lookalike or spoofed domains mimicking major outlets."""
    if not domain:
        return ""
    known_legit = (
        trusted_sources.get("tier1_official_and_wires", [])
        + trusted_sources.get("tier2_established_news", [])
        + trusted_sources.get("fact_checkers", [])
    )
    known_set = {normalize_domain(d) for d in known_legit}
    if domain in known_set or any(domain.endswith("." + k) for k in known_set):
        return ""

    # Check brand-prefix spoofing like reuters-news.xyz, bbc-breaking.co, pib-factcheck.online
    domain_root = domain.split(".")[0]
    for legit in known_set:
        legit_root = legit.split(".")[0]
        if len(legit_root) < 4:
            continue
        # Edit distance 1 or 2 against full domain (e.g. reuterss.com, bbcnews -> skip short generic)
        if abs(len(domain) - len(legit)) <= 2 and _levenshtein(domain, legit) in (1, 2):
            return legit
        # Hyphenated brand impersonation
        if legit_root in domain_root and domain_root != legit_root and (
            "-" in domain_root or any(tag in domain_root for tag in ("news", "live", "fact", "breaking", "alert", "gov", "official"))
        ):
            return legit
    return ""


def classify_domain(
    url_or_domain: str,
    trusted_sources: dict[str, Any],
    enable_typosquat: bool = True,
    publisher_hint: str = "",
) -> tuple[str, float, str, list[str]]:
    """Classify a domain/publisher into a credibility tier and base weight (0..1)."""
    domain = normalize_domain(url_or_domain)
    flags: list[str] = []

    if (not domain or domain == "news.google.com") and publisher_hint:
        aliases = trusted_sources.get("publisher_name_aliases", {})
        hint_key = publisher_hint.strip().lower()
        if hint_key in aliases:
            domain = normalize_domain(aliases[hint_key])

    full_lower = (url_or_domain or "").lower()
    fact_checkers = trusted_sources.get("fact_checkers", [])
    tier1 = trusted_sources.get("tier1_official_and_wires", [])
    tier2 = trusted_sources.get("tier2_established_news", [])
    social = trusted_sources.get("social_unverified", [])
    satire = trusted_sources.get("satire_and_known_hoax", [])
    official_tlds = trusted_sources.get("official_tld_suffixes", [])
    high_risk_tlds = trusted_sources.get("high_risk_tlds", [])

    # Check specific Reuters / AP fact-check URL paths first
    if "reuters.com/fact-check" in full_lower or "apnews.com/ap-fact-check" in full_lower:
        return "FACT_CHECKER", 0.96, "", ["IFCN / Wire Fact-Check Portal"]

    if _domain_matches(domain, satire):
        return "SATIRE_HOAX", 0.08, "", ["Listed satire or known misinformation domain"]

    if _domain_matches(domain, fact_checkers):
        return "FACT_CHECKER", 0.96, "", ["Verified Fact-Checking Organization"]

    if _domain_matches(domain, tier1) or any(domain.endswith(suf) for suf in official_tlds):
        return "TIER1", 0.94, "", ["Tier-1 Official Institution or Wire Service"]

    if _domain_matches(domain, tier2):
        return "TIER2", 0.84, "", ["Tier-2 Established News / Reference Source"]

    if enable_typosquat:
        spoof_target = detect_typosquatting(domain, trusted_sources)
        if spoof_target:
            return "TYPOSQUAT", 0.12, spoof_target, [f"Possible typosquatting / impersonation of {spoof_target}"]

    if _domain_matches(domain, social):
        return "SOCIAL", 0.28, "", ["Unverified Social Media / Messaging Platform"]

    if any(domain.endswith(tld) for tld in high_risk_tlds):
        flags.append("High-risk or disposable top-level domain")
        return "UNKNOWN", 0.25, "", flags

    return "UNKNOWN", 0.48, "", ["Unlisted independent or unverified domain"]


def is_safe_public_url(url: str) -> tuple[bool, str]:
    """Validate URL scheme and block internal/private SSRF targets."""
    try:
        parsed = urlparse(url)
    except Exception:
        return False, "Malformed URL"
    if parsed.scheme not in {"http", "https"}:
        return False, f"Unsupported scheme '{parsed.scheme}'"
    host = parsed.hostname
    if not host:
        return False, "Missing hostname"
    if host.lower() in {"localhost", "127.0.0.1", "::1", "0.0.0.0"} or host.lower().endswith(".local"):
        return False, "Private/local hostnames are blocked for safety"
    try:
        ip = ipaddress.ip_address(host)
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
            return False, "Private or reserved IP targets are blocked"
    except ValueError:
        # Domain name: try resolving quickly to guard DNS rebinding to loopback/private IP
        try:
            resolved = socket.gethostbyname(host)
            ip = ipaddress.ip_address(resolved)
            if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
                return False, "Domain resolves to private/internal IP"
        except Exception:
            # Offline environment or DNS failure handled downstream cleanly
            pass
    return True, ""


def extract_claim_from_url_slug(url: str) -> str:
    """Recover readable claim words from URL path slug if page cannot be fetched."""
    parsed = urlparse(url)
    slug = parsed.path.strip("/")
    if not slug:
        return ""
    parts = [p for p in slug.split("/") if p and not p.isdigit() and len(p) > 3]
    tail = parts[-1] if parts else slug
    tail = re.sub(r"\.(html?|php|aspx?|jsp)$", "", tail, flags=re.IGNORECASE)
    cleaned = re.sub(r"[-_]+", " ", tail)
    cleaned = re.sub(r"\b[0-9a-f]{8,}\b", "", cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def _extract_json_ld_metadata(soup: BeautifulSoup) -> dict[str, str]:
    meta: dict[str, str] = {}
    for script in soup.find_all("script", attrs={"type": "application/ld+json"}):
        raw = script.string or script.get_text() or ""
        if not raw.strip():
            continue
        try:
            data = json.loads(raw)
        except Exception:
            continue
        items = data if isinstance(data, list) else [data]
        for item in items:
            if not isinstance(item, dict):
                continue
            if "@graph" in item and isinstance(item["@graph"], list):
                items.extend([g for g in item["@graph"] if isinstance(g, dict)])
            item_type = str(item.get("@type", "")).lower()
            if any(t in item_type for t in ("article", "news", "report", "claimreview", "webpage")):
                if item.get("headline") and not meta.get("headline"):
                    meta["headline"] = str(item["headline"]).strip()
                if item.get("datePublished") and not meta.get("published_at"):
                    meta["published_at"] = str(item["datePublished"]).strip()
                if item.get("description") and not meta.get("description"):
                    meta["description"] = str(item["description"]).strip()
                author = item.get("author")
                if isinstance(author, dict) and author.get("name"):
                    meta.setdefault("author", str(author["name"]).strip())
                elif isinstance(author, list) and author and isinstance(author[0], dict):
                    meta.setdefault("author", str(author[0].get("name", "")).strip())
                publisher = item.get("publisher")
                if isinstance(publisher, dict) and publisher.get("name"):
                    meta.setdefault("publisher", str(publisher["name"]).strip())
                if "claimreview" in item_type:
                    meta["has_claim_review"] = "true"
                    rating = item.get("reviewRating")
                    if isinstance(rating, dict) and rating.get("alternateName"):
                        meta["claim_review_rating"] = str(rating["alternateName"]).strip()
    return meta


def parse_article_html(html: str, final_url: str, trusted_sources: dict[str, Any]) -> dict[str, Any]:
    """Parse title, metadata, and clean main article text from HTML."""
    soup = BeautifulSoup(html, "html.parser")
    json_ld = _extract_json_ld_metadata(soup)

    og_title = soup.find("meta", property="og:title")
    og_desc = soup.find("meta", property="og:description") or soup.find("meta", attrs={"name": "description"})
    meta_author = soup.find("meta", attrs={"name": "author"})
    meta_pub = soup.find("meta", property="article:published_time")
    canonical = soup.find("link", rel="canonical")

    title = (
        json_ld.get("headline")
        or (og_title.get("content", "").strip() if og_title else "")
        or (soup.title.get_text(" ", strip=True) if soup.title else "")
    )
    description = json_ld.get("description") or (og_desc.get("content", "").strip() if og_desc else "")
    author = json_ld.get("author") or (meta_author.get("content", "").strip() if meta_author else "")
    published_at = json_ld.get("published_at") or (meta_pub.get("content", "").strip() if meta_pub else "")
    canonical_url = canonical.get("href", "").strip() if canonical else final_url

    # Strip non-content elements before paragraph extraction
    for tag in soup(["script", "style", "noscript", "svg", "nav", "footer", "header", "aside", "form"]):
        tag.decompose()

    article_root = soup.find("article") or soup.find("main") or soup.body or soup
    paragraphs: list[str] = []
    seen: set[str] = set()
    for p in article_root.find_all(["p", "h1", "h2", "li"]):
        txt = re.sub(r"\s+", " ", p.get_text(" ", strip=True))
        if len(txt) < 30:
            continue
        low = txt.lower()
        if any(noise in low for noise in (
            "accept cookies", "privacy policy", "subscribe now", "sign up for",
            "all rights reserved", "read more ", "related stories", "more stories from",
            "access 10 free stories", "sign-up/manage", "terms & condition", "get notified by email",
        )):
            continue
        if txt not in seen:
            seen.add(txt)
            paragraphs.append(txt)

    body_text = "\n".join(paragraphs[:35])
    if not body_text and description:
        body_text = description

    return {
        "title": title,
        "description": description,
        "body_text": body_text,
        "author": author,
        "published_at": published_at,
        "canonical_url": canonical_url,
        "publisher": json_ld.get("publisher", ""),
        "json_ld": json_ld,
    }


def inspect_url(
    url: str,
    trusted_sources: dict[str, Any],
    timeout_sec: int = 8,
    enable_typosquat: bool = True,
    session: requests.Session | None = None,
) -> dict[str, Any]:
    """Fetch, trace redirects, inspect credibility, and extract text from a news URL."""
    url = url.strip()
    if not re.match(r"^https?://", url, flags=re.IGNORECASE):
        url = "https://" + url

    domain = normalize_domain(url)
    tier, cred_score, spoof_target, flags = classify_domain(url, trusted_sources, enable_typosquat=enable_typosquat)
    is_https = url.lower().startswith("https://")
    if not is_https:
        flags.append("Insecure HTTP link (missing TLS/HTTPS)")
        cred_score = max(0.05, cred_score - 0.12)

    profile = SourceProfile(
        url=url,
        final_url=url,
        domain=domain,
        trust_tier=tier,
        credibility_score=round(cred_score, 3),
        is_https=is_https,
        typosquat_target=spoof_target,
        flags=flags,
    )

    safe, reason = is_safe_public_url(url)
    if not safe:
        slug_text = extract_claim_from_url_slug(url)
        return {
            "fetch_status": "BLOCKED_SAFETY",
            "error": reason,
            "source_profile": profile,
            "title": slug_text,
            "extracted_text": slug_text,
        }

    client = session or requests.Session()
    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
    }

    try:
        resp = client.get(url, headers=headers, timeout=timeout_sec, allow_redirects=True)
        final_url = str(resp.url or url)
        redirects = [str(r.url) for r in getattr(resp, "history", [])] + ([final_url] if final_url != url else [])
        final_domain = normalize_domain(final_url)
        f_tier, f_score, f_spoof, f_flags = classify_domain(
            final_url, trusted_sources, enable_typosquat=enable_typosquat
        )
        f_https = final_url.lower().startswith("https://")
        if not f_https:
            f_flags.append("Final destination uses insecure HTTP")
            f_score = max(0.05, f_score - 0.12)

        profile = SourceProfile(
            url=url,
            final_url=final_url,
            domain=final_domain,
            trust_tier=f_tier,
            credibility_score=round(f_score, 3),
            is_https=f_https,
            redirects=redirects,
            typosquat_target=f_spoof,
            flags=f_flags,
        )

        if resp.status_code >= 400:
            slug_text = extract_claim_from_url_slug(final_url)
            profile.flags.append(f"HTTP {resp.status_code} when fetching URL; fell back to URL slug + web search")
            return {
                "fetch_status": f"HTTP_{resp.status_code}",
                "error": f"Site returned HTTP {resp.status_code}",
                "source_profile": profile,
                "title": slug_text,
                "extracted_text": slug_text,
            }

        parsed = parse_article_html(resp.text, final_url, trusted_sources)
        if not parsed["author"]:
            profile.flags.append("No explicit author byline found in HTML metadata")
        if not parsed["published_at"]:
            profile.flags.append("No publication timestamp found in HTML metadata")
        profile.metadata = {
            "author": parsed["author"],
            "published_at": parsed["published_at"],
            "canonical_url": parsed["canonical_url"],
            "publisher": parsed["publisher"],
            "http_status": resp.status_code,
        }

        combined = "\n".join(
            part for part in [parsed["title"], parsed["description"], parsed["body_text"]] if part
        ).strip()
        if not combined:
            combined = extract_claim_from_url_slug(final_url)

        return {
            "fetch_status": "OK",
            "error": "",
            "source_profile": profile,
            "title": parsed["title"] or extract_claim_from_url_slug(final_url),
            "extracted_text": combined,
        }
    except Exception as exc:
        slug_text = extract_claim_from_url_slug(url)
        profile.flags.append(f"URL fetch failed ({type(exc).__name__}); using URL slug + web verification")
        return {
            "fetch_status": "FETCH_ERROR",
            "error": str(exc),
            "source_profile": profile,
            "title": slug_text,
            "extracted_text": slug_text,
        }
