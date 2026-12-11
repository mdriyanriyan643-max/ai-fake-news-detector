"""Image & WhatsApp screenshot forensics: ELA tampering heatmap, UI analysis, QR extraction, and OCR preprocessing."""

from __future__ import annotations

import base64
import io
import statistics
from typing import Any

from PIL import ExifTags, Image, ImageChops, ImageEnhance, ImageFilter, ImageOps, ImageStat

try:
    import cv2
except ImportError:  # pragma: no cover - optional in slim serverless builds
    cv2 = None  # type: ignore[assignment]

try:
    import numpy as np
except ImportError:  # pragma: no cover - optional in slim serverless builds
    np = None  # type: ignore[assignment]

from app.core.models import ImageForensicsResult


def _decode_qr_urls(bgr: Any) -> list[str]:
    """Detect and extract URLs or payloads from QR codes inside forwarded graphics."""
    if cv2 is None or bgr is None:
        return []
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


def _detect_whatsapp_ui_pillow(pil_img: Image.Image) -> tuple[bool, list[str], bool]:
    """Pure-Pillow fallback for WhatsApp UI cue and theme detection without NumPy/OpenCV."""
    w, h = pil_img.size
    signals: list[str] = []
    aspect = h / max(1, w)
    if 1.35 <= aspect <= 2.55 and w <= 1600:
        signals.append(f"Mobile portrait screenshot aspect ratio ({w}x{h}, ratio {aspect:.2f})")

    thumb_w = 120
    thumb_h = max(1, int(thumb_w * h / max(1, w)))
    thumb = pil_img.resize((thumb_w, thumb_h), Image.Resampling.BILINEAR)
    pixels = list(thumb.get_flattened_data() if hasattr(thumb, "get_flattened_data") else thumb.getdata())
    n = max(1, len(pixels))

    light_bg_cnt = 0
    light_green_cnt = 0
    teal_hdr_cnt = 0
    dark_bg_cnt = 0
    dark_green_cnt = 0
    for r, g, b in pixels:
        if abs(r - 235) < 18 and abs(g - 228) < 18 and abs(b - 218) < 20:
            light_bg_cnt += 1
        if g > 210 and 195 < r < 235 and b < 220 and g > r:
            light_green_cnt += 1
        if r < 35 and 75 < g < 145 and 65 < b < 125:
            teal_hdr_cnt += 1
        if r < 36 and g < 48 and b < 56:
            dark_bg_cnt += 1
        if r < 35 and 65 < g < 120 and 50 < b < 100:
            dark_green_cnt += 1

    is_dark_theme = (dark_bg_cnt / n) > 0.35
    if (light_bg_cnt / n) > 0.12:
        signals.append("WhatsApp light chat wallpaper tone detected")
    if (light_green_cnt / n) > 0.04:
        signals.append("WhatsApp green outgoing message bubble detected")
    if (teal_hdr_cnt / n) > 0.02:
        signals.append("WhatsApp header bar color signature detected")
    if is_dark_theme and (dark_green_cnt / n) > 0.03:
        signals.append("WhatsApp dark-mode chat bubble signature detected")

    edges = thumb.convert("L").filter(ImageFilter.FIND_EDGES)
    edge_mean = float(ImageStat.Stat(edges).mean[0])
    if edge_mean > 6.0 and len(signals) >= 1:
        signals.append("Structured chat/text card edges present")

    return bool(len(signals) >= 2), signals, is_dark_theme


