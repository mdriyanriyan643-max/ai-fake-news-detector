"""Linguistic debugger, entity extractor, WhatsApp forward detector, and atomic claim builder."""

from __future__ import annotations

import re
from typing import Any

from app.core.models import AtomicClaim, LinguisticAnalysis

_STOPWORDS = {
    "a", "an", "the", "is", "are", "was", "were", "be", "been", "being", "have", "has", "had",
    "do", "does", "did", "will", "would", "could", "should", "may", "might", "must", "shall",
    "of", "in", "on", "at", "to", "for", "from", "by", "with", "about", "as", "into", "through",
    "and", "or", "but", "if", "that", "this", "these", "those", "it", "its", "they", "their",
    "he", "she", "his", "her", "we", "our", "you", "your", "all", "any", "no", "not", "only",
    "very", "just", "now", "today", "tomorrow", "yesterday", "here", "there", "also", "more",
    "who", "what", "when", "where", "why", "how", "which", "while", "after", "before", "over",
    "under", "between", "against", "said", "says", "reported", "according", "news", "breaking",
    "urgent", "alert", "forwarded", "forward", "please", "share", "confirmed", "official",
    "ha", "hai", "kya", "sach",
}

_WHATSAPP_FORWARD_PHRASES = [
    r"\bforwarded many times\b",
    r"\bas received\b",
    r"\bshare with all\b",
    r"\bforward (?:this|to|with)\b",
    r"\bsend to \d+\b",
    r"\bshare before (?:it is |it's |they )?deleted\b",
    r"\bdon'?t ignore\b",
    r"\bgood morning\b.*\bimportant\b",
]

_URGENCY_AND_MANIPULATION_PATTERNS = [
    (r"\b(?:urgent|breaking news|shocking|exposed|alert|warning)\b", "Urgency / shock-bait framing"),
    (r"\b(?:100%|guaranteed|instant cure|miracle cure|secretly|secretly confirmed)\b", "Absolute or conspiratorial certainty claim"),
    (r"\b(?:share before (?:deleted|removed)|media (?:won'?t|will not) show|banned video|leaked)\b", "Censorship / share-bait manipulation trope"),
    (r"\b(?:free (?:recharge|laptop|iphone|cash|subsidy|money)|click (?:here|link) to claim)\b", "Financial / giveaway scam pattern"),
    (r"\b(?:cures?|cured)\b.{0,45}\b(?:cancer|diabetes|aids|hiv|covid|asthma|blindness|overnight|in \d+ hours|in \d+ days|without surgery)\b", "Extraordinary unverified medical cure claim"),
    (r"\b(?:microchip|5g\s+(?:causes|radiation|kills)|chemtrails|flat earth)\b", "Known pseudo-scientific conspiracy trope"),
    (r"\b(?:from (?:midnight|tomorrow)|with immediate effect|declared holiday for \d+ days)\b", "Urgent panic-inducing policy/closure trope"),
]

_JOURNALISTIC_SIGNALS = [
    (r"\b(?:according to (?:a |an )?(?:report|statement|press release|filing|study))\b", "Cites formal report, statement, or study"),
    (r"\b(?:spokesperson|ministry|officials? said|published in|peer-reviewed)\b", "Attributed institutional or peer-reviewed sourcing"),
    (r"\b(?:reuters|associated press|bbc|pti|afp)\b", "References established wire agency"),
]


def extract_urls(text: str) -> list[str]:
    return re.findall(r"https?://[^\s<>\"'()]+", text or "", flags=re.IGNORECASE)


def extract_entities_and_numbers(text: str) -> tuple[list[str], list[str], list[str]]:
    """Lightweight NER extracting capitalized entities/acronyms, numbers/currencies, and dates."""
    # Proper nouns & multi-word capitalized phrases (skipping sentence-initial single common words)
    raw_entities = re.findall(
        r"\b(?:[A-Z]{2,}(?:\s+[A-Z]{2,})*|[A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,3})\b",
        text,
    )
    entities: list[str] = []
    seen_low: set[str] = set()
    for ent in raw_entities:
        low = ent.lower().strip()
        if low in _STOPWORDS or len(ent) < 2:
            continue
        if low not in seen_low:
            seen_low.add(low)
            entities.append(ent)

    numbers = re.findall(r"(?:[₹$€£]\s?\d[\d,.]*|\b\d[\d,.]*(?:\s?(?:%|percent|crore|lakh|million|billion|hours|days|years))?)", text, flags=re.IGNORECASE)
    numbers = [n.strip() for n in numbers if n.strip()]

    dates = re.findall(
        r"\b(?:\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{1,2}(?:,\s*\d{4})?|\d{4})\b",
        text,
        flags=re.IGNORECASE,
    )
    return entities[:12], numbers[:10], dates[:8]


