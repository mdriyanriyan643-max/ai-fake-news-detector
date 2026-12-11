"""Evidence relevance and NLI-style stance classification (SUPPORTS vs REFUTES vs NEUTRAL)."""

from __future__ import annotations

import re
from difflib import SequenceMatcher
from typing import Iterable

from app.core.text_analyzer import _STOPWORDS

_REFUTE_STRONG_PHRASES = [
    r"\bfact[\s-]?check\b",
    r"\bpib fact check\b",
    r"\bfake alert\b",
    r"\bfake news\b",
    r"\bclaim is fake\b",
    r"\bnews is fake\b",
    r"\bis fake\b",
    r"\bis false\b",
    r"\bfalse claim\b",
    r"\bmisleading claim\b",
    r"\bviral (?:claim|message|post|video|forward|hoax)\b",
    r"\bdeath hoax\b",
    r"\bfake death\b",
    r"\bdeath rumou?rs?\b",
    r"\b(?:still|very much) alive\b",
    r"\bhale and hearty\b",
    r"\bfell prey to\b",
    r"\bnever died\b",
    r"\bnot dead\b",
    r"\battending the funeral\b",
    r"\breal or fake\b",
    r"\btruth behind\b",
    r"\breality behind\b",
    r"\bknow (?:the )?truth\b",
    r"\bhere(?:'s| is) the truth\b",
    r"\bno,\s+[a-z0-9].{0,45}\bdid not\b",
    r"\b(?:did not|didn't|does not|doesn't|has not|hasn't|have not|haven't)\s+"
    r"(?:announce|ban|issue|say|confirm|approve|donate|give|die|declare|distribute|win|sell|endorse|claim|promise)\b",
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
    ({"died", "dies", "dead", "death", "demise", "passed away", "passes away", "killed"},
     {"alive", "well", "hale and hearty", "death hoax", "fake death", "death rumour", "death rumor", "not dead", "never died", "dispels", "false", "victim of", "attending the funeral"}),
    ({"donate", "donated", "donates", "donating", "property", "wealth"},
     {"did not donate", "didn't donate", "fake alert", "no truth", "hoax", "false claim", "not true", "fact check"}),
    ({"cure", "cures", "cured"},
     {"no cure", "does not cure", "cannot cure", "unproven", "myth", "false"}),
    ({"free", "giveaway", "prize"},
     {"scam", "fraud", "phishing", "beware", "fake"}),
]

_PREDICATE_STEMS: dict[str, str] = {
    "death": "__DEATH__", "dead": "__DEATH__", "died": "__DEATH__", "dies": "__DEATH__",
    "die": "__DEATH__", "demise": "__DEATH__", "obituary": "__DEATH__", "autopsy": "__DEATH__",
    "killed": "__DEATH__",
    "ban": "__BAN__", "banned": "__BAN__", "bans": "__BAN__", "banning": "__BAN__",
    "discontinue": "__BAN__", "discontinued": "__BAN__", "abolish": "__BAN__", "abolished": "__BAN__",
    "demonetize": "__BAN__", "demonetized": "__BAN__",
    "donate": "__DONATE__", "donated": "__DONATE__", "donates": "__DONATE__", "donating": "__DONATE__",
    "donation": "__DONATE__",
    "cure": "__CURE__", "cures": "__CURE__", "cured": "__CURE__", "curing": "__CURE__",
    "land": "__LAND__", "landed": "__LAND__", "lands": "__LAND__", "landing": "__LAND__", "touchdown": "__LAND__",
    "arrest": "__ARREST__", "arrested": "__ARREST__", "arrests": "__ARREST__", "detained": "__ARREST__", "jailed": "__ARREST__",
}

_NON_OBITUARY_DEATH_COMPOUNDS = re.compile(
    r"(?:\b(?:death threats?|death penalty|death sentences?|death row|near[- ]death|"
    r"death scares?|brain death|sudden death|kiss of death|jaws of death|clinically dead|"
    r"death hoax|fake death|death rumou?rs?|death stares?|death overs?|death bowling|"
    r"death batting|death knock|at death|in the death)\b|['\u2019]s death stare\b)",
    flags=re.IGNORECASE,
)

_POSITIVE_DEATH_PHRASE = re.compile(
    r"(?:\b(?:died|dies|is dead|dead at|passed away|passes away|demise|obituary|autopsy|"
    r"cause of death|breathed (?:his|her) last)\b|'s death\b|\u2019s death\b|\bdeath of\b|\bdeath[:\s-])",
    flags=re.IGNORECASE,
)

_LIVING_BIO_PHRASE = re.compile(
    r"\b(?:is an? (?:indian|american|british|bollywood|veteran|famous)?\s*(?:actor|actress|politician|cricketer|singer|filmmaker|author)|filmography)\b",
    flags=re.IGNORECASE,
)

