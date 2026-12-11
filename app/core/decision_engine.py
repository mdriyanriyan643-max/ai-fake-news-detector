"""Multi-signal decision fusion engine delivering calibrated REAL or FAKE verdicts with full audit reasoning."""

from __future__ import annotations

import re
from typing import Any

from app.core.models import (
    AIClassifierResult,
    AtomicClaim,
    ImageForensicsResult,
    LinguisticAnalysis,
    LLMReasoningResult,
    SourceProfile,
    WebEvidenceItem,
)
from config.settings import AppSettings


def compute_final_verdict(
    input_type: str,
    extracted_text: str,
    claims: list[AtomicClaim],
    evidence: list[WebEvidenceItem],
    web_summary: dict[str, Any],
    source_profile: SourceProfile,
    linguistic: LinguisticAnalysis,
    ai_res: AIClassifierResult,
    image_forensics: ImageForensicsResult | None,
    llm_res: LLMReasoningResult,
    settings: AppSettings,
) -> tuple[str, float, str, dict[str, float], str]:
    """
    Fuse Web Cross-Verification, AI Classifier, Linguistic Forensics, Source Profile,
    Image Forensics, and optional LLM reasoning into final binary verdict: REAL or FAKE.
    Returns: (verdict, confidence_pct, verification_status, score_breakdown, summary_explanation)
    """
    weights = settings.normalized_weights()
    live_reachable = bool(web_summary.get("live_reachable", False))
    sup_score = float(web_summary.get("support_score", 0.0))
    ref_score = float(web_summary.get("refute_score", 0.0))
    fc_refutes = int(web_summary.get("fact_checker_refutes", 0))
    t1_supports = int(web_summary.get("tier1_supports", 0))
    t2_supports = int(web_summary.get("tier2_supports", 0))

    # 1. Compute individual 0..100 "REAL credibility" sub-scores
    # Web verification score: 50 is neutral/unverified, >50 leans REAL, <50 leans FAKE
    if not live_reachable:
        web_real_prob = 0.50
    elif ref_score == 0.0 and sup_score == 0.0:
        # Reachable web returned zero corroboration
        if linguistic.extraordinary_claim_detected or linguistic.is_whatsapp_forward or linguistic.sensationalism_score >= 0.32:
            web_real_prob = 0.16
        else:
            web_real_prob = 0.34
    else:
        net = sup_score - (ref_score * 1.35)
        if net >= 0:
            web_real_prob = min(0.98, 0.52 + min(0.46, net * 0.34))
        else:
            web_real_prob = max(0.02, 0.48 - min(0.46, (-net) * 0.42))

    ai_real_prob = float(ai_res.real_probability)
    ling_real_prob = float(linguistic.credibility_style_score)

    # Source score: default neutral (0.65) for plain text unless URL/domain present
    if source_profile.domain:
        src_real_prob = float(source_profile.credibility_score)
    else:
        src_real_prob = 0.62 if not linguistic.is_whatsapp_forward else 0.30

    # Image score: default neutral unless image uploaded
    if image_forensics is not None:
        img_real_prob = max(0.05, 1.0 - float(image_forensics.tampering_score))
        if image_forensics.forwarded_many_times:
            img_real_prob = min(img_real_prob, 0.28)
        elif image_forensics.forwarded_detected:
            img_real_prob = min(img_real_prob, 0.42)
    else:
        img_real_prob = 0.65

    # Redistribute unused modal weights cleanly so plain text isn't distorted by missing image/URL
    active_weights = {
        "web": weights["web"] if live_reachable else weights["web"] * 0.25,
        "ai": weights["ai"] * (1.5 if not live_reachable else 1.0),
        "linguistic": weights["linguistic"] * (1.4 if not live_reachable else 1.0),
        "source": weights["source"] if source_profile.domain else weights["source"] * 0.35,
        "image": weights["image"] if image_forensics is not None else 0.0,
    }
    w_sum = max(1e-6, sum(active_weights.values()))
    norm_w = {k: v / w_sum for k, v in active_weights.items()}

    blended_real_prob = (
        norm_w["web"] * web_real_prob
        + norm_w["ai"] * ai_real_prob
        + norm_w["linguistic"] * ling_real_prob
        + norm_w["source"] * src_real_prob
        + norm_w["image"] * img_real_prob
    )

    if llm_res.used:
        llm_real_prob = (llm_res.confidence / 100.0) if llm_res.verdict == "REAL" else (1.0 - llm_res.confidence / 100.0)
        blended_real_prob = 0.82 * blended_real_prob + 0.18 * llm_real_prob

    # 2. Authoritative Evidence & Forensic Overrides
    override_reason = ""
    verification_status = "LOCAL_AI_AND_FORENSIC_VERDICT"

    if not extracted_text.strip() or len(extracted_text.split()) < 3:
        verdict = "FAKE"
        confidence = 62.0
        verification_status = "INSUFFICIENT_VERIFIABLE_CONTENT"
        override_reason = "Insufficient readable text/claims could be extracted for reliable verification."

    elif source_profile.trust_tier in ("SATIRE_HOAX", "TYPOSQUAT"):
        verdict = "FAKE"
        confidence = max(86.0, round((1.0 - src_real_prob) * 100, 1))
        verification_status = "KNOWN_HOAX_SATIRE_OR_SPOOF_DOMAIN"
        override_reason = f"Source domain '{source_profile.domain}' flagged as {source_profile.trust_tier}."

    elif (fc_refutes >= 1 and ref_score >= sup_score * 0.65) or (ref_score >= 0.65 and ref_score >= sup_score * 1.25):
        verdict = "FAKE"
        confidence = min(98.5, round(78.0 + min(20.5, ref_score * 13.0 + fc_refutes * 5.0), 1))
        verification_status = "DEBUNKED_BY_RELIABLE_SOURCES"
        override_reason = "Authoritative fact-checking or wire sources explicitly refute/debunk this claim."

    elif settings.strict_fact_check_mode and live_reachable and sup_score == 0.0 and (
        linguistic.extraordinary_claim_detected
        or (linguistic.is_whatsapp_forward and linguistic.sensationalism_score >= 0.25)
        or (image_forensics is not None and image_forensics.tampering_risk == "HIGH")
        or bool(re.search(r"\b(?:died|dies|dead|death|passed away|passes away|demise|no more|killed)\b", extracted_text, flags=re.IGNORECASE))
    ):
        verdict = "FAKE"
        confidence = min(94.0, max(74.0, round((1.0 - blended_real_prob) * 100, 1)))
        verification_status = "UNCORROBORATED_HIGH_RISK_CLAIM"
        override_reason = "Zero corroboration found across reliable news websites while showing high-risk hoax/manipulation markers."

    elif ref_score <= 0.15 and (t1_supports >= 2 or (t1_supports >= 1 and t2_supports >= 1) or sup_score >= 1.20):
        # Guard against tampered WhatsApp screenshot claiming real news with fake edits
        if image_forensics is not None and image_forensics.tampering_risk == "HIGH" and image_forensics.ela_hotspot_ratio > 0.05:
            verdict = "FAKE"
            confidence = 76.0
            verification_status = "TAMPERED_IMAGE_SUSPECTED"
            override_reason = "Related topic exists online, but image ELA forensics detected localized tampering indicators."
        else:
            verdict = "REAL"
            confidence = min(97.5, round(76.0 + min(21.5, sup_score * 11.0 + t1_supports * 4.5), 1))
            verification_status = "CORROBORATED_BY_RELIABLE_SOURCES"
            override_reason = f"Confirmed by {t1_supports + t2_supports} reliable Tier-1/Tier-2 source(s) with no debunking contradictions."

    else:
        verdict = "REAL" if blended_real_prob >= 0.52 else "FAKE"
        raw_conf = blended_real_prob if verdict == "REAL" else (1.0 - blended_real_prob)
        confidence = round(max(51.0, min(95.0, raw_conf * 100.0)), 1)
        if not live_reachable:
            verification_status = "OFFLINE_AI_AND_FORENSIC_VERDICT"
            # Cap confidence modestly when live web wasn't reachable unless source tier is Tier-1
            if source_profile.trust_tier not in ("TIER1", "FACT_CHECKER", "SATIRE_HOAX", "TYPOSQUAT"):
                confidence = min(confidence, 84.0)
        elif sup_score > 0 and ref_score > 0:
            verification_status = "MIXED_CONFLICTING_SIGNALS"
        elif sup_score > 0:
            verification_status = "PARTIALLY_CORROBORATED"
        else:
            verification_status = "UNVERIFIED_ON_RELIABLE_WEBSITES"

    score_breakdown = {
        "web_verification": round(web_real_prob * 100, 1),
        "ai_classifier": round(ai_real_prob * 100, 1),
        "linguistic_credibility": round(ling_real_prob * 100, 1),
        "source_credibility": round(src_real_prob * 100, 1),
        "image_authenticity": round(img_real_prob * 100, 1),
        "overall_credibility_index": round(blended_real_prob * 100, 1),
    }

    # Build crisp diagnostic explanation
    parts: list[str] = [f"Final Verdict: {verdict} ({confidence:.1f}% confidence)."]
    if override_reason:
        parts.append(override_reason)
    if live_reachable:
        parts.append(
            f"Live web check inspected {web_summary.get('total_hits', 0)} retrieved items "
            f"({t1_supports} Tier-1 supports, {t2_supports} Tier-2 supports, {fc_refutes} fact-checker refutations)."
        )
    else:
        parts.append("Live web verification was disabled or unreachable; verdict relied on local AI ensemble and forensic analyzers.")

    if source_profile.domain:
        parts.append(f"Source domain '{source_profile.domain}' classified as {source_profile.trust_tier}.")
    if image_forensics is not None:
        parts.append(
            f"Image forensics: tampering risk {image_forensics.tampering_risk} "
            f"(ELA mean {image_forensics.ela_mean_diff}, WhatsApp layout={'yes' if image_forensics.is_whatsapp_like else 'no'}, "
            f"forwarded={'yes' if image_forensics.forwarded_detected else 'no'})."
        )
    if linguistic.red_flags:
        parts.append("Detected red flags: " + "; ".join(linguistic.red_flags[:3]) + ".")

    return verdict, confidence, verification_status, score_breakdown, " ".join(parts)
