"""Evidence relevance and NLI-style stance classification (SUPPORTS vs REFUTES vs NEUTRAL)."""

from __future__ import annotations

import re
from typing import Iterable

from app.core.text_analyzer import _STOPWORDS

_REFUTE_STRONG_PHRASES = [
    r"\bfact[\s-]?check\b",
    r"\bpib fact check\b",
    r"\bfake news\b",
    r"\bclaim is fake\b",
    r"\bnews is fake\b",
    r"\bis fake\b",
    r"\bis false\b",
    r"\bfalse claim\b",
    r"\bmisleading claim\b",
    r"\bviral (?:claim|message|post|video|forward)\b",
    r"\btruth behind\b",
    r"\breality behind\b",
    r"\bknow (?:the )?truth\b",
    r"\bhere'?s the truth\b",
    r"\bclarifies\b",
    r"\bhoax\b",
    r"\bdebunk(?:ed|s|ing)?\b",
    r"\bdoctored\b",
    r"\bmorphed\b",
    r"\baltered (?:image|video|photo|screenshot)\b",
    r"\bedited (?:image|video|photo|screenshot)\b",
    r"\bfabricated\b",
    r"\bno evidence\b",
    r"\bno truth\b",
    r"\bbaseless\b",
    r"\bunfounded\b",
    r"\bnot true\b",
    r"\bnever happened\b",
    r"\bdid not (?:announce|ban|issue|say|confirm|approve)\b",
    r"\bhas not (?:announced|banned|issued|confirmed)\b",
    r"\bdenies\b",
    r"\bdismisses\b",
    r"\brumou?rs?\b",
    r"\bmisattributed\b",
    r"\bold (?:video|photo|image) shared as\b",
    r"\bscam alert\b",
    r"\bphishing\b",
    r"\bsatire\b",
]

_REFUTE_RATING_TOKENS = {
    "false", "fake", "pants on fire", "misleading", "altered", "fabricated",
    "satire", "unproven", "mostly false", "incorrect", "debunked", "scam",
}

_SUPPORT_RATING_TOKENS = {
    "true", "mostly true", "correct", "accurate", "verified",
}

_CONTRADICTION_PAIRS = [
    ({"ban", "banned", "discontinue", "discontinued", "abolish", "shut", "closed", "cancelled", "canceled"},
     {"legal tender", "not banned", "will not be banned", "no plan to ban", "remain valid", "continues", "operating normally", "clarifies", "false"}),
    ({"died", "dead", "passed away", "killed"},
     {"alive", "well", "death hoax", "not dead", "dispels", "false"}),
    ({"cure", "cures", "cured"},
     {"no cure", "does not cure", "cannot cure", "unproven", "myth", "false"}),
    ({"free", "giveaway", "prize"},
     {"scam", "fraud", "phishing", "beware", "fake"}),
]


def _content_tokens(text: str) -> set[str]:
    words = re.findall(r"[A-Za-z0-9\u20b9$%]+", (text or "").lower())
    return {w for w in words if len(w) >= 2 and w not in _STOPWORDS}


def _number_tokens(text: str) -> set[str]:
    return set(re.findall(r"\b\d+(?:[.,]\d+)?\b", text or ""))