_MONTH_WORDS = {
    "january", "february", "march", "april", "may", "june",
    "july", "august", "september", "october", "november", "december",
    "jan", "feb", "mar", "apr", "jun", "jul", "aug", "sep", "sept", "oct", "nov", "dec",
}

_DESCRIPTOR_NOISE = {
    "bollywood", "hollywood", "actor", "actress", "star", "superstar", "veteran",
    "famous", "indian", "cricketer", "cricket", "player", "legend", "hero", "leader",
    "srk", "big",
}


def _normalize_event_phrases(text: str) -> str:
    s = (text or "").lower()
    s = re.sub(r"\bpass(?:ed|es|ing)?\s+away\b", " died ", s)
    return s


def _content_tokens(text: str) -> set[str]:
    norm = _normalize_event_phrases(text)
    words = re.findall(r"[A-Za-z0-9\u20b9$%]+", norm)
    return {w for w in words if len(w) >= 2 and w not in _STOPWORDS}


def _number_tokens(text: str) -> set[str]:
    return set(re.findall(r"\b\d+(?:[.,]\d+)?\b", text or ""))


def _token_matches_set(tok: str, target_tokens: set[str], target_stems: set[str]) -> bool:
    if tok in target_tokens:
        return True
    stem = _PREDICATE_STEMS.get(tok)
    if stem and stem in target_stems:
        return True
    if len(tok) >= 5 and tok.isalpha():
        for cand in target_tokens:
            if len(cand) >= 5 and cand.isalpha() and tok[0] == cand[0]:
                seq_ratio = SequenceMatcher(None, tok, cand).ratio()
                if seq_ratio >= 0.78:
                    return True
                # Catch adjacent vowel/consonant transpositions (e.g. 'pataker' vs 'patekar')
                if len(tok) >= 6 and len(cand) >= 6 and seq_ratio >= 0.68:
                    if SequenceMatcher(None, "".join(sorted(tok)), "".join(sorted(cand))).ratio() >= 0.85:
                        return True
    return False


def _entity_matches(ent: str, ev_tokens: set[str], ev_stems: set[str]) -> bool:
    """Require multi-word person/entity names (e.g. 'Amitabh Bachchan') to match more than a shared surname."""
    toks = [t for t in re.findall(r"[A-Za-z0-9\u20b9$%]+", ent.lower()) if len(t) >= 2 and t not in _STOPWORDS]
    if not toks:
        return True
    matched = [t for t in toks if _token_matches_set(t, ev_tokens, ev_stems)]
    if len(toks) == 1:
        return len(matched) == 1
    if len(toks) == 2:
        return len(matched) == 2
    return _token_matches_set(toks[0], ev_tokens, ev_stems) and len(matched) >= 2


def _subject_tokens_for_claim(claim_text: str, entities_list: list[str]) -> list[str]:
    if entities_list:
        ordered: list[str] = []
        for ent in entities_list:
            for t in re.findall(r"[A-Za-z0-9\u20b9$%]+", ent.lower()):
                if (
                    len(t) >= 2
                    and t not in _STOPWORDS
                    and t not in _MONTH_WORDS
                    and t not in _DESCRIPTOR_NOISE
                    and _PREDICATE_STEMS.get(t) is None
                    and t not in ordered
                ):
                    ordered.append(t)
        if ordered:
            return ordered
    ordered_fb: list[str] = []
    for t in re.findall(r"[A-Za-z0-9\u20b9$%]+", _normalize_event_phrases(claim_text)):
        if (
            len(t) >= 2
            and t not in _STOPWORDS
            and t not in _MONTH_WORDS
            and t not in _DESCRIPTOR_NOISE
            and _PREDICATE_STEMS.get(t) is None
            and not t.isdigit()
            and t not in ordered_fb
        ):
            ordered_fb.append(t)
    return ordered_fb


