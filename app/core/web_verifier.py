"""Live cross-verification engine querying reliable news wires, fact-checkers, Wikipedia, and search APIs."""

from __future__ import annotations

import html
import re
import time
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any
from urllib.parse import parse_qs, quote_plus, urlparse

import requests
from bs4 import BeautifulSoup

from app.core.models import AtomicClaim, WebEvidenceItem
from app.core.stance_matcher import evaluate_evidence_stance
from app.core.url_inspector import USER_AGENT, classify_domain, normalize_domain
from config.settings import AppSettings

_FACTCHECK_SITES_QUERY = (
    "site:pib.gov.in OR site:altnews.in OR site:boomlive.in OR site:snopes.com "
    "OR site:politifact.com OR site:factcheck.afp.com OR site:reuters.com OR site:apnews.com OR site:bbc.com"
)


def _strip_html(raw: str) -> str:
    txt = html.unescape(raw or "")
    txt = re.sub(r"<[^>]+>", " ", txt)
    return re.sub(r"\s+", " ", txt).strip()


def _parse_google_news_rss(
    xml_text: str,
    trusted_sources: dict[str, Any],
    query_used: str,
    claim_id: int,
    enable_typosquat: bool,
) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    root = ET.fromstring(xml_text)
    for item in root.findall(".//item")[:10]:
        title = _strip_html(item.findtext("title") or "")
        link = (item.findtext("link") or "").strip()
        pub_date = (item.findtext("pubDate") or "").strip()
        desc = _strip_html(item.findtext("description") or "")
        src_el = item.find("source")
        src_name = (src_el.text or "").strip() if src_el is not None and src_el.text else ""
        src_url = (src_el.attrib.get("url", "") or "").strip() if src_el is not None else ""

        domain_target = src_url or link
        tier, weight, _, _ = classify_domain(
            domain_target,
            trusted_sources,
            enable_typosquat=enable_typosquat,
            publisher_hint=src_name,
        )
        domain = normalize_domain(src_url) if src_url else normalize_domain(link)
        if domain == "news.google.com" and src_name:
            aliases = trusted_sources.get("publisher_name_aliases", {})
            domain = aliases.get(src_name.lower(), domain)

        items.append(
            {
                "source_name": src_name or domain or "Google News",
                "domain": domain,
                "trust_tier": tier,
                "source_weight": weight,
                "title": title,
                "url": link,
                "snippet": desc,
                "published_at": pub_date,
                "provider": "google_news_rss",
                "query_used": query_used,
                "claim_id": claim_id,
                "explicit_rating": "",
            }
        )
    return items


def _unwrap_bing_url(link: str) -> str:
    """Extract the real destination URL embedded inside Bing News apiclick redirect links."""
    if not link:
        return ""
    if "bing.com/news/apiclick" in link.lower():
        qs = parse_qs(urlparse(link).query)
        target = (qs.get("url") or [""])[0].strip()
        if target.startswith(("http://", "https://")):
            return target
    return link


def _parse_bing_news_rss(
    xml_text: str,
    trusted_sources: dict[str, Any],
    query_used: str,
    claim_id: int,
    enable_typosquat: bool,
) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    root = ET.fromstring(xml_text)
    for item in root.findall(".//item")[:10]:
        title = _strip_html(item.findtext("title") or "")
        raw_link = (item.findtext("link") or "").strip()
        link = _unwrap_bing_url(raw_link)
        pub_date = (item.findtext("pubDate") or "").strip()
        desc = _strip_html(item.findtext("description") or "")
        # Bing News RSS includes <News:Source> inside namespace
        src_name = ""
        for child in item:
            if child.tag.lower().endswith("source") and child.text:
                src_name = child.text.strip()
                break
        tier, weight, _, _ = classify_domain(
            link,
            trusted_sources,
            enable_typosquat=enable_typosquat,
            publisher_hint=src_name,
        )
        domain = normalize_domain(link)
        items.append(
            {
                "source_name": src_name or domain or "Bing News",
                "domain": domain,
                "trust_tier": tier,
                "source_weight": weight,
                "title": title,
                "url": link,
                "snippet": desc,
                "published_at": pub_date,
                "provider": "bing_news_rss",
                "query_used": query_used,
                "claim_id": claim_id,
                "explicit_rating": "",
            }
        )
    return items