def evaluate_evidence_stance(
    claim_text: str,
    claim_entities: Iterable[str],
    title: str,
    snippet: str,
    trust_tier: str,
    explicit_rating: str = "",
) -> tuple[float, str, float, list[str]]:
    """
    Score relevance (0..1) and classify stance: SUPPORTS | REFUTES | NEUTRAL.
    Crucially distinguishes fact-checker debunk articles from supporting news coverage.
    """
    claim_tokens = _content_tokens(claim_text)
    ev_text = f"{title} {snippet}".strip()
    ev_tokens = _content_tokens(ev_text)

    if not claim_tokens or not ev_tokens:
        return 0.0, "NEUTRAL", 0.0, ["Insufficient token overlap"]

    overlap = claim_tokens & ev_tokens
    recall = len(overlap) / max(1, len(claim_tokens))

    # Entity matching bonus/guard
    entity_tokens = set()
    for ent in claim_entities:
        entity_tokens |= _content_tokens(ent)
    ent_overlap = entity_tokens & ev_tokens
    ent_ratio = (len(ent_overlap) / len(entity_tokens)) if entity_tokens else 0.5

    # Number matching
    c_nums = _number_tokens(claim_text)
    e_nums = _number_tokens(ev_text)
    num_overlap = c_nums & e_nums

    relevance = min(
        1.0,
        round(recall * 0.68 + ent_ratio * 0.24 + (0.12 if num_overlap else 0.0), 3),
    )

    # Guard: if claim has specific named entities and NONE match the evidence, it's off-topic
    if entity_tokens and len(ent_overlap) == 0 and recall < 0.45:
        return min(relevance, 0.22), "NEUTRAL", 0.15, ["Key claim entities missing from source"]

    if relevance < 0.24:
        return relevance, "NEUTRAL", 0.2, [f"Low topical overlap ({int(relevance * 100)}%)"]

    ev_low = ev_text.lower()
    claim_low = claim_text.lower()
    reasons: list[str] = [f"Topical match ({len(overlap)} shared terms, {int(relevance * 100)}% relevance)"]

    # 1. Explicit Google FactCheck ClaimReview rating
    if explicit_rating:
        rating_low = explicit_rating.lower().strip()
        if any(tok in rating_low for tok in _REFUTE_RATING_TOKENS):
            reasons.append(f"Fact-check ClaimReview rating: '{explicit_rating}'")
            return relevance, "REFUTES", min(0.98, round(0.76 + relevance * 0.2, 3)), reasons
        if any(tok in rating_low for tok in _SUPPORT_RATING_TOKENS):
            reasons.append(f"Fact-check ClaimReview rating: '{explicit_rating}'")
            return relevance, "SUPPORTS", min(0.96, round(0.72 + relevance * 0.2, 3)), reasons

    # 2. Debunk / Refutation phrase detection in reliable news or fact-checkers
    refute_hits = 0
    for pat in _REFUTE_STRONG_PHRASES:
        if re.search(pat, ev_low):
            refute_hits += 1

    # Check if contradiction pair applies (claim asserts X while evidence asserts counter-X)
    contradiction_hit = False
    for claim_set, ev_counter_set in _CONTRADICTION_PAIRS:
        if any(w in claim_low for w in claim_set) and any(w in ev_low for w in ev_counter_set):
            contradiction_hit = True
            reasons.append("Direct factual contradiction detected between claim and authoritative report")
            break

    # Check numeric contradiction (e.g. claim cites specific figure not refuted, or explicit different figure? Careful: dates/counts can vary slightly, only flag with refute signals)
    if refute_hits >= 1 or contradiction_hit:
        reasons.append("Source contains explicit debunk/refutation terminology")
        conf = min(0.97, round(0.62 + min(refute_hits, 3) * 0.09 + (0.14 if contradiction_hit else 0.0) + relevance * 0.14, 3))
        if trust_tier == "FACT_CHECKER":
            conf = min(0.99, round(conf + 0.08, 3))
        return relevance, "REFUTES", conf, reasons

    # 3. Careful guard for FACT_CHECKER domain without explicit rating or strong refute words:
    # A fact-checker headline mentioning a viral claim without saying "true" should NOT count as supporting evidence!
    if trust_tier == "FACT_CHECKER":
        if any(w in ev_low for w in ("true", "correct", "authentic", "genuine", "real")):
            reasons.append("Fact-check publisher confirms claim authenticity")
            return relevance, "SUPPORTS", min(0.92, round(0.62 + relevance * 0.25, 3)), reasons
        reasons.append("Fact-check publisher matched topic without clear confirmation")
        return relevance, "NEUTRAL", 0.45, reasons

    # 4. Questioning headlines ("Will RBI ban...?") are explainer/rumor-checks, never direct corroboration
    if "?" in (title or "") and re.match(r"^(?:will|is|are|did|has|have|can|could)\b", (title or "").strip().lower()):
        reasons.append("Interrogative rumor-check headline (not affirmative confirmation)")
        return relevance, "NEUTRAL", 0.35, reasons

    # 5. Corroboration by Tier-1 / Tier-2 reliable news or official portals
    if trust_tier in ("TIER1", "TIER2") and relevance >= 0.30:
        # Ensure at least moderate overlap and no hidden negation
        if c_nums and not num_overlap and len(c_nums) >= 2:
            reasons.append("Numeric figures in claim did not align cleanly with article")
            return relevance, "NEUTRAL", 0.40, reasons
        conf = min(0.95, round(0.50 + relevance * 0.36 + (0.08 if trust_tier == "TIER1" else 0.0), 3))
        reasons.append(f"Corroborated by {trust_tier} source without debunk indicators")
        return relevance, "SUPPORTS", conf, reasons

    return relevance, "NEUTRAL", 0.35, reasons