def _confirms_subject_death(
    subj_tokens: list[str], title: str, snippet: str, domain: str
) -> bool:
    """Verify the claimed person/entity themselves is the subject of a death/obituary report."""
    if not subj_tokens:
        return False

    if "wikipedia.org" in domain:
        title_toks = _content_tokens(title)
        title_stems = {_PREDICATE_STEMS[t] for t in title_toks if t in _PREDICATE_STEMS}
        if not all(_token_matches_set(st, title_toks, title_stems) for st in subj_tokens[:2]):
            return False

    full_san = _NON_OBITUARY_DEATH_COMPOUNDS.sub(" ", f"{title} | {snippet}").lower()
    segments = re.split(r"[.!?\n]+|(?:\s+-\s+)|(?:\s*\|\s*)", full_san)

    req = subj_tokens[:2]
    for seg in segments:
        seg_norm = _normalize_event_phrases(seg).strip()
        if not seg_norm or not _POSITIVE_DEATH_PHRASE.search(seg_norm):
            continue
        seg_toks = _content_tokens(seg)
        seg_stems = {_PREDICATE_STEMS[t] for t in seg_toks if t in _PREDICATE_STEMS}
        if not all(_token_matches_set(st, seg_toks, seg_stems) for st in req):
            continue

        if re.search(r"\b(?:mourns?|mourning|pays?\s+(?:an\s+emotional\s+)?tribute|remembers?|recalls?)\b", seg_norm):
            continue
        if re.search(r"\b(?:co[- ]?star|father|mother|wife|husband|son|daughter|director|filmmaker|maker|friend|bodyguard)\b", seg_norm):
            continue

        words = re.findall(r"[a-z0-9\u20b9$%'\u2019]+", seg_norm)
        subj_indices = [i for i, w in enumerate(words) if any(_token_matches_set(st, {re.sub(r"['\u2019]s?$", "", w)}, set()) for st in req)]
        if not subj_indices:
            continue
        last_subj_idx = max(subj_indices)
        first_subj_idx = min(subj_indices)
        death_indices = [
            i for i, w in enumerate(words)
            if w in ("died", "dies", "dead", "death", "demise", "obituary", "autopsy")
            or (w.endswith(("'s", "\u2019s")) and "death" in " ".join(words[i : i + 3]))
        ]
        for d_idx in death_indices:
            if -5 <= (d_idx - last_subj_idx) <= 6 or (first_subj_idx - d_idx) in (1, 2, 3):
                return True
    return False


