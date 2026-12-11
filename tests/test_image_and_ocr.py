"""Unit & integration tests for WhatsApp screenshot forensics, ELA heatmap, and multi-pass OCR."""

from __future__ import annotations

import base64
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.core.image_forensics import analyze_image_forensics
from app.core.ocr_engine import clean_whatsapp_ocr_text, extract_text_from_image
from config.settings import load_settings
from scripts.generate_demo_assets import render_whatsapp_screenshot


class TestImageForensicsAndOCR(unittest.TestCase):
    def test_whatsapp_light_and_dark_forensics_plus_ocr(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            light_path = Path(tmpdir) / "wa_light.png"
            dark_path = Path(tmpdir) / "wa_dark_tampered.png"

            render_whatsapp_screenshot(
                light_path,
                contact_name="Family Group",
                forwarded_label="Forwarded many times",
                message_text="URGENT: RBI announced Rs 500 notes will be banned tonight at midnight.",
                dark_mode=False,
            )
            render_whatsapp_screenshot(
                dark_path,
                contact_name="Health Alerts",
                forwarded_label="Forwarded many times",
                message_text="Drinking boiled garlic water cures diabetes in 48 hours.",
                dark_mode=True,
                tamper_overlay_line="WHO CONFIRMED TODAY!!",
            )

            light_bytes = light_path.read_bytes()
            forensics, variants, is_dark = analyze_image_forensics(light_bytes, enable_ela=True)
            self.assertTrue(forensics.is_whatsapp_like)
            self.assertFalse(is_dark)
            self.assertTrue(len(forensics.ela_heatmap_b64) > 100)
            decoded = base64.b64decode(forensics.ela_heatmap_b64)
            self.assertTrue(decoded.startswith(b"\x89PNG"))

            settings = load_settings()
            if os.name == "nt":
                ocr_res, fwd, fwd_many = extract_text_from_image(light_bytes, variants, settings)
                self.assertIn("RBI", ocr_res.cleaned_text.upper())
                self.assertIn("500", ocr_res.cleaned_text)
                self.assertTrue(fwd)
                self.assertTrue(fwd_many)

            dark_bytes = dark_path.read_bytes()
            d_forensics, d_variants, d_dark = analyze_image_forensics(dark_bytes, enable_ela=True)
            self.assertTrue(d_dark)
            self.assertIn("dark_inverted", d_variants)
            self.assertGreater(d_forensics.ela_max_diff, 5.0)

    def test_whatsapp_ui_noise_cleanup(self) -> None:
        raw = "Forwarded many times\nRBI banned 500 notes tonight 10:42 PM\n10:42 PM\nMessage\n5G"
        cleaned, fwd, fwd_many, noise = clean_whatsapp_ocr_text(raw)
        self.assertTrue(fwd)
        self.assertTrue(fwd_many)
        self.assertEqual(cleaned, "RBI banned 500 notes tonight")
        self.assertGreaterEqual(len(noise), 3)

    def test_pillow_only_fallback_without_cv2_or_numpy(self) -> None:
        from app.core import image_forensics

        orig_cv2 = image_forensics.cv2
        orig_np = image_forensics.np
        image_forensics.cv2 = None
        image_forensics.np = None
        try:
            with tempfile.TemporaryDirectory() as tmpdir:
                light_path = Path(tmpdir) / "wa_light_pil.png"
                dark_path = Path(tmpdir) / "wa_dark_pil.png"
                render_whatsapp_screenshot(
                    light_path,
                    contact_name="Family Group",
                    forwarded_label="Forwarded many times",
                    message_text="RBI circular test without OpenCV.",
                    dark_mode=False,
                )
                render_whatsapp_screenshot(
                    dark_path,
                    contact_name="Alerts",
                    forwarded_label="Forwarded many times",
                    message_text="Dark mode test without OpenCV.",
                    dark_mode=True,
                )
                f_light, v_light, is_dark = analyze_image_forensics(light_path.read_bytes(), enable_ela=True)
                self.assertTrue(f_light.is_whatsapp_like)
                self.assertFalse(is_dark)
                self.assertTrue(base64.b64decode(f_light.ela_heatmap_b64).startswith(b"\x89PNG"))
                self.assertIn("clahe_gray", v_light)

                f_dark, v_dark, is_dark2 = analyze_image_forensics(dark_path.read_bytes(), enable_ela=True)
                self.assertTrue(is_dark2)
                self.assertIn("dark_inverted", v_dark)
                self.assertEqual(f_dark.qr_urls, [])
        finally:
            image_forensics.cv2 = orig_cv2
            image_forensics.np = orig_np


if __name__ == "__main__":
    unittest.main()
