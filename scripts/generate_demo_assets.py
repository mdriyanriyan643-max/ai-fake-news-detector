"""Generate realistic WhatsApp screenshot PNG test fixtures for UI & OCR testing."""

from __future__ import annotations

import sys
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from config.settings import ASSETS_DIR


def _load_font(size: int, bold: bool = False) -> ImageFont.ImageFont:
    candidates = (
        ["arialbd.ttf", "seguisb.ttf", "DejaVuSans-Bold.ttf"]
        if bold
        else ["arial.ttf", "segoeui.ttf", "DejaVuSans.ttf"]
    )
    for name in candidates:
        try:
            return ImageFont.truetype(name, size)
        except Exception:
            continue
    return ImageFont.load_default()


def render_whatsapp_screenshot(
    output_path: Path,
    *,
    contact_name: str,
    message_text: str,
    timestamp: str = "10:42 PM",
    forwarded_label: str = "",
    dark_mode: bool = False,
    tamper_overlay_line: str = "",
) -> Path:
    """Create a realistic mobile WhatsApp chat screenshot PNG."""
    w, h = 720, 1180
    bg_color = (11, 20, 26) if dark_mode else (239, 234, 226)
    header_color = (32, 44, 51) if dark_mode else (0, 128, 105)
    bubble_color = (0, 92, 75) if dark_mode else (217, 253, 211)
    text_color = (233, 237, 239) if dark_mode else (17, 27, 33)
    muted_color = (154, 175, 186) if dark_mode else (102, 119, 129)

    img = Image.new("RGB", (w, h), bg_color)
    draw = ImageDraw.Draw(img)

    font_header = _load_font(28, bold=True)
    font_sub = _load_font(19)
    font_fwd = _load_font(21, bold=False)
    font_body = _load_font(26)
    font_time = _load_font(18)

    # Top status + WhatsApp header bar
    draw.rectangle([0, 0, w, 125], fill=header_color)
    draw.text((28, 18), "9:41", fill=(235, 245, 240), font=font_sub)
    draw.text((610, 18), "5G 92%", fill=(235, 245, 240), font=font_sub)
    draw.ellipse([28, 56, 78, 106], fill=(200, 220, 215))
    draw.text((96, 64), contact_name, fill=(255, 255, 255), font=font_header)

    # Wrap message text neatly inside chat bubble
    wrapped_lines: list[str] = []
    for para in message_text.splitlines():
        para = para.strip()
        if not para:
            wrapped_lines.append("")
        else:
            wrapped_lines.extend(textwrap.wrap(para, width=38))

    line_h = 36
    pad_top = 24 + (36 if forwarded_label else 0)
    bubble_h = pad_top + len(wrapped_lines) * line_h + 72
    bx1, by1, bx2, by2 = 64, 185, w - 34, min(h - 140, 185 + bubble_h)

    draw.rounded_rectangle([bx1, by1, bx2, by2], radius=22, fill=bubble_color)

    y_cursor = by1 + 20
    if forwarded_label:
        draw.text((bx1 + 24, y_cursor), f">> {forwarded_label}", fill=muted_color, font=font_fwd)
        y_cursor += 36

    for line in wrapped_lines:
        if y_cursor + line_h > by2 - 42:
            break
        draw.text((bx1 + 24, y_cursor), line, fill=text_color, font=font_body)
        y_cursor += line_h

    draw.text((bx2 - 125, by2 - 34), f"{timestamp}  vv", fill=muted_color, font=font_time)

    # Bottom input bar
    bar_bg = (32, 44, 51) if dark_mode else (255, 255, 255)
    draw.rounded_rectangle([20, h - 90, w - 95, h - 24], radius=30, fill=bar_bg)
    draw.text((52, h - 70), "Message", fill=muted_color, font=font_body)
    draw.ellipse([w - 82, h - 88, w - 20, h - 26], fill=(0, 168, 132))

    # Save first as compressed JPEG then re-open if simulating tampered paste overlay
    output_path.parent.mkdir(parents=True, exist_ok=True)
    if tamper_overlay_line:
        import io
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=68)
        buf.seek(0)
        reopened = Image.open(buf).convert("RGB")
        td = ImageDraw.Draw(reopened)
        td.rectangle([bx1 + 18, by2 - 96, bx2 - 20, by2 - 48], fill=bubble_color)
        td.text((bx1 + 24, by2 - 90), tamper_overlay_line, fill=(255, 110, 110) if dark_mode else (190, 20, 20), font=_load_font(25, bold=True))
        reopened.save(output_path, format="PNG")
    else:
        img.save(output_path, format="PNG")
    return output_path


def generate_all_demos() -> list[Path]:
    out_dir = ASSETS_DIR / "demo_whatsapp"
    out_dir.mkdir(parents=True, exist_ok=True)
    files = [
        render_whatsapp_screenshot(
            out_dir / "wa_fake_rbi_forward.png",
            contact_name="Family Updates Group",
            forwarded_label="Forwarded many times",
            message_text=(
                "URGENT ALERT!! RBI has officially announced that Rs 500 currency notes "
                "will be banned from midnight tonight and all ATMs will remain closed for 10 days. "
                "Share with all groups immediately before this message is deleted!!"
            ),
            timestamp="10:42 PM",
            dark_mode=False,
        ),
        render_whatsapp_screenshot(
            out_dir / "wa_real_isro_news.png",
            contact_name="Science & Tech Digest",
            forwarded_label="",
            message_text=(
                "ISRO's Chandrayaan-3 Vikram lander achieved a historic soft landing near the "
                "Moon's south pole, making India the fourth country to reach the lunar surface."
            ),
            timestamp="06:18 PM",
            dark_mode=False,
        ),
        render_whatsapp_screenshot(
            out_dir / "wa_fake_health_dark.png",
            contact_name="Health Tips Forward",
            forwarded_label="Forwarded many times",
            message_text=(
                "SHOCKING CURE: Drinking boiled garlic and lemon water with baking soda "
                "cures diabetes and cancer in 48 hours. Doctors are hiding this truth!"
            ),
            timestamp="08:05 AM",
            dark_mode=True,
            tamper_overlay_line="WHO 100% CONFIRMED TODAY!!",
        ),
    ]
    return files


if __name__ == "__main__":
    generated = generate_all_demos()
    for p in generated:
        print("Generated:", p)
