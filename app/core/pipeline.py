"""Master investigative pipeline orchestrator: Ingest -> Analyze -> Debug -> Web Verify -> AI Score -> Verdict."""

from __future__ import annotations

import time
import uuid
from datetime import datetime, timezone
from typing import Callable

from app.core.ai_classifier import get_or_train_classifier
from app.core.decision_engine import compute_final_verdict
from app.core.image_forensics import analyze_image_forensics
from app.core.llm_reasoner import run_grounded_llm_reasoning
from app.core.models import (
    DebugStep,
    ImageForensicsResult,
    OCRResult,
    SourceProfile,
    VerdictReport,
)
from app.core.ocr_engine import extract_text_from_image
from app.core.storage import HistoryStore
from app.core.text_analyzer import analyze_linguistics, decompose_claims
from app.core.url_inspector import inspect_url
from app.core.web_verifier import verify_claims_across_web
from config.settings import DATA_DIR, AppSettings, load_trusted_sources

ProgressCallback = Callable[[DebugStep], None]


class FakeNewsDetectorPipeline:
    """High-configuration end-to-end investigative pipeline."""

    def __init__(self, settings: AppSettings) -> None:
        self.settings = settings
        self.trusted_sources = load_trusted_sources()
        self.corpus_path = DATA_DIR / "training_corpus.json"
        self.classifier = get_or_train_classifier(
            settings.model_path,
            self.corpus_path,
            settings.metrics_path,
        )
        self.history = HistoryStore(settings.db_path)

    def reload_config(self, new_settings: AppSettings) -> None:
        self.settings = new_settings
        self.trusted_sources = load_trusted_sources()

    def retrain_model(self) -> dict:
        from app.core.ai_classifier import train_and_evaluate

        metrics = train_and_evaluate(self.corpus_path, self.settings.model_path, self.settings.metrics_path)
        self.classifier = get_or_train_classifier(self.settings.model_path, self.corpus_path, self.settings.metrics_path)
        return metrics

    def analyze(
        self,
        *,
        text: str = "",
        url: str = "",
        image_bytes: bytes | None = None,
        image_filename: str = "",
        progress_cb: ProgressCallback | None = None,
        save_history: bool = True,
    ) -> VerdictReport:
        t_start = time.perf_counter()
        debug_trace: list[DebugStep] = []

        def emit(stage: str, status: str, t0: float, summary: str, details: dict | None = None) -> None:
            step = DebugStep(
                stage=stage,
                status=status,
                duration_ms=round((time.perf_counter() - t0) * 1000, 1),
                summary=summary,
                details=details or {},
            )
            debug_trace.append(step)
            if progress_cb:
                try:
                    progress_cb(step)
                except Exception:
                    pass

        text = (text or "").strip()
        url = (url or "").strip()
        has_image = bool(image_bytes)

        modes = [m for m, flag in [("text", bool(text)), ("url", bool(url)), ("whatsapp_image", has_image)] if flag]
        if len(modes) > 1:
            input_type = "multimodal"
        elif modes:
            input_type = modes[0]
        else:
            input_type = "text"

        extracted_title = ""
        text_chunks: list[str] = []
        source_profile = SourceProfile()
        image_forensics: ImageForensicsResult | None = None
        ocr_result: OCRResult | None = None
        forwarded_from_ocr = False

        # ======================================================================
        # STAGE 1: Input Ingestion (WhatsApp Image Forensics + OCR / URL Scrape)
        # ======================================================================
        if has_image and image_bytes is not None:
            t1 = time.perf_counter()
            image_forensics, ocr_variants, is_dark = analyze_image_forensics(
                image_bytes,
                enable_ela=self.settings.enable_image_ela_forensics,
            )
            emit(
                "Stage 1A: WhatsApp Image & ELA Forensics",
                "WARN" if image_forensics.tampering_risk != "LOW" else "OK",
                t1,
                f"Analyzed {image_forensics.width}x{image_forensics.height} {image_forensics.format_name}; "
                f"WhatsApp UI={image_forensics.is_whatsapp_like}, ELA tampering risk={image_forensics.tampering_risk}.",
                {
                    "filename": image_filename,
                    "is_whatsapp_like": image_forensics.is_whatsapp_like,
                    "whatsapp_signals": image_forensics.whatsapp_signals,
                    "dark_theme": is_dark,
                    "ela_mean_diff": image_forensics.ela_mean_diff,
                    "ela_max_diff": image_forensics.ela_max_diff,
                    "ela_hotspot_ratio": image_forensics.ela_hotspot_ratio,
                    "tampering_risk": image_forensics.tampering_risk,
                    "qr_urls": image_forensics.qr_urls,
                },
            )

            t1b = time.perf_counter()
            ocr_result, forwarded_from_ocr, forwarded_many = extract_text_from_image(
                image_bytes,
                ocr_variants,
                self.settings,
            )
            image_forensics.forwarded_detected = forwarded_from_ocr
            image_forensics.forwarded_many_times = forwarded_many
            if ocr_result.cleaned_text:
                text_chunks.append(ocr_result.cleaned_text)
                if not extracted_title:
                    lines = [ln.strip() for ln in ocr_result.cleaned_text.splitlines() if ln.strip()]
                    if len(lines) >= 2 and len(lines[0].split()) <= 4 and not any(ch in lines[0] for ch in ".!?:"):
                        extracted_title = " ".join(lines[1:])[:140]
                    elif lines:
                        extracted_title = " ".join(lines)[:140]
            emit(
                "Stage 1B: Multi-Pass OCR & WhatsApp Cleanup",
                "OK" if ocr_result.cleaned_text else "WARN",
                t1b,
                f"Backend '{ocr_result.backend_used}' extracted {len(ocr_result.cleaned_text)} chars "
                f"(forwarded={forwarded_from_ocr}).",
                {
                    "backend_used": ocr_result.backend_used,
                    "confidence": ocr_result.confidence,
                    "variants_tried": ocr_result.variants_tried,
                    "stripped_ui_noise": ocr_result.stripped_ui_noise[:10],
                    "errors": ocr_result.errors,
                },
            )

            # If QR code inside WhatsApp image points to a URL and user didn't supply URL, inspect QR URL too!
            if not url and image_forensics.qr_urls:
                first_qr = image_forensics.qr_urls[0]
                if first_qr.lower().startswith(("http://", "https://")):
                    url = first_qr

        if url:
            t1u = time.perf_counter()
            url_res = inspect_url(
                url,
                self.trusted_sources,
                timeout_sec=self.settings.web_request_timeout_sec,
                enable_typosquat=self.settings.enable_typosquat_detection,
            )
            source_profile = url_res["source_profile"]
            if url_res["title"] and not extracted_title:
                extracted_title = url_res["title"][:160]
            if url_res["extracted_text"]:
                text_chunks.append(url_res["extracted_text"])
            emit(
                "Stage 1C: URL Inspection & Content Scraping",
                "OK" if url_res["fetch_status"] == "OK" else "WARN",
                t1u,
                f"Fetch={url_res['fetch_status']} | Domain={source_profile.domain} ({source_profile.trust_tier}) | "
                f"Credibility={source_profile.credibility_score}",
                {
                    "final_url": source_profile.final_url,
                    "trust_tier": source_profile.trust_tier,
                    "redirects": source_profile.redirects,
                    "flags": source_profile.flags,
                    "metadata": source_profile.metadata,
                    "error": url_res["error"],
                },
            )

        if text:
            text_chunks.insert(0, text)
            if not extracted_title:
                extracted_title = text.splitlines()[0][:140]

        merged_text = "\n\n".join(c for c in text_chunks if c.strip()).strip()
        if not extracted_title and merged_text:
            extracted_title = merged_text[:140]

        # ======================================================================
        # STAGE 2: Linguistic Debugging, Entity Extraction & Claim Decomposition
        # ======================================================================
        t2 = time.perf_counter()
        linguistic = analyze_linguistics(merged_text, forwarded_from_ocr=forwarded_from_ocr)
        claims = decompose_claims(
            merged_text,
            title=extracted_title,
            max_claims=self.settings.max_atomic_claims,
        )

        # If text contained a single clear URL and no URL input was passed, profile its domain too!
        if not url and linguistic.urls_in_text:
            from app.core.url_inspector import classify_domain, normalize_domain

            u0 = linguistic.urls_in_text[0]
            tier, score, spoof, flags = classify_domain(
                u0, self.trusted_sources, enable_typosquat=self.settings.enable_typosquat_detection
            )
            source_profile = SourceProfile(
                url=u0,
                final_url=u0,
                domain=normalize_domain(u0),
                trust_tier=tier,
                credibility_score=round(score, 3),
                is_https=u0.lower().startswith("https://"),
                typosquat_target=spoof,
                flags=flags,
            )

        emit(
            "Stage 2: Claim Decomposition & Red-Flag Debugging",
            "WARN" if linguistic.red_flags else "OK",
            t2,
            f"Decomposed {len(claims)} atomic claim(s); sensationalism={linguistic.sensationalism_score}, "
            f"red_flags={len(linguistic.red_flags)}.",
            {
                "atomic_claims": [{"id": c.claim_id, "text": c.text, "queries": c.search_queries} for c in claims],
                "entities": linguistic.entities,
                "red_flags": linguistic.red_flags,
                "positive_signals": linguistic.positive_signals,
            },
        )

        # ======================================================================
        # STAGE 3: Live Cross-Verification Across Reliable Websites
        # ======================================================================
        t3 = time.perf_counter()
        evidence, checks_log, web_summary = verify_claims_across_web(
            claims=claims,
            trusted_sources=self.trusted_sources,
            settings=self.settings,
        )
        emit(
            "Stage 3: Multi-Site Reliable Web Cross-Verification",
            "OK" if web_summary.get("live_reachable") else "WARN",
            t3,
            f"Queried {len(checks_log)} web provider calls -> {web_summary.get('total_hits', 0)} hits "
            f"({web_summary.get('tier1_supports', 0)} Tier-1 supports, {web_summary.get('tier2_supports', 0)} Tier-2 supports, "
            f"{web_summary.get('fact_checker_refutes', 0)} Fact-Check refutations).",
            {
                "web_summary": web_summary,
                "checks_log": checks_log,
            },
        )

        # ======================================================================
        # STAGE 4: Local Hybrid AI Classifier + Optional Grounded LLM Reasoning
        # ======================================================================
        t4 = time.perf_counter()
        ai_res = self.classifier.predict(merged_text)
        llm_res = run_grounded_llm_reasoning(merged_text, claims, evidence, self.settings)
        emit(
            "Stage 4: AI NLP Ensemble & Grounded Reasoning",
            "OK",
            t4,
            f"AI Ensemble={ai_res.predicted_label} (P(fake)={ai_res.fake_probability:.2f}); "
            f"LLM Reasoner={'used (' + llm_res.verdict + ')' if llm_res.used else 'disabled/skipped'}.",
            {
                "ai_predicted": ai_res.predicted_label,
                "fake_probability": ai_res.fake_probability,
                "top_fake_indicators": ai_res.top_fake_indicators,
                "top_real_indicators": ai_res.top_real_indicators,
                "llm_used": llm_res.used,
                "llm_error": llm_res.error,
            },
        )

        # ======================================================================
        # STAGE 5: Calibrated Decision Fusion -> Final Verdict (REAL or FAKE)
        # ======================================================================
        t5 = time.perf_counter()
        verdict, confidence, status_badge, breakdown, explanation = compute_final_verdict(
            input_type=input_type,
            extracted_text=merged_text,
            claims=claims,
            evidence=evidence,
            web_summary=web_summary,
            source_profile=source_profile,
            linguistic=linguistic,
            ai_res=ai_res,
            image_forensics=image_forensics,
            llm_res=llm_res,
            settings=self.settings,
        )
        emit(
            "Stage 5: Decision Fusion & Final Verdict",
            "OK",
            t5,
            f"FINAL VERDICT: {verdict} ({confidence:.1f}% confidence) [{status_badge}]",
            {"score_breakdown": breakdown, "verification_status": status_badge},
        )

        total_ms = round((time.perf_counter() - t_start) * 1000, 1)
        report = VerdictReport(
            analysis_id=uuid.uuid4().hex[:12],
            created_at=datetime.now(timezone.utc).isoformat(),
            input_type=input_type,
            verdict=verdict,
            confidence=confidence,
            verification_status=status_badge,
            summary_explanation=explanation,
            extracted_title=extracted_title,
            extracted_text=merged_text,
            score_breakdown=breakdown,
            claims=claims,
            evidence=evidence,
            source_checks_log=checks_log,
            source_profile=source_profile,
            linguistic=linguistic,
            ai_classifier=ai_res,
            image_forensics=image_forensics,
            ocr_result=ocr_result,
            llm_reasoning=llm_res,
            debug_trace=debug_trace,
            total_duration_ms=total_ms,
        )
        if save_history:
            self.history.save_report(report.to_dict())
        return report
