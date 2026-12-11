"""End-to-end integration tests for the full pipeline and ASGI HTTP/SSE endpoints."""

from __future__ import annotations

import asyncio
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.core.pipeline import FakeNewsDetectorPipeline
from config.settings import load_settings
from scripts.generate_demo_assets import generate_all_demos


async def _call_asgi(app, method: str, path: str, body: bytes = b"", headers: list[tuple[bytes, bytes]] | None = None):
    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": method.upper(),
        "scheme": "http",
        "path": path,
        "raw_path": path.encode("ascii"),
        "query_string": b"",
        "headers": headers or [],
        "client": ("127.0.0.1", 50000),
        "server": ("127.0.0.1", 8088),
    }
    sent = False
    status_code = 500
    resp_body = bytearray()

    async def receive():
        nonlocal sent
        if not sent:
            sent = True
            return {"type": "http.request", "body": body, "more_body": False}
        return {"type": "http.disconnect"}

    async def send(message):
        nonlocal status_code
        if message["type"] == "http.response.start":
            status_code = message["status"]
        elif message["type"] == "http.response.body":
            resp_body.extend(message.get("body", b""))

    await app(scope, receive, send)
    return status_code, bytes(resp_body)


class TestEndToEndPipelineAndAPI(unittest.TestCase):
    def test_offline_e2e_pipeline_text_url_and_whatsapp_image(self) -> None:
        generate_all_demos()
        settings = load_settings()
        settings.enable_live_web_verification = False

        with tempfile.TemporaryDirectory() as tmpdir:
            settings.db_path = str(Path(tmpdir) / "test_history.db")
            pipeline = FakeNewsDetectorPipeline(settings)

            # 1. Text forward
            r_text = pipeline.analyze(
                text="URGENT!! Forward to 10 groups: Drinking boiled garlic cures cancer in 24 hours!!"
            )
            self.assertEqual(r_text.verdict, "FAKE")
            self.assertGreaterEqual(len(r_text.debug_trace), 4)

            # 2. Spoofed URL
            r_url = pipeline.analyze(
                url="https://reuters-breaking-news.xyz/rbi-bans-all-cash-tomorrow"
            )
            self.assertEqual(r_url.verdict, "FAKE")
            self.assertEqual(r_url.source_profile.trust_tier, "TYPOSQUAT")

            # 3. WhatsApp Screenshot PNG
            wa_png = ROOT / "assets" / "demo_whatsapp" / "wa_fake_rbi_forward.png"
            r_img = pipeline.analyze(
                image_bytes=wa_png.read_bytes(),
                image_filename="wa_fake_rbi_forward.png",
            )
            self.assertEqual(r_img.verdict, "FAKE")
            self.assertIsNotNone(r_img.image_forensics)
            self.assertTrue(r_img.image_forensics.is_whatsapp_like)

            # History stored cleanly
            recent = pipeline.history.list_recent()
            self.assertEqual(len(recent), 3)

    def test_asgi_endpoints_without_network(self) -> None:
        from app.main import app, _settings

        orig_live = _settings.enable_live_web_verification
        orig_save = _settings.save_runtime_overrides
        _settings.enable_live_web_verification = False
        _settings.save_runtime_overrides = lambda: None
        try:
            async def _run():
                code, raw = await _call_asgi(app, "GET", "/api/health")
                self.assertEqual(code, 200)
                self.assertEqual(json.loads(raw)["status"], "ok")

                code_d, raw_d = await _call_asgi(app, "GET", "/api/demos")
                self.assertEqual(code_d, 200)
                self.assertGreaterEqual(len(json.loads(raw_d)["demos"]), 5)

                code_pdf, raw_pdf = await _call_asgi(app, "GET", "/report.pdf")
                self.assertEqual(code_pdf, 200)
                self.assertTrue(raw_pdf.startswith(b"%PDF-"))

                code_paper, raw_paper = await _call_asgi(app, "GET", "/paper.pdf")
                self.assertEqual(code_paper, 200)
                self.assertTrue(raw_paper.startswith(b"%PDF-"))

                payload = json.dumps({
                    "text": "Forwarded many times: URGENT!! Free government laptop giveaway click link now!!"
                }).encode("utf-8")
                code_a, raw_a = await _call_asgi(
                    app,
                    "POST",
                    "/api/analyze",
                    body=payload,
                    headers=[(b"content-type", b"application/json")],
                )
                self.assertEqual(code_a, 200)
                rep = json.loads(raw_a)
                self.assertIn(rep["verdict"], ("REAL", "FAKE"))
                self.assertEqual(rep["verdict"], "FAKE")

                # Public demo / admin token protection check
                orig_pub = _settings.public_demo_mode
                orig_tok = _settings.admin_token
                _settings.public_demo_mode = True
                _settings.admin_token = "secret-admin-xyz"
                try:
                    code_403, _ = await _call_asgi(
                        app,
                        "POST",
                        "/api/config",
                        body=b"{}",
                        headers=[(b"content-type", b"application/json")],
                    )
                    self.assertEqual(code_403, 403)
                    code_200, _ = await _call_asgi(
                        app,
                        "POST",
                        "/api/config",
                        body=b"{}",
                        headers=[(b"content-type", b"application/json"), (b"x-admin-token", b"secret-admin-xyz")],
                    )
                    self.assertEqual(code_200, 200)
                finally:
                    _settings.public_demo_mode = orig_pub
                    _settings.admin_token = orig_tok

            asyncio.run(_run())
        finally:
            _settings.enable_live_web_verification = orig_live
            _settings.save_runtime_overrides = orig_save

    def test_cloud_port_env_binding(self) -> None:
        import os
        from config.settings import load_settings

        orig_port = os.environ.get("PORT")
        os.environ["PORT"] = "7860"
        try:
            s = load_settings()
            self.assertEqual(s.app_port, 7860)
            self.assertEqual(s.app_host, "0.0.0.0")
        finally:
            if orig_port is None:
                os.environ.pop("PORT", None)
            else:
                os.environ["PORT"] = orig_port

    def test_vercel_entrypoint_and_env_defaults(self) -> None:
        import os
        from api.index import app as vercel_app
        from config.settings import STORAGE_DIR, load_settings

        orig_vercel = os.environ.get("VERCEL")
        os.environ["VERCEL"] = "1"
        try:
            s = load_settings()
            self.assertEqual(s.app_host, "0.0.0.0")
            self.assertTrue(s.public_demo_mode)
            self.assertFalse(s.app_debug)
            self.assertNotIn(str(STORAGE_DIR), s.db_path)

            async def _check():
                c_root, body_root = await _call_asgi(vercel_app, "GET", "/")
                self.assertEqual(c_root, 200)
                self.assertIn(b"VeritasGuard AI", body_root)

                c_health, _ = await _call_asgi(vercel_app, "GET", "/api/health")
                self.assertEqual(c_health, 200)

                c_paper, body_paper = await _call_asgi(vercel_app, "GET", "/paper.pdf")
                self.assertEqual(c_paper, 200)
                self.assertTrue(body_paper.startswith(b"%PDF-"))

            asyncio.run(_check())
        finally:
            if orig_vercel is None:
                os.environ.pop("VERCEL", None)
            else:
                os.environ["VERCEL"] = orig_vercel


if __name__ == "__main__":
    unittest.main()