def _query_google_news(
    query: str,
    claim_id: int,
    trusted_sources: dict[str, Any],
    settings: AppSettings,
    session: requests.Session,
    site_scoped: bool = False,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    q = f"{query} ({_FACTCHECK_SITES_QUERY})" if site_scoped else query
    url = f"https://news.google.com/rss/search?q={quote_plus(q)}&hl=en-US&gl=US&ceid=US:en"
    provider_label = "factcheck_wire_rss" if site_scoped else "google_news_rss"
    t0 = time.perf_counter()
    try:
        r = session.get(url, headers={"User-Agent": USER_AGENT}, timeout=settings.web_request_timeout_sec)
        ms = round((time.perf_counter() - t0) * 1000, 1)
        if r.status_code != 200:
            return [], {"provider": provider_label, "query": q, "status": f"HTTP_{r.status_code}", "hits": 0, "latency_ms": ms}
        parsed = _parse_google_news_rss(r.text, trusted_sources, q, claim_id, settings.enable_typosquat_detection)
        for item in parsed:
            item["provider"] = provider_label
        status = "OK" if parsed else "NO_RESULTS"
        return parsed, {"provider": provider_label, "query": q, "status": status, "hits": len(parsed), "latency_ms": ms}
    except Exception as exc:
        ms = round((time.perf_counter() - t0) * 1000, 1)
        return [], {"provider": provider_label, "query": q, "status": "NETWORK_UNREACHABLE", "hits": 0, "latency_ms": ms, "error": str(exc)}


def _query_bing_news(
    query: str,
    claim_id: int,
    trusted_sources: dict[str, Any],
    settings: AppSettings,
    session: requests.Session,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    url = f"https://www.bing.com/news/search?q={quote_plus(query)}&format=rss"
    t0 = time.perf_counter()
    try:
        r = session.get(url, headers={"User-Agent": USER_AGENT}, timeout=settings.web_request_timeout_sec)
        ms = round((time.perf_counter() - t0) * 1000, 1)
        if r.status_code != 200:
            return [], {"provider": "bing_news_rss", "query": query, "status": f"HTTP_{r.status_code}", "hits": 0, "latency_ms": ms}
        parsed = _parse_bing_news_rss(r.text, trusted_sources, query, claim_id, settings.enable_typosquat_detection)
        return parsed, {"provider": "bing_news_rss", "query": query, "status": "OK" if parsed else "NO_RESULTS", "hits": len(parsed), "latency_ms": ms}
    except Exception as exc:
        ms = round((time.perf_counter() - t0) * 1000, 1)
        return [], {"provider": "bing_news_rss", "query": query, "status": "NETWORK_UNREACHABLE", "hits": 0, "latency_ms": ms, "error": str(exc)}


def _query_wikipedia(
    query: str,
    claim_id: int,
    trusted_sources: dict[str, Any],
    settings: AppSettings,
    session: requests.Session,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    url = "https://en.wikipedia.org/w/api.php"
    params = {
        "action": "query",
        "list": "search",
        "srsearch": query,
        "srlimit": 5,
        "format": "json",
        "utf8": 1,
    }
    t0 = time.perf_counter()
    try:
        r = session.get(url, params=params, headers={"User-Agent": "VeritasGuardAI/2.0 (Verification Engine)"}, timeout=settings.web_request_timeout_sec)
        ms = round((time.perf_counter() - t0) * 1000, 1)
        if r.status_code != 200:
            return [], {"provider": "wikipedia_api", "query": query, "status": f"HTTP_{r.status_code}", "hits": 0, "latency_ms": ms}
        data = r.json()
        hits = data.get("query", {}).get("search", [])
        results: list[dict[str, Any]] = []
        tier, weight, _, _ = classify_domain("en.wikipedia.org", trusted_sources, enable_typosquat=False)
        for h in hits:
            title = h.get("title", "")
            snippet = _strip_html(h.get("snippet", ""))
            page_url = f"https://en.wikipedia.org/wiki/{quote_plus(title.replace(' ', '_'))}"
            results.append(
                {
                    "source_name": "Wikipedia",
                    "domain": "en.wikipedia.org",
                    "trust_tier": tier,
                    "source_weight": weight,
                    "title": title,
                    "url": page_url,
                    "snippet": snippet,
                    "published_at": h.get("timestamp", ""),
                    "provider": "wikipedia_api",
                    "query_used": query,
                    "claim_id": claim_id,
                    "explicit_rating": "",
                }
            )
        return results, {"provider": "wikipedia_api", "query": query, "status": "OK" if results else "NO_RESULTS", "hits": len(results), "latency_ms": ms}
    except Exception as exc:
        ms = round((time.perf_counter() - t0) * 1000, 1)
        return [], {"provider": "wikipedia_api", "query": query, "status": "NETWORK_UNREACHABLE", "hits": 0, "latency_ms": ms, "error": str(exc)}


def _query_duckduckgo(
    query: str,
    claim_id: int,
    trusted_sources: dict[str, Any],
    settings: AppSettings,
    session: requests.Session,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    url = "https://html.duckduckgo.com/html/"
    t0 = time.perf_counter()
    try:
        r = session.post(url, data={"q": query}, headers={"User-Agent": USER_AGENT}, timeout=settings.web_request_timeout_sec)
        ms = round((time.perf_counter() - t0) * 1000, 1)
        if r.status_code != 200:
            return [], {"provider": "duckduckgo_web", "query": query, "status": f"HTTP_{r.status_code}", "hits": 0, "latency_ms": ms}
        soup = BeautifulSoup(r.text, "html.parser")
        results: list[dict[str, Any]] = []
        for res in soup.select(".result")[:8]:
            a = res.select_one("a.result__a")
            snip = res.select_one(".result__snippet")
            if not a:
                continue
            href = (a.get("href") or "").strip()
            title = a.get_text(" ", strip=True)
            snippet = snip.get_text(" ", strip=True) if snip else ""
            tier, weight, _, _ = classify_domain(href, trusted_sources, enable_typosquat=settings.enable_typosquat_detection)
            dom = normalize_domain(href)
            results.append(
                {
                    "source_name": dom or "Web Result",
                    "domain": dom,
                    "trust_tier": tier,
                    "source_weight": weight,
                    "title": title,
                    "url": href,
                    "snippet": snippet,
                    "published_at": "",
                    "provider": "duckduckgo_web",
                    "query_used": query,
                    "claim_id": claim_id,
                    "explicit_rating": "",
                }
            )
        return results, {"provider": "duckduckgo_web", "query": query, "status": "OK" if results else "NO_RESULTS", "hits": len(results), "latency_ms": ms}
    except Exception as exc:
        ms = round((time.perf_counter() - t0) * 1000, 1)
        return [], {"provider": "duckduckgo_web", "query": query, "status": "NETWORK_UNREACHABLE", "hits": 0, "latency_ms": ms, "error": str(exc)}


def _query_google_factcheck_api(
    query: str,
    claim_id: int,
    trusted_sources: dict[str, Any],
    settings: AppSettings,
    session: requests.Session,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    if not settings.google_factcheck_api_key:
        return [], {"provider": "google_factcheck_api", "query": query, "status": "SKIPPED_NO_KEY", "hits": 0, "latency_ms": 0.0}
    url = "https://factchecktools.googleapis.com/v1alpha1/claims:search"
    params = {"query": query, "key": settings.google_factcheck_api_key, "pageSize": 6}
    t0 = time.perf_counter()
    try:
        r = session.get(url, params=params, timeout=settings.web_request_timeout_sec)
        ms = round((time.perf_counter() - t0) * 1000, 1)
        if r.status_code != 200:
            return [], {"provider": "google_factcheck_api", "query": query, "status": f"HTTP_{r.status_code}", "hits": 0, "latency_ms": ms}
        claims_data = r.json().get("claims", [])
        results: list[dict[str, Any]] = []
        for c in claims_data:
            ctext = c.get("text", "")
            for rev in c.get("claimReview", []):
                pub = rev.get("publisher", {}) or {}
                pub_name = pub.get("name", "") or pub.get("site", "Fact Checker")
                rev_url = rev.get("url", "")
                rating = rev.get("textualRating", "")
                title = rev.get("title", "") or ctext
                tier, weight, _, _ = classify_domain(rev_url, trusted_sources, publisher_hint=pub_name)
                if tier == "UNKNOWN":
                    tier, weight = "FACT_CHECKER", 0.94
                results.append(
                    {
                        "source_name": pub_name,
                        "domain": normalize_domain(rev_url),
                        "trust_tier": tier,
                        "source_weight": weight,
                        "title": title,
                        "url": rev_url,
                        "snippet": f"Claim checked: {ctext} | Rating: {rating}",
                        "published_at": rev.get("reviewDate", ""),
                        "provider": "google_factcheck_api",
                        "query_used": query,
                        "claim_id": claim_id,
                        "explicit_rating": rating,
                    }
                )
        return results, {"provider": "google_factcheck_api", "query": query, "status": "OK" if results else "NO_RESULTS", "hits": len(results), "latency_ms": ms}
    except Exception as exc:
        ms = round((time.perf_counter() - t0) * 1000, 1)
        return [], {"provider": "google_factcheck_api", "query": query, "status": "NETWORK_UNREACHABLE", "hits": 0, "latency_ms": ms, "error": str(exc)}


def verify_claims_across_web(
    claims: list[AtomicClaim],
    trusted_sources: dict[str, Any],
    settings: AppSettings,
    session: requests.Session | None = None,
) -> tuple[list[WebEvidenceItem], list[dict[str, Any]], dict[str, Any]]:
    """
    Query reliable news wires, fact-checkers, Wikipedia, and search portals in parallel,
    score stance per claim, and update each AtomicClaim's verdict.
    """
    if not settings.enable_live_web_verification or not claims:
        return [], [{"provider": "web_verifier", "query": "", "status": "DISABLED", "hits": 0, "latency_ms": 0.0}], {
            "live_reachable": False,
            "total_hits": 0,
            "reliable_hits": 0,
            "support_score": 0.0,
            "refute_score": 0.0,
            "fact_checker_refutes": 0,
            "tier1_supports": 0,
            "tier2_supports": 0,
        }

    client = session or requests.Session()
    raw_hits: list[dict[str, Any]] = []
    checks_log: list[dict[str, Any]] = []

    tasks = []
    # Query top 3 claims cleanly to keep latency crisp while verifying broadly
    for claim in claims[:3]:
        if not claim.search_queries:
            continue
        primary_q = claim.search_queries[0]
        fc_q = claim.search_queries[1] if len(claim.search_queries) > 1 else f"{primary_q} fact check"
        undated_fc_q = claim.search_queries[2] if len(claim.search_queries) > 2 else ""

        tasks.append((_query_google_news, (primary_q, claim.claim_id, trusted_sources, settings, client, False)))
        tasks.append((_query_google_news, (primary_q, claim.claim_id, trusted_sources, settings, client, True)))
        tasks.append((_query_bing_news, (primary_q, claim.claim_id, trusted_sources, settings, client)))
        tasks.append((_query_wikipedia, (primary_q, claim.claim_id, trusted_sources, settings, client)))
        tasks.append((_query_duckduckgo, (undated_fc_q or fc_q, claim.claim_id, trusted_sources, settings, client)))
        if undated_fc_q and undated_fc_q != primary_q:
            undated_core = re.sub(r"\bfact\s+check$", "", undated_fc_q, flags=re.IGNORECASE).strip()
            if undated_core and undated_core.lower() != primary_q.lower():
                tasks.append((_query_google_news, (undated_core, claim.claim_id, trusted_sources, settings, client, False)))
        if settings.google_factcheck_api_key:
            tasks.append((_query_google_factcheck_api, (primary_q, claim.claim_id, trusted_sources, settings, client)))

    with ThreadPoolExecutor(max_workers=6) as pool:
        futures = [pool.submit(fn, *args) for fn, args in tasks]
        for fut in as_completed(futures):
            try:
                items, log_entry = fut.result()
                raw_hits.extend(items)
                checks_log.append(log_entry)
            except Exception as exc:
                checks_log.append({"provider": "worker", "query": "", "status": "ERROR", "hits": 0, "latency_ms": 0.0, "error": str(exc)})

    # Deduplicate by (claim_id, normalized title + domain)
    claim_map = {c.claim_id: c for c in claims}
    seen_keys: set[tuple[int, str, str]] = set()
    evaluated_items: list[WebEvidenceItem] = []

    for item in raw_hits:
        cid = item["claim_id"]
        claim = claim_map.get(cid)
        if not claim:
            continue
        dedup_key = (cid, item["domain"], re.sub(r"\W+", "", item["title"].lower())[:60])
        if dedup_key in seen_keys:
            continue
        seen_keys.add(dedup_key)

        # Skip social/satire sources from acting as reliable corroboration
        rel, stance, s_conf, reasons = evaluate_evidence_stance(
            claim_text=claim.text,
            claim_entities=claim.entities,
            title=item["title"],
            snippet=item["snippet"],
            trust_tier=item["trust_tier"],
            explicit_rating=item.get("explicit_rating", ""),
            domain=item.get("domain", ""),
        )
        if item["trust_tier"] in ("SOCIAL", "SATIRE_HOAX", "TYPOSQUAT") and stance == "SUPPORTS":
            stance = "NEUTRAL"
            s_conf = 0.2
            reasons.append(f"Downgraded support from {item['trust_tier']} source")

        ev = WebEvidenceItem(
            source_name=item["source_name"],
            domain=item["domain"],
            trust_tier=item["trust_tier"],
            source_weight=item["source_weight"],
            title=item["title"],
            url=item["url"],
            snippet=item["snippet"],
            published_at=item["published_at"],
            provider=item["provider"],
            query_used=item["query_used"],
            claim_id=cid,
            relevance_score=rel,
            stance=stance,
            stance_confidence=s_conf,
            stance_reasons=reasons,
        )
        evaluated_items.append(ev)

    # Sort highest quality & decisive evidence first
    def _rank_key(ev: WebEvidenceItem) -> float:
        stance_mult = 1.45 if ev.stance == "REFUTES" else (1.25 if ev.stance == "SUPPORTS" else 0.5)
        return stance_mult * ev.source_weight * max(0.15, ev.relevance_score) * max(0.25, ev.stance_confidence)

    evaluated_items.sort(key=_rank_key, reverse=True)
    capped_items = evaluated_items[: settings.web_max_sources_per_claim * max(1, min(len(claims), 3))]

    # Aggregate stance per claim
    for claim in claims:
        c_evs = [e for e in capped_items if e.claim_id == claim.claim_id and e.relevance_score >= 0.24]
        sup = [e for e in c_evs if e.stance == "SUPPORTS" and e.trust_tier in ("TIER1", "TIER2", "FACT_CHECKER")]
        ref = [e for e in c_evs if e.stance == "REFUTES" and e.trust_tier in ("TIER1", "TIER2", "FACT_CHECKER", "UNKNOWN")]
        claim.support_count = len(sup)
        claim.refute_count = len(ref)
        claim.top_evidence_urls = [e.url for e in (ref + sup)[:4] if e.url]

        sup_strength = sum(e.source_weight * e.stance_confidence * e.relevance_score for e in sup)
        ref_strength = sum(e.source_weight * e.stance_confidence * e.relevance_score * (1.3 if e.trust_tier == "FACT_CHECKER" else 1.0) for e in ref)

        if ref_strength > 0.35 and ref_strength >= sup_strength * 0.85:
            claim.verdict = "REFUTED"
            claim.confidence = min(0.98, round(0.55 + ref_strength * 0.28, 3))
        elif sup_strength > 0.40 and ref_strength < 0.25:
            claim.verdict = "SUPPORTED"
            claim.confidence = min(0.96, round(0.52 + sup_strength * 0.25, 3))
        elif sup_strength > 0 and ref_strength > 0:
            claim.verdict = "MIXED"
            claim.confidence = 0.5
        else:
            claim.verdict = "UNVERIFIED"
            claim.confidence = 0.25

    live_reachable = any(c.get("status") in ("OK", "NO_RESULTS") for c in checks_log)
    reliable_hits = sum(1 for e in capped_items if e.trust_tier in ("FACT_CHECKER", "TIER1", "TIER2") and e.relevance_score >= 0.25)

    total_sup = sum(e.source_weight * e.stance_confidence * e.relevance_score for e in capped_items if e.stance == "SUPPORTS" and e.trust_tier in ("TIER1", "TIER2", "FACT_CHECKER"))
    total_ref = sum(e.source_weight * e.stance_confidence * e.relevance_score * (1.35 if e.trust_tier == "FACT_CHECKER" else 1.0) for e in capped_items if e.stance == "REFUTES" and e.trust_tier in ("TIER1", "TIER2", "FACT_CHECKER", "UNKNOWN"))

    fact_checker_refutes = sum(
        1
        for e in capped_items
        if e.stance == "REFUTES"
        and (
            e.trust_tier == "FACT_CHECKER"
            or any(tag in f"{e.title} {e.snippet}".lower() for tag in ("pib fact check", "fact check", "fact-check", "alt news", "boom live", "snopes", "afp fact check"))
        )
    )

    summary = {
        "live_reachable": live_reachable,
        "total_hits": len(capped_items),
        "reliable_hits": reliable_hits,
        "support_score": round(total_sup, 3),
        "refute_score": round(total_ref, 3),
        "fact_checker_refutes": fact_checker_refutes,
        "tier1_supports": sum(1 for e in capped_items if e.stance == "SUPPORTS" and e.trust_tier == "TIER1"),
        "tier2_supports": sum(1 for e in capped_items if e.stance == "SUPPORTS" and e.trust_tier == "TIER2"),
    }
    return capped_items, checks_log, summary