def analyze_linguistics(text: str, forwarded_from_ocr: bool = False) -> LinguisticAnalysis:
    """Inspect text for WhatsApp forward tropes, sensationalism, red flags, and entities."""
    clean = re.sub(r"\s+", " ", (text or "")).strip()
    words = re.findall(r"\b\w+\b", clean)
    urls = extract_urls(clean)
    entities, numbers, dates = extract_entities_and_numbers(clean)

    low = clean.lower()
    red_flags: list[str] = []
    positive_signals: list[str] = []
    sensational = 0.0

    is_forward = forwarded_from_ocr
    for pat in _WHATSAPP_FORWARD_PHRASES:
        if re.search(pat, low):
            is_forward = True
            break
    if is_forward:
        red_flags.append("WhatsApp viral forward / chain-share phrasing detected")
        sensational += 0.22

    extraordinary = False
    for pat, label in _URGENCY_AND_MANIPULATION_PATTERNS:
        if re.search(pat, low):
            red_flags.append(label)
            sensational += 0.16
            if "cure" in label.lower() or "conspiracy" in label.lower() or "scam" in label.lower():
                extraordinary = True

    # Uppercase shouting ratio (excluding short acronyms <=4 chars)
    long_tokens = [t for t in re.findall(r"[A-Za-z]{4,}", clean)]
    if long_tokens:
        caps_ratio = sum(1 for t in long_tokens if t.isupper()) / len(long_tokens)
        if caps_ratio >= 0.25:
            red_flags.append(f"High ALL-CAPS emphasis ratio ({int(caps_ratio * 100)}%)")
            sensational += 0.14

    excl_count = clean.count("!")
    if excl_count >= 2:
        red_flags.append(f"Excessive exclamation marks ({excl_count})")
        sensational += min(0.14, excl_count * 0.03)

    # Emoji / alarm symbol spam
    alarm_symbols = len(re.findall(r"[🚨🔥⚠️❗❌✅💥👉🔴📢]", clean))
    if alarm_symbols >= 2:
        red_flags.append(f"Viral alert emoji clustering ({alarm_symbols} icons)")
        sensational += 0.10

    for pat, label in _JOURNALISTIC_SIGNALS:
        if re.search(pat, low):
            positive_signals.append(label)

    if not red_flags and len(words) >= 12:
        positive_signals.append("Neutral non-sensational phrasing")

    sensational = min(1.0, round(sensational, 3))
    credibility_style = max(0.05, min(0.95, round(0.72 - sensational * 0.7 + len(positive_signals) * 0.08, 3)))

    return LinguisticAnalysis(
        word_count=len(words),
        char_count=len(clean),
        is_whatsapp_forward=is_forward,
        sensationalism_score=sensational,
        credibility_style_score=credibility_style,
        red_flags=red_flags,
        positive_signals=positive_signals,
        entities={
            "named_entities": entities,
            "numbers": numbers,
            "dates": dates,
        },
        urls_in_text=urls,
        extraordinary_claim_detected=extraordinary,
    )


