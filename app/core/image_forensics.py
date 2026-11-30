"""Image & WhatsApp screenshot forensics: ELA tampering heatmap, UI analysis, QR extraction, and OCR preprocessing."""

from __future__ import annotations

import base64
import io
from typing import Any

import cv2
import numpy as np
from PIL import ExifTags, Image, ImageChops, ImageEnhance, ImageOps

from app.core.models import ImageForensicsResult


def _decode_qr_urls(bgr: np.ndarray) -> list[str]:
    """Detect and extract URLs or payloads from QR codes inside forwarded graphics."""
    urls: list[str] = []
    try:
        detector = cv2.QRCodeDetector()
        ok, decoded_info, _, _ = detector.detectAndDecodeMulti(bgr)
        if ok and decoded_info:
            for item in decoded_info:
                item = (item or "").strip()
                if item and item not in urls:
                    urls.append(item)
        if not urls:
            single, _, _ = detector.detectAndDecode(bgr)
            single = (single or "").strip()
            if single:
                urls.append(single)
    except Exception:
        pass
    return urls


def _detect_whatsapp_ui(rgb: np.ndarray) -> tuple[bool, list[str], bool]:
    """Detect WhatsApp screenshot layout cues and light/dark theme orientation."""
    h, w, _ = rgb.shape
    signals: list[str] = []
    aspect = h / max(1, w)
    if 1.35 <= aspect <= 2.55 and w <= 1600:
        signals.append(f"Mobile portrait screenshot aspect ratio ({w}x{h}, ratio {aspect:.2f})")

    # Sample background and chat bubble color signatures in RGB
    pixels = rgb.reshape(-1, 3)
    # Downsample for fast deterministic analysis
    step = max(1, len(pixels) // 15000)
    sample = pixels[::step].astype(np.int32)

    # Light WhatsApp wallpaper (#ECE5DD / #EFEAE2) + light-green outgoing bubble (#DCF8C6 / #D9FDD3)
    light_bg = np.mean((np.abs(sample[:, 0] - 235) < 18) & (np.abs(sample[:, 1] - 228) < 18) & (np.abs(sample[:, 2] - 218) < 20))
    light_green_bubble = np.mean((sample[:, 1] > 210) & (sample[:, 0] > 195) & (sample[:, 0] < 235) & (sample[:, 2] < 220) & (sample[:, 1] > sample[:, 0]))
    wa_teal_header = np.mean((sample[:, 0] < 35) & (sample[:, 1] > 75) & (sample[:, 1] < 145) & (sample[:, 2] > 65) & (sample[:, 2] < 125))

    # Dark WhatsApp wallpaper (#0B141A / #111B21) + dark-green bubble (#005C4B)
    dark_bg = np.mean((sample[:, 0] < 36) & (sample[:, 1] < 48) & (sample[:, 2] < 56))
    dark_green_bubble = np.mean((sample[:, 0] < 35) & (sample[:, 1] > 65) & (sample[:, 1] < 120) & (sample[:, 2] > 50) & (sample[:, 2] < 100))

    is_dark_theme = bool(dark_bg > 0.35)

    if light_bg > 0.12:
        signals.append("WhatsApp light chat wallpaper tone detected")
    if light_green_bubble > 0.04:
        signals.append("WhatsApp green outgoing message bubble detected")
    if wa_teal_header > 0.02:
        signals.append("WhatsApp header bar color signature detected")
    if is_dark_theme and dark_green_bubble > 0.03:
        signals.append("WhatsApp dark-mode chat bubble signature detected")

    # Check horizontal bubble boundaries in middle band
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    edges = cv2.Canny(gray, 40, 120)
    horiz_density = float(np.mean(edges > 0))
    if horiz_density > 0.015 and len(signals) >= 1:
        signals.append("Structured chat/text card edges present")

    is_whatsapp_like = bool(len(signals) >= 2)
    return is_whatsapp_like, signals, is_dark_theme


def _compute_ela(pil_img: Image.Image) -> tuple[float, float, float, str]:
    """Compute Error Level Analysis (ELA) residuals and generate base64 PNG heatmap."""
    rgb_img = pil_img.convert("RGB")
    buf = io.BytesIO()
    rgb_img.save(buf, format="JPEG", quality=90)
    buf.seek(0)
    recompressed = Image.open(buf).convert("RGB")

    diff = ImageChops.difference(rgb_img, recompressed)
    arr = np.asarray(diff, dtype=np.float32)
    gray_diff = np.mean(arr, axis=2)

    mean_diff = float(np.mean(gray_diff))
    max_diff = float(np.max(gray_diff))

    # Block-level hotspot variance: pasted/edited text regions stand out over uniform compression
    h, w = gray_diff.shape
    bh = max(8, h // 16)
    bw = max(8, w // 16)
    block_means: list[float] = []
    for y in range(0, h - bh + 1, bh):
        for x in range(0, w - bw + 1, bw):
            block_means.append(float(np.mean(gray_diff[y : y + bh, x : x + bw])))

    hotspot_ratio = 0.0
    if block_means:
        med = float(np.median(block_means))
        threshold = max(4.5, med * 3.0)
        hotspots = sum(1 for m in block_means if m > threshold)
        # Suspicious when localized hotspots occupy 2%..35% of blocks (targeted edit rather than global sharpness)
        raw_ratio = hotspots / len(block_means)
        hotspot_ratio = raw_ratio

    # Build bright visual ELA heatmap (scaled cleanly)
    scale = 18.0 if max_diff > 0 else 1.0
    vis = np.clip(arr * scale, 0, 255).astype(np.uint8)
    vis_img = Image.fromarray(vis)
    vis_img.thumbnail((680, 680))
    out_buf = io.BytesIO()
    vis_img.save(out_buf, format="PNG")
    b64 = base64.b64encode(out_buf.getvalue()).decode("ascii")

    return round(mean_diff, 3), round(max_diff, 3), round(hotspot_ratio, 3), b64


def _audit_exif(pil_img: Image.Image) -> list[str]:
    notes: list[str] = []
    try:
        exif = pil_img.getexif()
        if not exif or len(exif) == 0:
            notes.append("No EXIF camera metadata (expected for WhatsApp re-compressed shares or screenshots)")
            return notes
        tag_map = {ExifTags.TAGS.get(k, str(k)): v for k, v in exif.items()}
        software = str(tag_map.get("Software", "")).strip()
        if software:
            notes.append(f"Image Software tag: {software}")
            low = software.lower()
            if any(tool in low for tool in ("photoshop", "gimp", "canva", "picsart", "snapseed", "lightroom", "paint")):
                notes.append(f"Editing software signature detected ({software})")
    except Exception:
        notes.append("EXIF metadata unreadable")
    return notes


def analyze_image_forensics(
    image_bytes: bytes,
    enable_ela: bool = True,
) -> tuple[ImageForensicsResult, dict[str, bytes], bool]:
    """Run WhatsApp screenshot & ELA forensics and produce preprocessed PNG variants for OCR."""
    pil_img = Image.open(io.BytesIO(image_bytes))
    fmt = pil_img.format or "UNKNOWN"
    pil_img = ImageOps.exif_transpose(pil_img).convert("RGB")
    w, h = pil_img.size

    rgb = np.asarray(pil_img)
    bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)

    is_wa, wa_signals, is_dark_theme = _detect_whatsapp_ui(rgb)
    qr_urls = _decode_qr_urls(bgr)
    exif_notes = _audit_exif(Image.open(io.BytesIO(image_bytes)))

    ela_mean, ela_max, ela_hotspot, ela_b64 = (0.0, 0.0, 0.0, "")
    if enable_ela:
        ela_mean, ela_max, ela_hotspot, ela_b64 = _compute_ela(pil_img)

    # Compute tampering score cleanly
    tampering_score = 0.08
    if any("Editing software signature" in n for n in exif_notes):
        tampering_score += 0.35
    if 0.03 <= ela_hotspot <= 0.38 and ela_max >= 16.0:
        tampering_score += 0.32
    elif ela_hotspot > 0.38 and ela_mean > 8.5:
        tampering_score += 0.18
    if ela_max >= 45.0:
        tampering_score += 0.15
    tampering_score = min(0.95, round(tampering_score, 3))

    if tampering_score >= 0.58:
        tampering_risk = "HIGH"
    elif tampering_score >= 0.32:
        tampering_risk = "MEDIUM"
    else:
        tampering_risk = "LOW"

    # Prepare OCR-optimized image variants
    scale = 2 if max(w, h) < 1400 else 1
    up_w, up_h = w * scale, h * scale
    upscaled = pil_img.resize((up_w, up_h), Image.Resampling.BICUBIC)
    gray = cv2.cvtColor(np.asarray(upscaled), cv2.COLOR_RGB2GRAY)

    # CLAHE contrast boost
    clahe = cv2.createCLAHE(clipLimit=2.2, tileGridSize=(8, 8))
    clahe_gray = clahe.apply(gray)

    variants: dict[str, bytes] = {}
    for name, img_obj in [
        ("upscaled_rgb", upscaled),
        ("clahe_gray", Image.fromarray(clahe_gray)),
    ]:
        buf = io.BytesIO()
        img_obj.save(buf, format="PNG")
        variants[name] = buf.getvalue()

    if is_dark_theme:
        inv = ImageOps.invert(Image.fromarray(clahe_gray))
        inv_enh = ImageEnhance.Contrast(inv).enhance(1.35)
        buf = io.BytesIO()
        inv_enh.save(buf, format="PNG")
        variants["dark_inverted"] = buf.getvalue()

    result = ImageForensicsResult(
        width=w,
        height=h,
        format_name=fmt,
        is_whatsapp_like=is_wa,
        whatsapp_signals=wa_signals,
        ela_mean_diff=ela_mean,
        ela_max_diff=ela_max,
        ela_hotspot_ratio=ela_hotspot,
        tampering_risk=tampering_risk,
        tampering_score=tampering_score,
        ela_heatmap_b64=ela_b64,
        qr_urls=qr_urls,
        exif_notes=exif_notes,
    )
    return result, variants, is_dark_theme
