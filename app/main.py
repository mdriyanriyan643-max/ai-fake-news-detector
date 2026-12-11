"""Starlette + Uvicorn ASGI web application, REST API, and SSE live-debug streaming backend."""

from __future__ import annotations

import asyncio
import json
import os
import queue
import shutil
import threading
from pathlib import Path
from typing import Any

from starlette.applications import Starlette
from starlette.middleware.cors import CORSMiddleware
from starlette.responses import JSONResponse, Response, StreamingResponse
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

from app.core.pipeline import FakeNewsDetectorPipeline
from config.settings import ASSETS_DIR, BASE_DIR, load_settings, load_trusted_sources

WEB_DIR = BASE_DIR / "app" / "web"
DEMO_WA_DIR = ASSETS_DIR / "demo_whatsapp"
DOCS_DIR = BASE_DIR / "docs"

_settings = load_settings()
_pipeline = FakeNewsDetectorPipeline(_settings)


def _check_ocr_capabilities() -> dict[str, Any]:
    tess_found = bool(
        (_settings.tesseract_cmd and Path(_settings.tesseract_cmd).exists())
        or shutil.which("tesseract")
        or Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe").exists()
    )
    return {
        "windows_native_ocr": os.name == "nt",
        "tesseract_cli": tess_found,
        "vision_llm_configured": _settings.llm_provider != "none",
        "active_backend_setting": _settings.ocr_backend,
    }


async def homepage(request):
    index_file = WEB_DIR / "index.html"
    return Response(index_file.read_text(encoding="utf-8"), media_type="text/html")


async def health(request):
    metrics_data: dict[str, Any] = {}
    mp = Path(_settings.metrics_path)
    if mp.exists():
        try:
            metrics_data = json.loads(mp.read_text(encoding="utf-8"))
        except Exception:
            pass
    trusted = load_trusted_sources()
    return JSONResponse(
        {
            "status": "ok",
            "app": "VeritasGuard AI - Fake News Detector",
            "version": "2.0.0",
            "ocr": _check_ocr_capabilities(),
            "model_loaded": _pipeline.classifier.is_trained,
            "model_metrics": metrics_data,
            "trusted_sources_counts": {
                "fact_checkers": len(trusted.get("fact_checkers", [])),
                "tier1_wires_official": len(trusted.get("tier1_official_and_wires", [])),
                "tier2_established": len(trusted.get("tier2_established_news", [])),
                "satire_known_hoax": len(trusted.get("satire_and_known_hoax", [])),
            },
            "live_web_enabled": _settings.enable_live_web_verification,
            "llm_provider": _settings.llm_provider,
        }
    )


def _is_admin_authorized(request) -> bool:
    """Protect mutating endpoints when public_demo_mode or admin_token is enabled."""
    if not _settings.public_demo_mode and not _settings.admin_token:
        return True
    if not _settings.admin_token:
        return False
    auth = (request.headers.get("authorization") or "").strip()
    header_tok = (request.headers.get("x-admin-token") or "").strip()
    bearer = auth[7:].strip() if auth.lower().startswith("bearer ") else ""
    return header_tok == _settings.admin_token or bearer == _settings.admin_token


async def get_config(request):
    return JSONResponse(_settings.public_dict())


async def update_config(request):
    if not _is_admin_authorized(request):
        return JSONResponse({"error": "Configuration changes are locked in public demo mode."}, status_code=403)
    payload = await request.json()
    if not isinstance(payload, dict):
        return JSONResponse({"error": "JSON object required"}, status_code=400)
    _settings.apply_updates(payload)
    _pipeline.reload_config(_settings)
    return JSONResponse({"status": "updated", "config": _settings.public_dict()})


async def get_sources(request):
    return JSONResponse(load_trusted_sources())