def _detect_whatsapp_ui(pil_img: Image.Image, rgb: Any) -> tuple[bool, list[str], bool]:
    """Detect WhatsApp screenshot layout cues and light/dark theme orientation."""
    if np is None or cv2 is None or rgb is None:
        return _detect_whatsapp_ui_pillow(pil_img)

    h, w, _ = rgb.shape
    signals: list[str] = []
    aspect = h / max(1, w)
    if 1.35 <= aspect <= 2.55 and w <= 1600:
        signals.append(f"Mobile portrait screenshot aspect ratio ({w}x{h}, ratio {aspect:.2f})")

    pixels = rgb.reshape(-1, 3)
    step = max(1, len(pixels) // 15000)
    sample = pixels[::step].astype(np.int32)

    light_bg = np.mean((np.abs(sample[:, 0] - 235) < 18) & (np.abs(sample[:, 1] - 228) < 18) & (np.abs(sample[:, 2] - 218) < 20))
    light_green_bubble = np.mean((sample[:, 1] > 210) & (sample[:, 0] > 195) & (sample[:, 0] < 235) & (sample[:, 2] < 220) & (sample[:, 1] > sample[:, 0]))
    wa_teal_header = np.mean((sample[:, 0] < 35) & (sample[:, 1] > 75) & (sample[:, 1] < 145) & (sample[:, 2] > 65) & (sample[:, 2] < 125))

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

    if np is not None:
        arr = np.asarray(diff, dtype=np.float32)
        gray_diff = np.mean(arr, axis=2)

        mean_diff = float(np.mean(gray_diff))
        max_diff = float(np.max(gray_diff))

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
            hotspot_ratio = hotspots / len(block_means)

        scale = 18.0 if max_diff > 0 else 1.0
        vis = np.clip(arr * scale, 0, 255).astype(np.uint8)
        vis_img = Image.fromarray(vis)
    else:
        gray_img = diff.convert("L")
        mean_diff = float(ImageStat.Stat(gray_img).mean[0])
        max_diff = float(ImageStat.Stat(gray_img).extrema[0][1])

        w, h = gray_img.size
        bh = max(8, h // 16)
        bw = max(8, w // 16)
        block_means = []
        for y in range(0, h - bh + 1, bh):
            for x in range(0, w - bw + 1, bw):
                block_means.append(float(ImageStat.Stat(gray_img.crop((x, y, x + bw, y + bh))).mean[0]))

        hotspot_ratio = 0.0
        if block_means:
            med = float(statistics.median(block_means))
            threshold = max(4.5, med * 3.0)
            hotspots = sum(1 for m in block_means if m > threshold)
            hotspot_ratio = hotspots / len(block_means)

        vis_img = diff.point(lambda p: min(255, int(p * 18))) if max_diff > 0 else diff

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

    if np is not None and cv2 is not None:
        rgb = np.asarray(pil_img)
        bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
    else:
        rgb = None
        bgr = None

    is_wa, wa_signals, is_dark_theme = _detect_whatsapp_ui(pil_img, rgb)
    qr_urls = _decode_qr_urls(bgr)
    exif_notes = _audit_exif(Image.open(io.BytesIO(image_bytes)))

    ela_mean, ela_max, ela_hotspot, ela_b64 = (0.0, 0.0, 0.0, "")
    if enable_ela:
        ela_mean, ela_max, ela_hotspot, ela_b64 = _compute_ela(pil_img)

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

    scale = 2 if max(w, h) < 1400 else 1
    up_w, up_h = w * scale, h * scale
    upscaled = pil_img.resize((up_w, up_h), Image.Resampling.BICUBIC)

    if cv2 is not None and np is not None:
        gray = cv2.cvtColor(np.asarray(upscaled), cv2.COLOR_RGB2GRAY)
        clahe = cv2.createCLAHE(clipLimit=2.2, tileGridSize=(8, 8))
        clahe_img = Image.fromarray(clahe.apply(gray))
    else:
        clahe_img = ImageOps.autocontrast(upscaled.convert("L"), cutoff=1)

    variants: dict[str, bytes] = {}
    for name, img_obj in [
        ("upscaled_rgb", upscaled),
        ("clahe_gray", clahe_img),
    ]:
        buf = io.BytesIO()
        img_obj.save(buf, format="PNG")
        variants[name] = buf.getvalue()

    if is_dark_theme:
        inv = ImageOps.invert(clahe_img)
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