def evaluate_evidence_stance(
    claim_text: str,
    claim_entities: Iterable[str],
    title: str,
    snippet: str,
    trust_tier: str,
    explicit_rating: str = "",
    domain: str = "",
) -> tuple[float, str, float, list[str]]:
    """
    Score relevance (0..1) and classify stance: SUPPORTS | REFUTES | NEUTRAL.
    Crucially distinguishes fact-checker/news debunks from supporting coverage
    and prevents unrelated biographies, sports idioms, or unmatched claims from giving false support.
    """
    claim_tokens = _content_tokens(claim_text)
    ev_text = f"{title} {snippet}".strip()
    ev_tokens = _content_tokens(ev_text)

    if not claim_tokens or not ev_tokens:
        return 0.0, "NEUTRAL", 0.0, ["Insufficient token overlap"]

    ev_stems = {_PREDICATE_STEMS[t] for t in ev_tokens if t in _PREDICATE_STEMS}
    matched_tokens = {t for t in claim_tokens if _token_matches_set(t, ev_tokens, ev_stems)}
    recall = len(matched_tokens) / max(1, len(claim_tokens))

    entities_list = [e for e in claim_entities if e.strip()]
    entity_tokens = set()
    matched_entities = 0
    primary_matched = True
    for idx, ent in enumerate(entities_list):
        etoks = _content_tokens(ent)
        entity_tokens |= etoks
        is_hit = _entity_matches(ent, ev_tokens, ev_stems)
        if is_hit:
            matched_entities += 1
        elif idx == 0 and len(etoks) >= 2:
            # First multi-word subject entity (e.g. 'Shah Rukh Khan') must not be swapped for another person ('Akshay Kumar')
            primary_matched = False

    ent_overlap = {t for t in entity_tokens if _token_matches_set(t, ev_tokens, ev_stems)}
    ent_ratio = (len(ent_overlap) / len(entity_tokens)) if entity_tokens else 0.5
    if entities_list and matched_entities == 0:
        ent_ratio *= 0.25

    c_nums = _number_tokens(claim_text)
    e_nums = _number_tokens(ev_text)
    num_overlap = c_nums & e_nums

    relevance = min(
        1.0,
        round(recall * 0.68 + ent_ratio * 0.24 + (0.12 if num_overlap else 0.0), 3),
    )

    if entities_list and (matched_entities == 0 or not primary_matched):
        return min(relevance, 0.22), "NEUTRAL", 0.15, ["Key claim subject/entity did not match source"]

    if entity_tokens and len(ent_overlap) == 0 and recall < 0.45:
        return min(relevance, 0.22), "NEUTRAL", 0.15, ["Key claim entities missing from source"]

    if relevance < 0.24:
        return relevance, "NEUTRAL", 0.2, [f"Low topical overlap ({int(relevance * 100)}%)"]

    # Guard against conflating different amounts/targets (e.g. 'Rs 1 crore Chennai' vs 'Rs 45 crore Pakistan')
    if c_nums and e_nums and not num_overlap:
        # Ignore 4-digit years when comparing amounts unless both are distinct years
        c_non_year = {n for n in c_nums if not (len(n) == 4 and n.startswith(("19", "20")))}
        e_non_year = {n for n in e_nums if not (len(n) == 4 and n.startswith(("19", "20")))}
        if c_non_year and e_non_year and not (c_non_year & e_non_year):
            return relevance, "NEUTRAL", 0.30, ["Source references different numeric figure than the claim"]

    ev_low = ev_text.lower()
    claim_low = claim_text.lower()
    reasons: list[str] = [f"Topical match ({len(matched_tokens)} shared terms, {int(relevance * 100)}% relevance)"]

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

    contradiction_hit = False
    for claim_set, ev_counter_set in _CONTRADICTION_PAIRS:
        if any(w in claim_low for w in claim_set) and any(w in ev_low for w in ev_counter_set):
            contradiction_hit = True
            reasons.append("Direct factual contradiction detected between claim and authoritative report")
            break

    if refute_hits >= 1 or contradiction_hit:
        # Side fact-checks matching only 1-2 vague words (e.g. 'Animation video as NASA Chandrayaan-3'
        # or 'BBC did not criticize Chandrayaan-3') should not refute unrelated claims
        if len(matched_tokens) < 2 or (not contradiction_hit and relevance < 0.45 and len(matched_tokens) < 3):
            reasons.append("Weakly matched debunk article without refuting the specific claim")
            return relevance, "NEUTRAL", 0.35, reasons
        reasons.append("Source contains explicit debunk/refutation terminology")
        conf = min(0.97, round(0.62 + min(refute_hits, 3) * 0.09 + (0.14 if contradiction_hit else 0.0) + relevance * 0.14, 3))
        if trust_tier == "FACT_CHECKER":
            conf = min(0.99, round(conf + 0.08, 3))
        return relevance, "REFUTES", conf, reasons

    # 3. Guard for FACT_CHECKER domain without explicit rating or strong refute words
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

    # 5. Wikipedia guard: prevent unrelated biography stubs (e.g. Aishwarya Rai, Sharad Pawar) from supporting current claims
    if "wikipedia.org" in domain:
        title_toks = _content_tokens(title)
        title_stems = {_PREDICATE_STEMS[t] for t in title_toks if t in _PREDICATE_STEMS}
        subj_toks = _subject_tokens_for_claim(claim_text, entities_list)
        title_overlap = sum(1 for st in subj_toks[:3] if _token_matches_set(st, title_toks, title_stems))
        if subj_toks and title_overlap == 0:
            reasons.append("Wikipedia entry focuses on a different entity/subject")
            return relevance, "NEUTRAL", 0.30, reasons

    # 6. Event-predicate & core-object verification before Tier-1 / Tier-2 corroboration
    claim_preds = {_PREDICATE_STEMS[t] for t in claim_tokens if t in _PREDICATE_STEMS}
    if "__DEATH__" in claim_preds:
        ev_sanitized = _NON_OBITUARY_DEATH_COMPOUNDS.sub(" ", ev_low)
        subj_toks = _subject_tokens_for_claim(claim_text, entities_list)
        if not _confirms_subject_death(subj_toks, title, snippet, domain):
            reasons.append("Source mentions entity/topic without confirming that the subject died")
            return relevance, "NEUTRAL", 0.35, reasons
        if "wikipedia.org" in domain and _LIVING_BIO_PHRASE.search(ev_sanitized) and "died" not in ev_sanitized:
            reasons.append("Wikipedia biography reflects living status rather than reported death")
            return relevance, "NEUTRAL", 0.30, reasons
    elif claim_preds:
        if not (claim_preds & ev_stems):
            reasons.append("Source discusses entity/topic without corroborating the claimed action")
            return relevance, "NEUTRAL", 0.35, reasons
        # For action claims (e.g., 'donated full property'), verify key object/action coverage beyond entity name
        non_ent = [
            t for t in claim_tokens
            if t not in entity_tokens and t not in _DESCRIPTOR_NOISE and _PREDICATE_STEMS.get(t) is None
        ]
        if non_ent:
            matched_obj = sum(1 for t in non_ent if _token_matches_set(t, ev_tokens, ev_stems))
            if matched_obj == 0 or ("property" in non_ent and not _token_matches_set("property", ev_tokens, ev_stems)):
                reasons.append("Article lacks the specific claim details/object reported in the claim")
                return relevance, "NEUTRAL", 0.35, reasons

    # 7. Corroboration by Tier-1 / Tier-2 reliable news or official portals
    if trust_tier in ("TIER1", "TIER2") and relevance >= 0.30:
        if c_nums and not num_overlap and len(c_nums) >= 2:
            reasons.append("Numeric figures in claim did not align cleanly with article")
            return relevance, "NEUTRAL", 0.40, reasons
        conf = min(0.95, round(0.50 + relevance * 0.36 + (0.08 if trust_tier == "TIER1" else 0.0), 3))
        reasons.append(f"Corroborated by {trust_tier} source without debunk indicators")
        return relevance, "SUPPORTS", conf, reasons

    return relevance, "NEUTRAL", 0.35, reasons