async def get_demos(request):
    demos = [
        {
            "id": "fake_wa_text",
            "title": "Fake WhatsApp Forward (RBI ₹500 Note Ban Hoax)",
            "mode": "text",
            "expected": "FAKE",
            "text": (
                "Forwarded many times: URGENT ALERT!! RBI has officially announced that Rs 500 "
                "notes will be banned from midnight tonight and all ATMs will remain closed for "
                "10 days! Share with all groups before deleted!!"
            ),
        },
        {
            "id": "real_isro_text",
            "title": "Real News Claim (ISRO Chandrayaan-3 Moon Landing)",
            "mode": "text",
            "expected": "REAL",
            "text": (
                "ISRO's Chandrayaan-3 Vikram lander achieved a successful soft landing near the "
                "lunar south pole, making India the fourth country to land on the Moon."
            ),
        },
        {
            "id": "real_bbc_url",
            "title": "Real Trusted Outlet URL (Reuters / BBC / NASA)",
            "mode": "url",
            "expected": "REAL",
            "url": "https://www.nasa.gov/mission/artemis/",
        },
        {
            "id": "fake_spoof_url",
            "title": "Suspicious Typosquatted Breaking URL",
            "mode": "url",
            "expected": "FAKE",
            "url": "https://reuters-breaking-news.xyz/rbi-bans-500-rupee-notes-from-midnight",
        },
        {
            "id": "wa_img_fake_rbi",
            "title": "WhatsApp Screenshot (Fake RBI Forward PNG)",
            "mode": "whatsapp_image",
            "expected": "FAKE",
            "demo_image_name": "wa_fake_rbi_forward.png",
            "image_preview_url": "/demo-assets/wa_fake_rbi_forward.png",
            "caption": "Received this in our housing society WhatsApp group, is it true?",
        },
        {
            "id": "wa_img_real_isro",
            "title": "WhatsApp Screenshot (Real ISRO Update PNG)",
            "mode": "whatsapp_image",
            "expected": "REAL",
            "demo_image_name": "wa_real_isro_news.png",
            "image_preview_url": "/demo-assets/wa_real_isro_news.png",
            "caption": "",
        },
        {
            "id": "wa_img_dark_tampered",
            "title": "Dark-Mode WhatsApp Tampered Health Claim PNG",
            "mode": "whatsapp_image",
            "expected": "FAKE",
            "demo_image_name": "wa_fake_health_dark.png",
            "image_preview_url": "/demo-assets/wa_fake_health_dark.png",
            "caption": "",
        },
    ]
    return JSONResponse({"demos": demos})


async def _parse_analysis_inputs(request) -> tuple[str, str, bytes | None, str]:
    content_type = (request.headers.get("content-type") or "").lower()
    text = ""
    url = ""
    image_bytes: bytes | None = None
    image_filename = ""
    demo_image_name = ""

    if "multipart/form-data" in content_type or "application/x-www-form-urlencoded" in content_type:
        form = await request.form()
        text = str(form.get("text") or "").strip()
        url = str(form.get("url") or "").strip()
        demo_image_name = str(form.get("demo_image_name") or "").strip()
        upload = form.get("image")
        if upload is not None and hasattr(upload, "read"):
            raw = await upload.read()
            if raw:
                max_bytes = _settings.max_upload_mb * 1024 * 1024
                if len(raw) > max_bytes:
                    raise ValueError(f"Uploaded image exceeds max size limit ({_settings.max_upload_mb} MB)")
                image_bytes = raw
                image_filename = getattr(upload, "filename", "upload.png") or "upload.png"
    else:
        body = await request.json()
        text = str(body.get("text") or "").strip()
        url = str(body.get("url") or "").strip()
        demo_image_name = str(body.get("demo_image_name") or "").strip()

    if image_bytes is None and demo_image_name:
        safe_name = Path(demo_image_name).name
        demo_path = DEMO_WA_DIR / safe_name
        if demo_path.exists():
            image_bytes = demo_path.read_bytes()
            image_filename = safe_name

    return text, url, image_bytes, image_filename


async def analyze_endpoint(request):
    try:
        text, url, image_bytes, image_filename = await _parse_analysis_inputs(request)
    except Exception as exc:
        return JSONResponse({"error": f"Invalid request payload: {exc}"}, status_code=400)

    if not text and not url and not image_bytes:
        return JSONResponse({"error": "Provide at least one input: text, url, or WhatsApp image."}, status_code=400)

    report = await asyncio.to_thread(
        _pipeline.analyze,
        text=text,
        url=url,
        image_bytes=image_bytes,
        image_filename=image_filename,
    )
    return JSONResponse(report.to_dict())