def _clean_claim_for_query(sentence: str) -> str:
    """Strip clickbait/forward framing so web search hits factual articles cleanly."""
    s = re.sub(r"https?://\S+", " ", sentence)
    s = re.sub(r"\b(?:forwarded many times|forwarded|urgent|breaking news|breaking|alert|share with all.*?groups|share before deleted|please share|must watch|shocking|100% confirmed|good morning)\b", " ", s, flags=re.IGNORECASE)
    s = re.sub(r"\b(?:ha|hai|kya|sach)\b", " ", s, flags=re.IGNORECASE)
    s = re.sub(r"[🚨🔥⚠️❗❌✅💥👉🔴📢]+", " ", s)
    s = re.sub(r"[^\w\s₹$%.,'-]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def build_search_queries(claim_text: str, entities: list[str]) -> list[str]:
    """Generate targeted verification & fact-check search queries for an atomic claim."""
    cleaned = _clean_claim_for_query(claim_text)
    tokens = [t for t in re.findall(r"[A-Za-z0-9₹$%'-]+", cleaned) if t.lower() not in _STOPWORDS]
    if not tokens:
        tokens = re.findall(r"[A-Za-z0-9]+", cleaned)

    core_query = " ".join(tokens[:10]).strip()
    if not core_query:
        return []

    queries = [core_query]
    # Explicit fact-check query
    short_tokens = " ".join(tokens[:7])
    queries.append(f"{short_tokens} fact check")

    # Strip explicit numbers/month dates to surface undated fact-checks (e.g., celebrity death hoaxes with fake dates)
    _months = {"january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"}
    undated_tokens = [t for t in tokens if not re.fullmatch(r"\d+(?:[.,]\d+)?", t) and t.lower() not in _months]
    if undated_tokens and len(undated_tokens) < len(tokens):
        undated_fc = f"{' '.join(undated_tokens[:5])} fact check".strip()
        queries.append(undated_fc)

    # Entity-anchored query when proper entities exist
    if entities:
        ent_prefix = " ".join(entities[:2])
        rest = [t for t in tokens if t.lower() not in ent_prefix.lower()][:5]
        ent_query = f"{ent_prefix} {' '.join(rest)}".strip()
        if ent_query and ent_query.lower() != core_query.lower():
            queries.append(ent_query)

    # Deduplicate preserving order
    deduped: list[str] = []
    seen: set[str] = set()
    for q in queries:
        qn = q.lower().strip()
        if qn and qn not in seen:
            seen.add(qn)
            deduped.append(q)
    return deduped[:3]


def _unwrap_soft_linebreaks(text: str) -> str:
    """Rejoin wrapped OCR / chat bubble lines into full sentences before splitting claims."""
    lines = [re.sub(r"\s+", " ", ln).strip() for ln in (text or "").splitlines() if ln.strip()]
    if not lines:
        return ""
    merged: list[str] = []
    for idx, ln in enumerate(lines):
        if not merged:
            merged.append(ln)
            continue
        prev = merged[-1]
        prev_words = prev.split()
        # Keep short standalone header lines (e.g., WhatsApp group name) separate from body
        is_short_header = idx == 1 and len(prev_words) <= 4 and not re.search(r"[.!?:]$|\d", prev)
        if is_short_header or re.search(r"[.!?]$", prev):
            merged.append(ln)
        else:
            merged[-1] = prev + " " + ln
    return "\n".join(merged)


def decompose_claims(text: str, title: str = "", max_claims: int = 5) -> list[AtomicClaim]:
    """Split input text/article into prioritized atomic factual claims with verification queries."""
    unwrapped = _unwrap_soft_linebreaks(text)
    clean_title = _unwrap_soft_linebreaks(title)
    combined = (
        (clean_title.strip() + ". " + unwrapped.strip()).strip(". ")
        if clean_title and clean_title.lower() not in unwrapped.lower()
        else unwrapped.strip()
    )
    # Split on sentence boundaries and hard paragraph breaks
    raw_parts = re.split(r"(?<=[.!?])\s+|\n+", combined)
    candidates: list[tuple[float, str]] = []
    seen: set[str] = set()

    for part in raw_parts:
        s = re.sub(r"\s+", " ", part).strip(" -•*\t")
        if len(s) < 15:
            continue
        low = s.lower()
        # Skip pure call-to-action lines, sidebar story lists, paywall banners, or short non-factual headers
        if re.match(r"^(?:please\s+)?(?:share|forward|subscribe|follow|click)\b.{0,80}$", low):
            continue
        if re.match(r"^(?:read more\b|related stories\b|more on this\b|watch more\b|published\s*-|updated\s*-)", low):
            continue
        if any(banner in low for banner in ("free stories every month", "access to comment on every story", "newsletter subscriptions")):
            continue
        if len(s.split()) <= 3 and not re.search(r"[.!?\d]", s):
            continue
        norm_key = re.sub(r"\W+", "", low)[:90]
        if norm_key in seen:
            continue
        seen.add(norm_key)

        entities, numbers, dates = extract_entities_and_numbers(s)
        # Prioritize sentences carrying entities, numbers, or headline-position weight
        score = min(len(s), 180) / 180.0 + len(entities) * 0.45 + len(numbers) * 0.35 + len(dates) * 0.25
        if title and s.lower() == title.strip().lower():
            score += 1.2
        candidates.append((score, s))

    if not candidates and combined.strip():
        candidates.append((1.0, combined.strip()[:260]))

    candidates.sort(key=lambda x: x[0], reverse=True)
    # Re-order so the explicit article headline (when available) always leads top verified claims
    if clean_title and len(clean_title.strip()) >= 15:
        t_low = clean_title.strip().lower()
        title_idx = next((i for i, (_, text_c) in enumerate(candidates) if text_c.lower() == t_low), None)
        if title_idx is not None and title_idx > 0:
            title_item = candidates.pop(title_idx)
            candidates.insert(0, title_item)
        elif title_idx is None:
            candidates.insert(0, (9.9, clean_title.strip()[:320]))

    selected = [c[1] for c in candidates[:max_claims]]

    claims: list[AtomicClaim] = []
    for idx, ctext in enumerate(selected, start=1):
        ents, nums, _ = extract_entities_and_numbers(ctext)
        queries = build_search_queries(ctext, ents)
        claims.append(
            AtomicClaim(
                claim_id=idx,
                text=ctext[:320],
                entities=ents[:6],
                numbers=nums[:6],
                search_queries=queries,
            )
        )
    return claims
