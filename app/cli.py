"""Command-line investigative verifier & debugger for text, URLs, and WhatsApp images."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from app.core.pipeline import FakeNewsDetectorPipeline
from config.settings import load_settings


def run_cli(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="veritasguard",
        description="VeritasGuard AI - Multi-Source Fake News Detector (Text, URLs, WhatsApp Images)",
    )
    parser.add_argument("--text", default="", help="News text or WhatsApp forwarded message")
    parser.add_argument("--url", default="", help="News article or social post URL")
    parser.add_argument("--image", default="", help="Path to WhatsApp screenshot / news card image")
    parser.add_argument("--offline", action="store_true", help="Disable live web verification (local AI + forensics only)")
    parser.add_argument("--debug", action="store_true", help="Print full stage-by-stage debug trace and web telemetry")
    parser.add_argument("--json", action="store_true", help="Output full structured JSON report")
    args = parser.parse_args(argv)

    if not args.text and not args.url and not args.image:
        parser.error("Provide at least one of --text, --url, or --image")

    settings = load_settings()
    if args.offline:
        settings.enable_live_web_verification = False

    img_bytes = None
    img_name = ""
    if args.image:
        p = Path(args.image)
        if not p.exists():
            print(f"ERROR: Image file not found: {p}", file=sys.stderr)
            return 2
        img_bytes = p.read_bytes()
        img_name = p.name

    pipeline = FakeNewsDetectorPipeline(settings)
    report = pipeline.analyze(
        text=args.text,
        url=args.url,
        image_bytes=img_bytes,
        image_filename=img_name,
        save_history=True,
    )

    if args.json:
        print(json.dumps(report.to_dict(), indent=2))
        return 0

    print("=" * 72)
    print(f"VERDICT: {report.verdict}  |  CONFIDENCE: {report.confidence:.1f}%  |  STATUS: {report.verification_status}")
    print(f"Input Type: {report.input_type}  |  Duration: {report.total_duration_ms} ms")
    print("=" * 72)
    print("SUMMARY:", report.summary_explanation)
    print("\nSCORE BREAKDOWN:")
    for k, v in report.score_breakdown.items():
        print(f"  - {k}: {v}")

    if report.claims:
        print("\nATOMIC CLAIMS VERIFIED:")
        for c in report.claims:
            print(f"  [{c.claim_id}] ({c.verdict} | sup={c.support_count}, ref={c.refute_count}) {c.text}")

    if report.evidence:
        print("\nTOP RELIABLE WEB EVIDENCE:")
        for ev in report.evidence[:6]:
            print(f"  - [{ev.stance}] [{ev.trust_tier}] {ev.source_name}: {ev.title}")
            print(f"    URL: {ev.url} (relevance={ev.relevance_score}, conf={ev.stance_confidence})")

    if args.debug:
        print("\nSTEP-BY-STEP DEBUG TRACE:")
        for step in report.debug_trace:
            print(f"  [{step.status}] {step.stage} ({step.duration_ms} ms) -> {step.summary}")
        if report.ocr_result:
            print("\nOCR CLEANED TEXT:\n", report.ocr_result.cleaned_text)
        print("\nWEB PROVIDER LOGS:")
        for log in report.source_checks_log:
            print(f"  - {log.get('provider')}: {log.get('status')} | hits={log.get('hits')} | {log.get('latency_ms')}ms")

    return 0


if __name__ == "__main__":
    raise SystemExit(run_cli())