async def analyze_stream_endpoint(request):
    try:
        text, url, image_bytes, image_filename = await _parse_analysis_inputs(request)
    except Exception as exc:
        return JSONResponse({"error": f"Invalid request payload: {exc}"}, status_code=400)

    if not text and not url and not image_bytes:
        return JSONResponse({"error": "Provide at least one input: text, url, or WhatsApp image."}, status_code=400)

    q: queue.Queue[tuple[str, Any]] = queue.Queue()

    def _worker() -> None:
        try:
            report = _pipeline.analyze(
                text=text,
                url=url,
                image_bytes=image_bytes,
                image_filename=image_filename,
                progress_cb=lambda step: q.put(("step", step.to_dict())),
            )
            q.put(("complete", report.to_dict()))
        except Exception as exc:
            q.put(("error", {"error": str(exc)}))
        finally:
            q.put(("done", None))

    threading.Thread(target=_worker, daemon=True).start()

    async def event_stream():
        while True:
            try:
                ev_name, payload = await asyncio.to_thread(q.get, timeout=60)
            except Exception:
                break
            if ev_name == "done":
                break
            yield f"event: {ev_name}\ndata: {json.dumps(payload)}\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")


async def list_history(request):
    items = _pipeline.history.list_recent(limit=30)
    return JSONResponse({"items": items})


async def get_history_item(request):
    aid = request.path_params["analysis_id"]
    item = _pipeline.history.get_report(aid)
    if not item:
        return JSONResponse({"error": "Analysis ID not found"}, status_code=404)
    return JSONResponse(item)


async def clear_history(request):
    if not _is_admin_authorized(request):
        return JSONResponse({"error": "History clearing is locked in public demo mode."}, status_code=403)
    _pipeline.history.clear_history()
    return JSONResponse({"status": "cleared"})


async def retrain_endpoint(request):
    if not _is_admin_authorized(request):
        return JSONResponse({"error": "Model retraining is locked in public demo mode."}, status_code=403)
    metrics = await asyncio.to_thread(_pipeline.retrain_model)
    return JSONResponse({"status": "retrained", "metrics": metrics})


def _serve_pdf(filename: str, missing_msg: str):
    pdf_file = DOCS_DIR / filename
    if not pdf_file.exists():
        return JSONResponse({"error": missing_msg}, status_code=404)
    return Response(
        pdf_file.read_bytes(),
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="{filename}"'},
    )


async def report_pdf(request):
    return _serve_pdf(
        "AI_Based_Fake_News_Detector_Project_Report.pdf",
        "Project report PDF not generated yet.",
    )


async def paper_pdf(request):
    return _serve_pdf(
        "AI_Based_Fake_News_Detector_Research_Paper.pdf",
        "Paper publication PDF not generated yet.",
    )


for _static_dir in (DEMO_WA_DIR, WEB_DIR, DOCS_DIR):
    try:
        _static_dir.mkdir(parents=True, exist_ok=True)
    except OSError:
        pass

routes = [
    Route("/", homepage),
    Route("/report.pdf", report_pdf),
    Route("/paper.pdf", paper_pdf),
    Route("/api/health", health),
    Route("/api/config", get_config, methods=["GET"]),
    Route("/api/config", update_config, methods=["POST"]),
    Route("/api/sources", get_sources, methods=["GET"]),
    Route("/api/demos", get_demos, methods=["GET"]),
    Route("/api/analyze", analyze_endpoint, methods=["POST"]),
    Route("/api/analyze/stream", analyze_stream_endpoint, methods=["POST"]),
    Route("/api/history", list_history, methods=["GET"]),
    Route("/api/history/{analysis_id}", get_history_item, methods=["GET"]),
    Route("/api/history", clear_history, methods=["DELETE"]),
    Route("/api/retrain", retrain_endpoint, methods=["POST"]),
    Mount("/static", StaticFiles(directory=str(WEB_DIR)), name="static"),
    Mount("/demo-assets", StaticFiles(directory=str(DEMO_WA_DIR)), name="demo_assets"),
    Mount("/docs", StaticFiles(directory=str(DOCS_DIR)), name="docs"),
]

app = Starlette(debug=_settings.app_debug, routes=routes)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)
